"""PA43 and PA37, fictional practice records and real PostgreSQL."""
from datetime import UTC, datetime
import json
import secrets
import sqlite3

from fastapi.testclient import TestClient

from rift_oracle.app import create_app
from rift_oracle.adapters.kb.riot_soloq import RiotSoloqAdapter
from rift_oracle.kb_store import build_kb
from rift_oracle.ops_runner import OpsRunner
from tests.adapters.test_phase_b2_kb_adapters import Catalog, edition
from tests.backend.test_phase_b1_playbook_spaces import error, workspace

SIGNALS = "/v1/soloq/signals"
SCRIMS = "/v1/scrims"
IMPORT = SCRIMS + "/import"
STAMP = "2027-01-01T00:00:00Z"
GRID = dict(source_format="GRID_SCRIM", ally_side="BLUE", opponent_label="Private Moon",
            payload=dict(patch_id="27.01", played_at_utc=STAMP, outcome="WIN", duration_s=1500,
                         ally_picks=[dict(champion_id="C1", role="TOP")], enemy_picks=["C2"]))


def practice_fixture(folder, *, verified_at=STAMP):
    accounts = []
    matches = []
    for i, status in enumerate(["VERIFIED_PRO_ACCOUNT", "UNVERIFIED_ALIAS", "RETIRED"]):
        accounts.append(dict(pro_player_id=f"pro{i}", player_name=["North", "Maybe", "Former"][i],
                             team_id="Aurora", league="LCK", role="TOP", provider_puuid=f"private-puuid-{i}",
                             region="KR", link_status=status, verified_at_utc=verified_at if not i else None,
                             verification_source="Synthetic roster"))
    for day in range(1, 13):
        players = [dict(puuid=row["provider_puuid"], championName=f"C{i+1}", teamPosition="TOP",
                        win=day % 2 == 0, item0=1001, perks={"styles":[{"selections":[{"perk":8005}]}]})
                   for i, row in enumerate(accounts)]
        matches.append(dict(metadata={"matchId":f"KR_{day}"}, info=dict(
            gameVersion="27.1.12.3", gameStartTimestamp=int(datetime(2027,1,day,tzinfo=UTC).timestamp()*1000),
            queueId=420, participants=players)))
    for league in ("LCK CL", "CBLOL", "NACL", "LDL", "ERL"):
        accounts.append(accounts[0] | dict(league=league, pro_player_id=league, provider_puuid=league))
    accounts.append(accounts[0] | dict(pro_player_id="bad", provider_puuid="missing", verified_at_utc=None))
    for idx, change in enumerate([dict(queueId=440), dict(gameVersion="27.0"),
                                 dict(participants=[dict(puuid="unknown")]),
                                 dict(participants=[players[0] | dict(championName="unresolved")])]):
        matches.append(dict(metadata={"matchId":f"x{idx}"}, info=matches[0]["info"] | change))
    roster, bundle = folder/"roster.json", folder/"matches.json"
    roster.write_text(json.dumps(accounts))
    bundle.write_text(json.dumps(matches))
    path = folder/"practice.sqlite"
    build_kb(path, Catalog([edition(folder,"27.1")]), [], synthetic=True, soloq=RiotSoloqAdapter(roster, bundle))
    return path


