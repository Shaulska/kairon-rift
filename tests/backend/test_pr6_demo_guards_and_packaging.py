# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Real FastAPI + PostgreSQL tests for Stage 8 demo security guards and standalone wheel packaging."""
from __future__ import annotations

import base64
from importlib import resources
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from rift_oracle.app import create_app
from rift_oracle.demo_guards import (
    DEMO_GATE_COOKIE_NAME,
    DemoGuard,
    DemoGuardConfig,
    SlidingWindowRateLimiter,
)
from rift_oracle.hosted import create_hosted_app
import rift_oracle.hosted_store as hosted_store
from rift_oracle.hosted_store import HostedSettings, migrate

ROOT = Path(__file__).resolve().parents[2]
DEMO_TOKEN = "JudgeDemoAccessToken2026!"
DEMO_USER = "judge-reviewer"
DEMO_PASS = "JudgeDemoPassword2026!"


def _create_workspace_payload() -> dict:
    return {
        "schema_version": "1.0",
        "fixture_id": "connected-two-map-v1",
        "idempotency_key": f"idem-{uuid4().hex}",
    }


def _forge_evaluate_payload() -> dict:
    return {
        "league": "ALL_TIER1",
        "ally_slots": [{"role": "TOP", "champion_id": "Aatrox"}],
    }


def _basic_header(user: str, password: str) -> dict[str, str]:
    encoded = base64.b64encode(f"{user}:{password}".encode("utf-8")).decode("ascii")
    return {"Authorization": f"Basic {encoded}"}


# ---------------------------------------------------------------------------
# 1. Default Local Mode (all Track D flags OFF)
# ---------------------------------------------------------------------------


def test_default_local_mode_has_zero_demo_guard_friction(postgres, monkeypatch):
    for key in (
        "DEMO_AUTH_ENABLED",
        "DEMO_ACCESS_TOKEN",
        "DEMO_ACCESS_USER",
        "DEMO_ACCESS_PASSWORD",
        "DEMO_GATE_SECRET",
        "RATE_LIMIT_ENABLED",
        "RATE_LIMIT_RPM",
        "RATE_LIMIT_HEAVY_RPM",
        "READ_ONLY_DEMO",
    ):
        monkeypatch.delenv(key, raising=False)

    with TestClient(create_app(postgres.get_uri())) as client:
        status_resp = client.get("/v1/demo/status")
        assert status_resp.status_code == 200
        assert status_resp.headers.get("cache-control") == "no-store"
        assert status_resp.json() == {
            "demo_auth_enabled": False,
            "unlocked": False,
            "read_only_demo": False,
            "rate_limit_enabled": False,
        }

        me_resp = client.get("/v1/auth/me")
        assert me_resp.status_code == 200
        assert me_resp.json()["auth_mode"] == "LOCAL_LOOPBACK"
        assert me_resp.json()["authenticated"] is True

        ws_resp = client.post("/v1/workspaces", json=_create_workspace_payload())
        assert ws_resp.status_code == 201
        assert ws_resp.json()["workspace_id"]

        unlock_disabled = client.post("/v1/demo/unlock", json={"token": DEMO_TOKEN})
        assert unlock_disabled.status_code == 403
        assert unlock_disabled.json()["error"]["code"] == "POLICY_DENIED"


# ---------------------------------------------------------------------------
# 2. Judge Access Gate (DEMO_AUTH_ENABLED=true)
# ---------------------------------------------------------------------------


