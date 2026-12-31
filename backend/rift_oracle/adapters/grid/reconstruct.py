"""Conservative GRID source-state reconstruction in virtual file order.

The result is PRIVATE observed source evidence, not canonical gameplay or a
historical TEAM-visible view. No metadata/final outcomes are joined here.
"""
from __future__ import annotations

import hashlib
import json
from collections import ChainMap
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


EventID = tuple[str, str | int]
_OBJECTIVE_COLLECTIONS = {
    ("teams", "objectives"), ("teams", "players", "objectives"),
    ("games", "teams", "objectives"), ("games", "teams", "players", "objectives"),
}


def _identity(value: Any, code: str = "ENTITY_ID_REQUIRED") -> EventID:
    if type(value) is str and value:
        return ("string", value)
    if type(value) is int:
        return ("integer", value)
    raise ReconstructionError(code)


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


def _observe_entities(previous: list, incoming: list, full: bool, warnings: set[str],
                      depth: int, limits: ReconstructionLimits, path: tuple[str, ...]) -> list:
    # Previous state is validated and owned by this reducer. Index only siblings
    # of this touched collection. Full observations consult it solely for ID diagnostics.
    positions = {_identity(item["id"]): index for index, item in enumerate(previous)}
    spellings = {str(key[1]): key[0] for key in positions}
    seen = set()
    result = [] if full else previous.copy()
    for item in incoming:
        if not isinstance(item, dict):
            raise ReconstructionError("UNKEYED_STATE_ENTITY")
        key = _identity(item.get("id"), "UNKEYED_STATE_ENTITY")
        if key in seen:
            raise ReconstructionError("DUPLICATE_STATE_ENTITY")
        seen.add(key)
        representation = spellings.setdefault(str(key[1]), key[0])
        if representation != key[0]:
            warnings.add("STATE_ENTITY_ID_REPRESENTATION_CHANGED")
        index = positions.get(key)
        old_item = previous[index] if index is not None else None
        observation = _observe(old_item, item, full, warnings, depth + 1, limits, path, entity_item=True)
        if full or index is None:
            result.append(observation)
        else:
            result[index] = observation
    return result


def _observe(previous: Any, incoming: Any, full: bool, warnings: set[str],
             depth: int, limits: ReconstructionLimits, path: tuple[str, ...] = (),
             *, entity_item: bool = False) -> Any:
    """Validate all supplied subtrees and copy only touched container paths."""
    if depth > limits.max_entity_depth:
        raise ReconstructionError("STATE_DEPTH_LIMIT")
    keyed = bool(path) and (path[-1] in ("games", "teams", "players") or path in _OBJECTIVE_COLLECTIONS)
    if keyed and not entity_item and incoming is not None:
        if not isinstance(incoming, list):
            raise ReconstructionError("STATE_ENTITY_SHAPE_CONFLICT")
        siblings = previous if isinstance(previous, list) else []
        return _observe_entities(siblings, incoming, full, warnings, depth, limits, path)
    if isinstance(incoming, dict):
        old = previous if isinstance(previous, dict) else {}
        result = {} if full else old.copy()
        for key, child in incoming.items():
            result[key] = _observe(old.get(key), child, full, warnings, depth + 1, limits, (*path, key))
        return result
    if isinstance(incoming, list):
        # A nonentity array replaces the prior observation, including nested objects.
        return [_observe(None, child, True, warnings, depth + 1, limits, path, entity_item=True)
                for child in incoming]
    return incoming


def _check_state_size(state: dict, limits: ReconstructionLimits) -> None:
    # Keep the original spaced UTF-8 encoding and reject transient oversize states,
    # including a state replaced or closed later in the same atomic envelope.
    size = len(json.dumps(state, ensure_ascii=False, allow_nan=False).encode("utf-8"))
    if size > limits.max_state_bytes:
        raise ReconstructionError("STATE_SIZE_LIMIT")


def _new_segment(ordinal: int) -> dict:
    return {"ordinal": ordinal, "state": {}, "purchases": {}, "duplicate_envelopes": 0,
            "first_full_state_event_ordinal": None,
            "event_count": 0, "accepted_events": 0, "duplicate_events": 0,
            "feed_ended": False, "last_sequence": None, "last_source_line": 0,
            "draft_events_n": 0, "warnings": set(),
            "event_chain": "sha256:" + "0" * 64}


