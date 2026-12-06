"""Fictional matched opportunity and whole-series bootstrap checks."""
from scripts.stage01_dragon_remediation import compare

SECONDS_PER_DAY = 86400


def row(sid, team, label, *, start=10, end=10, side="blue", number=1, teams=(), league="LCS - Split 1 2026"):
    return {"series_id": sid, "start": start * SECONDS_PER_DAY, "released": end * SECONDS_PER_DAY,
            "league": league, "team": team, "teams": teams or (team, "other"),
            "side": side, "number": number, "label": label}


def test_reference_strictly_precedes_each_target_and_never_includes_paired_opponent():
    rows = [row("focusA", "focus", "YES"), row("focusA", "other", "NO", teams=("focus", "other")),
            row("focusB", "focus", "NO", start=14, end=15), row("baseA", "a", "NO", start=1, end=3),
            row("baseB", "b", "YES", start=10, end=10), row("future", "b", "NO", start=21, end=22),
            row("wrong", "a", "YES", league="different")]
    r = compare(rows, "focus", "LCS - Split 1 2026", 20 * SECONDS_PER_DAY)
    assert (r["target_series"], r["reference_series"], r["target_known_maps"]) == (2, 2, 2)
    assert r["observed_difference"] == 0.25
    assert r["difference_censoring_bounds"] == [0.25, 0.25]
    assert 0 < r["bootstrap_used"] < 2000
    assert r["direction"] == "NOT_ESTABLISHED"


def test_missing_reference_stratum_and_censoring_are_visible_in_all_denominators():
    rows = [row("focusA", "focus", "UNKNOWN", number=2), row("focusB", "focus", "YES"),
            row("base", "a", "UNKNOWN", start=1, end=2)]
    r = compare(rows, "focus", "LCS - Split 1 2026", 20 * SECONDS_PER_DAY)
    assert (r["target_team_maps"], r["target_known_maps"], r["reference_team_maps"]) == (2, 1, 1)
    assert r["observed_difference"] is None and r["bootstrap_used"] == 0
    assert r["target_frequency_bounds"] == [0.5, 1]
    assert r["reference_frequency_bounds"] == [0, 1]
    assert r["strata"]["blue/2"]["reference_team_maps"] == 0
    assert not r["feasible"] and r["direction"] == "NOT_ESTABLISHED"


def test_count_supported_series_draws_when_point_estimate_lacks_early_reference():
    rows = [row("early", "focus", "YES", start=1, end=2), row("late", "focus", "NO", start=10),
            row("baseA", "a", "NO", start=3, end=4), row("baseB", "b", "YES", start=4, end=5)]
    result = compare(rows, "focus", "LCS - Split 1 2026", 20 * SECONDS_PER_DAY)
    assert result["observed_difference"] is None
    assert 0 < result["bootstrap_used"] < result["bootstrap_attempted"] == 2000
    assert result["strata"]["blue/1"]["target_maps_without_prior_known_reference"] == 1
    assert not result["feasible"] and result["direction"] == "NOT_ESTABLISHED"
