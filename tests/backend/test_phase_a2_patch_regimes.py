from copy import deepcopy

from fastapi.testclient import TestClient
import pytest

from rift_oracle import domain
from rift_oracle.app import create_app
from rift_oracle.draft_range import DraftRangeService
from rift_oracle.ops_runner import OpsRunner
from rift_oracle.patch_regimes import (
    classify_patch, evaluate_model_regime_status, evaluate_patch_horizon, parse_patch_version,
)
from rift_oracle.scouting import ScoutingService
from test_stage06_strategic_agent import _advance_to_replay, _create_workspace, _ephemeral_tokens, _shared_config

NOW = "2027-01-07T00:00:00Z"
AS_OF = "2026-11-30T11:59:59Z"


def snapshot(analyzer, build="27.01.1", **kwargs):
    return analyzer.register_snapshot(build=build, observed_at_utc=NOW, champions={}, **kwargs)


def test_numeric_floor_and_model_domain():
    assert parse_patch_version("27.01") == parse_patch_version("27.1") == (27, 1)
    assert parse_patch_version("16.9") < parse_patch_version("16.22")
    for invalid in ("", "0.1", "27.00", "27", "27.01.1", "27.x", " 27.1", "-1.2"):
        with pytest.raises(domain.DomainError):
            parse_patch_version(invalid)
    assert classify_patch("26.23") == "MINOR_BALANCE"
    assert classify_patch("27.01") == "MAJOR_REGIME_RESET"
    assert classify_patch("27.1", "MID_SEASON_SHIFT") == "MID_SEASON_SHIFT"
    cohort = evaluate_patch_horizon(["16.9", "16.22", "27.1", None], "27.01", "16.22")
    assert cohort.crosses_regime_reset_boundary and cohort.pre_reset_excluded_count == 1
    assert cohort.pre_reset_maps == cohort.active_era_maps == 1
    for pin in (None, "27.1", "27.10"):
        assert evaluate_model_regime_status("16.22-16.23", "27.01", pin) == "MODEL_NOT_ADMITTED_NEW_REGIME"
    assert evaluate_model_regime_status("16.23", "27.01", "16.22") == "SAME_REGIME"
    assert evaluate_model_regime_status("27.1", "27.01", None) == "SAME_REGIME"


def test_persistence_rollback_protection_and_read_only(tmp_path):
    path = tmp_path / "ops"
    ro = OpsRunner(path, read_only=True).patch_analyzer
    assert ro.list_regimes() == [] and ro.get_active_regime() is None
    with pytest.raises(PermissionError):
        snapshot(ro)
    assert not path.exists()
    runner = OpsRunner(path)
    writer = runner.patch_analyzer
    snapshot(writer, "26.23.1")
    snapshot(writer, "26.1.1", regime_class="MID_SEASON_SHIFT")
    assert not ro.get_active_regime()
    snapshot(writer)
    snapshot(writer, "27.1.2")
    active = ro.get_active_regime()
    assert active.era_id == "2027-S1" and active.applies_as_default_floor
    assert active.reset_patch == "27.01"
    health = runner.build_health_response()
    assert health.active_regime == active
    assert [(a.code, a.severity) for a in health.active_alerts] == [("MAJOR_REGIME_RESET_OPENED", "WARNING")]
    snapshot(writer, "27.12.1")
    snapshot(writer, "27.14.1")
    writer.register_patch_regime(reset_patch="27.12", regime_class="MAJOR_REGIME_RESET", detected_at_utc=NOW)
    snapshot(writer, "27.12.2")
    snapshot(writer, "25.1.1")
    assert ro.get_active_regime().reset_patch == "27.12"
    assert ro.get_active_regime().ddragon_build == "27.12.1"
    assert ro.list_regimes()[0].era_id == ro.get_active_regime().era_id
    assert sum(r.applies_as_default_floor for r in ro.list_regimes()) == 1
    assert next(r for r in ro.list_regimes() if r.reset_patch == "27.01").status == "ARCHIVED"


