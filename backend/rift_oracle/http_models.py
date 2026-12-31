"""Typed HTTP projections and commands; domain records use canonical contracts."""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import AfterValidator, Field, StringConstraints, model_validator

from rift_contracts.models import (
    Contract, ContextReference, DecisionContext, Digest, Identifier, MapSelection, ModelResult,
    MissingReason, NonNegativeInt, PlanRevision, PositiveInt, Recommendation, RoleName, RoleTask,
    RoleTaskAudience, SeriesOrigin, Timestamp, TimingWindow, sanitize_stop_prefix,
)

from .assessment_models import AssessmentOperation, AssessmentView, PracticeSlot, RevisionComparison
from .clash_sync_models import (
    RiotClashSyncStatusResponse, RiotClashLinksResponse, RiotClashLinkSyncRequest,
    RiotClashLinkView, RiotClashDeleteResponse,
)
from .copilot_models import (
    BriefProjectionRequest, BriefProjectionResponse, CopilotChatRequest, CopilotChatResponse, CopilotStatusResponse, CopilotTestRequest,
    CopilotTestResponse, CopilotTranscribeRequest, CopilotTranscribeResponse,
)
from .clash_models import ClashPoolEvaluateRequest, ClashPoolEvaluateResponse
from .draft_forge_models import (
    DraftForgeEvaluateRequest, DraftForgeEvaluateResponse, RosterComfortOverrideRequest,
    RosterComfortOverrides, RosterComfortOverrideView,
)
from .draft_range_models import DraftRangeResponse
from .export_models import WorkspaceExportRequest, WorkspaceExportResponse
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
    HostedSessionView,
    HostedTeamInviteRequest,
)
from .research_lab_models import (
    H06PacketsResponse, H06Submission, H06ValidationResponse, ResearchComparison, ResearchPrefixRequest,
    ResearchRunsResponse, ResearchWorkspaceRequest,
)
from .roster_rules import ROLES, PlayerId, Readiness, RosterPlayer, RosterView
from .scrim_models import (
    ScrimCsvImportRequest, ScrimCsvImportResponse, ScrimDeleteResponse,
    ScrimImportRequest, ScrimListResponse, ScrimMetadata,
)
from .soloq_models import SoloqSignalsResponse
from .kb_models import (
    KbChampionRelationsResponse, KbChampionsResponse, KbMatchupsResponse, KbStatusResponse,
)
from .ops_models import DiscardedGamesSummary, OpsHealthResponse, PatchRegimesResponse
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


TeamName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80, pattern=r"^[^\x00-\x1f\x7f]+$")]
NoteText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500, pattern=r"^[^\x00]+$")]
ReasonText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300, pattern=r"^[^\x00]+$")]
TaskPhaseText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80, pattern=r"^[^\x00-\x1f\x7f]+$")]
TaskBodyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240, pattern=r"^[^\x00]+$")]


class PriorMapInput(Contract):
    game_no: int = Field(ge=1, le=4)
    winner_team_id: Identifier
    home_picks: list[Identifier] = Field(min_length=5, max_length=5)
    away_picks: list[Identifier] = Field(min_length=5, max_length=5)
    blue_team_id: Identifier | None = None


