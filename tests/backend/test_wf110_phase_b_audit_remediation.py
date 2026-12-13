"""WF-110 regressions on fictional inputs, local PostgreSQL and a loopback IdP."""
import asyncio
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import time
import tomllib
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request

from fastapi.testclient import TestClient
import psycopg
import pytest

from rift_oracle import accounts_auth as auth
from rift_oracle.adapters.kb.leaguepedia import LeaguepediaAdapter
from rift_oracle.adapters.kb.models import INVALID, ROLES, Match
from rift_oracle.adapters.kb.riot_soloq import RiotSoloqAdapter
from rift_oracle.app import create_app
from rift_oracle.domain import DomainError
from rift_oracle.kb_service import KbService
from rift_oracle.kb_store import build_kb
from rift_oracle.scrim_models import ScrimImportRequest
from rift_oracle.scrim_parser import parse_scrim
from tests.adapters.test_phase_b2_kb_adapters import Catalog, edition
from tests.adapters.test_phase_b4_soloq_and_scrim_parsers import LCU, ROFL
from tests.backend.test_phase_b1_auth_v2 import GOOGLE, provider
from tests.backend.test_phase_b1_playbook_spaces import BLUEPRINT, BOOKS, VERSION, error
from tests.backend.test_phase_b4_soloq_and_scrims import GRID, IMPORT, STAMP

ROOT = Path(__file__).resolve().parents[2]
UNUSED = "postgresql://127.0.0.1:1/unused"


def test_f1_wheel_packages():
    packages = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["setuptools"]["packages"]
    for root in (ROOT / "backend/rift_oracle", ROOT / "contracts/python/rift_contracts"):
        for init in root.rglob("__init__.py"):
            assert ".".join(init.parent.relative_to(root.parent).parts) in packages


def limited(attempts, key):
    with pytest.raises(DomainError) as exc:
        attempts.reserve(key)
    assert (exc.value.status, exc.value.code) == (429, "RATE_LIMITED")


def test_f2_spray_and_distributed_attempts():
    attempts = auth.Attempts()
    victim = ("client", "victim")
    for _ in range(10):
        attempts.reserve(victim)
    limited(attempts, victim)
    for i in range(20):
        attempts.reserve(("client", f"user{i}"))
    for i in range(20, 4097):
        limited(attempts, ("client", f"user{i}"))
    limited(attempts, victim)
    for i in range(10):
        attempts.reserve((f"remote{i}", "victim"))
    limited(attempts, ("another", "victim"))


def test_f2_success_releases_only_its_reservation(monkeypatch):
    monkeypatch.setattr(auth.time, "monotonic", lambda: 100)
    attempts = auth.Attempts()
    key = ("client", "victim")
    for _ in range(9):
        attempts.reserve(key)
    for i in range(20):
        attempts.reserve(("client", f"user{i}"))
    for i in range(10):
        attempts.reserve((f"remote{i}", "victim"))
    for _ in range(2):
        token = attempts.reserve(key)
        limited(attempts, key)
        attempts.success(key, token)
        attempts.success(key, token)
    attempts.reserve(key)
    limited(attempts, ("client", "other"))
    limited(attempts, ("other", "victim"))


def test_f2_live_capacity_expiry_and_success(monkeypatch):
    now = 100
    monkeypatch.setattr(auth.time, "monotonic", lambda: now)
    attempts = auth.Attempts()
    victim = ("ip", "victim")
    for _ in range(10):
        attempts.reserve(victim)
    now += 1
    for i in range(4095):
        attempts.reserve((f"ip{i}", f"user{i}"))
    limited(attempts, ("new", "new"))
    limited(attempts, victim)
    now += 59
    # Only the victim has expired. Successful attempts must free all three tables.
    for i in range(31):
        key = (f"new{i}", f"new{i}")
        attempts.success(key, attempts.reserve(key))
    attempts.reserve(victim)
    limited(attempts, ("other", "other"))


