"""Typed HTTP projections and commands; domain records use canonical contracts."""
from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from rift_contracts.models import (
    Contract, ContextReference, DecisionContext, Identifier, MapSelection, ModelResult,
    MissingReason, NonNegativeInt, PlanRevision, PositiveInt, Recommendation, Timestamp, TimingWindow,
)

from .assessment_models import AssessmentOperation, AssessmentView, RevisionComparison
from .draft_forge_models import (
    DraftForgeEvaluateRequest, DraftForgeEvaluateResponse, RosterComfortOverrideRequest,
    RosterComfortOverrides, RosterComfortOverrideView,
)
from .draft_range_models import DraftRangeResponse
from .export_models import WorkspaceExportRequest, WorkspaceExportResponse
from .research_lab_models import ResearchRunsResponse
from .roster_rules import PlayerId, Readiness, RosterPlayer, RosterView
from .scrim_models import ScrimImportRequest, ScrimListResponse, ScrimMetadata, ScrimDeleteResponse
from .soloq_models import SoloqSignalsResponse
from .kb_models import KbStatusResponse, KbChampionsResponse, KbChampionRelationsResponse
from .ops_models import OpsHealthResponse, PatchRegimesResponse
from .playbook_models import (
    BlueprintListResponse, BlueprintVersion, CreateBlueprintRequest, EmailLoginRequest,
    EmailRegisterRequest, ForkBlueprintRequest, OidcStartResponse, PlaybookBlueprintView,
    PublishBlueprintRequest, SendToWorkspaceRequest, TeamMembershipView, TeamSwitchRequest,
    UpdateBlueprintRequest,
)
from .patch_crosswalk import PatchLookup
from .plan_monitor_models import (
    MonitorWindowDetailResponse,
    PlanMonitorResponse,
    ReviewAdaptationView,
)
from .scouting_models import AttachedScoutingFinding, ScoutingProfileResponse, ScoutingTeamsResponse
from .series_projection_models import LaterMapMeta, SeriesProjection
from .strategic_agent_models import AgentAnswerResponse, AgentAskRequest


class CreateWorkspaceRequest(Contract):
    fixture_id: Identifier = "connected-two-map-v1"
    schema_version: Literal["1.0"]
    idempotency_key: Identifier


class WorkspaceCommand(Contract):
    schema_version: Literal["1.0"]
    workspace_id: Identifier
    context_ref: ContextReference
    expected_state_version: NonNegativeInt
    idempotency_key: Identifier


class ConfirmLineupRequest(WorkspaceCommand):
    game_no: PositiveInt
    players: list[RosterPlayer] | None = Field(default=None, min_length=5, max_length=15)
    starter_ids: list[PlayerId] = Field(min_length=5, max_length=5)


class NextMapRequest(WorkspaceCommand):
    reserve_pick: Identifier | None = None


class AssessPlanRequest(WorkspaceCommand, AssessmentOperation):
    pass


class ReviewAdaptRequest(WorkspaceCommand):
    mark_id: Identifier
    alternative_id: Identifier
    coach_note: str | None = Field(default=None, max_length=300)


class DraftActionInput(Contract):
    kind: Literal["PICK", "BAN"]
    acting_team_id: Identifier
    champion_id: Identifier


class DraftActionRequest(WorkspaceCommand):
    expected_draft_version: NonNegativeInt
    action: DraftActionInput


class DraftLockRequest(WorkspaceCommand):
    expected_draft_version: NonNegativeInt


class ActivatePlanRequest(WorkspaceCommand):
    record_only: bool = False
    expected_plan_version: PositiveInt
    selected_revision: PositiveInt
    originating_context_hash: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")


class ReplayCommandRequest(WorkspaceCommand):
    command: Literal["step", "next", "prev", "seek", "reset"]
    cursor_game_ms: NonNegativeInt | None = None

    @model_validator(mode="after")
    def validate_cursor(self):
        if (self.command == "seek") != (self.cursor_game_ms is not None):
            raise ValueError("Only seek requires cursor_game_ms; step/next/prev/reset omit it")
        return self


class CoachResponseRequest(WorkspaceCommand):
    expected_response_id: Identifier | None = None
    response: Literal["ACKNOWLEDGED", "ACCEPTED", "DEFERRED", "REJECTED"]


class TeamView(Contract):
    team_id: Identifier
    name: str
    score: NonNegativeInt


class CompletedMapView(Contract):
    selection: MapSelection | None = None
    map_id: Identifier
    game_no: PositiveInt
    winner_team_id: Identifier
    picks: dict[str, list[str]]
    bans: list[str]
    confirmed_at: Timestamp


