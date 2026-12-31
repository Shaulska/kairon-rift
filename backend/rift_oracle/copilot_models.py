"""Staff copilot transport. Credentials never belong to a request model."""
from typing import Annotated, Literal

from pydantic import AfterValidator, Field, StringConstraints, model_validator

from rift_contracts.models import ContextReference, Contract, Identifier, NonNegativeInt

from .kb_models import Cohort, MatchupLane, Role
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


ProviderFallback = Literal["PROVIDER_UNAVAILABLE", "PROVIDER_OVERLOADED", "PROVIDER_TIMEOUT",
                           "PROVIDER_NETWORK_ERROR", "PROVIDER_RESPONSE_TOO_LARGE", "PROVIDER_EMPTY_RESPONSE",
                           "PROVIDER_SAFETY_BLOCKED", "PROVIDER_REDACTED"]


class CopilotTestResponse(Contract):
    ok: bool
    credentials_ok: bool
    generation_ok: bool
    stt_supported: bool
    failure_code: ProviderFallback | Literal["PROVIDER_AUTH_FAILED", "INVALID_MODEL", "PROVIDER_BAD_REQUEST",
                                             "PROVIDER_RATE_LIMITED"] | None = None
    provider: CopilotProviderId
    model: ModelName
    latency_ms: NonNegativeInt
    supports_stt: bool
    detail: str


CopilotViewTarget = Literal[
    "meta", "matchups", "scouting", "signals", "clash", "forge", "playbook",
    "draft", "strategy", "replay", "review", "research",
]


class CopilotSpeechContext(Contract):
    active_view: CopilotViewTarget
    patch: Annotated[str, StringConstraints(pattern=r"^[0-9]{1,3}\.[0-9]{1,3}$")] | None = None
    build: Annotated[str, StringConstraints(pattern=r"^[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,10}$")] | None = None
    blue_picks: list[Identifier] = Field(default_factory=list, max_length=5)
    red_picks: list[Identifier] = Field(default_factory=list, max_length=5)
    bans: list[Identifier] = Field(default_factory=list, max_length=10)
    selected_pair: list[Identifier] = Field(default_factory=list, max_length=4)
    entities: list[Annotated[str, StringConstraints(max_length=64)]] = Field(default_factory=list, max_length=12)
    language_hint: Literal["auto", "en", "ru", "ko", "es", "pt", "fr", "de", "pl", "tr", "vi", "ja", "zh"] | None = None


class CopilotTranscribeRequest(Contract):
    screen_context: CopilotSpeechContext | None = None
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
    audience: Literal["PLAYER_VISIBLE", "STAFF_ONLY"] = "STAFF_ONLY"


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


BriefAudience = Literal["STAFF_DRAFT", "PLAYER_SAFE"]


def _plain(value: str) -> str:
    if not value.strip() or any(not ch.isprintable() or ch in "<>[]" for ch in value):
        raise ValueError("Use one line of plain text without markup or links.")
    return value


BriefLabel = Annotated[str, Field(min_length=1, max_length=80), AfterValidator(_plain)]
BriefLine = Annotated[str, Field(min_length=1, max_length=180), AfterValidator(_plain)]
BriefRef = Annotated[str, Field(pattern=r"^[a-zA-Z0-9._:-]{1,80}$")]
BriefRoles = Annotated[list[CopilotRole], Field(max_length=5)]


class CopilotBriefRequest(Contract):
    template: Literal["default_tactical", "custom"] | None = None
    audience: BriefAudience = "STAFF_DRAFT"
    role_ids: BriefRoles = Field(default_factory=list)
    format_hint: BriefLabel | None = None
    exact_item_count: int | None = Field(default=None, ge=1, le=12)
    exact_line_count: int | None = Field(default=None, ge=1, le=12)
    constraints: list[BriefLine] = Field(default_factory=list, max_length=12)


class DefaultTacticalBriefDraft(Contract):
    template: Literal["default_tactical"]
    audience: Literal["STAFF_DRAFT"]
    body: TacticalBriefDraft


class BriefTextNode(Contract):
    kind: Literal["fact", "conditional_option", "coach_instruction", "label"]
    text: BriefLine
    refs: list[BriefRef] = Field(default_factory=list, max_length=4)
    prerequisites: BriefLine | None = None
    fallback: BriefLine | None = None


class BriefUnavailableCell(Contract):
    unavailable_reason: BriefLine


BriefCell = BriefTextNode | BriefUnavailableCell
BriefItems = Annotated[list[BriefTextNode], Field(min_length=1, max_length=12)]


class ParagraphBlock(Contract):
    kind: Literal["paragraph"]
    lines: BriefItems


class BulletsBlock(Contract):
    kind: Literal["bullets"]
    items: BriefItems


