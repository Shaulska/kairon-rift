"""Operation-specific feasibility, one opening, blind source inspection and agreement."""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import closing
from datetime import UTC, datetime
import json
import math
import os
from pathlib import Path

from rift_oracle.adapters.grid import GridArchiveReader
from rift_oracle.adapters.grid.dragon_window import is_dragon_action
from stage01_remediation_register import CLOUD9, V1, immutable_json, src, verify_v1
from stage01b_register import DRAFT_HASH, PROTOCOL, RUN, verify_inputs
from stage01_delivery import Deliveries

LABELS = ("YES", "NO", "UNKNOWN")
OPS = ("dragon", "draft", "comparison")


COVERAGE_PERCENT = 70
EARLY_GROUPS = ("development", "portability")


def dragon_coverage(labels):
    if set(labels) != set(LABELS) or any(type(n) is not int or n < 0 for n in labels.values()):
        return False
    known = labels["YES"] + labels["NO"]
    return min(labels["YES"], labels["NO"]) >= 5 and 100 * known >= COVERAGE_PERCENT * sum(labels.values())


def feasibility(operation, data):
    if operation == "dragon":
        if set(data) == set(EARLY_GROUPS):
            return all(dragon_coverage(data[group]) for group in EARLY_GROUPS)
        return dragon_coverage(data)
    if operation == "draft":
        return data["checked"] > 0 and data["outside"] == 0
    if operation == "comparison":
        strata = data["strata"]
        required = set(data.get("required_strata", ()))
        return bool(required) and set(strata) == required and all(a > 0 and b > 0 for a, b in strata.values()) and (
            data["target_series"] >= 8 and data["target_maps"] >= 15 and data["reference_series"] >= 20)
    raise ValueError("Unregistered operation")


def open_once(folder, operation, early, independent, binding):
    if not feasibility(operation, early):
        raise ValueError("EARLY_FEASIBILITY_FAILED")
    if not independent:
        raise ValueError("INDEPENDENT_FRAME_REQUIRED")
    path = folder / f"opened-{operation}.json"
    old = src.read(path) if path.exists() else {}
    record = {"opened_utc": old.get("opened_utc") or datetime.now(UTC).isoformat(),
              "operation": operation, "binding": binding, "early": early}
    immutable_json(path, record)
    return record


def exact_interval(k, n):
    """Two-sided 95% Clopper–Pearson interval for the registered primary sample."""
    if not n:
        return None
    def lower(x):
        if x == 0:
            return 0.0
        lo, hi = 0.0, 1.0
        for _ in range(60):
            mid = (lo + hi) / 2
            tail = sum(math.comb(n, j) * mid**j * (1-mid)**(n-j) for j in range(x, n+1))
            if tail < .025:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2
    return [lower(k), 1 - lower(n-k)]


def identity(row):
    return (row["series_id"], row["session"], row["game_id"], row["team_id"])


