"""Reproduce KR-GRID-01 v2 train/tune identity and observed draft aggregates."""
from __future__ import annotations

from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BufferedReader, BytesIO
import json
from pathlib import Path

import zstandard

from rift_oracle.adapters.grid.envelopes import ReaderLimits
from rift_oracle.stage01_identity import DRAFT_EVENTS, PredraftTeams, competition
from scripts import stage01_grid_extract as src
from scripts.stage01_draft_pilot import DraftTrace, assess_pilot_map, check_order, phase


def oriented_ids(sid, prefix):
    """Apply the v1 orientation seed using names already seen on each source ID."""
    ids = prefix.pair(tuple(prefix.names))
    if ids is None:
        return ()
    basis = order = ids
    if all(len(prefix.names[tid]) == 1 for tid in ids):
        named = sorted((next(iter(prefix.names[tid])), tid) for tid in ids)
        if named[0][0] != named[1][0]:
            basis, order = zip(*named)
    index = int(sha256((sid + "|" + "|".join(basis)).encode()).hexdigest(), 16) % 2
    return order[index], order[1 - index]


def read_drafts(path, pre, valid, *, pilot):
    """Scan previously validated identical bytes. Reconcile event and line counts with WF-076."""
    limits = ReaderLimits()
    with path.open("rb") as source:
        packed = source.read(limits.max_compressed_bytes + 1)
    if (len(packed) > limits.max_compressed_bytes or len(packed) != pre["reader"]["compressed_bytes"]
            or sha256(packed).hexdigest() != pre["sha256"]):
        raise ValueError("ARCHIVE_DIGEST_MISMATCH")
    prefixes = {ordinal: PredraftTeams() for ordinal in valid}
    trace, raw = DraftTrace(), Counter()
    counts, starts = Counter(), {item["start_line"]: ordinal for ordinal, item in valid.items()}
    ordinal, line_count, expanded = None, 0, 0
    with zstandard.ZstdDecompressor(max_window_size=limits.max_window_bytes).stream_reader(
            BytesIO(packed), read_across_frames=True) as stream, BufferedReader(stream) as lines:
        while data := lines.readline(limits.max_line_bytes + 1):
            line_count += 1
            expanded += len(data)
            if len(data) > limits.max_line_bytes or expanded > limits.max_expanded_bytes:
                raise ValueError("READER_LIMIT")
            if line_count in starts:
                ordinal = starts[line_count]
            if ordinal is None or line_count > valid[ordinal]["end_line"]:
                continue
            prefix = prefixes[ordinal]
            if (prefix.day is not None and b"team-picked-character" not in data and b"team-banned-character" not in data
                    and not (pilot and b'"finished"' in data)):
                continue
            env = json.loads(data)
            for index, event in enumerate(env["events"]):
                trace.observe(event, ordinal, (line_count, index), env["occurredAt"], pilot=pilot)
                prefix.observe(event, env["occurredAt"][:10])
                kind = event["type"]
                if kind not in DRAFT_EVENTS:
                    continue
                counts[ordinal] += 1
                typ = "pick" if kind == "team-picked-character" else "ban"
                raw[typ] += 1
    if (expanded != pre["reader"]["expanded_bytes"] or line_count != pre["reader"]["lines_seen"]
            or any(counts[s] != valid[s]["draft_events"] for s in valid)):
        raise ValueError("PREFLIGHT_COUNTS_DIFFER")
    return prefixes, trace, raw


def compare_overlap(prefix, oriented, old_names, winner, old_label):
    """Old names bind the frozen comparator only. Derive the new label from the new focal ID."""
    previous = []
    for name in old_names:
        matched = [team_id for team_id in oriented if name in prefix.names[team_id]]
        if len(matched) != 1:
            raise ValueError("V1_PARTICIPANT_UNVERIFIABLE")
        previous.append(matched[0])
    if len(set(previous)) != 2:
        raise ValueError("V1_PARTICIPANT_COLLISION")
    return tuple(previous) != oriented, old_label != int(winner == oriented[0])


