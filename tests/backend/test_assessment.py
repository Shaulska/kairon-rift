"""The fictional assessment uses the coach's choices and the admitted evidence cutoff."""
from copy import deepcopy

import pytest

from decision_five import confirm
from test_connected_workflow import command, create, post
from rift_oracle import domain
from rift_oracle.assessment import assess as apply_assessment


INTENT = {
    "objective": "Take first objective with river access.",
    "win_condition": "Convert early mid priority into objective access.",
    "priority": "Establish river vision before committing.",
    "fallback": "Hold mid and reset if vision is missing.",
    "required_pick": "C07",
    "flexible_pick": "C21",
    "pick_order": "SECOND",
    "window": "RIVER_09",
}


def assess(state, intent=INTENT):
    apply_assessment(state, state["workspace_id"], {"operation": "ASSESS", "intent": intent})
    return state["assessment"]


def select(state, branch):
    apply_assessment(state, state["workspace_id"], {"operation": "SELECT", "branch_id": branch})


def activate(state):
    plan = state["plan"]
    domain.activate_plan(state, plan["plan_id"], {
        "expected_plan_version": plan["plan_version"],
        "selected_revision": plan["plan_version"],
        "originating_context_hash": plan["originating_context_ref"]["context_hash"],
    })


def seek(state, cursor):
    domain.replay_command(state, state["replay_session_id"], {"command": "seek", "cursor_game_ms": cursor})


def test_two_legal_conditional_drafts_preserve_confirmed_state_and_count_eligible_games():
    state = domain.new_state("ws-coach")
    original_draft = deepcopy(state["draft"])
    assessment = assess(state)
    assert state["draft"] == original_draft and not state["completed_maps"]
    assert assessment["selected_branch_id"] is None
    assert assessment["tendency"]["game_ids"] == ["scout-1", "scout-2", "scout-3"]
    assert assessment["tendency"]["numerator"] == 2 and assessment["tendency"]["denominator"] == 3
    primary, substitute = assessment["branches"]
    for branch, key in ((primary, "C07"), (substitute, "C21")):
        picks = [step["champion_id"] for step in branch["actions"]
                 if step["kind"] == "PICK" and step["acting_team_id"] == "team-aurora"]
        assert picks[1] == key
        assert len(branch["actions"]) == 20
        assert key not in branch["next_pool"]
    assert "C21" in primary["next_pool"] and "C07" in substitute["next_pool"]
    assert any(step == {"kind": "BAN", "acting_team_id": "team-ember", "champion_id": "C07"}
               for step in substitute["actions"])
    assert primary["patch_effect"] != substitute["patch_effect"]


def test_selected_draft_and_plan_match_authored_intent_and_bounded_window(visible_clock):
    state = domain.new_state("ws-coach")
    confirm(state)
    assess(state)
    select(state, "substitute")
    plan = state["plan"]
    assert plan["lifecycle"] == "PROPOSED" and state["draft"]["locked"]
    assert plan["author_kind"] == "HUMAN" and plan["series_intent"] == INTENT["objective"]
    assert INTENT["win_condition"] in plan["map_objectives"] and INTENT["priority"] in plan["map_objectives"]
    assert INTENT["fallback"] in plan["scenario_options"]
    assert domain.timing_window(state) is None
    activate(state)
    seek(state, 540000)
    window = domain.timing_window(state)
    assert window["status"] == "OPEN" and window["goal"] == INTENT["priority"] and window["fallback"] == INTENT["fallback"]
    assert INTENT["priority"] in state["recommendations"][-1]["action_text"]
    seek(state, 660000)
    assert window["window_id"] == domain.timing_window(state)["window_id"]
    assert any(row["record"]["lifecycle"] == "REVOKED" for row in state["recommendations"])
    seek(state, 1201000)
    domain.review_map(state, state["map_id"], {})
    comparison = domain.snapshot(state)["revision_comparison"]
    assert plan["lifecycle"] == "ACTIVE"
    assert comparison["previous_intent"] == INTENT
    assert comparison["proposed_intent"]["required_pick"] == "C07"
    assert comparison["proposed_intent"]["flexible_pick"] in comparison["next_pool"]
    assert comparison["proposed_intent"]["flexible_pick"] != comparison["proposed_intent"]["required_pick"]
    assert "C21" not in comparison["next_pool"] and "C07" in comparison["next_pool"]
    assert all(change["evidence_ids"] for change in comparison["changes"])
    domain.next_map(state, state["workspace_id"], {})
    assert state["assessment"]["intent"] == comparison["proposed_intent"]
    assert state["assessment"]["selected_branch_id"] is None
    assert state["plan"]["lifecycle"] == "PROPOSED"
    # Direct manual draft action after an assessment transitions softly to manual_draft + assessment_stale.
    domain.draft_action(state, state["draft"]["draft_id"], {
        "expected_draft_version": 0, "action": {"kind": "BAN", "champion_id": "C07", "acting_team_id": "team-aurora"},
    })
    assert state["assessment"]["manual_draft"] is True
    assert state["assessment"]["assessment_stale"] is True
    assert len(state["draft"]["actions"]) == 1