class ManualSeriesSetup(Contract):
    prior_maps: list[PriorMapInput] | None = Field(default=None, max_length=4)
    home_team_id: Identifier
    home_team_name: TeamName
    away_team_id: Identifier
    away_team_name: TeamName
    staff_team_id: Identifier
    series_format: Literal["BO3", "BO5"] = "BO3"
    patch_id: Identifier
    ruleset_id: Identifier = "fearless-bo3-v1"
    blue_team_id: Identifier | None = None
    first_pick_team_id: Identifier | None = None
    champion_pool: list[Identifier] | None = None
    roster: list[RosterPlayer] | None = Field(default=None, min_length=5, max_length=15)
    starter_ids: list[PlayerId] | None = Field(default=None, min_length=5, max_length=5)

    @model_validator(mode="after")
    def validate_manual_setup(self):
        if self.home_team_id.casefold() == self.away_team_id.casefold():
            raise ValueError("home_team_id and away_team_id must be distinct case-insensitively.")
        valid_teams = (self.home_team_id, self.away_team_id)
        wins = dict.fromkeys(valid_teams, 0)
        spent: set[str] = set()
        for number, game in enumerate(self.prior_maps or [], 1):
            if game.game_no != number:
                raise ValueError("Prior maps must be consecutive from Game 1.")
            if game.winner_team_id not in wins or game.blue_team_id not in (*valid_teams, None):
                raise ValueError("Prior winner and Blue side must belong to this series.")
            wins[game.winner_team_id] += 1
            if max(wins.values()) >= (2 if self.series_format == "BO3" else 3):
                raise ValueError("Cannot start another game after a series clinch.")
            spent.update(game.home_picks + game.away_picks)
            if len(spent) != 10 * number:
                raise ValueError("Fearless picks must be unique across both teams and all maps.")
        if self.champion_pool is not None and not spent.issubset(self.champion_pool):
            raise ValueError("All earlier picks must belong to the series pool.")
        if self.staff_team_id not in valid_teams:
            raise ValueError("staff_team_id must be either home_team_id or away_team_id.")
        if self.blue_team_id is not None and self.blue_team_id not in valid_teams:
            raise ValueError("blue_team_id must be either home_team_id or away_team_id.")
        if self.first_pick_team_id is not None and self.first_pick_team_id not in valid_teams:
            raise ValueError("first_pick_team_id must be either home_team_id or away_team_id.")
        if self.champion_pool is not None:
            min_pool = 40 if self.series_format == "BO3" else 60
            if len(set(self.champion_pool)) != len(self.champion_pool):
                raise ValueError("champion_pool must contain distinct champion IDs.")
            if len(self.champion_pool) < min_pool:
                raise ValueError(f"champion_pool requires at least {min_pool} distinct champions for {self.series_format}.")
        if self.starter_ids is not None and self.roster is None:
            raise ValueError("starter_ids requires an initial roster.")
        if self.roster is not None:
            if len({p.player_id.casefold() for p in self.roster}) != len(self.roster):
                raise ValueError("Roster player_ids must be distinct case-insensitively.")
            if self.champion_pool is not None:
                allowed = set(self.champion_pool)
                if any(not set(p.champion_ids).issubset(allowed) for p in self.roster):
                    raise ValueError("Roster champion_ids must belong to the series champion_pool.")
            if self.starter_ids is not None:
                if len(set(self.starter_ids)) != 5:
                    raise ValueError("starter_ids must list five distinct players.")
                starters = [p for p in self.roster if p.player_id in self.starter_ids]
                if len(starters) != 5 or {p.role for p in starters} != set(ROLES):
                    raise ValueError("starter_ids must confirm one registered player per role, five in total.")
        return self


class CreateWorkspaceRequest(Contract):
    origin: SeriesOrigin = "SYNTHETIC"
    fixture_id: Identifier = "connected-two-map-v1"
    manual_setup: ManualSeriesSetup | None = None
    schema_version: Literal["1.0"]
    idempotency_key: Identifier

    @model_validator(mode="after")
    def validate_origin(self):
        if self.origin == "MANUAL" and self.manual_setup is None:
            raise ValueError("manual_setup is required when origin is MANUAL.")
        if self.origin == "SYNTHETIC" and self.manual_setup is not None:
            raise ValueError("manual_setup is forbidden when origin is SYNTHETIC.")
        if self.fixture_id == "practice-cloud9-g2" and self.manual_setup and self.manual_setup.prior_maps:
            raise ValueError("The practice preset supplies its own map history.")
        if self.origin == "GRID_IMPORT":
            raise ValueError("GRID_IMPORT workspaces cannot be created via this endpoint.")
        return self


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


