# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Canonical wire contracts for the first Kairon Rift implementation.

These types validate structure and local invariants. They do not grant access,
prove source authenticity, or replace the server's model-admission registry.
"""
from __future__ import annotations

import json
import math
import re
from datetime import datetime, timezone
from typing import Annotated, Any, Literal, Self

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints, model_validator

Identifier = Annotated[str, Field(min_length=1, max_length=160, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")]
Text = Annotated[str, Field(min_length=1)]
NonNegativeInt = Annotated[int, Field(strict=True, ge=0)]
PositiveInt = Annotated[int, Field(strict=True, ge=1)]
Digest = Annotated[str, Field(pattern=r"^sha256:[0-9a-f]{64}$")]


def utc_timestamp(value: str) -> str:
    """Accept an offset-qualified RFC 3339 instant and normalize it to UTC."""
    if "T" not in value or not (value.endswith("Z") or "+" in value[10:] or "-" in value[10:]):
        raise ValueError("timestamp must include a date, time, and explicit UTC offset")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("timestamp must be RFC 3339") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("timestamp must be timezone-aware")
    return parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


Timestamp = Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})$", json_schema_extra={"format": "date-time"}), AfterValidator(utc_timestamp)]


def finite_number(value: Any) -> Any:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("value must be a finite JSON number, not a boolean or numeric string")
    try:
        finite = math.isfinite(value)
    except OverflowError:
        finite = False
    if not finite:
        raise ValueError("value must be a finite JSON number, not a boolean or numeric string")
    return value


FiniteNumber = Annotated[float, BeforeValidator(finite_number), Field(allow_inf_nan=False)]
NonNegativeNumber = Annotated[FiniteNumber, Field(ge=0)]
Probability = Annotated[FiniteNumber, Field(ge=0, le=1)]
MissingReason = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9_]*$")]
PoolBasis = Literal["OFFICIAL_VERIFIED", "PATCH_POOL_MINUS_FEARLESS"]
EvidenceBasis = Literal["OBSERVED_OBJECTIVE", "OBSERVER_SPATIAL_PROXY", "MODEL_ESTIMATE"]
RoleName = Literal["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT"]
SeriesOrigin = Literal["SYNTHETIC", "MANUAL", "GRID_IMPORT"]
RoleTaskAudience = Literal["STAFF_ONLY", "PLAYER_VISIBLE"]


def sanitize_stop_prefix(value: str) -> str:
    """Collapse repeated leading 'Stop' prefixes so briefs never print 'Stop Stop...'."""
    cleaned = value.strip()
    return re.sub(r"^(?:stop(?:\s*[:.\-–—]\s*|\s+)){2,}", "Stop ", cleaned, flags=re.IGNORECASE)


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, validate_assignment=True, allow_inf_nan=False)


def require_missing_reasons(obj: Contract, fields: tuple[str, ...], reasons: dict[str, str]) -> None:
    null_fields = {name for name in fields if getattr(obj, name) is None}
    if set(reasons) != null_fields:
        missing = sorted(null_fields - set(reasons))
        unexpected = sorted(set(reasons) - null_fields)
        raise ValueError(f"missing reasons must exactly describe null fields; missing={missing}, unexpected={unexpected}")


class Perspective(Contract):
    kind: Literal["TEAM", "OBSERVER"]
    team_id: Identifier | None

    @model_validator(mode="after")
    def check_team(self) -> Self:
        if (self.kind == "TEAM") != (self.team_id is not None):
            raise ValueError("TEAM requires team_id; OBSERVER requires a null team_id")
        return self


class DecisionContext(Contract):
    schema_version: Literal["1.0"]
    workspace_id: Identifier
    branch_id: Identifier
    replay_session_id: Identifier | None
    series_id: Identifier
    series_context_id: Identifier
    series_context_version: PositiveInt
    map_id: Identifier | None
    game_no: PositiveInt
    mode: Literal["PRE_MATCH", "DRAFT_SIMULATION", "REPLAY", "SCRIM", "DELAYED_ANALYSIS", "AUTHORIZED_LIVE", "BETWEEN_GAMES", "POST_MATCH"]
    ruleset_id: Identifier
    patch_id: Identifier | None
    state_id: Identifier
    state_version: NonNegativeInt
    generation_id: Identifier
    snapshot_hash: Digest
    as_of: Timestamp
    cursor_game_ms: NonNegativeInt | None
    history_cutoff: Timestamp
    availability_basis: Identifier
    perspective: Perspective
    visibility_scope: Identifier
    plan_id: Identifier | None
    plan_version: PositiveInt | None
    opponent_belief_version: Identifier | None
    feature_set_version: Identifier | None
    model_bundle_version: Identifier | None
    dataset_version: Identifier | None
    policy_id: Identifier
    policy_version: PositiveInt
    context_missing_reasons: dict[str, MissingReason]

    @model_validator(mode="after")
    def check_context(self) -> Self:
        require_missing_reasons(self, ("replay_session_id", "map_id", "patch_id", "cursor_game_ms", "plan_id", "plan_version", "opponent_belief_version", "feature_set_version", "model_bundle_version", "dataset_version"), self.context_missing_reasons)
        if (self.plan_id is None) != (self.plan_version is None):
            raise ValueError("plan_id and plan_version must be present or absent together")
        if self.mode == "REPLAY" and (self.replay_session_id is None or self.cursor_game_ms is None or self.map_id is None):
            raise ValueError("REPLAY requires a session, map, and cursor")
        if datetime.fromisoformat(self.history_cutoff.replace("Z", "+00:00")) > datetime.fromisoformat(self.as_of.replace("Z", "+00:00")):
            raise ValueError("history_cutoff cannot be later than as_of")
        return self


class ContextReference(Contract):
    immutable_context_id: Identifier
    context_hash: Digest


class ContextBound(Contract):
    context: DecisionContext | None = None
    context_ref: ContextReference | None = None

    @model_validator(mode="after")
    def one_context(self) -> Self:
        if (self.context is None) == (self.context_ref is None):
            raise ValueError("exactly one non-null context or context_ref is required")
        return self


class Coordinates(Contract):
    x: FiniteNumber
    y: FiniteNumber


class ConditionObservedPayload(Contract):
    condition_id: Identifier
    value: bool | None
    missing_reason: MissingReason | None

    @model_validator(mode="after")
    def check_missing(self) -> Self:
        if (self.value is None) != (self.missing_reason is not None):
            raise ValueError("unknown condition requires a reason; known condition must have no reason")
        return self


class ItemPurchasedPayload(Contract):
    item_id: Identifier


class MapEndedPayload(Contract):
    winner_team_id: Identifier


class MapStartedPayload(Contract):
    start_kind: Literal["SYNTHETIC", "OBSERVED"]


class CanonicalEvent(Contract):
    schema_version: Literal["1.0"]
    event_id: Identifier
    event_revision: PositiveInt
    source_id: Identifier
    source_session_id: Identifier | None
    source_seq: NonNegativeInt | None
    correction_id: Identifier | None
    license_id: Identifier
    allowed_purposes: list[Identifier]
    series_id: Identifier
    map_id: Identifier
    game_ms: NonNegativeInt
    occurred_at: Timestamp | None
    received_at: Timestamp | None
    available_at: Timestamp | None
    ingest_at: Timestamp | None
    availability_basis: Identifier
    event_type: Literal["CONDITION_OBSERVED", "ITEM_PURCHASED", "MAP_STARTED", "MAP_ENDED"]
    actor_id: Identifier | None
    target_id: Identifier | None
    coords: Coordinates | None
    visibility_mask: Identifier
    payload: ConditionObservedPayload | ItemPurchasedPayload | MapStartedPayload | MapEndedPayload
    lineage: list[Identifier]
    missing_reasons: dict[str, MissingReason]

    @model_validator(mode="after")
    def check_event(self) -> Self:
        require_missing_reasons(self, ("source_session_id", "source_seq", "correction_id", "occurred_at", "received_at", "available_at", "ingest_at", "actor_id", "target_id", "coords"), self.missing_reasons)
        expected = {"CONDITION_OBSERVED": ConditionObservedPayload, "ITEM_PURCHASED": ItemPurchasedPayload, "MAP_STARTED": MapStartedPayload, "MAP_ENDED": MapEndedPayload}
        if not isinstance(self.payload, expected[self.event_type]):
            raise ValueError("event_type and typed payload do not match")
        if self.event_revision > 1 and self.correction_id is None:
            raise ValueError("a revised event requires a correction_id")
        if self.available_at is not None and self.occurred_at is not None:
            if datetime.fromisoformat(self.available_at.replace("Z", "+00:00")) < datetime.fromisoformat(self.occurred_at.replace("Z", "+00:00")):
                raise ValueError("event availability cannot precede occurrence")
        return self


class DraftStep(Contract):
    team_id: Identifier
    kind: Literal["PICK", "BAN"]


class PriorityDraftStep(Contract):
    priority: Literal["FIRST", "SECOND"]
    kind: Literal["PICK", "BAN"]


class MapSelection(Contract):
    blue_team_id: Identifier | None
    red_team_id: Identifier | None
    first_pick_team_id: Identifier | None
    second_pick_team_id: Identifier | None
    selection_right_team_id: Identifier | None
    basis: Literal["SYNTHETIC_FIXED_PROFILE", "SYNTHETIC_FIRST_SELECTION", "MANUAL_SELECTION"]
    source_id: Identifier
    missing_reason: Literal["DRAFT_PRIORITY_UNRESOLVED"] | None
    side_missing_reason: Literal["MAP_SIDE_UNRESOLVED"] | None = None

    @model_validator(mode="after")
    def validate_assignments(self) -> Self:
        sides = {self.blue_team_id, self.red_team_id}
        priorities = {self.first_pick_team_id, self.second_pick_team_id}
        for pair, reason in ((sides, self.side_missing_reason), (priorities, self.missing_reason)):
            if reason and pair != {None} or not reason and (len(pair) != 2 or None in pair):
                raise ValueError("Each assignment must name two distinct teams or carry a missing reason")
        if not self.side_missing_reason and not self.missing_reason and sides != priorities:
            raise ValueError("Map sides and draft priority must refer to the same eligible teams")
        known_teams = (sides | priorities) - {None}
        if known_teams and self.selection_right_team_id is not None and self.selection_right_team_id not in known_teams:
            raise ValueError("The selection right must belong to an eligible team")
        return self

    def side_for(self, team_id: str) -> Literal["BLUE", "RED", "UNKNOWN"]:
        if team_id == self.blue_team_id:
            return "BLUE"
        if team_id == self.red_team_id:
            return "RED"
        return "UNKNOWN"


class RuleSource(Contract):
    reference: Text
    retrieved_at: Timestamp
    content_hash: Digest
    sections: list[Text]


class Ruleset(Contract):
    schema_version: Literal["1.0"]
    ruleset_id: Identifier
    label: Text
    semantic_version: Identifier
    provenance: Literal["OFFICIAL_SOURCE", "CUSTOM_SIMULATION", "SYNTHETIC_FIXTURE"]
    verification_status: Literal["UNVERIFIED", "VERIFIED"]
    source_references: list[RuleSource]
    effective_scope: Text
    engine_schema_version: Literal["1.0"]
    validation_status: Literal["NOT_RUN", "PASS", "FAIL"]
    wins_required: PositiveInt
    max_games: PositiveInt
    champion_universe: list[Identifier] = Field(min_length=1)
    disabled_champions: list[Identifier]
    draft_order: Annotated[list[DraftStep], Field(min_length=1)] | Annotated[list[PriorityDraftStep], Field(min_length=1)]
    current_map_unique: bool
    history_pick_scope: Literal["NONE", "OWN_TEAM", "BOTH_TEAMS"]
    history_ban_scope: Literal["NONE", "OWN_TEAM", "BOTH_TEAMS"]
    history_eligibility: Literal["CONFIRMED_COMPLETED"]
    pool_basis: PoolBasis | None = None
    pool_basis_caveats: list[MissingReason] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_rules(self) -> Self:
        if len(set(self.champion_universe)) != len(self.champion_universe):
            raise ValueError("champion_universe must contain unique identities")
        if len(set(self.disabled_champions)) != len(self.disabled_champions) or not set(self.disabled_champions) <= set(self.champion_universe):
            raise ValueError("disabled champions must be a unique subset of the universe")
        if self.max_games < self.wins_required:
            raise ValueError("max_games cannot be smaller than wins_required")
        if self.verification_status == "VERIFIED" and (self.provenance != "OFFICIAL_SOURCE" or not self.source_references):
            raise ValueError("VERIFIED requires an official source and retained references")
        if len(set(self.pool_basis_caveats)) != len(self.pool_basis_caveats):
            raise ValueError("pool_basis_caveats must contain unique reason codes")
        if self.pool_basis == "PATCH_POOL_MINUS_FEARLESS" and "DISABLEMENTS_UNVERIFIED" not in self.pool_basis_caveats:
            raise ValueError("PATCH_POOL_MINUS_FEARLESS requires DISABLEMENTS_UNVERIFIED in pool_basis_caveats")
        return self


class ActivationRecord(Contract):
    actor_id: Identifier
    activated_at: Timestamp
    context_hash: Digest


class RoleTask(Contract):
    source_note_id: Identifier | None = None
    task_id: Identifier
    role: RoleName
    phase: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80, pattern=r"^[^\x00-\x1f\x7f]+$")]
    trigger: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240, pattern=r"^[^\x00]+$")]
    fallback: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240, pattern=r"^[^\x00]+$"), AfterValidator(sanitize_stop_prefix)]
    audience: RoleTaskAudience = "STAFF_ONLY"
    revoked_at: Timestamp | None = None
    updated_by: Identifier
    updated_at: Timestamp


class PlanRevision(Contract):
    schema_version: Literal["1.0"]
    workspace_id: Identifier
    branch_id: Identifier
    plan_id: Identifier
    plan_version: PositiveInt
    parent_version: PositiveInt | None
    lifecycle: Literal["PROPOSED", "ACTIVE", "SUPERSEDED", "ARCHIVED"]
    author_kind: Literal["HUMAN", "AGENT", "SYSTEM"]
    originating_context_ref: ContextReference
    series_intent: Text
    map_objectives: list[Text]
    constraints: list[Text]
    assumptions: list[Text]
    scenario_options: list[Text]
    timing_window_ids: list[Identifier]
    evidence_ids: list[Identifier]
    change_reason: Text
    activation: ActivationRecord | None
    role_tasks: list[RoleTask] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_activation(self) -> Self:
        if self.lifecycle == "PROPOSED" and self.activation is not None:
            raise ValueError("a proposed plan cannot already be activated")
        if self.lifecycle == "ACTIVE" and self.activation is None:
            raise ValueError("an active plan requires a recorded human activation")
        if self.parent_version is not None and self.parent_version >= self.plan_version:
            raise ValueError("parent_version must precede plan_version")
        return self


class Condition(Contract):
    condition_id: Identifier
    expected: bool
    description: Text


class NextCheck(Contract):
    clock_basis: Literal["GAME", "WALL", "CONTEXT"]
    game_ms: NonNegativeInt | None
    condition: Text


class TimingWindow(Contract):
    schema_version: Literal["1.0"]
    window_id: Identifier
    plan_id: Identifier
    plan_version: PositiveInt
    origin_context_ref: ContextReference
    clock_basis: Literal["GAME", "WALL", "CONTEXT"]
    goal: Text
    opening_conditions: list[Condition]
    closing_conditions: list[Condition]
    prerequisites: list[Condition]
    preparation_lead_time: NonNegativeInt
    earliest_game_ms: NonNegativeInt | None
    latest_game_ms: NonNegativeInt | None
    expiry_condition: Text
    next_check: NextCheck
    fallback: Text
    evidence_ids: list[Identifier]
    status: Literal["NOT_STARTED", "OPEN", "CLOSED", "INVALIDATED", "UNKNOWN"]
    missing_reasons: dict[str, MissingReason]

    @model_validator(mode="after")
    def check_times(self) -> Self:
        require_missing_reasons(self, ("earliest_game_ms", "latest_game_ms"), self.missing_reasons)
        if self.earliest_game_ms is not None and self.latest_game_ms is not None and self.earliest_game_ms > self.latest_game_ms:
            raise ValueError("earliest_game_ms cannot exceed latest_game_ms")
        return self


class Validity(Contract):
    clock_basis: Literal["GAME", "WALL", "CONTEXT"]
    valid_until: Timestamp | None
    condition: Text
    state_dependency_ids: list[Identifier]
    model_use_gate: Text


class CandidateAction(Contract):
    action_id: Identifier
    label: Text
    description: Text
    action_basis: Literal["PLAN_DERIVED", "DETERMINISTIC_RULE", "MODEL_DERIVED"]
    prerequisites: list[Condition]
    evidence_ids: list[Identifier]
    model_result_ids: list[Identifier]
    rule_id: Identifier | None
    admission: Literal["ADMITTED", "WITHHELD"]
    admission_reason_codes: list[MissingReason]

    @model_validator(mode="after")
    def check_basis(self) -> Self:
        if self.action_basis == "DETERMINISTIC_RULE" and self.rule_id is None:
            raise ValueError("a deterministic option requires a versioned rule_id")
        if self.action_basis == "MODEL_DERIVED" and not self.model_result_ids:
            raise ValueError("a model-derived option requires model_result_ids")
        if self.action_basis != "MODEL_DERIVED" and self.model_result_ids:
            raise ValueError("model results cannot silently support a non-model option")
        return self


class Recommendation(ContextBound):
    schema_version: Literal["1.0"]
    recommendation_id: Identifier
    revision: PositiveInt
    plan_id: Identifier | None
    plan_version: PositiveInt | None
    kind: Literal["OBSERVATION", "CHECK", "ACTION_OPTION", "PLAN_REVISION"]
    goal: Text
    candidate_actions: list[CandidateAction]
    prerequisites: list[Condition]
    timing_window_ids: list[Identifier]
    evidence_ids: list[Identifier]
    model_result_ids: list[Identifier]
    uncertainty_summary: Text
    alternatives: list[Text]
    limitations: list[Text]
    lifecycle: Literal["PROPOSED", "ACTIVE", "SUPERSEDED", "EXPIRED", "REVOKED"]
    validity: Validity
    supersedes_id: Identifier | None
    withdrawal_reason: Text | None

    @model_validator(mode="after")
    def check_recommendation(self) -> Self:
        if (self.plan_id is None) != (self.plan_version is None):
            raise ValueError("plan identity and version must be present together")
        if any(action.action_basis == "PLAN_DERIVED" for action in self.candidate_actions) and self.plan_id is None:
            raise ValueError("plan-derived options require a plan reference")
        if self.kind == "ACTION_OPTION" and not self.candidate_actions:
            raise ValueError("ACTION_OPTION requires at least one candidate")
        if self.kind != "ACTION_OPTION" and self.candidate_actions:
            raise ValueError("only ACTION_OPTION may prescribe candidate actions")
        if self.lifecycle == "REVOKED" and self.withdrawal_reason is None:
            raise ValueError("revocation requires a reason")
        return self


class ProbabilityEstimate(Contract):
    kind: Literal["PROBABILITY"]
    value: Probability


class CategoryProbability(Contract):
    label: Text
    probability: Probability


class CategoricalEstimate(Contract):
    kind: Literal["CATEGORICAL_DISTRIBUTION"]
    values: list[CategoryProbability] = Field(min_length=1)
    truncated_mass: Probability

    @model_validator(mode="after")
    def check_mass(self) -> Self:
        if len({item.label for item in self.values}) != len(self.values):
            raise ValueError("categorical labels must be unique")
        if not math.isclose(sum(item.probability for item in self.values) + self.truncated_mass, 1.0, abs_tol=1e-8):
            raise ValueError("category and truncated probability mass must sum to one")
        return self


class TimeQuantileEstimate(Contract):
    kind: Literal["TIME_QUANTILE"]
    quantile: Probability
    value: NonNegativeInt
    unit: Literal["ms"]
    reference_event: Text


class DescriptiveEstimate(Contract):
    kind: Literal["DESCRIPTIVE_VALUE"]
    value: FiniteNumber
    unit: Text


Estimate = Annotated[ProbabilityEstimate | CategoricalEstimate | TimeQuantileEstimate | DescriptiveEstimate, Field(discriminator="kind")]


class Uncertainty(Contract):
    interval_type: Literal["PARAMETER", "PREDICTION", "CALIBRATION"]
    method: Text
    level: Probability
    lower: FiniteNumber
    upper: FiniteNumber
    limitations: list[Text]

    @model_validator(mode="after")
    def check_bounds(self) -> Self:
        if self.lower > self.upper:
            raise ValueError("interval lower bound cannot exceed upper bound")
        return self


class Support(Contract):
    unit: Text
    n: NonNegativeInt | None
    effective_n: NonNegativeNumber | None
    cutoff: Timestamp | None
    coverage: Probability | None
    support_groups: list[Text]
    missing_reasons: dict[str, MissingReason]

    @model_validator(mode="after")
    def check_missing(self) -> Self:
        require_missing_reasons(self, ("n", "effective_n", "cutoff", "coverage"), self.missing_reasons)
        return self


class ModelResult(ContextBound):
    schema_version: Literal["1.0"]
    result_id: Identifier
    request_id: Identifier
    synthetic: bool
    model_id: Identifier
    model_version: Identifier
    status: Literal["OK", "DESCRIPTIVE_ONLY", "NO_RECOMMENDATION"]
    target: Identifier
    target_definition_id: Identifier
    estimate_kind: Literal["PROBABILITY", "CATEGORICAL_DISTRIBUTION", "TIME_QUANTILE", "DESCRIPTIVE_VALUE"]
    estimate: Estimate | None
    uncertainty: Uncertainty | None
    support: Support
    evidence_ids: list[Identifier]
    evidence_class: Literal["OBSERVED", "MODEL_ESTIMATE", "CAUSAL_EVIDENCE"] | None
    evidence_basis: EvidenceBasis | None = None
    assumptions: list[Text]
    reason_codes: list[MissingReason]
    validity: Validity

    @model_validator(mode="after")
    def check_estimate(self) -> Self:
        if self.estimate is not None and self.estimate.kind != self.estimate_kind:
            raise ValueError("estimate_kind and typed estimate do not match")
        if self.status == "NO_RECOMMENDATION":
            if self.estimate is not None or self.uncertainty is not None or not self.reason_codes:
                raise ValueError("abstention requires null estimate, null uncertainty, and explicit reasons")
        elif self.estimate is None:
            raise ValueError("a result claiming an estimate requires a typed estimate")
        if self.status == "DESCRIPTIVE_ONLY" and self.estimate_kind != "DESCRIPTIVE_VALUE":
            raise ValueError("DESCRIPTIVE_ONLY cannot advertise a probability or time forecast")
        if self.status == "OK" and self.validity.model_use_gate == "NOT_ADMITTED":
            raise ValueError("an OK estimate cannot declare itself unadmitted")
        if self.evidence_basis == "OBSERVER_SPATIAL_PROXY" and self.evidence_class == "CAUSAL_EVIDENCE":
            raise ValueError("OBSERVER_SPATIAL_PROXY cannot claim CAUSAL_EVIDENCE")
        if self.evidence_basis == "MODEL_ESTIMATE" and self.evidence_class is not None and self.evidence_class != "MODEL_ESTIMATE":
            raise ValueError("evidence_basis MODEL_ESTIMATE requires evidence_class MODEL_ESTIMATE when set")
        return self


CORE_CONTRACTS: dict[str, type[Contract]] = {
    model.__name__: model for model in (
        DecisionContext, ContextReference, CanonicalEvent, Ruleset, PlanRevision,
        TimingWindow, Recommendation, ModelResult,
    )
}


def load_json_contract(model: type[Contract], text: str) -> Contract:
    """Reject duplicate keys/non-JSON numbers before validating an external payload."""
    def unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    def reject_constant(value: str) -> None:
        raise ValueError(f"non-finite JSON number: {value}")

    value = json.loads(text, object_pairs_hook=unique_pairs, parse_constant=reject_constant)
    return model.model_validate(value)