def assessment(maps, analyst, extractor, mechanics_verified, volume_passed):
    if not maps or len({m["series_id"] for m in maps}) != len(maps):
        raise ValueError("Primary sample must have one map per series")
    expected = set()
    for m in maps:
        if len(set(m["teams"])) != 2 or len(m["teams"]) != 2 or m["focal"] not in m["teams"]:
            raise ValueError("Invalid map identity")
        expected.update(identity(dict(m, team_id=t)) for t in m["teams"])
    def indexed(rows):
        by_key = {identity(r): r for r in rows}
        if (len(rows) != len(by_key) or set(by_key) != expected or
                any(r["label"] not in LABELS or not r["reason"] for r in rows)):
            raise ValueError("Answer file does not cover the registered team-maps")
        return by_key
    ref, pred = indexed(analyst), indexed(extractor)
    matrix = {a: {e: 0 for e in LABELS} for a in LABELS}
    reasons, classes = Counter(), Counter()
    matches = duals = known = 0
    for m in maps:
        labels = []
        for t in m["teams"]:
            key = identity(dict(m, team_id=t))
            a, e = ref[key]["label"], pred[key]["label"]
            matrix[a][e] += 1
            labels.append(e)
            if a != e:
                reasons[(ref[key]["reason"], pred[key]["reason"])] += 1
            if t == m["focal"] and a != "UNKNOWN":
                known += 1
                matches += a == e
                classes[a] += 1
        duals += labels.count("YES") == 2
    n = len(expected)
    available = sum(r["label"] != "UNKNOWN" for r in pred.values())
    agreement = matches / known if known else None
    interval = exact_interval(matches, known)
    verified = duals if mechanics_verified else None
    stops = []
    if agreement is not None and agreement < .85:
        stops.append("AGREEMENT_BELOW_85")
    if available / n < .5:
        stops.append("COVERAGE_BELOW_50")
    if verified is not None and verified / len(maps) > .02:
        stops.append("CONTRADICTIONS_ABOVE_2")
    decision = "REVISE_OR_COLLECT"
    if stops:
        decision = "STOP"
    elif len(classes) < 2:
        decision = "INSUFFICIENT_DATA"
    elif 100 * available >= COVERAGE_PERCENT * n and agreement >= .95 and interval[0] >= .9 and verified == 0:
        decision = "PROPOSE_LIMITED_REVIEW" if volume_passed else "METHOD_PASSED_PROFILE_VOLUME_INSUFFICIENT"
    return {"matrix": matrix, "coverage": [available,n], "reference_unknown": sum(matrix["UNKNOWN"].values()),
            "primary": {"matches": matches, "known": known, "classes": dict(classes),
                        "agreement": agreement, "interval": interval},
            "disagreement_reasons": [{"analyst": a, "extractor": e, "n": n} for (a,e),n in sorted(reasons.items())],
            "dual_yes_maps": duals, "maps": len(maps), "verified_contradictions": verified,
            "decision": decision, "stop_conditions": stops}


def required_comparison_cells(selection):
    """Reconstruct eligible target cells from the fixed frame independently of v2 labels."""
    from stage01_dragon_remediation import COMPETITION, CUTOFF
    schedule = src.schedule()
    targets = {r["series_id"] for r in selection["development"] if schedule[r["series_id"]]["event"] == COMPETITION}
    frozen = verify_v1()
    released = {}
    for part in ("train", "tune", "cal"):
        path = V1 / next(k for k in frozen if k.startswith(part + "-"))
        released.update({r["id"]: r["released"] for r in src.read(path)["rows"] if r["id"] in targets})
    catalog = src.catalog(targets)
    cells = set()
    keys = {(r["series_id"], r["session"], r["game_id"]) for r in selection["development"]}
    for sid, maps in catalog.items():
        if released[sid] >= CUTOFF:
            continue
        for game in maps:
            if (sid, int(game["session"]), game["game_id"]) in keys:
                i, = [i for i in (1, 2) if game[f"team{i}_id"] == CLOUD9]
                cells.add(f"{game[f'team{i}_side'].lower()}/{int(game['game_number'])}")
    return sorted(cells)


def freeze_feasibility(dragon_path, draft_path):
    selection = verify_inputs()
    dragon, draft = src.read(dragon_path), src.read(draft_path)
    registered = src.digest(RUN / "registration.json")
    if src.digest(draft_path) != DRAFT_HASH:
        raise ValueError("EARLY_DRAFT_REGISTRATION_MISMATCH")
    if (dragon_path.resolve() != (RUN / "dragon-aggregates-v3.json").resolve()
            or dragon["registration_sha256"] != registered):
        raise ValueError("EARLY_DRAGON_REGISTRATION_MISMATCH")
    labels = {}
    for group in ("development", "portability"):
        totals = dragon[group]["labels"]
        if sum(totals.values()) != 2 * len(selection[group]):
            raise ValueError("EARLY_DRAGON_COVERAGE_MISMATCH")
        labels[group] = totals
    comp = dragon["comparison"]
    strata = {key: [sum(value[f"{side}_labels"][c] for c in ("YES", "NO")) for side in ("target", "reference")]
              for key, value in comp["strata"].items()}
    operations = {"dragon": dict(labels), "draft": {k: draft["pilot"][k] for k in ("checked", "outside")},
                  "comparison": {"strata": strata, "required_strata": required_comparison_cells(selection),
                                 "target_series": comp["target_series"], "target_maps": comp["target_known_maps"],
                                 "reference_series": comp["reference_series"]}}
    files = [dragon_path, draft_path, PROTOCOL, src.ROOT / "uv.lock", RUN / "dragon-early-rows-v3.json",
             RUN / "registration.json", RUN / "selection.json",
             src.ROOT / "data_sources/riot_syndra_e_26_23_v1.json"]
    files += [src.ROOT / "scripts" / name for name in (
        "stage01_confirmation.py", "stage01_dragon_remediation.py", "stage01_draft_early.py", "stage01_draft_pilot.py",
        "stage01_grid_extract.py", "stage01_remediation_register.py", "stage01_delivery.py", "stage01b_register.py")]
    files += [src.ROOT / "backend/rift_oracle" / name for name in (
        "adapters/grid/dragon_window.py", "adapters/grid/envelopes.py", "adapters/grid/acquire.py",
        "stage01_identity.py", "patch_crosswalk.py")]
    path = RUN / "feasibility.json"
    frozen_utc = src.read(path)["frozen_utc"] if path.exists() else datetime.now(UTC).isoformat()
    immutable_json(path, {"frozen_utc": frozen_utc, "registration": registered, "operations": operations,
                          "mechanics_verified": False, "files": {str(p.resolve()): src.digest(p) for p in files}})
    print(json.dumps({"feasibility_sha256": src.digest(path), "early_pass": {
        name: feasibility(name, data) for name, data in operations.items()}}))


