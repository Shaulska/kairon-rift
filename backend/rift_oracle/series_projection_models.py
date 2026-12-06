"""Coach-visible conditional draft paths and independently observed fictional cohorts."""
from typing import Annotated, Literal

from pydantic import Field
from rift_contracts.models import Contract, Identifier, MapSelection, NonNegativeInt, PoolBasis, PositiveInt, Timestamp

from .assessment_models import BranchId

Score = Annotated[list[NonNegativeInt], Field(min_length=2, max_length=2)]


class ProjectedGame(Contract):
    selection: MapSelection | None = None
    game_no: PositiveInt
    reachable_scores: list[Score]
    score_before: Score
    assumed_winner_team_id: Identifier
    score_after: Score
    available_by_team: dict[str, list[Identifier]]
    picks_by_team: dict[str, list[Identifier]]
    fallback_status: Literal["RESERVED", "PICKED_NOW", "UNAVAILABLE", "UNUSED_AT_END"]


class SeriesBranch(Contract):
    branch_id: BranchId
    assumption: str
    games: list[ProjectedGame]


class SeriesProjection(Contract):
    ruleset_id: Identifier | None = None
    cutoff: Timestamp | None = None
    pool_basis: PoolBasis = "PATCH_POOL_MINUS_FEARLESS"
    pool_basis_caveats: list[str] = Field(default_factory=lambda: ["DISABLEMENTS_UNVERIFIED"])
    series_context_version: PositiveInt
    start_game_no: PositiveInt
    confirmed_score: Score
    team_ids: list[Identifier]
    max_games: PositiveInt
    wins_required: PositiveInt
    fallback_pick_id: Identifier
    role_feasibility: Literal["UNKNOWN"]
    branches: list[SeriesBranch]


class MapCohort(Contract):
    game_no: PositiveInt
    score_before: Score
    reached_games: NonNegativeInt
    eligible_games: NonNegativeInt
    available_games: NonNegativeInt
    picked_games: NonNegativeInt
    game_ids: list[Identifier]


class LaterMapMeta(Contract):
    source_id: Identifier
    cutoff: Timestamp
    patch_id: Identifier
    ruleset_id: Identifier
    max_games: PositiveInt
    champion_id: Identifier
    cohorts: list[MapCohort]
