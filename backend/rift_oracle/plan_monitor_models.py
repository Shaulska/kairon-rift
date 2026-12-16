"""Typed wire models for Stage 5 real-telemetry Plan Monitor and Review-to-Next-Draft adaptation."""
from __future__ import annotations

from typing import Literal, Self

from pydantic import Field, model_validator

from rift_contracts.models import (
    Contract,
    Digest,
    FiniteNumber,
    Identifier,
    MissingReason,
    NonNegativeInt,
    NonNegativeNumber,
    Perspective,
    PositiveInt,
    Timestamp,
)

MonitorSourceMode = Literal["SYNTHETIC_FIXTURE", "LOCAL_GRID_ARCHIVE", "MANUAL_NO_TELEMETRY"]
MonitorWindowStatus = Literal["NOT_STARTED", "OPEN", "CLOSED", "INVALIDATED", "UNKNOWN"]
PrerequisiteStatus = Literal["SATISFIED", "UNMET", "UNKNOWN"]
MonitorEvidenceBasis = Literal["OBSERVED_OBJECTIVE", "OBSERVER_SPATIAL_PROXY"]
MonitorVisibilityBasis = Literal["TEAM_VISION_UNKNOWN", "OBSERVER_ONLY_REDACTED"]
MonitorRecommendationLifecycle = Literal["ACTIVE", "REVOKED", "SUPERSEDED", "EXPIRED"]
ScrimAdmissionStatus = Literal["SCRIM_FEED_NOT_PROVISIONED"]
ReviewAdaptationStatus = Literal["PROPOSED", "ACTIVATED"]
PlanDiffField = Literal["objective_focus", "prerequisite_threshold", "fallback"]


class M08DynamicWinAbstention(Contract):
    status: Literal["ABSTAIN"] = "ABSTAIN"
    estimate: None = None
    serving_admission: Literal["MODEL_NOT_ADMITTED"] = "MODEL_NOT_ADMITTED"
    reason_code: Literal["M08_MODEL_NOT_ADMITTED"] = "M08_MODEL_NOT_ADMITTED"
    message: str = (
        "Dynamic win probability unavailable (M08_MODEL_NOT_ADMITTED — "
        "no dynamic win model has passed G0–G8 admission)."
    )


class MonitorPrerequisite(Contract):
    prerequisite_id: Identifier
    label: str = Field(min_length=1, max_length=160)
    status: PrerequisiteStatus
    satisfied: bool = Field(strict=True)
    required_for_window: bool = Field(strict=True)
    evidence_basis: MonitorEvidenceBasis
    visibility_basis: MonitorVisibilityBasis
    reason_code: MissingReason | None = None
    detail: str = Field(min_length=1, max_length=400)
    observed_at_seconds: NonNegativeNumber | None = None
    evidence_ids: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_unknown_never_satisfied(self) -> Self:
        if self.status == "UNKNOWN":
            if self.satisfied:
                raise ValueError("An UNKNOWN prerequisite can never be satisfied.")
            if self.reason_code is None:
                raise ValueError("An UNKNOWN prerequisite requires an explicit reason_code.")
        elif self.status == "SATISFIED" and not self.satisfied:
            raise ValueError("SATISFIED prerequisite must have satisfied=True.")
        elif self.status == "UNMET" and self.satisfied:
            raise ValueError("UNMET prerequisite must have satisfied=False.")
        return self


