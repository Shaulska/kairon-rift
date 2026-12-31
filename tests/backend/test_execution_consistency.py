"""A single coach-approved execution policy across replay, review, Q&A and draft."""

from copy import deepcopy
from uuid import uuid4

import pytest

from rift_oracle import domain
from decision_five import lineup
from test_assessment import INTENT, activate, assess, seek, select
from test_connected_workflow import activate as activate_api, command, post, seek as seek_api
from test_stage06_strategic_agent import _ask_body


def _series(client, branch="primary", window="RIVER_09", confirmed=False):
    response = client.post("/v1/workspaces", json={
        "schema_version": "1.0", "fixture_id": "rehearsal-bo3-a", "idempotency_key": uuid4().hex,
    })
    assert response.status_code == 201, response.text
    snap = response.json()
    route = f"/v1/workspaces/{snap['workspace_id']}"
    if confirmed:
        snap = post(client, route + "/lineup", command(snap, **lineup()))
    snap = post(client, route + "/assessment", command(snap, operation="ASSESS", intent={**INTENT, "window": window}))
    snap = post(client, route + "/assessment", command(snap, operation="SELECT", branch_id=branch))
    return route, activate_api(client, snap)


def _review(client, snap):
    end = seek_api(client, snap, snap["replay"]["max_game_ms"])
    return post(client, f"/v1/maps/{end['context']['map_id']}/review", command(end))


def _proposal(client, route, review, alternative):
    return post(client, route + "/review/adapt", command(
        review, mark_id="mark-map-complete-1200", alternative_id=alternative,
    ))


def _timing(client, route, snap, **extra):
    result = client.post(route + "/agent/ask", json=_ask_body(
        snap, "What is the current timing window?", focus="TIMING_WINDOW", **extra,
    ))
    assert result.status_code == 200, result.text
    body = result.json()
    assert body["verification"]["passed"]
    return body


@pytest.mark.parametrize("branch,window,at_nine", [
    ("primary", "RIVER_09", "NOT_STARTED"),
    ("substitute", "RIVER_09", "OPEN"),
    ("primary", "MANUAL", None),
])
def test_one_permission_across_surfaces(client, branch, window, at_nine, visible_clock):
    route, snap = _series(client, branch=branch, window=window, confirmed=True)
    old_option = None
    for cursor, status in [(540000, at_nine), (570000, "OPEN"), (580000, "UNKNOWN"),
                           (590000, "OPEN"), (590001, "CLOSED"), (591000, "CLOSED")]:
        snap = seek_api(client, snap, cursor)
        monitor = client.get(route + "/monitor").json()
        assert monitor["context_hash"] == snap["context_ref"]["context_hash"]
        active = monitor["active_window"]
        option = snap["recommendations"][-1]
        if window == "MANUAL":
            assert snap["timing_window"] is None
            assert active["changed_prerequisite"] == "manual_verification"
            assert active["latest_feasible_start_ms"] is None and active["ready_deadline_ms"] is None
            status = "UNKNOWN"
        else:
            assert snap["timing_window"]["status"] == status
            assert active["window_id"] == snap["timing_window"]["window_id"]
            assert active["earliest_game_ms"] == snap["timing_window"]["earliest_game_ms"]
        assert active["status"] == status
        assert (active["recommendation_lifecycle"] == "ACTIVE") == (status == "OPEN")
        assert (option["kind"] == "ACTION_OPTION") == (status == "OPEN")
        if cursor in (540000, 580000):
            answer = _timing(client, route, snap)
            assert ("preparation option is available" in answer["sections"]["available_option"]) == (status == "OPEN")
        if status != "OPEN":
            blocked = client.post(f"/v1/recommendations/{option['recommendation_id']}/responses",
                                  json=command(snap, response="ACCEPTED"))
            assert blocked.status_code == 422
        elif cursor == 570000:
            old_option = option
        if cursor == 580000 and old_option:
            assert snap["recommendations"][-2]["lifecycle"] == "REVOKED"
            stale = client.post(f"/v1/recommendations/{old_option['recommendation_id']}/responses",
                                json=command(snap, response="ACCEPTED"))
            assert stale.status_code == 409
        if cursor == 590000 and old_option:
            assert option["opportunity_id"] != old_option["opportunity_id"]
    before = _timing(client, route, snap, as_of_seconds=570)
    assert "Inspection only" in before["sections"]["available_option"]
    end = seek_api(client, snap, snap["replay"]["max_game_ms"])
    final = client.get(route + "/monitor").json()
    assert end["replay"]["cursor_game_ms"] == 1201000
    assert final["as_of_seconds"] == 1200 and final["active_window"]["recommendation_lifecycle"] != "ACTIVE"


