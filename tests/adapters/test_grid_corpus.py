"""Full-corpus checkpoints and archive reads use independent fictional inputs."""

import hashlib
import json
import subprocess
import sys

import pytest
import zstandard

from rift_oracle.adapters.grid import acquire
from scripts import process_grid_corpus as corpus


def blob(path, payload):
    return {
        "path": path, "bytes": len(payload),
        "git_blob_sha": hashlib.sha1(f"blob {len(payload)}\0".encode() + payload, usedforsecurity=False).hexdigest(),
    }


def test_new_blob_records_sha_and_existing_sha_is_checked(tmp_path):
    payload = b"fictional data"
    target = tmp_path / "fixture"
    target.write_bytes(payload)
    item = blob(target.name, payload)
    digest = hashlib.sha256(payload).hexdigest()
    assert acquire.verified_sha256(target, item) == digest
    assert acquire.verified_sha256(target, item | {"sha256": "a" * 64}) is None
    target.write_bytes(b"fictional dAta")
    assert acquire.verified_sha256(target, item) is None


def test_restart_and_truncation_have_distinct_archive_and_session_statuses(tmp_path):
    source = "lol/events_123_grid.jsonl.zst"
    events = [
        {"type": "grid-started-feed"},
        {"type": "grid-ended-feed", "seriesState": {"valid": True}},
        {"type": "grid-started-feed"},
        {"type": "grid-ended-feed", "seriesState": {"valid": False}},
    ]
    data = b"\n".join(json.dumps({"seriesId": "123", "events": [event]}).encode() for event in events)
    archive = tmp_path / "archive.zst"
    payload = zstandard.ZstdCompressor().compress(data)
    archive.write_bytes(payload)
    record = corpus.inspect_archive(archive, source, hashlib.sha256(payload).hexdigest())
    assert record["status"] == "COMPLETE_WITH_EXCLUDED_SESSIONS"
    assert record["reader"]["completed"]
    assert [session["status"] for session in record["sessions"]] == ["VALID_ENDED", "INVALID"]

    archive.write_bytes(payload[:-1])
    digest = hashlib.sha256(payload[:-1]).hexdigest()
    truncated = corpus.inspect_archive(archive, source, digest)
    assert truncated["reader"]["stop_reason"] == "ZSTD_TRUNCATED_FRAME"
    assert truncated["status"] == "READ_FAILED"
    with pytest.raises(acquire.AcquisitionError, match="SOURCE_CHANGED_DURING_PROCESSING"):
        corpus.inspect_archive(archive, source, "a" * 64)


def test_preflight_uses_map_clock_and_winner_from_separate_source_observations(tmp_path):
    name = "lol/events_123_grid.jsonl.zst"
    path = tmp_path / "archive.zst"
    observations = [
        {"type": "grid-started-feed"},
        {"type": "fixture-state", "seriesState": {"games": [{"id": "9", "clock": {"currentSeconds": 12}}]}},
        {"type": "grid-ended-feed", "seriesState": {"valid": True, "games": [
            {"id": "9", "started": True, "finished": True, "teams": [{"id": "4", "won": True}, {"id": "5", "won": False}]},
            {"id": "10", "started": True, "finished": True, "teams": [{"id": "4", "won": True}]},
        ]}},
    ]
    raw = b"\n".join(json.dumps({"seriesId": "123", "events": [event]}).encode() for event in observations)
    payload = zstandard.ZstdCompressor().compress(raw)
    path.write_bytes(payload)
    result = corpus.inspect_archive(path, name, hashlib.sha256(payload).hexdigest())
    session = result["sessions"][0]
    assert session["maps_with_clock"] == ["9"]
    assert session["winner_observations"] == {"9": "4"}


def test_resumed_processing_rechecks_bytes_before_reusing_checkpoint(tmp_path):
    name = "lol/events_123_grid.jsonl.zst"
    event = {"seriesId": "123", "events": [{"type": "grid-started-feed"}]}
    payload = zstandard.ZstdCompressor().compress(json.dumps(event).encode())
    target = tmp_path / name
    target.parent.mkdir()
    target.write_bytes(payload)
    directory = tmp_path / "checkpoints"
    (directory / "integrity").mkdir(parents=True)
    (directory / "series").mkdir()
    item = blob(name, payload)
    record, reused = corpus.process_one(tmp_path, item, directory, "processor-v1")
    assert not reused and record["reader"]["completed"]
    assert corpus.process_one(tmp_path, item, directory, "processor-v1") == (record, True)
    assert not corpus.process_one(tmp_path, item, directory, "processor-v2")[1]
    target.write_bytes(payload[:-1] + bytes([payload[-1] ^ 1]))
    with pytest.raises(acquire.AcquisitionError, match="EXISTING_FILE_MISMATCH"):
        corpus.process_one(tmp_path, item, directory, "processor-v2")


def test_interrupted_process_resumes_at_verified_archive_boundary(tmp_path):
    directory = tmp_path / "receipts"
    (directory / "integrity").mkdir(parents=True)
    (directory / "series").mkdir()
    (tmp_path / "lol").mkdir()
    items = []
    for series in ("123", "124"):
        name = f"lol/events_{series}_grid.jsonl.zst"
        event = {"seriesId": series, "events": [{"type": "grid-started-feed"}]}
        payload = zstandard.ZstdCompressor().compress(json.dumps(event).encode())
        (tmp_path / name).write_bytes(payload)
        items.append(blob(name, payload))
    command = [
        sys.executable, "-c",
        """import json, sys
from pathlib import Path
from scripts.process_grid_corpus import process_one

result, reused = process_one(Path(sys.argv[1]), json.loads(sys.argv[2]), Path(sys.argv[3]), "fictional")
print(json.dumps([reused, result["reader"]["completed"]]), flush=True)
if len(sys.argv) > 4:
    sys.stdin.read()
""",
    ]
    def arguments(item):
        return [*command, str(tmp_path), json.dumps(item), str(directory)]

    with subprocess.Popen([*arguments(items[0]), "pause"], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as worker:
        try:
            assert json.loads(worker.stdout.readline()) == [False, True]
            assert not (directory / "series" / "124.json").exists()
        finally:
            worker.terminate()
            worker.wait(timeout=10)
    assert json.loads(subprocess.check_output(arguments(items[0]), timeout=10)) == [True, True]
    assert json.loads(subprocess.check_output(arguments(items[1]), timeout=10)) == [False, True]
