# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Connect an authorized saved preparation to the ordinary synthetic draft validator."""

from __future__ import annotations

from . import domain, fixture
from .playbook_models import PlaybookReview
from .roster_rules import confirmed_slot_fit, lineup_stamp


def _replacement(ally_slots, reserve):
    return [{**ally_slots[0], "champion_id": reserve}, *ally_slots[1:]]


def proposal(state, record, body) -> tuple[dict, str]:
    """Pin the source version *before* linking it. Never accept an HTTP-authored review."""
    frame = record.opponent_frame
    if frame and frame.workspace_id and frame.workspace_id != state["workspace_id"]:
        raise domain.DomainError("STALE_CONTEXT", "Rebind opponent scouting to this workspace before sending.", 409)
    allies = [slot.champion_id for slot in record.ally_slots]
    enemies = [slot.champion_id for slot in frame.slots] if frame else []
    excluded = set(frame.preparation_exclusions) if frame else set()
    available = [pick["champion_id"] for pick in domain.pool(state) if pick["available"]]
    unknown = [champion for champion in allies + enemies if champion not in available]
    if unknown:
        raise domain.DomainError("ILLEGAL_ACTION", "Unavailable in this series pool: " + ", ".join(unknown) + ".")
    # A two-pick outline still means anchor versus alternative. A composition must
    # never cannibalize its own second slot to fabricate the replacement.
    if len(allies) == 2:
        if body.reserve_pick and body.reserve_pick != allies[1]:
            raise domain.DomainError("ILLEGAL_ACTION", "Two-pick outlines already include the alternative.")
        reserve, basis = allies[1], "TWO_PICK_ALTERNATIVE"
    else:
        remaining = [cid for cid in available if cid not in allies + enemies and cid not in excluded]
        if fixture.is_manual(state) and remaining and not body.reserve_pick:
            from .draft_simulation import reserve_example
            reserve = reserve_example(remaining, allies[0], record.ally_slots[0].role)
        else:
            reserve = body.reserve_pick or next(iter(remaining), None)
        if reserve not in remaining:
            raise domain.DomainError("ILLEGAL_ACTION", "Choose an available reserve outside both lineups.")
        basis = "STAFF_SELECTED" if body.reserve_pick else "SYNTHETIC_PLACEHOLDER"

    values = record.model_dump(mode="json", include=set(PlaybookReview.model_fields))
    # Users may share a private preparation without disclosing personal slot notes.
    if record.scope == "PERSONAL":
        for row in values["ally_slots"] + (values["opponent_frame"] or {}).get("slots", []):
            row["note"] = ""
    review = PlaybookReview.model_validate({
        **values, "reserve_basis": basis, "pick_order": body.pick_order,
        "lineup_confirmed_at": lineup_stamp(state),
        "roster_fit": confirmed_slot_fit(state, values["ally_slots"]),
        "reserve_fit": confirmed_slot_fit(state, _replacement(values["ally_slots"], reserve)),
    })
    return review.model_dump(mode="json"), reserve


def _compose(state, review, intent, branch, pools):
    """Reserve every named slot before allocating fictional picks and bans."""
    own, other = fixture.staff_team(state), fixture.opponent_team(state)
    anchor, reserve = intent["required_pick"], intent["flexible_pick"]
    alternative = branch["branch_id"] == "substitute"
    allied = [slot.champion_id for slot in review.ally_slots]
    if review.reserve_basis == "TWO_PICK_ALTERNATIVE":
        allied = allied[:1]
    if alternative:
        allied[0] = reserve
    enemy = [slot.champion_id for slot in review.opponent_frame.slots] if review.opponent_frame else []
    excluded = set(review.opponent_frame.preparation_exclusions) if review.opponent_frame else set()
    forbidden = set(allied + enemy) | excluded | {anchor, reserve}
    trial = {**state, "draft": domain.new_draft(state["workspace_id"], state["game_no"]), "assessment": None}
    order = domain.require_draft_order(trial)
    own_turns = [i for i, step in enumerate(order) if step.team_id == own and step.kind == "PICK"]
    if review.pick_order == "SECOND":
        own_turns[:2] = own_turns[1::-1]
    enemy_turns = [i for i, step in enumerate(order) if step.team_id == other and step.kind == "PICK"]
    if len(own_turns) < len(allied) or len(enemy_turns) < len(enemy):
        raise domain.DomainError("ILLEGAL_ACTION", "The selected draft format cannot hold this preparation.")
    reserved = dict(zip(own_turns, allied)) | dict(zip(enemy_turns, enemy))
    if alternative:
        reserved[next(i for i, step in enumerate(order) if step.team_id == other and step.kind == "BAN")] = anchor
    if fixture.is_manual(state):
        from .draft_simulation import continuation
        roles = {cid: slot.role for cid, slot in zip(allied, review.ally_slots)}
        if review.opponent_frame:
            roles.update({slot.champion_id: slot.role for slot in review.opponent_frame.slots})
        reserved, assignments = continuation(trial, pools=pools, reserved=reserved, excluded=forbidden, roles=roles)
        branch = {**branch, "assignments": assignments}
    fillers = iter(entry["champion_id"] for entry in domain.pool(trial)
                   if entry["available"] and entry["champion_id"] not in forbidden)
    actions = []
    for index, step in enumerate(order):
        champion = reserved[index] if index in reserved else next(fillers, None)
        if champion is None:
            raise domain.DomainError("ILLEGAL_ACTION", "Not enough available champions for both full practice drafts.")
        action = {"kind": step.kind, "acting_team_id": step.team_id, "champion_id": champion}
        domain.apply_draft_turn(trial, trial["draft"]["draft_id"],
                            {"expected_draft_version": trial["draft"]["draft_version"], "action": action})
        actions.append(action)
    picks, bans = domain.picks_and_bans(trial)
    next_pool = []
    if state["game_no"] < fixture.rules_for(state).max_games:
        history = [*state["completed_maps"], {"game_no": state["game_no"], "picks": picks, "bans": bans}]
        after = {**trial, "completed_maps": history, "draft": {"actions": []}}
        next_pool = [entry["champion_id"] for entry in domain.pool(after) if entry["available"]]
    basis = f"playbook:{review.blueprint_id}:v{review.version}"
    label = (f"Replace {anchor} with {reserve}" if alternative else f"Prepare {anchor} with the saved picks")
    warning = " Replacement is an unverified placeholder." if (
        alternative and review.reserve_basis == "SYNTHETIC_PLACEHOLDER") else ""
    return {**branch, "label": label, "actions": actions, "next_pool": next_pool,
            "evidence_ids": [*branch["evidence_ids"], basis],
            "assumption": branch["assumption"] + warning + " Opponent picks and unfilled slots are hypothetical."}


def apply_review(state: dict, raw: dict, pools=None) -> None:
    """Keep historical provenance in the versioned assessment, not in the live source row."""
    review = PlaybookReview.model_validate(raw)
    current = state["assessment"]
    current["branches"] = [_compose(state, review, current["intent"], branch, pools) for branch in current["branches"]]
    current["playbook_review"] = review.model_dump(mode="json")
    current["limitations"].append(
        "Saved roles and structural passport are submitted context, not proof of player readiness or strength."
    )
    if review.patch_id != current["patch_id"]:
        current["limitations"].append(
            f"Source patch {review.patch_id} differs from rehearsal patch {current['patch_id']}. "
            "Only draft order and pool constraints were checked; no source-patch effect was transferred."
        )
