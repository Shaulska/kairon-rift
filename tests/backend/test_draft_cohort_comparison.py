"""PA35. Exercise the same comparison command that produces the evidence report."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]


def run_report(*filters, focal_champion=True):
    if focal_champion:
        filters = ("--champion", "C07", *filters)
    result = subprocess.run(
        [sys.executable, "scripts/compare_draft_cohorts.py", "synthetic", *filters],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_side_swap_preserves_the_later_blind_pick_and_filters_independently():
    # Both paired maps keep team B second. Only Blue/Red changes between them.
    for side in ("BLUE", "RED"):
        paired = run_report("--cutoff", "2026-11-21T10:00:00Z",
                            "--side", side, "--priority", "SECOND")["patches"]["fixture-1"]
        assert (paired["eligible_picks"], paired["classifiable_picks"], paired["blind"]) == (1, 1, 1)

    red = run_report("--side", "RED", "--priority", "SECOND")["patches"]["fixture-1"]
    blue = run_report("--side", "BLUE", "--priority", "SECOND")["patches"]["fixture-1"]
    first = run_report("--side", "RED", "--priority", "FIRST")["patches"]["fixture-1"]
    assert (red["blind"], red["revealed"], red["eligible_picks"]) == (1, 0, 1)
    assert (blue["blind"], blue["revealed"], blue["eligible_picks"]) == (1, 1, 2)
    assert (first["blind"], first["revealed"], first["eligible_picks"]) == (1, 0, 1)


def test_flex_missing_roles_and_gaps_stay_in_coverage_and_out_of_blind_denominator():
    report = run_report()
    old, new = (report["patches"][p] for p in ("fixture-1", "fixture-2"))
    assert (old["blind"], old["revealed"], old["blind_pick_percent"]) == (3, 1, 75)
    assert (new["blind"], new["revealed"], new["ambiguous"], new["unknown"]) == (0, 1, 2, 2)
    assert (new["classifiable_picks"], new["eligible_picks"]) == (1, 5)
    assert (new["blind_pick_percent"], new["classification_coverage_percent"]) == (0, 20)
    assert new["known_other_role_picks"] == 1
    assert new["maps_with_known_priority"] == 5
    assert new["maps"] == 6


def test_cutoff_excludes_later_receipts_and_zero_denominator_is_unavailable():
    report = run_report("--cutoff", "2026-11-27T10:00:00Z")
    old, new = (report["patches"][p] for p in ("fixture-1", "fixture-2"))
    assert old["maps"] == 4
    assert new["maps"] == 1
    assert new["eligible_picks"] == 1
    assert new["ambiguous"] == 1
    assert new["blind_pick_percent"] is None
    assert new["classification_coverage_percent"] == 0
    assert new["date_range_utc"] == ["2026-11-27", "2026-11-27"]


def test_real_inventory_counts_only_matching_segment_and_valid_completed_maps():
    from scripts.compare_draft_cohorts import inventory_by_patch

    series = [{"series_id": name, "event": event, "stage": stage}
              for name, event, stage in (
                  ("base", "league", "summer"), ("also", "league", "summer"),
                  ("wrong-stage", "league", "spring"), ("wrong-league", "other", "summer"),
              )]

    def game(key, series_id, patch, **changes):
        return {"title": "lol", "series_id": series_id, "session": "1", "game_id": key,
                "patch": patch, "started_at": "2025-07-10T20:00:00-06:00",
                "finished": "true", "session_valid": "true", **changes}

    games = [game("one", "base", "p1"), game("two", "also", "p2"),
             game("three", "wrong-stage", "p1"), game("four", "wrong-league", "p1"),
             game("five", "base", "p1", session_valid="false"),
             game("six", "also", "p2", finished="false")]
    result = inventory_by_patch(series, games, reference="base", pinned={"base", "wrong-stage"})
    assert result["segment_series"] == 2
    assert result["patches"]["p1"]["completed_valid_maps"] == 1
    assert result["patches"]["p2"]["completed_valid_maps"] == 1
    assert result["patches"]["p1"]["maps_in_pinned_feeds"] == 1
    assert result["patches"]["p2"]["maps_in_pinned_feeds"] == 0
    assert result["patches"]["p1"]["date_range_utc"] == ["2025-07-11", "2025-07-11"]


def test_role_wide_percentage_requires_own_confirmed_role_even_for_an_opening_flex():
    report = run_report(focal_champion=False)
    old, new = (report["patches"][p] for p in ("fixture-1", "fixture-2"))
    assert (old["blind"], old["revealed"], old["classifiable_picks"]) == (4, 2, 6)
    assert (new["blind"], new["revealed"], new["ambiguous"], new["unknown"]) == (2, 1, 3, 3)
    assert new["own_flex_picks"] == 2
    assert new["eligible_picks"] == 9
    assert new["blind_pick_percent"] == pytest.approx(200 / 3)


def synthetic_source():
    return json.loads((ROOT / "fixtures/synthetic/draft_cohort_v1.json").read_bytes())


@pytest.mark.parametrize("blue", [None, "unrecognized-team"])
def test_unresolved_side_does_not_place_an_actor_in_either_color_filter(blue):
    from rift_oracle.draft_cohort import compare

    source = synthetic_source()
    source["maps"] = [dict(source["maps"][0], blue=blue)]
    assert compare(source)["patches"]["fixture-1"]["blind"] == 1
    for side in ("BLUE", "RED"):
        result = compare(source, side=side)["patches"]["fixture-1"]
        assert result["maps_with_known_side"] == 0
        assert result["eligible_picks"] == 0


@pytest.mark.parametrize("bad_action", [[3, "pick", "A", "C09"], [4, "pick", "A", "C07"]])
def test_duplicate_slots_and_duplicate_champions_cannot_enter_ordered_counts(bad_action):
    from rift_oracle.draft_cohort import compare

    source = synthetic_source()
    source["prefixes"]["later-blind"]["actions"].append(bad_action)
    with pytest.raises(ValueError, match="Conflicting draft"):
        compare(source)


def test_conflicting_role_evidence_at_one_cutoff_is_unknown():
    from rift_oracle.draft_cohort import compare

    source = synthetic_source()
    source["maps"] = [source["maps"][0]]
    source["prefixes"]["later-blind"]["role_updates"] = [
        {"after_slot": 2, "champion": "C01", "roles": ["MID"]},
        {"after_slot": 2, "champion": "C01", "roles": ["TOP"]},
    ]
    counts = compare(source, champion="C07")["patches"]["fixture-1"]
    assert (counts["eligible_picks"], counts["unknown"], counts["classifiable_picks"]) == (1, 1, 0)
