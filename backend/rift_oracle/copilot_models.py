"""Staff copilot transport. Credentials never belong to a request model."""
from typing import Annotated, Literal

from pydantic import AfterValidator, Field, StringConstraints, model_validator

from rift_contracts.models import Contract, Identifier, NonNegativeInt

from .kb_models import Cohort
from .clash_models import ClashChampionEntry, ClashFormat, ClashPoolEvaluateRequest

CopilotProviderId = Literal["openai", "anthropic", "gemini"]


def _safe_model(value: str) -> str:
    if ".." in value or value.lower().startswith(("sk-", "aiza", "bearer")):
        raise ValueError("Invalid model ID.")
    return value


ModelName = Annotated[
    str, StringConstraints(min_length=1, max_length=128, pattern=r"^[a-zA-Z0-9_][a-zA-Z0-9_.-]*$"),
    AfterValidator(_safe_model),
]
MAX_AUDIO = 1536 * 1024


class CopilotProvider(Contract):
    provider: CopilotProviderId
    default_model: ModelName
    suggested_models: list[ModelName]
    supports_stt: bool


class CopilotStatusResponse(Contract):
    demo_enabled: bool
    demo_provider: CopilotProviderId | None
    demo_model: ModelName | None
    demo_daily_limit: NonNegativeInt
    demo_remaining_today: NonNegativeInt
    supported_providers: list[CopilotProvider]
    deterministic_available: Literal[True] = True


class CopilotTestRequest(Contract):
    provider: CopilotProviderId
    model: ModelName | None = None


class CopilotTestResponse(Contract):
    ok: bool
    provider: CopilotProviderId
    model: ModelName
    latency_ms: NonNegativeInt
    supports_stt: bool
    detail: str


class CopilotTranscribeRequest(Contract):
    audio_base64: str = Field(max_length=MAX_AUDIO * 4 // 3)
    mime_type: Literal["audio/webm", "audio/mp4", "audio/ogg", "audio/wav", "audio/mpeg"]
    workspace_id: Identifier | None = None
    provider: CopilotProviderId | None = None
    model: ModelName | None = None
    mode: Literal["byok", "demo"]


class CopilotTranscribeResponse(Contract):
    transcript: str
    provider: CopilotProviderId
    stt_mode: Literal["byok", "demo"]
    duration_ms: NonNegativeInt


class CopilotMessage(Contract):
    role: Literal["user", "assistant"]
    content: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


CopilotViewTarget = Literal[
    "meta", "matchups", "scouting", "signals", "clash", "forge", "playbook",
    "draft", "strategy", "replay", "review", "research",
]
CopilotSortBy = Literal["PRESENCE", "WIN_RATE", "BLIND_PICK", "SYNERGY", "STRUCTURAL_FIT", "COACH_COMFORT"]
CopilotRole = Literal["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT"]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
Bullet = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
PhasePoints = Annotated[list[Bullet], Field(min_length=1, max_length=3)]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Rationale = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class CopilotChampionRef(Contract):
    champion_id: Identifier
    champion_name: Name


class CopilotForgeSlot(CopilotChampionRef):
    role: CopilotRole


class CopilotProposedRoleTask(Contract):
    role: CopilotRole
    phase: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=64, pattern=r"^[^\x00-\x1f\x7f]+$")]
    trigger: Annotated[str, StringConstraints(strip_whitespace=True, min_length=4, max_length=180)]
    fallback: Annotated[str, StringConstraints(strip_whitespace=True, min_length=4, max_length=180)]
    audience: Literal["PLAYER_VISIBLE", "STAFF_ONLY"] = "PLAYER_VISIBLE"


class TacticalBriefDraft(Contract):
    title: str = Field(min_length=4, max_length=120)
    coach_directive: str = Field(min_length=4, max_length=220)
    draft_plan: list[Bullet] = Field(min_length=1, max_length=4)
    early_game: PhasePoints
    mid_game: PhasePoints
    late_game: PhasePoints
    vision_and_river: PhasePoints
    macro_and_micro: PhasePoints
    caveats: list[Annotated[str, Field(min_length=1, max_length=180)]] = Field(max_length=4)


class CopilotNavigateAction(Contract):
    kind: Literal["navigate_ui"]
    view: CopilotViewTarget
    observer_target: Literal["timed-replay", "delayed-analysis", "retrospective"] | None = None
    label: Label
    rationale: Rationale
    patch_filter: Name | None = None
    opponent_filter: Label | None = None
    role_filter: CopilotRole | None = None
    sort_by: CopilotSortBy | None = None
    champion_search: Name | None = None
    matchup_mode: Literal["1v1", "2v2"] | None = None
    matchup_lane: Literal["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT", "BOT_2V2", "MID_JGL_2V2"] | None = None
    opponent_champion: Name | None = None
    ally_partner_champion: Name | None = None
    opponent_partner_champion: Name | None = None
    league_filter: Cohort | None = None
    from_patch: Name | None = None
    to_patch: Name | None = None
    auto_apply: bool = False


class CopilotForgeLineupAction(Contract):
    kind: Literal["propose_forge_lineup"]
    label: Label
    rationale: Rationale
    ally_slots: list[CopilotForgeSlot] = Field(max_length=5)
    enemy_slots: list[CopilotForgeSlot] = Field(max_length=5)
    priority_bans: list[CopilotChampionRef] = Field(default_factory=list, max_length=5)


