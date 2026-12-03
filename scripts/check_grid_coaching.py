"""Build the local Cloud9 retrospective in memory. CLI output is aggregate only."""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import closing
import csv
import hashlib
import io
import re
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from rift_oracle.adapters.grid import GridArchiveReader
from rift_oracle.adapters.grid.audit import _team_name_matches
from rift_oracle.adapters.grid.coaching import (AdmissionError, CoachingScenario, DraftHistory,
    identity, observed_game, project_frame, require, validate_completion)
from rift_oracle.adapters.grid.reconstruct import GridStateReducer
from scripts.check_grid_reconstruction import external_source, verify_file

SERIES = "2953533"
FEED = f"lol/events_{SERIES}_grid.jsonl.zst"
MANIFEST_HASH = "79fd9d0c062c530ac6561f1fbed12991b8c0c888ba0e436bea5a2e089802eb8b"
TARGET = (1, 2)
DRAFT = ("team-picked-character", "team-banned-character")
LABELS = ("Opening draft", "Completed draft", "In game", "Map review")


def load_inputs():
    source = ROOT.parent / "stl-hackathon-2026-grid-starter"
    require(source.resolve() == source and not {"CloudStorage", "Mobile Documents"} & set(source.parts),
            "NONLOCAL_SOURCE")
    source = external_source(source, ROOT)
    raw = (ROOT / "data_sources/grid_starter_sample_v1.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == MANIFEST_HASH, "UNPINNED_MANIFEST")
    manifest = json.loads(raw)
    entries = {e["path"]: e for e in manifest["files"]}
    needed = ("LICENSE.md", FEED, "meta/games.csv", "meta/rosters.csv", "meta/teams.csv", "lol/series.csv")
    tables = {}
    for key in needed:
        path = verify_file(source, key, entries[key])
        if key.endswith(".csv"):
            data = path.read_bytes()
            require(hashlib.sha256(data).hexdigest() == entries[key]["sha256"], "METADATA_CHANGED")
            tables[key] = [r for r in csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
                           if r.get("title", "lol") == "lol"]
    refs = {}
    club_ids = {r["team_id"] for r in tables["meta/teams.csv"] if _team_name_matches(r, "Cloud9")}
    index = [r for r in tables["lol/series.csv"] if r["series_id"] == SERIES]
    require(len(index) == 1 and index[0]["file"] in (FEED, Path(FEED).name) and
            bool(index[0]["scheduled_start"] and index[0]["event"]), "SERIES_INDEX_MISMATCH")
    all_games = [r for r in tables["meta/games.csv"] if r["series_id"] == SERIES]
    require(len(all_games) == 5 and len({r["session"] for r in all_games}) == 1, "SCENARIO_IDENTITY")
    for number in TARGET:
        games = [r for r in all_games if r["game_number"] == str(number)]
        require(len(games) == 1, "MAP_IDENTITY_MISMATCH")
        game = games[0]
        require(game["session_valid"].lower() == "true" and game["finished"].lower() == "true", "INVALID_SEGMENT")
        require(re.match(r"^\d+\.\d+", game["patch"]) and game["started_at"] and
                len(club_ids & {game["team1_id"], game["team2_id"]}) == 1, "METADATA_IDENTITY")
        roster = [r for r in tables["meta/rosters.csv"] if (r["series_id"], r["session"], r["game_id"]) ==
                  (SERIES, game["session"], game["game_id"])]
        require(len(roster) == len({r["player_id"] for r in roster}) == 10, "ROSTER_AMBIGUOUS")
        refs[number] = game, roster
    require(refs[1][0]["patch"] == refs[2][0]["patch"], "PATCH_DISCONTINUITY")
    return source / FEED, manifest["source_commit"], entries[FEED], refs


def validate_map(game, ref, roster):
    require(game["id"] == ref["game_id"], "METADATA_MAP_MISMATCH")
    sides = {ref["team1_id"]: ref["team1_side"], ref["team2_id"]: ref["team2_side"]}
    require({t["id"] for t in game["teams"]} == set(sides) and
            all("side" not in t or t["side"] == sides[t["id"]] for t in game["teams"]), "METADATA_SIDE_MISMATCH")
    require(len(game["teams"]) == 2 and all(len(t.get("players", [])) == 5 for t in game["teams"]),
            "ROSTER_AMBIGUOUS")
    participants = {(t["id"], identity(p["id"])) for t in game["teams"] for p in t.get("players", [])}
    require(len(participants) == 10 and participants == {(r["team_id"], r["player_id"]) for r in roster}
            and all(sides.get(r["team_id"]) == r["side"] for r in roster), "METADATA_ROSTER_MISMATCH")
    return participants


def count_inventory(game, n, counts, inventory):
    for t in game.get("teams", []):
        for p in t.get("players", []):
            if "inventory" in p:
                counts["inventory_supplied"] += 1
                obj = p["inventory"]
                if isinstance(obj, dict):
                    counts["inventory_objects"] += 1
                    key = n, t["id"], p["id"]
                    counts["inventory_omitted_keys"] += len(inventory.get(key, set()) - set(obj))
                    counts["inventory_null_properties"] += sum(v is None for v in obj.values())
                    inventory[key] = set(obj)


def utc_date(value):
    stamp = datetime.fromisoformat(value)
    require(stamp.tzinfo is not None, "DATE_UNVERIFIED")
    return stamp.astimezone(timezone.utc).date()


def replay(inputs, *, stop_line=None):
    path, revision, entry, refs = inputs
    reader = GridArchiveReader(path, revision, FEED)
    reducer = GridStateReducer(SERIES, revision, FEED)
    history = DraftHistory()
    frames = []
    rosters = {}
    inventory = {}
    counts = Counter()
    event_ids = set()
    with closing(reader.iter_envelopes()) as stream:
        for envelope in stream:
            reducer.apply(envelope)
            counts["envelopes"] += 1
            requested = []
            record = envelope.to_dict()
            for event in record["events"]:
                kind = event["type"]
                require(event["id"] not in event_ids, "DUPLICATE_SCENARIO_EVENT")
                event_ids.add(event["id"])
                if kind == "grid-started-feed":
                    counts["segments"] += 1
                    require(counts["segments"] == 1, "RESTART_NOT_ADMITTED")
                state = event.get("seriesState", {})
                require(state.get("valid") is not False, "INVALID_SEGMENT")
                if kind in DRAFT:
                    n = history.observe(event)
                    if n in TARGET:
                        length = len(history.actions[n])
                        counts["selected_draft_actions"] += 1
                        if length in (1, 20):
                            requested.append((n, LABELS[0 if length == 1 else 1]))
                for game in state.get("games", []):
                    n = game.get("sequenceNumber")
                    if n not in TARGET:
                        continue
                    count_inventory(game, n, counts, inventory)
                    seconds = (game.get("clock") or {}).get("currentSeconds")
                    if n in history.games and type(seconds) is int and seconds >= 600 and (n, LABELS[2]) not in requested:
                        if not any(f.map_number == n and f.checkpoint == LABELS[2] for f in frames):
                            requested.append((n, LABELS[2]))
                    if kind == "series-ended-game" and event.get("target", {}).get("id") == game["id"]:
                        require(event["target"]["type"] == "game" and event.get("includesFullState") is True
                                and state.get("valid") is True, "COMPLETION_UNVERIFIED")
                        requested.append((n, LABELS[3]))
                    if kind == "series-started-game" and event["target"]["id"] == game["id"]:
                        fmt = re.sub("[^a-z0-9]", "", str(state.get("format", "")).lower())
                        require(fmt in ("bo5", "bestof5"), "FORMAT_UNVERIFIED")
                        require(utc_date(record["occurredAt"]) == utc_date(refs[n][0]["started_at"]), "DATE_MISMATCH")
                        counts["date_and_patch_checked"] += 1
                        counts["format_observed"] += 1
            for n, label in requested:
                ordinal = len(frames)
                require(ordinal < 8 and (n, label) == (1 + ordinal // 4, LABELS[ordinal % 4]),
                        "CUTOFF_ORDER_MISMATCH")
                snap = reducer.snapshot()
                require(not snap["warnings"], "UNRESOLVED_SOURCE_WARNING")
                game = observed_game(snap, history, n)
                ref, roster = refs[n]
                participants = validate_map(game, ref, roster)
                counts["roster_slots_checked"] += len(participants)
                sides = {ref["team1_id"]: ref["team1_side"], ref["team2_id"]: ref["team2_side"]}
                require(all(sides.get(tid) == side for tid, (_, side) in history.participants[n].items()),
                        "DRAFT_SIDE_MISMATCH")
                if n in rosters:
                    require(participants == rosters[n], "ROSTER_DISCONTINUITY")
                rosters[n] = participants
                winner = ref["winner_team_id"] if label == LABELS[3] else None
                frame = project_frame(snap, history, n, label, envelope.line_number, confirmed_winner=winner)
                if label == LABELS[2]:
                    require(frame.phase == "IN_GAME", "CLOCK_PHASE_UNVERIFIED")
                if label == LABELS[1]:
                    require(Counter((a.kind, a.side) for a in frame.draft) ==
                            {(k, s): 5 for k in ("pick","ban") for s in ("blue","red")}, "DRAFT_INCOMPLETE")
                counts["team_sides_disclosed"] += sum(t.side is not None for t in frame.teams)
                counts["team_money_disclosed"] += sum(t.observed_money is not None for t in frame.teams)
                counts["signed_clocks_disclosed"] += frame.clock_seconds is not None
                counts["outcomes_disclosed"] += frame.winner is not None
                frames.append(frame)
            if stop_line == envelope.line_number:
                return tuple(frames), counts
    require(reader.stats.completed and reader.stats.compressed_bytes == entry["bytes"] and
            reader.stats.compressed_sha256 == "sha256:" + entry["sha256"], "SOURCE_CHANGED")
    final = reducer.snapshot()
    require(len(frames) == 8 and final["feed_ended"] and final["observed_state"].get("valid") is True
            and counts["segments"] == 1 and counts["format_observed"] == 2, "SCENARIO_INCOMPLETE")
    require(rosters[1] == rosters[2], "BETWEEN_MAP_ROSTER_DISCONTINUITY")
    for n in TARGET:
        game = observed_game(final, history, n)
        ref, roster = refs[n]
        require(validate_map(game, ref, roster) == rosters[n], "FINAL_ROSTER_MISMATCH")
        history.check_final(n, game.get("draftActions", []))
        require(validate_completion(game, ref["winner_team_id"]) == frames[4*n - 1].winner, "FINAL_OUTCOME_MISMATCH")
        counts["terminal_actions_corroborated"] += len(game["draftActions"])
    counts["cutoffs"] = len(frames)
    return tuple(frames), counts


def build_scenario(inputs=None):
    inputs = inputs or load_inputs()
    frames, _ = replay(inputs)
    return CoachingScenario(inputs[1], inputs[2]["sha256"], frames)


def historical_replay(inputs, frames):
    from rift_oracle.timed_replay import ReplaySource
    path, revision, entry, _ = inputs
    return ReplaySource("HISTORICAL", path, FEED, revision, entry["sha256"], SERIES, 32,
                        {frame.file_line: frame for frame in frames})


def verify_timed_prefixes(source, frames, speed, total_lines):
    from rift_oracle.timed_replay import TimedReplay
    ticks = 0
    run = TimedReplay(source, lambda: ticks / (source.lines_per_second * speed))
    try:
        run.read("speed_2" if speed == 2 else "speed_1")
        view = run.read("play")
        for expected in frames:
            while ticks < expected.file_line:
                ticks = min(ticks + 64, expected.file_line)
                view = run.read()
                require(view.status == "PLAYING" and view.cursor == ticks, "TIMED_CURSOR_MISMATCH")
            require(view.frame == expected, "TIMED_PREFIX_MISMATCH")
        while ticks <= total_lines:
            ticks += 64
            view = run.read()
            require(view.cursor == min(ticks, total_lines), "TIMED_CURSOR_MISMATCH")
        require(view.status == "EOF" and view.frame == frames[-1], "TIMED_EOF_MISMATCH")
    finally:
        run.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prefixes", action="store_true")
    parser.add_argument("--profile", action="store_true")
    args = parser.parse_args()
    try:
        inputs = load_inputs()
        if args.profile:
            import cProfile, pstats, resource, tracemalloc
            tracemalloc.start()
            profile = cProfile.Profile()
            with profile:
                frames, counts = replay(inputs)
            peak = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
            times = {name: round(times[3], 4) for (path, _, name), times in pstats.Stats(profile).stats.items()
                     if path.endswith("/reconstruct.py") and name in ("apply", "_check_state_size", "snapshot")}
            rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            counts.update(peak_traced_bytes=peak, process_peak_rss_bytes=rss if sys.platform == "darwin" else rss * 1024)
        else:
            frames, counts = replay(inputs)
            times = {}
        payload = json.dumps([f.model_dump() for f in frames], sort_keys=True, separators=(",", ":")).encode()
        if args.prefixes:
            for i, f in enumerate(frames):
                earlier, _ = replay(inputs, stop_line=f.file_line)
                require(earlier == frames[:i+1], "PREFIX_MISMATCH")
                counts["prefixes_verified"] += 1
            source = historical_replay(inputs, frames)
            for speed in (1, 2):
                verify_timed_prefixes(source, frames, speed, counts["envelopes"])
        report = json.dumps({"status":"ADMITTED_DESCRIPTIVE", "counts": dict(counts),
              "projection_sha256": hashlib.sha256(payload).hexdigest(), "retained_json_bytes": len(payload),
              "profile_inclusive_seconds": times}, sort_keys=True)
        if args.prefixes and not args.profile:
            require(hashlib.sha256((report + "\n").encode()).hexdigest() ==
                    "7ead296a69563d33f2f47df48c0a82171ecdec568b5776ce32034a15f4beccc3", "REFERENCE_MISMATCH")
        print(report)
        return 0
    except Exception as error:
        code = str(error) if isinstance(error, AdmissionError) else getattr(error, "code", "SOURCE_UNAVAILABLE")
        print(json.dumps({"status":"ABSTAIN", "reason":code}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
