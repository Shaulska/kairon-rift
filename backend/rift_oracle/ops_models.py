"""Typed Pydantic contracts for Stage 7 autonomous operations, patch refresh, and gated model registry."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from rift_contracts.models import Contract, Identifier, NonNegativeInt, Timestamp


ModelLifecycleStatus = Literal[
    "PROPOSED",
    "EXPERIMENTAL",
    "VALIDATED_FOR_SPECIFIC_USE",
    "RETIRED",
]

OpsAlertCode = Literal[
    "RATE_LIMITED_429",
    "AUTH_EXPIRED_401",
    "NETWORK_DROP",
    "STALE_STATE",
    "QUARANTINED_INPUT",
    "UNKNOWN_TOURNAMENT_PATCH",
    "LATE_DATA_DRAGON_RELEASE",
    "GATE_REJECTED",
    "MAJOR_REGIME_RESET_OPENED",
]

OpsAlertSeverity = Literal["INFO", "WARNING", "ERROR", "CRITICAL"]

FeedKind = Literal[
    "GRID_CENTRAL_DATA",
    "GRID_SERIES_STATE",
    "RIOT_DATA_DRAGON",
    "SYNTHETIC_FEED",
]

FeedHealthState = Literal[
    "HEALTHY",
    "NO_DATA",
    "DEGRADED",
    "STALE",
    "UNCONFIGURED",
    "AUTH_BLOCKED",
]

AdmissionStatus = Literal["ADMITTED", "QUARANTINED", "PENDING_PATCH"]

PatchEvidenceTier = Literal[
    "OFFICIAL_VERIFIED_CHANGE",
    "EARLY_HYPOTHESIS",
    "LATER_OBSERVED_TREND",
]

PatchBindingStatus = Literal[
    "VERIFIED",
    "PENDING_LATE_DDRAGON",
    "PENDING_UNKNOWN_TOURNAMENT_PATCH",
    "PENDING_HOTFIX",
]

GateId = Literal["G0", "G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8"]


class OpsAlert(Contract):
    alert_id: Identifier
    code: OpsAlertCode
    severity: OpsAlertSeverity
    source_name: str = Field(min_length=1, max_length=120)
    message: str = Field(min_length=1, max_length=500)
    created_at_utc: Timestamp
    resolved: bool = Field(default=False, strict=True)
    metadata: dict[str, Any] = Field(default_factory=dict)


class OpsFeedStatus(Contract):
    source_name: str = Field(min_length=1, max_length=120)
    feed_kind: FeedKind
    status: FeedHealthState
    cursor: str | None = None
    last_poll_at_utc: Timestamp | None = None
    # Transport heartbeat and accepted-intake freshness are different clocks.
    last_success_at_utc: Timestamp | None = None
    last_accepted_at_utc: Timestamp | None = None
    freshness_age_seconds: NonNegativeInt | None = None
    admitted_count: NonNegativeInt = 0
    quarantined_count: NonNegativeInt = 0
    duplicate_skipped_count: NonNegativeInt = 0
    last_error_code: str | None = None
    entitlement_status: str = Field(default="SYNTHETIC_LOCAL", min_length=1, max_length=80)


class PatchSyncStatus(Contract):
    current_verified_patch: str | None = None
    latest_ddragon_build: str | None = None
    pending_hotfix_count: NonNegativeInt = 0
    unknown_tournament_patch_count: NonNegativeInt = 0
    late_ddragon_release_count: NonNegativeInt = 0
    last_checked_at_utc: Timestamp | None = None
    bound_series_count: NonNegativeInt = 0
    pending_series_count: NonNegativeInt = 0


class PatchChangeItem(Contract):
    change_id: Identifier
    tier: PatchEvidenceTier
    champion_id: str | None = None
    mechanic: str = Field(min_length=1, max_length=240)
    before_value: str | None = None
    after_value: str | None = None
    source_ref: str = Field(min_length=1, max_length=240)
    observed_at_utc: Timestamp
    cutoff_utc: Timestamp
    decision_link: str | None = None
    sample_size: NonNegativeInt | None = None
    uncertainty_note: str | None = None
    resolved: bool = Field(default=True, strict=True)


class PlanWindowImpactCheck(Contract):
    check_id: Identifier
    plan_or_window_ref: str = Field(min_length=1, max_length=160)
    affected: bool = Field(strict=True)
    reason: str = Field(min_length=1, max_length=400)
    before_condition: str = Field(min_length=1, max_length=300)
    after_condition: str = Field(min_length=1, max_length=300)
    unaffected_alternative: str | None = None


class SeriesPatchBinding(Contract):
    series_id: Identifier
    tournament_scope: str = Field(min_length=1, max_length=120)
    declared_patch: str | None = None
    verified_build: str | None = None
    binding_status: PatchBindingStatus
    cutoff_utc: Timestamp
    reason: str = Field(min_length=1, max_length=300)


class PatchImpactReport(Contract):
    report_id: Identifier
    from_build: str = Field(min_length=1, max_length=48)
    to_build: str = Field(min_length=1, max_length=48)
    from_patch: str = Field(min_length=1, max_length=24)
    to_patch: str = Field(min_length=1, max_length=24)
    generated_at_utc: Timestamp
    as_of_cutoff_utc: Timestamp
    official_verified_changes: list[PatchChangeItem] = Field(default_factory=list)
    early_hypotheses: list[PatchChangeItem] = Field(default_factory=list)
    later_observed_trends: list[PatchChangeItem] = Field(default_factory=list)
    plan_window_checks: list[PlanWindowImpactCheck] = Field(default_factory=list)
    series_bindings: list[SeriesPatchBinding] = Field(default_factory=list)
    historical_cutoff_preserved: bool = Field(default=True, strict=True)
    serving_admission: Literal["MODEL_NOT_ADMITTED"] = "MODEL_NOT_ADMITTED"


class ModelGateCheck(Contract):
    gate_id: GateId
    name: str = Field(min_length=1, max_length=120)
    passed: bool = Field(strict=True)
    detail: str = Field(min_length=1, max_length=300)


class ModelRegistryEntry(Contract):
    model_id: Identifier
    version: str = Field(min_length=1, max_length=64)
    target_domain: str = Field(min_length=1, max_length=120)
    patch_domain: str = Field(min_length=1, max_length=64)
    status: ModelLifecycleStatus
    weights_sha256: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    dataset_version: str = Field(min_length=1, max_length=80)
    feature_version: str = Field(min_length=1, max_length=80)
    as_of_cutoff_utc: Timestamp
    registered_at_utc: Timestamp
    promoted_at_utc: Timestamp | None = None
    retired_at_utc: Timestamp | None = None
    prequential_updates_count: NonNegativeInt = 0
    prequential_last_refresh_utc: Timestamp | None = None
    frozen_parameters: bool = Field(default=True, strict=True)
    independent_review_completed: bool = Field(default=False, strict=True)
    gate_results: list[ModelGateCheck] = Field(default_factory=list)


class ModelPromotionDecision(Contract):
    decision_id: Identifier
    model_id: Identifier
    candidate_version: str = Field(min_length=1, max_length=64)
    decision: Literal["ADMITTED", "BLOCKED", "ROLLED_BACK"]
    resulting_status: ModelLifecycleStatus
    active_version: str | None = None
    fallback_mode: Literal["PRIOR_ADMITTED_VERSION", "DESCRIPTIVE_PLAN_ONLY"]
    serving_admission: Literal["ADMITTED_FOR_DOMAIN", "MODEL_NOT_ADMITTED"]
    failed_gates: list[str] = Field(default_factory=list)
    gate_results: list[ModelGateCheck] = Field(default_factory=list)
    diagnostic_artifact_id: Identifier
    decided_at_utc: Timestamp
    reason: str = Field(min_length=1, max_length=500)


class OpsCycleSummary(Contract):
    cycle_id: Identifier
    started_at_utc: Timestamp
    completed_at_utc: Timestamp
    mode: Literal["SYNTHETIC", "CONFIGURED"]
    polls_attempted: NonNegativeInt = 0
    new_records_admitted: NonNegativeInt = 0
    duplicates_skipped: NonNegativeInt = 0
    quarantined_records: NonNegativeInt = 0
    retries_performed: NonNegativeInt = 0
    alerts_emitted: list[OpsAlert] = Field(default_factory=list)
    patch_sync: PatchSyncStatus
    prequential_refreshes: NonNegativeInt = 0


PatchRegimeClass = Literal["MINOR_BALANCE", "MID_SEASON_SHIFT", "MAJOR_REGIME_RESET"]
RegimeAdmissionStatus = Literal["SAME_REGIME", "MODEL_NOT_ADMITTED_NEW_REGIME", "OUT_OF_DOMAIN"]


class PatchRegimeRecord(Contract):
    era_id: str
    reset_patch: str
    ddragon_build: str | None
    regime_class: PatchRegimeClass
    detected_at_utc: Timestamp
    applies_as_default_floor: bool
    status: Literal["ACTIVE", "ARCHIVED", "RECORDED"]
    notes: str


class PatchRegimesResponse(Contract):
    schema_version: Literal["1.0"] = "1.0"
    configured: bool
    active_regime: PatchRegimeRecord | None
    regimes: list[PatchRegimeRecord]
    default_from_patch: str | None
    default_floor_policy: Literal["LATEST_MAJOR_REGIME_RESET"] = "LATEST_MAJOR_REGIME_RESET"
    pre_reset_status: Literal["PRE_RESET_ARCHIVAL"] = "PRE_RESET_ARCHIVAL"
    model_regime_status: dict[str, RegimeAdmissionStatus]
    serving_admission: Literal["MODEL_NOT_ADMITTED"] = "MODEL_NOT_ADMITTED"


class DiscardedGamesSummary(Contract):
    pending_retry: NonNegativeInt = 0
    exhausted: NonNegativeInt = 0
    recovered: NonNegativeInt = 0


class OpsHealthResponse(Contract):
    active_regime: PatchRegimeRecord | None = None
    discarded_games: DiscardedGamesSummary | None = None
    schema_version: Literal["1.0"] = "1.0"
    status: Literal["HEALTHY", "DEGRADED", "UNCONFIGURED"]
    mode: Literal["SYNTHETIC", "CONFIGURED", "UNCONFIGURED"]
    generated_at_utc: Timestamp
    unattended_24h_soak_status: Literal["PENDING_DEPLOYMENT"] = "PENDING_DEPLOYMENT"
    file_download_entitlement_status: Literal[
        "HTTP_403_UNPROVISIONED",
        "SYNTHETIC_LOCAL",
        "PROVISIONED",
    ] = "HTTP_403_UNPROVISIONED"
    feeds: list[OpsFeedStatus] = Field(default_factory=list)
    patch_sync: PatchSyncStatus
    models: list[ModelRegistryEntry] = Field(default_factory=list)
    active_alerts: list[OpsAlert] = Field(default_factory=list)
    serving_admission_summary: Literal["MODEL_NOT_ADMITTED", "PARTIALLY_ADMITTED"] = "MODEL_NOT_ADMITTED"
    scrim_admission_status: Literal["SCRIM_FEED_NOT_PROVISIONED"] = "SCRIM_FEED_NOT_PROVISIONED"
    m08_serving_admission: Literal["M08_MODEL_NOT_ADMITTED"] = "M08_MODEL_NOT_ADMITTED"
    notes: list[str] = Field(default_factory=list)
