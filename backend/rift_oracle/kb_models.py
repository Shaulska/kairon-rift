"""Read-only professional evidence. Structural estimates are separate from observations."""
from typing import Literal, get_args

from pydantic import BaseModel, ConfigDict, Field
from rift_contracts.models import Contract, NonNegativeInt

Cohort = Literal["ALL_TIER1", "LCK", "LPL", "LEC", "LCP", "LCS"]
LEAGUES = tuple(name for name in get_args(Cohort) if name != "ALL_TIER1")
Role = Literal["ALL", "TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT"]


class KbQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    league: Cohort = "ALL_TIER1"
    role: Role = "ALL"
    from_patch: str | None = None
    to_patch: str | None = None
    limit: int = Field(default=200, ge=1, le=250)


class KbScope(Contract):
    cohort_exclusion_policy: Literal["TIER1_MAJOR_ONLY"]
    admitted_leagues: list[str]
    selected_cohort: Cohort
    excluded_scope: Literal["NON_TIER1_AND_ACADEMY_EXCLUDED"]
    license_tags: list[str]
    evidence_basis: Literal["DESCRIPTIVE_PRO_COHORT"]
    league_counts: dict[str, NonNegativeInt]
    quarantine_summary: dict[str, NonNegativeInt]
    total_matches: NonNegativeInt
    sqlite_sha256: str | None
    synthetic: bool


class KbStatusResponse(KbScope):
    configured: bool
    available_patches: list[str]
    active_reset_patch: str | None
    structural_champions_count: NonNegativeInt


class KbHorizon(Contract):
    effective_from_patch: str | None
    to_patch: str | None
    active_reset_patch: str | None
    crosses_regime_reset_boundary: bool
    pre_reset_matches: NonNegativeInt
    active_era_matches: NonNegativeInt
    pre_reset_excluded_matches: NonNegativeInt
    warnings: list[str]


class KbStructural(Contract):
    champion_id: str
    patch_id: str
    ddragon_build: str
    damage_ad_pct: int
    damage_ap_pct: int
    engage_score: float
    disengage_score: float
    range_band: Literal["MELEE", "SHORT", "MEDIUM", "LONG"]
    waveclear_band: Literal["LOW", "MEDIUM", "HIGH"]
    scaling_profile: Literal["EARLY", "MID", "LATE", "BALANCED"]
    tags: list[str]
    profile_basis: Literal["DDRAGON_DETERMINISTIC_STRUCTURAL"]


class KbRecord(Contract):
    champion_id: str
    games: NonNegativeInt
    wins: NonNegativeInt
    prior_weight_m: float
    shrunk_win_rate: float | None
    wilson_95: list[float] | None
    sparse_support: bool
    lane_delta_15m_avg: float | None
    lane_delta_15m_n: NonNegativeInt


class KbChampion(KbRecord):
    bans: NonNegativeInt
    presence_rate: float | None
    blind_picks: NonNegativeInt
    response_picks: NonNegativeInt
    blind_rate: float | None
    structural_profile: KbStructural | None


class KbChampionsResponse(KbScope):
    horizon: KbHorizon
    role: Role
    champions: list[KbChampion]


class KbRelation(KbRecord):
    role: Role


class KbChampionRelationsResponse(KbScope):
    horizon: KbHorizon
    role: Role
    champion_id: str
    structural_profile: KbStructural | None
    synergies: list[KbRelation]
    matchups: list[KbRelation]
