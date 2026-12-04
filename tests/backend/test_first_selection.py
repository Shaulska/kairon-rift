"""Synthetic First Selection through the same workspace commands as the coach."""
from uuid import uuid4

import pytest

from rift_oracle import domain
from test_connected_workflow import activate, command, fill_draft, lock, post, seek
from test_series_projection import assessment_at, play_assessed_map


AURORA = "team-aurora"
EMBER = "team-ember"
FIRST_SELECTION = "rehearsal-first-selection-bo3"
UNRESOLVED = "rehearsal-first-selection-unresolved"


def test_unknown_side_retains_priority_and_branches_and_withholds_scouting():
    state = domain.new_state("ws-unknown-side", "rehearsal-first-selection-unknown-side")
    initial = domain.snapshot(state)
    selection = initial["draft"]["selection"]
    assert selection["blue_team_id"] is None and selection["red_team_id"] is None
    assert selection["side_missing_reason"] == "MAP_SIDE_UNRESOLVED"
    assert selection["missing_reason"] is None
    assert (selection["first_pick_team_id"], selection["second_pick_team_id"]) == (EMBER, AURORA)
    assert initial["draft"]["next_action"] == {"kind": "BAN", "acting_team_id": EMBER}
    resolved = domain.snapshot(domain.new_state("ws-resolved", FIRST_SELECTION))
    assert initial["draft"]["pool"] == resolved["draft"]["pool"]
    result = assessment_at(state)
    assert result["side"] == "UNKNOWN" and "Side UNKNOWN" in result["tendency"]["filters"]
    assert "side is unresolved" in result["tendency"]["finding"]
    assert result["tendency"]["games"] == [] and result["tendency"]["game_ids"] == []
    assert result["tendency"]["numerator"] is None and result["tendency"]["denominator"] is None
    assert all(result["tendency"]["source_id"] not in branch["evidence_ids"] for branch in result["branches"])
    assert domain.current_context(state)["opponent_belief_version"] is None
    assert all(branch["actions"][6]["acting_team_id"] == EMBER for branch in result["branches"])
    play_assessed_map(state, "primary")
    assert state["completed_maps"][0]["selection"] == selection
    assert state["assessment"]["side"] == "UNKNOWN" and state["assessment"]["tendency"]["games"] == []
    assert domain.snapshot(state)["draft"]["next_action"] == {"kind": "BAN", "acting_team_id": AURORA}


def test_red_first_draft_retains_confirmed_team_ownership_across_swapped_sides(client):
    response = client.post("/v1/workspaces", json={
        "schema_version": "1.0", "fixture_id": FIRST_SELECTION, "idempotency_key": uuid4().hex,
    })
    assert response.status_code == 201, response.text
    view = response.json()
    selection = view["draft"]["selection"]
    assert (selection["blue_team_id"], selection["red_team_id"]) == (AURORA, EMBER)
    assert (selection["first_pick_team_id"], selection["second_pick_team_id"]) == (EMBER, AURORA)
    assert selection["selection_right_team_id"] == EMBER and selection["missing_reason"] is None
    assert selection["source_id"] and selection["basis"] == "SYNTHETIC_FIRST_SELECTION"
    draft_url = f"/v1/drafts/{view['draft']['draft_id']}/actions"
    for index, actor in enumerate([EMBER, AURORA] * 3, 1):
        assert view["draft"]["next_action"] == {"kind": "BAN", "acting_team_id": actor}
        view = post(client, draft_url, command(view, expected_draft_version=index - 1,
                    action={"kind": "BAN", "acting_team_id": actor, "champion_id": f"C{index:02}"}))
    assert view["draft"]["next_action"] == {"kind": "PICK", "acting_team_id": EMBER}
    wrong = command(view, expected_draft_version=6, action={"kind": "PICK", "acting_team_id": AURORA, "champion_id": "C07"})
    assert client.post("/v1/drafts/validate", json=wrong).status_code == 422
    assert client.post(draft_url, json=wrong).status_code == 422
    view = fill_draft(client, view)
    assert view["draft"]["actions"][6]["acting_team_id"] == EMBER
    assert view["draft"]["picks"][EMBER][0] == "C07"
    picks = view["draft"]["picks"]
    view = seek(client, activate(client, lock(client, view)), 1201000)
    view = post(client, f"/v1/maps/{view['context']['map_id']}/review", command(view))
    view = post(client, f"/v1/workspaces/{view['workspace_id']}/next-map", command(view))
    previous, = view["series"]["completed_maps"]
    assert previous["selection"] == selection and previous["picks"] == picks
    assert previous["winner_team_id"] == EMBER
    second = view["draft"]["selection"]
    assert (second["blue_team_id"], second["red_team_id"]) == (EMBER, AURORA)
    assert (second["selection_right_team_id"], second["first_pick_team_id"]) == (AURORA, AURORA)
    assert view["draft"]["next_action"] == {"kind": "BAN", "acting_team_id": AURORA}
    assert {c["champion_id"] for c in view["draft"]["pool"] if not c["available"]} == set(picks[EMBER] + picks[AURORA])