def _apply_new_event(segment: dict, event: dict, event_id: EventID,
                     fingerprint: str, limits: ReconstructionLimits, series_id: str) -> None:
    kind = event["type"]
    if segment["feed_ended"]:
        raise ReconstructionError("EVENT_AFTER_FEED_END")
    if segment["event_count"] >= limits.max_events_per_segment:
        raise ReconstructionError("EVENT_LIMIT")
    segment["event_count"] += 1
    segment["accepted_events"] += 1
    segment["event_chain"] = _digest([segment["event_chain"], event_id, fingerprint])

    full = event.get("includesFullState", False)
    if type(full) is not bool:
        raise ReconstructionError("INVALID_FULL_STATE_FLAG")
    if "seriesState" in event:
        state = event["seriesState"]
        if not isinstance(state, dict):
            raise ReconstructionError("INVALID_SERIES_STATE")
        if "id" in state and state["id"] != series_id:
            raise ReconstructionError("SERIES_ID_MISMATCH")
        if "includesFullState" not in event:
            segment["warnings"].add("FULL_STATE_FLAG_ABSENT")
        if full:
            if "id" not in state:
                segment["warnings"].add("FULL_STATE_SERIES_ID_ABSENT")
            if segment["first_full_state_event_ordinal"] is None:
                segment["first_full_state_event_ordinal"] = segment["accepted_events"]
        segment["state"] = _observe(segment["state"], state, full, segment["warnings"], 0, limits)
        if full:
            segment["warnings"].discard("DOWNSTREAM_STATE_INVALIDATED")
        _check_state_size(segment["state"], limits)
    elif full and kind not in ("grid-started-feed", "grid-ended-feed"):
        raise ReconstructionError("FULL_STATE_WITHOUT_PAYLOAD")
    elif kind == "grid-started-feed":
        _check_state_size(segment["state"], limits)

    if kind in ("team-picked-character", "team-banned-character"):
        segment["draft_events_n"] += 1  # Observed, not tied to an admitted game/ruleset.
    if kind == "player-purchased-item":
        segment["purchases"][event_id] = {
            "purchase_event_id": event.get("id"), "reversed": False,
            "reversal_event_id": None,
        }
    elif kind == "player-!purchased-item":
        target = _identity(event.get("revertedEventId"), "INVALID_PURCHASE_REVERSAL_TARGET")
        purchase = segment["purchases"].get(target)
        if purchase is None:
            raise ReconstructionError("PURCHASE_TARGET_NOT_IN_SEGMENT")
        if purchase["reversed"]:
            raise ReconstructionError("PURCHASE_ALREADY_REVERSED")
        segment["purchases"][target] = {**purchase, "reversed": True, "reversal_event_id": event["id"]}
    elif "-!" in kind:
        segment["warnings"].update({"UNSUPPORTED_REVERSAL_SEMANTICS", "DOWNSTREAM_STATE_INVALIDATED"})
        # A partial update cannot repair an event whose affected fields are unknown.
        segment["state"] = {}

    if kind == "grid-ended-feed":
        segment["feed_ended"] = True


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
        self._envelope_ids: dict[EventID, str] = {}
        self._event_ids: dict[EventID, tuple[int, str]] = {}
        self._last_line = 0
        self._physical_envelopes = 0
        self.source_complete = False

    def apply(self, staged: StagedEnvelope) -> tuple[dict, ...]:
        """Commit one envelope and return its newly accepted events in source order."""
        if self.source_complete:
            raise ReconstructionError("SOURCE_ALREADY_COMPLETE")
        if staged.source_path != self.source_path or staged.source_commit != self.source_commit:
            raise ReconstructionError("SOURCE_IDENTITY_MISMATCH")
        if type(staged.line_number) is not int or staged.line_number <= self._last_line:
            raise ReconstructionError("OUT_OF_ORDER_SOURCE_LINE")
        if self._physical_envelopes >= self.limits.max_envelopes:
            raise ReconstructionError("ENVELOPE_LIMIT")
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
            assert self._active is not None
            if self._active["feed_ended"] and any(e["type"] == "grid-started-feed" for e in events):
                raise ReconstructionError("AMBIGUOUS_FEED_START")
            self._active["duplicate_envelopes"] += 1
            self._physical_envelopes += 1
            self._last_line = staged.line_number
            return ()
        if not events and self._active is None:
            raise ReconstructionError("FEED_START_REQUIRED")
        # Stage only additions to file-wide identity history. The active segment
        # shares immutable state subtrees and reads through to committed purchases.
        staged_ids: dict[EventID, tuple[int, str]] = {}
        working = self._active
        original = None
        if working is not None:
            original = {**working, "warnings": working["warnings"].copy(),
                        "purchases": ChainMap({}, working["purchases"])}
            working = original
        closed: list[dict] = []
        accepted = []
        for incoming in events:
            if not isinstance(incoming, dict):
                raise ReconstructionError("INVALID_EVENT_OBJECT")
            kind = incoming.get("type")
            if type(kind) is not str or not kind:
                raise ReconstructionError("EVENT_TYPE_REQUIRED")
            starts_feed = kind == "grid-started-feed"
            event_id = _identity(incoming.get("id"))
            fingerprint = _digest(incoming)
            prior = staged_ids.get(event_id) or self._event_ids.get(event_id)
            if prior is not None:
                ordinal, prior_fingerprint = prior
                if prior_fingerprint != fingerprint:
                    raise ReconstructionError("EVENT_ID_CONFLICT")
                if working is None or ordinal != working["ordinal"]:
                    raise ReconstructionError("PRIOR_SEGMENT_EVENT")
                if starts_feed and working["feed_ended"]:
                    raise ReconstructionError("AMBIGUOUS_FEED_START")
                working["duplicate_events"] += 1
                working["last_source_line"] = staged.line_number
                continue
            if starts_feed:
                interrupted = working is not None and not working["feed_ended"]
                if working is not None:
                    closed.append(working)
                ordinal = len(self._segments) + len(closed) + 1
                if ordinal > self.limits.max_segments:
                    raise ReconstructionError("SEGMENT_LIMIT")
                working = _new_segment(ordinal)
                if interrupted:
                    working["warnings"].add("FEED_RESTART_BEFORE_END")
            if working is None:
                raise ReconstructionError("FEED_START_REQUIRED")
            _apply_new_event(working, incoming, event_id, fingerprint, self.limits, self.series_id)
            accepted.append(incoming)
            staged_ids[event_id] = (working["ordinal"], fingerprint)
            sequence = record.get("sequenceNumber")
            if type(sequence) is int:
                old_sequence = working["last_sequence"]
                if old_sequence is not None and sequence < old_sequence:
                    working["warnings"].add("SEQUENCE_DECREASE_WITHIN_SEGMENT")
                working["last_sequence"] = sequence
            else:
                working["warnings"].add("SEQUENCE_NUMBER_UNVERIFIED")
            working["last_source_line"] = staged.line_number
        # All source validation succeeded. Commit the delta even if a later
        # event in this same envelope moved the original segment into closed.
        if original is not None:
            changes, ledger = original["purchases"].maps
            ledger.update(changes)
            original["purchases"] = ledger
        self._event_ids.update(staged_ids)
        self._active = working
        self._segments.extend(closed)
        self._envelope_ids[envelope_id] = staged.raw_sha256
        self._physical_envelopes += 1
        self._last_line = staged.line_number

        return tuple(accepted)

    @property
    def warnings(self) -> frozenset[str]:
        """Read diagnostics without copying a full snapshot on every playback tick."""
        return frozenset(self._active["warnings"]) if self._active else frozenset()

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
        state = {} if "DOWNSTREAM_STATE_INVALIDATED" in segment["warnings"] else _copy(segment["state"])
        purchases = [_copy(x) for x in segment["purchases"].values()]
        data = {"series_id": self.series_id, "source_commit": self.source_commit,
                "source_path": self.source_path, "segment_ordinal": segment["ordinal"],
                "observed_state": state, "game_phases": _game_phases(state),
                "purchase_ledger": purchases,
                "feed_ended": segment["feed_ended"],
                "has_observed_full_state": segment["first_full_state_event_ordinal"] is not None,
                "first_full_state_event_ordinal": segment["first_full_state_event_ordinal"],
                "event_objects_n": segment["event_count"] + segment["duplicate_events"],
                "accepted_events_n": segment["accepted_events"],
                "duplicate_events_n": segment["duplicate_events"],
                "duplicate_envelopes_n": segment["duplicate_envelopes"],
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
