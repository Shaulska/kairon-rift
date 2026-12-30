# SPDX-License-Identifier: AGPL-3.0-only
"""Confirmed receipts and projections on isolated fictional workspaces."""
import json

from fastapi.testclient import TestClient

from rift_oracle import domain
from rift_oracle.app import create_app
from tests.backend.test_connected_workflow import command, post, seek, start_replay
from tests.backend.test_pr2_unified_series_and_briefs import (
    _activate, _create_manual_bo3, _fill_manual_draft, _lock, _bearer, _ephemeral_tokens, _shared_config,
)
from tests.backend.test_wf172_copilot_llm_and_voice import HEADER, local, no_external_provider
from tests.backend.test_wf195b_custom_briefs_and_player_safety import C3, project


def task(role, trigger, *, share=False):
    return dict(role=role, phase="Opening", trigger=trigger, fallback="Regroup at tower",
                audience="PLAYER_VISIBLE" if share else "STAFF_ONLY")


def manual(client, **options):
    return _create_manual_bo3(client, with_roster=False, with_starters=False, **options)


def test_partial_batch_and_linked_receipts(client):
    state = manual(client)
    ws = "/v1/workspaces/" + state["workspace_id"]
    path = ws + "/maps/1"
    draft = state["draft"]
    root = "/v1/drafts/" + draft["draft_id"]
    turn = command(state, expected_draft_version=0, action={**draft["next_action"], "champion_id": draft["pool"][0]["champion_id"]})
    assert client.post("/v1/drafts/validate", json=turn).status_code == 200
    assert not client.get(ws + "/snapshot").json()["staff_action_history"]
    state = post(client, root + "/actions", turn)
    first = state["staff_action_history"][0]
    assert first["action_id"] == state["draft"]["actions"][0]["action_id"]
    assert first["context_hash"] == turn["context_ref"]["context_hash"]
    state = post(client, root + "/undo", command(state, expected_draft_version=1))
    assert state["staff_action_history"][1]["parent_action_id"] == first["action_id"]
    state = _lock(client, _fill_manual_draft(client, state))
    proposals = [task(role, "Check " + role) for role in ("TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT")]
    selected = [dict(proposals[0], trigger="Hold first wave", fallback="Cover the exit", audience="PLAYER_VISIBLE"),
                proposals[1], dict(proposals[3], audience="PLAYER_VISIBLE")]
    batch = path + "/tasks/batch"
    assert client.post(batch, json=command(state, tasks=selected)).status_code == 422
    state = _activate(client, state)
    state = post(client, path + "/brief/issue", command(state))
    issued = state["staff_action_history"][-1]
    state = post(client, path + "/tasks", command(state, **task("JUNGLE", "Private cue")))
    assert state["active_brief"]["brief_id"] == issued["action_id"]
    # A staff-only edit must not revoke the issue, even with the legacy batch hint.
    selected[1]["task_id"] = state["plan"]["role_tasks"][0]["task_id"]
    state = post(client, batch, command(state, tasks=[selected[1]], revoke_active_brief=True))
    assert state["active_brief"]["brief_id"] == issued["action_id"]
    for invalid in (dict(selected[0], trigger="   abc "), dict(selected[0], fallback="x" * 181)):
        assert client.post(batch, json=command(state, tasks=[selected[1], invalid])).status_code == 422
    before = state["staff_action_history"]
    body = command(state, tasks=selected)
    state = post(client, batch, body)
    assert post(client, batch, body) == state
    assert not state["active_brief"]
    assert client.post(batch, json=command({**state, "context_ref": turn["context_ref"]}, tasks=selected)).status_code == 409
    assert state["staff_action_history"][:-2] == before
    edit, revoke = state["staff_action_history"][-2:]
    assert "2 player-visible, 1 staff-only" in edit["summary"]
    assert revoke["decision_state"] == "REVOKED" and revoke["parent_action_id"] == issued["action_id"]
    saved = state["plan"]["role_tasks"]
    assert len(saved) == 3
    for expected in selected:
        actual = next(row for row in saved if row["role"] == expected["role"])
        assert expected.items() <= actual.items()

    state = post(client, path + "/brief/issue", command(state))
    for fmt in ("md", "html", "chat"):
        response = client.get(path + "/brief/export", params={"audience": "player", "format": fmt})
        assert response.status_code == 200
        assert all(s in response.text for s in ("Hold first wave", "Cover the exit", "Check BOTTOM"))
        assert not any(s in response.text for s in ("Check TOP", "Check JUNGLE", "Check MIDDLE", "Check SUPPORT"))
    state = post(client, path + "/brief/revoke", command(state, reason="PRIVATE_REASON"))
    state = post(client, path + "/result", command(state, winner_team_id="team-pine"))
    state = post(client, path + "/result", command(state, winner_team_id="team-ember", reason="PRIVATE_CORRECTION"))
    history = client.get(ws + "/snapshot").json()["staff_action_history"]
    assert history == state["staff_action_history"] and history[0] == first
    assert [e["kind"] for e in history] == (
        ["DRAFT_ACTION", "DRAFT_CORRECTION"] + ["DRAFT_ACTION"] * 20 +
        ["PLAN_ACTIVATION", "BRIEF_ISSUED", "ROLE_TASK_BATCH", "ROLE_TASK_BATCH", "ROLE_TASK_BATCH", "BRIEF_REVOKED",
         "BRIEF_ISSUED", "BRIEF_REVOKED", "RESULT_RECORDED", "RESULT_CORRECTED"])
    assert history[-3]["parent_action_id"] == history[-4]["action_id"]
    assert history[-1]["parent_action_id"] == history[-2]["action_id"]
    assert len({e["action_id"] for e in history}) == len(history)
    assert all(e["recorded_at"].endswith("Z") and e["actor_id"] == "local-coach" for e in history)
    assert not any(text in json.dumps(history) for text in ("PRIVATE_", "Private cue", "Hold first wave", "Check JUNGLE"))


