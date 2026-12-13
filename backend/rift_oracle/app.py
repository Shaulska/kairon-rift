"""FastAPI application for local loopback rehearsal and opt-in shared staff workspaces."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, suppress
import json
import os
from pathlib import Path
import sqlite3
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
import psycopg
from rift_contracts.models import DecisionContext, ModelResult
from starlette.datastructures import MutableHeaders
from starlette.types import Message, Receive, Scope, Send

from .adapters.grid.coaching import CoachingScenario
from .adapters.grid.series_state import SeriesStateObserver
from .adapters.riot_catalog import DEFAULT_CACHE
from .auth import (
    SESSION_COOKIE_NAME,
    StaffAuthenticator,
    require_operation,
    resolve_authenticator,
)
from .catalog_routes import catalog_routes
from .domain import DomainError, require_resource
from .llm_rephraser import resolve_rephraser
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
    CreateWorkspaceRequest,
    DelayedSeriesView,
    DraftActionRequest,
    DraftLockRequest,
    DraftRangeResponse,
    FixtureMetadata,
    MonitorWindowDetailResponse,
    NextMapRequest,
    OpsHealthResponse,
    PatchRegimesResponse,
    PlanMonitorResponse,
    ReplayCommandRequest,
    ReviewAdaptRequest,
    ScoutingProfileResponse,
    ScoutingTeamsResponse,
    WorkspaceCommand,
    WorkspaceSnapshot,
)
from .export_models import WorkspaceExportRequest, WorkspaceExportResponse
from .export_service import export_brief
from .research_lab import research_runs
from .research_lab_models import ResearchRunsResponse
from .ops_runner import ModelRegistryService, OpsRunner, PatchAnalyzer, default_unconfigured_ops_health
from .plan_monitor import PlanMonitorService
from .retrospective import observer_routes
from .scouting import ScoutingService
from .stage01_model import Stage01Scorer
from .store import Store
from .strategic_agent import LanguageRephraser, StrategicAgentService
from .timed_replay import ReplayObserver

_PUBLIC_AUTH_PATHS = frozenset({"/v1/auth/me", "/v1/auth/session", "/v1/auth/logout"})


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
                "retryable": status in (409, 503),
            }
        },
    )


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
    staff_auth: StaffAuthenticator | dict | Path | None = None,
) -> FastAPI:
    url = database_url or os.environ.get("RIFT_DATABASE_URL")
    if not url:
        raise RuntimeError("RIFT_DATABASE_URL is required. Start the documented local PostgreSQL workflow.")
    authenticator = resolve_authenticator(staff_auth)
    store = Store(url)
    series_observer = delayed_series if delayed_series is not None else SeriesStateObserver()

    playback = replay_observer or ReplayObserver()
    scorer = stage01_scorer or Stage01Scorer()
    scouting = scouting_service if scouting_service is not None else ScoutingService(scouting_db_path)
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

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        store.initialize()
        poller = asyncio.create_task(series_observer.poll()) if series_observer.configured else None
        try:
            yield
        finally:
            playback.close()
            draft_range.close()
            scouting.close()
            if poller is not None:
                poller.cancel()
                with suppress(asyncio.CancelledError):
                    await poller

    app = CoachingApp(title="Kairon Rift — synthetic local workflow", version="0.1.0", lifespan=lifespan)
    app.state.store = store
    app.state.scouting = scouting
    app.state.draft_range = draft_range
    app.state.plan_monitor = plan_monitor
    app.state.strategic_agent = strategic_agent
    app.state.ops_runner = active_ops_runner
    app.state.staff_auth = authenticator
    app.include_router(catalog_routes(catalog_path))
    app.include_router(playback.routes(authenticator))
    app.include_router(observer_routes(store, scenario, unavailable_reason, authenticator=authenticator))

    @app.get("/v1/auth/me", response_model=AuthStatusResponse)
    def auth_me(request: Request):
        principal = authenticator.authenticate_request(request)
        return authenticator.status_payload(principal)

    @app.post("/v1/auth/session", response_model=AuthStatusResponse)
    def auth_session(body: AuthSessionRequest, request: Request, response: Response):
        if authenticator.mode != "SHARED_STAFF":
            raise DomainError(
                "POLICY_DENIED",
                "Shared staff authentication is not enabled in local loopback mode.",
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

    @app.post("/v1/auth/logout", response_model=AuthStatusResponse)
    def auth_logout(request: Request, response: Response):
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

    @app.get("/v1/patch-regimes", response_model=PatchRegimesResponse)
    def read_patch_regimes(request: Request):
        principal = authenticator.require_principal(request)
        require_operation(principal, "workspace.read")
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
        perspective_kind: str = "OBSERVER",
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
        perspective_kind: str = "OBSERVER",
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
        return research_runs(app.state.ops_runner)

    @app.post("/v1/workspaces/{workspace_id}/export", response_model=WorkspaceExportResponse)
    def export_workspace(workspace_id: str, body: WorkspaceExportRequest, request: Request):
        principal = authenticator.require_principal(request)
        require_operation(principal, "workspace.read")
        state = store.read_state(workspace_id, principal=principal)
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
                    "Access-Control-Allow-Headers": "Content-Type, Authorization",
                    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
                    "Vary": "Origin",
                },
            )

        path = request.url.path
        if authenticator.mode == "SHARED_STAFF" and path.startswith("/v1/") and path not in _PUBLIC_AUTH_PATHS:
            if authenticator.authenticate_request(request) is None:
                return _with_cors(
                    error_response(
                        "UNAUTHENTICATED",
                        "Authentication is required to access this shared workspace.",
                        401,
                        "Sign in with your authorized staff token or send an Authorization: Bearer header.",
                    ),
                    cors_origin,
                )

        if request.method in ("POST", "PUT", "PATCH"):
            raw = await request.body()
            if request.headers.get("content-type", "").split(";", 1)[0].strip() != "application/json":
                return _with_cors(
                    error_response("INVALID_SCHEMA", "A JSON request body is required.", 422),
                    cors_origin,
                )
            if len(raw) > 131072:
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
                json.loads(raw, object_pairs_hook=unique_pairs, parse_constant=reject_constant)
            except (ValueError, UnicodeDecodeError):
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
        return error_response(exc.code, exc.message, exc.status, exc.recovery_hint)

    @app.exception_handler(RequestValidationError)
    async def handle_validation(request: Request, exc: RequestValidationError):
        return error_response(
            "INVALID_SCHEMA",
            "The request does not match the versioned command schema.",
            422,
            "Use the current command schema and preserve explicit versions and context references.",
        )

    @app.exception_handler(psycopg.Error)
    async def handle_database(request: Request, exc: psycopg.Error):
        return error_response(
            "SOURCE_UNAVAILABLE",
            "The transactional store is unavailable; the command was not confirmed.",
            503,
            "Restore the local database and retry with the same idempotency key.",
        )

    @app.get("/health")
    def health():
        with store.connect() as connection:
            connection.execute("SELECT 1")
        return {
            "status": "ok",
            "profile": "shared-staff" if authenticator.mode == "SHARED_STAFF" else "local-synthetic",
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
        return store.create_workspace(body.model_dump(mode="json", exclude_defaults=True), principal=principal)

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
            if principal.auth_mode == "SHARED_STAFF":
                store.read_state(workspace_id, principal=principal)
            raise DomainError("NOT_FOUND", "Workspace path and command scope differ.", 404)
        return store.mutate("workspace.assess", workspace_id, body.model_dump(mode="json"), principal=principal)

    @app.post("/v1/drafts/validate")
    def validate_draft(body: DraftActionRequest, request: Request):
        principal = authenticator.require_principal(request)
        return store.validate_draft_action(body.model_dump(mode="json"), principal=principal)

    @app.post("/v1/drafts/{draft_id}/actions", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def draft_action(draft_id: str, body: DraftActionRequest, request: Request):
        principal = authenticator.require_principal(request)
        return store.mutate("draft.action", draft_id, body.model_dump(mode="json"), principal=principal)

    @app.post("/v1/drafts/{draft_id}/lock", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def lock_draft(draft_id: str, body: DraftLockRequest, request: Request):
        principal = authenticator.require_principal(request)
        return store.mutate("draft.lock", draft_id, body.model_dump(mode="json"), principal=principal)

    @app.post("/v1/plans/{plan_id}/activate", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def activate_plan(plan_id: str, body: ActivatePlanRequest, request: Request):
        principal = authenticator.require_principal(request)
        return store.mutate("plan.activate", plan_id, body.model_dump(mode="json"), principal=principal)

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
    def coach_response(recommendation_id: str, body: CoachResponseRequest, request: Request):
        principal = authenticator.require_principal(request)
        command = body.model_dump(mode="json")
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
            if principal.auth_mode == "SHARED_STAFF":
                store.read_state(workspace_id, principal=principal)
            raise DomainError("NOT_FOUND", "Workspace path and command scope differ.", 404)
        return store.mutate("workspace.review_adapt", workspace_id, body.model_dump(mode="json", exclude_none=True), principal=principal)

    @app.post("/v1/workspaces/{workspace_id}/next-map", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def next_map(workspace_id: str, body: NextMapRequest, request: Request):
        principal = authenticator.require_principal(request)
        if workspace_id != body.workspace_id:
            if principal.auth_mode == "SHARED_STAFF":
                store.read_state(workspace_id, principal=principal)
            raise DomainError("NOT_FOUND", "Workspace path and command scope differ.", 404)
        return store.mutate("workspace.next-map", workspace_id, body.model_dump(mode="json", exclude_none=True), principal=principal)

    return app
