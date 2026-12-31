# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Series-only player registration and readiness, separate from pick legality.

The rehearsal has one team perspective. Player IDs are team-supplied aliases in
that workspace; no identity resolution against real accounts or other teams.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal, get_args

from pydantic import Field, StringConstraints, model_validator
from rift_contracts.models import Contract, Identifier, PositiveInt, Timestamp

from .fixture import rules_for, staff_team
from .scouting_models import RoleName

PlayerId = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,31}$")]
ROLES = get_args(RoleName)


PlayerDisplayName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=64, pattern=r"^[^\x00-\x1f\x7f]+$"),
]


class RosterPlayer(Contract):
    player_id: PlayerId
    display_name: PlayerDisplayName | None = None
    role: RoleName
    champion_ids: list[Identifier] = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def distinct_pool(self):
        if len(set(self.champion_ids)) != len(self.champion_ids):
            raise ValueError("List each champion once per player.")
        return self


class LineupRecord(Contract):
    game_no: PositiveInt
    starter_ids: list[PlayerId] = Field(min_length=5, max_length=5)
    confirmed_by: Identifier
    confirmed_at: Timestamp


class RosterView(Contract):
    players: list[RosterPlayer]
    lineups: list[LineupRecord]
    map_lineups: dict[str, dict[RoleName, PlayerId]] = Field(default_factory=dict)
    status: Literal["NOT_CONFIRMED", "POOL_FITS", "POOL_CONFLICT"]
    options_by_player: dict[str, list[Identifier]]


def _active(roster, game_no):
    record = next((line for line in roster["lineups"] if line["game_no"] == game_no), None)
    return [p for p in roster["players"] if record and p["player_id"] in record["starter_ids"]]


def confirmed_slot_fit(state: dict, slots: list[dict]) -> Literal["UNVERIFIED", "CONFIRMED", "MISMATCH"]:
    """Match a complete named composition, not a ranked prediction or a rules check."""
    roster = state.get("roster")
    if not roster or len(slots) != 5:
        return "UNVERIFIED"
    pools = {p["role"]: p["champion_ids"] for p in _active(roster, state["game_no"])}
    if len(pools) != 5:
        return "UNVERIFIED"
    if (len({s["role"] for s in slots}) != 5 or len({s["champion_id"] for s in slots}) != 5
            or any(s["champion_id"] not in pools.get(s["role"], ()) for s in slots)):
        return "MISMATCH"
    return "CONFIRMED"


def _match(pools: list[list[str]], picked: list[str]) -> dict[int, str] | None:
    """Cover all five players with distinct champions including every own lock.

    Match committed picks first. Each successful augmentation preserves every
    earlier match; an unplaceable committed champion is already a conflict.
    """
    assigned: dict[int, str] = {}

    def place(champion: str, seen: set[int]) -> bool:
        for i, choices in enumerate(pools):
            if i in seen or champion not in choices:
                continue
            seen.add(i)
            if i not in assigned or place(assigned[i], seen):
                assigned[i] = champion
                return True
        return False

    for champion in picked:
        if not place(champion, set()):
            return None
    for champion in sorted(set().union(*pools).difference(picked)):
        if len(assigned) == 5:
            break
        place(champion, set())
    return assigned if len(assigned) == 5 else None


def _can_fill(pools: list[list[str]], picked: list[str]) -> bool:
    return _match(pools, picked) is not None


class Readiness(Contract):
    status: Literal["POOL_FITS", "POOL_CONFLICT", "UNVERIFIED"]
    lineup_confirmed_at: Timestamp | None
    assignments: dict[RoleName, Identifier]
    stale: bool
    reason: str
    fallback: str


def lineup_stamp(state: dict) -> str | None:
    roster = state.get("roster") or {}
    return next((row["confirmed_at"] for row in roster.get("lineups", [])
                 if row["game_no"] == state["game_no"]), None)