def project_series(item):
    part, sid, schedule, maps, old = item
    path = schedule["file"]
    receipt = src.read(src.PREFLIGHT / "integrity" / f"{sid}.json")
    pre = src.read(src.PREFLIGHT / "series" / f"{sid}.json")
    if (path != f"lol/events_{sid}_grid.jsonl.zst" or pre["source_path"] != path
            or receipt["source_commit"] != pre["source_commit"] or pre["source_commit"] != src.COMMIT
            or not pre["reader"]["completed"] or receipt["sha256"] != pre["sha256"]):
        raise ValueError("PREFLIGHT_IDENTITY")
    valid = {s["ordinal"]: s for s in pre["sessions"] if s["status"] == "VALID_ENDED"
             and pre["status"] in {"COMPLETE", "COMPLETE_WITH_EXCLUDED_SESSIONS"}}
    ident, excluded, moves, pilot, patches, witnesses = Counter(), Counter(), Counter(), Counter(), Counter(), Counter()
    is_pilot = schedule["event"] == "LEC - Spring 2025"
    prefixes, trace, raw = read_drafts(src.SOURCE / path, pre, valid, pilot=is_pilot) if valid else ({}, DraftTrace(), Counter())
    orientations = {s: oriented_ids(sid, prefix) for s, prefix in prefixes.items()}
    series_orders = {order for order in orientations.values() if order}
    old_maps = {m["number"]: m for m in old["maps"]}
    known_selections = {}
    for row in sorted(maps, key=lambda m: (int(m["session"]), int(m["game_number"]))):
        s, g, n = int(row["session"]), row["game_id"], int(row["game_number"])
        ident["catalog"] += 1
        if s not in valid or row["session_valid"].lower() != "true":
            excluded["INVALID_SESSION"] += 1
            continue
        winner = valid[s]["winner_observations"].get(g)
        if not winner or winner != row["winner_team_id"] or row["finished"].lower() != "true":
            excluded["UNCONFIRMED_END"] += 1
            continue
        ident["structural"] += 1
        roster = {row[f"team{i}_id"]: row[f"team{i}_side"].lower() for i in (1, 2)}
        pair = prefixes[s].pair(tuple(roster))
        if n in old_maps:
            ident["previously_known"] += 1
        oriented = orientations[s]
        if pair and len(series_orders) == 1 and set(oriented) == set(pair) and winner in pair:
            ident["resolved"] += 1
            if n not in old_maps:
                ident["recovered"] += 1
            else:
                swapped, label_changed = compare_overlap(prefixes[s], oriented, old["teams"], winner, old_maps[n]["y"])
                ident["overlap"] += 1
                ident["oriented_participant_swaps"] += swapped
                ident["label_swaps"] += label_changed
        else:
            excluded["PREDRAFT_PAIR_OR_CUTOFF"] += 1
        draft = trace.actions.get((s, g), [])
        for tid in roster:
            actor_sides = {turn[2] for turn in draft if turn[3] == tid and turn[2] in {"blue","red"}}
            if n in old_maps and pair and actor_sides:
                ident["overlap_participant_sides_checked"] += 1
                ident["participant_side_swaps"] += actor_sides != {roster[tid]}
        reason = check_order(draft, roster) if pair else "UNVERIFIED_PREDRAFT_PAIR"
        if is_pilot:
            pilot["structural_maps"] += 1
            patches[row["patch"] or "UNKNOWN"] += 1
        if reason:
            excluded["DRAFT_" + reason] += 1
            continue
        ident["ordered_maps"] += 1
        for turn, typ, side, actor, champion in draft:
            moves[(phase(turn), side, champion)] += 1
        if is_pilot:
            pilot["ordered_maps"] += 1
            pilot["ordered_turns"] += len(draft)
            checked, outside, prior_known, gaps = assess_pilot_map(trace, known_selections, s, g, n, winner, row["patch"])
            pilot["prior_confirmed_maps"] += prior_known
            pilot["checked"] += checked
            pilot["outside"] += outside
            witnesses.update(gaps)
    league = competition(schedule["event"], schedule["scheduled_start"][:10])
    return part, league, ident, excluded, moves, raw, pilot, patches, witnesses


