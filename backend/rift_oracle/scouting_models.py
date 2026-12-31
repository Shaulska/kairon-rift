"""Typed wire models for Stage 2 point-in-time opponent scouting and plan attachment."""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, StringConstraints, model_validator

from rift_contracts.models import (
    Contract, Identifier, NonNegativeInt, NonNegativeNumber, PositiveInt, Probability, Timestamp,
)

CoachNote = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=400)]
ScoutingSourceMode = Literal["LOCAL_GRID_ARCHIVE", "LEAGUEPEDIA_ARCHIVE", "SYNTHETIC_FIXTURE"]
ScoutingAxis = Literal["ROLE_POOL_BLIND", "OBJECTIVE_TRADEOFF", "RIVER_ENTRY_PROXY", "SERIES_ADAPTATION"]
ScoutingEvidenceBasis = Literal["OBSERVED_OBJECTIVE", "OBSERVER_SPATIAL_PROXY", "OBSERVED_DRAFT"]
ScoutingVisibility = Literal["OBSERVER_OBJECTIVE", "TEAM_VISION_UNKNOWN", "PUBLIC_DRAFT"]
DecisionEffect = Literal["CONFIRMS", "CHALLENGES", "REOPENS"]
RoleName = Literal["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT"]
TriStateOutcome = Literal["YES", "NO", "UNKNOWN"]


class AttachedScoutingFinding(Contract):
    finding_id: Identifier
    team_id: Identifier
    team_name: str = Field(min_length=1, max_length=160)
    as_of: Timestamp
    cutoff: Timestamp
    axis: ScoutingAxis
    evidence_basis: ScoutingEvidenceBasis
    visibility: ScoutingVisibility
    source_mode: ScoutingSourceMode
    summary: CoachNote
    target_assumption: CoachNote
    decision_effect: DecisionEffect
    denominator: NonNegativeInt
    attached_at: Timestamp | None = None


class ScoutingTeamSummary(Contract):
    team_id: Identifier
    name: str
    map_count: NonNegativeInt
    series_count: NonNegativeInt
    patches: list[str]
    earliest_release: Timestamp | None
    latest_release: Timestamp | None


class ScoutingTeamsResponse(Contract):
    schema_version: Literal["1.0"]
    source_mode: ScoutingSourceMode
    synthetic: bool
    model_admission: Literal["MODEL_NOT_ADMITTED"]
    embargo_hours: Literal[24]
    patches: list[str]
    earliest_release: Timestamp | None
    latest_release: Timestamp | None
    default_as_of: Timestamp
    teams: list[ScoutingTeamSummary]


class ChampionFrequency(Contract):
    champion_name: str
    count: PositiveInt
    share: Probability


class RolePoolEntry(Contract):
    role: RoleName
    resolved_picks: NonNegativeInt
    top_champions: list[ChampionFrequency]


class RolePoolSummary(Contract):
    evidence_basis: Literal["OBSERVED_OBJECTIVE", "OBSERVED_DRAFT"]
    total_picks: NonNegativeInt
    resolved_picks: NonNegativeInt
    unresolved_picks: NonNegativeInt
    quarantined_picks: NonNegativeInt
    roles: list[RolePoolEntry]
    top_team_bans: list[ChampionFrequency]
    top_bans_against: list[ChampionFrequency]


class OpeningAccess(Contract):
    champion_name: str
    first_team_pick: NonNegativeInt = 0
    b1_first: NonNegativeInt = 0
    b1_open: NonNegativeInt = 0
    b1_picked: NonNegativeInt = 0
    picked_when_open: NonNegativeInt
    open_maps: NonNegativeInt
    prior_pick: NonNegativeInt
    banned: NonNegativeInt
    taken: NonNegativeInt
    unknown: NonNegativeInt


class DraftRecall(Contract):
    released_at: Timestamp
    earlier_maps: PositiveInt
    missed_access: dict[str, str] = Field(default_factory=dict)
    frequent_picks: list[str]
    actual_picks: list[str]