def readiness(state: dict, branch: dict | None = None) -> dict:
    """Evaluate projected or actual picks without changing draft legality or history."""
    current = state.get("assessment") or {}
    selected = current.get("selected_branch_id")
    if branch is None and selected:
        branch = next(row for row in current["branches"] if row["branch_id"] == selected)
    stamp = lineup_stamp(state)
    stale = bool((branch or current.get("manual_draft")) and current.get("lineup_confirmed_at") != stamp)
    outline = current.get("playbook_review") if branch or current.get("manual_draft") else None
    base = dict(lineup_confirmed_at=stamp, stale=stale, assignments={},
                fallback="Compare again with the current five or record actual picks manually.")

    def result(status, reason, **extra):
        if stale:
            reason = "Lineup changed. Reassess before selection. " + reason
            if state["draft"]["locked"]:
                extra["fallback"] = "Record the actual draft without approval. Team actions are unavailable."
        return {**base, "status": status, "reason": reason, **extra}

    if not stamp:
        return result("UNVERIFIED", "No confirmed five for this map. Practice only.",
                      fallback="Confirm starters before drafting or continue in rehearsal only.")
    actions = branch["actions"] if branch else state["draft"]["actions"]
    picks = [a["champion_id"] for a in actions if a["kind"] == "PICK" and a["acting_team_id"] == staff_team(state)]
    if branch and state["draft"]["locked"] and selected == branch["branch_id"]:
        actual = [a["champion_id"] for a in state["draft"]["actions"]
                  if a["kind"] == "PICK" and a["acting_team_id"] == staff_team(state)]
        if actual != picks:
            return result("POOL_CONFLICT", "Locked picks differ from the selected branch.")
    if len(picks) != 5:
        return result("UNVERIFIED", "Complete the five picks before checking execution.")
    players = _active(state["roster"], state["game_no"])
    pools = {p["role"]: p["champion_ids"] for p in players}
    if len(pools) != 5:
        return result("UNVERIFIED", "Confirm one starter per role.")
    if outline:
        slots = outline["ally_slots"]
        reserve = current["intent"]["flexible_pick"]
        substitute = (branch["branch_id"] == "substitute" if branch else
                      reserve in picks and slots[0]["champion_id"] not in picks)
        if len(slots) == 2:
            # The alternative replaces the anchor. Fillers carry no named roles.
            slots = slots[1:] if substitute else slots[:1]
        elif substitute:
            slots = [{**slots[0], "champion_id": reserve}, *slots[1:]]
        if not branch:
            # Retained preparation still binds the named picks recorded manually.
            slots = [slot for slot in slots if slot["champion_id"] in picks]
        for slot in slots:
            role, champion = slot["role"], slot["champion_id"]
            if champion not in pools[role] or champion not in picks:
                return result("POOL_CONFLICT", f"{role} cannot cover {champion} in this draft.")
            pools[role] = [champion]
    matched = _match(list(pools.values()), picks)
    if not matched or len(set(picks)) != 5:
        missing = [c for c in picks if not any(c in options for options in pools.values())]
        reason = "Uncovered picks: " + ", ".join(missing) if missing else "No distinct assignment covers all five picks."
        return result("POOL_CONFLICT", reason)
    if outline and len(slots) != 5:
        return result("UNVERIFIED", "Incomplete role assignments. Remaining roles are hypothetical. Practice only.")
    return result("POOL_FITS", "Five distinct starters cover the picks. Tournament certification is unverified.",
                  assignments={role: matched[i] for i, role in enumerate(pools)},
                  fallback=base["fallback"] if stale else "Recheck the five after changes. Hold if evidence is missing.")


def assessment_view(state: dict) -> dict | None:
    current = state.get("assessment")
    if not current:
        return None
    return {**current, "branches": [{**row, "readiness": readiness(state, row)} for row in current["branches"]]}


def _next_confirmed_at(prior: dict | None, game_no: int) -> str:
    now = datetime.now(UTC)
    if prior:
        existing = next((line["confirmed_at"] for line in prior.get("lineups", []) if line["game_no"] == game_no), None)
        if existing:
            prev_dt = datetime.fromisoformat(existing.replace("Z", "+00:00"))
            if now <= prev_dt:
                now = prev_dt + timedelta(microseconds=1)
    return now.isoformat().replace("+00:00", "Z")