def test_pa43(postgres, tmp_path):
    # The archival example requires a link established before its match date.
    path = practice_fixture(tmp_path, verified_at="2026-11-01T00:00:00Z")
    original = path.read_bytes()
    assert practice_fixture(tmp_path, verified_at="2026-11-01T00:00:00Z").read_bytes() == original
    assert path.stat().st_mode & 0o777 == 0o600
    with sqlite3.connect(path.as_uri()+"?mode=ro", uri=True) as db:
        reasons = dict(db.execute("SELECT reason,count(*) FROM kb_quarantined_records GROUP BY reason"))
        assert reasons == dict(NON_SOLOQ_QUEUE=1, ACADEMY_OR_TIER2_EXCLUDED=4, NON_TIER1_LEAGUE=1,
                               UNTRACKED_SOLOQ_ACCOUNT=1, INCOMPLETE_OR_INVALID_MATCH=3)
        for table in ("pro_matches","pro_draft_actions","champion_summary","pairwise_synergy","pairwise_matchup"):
            assert not db.execute("SELECT count(*) FROM kb_"+table).fetchone()[0]
    runner = OpsRunner(tmp_path/"ops")
    runner.patch_analyzer.register_snapshot(build="27.01.1", observed_at_utc=STAMP, champions={})
    with TestClient(create_app(postgres.get_uri(), kb_db_path=path, ops_runner=runner)) as c:
        result = c.get(SIGNALS+"?from_patch=27.01")
        assert result.headers["cache-control"] == "no-store" and "puuid" not in result.text
        data = result.json()
        assert data["total_soloq_games"] == data["excluded_unverified_alias_games"] == data["excluded_retired_games"] == 12
        assert data["source_cohort"] == "PRO_PLAYER_SOLOQ" and data["evidence_basis"] == "SOLOQ_EARLY_SIGNAL"
        assert data["pocket_pick_alerts"][0]["link_status"] == "VERIFIED_PRO_ACCOUNT"
        champ, = data["champions"]
        assert champ["wins"] == 6 and champ["shrunk_win_rate"] == .5 and champ["last_7d_games"] == 7
        assert champ["top_items"] == [1001] and champ["top_runes"] == [8005]
        assert c.get("/v1/kb/champions?from_patch=27.01").json()["total_matches"] == 0
        alias = c.get(SIGNALS+"?include_unverified_aliases=true").json()
        assert alias["total_soloq_games"] == 24 and "INCLUDES_UNVERIFIED_ALIASES" in alias["horizon"]["warnings"]
        assert alias["champions"][1]["unverified_alias_games"] == 12
        for query in ("team_id=x","league=LPL","role=MIDDLE","champion_id=C2","from_patch=27.02"):
            assert c.get(SIGNALS+"?"+query).json()["total_soloq_games"] == 0
        assert c.get(SIGNALS+"?as_of_utc="+STAMP).json()["total_soloq_games"] == 1
        early = c.get(SIGNALS+"?as_of_utc=2027-01-04T00:00:00Z").json()
        assert early["pocket_pick_alerts"][0]["games"] == 4 and early["champions"][0]["sparse_support"]
        assert not c.get(SIGNALS+"?as_of_utc=2027-01-03T23:59:59Z").json()["pocket_pick_alerts"]
        for q in ("league=CBLOL","limit=101","role=ALL&role=TOP","random=1","from_patch=27.00","as_of_utc=no"):
            error(c.get(SIGNALS+"?"+q),422,"INVALID_SCHEMA")
        scrim = c.post(IMPORT,json=GRID).json()
        assert scrim["owner_team_id"] == "local-team"
        error(c.post(IMPORT,json=GRID | dict(note="changed")),409,"DUPLICATE_SCRIM")
        old = c.post(IMPORT,json=GRID | dict(payload=GRID["payload"] | dict(patch_id="26.24"))).json()
        listing = c.get(SCRIMS).json()
        assert listing["scrims"] == [scrim] and listing["champion_summary"][0]["shrunk_win_rate"] == 6/11
        assert "PRE_RESET_ARCHIVAL" in listing["horizon"]["warnings"]
        archival = c.get(SCRIMS+"?from_patch=26.9").json()
        assert "CROSSES_REGIME_RESET_BOUNDARY" in archival["horizon"]["warnings"] and len(archival["scrims"]) == 2
        assert c.get(SCRIMS+"?from_patch=26.9&to_patch=26.24").json()["scrims"] == [old]
        assert "SCRIM_FEED_NOT_PROVISIONED" in c.get("/v1/ops/health").text
        url = "/v1/workspaces/"+workspace(c)["workspace_id"]+"/export"
        for fmt in ("MARKDOWN","PRINT_HTML"):
            response = c.post(url,json=dict(format=fmt,scope="FULL_BRIEF"))
            assert response.is_success
            for hidden in ("private-puuid", "provider_puuid", "scrim_id", "file_sha256", "opponent_label",
                           scrim["scrim_id"], scrim["file_sha256"], scrim["opponent_label"]):
                assert hidden not in response.text
        for row in (old,scrim):
            assert c.delete(SCRIMS+"/"+row["scrim_id"]).is_success
        assert path.read_bytes() == original
        path.write_bytes(original+b"x")
        error(c.get(SIGNALS),503,"SOURCE_UNAVAILABLE")


