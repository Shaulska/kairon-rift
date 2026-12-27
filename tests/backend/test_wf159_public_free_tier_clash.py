# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Hosted guest boundary and deterministic squad preparation on fictional data."""
import json
import secrets
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient

from rift_oracle.adapters.kb.leaguepedia import LeaguepediaAdapter
from rift_oracle.adapters.kb.models import ROLES
from rift_oracle.adapters.riot_catalog import refresh_catalog
from rift_oracle.app import create_app
from rift_oracle.demo_guards import DemoGuardConfig
from rift_oracle.hosted import create_hosted_app
from rift_oracle.hosted_store import HOSTED_COOKIE, migrate, provision_active_member
from rift_oracle.kb_store import build_kb
from tests.adapters.test_phase_b2_kb_adapters import Catalog, edition, rows, source
from tests.backend.test_pr4_intel_and_adapters import _build_matchups_kb_with_soloq
from tests.backend.test_pr5_hosted_service import _client, _isolated_hosted_db, _manual_setup
from tests.catalog.test_riot_catalog import PublicFiles

CLASH = "/v1/clash/pool-evaluate"
FORGE = "/v1/draft-forge/evaluate"
OVERRIDES = "/v1/draft-forge/roster-overrides"
GETS = ("/v1/catalog/champions", "/v1/kb/status", "/v1/kb/champions", "/v1/kb/champions/C1/relations",
        "/v1/kb/matchups", "/v1/patch-regimes", "/v1/catalog/images/90.10.1/en_US/Copper.png",
        "/v1/catalog/patch-evidence?scope=PUBLIC_PATCH&official_label=26.23&source_build=16.23.1"
        "&mode=SUMMONERS_RIFT&cutoff=2026-12-04T00:16:55Z")


def pool(role, *ids):
    return dict(role=role, champions=[dict(champion_id=cid) for cid in ids])


SQUAD = dict(roster=[pool("TOP", "C1", "C6", "C11"), pool("JUNGLE", "C1"), pool("MIDDLE", "C3", "C8"),
                      pool("BOTTOM", "C4", "C9", "C14", "C15", "C18"), pool("SUPPORT", "C5")])


@pytest.fixture()
def hosted(postgres, tmp_path):
    with _isolated_hosted_db(postgres.get_uri(), tmp_path) as cfg:
        migrate(cfg)
        yield cfg


def denied(response):
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


def test_default_closed_and_explicit_override(hosted, monkeypatch):
    monkeypatch.delenv("RIFT_PUBLIC_FREE_TIER", raising=False)
    for value, flag in ((None, None), ("0", None), ("yes", False)):
        if value is not None:
            monkeypatch.setenv("RIFT_PUBLIC_FREE_TIER", value)
        with _client(create_hosted_app(hosted, public_free_tier=flag)) as client:
            assert not client.get("/v1/auth/me").json()["public_free_tier_enabled"]
            for path in GETS:
                denied(client.get(path))
            for path in (FORGE, CLASH):
                denied(client.post(path, json={}))


