"""Start a real, project-local PostgreSQL server for synthetic development.

The pgserver development dependency supplies PostgreSQL binaries. We invoke
its documented binary path directly so the development server uses loopback
TCP consistently, including environments without Unix-domain sockets.
Production and shared deployments must supply their own RIFT_DATABASE_URL.
"""

from __future__ import annotations

import json
from importlib.util import find_spec
import os
from pathlib import Path
import secrets
import socket
import subprocess
from urllib.parse import quote


class LocalPostgres:
    """Persistent data with process ownership limited to the current runner."""

    def __init__(self, directory: Path | str):
        self.directory = Path(directory).resolve()
        self.data = self.directory / "data"
        self.config_path = self.directory / "connection.json"
        self.log_path = self.directory / "postgres.log"
        self._owned_process = False
        self._lease = None
        self._config: dict[str, str | int] | None = None

    @staticmethod
    def _binary(name: str) -> str:
        package = find_spec("pgserver")
        if package is None or package.origin is None:
            raise RuntimeError(
                "Local PostgreSQL requires development dependencies. "
                "Run uv sync --frozen, or set RIFT_DATABASE_URL."
            )
        suffix = ".exe" if os.name == "nt" else ""
        binary = Path(package.origin).parent / "pginstall" / "bin" / (name + suffix)
        if not binary.is_file():
            raise RuntimeError("The pinned pgserver wheel has no PostgreSQL binary for this platform; set RIFT_DATABASE_URL.")
        return str(binary)

    def _run(self, name: str, *arguments: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            [self._binary(name), *arguments],
            capture_output=True,
            text=True,
            timeout=35,
        )
        if check and result.returncode:
            detail = (result.stderr or result.stdout).strip()[-1800:]
            raise RuntimeError(f"{name} failed ({result.returncode}): {detail}")
        return result

    def start(self) -> "LocalPostgres":
        if self._lease is not None:
            return self
        from fasteners import InterProcessLock

        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        lease = InterProcessLock(str(self.directory / "runner.lock"))
        if not lease.acquire(blocking=False):
            raise RuntimeError("Another runner owns this local PostgreSQL directory; stop it or choose a separate --data-dir.")
        self._lease = lease
        try:
            return self._start_server()
        except BaseException:
            lease.release()
            self._lease = None
            raise

    def _start_server(self) -> "LocalPostgres":
        if self.config_path.exists():
            self._config = json.loads(self.config_path.read_text(encoding="utf-8"))
        else:
            if (self.data / "PG_VERSION").exists():
                raise RuntimeError("Existing PostgreSQL data has no local connection record; refusing to reinitialize it.")
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
                listener.bind(("127.0.0.1", 0))
                port = listener.getsockname()[1]
            self._config = {
                "version": 1,
                "port": port,
                "user": "rift_oracle",
                "password": secrets.token_urlsafe(32),
            }
            descriptor = os.open(self.config_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, "w", encoding="utf-8") as destination:
                json.dump(self._config, destination)

        if not (self.data / "PG_VERSION").exists():
            password_file = self.directory / "initial-password"
            descriptor = os.open(password_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            try:
                with os.fdopen(descriptor, "w", encoding="utf-8") as destination:
                    destination.write(str(self._config["password"]) + "\n")
                self._run(
                    "initdb", "-D", str(self.data), "--encoding=UTF8", "--no-locale",
                    "--auth-host=scram-sha-256", "--auth-local=scram-sha-256",
                    "--username=" + str(self._config["user"]), "--pwfile=" + str(password_file),
                )
            except RuntimeError as error:
                raise RuntimeError(
                    "PostgreSQL initialization failed. Existing local files were preserved; "
                    "inspect the data directory or start with a new --data-dir. " + str(error)
                ) from error
            finally:
                password_file.unlink(missing_ok=True)

        status = self._run("pg_ctl", "-D", str(self.data), "status", check=False)
        if status.returncode != 0:
            options = (
                f"-h 127.0.0.1 -p {int(self._config['port'])} "
                "-c unix_socket_directories='' -c max_connections=40"
            )
            self._run(
                "pg_ctl", "-D", str(self.data), "-l", str(self.log_path),
                "-o", options, "-w", "-t", "20", "start",
            )
            self._owned_process = True
        return self

    def get_uri(self) -> str:
        if self._config is None:
            raise RuntimeError("Start the local PostgreSQL server before requesting its connection URI.")
        user = quote(str(self._config["user"]), safe="")
        password = quote(str(self._config["password"]), safe="")
        return f"postgresql://{user}:{password}@127.0.0.1:{int(self._config['port'])}/postgres"

    def cleanup(self) -> None:
        try:
            if self._owned_process:
                self._run("pg_ctl", "-D", str(self.data), "-m", "fast", "-w", "-t", "20", "stop")
                self._owned_process = False
        finally:
            if self._lease is not None:
                self._lease.release()
                self._lease = None

    def __enter__(self) -> "LocalPostgres":
        return self.start()

    def __exit__(self, *_: object) -> None:
        self.cleanup()