def test_pa41_live_floor_and_saved_workspace(postgres, tmp_path):
    path = tmp_path / "ops"
    writer = OpsRunner(path).patch_analyzer
    with TestClient(create_app(postgres.get_uri(), ops_state_dir=path)) as client:
        workspace = _create_workspace(client)
        url = "/v1/workspaces/" + workspace["workspace_id"]
        before = client.get(url + "/snapshot").json()
        assert before == workspace
        replay = _advance_to_replay(client)
        replay_url = "/v1/workspaces/" + replay["workspace_id"] + "/snapshot"
        saved_replay = client.get(replay_url).json()
        assert saved_replay == replay
        assert saved_replay["stage"] == "REPLAY"
        params = {"team_id": "team-ember", "as_of": AS_OF}

        def profile(**filters):
            response = client.get("/v1/scouting/profile", params={**params, **filters})
            assert response.status_code == 200
            return response.json()

        original = profile()
        assert original["eligible_team_maps"] == 6
        assert client.get(url + "/draft-range").json()["candidates"]
        snapshot(writer)
        response = client.get("/v1/patch-regimes")
        assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
        assert response.json()["default_from_patch"] == "27.01"
        assert response.json()["model_regime_status"]["M02_L2_cond"] == "MODEL_NOT_ADMITTED_NEW_REGIME"
        assert client.get("/v1/ops/health").json()["active_regime"] == response.json()["active_regime"]
        empty = profile()
        assert empty["eligible_team_maps"] == empty["role_pools"]["total_picks"] == 0
        assert empty["regime"]["pre_reset_excluded_maps"] == 6
        assert empty["regime"]["warnings"] == ["PRE_RESET_ARCHIVAL"]
        assert not empty["role_pools"]["top_team_bans"] and not empty["role_pools"]["top_bans_against"]
        assert not profile(patch="26.22")["objectives"]["matched_patch_peers"]["team_maps"]
        assert not profile(patch="26.22", from_patch="26.23")["episodes"]
        wide = profile(from_patch="26.22")
        assert "CROSSES_REGIME_RESET_BOUNDARY" in wide["regime"]["warnings"]
        assert wide["regime"]["pre_reset_maps"] == 6 and not wide["regime"]["active_era_maps"]
        assert wide["role_pools"] == original["role_pools"]
        assert all("6 archival before 27.01" in f["summary"] for f in wide["decision_findings"])
        assert wide["decision_findings"][0]["finding_id"] != original["decision_findings"][0]["finding_id"]
        assert all(e["archival_status"] == "PRE_RESET_ARCHIVAL" for e in wide["episodes"])
        assert profile(from_patch="26.23")["eligible_team_maps"] == 4
        for param in ("patch", "from_patch"):
            bad = client.get("/v1/scouting/profile", params={**params, param: "27.invalid"})
            assert bad.status_code == 422 and "INVALID_SCHEMA" in bad.text
        draft = client.get(url + "/draft-range").json()
        assert draft["regime_admission_status"] == "MODEL_NOT_ADMITTED_NEW_REGIME"
        assert draft["serving_admission"] == "MODEL_NOT_ADMITTED" and not draft["candidates"]
        assert draft["probability_sum"] is None and draft["other_mass"] is None
        assert client.get(url + "/snapshot").json() == before
        assert client.get(replay_url).json() == saved_replay


def test_pinned_workspace_and_mixed_era():
    service = ScoutingService()
    draft = DraftRangeService(service)
    try:
        state = domain.new_state("historical")
        state["patch_id"] = "16.22"
        original = deepcopy(state)
        prior = draft.evaluate_workspace(state)
        service.active_reset_patch = lambda: "27.01"
        assert draft.evaluate_workspace(state) == prior and state == original
        current = service.build_profile("team-ember", AS_OF, active_reset_patch="26.23")
        assert current["eligible_team_maps"] == 4
        assert current["role_pools"] == service.build_profile(
            "team-ember", AS_OF, patch="26.23", from_patch="26.23")["role_pools"]
        wide = service.build_profile("team-ember", AS_OF, active_reset_patch="26.23", from_patch="26.22")
        assert wide["regime"]["active_era_maps"] == 4 and wide["regime"]["pre_reset_maps"] == 2
    finally:
        draft.close()
        service.close()


def test_unconfigured_and_auth(postgres):
    with TestClient(create_app(postgres.get_uri())) as client:
        data = client.get("/v1/patch-regimes").json()
        assert not data["configured"] and data["regimes"] == [] and data["active_regime"] is None
        run = next(r for r in client.get("/v1/research/runs").json()["runs"] if r["run_id"] == "WF-102-m02-g4-g6")
        assert [run["gate_results"][i]["status"] for i in (4, 6, 8)] == ["FAIL_OFFLINE", "PASS_OFFLINE", "OPEN"]
        assert run["serving_admission"] == "MODEL_NOT_ADMITTED"
    tokens = _ephemeral_tokens()
    with TestClient(create_app(postgres.get_uri(), staff_auth=_shared_config(tokens))) as client:
        assert client.get("/v1/patch-regimes").status_code == 401
        assert client.get("/v1/patch-regimes", headers={"Authorization": "Bearer " + tokens["viewer_a"]}).status_code == 200