class ChecklistBlock(Contract):
    kind: Literal["checklist"]
    ordered: bool
    items: BriefItems


class TableBlock(Contract):
    kind: Literal["table"]
    columns: list[BriefLabel] = Field(min_length=2, max_length=5)
    row_labels: list[BriefLabel] = Field(min_length=1, max_length=10)
    rows: list[Annotated[list[BriefCell], Field(min_length=2, max_length=5)]] = Field(min_length=1, max_length=10)

    @model_validator(mode="after")
    def dimensions(self):
        if len(self.rows) != len(self.row_labels) or any(len(row) != len(self.columns) for row in self.rows):
            raise ValueError("Supply a row label and one cell per column for every row.")
        return self


BriefLeaf = Annotated[ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock, Field(discriminator="kind")]


class GroupBlock(Contract):
    kind: Literal["group"]
    label: BriefLabel
    blocks: list[BriefLeaf] = Field(min_length=1, max_length=4)


class CustomBriefSection(Contract):
    heading: BriefLabel | None = None
    blocks: list[Annotated[ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
                           Field(discriminator="kind")]] = Field(min_length=1, max_length=12)


class CustomBriefDraft(Contract):
    """At most 24 blocks including groups, 96 nodes and 32768 UTF-8 JSON bytes."""
    template: Literal["custom"]
    title: BriefLabel
    audience: BriefAudience
    role_ids: BriefRoles
    format_hint: BriefLabel
    snapshot_ref: BriefRef | None
    sections: list[CustomBriefSection] = Field(min_length=1, max_length=12)
    caveats: list[BriefLine] = Field(max_length=4)
    citations: list[BriefRef] = Field(max_length=12)

    @model_validator(mode="after")
    def bounds_and_audience(self):
        if len(set(self.role_ids)) != len(self.role_ids):
            raise ValueError("Select each role once.")
        player = self.audience == "PLAYER_SAFE"
        if player and (self.citations or self.snapshot_ref):
            raise ValueError("Internal references cannot appear in player previews.")
        blocks = [block for section in self.sections for block in section.blocks]
        leaves = [leaf for block in blocks for leaf in (block.blocks if block.kind == "group" else [block])]
        nodes = [node for leaf in leaves for node in (
            [cell for row in leaf.rows for cell in row] if leaf.kind == "table" else
            leaf.lines if leaf.kind == "paragraph" else leaf.items)]
        if (len(leaves) + sum(b.kind == "group" for b in blocks) > 24 or len(nodes) > 96
                or len(self.model_dump_json().encode()) > 32768):
            raise ValueError("Reduce the brief to 24 blocks, 96 nodes and 32768 bytes.")
        for node in nodes:
            if isinstance(node, BriefTextNode) and (not set(node.refs).issubset(self.citations)
                                                   or node.kind == "fact" and not node.refs):
                raise ValueError("Use only cited facts from the current snapshot.")
        return self


CopilotBriefDraft = Annotated[DefaultTacticalBriefDraft | CustomBriefDraft, Field(discriminator="template")]
ProjectionId = Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]


class BriefProjectionRequest(Contract):
    projection_id: ProjectionId
    operation: Literal["issue", "check", "revoke", "discard"]


class BriefProjectionResponse(Contract):
    draft: CustomBriefDraft | None
    digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")] | None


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
    kit_champion_id: Identifier | None = None
    kit_compare_from: Name | None = None
    kit_compare_to: Name | None = None
    series_target: Identifier | None = None
    series_revision: NonNegativeInt | None = None
    auto_apply: bool = False


class CopilotForgeLineupAction(Contract):
    kind: Literal["propose_forge_lineup"]
    target_branch: Literal["A", "B"] | None = None
    operation: Literal["stage", "copy_to_branch", "replace", "remove", "undo"] = "stage"
    base_revision: NonNegativeInt | None = None
    copy_after_stage: bool = False
    label: Label
    rationale: Rationale
    ally_slots: list[CopilotForgeSlot] = Field(max_length=5)
    enemy_slots: list[CopilotForgeSlot] = Field(max_length=5)
    priority_bans: list[CopilotChampionRef] = Field(default_factory=list, max_length=5)


class CopilotDraftUndoAction(Contract):
    kind: Literal["propose_draft_undo"]
    draft_version: NonNegativeInt
    turn: NonNegativeInt
    champion_name: Name
    action_type: Literal["BAN", "PICK"]
    rationale: Rationale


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
    CopilotNavigateAction | CopilotForgeLineupAction | CopilotDraftUndoAction | CopilotDraftStepAction |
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
    turn_scope: Identifier | None = None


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


