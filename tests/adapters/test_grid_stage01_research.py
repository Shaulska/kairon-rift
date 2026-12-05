"""Research temporal and observability regressions use fictional series only."""
from copy import deepcopy

import pytest

from scripts import stage01_grid_extract as source
from scripts import stage01_grid_research as research


def series(name, day, release, winner):
    return {"id": name, "start": source.timestamp(day + "T12:00:00Z"),
            "released": source.timestamp(release + "T12:00:00Z"), "teams": ["East", "West"],
            "maps": [{"number": 1, "y": winner, "patch": "fictional"}]}


def test_overlapping_series_and_reveal_at_forecast_stay_out_of_features():
    a = series("a", "2025-02-01", "2025-02-03", 1)
    b = series("b", "2025-02-03", "2025-02-05", 0)
    c = series("c", "2025-02-04", "2025-02-06", 0)
    rows, _ = research.temporal_rows({"train": [c,b,a]})
    assert rows["train"][0]["x"] == rows["train"][1]["x"] == [0,0,0]
    assert rows["train"][2]["x"][0] > 0
    a["maps"][0]["y"] = 0
    changed, _ = research.temporal_rows({"train": [a,b,c]})
    assert changed["train"][1]["x"] == rows["train"][1]["x"]
    assert changed["train"][2]["x"][0] < 0


def test_boundary_embargo_keeps_whole_series_and_final_history_is_frozen():
    crossing = series("cross", "2025-08-12", "2025-08-14", 1)
    crossing["maps"] *= 2
    f = series("f", "2026-03-01", "2026-03-03", 1)
    g = series("g", "2026-04-03", "2026-04-05", 0)
    parts = {"train":[crossing],"tune":[],"cal":[],"final":[f,g]}
    rows, lost = research.temporal_rows(parts)
    assert lost["train"] == {"series":1, "maps":2}
    assert rows["train"] == []
    assert all(row["cold"] and row["x"] == [0,0,0] for row in rows["final"])
    previous = deepcopy(rows["final"][1])
    f["maps"][0].update(y=0, patch="future", final_role="MID", next_pick="fictional")
    assert research.temporal_rows(parts)[0]["final"][1] == previous


def test_missing_objective_is_unknown_and_zero_requires_a_timed_counter():
    evidence = source.new_evidence()
    source.dragon(evidence,599,3,count=0)
    source.dragon(evidence,661,4,count=0)
    assert evidence["pos"] is None and evidence["zero"] is None
    source.dragon(evidence,602,5,count=0)
    assert evidence["zero"] == (602,5)
    source.dragon(evidence,605,6,count=1)
    source.dragon(evidence,610,7,count=0)
    assert evidence["bad"]


def test_sealed_partition_refuses_access_before_reading_a_feed(tmp_path, monkeypatch):
    monkeypatch.setattr(source,"RUN",tmp_path)
    with pytest.raises(RuntimeError, match="sealed"):
        source.extract_partition("final",{"parts":{"final":["fictional"]}})
