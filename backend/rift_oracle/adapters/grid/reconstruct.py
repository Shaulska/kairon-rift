"""Conservative GRID source-state reconstruction in virtual file order.

The result is PRIVATE observed source evidence, not canonical gameplay or a
historical TEAM-visible view. No metadata/final outcomes are joined here.
"""
from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from .envelopes import StagedEnvelope


class ReconstructionError(ValueError):
    """Stable, payload-free error; a rejected envelope never mutates the reducer."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(f"GRID reconstruction rejected: {code}")


@dataclass(frozen=True, slots=True)
class ReconstructionLimits:
    max_events_per_segment: int = 100_000
    max_envelopes: int = 100_000
    max_segments: int = 128
    max_state_bytes: int = 16 * 1024**2
    max_entity_depth: int = 32

    def __post_init__(self) -> None:
        for field in self.__dataclass_fields__:
            value = getattr(self, field)
            if type(value) is not int or value <= 0:
                raise ValueError(f"{field} must be a positive integer")


def _identity(value: Any) -> tuple[str, str | int]:
    if type(value) is str and value:
        return ("string", value)
    if type(value) is int:
        return ("integer", value)
    raise ReconstructionError("ENTITY_ID_REQUIRED")


def _digest(value: Any) -> str:
    try:
        encoded = json.dumps(value, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, OverflowError, RecursionError):
        raise ReconstructionError("INVALID_SOURCE_JSON_VALUE") from None
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _copy(value: Any) -> Any:
    # StagedEnvelope's source data is recursively immutable. Always work on
    # separate ordinary dictionaries and arrays, never on the input mapping.
    if isinstance(value, Mapping):
        return {key: _copy(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_copy(item) for item in value]
    return value


def _validate_entities(value: Any, *, depth: int, limits: ReconstructionLimits) -> None:
    if depth > limits.max_entity_depth:
        raise ReconstructionError("STATE_DEPTH_LIMIT")
    if isinstance(value, dict):
        for key, child in value.items():
            if key in ("games", "teams", "players") and isinstance(child, list):
                seen: set[tuple[str, str | int]] = set()
                for item in child:
                    if not isinstance(item, dict):
                        raise ReconstructionError("UNKEYED_STATE_ENTITY")
                    try:
                        entity_id = _identity(item.get("id"))
                    except ReconstructionError:
                        raise ReconstructionError("UNKEYED_STATE_ENTITY") from None
                    if entity_id in seen:
                        raise ReconstructionError("DUPLICATE_STATE_ENTITY")
                    seen.add(entity_id)
            _validate_entities(child, depth=depth + 1, limits=limits)
    elif isinstance(value, list):
        for item in value:
            _validate_entities(item, depth=depth + 1, limits=limits)


def _merge_keyed(old: Any, patch: list, limits: ReconstructionLimits, depth: int) -> list:
    if old is None:
        old = []
    if not isinstance(old, list):
        raise ReconstructionError("STATE_ENTITY_SHAPE_CONFLICT")
    existing = {_identity(item.get("id")): index for index, item in enumerate(old)
                if isinstance(item, dict)}
    if len(existing) != len(old):
        raise ReconstructionError("UNKEYED_STATE_ENTITY")
    result = _copy(old)
    incoming: set[tuple[str, str | int]] = set()
    for item in patch:
        if not isinstance(item, dict):
            raise ReconstructionError("UNKEYED_STATE_ENTITY")
        try:
            key = _identity(item.get("id"))
        except ReconstructionError:
            raise ReconstructionError("UNKEYED_STATE_ENTITY") from None
        if key in incoming:
            raise ReconstructionError("DUPLICATE_STATE_ENTITY")
        incoming.add(key)
        if key in existing:
            result[existing[key]] = _merge_mapping(result[existing[key]], item, limits, depth + 1)
        else:
            result.append(_copy(item))
    return result


def _merge_mapping(old: Any, patch: dict, limits: ReconstructionLimits, depth: int = 0) -> dict:
    if depth > limits.max_entity_depth:
        raise ReconstructionError("STATE_DEPTH_LIMIT")
    if not isinstance(old, dict):
        raise ReconstructionError("STATE_OBJECT_SHAPE_CONFLICT")
    result = _copy(old)
    for key, value in patch.items():
        previous = result.get(key)
        if key in ("games", "teams", "players") and isinstance(value, list):
            result[key] = _merge_keyed(previous, value, limits, depth + 1)
        elif isinstance(value, dict) and isinstance(previous, dict):
            result[key] = _merge_mapping(previous, value, limits, depth + 1)
        else:
            result[key] = _copy(value)
    return result


def _new_segment(ordinal: int) -> dict:
    return {"ordinal": ordinal, "state": {}, "event_ids": {}, "purchases": {},
            "event_count": 0, "accepted_events": 0, "duplicate_events": 0,
            "feed_ended": False, "last_sequence": None, "last_source_line": 0,
            "draft_events_n": 0, "warnings": set(),
            "event_chain": "sha256:" + "0" * 64}


def _event(segment: dict | None, event: dict, limits: ReconstructionLimits, ordinal: int) -> dict:
    kind = event.get("type")
    if type(kind) is not str or not kind:
        raise ReconstructionError("EVENT_TYPE_REQUIRED")
    if kind == "grid-started-feed":
        segment = _new_segment(ordinal)
    if segment is None:
        raise ReconstructionError("FEED_START_REQUIRED")
    if segment["feed_ended"]:
        raise ReconstructionError("EVENT_AFTER_FEED_END")
    event_id = _identity(event.get("id"))
    fingerprint = _digest(event)
    prior = segment["event_ids"].get(event_id)
    if prior is not None:
        if prior != fingerprint:
            raise ReconstructionError("EVENT_ID_CONFLICT")
        segment["duplicate_events"] += 1
        return segment
    if segment["event_count"] >= limits.max_events_per_segment:
        raise ReconstructionError("EVENT_LIMIT")
    segment["event_ids"][event_id] = fingerprint
    segment["event_count"] += 1
    segment["accepted_events"] += 1
    segment["event_chain"] = _digest([segment["event_chain"], event_id, fingerprint])

    if "seriesState" in event:
        state = event["seriesState"]
        if not isinstance(state, dict):
            raise ReconstructionError("INVALID_SERIES_STATE")
        full = event.get("includesFullState", False)
        if type(full) is not bool:
            raise ReconstructionError("INVALID_FULL_STATE_FLAG")
        if "includesFullState" not in event:
            segment["warnings"].add("FULL_STATE_FLAG_ABSENT")
        if full:
            _validate_entities(state, depth=0, limits=limits)
            segment["state"] = _copy(state)
        else:
            segment["state"] = _merge_mapping(segment["state"], state, limits)
    elif event.get("includesFullState") is True:
        raise ReconstructionError("FULL_STATE_WITHOUT_PAYLOAD")

    if kind in ("team-picked-character", "team-banned-character"):
        segment["draft_events_n"] += 1  # Observed, not tied to an admitted game/ruleset.
    if kind == "player-purchased-item":
        segment["purchases"][event_id] = {
            "purchase_event_id": event.get("id"), "reversed": False,
            "reversal_event_id": None,
        }
    elif kind == "player-!purchased-item":
        target = _identity(event.get("revertedEventId"))
        purchase = segment["purchases"].get(target)
        if purchase is None:
            raise ReconstructionError("PURCHASE_TARGET_NOT_IN_SEGMENT")
        if purchase["reversed"]:
            raise ReconstructionError("PURCHASE_ALREADY_REVERSED")
        purchase["reversed"] = True
        purchase["reversal_event_id"] = event.get("id")
    elif "-!" in kind:
        segment["warnings"].add("UNSUPPORTED_REVERSAL_SEMANTICS")

    if kind == "grid-ended-feed":
        segment["feed_ended"] = True
    return segment


def _game_phases(series_state: dict) -> list[dict]:
    games = series_state.get("games")
    if not isinstance(games, list):
        return []
    result = []
    for game in games:
        if not isinstance(game, dict):
            continue
        started = game.get("started")
        finished = game.get("finished")
        clock = game.get("clock")
        seconds = clock.get("currentSeconds") if isinstance(clock, dict) else None
        if type(finished) is bool and finished:
            phase = "PHASE_CONFLICT" if started is False else "FINISHED_OBSERVED"
        elif type(started) is bool and started:
            phase = "IN_GAME_OBSERVED" if type(seconds) not in (int, float) or seconds >= 0 else "PHASE_CONFLICT"
        elif type(seconds) in (int, float) and seconds < 0:
            phase = "PREGAME_CLOCK_OBSERVED"
        elif started is False:
            phase = "DRAFT_OR_PREGAME_UNRESOLVED"
        else:
            phase = "UNKNOWN"
        result.append({"game_id": game.get("id"), "phase": phase,
                       "source_clock_seconds": seconds if type(seconds) in (int, float) else None})
    return result


class GridStateReducer:
    """Replay one verified source file without claiming historical availability.

    Each envelope commits atomically. Inferred item inventory, champion legality,
    event-time sorting and outcome disclosure are deliberately excluded.
    """

    def __init__(self, series_id: str, source_commit: str, source_path: str,
                 limits: ReconstructionLimits | None = None) -> None:
        if not series_id or not source_commit or not source_path:
            raise ValueError("source identity must be provided")
        self.series_id = series_id
        self.source_commit = source_commit
        self.source_path = source_path
        self.limits = limits or ReconstructionLimits()
        self._segments: list[dict] = []
        self._active: dict | None = None
        self._envelope_ids: dict[tuple[str, str | int], str] = {}
        self._last_line = 0
        self._count = 0
        self._duplicate_envelopes = 0
        self.source_complete = False

    def apply(self, staged: StagedEnvelope) -> None:
        if self.source_complete:
            raise ReconstructionError("SOURCE_ALREADY_COMPLETE")
        if staged.source_path != self.source_path or staged.source_commit != self.source_commit:
            raise ReconstructionError("SOURCE_IDENTITY_MISMATCH")
        if type(staged.line_number) is not int or staged.line_number <= self._last_line:
            raise ReconstructionError("OUT_OF_ORDER_SOURCE_LINE")
        record = staged.to_dict()
        if record.get("seriesId") != self.series_id:
            raise ReconstructionError("SERIES_ID_MISMATCH")
        events = record.get("events")
        if not isinstance(events, list):
            raise ReconstructionError("INVALID_EVENT_LIST")
        envelope_id = _identity(record.get("id"))
        previous = self._envelope_ids.get(envelope_id)
        if previous is not None:
            if previous != staged.raw_sha256:
                raise ReconstructionError("ENVELOPE_ID_CONFLICT")
            # Duplicate transport delivery does not alter observed gameplay.
            self._duplicate_envelopes += 1
            self._last_line = staged.line_number
            return
        if self._count >= self.limits.max_envelopes:
            raise ReconstructionError("ENVELOPE_LIMIT")
        if not events and self._active is None:
            raise ReconstructionError("FEED_START_REQUIRED")
        working = copy.deepcopy(self._active)
        closed: list[dict] = []
        for incoming in events:
            if not isinstance(incoming, dict):
                raise ReconstructionError("INVALID_EVENT_OBJECT")
            if incoming.get("type") == "grid-started-feed" and working is not None:
                if not working["feed_ended"]:
                    working["warnings"].add("FEED_RESTART_BEFORE_END")
                closed.append(working)
                working = None
            ordinal = len(self._segments) + len(closed) + 1
            if ordinal > self.limits.max_segments:
                raise ReconstructionError("SEGMENT_LIMIT")
            working = _event(working, incoming, self.limits, ordinal)
            sequence = record.get("sequenceNumber")
            if type(sequence) is int:
                old_sequence = working["last_sequence"]
                if old_sequence is not None and sequence < old_sequence:
                    working["warnings"].add("SEQUENCE_DECREASE_WITHIN_SEGMENT")
                working["last_sequence"] = sequence
            else:
                working["warnings"].add("SEQUENCE_NUMBER_UNVERIFIED")
            working["last_source_line"] = staged.line_number
        if working is not None:
            try:
                size = len(json.dumps(working["state"], allow_nan=False, ensure_ascii=False).encode())
            except (ValueError, TypeError, RecursionError):
                raise ReconstructionError("INVALID_SOURCE_JSON_VALUE") from None
            if size > self.limits.max_state_bytes:
                raise ReconstructionError("STATE_SIZE_LIMIT")
        self._active = working
        self._segments.extend(closed)
        self._envelope_ids[envelope_id] = staged.raw_sha256
        self._count += 1
        self._last_line = staged.line_number

    def snapshot(self, ordinal: int | None = None) -> dict:
        current = self._segments + ([self._active] if self._active is not None else [])
        if not current:
            raise ReconstructionError("NO_FEED_SEGMENT")
        if ordinal is None:
            segment = current[-1]
        elif type(ordinal) is not int or not 1 <= ordinal <= len(current):
            raise ReconstructionError("UNKNOWN_SEGMENT")
        else:
            segment = current[ordinal - 1]
        state = _copy(segment["state"])
        purchases = [_copy(x) for x in segment["purchases"].values()]
        data = {"series_id": self.series_id, "source_commit": self.source_commit,
                "source_path": self.source_path, "segment_ordinal": segment["ordinal"],
                "observed_state": state, "game_phases": _game_phases(state),
                "purchase_ledger": purchases,
                "feed_ended": segment["feed_ended"],
                "event_objects_n": segment["event_count"] + segment["duplicate_events"],
                "accepted_events_n": segment["accepted_events"],
                "duplicate_events_n": segment["duplicate_events"],
                "duplicate_envelopes_n": self._duplicate_envelopes,
                "draft_events_n": segment["draft_events_n"],
                "warnings": sorted(segment["warnings"]),
                "event_chain": segment["event_chain"],
                "availability_basis": "VIRTUAL_FILE_ORDER",
                "historical_received_at": None,
                "team_visibility": "UNVERIFIED",
                "gameplay_admission": "NOT_ADMITTED",
                "outcome_admission": "NOT_ADMITTED"}
        # Diagnostics such as duplicate deliveries do not change source meaning.
        data["semantic_hash"] = _digest({key: value for key, value in data.items()
                                         if key not in ("duplicate_events_n",
                                                        "duplicate_envelopes_n", "event_objects_n")})
        data["source_file_completed"] = self.source_complete
        data["last_processed_line"] = segment["last_source_line"]
        return data

    def segments(self) -> list[dict]:
        return [self.snapshot(i + 1) for i in range(len(self._segments) + (self._active is not None))]


def reconstruct_archive(reader: Any, series_id: str,
                        limits: ReconstructionLimits | None = None) -> GridStateReducer:
    """Process exactly one complete GridArchiveReader; partial reads never pass."""
    from contextlib import closing
    reducer = GridStateReducer(series_id, reader.source_commit, reader.source_path, limits)
    with closing(reader.iter_envelopes()) as envelopes:
        for record in envelopes:
            reducer.apply(record)
    if not reader.stats.completed:
        raise ReconstructionError("SOURCE_FILE_INCOMPLETE")
    reducer.source_complete = True
    return reducer