def aggregate():
    v2 = src.PREFLIGHT/"kr-grid-01-v2"
    r = src.read(v2/"registration.json")
    protocol = src.ROOT/"docs/STAGE01_REMEDIATION_PROTOCOL.md"
    if r["protocol"] != src.digest(protocol) or r["source"] != src.COMMIT:
        raise ValueError("V2_REGISTRATION_MISMATCH")
    freeze = src.read(src.RUN/"freeze.json")
    if src.digest(src.RUN/"freeze.json") != r["v1_freeze"]:
        raise ValueError("V1_FREEZE_MISMATCH")
    reg_file = src.RUN/"registration.json"
    if src.digest(reg_file) != freeze[reg_file.name]:
        raise ValueError("V1_SPLIT_CHANGED")
    parts = src.read(reg_file)["parts"]
    jobs = []
    schedule = src.schedule()
    for part in ("train", "tune"):
        allowed = set(parts[part])
        if allowed & src.REGRESSION:
            raise ValueError("REGRESSION_SERIES_INCLUDED")
        catalog = src.catalog(allowed)
        old_path = src.RUN / next(name for name in freeze if name.startswith(part+"-"))
        if src.digest(old_path) != freeze[old_path.name]:
            raise ValueError("V1_EARLY_PROJECTION_CHANGED")
        old = {x["id"]: x for x in src.read(old_path)["rows"]}
        if set(old) != allowed:
            raise ValueError("V1_EARLY_MEMBERSHIP_CHANGED")
        jobs.extend((part, sid, schedule[sid], catalog.get(sid, []), old[sid]) for sid in sorted(allowed))
    identities, exclusions = defaultdict(Counter), defaultdict(Counter)
    freq, denominators, counts, pilots, patches, reasons = Counter(), Counter(), Counter(), Counter(), Counter(), Counter()
    raw_totals, series_n, champion_names = Counter(), Counter(), defaultdict(set)
    with ThreadPoolExecutor(max_workers=2) as pool:
        for part, league, ident, excl, moves, raw, pilot, builds, gaps in pool.map(project_series, jobs):
            identities[part+" / "+league].update(ident)
            exclusions[part].update(excl)
            raw_totals.update(raw)
            if moves:
                counts["ordered_series"] += 1
            if raw:
                counts["raw_series"] += 1
            if pilot:
                pilots["structural_series"] += 1
                pilots["ordered_series"] += pilot["ordered_maps"] > 0
                pilots["checked_series"] += pilot["checked"] > 0
            pilots.update(pilot)
            patches.update(builds)
            reasons.update(gaps)
            in_series = set()
            for (ph, side, (cid, name)), amount in moves.items():
                champion_names[name].add(cid)
                group = ph+" / "+side
                denominators[group] += amount
                in_series.add(group)
                freq[group, name] += amount
            series_n.update(in_series)
    if any(len(ids) != 1 for ids in champion_names.values()):
        raise ValueError("CHAMPION_NAME_COLLISION")
    totals = Counter()
    for c in identities.values():
        totals.update(c)
    return {"protocol_sha256": r["protocol"], "registration_sha256":src.digest(v2/"registration.json"),
            "identity": identities, "totals":totals, "excluded_maps":exclusions, "draft_series": counts,
            "raw_turns":raw_totals, "pilot":pilots, "pilot_overlapping_gaps":reasons, "pilot_grid_patch_maps":patches,
            "observed_frequencies":{k:{"turns":n,"series":series_n[k],"champions":{ch:v for (group,ch),v
                in sorted(freq.items()) if group==k}} for k,n in sorted(denominators.items())}}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="Create or compare a safe aggregate JSON.")
    args = parser.parse_args()
    result = json.dumps(aggregate(), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.output.exists():
        if args.output.read_text() != result:
            raise SystemExit("Existing aggregate differs.")
    else:
        with args.output.open("x") as stream:
            stream.write(result)
    print("Verified aggregate SHA-256", sha256(result.encode()).hexdigest())
