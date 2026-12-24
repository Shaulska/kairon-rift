"""WF-101 contract, isolation and disclosure tests against the workspace store."""
import secrets
import sqlite3
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from rift_oracle import ops_runner
from test_stage05_plan_monitor import _advance_to_replay, _advance_to_review, _cmd
from rift_oracle.app import create_app
from rift_oracle.ops_runner import GateEvaluationInput, OpsRunner

BRIEF = {"format": "MARKDOWN", "scope": "FULL_BRIEF"}
RUNS = "/v1/research/runs"


def workspace(client, headers=None):
    response = client.post("/v1/workspaces", headers=headers,
                           json={"schema_version": "1.0", "idempotency_key": uuid4().hex})
    assert response.status_code == 201
    return "/v1/workspaces/" + response.json()["workspace_id"] + "/export"


def test_archive(client):
    client.app.state.ops_runner = None
    response = client.get(RUNS)
    assert response.headers["cache-control"] == "no-store"
    data = response.json()
    assert data["registry_status"] == "UNCONFIGURED"
    assert data["registry_models"] == data["promotion_decisions"] == []
    assert len({run["run_id"] for run in data["runs"]}) >= 8
    for run in data["runs"]:
        assert Path(run["source_audit_doc"]).is_file()
        assert run["serving_admission"] == ("M08_MODEL_NOT_ADMITTED" if run["model_id"] == "M08"
                                            else "MODEL_NOT_ADMITTED")
        assert [g["gate_id"] for g in run["gate_results"]] == [f"G{i}" for i in range(9)]
    shadow = next(r for r in data["runs"] if r["model_id"] == "M02_L2_cond" and "shadow" in r["run_id"])
    assert all(shadow["gate_results"][i]["status"] == "OPEN" for i in (4, 6))
    assert "WF-092 F3" in shadow["rejection_reason"]


def test_registry_read_only(client, tmp_path, monkeypatch):
    root = tmp_path / "ops"
    reader = OpsRunner(root, read_only=True)
    client.app.state.ops_runner = reader
    assert client.get(RUNS).json()["promotion_decisions"] == []
    assert reader.model_registry.list_promotion_decisions("M02") == []
    assert not root.exists()
    writer = OpsRunner(root, mode="SYNTHETIC")
    registry = writer.model_registry
    registry.register_model(model_id="M02", version="test", target_domain="draft", patch_domain="16.23",
                            weights_sha256="sha256:" + "1"*64, dataset_version="ds", feature_version="v1",
                            as_of_cutoff_utc="2026-12-03T00:00:00Z")
    registry.evaluate_and_gate_promotion("M02", "test", GateEvaluationInput(
        provenance_verified=True, target_data_valid=True, temporal_split_ok=True, leakage_free=True,
        delta_log_loss=-0.5, diagnostic_notes={"private": "do-not-expose"}))
    monkeypatch.setattr(ops_runner, "_connect_ops_db", lambda *_: pytest.fail("writable connection"))
    assert reader.model_registry.list_promotion_decisions("M02")[0]["decision"] == "BLOCKED"
    response = client.get(RUNS)
    assert response.json()["registry_models"][0]["model_id"] == "M02"
    assert response.json()["promotion_decisions"][0]["decision"] == "BLOCKED"
    assert "do-not-expose" not in response.text and "diagnostic_payload" not in response.text

    client.app.state.ops_runner = writer
    assert client.get(RUNS).json() == response.json()

    def unavailable(self):
        raise sqlite3.OperationalError("private path")
    monkeypatch.setattr(ops_runner.ModelRegistryService, "list_models", unavailable)
    response = client.get(RUNS)
    assert response.status_code == 503 and response.json()["error"]["code"] == "SOURCE_UNAVAILABLE"
    assert "private path" not in response.text
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("flags", [{"include_raw_payload": True}, {"include_observer_only_telemetry": True},
                                   {"perspective_kind": "OBSERVER"}])
def test_policy(client, flags):
    response = client.post(workspace(client), json=BRIEF | flags)
    assert response.status_code == 403 and response.headers["cache-control"] == "no-store"
    error = response.json()["error"]
    assert error["code"] == "POLICY_DENIED" and error["recovery_hint"]


def test_invalid_request(client):
    path = workspace(client)
    assert client.post(path, json=BRIEF | {"as_of_seconds": -1}).status_code == 422
    assert client.post("/v1/workspaces/missing/export", json=BRIEF).status_code == 404


