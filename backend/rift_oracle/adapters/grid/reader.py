"""Bounded plain and Zstandard JSONL ingestion into immutable source evidence."""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from tempfile import SpooledTemporaryFile
from typing import Any, BinaryIO

import zstandard

from .envelopes import GridReadError, ReaderLimits, ReaderStats, StagedEnvelope, freeze_json

_CHUNK_BYTES = 64 * 1024
_SPOOL_MEMORY_BYTES = 1024**2
_ZSTD_MAGIC = 0xFD2FB528
_SKIPPABLE_MAGIC_MIN = 0x184D2A50
_SKIPPABLE_MAGIC_MAX = 0x184D2A5F


def _strict_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise GridReadError("JSON_DUPLICATE_KEY")
        result[key] = value
    return result


def _reject_constant(_: str) -> None:
    raise GridReadError("JSON_NONFINITE_NUMBER")


def _finite_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise GridReadError("JSON_NONFINITE_NUMBER")
    return number


def _parse_record(raw: bytes, line_number: int) -> dict[str, Any]:
    try:
        text = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise GridReadError("JSON_INVALID_UTF8", line_number) from None
    if not text.strip():
        raise GridReadError("JSON_EMPTY_LINE", line_number)
    try:
        value = json.loads(
            text,
            object_pairs_hook=_strict_object,
            parse_constant=_reject_constant,
            parse_float=_finite_float,
        )
    except GridReadError as exc:
        raise GridReadError(exc.code, line_number) from None
    except RecursionError:
        raise GridReadError("JSON_DEPTH_EXCEEDED", line_number) from None
    except (ValueError, OverflowError):
        raise GridReadError("JSON_INVALID", line_number) from None
    if not isinstance(value, dict):
        raise GridReadError("JSON_OBJECT_REQUIRED", line_number)
    return value


