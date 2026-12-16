"""First-slice acceptance checks against a real PostgreSQL server."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import copy
import json
from pathlib import Path
from threading import Barrier
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from decision_five import lineup
from rift_oracle.app import create_app
from rift_oracle.domain import DomainError, current_context, new_state, timing_window
from rift_oracle.fixture import FIXTURE, FIXTURE_SHA256, disclosed_events, disclosed_outcome, facts_at
from rift_oracle.store import Store
from scripts.local_postgres import LocalPostgres


def create(client):
    response = client.post("/v1/workspaces", json={"schema_version": "1.0", "idempotency_key": uuid4().hex})
    assert response.status_code == 201, response.text
    return response.json()


def command(snapshot, **extra):
    return {"schema_version": "1.0", "workspace_id": snapshot["workspace_id"], "context_ref": snapshot["context_ref"],
            "expected_state_version": snapshot["context"]["state_version"], "idempotency_key": uuid4().hex, **extra}


def post(client, route, body):
    response = client.post(route, json=body)
    assert response.status_code == 200, response.text
    return response.json()


def fill_draft(client, snapshot):
    while snapshot["draft"]["next_action"] is not None:
        next_action = snapshot["draft"]["next_action"]
        champion = next(item for item in snapshot["draft"]["pool"] if item["available"])
        snapshot = post(client, f"/v1/drafts/{snapshot['draft']['draft_id']}/actions", command(snapshot,
            expected_draft_version=snapshot["draft"]["draft_version"], action={**next_action, "champion_id": champion["champion_id"]}))
    return snapshot


def lock(client, snapshot):
    return post(client, f"/v1/drafts/{snapshot['draft']['draft_id']}/lock", command(snapshot, expected_draft_version=snapshot["draft"]["draft_version"]))


def activate(client, snapshot):
    plan = snapshot["plan"]
    return post(client, f"/v1/plans/{plan['plan_id']}/activate", command(snapshot, expected_plan_version=plan["plan_version"],
        selected_revision=plan["plan_version"], originating_context_hash=plan["originating_context_ref"]["context_hash"]))


def seek(client, snapshot, cursor):
    return post(client, f"/v1/replay/sessions/{snapshot['replay']['session_id']}/commands", command(snapshot, command="seek", cursor_game_ms=cursor))


def with_five(client, state):
    return post(client, f"/v1/workspaces/{state['workspace_id']}/lineup", command(state, **lineup()))


def start_replay(client, *, confirmed=False):
    state = create(client)
    return activate(client, lock(client, fill_draft(client, with_five(client, state) if confirmed else state)))


def test_connected_two_map_cycle_preserves_human_authority_and_history(client, visible_clock):
    state = with_five(client, create(client))
    response = client.post(f"/v1/drafts/{state['draft']['draft_id']}/lock", json=command(state, expected_draft_version=0))
    assert response.status_code == 422
    assert state["model_result"]["estimate"] is None
    assert state["model_result"]["status"] == "NO_RECOMMENDATION"
    state = lock(client, fill_draft(client, state))
    assert state["plan"]["lifecycle"] == "PROPOSED"
    assert state["context"]["plan_id"] is None
    state = activate(client, state)
    assert state["plan"]["activation"]["actor_id"] == "local-coach"
    assert state["replay"]["facts"]["mid_priority"] == {"value": None, "missing_reason": "NOT_OBSERVED"}
    state = seek(client, state, 539999)
    assert state["replay"]["facts"]["mid_priority"]["value"] is None
    assert all(item["kind"] != "ACTION_OPTION" for item in state["recommendations"])
    assert all("m1-mid" not in item["record"]["evidence_ids"] for item in state["recommendations"])
    state = seek(client, state, 540000)
    option = state["recommendations"][-1]
    assert option["kind"] == "ACTION_OPTION"
    assert option["action_basis"] == "PLAN_DERIVED"
    assert state["timing_window"]["status"] == "OPEN"
    original_context = option["context_ref"]
    state = post(client, f"/v1/recommendations/{option['recommendation_id']}/responses", command(state, response="ACCEPTED"))
    assert state["recommendations"][-1]["execution_status"] == "UNKNOWN"
    state = seek(client, state, 660000)
    withdrawn = next(item for item in state["recommendations"] if item["recommendation_id"] == option["recommendation_id"])
    assert withdrawn["lifecycle"] == "REVOKED"
    assert withdrawn["context_ref"] == original_context
    assert withdrawn["coach_response"] == "ACCEPTED"
    response = client.post(f"/v1/recommendations/{option['recommendation_id']}/responses", json=command(state, response="ACCEPTED"))
    assert response.status_code == 409
    state = seek(client, state, 1200000)
    assert state["replay"]["outcome_available"] is False
    assert state["series"]["completed_maps"] == []
    events = client.get(f"/v1/replay/sessions/{state['replay']['session_id']}/events", params={"workspace_id": state["workspace_id"]}).json()["events"]
    assert not any(event["event_type"] == "MAP_ENDED" for event in events)
    response = client.post(f"/v1/maps/{state['context']['map_id']}/review", json=command(state))
    assert response.status_code == 422
    assert client.get(f"/v1/workspaces/{state['workspace_id']}/snapshot").json()["series"]["teams"][0]["score"] == 0
    state = seek(client, state, 1201000)
    state = post(client, f"/v1/maps/{state['context']['map_id']}/review", command(state))
    assert state["review"]["accepted_options"] == 1
    assert state["review"]["observed_executions"] is None
    prior_picks = {value for values in state["draft"]["picks"].values() for value in values}
    prior_bans = set(state["draft"]["bans"])
    first_branch = state["context"]["branch_id"]
    first_map = state["context"]["map_id"]
    state = post(client, f"/v1/workspaces/{state['workspace_id']}/next-map", command(state))
    assert state["series"]["game_no"] == 2
    assert state["context"]["branch_id"] == first_branch
    assert state["context"]["map_id"] != first_map
    assert state["context"]["plan_id"] is None
    assert state["plan"]["lifecycle"] == "PROPOSED"
    assert state["plan"]["plan_version"] == 2
    assert all(not item["available"] for item in state["draft"]["pool"] if item["champion_id"] in prior_picks)
    assert all(item["available"] for item in state["draft"]["pool"] if item["champion_id"] in prior_bans)
    proposed = copy.deepcopy(state["plan"])
    state = lock(client, fill_draft(client, state))
    assert state["plan"]["plan_version"] == 3
    assert state["plan"]["parent_version"] == proposed["plan_version"]
    retained = client.app.state.store.read_state(state["workspace_id"])["plan_history"]
    archived = next(item for item in retained if item["plan_version"] == 2)
    assert archived["originating_context_ref"] == proposed["originating_context_ref"]
    assert archived["lifecycle"] == "ARCHIVED"
    state = activate(client, state)
    state = seek(client, state, 1201000)
    state = post(client, f"/v1/maps/{state['context']['map_id']}/review", command(state))
    assert state["stage"] == "COMPLETE"
    assert [team["score"] for team in state["series"]["teams"]] == [2, 0]
    response = client.post(f"/v1/workspaces/{state['workspace_id']}/next-map", json=command(state))
    assert response.status_code == 422


def test_direct_to_end_review_does_not_invent_prior_advice(client):
    state = seek(client, start_replay(client), 1201000)
    state = post(client, f"/v1/maps/{state['context']['map_id']}/review", command(state))
    assert state["review"]["accepted_options"] == 0
    assert any("No preparation option was evaluated" in line for line in state["review"]["lessons"])
    assert not any(item["kind"] == "ACTION_OPTION" for item in state["recommendations"])


def test_rewind_changes_generation_not_branch_and_retains_original_context(client, visible_clock):
    state = seek(client, start_replay(client, confirmed=True), 540000)
    old = copy.deepcopy(state)
    state = seek(client, state, 0)
    assert state["context"]["generation_id"] != old["context"]["generation_id"]
    assert state["context"]["branch_id"] == old["context"]["branch_id"]
    assert state["replay"]["facts"]["mid_priority"]["value"] is None
    assert all(item["kind"] != "ACTION_OPTION" for item in state["recommendations"])
    assert all("m1-mid" not in item["record"]["evidence_ids"] for item in state["recommendations"])
    retained_advice = client.app.state.store.read_state(state["workspace_id"])["recommendations"]
    assert any(item["record"]["kind"] == "ACTION_OPTION" for item in retained_advice)
    ref = old["context_ref"]["immutable_context_id"]
    retained = client.get(f"/v1/workspaces/{state['workspace_id']}/contexts/{ref}")
    assert retained.status_code == 200
    assert retained.json()["context"] == old["context"]
    response = client.post(f"/v1/replay/sessions/{state['replay']['session_id']}/commands", json=command(old, command="step"))
    assert response.status_code == 409


def test_review_counts_current_generation_and_retains_prior_acceptance_in_audit(client, visible_clock):
    state = seek(client, start_replay(client, confirmed=True), 540000)
    option = state["recommendations"][-1]
    state = post(client, f"/v1/recommendations/{option['recommendation_id']}/responses", command(state, response="ACCEPTED"))
    old_generation = state["context"]["generation_id"]
    state = seek(client, state, 0)
    state = seek(client, state, 1201000)
    state = post(client, f"/v1/maps/{state['context']['map_id']}/review", command(state))
    assert state["review"]["accepted_options"] == 0
    assert any("No preparation option was evaluated" in line for line in state["review"]["lessons"])
    prior = client.app.state.store.read_state(state["workspace_id"])["recommendations"]
    assert any(item["generation_id"] == old_generation and item["coach_response"] == "ACCEPTED" for item in prior)


def test_idempotency_returns_original_response_and_detects_content_reuse(client):
    body = {"schema_version": "1.0", "idempotency_key": uuid4().hex}
    first = client.post("/v1/workspaces", json=body).json()
    assert client.post("/v1/workspaces", json=body).json() == first
    action = command(first, expected_draft_version=0, action={**first["draft"]["next_action"], "champion_id": "C01"})
    path = f"/v1/drafts/{first['draft']['draft_id']}/actions"
    accepted = post(client, path, action)
    next_body = command(accepted, expected_draft_version=1, action={**accepted["draft"]["next_action"], "champion_id": "C02"})
    latest = post(client, path, next_body)
    assert post(client, path, action) == accepted
    changed = copy.deepcopy(action)
    changed["action"]["champion_id"] = "C03"
    conflict = client.post(path, json=changed)
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    assert client.get(f"/v1/workspaces/{first['workspace_id']}/snapshot").json() == latest


def test_concurrent_draft_commands_commit_only_one_step(client):
    state = create(client)
    store = client.app.state.store
    barrier = Barrier(2)
    def attempt(champion):
        body = command(state, expected_draft_version=0, action={**state["draft"]["next_action"], "champion_id": champion})
        barrier.wait()
        try:
            return store.mutate("draft.action", state["draft"]["draft_id"], body)
        except DomainError as error:
            return error.code
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(attempt, ("C01", "C02")))
    assert sum(isinstance(value, dict) for value in results) == 1
    assert "VERSION_CONFLICT" in results
    current = store.read_snapshot(state["workspace_id"])
    assert current["draft"]["draft_version"] == 1
    assert len(current["draft"]["actions"]) == 1


def test_draft_validation_is_read_only_and_invalid_action_consumes_no_step(client):
    state = create(client)
    body = command(state, expected_draft_version=0, action={**state["draft"]["next_action"], "champion_id": "C01"})
    assert client.post("/v1/drafts/validate", json=body).status_code == 200
    assert client.get(f"/v1/workspaces/{state['workspace_id']}/snapshot").json() == state
    body["action"]["kind"] = "PICK"
    response = client.post(f"/v1/drafts/{state['draft']['draft_id']}/actions", json=body)
    assert response.status_code == 422
    assert client.get(f"/v1/workspaces/{state['workspace_id']}/snapshot").json() == state


def test_contexts_and_resources_cannot_cross_workspaces(client):
    first, second = create(client), create(client)
    response = client.get(f"/v1/workspaces/{second['workspace_id']}/contexts/{first['context_ref']['immutable_context_id']}")
    assert response.status_code == 404
    body = command(second, expected_draft_version=0, action={**second["draft"]["next_action"], "champion_id": "C01"})
    response = client.post(f"/v1/drafts/{first['draft']['draft_id']}/actions", json=body)
    assert response.status_code == 404
    body["context_ref"] = first["context_ref"]
    response = client.post(f"/v1/drafts/{second['draft']['draft_id']}/actions", json=body)
    assert response.status_code == 409


def test_ingress_rejects_duplicate_keys_nonfinite_and_forged_fields(client):
    response = client.post("/v1/workspaces", content='{"schema_version":"1.0","idempotency_key":"one","idempotency_key":"two"}', headers={"Content-Type": "application/json"})
    assert response.status_code == 422
    response = client.post("/v1/workspaces", content='{"schema_version":"1.0","idempotency_key":NaN}', headers={"Content-Type": "application/json"})
    assert response.status_code == 422
    state = create(client)
    body = command(state, expected_draft_version=0, action={**state["draft"]["next_action"], "champion_id": "C01"})
    body["expected_state_version"] = True
    assert client.post(f"/v1/drafts/{state['draft']['draft_id']}/actions", json=body).status_code == 422
    body["expected_state_version"] = 0
    body["perspective"] = {"kind": "OBSERVER", "team_id": None}
    assert client.post(f"/v1/drafts/{state['draft']['draft_id']}/actions", json=body).status_code == 422


def test_local_actor_rejects_cross_site_and_untrusted_host(client):
    body = {"schema_version": "1.0", "idempotency_key": uuid4().hex}
    assert client.post("/v1/workspaces", json=body, headers={"Origin": "https://untrusted.example"}).status_code == 403
    assert client.get("/health", headers={"Host": "untrusted.example"}).status_code == 403


def test_fixture_metadata_does_not_include_future_events_or_winners(client):
    metadata = client.get("/v1/demo/fixture").json()
    assert metadata["synthetic"] is True
    assert "maps" not in metadata
    assert "events" not in metadata
    assert "winner_team_id" not in json.dumps(metadata)


def test_retained_manifest_checksum_and_expected_disclosure_checkpoints(client):
    manifest = json.loads((Path(__file__).resolve().parents[2] / "fixtures" / "synthetic" / "manifest.json").read_text())
    assert manifest["sha256"] == FIXTURE_SHA256
    state = start_replay(client)
    internal = client.app.state.store.read_state(state["workspace_id"])
    for expected in manifest["expected_checkpoints"]:
        internal["cursor_game_ms"] = expected["game_ms"]
        facts = facts_at(internal)
        assert facts["mid_priority"]["value"] == expected["mid_priority"]
        assert facts["river_vision"]["value"] == expected["river_vision"]
        assert (disclosed_outcome(internal) is not None) == expected["outcome_available"]
        assert timing_window(internal)["status"] == expected["timing_status"]


def test_prefix_invariance_ignores_undisclosed_future_records(monkeypatch):
    state = new_state("prefix-fixture")
    state["cursor_game_ms"] = 539999
    original_context = current_context(state)
    original_facts = facts_at(state)
    existing = FIXTURE["maps"][0]["events"]
    extra = {"event_id": "hidden-future", "game_ms": 539500, "available_game_ms": 1201000,
        "event_type": "CONDITION_OBSERVED", "payload": {"condition_id": "mid-priority", "value": False, "missing_reason": None}, "label": "Hidden future observation"}
    monkeypatch.setitem(FIXTURE["maps"][0], "events", existing + [extra])
    assert current_context(state) == original_context
    assert facts_at(state) == original_facts
    assert all(item["canonical"]["event_id"] != "hidden-future" for item in disclosed_events(state))


def test_semantic_hash_tracks_admitted_availability_even_when_facts_are_equal(monkeypatch):
    state = new_state("admissibility-fixture")
    state["cursor_game_ms"] = 600000
    before = current_context(state)
    before_facts = facts_at(state)
    original = FIXTURE["maps"][0]["events"]
    changed = copy.deepcopy(original)
    next(item for item in changed if item["event_id"] == "m1-mid")["available_game_ms"] = 540001
    monkeypatch.setitem(FIXTURE["maps"][0], "events", changed)
    after = current_context(state)
    assert facts_at(state) == before_facts
    assert after["snapshot_hash"] != before["snapshot_hash"]


def test_real_postgres_process_restart_preserves_committed_state(tmp_path):
    directory = tmp_path / "restart-database"
    with LocalPostgres(directory) as database:
        with TestClient(create_app(database.get_uri())) as client:
            state = create(client)
            state = post(client, f"/v1/drafts/{state['draft']['draft_id']}/actions", command(state,
                expected_draft_version=0, action={**state["draft"]["next_action"], "champion_id": "C01"}))
    with LocalPostgres(directory) as restarted:
        with TestClient(create_app(restarted.get_uri())) as client:
            restored = client.get(f"/v1/workspaces/{state['workspace_id']}/snapshot")
            assert restored.status_code == 200
            assert restored.json() == state


def test_response_conflicts_preserve_history_context_and_execution(client, visible_clock):
    state = seek(client, start_replay(client, confirmed=True), 540000)
    option = state["recommendations"][-1]
    route = f"/v1/recommendations/{option['recommendation_id']}/responses"
    first = command(state, response="ACCEPTED")
    accepted = post(client, route, first)
    store = client.app.state.store

    def history():
        with store.connect() as db:
            return db.execute("SELECT request_hash,snapshot FROM rift_decision_ledger "
                              "WHERE workspace_id=%s AND operation='recommendation.response' ORDER BY sequence",
                              (state["workspace_id"],)).fetchall()

    initial_ledger = history()
    assert len(initial_ledger) == 1
    conflict = client.post(route, json=command(state, response="REJECTED"))
    assert conflict.status_code == 409 and conflict.json()["error"]["code"] == "VERSION_CONFLICT"
    assert store.read_snapshot(state["workspace_id"]) == accepted
    assert post(client, route, first) == accepted
    assert history() == initial_ledger
    first_id = accepted["recommendations"][-1]["latest_response_id"]
    reject = command(accepted, response="REJECTED", expected_response_id=first_id)
    rejected = post(client, route, reject)
    second_id = rejected["recommendations"][-1]["latest_response_id"]
    again = post(client, route, command(rejected, response="ACCEPTED", expected_response_id=second_id))
    assert first_id != again["recommendations"][-1]["latest_response_id"]
    assert client.post(route, json={**reject, "idempotency_key": uuid4().hex}).status_code == 409
    assert post(client, route, reject) == rejected
    assert post(client, route, first) == accepted
    assert client.post(route, json={**reject, "expected_response_id": second_id}).json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    assert store.read_snapshot(state["workspace_id"]) == again
    assert len(history()) == 3
    for value in (accepted, rejected, again):
        assert value["context"] == state["context"] and value["context_ref"] == state["context_ref"]
        assert value["recommendations"][-1]["execution_status"] == "UNKNOWN"
    responses = store.read_state(state["workspace_id"])["coach_responses"]
    assert [row["response_id"] for row in responses] == [
        view["recommendations"][-1]["latest_response_id"] for view in (accepted, rejected, again)]


def test_pre_revision_response_receipt_replays_original_snapshot(client):
    from psycopg.types.json import Jsonb
    from rift_oracle.domain import digest

    state = seek(client, start_replay(client), 540000)
    target = state["recommendations"][-1]["recommendation_id"]
    route = f"/v1/recommendations/{target}/responses"
    body = command(state, response="DEFERRED")
    legacy = post(client, route, body)
    for recommendation in legacy["recommendations"]:
        recommendation.pop("latest_response_id", None)
    store = client.app.state.store
    with store.connect() as db:
        db.execute("UPDATE rift_commands SET request_hash=%s, response=%s WHERE workspace_id=%s AND idempotency_key=%s",
                   (digest({"target": target, "body": body}), Jsonb(legacy), state["workspace_id"], body["idempotency_key"]))
    assert post(client, route, body) == legacy
    response_id = store.read_state(state["workspace_id"])["coach_responses"][-1]["response_id"]
    assert store.read_snapshot(state["workspace_id"])["recommendations"][-1]["latest_response_id"] == response_id


def test_simultaneous_first_decisions_commit_once(client, visible_clock):
    state = seek(client, start_replay(client, confirmed=True), 540000)
    store = client.app.state.store
    target = state["recommendations"][-1]["recommendation_id"]
    barrier = Barrier(2)

    def decide(response):
        body = command(state, response=response)
        barrier.wait()
        try:
            store.mutate("recommendation.response", target, body)
            return response
        except DomainError as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(decide, ("ACCEPTED", "REJECTED")))
    assert results.count("VERSION_CONFLICT") == 1
    saved = store.read_state(state["workspace_id"])["coach_responses"]
    assert len(saved) == 1 and saved[0]["response"] in results


def test_result_preview_and_repeat_are_bound_to_disclosure(client, postgres):
    state = start_replay(client)
    for game in (1, 2):
        route = f"/v1/maps/{state['context']['map_id']}/review"
        before = seek(client, state, 1200000)
        assert before["replay"]["outcome_preview"] is None
        assert client.post(route, json=command(before)).status_code == 422
        shown = seek(client, before, 1201000)
        preview = shown["replay"]["outcome_preview"]
        assert preview["game_no"] == game and preview["available_game_ms"] == 1201000
        assert preview["event_id"] == shown["replay"]["revealed_events"][-1]["event_id"]
        with Store(postgres.get_uri()).connect() as db:
            stored = db.execute("SELECT state FROM rift_workspaces WHERE workspace_id=%s",
                                (state["workspace_id"],)).fetchone()[0]
        assert len(stored["completed_maps"]) == game - 1
        assert stored["scores"] == preview["current_scores"]
        request = command(shown)
        state = post(client, route, request)
        assert post(client, route, request) == state
        assert state["review"]["winner_team_id"] == preview["winner_team_id"]
        assert {t["team_id"]: t["score"] for t in state["series"]["teams"]} == preview["projected_scores"]
        assert len(state["series"]["completed_maps"]) == game
        if game == 1:
            state = post(client, f"/v1/workspaces/{state['workspace_id']}/next-map", command(state))
            state = activate(client, lock(client, fill_draft(client, state)))
    assert state["stage"] == "COMPLETE"


def test_duplicate_creation_has_one_ledger_entry(client, postgres):
    body = {"schema_version": "1.0", "fixture_id": "rehearsal-bo5-a", "idempotency_key": uuid4().hex}
    first = client.post("/v1/workspaces", json=body)
    second = client.post("/v1/workspaces", json=body)
    assert first.status_code == second.status_code == 201 and first.json() == second.json()
    workspace = first.json()["workspace_id"]
    with Store(postgres.get_uri()).connect() as db:
        assert db.execute("SELECT count(*) FROM rift_decision_ledger WHERE workspace_id=%s AND operation='workspace.create'",
                          (workspace,)).fetchone()[0] == 1
    assert client.post("/v1/workspaces", json={**body, "idempotency_key": uuid4().hex}).json()["workspace_id"] != workspace


def test_acceptance_boundary_retries_and_legacy_replay_recovery(client, visible_clock):
    from psycopg.types.json import Jsonb

    state = seek(client, start_replay(client, confirmed=True), 570000)
    store = client.app.state.store
    ws = state["workspace_id"]
    def route(option):
        return f"/v1/recommendations/{option['recommendation_id']}/responses"

    option = state["recommendations"][-1]
    accept = command(state, response="ACCEPTED")
    accepted = post(client, route(option), accept)
    state = seek(client, accepted, 571000)
    # Reproduce an open pre-fix workspace with an answered 09:30 row and a new pending 09:31 row.
    internal = store.read_state(ws)
    for row in internal["recommendations"]:
        row.pop("opportunity_id", None)
        row.pop("inherited_response_id", None)
    internal["recommendations"][-1]["coach_response"] = "PENDING"
    with store.connect() as db:
        db.execute("UPDATE rift_workspaces SET state=%s WHERE workspace_id=%s", (Jsonb(internal), ws))
    state = store.read_snapshot(ws)
    for cursor in (571000, 572000, 573000):
        state = seek(client, state, cursor)
        current = state["recommendations"][-1]
        assert current["coach_response"] == "ACCEPTED"
        assert current["latest_response_id"] == accepted["recommendations"][-1]["latest_response_id"]
        assert current["opportunity_id"] == option["opportunity_id"]
    assert post(client, route(option), accept) == accepted
    assert len(store.read_state(ws)["coach_responses"]) == 1
    # A seek over a documented telemetry gap starts a new opportunity even without a stop inside it.
    state = seek(client, state, 589999)
    recovered = state["recommendations"][-1]
    assert recovered["coach_response"] == "PENDING" and recovered["latest_response_id"] is None
    assert recovered["opportunity_id"] != option["opportunity_id"]
    state = seek(client, state, 590000)
    assert state["recommendations"][-1]["opportunity_id"] == recovered["opportunity_id"]
    # A rewind creates a fresh decision. Starting at the exact boundary still succeeds.
    state = seek(client, state, 589999)
    assert state["recommendations"][-1]["coach_response"] == "PENDING"
    state = seek(client, state, 590000)
    boundary = state["recommendations"][-1]
    assert boundary["opportunity_id"] != option["opportunity_id"]
    state = post(client, route(boundary), command(state, response="ACCEPTED"))
    for cursor in (590001, 600000, 649000, 650000, 660000):
        state = seek(client, state, cursor)
        assert client.post(route(boundary), json=command(state, response="ACCEPTED")).status_code == 409
        assert client.post(route(state["recommendations"][-1]), json=command(state, response="ACCEPTED")).status_code == 422
    state = seek(client, state, 1201000)
    state = post(client, f"/v1/maps/{state['context']['map_id']}/review", command(state))
    assert state["review"]["accepted_options"] == 1 and state["review"]["observed_executions"] is None
