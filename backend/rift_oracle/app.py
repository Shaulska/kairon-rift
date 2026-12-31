# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""FastAPI application for local loopback rehearsal and opt-in shared staff workspaces."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime
import json
import logging
import os
import re
from pathlib import Path
import sqlite3
from typing import Literal
from uuid import uuid4

from anyio import from_thread
from fastapi import Body, FastAPI, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
import psycopg
from rift_contracts.models import DecisionContext, ModelResult
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import MutableHeaders
from starlette.requests import ClientDisconnect
from starlette.types import Message, Receive, Scope, Send

from .series_backup import change_series, practice_series, saved_series, series_history
from .adapters.grid.coaching import CoachingScenario
from .adapters.grid.series_state import SeriesStateObserver
from .adapters.riot_catalog import DEFAULT_CACHE
from .auth import (
    SESSION_COOKIE_NAME,
    StaffAuthenticator,
    require_operation,
)
from .accounts_auth import AccountsAuthenticator, STATE_COOKIE, resolve_accounts
from .playbook_store import PlaybookStore
from .playbook_models import (
    BlueprintListResponse, BlueprintVersion, CreateBlueprintRequest, EmailLoginRequest, EmailRegisterRequest,
    ForkBlueprintRequest, OidcStartResponse, PlaybookBlueprintView, PublishBlueprintRequest,
    SendToWorkspaceRequest, TeamSwitchRequest, UpdateBlueprintRequest,
)
from .brief_service import BriefAudience, BriefFormat, export_dual_brief
from .catalog_routes import catalog_routes
from . import clash_sync
from .clash_sync_models import (
    RiotClashSyncStatusResponse, RiotClashLinksResponse, RiotClashLinkSyncRequest,
    RiotClashLinkView, RiotClashDeleteResponse,
)
from .clash_models import ClashPoolEvaluateRequest, ClashPoolEvaluateResponse
from .clash_prep import evaluate_clash_pool
from .copilot_models import (
    MAX_AUDIO, BriefProjectionRequest, BriefProjectionResponse, CopilotChatRequest, CopilotChatResponse, CopilotStatusResponse,
    CopilotTestRequest, CopilotTestResponse, CopilotTranscribeRequest, CopilotTranscribeResponse,
)
from .copilot_llm import provider_status
from .copilot_service import CopilotService
from .demo_guards import (
    DEMO_GATE_EXEMPT_PATHS,
    DemoGuard,
    DemoGuardConfig,
    DemoStatusResponse,
    DemoUnlockRequest,
)
from .domain import DomainError, require_resource
from .llm_rephraser import resolve_rephraser
from .draft_forge_models import (
    DraftForgeEvaluateRequest, DraftForgeEvaluateResponse, RosterComfortOverrideRequest,
    RosterComfortOverrides, RosterComfortOverrideView,
)
from .draft_forge import evaluate_forge
from .draft_forge_store import DraftForgeStore
from .draft_range import DraftRangeService, MODEL_ID, MODEL_PATCH_DOMAIN
from .patch_regimes import evaluate_model_regime_status
from .fixture import FIXTURE, disclosed_events
from .http_models import (
    ActivatePlanRequest,
    AgentAnswerResponse,
    AgentAskRequest,
    AssessPlanRequest,
    AuthSessionRequest,
    AuthStatusResponse,
    CoachResponseRequest,
    ExecutionObservationRequest,
    ConfirmLineupRequest,
    CreateWorkspaceRequest,
    DelayedSeriesView,
    DraftActionRequest,
    DraftLockRequest,
    PracticePreview, PracticeCopyRequest,
    DraftRangeResponse,
    DualBriefExportResponse,
    FixtureMetadata,
    IssueBriefRequest,
    MapNoteRequest,
    MonitorWindowDetailResponse,
    NextMapRequest,
    OpsHealthResponse,
    PatchMapLineupRequest,
    PatchRegimesResponse,
    PlanMonitorResponse,
    RecordMapResultRequest,
    ReplayCommandRequest,
    ReviewAdaptRequest,
    RevokeBriefRequest,
    RoleTaskBatchRequest,
    RoleTaskRequest,
    ScoutingProfileResponse,
    ScoutingTeamsResponse,
    WorkspaceCommand,
    WorkspaceSnapshot,
    PracticeSeriesListResponse, SavedSeriesListResponse,
    SeriesHistory,
    SendToWorkspaceResponse,
)
from .export_models import WorkspaceExportRequest, WorkspaceExportResponse
from .export_service import export_brief
from .research_lab import research_runs
from .h06_cases import GUARDRAIL_COUNTERS, RUBRIC_DIMENSIONS, rehearsal_packets, score_blind_review
from .research_lab_models import (
    H06PacketsResponse, H06Submission, H06ValidationResponse, ResearchComparison, ResearchPrefixRequest,
    ResearchRunsResponse, ResearchWorkspaceRequest,
)
from .kb_models import (
    Cohort, KbChampionRelationsResponse, KbChampionsResponse, KbMatchupsQuery,
    KbMatchupsResponse, KbQuery, KbStatusResponse,
)
from .scrim_models import (
    ScrimCsvImportRequest, ScrimCsvImportResponse, ScrimDeleteResponse,
    ScrimImportRequest, ScrimListResponse, ScrimMetadata, ScrimQuery,
)
from .soloq_models import SoloqQuery, SoloqSignalsResponse
from .scrim_store import ScrimStore
from .kb_service import KbService
from .ops_runner import ModelRegistryService, OpsRunner, PatchAnalyzer, default_unconfigured_ops_health
from .plan_monitor import PlanMonitorService
from .retrospective import observer_routes
from .scouting import ScoutingService
from .stage01_model import Stage01Scorer
from .store import Store
from .strategic_agent import LanguageRephraser, StrategicAgentService
from .timed_replay import ReplayObserver

_COMMAND_BYTES = 131072
_CSV_IMPORT_BYTES = 589824
LOGGER = logging.getLogger("rift_oracle")
_PUBLIC_AUTH_PATHS = frozenset({
    "/v1/auth/me", "/v1/auth/session", "/v1/auth/logout", "/v1/auth/register", "/v1/auth/login",
    "/v1/auth/accept", "/v1/auth/reset", "/v1/auth/recover",
    "/v1/auth/oidc/google/start", "/v1/auth/oidc/google/callback",
}) | DEMO_GATE_EXEMPT_PATHS
# Token sessions, self-registration and Google OIDC belong to other profiles.
_HOSTED_PUBLIC_AUTH = {
    "GET": {"/v1/auth/me", "/v1/demo/status"},
    "POST": {
        "/v1/auth/login", "/v1/auth/logout", "/v1/auth/accept", "/v1/auth/reset",
        "/v1/auth/recover", "/v1/demo/unlock", "/v1/demo/lock",
    },
}


def is_free_route(method: str, path: str) -> bool:
    if method == "POST":
        return path in {"/v1/draft-forge/evaluate", "/v1/clash/pool-evaluate"}
    return method == "GET" and (
        path in {"/v1/clash/riot-sync/status", "/v1/catalog/champions", "/v1/catalog/patch-evidence", "/v1/kb/status",
                 "/v1/catalog/patch-diff", "/v1/catalog/tactical-ruleset",
                 "/v1/kb/champions", "/v1/kb/matchups", "/v1/patch-regimes"}
        or re.fullmatch(r"/v1/catalog/champions/[^/]+/kit", path) is not None
        or re.fullmatch(r"/v1/catalog/images/[^/]+/[^/]+/[^/]+", path) is not None
        or re.fullmatch(r"/v1/kb/champions/[^/]+/relations", path) is not None
    )


def _requests_team_context(payload) -> bool:
    # Reject private bindings before OpponentFrame cross-field validation can return 422.
    if not isinstance(payload, dict):
        return False
    if payload.get("pool_workspace_id") is not None:
        return True
    for field in ("opponent_frame", "opponent"):
        frame = payload.get(field)
        if isinstance(frame, dict) and (
            frame.get("mode") == "WORKSPACE_SCOUTING"
            or frame.get("workspace_id") is not None
            or frame.get("scouting_team_id") is not None
        ):
            return True
    return False