class GridArchiveReader:
    """Read one pinned source archive once, with an explicit completion boundary.

    The input is copied and hashed within the compressed-byte budget before
    parsing. A bounded temporary spool prevents source changes during iteration
    from changing the bytes behind a previously emitted record's lineage. It is
    closed on success, failure, or iterator close. Expanded content is streamed.

    Exhaust ``iter_envelopes()`` to establish completion. If stopping early,
    close the iterator (for example with ``contextlib.closing``); its statistics
    then report ``CONSUMER_STOPPED``. Merely yielding the last record does not
    establish completion until the caller requests the next item.
    """

    def __init__(
        self,
        path: str | Path,
        source_commit: str,
        source_path: str,
        limits: ReaderLimits | None = None,
    ) -> None:
        if not isinstance(source_commit, str) or not re.fullmatch(r"[0-9a-f]{40}", source_commit):
            raise ValueError("source_commit must be a full lowercase Git SHA-1")
        if not isinstance(source_path, str) or not source_path or "\\" in source_path:
            raise ValueError("source_path must be a normalized repository-relative POSIX path")
        logical_path = PurePosixPath(source_path)
        if (
            logical_path.is_absolute()
            or ".." in logical_path.parts
            or source_path == "."
            or logical_path.as_posix() != source_path
            or any(ord(character) < 32 for character in source_path)
        ):
            raise ValueError("source_path must be a normalized repository-relative POSIX path")
        if limits is not None and not isinstance(limits, ReaderLimits):
            raise TypeError("limits must be ReaderLimits")
        self.path = Path(path)
        self.source_commit = source_commit
        self.source_path = source_path
        self.limits = limits or ReaderLimits()
        self._stats = ReaderStats()
        self._used = False

    @property
    def stats(self) -> ReaderStats:
        """Return an immutable snapshot; fetch again to observe later progress."""
        return self._stats

    def iter_envelopes(self) -> Iterator[StagedEnvelope]:
        if self._used:
            raise GridReadError("READER_ALREADY_USED")
        self._used = True
        return self._iterate()

    def _iterate(self) -> Iterator[StagedEnvelope]:
        self._stats = replace(self._stats, stop_reason="READING")
        imported_at = datetime.now(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")
        try:
            with SpooledTemporaryFile(max_size=_SPOOL_MEMORY_BYTES, mode="w+b") as snapshot:
                self._copy_source(snapshot)
                with self._expanded_stream(snapshot) as stream:
                    for line_number, raw in self._iter_records(stream):
                        parsed = _parse_record(raw, line_number)
                        try:
                            frozen = freeze_json(parsed)
                        except RecursionError:
                            raise GridReadError("JSON_DEPTH_EXCEEDED", line_number) from None
                        envelope = StagedEnvelope(
                            source_commit=self.source_commit,
                            source_path=self.source_path,
                            line_number=line_number,
                            raw_sha256="sha256:" + hashlib.sha256(raw).hexdigest(),
                            imported_at=imported_at,
                            data=frozen,
                        )
                        self._stats = replace(
                            self._stats, envelopes_yielded=self._stats.envelopes_yielded + 1
                        )
                        yield envelope
            self._stats = replace(self._stats, completed=True, stop_reason="COMPLETE")
        except GridReadError as exc:
            self._stats = replace(self._stats, stop_reason=exc.code, error_line_number=exc.line_number)
            raise
        except zstandard.ZstdError:
            self._stats = replace(self._stats, stop_reason="ZSTD_DECOMPRESSION_ERROR")
            raise GridReadError("ZSTD_DECOMPRESSION_ERROR") from None
        except OSError:
            self._stats = replace(self._stats, stop_reason="SOURCE_IO_ERROR")
            raise GridReadError("SOURCE_IO_ERROR") from None
        finally:
            if self._stats.stop_reason == "READING":
                self._stats = replace(self._stats, stop_reason="CONSUMER_STOPPED")

    @contextmanager
    def _expanded_stream(self, snapshot: BinaryIO):
        if self.source_path.endswith(".jsonl"):
            snapshot.seek(0)
            yield snapshot
            return
        self._verify_frame_boundaries(snapshot)
        snapshot.seek(0)
        decompressor = zstandard.ZstdDecompressor(max_window_size=self.limits.max_window_bytes)
        with decompressor.stream_reader(snapshot, read_across_frames=True, closefd=False) as stream:
            yield stream

    def _copy_source(self, snapshot: BinaryIO) -> None:
        digest = hashlib.sha256()
        with self.path.open("rb") as source:
            while True:
                remaining = self.limits.max_compressed_bytes - self._stats.compressed_bytes
                chunk = source.read(min(_CHUNK_BYTES, remaining + 1))
                if not chunk:
                    break
                self._stats = replace(
                    self._stats, compressed_bytes=self._stats.compressed_bytes + len(chunk)
                )
                if len(chunk) > remaining:
                    raise GridReadError("COMPRESSED_BYTES_LIMIT")
                digest.update(chunk)
                snapshot.write(chunk)
        self._stats = replace(self._stats, compressed_sha256="sha256:" + digest.hexdigest())
        if self._stats.compressed_bytes == 0:
            raise GridReadError("EMPTY_ARCHIVE" if self.source_path.endswith(".jsonl") else "ZSTD_EMPTY_ARCHIVE")

    def _verify_frame_boundaries(self, snapshot: BinaryIO) -> None:
        """Reject incomplete frames that stream_reader alone can silently accept.

        This checks framing only; libzstd still validates compressed blocks and
        checksums during streaming decompression. Layout reference:
        https://github.com/facebook/zstd/blob/v1.5.7/doc/zstd_compression_format.md
        The package parses frame headers; this method only walks block lengths.
        """
        length = self._stats.compressed_bytes
        position = 0

        def read_at(offset: int, size: int) -> bytes:
            if offset + size > length:
                raise GridReadError("ZSTD_TRUNCATED_FRAME")
            snapshot.seek(offset)
            value = snapshot.read(size)
            if len(value) != size:
                raise GridReadError("ZSTD_TRUNCATED_FRAME")
            return value

        while position < length:
            magic = int.from_bytes(read_at(position, 4), "little")
            if _SKIPPABLE_MAGIC_MIN <= magic <= _SKIPPABLE_MAGIC_MAX:
                size = int.from_bytes(read_at(position + 4, 4), "little")
                position += 8 + size
                if position > length:
                    raise GridReadError("ZSTD_TRUNCATED_FRAME")
                continue
            if magic != _ZSTD_MAGIC:
                raise GridReadError("ZSTD_INVALID_FRAME")
            prefix = read_at(position, min(18, length - position))
            try:
                header_size = zstandard.frame_header_size(prefix)
            except zstandard.ZstdError:
                raise GridReadError("ZSTD_INVALID_HEADER") from None
            header = read_at(position, header_size)
            try:
                parameters = zstandard.get_frame_parameters(header)
            except zstandard.ZstdError:
                raise GridReadError("ZSTD_INVALID_HEADER") from None
            if parameters.window_size > self.limits.max_window_bytes:
                raise GridReadError("ZSTD_WINDOW_LIMIT")
            position += header_size
            while True:
                block_header = int.from_bytes(read_at(position, 3), "little")
                position += 3
                block_type = (block_header >> 1) & 3
                block_size = block_header >> 3
                if block_type == 3 or block_size > zstandard.BLOCKSIZE_MAX:
                    raise GridReadError("ZSTD_INVALID_BLOCK")
                position += 1 if block_type == 1 else block_size
                if position > length:
                    raise GridReadError("ZSTD_TRUNCATED_FRAME")
                if block_header & 1:
                    break
            if parameters.has_checksum:
                position += 4
                if position > length:
                    raise GridReadError("ZSTD_TRUNCATED_FRAME")

    def _iter_records(self, stream: BinaryIO) -> Iterator[tuple[int, bytes]]:
        buffer = bytearray()
        digest = hashlib.sha256()
        while True:
            remaining = self.limits.max_expanded_bytes - self._stats.expanded_bytes
            line_room = self.limits.max_line_bytes + 2 - len(buffer)
            chunk = stream.read(min(_CHUNK_BYTES, remaining + 1, line_room))
            if not chunk:
                if buffer:
                    yield self._record(bytes(buffer), terminated=False)
                self._stats = replace(self._stats, expanded_sha256="sha256:" + digest.hexdigest())
                return
            self._stats = replace(self._stats, expanded_bytes=self._stats.expanded_bytes + len(chunk))
            overflow = len(chunk) > remaining
            permitted = chunk[:remaining] if overflow else chunk
            digest.update(permitted)
            buffer.extend(permitted)
            while (separator := buffer.find(b"\n")) >= 0:
                raw = bytes(buffer[:separator])
                del buffer[: separator + 1]
                yield self._record(raw, terminated=True)
            if overflow:
                raise GridReadError("EXPANDED_BYTES_LIMIT", self._stats.lines_seen + 1)
            if len(buffer) > self.limits.max_line_bytes + 1:
                self._stats = replace(self._stats, lines_seen=self._stats.lines_seen + 1)
                raise GridReadError("LINE_BYTES_LIMIT", self._stats.lines_seen)

    def _record(self, raw: bytes, *, terminated: bool) -> tuple[int, bytes]:
        self._stats = replace(self._stats, lines_seen=self._stats.lines_seen + 1)
        if terminated and raw.endswith(b"\r"):
            raw = raw[:-1]
        if len(raw) > self.limits.max_line_bytes:
            raise GridReadError("LINE_BYTES_LIMIT", self._stats.lines_seen)
        return self._stats.lines_seen, raw
