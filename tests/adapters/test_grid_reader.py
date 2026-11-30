"""Fictional source records only; no official payload fixtures are stored here."""

import hashlib
import json
from dataclasses import FrozenInstanceError
from datetime import datetime

import pytest
import zstandard

from rift_oracle.adapters.grid import GridArchiveReader, GridReadError, ReaderLimits


COMMIT = "a" * 40
SOURCE_PATH = "data/lol/fictional-series.jsonl.zst"


def archive(tmp_path, expanded: bytes, *, content_size=True, checksum=True):
    compressed = zstandard.ZstdCompressor(
        write_content_size=content_size, write_checksum=checksum
    ).compress(expanded)
    path = tmp_path / "fictional.jsonl.zst"
    path.write_bytes(compressed)
    return path, compressed


def reader(path, **kwargs):
    return GridArchiveReader(path, COMMIT, SOURCE_PATH, **kwargs)


def digest(value):
    return "sha256:" + hashlib.sha256(value).hexdigest()


def test_preserves_source_values_immutable_lineage_and_exact_hashes(tmp_path):
    records = [
        {"id": "fictional-1", "seriesId": "fictional", "sequenceNumber": 4,
         "occurredAt": "2020-01-01T00:00:00.123456789Z", "events": [{"extra": [True, None, 2.5]}]},
        {"id": "fictional-2", "sequenceNumber": 0, "unknownField": {"value": "kept"}},
    ]
    lines = [json.dumps(record, separators=(",", ":")).encode() for record in records]
    expanded = lines[0] + b"\r\n" + lines[1]
    path, compressed = archive(tmp_path, expanded)
    source = reader(path)
    initial_stats = source.stats
    envelopes = list(source.iter_envelopes())

    assert [envelope.to_dict() for envelope in envelopes] == records
    assert [envelope.line_number for envelope in envelopes] == [1, 2]
    assert [envelope.raw_sha256 for envelope in envelopes] == list(map(digest, lines))
    assert all(envelope.source_commit == COMMIT and envelope.source_path == SOURCE_PATH for envelope in envelopes)
    assert datetime.fromisoformat(envelopes[0].imported_at).utcoffset().total_seconds() == 0
    assert envelopes[0].imported_at == envelopes[1].imported_at
    with pytest.raises(FrozenInstanceError):
        envelopes[0].line_number = 2
    with pytest.raises(TypeError):
        envelopes[0].data["id"] = "changed"
    with pytest.raises(TypeError):
        envelopes[0].data["events"][0]["extra"][0] = False
    copied = envelopes[0].to_dict()
    copied["events"][0]["extra"][0] = False
    assert envelopes[0].data["events"][0]["extra"][0] is True
    assert initial_stats.stop_reason == "NOT_STARTED"
    assert source.stats.completed and source.stats.stop_reason == "COMPLETE"
    assert source.stats.compressed_sha256 == digest(compressed)
    assert source.stats.expanded_sha256 == digest(expanded)
    assert source.stats.compressed_bytes == len(compressed)
    assert source.stats.expanded_bytes == len(expanded)
    assert source.stats.lines_seen == source.stats.envelopes_yielded == 2


@pytest.mark.parametrize(("bad_record", "code"), [
    (b'{"secret-marker":{"a":1,"a":2}}', "JSON_DUPLICATE_KEY"),
    (b'{"secret-marker":NaN}', "JSON_NONFINITE_NUMBER"),
    (b'{"secret-marker":Infinity}', "JSON_NONFINITE_NUMBER"),
    (b'{"secret-marker":-Infinity}', "JSON_NONFINITE_NUMBER"),
    (b'{"secret-marker":1e9999}', "JSON_NONFINITE_NUMBER"),
    (b'{"secret-marker":}', "JSON_INVALID"),
    (b'{"secret-marker":"\xff"}', "JSON_INVALID_UTF8"),
    (b'["secret-marker"]', "JSON_OBJECT_REQUIRED"),
    (b" \t", "JSON_EMPTY_LINE"),
])
def test_bad_record_fails_with_safe_location_and_incomplete_stats(tmp_path, bad_record, code):
    path, _ = archive(tmp_path, b'{"id":"fictional-valid"}\n' + bad_record + b"\n")
    source = reader(path)
    iterator = source.iter_envelopes()
    assert next(iterator).data["id"] == "fictional-valid"
    with pytest.raises(GridReadError) as caught:
        next(iterator)
    assert caught.value.code == code
    assert caught.value.line_number == 2
    assert "secret-marker" not in str(caught.value)
    assert str(tmp_path) not in str(caught.value)
    assert source.stats.stop_reason == code
    assert source.stats.error_line_number == 2
    assert source.stats.envelopes_yielded == 1
    assert source.stats.lines_seen == 2
    assert not source.stats.completed
    assert source.stats.expanded_sha256 is None


