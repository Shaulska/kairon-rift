"""Offline PA40 and PA44 exercises against the real PostgreSQL and read-only KB paths."""
import json
import secrets

import pytest
from fastapi.testclient import TestClient

from rift_oracle.app import create_app
from rift_oracle.kb_store import build_kb
from rift_oracle.ops_runner import OpsRunner
from tests.adapters.test_phase_b2_kb_adapters import Catalog, edition, rows, source
from tests.backend.test_phase_b1_playbook_spaces import BLUEPRINT, BOOKS, error, workspace

EVAL = "/v1/draft-forge/evaluate"
OVERRIDES = "/v1/draft-forge/roster-overrides"
ROLES = ["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT"]
SLOTS = [dict(role=role, champion_id=f"C{i:02}") for i, role in enumerate(ROLES, 1)]
ENEMY = dict(mode="MANUAL_DRAFT", slots=[dict(role="TOP", champion_id="C06")])
NOTE = dict(scope="PERSONAL", champion_id="C01", player_slot="TOP", comfort_tier="SIGNATURE",
            coach_weight_delta=0.7, note="Practice pick")


def forge_fixture(folder):
    # Keep the synthetic workspace IDs identical across all three offline sources.
    paths = [edition(folder, patch, 24) for patch in ("16.9", "27.1")]
    for path in paths:
        data = json.loads(path.read_text())
        for i, champ in enumerate(data["data"].values(), 1):
            champ["id"] = f"C{i:02}"
            if i != 1:
                champ["tags"] = ["Marksman"]
        path.write_text(json.dumps(data))
    game = list(rows(1, "LCK"))
    for row in game:
        for key, value in row.items():
            if value.startswith("C") and value[1:].isdigit():
                row[key] = f"C{int(value[1:]):02}"
    path = folder / "forge.sqlite"
    build_kb(path, Catalog(paths), [source(folder, game)], synthetic=True)
    return path


def evaluate(client, **fields):
    response = client.post(EVAL, json=fields)
    assert response.status_code == 200, response.text[:400]
    assert response.headers["cache-control"] == "no-store"
    return response.json()


def test_pa40(postgres, tmp_path):
    runner = OpsRunner(tmp_path / "ops")
    with TestClient(create_app(postgres.get_uri(), kb_db_path=forge_fixture(tmp_path), ops_runner=runner)) as c:
        query = dict(next_role="TOP", opponent_frame=ENEMY, unavailable_champions=["C07"], ally_slots=SLOTS[1:2])
        result = evaluate(c, **query)
        assert result["m04_composition_model"]["admission_status"] == "MODEL_NOT_ADMITTED"
        assert not {"C06","C02","C07"}.intersection(x["champion_id"] for x in result["candidates"])
        first = result["candidates"][0]
        for row in (first, first["synergies"][0], first["matchups"][0]):
            assert row["wins"] == row["games"] == 1 and row["prior_weight_m"] == 10
            assert row["sparse_support"] and row["shrunk_win_rate"] == 6/11
            assert row["wilson_95"] == pytest.approx([0.20654931437723745, 1])
        assert first["matchups"][0]["lane_delta_15m_avg"] == 42
        assert first["matchups"][0]["lane_delta_15m_n"] == 1
        created = c.post(OVERRIDES, json=NOTE).json()
        after = evaluate(c, **query)["candidates"][0]
        assert after.pop("coach_override")["source"] == "COACH_OVERRIDE"
        assert after == {k:v for k,v in first.items() if k != "coach_override"}
        assert evaluate(c, **query, override_scope="NONE")["candidates"][0]["coach_override"] is None
        assert c.delete(OVERRIDES + "/" + created["override_id"]).is_success
        runner.patch_analyzer.register_snapshot(build="27.01.1", observed_at_utc="2027-01-07T00:00:00Z", champions={})
        for i in range(6):
            data = evaluate(c, ally_slots=SLOTS[:i], next_role=ROLES[i] if i < 5 else None,
                            opponent_frame=ENEMY, unavailable_champions=["C07"])
            assert data["horizon"]["effective_from_patch"] == "27.01"
            assert "NEW_REGIME_INSUFFICIENT_PRO_SAMPLE" in data["horizon"]["warnings"]
            assert data["structural_passport"]["structural_coverage_count"] == i
            assert bool(data["candidates"]) == (i < 5)
            for row in data["candidates"] + data["synergies"] + data["matchups"]:
                assert row["games"] == 0 and row["sparse_support"]
                assert row["shrunk_win_rate"] is row["wilson_95"] is None
        assert len(data["synergies"]) == 10 and len(data["matchups"]) == 5
        assert data["m04_composition_model"]["estimate"] is None
        assert data["m04_composition_model"]["admission_status"] == "MODEL_NOT_ADMITTED_NEW_REGIME"
        assert "LOW_WAVECLEAR_DEFENSE" in {gap["code"] for gap in data["structural_passport"]["gaps"]}
        assert data["fearless_resilience"][0]["single_point_of_failure"]
        for row in data["fearless_resilience"]:
            assert len(row["substitutes"]) == 3
            assert all(int(s["champion_id"][1:]) > 7 for s in row["substitutes"])
        assert evaluate(c, from_patch="16.9", next_role="TOP")["horizon"]["crosses_regime_reset_boundary"]
        record = c.post(BOOKS, json=BLUEPRINT | dict(ally_slots=SLOTS, opponent_frame=ENEMY,
                        structural_passport=data["structural_passport"])).json()
        path = BOOKS+"/"+record["blueprint_id"]
        assert c.get(path).json()["structural_passport"] == data["structural_passport"]
        published = c.post(path+"/publish", json={"expected_version":1}).json()
        assert published["opponent_frame"]["slots"][0]["champion_id"] == "C06"
        state = workspace(c)
        sent = c.post(BOOKS+"/"+published["blueprint_id"]+"/send-to-workspace",
                      json=dict(expected_version=1, workspace_id=state["workspace_id"])).json()
        assert sent["workspace"]["plan"]["lifecycle"] == "PROPOSED"
        assert sent["workspace"]["plan"]["activation"] is None
        assert c.post(path+"/update", json=dict(expected_version=1, ally_slots=[])).json()["structural_passport"] is None


