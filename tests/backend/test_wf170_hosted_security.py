# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Hosted HTTP boundaries with isolated PostgreSQL databases and fictional teams."""
import re
from uuid import uuid4

from fastapi.routing import APIRoute, iter_route_contexts
from fastapi.testclient import TestClient
import psycopg
import pytest

from rift_oracle.app import create_app, is_free_route
from rift_oracle.hosted import create_hosted_app, create_hosted_app_from_env
from rift_oracle.hosted_store import HOSTED_COOKIE, migrate
from tests.backend.test_wf186_interactive_research_lab import COMPARE, PACKETS, VALIDATE, prefix, review
from tests.backend.test_connected_workflow import command, post, start_replay
from tests.backend.test_phase_b1_playbook_spaces import BLUEPRINT, BOOKS
from tests.backend.test_phase_b4_soloq_and_scrims import GRID
from tests.backend.test_pr5_hosted_service import (
    ORIGIN, ROOT, _client, _isolated_hosted_db, _manual_setup, _provision_and_onboard_teams,
)

# Independent of the implementation. An additional method on a public URL is private.
ALWAYS_PUBLIC = {
    ("GET", "/health"), ("GET", "/ready"),
    ("GET", "/riot.txt"), ("HEAD", "/riot.txt"),
    ("GET", "/robots.txt"), ("HEAD", "/robots.txt"),
    ("GET", "/v1/demo/status"), ("POST", "/v1/demo/unlock"), ("POST", "/v1/demo/lock"),
    ("GET", "/v1/auth/me"), ("POST", "/v1/auth/login"), ("POST", "/v1/auth/logout"),
    ("POST", "/v1/auth/accept"), ("POST", "/v1/auth/recover"), ("POST", "/v1/auth/reset"),
}
REFERENCE_READS = {
    ("GET", "/v1/catalog/champions/{champion_id}/kit"),
    ("GET", "/v1/catalog/patch-diff"), ("GET", "/v1/catalog/tactical-ruleset"),
}
FREE_TIER_PUBLIC = REFERENCE_READS | {
    ("GET", "/v1/catalog/champions"), ("GET", "/v1/catalog/patch-evidence"),
    ("GET", "/v1/catalog/images/spells/{version}/{filename}"),
    ("GET", "/v1/catalog/images/{version}/{locale}/{filename}"),
    ("GET", "/v1/clash/riot-sync/status"), ("GET", "/v1/patch-regimes"),
    ("GET", "/v1/kb/status"), ("GET", "/v1/kb/champions"), ("GET", "/v1/kb/matchups"),
    ("GET", "/v1/kb/champions/{champion_id}/relations"),
    ("POST", "/v1/draft-forge/evaluate"), ("POST", "/v1/clash/pool-evaluate"),
}
COPILOT_STAFF = {
    ("POST", "/v1/workspaces/{workspace_id}/maps/{map_no}/tasks/batch"),
    ("GET", "/v1/copilot/status"), ("POST", "/v1/copilot/test"),
    ("POST", "/v1/copilot/brief/projection"),
    ("POST", "/v1/copilot/chat"), ("POST", "/v1/copilot/transcribe"),
}
RESEARCH_STAFF = {("POST", COMPARE), ("GET", PACKETS), ("POST", VALIDATE)}
PUBLIC_ROUTE_ALLOWLIST = {False: ALWAYS_PUBLIC, True: ALWAYS_PUBLIC | FREE_TIER_PUBLIC}
DOCS = ("/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json")


@pytest.fixture
def hosted(postgres, tmp_path):
    with _isolated_hosted_db(postgres.get_uri(), tmp_path) as cfg:
        migrate(cfg)
        yield cfg


@pytest.fixture
def teams(hosted, request):
    app = create_hosted_app(hosted, public_free_tier=getattr(request, "param", True))
    clients = _provision_and_onboard_teams(hosted, app)
    try:
        yield app, clients
    finally:
        for client in clients.values():
            client.close()


def _inventory(app):
    # FastAPI defers included routers. Iterating only top-level APIRoutes misses catalog and replay.
    routes = []
    for route in iter_route_contexts(app.routes):
        assert isinstance(route.original_route, APIRoute), route.path
        assert route.methods and route.path
        routes.extend((method, route.path) for method in route.methods)
    assert len(routes) == 122
    assert len(routes) == len(set(routes)), "Duplicate method and path can hide a handler"
    assert ALWAYS_PUBLIC | FREE_TIER_PUBLIC | COPILOT_STAFF | RESEARCH_STAFF <= set(routes)
    assert (COPILOT_STAFF | RESEARCH_STAFF).isdisjoint(ALWAYS_PUBLIC | FREE_TIER_PUBLIC)
    return sorted(routes)