def test_missing_and_legacy(postgres,tmp_path):
    for path in (None,tmp_path/"b2.sqlite"):
        if path:
            build_kb(path,Catalog([edition(tmp_path,"27.1")]),[])
        with TestClient(create_app(postgres.get_uri(),kb_db_path=path)) as c:
            data = c.get(SIGNALS).json()
            assert data["configured"] == bool(path) and data["total_soloq_games"] == 0 and not data["champions"]


def test_team_boundaries(postgres):
    password = "synthetic test password"
    config = dict(bootstrap_users=[dict(user_id="scrimmer",email="s@example.org",password=password)],
                  bootstrap_memberships=[dict(user_id="scrimmer",team_id=team,role=role) for team,role in
                                         [("red","COACH"),("blue","ANALYST"),("read","VIEWER")]])
    with TestClient(create_app(postgres.get_uri(),accounts_auth=config)) as c:
        error(c.get(SCRIMS),401,"UNAUTHENTICATED")
        assert c.post("/v1/auth/login",json=dict(email="s@example.org",password=password)).is_success
        def switch(team):
            assert c.post("/v1/auth/team-switch",json=dict(team_id=team)).is_success
        switch("red")
        error(c.get(SCRIMS, headers={"X-Playbook-Actor": "other"}),401,"UNAUTHENTICATED")
        error(c.get(SCRIMS+"?owner_team_id=blue"),422,"INVALID_SCHEMA")
        error(c.get(SCRIMS+"?from_patch=26.1&from_patch=27.1"),422,"INVALID_SCHEMA")
        error(c.post(IMPORT,json=GRID | dict(owner_team_id="blue")),422,"INVALID_SCHEMA")
        saved = c.post(IMPORT,json=GRID).json()
        url = SCRIMS+"/"+saved["scrim_id"]
        switch("blue")
        assert not c.get(SCRIMS).json()["scrims"]
        error(c.delete(url),403,"FORBIDDEN_TEAM")
        for method, endpoint in (("GET",SCRIMS),("POST",IMPORT),("DELETE",url)):
            error(c.request(method,endpoint,headers={"X-Playbook-Team":"red"}),401,"UNAUTHENTICATED")
        blue = c.post(IMPORT,json=GRID).json()
        assert blue["owner_team_id"] == "blue"
        assert c.delete(SCRIMS+"/"+blue["scrim_id"]).is_success
        for team, code in [(None,"FORBIDDEN_TEAM"),("read","FORBIDDEN_ROLE")]:
            switch(team)
            assert c.get(SCRIMS).json()["team_required"] == (team is None)
            error(c.post(IMPORT,json=GRID),403,code)
            error(c.delete(url),403,code)
        switch("red")
        assert c.delete(url).is_success


