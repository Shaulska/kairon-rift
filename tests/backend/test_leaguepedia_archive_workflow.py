"""A real-source scouting finding reaches the plan of a manual series for either staff side."""
from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from rift_oracle.app import create_app
from test_connected_workflow import command
from test_stage06_strategic_agent import _ask_body
from tests.adapters.test_leaguepedia_scouting import build_archive, later_game_rows


def _finding(profile: dict, axis: str) -> dict:
    candidate = next(item for item in profile["decision_findings"] if item["axis"] == axis)
    return {
        **{key: candidate[key] for key in (
            "finding_id", "cutoff", "axis", "evidence_basis", "visibility", "summary", "denominator",
        )},
        **{key: profile[key] for key in ("team_id", "team_name", "as_of", "source_mode")},
        "target_assumption": "Keep a later-map ban ready",
        "decision_effect": "REOPENS",
    }


@pytest.mark.parametrize("home,away,staff", [
    ("team-beta", "team-alpha", "team-beta"),
    ("team-alpha", "team-beta", "team-beta"),
])
def test_leaguepedia_finding_attaches_to_manual_series_plan(postgres, tmp_path, home, away, staff):
    archive = build_archive(tmp_path / "archive.sqlite", later_game_rows())
    names = {"team-alpha": "Alpha", "team-beta": "Beta"}
    with TestClient(create_app(postgres.get_uri(), scouting_db_path=archive), base_url="http://127.0.0.1") as client:
        created = client.post("/v1/workspaces", json={
            "schema_version": "1.0", "idempotency_key": uuid4().hex, "origin": "MANUAL",
            "manual_setup": {
                "home_team_id": home, "home_team_name": names[home],
                "away_team_id": away, "away_team_name": names[away],
                "staff_team_id": staff, "series_format": "BO3", "patch_id": "26.24",
                "ruleset_id": "fearless-bo3-v1",
            },
        })
        assert created.status_code == 201, created.text
        state = created.json()
        path = f"/v1/workspaces/{state['workspace_id']}/assessment"
        as_of = state["context"]["history_cutoff"]

        before = client.post(
            f"/v1/workspaces/{state['workspace_id']}/agent/ask",
            json=_ask_body(state, "What does the opponent scouting profile support or challenge?"),
        )
        assert before.status_code == 200, before.text
        missing = before.json()
        assert missing["status"] == "ABSTAIN_MISSING_EVIDENCE"
        assert "COACH_AUTHORITY_REQUIRED" not in before.text
        assert "attach a finding" in missing["sections"]["available_option"]
        assert missing["verification"]["passed"]

        own = client.get("/v1/scouting/profile", params={"team_id": "team-beta", "as_of": as_of}).json()
        rejected = client.post(path, json=command(
            state, operation="ATTACH_SCOUTING", scouting_finding=_finding(own, "ROLE_POOL_BLIND"),
        ))
        assert rejected.status_code == 422
        assert rejected.json()["error"]["code"] == "SCOUTING_SCOPE"

        profile = client.get("/v1/scouting/profile", params={"team_id": "team-alpha", "as_of": as_of}).json()
        for axis in ("SERIES_ADAPTATION", "ROLE_POOL_BLIND"):
            response = client.post(path, json=command(
                state, operation="ATTACH_SCOUTING", scouting_finding=_finding(profile, axis),
            ))
            assert response.status_code == 200, response.text
            state = response.json()
        attached = {item["axis"]: item for item in state["attached_scouting_findings"]}
        assert set(attached) == {"SERIES_ADAPTATION", "ROLE_POOL_BLIND"}
        assert attached["SERIES_ADAPTATION"]["source_mode"] == "LEAGUEPEDIA_ARCHIVE"
        assert "LaterChamp in 0/12 Game 1 maps" in attached["SERIES_ADAPTATION"]["summary"]
        assert state["context"]["plan_id"] is None
        scoped = client.get("/v1/scouting/profile", params={
            "team_id": "team-alpha", "as_of": as_of, "patch": "26.24",
        }).json()
        candidate = scoped["access_findings"]["2:LaterChamp"]
        exact = _finding({**scoped, "decision_findings": [candidate]}, candidate["axis"])
        assert "26.24" in exact["summary"] and "12/12 overall" in exact["summary"]
        for change in ({"denominator": 13}, {"summary": "Unsupported sample."}):
            bad = client.post(path, json=command(state, operation="ATTACH_SCOUTING", scouting_finding={**exact, **change}))
            assert bad.status_code == 422 and bad.json()["error"]["code"] == "SCOUTING_SCOPE"
        saved = client.post(path, json=command(state, operation="ATTACH_SCOUTING", scouting_finding=exact))
        assert saved.status_code == 200, saved.text
        state = saved.json()
        assert state["attached_scouting_findings"][-1]["summary"] == exact["summary"]

        answer = client.post(
            f"/v1/workspaces/{state['workspace_id']}/agent/ask",
            json=_ask_body(state, "What does opponent scouting show?"),
        )
        assert answer.status_code == 200, answer.text
        cited = {item["evidence_basis"] for item in answer.json()["citations"] if item["source_module"] == "SCOUTING"}
        assert cited == {"OBSERVED_DRAFT"}
