"""Typed wire models for Stage 6 Grounded Strategic Agent Q&A and claim verification."""
from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field, StringConstraints

from rift_contracts.models import (
    Contract,
    ContextReference,
    Identifier,
    NonNegativeInt,
    Perspective,
    PoolBasis,
    PositiveInt,
)

AgentFocus = Literal["AUTO", "DRAFT_BRANCH", "TIMING_WINDOW", "SCOUTING", "REVIEW_ADAPTATION"]
AgentIntent = Literal[
    "DRAFT_BRANCH",
    "TIMING_WINDOW",
    "SCOUTING",
    "REVIEW_ADAPTATION",
    "UNSUPPORTED_FORECAST",
    "UNSUPPORTED_ACTION",
    "PROMPT_INJECTION",
]
AgentSourceModule = Literal["DRAFT_RANGE", "SCOUTING", "PLAN_MONITOR", "ASSESSMENT", "WORKSPACE"]
AgentEvidenceBasis = Literal["OBSERVED_OBJECTIVE", "OBSERVED_DRAFT", "OBSERVER_SPATIAL_PROXY", "MODEL_ESTIMATE", "PLAN_FACT"]
AgentAnswerStatus = Literal[
    "ANSWERED",
    "ABSTAIN_UNSUPPORTED",
    "ABSTAIN_STALE_CONTEXT",
    "ABSTAIN_MISSING_EVIDENCE",
]
AgentActionBasis = Literal["PLAN_DERIVED", "DETERMINISTIC_RULE", "NONE"]
LanguageMode = Literal["DETERMINISTIC_TEMPLATE", "REPHRASED_VERIFIED", "DETERMINISTIC_FALLBACK"]

AgentQuestionText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class AgentAskRequest(Contract):
    schema_version: Literal["1.0"] = "1.0"
    question: AgentQuestionText
    expected_state_version: NonNegativeInt
    context_ref: ContextReference
    focus: AgentFocus = "AUTO"
    as_of_seconds: NonNegativeInt | None = None
    include_correction: bool = Field(default=False, strict=True)
    perspective: Perspective | None = None


class AgentCitation(Contract):
    citation_id: Identifier
    evidence_id: str = Field(min_length=1, max_length=160)
    source_module: AgentSourceModule
    evidence_basis: AgentEvidenceBasis
    pool_basis: PoolBasis | None = None
    visibility_basis: str = Field(min_length=1, max_length=80)
    as_of: str = Field(min_length=1, max_length=80)
    summary: str = Field(min_length=1, max_length=500)
    immutable_values: dict[str, Any] = Field(default_factory=dict)


class AgentAnswerSections(Contract):
    what_changed: str = Field(min_length=1, max_length=800)
    plan_impact: str = Field(min_length=1, max_length=800)
    available_option: str = Field(min_length=1, max_length=800)
    condition_or_deadline: str = Field(min_length=1, max_length=800)
    alternative: str = Field(min_length=1, max_length=800)
    unknowns_and_limitations: str = Field(min_length=1, max_length=800)


class ClaimVerificationResult(Contract):
    passed: bool = Field(strict=True)
    language_mode: LanguageMode
    fallback_used: bool = Field(strict=True)
    rejection_reasons: list[str] = Field(default_factory=list)
    verified_numbers: list[str] = Field(default_factory=list)


class AgentAnswerResponse(Contract):
    schema_version: Literal["1.0"] = "1.0"
    answer_id: Identifier
    workspace_id: Identifier
    branch_id: Identifier
    game_no: PositiveInt
    stage: Literal["DRAFT", "PLAN", "REPLAY", "REVIEW", "COMPLETE"]
    state_version: NonNegativeInt
    generation_id: Identifier
    context_ref: ContextReference
    question: str = Field(min_length=1, max_length=500)
    intent: AgentIntent
    status: AgentAnswerStatus
    action_basis: AgentActionBasis
    summary: str = Field(min_length=1, max_length=1200)
    sections: AgentAnswerSections
    citations: list[AgentCitation]
    evidence_ids: list[str]
    pool_basis: PoolBasis
    pool_basis_caveats: list[str]
    serving_admission: Literal["MODEL_NOT_ADMITTED"] = "MODEL_NOT_ADMITTED"
    verification: ClaimVerificationResult
    coach_authority_notice: str = Field(min_length=1, max_length=400)
    abstain_reason_codes: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
