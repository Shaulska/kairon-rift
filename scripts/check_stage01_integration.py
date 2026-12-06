"""Verify frozen Elo parity and the two historical observer episodes."""
from __future__ import annotations

import argparse
from collections.abc import Mapping
from contextlib import closing
from datetime import UTC, datetime
import json
import math
import os
from pathlib import Path
import sys
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rift_contracts.models import DecisionContext, ModelResult
from rift_oracle.adapters.grid import GridArchiveReader
from rift_oracle.adapters.grid.coaching import DraftHistory, observed_game, project_frame
from rift_oracle.adapters.grid.reconstruct import GridStateReducer
from rift_oracle.domain import digest
from rift_oracle.stage01_episode import WindowMark, load_episode
from rift_oracle.stage01_model import FEATURES, MODEL, Stage01Scorer, frozen_context
from scripts import stage01_grid_extract as src
from scripts import stage01_grid_research as study

WEIGHTS = src.RUN / "m01-integration.json"
PARITY = src.RUN / "m01-parity.json"
TOLERANCE = 1e-12


def same_probability(actual, expected):
    if not math.isclose(actual, expected, rel_tol=0, abs_tol=TOLERANCE):
        raise RuntimeError("M01_PARITY_FAILED")


def prepare():
    freeze = src.read(src.RUN / "freeze.json")
    sources = src.RUN / "frozen-sources"
    fixed_names = {"stage01_grid_extract.py", "stage01_grid_research.py", "uv.lock", "STAGE01_GRID_PROTOCOL.md"}
    if (src.digest(src.RUN / "freeze.json") != "0bfce83f983c861146ee9bb34ddf67461570c71e8d1129123936d756d2d1629d"
            or any(src.digest((sources if name in fixed_names else src.RUN) / name) != expected
                   for name, expected in freeze.items())):
        raise RuntimeError("WF077_FROZEN_INPUT_CHANGED")
    if src.read(src.RUN / "opened.json")["freeze"] != src.digest(src.RUN / "freeze.json"):
        raise RuntimeError("WF077_OPENING_MISMATCH")
    archive = load_episode(src.SOURCE)
    mark = archive.objective
    final = src.read(src.RUN / "final-projection.json")
    selected = next(s for s in final if s["id"] == archive.series)
    registration = src.read(src.RUN / "registration.json")
    if archive.series not in registration["parts"]["final"]:
        raise RuntimeError("CASE_OUTSIDE_FINAL_PARTITION")
    extractor_version = freeze["stage01_grid_extract.py"][:16]
    development = {p: src.read(src.RUN / f"{p}-{extractor_version}.json")["rows"] for p in src.PARTS[:-1]}
    rows, _ = study.temporal_rows(development | {"final": [selected]})
    index = next(i for i, game in enumerate(selected["maps"]) if game["number"] == mark.game_number)
    feature_row = rows["final"][index]
    stored = src.read(src.RUN / "individual-predictions.json")
    candidates = [i for i, row in enumerate(stored["labels_and_context"]) if row["id"] == archive.series]
    position = candidates[index]
    if feature_row["x"] != stored["labels_and_context"][position]["x"]:
        raise RuntimeError("WF077_FEATURE_MISMATCH")
    expected = stored["predictions"]["elo"][position]

    inputs = {"versions": {"dataset": f"grid-{src.COMMIT}", "features": FEATURES,
                          "split": "split-" + freeze["registration.json"], "model": MODEL,
                          "scope": "observer-historical-pre-draft"},
              "rating_difference": float(feature_row["x"][0] * 400)}
    context = frozen_context(archive.series, mark.game, mark.game_number,
                             datetime.fromtimestamp(selected["start"], UTC).isoformat(),
                             src.EDGES[-1] + "T00:00:00Z", digest(inputs), inputs["versions"]["dataset"])
    artifact = inputs | {"context": context.model_dump(mode="json")}
    if src.read(WEIGHTS) != artifact:
        raise RuntimeError("M01_EXISTING_ARTIFACT_DIFFERS")
    probability = Stage01Scorer(WEIGHTS).research_probability(context)
    same_probability(probability, expected)
    result = {"absolute_tolerance": TOLERANCE, "wf077_elo": expected, "batch_elo": probability,
              "weights_sha256": src.digest(WEIGHTS), "wf077_freeze_sha256": src.digest(src.RUN / "freeze.json")}
    if src.read(PARITY) != result:
        raise RuntimeError("M01_EXISTING_PARITY_DIFFERS")
    print(json.dumps({"batch_matches_WF077": True, "absolute_error": abs(probability - expected)}))


