"""Check every physical envelope cutoff of the pinned feeds offline.

The reference records selected cells directly from event-array order. It never
calls reducer merge, hashing or ledger helpers. The pinned starter README
documents full replacement, omission in partial observations and ID-based
entity merges. It describes inventory as a player field without specifying a
per-item update rule. This check compares the latest supplied inventory value
in its entirety. Agreement is a property of these inputs and these cutoffs.
Private cells, digests, source identifiers and exception details stay local.
"""
from __future__ import annotations

import argparse
from collections.abc import Iterable
from contextlib import closing
from dataclasses import dataclass, field
import hashlib
from itertools import chain
import json
from pathlib import Path
from typing import Any

from rift_oracle.adapters.grid import GridArchiveReader, StagedEnvelope
from rift_oracle.adapters.grid.reconstruct import GridStateReducer

if __package__:
    from .check_grid_reconstruction import VerificationError, external_source, load_selection, verify_file
else:  # python scripts/check_grid_prefixes.py
    from check_grid_reconstruction import VerificationError, external_source, load_selection, verify_file


def identity(value: Any) -> int | str:
    if type(value) is int or (type(value) is str and value):
        return value
    raise VerificationError("REFERENCE_INVALID_ID")


def entities(state: dict, name: str):
    rows = state.get(name, [])
    if not isinstance(rows, list):
        raise VerificationError("REFERENCE_UNSUPPORTED_SHAPE")
    seen = set()
    for row in rows:
        key = identity(row["id"])
        if key in seen:
            raise VerificationError("REFERENCE_ID_REUSE")
        seen.add(key)
        yield key, row


def observation_cells(state: dict) -> dict[tuple, Any]:
    """Flatten the checked fields only. Preserve absent vs null and typed keys."""
    cells = {}
    if "valid" in state:
        cells[("valid",)] = state["valid"]
    for game_id, game in entities(state, "games"):
        game_path = ("games", game_id)
        cells[game_path] = True
        for name in ("started", "finished"):
            if name in game:
                cells[(*game_path, name)] = game[name]
        if "clock" in game:
            clock = game["clock"]
            if not isinstance(clock, dict):
                raise VerificationError("REFERENCE_UNSUPPORTED_SHAPE")
            if "currentSeconds" in clock:
                cells[(*game_path, "clock", "currentSeconds")] = clock["currentSeconds"]
        for team_id, team in entities(game, "teams"):
            team_path = (*game_path, "teams", team_id)
            cells[team_path] = True
            if "won" in team:
                cells[(*team_path, "won")] = team["won"]
            for player_id, player in entities(team, "players"):
                player_path = (*team_path, "players", player_id)
                cells[player_path] = True
                for name in ("money", "inventory"):
                    if name in player:
                        cells[(*player_path, name)] = player[name]
    return cells


@dataclass
class SegmentReference:
    cells: dict = field(default_factory=dict)
    purchases: dict = field(default_factory=dict)
    first_full_ordinal: int | None = None
    ended: bool = False
    events: int = 0
    last_line: int = 0


class PrefixReference:
    """Selected archives have distinct delivery/event IDs. Reject unsupported reuse."""

    def __init__(self):
        self.segments: list[SegmentReference] = []
        self.envelope_ids = set()
        self.event_ids = set()
        self.counts = dict(prefixes=0, segments=0, full_updates=0, partial_updates=0,
                           inventory_observations=0, reversals=0, frozen_segment_checks=0)

    def observe(self, delivery: StagedEnvelope):
        record = delivery.to_dict()
        envelope_id = identity(record["id"])
        if envelope_id in self.envelope_ids:
            raise VerificationError("REFERENCE_ID_REUSE")
        self.envelope_ids.add(envelope_id)
        for event in record["events"]:
            key = identity(event["id"])
            if key in self.event_ids:
                raise VerificationError("REFERENCE_ID_REUSE")
            self.event_ids.add(key)
            kind = event["type"]
            if kind == "grid-started-feed":
                self.segments.append(SegmentReference())
                self.counts["segments"] += 1
            if not self.segments or self.segments[-1].ended:
                raise VerificationError("REFERENCE_FEED_BOUNDARY")
            segment = self.segments[-1]
            segment.last_line = delivery.line_number
            segment.events += 1
            if "seriesState" in event:
                if event["includesFullState"] is True:
                    segment.cells.clear()
                    if segment.first_full_ordinal is None:
                        segment.first_full_ordinal = segment.events
                    self.counts["full_updates"] += 1
                elif event["includesFullState"] is False:
                    self.counts["partial_updates"] += 1
                else:
                    raise VerificationError("REFERENCE_FULL_FLAG")
                cells = observation_cells(event["seriesState"])
                self.counts["inventory_observations"] += sum(
                    len(path) == 7 and path[-1] == "inventory" for path in cells
                )
                segment.cells.update(cells)
            if kind == "player-purchased-item":
                segment.purchases[key] = None
            if kind == "player-!purchased-item":
                target = identity(event.get("revertedEventId"))
                if target not in segment.purchases or segment.purchases[target] is not None:
                    raise VerificationError("REFERENCE_REVERSAL_TARGET")
                segment.purchases[target] = key
                self.counts["reversals"] += 1
            if kind == "grid-ended-feed":
                segment.ended = True
        self.counts["prefixes"] += 1


