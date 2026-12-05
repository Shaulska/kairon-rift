"""Acquire a small, hash-pinned GRID sample outside the application checkout."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any, BinaryIO
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

REPOSITORY = "cloud9esports/stl-hackathon-2026-grid-starter"
ACQUISITION_FILE = "RIFT_ACQUISITION.json"
_CHUNK = 64 * 1024
_MAX_FILE_BYTES = 8 * 1024**2
_MAX_TOTAL_BYTES = 64 * 1024**2
_MAX_JSON_BYTES = 256 * 1024


class AcquisitionError(ValueError):
    """A safe error code without network responses, credentials, or payloads."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(f"GRID sample acquisition failed: {code}")


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise AcquisitionError("INVALID_JSON")
        result[key] = value
    return result


def _reject_constant(_):
    raise AcquisitionError("INVALID_JSON")


def _read_json(path: Path) -> tuple[dict[str, Any], bytes]:
    try:
        with path.open("rb") as stream:
            raw = stream.read(_MAX_JSON_BYTES + 1)
        if len(raw) > _MAX_JSON_BYTES:
            raise AcquisitionError("JSON_BYTES_LIMIT")
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object, parse_constant=_reject_constant)
    except AcquisitionError:
        raise
    except (OSError, UnicodeError, ValueError, RecursionError):
        raise AcquisitionError("JSON_READ_FAILED") from None
    if not isinstance(value, dict):
        raise AcquisitionError("INVALID_JSON")
    return value, raw


def _valid_source_path(value: Any) -> bool:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", value):
        return False
    path = PurePosixPath(value)
    return not path.is_absolute() and ".." not in path.parts and path.as_posix() == value


def _manifest(path: Path) -> tuple[dict[str, Any], str]:
    value, raw = _read_json(path)
    if value.get("schema_version") != "1.0" or value.get("repository") != REPOSITORY:
        raise AcquisitionError("MANIFEST_SOURCE_INVALID")
    if not isinstance(value.get("source_commit"), str) or not re.fullmatch(r"[0-9a-f]{40}", value["source_commit"]):
        raise AcquisitionError("MANIFEST_COMMIT_INVALID")
    files = value.get("files")
    if not isinstance(files, list) or not 1 <= len(files) <= 64:
        raise AcquisitionError("MANIFEST_FILES_INVALID")
    paths = set()
    total = 0
    for item in files:
        if not isinstance(item, dict) or not _valid_source_path(item.get("path")):
            raise AcquisitionError("MANIFEST_PATH_INVALID")
        if item["path"] == ACQUISITION_FILE or item["path"] in paths:
            raise AcquisitionError("MANIFEST_PATH_CONFLICT")
        paths.add(item["path"])
        if type(item.get("bytes")) is not int or not 0 <= item["bytes"] <= _MAX_FILE_BYTES:
            raise AcquisitionError("MANIFEST_SIZE_INVALID")
        for name, length in (("git_blob_sha", 40), ("sha256", 64)):
            if not isinstance(item.get(name), str) or not re.fullmatch(rf"[0-9a-f]{{{length}}}", item[name]):
                raise AcquisitionError("MANIFEST_HASH_INVALID")
        total += item["bytes"]
    if total > _MAX_TOTAL_BYTES:
        raise AcquisitionError("MANIFEST_TOTAL_BYTES_LIMIT")
    if "LICENSE.md" not in paths:
        raise AcquisitionError("MANIFEST_LICENSE_REQUIRED")
    if any(str(parent) in paths for name in paths for parent in PurePosixPath(name).parents if str(parent) != "."):
        raise AcquisitionError("MANIFEST_PATH_CONFLICT")
    return value, "sha256:" + hashlib.sha256(raw).hexdigest()


def _external_destination(destination: Path, project_root: Path) -> Path:
    lexical = Path(os.path.abspath(destination.expanduser()))
    project_root = project_root.resolve()
    resolved = lexical.resolve()
    if lexical.is_relative_to(project_root) or resolved.is_relative_to(project_root) or project_root.is_relative_to(resolved):
        raise AcquisitionError("DESTINATION_INSIDE_PROJECT")
    if lexical.is_symlink():
        raise AcquisitionError("DESTINATION_SYMLINK")
    if resolved.exists() and not resolved.is_dir():
        raise AcquisitionError("DESTINATION_NOT_DIRECTORY")
    return resolved