def _path(template, **values):
    return re.sub(r"{(\w+)}", lambda m: values.get(m[1], "1"), template)


@pytest.mark.parametrize("free", [False, True])
def test_anonymous_route_inventory(hosted, free):
    app = create_hosted_app(hosted, public_free_tier=free)
    routes = _inventory(app)
    public = PUBLIC_ROUTE_ALLOWLIST[free]
    with _client(app) as client:
        for method, template in routes:
            path = _path(template)
            assert is_free_route(method, path) == ((method, template) in FREE_TIER_PUBLIC)
            if (method, template) in REFERENCE_READS:
                response = client.get(path)
                assert response.status_code == (200 if free else 401)
                assert "set-cookie" not in response.headers
                assert response.headers["cache-control"] == "no-store"
            if (method, template) in public:
                print("public", method, template)
                continue
            assert HOSTED_COOKIE not in client.cookies
            kwargs = {"json": {}} if method in {"POST", "PATCH", "PUT"} else {}
            response = client.request(method, path, follow_redirects=False, **kwargs)
            print("staff", method, template, response.status_code)
            if (method, template) in COPILOT_STAFF | RESEARCH_STAFF:
                assert response.status_code == 401
            assert response.status_code in (401, 403), (method, template, response.status_code)
            assert "set-cookie" not in response.headers
    print(f"free={free} public={len(public)} staff={len(routes)-len(public)} total={len(routes)}")


def _workspace(client):
    response = client.post("/v1/workspaces", json={
        "schema_version": "1.0", "idempotency_key": uuid4().hex, "origin": "MANUAL",
        "manual_setup": _manual_setup(),
    })
    assert response.status_code == 201
    return response.json()


@pytest.mark.parametrize("teams", [False, True], indirect=True)
def test_reads_never_write_or_change_cookies(hosted, teams):
    app, clients = teams
    coach = clients["coach_a"]
    state = start_replay(coach, confirmed=True)
    state = post(coach, f"/v1/workspaces/{state['workspace_id']}/maps/1/brief/issue", command(state))
    book = coach.post(BOOKS, json=BLUEPRINT).json()
    replay = coach.post("/v1/retrospective/replay", json={"source": "SYNTHETIC"}).json()
    workspace = state["workspace_id"]
    params = {
        "/v1/auth/oidc/google/callback": {"code": "test", "state": "test"},
        "/v1/catalog/patch-evidence": dict(scope="PUBLIC_PATCH", official_label="26.23", source_build="16.23.1",
                                           mode="SUMMONERS_RIFT", cutoff="2026-12-04T00:16:55Z"),
        "/v1/scouting/profile": {"team_id": "pine", "as_of": "2026-12-04T00:16:55Z"},
        "/v1/workspaces/{workspace_id}/monitor/window-detail": {"start_seconds": 1, "end_seconds": 30},
        "/v1/workspaces/{workspace_id}/maps/{map_no}/brief/export": {"audience": "staff", "format": "md"},
        "/v1/replay/sessions/{session_id}/state": {"workspace_id": workspace},
        "/v1/replay/sessions/{session_id}/events": {"workspace_id": workspace},
    }
    with psycopg.connect(hosted.url, autocommit=True) as db, _client(app) as anonymous:
        # Statement triggers catch even zero-row DELETEs. Sequence advances survive a rollback.
        db.execute("""
            CREATE SEQUENCE write_probe;
            CREATE FUNCTION detect_write() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN PERFORM nextval('write_probe'); RETURN NULL; END $$;
            DO $$
            DECLARE t regclass;
            BEGIN
                FOR t IN SELECT oid FROM pg_class
                    WHERE relkind = 'r' AND relnamespace IN ('public'::regnamespace, 'hosted'::regnamespace)
                LOOP
                    EXECUTE format('CREATE TRIGGER probe BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE
                        ON %s FOR EACH STATEMENT EXECUTE FUNCTION detect_write()', t);
                END LOOP;
            END $$;
        """)
        with app.state.scouting._connection() as sqlite:
            changes = sqlite.total_changes
        for method, template in _inventory(app):
            if method not in ("GET", "HEAD"):
                continue
            path = _path(template, workspace_id=workspace, blueprint_id=book["blueprint_id"],
                         context_id=state["context_ref"]["immutable_context_id"],
                         session_id=state["replay"]["session_id"], session=replay["session_id"])
            client = clients["admin_a"] if template == "/v1/team/members" else coach
            for reader in (anonymous, client):
                response = reader.request(method, path, params=params.get(template), follow_redirects=False)
                print("read", method, template, "guest" if reader is anonymous else "staff", response.status_code)
                if (method, template) in COPILOT_STAFF | RESEARCH_STAFF:
                    assert response.status_code == (401 if reader is anonymous else 200)
                assert response.status_code not in (422, 500), template
                assert "set-cookie" not in response.headers, template
                assert db.execute("SELECT is_called FROM write_probe").fetchone() == (False,), template
        packet_data = coach.get(PACKETS).json()
        for path, payload in [(COMPARE, prefix(3)), (COMPARE, dict(mode="WORKSPACE", workspace_id=workspace, top_k=5)),
                              (VALIDATE, review(packet_data["packets"]))]:
            for reader, expected in ((anonymous, 401), (coach, 200)):
                response = reader.post(path, json=payload)
                assert response.status_code == expected, response.text
                assert "set-cookie" not in response.headers
                assert db.execute("SELECT is_called FROM write_probe").fetchone() == (False,)
        assert coach.post(VALIDATE, json={}).status_code == 422
        assert clients["coach_b"].post(COMPARE, json={
            "mode": "WORKSPACE", "workspace_id": workspace, "top_k": 5,
        }).status_code in (403, 404)
        with app.state.scouting._connection() as sqlite:
            assert sqlite.total_changes == changes
        assert db.execute("SELECT is_called FROM write_probe").fetchone() == (False,)
        # Positive control for the probe and mutation auditing.
        assert coach.post("/v1/auth/logout", json={}).status_code == 200
        assert db.execute("SELECT is_called FROM write_probe").fetchone() == (True,)