class CopilotMatchupContext(Contract):
    mode: Literal["1v1", "2v2"]
    lane: MatchupLane
    champion_id: Identifier | None = None
    opponent_id: Identifier | None = None
    ally_partner_id: Identifier | None = None
    opponent_partner_id: Identifier | None = None
    league: Cohort = "ALL_TIER1"
    from_patch: Name | None = None
    to_patch: Name | None = None


class CopilotMetaContext(Contract):
    role: Role = "ALL"
    sort_by: Literal["PRESENCE", "WIN_RATE"] = "PRESENCE"
    league: Cohort = "ALL_TIER1"
    from_patch: Name | None = None
    to_patch: Name | None = None
    search: str = Field(default="", max_length=128)


class CopilotKitContext(Contract):
    champion_id: Identifier
    from_version: Name | None = None
    to_version: Name | None = None
    locale: Literal["en_US"] = "en_US"


class CopilotForgeContext(Contract):
    branch: Literal["A", "B"] | None = None
    branch_revision: NonNegativeInt | None = None
    evaluation_id: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")] | None = None
    sort_by: CopilotSortBy | None = None
    pool_role: Role | None = None
    priority_bans: list[Identifier] = Field(default_factory=list, max_length=5)
    selected_role: CopilotRole | None = None
    can_undo: bool = False
    cloned_from: Literal["A", "B"] | None = None
    is_empty_branch: bool = False
    ally_slots: list[CopilotForgeSlot] = Field(default_factory=list, max_length=5)
    enemy_slots: list[CopilotForgeSlot] = Field(default_factory=list, max_length=5)
    candidate_id: Identifier | None = None
    role: CopilotRole | None = None
    league: Cohort = "ALL_TIER1"
    from_patch: Name | None = None
    to_patch: Name | None = None

    @model_validator(mode="after")
    def unique_slots(self):
        if self.cloned_from and self.branch in (None, self.cloned_from):
            raise ValueError("Identify both branches for a copied lineup.")
        ids = [s.champion_id for s in self.ally_slots + self.enemy_slots]
        if self.candidate_id:
            ids.append(self.candidate_id)
        if self.is_empty_branch != (not ids):
            raise ValueError("Supply the visible lineup or mark the branch empty.")
        ids.extend(self.priority_bans)
        if len(ids) != len(set(ids)):
            raise ValueError("Choose distinct champions for a simulation.")
        for slots in (self.ally_slots, self.enemy_slots):
            if len({s.role for s in slots}) != len(slots):
                raise ValueError("Choose one champion per role.")
        return self


class CopilotChatRequest(Contract):
    brief_request: CopilotBriefRequest | None = None
    matchup_context: CopilotMatchupContext | None = None
    meta_context: CopilotMetaContext | None = None
    kit_context: CopilotKitContext | None = None
    forge_context: CopilotForgeContext | None = None
    thread_context: CopilotThreadContext | None = None
    clash_context: CopilotClashContext | None = None
    requested_intent: Literal["auto", "tactical_brief", "draft_plan", "role_tasks", "navigate"] = "auto"
    messages: list[CopilotMessage] = Field(min_length=1, max_length=12)
    workspace_id: Identifier | None = None
    context_id: Identifier | None = None
    context_ref: ContextReference | None = None
    active_view: Identifier | None = None
    mode: Literal["auto", "byok", "demo", "deterministic"] = "auto"
    provider: CopilotProviderId | None = None
    model: ModelName | None = None

    @model_validator(mode="after")
    def last_question(self):
        attachments = dict(forge=self.forge_context, matchups=self.matchup_context,
                           meta=self.meta_context, clash=self.clash_context, kit=self.kit_context)
        active = [view for view, subject in attachments.items() if subject]
        if len(active) > 1 or active and self.active_view and active[0] not in ("kit", self.active_view):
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
                           "DEMO_UNAVAILABLE", "UNAVAILABLE_SCOPE", "UNSUPPORTED_FORMAT",
                           "INVALID_PROPOSAL", "CLARIFICATION"] | ProviderFallback | None = None
    verifier_rule_family: VerifierRuleFamily | None = None
    proposed_actions: list[CopilotActionProposal] = Field(default_factory=list, max_length=4)
    tactical_brief: TacticalBriefDraft | None = None

    brief_draft: CopilotBriefDraft | None = Field(default=None, exclude_if=lambda v: v is None)
    projection_id: ProjectionId | None = Field(default=None, exclude_if=lambda v: v is None)

    @model_validator(mode="after")
    def exclusive_result(self):
        if self.brief_draft and self.tactical_brief:
            raise ValueError("Return one brief representation.")
        if isinstance(self.brief_draft, CustomBriefDraft) and self.brief_draft.audience == "PLAYER_SAFE":
            if self.citations or self.proposed_actions or self.resolved_context:
                raise ValueError("Player previews cannot carry staff context or proposals.")
        return self