class AccessExclusions(Contract):
    prior_pick: NonNegativeInt
    banned: NonNegativeInt
    taken: NonNegativeInt


class ChampionPriority(ChampionFrequency):
    k_picked: NonNegativeInt = 0
    n_open: NonNegativeInt = 0
    n_total: NonNegativeInt = 0
    unknown_count: NonNegativeInt = 0
    first_turn_k: NonNegativeInt = 0
    access_exclusions: AccessExclusions = Field(default_factory=lambda: AccessExclusions(prior_pick=0, banned=0, taken=0))
    pick_when_open_rate: Probability | None = None

    @model_validator(mode="after")
    def validate_partition(self):
        excluded = self.access_exclusions
        if not self.first_turn_k <= self.k_picked <= self.n_open:
            raise ValueError("Open picks must fit the known opportunities.")
        if self.n_open + self.unknown_count + excluded.prior_pick + excluded.banned + excluded.taken != self.n_total:
            raise ValueError("Opening access must partition all maps.")
        if self.pick_when_open_rate != (self.k_picked / self.n_open if self.n_open else None):
            raise ValueError("Opening rate requires a known denominator.")
        return self


class SeriesGameDraftSummary(Contract):
    opening_access: list[OpeningAccess] = Field(default_factory=list)
    recall: DraftRecall | None = None
    game_number: PositiveInt
    maps: NonNegativeInt
    series: NonNegativeInt
    pick_actions: NonNegativeInt
    ban_actions: NonNegativeInt
    top_picks: list[ChampionPriority]
    top_bans: list[ChampionFrequency]


class OpenSample(Contract):
    k_picked: NonNegativeInt
    n_open: NonNegativeInt
    unknown_count: NonNegativeInt
    wilson_95: list[Probability] | None


class AccessComparison(Contract):
    champion_name: str
    game_one: OpenSample
    game_three_plus: OpenSample


class BanFollowUp(Contract):
    ban: str
    pick: str
    count: PositiveInt
    maps: PositiveInt


class SeriesAdaptationSummary(Contract):
    paired_series_count: NonNegativeInt = 0
    champions_tested: NonNegativeInt = 0
    comparisons: list[AccessComparison] = Field(default_factory=list)
    after_ban: list[BanFollowUp] = Field(default_factory=list)
    evidence_basis: Literal["OBSERVED_DRAFT"]
    complete_draft_maps: NonNegativeInt
    complete_draft_series: NonNegativeInt
    games: list[SeriesGameDraftSummary]


class BlindPickSummary(Contract):
    total_draft_picks: NonNegativeInt
    resolved_at_pick: NonNegativeInt
    flex_ambiguous: NonNegativeInt
    unknown_role: NonNegativeInt
    blind_picks: NonNegativeInt
    response_picks: NonNegativeInt
    unclassifiable_picks: NonNegativeInt
    blind_rate_among_resolved: Probability | None
    blind_wilson_95: list[Probability] | None
    censoring_bounds: list[Probability] | None


class RateWithBounds(Contract):
    yes: NonNegativeInt
    no: NonNegativeInt
    unknown: NonNegativeInt
    known_denominator: NonNegativeInt
    total_denominator: NonNegativeInt
    known_rate: Probability | None
    wilson_95: list[Probability] | None
    censoring_bounds: list[Probability] | None


class ObjectiveCohortStats(Contract):
    team_maps: NonNegativeInt
    first_dragon: RateWithBounds
    void_grub: RateWithBounds
    joint_counts: dict[str, NonNegativeInt]
    grub_given_first_dragon_yes: RateWithBounds
    grub_given_first_dragon_no: RateWithBounds


class ObjectiveTradeoffSummary(Contract):
    evidence_basis: Literal["OBSERVED_OBJECTIVE"]
    cutoff_seconds: Literal[600]
    team: ObjectiveCohortStats
    matched_patch_peers: ObjectiveCohortStats