class MacroTimingWindow(Contract):
    window_id: Identifier
    plan_id: Identifier | None
    plan_version: PositiveInt | None
    objective_name: str = Field(min_length=1, max_length=120)
    status: MonitorWindowStatus
    recommendation_lifecycle: MonitorRecommendationLifecycle
    earliest_game_ms: NonNegativeInt | None
    latest_feasible_start_ms: NonNegativeInt | None
    ready_deadline_ms: NonNegativeInt | None
    preparation_lead_time_ms: NonNegativeInt | None
    changed_prerequisite: str | None
    consequence: str = Field(min_length=1, max_length=400)
    fallback: str = Field(min_length=1, max_length=400)
    status_reason: str = Field(min_length=1, max_length=400)
    evidence_basis: MonitorEvidenceBasis
    visibility_basis: MonitorVisibilityBasis
    prerequisites: list[MonitorPrerequisite]

    @model_validator(mode="after")
    def validate_open_requires_no_unknown_required(self) -> Self:
        if self.status == "OPEN":
            if None in (self.earliest_game_ms, self.latest_feasible_start_ms,
                        self.ready_deadline_ms, self.preparation_lead_time_ms):
                raise ValueError("An open window needs explicit timing evidence.")
            for item in self.prerequisites:
                if item.required_for_window and not item.satisfied:
                    raise ValueError(
                        f"Window cannot be OPEN while required prerequisite {item.prerequisite_id} is {item.status}."
                    )
        return self


class MonitorMarkEvidence(Contract):
    view_kind: Literal["AS_KNOWN_THEN"] = "AS_KNOWN_THEN"
    game_clock_seconds: NonNegativeInt
    source_cursor: NonNegativeInt
    window_status: MonitorWindowStatus
    changed_prerequisite: str = Field(min_length=1, max_length=160)
    prerequisite_status: PrerequisiteStatus
    summary: str = Field(min_length=1, max_length=400)
    evidence_ids: list[str]
    evidence_basis: MonitorEvidenceBasis
    visibility_basis: MonitorVisibilityBasis


class MonitorLaterCorrection(Contract):
    correction_id: Identifier
    view_kind: Literal["CORRECTED_RECONSTRUCTION"] = "CORRECTED_RECONSTRUCTION"
    reverted_event_id: str = Field(min_length=1, max_length=160)
    arrived_at_seconds: NonNegativeInt
    source_cursor: NonNegativeInt
    reason_code: MissingReason
    corrected_prerequisite_status: PrerequisiteStatus
    impact_summary: str = Field(min_length=1, max_length=400)


class AdaptationAlternative(Contract):
    alternative_id: Identifier
    label: str = Field(min_length=1, max_length=160)
    rationale: str = Field(min_length=1, max_length=400)
    proposed_objective_focus: str = Field(min_length=1, max_length=300)
    proposed_prerequisite_threshold: str = Field(min_length=1, max_length=300)
    proposed_fallback: str = Field(min_length=1, max_length=300)
    evidence_basis: MonitorEvidenceBasis
    evidence_ids: list[str]


class MonitorEpisodeMark(Contract):
    mark_id: Identifier
    plan_id: Identifier | None
    plan_version: PositiveInt | None
    game_clock_seconds: NonNegativeInt
    source_cursor: NonNegativeInt
    availability_basis: str = Field(min_length=1, max_length=80)
    perspective: Perspective
    evidence_basis: MonitorEvidenceBasis
    visibility_basis: MonitorVisibilityBasis
    changed_prerequisite: str = Field(min_length=1, max_length=160)
    consequence: str = Field(min_length=1, max_length=400)
    latest_feasible_start_ms: NonNegativeInt | None
    fallback: str = Field(min_length=1, max_length=400)
    original_evidence: MonitorMarkEvidence
    later_correction: MonitorLaterCorrection | None = None
    adaptation_alternatives: list[AdaptationAlternative] = Field(default_factory=list)


class MonitorOverviewBin(Contract):
    seconds: NonNegativeInt
    window_status: MonitorWindowStatus
    drake_alive: bool | None = None
    drake_respawn_seconds: NonNegativeNumber | None = None
    allied_river_count: NonNegativeInt | None = None
    allied_pit_count: NonNegativeInt | None = None
    enemy_river_count: NonNegativeInt | None = None
    control_wards_purchased: NonNegativeInt
    void_grubs_allied: NonNegativeInt | None = None
    void_grubs_enemy: NonNegativeInt | None = None
    ultimate_casts_observed: NonNegativeInt
    reason: str | None = None
    evidence_basis: MonitorEvidenceBasis
    visibility_basis: MonitorVisibilityBasis