def test_observation_requires_explicit_evidence_and_current_response(client, visible_clock):
    state = start_replay(client, confirmed=True)
    check = state["recommendations"][-1]
    route = "/v1/recommendations/" + check["recommendation_id"] + "/responses"
    assert client.post(route, json=command(state, response="ACCEPTED")).status_code == 422
    state = seek(client, state, 540000)
    option = state["recommendations"][-1]
    url = "/v1/recommendations/" + option["recommendation_id"] + "/responses"
    state = post(client, url, command(state, response="ACCEPTED"))
    assert state["recommendations"][-1]["execution_status"] == "UNKNOWN"
    assert state["staff_action_history"][-1]["kind"] == "PLAN_ACTIVATION"
    fields = dict(expected_response_id=state["recommendations"][-1]["latest_response_id"],
                  observed_action_id=option["record"]["candidate_actions"][0]["action_id"],
                  game_ms=540000, source="COACH_REPLAY_OBSERVATION")
    for key, value, status in (("expected_response_id", "other", 409), ("game_ms", 541000, 409),
                               ("observed_action_id", "other", 422), ("source", "CHAT", 422)):
        assert client.post(url, json=command(state, **{**fields, key: value})).status_code == status
    body = command(state, **fields)
    state = post(client, url, body)
    assert post(client, url, body) == state
    assert client.post(url, json=command(state, **fields)).status_code == 409
    assert state["recommendations"][-1]["execution_status"] == "COACH_OBSERVED"
    ws = "/v1/workspaces/" + state["workspace_id"]
    event = client.get(ws + "/snapshot").json()["staff_action_history"][-1]
    assert event["parent_action_id"] == option["recommendation_id"]
    assert event["kind"] == "EXECUTION_OBSERVED" and event["decision_state"] == "OBSERVED"
    state = seek(client, state, state["replay"]["max_game_ms"])
    state = post(client, "/v1/maps/" + state["context"]["map_id"] + "/review", command(state))
    assert state["review"]["observed_executions"] == 1
    assert state["staff_action_history"][-2] == event and state["staff_action_history"][-1]["kind"] == "RESULT_RECORDED"