def bound_opening(operation):
    selection = verify_inputs()
    early_path = RUN / "feasibility.json"
    early = src.read(early_path)
    registered = src.digest(RUN / "registration.json")
    if early["registration"] != registered:
        raise ValueError("FEASIBILITY_REGISTRATION_MISMATCH")
    for path, sha in early["files"].items():
        if src.digest(Path(path)) != sha:
            raise ValueError("FROZEN_CODE_OR_EVIDENCE_CHANGED")
    # All partitions of this corpus contributed source prefixes to v1.
    exposed = {sid for ids in src.read(V1 / "registration.json")["parts"].values() for sid in ids}
    candidates = {r["series_id"] for r in selection["provisional"]}
    disjoint = candidates.isdisjoint(exposed | src.REGRESSION)
    independent = disjoint and selection["independence"] == "VERIFIED_UNTOUCHED"
    record = open_once(RUN, operation, early["operations"][operation], independent,
                       {"registration": registered, "feasibility": src.digest(early_path),
                        "implementation": src.digest(Path(__file__))})
    return selection["provisional"], record


def observer_lines(envelopes, mark, clock_limit, amendments=False):
    """Read raw evidence in physical order. A witness boundary is an event, even at equal clocks."""
    deliveries = Deliveries()
    session = 0
    boundary_passed = False
    capture_ids = set()
    previous_clock = None
    through_witness = clock_limit == "witness"
    for env in envelopes:
        record = env.to_dict()
        for index, e in deliveries.unique_events(record, env.raw_sha256):
            position = {"line": env.line_number, "event_index": index}
            if e is None:
                yield position | {"delivery_conflict": "SOURCE_DELIVERY_CONFLICT"}
                continue
            kind = e["type"]
            if kind == "grid-started-feed":
                session += 1
            if session != mark["session"]:
                if session > mark["session"] and not amendments:
                    return
                continue
            state = e.get("seriesState") or {}
            games = state.get("games") or ()
            relevant = [g for g in games if g.get("id") == mark["game_id"]]
            reverted = e.get("revertedEventId")
            undo = is_dragon_action(kind, "player-!completed-")
            linked = undo and reverted in capture_ids
            if not relevant and not linked:
                continue
            for game in relevant or [{}]:
                clock = (game.get("clock") or {}).get("currentSeconds")
                timed = type(clock) in (int, float) and math.isfinite(clock) and clock >= 0
                rollback_from = None
                active = len(relevant) == 1 and game.get("started") is not False and state.get("valid") is not False
                if timed and active:
                    rollback_from = previous_clock if previous_clock is not None and clock < previous_clock else None
                    previous_clock = clock
                full = e.get("includesFullState")
                entries = game.get("teams") or ()
                teams = [{"id": t.get("id"), "objectives": t.get("objectives")} for t in entries]
                if not through_witness and active and timed and clock > clock_limit:
                    boundary_passed = True
                if boundary_passed and not amendments:
                    return
                actor = e.get("actor") or {}
                actor_team = (actor.get("state") or {}).get("teamId")
                if (active and len(games) == 1 and is_dragon_action(kind, "player-completed-")
                        and actor_team in mark["teams"]):
                    capture_ids.add(e["id"])
                # The retrospective witness pass also exposes later counter corrections,
                # invalidations and undated captures; unrelated later play stays hidden.
                if boundary_passed and not (linked or undo or (timed and clock <= clock_limit)):
                    if not through_witness or not (full or state.get("valid") is False
                            or kind.startswith("player-completed-slay") or len(relevant) > 1
                            or any(t["objectives"] is not None for t in teams)
                            or len({t["id"] for t in teams}) != len(teams)):
                        continue
                yield position | {"clock": clock, "rollback_from": rollback_from, "event": kind, "event_id": e["id"],
                                  "reverted_event": reverted, "full": full, "state_valid": state.get("valid"),
                                  "game_started": game.get("started"), "games_count": len(games),
                                  "matching_games": len(relevant), "actor_id": actor.get("id"),
                                  "actor_team": actor_team, "teams": teams}
                if (through_witness and not boundary_passed and timed and clock >= 600 and full is True
                        and state.get("valid") is True and game.get("started") is not False and len(relevant) == 1
                        and len(teams) == 2 and {t["id"] for t in teams} == set(mark["teams"])):
                    clock_limit = clock
                    boundary_passed = True
                    if not amendments:
                        return


