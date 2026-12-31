# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Opt-in multi-tenant HOSTED_TEAM ASGI application layered on the unified Kairon Rift engine."""
from __future__ import annotations

import os
from pathlib import Path
import re
import time
from urllib.parse import urlparse
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
import psycopg
from starlette.concurrency import run_in_threadpool

from .accounts_auth import Attempts
from .app import create_app, error_response, is_free_route
from .auth import StaffAuthenticator, StaffPrincipal
from .demo_guards import resolve_client_ip
from .domain import DomainError
from .hosted_models import (
    HostedEndSessionRequest,
    HostedInviteResponse,
    HostedMembersResponse,
    HostedMemberUpdateRequest,
    HostedMemberView,
    HostedOkResponse,
    HostedRecoverRequest,
    HostedRedeemTicketRequest,
    HostedSessionsResponse,
    HostedTeamInviteRequest,
)
from .hosted_store import (
    HOSTED_COOKIE,
    HOSTED_MODE,
    SESSION_TTL_SECONDS,
    HostedSettings,
    _UNSET,
    authenticate_session,
    check_ready,
    invite_member,
    list_members,
    list_sessions,
    login_password,
    record_audit,
    redeem_invite,
    redeem_recovery,
    request_recovery,
    require_membership_admin,
    switch_team,
    terminate_sessions,
    update_member,
    write_inbox_ticket,
)
from .http_models import AuthStatusResponse
from .playbook_models import EmailLoginRequest, TeamSwitchRequest
from .store import Store