def test_loopback_unconfigured(client):
    frame = dict(mode="WORKSPACE_SCOUTING", workspace_id=workspace(client)["workspace_id"])
    result = evaluate(client, next_role="TOP", opponent_frame=frame)
    assert not result["kb_configured"] and result["candidates"]
    assert result["workspace_range"]["model_id"] == "M02_L2_cond"
    team = client.post(OVERRIDES, json=NOTE | {"scope":"TEAM"}).json()
    assert team["owner_team_id"] == "local-team"
    assert client.delete(OVERRIDES + "/" + team["override_id"]).is_success
    for fields in (dict(league="ERL"), dict(from_patch="27.2", to_patch="27.1"), dict(ally_slots=SLOTS*2),
                   dict(ally_slots=SLOTS, next_role="TOP"), dict(ally_slots=SLOTS, unavailable_champions=["C01"]),
                   dict(opponent_frame={"mode":"WORKSPACE_SCOUTING"}), dict(ally_slots=SLOTS, opponent_frame={
                       "mode":"MANUAL_DRAFT","slots":SLOTS})):
        error(client.post(EVAL, json=fields), 422, "INVALID_SCHEMA")
    error(client.post(OVERRIDES, json=NOTE | {"coach_weight_delta":1.1}), 422, "INVALID_SCHEMA")