def _target(destination: Path, relative: str) -> Path:
    current = destination
    parts = PurePosixPath(relative).parts
    for index, part in enumerate(parts):
        current = current / part
        if current.is_symlink():
            raise AcquisitionError("DESTINATION_SYMLINK")
        if index < len(parts) - 1 and current.exists() and not current.is_dir():
            raise AcquisitionError("DESTINATION_PATH_CONFLICT")
    if not current.resolve().is_relative_to(destination):
        raise AcquisitionError("DESTINATION_ESCAPE")
    return current


def _hash_stream(stream: BinaryIO, item: dict[str, Any], output: BinaryIO | None = None) -> str | None:
    size = 0
    sha256 = hashlib.sha256()
    git_blob = hashlib.sha1(f"blob {item['bytes']}\0".encode("ascii"), usedforsecurity=False)
    while True:
        chunk = stream.read(min(_CHUNK, item["bytes"] - size + 1))
        if not chunk:
            break
        size += len(chunk)
        if size > item["bytes"]:
            return None
        sha256.update(chunk)
        git_blob.update(chunk)
        if output is not None:
            output.write(chunk)
    digest = sha256.hexdigest()
    if size == item["bytes"] and git_blob.hexdigest() == item["git_blob_sha"] and item.get("sha256", digest) == digest:
        return digest
    return None


def verified_sha256(path: Path, item: dict[str, Any]) -> str | None:
    if not path.is_file() or path.is_symlink():
        return None
    if path.stat().st_size != item["bytes"]:
        return None
    with path.open("rb") as stream:
        return _hash_stream(stream, item)


class _NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise AcquisitionError("REDIRECT_NOT_ALLOWED")


def _open_pinned(url: str):
    request = Request(url, headers={"User-Agent": "Rift-Oracle-Sample-Acquisition/1.0", "Accept-Encoding": "identity"})
    return build_opener(_NoRedirects()).open(request, timeout=30)