@pytest.mark.parametrize("path", ["/v1/auth/login", BOOKS, IMPORT])
@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH"])
def test_f3_streaming_cap(path, method):
    login = path == "/v1/auth/login"
    origin = "https://staff.example"
    config = {"allowed_origins": [origin]} if login else None
    app = create_app(UNUSED, accounts_auth=config)
    headers = [(b"host", b"testserver"), (b"content-type", b"application/json")]
    if login:
        headers.append((b"origin", origin.encode()))
    scope = dict(type="http", method=method, path=path, scheme="http", query_string=b"",
                 client=("127.0.0.1", 1234), headers=headers)
    messages = []
    chunks = 0

    async def receive():
        nonlocal chunks
        chunks += 1
        return {"type": "http.request", "body": b"x"*32768, "more_body": chunks < 20}

    async def send(message):
        messages.append(message)

    asyncio.run(app(scope, receive, send))
    start, body = messages
    assert chunks == 5
    assert start["status"] == 422 and json.loads(body["body"])["error"]["code"] == "INVALID_SCHEMA"
    assert dict(start["headers"])[b"cache-control"] == b"no-store"
    if login:
        assert dict(start["headers"])[b"access-control-allow-origin"] == origin.encode()


@pytest.mark.parametrize("sidecar", [False, True])
@pytest.mark.parametrize("cli", [False, True])
def test_f4_refuse_symlinks(tmp_path, sidecar, cli):
    inputs = edition(tmp_path, "27.1")
    victim, output = tmp_path / "victim", tmp_path / "kb"
    victim.write_bytes(b"preserve")
    link = tmp_path / "kb.sha256.json" if sidecar else output
    link.symlink_to(victim)
    if cli:
        result = subprocess.run([sys.executable, ROOT / "scripts/build_tier1_kb.py",
                                 "--output", output, "--ddragon", inputs], capture_output=True, text=True)
        assert result.returncode != 0 and "symlink" in result.stderr
    else:
        with pytest.raises(ValueError, match="symlink"):
            build_kb(output, Catalog([inputs]), [])
    assert link.is_symlink() and victim.read_bytes() == b"preserve"
    assert not (tmp_path / "victim.sha256.json").exists()
    assert not sidecar or not output.exists()


def test_f5_closed_wal_rejected(tmp_path):
    path = tmp_path / "kb"
    receipt = build_kb(path, Catalog([edition(tmp_path, "27.1")]), [])
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
    assert path.read_bytes()[18:20] == b"\x02\x02"
    receipt["sqlite_sha256"] = sha256(path.read_bytes()).hexdigest()
    (tmp_path / "kb.sha256.json").write_text(json.dumps(receipt))
    assert not list(tmp_path.glob("kb-*"))
    with pytest.raises(DomainError) as exc:
        KbService(path).status("ALL_TIER1", None)
    assert (exc.value.status, exc.value.code) == (503, "SOURCE_UNAVAILABLE")
    assert not list(tmp_path.glob("kb-*"))


@pytest.mark.parametrize("scope", ["PERSONAL", "TEAM"])
def test_f6_archived_fork_only(client, scope):
    created = client.post(BOOKS, json=BLUEPRINT | {"scope": scope}).json()
    path = BOOKS + "/" + created["blueprint_id"]
    archived = client.post(path + "/archive", json=VERSION).json()
    assert archived["status"] == "ARCHIVED"
    version = {"expected_version": archived["version"]}
    error(client.post(path + "/update", json=version | {"title": "Changed"}), 422, "ILLEGAL_ACTION")
    fork = client.post(path + "/fork", json=version).json()
    assert fork["status"] == "DRAFT" and fork["source_blueprint_id"] == created["blueprint_id"]
    assert fork["source_version"] == archived["version"] and client.get(path).json() == archived


