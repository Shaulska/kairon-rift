# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Browser-authored squad preparation. No staff identity or persistence fields."""
from typing import Literal

from pydantic import Field, model_validator
from rift_contracts.models import Contract, Identifier, NonNegativeInt

from .draft_forge_models import BlueprintSlot, StructuralPassport
from .kb_models import Cohort, KbHorizon, KbScope
from .scouting_models import RoleName

ClashFormat = Literal["CLASH_3_STANDARD", "AMATEUR_BO3_STANDARD", "AMATEUR_BO3_FEARLESS"]


class ClashChampionEntry(Contract):
    champion_id: Identifier
    tier: Literal["SIGNATURE", "COMFORT", "PRACTICING"] = "COMFORT"


class ClashRolePoolInput(Contract):
    role: RoleName
    player_label: str = Field(default="", max_length=64, pattern=r"^[^\x00]*$")
    champions: list[ClashChampionEntry] = Field(max_length=12)

    @model_validator(mode="after")
    def unique_champions(self):
        if len({pick.champion_id for pick in self.champions}) != len(self.champions):
            raise ValueError("List each champion once per role.")
        return self


class ClashPoolEvaluateRequest(Contract):
    schema_version: Literal["1.0"] = "1.0"
    format: ClashFormat = "CLASH_3_STANDARD"
    team_name: str = Field(default="My 5-Stack", max_length=80, pattern=r"^[^\x00]*$")
    league: Cohort = "ALL_TIER1"
    from_patch: str | None = None
    to_patch: str | None = None
    roster: list[ClashRolePoolInput] = Field(min_length=1, max_length=5)
    planned_bans: list[Identifier] = Field(default_factory=list, max_length=10)
    enemy_target_bans: list[Identifier] = Field(default_factory=list, max_length=5)

    @model_validator(mode="after")
    def unique_roles(self):
        if len({pool.role for pool in self.roster}) != len(self.roster):
            raise ValueError("Use each role once.")
        return self


class ClashProReference(Contract):
    champion_id: Identifier
    games: NonNegativeInt
    shrunk_win_rate: float | None
    ci_low: float | None
    ci_high: float | None
    presence_rate: float | None


class ClashRoleReadiness(Contract):
    role: RoleName
    ready_count: NonNegativeInt
    practicing_count: NonNegativeInt
    required_depth: Literal[3, 5]
    status: Literal["CRITICAL_GAP", "BAN_VULNERABLE", "READY"]
    target_bans: list[Identifier]
    target_ban_survivors: list[Identifier]
    pro_reference: list[ClashProReference]


class ClashFlexCollision(Contract):
    champion_id: Identifier
    roles: list[RoleName]
    at_risk_roles: list[RoleName]


class ClashPlayerBriefPayload(Contract):
    role: RoleName
    player_label: str
    priority_picks: list[Identifier]
    backup_picks: list[Identifier]
    ban_risk_note: str


class ClashPoolEvaluateResponse(Contract):
    schema_version: Literal["1.0"]
    format: ClashFormat
    team_name: str
    pool_basis: Literal["KB_EDITION", "LOCAL_CATALOG", "SYNTHETIC_FIXTURE"]
    reference_scope: KbScope
    horizon: KbHorizon
    unresolved_champions: list[Identifier]
    roles: list[ClashRoleReadiness]
    flex_collisions: list[ClashFlexCollision]
    primary_comp: list[BlueprintSlot]
    post_ban_comp: list[BlueprintSlot]
    maps_covered: int = Field(ge=0, le=3)
    max_distinct_fill: int = Field(ge=0, le=5)
    deficient_roles: list[RoleName]
    squad_status: Literal["READY", "GAP"]
    structural_passport: StructuralPassport
    player_briefs: list[ClashPlayerBriefPayload]
    draft_checklist: list[str]
    data_basis: Literal["DDRAGON_STRUCTURAL_AND_TIER1_REFERENCE"]
    predictive_model_status: Literal["MODEL_NOT_ADMITTED"]
    estimate: None
