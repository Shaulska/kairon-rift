"""Bounded coach-authored alternatives under the fictional workspace rules."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from . import fixture
from .assessment_models import AssessmentView, CoachIntent, RevisionComparison

SOURCE = json.loads((Path(__file__).resolve().parents[2] / "fixtures/synthetic/plan_assessment_v1.json").read_text())
START_RIVER_MS = 540000


def _available_ids(state: dict) -> list[str]:
    from .domain import pool

    return [entry["champion_id"] for entry in pool(state) if entry["available"]]


def _scouting(state: dict, required: str) -> dict:
    opponent = fixture.TEAM_IDS[1]
    cutoff = state["history_cutoff"]
    instant = datetime.fromisoformat(cutoff)
    side, patch = SOURCE["opponent_side"], SOURCE["match_patch"]
    games = [
        {key: row[key] for key in ("game_id", "available_at", "opening_bans")}
        for row in SOURCE["games"]
        if row["team_id"] == opponent and row["side"] == side and row["patch"] == patch
        and datetime.fromisoformat(row["available_at"]) <= instant and row["opening_bans"] is not None
    ]
    numerator = sum(required in row["opening_bans"] for row in games)
    return {
        "source_id": SOURCE["source_id"], "cutoff": cutoff, "numerator": numerator, "denominator": len(games),
        "filters": [f"Opponent {opponent}", f"Side {side}", f"Patch {patch}", "Known opening bans",
                    "Available by the assessment cutoff"],
        "finding": f"Opening ban of {required} in {numerator} of {len(games)} eligible fictional games.",
        "game_ids": [row["game_id"] for row in games], "games": games,
    }


def _branch(state: dict, intent: dict, branch_id: str) -> dict:
    from . import domain

    rules = fixture.rules_for(state)
    team, opponent = fixture.TEAM_IDS
    primary, flexible = intent["required_pick"], intent["flexible_pick"]
    substitute = branch_id == "substitute"
    key = flexible if substitute else primary
    # Each branch starts with its own draft. Confirmed history is read-only.
    trial = {**state, "draft": domain.new_draft(state["workspace_id"], state["game_no"]), "assessment": None}
    available = _available_ids(trial)
    if not {primary, flexible}.issubset(available):
        raise domain.DomainError("ILLEGAL_ACTION", "Both requested picks must be available in this map's confirmed pool.")
    pick_turns = [i for i, step in enumerate(rules.draft_order) if step.team_id == team and step.kind == "PICK"]
    opponent_ban = next(i for i, step in enumerate(rules.draft_order) if step.team_id == opponent and step.kind == "BAN")
    pick_turn = pick_turns[0 if intent["pick_order"] == "FIRST" else 1]
    ordinary = iter(champion for champion in available if champion not in (primary, flexible))
    actions = []
    for index, step in enumerate(rules.draft_order):
        if index == pick_turn:
            champion = key
        elif substitute and index == opponent_ban:
            champion = primary
        else:
            champion = next(ordinary, None)
        if champion is None:
            raise domain.DomainError("ILLEGAL_ACTION", "The available pool cannot support both complete alternatives.")
        action = {"kind": step.kind, "acting_team_id": step.team_id, "champion_id": champion}
        domain.draft_action(trial, trial["draft"]["draft_id"],
                            {"expected_draft_version": trial["draft"]["draft_version"], "action": action})
        actions.append(action)
    picks, bans = domain.picks_and_bans(trial)
    next_pool = []
    if state["game_no"] < rules.max_games:
        # Project only carryover restrictions, conditional on this draft being played and another map reached.
        history = [*state["completed_maps"], {"game_no": state["game_no"], "picks": picks, "bans": bans}]
        next_pool = _available_ids({**trial, "completed_maps": history, "draft": {"actions": []}})
    patch = SOURCE["patch"]
    if key == patch["champion_id"]:
        patch_effect = f"{key} river setup is available from 09:30 on {patch['to_patch']}."
    else:
        patch_effect = f"The {patch['champion_id']} setup change does not apply to the chosen {key} dependency."
    assumption = f"{primary} remains available at the indicated pick."
    if substitute:
        assumption = f"{opponent} uses an opening ban on {primary}. {flexible} remains available at the indicated pick."
    elif next_pool:
        assumption += f" Preserve {flexible} if a later map is reached."
    return {
        "branch_id": branch_id, "label": f"Use {key} if {primary} is banned" if substitute else f"Secure {primary}",
        "pick_id": key, "patch_effect": patch_effect, "actions": actions, "next_pool": next_pool,
        "assumption": assumption,
        "evidence_ids": [rules.ruleset_id, patch["source_id"], SOURCE["source_id"]],
    }


def _assessment(state: dict, intent: dict, author_kind: str) -> dict:
    from .domain import DomainError

    if datetime.fromisoformat(SOURCE["patch"]["available_at"]) > datetime.fromisoformat(state["history_cutoff"]):
        raise DomainError("SOURCE_UNAVAILABLE", "The fictional patch dependency was unavailable at this cutoff.", 503)
    rules = fixture.rules_for(state)
    return AssessmentView.model_validate({
        "game_no": state["game_no"], "author_kind": author_kind, "intent": intent, "selected_branch_id": None,
        "cutoff": state["history_cutoff"],
        "ruleset_id": rules.ruleset_id, "patch_id": SOURCE["match_patch"], "side": SOURCE["coach_side"],
        "tendency": _scouting(state, intent["required_pick"]), "patch": SOURCE["patch"],
        "branches": [_branch(state, intent, branch_id) for branch_id in ("primary", "substitute")],
        "limitations": [
            "Both drafts simulate fictional choices and hold each opponent response fixed.",
            "Later pools assume the simulated picks become confirmed and another map is reached. Bans expire.",
            "The scouting sample describes opening bans. Matchup strength, role fit, synergy, counters, "
            "lane priority, initiation, resource timings and roster proficiency have no admitted evidence.",
            "The controlled patch changes only C07 river setup. Other champion-specific timings are unknown.",
        ],
    }).model_dump(mode="json")


def assess(state: dict, target: str, body: dict) -> None:
    from . import domain

    domain.require_resource(state["workspace_id"], target)
    if state["stage"] != "DRAFT" or state["draft"]["locked"] or state["draft"]["actions"]:
        raise domain.DomainError("ILLEGAL_ACTION", "Compare and choose alternatives before committing an actual draft action.")
    if body["operation"] == "ASSESS":
        intent = CoachIntent.model_validate(body["intent"]).model_dump()
        state["assessment"] = _assessment(state, intent, "HUMAN")
        comparison = state.get("revision_comparison")
        if comparison and comparison["game_no"] == state["game_no"]:
            original = comparison["previous_intent"]
            baseline = {field["field"]: field for field in state["confirmed_revision_changes"]}
            changes = []
            for field, after in intent.items():
                if original[field] == after:
                    continue
                verified = baseline.get(field)
                if verified and verified["after"] == after:
                    changes.append(verified)
                else:
                    changes.append({"field": field, "before": original[field], "after": after,
                                    "basis": "COACH_EDIT", "evidence_ids": [], "reason": "The coach edited this field."})
            state["revision_comparison"] = {**comparison, "proposed_intent": intent, "changes": changes}
        domain.bump(state)
        domain.propose_plan(state, "The coach submitted this intent for comparison before draft selection.")
        return
    current = state.get("assessment")
    if current is None or current["game_no"] != state["game_no"]:
        raise domain.DomainError("ILLEGAL_ACTION", "Assess a plan at this draft checkpoint before selecting it.")
    branch = next((option for option in current["branches"] if option["branch_id"] == body["branch_id"]), None)
    if branch is None:
        raise domain.DomainError("ILLEGAL_ACTION", "Select one of the assessed draft alternatives.")
    current["selected_branch_id"] = branch["branch_id"]
    comparison = state.get("revision_comparison")
    if comparison and comparison["game_no"] == state["game_no"]:
        state["revision_comparison"] = {**comparison, "selected_pick": branch["pick_id"]}
    draft = state["draft"]
    for action in branch["actions"]:
        domain.draft_action(state, draft["draft_id"], {"expected_draft_version": draft["draft_version"], "action": action})
    domain.lock_draft(state, draft["draft_id"], {"expected_draft_version": draft["draft_version"]})


def authored_plan_fields(state: dict) -> dict:
    assessment = state.get("assessment")
    if assessment is None or assessment["game_no"] != state["game_no"]:
        return {}
    intent = assessment["intent"]
    chosen = next((branch for branch in assessment["branches"] if branch["branch_id"] == assessment["selected_branch_id"]), None)
    constraints = [f"Required pick {intent['required_pick']}; flexible pick {intent['flexible_pick']}.",
                   "Coach confirmation and explicit activation are required."]
    if chosen:
        constraints.append(f"Locked branch {chosen['branch_id']}: {chosen['pick_id']} at the coach's {intent['pick_order'].lower()} pick.")
    evidence_ids = chosen["evidence_ids"] if chosen else [assessment["tendency"]["source_id"], assessment["patch"]["source_id"]]
    return {
        "author_kind": "HUMAN" if chosen else assessment["author_kind"], "series_intent": intent["objective"],
        "map_objectives": [intent["win_condition"], intent["priority"]], "constraints": constraints,
        "assumptions": [chosen["assumption"], chosen["patch_effect"]] if chosen else [],
        "scenario_options": [intent["fallback"]], "evidence_ids": evidence_ids,
        "timing_window_ids": [f"{state['map_id']}-river-window"] if intent["window"] == "RIVER_09" else [],
    }


def window_settings(state: dict) -> dict | None:
    assessment = state.get("assessment")
    if assessment is None or assessment["game_no"] != state["game_no"] or assessment["selected_branch_id"] is None:
        return None
    selected = next(branch for branch in assessment["branches"] if branch["branch_id"] == assessment["selected_branch_id"])
    patch, intent = assessment["patch"], assessment["intent"]
    earliest = patch["current_ready_ms"] if selected["pick_id"] == patch["champion_id"] else START_RIVER_MS
    return {"enabled": intent["window"] == "RIVER_09", "earliest_game_ms": earliest,
            "goal": intent["priority"], "fallback": intent["fallback"]}


def prepare_revision(state: dict) -> dict | None:
    assessment = state.get("assessment")
    if state["stage"] != "REVIEW" or assessment is None or assessment["selected_branch_id"] is None:
        return None
    previous = assessment["intent"]
    proposed = previous.copy()
    # Review has already admitted the actual picks. The next map starts without this map's bans.
    next_pool = state["review"]["next_pool"]
    selected_pick = next(branch["pick_id"] for branch in assessment["branches"]
                         if branch["branch_id"] == assessment["selected_branch_id"])
    primary, flexible = previous["required_pick"], previous["flexible_pick"]
    if primary not in next_pool:
        proposed["required_pick"] = flexible
    if flexible == proposed["required_pick"] or flexible not in next_pool:
        proposed["flexible_pick"] = next(champion for champion in next_pool if champion != proposed["required_pick"])
    spent_action = next(action for action in state["draft"]["actions"]
                        if action["kind"] == "PICK" and action["champion_id"] == selected_pick)
    evidence = [spent_action["action_id"], assessment["ruleset_id"]]
    reasons = {
        "required_pick": f"The confirmed {selected_pick} pick is excluded by carryover. The coach's flexible pick remains available.",
        "flexible_pick": f"The confirmed draft used {selected_pick}. This reserve is available in the next pool. Verify role and roster fit.",
    }
    return RevisionComparison.model_validate({
        "prior_plan_version": state["plan"]["plan_version"], "game_no": state["game_no"] + 1,
        "previous_pick": selected_pick, "previous_branch_id": assessment["selected_branch_id"],
        "previous_intent": previous, "proposed_intent": proposed, "next_pool": next_pool,
        "changes": [{"field": field, "before": previous[field], "after": proposed[field], "evidence_ids": evidence,
                     "reason": reasons[field], "basis": "CONFIRMED_HISTORY"}
                    for field in previous if previous[field] != proposed[field]],
    }).model_dump(mode="json")


def carry_revision(state: dict) -> None:
    comparison = state.get("revision_comparison")
    if comparison is None or comparison["game_no"] != state["game_no"]:
        state.pop("assessment", None)
        return
    state["confirmed_revision_changes"] = comparison["changes"]
    state["assessment"] = _assessment(state, comparison["proposed_intent"], "SYSTEM")
