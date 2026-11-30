"""Immutable source evidence, without inferred GRID gameplay semantics."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any


def freeze_json(value: Any) -> Any:
    """Freeze an already validated JSON value, retaining its values and types."""
    if isinstance(value, dict):
        return MappingProxyType({key: freeze_json(item) for key, item in value.items()})
    if isinstance(value, list):
        return tuple(freeze_json(item) for item in value)
    return value


def _thaw_json(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {key: _thaw_json(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_thaw_json(item) for item in value]
    return value


@dataclass(frozen=True, slots=True)
class StagedEnvelope:
    """A strict JSON object located in an immutable compressed-source snapshot.

    ``data`` has read-only mappings and tuples recursively. ``to_dict`` returns
    a separate mutable copy for profilers. No source field is renamed or inferred.
    ``raw_sha256`` hashes the record's original UTF-8 bytes without a terminating
    LF or CRLF separator. Import time is observation by this reader, never a
    historical receipt or availability time.
    """

    source_commit: str
    source_path: str
    line_number: int
    raw_sha256: str
    imported_at: str
    data: Mapping[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return _thaw_json(self.data)


@dataclass(frozen=True, slots=True)
class ReaderLimits:
    """Explicit resource guards; callers may override them for a measured scope."""

    max_compressed_bytes: int = 8 * 1024**2
    max_expanded_bytes: int = 512 * 1024**2
    max_line_bytes: int = 16 * 1024**2
    max_window_bytes: int = 64 * 1024**2

    def __post_init__(self) -> None:
        for name in self.__dataclass_fields__:
            value = getattr(self, name)
            if type(value) is not int or value <= 0:
                raise ValueError(f"{name} must be a positive integer")
        if self.max_window_bytes < 1024:
            raise ValueError("max_window_bytes must be at least 1024")


@dataclass(frozen=True, slots=True)
class ReaderStats:
    """Measured progress, not a declaration of gameplay or schema coverage.

    Byte counts include bytes actually read; a byte-limit failure reads at most
    one byte beyond that limit to detect it. Expanded bytes include separators.
    ``lines_seen`` counts attempted records, including an offending record.
    Hashes are populated only after complete traversal of their respective
    byte stream; an expanded hash also requires all records to parse. Successful
    completion requires exhaustion of the iterator, including the final read.
    """

    compressed_sha256: str | None = None
    compressed_bytes: int = 0
    expanded_sha256: str | None = None
    expanded_bytes: int = 0
    lines_seen: int = 0
    envelopes_yielded: int = 0
    completed: bool = False
    stop_reason: str = "NOT_STARTED"
    error_line_number: int | None = None


class GridReadError(ValueError):
    """Stable diagnostics that never embed raw source values or local paths."""

    def __init__(self, code: str, line_number: int | None = None) -> None:
        self.code = code
        self.line_number = line_number
        location = f" at line {line_number}" if line_number is not None else ""
        super().__init__(f"GRID archive read failed: {code}{location}")