def prepare_window():
    from stage01b_register import RUN, verify_inputs, v2

    selection = verify_inputs()
    allowed = {(r["series_id"], r["session"], r["game_id"]): r for group in ("development", "portability")
               for r in selection[group]}
    early = {sid for part in ("train", "tune", "cal") for sid in src.read(src.RUN / "registration.json")["parts"][part]}
    rows = [r for r in src.read(RUN / "dragon-early-rows-v3.json")
            if (r["series_id"], r["session"], r["game_id"]) in allowed
            and r["series_id"] in early - src.REGRESSION and r["session"] == 1 and r["label"] == "NO"
            and r["reason"] == "AUTHORITATIVE_FULL_STATE" and r["witness_seconds"] > 600
            and r["cutoff_line"] < r["available_line"]]
    if not rows:
        raise RuntimeError("EARLY_POST_CUTOFF_WITNESS_UNAVAILABLE")
    # Exercise the exact target clock and prefer an actual witness beyond the old deadline.
    for row in sorted(rows, key=lambda r: (r["witness_seconds"] <= 660, r["series_id"], r["number"], r["team"])):
        logical = f"lol/events_{row['series_id']}_grid.jsonl.zst"
        reader = GridArchiveReader(src.SOURCE / logical, src.COMMIT, logical)
        with closing(reader.iter_envelopes()) as stream:
            env = next(e for e in stream if e.line_number == row["cutoff_line"])
            if reader.stats.compressed_sha256 != "sha256:" + row["archive_sha256"]:
                raise RuntimeError("WINDOW_ARCHIVE_CHANGED")
            clocks = [(g.get("clock") or {}).get("currentSeconds") for e in env.data["events"]
                      for g in (e.get("seriesState") or {}).get("games") or () if g.get("id") == row["game_id"]]
            if clocks and clocks[-1] == 600:
                break
    else:
        raise RuntimeError("EXACT_600_PREFIX_UNAVAILABLE")
    registered_map = allowed[row["series_id"], row["session"], row["game_id"]]
    if row["teams"] != registered_map["teams"] or row["number"] != registered_map["game_number"]:
        raise RuntimeError("WINDOW_REGISTERED_MAP_MISMATCH")
    mark = WindowMark(source=f"lol/events_{row['series_id']}_grid.jsonl.zst", source_commit=src.COMMIT,
                      archive_sha256=row["archive_sha256"], session=row["session"], game=row["game_id"],
                      game_number=row["number"], earlier_line=row["cutoff_line"], cursor=row["available_line"],
                      teams=tuple(row["teams"]), team=row["team"], perspective="OBSERVER",
                      basis="VIRTUAL_FILE_ORDER", historical_receipt=None, cutoff_seconds=600,
                      witness_seconds=row["witness_seconds"])
    v2.immutable_json(RUN / "negative-episode.json", mark.model_dump(mode="json"))
    if load_episode(src.SOURCE, window=True).objective != mark:
        raise RuntimeError("WINDOW_READBACK_MISMATCH")
    print(json.dumps({"registered_early_replay_mark_verified": True}))


def original_frame(source, target):
    """Reconstruct an independent prefix from the verified source, with a fresh reducer."""
    mark = source.objective
    reducer = GridStateReducer(source.series, source.revision, source.logical_path)
    history = DraftHistory()
    reader = GridArchiveReader(source.path, source.revision, source.logical_path)
    with closing(reader.iter_envelopes()) as stream:
        for envelope in stream:
            for event in reducer.apply(envelope):
                if event["type"] in ("team-picked-character", "team-banned-character"):
                    history.observe(event)
            if envelope.line_number == target:
                if reader.stats.compressed_sha256 != "sha256:" + source.sha256:
                    raise RuntimeError("SOURCE_CHANGED")
                snapshot = reducer.snapshot()
                frame = project_frame(snapshot, history, mark.game_number, "In game", target)
                if isinstance(mark, WindowMark):
                    game = observed_game(snapshot, history, mark.game_number)
                    team = next(t for t in game["teams"] if t["id"] == mark.team)
                    side = team["side"].title()
                    if target == mark.cursor:
                        if not raw_absence_witness(envelope.data["events"], mark, frame.clock_seconds):
                            raise RuntimeError("INDEPENDENT_FULL_WITNESS_MISSING")
                        frame.checkpoint = f"{side} side dragon by 10:00 — absence confirmed"
                    else:
                        if frame.clock_seconds is None or frame.clock_seconds > 600:
                            raise RuntimeError("EARLIER_GAME_CLOCK_MISMATCH")
                        frame.checkpoint = f"{side} side dragon by 10:00 — unknown"
                else:
                    frame.dragon_observation = "CONFIRMED" if target == mark.cursor else "UNCONFIRMED"
                return frame
    raise RuntimeError("ORIGINAL_PREFIX_UNAVAILABLE")