def encoded(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")).encode()


def compare_snapshot(expected: SegmentReference, actual: dict, ordinal: int):
    if (actual["segment_ordinal"] != ordinal or actual["last_processed_line"] != expected.last_line
            or actual["accepted_events_n"] != expected.events or actual["feed_ended"] is not expected.ended
            or actual["has_observed_full_state"] is not (expected.first_full_ordinal is not None)
            or encoded(actual["first_full_state_event_ordinal"]) != encoded(expected.first_full_ordinal)):
        raise VerificationError("PREFIX_BOUNDARY_MISMATCH")
    cells = observation_cells(actual["observed_state"])
    if cells.keys() != expected.cells.keys() or any(
        encoded(value) != encoded(expected.cells[key]) for key, value in cells.items()
    ):
        raise VerificationError("PREFIX_STATE_MISMATCH")
    ledger = actual["purchase_ledger"]
    links = {}
    for purchase in ledger:
        key = identity(purchase["purchase_event_id"])
        reversal = purchase["reversal_event_id"]
        if purchase["reversed"] is not (reversal is not None):
            raise VerificationError("PREFIX_PURCHASE_MISMATCH")
        links[key] = identity(reversal) if reversal is not None else None
    if len(links) != len(ledger) or links != expected.purchases:
        raise VerificationError("PREFIX_PURCHASE_MISMATCH")
    if (actual["availability_basis"] != "VIRTUAL_FILE_ORDER" or actual["historical_received_at"] is not None
            or actual["team_visibility"] != "UNVERIFIED" or actual["gameplay_admission"] != "NOT_ADMITTED"
            or actual["outcome_admission"] != "NOT_ADMITTED"):
        raise VerificationError("PREFIX_ADMISSION_MISMATCH")


def check_prefixes(stream: Iterable[StagedEnvelope], reducer: GridStateReducer) -> dict[str, int]:
    reference = PrefixReference()
    frozen = {}
    for delivery in stream:
        previous_count = len(reference.segments)
        reference.observe(delivery)
        current = len(reference.segments)
        # If the active segment closed between cutoffs, freeze all its observable
        # fields before applying the restart, including fields outside our projection.
        if current > previous_count > 0 and reference.segments[previous_count - 1].last_line < delivery.line_number:
            frozen[previous_count] = hashlib.sha256(encoded(reducer.snapshot(previous_count))).digest()
        reducer.apply(delivery)
        for ordinal in range(1, current):
            snapshot = reducer.snapshot(ordinal)
            digest = hashlib.sha256(encoded(snapshot)).digest()
            if ordinal in frozen and frozen[ordinal] != digest:
                raise VerificationError("FROZEN_SEGMENT_CHANGED")
            if ordinal not in frozen:
                # An earlier segment can receive observations and close within
                # the same envelope. Its first exposed cutoff is after apply().
                compare_snapshot(reference.segments[ordinal - 1], snapshot, ordinal)
                frozen[ordinal] = digest
            reference.counts["frozen_segment_checks"] += 1
        if not current:
            raise VerificationError("REFERENCE_FEED_BOUNDARY")
        compare_snapshot(reference.segments[-1], reducer.snapshot(), current)
    if not reference.segments:
        raise VerificationError("REFERENCE_FEED_BOUNDARY")
    return reference.counts


def run_offline(source_dir: Path, project_root: Path) -> list[dict[str, int]]:
    commit, files = load_selection(project_root / "data_sources/grid_starter_sample_v1.json")
    source = external_source(source_dir, project_root)
    verify_file(source, "LICENSE.md", files["LICENSE.md"])
    verified = [(name, verify_file(source, name, pin)) for name, pin in files.items()
                if name.startswith("lol/events_")]
    reports = []
    for name, path in verified:
        series_id = name.removeprefix("lol/events_").removesuffix("_grid.jsonl.zst")
        reader = GridArchiveReader(path, commit, name)
        with closing(reader.iter_envelopes()) as stream:
            first = next(stream, None)
            if first is None:
                raise VerificationError("SOURCE_FILE_INCOMPLETE")
            # Staging spools and hashes the complete archive before its first
            # yield. Authenticate those exact bytes before either consumer runs.
            stats = reader.stats
            if (stats.compressed_bytes != files[name]["bytes"]
                    or stats.compressed_sha256 != "sha256:" + files[name]["sha256"]):
                raise VerificationError("SOURCE_CHANGED_DURING_READ")
            report = check_prefixes(chain((first,), stream), GridStateReducer(series_id, commit, name))
        stats = reader.stats
        if not stats.completed or stats.envelopes_yielded != report["prefixes"]:
            raise VerificationError("SOURCE_FILE_INCOMPLETE")
        reports.append(report)
    return reports


def main(argv: list[str] | None = None) -> int:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, default=root.parent / "stl-hackathon-2026-grid-starter")
    args = parser.parse_args(argv)
    try:
        feeds = run_offline(args.source_dir, root)
    except VerificationError as exc:
        print(json.dumps({"status": "FAILED", "error_code": exc.code}, sort_keys=True))
        return 2
    except Exception:
        print(json.dumps({"status": "FAILED", "error_code": "PREFIX_CHECK_UNAVAILABLE"}, sort_keys=True))
        return 2
    print(json.dumps({"status": "COMPLETE", "mode": "VIRTUAL_FILE_ORDER", "feeds": feeds}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