def test_history_authority_for_current_and_saved_review(postgres):
    tokens = _ephemeral_tokens()
    with TestClient(create_app(postgres.get_uri(), staff_auth=_shared_config(tokens))) as client:
        coach = _bearer(tokens["coach_a"])
        state = manual(client, headers=coach)
        state = _lock(client, _fill_manual_draft(client, state, headers=coach), headers=coach)
        ws = "/v1/workspaces/" + state["workspace_id"]
        result = client.post(ws + "/maps/1/result", headers=coach, json=command(state, winner_team_id="team-pine"))
        assert result.status_code == 200
        for path in (ws + "/snapshot", ws + "/reviews/" + state["context"]["map_id"]):
            for account in ("coach_a", "analyst_a", "viewer_a", "coach_b"):
                response = client.get(path, headers=_bearer(tokens[account]))
                if account == "coach_b":
                    assert response.status_code == 403
                else:
                    assert response.status_code == 200
                if account in ("viewer_a", "coach_b"):
                    assert not response.json().get("staff_action_history") and "RESULT_RECORDED" not in response.text
                else:
                    assert response.json()["staff_action_history"] == result.json()["staff_action_history"]


def test_tainted_history_absent_from_player_inputs_previews_and_exports(local, monkeypatch):
    client, wire = local
    state = _activate(client, _lock(client, _fill_manual_draft(client, manual(client))))
    ws = "/v1/workspaces/" + state["workspace_id"]
    state = post(client, ws + "/maps/1/brief/issue", command(state))
    store = client.app.state.store
    marker = "STAFF_MARKER_HISTORY_195D"
    read = store.read_state

    def taint(*args, **kwargs):
        raw = read(*args, **kwargs)
        raw["staff_action_history"][-1]["summary"] = marker
        return raw

    monkeypatch.setattr(store, "read_state", taint)
    assert marker in client.get(ws + "/snapshot").text
    for fmt in ("md", "html", "chat"):
        response = client.get(ws + "/maps/1/brief/export", params={"audience": "player", "format": fmt})
        assert response.status_code == 200 and marker not in response.text and "staff_action_history" not in response.text
    wire.reply = '{"focus":"safety"}'
    reply = client.post("/v1/copilot/chat", headers=HEADER, json=dict(
        messages=[dict(role="user", content=C3)], mode="byok", provider="gemini", workspace_id=state["workspace_id"]))
    assert reply.status_code == 200 and reply.json()["brief_draft"]["audience"] == "PLAYER_SAFE"
    for text in [reply.text, wire.calls[-1][2].decode()]:
        assert marker not in text and "staff_action_history" not in text
    for operation in ("issue", "check"):
        result = project(client, reply.json(), operation)
        assert result.status_code == 200 and marker not in result.text and "staff_action_history" not in result.text


def test_bounded_history_does_not_change_gameplay_context_or_cross_practice_branch():
    state = domain.new_state("ws-test")
    reference = domain.context_reference(domain.current_context(state))
    assert not domain.snapshot(state)["staff_action_history"]
    for i in range(205):
        domain.record_staff_action(state, {"context_ref": reference}, "coach", "ROLE_TASK_BATCH", i, "Updated role task")
    assert [r["source_revision"] for r in state["staff_action_history"]] == list(range(5, 205))
    assert domain.context_reference(domain.current_context(state)) == reference
    domain.detach_practice(state, "ws-other")
    assert not state["staff_action_history"]


def test_only_selected_branch_records_turns_and_rewind_clears_current_execution(client):
    from tests.backend.test_connected_workflow import activate
    from tests.backend.test_decision_integrity import choose, visible_assessment

    ws, assessed = visible_assessment(client)
    assert not assessed["staff_action_history"]
    assert not client.get(ws + "/snapshot").json()["staff_action_history"]
    selected = choose(client, ws, assessed).json()
    assert [entry["action_id"] for entry in selected["staff_action_history"]] == [
        turn["action_id"] for turn in selected["draft"]["actions"]]
    assert all(entry["context_hash"] == assessed["context_ref"]["context_hash"]
               for entry in selected["staff_action_history"])
    state = seek(client, activate(client, selected), 570000)
    option = state["recommendations"][-1]
    route = "/v1/recommendations/" + option["recommendation_id"] + "/responses"
    state = post(client, route, command(state, response="ACCEPTED"))
    fields = dict(expected_response_id=state["recommendations"][-1]["latest_response_id"],
                  observed_action_id=option["record"]["candidate_actions"][0]["action_id"],
                  game_ms=570000, source="COACH_REPLAY_OBSERVATION")
    state = post(client, route, command(state, **fields))
    history = state["staff_action_history"]
    state = seek(client, seek(client, state, 0), 570000)
    assert state["staff_action_history"] == history
    assert state["recommendations"][-1]["execution_status"] == "UNKNOWN"
    assert client.post(route, json=command(state, **fields)).status_code == 409
