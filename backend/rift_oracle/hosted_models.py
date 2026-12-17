# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Typed HTTP models for opt-in HOSTED_TEAM authentication, sessions, and membership administration."""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, StringConstraints, model_validator
from rift_contracts.models import Contract, Identifier, PositiveInt, Timestamp

HostedEnvironment = Literal["test", "staging", "production"]
HostedRole = Literal["COACH", "ANALYST", "VIEWER"]
HostedGrant = Literal["EXPORT_STAFF", "EXPORT_PLAYERS", "MEMBERSHIP_ADMIN"]
HostedMemberStatus = Literal["ACTIVE", "SUSPENDED", "REMOVED"]
HostedTicketStatus = Literal["PENDING", "ACCEPTED", "EXPIRED", "REPLACED", "CANCELLED"]

_COACH_ALLOWED_GRANTS = frozenset({"EXPORT_STAFF", "EXPORT_PLAYERS", "MEMBERSHIP_ADMIN"})

DisplayName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=120, pattern=r"^[^\x00-\x1f\x7f]+$"),
]


def validate_hosted_role_grants(role: HostedRole | None, grants: list[HostedGrant]) -> list[HostedGrant]:
    """Validate and canonicalize hosted role/grant combinations (no billing or commercial admin roles)."""
    unique = sorted(set(grants))
    if len(unique) != len(grants):
        raise ValueError("Duplicate grants are not allowed.")
    if role is None:
        if unique != ["MEMBERSHIP_ADMIN"]:
            raise ValueError("Members without a coaching role must hold exactly ['MEMBERSHIP_ADMIN'].")
    elif role == "COACH":
        if not set(unique).issubset(_COACH_ALLOWED_GRANTS):
            raise ValueError("Invalid grant for COACH role.")
    else:
        if unique:
            raise ValueError(f"{role} role cannot carry administrative or export grants.")
    return unique


class HostedRedeemTicketRequest(Contract):
    ticket: str = Field(min_length=16, max_length=256, repr=False)
    password: str = Field(min_length=12, max_length=128, repr=False)
    display_name: DisplayName | None = None


class HostedRecoverRequest(Contract):
    email: str = Field(max_length=320)


class HostedEndSessionRequest(Contract):
    session_id: Identifier | None = None
    all_sessions: bool = False


class HostedOkResponse(Contract):
    ok: bool = True


class HostedSessionView(Contract):
    session_id: Identifier
    team_id: Identifier
    role: HostedRole | None
    created_at: Timestamp
    expires_at: Timestamp
    current: bool


class HostedSessionsResponse(Contract):
    sessions: list[HostedSessionView]


class HostedTeamInviteRequest(Contract):
    email: str = Field(max_length=320)
    role: HostedRole | None = None
    grants: list[HostedGrant] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_grants(self):
        object.__setattr__(self, "grants", validate_hosted_role_grants(self.role, self.grants))
        return self


class HostedInviteResponse(Contract):
    ticket_id: Identifier
    email: str
    team_id: Identifier
    role: HostedRole | None
    grants: list[HostedGrant]
    expires_at: Timestamp
    status: HostedTicketStatus


class HostedMemberUpdateRequest(Contract):
    expected_revision: PositiveInt
    role: HostedRole | None = None
    grants: list[HostedGrant] | None = None
    status: HostedMemberStatus | None = None

    @model_validator(mode="after")
    def validate_fields(self):
        changed = self.model_fields_set.intersection({"role", "grants", "status"})
        if not changed:
            raise ValueError("Provide at least one of role, grants, or status to update.")
        if self.grants is not None and len(set(self.grants)) != len(self.grants):
            raise ValueError("Duplicate grants are not allowed.")
        return self


class HostedMemberView(Contract):
    member_id: Identifier
    team_id: Identifier
    user_id: Identifier
    email: str
    display_name: str
    role: HostedRole | None
    grants: list[HostedGrant]
    status: HostedMemberStatus
    revision: PositiveInt


class HostedMembersResponse(Contract):
    team_id: Identifier
    members: list[HostedMemberView]


class HostedReadyResponse(Contract):
    release: str
    schema_revision: PositiveInt = Field(alias="schema")
    environment: HostedEnvironment
    mode: Literal["HOSTED_TEAM"] = "HOSTED_TEAM"
