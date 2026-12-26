"""HTTP types for the controlled, offline coach-authored plan assessment."""
from typing import Literal

from pydantic import Field, model_validator

from rift_contracts.models import Contract, Identifier, NonNegativeInt, PoolBasis, PositiveInt, RoleName, Timestamp

from .playbook_models import CoachText, PlaybookReview
from .roster_rules import Readiness
from .scouting_models import AttachedScoutingFinding

BranchId = Literal["primary", "substitute"]


class CoachIntent(Contract):
    objective: CoachText
    win_condition: CoachText
    priority: CoachText
    fallback: CoachText
    required_pick: Identifier
    flexible_pick: Identifier
    pick_order: Literal["FIRST", "SECOND"]
    window: Literal["RIVER_09", "MANUAL"]

    @model_validator(mode="after")
    def distinct_picks(self):
        if self.required_pick == self.flexible_pick:
            raise ValueError("The flexible pick must differ from the required pick.")
        return self


class AssessmentOperation(Contract):
    operation: Literal["ASSESS", "SELECT", "MANUAL_DRAFT", "ATTACH_SCOUTING"]
    intent: CoachIntent | None = None
    branch_id: BranchId | None = None
    scouting_finding: AttachedScoutingFinding | None = None
    attached_scouting_findings: list[AttachedScoutingFinding] = Field(default_factory=list)

    @model_validator(mode="after")
    def operation_payload(self):
        if (
            (self.operation == "ASSESS") != (self.intent is not None)
            or (self.operation == "SELECT") != (self.branch_id is not None)
            or (self.operation == "ATTACH_SCOUTING") != (self.scouting_finding is not None)
        ):
            raise ValueError("ASSESS takes an intent. SELECT takes one compared branch. ATTACH_SCOUTING takes a scouting_finding.")
        if self.attached_scouting_findings and self.operation != "ASSESS":
            raise ValueError("attached_scouting_findings is only accepted on ASSESS; use ATTACH_SCOUTING for single attachments.")
        return self


class ScoutGame(Contract):
    game_id: Identifier
    available_at: Timestamp
    opening_bans: list[Identifier]


class OpponentTendency(Contract):
    finding: str
    numerator: NonNegativeInt | None
    denominator: NonNegativeInt | None
    filters: list[str]
    game_ids: list[Identifier]
    games: list[ScoutGame]
    cutoff: Timestamp
    source_id: Identifier


class PatchDependency(Contract):
    source_id: Identifier
    from_patch: Identifier
    to_patch: Identifier
    champion_id: Identifier
    change: str
    available_at: Timestamp
    previous_ready_ms: NonNegativeInt
    current_ready_ms: NonNegativeInt


class AssessedDraftAction(Contract):
    kind: Literal["PICK", "BAN"]
    acting_team_id: Identifier
    champion_id: Identifier


class PracticeSlot(Contract):
    role: RoleName
    champion_id: Identifier
    basis: Literal["STARTER", "ARCHIVE", "EXAMPLE", "UNVERIFIED"]
    fixed: bool
    count: NonNegativeInt
    total: NonNegativeInt
    outside_pool: bool


class AssessedBranch(Contract):
    assignments: dict[str, list[PracticeSlot]] | None = None
    readiness: Readiness | None = None
    branch_id: BranchId
    label: str
    pick_id: Identifier
    assumption: str
    patch_effect: str
    actions: list[AssessedDraftAction]
    next_pool: list[Identifier]
    evidence_ids: list[Identifier]


class AssessmentView(Contract):
    lineup_confirmed_at: Timestamp | None = None
    playbook_review: PlaybookReview | None = None
    manual_draft: bool = False
    assessment_stale: bool = False
    attached_scouting_findings: list[AttachedScoutingFinding] = Field(default_factory=list)
    pool_basis: PoolBasis = "PATCH_POOL_MINUS_FEARLESS"
    pool_basis_caveats: list[str] = Field(default_factory=lambda: ["DISABLEMENTS_UNVERIFIED"])
    game_no: PositiveInt
    author_kind: Literal["HUMAN", "SYSTEM"]
    intent: CoachIntent
    selected_branch_id: BranchId | None
    cutoff: Timestamp
    ruleset_id: Identifier
    patch_id: Identifier
    side: Literal["BLUE", "RED", "UNKNOWN"]
    tendency: OpponentTendency
    patch: PatchDependency
    branches: list[AssessedBranch]
    limitations: list[str]


class RevisionChange(Contract):
    field: str
    before: str
    after: str
    reason: str
    basis: Literal["CONFIRMED_HISTORY", "COACH_EDIT", "AVAILABLE_CANDIDATE"]
    evidence_ids: list[Identifier]


class RevisionComparison(Contract):
    spent_evidence_ids: list[Identifier] = Field(default_factory=list)
    prior_plan_version: PositiveInt
    game_no: PositiveInt
    previous_pick: Identifier
    previous_branch_id: BranchId
    selected_pick: Identifier | None = None
    changes: list[RevisionChange]
    next_pool: list[Identifier]
    previous_intent: CoachIntent
    proposed_intent: CoachIntent