def test_session_transport_requires_same_origin_for_writes(teams):
    _, clients = teams
    coach = clients["coach_a"]
    assert HOSTED_COOKIE in coach.cookies
    del coach.headers["origin"]
    other = "https://evil.example"
    url = "/v1/auth/logout"
    for method in ("POST", "PUT", "PATCH", "DELETE"):
        for headers in ({}, {"Origin": other}, {"Origin": "null"}, {"Referer": other}, {"Referer": ORIGIN},
                        {"Origin": ORIGIN, "Referer": other}, {"Origin": other, "Referer": ORIGIN},
                        {"Origin": ORIGIN, "Referer": "https://["}, [("Origin", ORIGIN), ("Origin", other)]):
            response = coach.request(method, url, headers=headers, json={})
            assert response.status_code == 403 and response.json()["error"]["code"] == "POLICY_DENIED"
            assert "set-cookie" not in response.headers
    assert coach.get("/v1/auth/me", headers={"Referer": other}).json()["authenticated"]
    logout = coach.post(url, json={}, headers={"Origin": ORIGIN, "Referer": ORIGIN + "/?workspace=test"})
    assert logout.status_code == 200 and HOSTED_COOKIE not in coach.cookies
    cleared = logout.headers["set-cookie"].lower()
    assert all(flag in cleared for flag in ("samesite=lax", "secure", "httponly", "path=/", "max-age=0"))


def test_foreign_objects_are_inaccessible_even_with_a_valid_session(teams):
    _, clients = teams
    a, b = clients["coach_a"], clients["coach_b"]
    state = _workspace(b)
    draft = state["draft"]
    snapshot = f"/v1/workspaces/{state['workspace_id']}/snapshot"
    book = b.post(BOOKS, json={**BLUEPRINT, "scope": "TEAM"}).json()
    scrim = b.post("/v1/scrims/import", json=GRID).json()
    members = clients["admin_b"].get("/v1/team/members").json()["members"]
    member = next(m for m in members if m["role"] == "COACH")
    for response in (
        a.get(snapshot),
        a.post(f"/v1/drafts/{draft['draft_id']}/reset", json=command(
            state, expected_draft_version=draft["draft_version"])),
        a.get(f"{BOOKS}/{book['blueprint_id']}"),
        a.delete(f"/v1/scrims/{scrim['scrim_id']}"),
        clients["admin_a"].patch(f"/v1/team/members/{member['member_id']}",
                                 json={"expected_revision": member["revision"], "status": "SUSPENDED"}),
    ):
        assert response.status_code in (403, 404), response.request.url
    assert b.get(snapshot).json()["context_ref"] == state["context_ref"]
    assert b.get(f"{BOOKS}/{book['blueprint_id']}").status_code == 200
    assert b.get("/v1/scrims").json()["scrims"][0]["scrim_id"] == scrim["scrim_id"]
    assert clients["admin_b"].get("/v1/team/members").json()["members"] == members


