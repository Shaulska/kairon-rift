# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Loopback Riot fixtures and isolated, migrated PostgreSQL tenants only."""
from datetime import datetime, timedelta
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import sys
from threading import Thread
import time
from typing import get_args
from urllib.parse import parse_qs, urlsplit

from fastapi.testclient import TestClient
import psycopg
import pytest

from rift_oracle import clash_sync
from rift_oracle.adapters.kb.riot_soloq import RiotRateLimitError
from rift_oracle.adapters.kb.riot_team_sync import REGIONS, RiotTeamSyncClient
from rift_oracle.adapters.riot_catalog import refresh_catalog
from rift_oracle.app import create_app
from rift_oracle.clash_sync_models import Platform
from rift_oracle.demo_guards import DemoGuardConfig
from rift_oracle.hosted import create_hosted_app
from rift_oracle.hosted_ops import RESTORE_TABLES, TRUNCATE_TARGET_TABLES, migrate
from scripts import verify_clash_riot_sync
from tests.backend.test_pr5_hosted_service import _client, _isolated_hosted_db, _provision_and_onboard_teams
from tests.catalog.test_riot_catalog import PublicFiles

STATUS = "/v1/clash/riot-sync/status"
LINKS = "/v1/clash/riot-links"
SYNC = LINKS + "/sync"
BODY = dict(role="TOP", platform="euw1", game_name="Test Name", tag_line="TAG",
            consent_scope="OWN_TEAM_PREP", consent_confirmed=True)
UID = "fictional-private-identity"
OTHER = "fictional-other-player"
MARKER = "loopback-marker"


@pytest.fixture()
def riot(monkeypatch, tmp_path):
    monkeypatch.setenv("RIFT_RIOT_SYNC_ENABLED", "true")
    monkeypatch.setenv("RIFT_RIOT_API_KEY", MARKER)
    now = int(time.time() * 1000)
    requests = []
    state = dict(team=True, limit=False, count=1)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            assert self.headers["X-Riot-Token"] == MARKER
            path = urlsplit(self.path).path
            params = parse_qs(urlsplit(self.path).query)
            requests.append((path, params))
            if state["limit"]:
                self.send_response(429)
                self.send_header("Retry-After", "17")
                self.end_headers()
                return
            if path == "/riot/account/v1/accounts/by-riot-id/Test%20Name/TAG":
                data = dict(gameName="Test Name", tagLine="TAG", puuid=UID)
            elif path == f"/lol/champion-mastery/v4/champion-masteries/by-puuid/{UID}/top":
                data = [dict(championId=i, championLevel=7, championPoints=25, lastPlayTime=now, puuid=UID)
                        for i in (101, 102)]
            elif path == f"/lol/match/v5/matches/by-puuid/{UID}/ids":
                data = [params["queue"][0] + "_" + str(i) for i in range(state["count"])]
            elif path.startswith("/lol/match/v5/matches/"):
                queue = int(path.split("/")[-1].split("_")[0])
                data = dict(info=dict(
                    queueId=queue, gameVersion="16.24.1", gameStartTimestamp=state.get("played", now),
                    participants=[dict(puuid=OTHER)] * 9 + [
                        dict(puuid=UID, championId=101, championName="Copper", teamPosition="TOP", win=True, extra=OTHER)],
                ))
            elif path == f"/lol/clash/v1/players/by-puuid/{UID}":
                data = [dict(teamId="club", puuid=UID, position="TOP")] if state["team"] else []
            elif path == "/lol/clash/v1/teams/club":
                data = dict(name=state.get("team_name", "Club"), tier=2, players=[dict(puuid=UID), dict(puuid=OTHER)])
            elif path == "/lol/clash/v1/tournaments":
                data = [dict(nameKey="Cup", schedule=[dict(startTime=now + 86400000), dict(startTime=now - 1)])]
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(data).encode())

    catalog = tmp_path / "catalog.sqlite"
    refresh_catalog(catalog, fetch=PublicFiles())
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02})
        thread.start()

        def client():
            return RiotTeamSyncClient(base_url=f"http://127.0.0.1:{server.server_port}")

        monkeypatch.setattr(clash_sync, "RiotTeamSyncClient", client)
        try:
            yield client, catalog, requests, state
        finally:
            server.shutdown()
            thread.join()