_HASHED_ASSET_RE = re.compile(r"^/assets/[A-Za-z0-9._-]+\.(?:js|css|woff2?|svg|png)$")
_HOSTED_CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "frame-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)
_HTML_NOT_FOUND = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Page not found · Kairon Rift</title><style>
body{margin:0;min-height:100vh;display:grid;place-items:center;padding:24px;background:#010a1d;color:#f8fafc;
font:400 15px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
main{max-width:460px;padding:28px;border-radius:16px;background:#041b42;border:1px solid rgba(56,207,255,.22)}
h1{margin:0 0 10px;font-size:22px;line-height:1.25}p{margin:0 0 18px;color:#b8cbe2}
nav{display:flex;gap:12px;flex-wrap:wrap}a{padding:9px 15px;border-radius:10px;text-decoration:none;font-weight:600}
.p{background:#00aeef;color:#010a1d}.s{border:1px solid rgba(248,250,252,.28);color:#f8fafc}
</style></head><body><main><h1>Page not found</h1>
<p>This Kairon Rift route does not exist. Open the free competitive workspace or read the product tour.</p>
<nav><a class="p" href="/">Open workspace</a><a class="s" href="/overview/">Product tour</a></nav>
</main></body></html>"""


class _HostedStaticFiles(StaticFiles):
    """Serve the Vite pages and assets only, even if the build directory contains stale files."""

    def lookup_path(self, path: str) -> tuple[str, os.stat_result | None]:
        item = Path(path)
        pages = {Path("."), Path("overview"), Path("privacy"), Path("terms")}
        page = item in pages or (item.name == "index.html" and item.parent in pages)
        asset = (
            item.parts and item.parts[0] in {"assets", "brand", "licenses"}
            and not any(part.startswith(".") for part in item.parts)
            and item.suffix in {".js", ".css", ".woff", ".woff2", ".svg", ".png", ".txt"}
        )
        if not (page or asset):
            return "", None
        return super().lookup_path(path)


def _hosted_client_ip(request: Request, cfg: HostedSettings) -> str:
    return resolve_client_ip(request, trust_proxy_proto=cfg.trust_proxy_proto)


def _set_hosted_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=HOSTED_COOKIE,
        value=token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        secure=True,
        samesite="lax",
        path="/",
    )


def _clear_hosted_cookie(response: Response) -> None:
    response.delete_cookie(
        key=HOSTED_COOKIE,
        path="/",
        httponly=True,
        secure=True,
        samesite="lax",
    )


class HostedAuthAuthenticator(StaffAuthenticator):
    """Database-backed HOSTED_TEAM authenticator enforcing strict HTTPS transport and team isolation."""

    def __init__(self, store: Store, cfg: HostedSettings):
        super().__init__(
            mode=HOSTED_MODE,
            session_ttl_seconds=SESSION_TTL_SECONDS,
            cookie_secure=True,
            allowed_hosts=frozenset({cfg.origin_netloc, cfg.origin_host}),
            allowed_origins=frozenset({cfg.origin}),
        )
        self.store = store
        self.cfg = cfg
        self.attempts = Attempts()

    def _effective_scheme(self, request: Request) -> str:
        if self.cfg.trust_proxy_proto:
            forwarded = request.headers.get("x-forwarded-proto", "").split(",", 1)[0].strip().lower()
            if forwarded:
                return forwarded
        return request.url.scheme.lower()

    def check_transport(self, request: Request) -> tuple[bool, str | None]:
        """Enforce strict HTTPS scheme, exact Host == cfg.origin netloc, and exact Origin == cfg.origin."""
        if self._effective_scheme(request) != "https":
            return False, None
        raw_host = request.headers.get("host", "").strip().lower()
        if not raw_host or raw_host != self.cfg.origin_netloc:
            return False, None
        origins = request.headers.getlist("origin")
        if origins and (len(origins) != 1 or origins[0].strip().lower() != self.cfg.origin):
            return False, None
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            if not origins:
                return False, None
            referers = request.headers.getlist("referer")
            if referers:
                try:
                    ref = urlparse(referers[0].strip())
                except ValueError:
                    return False, None
                if len(referers) != 1 or ref.scheme != "https" or ref.netloc.lower() != self.cfg.origin_netloc:
                    return False, None
        return True, self.cfg.origin if origins else None

    def authenticate_request(self, request: Request) -> StaffPrincipal | None:
        cookie_value = request.cookies.get(HOSTED_COOKIE)
        if not cookie_value:
            return None
        with self.store.connect() as db:
            return authenticate_session(db, cookie_value)

    def status_payload(self, principal: StaffPrincipal | None) -> dict[str, object]:
        base = super().status_payload(principal)
        return {
            **base,
            "user_id": principal.user_id if principal else None,
            "email": principal.email if principal else None,
            "memberships": [{"team_id": team, "role": role} for team, role in principal.memberships] if principal else [],
            "grants": list(principal.grants) if principal else [],
            "google_oidc_enabled": False,
            "email_registration_enabled": False,
        }

    def login_route(self, body: EmailLoginRequest, request: Request, response: Response) -> dict[str, object]:
        client_ip = _hosted_client_ip(request, self.cfg)
        with self.store.connect() as db:
            with db.transaction():
                principal, raw_session = login_password(
                    db,
                    self.cfg,
                    email=body.email,
                    password=body.password,
                    client_ip=client_ip,
                    attempts=self.attempts,
                )
        _set_hosted_cookie(response, raw_session)
        request.state.staff_principal = principal
        return self.status_payload(principal)

    def team_switch_route(self, body: TeamSwitchRequest, request: Request, response: Response) -> dict[str, object]:
        principal = self.require_principal(request)
        if not principal.session_id:
            raise DomainError("UNAUTHENTICATED", "No active hosted session found.", 401)
        with self.store.connect() as db:
            with db.transaction():
                updated = switch_team(db, principal.session_id, principal.actor_id, body.team_id)
        request.state.staff_principal = updated
        return self.status_payload(updated)

    def logout_route(self, request: Request, response: Response) -> dict[str, object]:
        principal = self.authenticate_request(request)
        if principal and principal.session_id:
            with self.store.connect() as db:
                with db.transaction():
                    terminate_sessions(db, principal.actor_id, principal.session_id)
        _clear_hosted_cookie(response)
        return self.status_payload(None)


def create_hosted_app(
    cfg: HostedSettings,
    *,
    serve_static_dir: Path | None = None,
    robots_disallow: bool | None = None,
    **kwargs,
) -> FastAPI:
    """Create the unified Kairon Rift FastAPI app configured in opt-in HOSTED_TEAM mode."""
    store = Store(cfg.url, catalog_path=kwargs.get("catalog_path")) if "catalog_path" in kwargs else Store(cfg.url)
    authenticator = HostedAuthAuthenticator(store, cfg)
    app = create_app(cfg.url, staff_auth=authenticator, **kwargs)
    app.state.hosted_settings = cfg

    if robots_disallow is None:
        robots_disallow = os.environ.get("RIFT_ROBOTS_DISALLOW", "").strip().lower() in {"1", "true", "yes"}

    @app.api_route("/robots.txt", methods=["GET", "HEAD"], include_in_schema=False)
    def robots():
        if robots_disallow:
            return PlainTextResponse("User-agent: *\nDisallow: /\n")
        return PlainTextResponse("User-agent: *\nAllow: /overview/\nAllow: /privacy/\nAllow: /terms/\nDisallow: /v1/\n")

    @app.api_route("/riot.txt", methods=["GET", "HEAD"], include_in_schema=False)
    def riot_site_verification():
        # Only a temporary, operator-supplied public challenge may be served.
        # Explicit 404 also prevents an old static file from resurfacing.
        proof = os.environ.get("KAIRON_RIOT_SITE_VERIFICATION", "")
        if (not re.fullmatch(r"[A-Za-z0-9_.=-]{1,256}", proof)
                or "rgapi-" in proof.casefold()):
            return PlainTextResponse("", status_code=404)
        return PlainTextResponse(proof)

    @app.get("/ready")
    def hosted_ready():
        with app.state.store.connect() as db:
            info = check_ready(db, cfg)
        return {
            "release": info["release"],
            "schema": info["schema"],
            "environment": info["environment"],
            "mode": HOSTED_MODE,
        }

    @app.post("/v1/auth/accept", response_model=AuthStatusResponse)
    def hosted_accept(body: HostedRedeemTicketRequest, request: Request, response: Response):
        client_ip = _hosted_client_ip(request, cfg)
        attempt_key = (client_ip, None, "accept")
        reservation = authenticator.attempts.reserve(attempt_key)
        with app.state.store.connect() as db:
            with db.transaction():
                principal, raw_session = redeem_invite(
                    db,
                    cfg,
                    ticket_token=body.ticket,
                    password=body.password,
                    display_name=body.display_name,
                )
        authenticator.attempts.success(attempt_key, reservation)
        _set_hosted_cookie(response, raw_session)
        request.state.staff_principal = principal
        return authenticator.status_payload(principal)

    @app.post("/v1/auth/recover", response_model=HostedOkResponse)
    def hosted_recover(body: HostedRecoverRequest, request: Request):
        client_ip = _hosted_client_ip(request, cfg)
        authenticator.attempts.reserve((client_ip, body.email.strip().lower(), "recover"))
        inbox_payload = None
        with app.state.store.connect() as db:
            with db.transaction():
                inbox_payload = request_recovery(db, cfg, email=body.email)
        if inbox_payload is not None:
            write_inbox_ticket(cfg.inbox, inbox_payload["ticket_id"], inbox_payload)
        return HostedOkResponse(ok=True)

    @app.post("/v1/auth/reset", response_model=AuthStatusResponse)
    def hosted_reset(body: HostedRedeemTicketRequest, request: Request, response: Response):
        client_ip = _hosted_client_ip(request, cfg)
        attempt_key = (client_ip, None, "reset")
        reservation = authenticator.attempts.reserve(attempt_key)
        with app.state.store.connect() as db:
            with db.transaction():
                principal, raw_session = redeem_recovery(
                    db,
                    cfg,
                    ticket_token=body.ticket,
                    password=body.password,
                )
        authenticator.attempts.success(attempt_key, reservation)
        _set_hosted_cookie(response, raw_session)
        request.state.staff_principal = principal
        return authenticator.status_payload(principal)

    @app.get("/v1/auth/sessions", response_model=HostedSessionsResponse)
    def hosted_list_sessions(request: Request):
        principal = authenticator.require_principal(request)
        with app.state.store.connect() as db:
            sessions = list_sessions(db, principal.actor_id, current_session_id=principal.session_id)
        return HostedSessionsResponse(sessions=sessions)

    @app.post("/v1/auth/end", response_model=HostedOkResponse)
    def hosted_end_session(body: HostedEndSessionRequest, request: Request, response: Response):
        principal = authenticator.require_principal(request)
        target_sid = None if body.all_sessions or body.session_id is None else body.session_id
        with app.state.store.connect() as db:
            with db.transaction():
                terminate_sessions(db, principal.actor_id, target_sid)
        if target_sid is None or target_sid == principal.session_id:
            _clear_hosted_cookie(response)
        return HostedOkResponse(ok=True)

    @app.get("/v1/team/members", response_model=HostedMembersResponse)
    def hosted_list_members(request: Request):
        principal = authenticator.require_principal(request)
        require_membership_admin(principal)
        assert principal.team_id is not None
        with app.state.store.connect() as db:
            members = list_members(db, principal.team_id)
        return HostedMembersResponse(team_id=principal.team_id, members=members)

    @app.post("/v1/team/invites", response_model=HostedInviteResponse, status_code=201)
    def hosted_create_invite(body: HostedTeamInviteRequest, request: Request):
        principal = authenticator.require_principal(request)
        require_membership_admin(principal)
        assert principal.team_id is not None
        with app.state.store.connect() as db:
            with db.transaction():
                view, inbox_payload = invite_member(
                    db,
                    cfg,
                    principal.team_id,
                    principal.actor_id,
                    body.email,
                    body.role,
                    body.grants,
                )
        write_inbox_ticket(cfg.inbox, inbox_payload["ticket_id"], inbox_payload)
        return view

    @app.patch("/v1/team/members/{member_id}", response_model=HostedMemberView)
    def hosted_patch_member(member_id: str, body: HostedMemberUpdateRequest, request: Request):
        principal = authenticator.require_principal(request)
        require_membership_admin(principal)
        assert principal.team_id is not None
        role_arg = body.role if "role" in body.model_fields_set else _UNSET
        grants_arg = body.grants if "grants" in body.model_fields_set else _UNSET
        status_arg = body.status if "status" in body.model_fields_set else _UNSET
        with app.state.store.connect() as db:
            with db.transaction():
                return update_member(
                    db,
                    principal.team_id,
                    member_id,
                    body.expected_revision,
                    role=role_arg,
                    grants=grants_arg,
                    status=status_arg,
                    actor_id=principal.actor_id,
                )

    def _check_hosted_ready() -> None:
        with app.state.store.connect() as db:
            check_ready(db, cfg)

    def _audit_http_request(
        *,
        actor: str | None,
        team_id: str | None,
        request_id: str,
        method: str,
        path: str,
        status: int,
    ) -> None:
        try:
            with app.state.store.connect() as db:
                with db.transaction():
                    record_audit(
                        db,
                        "http.request",
                        actor=actor,
                        team_id=team_id,
                        request_id=request_id,
                        method=method,
                        path=path,
                        status=status,
                    )
        except psycopg.Error:
            pass

    @app.middleware("http")
    async def hosted_security_and_audit(request: Request, call_next):
        started = time.perf_counter()
        request_id = "req-" + uuid4().hex
        path = request.url.path
        release_ok = True

        transport_ok, _ = authenticator.check_transport(request)
        needs_db_ready = path.startswith("/v1/") and not (
            request.method == "GET" and path.startswith("/v1/catalog/images/")
        )
        if transport_ok and needs_db_ready:
            try:
                await run_in_threadpool(_check_hosted_ready)
            except DomainError as exc:
                release_ok = False
                response = error_response(exc.code, exc.message, exc.status, exc.recovery_hint)
            except psycopg.Error:
                release_ok = False
                response = error_response(
                    "UNAVAILABLE",
                    "Hosted database is unavailable.",
                    503,
                    "Verify database connectivity and hosted.release readiness.",
                )
            else:
                response = await call_next(request)
        else:
            response = await call_next(request)

        if (
            serve_static_dir is not None
            and request.method == "GET"
            and response.status_code == 404
            and not path.startswith(("/v1/", "/assets/"))
            and path != "/riot.txt"
            and "text/html" in request.headers.get("accept", "")
        ):
            response = HTMLResponse(_HTML_NOT_FOUND, status_code=404)

        duration_ms = (time.perf_counter() - started) * 1000.0
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Content-Security-Policy"] = _HOSTED_CSP
        if robots_disallow and path != "/riot.txt":
            response.headers["X-Robots-Tag"] = "noindex, nofollow"
        response.headers["X-Request-ID"] = request_id
        response.headers["Server-Timing"] = f"app;dur={duration_ms:.2f}"
        if (
            request.method in ("GET", "HEAD")
            and response.status_code == 200
            and _HASHED_ASSET_RE.fullmatch(path) is not None
        ):
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        else:
            is_immutable_portrait = (
                path.startswith("/v1/catalog/images/")
                and response.status_code == 200
                and "immutable" in response.headers.get("cache-control", "")
            )
            if not is_immutable_portrait:
                response.headers["Cache-Control"] = "no-store"

        # GET and HEAD must never write to PostgreSQL, even for signed-in readers.
        # Keep sign-in attempts and team commands in the audit, excluding guest
        # preparation, rate limits and anonymous probes.
        # These two staff reads carry structured inputs too large for the URL.
        if request.method == "POST" and path in {
            "/v1/research/draft-range/compare", "/v1/research/h06/validate-export",
        }:
            return response
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return response

        guest = getattr(request.state, "free_tier_guest", None)
        if guest is None and authenticator.public_free_tier_enabled:
            guest = is_free_route(request.method, path)
        principal = getattr(request.state, "staff_principal", None)
        is_rate_limited = response.status_code == 429
        is_anon_probe = (
            principal is None
            and not path.startswith("/v1/auth/")
            and response.status_code in (401, 404, 405)
        )
        if release_ok and path.startswith("/v1/") and not guest and not is_rate_limited and not is_anon_probe:
            await run_in_threadpool(
                _audit_http_request,
                actor=principal.actor_id if principal else None,
                team_id=principal.team_id if principal else None,
                request_id=request_id,
                method=request.method,
                path=path,
                status=response.status_code,
            )

        return response

    if serve_static_dir is not None and (serve_static_dir / "index.html").is_file():
        app.mount("/", _HostedStaticFiles(directory=serve_static_dir, html=True), name="hosted-client")

    return app


def create_hosted_app_from_env() -> FastAPI:
    """ASGI factory entrypoint for uvicorn (--factory rift_oracle.hosted:create_hosted_app_from_env)."""
    cfg = HostedSettings.from_env()
    kwargs: dict[str, object] = {}
    env_paths = (
        ("RIFT_KB_DB_PATH", "kb_db_path"),
        ("RIFT_SCOUTING_DB_PATH", "scouting_db_path"),
        ("RIFT_M02_FROZEN_DIR", "m02_frozen_dir"),
        ("RIFT_MONITOR_SOURCE_ROOT", "monitor_source_root"),
        ("RIFT_OPS_STATE_DIR", "ops_state_dir"),
        ("RIFT_CATALOG_PATH", "catalog_path"),
        ("RIFT_RIOT_CATALOG_PATH", "catalog_path"),
    )
    for env_key, kw_name in env_paths:
        raw = os.environ.get(env_key, "").strip()
        if raw:
            kwargs[kw_name] = Path(raw)

    static_dir: Path | None = None
    if os.environ.get("RIFT_API_ONLY", "").strip().lower() not in ("1", "true", "yes"):
        candidates = []
        custom_static = os.environ.get("RIFT_STATIC_DIR", "").strip()
        if custom_static:
            candidates.append(Path(custom_static))
        candidates.append(Path("/app/frontend/dist"))
        candidates.append(Path(__file__).resolve().parents[2] / "frontend/dist")
        for candidate in candidates:
            if (candidate / "index.html").is_file():
                static_dir = candidate
                break

    return create_hosted_app(cfg, serve_static_dir=static_dir, **kwargs)
