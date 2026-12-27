# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Regression tests for WF-162 pre-release security & resilience hardening (H-1..H-4, M-1..M-4)."""
from __future__ import annotations

import logging
import socket
import time
from urllib.request import Request

from fastapi.testclient import TestClient
import psycopg
import pytest

from rift_oracle.adapters.riot_catalog import refresh_catalog
from rift_oracle.app import create_app
from rift_oracle.demo_guards import DemoGuardConfig
from rift_oracle.hosted import create_hosted_app
from rift_oracle.hosted_store import migrate
from rift_oracle.llm_rephraser import _TRANSPORT, _read_response, _resolve_pinned_ip
from tests.backend.test_pr5_hosted_service import _client, _isolated_hosted_db
from tests.catalog.test_riot_catalog import PublicFiles


def test_h1_audit_ignores_anon_probes_and_429_and_portraits_skip_db(postgres, tmp_path, monkeypatch):
    catalog = tmp_path / "catalog.sqlite"
    refresh_catalog(catalog, fetch=PublicFiles())
    static_dir = tmp_path / "dist"
    (static_dir / "assets").mkdir(parents=True)
    (static_dir / "index.html").write_text("<!doctype html><html><body>OK</body></html>", encoding="utf-8")
    (static_dir / "assets" / "index-TestHash123.js").write_text("console.log('ok');", encoding="utf-8")

    with _isolated_hosted_db(postgres.get_uri(), tmp_path) as cfg:
        migrate(cfg)
        limits = DemoGuardConfig(rate_limit_enabled=True, rate_limit_rpm=2, rate_limit_heavy_rpm=1)
        app = create_hosted_app(
            cfg,
            serve_static_dir=static_dir,
            catalog_path=catalog,
            public_free_tier=True,
            demo_guard_config=limits,
        )
        with psycopg.connect(cfg.url) as db:
            before_audit = db.execute("SELECT COUNT(*) FROM hosted.audit").fetchone()[0]

        with _client(app) as client:
            # 1. Portrait image skips hosted.release DB check completely.
            queries: list[str] = []
            orig_exec = psycopg.Connection.execute

            def spy_exec(conn, sql, *args, **kwargs):
                queries.append(" ".join(str(sql).lower().split()))
                return orig_exec(conn, sql, *args, **kwargs)

            with monkeypatch.context() as mp:
                mp.setattr(psycopg.Connection, "execute", spy_exec)
                img = client.get("/v1/catalog/images/90.10.1/en_US/Copper.png")
                assert img.status_code == 200
                assert "immutable" in img.headers.get("cache-control", "")
            assert queries == []

            # 2. Anonymous 401 probes and subsequent 429 bursts do NOT bloat hosted.audit.
            r1 = client.get("/v1/workspaces")
            assert r1.status_code == 401
            r2 = client.get("/v1/nonexistent-probe")
            assert r2.status_code == 429

        with psycopg.connect(cfg.url) as db:
            after_audit = db.execute("SELECT COUNT(*) FROM hosted.audit").fetchone()[0]
            assert after_audit == before_audit

        # 3. Failed /v1/auth/login attempts STILL record an audit event.
        app_unthrottled = create_hosted_app(cfg, serve_static_dir=static_dir, public_free_tier=True)
        with _client(app_unthrottled) as client:
            bad_login = client.post(
                "/v1/auth/login",
                json={"email": "nobody@example.test", "password": "NotThePassword12345"},
            )
            assert bad_login.status_code == 401
        with psycopg.connect(cfg.url) as db:
            post_login_audit = db.execute("SELECT COUNT(*) FROM hosted.audit").fetchone()[0]
            assert post_login_audit > after_audit


def test_h3_h4_m4_csp_immutable_assets_minimal_health_rate_limit_and_html_404(postgres, tmp_path):
    static_dir = tmp_path / "dist"
    (static_dir / "assets").mkdir(parents=True)
    (static_dir / "index.html").write_text("<!doctype html><html><body>App</body></html>", encoding="utf-8")
    (static_dir / "assets" / "index-AbCd1234.js").write_text("export {};", encoding="utf-8")

    with _isolated_hosted_db(postgres.get_uri(), tmp_path) as cfg:
        migrate(cfg)
        limits = DemoGuardConfig(rate_limit_enabled=True, rate_limit_rpm=2, rate_limit_heavy_rpm=2)
        app = create_hosted_app(
            cfg,
            serve_static_dir=static_dir,
            public_free_tier=True,
            demo_guard_config=limits,
        )
        with _client(app) as client:
            # Index HTML has strict CSP + no-store.
            root = client.get("/")
            assert root.status_code == 200
            assert root.headers.get("cache-control") == "no-store"
            csp = root.headers.get("content-security-policy", "")
            for directive in ("default-src 'self'", "script-src 'self'", "frame-ancestors 'none'", "object-src 'none'"):
                assert directive in csp

            # Hashed Vite assets receive long-term immutable caching.
            asset = client.get("/assets/index-AbCd1234.js")
            assert asset.status_code == 200
            assert asset.headers.get("cache-control") == "public, max-age=31536000, immutable"

            # Browser 404 renders friendly HTML page; non-HTML and /riot.txt preserve JSON / plain 404.
            html_404 = client.get("/missing-page", headers={"Accept": "text/html,application/xhtml+xml"})
            assert html_404.status_code == 404
            assert "text/html" in html_404.headers.get("content-type", "")
            assert "Page not found" in html_404.text and 'href="/overview/"' in html_404.text
            assert html_404.headers.get("cache-control") == "no-store"

            json_404 = client.get("/missing-page", headers={"Accept": "application/json"})
            assert json_404.status_code == 404
            assert "application/json" in json_404.headers.get("content-type", "")

            riot_404 = client.get("/riot.txt", headers={"Accept": "text/html"})
            assert riot_404.status_code == 404
            assert "text/plain" in riot_404.headers.get("content-type", "")

            # Minimal hosted /health + rate-limiting on /health and /ready.
            h1 = client.get("/health")
            assert h1.status_code == 200
            assert h1.json() == {"status": "ok"}
            r1 = client.get("/ready")
            assert r1.status_code == 200
            h2 = client.get("/health")
            assert h2.status_code == 429
            assert h2.json()["error"]["code"] == "RATE_LIMITED"


def test_h3_unhandled_500_returns_sanitized_json_and_logs(postgres, caplog):
    app = create_app(postgres.get_uri())

    @app.get("/v1/_boom-test")
    def boom():
        raise RuntimeError("sensitive-internal-secret-999")

    with caplog.at_level(logging.ERROR, logger="rift_oracle"):
        with TestClient(app, base_url="http://127.0.0.1", raise_server_exceptions=False) as client:
            resp = client.get("/v1/_boom-test")
    assert resp.status_code == 500
    body = resp.json()
    assert body["error"]["code"] == "INTERNAL_ERROR"
    assert "sensitive-internal-secret-999" not in resp.text
    assert any("Unhandled exception" in rec.getMessage() for rec in caplog.records)


def test_m3_llm_rephraser_bounded_pool_and_dns_pinning(monkeypatch):
    assert _TRANSPORT._max_workers == 4

    for bad_ip in ("169.254.169.254", "127.0.0.1", "10.0.0.8", "fc00::1"):
        monkeypatch.setattr(
            socket,
            "getaddrinfo",
            lambda host, port, type=0, _ip=bad_ip: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (_ip, port))],
        )
        req = Request("https://rebind.example/v1/chat/completions", data=b"{}")
        with pytest.raises(ValueError, match="non-public"):
            _read_response(req, time.monotonic() + 2.0, allow_local=False)