def test_public_reads_are_stateless_and_fail_closed(hosted, tmp_path, monkeypatch):
    monkeypatch.setenv("RIFT_PUBLIC_FREE_TIER", "1")
    catalog = tmp_path / "catalog.sqlite"
    refresh_catalog(catalog, fetch=PublicFiles())
    app = create_hosted_app(hosted, catalog_path=catalog, kb_db_path=_build_matchups_kb_with_soloq(tmp_path))
    with _client(app) as client:
        queries = []
        execute = psycopg.Connection.execute

        def trace(db, sql, *args, **kwargs):
            queries.append(" ".join(str(sql).lower().split()))
            return execute(db, sql, *args, **kwargs)

        with monkeypatch.context() as spy:
            spy.setattr(psycopg.Connection, "execute", trace)
            me = client.get("/v1/auth/me").json()
            assert me["public_free_tier_enabled"] and not me["authenticated"] and not me["allowed_operations"]
            assert client.get("/v1/demo/status").is_success
            for path in GETS:
                res = client.get(path)
                assert res.status_code == 200, path
                if path == "/v1/kb/matchups":
                    matches = res.json()["matchups"]
                    assert matches and all(not m["soloq_reference"] for m in matches)
            assert client.get("/v1/kb/status?league=LCK&league=LPL").status_code == 422
            assert client.get("/v1/patch-regimes?a=b&a=c").status_code == 422
            result = client.post(FORGE, json={"ally_slots": [{"role": "TOP", "champion_id": "C1"}]}).json()
            assert result["locked"][0]["coach_override"] is None and result["workspace_range"] is None
            assert result["m04_composition_model"]["estimate"] is None
            assert client.post(CLASH, json=SQUAD).is_success
            for field in ("opponent_frame", "opponent"):
                for context in ({"mode": "WORKSPACE_SCOUTING"}, {"workspace_id": "team"},
                                {"scouting_team_id": "team"}, {"mode": "WORKSPACE_SCOUTING", "workspace_id": "team"}):
                    denied(client.post(FORGE, json={field: context}))
            denied(client.post(FORGE, json={"pool_workspace_id": "team"}))
            denied(client.post(FORGE, json={}, headers={"X-Playbook-Actor": "expired"}))
        assert queries and all(q.startswith("select ") and " from hosted.release " in q for q in queries)
        for path in ("workspaces", "playbooks", "scrims", "scouting/teams", "soloq/signals", "team/members",
                     "roster-comfort-overrides", "draft-forge/roster-overrides", "auth/sessions", "research/runs",
                     "ops/health", "series-backups", "kb/champions/C1/relations/other", "kb/status/", "drafts/1",
                     "retrospective/status", "delayed-analysis/status", "plans/1", "catalog/images/a/b/c/d"):
            denied(client.get("/v1/" + path))
        denied(client.get(CLASH))
        denied(client.post("/v1/kb/status", json={}))
        denied(client.post("/v1/workspaces", json={}))


def test_coach_keeps_context_and_overrides(hosted, tmp_path):
    credentials = dict(email="captain@example.test", password=secrets.token_urlsafe(24))
    provision_active_member(hosted, **credentials, team_id="squad", team_label="Squad", organization_id="club",
                            organization_name="Club", display_name="Captain", role="COACH", grants=[])
    app = create_hosted_app(hosted, public_free_tier=True, catalog_path=tmp_path / "missing")
    with _client(app) as client:
        me = client.post("/v1/auth/login", json=credentials).json()
        assert me["authenticated"] and me["public_free_tier_enabled"] and me["principal"]["role"] == "COACH"
        response = client.post("/v1/workspaces", json=dict(schema_version="1.0", idempotency_key=uuid4().hex,
                                                         origin="MANUAL", manual_setup=_manual_setup()))
        assert response.status_code == 201
        workspace = response.json()["workspace_id"]
        assert client.get("/v1/scouting/teams").is_success
        assert client.post(CLASH, json=SQUAD).is_success
        cid = _manual_setup()["roster"][0]["champion_ids"][0]
        assert client.post(OVERRIDES, json=dict(player_slot="TOP", champion_id=cid, comfort_tier="SIGNATURE")).is_success
        slots = [dict(role="TOP", champion_id=cid)]
        result = client.post(FORGE, json=dict(ally_slots=slots, pool_workspace_id=workspace)).json()
        assert result["locked"][0]["coach_override"]["comfort_tier"] == "SIGNATURE"
        assert result["pool_basis"] == "WORKSPACE_POOL"
        frame = dict(mode="WORKSPACE_SCOUTING", workspace_id=workspace)
        assert client.post(FORGE, json=dict(opponent_frame=frame)).is_success
        assert client.post("/v1/auth/logout", json={}).json()["public_free_tier_enabled"]
        assert client.post(FORGE, json=dict(ally_slots=slots)).json()["locked"][0]["coach_override"] is None
        denied(client.post(FORGE, json=dict(pool_workspace_id=workspace)))