class SeriesView(Contract):
    fixture_id: Identifier = "connected-two-map-v1"
    max_games: PositiveInt = 3
    reachable_games: list[PositiveInt] = Field(default_factory=list)
    series_id: Identifier
    label: str
    game_no: PositiveInt
    wins_required: PositiveInt
    teams: list[TeamView]
    completed_maps: list[CompletedMapView]


class RulesetView(Contract):
    ruleset_id: Identifier
    label: str
    provenance: Literal["SYNTHETIC_FIXTURE"]
    history_pick_restriction: Literal["BOTH_TEAMS"]
    history_ban_restriction: Literal["NONE"]


class DraftActionView(DraftActionInput):
    action_id: Identifier


class DraftNextAction(Contract):
    kind: Literal["PICK", "BAN"]
    acting_team_id: Identifier


class ChampionView(Contract):
    champion_id: Identifier
    name: str
    available: bool
    reasons: list[str]


class DraftView(Contract):
    selection: MapSelection | None = None
    draft_id: Identifier
    draft_version: NonNegativeInt
    locked: bool
    complete: bool
    actions: list[DraftActionView]
    next_action: DraftNextAction | None
    pool: list[ChampionView]
    picks: dict[str, list[str]]
    bans: list[str]


class PlanView(PlanRevision):
    title: str


class ObservedBoolean(Contract):
    value: bool | None
    missing_reason: MissingReason | None

    @model_validator(mode="after")
    def missing_reason_matches(self):
        if (self.value is None) != (self.missing_reason is not None):
            raise ValueError("Unknown facts require a reason; known facts have none")
        return self


class ReplayFacts(Contract):
    mid_priority: ObservedBoolean
    river_vision: ObservedBoolean
    objective_spawned: ObservedBoolean


class ReplayCheckpoint(Contract):
    game_ms: NonNegativeInt
    label: str


class RevealedEventView(Contract):
    event_id: Identifier
    game_ms: NonNegativeInt
    available_game_ms: NonNegativeInt
    label: str


class OutcomePreview(Contract):
    game_no: PositiveInt
    winner_team_id: Identifier
    event_id: Identifier
    available_game_ms: NonNegativeInt
    current_scores: dict[Identifier, NonNegativeInt]
    projected_scores: dict[Identifier, NonNegativeInt]


class ReplayWindow(TimingWindow):
    latest_start_game_ms: NonNegativeInt | None = None
    status_reason: str | None = None


class ReplayView(Contract):
    outcome_preview: OutcomePreview | None = None
    session_id: Identifier
    cursor_game_ms: NonNegativeInt
    max_game_ms: NonNegativeInt
    at_end: bool = False
    checkpoints: list[ReplayCheckpoint]
    revealed_events: list[RevealedEventView]
    facts: ReplayFacts
    outcome_available: bool


class RecommendationView(Contract):
    created_cursor_game_ms: NonNegativeInt | None = None
    opportunity_id: Identifier | None = None
    recommendation_id: Identifier
    revision: PositiveInt
    kind: Literal["OBSERVATION", "CHECK", "ACTION_OPTION", "PLAN_REVISION"]
    goal: str
    lifecycle: Literal["PROPOSED", "ACTIVE", "SUPERSEDED", "EXPIRED", "REVOKED"]
    action_basis: Literal["PLAN_DERIVED", "DETERMINISTIC_RULE", "MODEL_DERIVED"] | None
    action_text: str
    reason_codes: list[str]
    withdrawal_reason: str | None
    latest_response_id: Identifier | None = None
    coach_response: Literal["PENDING", "ACKNOWLEDGED", "ACCEPTED", "DEFERRED", "REJECTED"]
    execution_status: Literal["UNKNOWN"]
    context_ref: ContextReference
    earliest_game_ms: NonNegativeInt | None
    latest_game_ms: NonNegativeInt | None
    record: Recommendation

    @model_validator(mode="after")
    def canonical_projection_matches(self):
        for name in ("recommendation_id", "revision", "kind", "goal", "lifecycle", "withdrawal_reason", "context_ref"):
            if getattr(self, name) != getattr(self.record, name):
                raise ValueError(f"Projection {name} contradicts the canonical recommendation")
        expected_basis = self.record.candidate_actions[0].action_basis if self.record.candidate_actions else None
        if self.action_basis != expected_basis:
            raise ValueError("Projection action_basis contradicts the canonical recommendation")
        return self


class ModelResultView(ModelResult):
    message: str


class ReviewView(Contract):
    next_pool: list[Identifier] | None = None
    map_id: Identifier
    game_no: PositiveInt
    winner_team_id: Identifier
    summary: str
    accepted_options: NonNegativeInt
    observed_executions: NonNegativeInt | None
    lessons: list[str]


