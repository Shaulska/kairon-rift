"""Read-only professional evidence. Structural estimates are separate from observations."""
from typing import Literal, get_args

from pydantic import BaseModel, ConfigDict, Field, model_validator
from .champion_names import champion_key
from rift_contracts.models import Contract, NonNegativeInt, Timestamp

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
    latest_match_utc: Timestamp | None = None
    built_at_utc: Timestamp | None = None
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
    damage_ad_pct: int | None
    damage_ap_pct: int | None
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


MatchupMode = Literal["1v1", "2v2"]
MatchupLane = Literal["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT", "BOT_2V2", "MID_JGL_2V2"]


class KbMatchupsQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: MatchupMode = "1v1"
    lane: MatchupLane | None = None
    champion_id: str | None = Field(default=None, min_length=1, max_length=64)
    opponent_id: str | None = Field(default=None, min_length=1, max_length=64)
    ally_partner_id: str | None = Field(default=None, min_length=1, max_length=64)
    opponent_partner_id: str | None = Field(default=None, min_length=1, max_length=64)
    league: Cohort = "ALL_TIER1"
    from_patch: str | None = None
    to_patch: str | None = None
    limit: int = Field(default=30, ge=1, le=100)

    @model_validator(mode="after")
    def ordered_slots(self):
        if self.mode != "2v2" and (self.ally_partner_id or self.opponent_partner_id):
            raise ValueError("Partner slots require 2v2.")
        slots = (self.champion_id, self.ally_partner_id, self.opponent_id, self.opponent_partner_id)
        keys = [champion_key(value) for value in slots if value is not None]
        if not all(keys) or len(keys) != len(set(keys)):
            raise ValueError("Use a distinct champion for each matchup slot.")
        return self


class KbMatchupSampleMatch(Contract):
    match_id: str
    league: Cohort
    patch_id: str
    game_date_utc: str
    blue_team: str | None
    red_team: str | None
    ally_side: Literal["BLUE", "RED"]
    win: bool
    lane_delta_15m: float | None
    ally_comp: list[str]
    enemy_comp: list[str]


class KbMatchupDetailAvailability(Contract):
    scoreboard_comp: Literal["AVAILABLE"] = "AVAILABLE"
    lane_delta_15m: Literal["AVAILABLE_WHEN_OBSERVED"] = "AVAILABLE_WHEN_OBSERVED"
    lane_delta_7m: Literal["NOT_AVAILABLE_IN_KB"] = "NOT_AVAILABLE_IN_KB"
    pro_stage_builds_runes: Literal["NOT_AVAILABLE_IN_KB"] = "NOT_AVAILABLE_IN_KB"
    soloq_top_items_runes: Literal["SEPARATE_SOLOQ_COHORT"] = "SEPARATE_SOLOQ_COHORT"


class KbMatchupSoloqReference(Contract):
    source_cohort: Literal["PRO_PLAYER_SOLOQ"] = "PRO_PLAYER_SOLOQ"
    evidence_basis: Literal["SOLOQ_EARLY_SIGNAL"] = "SOLOQ_EARLY_SIGNAL"
    champion_id: str
    games: NonNegativeInt
    top_items: list[int]
    top_runes: list[int]


class KbMatchupEntry(Contract):
    ally_champions: list[str]
    enemy_champions: list[str]
    games: NonNegativeInt
    wins: NonNegativeInt
    prior_weight_m: float
    shrunk_win_rate: float | None
    wilson_95: list[float] | None
    sparse_support: bool
    lane_delta_15m_avg: float | None
    lane_delta_15m_n: NonNegativeInt
    source_cohort: Literal["PRO_STAGE"] = "PRO_STAGE"
    evidence_basis: Literal["DESCRIPTIVE_PRO_COHORT"] = "DESCRIPTIVE_PRO_COHORT"
    sample_matches: list[KbMatchupSampleMatch]
    soloq_reference: list[KbMatchupSoloqReference] = Field(default_factory=list)


class KbMatchupsResponse(KbScope):
    configured: bool
    horizon: KbHorizon
    mode: MatchupMode
    lane: MatchupLane
    source_cohort: Literal["PRO_STAGE"] = "PRO_STAGE"
    detail_availability: KbMatchupDetailAvailability
    matchups: list[KbMatchupEntry]