class PatchMapLineupRequest(WorkspaceCommand):
    players: list[RosterPlayer] | None = Field(default=None, min_length=5, max_length=15)
    starter_ids: list[PlayerId] | None = Field(default=None, min_length=5, max_length=5)
    substitutions: dict[RoleName, PlayerId] | None = None

    @model_validator(mode="after")
    def validate_lineup_patch(self):
        if (self.starter_ids is None) == (self.substitutions is None):
            raise ValueError("Provide either starter_ids or substitutions, not both.")
        if self.substitutions is not None and not self.substitutions:
            raise ValueError("substitutions must specify at least one role change.")
        return self


class NextMapRequest(WorkspaceCommand):
    reserve_pick: Identifier | None = None
    blue_team_id: Identifier | None = None
    first_pick_team_id: Identifier | None = None


class MapNote(Contract):
    note_id: Identifier
    map_no: PositiveInt
    game_ms: NonNegativeInt | None = None
    text: NoteText
    source: Literal["MONITOR", "MANUAL"]
    carry_to_next: bool = False
    created_by: Identifier
    updated_at: Timestamp


class MapNoteRequest(WorkspaceCommand):
    note_id: Identifier | None = None
    game_ms: NonNegativeInt | None = None
    text: NoteText
    source: Literal["MONITOR", "MANUAL"] = "MANUAL"
    carry_to_next: bool = False


class RoleTaskInput(Contract):
    source_note_id: Identifier | None = None
    task_id: Identifier | None = None
    role: RoleName
    phase: TaskPhaseText
    trigger: TaskBodyText
    fallback: Annotated[TaskBodyText, AfterValidator(sanitize_stop_prefix)]
    audience: RoleTaskAudience = "STAFF_ONLY"
    revoke: bool = False


class RoleTaskRequest(WorkspaceCommand, RoleTaskInput):
    pass


ReviewedTaskText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=4, max_length=180, pattern=r"^[^\x00]+$")]


class ReviewedRoleTask(RoleTaskInput):
    trigger: ReviewedTaskText
    fallback: Annotated[ReviewedTaskText, AfterValidator(sanitize_stop_prefix)]


class RoleTaskBatchRequest(WorkspaceCommand):
    tasks: list[ReviewedRoleTask] = Field(min_length=1, max_length=5)
    revoke_active_brief: bool = False


class ResultCorrection(Contract):
    correction_id: Identifier
    map_no: PositiveInt
    previous_winner_team_id: Identifier
    new_winner_team_id: Identifier
    reason: ReasonText
    recorded_by: Identifier
    recorded_at: Timestamp


class RecordMapResultRequest(WorkspaceCommand):
    winner_team_id: Identifier
    reason: ReasonText | None = None


class BriefSnapshot(Contract):
    brief_id: Identifier
    map_no: PositiveInt
    plan_version: PositiveInt
    brief_version: PositiveInt
    issued_by: Identifier
    issued_at: Timestamp
    context_hash: Digest
    status: Literal["ACTIVE", "SUPERSEDED", "REVOKED"]
    revoked_at: Timestamp | None = None
    revoked_reason: str | None = None


class IssueBriefRequest(WorkspaceCommand):
    pass


class RevokeBriefRequest(WorkspaceCommand):
    reason: ReasonText | None = None


class DualBriefExportResponse(Contract):
    export_id: Identifier
    brief_id: Identifier
    brief_version: PositiveInt
    map_no: PositiveInt
    audience: Literal["staff", "player"]
    format: Literal["md", "html", "chat"]
    context_hash: Digest
    content: str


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


class CoachPlanEdits(Contract):
    series_intent: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=280, pattern=r"^[^\x00]+$")]
    win_condition: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=220, pattern=r"^[^\x00]+$")]
    map_objectives: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160, pattern=r"^[^\x00]+$")]] = Field(min_length=1, max_length=5)
    fallback_plan: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=220, pattern=r"^[^\x00]+$")]


class ActivatePlanRequest(WorkspaceCommand):
    edits: CoachPlanEdits | None = None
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


class ExecutionObservationRequest(WorkspaceCommand):
    """A coach attests to seeing this specific action at the current replay cursor."""
    expected_response_id: Identifier
    observed_action_id: Identifier
    game_ms: NonNegativeInt
    source: Literal["COACH_REPLAY_OBSERVATION"]