class WorkspaceSnapshot(Contract):
    readiness: Readiness | None = None
    roster: RosterView | None = None
    series_projection: SeriesProjection | None = None
    later_map_meta: LaterMapMeta | None = None
    assessment: AssessmentView | None = None
    attached_scouting_findings: list[AttachedScoutingFinding] = Field(default_factory=list)
    revision_comparison: RevisionComparison | None = None
    review_adaptation: ReviewAdaptationView | None = None
    carried_adaptation: ReviewAdaptationView | None = None
    active_series_plan: PlanRevision | None = None
    schema_version: Literal["1.0"]
    workspace_id: Identifier
    synthetic: Literal[True]
    stage: Literal["DRAFT", "PLAN", "REPLAY", "REVIEW", "COMPLETE"]
    context: DecisionContext
    context_ref: ContextReference
    series: SeriesView
    ruleset: RulesetView
    draft: DraftView
    plan: PlanView | None
    replay: ReplayView | None
    recommendations: list[RecommendationView]
    timing_window: ReplayWindow | None
    model_result: ModelResultView
    review: ReviewView | None
    notice: str


class FixtureChampion(Contract):
    champion_id: Identifier
    name: str


class FixtureMetadata(Contract):
    schema_version: Literal["1.0"]
    fixture_id: Identifier
    synthetic: Literal[True]
    label: str
    description: str
    teams: list[TeamView]
    champions: list[FixtureChampion]
    draft_steps: PositiveInt


class CatalogChampion(Contract):
    id: str
    key: str = Field(pattern=r"^[1-9][0-9]{0,9}$")
    name: str
    image_url: str


class CatalogView(Contract):
    scope: Literal["current", "historical"]
    status: Literal["ready", "stale", "unavailable", "unknown_patch"]
    version: str | None
    locale: str
    checked_at: Timestamp | None
    champions: list[CatalogChampion]


class ObservedDraftAction(Contract):
    sequence: PositiveInt
    kind: Literal["pick", "ban"]
    team: str
    side: Literal["blue", "red"]
    champion: str


class ObservedTeam(Contract):
    name: str | None
    side: Literal["blue", "red"] | None
    observed_money: int | None


class RetrospectiveFrame(Contract):
    map_number: PositiveInt
    checkpoint: Literal["Draft in progress", "Opening draft", "Completed draft", "In game", "Map review",
                        "Blue side dragon by 10:00 — unknown", "Red side dragon by 10:00 — unknown",
                        "Blue side dragon by 10:00 — absence confirmed", "Red side dragon by 10:00 — absence confirmed"]
    file_line: PositiveInt
    clock_seconds: int | None
    phase: Literal["PREGAME", "IN_GAME", "FINISHED", "UNKNOWN"]
    teams: list[ObservedTeam]
    draft: list[ObservedDraftAction]
    previous_map_draft: list[ObservedDraftAction]
    winner: str | None
    dragon_observation: Literal["UNCONFIRMED", "CONFIRMED"] | None = None


class RetrospectiveView(Contract):
    schema_version: Literal["1.0"]
    session_id: Identifier
    generation: NonNegativeInt
    version: NonNegativeInt
    cursor: NonNegativeInt
    checkpoint_count: PositiveInt
    source_revision: str
    source_file_sha256: str
    context_hash: str
    availability: Literal["VIRTUAL_FILE_ORDER"]
    perspective: Literal["RETROSPECTIVE_OBSERVER"]
    team_visibility: Literal["UNVERIFIED"]
    official_pool: Literal["ABSTAIN_RULES_AND_UNIVERSE_UNVERIFIED"]
    frame: RetrospectiveFrame


ReplaySourceMode = Literal["SYNTHETIC", "HISTORICAL"]
PlaybackCommand = Literal["play", "pause", "speed_1", "speed_2", "earlier_cutoff", "later_cutoff"]


class StartTimedReplay(Contract):
    source: ReplaySourceMode


class ControlTimedReplay(Contract):
    command: PlaybackCommand


class TimedReplayView(Contract):
    session_id: Identifier
    source: ReplaySourceMode
    mode: Literal["REPLAY"]
    perspective: Literal["FICTIONAL_OBSERVER", "RETROSPECTIVE_OBSERVER"]
    availability: Literal["VIRTUAL_FILE_ORDER"]
    source_revision: str
    source_file_sha256: str
    cursor: NonNegativeInt
    speed: Literal[1, 2]
    status: Literal["PAUSED", "PLAYING", "EOF", "ERROR"]
    error: str | None
    frame: RetrospectiveFrame | None
    objective_review: bool = False


