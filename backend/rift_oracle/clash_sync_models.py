# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Own-team projection. No provider account identifiers cross the HTTP boundary."""
from typing import Literal

from pydantic import AliasChoices, Field, field_validator
from rift_contracts.models import Contract, NonNegativeInt

from .clash_models import ClashChampionEntry
from .scouting_models import RoleName

Platform = Literal["na1", "br1", "la1", "la2", "euw1", "eun1", "tr1", "ru", "kr", "jp1",
                   "oc1", "ph2", "sg2", "th2", "tw2", "vn2"]
Queue = Literal[420, 440, 700]


class RiotClashSyncStatusResponse(Contract):
    sync_enabled: bool
    status: Literal["ACTIVE", "RIOT_KEY_PENDING_PRODUCTION", "DISABLED"]
    supported_queues: list[Queue]
    cache_ttl_days: Literal[30]
    rso_status: Literal["PLANNED_ON_PRODUCTION_APPROVAL"]
    own_team_consent_required: Literal[True]


class RiotClashLinkSyncRequest(Contract):
    role: RoleName
    platform: Platform
    game_name: str = Field(min_length=1, max_length=16)
    tag_line: str = Field(min_length=1, max_length=5)
    consent_confirmed: bool = Field(validation_alias=AliasChoices("consent_confirmed", "player_consent_confirmed"))
    consent_scope: Literal["OWN_TEAM_PREP"]
    force_refresh: bool = False

    @field_validator("game_name", "tag_line")
    @classmethod
    def riot_id_part(cls, value):
        if not value.strip() or value != value.strip() or value in (".", "..") or not value.isprintable() or any(
                c in value for c in "#/\\"):
            raise ValueError("Invalid Riot ID.")
        return value


class RiotPoolPick(ClashChampionEntry):
    recent_games: NonNegativeInt
    mastery_rank: int | None
    mastery_level: NonNegativeInt | None
    mastery_points: NonNegativeInt | None
    last_play_time_ms: NonNegativeInt | None


class RiotClashTeam(Contract):
    name: str = Field(min_length=1, max_length=32)
    tier: int
    position: str = Field(max_length=24)
    member_count: NonNegativeInt


class RiotClashTournament(Contract):
    theme: str = Field(max_length=64)
    start_time_ms: NonNegativeInt


class RiotPlayerPoolSummary(Contract):
    source: Literal["RIOT_OWN_TEAM_OPT_IN"]
    queues_included: list[Queue]
    window_days: Literal[30]
    synced_at_utc: str
    expires_at_utc: str
    predictive_model_status: Literal["MODEL_NOT_ADMITTED"]
    catalog_version: str | None
    matches_sampled: NonNegativeInt
    unresolved_champions: NonNegativeInt
    champions: list[RiotPoolPick]
    active_clash_team: RiotClashTeam | None
    tournaments: list[RiotClashTournament]


class RiotClashLinkView(Contract):
    link_id: str
    role: RoleName
    platform: Platform
    riot_id_display: str
    consent_recorded_at_utc: str
    synced_at_utc: str
    expires_at_utc: str
    summary: RiotPlayerPoolSummary


class RiotClashLinksResponse(Contract):
    links: list[RiotClashLinkView]


class RiotClashDeleteResponse(Contract):
    deleted_count: NonNegativeInt
    deleted_at_utc: str