def private(text):
    for marker in (UID, OTHER, MARKER, sha256(UID.encode()).hexdigest(), "puuid_value", "RIFT_RIOT_API_KEY"):
        assert marker not in text


def test_transport_and_sample(riot):
    make, catalog, requests, state = riot
    assert set(get_args(Platform)) == set(REGIONS)
    assert set(REGIONS.values()) == {"europe", "americas", "asia", "sea"}
    for url in ("https://example.test", "http://localhost@other", "http://127.0.0.1:80/path", "http://127.0.0.2"):
        with pytest.raises(ValueError):
            RiotTeamSyncClient(base_url=url)
    client = make()
    for platform in ("example.test", "europe", "euw1/.."):
        with pytest.raises(ValueError):
            client.resolve_account("Test Name", "TAG", platform)
    for queue in (0, 400, 430, 450, 1700):
        with pytest.raises(ValueError):
            client.list_competitive_match_ids(UID, "euw1", queues=(420, queue))
    assert not requests
    for queue in (0, 400, 430, 450, 1700):
        with pytest.raises(ValueError):
            client.fetch_match_summary(str(queue), "euw1", UID)
    for count, expected in ((-1, "1"), (99, "10")):
        private(json.dumps(client.fetch_top_mastery(UID, "euw1", count)))
        assert requests[-1][1] == {"count": [expected]}
    match = client.fetch_match_summary("440_1", "euw1", UID)
    private(json.dumps(match))
    assert set(match) == {"championId", "championName", "teamPosition", "queueId", "win", "gameVersion", "gameStartTimestamp"}
    state.update(team=False, count=10)
    requests.clear()
    summary = client.pool_summary(UID, "euw1", catalog)
    assert summary.matches_sampled == 20 and not summary.active_clash_team
    assert len([p for p, _ in requests if p.startswith("/lol/match/v5/matches/") and "/ids" not in p]) == 20
    assert [q["queue"][0] for p, q in requests if p.endswith("/ids")] == ["420", "440", "700"]
    assert all(q["startTime"] == [str(int(client.cutoff.timestamp()) - 2592000)] for p, q in requests if p.endswith("/ids"))
    assert len(summary.tournaments) == 1
    state.update(count=1, played=1)
    assert make().pool_summary(UID, "euw1", catalog).matches_sampled == 0
    state.update(team=True, team_name=OTHER)
    with pytest.raises(ValueError):
        make().fetch_clash_player_context(UID, "euw1")
    state.update(limit=True)
    with pytest.raises(RiotRateLimitError) as error:
        make().resolve_account("Test Name", "TAG", "euw1")
    assert error.value.retry_after == 17


def test_cli_requires_consent_and_redacts(riot, monkeypatch, capsys):
    make, catalog, requests, _ = riot
    monkeypatch.setattr(verify_clash_riot_sync, "RiotTeamSyncClient", lambda **kwargs: make())
    args = ["verify", "--riot-id", "Test Name#TAG", "--platform", "euw1", "--catalog", str(catalog)]
    monkeypatch.setattr(sys, "argv", args)
    with pytest.raises(SystemExit) as error:
        verify_clash_riot_sync.main()
    assert error.value.code == 2 and not requests
    capsys.readouterr()
    monkeypatch.setattr(sys, "argv", args + ["--consent-confirmed"])
    verify_clash_riot_sync.main()
    out, err = capsys.readouterr()
    private(out + err)
    assert "Test Name" not in out and "Club" not in out
    assert json.loads(out)["matches"] == 3