def error_response(
    code: str,
    message: str,
    status: int,
    recovery_hint: str = "Refresh the workspace and retry the intended action.",
) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={
            "error": {
                "code": code,
                "message": message,
                "request_id": "request-" + uuid4().hex,
                "context_ref": None,
                "recovery_hint": recovery_hint,
                "retryable": status in (409, 429, 503),
            }
        },
    )


def _body_limit(path: str) -> int:
    if path == "/v1/copilot/transcribe":
        return MAX_AUDIO * 4 // 3 + 4096
    return _CSV_IMPORT_BYTES if path == "/v1/scrims/import-csv" else _COMMAND_BYTES


class CoachingApp(FastAPI):
    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # Wrap the framework's error middleware as well as the transport/auth guard.
        path = scope.get("path", "")
        is_no_store_route = (path + "/").startswith("/v1/")
        if scope["type"] != "http" or not is_no_store_route:
            return await super().__call__(scope, receive, send)

        async def send_response(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                if not (
                    path.startswith("/v1/catalog/images/")
                    and message["status"] == 200
                    and "immutable" in headers.get("cache-control", "")
                ):
                    headers["Cache-Control"] = "no-store"
            await send(message)

        if scope.get("method") in ("POST", "PUT", "PATCH"):
            # Bound chunked requests before Starlette buffers the JSON command.
            remaining = _body_limit(path)

            async def bounded_receive() -> Message:
                nonlocal remaining
                message = await receive()
                remaining -= len(message.get("body", b""))
                if remaining < 0:
                    raise DomainError("INVALID_SCHEMA", "The local command exceeds the supported size.")
                return message

            return await super().__call__(scope, bounded_receive, send_response)
        await super().__call__(scope, receive, send_response)


def create_app(
    database_url: str | None = None,
    *,
    catalog_path: Path = DEFAULT_CACHE,
    scenario: CoachingScenario | None = None,
    unavailable_reason: str = "Start with --source-coaching to load the verified local scenario.",
    delayed_series: SeriesStateObserver | None = None,
    replay_observer: ReplayObserver | None = None,
    stage01_scorer: Stage01Scorer | None = None,
    kb_db_path: Path | None = None,
    kb_service: KbService | None = None,
    scouting_db_path: Path | None = None,
    scouting_service: ScoutingService | None = None,
    m02_frozen_dir: Path | None = None,
    draft_range_service: DraftRangeService | None = None,
    plan_monitor_service: PlanMonitorService | None = None,
    monitor_source_root: Path | None = None,
    strategic_agent_service: StrategicAgentService | None = None,
    language_rephraser: LanguageRephraser | None = None,
    ops_state_dir: Path | None = None,
    ops_runner: OpsRunner | None = None,
    accounts_auth: dict | None = None,
    staff_auth: StaffAuthenticator | dict | Path | None = None,
    demo_guard_config: DemoGuardConfig | None = None,
    public_free_tier: bool | None = None,
    enable_api_docs: bool | None = None,
) -> FastAPI:
    demo_guard = DemoGuard(
        demo_guard_config if demo_guard_config is not None else DemoGuardConfig.from_env()
    )
    url = database_url or os.environ.get("RIFT_DATABASE_URL")
    if not url:
        raise RuntimeError("RIFT_DATABASE_URL is required. Start the documented local PostgreSQL workflow.")
    scouting = scouting_service if scouting_service is not None else ScoutingService(scouting_db_path)
    store = Store(url, scouting=scouting, catalog_path=catalog_path)
    authenticator = resolve_accounts(store, staff_auth, accounts_auth)
    if authenticator.mode == "HOSTED_TEAM" and (
        scouting.source_mode == "LOCAL_GRID_ARCHIVE" or m02_frozen_dir is not None
        or getattr(draft_range_service, "_has_frozen_weights", False)
        or getattr(getattr(draft_range_service, "_scouting", None), "source_mode", None) == "LOCAL_GRID_ARCHIVE"
        or getattr(plan_monitor_service, "source_mode", None) == "LOCAL_GRID_ARCHIVE"
        or monitor_source_root is not None or scenario is not None
    ):
        raise ValueError("Private GRID archives and frozen bundles require local judge mode.")
    if public_free_tier is None:
        public_free_tier = os.getenv("RIFT_PUBLIC_FREE_TIER", "").strip().lower() in {"1", "true", "yes"}
    authenticator.public_free_tier_enabled = public_free_tier
    books = PlaybookStore(store)
    series_observer = delayed_series if delayed_series is not None else SeriesStateObserver()

    playback = replay_observer or ReplayObserver()
    scorer = stage01_scorer or Stage01Scorer()
    draft_range = (
        draft_range_service
        if draft_range_service is not None
        else DraftRangeService(scouting, frozen_dir=m02_frozen_dir, catalog_path=catalog_path)
    )
    plan_monitor = (
        plan_monitor_service
        if plan_monitor_service is not None
        else PlanMonitorService(source_root=monitor_source_root)
    )
    strategic_agent = (
        strategic_agent_service
        if strategic_agent_service is not None
        else StrategicAgentService(
            scouting=scouting,
            draft_range=draft_range,
            plan_monitor=plan_monitor,
            rephraser=resolve_rephraser(language_rephraser),
        )
    )
    resolved_ops_dir = ops_state_dir
    if resolved_ops_dir is None and ops_runner is None:
        env_ops_dir = os.environ.get("RIFT_OPS_STATE_DIR", "").strip()
        if env_ops_dir:
            resolved_ops_dir = Path(env_ops_dir)
    active_ops_runner = ops_runner if ops_runner is not None else (
        OpsRunner(resolved_ops_dir, read_only=True) if resolved_ops_dir is not None else None
    )

    async def prune_expired_links():
        # Also sweep idle teams after sync is disabled. Reads enforce the cutoff independently.
        while True:
            await asyncio.sleep(60)
            with suppress(psycopg.Error):
                await run_in_threadpool(clash_sync.prune, store)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if authenticator.mode != "HOSTED_TEAM":
            store.initialize()
            with store.connect() as db:
                db.execute(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))
        if isinstance(authenticator, AccountsAuthenticator):
            authenticator.initialize()
        sweeper = asyncio.create_task(prune_expired_links())
        poller = asyncio.create_task(series_observer.poll()) if series_observer.configured else None
        try:
            yield
        finally:
            sweeper.cancel()
            with suppress(asyncio.CancelledError):
                await sweeper
            playback.close()
            draft_range.close()
            scouting.close()
            if poller is not None:
                poller.cancel()
                with suppress(asyncio.CancelledError):
                    await poller

    docs_enabled = authenticator.mode != "HOSTED_TEAM" if enable_api_docs is None else bool(enable_api_docs)
    app = CoachingApp(
        title="Kairon Rift — synthetic local workflow", version="0.1.0", lifespan=lifespan,
        docs_url="/docs" if docs_enabled else None,
        redoc_url="/redoc" if docs_enabled else None,
        openapi_url="/openapi.json" if docs_enabled else None,
    )
    app.state.store = store
    app.state.scouting = scouting
    app.state.draft_range = draft_range
    app.state.plan_monitor = plan_monitor
    app.state.strategic_agent = strategic_agent
    app.state.ops_runner = active_ops_runner
    app.state.staff_auth = authenticator
    app.state.demo_guard = demo_guard
    app.include_router(catalog_routes(catalog_path))
    app.include_router(playback.routes(authenticator))
    app.include_router(observer_routes(store, scenario, unavailable_reason, authenticator=authenticator))

    @app.get("/v1/demo/status", response_model=DemoStatusResponse)
    def demo_status(request: Request):
        return demo_guard.status_payload(request)

    @app.post("/v1/demo/unlock", response_model=DemoStatusResponse)
    def demo_unlock(body: DemoUnlockRequest, request: Request, response: Response):
        return demo_guard.unlock(
            request,
            response,
            body,
            force_secure_cookie=authenticator.cookie_secure,
        )

    @app.post("/v1/demo/lock", response_model=DemoStatusResponse)
    def demo_lock(request: Request, response: Response):
        return demo_guard.lock(
            request,
            response,
            force_secure_cookie=authenticator.cookie_secure,
        )

    @app.get("/v1/auth/me", response_model=AuthStatusResponse)
    def auth_me(request: Request):
        principal = authenticator.authenticate_request(request)
        request.state.free_tier_guest = public_free_tier and principal is None
        status = authenticator.status_payload(principal)
        if request.state.free_tier_guest:
            status["flyquest_jayce"] = public_sample
        return status

    @app.post("/v1/auth/session", response_model=AuthStatusResponse)
    def auth_session(body: AuthSessionRequest, request: Request, response: Response):
        if authenticator.mode != "SHARED_STAFF":
            raise DomainError(
                "POLICY_DENIED",
                "Staff token authentication is disabled in this mode.",
                403,
                "Use the default local workspace without signing in, or start the server with shared staff auth.",
            )
        principal = authenticator.verify_token(body.token.strip())
        if principal is None:
            raise DomainError(
                "UNAUTHENTICATED",
                "Invalid staff credentials.",
                401,
                "Verify your authorized staff token and try signing in again.",
            )
        return sign_in(request, response, principal)

    def sign_in(request, response, principal):
        cookie_value = authenticator.issue_session_cookie(principal)
        response.set_cookie(
            key=SESSION_COOKIE_NAME,
            value=cookie_value,
            max_age=authenticator.session_ttl_seconds,
            httponly=True,
            samesite="lax",
            secure=authenticator.cookie_secure or request.url.scheme == "https",
            path="/",
        )
        return authenticator.status_payload(principal)

    def accounts() -> AccountsAuthenticator:
        if not isinstance(authenticator, AccountsAuthenticator):
            raise DomainError("POLICY_DENIED", "Account sign-in is disabled.", 403)
        return authenticator

    @app.post("/v1/auth/register", response_model=AuthStatusResponse, status_code=201)
    def register(body: EmailRegisterRequest, request: Request, response: Response):
        return sign_in(request, response, accounts().email_session(request, body))

    @app.post("/v1/auth/login", response_model=AuthStatusResponse)
    def login(body: EmailLoginRequest, request: Request, response: Response):
        if authenticator.mode == "HOSTED_TEAM":
            return authenticator.login_route(body, request, response)
        return sign_in(request, response, accounts().email_session(request, body))

    @app.post("/v1/auth/team-switch", response_model=AuthStatusResponse)
    def team_switch(body: TeamSwitchRequest, request: Request, response: Response):
        if authenticator.mode == "HOSTED_TEAM":
            return authenticator.team_switch_route(body, request, response)
        principal = accounts().switch(authenticator.require_principal(request), body.team_id)
        return sign_in(request, response, principal)

    @app.get("/v1/auth/oidc/google/start", response_model=OidcStartResponse)
    def google_start(request: Request, return_to: str = "/", redirect: bool = False):
        auth = accounts()
        result = auth.start(return_to)
        response = RedirectResponse(result["authorization_url"], 302) if redirect else JSONResponse(result)
        response.set_cookie(STATE_COOKIE, auth.binding(result["state"]), max_age=600, httponly=True,
                            secure=auth.cookie_secure or request.url.scheme == "https", samesite="lax")
        return response

    def clear_oidc_state(request: Request, response: Response):
        response.delete_cookie(STATE_COOKIE, path="/", httponly=True, samesite="lax",
                               secure=authenticator.cookie_secure or request.url.scheme == "https")

    @app.get("/v1/auth/oidc/google/callback")
    def google_callback(request: Request, code: str, state: str):
        principal, path = accounts().callback(code, state, request.cookies.get(STATE_COOKIE, ""))
        response = RedirectResponse(path, 303, headers={"Referrer-Policy": "no-referrer"})
        clear_oidc_state(request, response)
        sign_in(request, response, principal)
        return response

    @app.post("/v1/auth/logout", response_model=AuthStatusResponse)
    def auth_logout(request: Request, response: Response):
        if authenticator.mode == "HOSTED_TEAM":
            return authenticator.logout_route(request, response)
        if isinstance(authenticator, AccountsAuthenticator):
            clear_oidc_state(request, response)
        response.delete_cookie(
            key=SESSION_COOKIE_NAME,
            path="/",
            httponly=True,
            samesite="lax",
            secure=authenticator.cookie_secure or request.url.scheme == "https",
        )
        if authenticator.mode == "LOCAL_LOOPBACK":
            return authenticator.status_payload(authenticator.authenticate_request(request))
        return authenticator.status_payload(None)

    blueprints = "/v1/playbooks/blueprints"
    item = blueprints + "/{blueprint_id}"

    @app.get(blueprints, response_model=BlueprintListResponse)
    def list_blueprints(request: Request, scope: Literal["ALL", "PERSONAL", "TEAM"] = "ALL"):
        return books.list(authenticator.require_principal(request), scope)

    @app.post(blueprints, response_model=PlaybookBlueprintView, status_code=201)
    def create_blueprint(request: Request, body: CreateBlueprintRequest):
        return books.create(authenticator.require_principal(request), body)

    @app.get(item, response_model=PlaybookBlueprintView)
    def read_blueprint(request: Request, blueprint_id: str):
        return books.read(authenticator.require_principal(request), blueprint_id)

    @app.post(item + "/publish", response_model=PlaybookBlueprintView)
    def publish_blueprint(request: Request, blueprint_id: str, body: PublishBlueprintRequest):
        return books.change(authenticator.require_principal(request), blueprint_id, "publish", body)

    @app.post(item + "/fork", response_model=PlaybookBlueprintView)
    def fork_blueprint(request: Request, blueprint_id: str, body: ForkBlueprintRequest):
        return books.change(authenticator.require_principal(request), blueprint_id, "fork", body)

    @app.post(item + "/approve", response_model=PlaybookBlueprintView)
    def approve_blueprint(request: Request, blueprint_id: str, body: BlueprintVersion):
        return books.change(authenticator.require_principal(request), blueprint_id, "approve", body)

    @app.post(item + "/archive", response_model=PlaybookBlueprintView)
    def archive_blueprint(request: Request, blueprint_id: str, body: BlueprintVersion):
        return books.change(authenticator.require_principal(request), blueprint_id, "archive", body)

    @app.post(item + "/update", response_model=PlaybookBlueprintView)
    def update_blueprint(request: Request, blueprint_id: str, body: UpdateBlueprintRequest):
        return books.change(authenticator.require_principal(request), blueprint_id, "update", body)

    @app.post(item + "/send-to-workspace", response_model=SendToWorkspaceResponse)
    def send_to_workspace_blueprint(request: Request, blueprint_id: str, body: SendToWorkspaceRequest):
        return books.change(authenticator.require_principal(request), blueprint_id, "send-to-workspace", body)

    def current_reset_patch() -> str | None:
        runner = app.state.ops_runner
        try:
            active = PatchAnalyzer(runner.db_path, read_only=True).get_active_regime() if runner else None
        except (sqlite3.Error, OSError, ValueError, KeyError, DomainError) as exc:
            raise DomainError("SOURCE_UNAVAILABLE", "Patch regime store unavailable.", 503) from exc
        return active.reset_patch if active else None

    # Agent queries use the same live floor as direct scouting and draft requests.
    scouting.active_reset_patch = current_reset_patch
    draft_range.active_reset_patch = current_reset_patch

    # Freeze one public aggregate per application edition. Guest reads never select a team or query a workspace.
    public_sample = None
    if public_free_tier and scouting.source_mode == "LEAGUEPEDIA_ARCHIVE":
        with suppress(DomainError, sqlite3.Error, StopIteration):
            profile = scouting.profile("team-flyquest", datetime.now(UTC).isoformat())
            game = next(g for g in profile["series_adaptation"]["games"] if g["game_number"] == 2)
            row = next(r for r in game["top_picks"] if r["champion_name"] == "Jayce")
            if row.get("n_open") and profile["team_name"] == "FlyQuest":
                public_sample = dict(as_of=profile["as_of"], maps=game["maps"], picked=row["count"],
                                     k_picked=row["k_picked"], n_open=row["n_open"], first_turn_k=row["first_turn_k"])

    env_kb = os.environ.get("RIFT_KB_DB_PATH", "").strip()
    kb = kb_service or KbService(kb_db_path or (Path(env_kb) if env_kb else None))
    app.state.kb_service = kb
    public_kb = KbService(kb.path, public_only=True)

    # Explicitly omit the optional environment rephraser from the offline path.
    offline = StrategicAgentService(scouting=scouting, draft_range=draft_range, plan_monitor=plan_monitor)
    copilot = CopilotService(store, offline, public_kb, current_reset_patch, scouting=scouting, playbooks=books)
    app.state.copilot = copilot

    def copilot_actor(request: Request):
        principal = authenticator.require_principal(request)
        require_operation(principal, "workspace.read")
        return principal

    def copilot_key(request: Request):
        keys = request.headers.getlist("X-Kairon-LLM-Key")
        if len(keys) > 1:
            raise DomainError("INVALID_SCHEMA", "Use one provider credential.", 400)
        # The hosted transport guard already checked the trusted proxy scheme.
        if keys and authenticator.mode != "HOSTED_TEAM" and request.url.scheme != "https":
            raise DomainError("TLS_REQUIRED", "Use HTTPS for provider credentials.", 400)
        return keys[0] if keys else ""

    @app.get("/v1/copilot/status", response_model=CopilotStatusResponse)
    def copilot_status(request: Request):
        return copilot.status(copilot_actor(request))

    @app.post("/v1/copilot/test", response_model=CopilotTestResponse)
    def copilot_test(request: Request, body: CopilotTestRequest, response: Response):
        actor = copilot_actor(request)
        result = copilot.test(body, copilot_key(request), actor=actor)
        if result.failure_code:
            response.status_code = provider_status(result.failure_code)
        return result

    @app.post("/v1/copilot/chat", response_model=CopilotChatResponse)
    def copilot_chat(request: Request, body: CopilotChatRequest):
        return copilot.chat(copilot_actor(request), body, copilot_key(request),
                            cancelled=lambda: from_thread.run(request.is_disconnected))

    @app.post("/v1/copilot/brief/projection", response_model=BriefProjectionResponse)
    def copilot_projection(request: Request, body: BriefProjectionRequest):
        return copilot.projections.resolve(copilot_actor(request), body, copilot._state)

    @app.post("/v1/copilot/transcribe", response_model=CopilotTranscribeResponse)
    def copilot_transcribe(request: Request, body: CopilotTranscribeRequest):
        return copilot.transcribe(copilot_actor(request), body, copilot_key(request),
                                  cancelled=lambda: from_thread.run(request.is_disconnected))

    def reference(request: Request):
        return public_kb if getattr(request.state, "free_tier_guest", False) else kb

    def preparation_actor(request: Request):
        if getattr(request.state, "free_tier_guest", False):
            return None
        principal = authenticator.require_principal(request)
        require_operation(principal, "workspace.read")
        return principal

    # The hosted KB is shared across tenants. A query filter cannot authorize
    # private practice records. Keep both read paths closed until player grants exist.
    hosted_workspace = authenticator.mode == "HOSTED_TEAM"
    practice_kb = KbService(None) if hosted_workspace else kb

    comfort = DraftForgeStore(store)
    overrides = "/v1/draft-forge/roster-overrides"

    @app.get(overrides, response_model=RosterComfortOverrides)
    def list_comfort(request: Request, scope: Literal["ALL", "PERSONAL", "TEAM"] = "ALL"):
        return {"overrides": comfort.list(authenticator.require_principal(request), scope)}

    @app.get(overrides + "/{override_id}", response_model=RosterComfortOverrideView)
    def read_comfort(request: Request, override_id: str):
        return comfort.read(authenticator.require_principal(request), override_id)

    @app.post(overrides, response_model=RosterComfortOverrideView)
    def save_comfort(request: Request, body: RosterComfortOverrideRequest):
        return comfort.save(authenticator.require_principal(request), body)

    @app.delete(overrides + "/{override_id}", response_model=RosterComfortOverrideView)
    def remove_comfort(request: Request, override_id: str):
        return comfort.read(authenticator.require_principal(request), override_id, delete=True)

    @app.post("/v1/draft-forge/evaluate", response_model=DraftForgeEvaluateResponse)
    def draft_forge(request: Request, body: DraftForgeEvaluateRequest):
        actor = preparation_actor(request)
        return evaluate_forge(body, actor, comfort, reference(request), current_reset_patch(),
                              catalog_path, draft_range, scouting)

    @app.get("/v1/clash/riot-sync/status", response_model=RiotClashSyncStatusResponse)
    def riot_sync_status():
        return clash_sync.status()

    @app.get("/v1/clash/riot-links", response_model=RiotClashLinksResponse)
    def riot_links(request: Request):
        return clash_sync.links(store, authenticator.require_principal(request))

    @app.post("/v1/clash/riot-links/sync", response_model=RiotClashLinkView)
    def riot_link_sync(request: Request, body: RiotClashLinkSyncRequest):
        try:
            return clash_sync.sync(store, authenticator.require_principal(request), body)
        except clash_sync.RiotRateLimitError as exc:
            response = error_response("RATE_LIMITED", f"Riot rate limit reached. Retry in {exc.retry_after} seconds.", 429)
            response.headers["Retry-After"] = str(exc.retry_after)
            return response

    @app.delete("/v1/clash/riot-links/{link_id}", response_model=RiotClashDeleteResponse)
    def unlink_player(request: Request, link_id: str):
        return clash_sync.delete(store, authenticator.require_principal(request), link_id)

    @app.delete("/v1/clash/riot-links", response_model=RiotClashDeleteResponse)
    def unlink_team(request: Request):
        return clash_sync.delete(store, authenticator.require_principal(request))

    @app.post("/v1/clash/pool-evaluate", response_model=ClashPoolEvaluateResponse)
    def clash_pool(request: Request, body: ClashPoolEvaluateRequest):
        preparation_actor(request)
        return evaluate_clash_pool(body, reference(request), current_reset_patch(), catalog_path)

    def check_filters(request: Request):
        preparation_actor(request)
        if any(len(request.query_params.getlist(k)) != 1 for k in request.query_params):
            raise DomainError("INVALID_SCHEMA", "Supply each KB filter once.")

    def kb_reset(request: Request):
        check_filters(request)
        return current_reset_patch()

    scrims = ScrimStore(store)

    @app.get("/v1/soloq/signals", response_model=SoloqSignalsResponse)
    def soloq_signals(request: Request, query: SoloqQuery = Query()):
        reset = kb_reset(request)
        if hosted_workspace and query.include_unverified_aliases:
            query = query.model_copy(update={"include_unverified_aliases": False})
        return practice_kb.soloq_signals(query, reset)

    @app.get("/v1/scrims", response_model=ScrimListResponse)
    def list_scrims(request: Request, query: ScrimQuery = Query()):
        return scrims.list(authenticator.require_principal(request), query, kb_reset(request))

    @app.post("/v1/scrims/import", response_model=ScrimMetadata)
    def import_scrim(request: Request, body: ScrimImportRequest):
        return scrims.add(authenticator.require_principal(request), body)

    @app.post("/v1/scrims/import-csv", response_model=ScrimCsvImportResponse)
    def import_scrim_csv(request: Request, body: ScrimCsvImportRequest):
        return scrims.import_csv(authenticator.require_principal(request), body)

    @app.delete("/v1/scrims/{scrim_id}", response_model=ScrimDeleteResponse)
    def delete_scrim(request: Request, scrim_id: str):
        return scrims.delete(authenticator.require_principal(request), scrim_id)

    @app.get("/v1/kb/status", response_model=KbStatusResponse)
    def kb_status(request: Request, league: Cohort = "ALL_TIER1"):
        return reference(request).status(league, kb_reset(request))

    @app.get("/v1/kb/champions", response_model=KbChampionsResponse)
    def kb_champions(request: Request, query: KbQuery = Query()):
        return reference(request).champions(query, kb_reset(request))

    @app.get("/v1/kb/champions/{champion_id}/relations", response_model=KbChampionRelationsResponse)
    def kb_relations(request: Request, champion_id: str, query: KbQuery = Query()):
        return reference(request).relations(champion_id, query, kb_reset(request))

    @app.get("/v1/kb/matchups", response_model=KbMatchupsResponse)
    def kb_matchups(request: Request, query: KbMatchupsQuery = Query()):
        service = reference(request)
        return service.matchups(query, kb_reset(request), include_soloq=not hosted_workspace and service is kb)

    @app.get("/v1/patch-regimes", response_model=PatchRegimesResponse)
    def read_patch_regimes(request: Request):
        check_filters(request)
        runner = app.state.ops_runner
        try:
            regimes = PatchAnalyzer(runner.db_path, read_only=True).list_regimes() if runner else []
            models = ModelRegistryService(runner.db_path, read_only=True).list_models() if runner else []
            active = next((r for r in regimes if r.status == "ACTIVE"), None)
            floor = active.reset_patch if active else None
            domains = {MODEL_ID: MODEL_PATCH_DOMAIN}
            domains.update({f"{m.model_id}@{m.version}": m.patch_domain for m in models})
            return PatchRegimesResponse(
                configured=bool(runner and runner.db_path.is_file()), active_regime=active, regimes=regimes,
                default_from_patch=floor, model_regime_status={
                    key: evaluate_model_regime_status(domain, floor, None) for key, domain in domains.items()
                },
            )
        except (sqlite3.Error, OSError, ValueError, KeyError, DomainError) as exc:
            raise DomainError("SOURCE_UNAVAILABLE", "Patch regime store unavailable.", 503) from exc

    @app.get("/v1/scouting/teams", response_model=ScoutingTeamsResponse)
    def list_scouting_teams(request: Request, as_of: str | None = None):
        authenticator.require_principal(request)
        return scouting.list_teams(as_of=as_of)

    @app.get("/v1/scouting/profile", response_model=ScoutingProfileResponse)
    def read_scouting_profile(
        request: Request, team_id: str, as_of: str, patch: str | None = None, from_patch: str | None = None,
    ):
        authenticator.require_principal(request)
        return scouting.build_profile(team_id, as_of, patch=patch, from_patch=from_patch)

    @app.get("/v1/workspaces/{workspace_id}/draft-range", response_model=DraftRangeResponse)
    def read_draft_range(workspace_id: str, request: Request, top_k: int = 5):
        principal = authenticator.require_principal(request)
        if not 1 <= top_k <= 10:
            raise DomainError(
                "INVALID_SCHEMA",
                "top_k must be between 1 and 10.",
                422,
                "Request between 1 and 10 shadow candidates (default 5).",
            )
        state = store.read_state(workspace_id, principal=principal)
        return draft_range.evaluate_workspace(state, top_k=top_k)

    @app.get("/v1/workspaces/{workspace_id}/monitor", response_model=PlanMonitorResponse)
    def read_plan_monitor(
        workspace_id: str,
        request: Request,
        as_of_seconds: int | None = None,
        include_correction: bool = False,
        perspective_kind: str = "TEAM",
    ):
        principal = authenticator.require_principal(request)
        state = store.read_state(workspace_id, principal=principal)
        return plan_monitor.evaluate_workspace(
            state,
            as_of_seconds=as_of_seconds,
            include_correction=include_correction,
            perspective_kind=perspective_kind,
        )

    @app.get("/v1/workspaces/{workspace_id}/monitor/window-detail", response_model=MonitorWindowDetailResponse)
    def read_plan_monitor_window_detail(
        workspace_id: str,
        start_seconds: int,
        end_seconds: int,
        request: Request,
        perspective_kind: str = "TEAM",
    ):
        principal = authenticator.require_principal(request)
        state = store.read_state(workspace_id, principal=principal)
        return plan_monitor.evaluate_window_detail(
            state,
            start_seconds=start_seconds,
            end_seconds=end_seconds,
            perspective_kind=perspective_kind,
        )

    @app.post("/v1/workspaces/{workspace_id}/agent/ask", response_model=AgentAnswerResponse)
    def ask_strategic_agent(workspace_id: str, body: AgentAskRequest, request: Request):
        principal = authenticator.require_principal(request)
        require_operation(principal, "workspace.read")
        state = store.read_state(workspace_id, principal=principal)
        return strategic_agent.ask(state, body)

    @app.post("/v1/retrospective/map-strength", response_model=ModelResult)
    def map_strength(context: DecisionContext, request: Request):
        authenticator.require_principal(request)
        return scorer.result(context)

    @app.get("/v1/delayed-analysis/series", response_model=DelayedSeriesView)
    async def read_delayed_series(request: Request):
        authenticator.require_principal(request)
        return series_observer.view()

    @app.get("/v1/research/runs", response_model=ResearchRunsResponse)
    def read_research_runs(request: Request):
        principal = authenticator.require_principal(request)
        require_operation(principal, "workspace.read")
        return research_runs(
            app.state.ops_runner, scouting=scouting, local=principal.auth_mode == "LOCAL_LOOPBACK",
            archive_admitted=(scenario is not None or plan_monitor.source_mode == "LOCAL_GRID_ARCHIVE"),
            frozen_matched=(scouting.source_mode == "LOCAL_GRID_ARCHIVE"
                            and draft_range.source_mode == "LOCAL_GRID_ARCHIVE"),
        )

    @app.post("/v1/research/draft-range/compare", response_model=ResearchComparison)
    def compare_draft_range(
        request: Request, body: ResearchPrefixRequest | ResearchWorkspaceRequest = Body(discriminator="mode"),
    ):
        principal = authenticator.require_principal(request)
        require_operation(principal, "workspace.read")
        if isinstance(body, ResearchWorkspaceRequest):
            return draft_range.compare_workspace(store.read_state(body.workspace_id, principal=principal), body)
        return draft_range.compare_prefix(body)

    @app.get("/v1/research/h06/packets", response_model=H06PacketsResponse)
    def read_h06_packets(request: Request):
        require_operation(authenticator.require_principal(request), "workspace.read")
        return rehearsal_packets()

    @app.post("/v1/research/h06/validate-export", response_model=H06ValidationResponse)
    def validate_h06_export(request: Request, body: H06Submission):
        require_operation(authenticator.require_principal(request), "workspace.read")
        try:
            return score_blind_review(body)
        except ValueError as exc:
            raise DomainError("INVALID_SCHEMA", str(exc), 422, "Correct the indicated blind review field.") from exc

    @app.post("/v1/workspaces/{workspace_id}/export", response_model=WorkspaceExportResponse)
    def export_workspace(workspace_id: str, body: WorkspaceExportRequest, request: Request):
        principal = authenticator.require_principal(request)
        require_operation(principal, "workspace.read")
        state = store.read_state(workspace_id, principal=principal)
        if principal.role not in ("COACH", "ANALYST"):
            raise DomainError(
                "FORBIDDEN_ROLE",
                "Staff brief exports require Coach or Analyst authority.",
                403,
                "Sign in as a Coach or Analyst, or use the player-safe dual brief export.",
            )
        if (
            principal.auth_mode == "HOSTED_TEAM"
            and principal.role == "COACH"
            and "EXPORT_STAFF" not in principal.grants
        ):
            raise DomainError(
                "FORBIDDEN_ROLE",
                "EXPORT_STAFF grant is required for staff brief exports in hosted mode.",
                403,
                "Ask a team membership administrator to assign the EXPORT_STAFF grant.",
            )
        return export_brief(state, body, plan_monitor)

    @app.get("/v1/ops/health", response_model=OpsHealthResponse)
    def read_ops_health(request: Request):
        principal = authenticator.require_principal(request)
        require_operation(principal, "workspace.read")
        runner = app.state.ops_runner
        if runner is not None:
            try:
                return OpsRunner(runner.db_path.parent, read_only=True).build_health_response()
            except (sqlite3.Error, OSError, ValueError, KeyError, DomainError) as exc:
                raise DomainError(
                    "SOURCE_UNAVAILABLE",
                    "Operational state store is unavailable.",
                    503,
                    "Verify the ops state directory permissions and SQLite database integrity.",
                ) from exc
        return default_unconfigured_ops_health()

    def _with_cors(resp: Response, cors_origin: str | None) -> Response:
        if cors_origin:
            resp.headers["Access-Control-Allow-Origin"] = cors_origin
            resp.headers["Access-Control-Allow-Credentials"] = "true"
            resp.headers["Vary"] = "Origin"
        return resp

    @app.middleware("http")
    async def local_and_json_guard(request: Request, call_next):
        ok, cors_origin = authenticator.check_transport(request)
        if not ok:
            message = (
                "This development API accepts loopback requests only."
                if authenticator.mode == "LOCAL_LOOPBACK"
                else "Request host or origin is not in the configured staff allowlist."
            )
            return error_response("POLICY_DENIED", message, 403)

        if request.method == "OPTIONS" and cors_origin:
            return Response(
                status_code=204,
                headers={
                    "Access-Control-Allow-Origin": cors_origin,
                    "Access-Control-Allow-Credentials": "true",
                    "Access-Control-Allow-Headers": "Content-Type, Authorization, X-Playbook-Actor, X-Playbook-Team, X-Kairon-LLM-Key",
                    "Access-Control-Allow-Methods": "GET, POST, PATCH, DELETE, OPTIONS",
                    "Vary": "Origin",
                },
            )

        path = request.url.path
        if demo_guard.config.rate_limit_enabled and (path.startswith("/v1/") or path in {"/health", "/ready"}):
            allowed, retry_after = demo_guard.check_rate_limit(request, path)
            if not allowed:
                limited = error_response(
                    "RATE_LIMITED",
                    "Too many requests for this demo endpoint.",
                    429,
                    f"Wait {retry_after} seconds and retry the request.",
                )
                limited.headers["Retry-After"] = str(retry_after)
                limited.headers["Cache-Control"] = "no-store"
                return _with_cors(limited, cors_origin)

        if (
            demo_guard.config.demo_auth_enabled
            and path.startswith("/v1/")
            and path not in DEMO_GATE_EXEMPT_PATHS
        ):
            try:
                unlocked = demo_guard.is_request_unlocked(request)
            except DomainError as exc:
                if exc.code == "RATE_LIMITED":
                    limited = error_response(
                        "RATE_LIMITED",
                        exc.message,
                        429,
                        exc.recovery_hint,
                    )
                    limited.headers["Retry-After"] = "60"
                    limited.headers["Cache-Control"] = "no-store"
                    return _with_cors(limited, cors_origin)
                raise
            if not unlocked:
                blocked = error_response(
                    "DEMO_AUTH_REQUIRED",
                    "Demo access credentials are required to open this instance.",
                    401,
                    "Unlock the demo access gate with the judge token or username and password.",
                )
                blocked.headers["Cache-Control"] = "no-store"
                return _with_cors(blocked, cors_origin)

        if (
            demo_guard.config.read_only_demo
            and path.startswith("/v1/")
            and not demo_guard.is_read_only_allowed(request.method, path)
        ):
            readonly = error_response(
                "DEMO_READ_ONLY",
                "Write operations are disabled in read-only showcase mode.",
                403,
                "This public demo instance is running in read-only showcase mode.",
            )
            readonly.headers["Cache-Control"] = "no-store"
            return _with_cors(readonly, cors_origin)

        public_auth = (
            path in _HOSTED_PUBLIC_AUTH.get(request.method, ())
            if authenticator.mode == "HOSTED_TEAM" else path in _PUBLIC_AUTH_PATHS
        )
        if authenticator.requires_authentication and path.startswith("/v1/") and not public_auth:
            try:
                principal = await run_in_threadpool(authenticator.authenticate_request, request)
            except psycopg.Error as exc:
                return _with_cors(await handle_database(request, exc), cors_origin)
            request.state.free_tier_guest = principal is None and public_free_tier and is_free_route(request.method, path)
            if principal is None and not request.state.free_tier_guest:
                return _with_cors(
                    error_response(
                        "UNAUTHENTICATED",
                        "Authentication is required to access this shared workspace.",
                        401,
                        "Sign in again." if authenticator.mode in ("ACCOUNTS_OIDC_EMAIL", "HOSTED_TEAM")
                        else "Sign in with your authorized staff token or send an Authorization: Bearer header.",
                    ),
                    cors_origin,
                )
            request.state.staff_principal = principal
            if (
                authenticator.mode == "HOSTED_TEAM"
                and principal is not None
                and principal.role is None
                and not path.startswith(("/v1/auth/", "/v1/team/"))
            ):
                return _with_cors(
                    error_response(
                        "FORBIDDEN_ROLE",
                        "Membership administration accounts without a coaching role cannot access coaching workspace routes.",
                        403,
                        "Assign a COACH, ANALYST, or VIEWER role to access coaching workspaces.",
                    ),
                    cors_origin,
                )
            # A session cookie is shared across tabs. A stale editor must not publish to
            # a different team or create drafts under a different signed-in user.
            editor_path = (path + "/").startswith((
                "/v1/copilot/", "/v1/playbooks/", "/v1/draft-forge/", "/v1/scrims/", "/v1/clash/riot-links/",
            ))
            if principal is not None and editor_path and (
                request.headers.get("X-Playbook-Actor", principal.actor_id) != principal.actor_id
                or request.headers.get("X-Playbook-Team", principal.team_id or "") != (principal.team_id or "")
            ):
                return _with_cors(error_response(
                    "UNAUTHENTICATED", "Account or team changed. Reload this tab to continue.", 401,
                ), cors_origin)

        if path.startswith(("/v1/clash/riot-links", "/v1/clash/riot-sync/")) and (
            request.query_params or any(h in request.headers for h in ("x-riot-token", "x-api-key", "x-riot-api-key"))
        ):
            return _with_cors(error_response("INVALID_SCHEMA", "Unexpected sync parameters.", 400), cors_origin)

        if request.method in ("POST", "PUT", "PATCH"):
            try:
                raw = await request.body()
            except ClientDisconnect:
                # No complete command reached the router. Preserve cancellation in the hosted audit.
                return _with_cors(Response(status_code=499), cors_origin)
            except DomainError as exc:
                return _with_cors(error_response(exc.code, exc.message, exc.status), cors_origin)
            if request.headers.get("content-type", "").split(";", 1)[0].strip() != "application/json":
                return _with_cors(
                    error_response("INVALID_SCHEMA", "A JSON request body is required.", 422),
                    cors_origin,
                )
            body_limit = _body_limit(path)
            if len(raw) > body_limit:
                return _with_cors(
                    error_response("INVALID_SCHEMA", "The local command exceeds the supported size.", 422),
                    cors_origin,
                )

            def unique_pairs(pairs):
                value = {}
                for key, item in pairs:
                    if key in value:
                        raise ValueError("Duplicate JSON keys are not allowed.")
                    value[key] = item
                return value

            def reject_constant(value):
                raise ValueError("Non-finite JSON numbers are not allowed.")

            try:
                payload = json.loads(raw, object_pairs_hook=unique_pairs, parse_constant=reject_constant)
                if (getattr(request.state, "free_tier_guest", False) and path == "/v1/draft-forge/evaluate"
                        and (_requests_team_context(payload) or request.headers.get("X-Playbook-Actor")
                             or request.headers.get("X-Playbook-Team"))):
                    return _with_cors(error_response(
                        "UNAUTHENTICATED", "Sign in for team preparation.", 401,
                    ), cors_origin)
            except (ValueError, UnicodeDecodeError, RecursionError):
                return _with_cors(
                    error_response(
                        "INVALID_SCHEMA",
                        "Malformed JSON, duplicate keys, or non-finite numbers are not accepted.",
                        422,
                    ),
                    cors_origin,
                )

        response = await call_next(request)
        return _with_cors(response, cors_origin)

    @app.exception_handler(DomainError)
    async def handle_domain(request: Request, exc: DomainError):
        code, message, status, hint = exc.code, exc.message, exc.status, exc.recovery_hint
        if authenticator.mode == "HOSTED_TEAM" and code == "FORBIDDEN_TEAM":
            code, message, status, hint = (
                "NOT_FOUND",
                "Requested resource does not exist.",
                404,
                "Verify the resource identifier within your authorized team.",
            )
        response = error_response(code, message, status, hint)
        if code in ("RATE_LIMITED", "ASSISTANT_BUSY"):
            response.headers["Retry-After"] = "5" if code == "ASSISTANT_BUSY" else "60"
        return response

    @app.exception_handler(RequestValidationError)
    async def handle_validation(request: Request, exc: RequestValidationError):
        if request.url.path in ("/v1/research/h06/validate-export", "/v1/research/draft-range/compare"):
            # Never reflect submitted values or unknown keys into a blind review.
            issue = exc.errors()[0]
            loc = list(issue["loc"])[1:]
            if issue["type"] == "extra_forbidden":
                loc.pop()
            for index, part in enumerate(loc):
                if part in ("dimensions", "guardrails") and index + 1 < len(loc):
                    if loc[index + 1] not in (*RUBRIC_DIMENSIONS, *GUARDRAIL_COUNTERS):
                        loc = loc[:index + 1]
                    break
            field = ".".join(map(str, loc)) or "request"
            detail = "Unexpected field" if issue["type"] == "extra_forbidden" else issue["msg"]
            return error_response("INVALID_SCHEMA", f"{field} — {detail}", 422, "Correct the indicated field.")
        return error_response(
            "INVALID_SCHEMA",
            "The request does not match the versioned command schema.",
            422,
            "Use the current command schema and preserve explicit versions and context references.",
        )

    @app.exception_handler(psycopg.Error)
    async def handle_database(request: Request, exc: psycopg.Error):
        LOGGER.warning("Database error on %s %s: %s", request.method, request.url.path, type(exc).__name__)
        return error_response(
            "SOURCE_UNAVAILABLE",
            "The transactional store is unavailable; the command was not confirmed.",
            503,
            "Restore the local database and retry with the same idempotency key.",
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception):
        resp = error_response(
            "INTERNAL_ERROR",
            "An unexpected server error occurred.",
            500,
            "Retry the request or contact support if the problem persists.",
        )
        LOGGER.exception("Unhandled exception on %s %s", request.method, request.url.path)
        return resp

    @app.get("/health")
    def health():
        with store.connect() as connection:
            connection.execute("SELECT 1")
        if authenticator.mode == "HOSTED_TEAM":
            return {"status": "ok"}
        return {
            "status": "ok",
            "profile": "shared-staff" if authenticator.requires_authentication else "local-synthetic",
            "auth_mode": authenticator.mode,
            "database": "postgresql",
        }

    @app.get("/v1/demo/fixture", response_model=FixtureMetadata)
    def fixture_metadata(request: Request):
        authenticator.require_principal(request)
        return {
            "schema_version": "1.0",
            "fixture_id": FIXTURE["fixture_id"],
            "synthetic": True,
            "label": FIXTURE["label"],
            "description": FIXTURE["description"],
            "teams": [{**team, "score": 0} for team in FIXTURE["teams"]],
            "champions": FIXTURE["champions"],
            "draft_steps": len(FIXTURE["ruleset"]["draft_order"]),
        }

    @app.post("/v1/workspaces", response_model=WorkspaceSnapshot, response_model_exclude_unset=True, status_code=201)
    def create_workspace(body: CreateWorkspaceRequest, request: Request):
        principal = authenticator.require_principal(request)
        payload = (
            body.model_dump(mode="json")
            if body.origin == "MANUAL"
            else body.model_dump(mode="json", exclude_defaults=True)
        )
        return store.create_workspace(payload, principal=principal)

    @app.get("/v1/workspaces/{workspace_id}/snapshot", response_model=WorkspaceSnapshot)
    def read_snapshot(workspace_id: str, request: Request):
        principal = authenticator.require_principal(request)
        return store.read_snapshot(workspace_id, principal=principal)

    @app.get("/v1/workspaces/{workspace_id}/context")
    def read_context(workspace_id: str, request: Request):
        principal = authenticator.require_principal(request)
        current = store.read_snapshot(workspace_id, principal=principal)
        return {"context": current["context"], "context_ref": current["context_ref"]}

    @app.get("/v1/workspaces/{workspace_id}/contexts/{context_id}")
    def read_historical_context(workspace_id: str, context_id: str, request: Request):
        principal = authenticator.require_principal(request)
        return store.read_context(workspace_id, context_id, principal=principal)

    @app.get("/v1/workspaces/{workspace_id}/reviews/{map_id}", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def saved_map_review(workspace_id: str, map_id: str, request: Request):
        principal = authenticator.require_principal(request)
        return store.read_review(workspace_id, map_id, principal=principal)

    @app.post("/v1/workspaces/{workspace_id}/assessment", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def assess_plan(workspace_id: str, body: AssessPlanRequest, request: Request):
        principal = authenticator.require_principal(request)
        if workspace_id != body.workspace_id:
            if principal.auth_mode != "LOCAL_LOOPBACK":
                store.read_state(workspace_id, principal=principal)
            raise DomainError("NOT_FOUND", "Workspace path and command scope differ.", 404)
        return store.mutate("workspace.assess", workspace_id, body.model_dump(mode="json"), principal=principal)

    @app.post("/v1/workspaces/{workspace_id}/lineup", response_model=WorkspaceSnapshot)
    def lineup(workspace_id: str, body: ConfirmLineupRequest, request: Request):
        principal = authenticator.require_principal(request)
        require_resource(body.workspace_id, workspace_id)
        return store.mutate("workspace.lineup", workspace_id, body.model_dump(mode="json"), principal=principal)

    def _require_workspace_scope(workspace_id: str, body_workspace_id: str, principal) -> None:
        if workspace_id != body_workspace_id:
            if principal.auth_mode != "LOCAL_LOOPBACK":
                store.read_state(workspace_id, principal=principal)
            raise DomainError("NOT_FOUND", "Workspace path and command scope differ.", 404)

    @app.get("/v1/saved-series", response_model=SavedSeriesListResponse)
    def list_saved_series(
        request: Request, offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=50),
        q: str | None = None, origin: Literal["ALL", "MANUAL", "PRACTICE", "SYNTHETIC"] = "ALL",
    ):
        return saved_series(store, authenticator.require_principal(request),
                            offset=offset, limit=limit, q=q, origin=origin)

    @app.get("/v1/practice-series", response_model=PracticeSeriesListResponse)
    def list_practice_series(request: Request):
        return practice_series(store, authenticator.require_principal(request))

    @app.get("/v1/series-backups", response_model=SeriesHistory)
    def backups(request: Request, offset: int = Query(default=0, ge=0, le=2_147_483_647)):
        return series_history(store, authenticator.require_principal(request), offset)

    @app.post("/v1/workspaces/{workspace_id}/clear", response_model=WorkspaceSnapshot, status_code=201)
    def clear_series(workspace_id: str, body: WorkspaceCommand, request: Request):
        principal = authenticator.require_principal(request)
        _require_workspace_scope(workspace_id, body.workspace_id, principal)
        return change_series(store, principal, body.model_dump(mode="json"), restore=False)

    @app.post("/v1/workspaces/{workspace_id}/restore", response_model=WorkspaceSnapshot)
    def restore_series(workspace_id: str, body: WorkspaceCommand, request: Request):
        principal = authenticator.require_principal(request)
        _require_workspace_scope(workspace_id, body.workspace_id, principal)
        return change_series(store, principal, body.model_dump(mode="json"), restore=True)

    def _require_map_no(map_no: int) -> int:
        if map_no < 1:
            raise DomainError("INVALID_SCHEMA", "map_no must be a positive integer.", 422)
        return map_no

    @app.patch("/v1/workspaces/{workspace_id}/maps/{map_no}/lineup", response_model=WorkspaceSnapshot)
    def patch_map_lineup(workspace_id: str, map_no: int, body: PatchMapLineupRequest, request: Request):
        principal = authenticator.require_principal(request)
        _require_workspace_scope(workspace_id, body.workspace_id, principal)
        _require_map_no(map_no)
        return store.mutate(
            "workspace.map_lineup",
            f"{workspace_id}:{map_no}",
            body.model_dump(mode="json", exclude_none=True),
            principal=principal,
        )

    @app.post("/v1/workspaces/{workspace_id}/maps/{map_no}/notes", response_model=WorkspaceSnapshot)
    def upsert_map_note(workspace_id: str, map_no: int, body: MapNoteRequest, request: Request):
        principal = authenticator.require_principal(request)
        _require_workspace_scope(workspace_id, body.workspace_id, principal)
        _require_map_no(map_no)
        return store.mutate(
            "workspace.map_note",
            f"{workspace_id}:{map_no}",
            body.model_dump(mode="json"),
            principal=principal,
        )

    @app.post("/v1/workspaces/{workspace_id}/maps/{map_no}/tasks", response_model=WorkspaceSnapshot)
    def upsert_role_task(workspace_id: str, map_no: int, body: RoleTaskRequest, request: Request):
        principal = authenticator.require_principal(request)
        _require_workspace_scope(workspace_id, body.workspace_id, principal)
        _require_map_no(map_no)
        return store.mutate(
            "workspace.role_task",
            f"{workspace_id}:{map_no}",
            body.model_dump(mode="json"),
            principal=principal,
        )

    @app.post("/v1/workspaces/{workspace_id}/maps/{map_no}/tasks/batch", response_model=WorkspaceSnapshot)
    def save_role_tasks_batch(workspace_id: str, map_no: int, body: RoleTaskBatchRequest, request: Request):
        principal = authenticator.require_principal(request)
        _require_workspace_scope(workspace_id, body.workspace_id, principal)
        _require_map_no(map_no)
        return store.mutate(
            "workspace.role_task",
            f"{workspace_id}:{map_no}",
            body.model_dump(mode="json"),
            principal=principal,
        )

    @app.post("/v1/workspaces/{workspace_id}/maps/{map_no}/result", response_model=WorkspaceSnapshot)
    def record_map_result(workspace_id: str, map_no: int, body: RecordMapResultRequest, request: Request):
        principal = authenticator.require_principal(request)
        _require_workspace_scope(workspace_id, body.workspace_id, principal)
        _require_map_no(map_no)
        return store.mutate(
            "map.result",
            f"{workspace_id}:{map_no}",
            body.model_dump(mode="json"),
            principal=principal,
        )

    @app.post("/v1/workspaces/{workspace_id}/maps/{map_no}/brief/issue", response_model=WorkspaceSnapshot)
    def issue_map_brief(workspace_id: str, map_no: int, body: IssueBriefRequest, request: Request):
        principal = authenticator.require_principal(request)
        _require_workspace_scope(workspace_id, body.workspace_id, principal)
        _require_map_no(map_no)
        return store.mutate(
            "brief.issue",
            f"{workspace_id}:{map_no}",
            body.model_dump(mode="json"),
            principal=principal,
        )

    @app.post("/v1/workspaces/{workspace_id}/maps/{map_no}/brief/revoke", response_model=WorkspaceSnapshot)
    def revoke_map_brief(workspace_id: str, map_no: int, body: RevokeBriefRequest, request: Request):
        principal = authenticator.require_principal(request)
        _require_workspace_scope(workspace_id, body.workspace_id, principal)
        _require_map_no(map_no)
        return store.mutate(
            "brief.revoke",
            f"{workspace_id}:{map_no}",
            body.model_dump(mode="json"),
            principal=principal,
        )

    @app.get("/v1/workspaces/{workspace_id}/maps/{map_no}/brief/export", response_model=DualBriefExportResponse)
    def export_map_brief(
        workspace_id: str,
        map_no: int,
        request: Request,
        audience: BriefAudience = Query(...),
        format: BriefFormat = Query(...),
        brief_version: int | None = Query(default=None, ge=1),
    ):
        principal = authenticator.require_principal(request)
        require_operation(principal, "workspace.read")
        _require_map_no(map_no)
        state = store.read_state(workspace_id, principal=principal)
        return export_dual_brief(
            state,
            map_no,
            audience=audience,
            fmt=format,
            brief_version=brief_version,
            principal_role=principal.role,
            auth_mode=principal.auth_mode,
            principal_grants=principal.grants,
        )

    @app.post("/v1/drafts/validate")
    def validate_draft(body: DraftActionRequest, request: Request):
        principal = authenticator.require_principal(request)
        return store.validate_draft_action(body.model_dump(mode="json"), principal=principal)

    @app.post("/v1/drafts/{draft_id}/actions", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def draft_action(draft_id: str, body: DraftActionRequest, request: Request):
        principal = authenticator.require_principal(request)
        return store.mutate("draft.action", draft_id, body.model_dump(mode="json"), principal=principal)

    @app.post("/v1/drafts/{draft_id}/preview-practice", response_model=PracticePreview)
    def preview_practice(draft_id: str, body: DraftLockRequest, request: Request):
        principal = authenticator.require_principal(request)
        return store.preview_practice(draft_id, body.model_dump(mode="json"), principal=principal)

    @app.post("/v1/drafts/{draft_id}/apply-practice", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def apply_practice(draft_id: str, body: PracticeCopyRequest, request: Request):
        principal = authenticator.require_principal(request)
        return store.copy_practice(draft_id, body.model_dump(mode="json"), principal=principal)

    @app.post("/v1/drafts/{draft_id}/undo", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def undo_draft_action(draft_id: str, body: DraftLockRequest, request: Request):
        principal = authenticator.require_principal(request)
        return store.mutate("draft.undo", draft_id, body.model_dump(mode="json"), principal=principal)

    @app.post("/v1/drafts/{draft_id}/reset", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def reset_draft_actions(draft_id: str, body: DraftLockRequest, request: Request):
        principal = authenticator.require_principal(request)
        return store.mutate("draft.reset", draft_id, body.model_dump(mode="json"), principal=principal)

    @app.post("/v1/drafts/{draft_id}/lock", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def lock_draft(draft_id: str, body: DraftLockRequest, request: Request):
        principal = authenticator.require_principal(request)
        return store.mutate("draft.lock", draft_id, body.model_dump(mode="json"), principal=principal)

    @app.post("/v1/plans/{plan_id}/activate", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def activate_plan(plan_id: str, body: ActivatePlanRequest, request: Request):
        principal = authenticator.require_principal(request)
        return store.mutate("plan.activate", plan_id, body.model_dump(mode="json", exclude_defaults=True), principal=principal)

    @app.post("/v1/replay/sessions/{session_id}/commands", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def replay_command(session_id: str, body: ReplayCommandRequest, request: Request):
        principal = authenticator.require_principal(request)
        return store.mutate("replay.command", session_id, body.model_dump(mode="json"), principal=principal)

    @app.get("/v1/replay/sessions/{session_id}/state", response_model=WorkspaceSnapshot)
    def replay_state(session_id: str, workspace_id: str, request: Request):
        principal = authenticator.require_principal(request)
        current = store.read_snapshot(workspace_id, principal=principal)
        require_resource(current["replay"]["session_id"] if current["replay"] else None, session_id)
        return current

    @app.get("/v1/replay/sessions/{session_id}/events")
    def replay_events(session_id: str, workspace_id: str, request: Request):
        principal = authenticator.require_principal(request)
        state = store.read_state(workspace_id, principal=principal)
        require_resource(state["replay_session_id"], session_id)
        return {"view_kind": "AS_KNOWN_THEN", "events": [item["canonical"] for item in disclosed_events(state)]}

    @app.post("/v1/recommendations/{recommendation_id}/responses", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def coach_response(recommendation_id: str, body: CoachResponseRequest | ExecutionObservationRequest, request: Request):
        principal = authenticator.require_principal(request)
        command = body.model_dump(mode="json")
        if isinstance(body, ExecutionObservationRequest):
            return store.mutate("recommendation.observe", recommendation_id, command, principal=principal)
        if body.expected_response_id is None:
            # First decisions retain the original request fingerprint for stored retries.
            del command["expected_response_id"]
        return store.mutate("recommendation.response", recommendation_id, command, principal=principal)

    @app.post("/v1/maps/{map_id}/review", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def review_map(map_id: str, body: WorkspaceCommand, request: Request):
        principal = authenticator.require_principal(request)
        return store.mutate("map.review", map_id, body.model_dump(mode="json"), principal=principal)

    @app.post("/v1/workspaces/{workspace_id}/review/adapt", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def review_adapt(workspace_id: str, body: ReviewAdaptRequest, request: Request):
        principal = authenticator.require_principal(request)
        if workspace_id != body.workspace_id:
            if principal.auth_mode != "LOCAL_LOOPBACK":
                store.read_state(workspace_id, principal=principal)
            raise DomainError("NOT_FOUND", "Workspace path and command scope differ.", 404)
        return store.mutate("workspace.review_adapt", workspace_id, body.model_dump(mode="json", exclude_none=True), principal=principal)

    @app.post("/v1/workspaces/{workspace_id}/next-map", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def next_map(workspace_id: str, body: NextMapRequest, request: Request):
        principal = authenticator.require_principal(request)
        if workspace_id != body.workspace_id:
            if principal.auth_mode != "LOCAL_LOOPBACK":
                store.read_state(workspace_id, principal=principal)
            raise DomainError("NOT_FOUND", "Workspace path and command scope differ.", 404)
        return store.mutate("workspace.next-map", workspace_id, body.model_dump(mode="json", exclude_none=True), principal=principal)

    return app
