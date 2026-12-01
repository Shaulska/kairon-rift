"""Measure reducer.apply on deterministic, independently fictional envelopes.

Run with the project's pinned Python. Input construction, a final snapshot and a
separate 2,000-envelope cProfile pass are outside the apply wall-clock samples.
The state shape stays fixed while file identities and the purchase ledger grow.
"""
from __future__ import annotations

import cProfile
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import platform
import pstats
from time import perf_counter

from rift_oracle.adapters.grid.envelopes import StagedEnvelope, freeze_json
from rift_oracle.adapters.grid.reconstruct import GridStateReducer, ReconstructionLimits


COMMIT = "b" * 40
PATH = "fictional/scaling.jsonl.zst"
SERIES = "fictional-scaling"
SIZES = (2_000, 4_000, 8_000)


def fictional_envelope(line: int) -> StagedEnvelope:
    event = {"id": line, "type": "player-updated-state", "includesFullState": False}
    if line == 1:
        players = [{"id": p, "money": 0, "inventory": ["fictional-item"] * 6}
                   for p in range(10)]
        event.update(type="grid-started-feed", includesFullState=True, seriesState={
            "id": SERIES, "games": [{"id": 1, "teams": [{"id": 1, "players": players}]}]})
    elif line % 8 == 2:
        event["type"] = "player-purchased-item"
    elif line % 8 == 3:
        event.update(type="player-!purchased-item", revertedEventId=line - 1)
    elif line % 4 == 0:
        player = {"id": (line // 4) % 10, "money": line}
        event["seriesState"] = {"games": [{"id": 1, "teams": [{"id": 1, "players": [player]}]}]}
    payload = {"id": line, "seriesId": SERIES, "sequenceNumber": line, "events": [event]}
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return StagedEnvelope(COMMIT, PATH, line, "sha256:" + hashlib.sha256(raw).hexdigest(),
                          "2030-01-01T00:00:00Z", freeze_json(payload))


def measure(envelopes: list[StagedEnvelope]) -> dict:
    reducer = GridStateReducer(SERIES, COMMIT, PATH)
    started = perf_counter()
    for envelope in envelopes:
        reducer.apply(envelope)
    applied = perf_counter()
    snapshot = reducer.snapshot()
    snapped = perf_counter()
    size = len(envelopes)
    ledger = snapshot["purchase_ledger"]
    players = snapshot["observed_state"]["games"][0]["teams"][0]["players"]
    if (snapshot["accepted_events_n"] != size or len(ledger) != size // 8
            or any(not purchase["reversed"] for purchase in ledger)
            or players[(size // 4) % 10]["money"] != size):
        raise ValueError("fictional replay result differs from workload expectations")
    corpus = hashlib.sha256()
    for envelope in envelopes:
        corpus.update(envelope.raw_sha256.encode("ascii"))
    return {"envelopes": size, "apply_wall_s": round(applied - started, 6),
            "final_snapshot_wall_s": round(snapped - applied, 6),
            "purchase_rows": len(ledger), "corpus_sha256": corpus.hexdigest(),
            "semantic_hash": snapshot["semantic_hash"]}


def profiled_operations(envelopes: list[StagedEnvelope]) -> dict:
    """Count/time calls on a separate replay; inclusive times overlap."""
    profile = cProfile.Profile()
    reducer = GridStateReducer(SERIES, COMMIT, PATH)
    with profile:
        for envelope in envelopes:
            reducer.apply(envelope)
        reducer.snapshot()
    operations = {}
    json_by_caller = {}
    for (path, _, name), (_, calls, own, cumulative, callers) in pstats.Stats(profile).stats.items():
        module = Path(path).name
        if module == "reconstruct.py" and not name.startswith("<"):
            label = f"reducer.{name}"
        elif module == "copy.py" and name == "deepcopy":
            label = "copy.deepcopy"
        elif module == "envelopes.py" and name == "to_dict":
            label = "StagedEnvelope.to_dict"
        elif path.endswith("/json/__init__.py") and name == "dumps":
            label = "json.dumps"
            for (_, _, caller), (_, count, _, elapsed) in callers.items():
                json_by_caller[caller] = {"calls": count, "inclusive_s": round(elapsed, 6)}
        elif "_hashlib" in name and ("sha256" in name or "hexdigest" in name):
            label = name
        else:
            continue
        operations[label] = {"calls_including_recursion": calls, "self_s": round(own, 6),
                             "inclusive_s": round(cumulative, 6)}
    return {"envelopes": len(envelopes), "operations": operations,
            "json_dumps_by_caller": json_by_caller}


def main() -> None:
    inputs = [fictional_envelope(line) for line in range(1, max(SIZES) + 1)]
    measure(inputs[:32])  # Warm up the same path before measuring any size.
    report = {"workload": "fictional-fixed-state-growing-history-v1",
              "python": platform.python_version(), "system": platform.system(),
              "os_version": platform.mac_ver()[0] or platform.release(),
              "machine": platform.machine(), "limits": asdict(ReconstructionLimits()),
              "samples": [measure(inputs[:size]) for size in SIZES],
              "profile": profiled_operations(inputs[:min(SIZES)])}
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