class CopilotDraftStepAction(Contract):
    kind: Literal["propose_draft_step"]
    action_type: Literal["BAN", "PICK"]
    team_id: Identifier
    team_name: Name
    champion_id: Identifier
    champion_name: Name
    rationale: Rationale


class CopilotPlanDraftAction(Contract):
    kind: Literal["propose_plan_draft"]
    label: Label
    series_intent: str = Field(min_length=1, max_length=280)
    win_condition: str = Field(min_length=1, max_length=220)
    map_objectives: list[Bullet] = Field(min_length=1, max_length=5)
    fallback_plan: str = Field(min_length=1, max_length=220)
    rationale: Rationale


class CopilotRoleTasksAction(Contract):
    kind: Literal["propose_role_tasks"]
    label: Label
    tasks: list[CopilotProposedRoleTask] = Field(min_length=1, max_length=5)
    rationale: Rationale


CopilotActionProposal = Annotated[
    CopilotNavigateAction | CopilotForgeLineupAction | CopilotDraftStepAction |
    CopilotPlanDraftAction | CopilotRoleTasksAction,
    Field(discriminator="kind"),
]


class CopilotThreadContext(Contract):
    champion_ids: list[Identifier] = Field(default_factory=list, max_length=5)
    role: CopilotRole | None = None
    opponent_team: Label | None = None
    active_subject_view: CopilotViewTarget | None = None
    workspace_id: Identifier | None = None
    context_id: Identifier | None = None
    actor_scope: Identifier | None = None


class CopilotClashRole(Contract):
    role: CopilotRole
    champions: list[ClashChampionEntry] = Field(max_length=12)


class CopilotClashContext(Contract):
    format: ClashFormat
    roles: list[CopilotClashRole] = Field(min_length=1, max_length=5)
    planned_bans: list[Identifier] = Field(default_factory=list, max_length=10)
    enemy_target_bans: list[Identifier] = Field(default_factory=list, max_length=5)

    def evaluation(self):
        return ClashPoolEvaluateRequest(format=self.format, roster=[r.model_dump() for r in self.roles],
                                        planned_bans=self.planned_bans, enemy_target_bans=self.enemy_target_bans)

    @model_validator(mode="after")
    def validate_pool(self):
        self.evaluation()
        return self


class CopilotForgeContext(Contract):
    ally_slots: list[CopilotForgeSlot] = Field(default_factory=list, max_length=5)
    enemy_slots: list[CopilotForgeSlot] = Field(default_factory=list, max_length=5)
    candidate_id: Identifier | None = None
    role: CopilotRole | None = None
    league: Cohort = "ALL_TIER1"
    from_patch: Name | None = None
    to_patch: Name | None = None

    @model_validator(mode="after")
    def unique_slots(self):
        ids = [s.champion_id for s in self.ally_slots + self.enemy_slots]
        if self.candidate_id:
            ids.append(self.candidate_id)
        if not ids or len(ids) != len(set(ids)):
            raise ValueError("Choose distinct champions for a simulation.")
        for slots in (self.ally_slots, self.enemy_slots):
            if len({s.role for s in slots}) != len(slots):
                raise ValueError("Choose one champion per role.")
        return self


class CopilotChatRequest(Contract):
    forge_context: CopilotForgeContext | None = None
    thread_context: CopilotThreadContext | None = None
    clash_context: CopilotClashContext | None = None
    requested_intent: Literal["auto", "tactical_brief", "draft_plan", "role_tasks", "navigate"] = "auto"
    messages: list[CopilotMessage] = Field(min_length=1, max_length=12)
    workspace_id: Identifier | None = None
    context_id: Identifier | None = None
    active_view: Identifier | None = None
    mode: Literal["auto", "byok", "demo", "deterministic"] = "auto"
    provider: CopilotProviderId | None = None
    model: ModelName | None = None

    @model_validator(mode="after")
    def last_question(self):
        if self.forge_context and self.clash_context:
            raise ValueError("Choose a single simulation context.")
        if self.messages[-1].role != "user":
            raise ValueError("A coach question is required.")
        return self


VerifierRuleFamily = Literal["numeric_binding", "mechanic_support", "scope_or_horizon", "vision_or_perspective",
                             "forecast_or_execution", "forbidden_or_format", "brief_validation"]


class CopilotChatResponse(Contract):
    resolved_context: CopilotThreadContext | None = None
    reply: str
    mode_used: Literal["byok", "demo", "deterministic"]
    provider: CopilotProviderId | None
    grounding_status: Literal["VERIFIED", "FALLBACK_DETERMINISTIC"]
    citations: list[str]
    context_id: Identifier | None
    demo_remaining_today: NonNegativeInt
    fallback_reason: str | None
    fallback_code: Literal["REPLY_TOO_LONG", "REPLY_UNVERIFIED", "BRIEF_UNVERIFIED", "TURN_CONFLICT",
                           "PROVIDER_UNAVAILABLE", "DEMO_UNAVAILABLE", "UNAVAILABLE_SCOPE"] | None = None
    verifier_rule_family: VerifierRuleFamily | None = None
    proposed_actions: list[CopilotActionProposal] = Field(default_factory=list, max_length=4)
    tactical_brief: TacticalBriefDraft | None = None