@pytest.mark.parametrize("mode", ["staff","accounts"])
def test_pa44(postgres, mode):
    roles = [("forge-ann","forge-alpha","ANALYST"), ("forge-ben","forge-alpha","COACH"), ("forge-vic","forge-alpha","VIEWER"), ("forge-dan","forge-beta","COACH")]
    tokens = {u:secrets.token_urlsafe(24) for u,_,_ in roles}
    auth = dict(staff_auth={"accounts":[dict(actor_id=u, display_name=u, team_id=t, role=r, token=tokens[u])
                                        for u,t,r in roles]}) if mode == "staff" else dict(accounts_auth={
        "bootstrap_users":[dict(user_id=u, email=u+"@example.org", password=tokens[u]) for u in tokens],
        "bootstrap_memberships":[dict(user_id=u, team_id=t, role=r) for u,t,r in roles]})
    with TestClient(create_app(postgres.get_uri(), **auth)) as c:
        def login(user):
            if mode == "staff":
                c.headers["authorization"] = "Bearer "+tokens[user]
            else:
                assert c.post("/v1/auth/login", json=dict(email=user+"@example.org",password=tokens[user])).is_success
        error(c.get(OVERRIDES), 401, "UNAUTHENTICATED")
        error(c.post(EVAL, json={"next_role":"TOP"}), 401, "UNAUTHENTICATED")
        login("forge-ann")
        state = workspace(c)
        team = NOTE | {"scope":"TEAM"}
        private = OVERRIDES+"/"+c.post(OVERRIDES, json=NOTE).json()["override_id"]
        shared = OVERRIDES+"/"+c.post(OVERRIDES, json=team).json()["override_id"]
        for header in ("X-Playbook-Actor","X-Playbook-Team"):
            error(c.post(OVERRIDES, json=team, headers={header:"stale"}), 401, "UNAUTHENTICATED")
            error(c.delete(shared, headers={header:"stale"}), 401, "UNAUTHENTICATED")
        login("forge-ben")
        error(c.get(private), 404, "NOT_FOUND")
        error(c.delete(private), 404, "NOT_FOUND")
        assert c.post(OVERRIDES, json=team | {"note":"Reviewed"}).json()["author_user_id"] == "forge-ben"
        login("forge-vic")
        assert c.get(shared).json()["note"] == "Reviewed"
        assert len(c.get(OVERRIDES).json()["overrides"]) == 1
        error(c.post(OVERRIDES, json=team), 403, "FORBIDDEN_ROLE")
        error(c.delete(shared), 403, "FORBIDDEN_ROLE")
        login("forge-dan")
        error(c.get(shared), 403, "FORBIDDEN_TEAM")
        error(c.delete(shared), 403, "FORBIDDEN_TEAM")
        error(c.post(EVAL, json=dict(next_role="TOP", opponent_frame=dict(mode="WORKSPACE_SCOUTING",
              workspace_id=state["workspace_id"]))), 403, "FORBIDDEN_TEAM")
        login("forge-ann")
        assert c.delete(shared).is_success and c.delete(private).is_success
        assert not c.get(OVERRIDES).json()["overrides"]


def test_bound_series_fearless(client):
    from tests.backend.test_draft_range_stage03 import _complete_map_and_advance, _create_workspace

    first = _create_workspace(client, fixture_id="rehearsal-bo3-a")
    frame = dict(mode="WORKSPACE_SCOUTING", workspace_id=first["workspace_id"])
    prep = evaluate(client, opponent_frame=frame, next_role="TOP")
    assert prep["scouting_picks"] and prep["workspace_range"]["action_kind"] == "BAN"
    assert prep["workspace_range"]["serving_admission"] == "MODEL_NOT_ADMITTED"
    second = _complete_map_and_advance(client, first)
    spent = {c for team in second["series"]["completed_maps"][0]["picks"].values() for c in team}
    result = evaluate(client, opponent_frame=frame, next_role="TOP")
    assert len(spent) == 10 and set(result["unavailable_champions"]) == spent
    assert spent.isdisjoint(c["champion_id"] for c in result["candidates"])
    error(client.post(EVAL, json=dict(opponent_frame=frame, next_role="MIDDLE",
          ally_slots=[dict(role="TOP", champion_id=min(spent))])), 422, "INVALID_SCHEMA")


def test_ranking_and_unknown_profiles(postgres, tmp_path):
    with TestClient(create_app(postgres.get_uri(), kb_db_path=forge_fixture(tmp_path))) as c:
        query = dict(next_role="TOP", sort_by="COACH_COMFORT")
        for scope, tier in [("TEAM","AVOID"), ("PERSONAL","SIGNATURE")]:
            assert c.post(OVERRIDES, json=NOTE | dict(scope=scope, comfort_tier=tier, champion_id="C18")).is_success
        assert evaluate(c, **query)["candidates"][0]["champion_id"] == "C18"
        assert evaluate(c, **query, override_scope="TEAM")["candidates"][-1]["champion_id"] == "C18"
        assert evaluate(c, **query, override_scope="NONE")["candidates"][0]["champion_id"] == "C01"
        for sort in ("BLIND_PICK", "STRUCTURAL_FIT", "SYNERGY"):
            rows = evaluate(c, next_role="TOP", sort_by=sort, ally_slots=SLOTS[1:2])["candidates"]
            assert rows[0]["champion_id"] == "C01"
        unknown = evaluate(c, next_role="BOTTOM", ally_slots=[dict(role="MIDDLE", champion_id="Missing")])
        p = unknown["structural_passport"]
        assert p["structural_coverage_count"] == 0 and p["engage_avg"] is None
        assert p["gaps"][0]["code"] == "MISSING_STRUCTURAL_DATA"
        assert unknown["fearless_resilience"][0]["substitutes"] == []