def test_pool_depth_stress_reference_and_validation(hosted, tmp_path):
    app = create_hosted_app(hosted, public_free_tier=True, kb_db_path=_build_matchups_kb_with_soloq(tmp_path))
    with _client(app) as client:
        result = client.post(CLASH, json={**SQUAD, "from_patch": "27.01"}).json()
        assert result["estimate"] is None and result["predictive_model_status"] == "MODEL_NOT_ADMITTED"
        assert result["reference_scope"]["total_matches"] == 5
        top, jungle, mid, bottom, support = result["roles"]
        assert top["status"] == "READY" and top["target_ban_survivors"] == ["C11"]
        assert jungle["status"] == "CRITICAL_GAP" and mid["status"] == "BAN_VULNERABLE"
        assert top["required_depth"] == 3
        ref = top["pro_reference"][0]
        assert ref["games"] == 5 and ref["presence_rate"] == 1
        assert ref["ci_low"] < ref["shrunk_win_rate"] < ref["ci_high"]
        assert result["flex_collisions"] == [dict(champion_id="C1", roles=["TOP", "JUNGLE"],
                                                  at_risk_roles=["TOP", "JUNGLE"])]
        assert len({p["champion_id"] for p in result["primary_comp"]}) == 5
        assert result["player_briefs"][0]["priority_picks"] == ["C6"]
        assert "SINGLE_DAMAGE_PROFILE_HEAVY_AD" in {gap["code"] for gap in result["structural_passport"]["gaps"]}
        fearless = client.post(CLASH, json={**SQUAD, "format": "AMATEUR_BO3_FEARLESS", "league": "LCK",
                                            "planned_bans": ["C6"], "enemy_target_bans": ["C11"]}).json()
        assert fearless["roles"][0]["required_depth"] == 5 and fearless["roles"][3]["status"] == "READY"
        assert fearless["roles"][0]["target_ban_survivors"] == ["C1", "C6"]
        assert fearless["player_briefs"][0]["priority_picks"] == ["C11"]
        assert fearless["reference_scope"]["selected_cohort"] == "LCK"
        custom = pool("TOP", "C1", "C2", "C3", "C4")
        custom["champions"][0]["tier"] = "PRACTICING"
        custom["champions"][3]["tier"] = "SIGNATURE"
        row = client.post(CLASH, json={"roster": [custom]}).json()["roles"][0]
        assert row["practicing_count"] == 1 and row["target_bans"] == ["C4", "C2"]
        flexible = [pool(role, "C1", "C2", "C3", "C4") for role in ("TOP", "JUNGLE")]
        flexible[0]["champions"].append(dict(champion_id="C5", tier="PRACTICING"))
        flexible[1]["champions"].append(dict(champion_id="C5", tier="PRACTICING"))
        report = client.post(CLASH, json=dict(roster=flexible, format="AMATEUR_BO3_STANDARD")).json()
        assert len(report["flex_collisions"]) == 5 and not any(c["at_risk_roles"] for c in report["flex_collisions"])
        assert len(report["player_briefs"]) == 5 and report["roles"][2]["status"] == "CRITICAL_GAP"
        for patch in ({"roster": []}, {"roster": [custom, custom]}, {"roster": [pool("TOP", "C1", "C1")]},
                      {"roster": [pool("ADC")]}, {"league": "CBLOL"}, {"enemy_target_bans": ["C1"] * 6},
                      {"to_patch": "26.10", "from_patch": "27.01"}, {"team_name": "x" * 81}, {"workspace_id": "a"}):
            assert client.post(CLASH, json={**SQUAD, **patch}).status_code == 422