def test_compressed_guard_reports_only_measured_bytes(tmp_path):
    path, compressed = archive(tmp_path, b'{"fictional":true}\n')
    cap = len(compressed) - 1
    source = reader(path, limits=ReaderLimits(max_compressed_bytes=cap))
    with pytest.raises(GridReadError, match="COMPRESSED_BYTES_LIMIT"):
        list(source.iter_envelopes())
    assert source.stats.compressed_bytes == cap + 1
    assert source.stats.compressed_sha256 is None
    assert source.stats.expanded_bytes == 0
    assert not source.stats.completed


def test_expanded_guard_limits_decode_and_preserves_completed_prefix(tmp_path):
    prefix = b'{"fictional":1}\n'
    path, compressed = archive(tmp_path, prefix + b'{"fictional":2}\n')
    source = reader(path, limits=ReaderLimits(max_expanded_bytes=len(prefix)))
    iterator = source.iter_envelopes()
    assert next(iterator).data["fictional"] == 1
    with pytest.raises(GridReadError, match="EXPANDED_BYTES_LIMIT"):
        list(iterator)
    assert source.stats.expanded_bytes == len(prefix) + 1
    assert source.stats.compressed_sha256 == digest(compressed)
    assert source.stats.expanded_sha256 is None
    assert source.stats.envelopes_yielded == 1
    assert not source.stats.completed


@pytest.mark.parametrize("ending", [b"\n", b"\r\n", b""])
def test_exact_line_and_expanded_limits_accept_all_supported_line_endings(tmp_path, ending):
    raw = b'{"fictional":true}'
    path, _ = archive(tmp_path, raw + ending)
    source = reader(path, limits=ReaderLimits(max_line_bytes=len(raw), max_expanded_bytes=len(raw + ending)))
    assert list(source.iter_envelopes())[0].raw_sha256 == digest(raw)
    assert source.stats.completed


@pytest.mark.parametrize("ending", [b"\n", b"\r\n", b""])
def test_oversized_line_is_rejected_before_json_admission(tmp_path, ending):
    path, _ = archive(tmp_path, b'{"fictional":"' + b"x" * 1000 + b'"}' + ending)
    source = reader(path, limits=ReaderLimits(max_line_bytes=32))
    with pytest.raises(GridReadError, match="LINE_BYTES_LIMIT") as caught:
        list(source.iter_envelopes())
    assert caught.value.line_number == 1
    assert source.stats.expanded_bytes <= 34
    assert source.stats.lines_seen == 1
    assert source.stats.envelopes_yielded == 0


@pytest.mark.parametrize("content_size", [True, False])
@pytest.mark.parametrize("cut", [1, 5, 10])
def test_truncated_frames_never_report_complete(tmp_path, content_size, cut):
    path, compressed = archive(tmp_path, b'{"fictional":true}\n', content_size=content_size)
    path.write_bytes(compressed[:-cut])
    source = reader(path)
    with pytest.raises(GridReadError) as caught:
        list(source.iter_envelopes())
    assert caught.value.code in {"ZSTD_TRUNCATED_FRAME", "ZSTD_INVALID_HEADER"}
    assert source.stats.compressed_sha256 == digest(compressed[:-cut])
    assert source.stats.envelopes_yielded == 0
    assert not source.stats.completed


def test_concatenated_frames_and_skippable_metadata_preserve_record_stream(tmp_path):
    first = zstandard.ZstdCompressor(write_content_size=False).compress(b'{"fictional":1}\n')
    second = zstandard.ZstdCompressor().compress(b'{"fictional":2}\n')
    metadata = b"fictional metadata"
    skippable = (0x184D2A50).to_bytes(4, "little") + len(metadata).to_bytes(4, "little") + metadata
    path = tmp_path / "concatenated.jsonl.zst"
    path.write_bytes(first + skippable + second)
    source = reader(path)
    assert [envelope.data["fictional"] for envelope in source.iter_envelopes()] == [1, 2]
    assert source.stats.completed
    path.write_bytes(first + second[:-1])
    truncated = reader(path)
    with pytest.raises(GridReadError, match="ZSTD_TRUNCATED_FRAME"):
        list(truncated.iter_envelopes())
    assert truncated.stats.envelopes_yielded == 0