class SpatialCohortStats(Contract):
    team_maps: NonNegativeInt
    observed_maps: NonNegativeInt
    bot_river_2p_observed: NonNegativeInt
    bot_river_2p_median_sec: NonNegativeNumber | None
    top_river_2p_observed: NonNegativeInt
    top_river_2p_median_sec: NonNegativeNumber | None
    mean_bot_300_360: NonNegativeNumber | None
    mean_top_300_360: NonNegativeNumber | None
    mean_bot_480_540: NonNegativeNumber | None
    mean_top_480_540: NonNegativeNumber | None


class SpatialProxySummary(Contract):
    evidence_basis: Literal["OBSERVER_SPATIAL_PROXY"]
    visibility: Literal["TEAM_VISION_UNKNOWN"]
    caveat: str
    team: SpatialCohortStats
    matched_patch_peers: SpatialCohortStats


class ScoutingEpisodeRef(Contract):
    archival_status: Literal["ACTIVE_ERA", "PRE_RESET_ARCHIVAL"] = "ACTIVE_ERA"
    episode_ref: str
    series_id: str
    session: PositiveInt
    game_id: str
    game_number: PositiveInt
    released_at: Timestamp
    patch: str | None
    side: Literal["blue", "red"]
    cutoff_seconds: Literal[600]
    first_dragon: TriStateOutcome
    void_grub: TriStateOutcome
    spatial_observed_bins: NonNegativeInt | None


class ScoutingExclusions(Contract):
    sparse_support: bool
    warnings: list[str]
    missing_patch_maps: NonNegativeInt
    incomplete_draft_maps: NonNegativeInt
    invalid_outcome_maps: NonNegativeInt
    unresolved_role_picks: NonNegativeInt
    quarantined_role_picks: NonNegativeInt
    unknown_first_dragon_maps: NonNegativeInt
    unknown_void_grub_maps: NonNegativeInt


class ScoutingFindingCandidate(Contract):
    adjusted_p_value: Probability | None = None
    finding_id: Identifier
    axis: ScoutingAxis
    title: str
    summary: CoachNote
    evidence_basis: ScoutingEvidenceBasis
    visibility: ScoutingVisibility
    denominator: NonNegativeInt
    cutoff: Timestamp
    suggested_assumption: CoachNote
    caveat: str


class PatchRegimeContext(Contract):
    active_reset_patch: str | None
    effective_from_patch: str | None
    pre_reset_excluded_maps: NonNegativeInt
    pre_reset_maps: NonNegativeInt
    active_era_maps: NonNegativeInt
    crosses_regime_reset_boundary: bool
    warnings: list[Literal["CROSSES_REGIME_RESET_BOUNDARY", "PRE_RESET_ARCHIVAL"]]


class ScoutingProfileResponse(Contract):
    regime: PatchRegimeContext
    schema_version: Literal["1.0"]
    source_mode: ScoutingSourceMode
    synthetic: bool
    model_admission: Literal["MODEL_NOT_ADMITTED"]
    team_id: Identifier
    team_name: str
    as_of: Timestamp
    embargo_hours: Literal[24]
    effective_release_cutoff: Timestamp
    patch_filter: str | None
    matched_patches: list[str]
    eligible_series_count: NonNegativeInt
    eligible_team_maps: NonNegativeInt
    role_pools: RolePoolSummary
    series_adaptation: SeriesAdaptationSummary
    blind_picks: BlindPickSummary
    objectives: ObjectiveTradeoffSummary
    spatial: SpatialProxySummary
    episodes: list[ScoutingEpisodeRef]
    exclusions: ScoutingExclusions
    decision_findings: list[ScoutingFindingCandidate]
    access_findings: dict[str, ScoutingFindingCandidate] = Field(default_factory=dict)
    limitations: list[str]