def make_observer(maps, index, clock_limit, amendments, step):
    mark = maps[index-1]
    sid = mark["series_id"]
    receipt = src.read(src.PREFLIGHT / "integrity" / f"{sid}.json")
    logical = f"lol/events_{sid}_grid.jsonl.zst"
    source = src.SOURCE / logical
    if receipt["path"] != logical or src.digest(source) != receipt["sha256"]:
        raise ValueError("SOURCE_IDENTITY_CHANGED")
    pre = src.read(src.PREFLIGHT / "series" / f"{sid}.json")
    if (pre["sha256"] != receipt["sha256"] or pre["source_commit"] != src.COMMIT
            or pre["source_path"] != logical or not pre["reader"]["completed"]):
        raise ValueError("PREFLIGHT_IDENTITY_MISMATCH")
    game, = [g for g in src.catalog({sid})[sid] if int(g["session"]) == mark["session"]
             and g["game_id"] == mark["game_id"]]
    session, = [s for s in pre["sessions"] if s["ordinal"] == mark["session"]]
    print(json.dumps({"archive_status": pre["status"], "session_status": session["status"],
                      "catalog_session_valid": game["session_valid"]}))
    # Print these local observations only on the independent analyst's terminal.
    reader = GridArchiveReader(source, src.COMMIT, logical)
    with closing(reader.iter_envelopes()) as events:
        for row in observer_lines(events, mark, clock_limit, amendments):
            print(json.dumps(row))
            if step:
                input("Next observation [Enter] ")


def answer_path(folder, path):
    if path.is_symlink() or path.resolve().parent != folder.resolve() or not path.is_file():
        raise ValueError("PRIVATE_ANSWER_FILE_REQUIRED")
    return path.resolve()


def load_sealed(folder, role):
    seal = src.read(folder / f"sealed-{role}.json")
    path = answer_path(folder, folder / seal["name"])
    if seal["opening"] != src.digest(folder / "opened-dragon.json") or src.digest(path) != seal["sha256"]:
        raise ValueError("ANSWER_SEAL_MISMATCH")
    return src.read(path)


def seal_answers(folder, maps, role, answers):
    analyst_seal = folder / "sealed-analyst.json"
    if role == "extractor" and not analyst_seal.is_file():
        raise ValueError("INDEPENDENT_PREPARATION_REQUIRED")
    path = answer_path(folder, answers)
    opening = src.digest(folder / "opened-dragon.json")
    checksum = src.digest(path)
    if role == "analyst":
        if path.name == "extractor-answers.json":
            raise ValueError("INDEPENDENT_PREPARATION_REQUIRED")
    else:
        prepared = folder / "extractor-preparation.json"
        analyst = src.read(analyst_seal)
        load_sealed(folder, "analyst")
        if (not prepared.exists() or path.name != "extractor-answers.json"
                or path.samefile(folder / analyst["name"])
                or src.read(prepared) != {"opening": opening, "answers": checksum,
                                          "analyst_seal": src.digest(analyst_seal)}):
            raise ValueError("INDEPENDENT_PREPARATION_REQUIRED")
    rows = src.read(path)
    assessment(maps, rows, rows, False, False)
    immutable_json(folder / f"sealed-{role}.json", {"sha256": checksum, "name": path.name, "opening": opening})