def test_unapproved_proposal_is_isolated_from_assessed_intent():
    baseline = domain.new_state("ws-unapproved-review", "rehearsal-bo3-a")
    assess(baseline)
    select(baseline, "primary")
    activate(baseline)
    seek(baseline, 1201000)
    domain.review_map(baseline, baseline["map_id"], {})
    candidate = deepcopy(baseline)
    domain.review_adapt(candidate, candidate["workspace_id"], {
        "mark_id": "mark-open-540", "alternative_id": "alt-grubs-crossmap-trade",
    })
    assert candidate["review_adaptation"]["status"] == "PROPOSED"
    assert candidate["revision_comparison"] == baseline["revision_comparison"]
    for state in (baseline, candidate):
        domain.next_map(state, state["workspace_id"], {})
        assert not state.get("carried_adaptation")
        assert state["plan"]["lifecycle"] == "PROPOSED"
        assert state["plan"]["series_intent"] == INTENT["objective"]
    assert candidate["assessment"] == baseline["assessment"]
    assert candidate["prior_active_plan"] == baseline["prior_active_plan"]


@pytest.mark.parametrize("alternative,focus,clock", [
    ("alt-grubs-crossmap-trade", "Void Grubs", "07:45"),
    ("alt-early-ward-buffer", "Second Drake", "08:40"),
])
def test_approved_focus_survives_same_next_draft_and_never_reopens_unsupported_route(client, alternative, focus, clock):
    route, snap = _series(client)
    review = _review(client, snap)
    plan_version = review["plan"]["plan_version"]
    pending = _proposal(client, route, review, alternative)
    assert pending["revision_comparison"] == review["revision_comparison"]
    approved = activate_api(client, pending)
    changes = {row["field"]: row for row in approved["revision_comparison"]["changes"]}
    assert {"objective", "priority", "fallback", "window"}.issubset(changes)
    assert changes["window"]["after"] == "MANUAL"
    assert changes["objective"]["evidence_ids"]
    assert approved["review_adaptation"]["status"] == "ACTIVATED"
    # Approving a future revision cannot rewrite the old map's monitoring record.
    historical = client.get(route + "/monitor?as_of_seconds=540&include_correction=true").json()
    assert historical["active_window"]["plan_version"] == plan_version
    assert historical["active_window"]["status"] == "NOT_STARTED"
    assert historical["marks"][0]["later_correction"] is None

    draft = post(client, route + "/next-map", command(approved))
    assert draft["plan"]["lifecycle"] == "PROPOSED" and draft["context"]["plan_id"] is None
    intent = draft["assessment"]["intent"]
    assert intent["objective"] == changes["objective"]["after"] == draft["plan"]["series_intent"]
    assert intent["required_pick"] == "C21"
    assert clock in intent["priority"] and intent["fallback"] == changes["fallback"]["after"]
    locked = post(client, route + "/assessment", command(draft, operation="SELECT", branch_id="primary"))
    assert locked["plan"]["lifecycle"] == "PROPOSED" and not locked["plan"]["timing_window_ids"]
    snap = seek_api(client, activate_api(client, locked), 540000)
    monitor = client.get(route + "/monitor").json()
    win = monitor["active_window"]
    assert win["plan_version"] == snap["plan"]["plan_version"]
    assert focus in win["objective_name"] and clock in win["status_reason"]
    assert win["fallback"] == intent["fallback"]
    assert win["status"] == "UNKNOWN" and win["recommendation_lifecycle"] == "REVOKED"
    assert all(row["window_status"] != "OPEN" for row in monitor["overview_timeline"])
    assert snap["timing_window"] is None and snap["recommendations"][-1]["kind"] == "CHECK"
    assert snap["recommendations"][-1]["goal"] == intent["objective"]
    answer = _timing(client, route, snap)
    assert "manual" in answer["summary"].lower() and "00:00" not in answer["summary"]
    assert answer["sections"]["alternative"] == intent["fallback"]
    brief = client.post(route + "/export", json={"format": "PRINT_HTML", "scope": "FULL_BRIEF"}).json()["content"]
    assert intent["fallback"] in brief and "Latest feasible start" not in brief


def test_replacing_approved_strategy_without_reapproval_keeps_last_approved_and_fearless_history(client):
    route, replay = _series(client)
    game_one = _review(client, replay)
    approved = activate_api(client, _proposal(client, route, game_one, "alt-grubs-crossmap-trade"))
    pending = _proposal(client, route, approved, "alt-early-ward-buffer")
    draft = post(client, route + "/next-map", command(pending))
    assert draft["carried_adaptation"]["alternative_id"] == "alt-grubs-crossmap-trade"
    assert "Void Grubs" in draft["assessment"]["intent"]["objective"]
    assert draft["active_series_plan"]["plan_version"] == approved["plan"]["plan_version"]
    locked = post(client, route + "/assessment", command(draft, operation="SELECT", branch_id="primary"))
    game_two = _review(client, activate_api(client, locked))
    assert [row["score"] for row in game_two["series"]["teams"]] == [1, 1]
    comparison = game_two["revision_comparison"]
    reserve = next(c for c in comparison["next_pool"] if c != comparison["proposed_intent"]["required_pick"])
    deciding = post(client, route + "/next-map", command(game_two, reserve_pick=reserve))
    assert deciding["assessment"]["intent"]["flexible_pick"] == reserve
    assert sum(not item["available"] for item in deciding["draft"]["pool"]) == 20
    assert deciding["plan"]["lifecycle"] == "PROPOSED" and deciding["carried_adaptation"] is None
