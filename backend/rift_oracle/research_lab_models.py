"""Public research summaries. Offline evidence is distinct from registry decisions."""
from typing import Annotated, Literal

from pydantic import Field
from rift_contracts.models import Timestamp, Contract, Digest, Identifier, NonNegativeInt, PositiveInt, Probability, PriorityDraftStep

from .draft_range_models import DraftRangeStatus
from .scouting_models import ScoutingSourceMode

from .ops_models import GateId, ModelLifecycleStatus, ModelPromotionDecision, ModelRegistryEntry


class ResearchGate(Contract):
    gate_id: GateId
    name: str
    status: Literal["OPEN", "PASS_OFFLINE", "FAIL_OFFLINE", "NOT_REPORTED"]


class ResearchRun(Contract):
    checklist: Literal["SHADOW", "PROTOCOL"] = "PROTOCOL"
    run_id: str
    protocol_id: str
    model_id: str
    lifecycle_status: ModelLifecycleStatus
    serving_admission: Literal["MODEL_NOT_ADMITTED", "M08_MODEL_NOT_ADMITTED", "ADMITTED_FOR_DOMAIN"]
    dataset_scope: str
    split_description: str
    feature_summary: str
    baseline_comparison: str
    calibration_summary: str
    coverage_summary: str
    gate_results: list[ResearchGate]
    limitations: list[str]
    source_audit_doc: str
    rejection_reason: str | None


class LocalPreflight(Contract):
    grid_archive_admitted: bool
    scouting_mode: ScoutingSourceMode
    scouting_schema_v2: bool
    frozen_m02_matched: bool
    grid_open_access_key_present: bool


class PublicMatchup(Contract):
    patch_id: Identifier
    blue_team_id: Identifier
    blue_team_name: str
    red_team_id: Identifier
    red_team_name: str


class ResearchRunsResponse(Contract):
    local_preflight: LocalPreflight | None = None
    public_matchup: PublicMatchup | None = None
    latest_receipt_utc: Timestamp | None = None
    latest_match_utc: Timestamp | None = None
    built_at_utc: Timestamp | None = None
    schema_version: Literal["1.0"] = "1.0"
    runs: list[ResearchRun]
    registry_status: Literal["CONFIGURED", "UNCONFIGURED"]
    registry_models: list[ModelRegistryEntry]
    promotion_decisions: list[ModelPromotionDecision]
    draft_order: list[PriorityDraftStep]
    fixture_roster: dict[str, str]


Side = Literal["BLUE", "RED"]
TopK = Annotated[int, Field(ge=1, le=10)]


class ResearchDraftAction(Contract):
    kind: Literal["BAN", "PICK"]
    side: Side
    champion_id: Identifier


class ResearchPrefixRequest(Contract):
    mode: Literal["PREFIX"]
    patch_id: Identifier
    ruleset: Literal["STANDARD", "FEARLESS"]
    blue_team_id: Identifier
    red_team_id: Identifier
    first_pick_side: Side
    prior_map_champions: list[Identifier]
    actions: list[ResearchDraftAction] = Field(max_length=20)
    top_k: TopK


class ResearchWorkspaceRequest(Contract):
    mode: Literal["WORKSPACE"]
    workspace_id: Identifier
    expected_context_hash: Digest | None = None
    top_k: TopK


class ResearchCandidate(Contract):
    rank: PositiveInt
    champion_id: Identifier
    champion_name: str
    riot_catalog_image_url: str | None
    m02_probability: Probability | None
    b0_probability: Probability | None
    delta_vs_b0: float | None
    b0_rank: PositiveInt | None
    rank_shift: int | None


class ResearchComparison(Contract):
    m02_status: Literal["AVAILABLE", "UNMATCHED_SOURCE", "UNAVAILABLE"]
    patch_id: str | None
    as_of: Timestamp | None
    eligible_maps: NonNegativeInt | None
    eligible_actions: NonNegativeInt | None
    latest_receipt: Timestamp | None
    status: DraftRangeStatus
    context_sha256: Digest
    basis: Literal["WORKSPACE_SNAPSHOT", "HYPOTHETICAL_PREFIX"]
    synthetic: bool
    source_mode: ScoutingSourceMode
    serving_admission: Literal["MODEL_NOT_ADMITTED"]
    shadow_status: Literal["OFFLINE_PROSPECTIVE_CANDIDATE_PENDING_G0_G8"]
    gate_summary: Literal["G4 failed on bans · G8 open"]
    pool_basis: Literal["PATCH_POOL_MINUS_FEARLESS"]
    pool_basis_caveats: list[Literal["DISABLEMENTS_UNVERIFIED"]]
    turn: PositiveInt | None
    phase: str | None
    action_kind: Literal["BAN", "PICK"] | None
    acting_side: Side | None
    acting_team_id: Identifier | None
    legal_pool_size: NonNegativeInt
    baseline_status: Literal["AVAILABLE", "UNAVAILABLE"]
    baseline_alpha: Literal[50.0]
    candidates: list[ResearchCandidate]
    m02_other_mass: Probability | None
    b0_other_mass: Probability | None
    other_count: NonNegativeInt
    m02_probability_sum: Probability | None
    b0_probability_sum: Probability | None
    limitations: list[str]


class H06Card(Contract):
    choice: str
    evidence: str
    limitation: str


class H06Rubric(Contract):
    dimensions: dict[str, str]
    scale: dict[str, str]
    guardrail_counters: list[str]
    effort_metrics: dict[str, str]


class H06Packet(Contract):
    protocol_version: Literal["h06-kit-v1.0"]
    study_mode: Literal["AI_SIMULATED_H06_DRY_RUN"]
    human_coach_validation: Literal["NOT_RUN"]
    case_id: Identifier
    title: str
    scenario_context: str
    decision_question: str
    admissible_cutoff: str
    packet_sha256: Digest
    option_a: H06Card
    option_b: H06Card
    rubric: H06Rubric


class H06PacketsResponse(Contract):
    packets: list[H06Packet]
    epistemic_boundary: str


class H06Effort(Contract):
    search_steps: NonNegativeInt
    latency_ms: NonNegativeInt
    episode_location_verified: bool


class H06OptionScore(Contract):
    dimensions: dict[str, Annotated[int, Field(ge=0, le=2)]]
    guardrails: dict[str, NonNegativeInt]


class H06CaseReview(Contract):
    case_id: Identifier
    case_cutoff: str
    packet_sha256: Digest
    option_a: H06OptionScore = Field(alias="Option A")
    option_b: H06OptionScore = Field(alias="Option B")
    preferred_option: Literal["Option A", "Option B", "NONE", "TIE"] | None
    paired_outcome: Literal["MATERIAL_IMPROVEMENT", "EQUIVALENT"]
    rationale: str = Field(min_length=1, max_length=2000, pattern=r"\S")
    effort_metrics: H06Effort


class H06Submission(Contract):
    study_mode: Literal["AI_SIMULATED_H06_DRY_RUN"] = "AI_SIMULATED_H06_DRY_RUN"
    human_coach_validation: Literal["NOT_RUN"] = "NOT_RUN"
    protocol_version: Literal["h06-kit-v1.0"]
    reviewer_role: Literal["COACH", "ANALYST", "DOMAIN_REVIEWER"]
    cases: list[H06CaseReview]


class H06ValidationResponse(Contract):
    valid: Literal[True]
    evaluated_cases: Literal[4]
    submission_sha256: Digest
    normalized_submission: H06Submission
    epistemic_boundary: str