def download_verified(destination: Path, item: dict[str, Any], commit: str) -> tuple[bool, str]:
    target = _target(destination, item["path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target = _target(destination, item["path"])
    temporary = None
    url = f"https://raw.githubusercontent.com/{REPOSITORY}/{commit}/{item['path']}"
    try:
        with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".rift-acquire-", suffix=".part", delete=False) as output:
            temporary = Path(output.name)
            with _open_pinned(url) as response:
                if response.geturl() != url or response.getcode() != 200:
                    raise AcquisitionError("DOWNLOAD_SOURCE_MISMATCH")
                digest = _hash_stream(response, item, output)
                if digest is None:
                    raise AcquisitionError("DOWNLOAD_INTEGRITY_MISMATCH")
            output.flush()
            os.fsync(output.fileno())
        target = _target(destination, item["path"])
        try:
            # An atomic hard link publishes verified bytes without overwriting
            # a file created by another process while the download was running.
            os.link(temporary, target)
        except FileExistsError:
            if verified_sha256(target, item | {"sha256": digest}) is None:
                raise AcquisitionError("EXISTING_FILE_MISMATCH") from None
            return False, digest
        return True, digest
    except (OSError, URLError):
        raise AcquisitionError("DOWNLOAD_FAILED") from None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _write_record(destination: Path, record: dict[str, Any]) -> None:
    target = _target(destination, ACQUISITION_FILE)
    temporary = None
    try:
        if target.exists():
            current, _ = _read_json(target)
            if current.get("source_commit") != record["source_commit"] or current.get("source_repository") != REPOSITORY:
                raise AcquisitionError("ACQUISITION_SOURCE_MISMATCH")
        with tempfile.NamedTemporaryFile(dir=destination, prefix=".rift-acquire-", suffix=".part", delete=False) as output:
            temporary = Path(output.name)
            output.write((json.dumps(record, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8"))
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, target)
    except OSError:
        raise AcquisitionError("ACQUISITION_RECORD_WRITE_FAILED") from None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def acquire_sample(destination: str | Path, manifest_path: str | Path, *, project_root: Path | None = None) -> dict[str, Any]:
    """Verify/reuse or download the manifest's files, preserving its license.

    The repository and commit are pinned in the local manifest, and each file is
    checked against size, Git blob SHA-1, and SHA-256. No credentials are used.
    Verified files survive a later failure; partial files do not. The acquisition
    record binds a partial destination to its commit and states its completion.
    """
    manifest, manifest_sha256 = _manifest(Path(manifest_path))
    project = project_root or Path(__file__).resolve().parents[4]
    destination = _external_destination(Path(destination), project)
    commit = manifest["source_commit"]
    try:
        destination.mkdir(parents=True, exist_ok=True)
        record_path = _target(destination, ACQUISITION_FILE)
        previous = {}
        if record_path.exists():
            previous, _ = _read_json(record_path)
            if previous.get("source_commit") != commit or previous.get("source_repository") != REPOSITORY:
                raise AcquisitionError("ACQUISITION_SOURCE_MISMATCH")
        if not isinstance(previous.get("files", []), list):
            raise AcquisitionError("ACQUISITION_RECORD_INVALID")
        previous_files = {
            item["path"]: item for item in previous.get("files", [])
            if isinstance(item, dict) and isinstance(item.get("path"), str)
        }
        files = sorted(manifest["files"], key=lambda item: (item["path"] != "LICENSE.md", item["path"]))
        entries = []
        now = datetime.now(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")
        for item in files:
            target = _target(destination, item["path"])
            old = previous_files.get(item["path"], {})
            if old and any(old.get(key) != item[key] for key in ("bytes", "git_blob_sha", "sha256")):
                raise AcquisitionError("ACQUISITION_METADATA_CONFLICT")
            exists = target.exists()
            if exists and verified_sha256(target, item) is None:
                raise AcquisitionError("EXISTING_FILE_MISMATCH")
            entry = {key: item[key] for key in ("path", "bytes", "git_blob_sha", "sha256")}
            entry["status"] = "REUSED" if exists else "PENDING"
            if exists:
                entry["verified_at"] = now
            if old.get("acquired_at") is not None:
                if not isinstance(old["acquired_at"], str):
                    raise AcquisitionError("ACQUISITION_RECORD_INVALID")
                entry["acquired_at"] = old["acquired_at"]
            entries.append(entry)
        record = {"schema_version": "1.0", "source_repository": REPOSITORY, "source_commit": commit,
                  "manifest_sha256": manifest_sha256, "status": "IN_PROGRESS", "files": entries}
        _write_record(destination, record)
        try:
            for entry in entries:
                if entry["status"] == "PENDING":
                    downloaded, _ = download_verified(destination, entry, commit)
                    checked_at = datetime.now(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")
                    entry["status"] = "DOWNLOADED" if downloaded else "REUSED"
                    entry["verified_at"] = checked_at
                    if downloaded:
                        entry["acquired_at"] = checked_at
                    _write_record(destination, record)
            record["status"] = "COMPLETE"
            _write_record(destination, record)
        except (AcquisitionError, OSError) as error:
            record["status"] = "INCOMPLETE"
            record["error_code"] = error.code if isinstance(error, AcquisitionError) else "DESTINATION_IO_FAILED"
            try:
                _write_record(destination, record)
            except AcquisitionError:
                pass
            if isinstance(error, OSError):
                raise AcquisitionError("DESTINATION_IO_FAILED") from None
            raise
    except OSError:
        raise AcquisitionError("DESTINATION_IO_FAILED") from None
    return {"status": "COMPLETE", "repository": REPOSITORY, "source_commit": commit,
            "manifest_sha256": manifest_sha256, "files_n": len(entries),
            "downloaded_n": sum(item["status"] == "DOWNLOADED" for item in entries),
            "reused_n": sum(item["status"] == "REUSED" for item in entries),
            "bytes_n": sum(item["bytes"] for item in entries)}