def test_demo_auth_startup_fails_closed_without_valid_credentials(postgres, monkeypatch):
    monkeypatch.setenv("DEMO_AUTH_ENABLED", "true")
    monkeypatch.delenv("DEMO_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("DEMO_ACCESS_USER", raising=False)
    monkeypatch.delenv("DEMO_ACCESS_PASSWORD", raising=False)
    with pytest.raises(ValueError, match="DEMO_AUTH_ENABLED=true requires"):
        create_app(postgres.get_uri())

    # Too-short token fails closed.
    monkeypatch.setenv("DEMO_ACCESS_TOKEN", "short-token")
    with pytest.raises(ValueError, match="at least 12"):
        create_app(postgres.get_uri())

    # Partial user/password pair fails closed.
    monkeypatch.delenv("DEMO_ACCESS_TOKEN", raising=False)
    monkeypatch.setenv("DEMO_ACCESS_USER", DEMO_USER)
    with pytest.raises(ValueError, match="must both be configured"):
        create_app(postgres.get_uri())

    # Colon in username fails closed.
    monkeypatch.setenv("DEMO_ACCESS_USER", "bad:user")
    monkeypatch.setenv("DEMO_ACCESS_PASSWORD", DEMO_PASS)
    with pytest.raises(ValueError, match="must not contain ':'"):
        create_app(postgres.get_uri())

    # Short password fails closed.
    monkeypatch.setenv("DEMO_ACCESS_USER", DEMO_USER)
    monkeypatch.setenv("DEMO_ACCESS_PASSWORD", "shortpass")
    with pytest.raises(ValueError, match="at least 12"):
        create_app(postgres.get_uri())


def test_demo_auth_gate_bearer_basic_cookie_lock_and_tamper(postgres, monkeypatch):
    monkeypatch.setenv("DEMO_AUTH_ENABLED", "true")
    monkeypatch.setenv("DEMO_ACCESS_TOKEN", DEMO_TOKEN)
    monkeypatch.setenv("DEMO_ACCESS_USER", DEMO_USER)
    monkeypatch.setenv("DEMO_ACCESS_PASSWORD", DEMO_PASS)
    monkeypatch.delenv("DEMO_GATE_SECRET", raising=False)
    monkeypatch.delenv("RATE_LIMIT_ENABLED", raising=False)
    monkeypatch.delenv("READ_ONLY_DEMO", raising=False)

    app = create_app(postgres.get_uri())
    with TestClient(app) as client:
        # Exempt status route reports locked state with no-store.
        st = client.get("/v1/demo/status")
        assert st.status_code == 200
        assert st.headers.get("cache-control") == "no-store"
        assert st.json() == {
            "demo_auth_enabled": True,
            "unlocked": False,
            "read_only_demo": False,
            "rate_limit_enabled": False,
        }

        # Non-/v1 health route stays reachable.
        assert client.get("/health").status_code == 200

        # Unauthenticated /v1/auth/me and POST /v1/workspaces fail closed.
        me_denied = client.get("/v1/auth/me")
        assert me_denied.status_code == 401
        assert me_denied.headers.get("cache-control") == "no-store"
        assert me_denied.json()["error"]["code"] == "DEMO_AUTH_REQUIRED"

        ws_denied = client.post("/v1/workspaces", json=_create_workspace_payload())
        assert ws_denied.status_code == 401
        assert ws_denied.headers.get("cache-control") == "no-store"
        assert ws_denied.json()["error"]["code"] == "DEMO_AUTH_REQUIRED"

        # Wrong Bearer / Basic / unlock credentials return 401 and never echo secrets.
        bad_secret = "WrongJudgeSecretValue999!"
        bad_bearer = client.get("/v1/auth/me", headers={"Authorization": f"Bearer {bad_secret}"})
        assert bad_bearer.status_code == 401
        assert bad_secret not in bad_bearer.text

        bad_basic = client.get("/v1/auth/me", headers=_basic_header(DEMO_USER, bad_secret))
        assert bad_basic.status_code == 401
        assert bad_secret not in bad_basic.text

        bad_unlock = client.post("/v1/demo/unlock", json={"token": bad_secret})
        assert bad_unlock.status_code == 401
        assert bad_unlock.json()["error"]["code"] == "UNAUTHENTICATED"
        assert bad_secret not in bad_unlock.text

        # Valid Authorization: Bearer <token> passes (200 / 201).
        bearer_headers = {"Authorization": f"Bearer {DEMO_TOKEN}"}
        me_bearer = client.get("/v1/auth/me", headers=bearer_headers)
        assert me_bearer.status_code == 200
        assert me_bearer.json()["authenticated"] is True

        ws_bearer = client.post("/v1/workspaces", json=_create_workspace_payload(), headers=bearer_headers)
        assert ws_bearer.status_code == 201

        # Valid Authorization: Basic <user:pass> passes.
        me_basic = client.get("/v1/auth/me", headers=_basic_header(DEMO_USER, DEMO_PASS))
        assert me_basic.status_code == 200
        assert me_basic.json()["authenticated"] is True

        # POST /v1/demo/unlock sets HttpOnly signed cookie -> subsequent requests pass.
        unlock_resp = client.post("/v1/demo/unlock", json={"username": DEMO_USER, "password": DEMO_PASS})
        assert unlock_resp.status_code == 200
        assert unlock_resp.json()["unlocked"] is True
        set_cookie_header = unlock_resp.headers.get("set-cookie", "")
        assert f"{DEMO_GATE_COOKIE_NAME}=" in set_cookie_header
        assert "httponly" in set_cookie_header.lower()
        assert "samesite=lax" in set_cookie_header.lower()
        issued_cookie = client.cookies.get(DEMO_GATE_COOKIE_NAME)
        assert issued_cookie

        assert client.get("/v1/demo/status").json()["unlocked"] is True
        assert client.get("/v1/auth/me").status_code == 200
        assert client.post("/v1/workspaces", json=_create_workspace_payload()).status_code == 201

        # Tampered cookie is rejected with 401 DEMO_AUTH_REQUIRED (fresh client jar).
        tampered = issued_cookie[:-4] + ("AAAA" if not issued_cookie.endswith("AAAA") else "BBBB")
        with TestClient(app) as tamper_client:
            tamper_resp = tamper_client.get(
                "/v1/auth/me",
                headers={"Cookie": f"{DEMO_GATE_COOKIE_NAME}={tampered}"},
            )
            assert tamper_resp.status_code == 401
            assert tamper_resp.json()["error"]["code"] == "DEMO_AUTH_REQUIRED"

        # Lock revokes the HttpOnly cookie -> subsequent request fails closed with 401 again.
        assert client.get("/v1/auth/me").status_code == 200
        lock_resp = client.post("/v1/demo/lock", json={})
        assert lock_resp.status_code == 200
        assert lock_resp.json()["unlocked"] is False
        assert client.get("/v1/auth/me").status_code == 401

    # Deterministic secret derivation survives restart with identical credentials,
    # while rotating credentials invalidates old cookies.
    restarted = create_app(postgres.get_uri())
    assert restarted.state.demo_guard.verify_gate_cookie(issued_cookie) is True

    monkeypatch.setenv("DEMO_ACCESS_TOKEN", "RotatedJudgeDemoToken2027!")
    rotated = create_app(postgres.get_uri())
    assert rotated.state.demo_guard.verify_gate_cookie(issued_cookie) is False


def test_demo_unlock_brute_force_attempts_limit(postgres):
    cfg = DemoGuardConfig(demo_auth_enabled=True, access_token=DEMO_TOKEN)
    with TestClient(create_app(postgres.get_uri(), demo_guard_config=cfg)) as client:
        for _ in range(10):
            resp = client.post("/v1/demo/unlock", json={"token": "WrongAttemptToken12345"})
            assert resp.status_code == 401
        blocked = client.post("/v1/demo/unlock", json={"token": "WrongAttemptToken12345"})
        assert blocked.status_code == 429
        assert blocked.json()["error"]["code"] == "RATE_LIMITED"
        assert int(blocked.headers["retry-after"]) >= 1


# ---------------------------------------------------------------------------
# 3. Rate Limiting (RATE_LIMIT_ENABLED=true)
# ---------------------------------------------------------------------------


def test_rate_limiting_standard_and_heavy_buckets_independent(postgres):
    cfg = DemoGuardConfig(
        rate_limit_enabled=True,
        rate_limit_rpm=5,
        rate_limit_heavy_rpm=2,
    )
    with TestClient(create_app(postgres.get_uri(), demo_guard_config=cfg)) as client:
        # Heavy endpoint hits stricter RATE_LIMIT_HEAVY_RPM=2 independently.
        for _ in range(2):
            resp = client.post("/v1/draft-forge/evaluate", json=_forge_evaluate_payload())
            assert resp.status_code == 200
        heavy_blocked = client.post("/v1/draft-forge/evaluate", json=_forge_evaluate_payload())
        assert heavy_blocked.status_code == 429
        assert heavy_blocked.headers.get("cache-control") == "no-store"
        assert int(heavy_blocked.headers["retry-after"]) >= 1
        assert heavy_blocked.json()["error"]["code"] == "RATE_LIMITED"

        # Standard bucket still has its full independent budget of 5 requests.
        for _ in range(5):
            ok = client.get("/v1/auth/me")
            assert ok.status_code == 200
        std_blocked = client.get("/v1/auth/me")
        assert std_blocked.status_code == 429
        assert std_blocked.headers.get("cache-control") == "no-store"
        assert int(std_blocked.headers["retry-after"]) >= 1
        assert std_blocked.json()["error"]["code"] == "RATE_LIMITED"


def test_rate_limiter_ignores_spoofed_xff_unless_proxy_trusted(postgres):
    # Without RIFT_TRUST_PROXY_PROTO=1, changing X-Forwarded-For or X-Real-IP must NOT bypass the limit.
    untrusted_cfg = DemoGuardConfig(rate_limit_enabled=True, rate_limit_rpm=2, trust_proxy_proto=False)
    with TestClient(create_app(postgres.get_uri(), demo_guard_config=untrusted_cfg)) as client:
        assert client.get("/v1/auth/me", headers={"X-Forwarded-For": "203.0.113.1", "X-Real-IP": "203.0.113.1"}).status_code == 200
        assert client.get("/v1/auth/me", headers={"X-Forwarded-For": "203.0.113.2", "X-Real-IP": "203.0.113.2"}).status_code == 200
        blocked = client.get("/v1/auth/me", headers={"X-Forwarded-For": "203.0.113.3", "X-Real-IP": "203.0.113.3"})
        assert blocked.status_code == 429

    # With RIFT_TRUST_PROXY_PROTO=1, spoofed leftmost X-Forwarded-For hops cannot bypass the limit.
    trusted_cfg = DemoGuardConfig(rate_limit_enabled=True, rate_limit_rpm=1, trust_proxy_proto=True)
    with TestClient(create_app(postgres.get_uri(), demo_guard_config=trusted_cfg)) as client:
        # Constant rightmost hop (10.0.0.1) shares one bucket even when leftmost hop is spoofed.
        assert client.get("/v1/auth/me", headers={"X-Forwarded-For": "198.51.100.1, 10.0.0.1"}).status_code == 200
        spoofed_rightmost = client.get("/v1/auth/me", headers={"X-Forwarded-For": "198.51.100.2, 10.0.0.1"})
        assert spoofed_rightmost.status_code == 429
        assert spoofed_rightmost.json()["error"]["code"] == "RATE_LIMITED"
        # Distinct rightmost hop (when X-Real-IP is absent) gets its own bucket.
        assert client.get("/v1/auth/me", headers={"X-Forwarded-For": "198.51.100.3, 10.0.0.2"}).status_code == 200
        # X-Real-IP takes precedence over X-Forwarded-For so spoofed leftmost XFF never bypasses it.
        assert client.get(
            "/v1/auth/me",
            headers={"X-Real-IP": "203.0.113.50", "X-Forwarded-For": "198.51.100.10, 10.0.0.9"},
        ).status_code == 200
        spoofed_real = client.get(
            "/v1/auth/me",
            headers={"X-Real-IP": "203.0.113.50", "X-Forwarded-For": "198.51.100.11, 10.0.0.10"},
        )
        assert spoofed_real.status_code == 429
        assert spoofed_real.json()["error"]["code"] == "RATE_LIMITED"
        # Forged CF-Connecting-IP reaching FastAPI directly is ignored; only verified X-Real-IP / rightmost XFF applies.
        spoofed_cf = client.get(
            "/v1/auth/me",
            headers={"X-Real-IP": "203.0.113.50", "CF-Connecting-IP": "203.0.113.99"},
        )
        assert spoofed_cf.status_code == 429
        assert spoofed_cf.json()["error"]["code"] == "RATE_LIMITED"
        assert client.get("/v1/auth/me", headers={"X-Real-IP": "203.0.113.51"}).status_code == 200


def test_wf119_f1_rate_limit_header_rotation_and_auth_header_brute_force(postgres):
    # 1. Rotating bogus Cookie and Authorization headers cannot bypass IP rate limiting or bloat LRU keys.
    rl_cfg = DemoGuardConfig(rate_limit_enabled=True, rate_limit_rpm=2)
    rl_app = create_app(postgres.get_uri(), demo_guard_config=rl_cfg)
    with TestClient(rl_app) as client:
        r1 = client.get(
            "/v1/auth/me",
            headers={"Cookie": f"{DEMO_GATE_COOKIE_NAME}=bogus-1", "Authorization": "Bearer bogus-1"},
        )
        r2 = client.get(
            "/v1/auth/me",
            headers={"Cookie": f"{DEMO_GATE_COOKIE_NAME}=bogus-2", "Authorization": "Bearer bogus-2"},
        )
        r3 = client.get(
            "/v1/auth/me",
            headers={"Cookie": f"{DEMO_GATE_COOKIE_NAME}=bogus-3", "Authorization": "Bearer bogus-3"},
        )
        assert (r1.status_code, r2.status_code, r3.status_code) == (200, 200, 429)
        assert r3.json()["error"]["code"] == "RATE_LIMITED"
        assert r3.headers.get("cache-control") == "no-store"
        assert int(r3.headers["retry-after"]) >= 1
        assert len(rl_app.state.demo_guard.standard_limiter) == 1

    # 2. Repeated invalid Authorization headers on GET /v1/auth/me trigger 429 RATE_LIMITED via Attempts.
    auth_cfg = DemoGuardConfig(
        demo_auth_enabled=True,
        access_token=DEMO_TOKEN,
        access_user=DEMO_USER,
        access_password=DEMO_PASS,
    )
    with TestClient(create_app(postgres.get_uri(), demo_guard_config=auth_cfg)) as client:
        for i in range(10):
            hdr = {"Authorization": f"Bearer WrongBearerGuess{i:02d}!"} if i % 2 == 0 else _basic_header(DEMO_USER, f"WrongBasicGuess{i:02d}!")
            resp = client.get("/v1/auth/me", headers=hdr)
            assert resp.status_code == 401
            assert resp.json()["error"]["code"] == "DEMO_AUTH_REQUIRED"
        throttled = client.get("/v1/auth/me", headers={"Authorization": "Bearer WrongBearerGuess99!"})
        assert throttled.status_code == 429
        assert throttled.json()["error"]["code"] == "RATE_LIMITED"
        assert throttled.headers.get("retry-after") == "60"
        assert throttled.headers.get("cache-control") == "no-store"

    # 3. With trust_proxy_proto=True, spoofing leftmost X-Forwarded-For cannot bypass /v1/demo/unlock Attempts.
    proxy_auth_cfg = DemoGuardConfig(demo_auth_enabled=True, access_token=DEMO_TOKEN, trust_proxy_proto=True)
    with TestClient(create_app(postgres.get_uri(), demo_guard_config=proxy_auth_cfg)) as client:
        for i in range(10):
            resp = client.post(
                "/v1/demo/unlock",
                json={"token": f"WrongUnlockToken{i:02d}!"},
                headers={"X-Real-IP": "198.51.100.77", "X-Forwarded-For": f"198.51.100.{i + 1}, 10.0.0.1"},
            )
            assert resp.status_code == 401
        blocked = client.post(
            "/v1/demo/unlock",
            json={"token": "WrongUnlockToken99!"},
            headers={"X-Real-IP": "198.51.100.77", "X-Forwarded-For": "198.51.100.200, 10.0.0.1"},
        )
        assert blocked.status_code == 429
        assert blocked.json()["error"]["code"] == "RATE_LIMITED"
        assert int(blocked.headers["retry-after"]) >= 1


def test_sliding_window_rate_limiter_bounded_lru_eviction():
    limiter = SlidingWindowRateLimiter(limit=2, window_seconds=60.0, max_keys=4)
    for idx in range(50):
        allowed, retry_after = limiter.check(f"ip-{idx}:anon", now=1000.0 + idx * 0.1)
        assert allowed is True
        assert retry_after == 0
        assert len(limiter) <= 4
    assert len(limiter) == 4

    # Window rollover releases capacity cleanly.
    allowed1, _ = limiter.check("steady:anon", now=2000.0)
    allowed2, _ = limiter.check("steady:anon", now=2001.0)
    blocked, retry = limiter.check("steady:anon", now=2002.0)
    assert (allowed1, allowed2, blocked) == (True, True, False)
    assert retry == 58
    recovered, _ = limiter.check("steady:anon", now=2060.1)
    assert recovered is True


# ---------------------------------------------------------------------------
# 4. Read-Only Showcase Guard (READ_ONLY_DEMO=true)
# ---------------------------------------------------------------------------


def test_read_only_demo_blocks_writes_and_allows_read_and_compute_posts(postgres):
    # Pre-seed one workspace before enabling READ_ONLY_DEMO so we can test agent/ask and export.
    with TestClient(create_app(postgres.get_uri())) as setup_client:
        created = setup_client.post("/v1/workspaces", json=_create_workspace_payload())
        assert created.status_code == 201
        snap = created.json()

    cfg = DemoGuardConfig(read_only_demo=True)
    with TestClient(create_app(postgres.get_uri(), demo_guard_config=cfg)) as client:
        assert client.get("/v1/demo/status").json()["read_only_demo"] is True

        # Mutating POST /v1/workspaces returns 403 DEMO_READ_ONLY.
        write_resp = client.post("/v1/workspaces", json=_create_workspace_payload())
        assert write_resp.status_code == 403
        assert write_resp.headers.get("cache-control") == "no-store"
        err = write_resp.json()["error"]
        assert err["code"] == "DEMO_READ_ONLY"
        assert err["recovery_hint"] == "This public demo instance is running in read-only showcase mode."

        # Mutating DELETE is also blocked.
        del_resp = client.delete("/v1/scrims/scrim-does-not-exist")
        assert del_resp.status_code == 403
        assert del_resp.json()["error"]["code"] == "DEMO_READ_ONLY"

        # Read-only GET /v1/scouting/teams remains allowed (200).
        teams_resp = client.get("/v1/scouting/teams")
        assert teams_resp.status_code == 200

        # Read-only compute POST /v1/draft-forge/evaluate remains allowed (200).
        forge_resp = client.post("/v1/draft-forge/evaluate", json=_forge_evaluate_payload())
        assert forge_resp.status_code == 200

        # Read-only compute POST /v1/workspaces/{id}/agent/ask and /export remain allowed.
        ask_resp = client.post(
            f"/v1/workspaces/{snap['workspace_id']}/agent/ask",
            json={
                "schema_version": "1.0",
                "expected_state_version": snap["context"]["state_version"],
                "context_ref": snap["context_ref"],
                "question": "Summarize the active draft state.",
                "focus": "AUTO",
            },
        )
        assert ask_resp.status_code == 200

        export_resp = client.post(
            f"/v1/workspaces/{snap['workspace_id']}/export",
            json={
                "schema_version": "1.0",
                "format": "MARKDOWN",
                "scope": "PLAN",
                "perspective_kind": "TEAM",
            },
        )
        assert export_resp.status_code == 200


def test_demo_auth_works_with_hosted_mode_and_exempts_ready(postgres, tmp_path):
    import os
    from urllib.parse import urlsplit, urlunsplit
    import psycopg

    base_uri = postgres.get_uri()
    db_name = f"kairon_demo_hosted_{uuid4().hex[:10]}"
    inbox = (tmp_path / f"inbox_{db_name}").resolve()
    inbox.mkdir(mode=0o700)
    os.chmod(inbox, 0o700)
    with psycopg.connect(base_uri, autocommit=True) as conn:
        conn.execute(f'CREATE DATABASE "{db_name}"')
    parsed = urlsplit(base_uri)
    url = urlunsplit((parsed.scheme, parsed.netloc, "/" + db_name, parsed.query, parsed.fragment))
    try:
        origin = "https://demo.kairon.test"
        cfg = HostedSettings(url=url, origin=origin, inbox=inbox, environment="test", build="0.1.0")
        migrate(cfg)
        demo_cfg = DemoGuardConfig(demo_auth_enabled=True, access_token=DEMO_TOKEN)
        app = create_hosted_app(cfg, demo_guard_config=demo_cfg)
        with TestClient(app, base_url=origin) as client:
            ready = client.get("/ready")
            assert ready.status_code == 200
            assert ready.json()["mode"] == "HOSTED_TEAM"

            blocked = client.get("/v1/auth/me")
            assert blocked.status_code == 401
            assert blocked.json()["error"]["code"] == "DEMO_AUTH_REQUIRED"

            unlocked = client.post("/v1/demo/unlock", json={"token": DEMO_TOKEN}, headers={"Origin": origin})
            assert unlocked.status_code == 200
            cookie_hdr = unlocked.headers.get("set-cookie", "").lower()
            assert "httponly" in cookie_hdr and "secure" in cookie_hdr

            me = client.get("/v1/auth/me")
            assert me.status_code == 200
            assert me.json()["auth_mode"] == "HOSTED_TEAM"
            assert me.json()["authenticated"] is False
    finally:
        with psycopg.connect(base_uri, autocommit=True) as conn:
            conn.execute(f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)')


# ---------------------------------------------------------------------------
# 5. Standalone Packaging Check
# ---------------------------------------------------------------------------


def test_packaged_hosted_sql_and_synthetic_fixtures_and_wheel_cold_start():
    # Verify hosted.sql via both importlib.resources and Path(__file__).with_name("hosted.sql").
    hosted_sql_res = resources.files("rift_oracle").joinpath("hosted.sql")
    assert hosted_sql_res.is_file()
    sql_text = hosted_sql_res.read_text(encoding="utf-8")
    assert "CREATE SCHEMA IF NOT EXISTS hosted" in sql_text

    hosted_sql_sibling = Path(hosted_store.__file__).with_name("hosted.sql")
    assert hosted_sql_sibling.is_file()
    assert hosted_sql_sibling.read_text(encoding="utf-8") == sql_text

    # Verify all 8 synthetic fixture files (7 .json + 1 .jsonl) are present via importlib.resources.
    fixture_pkg = resources.files("rift_oracle.synthetic_fixtures")
    fixture_names = sorted(
        entry.name
        for entry in fixture_pkg.iterdir()
        if entry.is_file() and (entry.name.endswith(".json") or entry.name.endswith(".jsonl"))
    )
    assert fixture_names == [
        "draft_cohort_v1.json",
        "first_selection_v1.json",
        "later_map_cohorts_v1.json",
        "manifest.json",
        "plan_assessment_v1.json",
        "series_rehearsals_v1.json",
        "timed_replay.jsonl",
        "two_map_v1.json",
    ]
    assert DemoGuard.is_heavy_path("/v1/workspaces/ws-1/maps/1/brief/export") is True
    assert DemoGuard.is_heavy_path("/v1/workspaces/ws-1/agent/ask") is True
    assert DemoGuard.is_heavy_path("/v1/auth/me") is False

    # Verify standalone wheel cold-start script passes cleanly outside repo checkout.
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "check_wheel_cold_start.py")],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"check_wheel_cold_start failed:\n{proc.stdout}\n{proc.stderr}"
    assert '"status": "PASS"' in proc.stdout