class TeamView(Contract):
    team_id: Identifier
    name: str
    score: NonNegativeInt


class CompletedMapView(Contract):
    history_basis: Literal["STAFF_ATTESTED"] | None = None
    blue_team_id: Identifier | None = None
    selection: MapSelection | None = None
    map_id: Identifier
    game_no: PositiveInt
    winner_team_id: Identifier
    picks: dict[str, list[str]]
    bans: list[str] | None
    confirmed_at: Timestamp
    corrections: list[ResultCorrection] = Field(default_factory=list)


class SeriesBackup(Contract):
    saved_at: Timestamp
    successor_id: Identifier
    restored_at: Timestamp | None = None


class SeriesSummary(Contract):
    workspace_id: Identifier
    label: str
    score: str
    game_no: PositiveInt
    patch_id: str | None
    stage: str
    saved_at: Timestamp


class PracticeSeriesItem(SeriesSummary):
    state_version: NonNegativeInt


class PracticeSeriesListResponse(Contract):
    entries: list[PracticeSeriesItem]


class SavedSeriesItem(PracticeSeriesItem):
    origin: Literal["MANUAL", "SYNTHETIC"]
    fixture_id: Identifier
    is_practice: bool
    restored: bool
    max_games: PositiveInt


class SavedSeriesListResponse(Contract):
    entries: list[SavedSeriesItem]
    has_more: bool


class SeriesHistoryItem(SeriesSummary):
    status: Literal["BACKUP", "ACTIVE", "RESTORED"]


class SeriesHistory(Contract):
    entries: list[SeriesHistoryItem]
    has_more: bool


class SeriesView(Contract):
    backup: SeriesBackup | None = None
    reset_from: Identifier | None = None
    practice_source_id: Identifier | None = None
    origin: SeriesOrigin = "SYNTHETIC"
    fixture_id: Identifier = "connected-two-map-v1"
    max_games: PositiveInt = 3
    reachable_games: list[PositiveInt] = Field(default_factory=list)
    series_id: Identifier
    label: str
    game_no: PositiveInt
    wins_required: PositiveInt
    teams: list[TeamView]
    completed_maps: list[CompletedMapView]
    result_corrections: list[ResultCorrection] = Field(default_factory=list)


class RulesetView(Contract):
    ruleset_id: Identifier
    label: str
    provenance: Literal["SYNTHETIC_FIXTURE", "CUSTOM_SIMULATION", "OFFICIAL_SOURCE"]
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


class PracticePreview(DraftView):
    assignments: dict[str, list[PracticeSlot]]
    preview_hash: str


class PracticeCopyRequest(DraftLockRequest):
    preview_hash: str | None = Field(default=None, pattern=r"^sha256:[0-9a-f]{64}$")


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
    execution_status: Literal["UNKNOWN", "COACH_OBSERVED"]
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


class StaffActionHistoryEntry(Contract, frozen=True):
    action_id: Identifier
    parent_action_id: Identifier | None = None
    kind: Literal["DRAFT_ACTION", "DRAFT_CORRECTION", "PLAN_ACTIVATION", "ROLE_TASK_BATCH",
                  "BRIEF_ISSUED", "BRIEF_REVOKED", "RESULT_RECORDED", "RESULT_CORRECTED", "EXECUTION_OBSERVED"]
    decision_state: Literal["CONFIRMED", "CORRECTED", "REVOKED", "OBSERVED"]
    map_no: PositiveInt
    actor_id: Identifier
    recorded_at: Timestamp
    source_revision: NonNegativeInt
    context_hash: Digest
    summary: str = Field(min_length=1, max_length=280)


class WorkspaceSnapshot(Contract):
    staff_action_history: list[StaffActionHistoryEntry] = Field(default_factory=list)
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
    map_notes: list[MapNote] = Field(default_factory=list)
    carried_notes: list[MapNote] = Field(default_factory=list)
    briefs: list[BriefSnapshot] = Field(default_factory=list)
    active_brief: BriefSnapshot | None = None
    schema_version: Literal["1.0"]
    workspace_id: Identifier
    synthetic: bool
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