def generate_extractor(folder, maps):
    """Generate after an admitted opening and analyst seal. Keep all answers private."""
    from stage01_dragon_remediation import scan

    analyst_seal = folder / "sealed-analyst.json"
    analyst = src.read(analyst_seal)
    if analyst["opening"] != src.digest(folder / "opened-dragon.json"):
        raise ValueError("ANSWER_SEAL_MISMATCH")
    # Verify the source bytes of the seal without exposing analyst answers to extraction.
    if src.digest(answer_path(folder, folder / analyst["name"])) != analyst["sha256"]:
        raise ValueError("ANSWER_SEAL_MISMATCH")
    catalog = src.catalog({m["series_id"] for m in maps})
    schedule = src.schedule()
    answers = []
    for m in maps:
        sid = m["series_id"]
        selected = {(m["session"], m["game_id"]): m}
        for row in scan((sid, schedule[sid], catalog[sid], selected), confirmation=True):
            answers.append({k: row[k] for k in ("series_id", "session", "game_id", "label", "reason")}
                           | {"team_id": row["team"]})
    assessment(maps, answers, answers, False, False)
    path = folder / "extractor-answers.json"
    if path.is_symlink() or (path.exists() and path.samefile(folder / analyst["name"])):
        raise ValueError("INDEPENDENT_PREPARATION_REQUIRED")
    immutable_json(path, answers)
    immutable_json(folder / "extractor-preparation.json", {"opening": analyst["opening"],
                   "answers": src.digest(path), "analyst_seal": src.digest(analyst_seal)})


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    freeze = sub.add_parser("freeze", help="Bind the reviewed early aggregate files and implementation before opening.")
    freeze.add_argument("dragon_aggregate", type=Path)
    freeze.add_argument("draft_aggregate", type=Path)
    sub.add_parser("open").add_argument("operation", choices=OPS)
    inspect = sub.add_parser("observer")
    inspect.add_argument("index", type=int, help="one-based index in private selection")
    inspect.add_argument("--through", default="600", metavar="SECONDS|witness")
    inspect.add_argument("--amendments", action="store_true", help="Retrospective clock/reversal review")
    inspect.add_argument("--step", action="store_true", help="Advance one source event at a time")
    seal = sub.add_parser("seal")
    seal.add_argument("role", choices=("analyst","extractor"))
    seal.add_argument("answers", type=Path)
    sub.add_parser("generate-extractor", help="Write private extractor answers after the analyst seal.")
    sub.add_parser("compare")
    args = parser.parse_args()
    if args.cmd == "freeze":
        freeze_feasibility(args.dragon_aggregate, args.draft_aggregate)
        return
    if args.cmd == "open":
        bound_opening(args.operation)
        return
    maps, _ = bound_opening("dragon")
    if args.cmd == "observer":
        if not 1 <= args.index <= len(maps):
            parser.error("index outside registered frame")
        if args.through != "witness" and not args.through.isdecimal():
            parser.error("--through requires a nonnegative integer or witness")
        limit = "witness" if args.through == "witness" else int(args.through)
        make_observer(maps, args.index, limit, args.amendments, args.step)
    elif args.cmd == "seal":
        seal_answers(RUN, maps, args.role, args.answers)
    elif args.cmd == "generate-extractor":
        generate_extractor(RUN, maps)
    else:
        answers = [load_sealed(RUN, role) for role in ("analyst", "extractor")]
        gates = src.read(RUN / "feasibility.json")
        print(json.dumps(assessment(maps, *answers, gates["mechanics_verified"],
                                    feasibility("comparison", gates["operations"]["comparison"])), indent=2))


if __name__ == "__main__":
    main()
