"""Acquisition checks use fictional bytes and mocked network responses only."""

import hashlib
import io
import json
from pathlib import Path

import pytest

from rift_oracle.adapters.grid import acquire
from scripts.fetch_grid_sample import main

COMMIT = "a" * 40
PAYLOADS = {"LICENSE.md": b"Fictional test license.\n", "lol/fictional.jsonl.zst": b"fictional compressed bytes"}


def item(path, payload):
    return {"path": path, "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest(),
            "git_blob_sha": hashlib.sha1(f"blob {len(payload)}\0".encode() + payload, usedforsecurity=False).hexdigest()}


@pytest.fixture
def sample(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    manifest = project / "sample.json"
    value = {"schema_version": "1.0", "repository": acquire.REPOSITORY, "source_commit": COMMIT,
             "files": [item(path, payload) for path, payload in PAYLOADS.items()]}
    manifest.write_text(json.dumps(value), encoding="utf-8")
    return project, manifest, tmp_path / "source"


class Response(io.BytesIO):
    def __init__(self, payload, url):
        super().__init__(payload)
        self.url = url

    def geturl(self):
        return self.url

    def getcode(self):
        return 200


def mock_network(monkeypatch, payloads=PAYLOADS):
    urls = []

    def open_response(url):
        prefix = f"https://raw.githubusercontent.com/{acquire.REPOSITORY}/{COMMIT}/"
        assert url.startswith(prefix)
        urls.append(url)
        return Response(payloads[url[len(prefix):]], url)

    monkeypatch.setattr(acquire, "_open_pinned", open_response)
    return urls


def test_verified_atomic_acquisition_and_matching_reuse(sample, monkeypatch):
    project, manifest, destination = sample
    urls = mock_network(monkeypatch)
    result = acquire.acquire_sample(destination, manifest, project_root=project)
    assert result["downloaded_n"] == 2 and result["reused_n"] == 0
    assert urls[0].endswith("/LICENSE.md")
    for path, payload in PAYLOADS.items():
        assert (destination / path).read_bytes() == payload
    before = json.loads((destination / acquire.ACQUISITION_FILE).read_text())
    assert before["status"] == "COMPLETE" and before["source_commit"] == COMMIT
    assert not list(destination.rglob("*.part"))
    urls.clear()
    reused = acquire.acquire_sample(destination, manifest, project_root=project)
    assert reused["downloaded_n"] == 0 and reused["reused_n"] == 2 and urls == []
    after = json.loads((destination / acquire.ACQUISITION_FILE).read_text())
    assert [entry["acquired_at"] for entry in before["files"]] == [entry["acquired_at"] for entry in after["files"]]


@pytest.mark.parametrize("bad_payload", [b"short", b"x" * 100, b"wrong bytes of same length"])
def test_failed_download_never_publishes_partial_or_bad_file(sample, monkeypatch, bad_payload):
    project, manifest, destination = sample
    payloads = dict(PAYLOADS, **{"lol/fictional.jsonl.zst": bad_payload})
    mock_network(monkeypatch, payloads)
    with pytest.raises(acquire.AcquisitionError, match="DOWNLOAD_INTEGRITY_MISMATCH"):
        acquire.acquire_sample(destination, manifest, project_root=project)
    assert not (destination / "lol/fictional.jsonl.zst").exists()
    assert (destination / "LICENSE.md").read_bytes() == PAYLOADS["LICENSE.md"]
    assert not list(destination.rglob("*.part"))
    record = json.loads((destination / acquire.ACQUISITION_FILE).read_text())
    assert record["status"] == "INCOMPLETE"
    assert record["source_commit"] == COMMIT


@pytest.mark.parametrize(("hash_field", "length"), [("git_blob_sha", 40), ("sha256", 64)])
def test_both_hashes_are_verified_independently(sample, monkeypatch, hash_field, length):
    project, manifest, destination = sample
    value = json.loads(manifest.read_text())
    value["files"][1][hash_field] = "b" * length
    manifest.write_text(json.dumps(value))
    mock_network(monkeypatch)
    with pytest.raises(acquire.AcquisitionError, match="DOWNLOAD_INTEGRITY_MISMATCH"):
        acquire.acquire_sample(destination, manifest, project_root=project)
    assert not (destination / "lol/fictional.jsonl.zst").exists()


def test_existing_mismatch_refuses_overwrite_before_any_network(sample, monkeypatch):
    project, manifest, destination = sample
    (destination / "lol").mkdir(parents=True)
    target = destination / "lol/fictional.jsonl.zst"
    target.write_bytes(b"existing user content")
    urls = mock_network(monkeypatch)
    with pytest.raises(acquire.AcquisitionError, match="EXISTING_FILE_MISMATCH"):
        acquire.acquire_sample(destination, manifest, project_root=project)
    assert target.read_bytes() == b"existing user content" and urls == []
    assert not (destination / acquire.ACQUISITION_FILE).exists()


def test_existing_acquisition_commit_is_not_relabelled(sample, monkeypatch):
    project, manifest, destination = sample
    destination.mkdir()
    record = destination / acquire.ACQUISITION_FILE
    original = json.dumps({"source_repository": acquire.REPOSITORY, "source_commit": "b" * 40, "files": []})
    record.write_text(original)
    urls = mock_network(monkeypatch)
    with pytest.raises(acquire.AcquisitionError, match="ACQUISITION_SOURCE_MISMATCH"):
        acquire.acquire_sample(destination, manifest, project_root=project)
    assert record.read_text() == original and urls == []


@pytest.mark.parametrize("path", ["../escape", "/absolute", "a/../escape", "a//file", "a\\file", "a?query", "a#fragment"])
def test_manifest_traversal_or_url_control_is_rejected(sample, monkeypatch, path):
    project, manifest, destination = sample
    value = json.loads(manifest.read_text())
    value["files"][1]["path"] = path
    manifest.write_text(json.dumps(value))
    urls = mock_network(monkeypatch)
    with pytest.raises(acquire.AcquisitionError, match="MANIFEST_PATH_INVALID"):
        acquire.acquire_sample(destination, manifest, project_root=project)
    assert urls == [] and not destination.exists()


def test_output_inside_project_and_symlink_escape_are_rejected(sample, monkeypatch, tmp_path):
    project, manifest, destination = sample
    urls = mock_network(monkeypatch)
    with pytest.raises(acquire.AcquisitionError, match="DESTINATION_INSIDE_PROJECT"):
        acquire.acquire_sample(project / "raw", manifest, project_root=project)
    with pytest.raises(acquire.AcquisitionError, match="DESTINATION_INSIDE_PROJECT"):
        acquire.acquire_sample(project.parent, manifest, project_root=project)
    destination.mkdir()
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    (destination / "lol").symlink_to(outside, target_is_directory=True)
    with pytest.raises(acquire.AcquisitionError, match="DESTINATION_SYMLINK"):
        acquire.acquire_sample(destination, manifest, project_root=project)
    assert list(outside.iterdir()) == [] and urls == []


def test_network_interruption_cleans_temporary_file_and_records_failure(sample, monkeypatch):
    project, manifest, destination = sample

    class InterruptedResponse(Response):
        def read(self, size=-1):
            if self.tell():
                raise OSError("private network diagnostic should not escape")
            return super().read(3)

    monkeypatch.setattr(acquire, "_open_pinned", lambda url: InterruptedResponse(b"partial data", url))
    with pytest.raises(acquire.AcquisitionError) as caught:
        acquire.acquire_sample(destination, manifest, project_root=project)
    assert caught.value.code == "DOWNLOAD_FAILED"
    assert "private" not in str(caught.value)
    assert not (destination / "LICENSE.md").exists()
    assert not list(destination.rglob("*.part"))
    assert json.loads((destination / acquire.ACQUISITION_FILE).read_text())["status"] == "INCOMPLETE"


def test_redirected_response_is_not_accepted(sample, monkeypatch):
    project, manifest, destination = sample
    monkeypatch.setattr(acquire, "_open_pinned", lambda url: Response(PAYLOADS["LICENSE.md"], "https://example.invalid/other"))
    with pytest.raises(acquire.AcquisitionError, match="DOWNLOAD_SOURCE_MISMATCH"):
        acquire.acquire_sample(destination, manifest, project_root=project)
    assert not (destination / "LICENSE.md").exists()


def test_cli_emits_safe_error_for_missing_manifest(sample, capsys):
    project, _, destination = sample
    assert main(["--manifest", str(project / "missing.json"), "--destination", str(destination)]) == 2
    result = json.loads(capsys.readouterr().out)
    assert result == {"status": "FAILED", "code": "JSON_READ_FAILED"}