def raw_absence_witness(events, mark, clock):
    """Read the actual full record at this line independently of the reducer and labeler."""
    for event in events:
        state = event.get("seriesState") or {}
        if event.get("includesFullState") is not True or state.get("valid") is not True:
            continue
        matches = [g for g in state.get("games") or () if g.get("id") == mark.game]
        if len(matches) != 1 or matches[0].get("started") is False:
            continue
        game = matches[0]
        if (clock is None or clock <= 600 or (game.get("clock") or {}).get("currentSeconds") != clock):
            continue
        teams = game.get("teams") or ()
        if len(teams) != 2 or {t.get("id") for t in teams} != set(mark.teams):
            continue
        objectives = next(t for t in teams if t["id"] == mark.team).get("objectives")
        if not isinstance(objectives, (tuple, list)) or any(
                not isinstance(o, Mapping) or not isinstance(o.get("type"), str) for o in objectives):
            continue
        dragons = [o for o in objectives if o["type"] in ("slayDragon", "slayElderDragon")
                   or (o["type"].startswith("slay") and o["type"].endswith("Drake"))]
        if (len({o["type"] for o in dragons}) == len(dragons)
                and all(type(o.get("completionCount")) is int and o["completionCount"] == 0 for o in dragons)):
            return True
    return False


def verify(port, *, window=False):
    receipt = src.read(PARITY)
    if receipt["absolute_tolerance"] != TOLERANCE or receipt["weights_sha256"] != src.digest(WEIGHTS):
        raise RuntimeError("M01_PARITY_RECEIPT_CHANGED")
    context = DecisionContext.model_validate(src.read(WEIGHTS)["context"])
    probability = Stage01Scorer(WEIGHTS).research_probability(context)
    same_probability(probability, receipt["batch_elo"])
    same_probability(probability, receipt["wf077_elo"])

    def post(path, body):
        req = Request(f"http://127.0.0.1:{port}/v1/retrospective{path}", json.dumps(body).encode(),
                      {"Content-Type": "application/json"})
        with urlopen(req, timeout=15) as response:
            if response.headers.get("Cache-Control") != "no-store":
                raise RuntimeError("CACHE_POLICY_MISMATCH")
            return json.load(response)

    body = context.model_dump(mode="json")
    result = ModelResult.model_validate(post("/map-strength", body))
    if (result != Stage01Scorer(WEIGHTS).result(context) or result.reason_codes != ["MODEL_NOT_ADMITTED"]
            or result.status != "NO_RECOMMENDATION" or result.estimate is not None):
        raise RuntimeError("APPLICATION_MODEL_RESULT_MISMATCH")
    mismatch = ModelResult.model_validate(post("/map-strength", body | {"game_no": context.game_no + 1}))
    if mismatch.reason_codes != ["MODEL_CONTEXT_UNSUPPORTED"]:
        raise RuntimeError("UNSUPPORTED_CONTEXT_ACCEPTED")

    source = load_episode(src.SOURCE, window=window)
    session = post("/replay", {"source": "HISTORICAL"})["session_id"]
    marks, earlier = [], None
    for command, cursor in zip(("earlier_cutoff", "later_cutoff", "earlier_cutoff"),
                               (*source.objective.cutoffs, source.objective.cutoffs[0])):
        view = post(f"/replay/{session}", {"command": command})
        frame = view["frame"]
        expected = original_frame(source, cursor).model_dump(mode="json")
        if ((view["cursor"], view["status"], view["perspective"], view["availability"]) !=
            (cursor, "PAUSED", "RETROSPECTIVE_OBSERVER", "VIRTUAL_FILE_ORDER") or frame != expected
            or frame["winner"] is not None or view["source_file_sha256"] != source.sha256):
            raise RuntimeError("APPLICATION_PREFIX_MISMATCH")
        if command == "earlier_cutoff":
            if earlier is not None and earlier != frame:
                raise RuntimeError("FUTURE_EVIDENCE_CHANGED_EARLIER_CARD")
            earlier = frame
        marks.append((frame["clock_seconds"], digest(frame)))
    return {"reloaded_absolute_error": abs(probability - receipt["batch_elo"]),
            "serving": result.status, "reason": result.reason_codes, "unsupported_context": mismatch.reason_codes,
            "episode": "early-negative" if window else "historical-positive",
            "clocks": [clock for clock, _ in marks], "verified_frame_sequence_sha256": digest(marks)}


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "prepare-window", "verify", "verify-window"))
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if args.mode == "prepare":
        prepare()
    elif args.mode == "prepare-window":
        prepare_window()
    else:
        print(json.dumps(verify(args.port, window=args.mode == "verify-window")))