def roster_view(state: dict, pool: list[dict], picks: dict[str, list[str]]) -> dict | None:
    roster = state.get("roster")
    if not roster:
        return None
    own = picks[staff_team(state)]
    choices = {c["champion_id"] for c in pool if c["available"]}.union(own)
    options = {p["player_id"]: [c for c in p["champion_ids"] if c in choices] for p in roster["players"]}
    starters = _active(roster, state["game_no"])
    status = "NOT_CONFIRMED"
    if starters:
        fits = _can_fill([options[p["player_id"]] for p in starters], own)
        status = "POOL_FITS" if fits else "POOL_CONFLICT"
    by_id = {p["player_id"]: p for p in roster["players"]}
    map_lineups = {
        str(line["game_no"]): {by_id[pid]["role"]: pid for pid in line["starter_ids"] if pid in by_id}
        for line in roster["lineups"]
    }
    return {**roster, "map_lineups": map_lineups, "status": status, "options_by_player": options}


def _registration_open(state: dict) -> bool:
    game = state["game_no"]
    history = state["completed_maps"]
    return (not state["draft"]["actions"] and len(history) == game - 1 and (
        (game == 2 and state.get("fixture_id") == "practice-cloud9-g2")
        or all(m.get("history_basis") == "STAFF_ATTESTED" for m in history)
    ))


def confirm_lineup(state: dict, target: str, body: dict, *, actor_id: str) -> None:
    """Update only the current, unopened map, never the scores or pick history."""
    from .domain import DomainError, bump, pool, require_resource

    require_resource(state["workspace_id"], target)
    game = state["game_no"]
    rules = rules_for(state)
    if (state["stage"] != "DRAFT" or state["draft"]["actions"] or state["draft"]["locked"]
            or max(state["scores"].values()) >= rules.wins_required or len(state["completed_maps"]) != game - 1):
        raise DomainError("ILLEGAL_ACTION", "Confirm a lineup only before an unopened map draft.")
    if body["game_no"] != game:
        raise DomainError("STALE_CONTEXT", "The requested lineup is for a different map.", 409)
    prior = state.get("roster")
    if not prior:
        if not _registration_open(state) or not body.get("players"):
            raise DomainError("ROSTER_REQUIRED", "Register the entire series roster before the first draft.")
        players = body["players"]
        if len({p["player_id"].casefold() for p in players}) != len(players):
            raise DomainError("INVALID_ROSTER", "Player IDs must be distinct, including across the bench.")
        if any(not set(p["champion_ids"]).issubset(rules.champion_universe) for p in players):
            raise DomainError("INVALID_ROSTER", "Use only champion IDs from this series.")
    else:
        if body.get("players") is not None:
            raise DomainError("ROSTER_FROZEN", "Use players from the original series roster.")
        players = prior["players"]
    starters = [p for p in players if p["player_id"] in body["starter_ids"]]
    if len(starters) != 5 or {p["role"] for p in starters} != set(ROLES):
        raise DomainError("INVALID_LINEUP", "Confirm one registered player per role, five in total.")
    available = {c["champion_id"] for c in pool(state) if c["available"]}
    if not _can_fill([[c for c in p["champion_ids"] if c in available] for p in starters], []):
        raise DomainError("LINEUP_UNAVAILABLE", "These five cannot cover five distinct remaining champions.",
                          recovery_hint="Review unavailable picks and choose a registered substitute.")
    record = LineupRecord(game_no=game, starter_ids=body["starter_ids"], confirmed_by=actor_id,
                          confirmed_at=_next_confirmed_at(prior, game)).model_dump(mode="json")
    history = [line for line in prior["lineups"] if line["game_no"] < game] if prior else []
    state["roster"] = {"players": players, "lineups": [*history, record]}
    bump(state)