@pytest.mark.parametrize("missing", ["RIFT_DATABASE_URL", "RIFT_HOSTED_ORIGIN"])
def test_factory_never_falls_back(missing, monkeypatch, tmp_path):
    monkeypatch.setenv("RIFT_HOSTED_ORIGIN", ORIGIN)
    monkeypatch.setenv("RIFT_DATABASE_URL", "postgresql://localhost/unused")
    monkeypatch.setenv("RIFT_HOSTED_INBOX", str(tmp_path))
    monkeypatch.delenv(missing)
    with pytest.raises(RuntimeError, match=missing):
        create_hosted_app_from_env()


@pytest.mark.parametrize("disallow", [False, True])
def test_static_boundary_and_robots(hosted, tmp_path, monkeypatch, disallow):
    dist = tmp_path / "dist"
    for page in ("", "overview", "privacy", "terms", "docs", "redoc"):
        (dist / page).mkdir(exist_ok=True)
        (dist / page / "index.html").write_text("static page")
    for name in (".env", ".sqlite", "data.sqlite", "openapi.json", "pyproject.toml", "../pyproject.toml"):
        (dist / name).write_text("private marker")
    monkeypatch.setenv("KAIRON_RIOT_SITE_VERIFICATION", "fictional-proof")
    if disallow:
        monkeypatch.setenv("RIFT_ROBOTS_DISALLOW", " YES ")
    else:
        monkeypatch.delenv("RIFT_ROBOTS_DISALLOW", raising=False)
    app = create_hosted_app(hosted, serve_static_dir=dist, public_free_tier=True)
    with _client(app) as client:
        for path in (*DOCS, "/docs/", "/redoc/", "/.env", "/.sqlite", "/data.sqlite",
                     "/../.env", "/../../pyproject.toml", "/%2e%2e/pyproject.toml", "/%2eenv"):
            response = client.get(path, follow_redirects=False, headers={"Accept": "text/html"})
            assert response.status_code == 404 and "private marker" not in response.text, path
            assert "static page" not in response.text
        for path in ("/", "/overview/", "/privacy/", "/terms/", "/robots.txt", "/riot.txt"):
            response = client.get(path)
            assert response.status_code == 200
            assert len(response.headers.get_list("content-security-policy")) == 1
            tag = "noindex, nofollow" if disallow and path != "/riot.txt" else None
            assert response.headers.get("x-robots-tag") == tag
        assert client.get("/riot.txt").text == "fictional-proof"
        robots = client.get("/robots.txt")
        assert robots.headers["content-type"] == "text/plain; charset=utf-8"
        assert robots.text == ("User-agent: *\nDisallow: /\n" if disallow else
                               "User-agent: *\nAllow: /overview/\nAllow: /privacy/\nAllow: /terms/\nDisallow: /v1/\n")
        assert client.head("/robots.txt").status_code == 200
        assert not client.head("/robots.txt").content


def test_docs_are_local_by_default(hosted):
    with _client(create_hosted_app(hosted)) as client:
        for path in DOCS:
            assert client.get(path, follow_redirects=False).status_code == 404
    with TestClient(create_app(hosted.url), base_url="http://127.0.0.1") as client:
        for path in DOCS:
            assert client.get(path).status_code == 200


def test_build_and_edge_configuration():
    assert re.search(r"\bsourcemap:\s*false\b", (ROOT / "frontend/vite.config.ts").read_text())
    caddy = (ROOT / "deploy/Caddyfile.demo").read_text()
    assert "Content-Security-Policy" not in caddy and "Strict-Transport-Security" in caddy
    nginx = (ROOT / "deploy/nginx.conf").read_text()
    assert "limit_req_status 429;" in nginx
    assert "limit_req zone=kairon_auth burst=15 nodelay;" in nginx
    assert "limit_req zone=kairon_api burst=60 nodelay;" in nginx
