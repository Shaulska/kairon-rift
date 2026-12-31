"""Typed wire models for Stage 3 shadow draft-range (M02_L2_cond) and 5! flex resolution."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from rift_contracts.models import (
    Contract, Digest, Identifier, NonNegativeInt, NonNegativeNumber, PoolBasis, PositiveInt, Probability, Timestamp,
)

from .ops_models import RegimeAdmissionStatus
from .scouting_models import RoleName, ScoutingSourceMode

DraftRangeStatus = Literal["ACTIVE_TURN", "DRAFT_COMPLETE", "PRIORITY_UNRESOLVED", "EMPTY_LEGAL_POOL", "REGIME_WITHHELD"]
FlexStatus = Literal["RESOLVED", "FLEX_AMBIGUOUS", "UNKNOWN"]
FlexBasis = Literal["PLAYER_CHAMPION", "PLAYER", "CHAMPION", "UNKNOWN"]
DraftSide = Literal["BLUE", "RED", "UNKNOWN"]


class DraftRangeCandidate(Contract):
    rank: PositiveInt
    champion_id: Identifier
    champion_name: str = Field(min_length=1, max_length=160)
    probability: Probability
    riot_catalog_image_url: str | None = None


class FlexPickMarginal(Contract):
    champion_id: Identifier
    champion_name: str = Field(min_length=1, max_length=160)
    status: FlexStatus
    resolved_role: RoleName | None = None
    basis: FlexBasis
    role_marginals: dict[RoleName, Probability]


class TeamFlexAssignment(Contract):
    team_id: Identifier
    team_name: str = Field(min_length=1, max_length=160)
    side: DraftSide
    status: FlexStatus
    entropy_bits: NonNegativeNumber
    unassigned_mass: Probability
    assignment_count: NonNegativeInt
    top_assignment_probability: Probability | None = None
    picks: list[FlexPickMarginal]


class M01MapWinAbstention(Contract):
    status: Literal["ABSTAIN"] = "ABSTAIN"
    serving_admission: Literal["MODEL_NOT_ADMITTED"] = "MODEL_NOT_ADMITTED"
    reason_code: Literal["KR_GRID_03_AWAITING_SEALED_HOLDOUT"] = "KR_GRID_03_AWAITING_SEALED_HOLDOUT"
    estimate: None = None
    message: str = "Map win forecast unavailable (MODEL_NOT_ADMITTED — KR-GRID-03 awaiting sealed holdout)."


class DraftRangeResponse(Contract):
    regime_admission_status: RegimeAdmissionStatus = "SAME_REGIME"
    schema_version: Literal["1.0"]
    workspace_id: Identifier
    branch_id: Identifier
    game_no: PositiveInt
    draft_id: Identifier
    draft_version: NonNegativeInt
    context_hash: Digest
    as_of: Timestamp
    embargo_hours: Literal[24]
    effective_release_cutoff: Timestamp
    status: DraftRangeStatus
    turn: PositiveInt | None
    acting_team_id: Identifier | None
    acting_team_name: str | None
    action_kind: Literal["PICK", "BAN"] | None
    phase: str | None
    patch_id: str | None
    legal_pool_size: NonNegativeInt
    pool_basis: PoolBasis
    pool_basis_caveats: list[str]
    source_mode: ScoutingSourceMode
    synthetic: bool
    top_k: PositiveInt
    candidates: list[DraftRangeCandidate]
    other_mass: Probability | None
    other_count: NonNegativeInt
    probability_sum: Probability | None
    model_id: Literal["M02_L2_cond"]
    model_weights_sha256: Digest | None
    serving_admission: Literal["MODEL_NOT_ADMITTED"]
    shadow_status: Literal["OFFLINE_PROSPECTIVE_CANDIDATE_PENDING_G0_G8"]
    flex_by_team: list[TeamFlexAssignment]
    m01_map_win: M01MapWinAbstention
    limitations: list[str]