@pytest.mark.parametrize("fmt", ["MARKDOWN", "PRINT_HTML"])
def test_team_brief(client, monkeypatch, fmt):
    path = workspace(client)
    monitor = client.app.state.plan_monitor
    evaluate = monitor.evaluate_workspace

    def poisoned(state, **kwargs):
        assert kwargs["perspective_kind"] == "TEAM"
        result = evaluate(state, **kwargs)
        result["overview_timeline"] = [{"enemy_x": 98123400197, "enemy_gold": 88123400197,
                                       "ward_purchases": 78123400197, "npc_clock": 68123400197, "ultimate": 58123400197}]
        result["marks"][0]["original_evidence"]["summary"] = "private-observer-value"
        result["active_window"]["latest_feasible_start_ms"] = 68123400197
        result["active_window"]["consequence"] = "private-observer-value"
        result["redacted_observer_fields"].append("private-observer-value")
        return result

    monkeypatch.setattr(monitor, "evaluate_workspace", poisoned)
    response = client.post(path, json=BRIEF | {"format": fmt, "as_of_seconds": 620, "include_correction": True})
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    assert all(value not in response.text for value in ("98123400197", "88123400197", "78123400197", "68123400197", "58123400197",
                                                       "private-observer-value"))
    body = response.json()["content"]
    for field in ("Kairon Rift Export", "TEAM_VISION_UNKNOWN", "Unknown / Redacted (OBSERVER_ONLY_REDACTED)",
                  "MODEL_NOT_ADMITTED", "context_hash", "plan_version", "DISABLEMENTS_UNVERIFIED"):
        assert field in body
    assert body.index("AS_KNOWN_THEN") < body.index("CORRECTED_RECONSTRUCTION")
    assert "610 s" in body


def test_escaped_plan(client, monkeypatch):
    review = _advance_to_review(client, _advance_to_replay(client))
    base = "/v1/workspaces/" + review["workspace_id"]
    mark = client.get(base + "/monitor").json()["marks"][-1]
    note = '<script>alert(1)</script>'
    response = client.post(base + "/review/adapt", json=_cmd(
        review, mark_id=mark["mark_id"], alternative_id=mark["adaptation_alternatives"][0]["alternative_id"],
        coach_note=note))
    assert response.status_code == 200
    path = base + "/export"
    store = client.app.state.store
    state = store.read_state(review["workspace_id"])
    state["plan"]["assumptions"].append('"><img src=x onerror="alert(2)">')
    monkeypatch.setattr(store, "read_state", lambda *a, **kw: state)
    body = client.post(path, json=BRIEF | {"format": "PRINT_HTML", "include_monitor": False}).json()["content"]
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in body
    assert "<script" not in body and "<img" not in body and "@media print" in body
    assert "&quot;&gt;&lt;img" in body
    assert "PROPOSED" in body and "Observed executions</strong> · Unknown" in body
    early = client.post(path, json=BRIEF | {"as_of_seconds": 540, "include_correction": True}).json()["content"]
    monitor = early.split("## Monitor · AS_KNOWN_THEN")[1]
    assert "1200 s" not in monitor and "610 s" not in monitor
    assert "None disclosed by cutoff" in monitor
    assert note not in client.post(path, json=BRIEF).json()["content"]


def test_shared_staff(postgres):
    accounts = [dict(actor_id=actor, team_id=team, display_name=actor, role=role, token=secrets.token_urlsafe(24))
                for actor, team, role in (("coach", "team-aurora", "COACH"), ("viewer", "team-aurora", "VIEWER"),
                                          ("analyst", "team-aurora", "ANALYST"), ("other", "team-ember", "COACH"))]
    headers = [{"Authorization": "Bearer " + a["token"]} for a in accounts]
    config = dict(session_secret=secrets.token_hex(32), accounts=accounts)
    with TestClient(create_app(postgres.get_uri(), staff_auth=config)) as client:
        assert client.get(RUNS).status_code == 401
        path = workspace(client, headers[0])
        assert client.post(path, json=BRIEF).status_code == 401
        for header in headers[:3]:
            assert client.get(RUNS, headers=header).status_code == 200
        assert client.post(path, headers=headers[0], json=BRIEF).status_code == 200
        assert client.post(path, headers=headers[2], json=BRIEF).status_code == 200
        viewer_denied = client.post(path, headers=headers[1], json=BRIEF)
        assert viewer_denied.status_code == 403 and viewer_denied.json()["error"]["code"] == "FORBIDDEN_ROLE"
        denied = client.post(path, headers=headers[-1], json=BRIEF)
        assert denied.status_code == 403 and denied.json()["error"]["code"] == "FORBIDDEN_TEAM"


def test_scope_and_embedded_scouting(client, monkeypatch):
    replay = _advance_to_replay(client)
    store = client.app.state.store
    state = store.read_state(replay["workspace_id"])
    state["attached_scouting_findings"] = [dict(
        finding_id="hidden", team_id="team-ember", team_name="Ember", as_of="2026-12-01T00:00:00Z",
        cutoff="2026-12-01T00:00:00Z", axis="RIVER_ENTRY_PROXY", evidence_basis="OBSERVER_SPATIAL_PROXY",
        visibility="TEAM_VISION_UNKNOWN", source_mode="SYNTHETIC_FIXTURE", summary="hidden-spatial-summary",
        target_assumption="priority", decision_effect="REOPENS", denominator=4,
    )]
    state["plan"]["assumptions"].append("hidden-spatial-summary")
    monkeypatch.setattr(store, "read_state", lambda *a, **kw: state)
    path = "/v1/workspaces/" + replay["workspace_id"] + "/export"
    for scope in ("PLAN", "DECISION_REVIEW", "FULL_BRIEF"):
        response = client.post(path, json=BRIEF | {"scope": scope, "include_monitor": False})
        assert response.status_code == 200
        body = response.json()["content"]
        assert "hidden-spatial-summary" not in response.text and "AS_KNOWN_THEN" not in body
        assert ("## Current plan" in body) == (scope != "DECISION_REVIEW")
        assert ("## Current decisions" in body) == (scope != "PLAN")
        assert "ACTIVE" in body