def patch_map_lineup(state: dict, target: str, body: dict, *, actor_id: str) -> None:
    """Substitute or confirm starters for the current uncompleted map before draft lock.

    Leaves all prior maps' lineups, completed_maps, and Fearless exclusions 100% immutable,
    recalculates readiness against the remaining pool, and marks prior assessments stale.
    """
    from .domain import DomainError, bump, picks_and_bans, pool, require_resource

    ws_id, map_str = target.rsplit(":", 1)
    require_resource(state["workspace_id"], ws_id)
    map_no = int(map_str)
    if any(m["game_no"] == map_no for m in state["completed_maps"]):
        raise DomainError("ILLEGAL_ACTION", "Cannot modify the lineup of an already completed map.")
    game = state["game_no"]
    if map_no != game:
        raise DomainError("STALE_CONTEXT", "The requested lineup is for a different map.", 409)
    rules = rules_for(state)
    if (state["stage"] != "DRAFT" or state["draft"]["locked"]
            or max(state["scores"].values()) >= rules.wins_required or len(state["completed_maps"]) != game - 1):
        raise DomainError("ILLEGAL_ACTION", "Substitute a lineup only before locking the current map draft.")
    prior = state.get("roster")
    if not prior:
        if not _registration_open(state) or not body.get("players"):
            raise DomainError("ROSTER_REQUIRED", "Register the entire series roster before confirming a lineup.")
        players = body["players"]
        if len({p["player_id"].casefold() for p in players}) != len(players):
            raise DomainError("INVALID_ROSTER", "Player IDs must be distinct, including across the bench.")
        if any(not set(p["champion_ids"]).issubset(rules.champion_universe) for p in players):
            raise DomainError("INVALID_ROSTER", "Use only champion IDs from this series.")
    else:
        if body.get("players") is not None:
            raise DomainError("ROSTER_FROZEN", "Use players from the original series roster.")
        players = prior["players"]

    by_id = {p["player_id"]: p for p in players}
    starter_ids = body.get("starter_ids")
    if starter_ids is None:
        subs = body.get("substitutions") or {}
        lineups = prior["lineups"] if prior else []
        base_lineup = next((line for line in lineups if line["game_no"] == game), None)
        if base_lineup is None and lineups:
            base_lineup = max(lineups, key=lambda line: line["game_no"])
        if base_lineup is None:
            raise DomainError("INVALID_LINEUP", "Confirm an initial five-player lineup before substituting roles.")
        role_map = {by_id[pid]["role"]: pid for pid in base_lineup["starter_ids"] if pid in by_id}
        for role, new_pid in subs.items():
            player = by_id.get(new_pid)
            if player is None or player["role"] != role:
                raise DomainError("INVALID_LINEUP", f"Substitute {new_pid} is not registered for role {role}.")
            role_map[role] = new_pid
        starter_ids = [role_map[r] for r in ROLES if r in role_map]

    if len(starter_ids) != 5 or len(set(starter_ids)) != 5:
        raise DomainError("INVALID_LINEUP", "Confirm one registered player per role, five in total.")
    starters = [by_id[pid] for pid in starter_ids if pid in by_id]
    if len(starters) != 5 or {p["role"] for p in starters} != set(ROLES):
        raise DomainError("INVALID_LINEUP", "Confirm one registered player per role, five in total.")

    picks, _ = picks_and_bans(state)
    own_picks = picks[staff_team(state)]
    available = {c["champion_id"] for c in pool(state) if c["available"]}.union(own_picks)
    if not _can_fill([[c for c in p["champion_ids"] if c in available] for p in starters], own_picks):
        raise DomainError(
            "LINEUP_UNAVAILABLE",
            "These five cannot cover committed picks and five distinct remaining champions.",
            recovery_hint="Review unavailable picks and choose a registered substitute.",
        )
    record = LineupRecord(
        game_no=game,
        starter_ids=starter_ids,
        confirmed_by=actor_id,
        confirmed_at=_next_confirmed_at(prior, game),
    ).model_dump(mode="json")
    history = [line for line in (prior["lineups"] if prior else []) if line["game_no"] != game]
    state["roster"] = {"players": players, "lineups": sorted([*history, record], key=lambda line: line["game_no"])}
    current_assessment = state.get("assessment")
    if current_assessment is not None and current_assessment.get("game_no") == game:
        current_assessment["assessment_stale"] = True
    bump(state)