@pytest.mark.parametrize("source,payload", [
    ("ROFL_HEADER", ROFL | dict(gameCreation=None, statsJson=[
        dict(TEAM="100", SKIN="C1", WIN="Win", INDIVIDUAL_POSITION="", TEAM_POSITION="")])),
    ("LCU_JSON", LCU | dict(gameCreation=None, participants=[
        dict(teamId=100, championId=1, win=True, teamPosition="", individualPosition="Invalid")])),
    ("GRID_SCRIM", GRID["payload"] | dict(played_at_utc=None, ally_picks=[dict(champion_id="C1", role="none")])),
])
def test_f7_unknown_scrim_metadata(source, payload):
    parsed = parse_scrim(ScrimImportRequest(source_format=source, payload=payload, ally_side="BLUE"))
    assert parsed["played_at_utc"] is None and parsed["ally_picks"][0]["role"] is None


def test_f7_position_validation():
    for value in (None, "", "  ", "Invalid", "NONE"):
        data = GRID["payload"] | dict(ally_picks=[dict(champion_id="C1", role=value)])
        assert parse_scrim(ScrimImportRequest(**(GRID | dict(payload=data))))["ally_picks"][0]["role"] is None
    bad = GRID["payload"] | dict(ally_picks=[dict(champion_id="C1", role="FOOBAR")])
    error(TestClient(create_app(UNUSED)).post(IMPORT, json=GRID | dict(payload=bad)), 422, "INVALID_SCHEMA")
    player = LCU["participants"][0] | dict(teamPosition="INVALID", individualPosition="MID")
    payload = LCU | dict(participants=[player])
    parsed = parse_scrim(ScrimImportRequest(source_format="LCU_JSON", payload=payload, ally_side="BLUE"))
    assert parsed["ally_picks"][0]["role"] == "MIDDLE" and parsed["played_at_utc"] == STAMP


@pytest.mark.parametrize("field", ["title", "win_condition", "fallback_plan", "note"])
def test_f8_blueprint_nul(client, field):
    patch = {field: "bad\0text"}
    if field == "note":
        patch = {"ally_slots": [BLUEPRINT["ally_slots"][0] | patch]}
    error(client.post(BOOKS, json=BLUEPRINT | patch), 422, "INVALID_SCHEMA")


PLAYER = dict(pro_player_id="one", player_name="MidOne", team_id="Sun", verification_source="Manual",
              league="LCK", role="MIDDLE", provider_puuid="private-001", region="KR",
              link_status="VERIFIED_PRO_ACCOUNT", verified_at_utc=STAMP)


def soloq(tmp_path, rows, matches=()):
    roster, bundle = tmp_path / "roster.json", tmp_path / "games.json"
    roster.write_text(json.dumps(rows))
    bundle.write_text(json.dumps(matches))
    return RiotSoloqAdapter(roster, bundle).records(Catalog([edition(tmp_path, "27.1")]))


def test_f9_excluded_and_short_ids(tmp_path):
    accounts, _, rejected = soloq(tmp_path, [PLAYER, PLAYER | dict(league="CBLOL", provider_puuid="M")])
    assert [a.player_name for a in accounts] == ["MidOne"] and rejected == ["NON_TIER1_LEAGUE"]
    rows = [PLAYER, PLAYER | dict(league="LDL"),
            PLAYER | dict(pro_player_id="two", provider_puuid="M", verification_source="Coach", player_name="Two")]
    accounts, _, rejected = soloq(tmp_path, rows)
    assert [a.player_name for a in accounts] == ["MidOne", "Two"]
    assert rejected == ["ACADEMY_OR_TIER2_EXCLUDED"]


def test_f9_public_leaks(tmp_path):
    rows = [PLAYER, PLAYER | dict(pro_player_id="two", provider_puuid="M"),
            PLAYER | dict(pro_player_id="three", provider_puuid="private-003", player_name="My private-003"),
            PLAYER | dict(pro_player_id="four", provider_puuid="private-004", team_id="Team private-001")]
    accounts, _, rejected = soloq(tmp_path, rows)
    assert [a.player_name for a in accounts] == ["MidOne"] and rejected == [INVALID]*3