def test_manual_window_is_explicit_and_patch_shifts_only_affected_pick(visible_clock):
    for branch, window, expected in (("primary", "RIVER_09", "NOT_STARTED"), ("substitute", "MANUAL", None)):
        state = domain.new_state("ws-coach")
        confirm(state)
        assess(state, {**INTENT, "window": window})
        select(state, branch)
        activate(state)
        seek(state, 540000)
        actual = domain.timing_window(state)
        assert (actual["status"] if actual else None) == expected
        assert all(row["record"]["kind"] != "ACTION_OPTION" for row in state["recommendations"])
        if branch == "primary":
            checkpoints = domain.snapshot(state)["replay"]["checkpoints"]
            assert 570000 in [checkpoint["game_ms"] for checkpoint in checkpoints]
            domain.replay_command(state, state["replay_session_id"], {"command": "step"})
            shifted = domain.timing_window(state)
            assert state["cursor_game_ms"] == shifted["earliest_game_ms"] == 570000
            assert shifted["status"] == "OPEN"
            seek(state, 660000)
            assert domain.timing_window(state)["status"] == "INVALIDATED"


def test_assessment_command_preserves_original_intent_on_invalid_or_stale_selection(client):
    state = create(client)
    path = f"/v1/workspaces/{state['workspace_id']}/assessment"
    request = command(state, operation="ASSESS", intent=INTENT)
    assessed = post(client, path, request)
    original_selection = command(assessed, operation="SELECT", branch_id="primary")
    updated = post(client, path, command(assessed, operation="ASSESS",
                   intent={**INTENT, "priority": "Secure vision for a slower reset."}))
    assert client.post(path, json=original_selection).status_code == 409
    for changes in ({"required_pick": "no-such-champion"}, {"flexible_pick": "C07"}, {"priority": "  "}):
        invalid = client.post(path, json=command(updated, operation="ASSESS", intent={**INTENT, **changes}))
        assert invalid.status_code == 422
    assert client.get(f"/v1/workspaces/{state['workspace_id']}/snapshot").json() == updated
    select_request = command(updated, operation="SELECT", branch_id="substitute")
    selected = post(client, path, select_request)
    assert post(client, path, select_request) == selected
    assert selected["stage"] == "PLAN" and selected["plan"]["activation"] is None
    assert selected["context"]["patch_id"] == selected["assessment"]["patch_id"]
    assert selected["context"]["opponent_belief_version"] == "fictional-ember-scouting-v1"
    assert selected["plan"]["map_objectives"][1] == "Secure vision for a slower reset."
    assert selected["assessment"]["intent"]["required_pick"] == "C07"
    actions = [{key: row[key] for key in ("kind", "acting_team_id", "champion_id")} for row in selected["draft"]["actions"]]
    assert actions == updated["assessment"]["branches"][1]["actions"]
    assert selected["series"]["completed_maps"] == []
    plan = selected["plan"]
    stale = command(selected, expected_plan_version=plan["parent_version"],
                    selected_revision=plan["parent_version"], originating_context_hash=plan["originating_context_ref"]["context_hash"])
    assert client.post(f"/v1/plans/{plan['plan_id']}/activate", json=stale).status_code == 409
    assert client.get(f"/v1/workspaces/{state['workspace_id']}/snapshot").json() == selected