def test_shared_staff(postgres):
    accounts = [dict(actor_id=role,display_name=role,team_id=team,role=role,token=secrets.token_hex(24))
                for team,role in [("red","ANALYST"),("red","VIEWER"),("blue","COACH")]]
    with TestClient(create_app(postgres.get_uri(),staff_auth=dict(accounts=accounts))) as c:
        for row in accounts:
            assert c.post("/v1/auth/session",json={"token":row["token"]}).is_success
            if row["role"] == "ANALYST":
                saved = c.post(IMPORT,json=GRID).json()
                url = SCRIMS+"/"+saved["scrim_id"]
            elif row["role"] == "VIEWER":
                assert c.get(SCRIMS).json()["scrims"] == [saved]
                error(c.post(IMPORT,json=GRID),403,"FORBIDDEN_ROLE")
                error(c.delete(url),403,"FORBIDDEN_ROLE")
            else:
                assert not c.get(SCRIMS).json()["scrims"]
                error(c.delete(url),403,"FORBIDDEN_TEAM")


def test_cli_horizons_and_ambiguous_accounts(tmp_path):
    import subprocess
    import sys
    from rift_oracle.kb_service import KbService
    from rift_oracle.soloq_models import SoloqQuery

    # The archival example requires a link established before its match date.
    path = practice_fixture(tmp_path, verified_at="2026-11-01T00:00:00Z")
    roster, matches = tmp_path/"roster.json", tmp_path/"matches.json"
    bundle = json.loads(matches.read_text())
    old = bundle[0]["info"] | dict(gameVersion="26.24.1", gameStartTimestamp=1796083200000)
    bundle.append(dict(metadata={"matchId":"KR_old"}, info=old))
    bundle.append(dict(metadata={"matchId":"KR_2nd"}, info=old | dict(league="LCK CL")))
    matches.write_text(json.dumps(bundle))
    args = [sys.executable, "scripts/build_tier1_kb.py", "--output", path, "--synthetic",
            "--ddragon", tmp_path/"27.1.json", "--ddragon", edition(tmp_path,"26.24"),
            "--soloq-roster", roster, "--soloq-matches", matches]
    receipt = json.loads(subprocess.check_output(args))
    assert receipt["soloq_games"] == 39 and receipt["total_matches"] == 0
    service = KbService(path)
    current = service.soloq_signals(SoloqQuery(), "27.01")
    assert current.total_soloq_games == 12 and current.horizon.pre_reset_excluded_matches == 1
    across = service.soloq_signals(SoloqQuery(from_patch="26.24"), "27.01")
    assert across.total_soloq_games == 13 and across.horizon.crosses_regime_reset_boundary
    assert not service.status("ALL_TIER1", "27.01").quarantine_summary
    accounts = json.loads(roster.read_text())
    accounts += [accounts[0] | dict(pro_player_id="conflict"), accounts[1] | dict(provider_puuid="another")]
    roster.write_text(json.dumps(accounts))
    matches.write_text(json.dumps(list(reversed(bundle))))
    assert json.loads(subprocess.check_output(args))["soloq_accounts"] == 1
    assert service.soloq_signals(SoloqQuery(include_unverified_aliases=True), "27.01").total_soloq_games == 0


def test_account_verification_cannot_retroactively_attribute_games(postgres, tmp_path):
    path = practice_fixture(tmp_path, verified_at="2027-01-11T00:00:00Z")
    with TestClient(create_app(postgres.get_uri(), kb_db_path=path)) as client:
        def signals(when):
            response = client.get(SIGNALS, params={"as_of_utc": when, "include_unverified_aliases": "true"})
            assert response.status_code == 200
            return response.json()

        before = signals("2027-01-06T00:00:00Z")
        assert before["total_soloq_games"] == before["tracked_verified_accounts"] == 0
        assert not before["champions"] and not before["pocket_pick_alerts"]
        assert signals("2027-01-10T23:59:59.999999Z")["total_soloq_games"] == 0
        boundary = signals("2027-01-11T01:00:00+01:00")
        assert boundary["total_soloq_games"] == boundary["tracked_verified_accounts"] == 1
        assert boundary["champions"][0]["verified_games"] == 1 and not boundary["pocket_pick_alerts"]
        current = client.get(SIGNALS).json()
        assert current["total_soloq_games"] == 2 and not current["pocket_pick_alerts"]
