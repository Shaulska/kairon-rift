"""Reproduce the registered early KR-GRID-01 v3 dragon study; emit only aggregate results."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
import json
import math
import os
from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rift_oracle.adapters.grid import GridArchiveReader
from rift_oracle.adapters.grid.dragon_window import DragonResult, DragonWindow
from scripts import stage01_grid_extract as src

from scripts.stage01_delivery import Deliveries
from scripts.stage01b_register import RUN, verify_inputs, v2
TEAM = "47351"
COMPETITION = "LCS - Split 1 2026"
CUTOFF = datetime(2026, 2, 28, tzinfo=UTC).timestamp()
RESAMPLES = 2000
SEED = 20261205


def counts(rows):
    labels = Counter(r["label"] for r in rows)
    return {k: labels[k] for k in ("YES", "NO", "UNKNOWN")}


def bounds(labels):
    n = sum(labels.values())
    return [labels["YES"] / n, (labels["YES"] + labels["UNKNOWN"]) / n] if n else None


def compare(rows, opponent, league, cutoff):
    """Each target has its own prior reference. Reuse one weight per series throughout a draw."""
    eligible = [r for r in rows if r["league"] == league and r["released"] < cutoff]
    targets = [r for r in eligible if r["team"] == opponent]
    references = [r for r in eligible if opponent not in r["teams"]]
    cell = lambda r: (r["side"], r["number"])
    cells = sorted({cell(r) for r in targets})
    histories = [[b for b in references if cell(b) == cell(t) and b["released"] < t["start"]]
                 for t in targets]
    ref_indices = {id(b) for h in histories for b in h}
    used = [b for b in references if id(b) in ref_indices]
    strata = {}
    for side, number in cells:
        t, b = ([r for r in group if cell(r) == (side, number)] for group in (targets, used))
        cell_histories = [h for target, h in zip(targets, histories) if cell(target) == (side, number)]
        strata[f"{side}/{number}"] = {"target_team_maps": len(t), "reference_team_maps": len(b),
            "target_series": len({r["series_id"] for r in t}), "reference_series": len({r["series_id"] for r in b}),
            "target_maps_without_prior_reference": sum(not h for h in cell_histories),
            "target_maps_without_prior_known_reference": sum(
                not any(r["label"] != "UNKNOWN" for r in h) for h in cell_histories),
            "target_labels": counts(t), "reference_labels": counts(b)}
    ids = lambda group: sorted({r["series_id"] for r in group})
    t_ids, b_ids = ids(targets), ids(used)
    t_labels, b_labels = counts(targets), counts(used)
    known_target = len(targets) - t_labels["UNKNOWN"]
    summary = {"target_series": len(t_ids), "reference_series": len(b_ids), "target_team_maps": len(targets),
        "reference_team_maps": len(used), "target_known_maps": known_target,
        "reference_known_team_maps": len(used) - b_labels["UNKNOWN"], "strata": strata,
        "target_labels": t_labels, "reference_labels": b_labels,
        "target_frequency_bounds": bounds(t_labels), "reference_frequency_bounds": bounds(b_labels),
        "difference_censoring_bounds": None, "observed_difference": None,
        "bootstrap_used": 0, "bootstrap_total": RESAMPLES, "bootstrap_attempted": 0,
        "bootstrap_fraction": 0, "interval95": None,
        "feasible": False, "direction": "NOT_ESTABLISHED"}
    if not targets:
        return summary
    # These extremes retain unknowns in both groups and the per-target disclosure boundary.
    limits = [0., 0.]
    for target, history in zip(targets, histories):
        range_ref = bounds(counts(history)) or [0., 1.]
        range_target = bounds(counts([target]))
        limits[0] += range_target[0] - range_ref[1]
        limits[1] += range_target[1] - range_ref[0]
    summary["difference_censoring_bounds"] = [v / len(targets) for v in limits]

    def difference(t_weights, b_weights):
        total, weight = 0., 0
        present = set()
        for target, history in zip(targets, histories):
            w = t_weights[target["series_id"]]
            if w == 0 or target["label"] == "UNKNOWN":
                continue
            b_yes = b_known = 0
            for base in history:
                bw = b_weights[base["series_id"]]
                if base["label"] != "UNKNOWN":
                    b_known += bw
                    b_yes += bw * (base["label"] == "YES")
            if not b_known:
                return None
            total += w * ((target["label"] == "YES") - b_yes / b_known)
            weight += w
            present.add(cell(target))
        return total / weight if weight and present == set(cells) else None

    estimate = difference(Counter(t_ids), Counter(b_ids))
    summary["observed_difference"] = estimate
    if not b_ids:
        return summary
    rng = random.Random(SEED)
    draws = []
    for _ in range(RESAMPLES):
        diff = difference(Counter(rng.choices(t_ids, k=len(t_ids))), Counter(rng.choices(b_ids, k=len(b_ids))))
        if diff is not None:
            draws.append(diff)
    summary.update(bootstrap_used=len(draws), bootstrap_attempted=RESAMPLES, bootstrap_fraction=len(draws) / RESAMPLES)
    if estimate is None or not draws or min(len(t_ids), len(b_ids)) < 2:
        return summary
    draws.sort()
    def quantile(p):
        pos = p * (len(draws) - 1)
        return draws[math.floor(pos)] + (draws[math.ceil(pos)] - draws[math.floor(pos)]) * (pos % 1)
    ci = [quantile(.025), quantile(.975)]
    summary["interval95"] = ci
    summary["feasible"] = (len(t_ids) >= 8 and known_target >= 15 and len(b_ids) >= 20
                           and all(min(g["YES"], g["NO"]) > 0 for g in (t_labels, b_labels)))
    low, high = summary["difference_censoring_bounds"]
    if summary["feasible"] and (min(low, ci[0]) > 0 or max(high, ci[1]) < 0):
        summary["direction"] = "HIGHER" if low > 0 else "LOWER"
    return summary


def scan(item, *, confirmation=False):
    sid, schedule, catalog, selected = item
    name = f"lol/events_{sid}_grid.jsonl.zst"
    if (sid in src.REGRESSION or schedule["file"] != name
            or (not confirmation and schedule["scheduled_start"][:10] >= "2026-02-27")):
        raise ValueError("EARLY_ARCHIVE_REQUIRED")
    pre = src.read(src.PREFLIGHT / "series" / f"{sid}.json")
    checksum = src.read(src.PREFLIGHT / "integrity" / f"{sid}.json")["sha256"]
    if (pre["source_path"] != name or pre["source_commit"] != src.COMMIT or pre["sha256"] != checksum
            or pre["reader"]["compressed_sha256"] != "sha256:" + checksum):
        raise ValueError("PREFLIGHT_IDENTITY_MISMATCH")
    valid = {s["ordinal"] for s in pre["sessions"] if s["status"] == "VALID_ENDED"
             and pre["status"] in ("COMPLETE", "COMPLETE_WITH_EXCLUDED_SESSIONS")}
    windows, maps = {}, {}
    for game in catalog:
        key = int(game["session"]), game["game_id"]
        if key not in selected:
            continue
        ids = [game[f"team{i}_id"] for i in (1, 2)]
        if key in maps or ids != selected[key]["teams"] or int(game["game_number"]) != selected[key]["game_number"]:
            raise ValueError("CATALOG_MAP_MISMATCH")
        maps[key] = game
        if key[0] in valid and game["session_valid"].lower() == "true":
            windows[key] = DragonWindow(key[1], ids)
    if maps.keys() != selected.keys():
        raise ValueError("SELECTED_MAP_MISSING")

    reader = GridArchiveReader(src.SOURCE / name, src.COMMIT, name)
    latest = first_draft = None
    segment = 0
    deliveries = Deliveries()
    conflict = False
    for envelope in reader.iter_envelopes():
        record = envelope.to_dict()
        if str(record.get("seriesId")) != sid:
            raise ValueError("ARCHIVE_SERIES_MISMATCH")
        ts = src.timestamp(record["occurredAt"])
        latest = max(latest or ts, ts)
        for _, event in deliveries.unique_events(record, envelope.raw_sha256):
            if event is None:
                conflict = True
                continue
            if event["type"] == "grid-started-feed":
                segment += 1
            if segment not in valid:
                continue
            if event["type"] in ("team-picked-character", "team-banned-character") and first_draft is None:
                first_draft = ts
            # A linked reversal can omit game state. Each session window binds it by event ID.
            for (ordinal, _), w in windows.items():
                if ordinal == segment:
                    w.observe(event, envelope.line_number)
    if not reader.stats.completed or reader.stats.compressed_sha256 != "sha256:" + checksum:
        raise ValueError("ARCHIVE_INTEGRITY_OR_EOF")
    result = []
    for key, g in maps.items():
        w = windows.get(key)
        for i in (1, 2):
            team = g[f"team{i}_id"]
            if conflict:
                label = DragonResult("UNKNOWN", "SOURCE_DELIVERY_CONFLICT")
            elif w:
                label = w.result(team)
            else:
                label = DragonResult("UNKNOWN", "INVALID_SESSION")
            result.append({"series_id": sid, "game_id": key[1], "session": key[0], "team": team,
                "teams": selected[key]["teams"], "side": g[f"team{i}_side"].lower(), "number": int(g["game_number"]),
                "league": schedule["event"], "start": min(src.timestamp(schedule["scheduled_start"]), first_draft or math.inf),
                "released": latest + 86400, "label": label.label, "reason": label.reason, "gap": w.max_gap if w else None,
                "cutoff_seconds": 600, "available_line": label.available_line, "witness_seconds": label.witness_seconds,
                "cutoff_line": w.cutoff_line if w else None, "archive_sha256": checksum})
    return result


def aggregate(rows):
    gap = { (r["series_id"], r["session"], r["game_id"]): r["gap"] for r in rows }
    gaps = list(gap.values())
    labels = counts(rows)
    positive_maps = Counter((r["series_id"], r["session"], r["game_id"]) for r in rows if r["label"] == "YES")
    return {"series": len({r["series_id"] for r in rows}), "maps": len(gaps), "team_maps": len(rows),
            "labels": labels, "known": len(rows) - labels["UNKNOWN"], "frequency_bounds": bounds(labels),
            "reasons": dict(sorted(Counter(r["reason"] for r in rows).items())),
            "raw_dual_positive_maps": sum(v == 2 for v in positive_maps.values()),
            "clock_bracket_missing_maps": gaps.count(None),
            "clock_gap_over_30_maps": sum(v is not None and v > 30 for v in gaps),
            "max_bracketed_gap_seconds": max((v for v in gaps if v is not None), default=None)}


def compute():
    selection = verify_inputs()
    selected = defaultdict(dict)
    membership = {}
    for group in ("development", "portability"):
        for r in selection[group]:
            key = r["session"], r["game_id"]
            selected[r["series_id"]][key] = r
            membership[r["series_id"], *key] = group
    comp = set(selection["comparison_series"])
    catalog = src.catalog(set(selected) | comp)
    schedule = src.schedule()
    for sid in comp:
        for g in catalog[sid]:
            key = int(g["session"]), g["game_id"]
            selected[sid][key] = {"teams": [g[f"team{i}_id"] for i in (1, 2)], "game_number": int(g["game_number"])}
    with ProcessPoolExecutor(max_workers=2) as workers:
        rows = [row for part in workers.map(scan, [(sid, schedule[sid], catalog[sid], games)
                                                   for sid, games in sorted(selected.items())]) for row in part]
    groups = defaultdict(list)
    for r in rows:
        group = membership.get((r["series_id"], r["session"], r["game_id"]))
        if group:
            groups[group].append(r)
    report = {k: aggregate(groups[k]) for k in ("development", "portability")}
    report["cloud9_focal"] = aggregate([r for r in groups["development"] if r["team"] == TEAM])
    report["cloud9_opposing"] = aggregate([r for r in groups["development"] if r["team"] != TEAM])
    report["comparison"] = compare([r for r in rows if r["series_id"] in comp or TEAM in r["teams"]],
                                    TEAM, COMPETITION, CUTOFF)
    return rows, report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true", help="Persist registered private evidence with digest readback.")
    args = parser.parse_args()
    os.umask(0o077)
    rows, summary = compute()
    summary["registration_sha256"] = src.digest(RUN / "registration.json")
    if args.save:
        for name, payload in (("dragon-early-rows-v3.json", rows), ("dragon-aggregates-v3.json", summary)):
            path = RUN / name
            v2.immutable_json(path, payload)
            if src.read(path) != payload:
                raise ValueError("EXISTING_EVIDENCE_DIFFERS")
    print(json.dumps(summary, indent=2, sort_keys=True))
