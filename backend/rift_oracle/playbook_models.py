"""Account and preparation commands. Ownership and attribution come from the session."""
from typing import Annotated, Literal

from pydantic import Field, StringConstraints, model_validator
from rift_contracts.models import Contract, ContextReference, Identifier, NonNegativeInt, PositiveInt, Timestamp

from .assessment_models import CoachText
from .draft_forge_models import BlueprintSlot, OpponentFrame, StructuralPassport, validate_slots


class EmailLoginRequest(Contract):
    email: str = Field(max_length=320)
    password: str = Field(min_length=12, max_length=128, repr=False)


class EmailRegisterRequest(EmailLoginRequest):
    display_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120,
                                                     pattern=r"^[^\x00-\x1f\x7f]+$")] | None = None


class TeamMembershipView(Contract):
    team_id: Identifier
    role: Literal["COACH", "ANALYST", "VIEWER"]


class TeamSwitchRequest(Contract):
    team_id: Identifier | None


class OidcStartResponse(Contract):
    authorization_url: str
    state: str


BlueprintScope = Literal["PERSONAL", "TEAM"]
BlueprintStatus = Literal["DRAFT", "PROPOSED", "APPROVED", "ARCHIVED"]
LeagueCohort = Literal["LCK", "LPL", "LEC", "LCP", "LCS", "ALL_TIER1"]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160, pattern=r"^[^\x00]*$")]


class BlueprintFields(Contract):
    title: Title
    patch_id: Identifier
    from_patch: Identifier | None = None
    era_id: Identifier | None = None
    league_cohort: LeagueCohort = "ALL_TIER1"
    ally_slots: list[BlueprintSlot] = Field(default_factory=list, max_length=5)
    opponent_frame: OpponentFrame | None = None
    structural_passport: StructuralPassport | None = None
    win_condition: CoachText
    fallback_plan: CoachText

    @model_validator(mode="after")
    def distinct_slots(self):
        validate_slots(self.ally_slots)
        if self.opponent_frame and {s.champion_id for s in self.ally_slots}.intersection(
                s.champion_id for s in self.opponent_frame.slots):
            raise ValueError("Enemy picks cannot be allies.")
        if self.structural_passport and self.structural_passport.evaluated_slots != len(self.ally_slots):
            raise ValueError("Passport does not match the slot count.")
        return self


class CreateBlueprintRequest(BlueprintFields):
    scope: BlueprintScope = "PERSONAL"
    approve: bool = False


class BlueprintVersion(Contract):
    expected_version: PositiveInt


class UpdateBlueprintRequest(BlueprintVersion):
    title: Title | None = None
    patch_id: Identifier | None = None
    from_patch: Identifier | None = None
    era_id: Identifier | None = None
    league_cohort: LeagueCohort | None = None
    ally_slots: list[BlueprintSlot] | None = Field(default=None, max_length=5)
    opponent_frame: OpponentFrame | None = None
    structural_passport: StructuralPassport | None = None
    win_condition: CoachText | None = None
    fallback_plan: CoachText | None = None


class ForkBlueprintRequest(Contract):
    expected_version: PositiveInt | None = None


class PublishBlueprintRequest(ForkBlueprintRequest):
    approve: bool = False


class SendToWorkspaceRequest(BlueprintVersion):
    workspace_id: Identifier
    expected_state_version: NonNegativeInt | None = None
    context_ref: ContextReference | None = None


class PlaybookBlueprintView(BlueprintFields):
    blueprint_id: Identifier
    version: PositiveInt
    scope: BlueprintScope
    status: BlueprintStatus
    owner_user_id: Identifier
    owner_team_id: Identifier | None
    author_user_id: Identifier
    author_display_name: str
    source_blueprint_id: Identifier | None
    source_version: PositiveInt | None
    linked_workspace_id: Identifier | None
    created_at_utc: Timestamp
    updated_at_utc: Timestamp


class BlueprintListResponse(Contract):
    blueprints: list[PlaybookBlueprintView]
