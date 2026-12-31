"""Preparation-only inputs, descriptive evidence and subjective roster annotations."""
from typing import Literal

from pydantic import Field, model_validator
from rift_contracts.models import Contract, Identifier, NonNegativeInt, Timestamp

from .draft_range_models import DraftRangeResponse
from .kb_models import Cohort, KbChampion, KbHorizon, KbRecord, KbScope, KbStructural
from .scouting_models import RoleName


class BlueprintSlot(Contract):
    role: RoleName
    champion_id: Identifier
    note: str = Field(default="", max_length=400, pattern=r"^[^\x00]*$")


def validate_slots(slots):
    for field in ("role", "champion_id"):
        if len({getattr(slot, field) for slot in slots}) != len(slots):
            raise ValueError("Use each role and champion at most once.")


class OpponentFrame(Contract):
    mode: Literal["NONE", "MANUAL_DRAFT", "WORKSPACE_SCOUTING"] = "NONE"
    slots: list[BlueprintSlot] = Field(default_factory=list, max_length=5)
    workspace_id: Identifier | None = None
    scouting_team_id: Identifier | None = None
    preparation_exclusions: list[Identifier] = Field(default_factory=list, max_length=500)

    @model_validator(mode="after")
    def consistent(self):
        validate_slots(self.slots)
        if set(self.preparation_exclusions).intersection(slot.champion_id for slot in self.slots):
            raise ValueError("An opponent pick cannot also be excluded.")
        if (self.mode == "WORKSPACE_SCOUTING") != bool(self.workspace_id or self.scouting_team_id):
            raise ValueError("Bind a workspace or scouting team only for workspace scouting.")
        if self.slots and self.mode != "MANUAL_DRAFT":
            raise ValueError("Manual slots require manual draft mode.")
        return self


class StructuralGap(Contract):
    code: Literal["NO_RELIABLE_ENGAGE", "SINGLE_DAMAGE_PROFILE_HEAVY_AP", "SINGLE_DAMAGE_PROFILE_HEAVY_AD",
                  "LOW_WAVECLEAR_DEFENSE", "LOW_DISENGAGE_PEEL", "MISSING_STRUCTURAL_DATA"]
    severity: Literal["INFO", "WARNING"]
    summary: str
    remediation_hint: str


class StructuralPassport(Contract):
    passport_basis: Literal["DDRAGON_DETERMINISTIC_STRUCTURAL"]
    ddragon_build: str | None
    evaluated_slots: int = Field(ge=0, le=5)
    structural_coverage_count: int = Field(ge=0, le=5)
    damage_ad_avg_pct: float | None
    damage_ap_avg_pct: float | None
    damage_profile_label: Literal["BALANCED", "HEAVY_AD", "HEAVY_AP", "UNKNOWN"]
    engage_max: float | None
    engage_avg: float | None
    disengage_max: float | None
    range_counts: dict[str, NonNegativeInt]
    waveclear_counts: dict[str, NonNegativeInt]
    scaling_counts: dict[str, NonNegativeInt]
    gaps: list[StructuralGap]


class RosterComfortOverrideRequest(Contract):
    scope: Literal["PERSONAL", "TEAM"] = "PERSONAL"
    player_slot: RoleName
    player_label: str = Field(default="", max_length=120, pattern=r"^[^\x00]*$")
    champion_id: Identifier
    comfort_tier: Literal["SIGNATURE", "COMFORT", "PRACTICING", "AVOID"]
    coach_weight_delta: float = Field(default=0., ge=-1, le=1)
    note: str = Field(default="", max_length=400, pattern=r"^[^\x00]*$")


class RosterComfortOverrideView(RosterComfortOverrideRequest):
    override_id: Identifier
    source: Literal["COACH_OVERRIDE"]
    owner_user_id: Identifier
    owner_team_id: Identifier | None
    author_user_id: Identifier
    author_display_name: str
    updated_at_utc: Timestamp


class RosterComfortOverrides(Contract):
    overrides: list[RosterComfortOverrideView]


class DraftForgeEvaluateRequest(Contract):
    league: Cohort = "ALL_TIER1"
    from_patch: str | None = None
    to_patch: str | None = None
    ally_slots: list[BlueprintSlot] = Field(default_factory=list, max_length=5)
    next_role: RoleName | None = None
    unavailable_champions: list[Identifier] = Field(default_factory=list, max_length=500)
    opponent_frame: OpponentFrame | None = None
    pool_workspace_id: Identifier | None = None
    search: str = Field(default="", max_length=160)
    sort_by: Literal["PRESENCE", "WIN_RATE", "BLIND_PICK", "SYNERGY", "STRUCTURAL_FIT", "COACH_COMFORT"] = "PRESENCE"
    override_scope: Literal["ALL", "PERSONAL", "TEAM", "NONE"] = "ALL"
    limit: int = Field(default=40, ge=1, le=200)

    @model_validator(mode="after")
    def consistent(self):
        validate_slots(self.ally_slots)
        if self.next_role is not None and any(s.role == self.next_role for s in self.ally_slots):
            raise ValueError("Choose an open role until the composition is full.")
        frame = self.opponent_frame or OpponentFrame()
        if frame.workspace_id and self.pool_workspace_id not in (None, frame.workspace_id):
            raise ValueError("Use one workspace for the pool and opponent.")
        enemy = {s.champion_id for s in frame.slots}
        if set(frame.preparation_exclusions).intersection(s.champion_id for s in self.ally_slots):
            raise ValueError("An ally pick cannot also be excluded.")
        if enemy.intersection(self.unavailable_champions) or any(
                s.champion_id in enemy or s.champion_id in self.unavailable_champions for s in self.ally_slots):
            raise ValueError("Locked picks must be distinct and available.")
        return self


class ForgePair(KbRecord):
    ally_id: Identifier
    ally_role: RoleName
    other_role: RoleName | None


class ForgePick(Contract):
    champion_id: Identifier
    role: RoleName
    structural_profile: KbStructural | None
    coach_override: RosterComfortOverrideView | None


class ForgeCandidate(KbChampion):
    synergies: list[ForgePair]
    matchups: list[ForgePair]
    structural_fit: int | None
    gaps_closed: list[str]
    gaps_introduced: list[str]
    objective_score_basis: str
    coach_override: RosterComfortOverrideView | None


class FearlessResilience(Contract):
    champion_id: Identifier
    single_point_of_failure: bool
    anchor_reasons: list[str]
    substitutes: list[ForgePick]


class CompositionAdmission(Contract):
    model_id: Literal["M04_factorized_comp"]
    admission_status: Literal["MODEL_NOT_ADMITTED", "MODEL_NOT_ADMITTED_NEW_REGIME"]
    estimate: None
    reason: str


class DraftForgeEvaluateResponse(KbScope):
    active_role: RoleName | None = None
    pool_basis: Literal["KB_EDITION", "LOCAL_CATALOG", "WORKSPACE_POOL", "SYNTHETIC_FIXTURE"]
    kb_configured: bool
    horizon: KbHorizon
    universe: list[str]
    unavailable_champions: list[str]
    candidates: list[ForgeCandidate]
    locked: list[ForgePick]
    synergies: list[ForgePair]
    matchups: list[ForgePair]
    workspace_range: DraftRangeResponse | None
    scouting_picks: list[str]
    structural_passport: StructuralPassport
    m04_composition_model: CompositionAdmission
    fearless_resilience: list[FearlessResilience]