def test_classification(riot, monkeypatch):
    make, catalog, _, _ = riot
    client = make()
    for n, level, rank, tier in ((5, None, None, "SIGNATURE"), (3, 7, 1, "SIGNATURE"), (3, 6, 1, "COMFORT"),
                                 (2, None, None, "COMFORT"), (1, 6, 5, "COMFORT"), (1, 8, 6, "PRACTICING"),
                                 (0, 8, 1, "PRACTICING")):
        mastery = [dict(championId=200+i) for i in range((rank or 1) - 1)]
        if rank:
            mastery.append(dict(championId=101, championLevel=level))
        monkeypatch.setattr(client, "fetch_top_mastery", lambda *_: mastery)
        monkeypatch.setattr(client, "list_competitive_match_ids", lambda *_: [f"420_{i}" for i in range(n)])
        summary = client.pool_summary(UID, "euw1", catalog)
        assert summary.champions[0].tier == tier
        assert summary.unresolved_champions == (rank or 1) - 1


def test_gate_and_validation(postgres, riot, monkeypatch):
    _, catalog, requests, state = riot
    with TestClient(create_app(postgres.get_uri(), catalog_path=catalog)) as client:
        for flag, key in (("false", MARKER), ("true", ""), ("", "")):
            monkeypatch.setenv("RIFT_RIOT_SYNC_ENABLED", flag)
            monkeypatch.setenv("RIFT_RIOT_API_KEY", key)
            response = client.get(STATUS)
            assert response.status_code == 200 and response.json()["status"] == "RIOT_KEY_PENDING_PRODUCTION"
            response = client.post(SYNC, json=BODY)
            private(response.text)
            assert response.status_code == 503 and response.json()["error"]["code"] == "RIOT_SYNC_UNAVAILABLE"
        denied = client.post(SYNC, json=BODY | dict(consent_confirmed=False))
        assert denied.status_code == 400 and denied.json()["error"]["code"] == "INVALID_SCHEMA"
        for patch in (dict(consent_confirmed=1), dict(consent_scope="OTHER"), dict(api_key=MARKER),
                      dict(platform="unknown"), dict(game_name="../other")):
            invalid = client.post(SYNC, json=BODY | patch)
            assert invalid.status_code == 422
            private(invalid.text)
        assert client.post(SYNC, json=BODY, headers={"X-Riot-Token": MARKER}).status_code == 400
        assert client.post(SYNC, json=BODY, params={"api_key": MARKER}).status_code == 400
        assert not requests
        monkeypatch.setenv("RIFT_RIOT_SYNC_ENABLED", "1")
        monkeypatch.setenv("RIFT_RIOT_API_KEY", MARKER)
        state["limit"] = True
        response = client.post(SYNC, json=BODY)
        assert response.status_code == 429 and response.headers["retry-after"] == "17"
        state["limit"] = False
        by_player = dict(BODY)
        by_player["player_consent_confirmed"] = by_player.pop("consent_confirmed")
        first = client.post(SYNC, json=by_player).json()
        assert client.post(SYNC, json=BODY | dict(force_refresh=True)).json()["link_id"] == first["link_id"]
        assert client.delete(LINKS).json()["deleted_count"] == 1