def test_between_map_revision_names_selected_pick_and_confirmed_evidence():
    state = domain.new_state("ws-coach")
    assess(state)
    select(state, "primary")
    activate(state)
    seek(state, 1201000)
    domain.review_map(state, state["map_id"], {})
    comparison = state["revision_comparison"]
    assert comparison["previous_pick"] == "C07" and comparison["previous_branch_id"] == "primary"
    changes = {change["field"]: change for change in comparison["changes"]}
    assert changes["required_pick"]["before"] == "C07" and changes["required_pick"]["after"] == "C21"
    assert comparison["proposed_intent"]["priority"] == INTENT["priority"]
    chosen_action = next(action for action in state["draft"]["actions"] if action["champion_id"] == "C07")
    for change in changes.values():
        assert change["evidence_ids"] == [chosen_action["action_id"], state["assessment"]["ruleset_id"]]
        assert change["reason"]


def test_scouting_excludes_unavailable_observations_and_keeps_empty_sample():
    from rift_oracle.assessment import _scouting

    state = domain.new_state("ws-coach")
    state["history_cutoff"] = "2026-11-26T11:59:59Z"
    assert _scouting(state, "C07")["denominator"] == 0
    state["history_cutoff"] = "2026-11-26T12:00:00.250Z"
    tendency = _scouting(state, "C07")
    assert tendency["numerator"] == 1 and tendency["game_ids"] == ["scout-1"]


def test_carried_edits_remain_separate_from_confirmed_pool_evidence_until_activation():
    state = domain.new_state("ws-coach")
    assess(state)
    assert state["plan"]["lifecycle"] == "PROPOSED" and state["plan"]["author_kind"] == "HUMAN"
    authored = deepcopy(state["plan"])
    select(state, "primary")
    first_plan = state["plan"]
    assert first_plan["parent_version"] == authored["plan_version"]
    activate(state)
    seek(state, 1201000)
    domain.review_map(state, state["map_id"], {})
    domain.next_map(state, state["workspace_id"], {})
    baseline = deepcopy(state["revision_comparison"])
    edited = {**baseline["proposed_intent"], "objective": "Trade the first objective for mid control."}
    assess(state, edited)
    assert state["plan"]["series_intent"] == edited["objective"]
    comparison = state["revision_comparison"]
    assert comparison["proposed_intent"] == edited
    differences = {change["field"]: change for change in comparison["changes"]}
    assert differences["objective"]["before"] == INTENT["objective"]
    assert differences["objective"]["basis"] == "COACH_EDIT" and differences["objective"]["evidence_ids"] == []
    assert differences["required_pick"]["basis"] == "CONFIRMED_HISTORY" and differences["required_pick"]["evidence_ids"]
    select(state, "substitute")
    next_plan = state["plan"]
    assert next_plan["series_intent"] == edited["objective"]
    assert domain.snapshot(state)["active_series_plan"] == first_plan
    assert state["revision_comparison"]["selected_pick"] == edited["flexible_pick"]
    activate(state)
    assert domain.snapshot(state)["active_series_plan"] == next_plan
    assert [p["lifecycle"] for p in state["plan_history"] if p["plan_version"] == first_plan["plan_version"]] == ["SUPERSEDED"]


def test_last_feasible_start_and_explicit_response_guard(visible_clock):
    state = domain.new_state("ws-boundary")
    confirm(state)
    assess(state)
    select(state, "primary")
    activate(state)
    for cursor, status in [(589999, "OPEN"), (590000, "OPEN"), (590001, "CLOSED"),
                           (600000, "CLOSED"), (649000, "CLOSED"), (650000, "CLOSED"),
                           (660000, "INVALIDATED")]:
        seek(state, cursor)
        window = domain.timing_window(state)
        assert window["status"] == status
        assert window["latest_start_game_ms"] == 590000
        assert window["latest_game_ms"] == 650000
        option = state["recommendations"][-1]["record"]
        assert (option["kind"] == "ACTION_OPTION") == (status == "OPEN")
        if status != "OPEN":
            with pytest.raises(domain.DomainError):
                domain.coach_response(state, option["recommendation_id"], {"response": "ACCEPTED"})