class ChampionSpellView(Contract):
    image_url: str | None = None
    slot: Literal["Q", "W", "E", "R"]
    id: str
    name: str
    description: str
    cooldown_burn: str
    cost_burn: str
    range_burn: str
    maxrank: PositiveInt


class ChampionPassiveView(Contract):
    image_url: str | None = None
    name: str
    description: str


class ChampionStatsView(Contract):
    hp: float
    hp_per_level: float
    mp: float
    mp_per_level: float
    movespeed: float
    armor: float
    armor_per_level: float
    spellblock: float
    spellblock_per_level: float
    attackrange: float
    attackdamage: float
    attackdamage_per_level: float
    attackspeed: float
    attackspeed_per_level: float


class ChampionMechanicalProfile(Contract):
    range_band: Literal["MELEE", "MID_RANGE", "LONG_RANGE"]
    resource: str
    ultimate_cooldown: str
    basic_cooldowns: dict[Literal["Q", "W", "E"], str]


class ChampionKitView(Contract):
    champion_id: str
    key: str
    name: str
    title: str
    tags: list[str]
    partype: str
    stats: ChampionStatsView
    passive: ChampionPassiveView
    spells: list[ChampionSpellView] = Field(min_length=4, max_length=4)
    profile: ChampionMechanicalProfile

    @model_validator(mode="after")
    def check_slots(self):
        if [s.slot for s in self.spells] != list("QWER"):
            raise ValueError("Expected ordered Q, W, E and R spells")
        return self


class ChampionKitResponse(Contract):
    status: Literal["ready", "kit_unavailable"]
    version: str | None
    locale: str
    catalog_status: Literal["ready", "stale", "unavailable", "unknown_patch"]
    checked_at: Timestamp | None
    kit: ChampionKitView | None


class MechanicalChangeItem(Contract):
    category: Literal["STAT", "SPELL_COOLDOWN", "SPELL_COST", "SPELL_RANGE"]
    field: str
    before: float | str
    after: float | str


class ChampionPatchDiffItem(Contract):
    champion_id: str
    name: str
    changes: list[MechanicalChangeItem]


class CatalogPatchDiffResponse(Contract):
    status: Literal["ready", "insufficient_editions", "champion_unavailable", "unavailable"]
    locale: str
    cached_versions: list[str]
    from_version: str | None
    to_version: str | None
    champions: list[ChampionPatchDiffItem]


class TacticalWindowItem(Contract, frozen=True):
    event: str
    timing: str
    note: str


class TacticalPhaseAnchor(Contract, frozen=True):
    phase: Literal["EARLY_GAME", "MID_GAME", "LATE_GAME", "OBJECTIVE_SETUP"]
    timing: str
    focus: str


class TacticalRulesetResponse(Contract, frozen=True):
    version: str
    patch: str | None
    provenance: Literal["curated_competitive_reference"]
    verification_note: str
    windows: tuple[TacticalWindowItem, ...]
    phases: tuple[TacticalPhaseAnchor, ...]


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
    replay_warnings: list[str] = Field(default_factory=list)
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
AuthMode = Literal["LOCAL_LOOPBACK", "SHARED_STAFF", "ACCOUNTS_OIDC_EMAIL", "HOSTED_TEAM"]


class StaffPrincipalView(Contract):
    actor_id: Identifier
    display_name: str = Field(min_length=1, max_length=160)
    team_id: Identifier | None
    role: StaffRole | None


class AuthSessionRequest(Contract):
    token: str = Field(min_length=1, max_length=512)


class PublicGameTwoSample(Contract):
    as_of: Timestamp
    maps: PositiveInt
    picked: NonNegativeInt
    k_picked: NonNegativeInt
    n_open: PositiveInt
    first_turn_k: NonNegativeInt