def test_f9_creation_fallback(tmp_path):
    participant = dict(puuid=PLAYER["provider_puuid"], championName="C1", teamPosition="MIDDLE", win=True)
    info = dict(queueId=420, gameVersion="27.1.1", gameStartTimestamp=None,
                gameCreation=1798761600000, participants=[participant])
    _, games, rejected = soloq(tmp_path, [PLAYER], [dict(metadata={"matchId": "KR_1"}, info=info)])
    assert not rejected and games[0][1][2] == STAMP


@pytest.mark.parametrize("address", ["64:ff9b::169.254.169.254", "ff0e::1"])
def test_f10_oidc_literals(address):
    with pytest.raises(ValueError):
        auth._endpoint(f"https://[{address}]")


def test_f10_oidc_dns(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **kw: [(0, 0, 0, "", ("64:ff9b::127.0.0.1", 443))])
    monkeypatch.setattr(socket, "create_connection", lambda *a, **kw: pytest.fail("Unsafe connection"))
    with pytest.raises(ValueError):
        auth._fetch(Request("https://idp.example"), time.monotonic() + 2)


def test_f11_null_first_pick(tmp_path):
    row = dict(GameId="one", League="LCK", Patch="16.09", DateTime_UTC="2026-04-01", Winner="1",
               Team1="Sun", Team2="Moon", FirstPickSide=None)
    for i in range(10):
        row[f"Team{i//5+1}Pick{i%5+1}"] = f"C{i+1}"
        row[f"Team{i//5+1}Role{i%5+1}"] = ROLES[i%5]
    path = tmp_path / "cargo.json"
    path.write_text(json.dumps({"cargoquery": [{"title": row}]}))
    match, = LeaguepediaAdapter(path).records(Catalog([edition(tmp_path, "16.9")]))
    assert isinstance(match, Match) and match.license_tag == "CC_BY_SA_3_0"
    assert len(match.actions) == 10 and all(a.turn is None for a in match.actions)


@pytest.mark.parametrize("group,entry", [
    ("bootstrap_users", dict(email="user@example.org")),
    ("bootstrap_memberships", dict(user_id="user", team_id="team", role="COACH")),
])
def test_f12_bootstrap_status(group, entry):
    with pytest.raises(ValueError, match="provisioning"):
        create_app(UNUSED, accounts_auth={group: [entry | dict(status="ACTVIE")]})


def test_f12_database_status(client):
    with client.app.state.store.connect() as db:
        db.execute("INSERT INTO rift_users(user_id,email,display_name) VALUES ('wf110','wf110@example.org','Test')")
        db.execute("INSERT INTO rift_team_memberships(team_id,user_id,role) VALUES ('test','wf110','COACH')")
        for table in ("rift_users", "rift_team_memberships"):
            with pytest.raises(psycopg.errors.CheckViolation), db.transaction():
                db.execute(f"UPDATE {table} SET status='ACTVIE' WHERE user_id='wf110'")
        db.rollback()


def test_f12_oidc_cookie_deletion(postgres, provider):
    url = provider.url
    cfg = dict(client_id="client", client_secret="test", authorization_endpoint=url+"/auth", issuer=url,
               token_endpoint=url+"/token", jwks_uri=url+"/keys", redirect_uri=url+"/callback")
    app = create_app(postgres.get_uri(), accounts_auth={"google_oidc": cfg})
    with TestClient(app, base_url="https://testserver", follow_redirects=False) as client:
        start = client.get(GOOGLE + "start").json()
        params = parse_qs(urlsplit(start["authorization_url"]).query)
        provider.challenge, provider.nonce = params["code_challenge"][0], params["nonce"][0]
        callback = client.get(GOOGLE + "callback", params={"state": start["state"], "code": "valid"})
        logout = client.post("/v1/auth/logout", json={})
        assert (callback.status_code, logout.status_code) == (303, 200)
        for response in (callback, logout):
            cookie, = [c for c in response.headers.get_list("set-cookie") if c.startswith("kairon_oidc=")]
            assert all(flag in cookie for flag in ("Max-Age=0", "HttpOnly", "SameSite=lax", "Path=/", "Secure"))
