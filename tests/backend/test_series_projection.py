"""Reachability, branch-local Fearless history and fictional observed denominators."""
from copy import deepcopy

import pytest

from rift_oracle import domain, fixture


AURORA, EMBER = fixture.TEAM_IDS


def assessment_at(state, required="C07", flexible="C21"):
    domain.assess_plan(state, state["workspace_id"], {"operation": "ASSESS", "intent": {
        "objective": "Keep a second river setup available.", "win_condition": "Control the objective entrances.",
        "priority": "Confirm visibility.", "fallback": "Play cross-map.", "pick_order": "FIRST", "window": "RIVER_09",
        "required_pick": required, "flexible_pick": flexible}})
    return state["assessment"]


def play_assessed_map(state, branch_id):
    domain.assess_plan(state, state["workspace_id"], {"operation": "SELECT", "branch_id": branch_id})
    plan = state["plan"]
    domain.activate_plan(state, plan["plan_id"], {"expected_plan_version": plan["plan_version"],
        "selected_revision": plan["plan_version"], "originating_context_hash": plan["originating_context_ref"]["context_hash"]})
    domain.replay_command(state, state["replay_session_id"], {"command": "seek", "cursor_game_ms": fixture.MAX_GAME_MS})
    domain.review_map(state, state["map_id"], {})
    domain.next_map(state, state["workspace_id"], {})


@pytest.mark.parametrize(("profile", "scores"), [
    ("rehearsal-bo5-a", [[[0, 0]], [[0, 1], [1, 0]], [[0, 2], [1, 1], [2, 0]],
                        [[1, 2], [2, 1]], [[2, 2]]]),
    ("connected-two-map-v1", [[[0, 0]], [[0, 1], [1, 0]], [[1, 1]]]),
])
def test_branch_picks_and_conditional_results_are_isolated_across_all_reachable_games(profile, scores):
    state = domain.new_state("ws-series", profile)
    assessment_at(state)
    original = deepcopy(state)
    view = domain.snapshot(state)["series_projection"]
    primary, substitute = view["branches"]
    assert view["role_feasibility"] == "UNKNOWN"
    assert view["confirmed_score"] == [0, 0]
    assert [g["reachable_scores"] for g in primary["games"]] == scores
    assert primary["games"][0]["assumed_winner_team_id"] != substitute["games"][0]["assumed_winner_team_id"]
    assert [g["fallback_status"] for g in primary["games"]] == ["RESERVED"] * (len(scores) - 1) + ["PICKED_NOW"]
    assert [g["fallback_status"] for g in substitute["games"]] == ["PICKED_NOW"] + ["UNAVAILABLE"] * (len(scores) - 1)
    for branch in (primary, substitute):
        prior = set()
        for index, game in enumerate(branch["games"]):
            available = set(game["available_by_team"][AURORA])
            assert available == set(game["available_by_team"][EMBER])
            assert available.isdisjoint(prior)
            all_picks = [pick for team in (AURORA, EMBER) for pick in game["picks_by_team"][team]]
            assert len(all_picks) == len(set(all_picks)) == 10 and set(all_picks) <= available
            if index:
                assert game["score_before"] == branch["games"][index - 1]["score_after"]
            assert game["score_before"] in game["reachable_scores"]
            assert game["score_after"][fixture.TEAM_IDS.index(game["assumed_winner_team_id"])] == (
                game["score_before"][fixture.TEAM_IDS.index(game["assumed_winner_team_id"])] + 1)
            prior.update(all_picks)
        assert max(branch["games"][-1]["score_after"]) == view["wins_required"]
    assert "C21" in primary["games"][-1]["picks_by_team"][AURORA]
    assert "C07" not in primary["games"][1]["available_by_team"][AURORA]
    assert "C07" in substitute["games"][1]["available_by_team"][AURORA]
    assert state == original