class MonitorDetailPlayer(Contract):
    player_label: str = Field(min_length=1, max_length=64)
    team_side: Literal["ALLY", "ENEMY"]
    role: str | None = None
    x: FiniteNumber | None = None
    y: FiniteNumber | None = None
    sector: str | None = None
    pit_proximity: str | None = None
    vision_score: NonNegativeNumber | None = None
    redaction_status: Literal["OBSERVER_ONLY_REDACTED"] | None = None


class MonitorDetailNpc(Contract):
    npc_id: str = Field(min_length=1, max_length=80)
    alive: bool | None = None
    respawn_seconds: NonNegativeNumber | None = None
    x: FiniteNumber | None = None
    y: FiniteNumber | None = None
    redaction_status: Literal["OBSERVER_ONLY_REDACTED"] | None = None


class MonitorDetailFrame(Contract):
    seconds: NonNegativeInt
    players: list[MonitorDetailPlayer]
    npcs: list[MonitorDetailNpc]
    reason: str | None = None
    evidence_basis: MonitorEvidenceBasis
    visibility_basis: MonitorVisibilityBasis


class PlanMonitorResponse(Contract):
    schema_version: Literal["1.0"]
    workspace_id: Identifier
    branch_id: Identifier
    map_id: Identifier
    game_no: PositiveInt
    context_hash: Digest
    as_of_seconds: NonNegativeInt
    max_seconds: NonNegativeInt
    include_correction: bool = Field(strict=True)
    source_mode: MonitorSourceMode
    synthetic: bool = Field(strict=True)
    availability_basis: str = Field(min_length=1, max_length=80)
    perspective: Perspective
    scrim_admission_status: ScrimAdmissionStatus = "SCRIM_FEED_NOT_PROVISIONED"
    overview_step_seconds: Literal[10] = 10
    detail_step_seconds: Literal[2] = 2
    recommended_detail_start_seconds: NonNegativeInt
    recommended_detail_end_seconds: NonNegativeInt
    redacted_observer_fields: list[str] = Field(default_factory=list)
    active_window: MacroTimingWindow
    overview_timeline: list[MonitorOverviewBin]
    marks: list[MonitorEpisodeMark]
    m08_dynamic_win: M08DynamicWinAbstention
    limitations: list[str]


class MonitorWindowDetailResponse(Contract):
    schema_version: Literal["1.0"]
    workspace_id: Identifier
    map_id: Identifier
    game_no: PositiveInt
    context_hash: Digest
    source_mode: MonitorSourceMode
    synthetic: bool = Field(strict=True)
    perspective: Perspective
    step_seconds: Literal[2] = 2
    start_seconds: NonNegativeInt
    end_seconds: NonNegativeInt
    max_span_seconds: Literal[120] = 120
    frame_count: NonNegativeInt
    evidence_basis: MonitorEvidenceBasis
    visibility_basis: MonitorVisibilityBasis
    redacted_observer_fields: list[str] = Field(default_factory=list)
    frames: list[MonitorDetailFrame]


class PlanDiffEntry(Contract):
    field: PlanDiffField
    label: str = Field(min_length=1, max_length=120)
    before: str = Field(min_length=1, max_length=400)
    after: str = Field(min_length=1, max_length=400)
    reason: str = Field(min_length=1, max_length=400)
    evidence_basis: MonitorEvidenceBasis
    evidence_ids: list[str]


class ReviewAdaptationView(Contract):
    adaptation_id: Identifier
    source_map_id: Identifier
    source_game_no: PositiveInt
    target_game_no: PositiveInt
    mark_id: Identifier
    mark_game_clock_seconds: NonNegativeInt
    alternative_id: Identifier
    alternative_label: str = Field(min_length=1, max_length=160)
    alternative_rationale: str = Field(min_length=1, max_length=400)
    plan_id: Identifier
    prior_plan_version: PositiveInt
    proposed_plan_version: PositiveInt
    status: ReviewAdaptationStatus
    proposed_by_actor_id: Identifier
    activated_by_actor_id: Identifier | None = None
    activated_at: Timestamp | None = None
    evidence_ids: list[str]
    plan_diff: list[PlanDiffEntry]
    coach_note: str | None = Field(default=None, max_length=300)