def test_hosted_boundary_and_erasure(postgres, tmp_path, riot, caplog, monkeypatch):
    _, catalog, requests, _ = riot
    with _isolated_hosted_db(postgres.get_uri(), tmp_path) as cfg:
        migrate(cfg)
        migrate(cfg)
        assert "public.rift_clash_riot_links" in TRUNCATE_TARGET_TABLES
        assert "public.rift_clash_riot_links" not in RESTORE_TABLES
        with _client(create_hosted_app(cfg, public_free_tier=False)) as guest:
            assert guest.get(STATUS).status_code == 401
        app = create_hosted_app(cfg, catalog_path=catalog, public_free_tier=True)
        with _client(app) as guest:
            status = guest.get(STATUS)
            assert status.status_code == 200 and status.json() == dict(
                status="ACTIVE", sync_enabled=True, cache_ttl_days=30, supported_queues=[420, 440, 700],
                rso_status="PLANNED_ON_PRODUCTION_APPROVAL", own_team_consent_required=True)
            for response in (guest.get(LINKS), guest.post(SYNC, json=BODY), guest.delete(LINKS), guest.delete(LINKS+"/id")):
                assert response.status_code == 401 and response.json()["error"]["code"] == "UNAUTHENTICATED"
        clients = _provision_and_onboard_teams(cfg, app)
        a, b, viewer = clients["coach_a"], clients["coach_b"], clients["viewer_a"]
        try:
            for response in (viewer.post(SYNC, json=BODY), viewer.delete(LINKS), viewer.delete(LINKS+"/id")):
                assert response.status_code == 403 and response.json()["error"]["code"] == "FORBIDDEN_ROLE"
            assert a.post(SYNC, json=BODY | dict(force_refresh=True)).status_code == 403
            assert a.post(SYNC, json=BODY, headers={"X-Playbook-Team": "other"}).status_code == 401
            assert not requests
            res = a.post(SYNC, json=BODY)
            private(res.text)
            assert res.status_code == 200
            link = res.json()
            assert datetime.fromisoformat(link["expires_at_utc"]) - datetime.fromisoformat(link["synced_at_utc"]) == timedelta(days=30)
            summary = link["summary"]
            assert summary["active_clash_team"] == dict(name="Club", tier=2, position="TOP", member_count=2)
            assert summary["source"] == "RIOT_OWN_TEAM_OPT_IN" and summary["predictive_model_status"] == "MODEL_NOT_ADMITTED"
            assert [(c["champion_id"], c["tier"]) for c in summary["champions"]] == [
                ("Copper", "SIGNATURE"), ("Glass", "PRACTICING")]
            assert viewer.get(LINKS).json()["links"] == [link]
            assert b.get(LINKS).json()["links"] == []
            calls = len(requests)
            assert clients["analyst_a"].post(SYNC, json=BODY).status_code == 429
            assert len(requests) == calls
            other = b.post(SYNC, json=BODY).json()
            assert other["link_id"] != link["link_id"]
            assert b.delete(LINKS+"/"+link["link_id"]).json()["deleted_count"] == 0
            with psycopg.connect(cfg.url, autocommit=True) as db:
                rows = db.execute("SELECT puuid_value, puuid_hash, summary_json FROM rift_clash_riot_links").fetchall()
                assert len(rows) == 2
                for uid, digest, stored in rows:
                    assert uid == UID and digest == sha256(UID.encode()).hexdigest()
                    private(json.dumps(stored))
                assert clients["analyst_a"].delete(LINKS+"/"+link["link_id"]).json()["deleted_count"] == 1
                assert db.execute("SELECT link_id FROM rift_clash_riot_links").fetchall() == [(other["link_id"],)]
                assert a.post(SYNC, json=BODY).is_success
                db.execute("UPDATE rift_clash_riot_links SET expires_at_utc=NOW() WHERE link_id=%s", (other["link_id"],))
                assert b.get(LINKS).json()["links"] == []
                assert db.execute("SELECT count(*) FROM rift_clash_riot_links").fetchone() == (2,)
                clash_sync.prune(app.state.store)
                assert db.execute("SELECT count(*) FROM rift_clash_riot_links").fetchone() == (1,)
                monkeypatch.setenv("RIFT_RIOT_SYNC_ENABLED", "false")
                assert a.delete(LINKS).json()["deleted_count"] == 1
                assert not db.execute("SELECT 1 FROM rift_clash_riot_links").fetchall()
                private(str(db.execute("SELECT * FROM hosted.audit").fetchall()))
        finally:
            for client in clients.values():
                client.close()
    private(caplog.text)


def test_heavy_budget(postgres, monkeypatch):
    monkeypatch.delenv("RIFT_RIOT_SYNC_ENABLED", raising=False)
    cfg = DemoGuardConfig(rate_limit_enabled=True, rate_limit_heavy_rpm=1)
    with TestClient(create_app(postgres.get_uri(), demo_guard_config=cfg)) as client:
        assert client.post(SYNC, json=BODY).status_code == 503
        assert client.post(SYNC, json=BODY).status_code == 429