def test_a_hidden_sweep_and_a_hidden_decider_show_the_same_pre_map_evidence():
    snapshots = []
    for profile in ("rehearsal-bo5-a", "rehearsal-bo5-e"):
        state = domain.new_state("ws-series", profile)
        assessment_at(state)
        view = domain.snapshot(state)
        snapshots.append((view["series_projection"], view["later_map_meta"]))
    assert snapshots[0] == snapshots[1]


def test_reassessment_prunes_stale_openings_closed_paths_and_confirmed_picks():
    from rift_oracle.series_projection import project_series

    state = domain.new_state("ws-series", "rehearsal-bo5-a")
    old_assessment = deepcopy(assessment_at(state))
    play_assessed_map(state, "primary")
    opponent_pick = state["completed_maps"][0]["picks"][EMBER][0]
    assert project_series(state, old_assessment) is None
    actual = assessment_at(state, required="C22")
    assert project_series(state, {**actual, "cutoff": "2026-11-29T12:00:00Z"}) is None
    result = project_series(state, actual)
    assert result["start_game_no"] == 2 and result["series_context_version"] == 3
    for branch in result["branches"]:
        assert branch["games"][0]["reachable_scores"] == [[1, 0]]
        assert branch["games"][1]["reachable_scores"] == [[1, 1], [2, 0]]
        for game in branch["games"]:
            assert "C07" not in game["available_by_team"][AURORA]
            assert opponent_pick not in game["available_by_team"][EMBER]
    state["draft"]["actions"] = [actual["branches"][0]["actions"][0]]
    assert project_series(state, actual) is None
    state.update(stage="COMPLETE", scores={AURORA: 3, EMBER: 0})
    assert project_series(state, actual) is None


def test_decider_does_not_reserve_an_unused_pick_for_another_map():
    from rift_oracle.series_projection import project_series

    state = domain.new_state("ws-decider", "rehearsal-bo3-a")
    assessment_at(state)
    play_assessed_map(state, "primary")
    play_assessed_map(state, "substitute")
    primary, substitute = project_series(state, state["assessment"])["branches"]
    assert [game["fallback_status"] for game in primary["games"]] == ["UNUSED_AT_END"]
    assert [game["fallback_status"] for game in substitute["games"]] == ["PICKED_NOW"]


def test_later_map_observations_match_reached_games_patch_rules_format_score_and_cutoff():
    from rift_oracle.series_projection import later_map_meta

    state = domain.new_state("ws-meta", "rehearsal-bo5-a")
    assessment = assessment_at(state)
    meta = later_map_meta(state, assessment)
    assert meta["patch_id"] == "fixture-2" and meta["ruleset_id"] == "synthetic-global-bo5-v1"
    assert meta["max_games"] == 5 and meta["champion_id"] == "C21"
    cohorts = {(r["game_no"], tuple(r["score_before"])): r for r in meta["cohorts"]}
    fourth = cohorts[4, (2, 1)]
    assert fourth["reached_games"] == 3 and fourth["eligible_games"] == 2
    assert fourth["available_games"] == 1 and fourth["picked_games"] == 1
    assert fourth["game_ids"] == ["cohort-five-a-4", "cohort-five-b-4"]
    assert cohorts[4, (1, 2)]["eligible_games"] == 1
    assert cohorts[5, (2, 2)]["eligible_games"] == 1
    state["stage"] = "COMPLETE"
    assert later_map_meta(state, assessment) == meta
    unknown = later_map_meta(state, {**assessment, "intent": {**assessment["intent"], "flexible_pick": "C49"}})
    fourth_unknown = next(row for row in unknown["cohorts"] if row["game_no"] == 4 and row["score_before"] == [2, 1])
    assert fourth_unknown["reached_games"] == 3 and fourth_unknown["eligible_games"] == 0
    early = later_map_meta({**state, "history_cutoff": "2026-10-01T00:00:00Z"}, assessment)
    assert all(row["eligible_games"] == row["reached_games"] == 0 for row in early["cohorts"])
