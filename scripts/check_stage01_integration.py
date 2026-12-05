"""Export the selected WF-077 Elo case and verify reload and historical replay."""
from __future__ import annotations

import argparse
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
from rift_oracle.adapters.grid.coaching import DraftHistory, project_frame
from rift_oracle.adapters.grid.reconstruct import GridStateReducer
from rift_oracle.domain import digest
from rift_oracle.stage01_episode import load_episode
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
    if freeze != {p.name: src.digest(p) for p in study.inputs() + [src.RUN / "development-models.pkl"]}:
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
    development = {p: src.read(src.projection_path(p))["rows"] for p in src.PARTS[:-1]}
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
    if WEIGHTS.exists():
        if src.read(WEIGHTS) != artifact:
            raise RuntimeError("M01_EXISTING_ARTIFACT_DIFFERS")
    else:
        src.publish(WEIGHTS, artifact)
    probability = Stage01Scorer(WEIGHTS).research_probability(context)
    same_probability(probability, expected)
    result = {"absolute_tolerance": TOLERANCE, "wf077_elo": expected, "batch_elo": probability,
              "weights_sha256": src.digest(WEIGHTS), "wf077_freeze_sha256": src.digest(src.RUN / "freeze.json")}
    if PARITY.exists():
        if src.read(PARITY) != result:
            raise RuntimeError("M01_EXISTING_PARITY_DIFFERS")
    else:
        src.publish(PARITY, result)
    print(json.dumps({"batch_matches_WF077": True, "absolute_error": abs(probability - expected)}))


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
                return project_frame(reducer.snapshot(), history, mark.game_number, "In game", target)
    raise RuntimeError("ORIGINAL_PREFIX_UNAVAILABLE")


def verify(port):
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
    if result != Stage01Scorer(WEIGHTS).result(context) or result.reason_codes != ["MODEL_NOT_ADMITTED"]:
        raise RuntimeError("APPLICATION_MODEL_RESULT_MISMATCH")
    mismatch = ModelResult.model_validate(post("/map-strength", body | {"game_no": context.game_no + 1}))
    if mismatch.reason_codes != ["MODEL_CONTEXT_UNSUPPORTED"]:
        raise RuntimeError("UNSUPPORTED_CONTEXT_ACCEPTED")

    source = load_episode(src.SOURCE)
    session = post("/replay", {"source": "HISTORICAL"})["session_id"]
    marks, earlier = [], None
    for command, cursor in zip(("earlier_cutoff", "later_cutoff", "earlier_cutoff"),
                               (*source.objective.cutoffs, source.objective.cutoffs[0])):
        view = post(f"/replay/{session}", {"command": command})
        frame = view["frame"]
        expected = original_frame(source, cursor).model_dump(mode="json")
        expected["dragon_observation"] = "CONFIRMED" if command == "later_cutoff" else "UNCONFIRMED"
        if ((view["cursor"], view["status"], view["perspective"], view["availability"]) !=
            (cursor, "PAUSED", "RETROSPECTIVE_OBSERVER", "VIRTUAL_FILE_ORDER") or frame != expected
            or view["source_file_sha256"] != source.sha256):
            raise RuntimeError("APPLICATION_PREFIX_MISMATCH")
        if command == "earlier_cutoff":
            if earlier is not None and earlier != frame:
                raise RuntimeError("FUTURE_EVIDENCE_CHANGED_EARLIER_CARD")
            earlier = frame
        marks.append({"line": cursor, "seconds": frame["clock_seconds"], "status": frame["dragon_observation"],
                      "frame_sha256": digest(frame), "source_game_time": True, "historical_receipt": None,
                      "freshness": "NOT_MEASURED_HISTORICAL", "team_visibility": "UNVERIFIED"})
    print(json.dumps({"reloaded_absolute_error": abs(probability - receipt["batch_elo"]),
                      "serving": result.reason_codes, "unsupported_context": mismatch.reason_codes,
                      "archive_sha256": source.sha256, "source_revision": source.revision,
                      "episode": marks, "session_id": session}))


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "verify"))
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if args.mode == "prepare":
        prepare()
    else:
        verify(args.port)