class RetrospectiveSeek(Contract):
    schema_version: Literal["1.0"]
    expected_version: NonNegativeInt
    context_hash: str
    idempotency_key: Identifier
    command: Literal["seek", "reset"]
    cursor: NonNegativeInt

    @model_validator(mode="after")
    def reset_at_start(self):
        if self.command == "reset" and self.cursor != 0:
            raise ValueError("Reset starts at the first checkpoint")
        return self


class DelayedSeriesTeam(Contract):
    team_id: Identifier
    name: str | None = Field(max_length=160)
    score: NonNegativeInt | None
    kills: NonNegativeInt | None


class DelayedSeriesSnapshot(Contract):
    started: bool = Field(strict=True)
    finished: bool = Field(strict=True)
    games_observed: NonNegativeInt
    teams: list[DelayedSeriesTeam]


DelayedSeriesFailure = Literal[
    "ACCESS_DENIED", "RATE_LIMITED", "TRANSPORT_UNAVAILABLE", "STATE_UNAVAILABLE", "INVALID_RESPONSE",
]


class DelayedSeriesView(Contract):
    schema_version: Literal["1.0"]
    mode: Literal["LOOPFEED", "DELAYED_ANALYSIS"] | None
    status: Literal["disabled", "key_missing", "waiting", "ready", "stale", "unavailable"]
    series_id: str | None = Field(pattern=r"^[0-9]{1,18}$")
    declared_source_delay_seconds: Literal[300] | None
    revision: NonNegativeInt
    last_successful_fetch_at: Timestamp | None
    last_successful_fetch_age_seconds: NonNegativeInt | None
    failure: DelayedSeriesFailure | None
    snapshot: DelayedSeriesSnapshot | None


StaffRole = Literal["COACH", "ANALYST", "VIEWER"]
AuthMode = Literal["LOCAL_LOOPBACK", "SHARED_STAFF", "ACCOUNTS_OIDC_EMAIL"]


class StaffPrincipalView(Contract):
    actor_id: Identifier
    display_name: str = Field(min_length=1, max_length=160)
    team_id: Identifier | None
    role: StaffRole


class AuthSessionRequest(Contract):
    token: str = Field(min_length=1, max_length=512)


class AuthStatusResponse(Contract):
    schema_version: Literal["1.0"]
    auth_mode: AuthMode
    authenticated: bool = Field(strict=True)
    principal: StaffPrincipalView | None
    allowed_operations: list[str]
    user_id: Identifier | None = None
    email: str | None = None
    memberships: list[TeamMembershipView] = Field(default_factory=list)
    google_oidc_enabled: bool = False
    email_registration_enabled: bool = False


class SendToWorkspaceResponse(Contract):
    blueprint: PlaybookBlueprintView
    workspace: WorkspaceSnapshot


HTTP_CONTRACTS = {model.__name__: model for model in (
    CreateWorkspaceRequest, WorkspaceCommand, ConfirmLineupRequest, NextMapRequest, AssessPlanRequest, ReviewAdaptRequest, DraftActionRequest, DraftLockRequest,
    ActivatePlanRequest, ReplayCommandRequest, CoachResponseRequest,
    WorkspaceSnapshot, FixtureMetadata, CatalogView, PatchLookup, RetrospectiveView, RetrospectiveSeek, DelayedSeriesView,
    StartTimedReplay, ControlTimedReplay, TimedReplayView,
    AttachedScoutingFinding, ScoutingTeamsResponse, ScoutingProfileResponse, DraftRangeResponse,
    PlanMonitorResponse, MonitorWindowDetailResponse, ReviewAdaptationView,
    AuthSessionRequest, AuthStatusResponse, EmailLoginRequest, EmailRegisterRequest, TeamSwitchRequest,
    OidcStartResponse, BlueprintListResponse, PlaybookBlueprintView, CreateBlueprintRequest,
    UpdateBlueprintRequest, BlueprintVersion, ForkBlueprintRequest, PublishBlueprintRequest,
    SendToWorkspaceRequest, SendToWorkspaceResponse,
    AgentAskRequest, AgentAnswerResponse,
    DraftForgeEvaluateRequest, DraftForgeEvaluateResponse, RosterComfortOverrideRequest,
    RosterComfortOverrides, RosterComfortOverrideView,
    KbStatusResponse, KbChampionsResponse, KbChampionRelationsResponse,
    SoloqSignalsResponse, ScrimImportRequest, ScrimListResponse, ScrimMetadata, ScrimDeleteResponse,
    OpsHealthResponse, PatchRegimesResponse, ResearchRunsResponse, WorkspaceExportRequest, WorkspaceExportResponse,
)}
