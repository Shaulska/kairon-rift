"""Run the coach browser scenario on a private loopback database and fictional archive."""
from __future__ import annotations

import os
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep

ROOT = Path(__file__).resolve().parents[1]


def make_archive(path: Path) -> None:
    # Exercise the same public draft parser as the HTTP integration tests.
    sys.path[:0] = [str(ROOT), str(ROOT / "backend"), str(ROOT / "contracts/python")]
    from tests.adapters.test_leaguepedia_scouting import build_archive, cargo_rows

    rows = cargo_rows([("Rumble", "Jayce", "Gnar") for _ in range(12)])
    # Illustrative legal names for the first game. No match or player record is real.
    for i, row in enumerate(rows[::3]):
        for slot, choices in enumerate((
            ("Vi", "Maokai", "Viego"), ("Azir", "Ahri", "Taliyah"),
            ("Jinx", "Ezreal", "Ashe"), ("Braum", "Nautilus", "Leona"),
        ), 2):
            row[f"Team1Pick{slot}"] = choices[(i + slot) % 3]
        for slot, champion in enumerate(("Aurora", "Nocturne", "Kalista", "Gwen", "Karma"), 1):
            row[f"Team1Ban{slot}"] = champion
    build_archive(path, rows)


def main() -> None:
    env = {key: value for key, value in os.environ.items() if not key.startswith(("RIFT_", "KAIRON_"))}
    if "RIFT_BROWSER_EXECUTABLE" in os.environ:
        env["RIFT_BROWSER_EXECUTABLE"] = os.environ["RIFT_BROWSER_EXECUTABLE"]
    with TemporaryDirectory(prefix="kairon-coach-") as directory:
        root = Path(directory)
        archive = root / "test.sqlite"
        make_archive(archive)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = str(probe.getsockname()[1])
        with (root / "server.log").open("w") as log:
            server = subprocess.Popen(
                [sys.executable, "scripts/dev.py", "--port", port, "--data-dir", str(root / "pg"),
                 "--scouting-db", str(archive)],
                cwd=ROOT, env=env, stdout=log, stderr=log,
            )
            try:
                deadline = monotonic() + 45
                while f"Uvicorn running on http://127.0.0.1:{port}" not in (root / "server.log").read_text():
                    if server.poll() is not None or monotonic() > deadline:
                        raise RuntimeError((root / "server.log").read_text()[-1000:])
                    sleep(0.1)
                subprocess.run(
                    ["node", "scripts/check_coach_experience.mjs"], cwd=ROOT, check=True, timeout=120,
                    env={**env, "KAIRON_TEST_PORT": port, "KAIRON_TEST_ARCHIVE": "1"},
                )
            finally:
                if server.poll() is None:
                    server.terminate()
                server.wait(timeout=30)


if __name__ == "__main__":
    main()