def test_order_and_side_follow_projected_or_confirmed_results_independently():
    state = domain.new_state("ws-selection", FIRST_SELECTION)
    result = assessment_at(state)
    assert result["side"] == "BLUE" and "Side RED" in result["tendency"]["filters"]
    for branch in result["branches"]:
        assert branch["actions"][6]["acting_team_id"] == EMBER
    primary, substitute = domain.snapshot(state)["series_projection"]["branches"]
    for branch, loser in [(primary, EMBER), (substitute, AURORA)]:
        second = branch["games"][1]["selection"]
        assert second["blue_team_id"] == EMBER and second["red_team_id"] == AURORA
        assert second["selection_right_team_id"] == second["first_pick_team_id"] == loser
    assert not state["completed_maps"]
    play_assessed_map(state, "primary")
    next_assessment = state["assessment"]
    assert next_assessment["side"] == "RED"
    assert next_assessment["tendency"]["game_ids"] == ["scout-other-side"]
    assert next_assessment["branches"][0]["actions"][6]["acting_team_id"] == AURORA


def test_unresolved_priority_blocks_validation_lock_and_comparison():
    state = domain.new_state("ws-unresolved", UNRESOLVED)
    initial = domain.snapshot(state)
    selection = initial["draft"]["selection"]
    assert selection["blue_team_id"] == AURORA and selection["red_team_id"] == EMBER
    assert selection["missing_reason"] == "DRAFT_PRIORITY_UNRESOLVED"
    assert selection["first_pick_team_id"] is None and selection["second_pick_team_id"] is None
    assert initial["draft"]["next_action"] is None and not initial["draft"]["complete"]
    resolved = domain.snapshot(domain.new_state("ws-resolved", FIRST_SELECTION))
    assert initial["draft"]["pool"] == resolved["draft"]["pool"]
    for team in (AURORA, EMBER):
        with pytest.raises(domain.DomainError, match="draft priority"):
            domain.draft_action(state, state["draft"]["draft_id"], {"expected_draft_version": 0,
                "action": {"kind": "BAN", "acting_team_id": team, "champion_id": "C01"}})
    with pytest.raises(domain.DomainError, match="draft priority"):
        domain.lock_draft(state, state["draft"]["draft_id"], {"expected_draft_version": 0})
    with pytest.raises(domain.DomainError, match="draft priority"):
        assessment_at(state)
    assert domain.snapshot(state) == initial


@pytest.mark.parametrize("profile", ["connected-two-map-v1", "rehearsal-bo3-a", "rehearsal-bo5-a"])
def test_legacy_blue_first_requires_its_scoped_fixed_profile(profile):
    view = domain.snapshot(domain.new_state("ws-fixed", profile))
    selection = view["draft"]["selection"]
    assert selection["basis"] == "SYNTHETIC_FIXED_PROFILE"
    assert selection["source_id"] == view["context"]["ruleset_id"]
    assert selection["blue_team_id"] == selection["first_pick_team_id"] == AURORA
    assert selection["selection_right_team_id"] is None