class AuthStatusResponse(Contract):
    flyquest_jayce: PublicGameTwoSample | None = None
    schema_version: Literal["1.0"]
    auth_mode: AuthMode
    authenticated: bool = Field(strict=True)
    public_free_tier_enabled: bool = False
    principal: StaffPrincipalView | None
    allowed_operations: list[str]
    user_id: Identifier | None = None
    email: str | None = None
    memberships: list[TeamMembershipView] = Field(default_factory=list)
    grants: list[str] = Field(default_factory=list)
    google_oidc_enabled: bool = False
    email_registration_enabled: bool = False


class SendToWorkspaceResponse(Contract):
    blueprint: PlaybookBlueprintView
    workspace: WorkspaceSnapshot


HTTP_CONTRACTS = {model.__name__: model for model in (
    ManualSeriesSetup, CreateWorkspaceRequest, WorkspaceCommand, ConfirmLineupRequest, PatchMapLineupRequest,
    NextMapRequest, AssessPlanRequest, ReviewAdaptRequest, DraftActionRequest, DraftLockRequest, PracticeCopyRequest, PracticePreview,
    MapNote, MapNoteRequest, RoleTask, RoleTaskInput, RoleTaskRequest, RoleTaskBatchRequest, ResultCorrection, RecordMapResultRequest,
    BriefSnapshot, IssueBriefRequest, RevokeBriefRequest, DualBriefExportResponse,
    ActivatePlanRequest, ReplayCommandRequest, CoachResponseRequest, ExecutionObservationRequest,
    WorkspaceSnapshot, SeriesHistory, PracticeSeriesListResponse, SavedSeriesListResponse, FixtureMetadata, CatalogView, PatchLookup, RetrospectiveView, RetrospectiveSeek, DelayedSeriesView,
    StartTimedReplay, ControlTimedReplay, TimedReplayView,
    AttachedScoutingFinding, ScoutingTeamsResponse, ScoutingProfileResponse, DraftRangeResponse,
    PlanMonitorResponse, MonitorWindowDetailResponse, ReviewAdaptationView,
    AuthSessionRequest, AuthStatusResponse, EmailLoginRequest, EmailRegisterRequest, TeamSwitchRequest,
    HostedRedeemTicketRequest, HostedRecoverRequest, HostedEndSessionRequest, HostedOkResponse,
    HostedSessionView, HostedSessionsResponse, HostedTeamInviteRequest, HostedInviteResponse,
    HostedMemberUpdateRequest, HostedMemberView, HostedMembersResponse,
    OidcStartResponse, BlueprintListResponse, PlaybookBlueprintView, CreateBlueprintRequest,
    UpdateBlueprintRequest, BlueprintVersion, ForkBlueprintRequest, PublishBlueprintRequest,
    SendToWorkspaceRequest, SendToWorkspaceResponse,
    AgentAskRequest, AgentAnswerResponse,
    DraftForgeEvaluateRequest, DraftForgeEvaluateResponse, RosterComfortOverrideRequest,
    RosterComfortOverrides, RosterComfortOverrideView,
    KbStatusResponse, KbChampionsResponse, KbChampionRelationsResponse, KbMatchupsResponse,
    SoloqSignalsResponse, ScrimImportRequest, ScrimCsvImportRequest, ScrimCsvImportResponse,
    ScrimListResponse, ScrimMetadata, ScrimDeleteResponse,
    H06PacketsResponse, H06Submission, H06ValidationResponse,
    ResearchComparison, ResearchPrefixRequest, ResearchWorkspaceRequest,
    DiscardedGamesSummary, OpsHealthResponse, PatchRegimesResponse, ResearchRunsResponse, WorkspaceExportRequest, WorkspaceExportResponse,
    ClashPoolEvaluateRequest, ClashPoolEvaluateResponse,
    RiotClashSyncStatusResponse, RiotClashLinksResponse, RiotClashLinkSyncRequest,
    RiotClashLinkView, RiotClashDeleteResponse,
    ChampionKitResponse, CatalogPatchDiffResponse, TacticalRulesetResponse,
    BriefProjectionRequest, BriefProjectionResponse, CopilotChatRequest, CopilotChatResponse, CopilotStatusResponse, CopilotTestRequest,
    CopilotTestResponse, CopilotTranscribeRequest, CopilotTranscribeResponse,
)}