def test_checksum_corruption_and_trailing_garbage_are_not_complete(tmp_path):
    path, compressed = archive(tmp_path, b'{"fictional":true}\n')
    damaged = bytearray(compressed)
    damaged[-1] ^= 0x01
    path.write_bytes(damaged)
    source = reader(path)
    with pytest.raises(GridReadError, match="ZSTD_DECOMPRESSION_ERROR"):
        list(source.iter_envelopes())
    assert not source.stats.completed
    path.write_bytes(compressed + b"garbage")
    with pytest.raises(GridReadError, match="ZSTD_INVALID_FRAME"):
        list(reader(path).iter_envelopes())


def test_decoder_window_is_bounded_separately_from_output(tmp_path):
    path, _ = archive(tmp_path, b'{"fictional":"' + b"x" * 4096 + b'"}\n')
    source = reader(path, limits=ReaderLimits(max_window_bytes=1024))
    with pytest.raises(GridReadError, match="ZSTD_WINDOW_LIMIT"):
        list(source.iter_envelopes())
    assert source.stats.expanded_bytes == 0


def test_normal_megabyte_decoder_window_uses_byte_units(tmp_path):
    expanded = b'{"fictional":"' + b"x" * 1024**2 + b'"}\n'
    path, _ = archive(tmp_path, expanded)
    source = reader(path)
    assert len(list(source.iter_envelopes())[0].data["fictional"]) == 1024**2
    assert source.stats.completed and source.stats.expanded_bytes == len(expanded)


def test_empty_frame_is_a_complete_empty_scope_but_empty_archive_is_invalid(tmp_path):
    path, _ = archive(tmp_path, b"")
    source = reader(path)
    assert list(source.iter_envelopes()) == []
    assert source.stats.completed and source.stats.expanded_sha256 == digest(b"")
    path.write_bytes(b"")
    with pytest.raises(GridReadError, match="ZSTD_EMPTY_ARCHIVE"):
        list(reader(path).iter_envelopes())


def test_early_close_and_reuse_do_not_claim_completion(tmp_path):
    path, _ = archive(tmp_path, b'{"fictional":1}\n{"fictional":2}\n')
    source = reader(path)
    iterator = source.iter_envelopes()
    next(iterator)
    iterator.close()
    assert source.stats.stop_reason == "CONSUMER_STOPPED"
    assert source.stats.envelopes_yielded == 1
    assert not source.stats.completed
    with pytest.raises(GridReadError, match="READER_ALREADY_USED"):
        source.iter_envelopes()
    assert source.stats.stop_reason == "CONSUMER_STOPPED"


def test_source_replacement_after_first_yield_cannot_change_copied_evidence(tmp_path):
    path, compressed = archive(tmp_path, b'{"fictional":1}\n{"fictional":2}\n')
    source = reader(path)
    iterator = source.iter_envelopes()
    next(iterator)
    path.write_bytes(b"replacement")
    assert [record.data["fictional"] for record in iterator] == [2]
    assert source.stats.compressed_sha256 == digest(compressed)
    assert source.stats.completed


@pytest.mark.parametrize("source_path", ["", ".", "../escape", "/absolute", "a/../b", "a//b", "a\\b", "a\nb"])
def test_provenance_path_is_explicit_and_normalized(tmp_path, source_path):
    with pytest.raises(ValueError, match="source_path"):
        GridArchiveReader(tmp_path / "unused", COMMIT, source_path)


@pytest.mark.parametrize("limit", [0, -1, True, 1.5, "20"])
def test_limits_reject_nonpositive_and_coerced_values(limit):
    with pytest.raises(ValueError, match="positive integer"):
        ReaderLimits(max_line_bytes=limit)


def test_missing_source_errors_do_not_expose_local_paths(tmp_path):
    source = reader(tmp_path / "private-name-do-not-expose")
    with pytest.raises(GridReadError) as caught:
        list(source.iter_envelopes())
    assert caught.value.code == "SOURCE_IO_ERROR"
    assert "private-name" not in str(caught.value)
    assert source.stats.stop_reason == "SOURCE_IO_ERROR"