def test_demo_limits_gate_order_and_missing_profiles(hosted, tmp_path):
    cfg = DemoGuardConfig(rate_limit_enabled=True, rate_limit_heavy_rpm=1, read_only_demo=True)
    app = create_hosted_app(hosted, public_free_tier=True, demo_guard_config=cfg, catalog_path=tmp_path / "absent")
    with _client(app) as client:
        result = client.post(CLASH, json=SQUAD).json()
        assert result["pool_basis"] == "SYNTHETIC_FIXTURE" and not result["roles"][0]["pro_reference"]
        assert result["structural_passport"]["gaps"][0]["code"] == "MISSING_STRUCTURAL_DATA"
        assert client.post(CLASH, json=SQUAD).status_code == 429
        client.cookies.set(HOSTED_COOKIE, secrets.token_urlsafe(24))
        assert client.post(CLASH, json=SQUAD).status_code == 429
    with psycopg.connect(hosted.url) as db:
        assert db.execute("SELECT count(*) FROM hosted.audit WHERE path=%s", (CLASH,)).fetchone()[0] == 0
    gate = DemoGuardConfig(demo_auth_enabled=True, access_token=secrets.token_urlsafe(24))
    with _client(create_hosted_app(hosted, public_free_tier=True, demo_guard_config=gate)) as client:
        assert client.post(CLASH, json=SQUAD).json()["error"]["code"] == "DEMO_AUTH_REQUIRED"


def test_shared_guest_excludes_practice_and_restricted_generations(postgres, tmp_path):
    staff = {"accounts": [dict(actor_id="a", team_id="a", display_name="A", role="VIEWER",
                               token=secrets.token_urlsafe(24))]}
    db = _build_matchups_kb_with_soloq(tmp_path)
    app = create_app(postgres.get_uri(), staff_auth=staff, public_free_tier=True, kb_db_path=db)
    with TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 5555)) as client:
        matches = client.get("/v1/kb/matchups").json()["matchups"]
        assert matches and all(not row["soloq_reference"] for row in matches)
        build_kb(db, Catalog([edition(tmp_path, "27.1")]), [source(tmp_path, list(rows("g", "LCK", "27.01")))],
                 synthetic=False)
        assert client.get("/v1/kb/status").status_code == 503
        assert client.post(CLASH, json=SQUAD).status_code == 503
        assert client.post(FORGE, json={}).status_code == 503


def test_public_edition_checks_the_provider_on_replacement(hosted, tmp_path):
    # Fictional observations exercise the production provider filter.
    row = dict(GameId="sample", League="LCK", Patch="27.01", DateTime_UTC="2026-04-01",
               Winner="1", Team1="Sun", Team2="Moon")
    for i in range(10):
        row[f"Team{i // 5 + 1}Pick{i % 5 + 1}"] = f"C{i + 1}"
        row[f"Team{i // 5 + 1}Role{i % 5 + 1}"] = ROLES[i % 5]
    path = tmp_path / "league.json"
    path.write_text(json.dumps([row]))
    catalog = Catalog([edition(tmp_path, "27.1")])
    stage = LeaguepediaAdapter(path)
    db = tmp_path / "reference.sqlite"
    build_kb(db, catalog, [stage], synthetic=False)
    with _client(create_hosted_app(hosted, public_free_tier=True, kb_db_path=db)) as client:
        scope = client.post(CLASH, json=SQUAD).json()["reference_scope"]
        assert scope["total_matches"] == 1 and scope["license_tags"] == ["CC_BY_SA_3_0"]
        other = source(tmp_path, rows("other", "LPL", "27.01"))
        build_kb(db, catalog, [stage, other], synthetic=False)
        assert client.get("/v1/kb/champions?league=LCK").status_code == 503
        assert client.post(CLASH, json={**SQUAD, "league": "LCK"}).status_code == 503


def test_catalog_only_keeps_declared_depth_separate_from_missing_evidence(hosted, tmp_path, monkeypatch):
    monkeypatch.setenv("RIFT_PUBLIC_FREE_TIER", "TrUe")
    catalog = tmp_path / "catalog.sqlite"
    refresh_catalog(catalog, fetch=PublicFiles())
    with _client(create_hosted_app(hosted, catalog_path=catalog)) as client:
        result = client.post(CLASH, json=dict(roster=[pool("TOP", "Glass", "Copper", "Unknown")])).json()
        assert result["pool_basis"] == "LOCAL_CATALOG"
        assert result["unresolved_champions"] == ["Unknown"]
        assert result["roles"][0]["ready_count"] == 3 and not result["roles"][0]["pro_reference"]
        assert result["structural_passport"]["damage_ad_avg_pct"] is None
