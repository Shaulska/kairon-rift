"""PA43. Only the internal roster identity may cross the HTTP boundary."""
from typing import Literal

from pydantic import Field
from rift_contracts.models import Contract, NonNegativeInt

from .kb_models import Cohort, KbHorizon, KbQuery, Role


class SoloqQuery(KbQuery):
    team_id: str | None = Field(default=None, min_length=1, max_length=240)
    champion_id: str | None = Field(default=None, min_length=1, max_length=64)
    include_unverified_aliases: bool = False
    as_of_utc: str | None = None
    limit: int = Field(default=50, ge=1, le=100)


class PracticeSummary(Contract):
    champion_id: str
    games: NonNegativeInt
    wins: NonNegativeInt
    prior_weight_m: float
    shrunk_win_rate: float
    wilson_95: list[float]
    sparse_support: bool


class SoloqChampion(PracticeSummary):
    distinct_pros: NonNegativeInt
    last_7d_games: NonNegativeInt
    first_seen_on_patch: str
    top_items: list[int]
    top_runes: list[int]
    verified_games: NonNegativeInt
    unverified_alias_games: NonNegativeInt


class PocketPickAlert(Contract):
    pro_player_id: str
    player_name: str
    team_id: str
    league: Cohort
    role: Role
    champion_id: str
    games: NonNegativeInt
    wins: NonNegativeInt
    last_7d_games: NonNegativeInt
    first_seen_on_patch: str
    link_status: Literal["VERIFIED_PRO_ACCOUNT", "UNVERIFIED_ALIAS"]
    verified_at_utc: str | None
    verification_source: str
    top_items: list[int]
    top_runes: list[int]


class SoloqSignalsResponse(Contract):
    configured: bool
    source_cohort: Literal["PRO_PLAYER_SOLOQ"]
    evidence_basis: Literal["SOLOQ_EARLY_SIGNAL"]
    riot_product_registration_status: Literal["NOT_VERIFIED_PRODUCTION_KEY_REQUIRED"]
    cohort_exclusion_policy: Literal["TIER1_MAJOR_ONLY"]
    admitted_leagues: list[str]
    selected_cohort: Cohort
    excluded_scope: Literal["NON_TIER1_AND_ACADEMY_EXCLUDED"]
    include_unverified_aliases: bool
    tracked_verified_accounts: NonNegativeInt
    tracked_unverified_accounts: NonNegativeInt
    excluded_unverified_alias_games: NonNegativeInt
    excluded_retired_games: NonNegativeInt
    total_soloq_games: NonNegativeInt
    as_of_reference_utc: str | None
    sqlite_sha256: str | None
    synthetic: bool
    horizon: KbHorizon
    champions: list[SoloqChampion]
    pocket_pick_alerts: list[PocketPickAlert]
