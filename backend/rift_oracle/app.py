"""Loopback-only FastAPI application for the synthetic connected workflow."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, suppress
import json
import os
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
import psycopg
from rift_contracts.models import DecisionContext, ModelResult
from starlette.datastructures import MutableHeaders
from starlette.types import Message, Receive, Scope, Send

from .adapters.grid.coaching import CoachingScenario
from .adapters.grid.series_state import SeriesStateObserver
from .adapters.riot_catalog import DEFAULT_CACHE
from .catalog_routes import catalog_routes
from .retrospective import observer_routes
from .timed_replay import ReplayObserver
from .domain import DomainError, require_resource
from .draft_range import DraftRangeService
from .fixture import FIXTURE, disclosed_events
from .http_models import (
    ActivatePlanRequest, AssessPlanRequest, CoachResponseRequest, CreateWorkspaceRequest, DelayedSeriesView, DraftActionRequest,
    DraftLockRequest, DraftRangeResponse, FixtureMetadata, NextMapRequest, ReplayCommandRequest, ScoutingProfileResponse,
    ScoutingTeamsResponse, WorkspaceCommand, WorkspaceSnapshot,
)
from .scouting import ScoutingService
from .store import Store
from .stage01_model import Stage01Scorer


def error_response(code: str, message: str, status: int, recovery_hint: str = "Refresh the workspace and retry the intended action.") -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message,
        "request_id": "request-" + uuid4().hex, "context_ref": None, "recovery_hint": recovery_hint,
        "retryable": status in (409, 503)}})


class CoachingApp(FastAPI):
    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # Wrap the framework's error middleware as well as the loopback guard.
        path = scope.get("path", "")
        is_no_store_route = (path + "/").startswith(
            ("/v1/retrospective/", "/v1/catalog/", "/v1/delayed-analysis/", "/v1/scouting/")
        ) or path.endswith("/draft-range")
        if scope["type"] != "http" or not is_no_store_route:
            return await super().__call__(scope, receive, send)

        async def send_response(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                if not (path.startswith("/v1/catalog/images/") and message["status"] == 200
                        and "immutable" in headers.get("cache-control", "")):
                    headers["Cache-Control"] = "no-store"
            await send(message)

        await super().__call__(scope, receive, send_response)


def create_app(database_url: str | None = None, *, catalog_path: Path = DEFAULT_CACHE, scenario: CoachingScenario | None = None,
               unavailable_reason: str = "Start with --source-coaching to load the verified local scenario.",
               delayed_series: SeriesStateObserver | None = None, replay_observer: ReplayObserver | None = None,
               stage01_scorer: Stage01Scorer | None = None, scouting_db_path: Path | None = None,
               scouting_service: ScoutingService | None = None, m02_frozen_dir: Path | None = None,
               draft_range_service: DraftRangeService | None = None) -> FastAPI:
    url = database_url or os.environ.get("RIFT_DATABASE_URL")
    if not url:
        raise RuntimeError("RIFT_DATABASE_URL is required. Start the documented local PostgreSQL workflow.")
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
    app.include_router(catalog_routes(catalog_path))
    app.include_router(playback.routes())
    app.include_router(observer_routes(store, scenario, unavailable_reason))

    @app.get("/v1/scouting/teams", response_model=ScoutingTeamsResponse)
    def list_scouting_teams(as_of: str | None = None):
        return scouting.list_teams(as_of=as_of)

    @app.get("/v1/scouting/profile", response_model=ScoutingProfileResponse)
    def read_scouting_profile(team_id: str, as_of: str, patch: str | None = None):
        return scouting.build_profile(team_id, as_of, patch=patch)

    @app.get("/v1/workspaces/{workspace_id}/draft-range", response_model=DraftRangeResponse)
    def read_draft_range(workspace_id: str, top_k: int = 5):
        if not 1 <= top_k <= 10:
            raise DomainError(
                "INVALID_SCHEMA",
                "top_k must be between 1 and 10.",
                422,
                "Request between 1 and 10 shadow candidates (default 5).",
            )
        state = store.read_state(workspace_id)
        return draft_range.evaluate_workspace(state, top_k=top_k)

    @app.post("/v1/retrospective/map-strength", response_model=ModelResult)
    def map_strength(context: DecisionContext):
        return scorer.result(context)

    @app.get("/v1/delayed-analysis/series", response_model=DelayedSeriesView)
    async def read_delayed_series():
        return series_observer.view()

    @app.middleware("http")
    async def local_and_json_guard(request: Request, call_next):
        # The fixed local actor must never become a shared-network authorization scheme.
        peer = request.client.host if request.client else None
        host = urlparse("http://" + request.headers.get("host", "")).hostname
        if peer not in ("127.0.0.1", "::1", "testclient") or host not in ("127.0.0.1", "localhost", "::1", "testserver"):
            return error_response("POLICY_DENIED", "This development API accepts loopback requests only.", 403)
        origin = request.headers.get("origin")
        if origin and urlparse(origin).hostname not in ("127.0.0.1", "localhost", "::1"):
            return error_response("POLICY_DENIED", "This development API does not accept cross-site commands.", 403)
        if request.method in ("POST", "PUT", "PATCH"):
            if request.headers.get("content-type", "").split(";", 1)[0].strip() != "application/json":
                return error_response("INVALID_SCHEMA", "A JSON request body is required.", 422)
            raw = await request.body()
            if len(raw) > 131072:
                return error_response("INVALID_SCHEMA", "The local command exceeds the supported size.", 422)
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
                return error_response("INVALID_SCHEMA", "Malformed JSON, duplicate keys, or non-finite numbers are not accepted.", 422)
        return await call_next(request)

    @app.exception_handler(DomainError)
    async def handle_domain(request: Request, exc: DomainError):
        return error_response(exc.code, exc.message, exc.status, exc.recovery_hint)

    @app.exception_handler(RequestValidationError)
    async def handle_validation(request: Request, exc: RequestValidationError):
        return error_response("INVALID_SCHEMA", "The request does not match the versioned command schema.", 422, "Use the current command schema and preserve explicit versions and context references.")

    @app.exception_handler(psycopg.Error)
    async def handle_database(request: Request, exc: psycopg.Error):
        return error_response("SOURCE_UNAVAILABLE", "The transactional store is unavailable; the command was not confirmed.", 503, "Restore the local database and retry with the same idempotency key.")

    @app.get("/health")
    def health():
        with store.connect() as connection:
            connection.execute("SELECT 1")
        return {"status": "ok", "profile": "local-synthetic", "database": "postgresql"}

    @app.get("/v1/demo/fixture", response_model=FixtureMetadata)
    def fixture_metadata():
        return {"schema_version": "1.0", "fixture_id": FIXTURE["fixture_id"], "synthetic": True,
            "label": FIXTURE["label"], "description": FIXTURE["description"],
            "teams": [{**team, "score": 0} for team in FIXTURE["teams"]], "champions": FIXTURE["champions"],
            "draft_steps": len(FIXTURE["ruleset"]["draft_order"])}

    @app.post("/v1/workspaces", response_model=WorkspaceSnapshot, response_model_exclude_unset=True, status_code=201)
    def create_workspace(body: CreateWorkspaceRequest):
        return store.create_workspace(body.model_dump(mode="json", exclude_defaults=True))

    @app.get("/v1/workspaces/{workspace_id}/snapshot", response_model=WorkspaceSnapshot)
    def read_snapshot(workspace_id: str):
        return store.read_snapshot(workspace_id)

    @app.get("/v1/workspaces/{workspace_id}/context")
    def read_context(workspace_id: str):
        current = store.read_snapshot(workspace_id)
        return {"context": current["context"], "context_ref": current["context_ref"]}

    @app.get("/v1/workspaces/{workspace_id}/contexts/{context_id}")
    def read_historical_context(workspace_id: str, context_id: str):
        return store.read_context(workspace_id, context_id)

    @app.get("/v1/workspaces/{workspace_id}/reviews/{map_id}", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def saved_map_review(workspace_id: str, map_id: str):
        return store.read_review(workspace_id, map_id)

    @app.post("/v1/workspaces/{workspace_id}/assessment", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def assess_plan(workspace_id: str, body: AssessPlanRequest):
        return store.mutate("workspace.assess", workspace_id, body.model_dump(mode="json"))

    @app.post("/v1/drafts/validate")
    def validate_draft(body: DraftActionRequest):
        return store.validate_draft_action(body.model_dump(mode="json"))

    @app.post("/v1/drafts/{draft_id}/actions", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def draft_action(draft_id: str, body: DraftActionRequest):
        return store.mutate("draft.action", draft_id, body.model_dump(mode="json"))

    @app.post("/v1/drafts/{draft_id}/lock", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def lock_draft(draft_id: str, body: DraftLockRequest):
        return store.mutate("draft.lock", draft_id, body.model_dump(mode="json"))

    @app.post("/v1/plans/{plan_id}/activate", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def activate_plan(plan_id: str, body: ActivatePlanRequest):
        return store.mutate("plan.activate", plan_id, body.model_dump(mode="json"))

    @app.post("/v1/replay/sessions/{session_id}/commands", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def replay_command(session_id: str, body: ReplayCommandRequest):
        return store.mutate("replay.command", session_id, body.model_dump(mode="json"))

    @app.get("/v1/replay/sessions/{session_id}/state", response_model=WorkspaceSnapshot)
    def replay_state(session_id: str, workspace_id: str):
        current = store.read_snapshot(workspace_id)
        require_resource(current["replay"]["session_id"] if current["replay"] else None, session_id)
        return current

    @app.get("/v1/replay/sessions/{session_id}/events")
    def replay_events(session_id: str, workspace_id: str):
        state = store.read_state(workspace_id)
        require_resource(state["replay_session_id"], session_id)
        return {"view_kind": "AS_KNOWN_THEN", "events": [item["canonical"] for item in disclosed_events(state)]}

    @app.post("/v1/recommendations/{recommendation_id}/responses", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def coach_response(recommendation_id: str, body: CoachResponseRequest):
        command = body.model_dump(mode="json")
        if body.expected_response_id is None:
            # First decisions retain the original request fingerprint for stored retries.
            del command["expected_response_id"]
        return store.mutate("recommendation.response", recommendation_id, command)

    @app.post("/v1/maps/{map_id}/review", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def review_map(map_id: str, body: WorkspaceCommand):
        return store.mutate("map.review", map_id, body.model_dump(mode="json"))

    @app.post("/v1/workspaces/{workspace_id}/next-map", response_model=WorkspaceSnapshot, response_model_exclude_unset=True)
    def next_map(workspace_id: str, body: NextMapRequest):
        if workspace_id != body.workspace_id:
            raise DomainError("NOT_FOUND", "Workspace path and command scope differ.", 404)
        return store.mutate("workspace.next-map", workspace_id, body.model_dump(mode="json", exclude_none=True))

    return app