def test_response_follows_continuous_opportunity_only(visible_clock, monkeypatch):
    state = domain.new_state("ws-opportunity")
    confirm(state)
    assess(state)
    select(state, "primary")
    activate(state)
    seek(state, 570000)
    first = domain.snapshot(state)["recommendations"][-1]
    domain.coach_response(state, first["recommendation_id"], {"response": "ACCEPTED"})
    seek(state, 571000)
    second = domain.snapshot(state)["recommendations"][-1]
    assert second["coach_response"] == "ACCEPTED"
    assert first["context_ref"] != second["context_ref"]
    assert first["opportunity_id"] == second["opportunity_id"]
    assert second["latest_response_id"] == state["coach_responses"][0]["response_id"]
    assert second["execution_status"] == "UNKNOWN"
    # A disclosed loss and subsequent recovery inside the interval create a new opportunity.
    events = domain.FIXTURE["maps"][0]["events"]
    vision = next(row for row in events if row["payload"].get("condition_id") == "river-vision")
    additions = [{**vision, "event_id": f"vision-{cursor}", "game_ms": cursor, "available_game_ms": cursor,
                  "payload": {**vision["payload"], "value": value}} for cursor, value in [(572000, False), (573000, True)]]
    monkeypatch.setitem(domain.FIXTURE["maps"][0], "events", sorted(events + additions, key=lambda e: e["game_ms"]))
    seek(state, 572000)
    assert domain.snapshot(state)["recommendations"][-2]["lifecycle"] == "REVOKED"
    seek(state, 573000)
    new = domain.snapshot(state)["recommendations"][-1]
    assert new["opportunity_id"] != first["opportunity_id"] and new["coach_response"] == "PENDING"
    seek(state, 1201000)
    domain.review_map(state, state["map_id"], {})
    assert state["review"]["accepted_options"] == 1 and state["review"]["observed_executions"] is None


def test_return_to_manual_keeps_preparation_and_allows_first_ban():
    state = domain.new_state("ws-manual")
    assess(state)
    draft, scores = deepcopy(state["draft"]), state["scores"].copy()
    apply_assessment(state, state["workspace_id"], {"operation": "MANUAL_DRAFT"})
    assert state["assessment"]["intent"] == INTENT and state["draft"] == draft and state["scores"] == scores
    snapshot = domain.snapshot(state)
    assert snapshot["series_projection"] is None and snapshot["context"]["plan_id"] is None
    domain.draft_action(state, draft["draft_id"], {"expected_draft_version": 0,
                        "action": {**snapshot["draft"]["next_action"], "champion_id": "C01"}})
    assert len(state["draft"]["actions"]) == 1


def test_spent_reserve_is_independent_of_pool_order_and_coach_selects_replacement():
    from rift_oracle.assessment import prepare_revision

    state = domain.new_state("ws-reserve", "rehearsal-bo5-a")
    assess(state, {**INTENT, "required_pick": "C24", "flexible_pick": "C28", "window": "MANUAL"})
    select(state, "substitute")
    activate(state)
    seek(state, 1201000)
    domain.review_map(state, state["map_id"], {})
    baseline = state["revision_comparison"]
    state["review"]["next_pool"].reverse()
    reordered = prepare_revision(state)
    assert reordered["previous_pick"] == baseline["previous_pick"] == "C28"
    assert reordered["spent_evidence_ids"] == baseline["spent_evidence_ids"]
    assert reordered["changes"][0]["basis"] == "AVAILABLE_CANDIDATE"
    assert reordered["changes"][0]["after"] != baseline["changes"][0]["after"]
    with pytest.raises(domain.DomainError):
        domain.next_map(state, state["workspace_id"], {"reserve_pick": "C28"})
    domain.next_map(state, state["workspace_id"], {"reserve_pick": "C40"})
    assert state["assessment"]["intent"]["flexible_pick"] == "C40"
    assert state["revision_comparison"]["changes"][0]["basis"] == "COACH_EDIT"
    assert state["plan"]["lifecycle"] == "PROPOSED" and state["prior_active_plan"]["lifecycle"] == "ACTIVE"
