"""Bounded coach-authored alternatives under the fictional workspace rules."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from pydantic import ValidationError

from . import fixture
from .roster_rules import lineup_stamp, readiness
from .assessment_models import AssessmentView, CoachIntent, PatchDependency, RevisionComparison
from .synthetic_fixtures import synthetic_fixture_text

SOURCE = json.loads(synthetic_fixture_text("plan_assessment_v1.json"))
START_RIVER_MS = 540000


def _setup_clock(ready_ms: int) -> str:
    minutes, remaining_ms = divmod(ready_ms, 60_000)
    seconds = f"{remaining_ms / 1000:06.3f}".rstrip("0").rstrip(".")
    return f"{minutes:02d}:{seconds}"


def _available_ids(state: dict) -> list[str]:
    from .domain import pool

    return [entry["champion_id"] for entry in pool(state) if entry["available"]]


def _scouting(state: dict, required: str) -> dict:
    opponent = fixture.opponent_team(state)
    cutoff = state["history_cutoff"]
    instant = datetime.fromisoformat(cutoff)
    side = fixture.map_selection(state).side_for(opponent)
    patch = state["patch_id"] if fixture.is_manual(state) else SOURCE["match_patch"]
    scope = {"source_id": "manual-no-fixture-tendency" if fixture.is_manual(state) else SOURCE["source_id"],
             "cutoff": cutoff, "filters": [
        f"Opponent {opponent}", f"Side {side}", f"Patch {patch}", "Known opening bans",
        "Available by the assessment cutoff",
    ]}
    if fixture.is_manual(state):
        return {**scope, "numerator": None, "denominator": None, "game_ids": [], "games": [],
                "finding": f"Manual series on patch {patch}; attach scouting findings separately for opponent {opponent}."}
    if side == "UNKNOWN":
        return {**scope, "numerator": None, "denominator": None, "game_ids": [], "games": [],
                "finding": "The opponent's map side is unresolved. Side-specific opening-ban evidence is unavailable."}
    games = [
        {key: row[key] for key in ("game_id", "available_at", "opening_bans")}
        for row in SOURCE["games"]
        if row["team_id"] == opponent and row["side"] == side and row["patch"] == patch
        and datetime.fromisoformat(row["available_at"]) <= instant and row["opening_bans"] is not None
    ]
    numerator = sum(required in row["opening_bans"] for row in games)
    return {
        **scope, "numerator": numerator, "denominator": len(games),
        "finding": f"Opening ban of {required} in {numerator} of {len(games)} eligible fictional games.",
        "game_ids": [row["game_id"] for row in games], "games": games,
    }


def _branch(state: dict, intent: dict, branch_id: str, patch: PatchDependency, evidence_ids: list[str], pools=None) -> dict:
    from . import domain

    rules = fixture.rules_for(state)
    team, opponent = fixture.staff_team(state), fixture.opponent_team(state)
    primary, flexible = intent["required_pick"], intent["flexible_pick"]
    substitute = branch_id == "substitute"
    key = flexible if substitute else primary
    # Each branch starts with its own draft. Confirmed history is read-only.
    trial = {**state, "draft": domain.new_draft(state["workspace_id"], state["game_no"]), "assessment": None}
    order = domain.require_draft_order(trial)
    available = _available_ids(trial)
    if not {primary, flexible}.issubset(available):
        raise domain.DomainError("ILLEGAL_ACTION", "Both requested picks must be available in this map's confirmed pool.")
    pick_turns = [i for i, step in enumerate(order) if step.team_id == team and step.kind == "PICK"]
    opponent_ban = next(i for i, step in enumerate(order) if step.team_id == opponent and step.kind == "BAN")
    pick_turn = pick_turns[0 if intent["pick_order"] == "FIRST" else 1]
    simulated, assignments = {}, None
    if fixture.is_manual(state):
        from .draft_simulation import continuation
        reserved = {pick_turn: key}
        if substitute:
            reserved[opponent_ban] = primary
        # On the decider the minimum pool has exactly one champion per turn.
        preserve = (flexible,) if state["game_no"] < rules.max_games else ()
        simulated, assignments = continuation(trial, pools=pools, reserved=reserved, excluded=preserve)
    ordinary = iter(champion for champion in available if champion not in (primary, flexible))
    actions = []
    for index, step in enumerate(order):
        if simulated:
            champion = simulated[index]
        elif index == pick_turn:
            champion = key
        elif substitute and index == opponent_ban:
            champion = primary
        else:
            champion = next(ordinary, None)
        if champion is None:
            raise domain.DomainError("ILLEGAL_ACTION", "The available pool cannot support both complete alternatives.")
        action = {"kind": step.kind, "acting_team_id": step.team_id, "champion_id": champion}
        domain.apply_draft_turn(trial, trial["draft"]["draft_id"],
                            {"expected_draft_version": trial["draft"]["draft_version"], "action": action})
        actions.append(action)
    picks, bans = domain.picks_and_bans(trial)
    next_pool = []
    if state["game_no"] < rules.max_games:
        # Project only carryover restrictions, conditional on this draft being played and another map reached.
        history = [*state["completed_maps"], {"game_no": state["game_no"], "picks": picks, "bans": bans}]
        next_pool = _available_ids({**trial, "completed_maps": history, "draft": {"actions": []}})
    if fixture.is_manual(state):
        patch_effect = f"Manual patch {state['patch_id']}. No verified timing change for {key}."
    elif key == patch.champion_id:
        patch_effect = f"{key} river setup is available from {_setup_clock(patch.current_ready_ms)} on {patch.to_patch}."
    else:
        patch_effect = f"The {patch.champion_id} setup change does not apply to the chosen {key} dependency."
    assumption = f"{primary} remains available at the indicated pick."
    if substitute:
        assumption = f"{opponent} uses an opening ban on {primary}. {flexible} remains available at the indicated pick."
    elif next_pool:
        assumption += f" Preserve {flexible} if a later map is reached."
    return {
        **({"assignments": assignments} if assignments else {}),
        "branch_id": branch_id, "label": f"Use {key} if {primary} is banned" if substitute else f"Secure {primary}",
        "pick_id": key, "patch_effect": patch_effect, "actions": actions, "next_pool": next_pool,
        "assumption": assumption,
        "evidence_ids": evidence_ids,
    }


def _merge_scouting_findings(state: dict, incoming: list[dict]) -> None:
    from datetime import timezone
    from .scouting_models import AttachedScoutingFinding

    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    existing = list(state.get("attached_scouting_findings") or [])
    by_id = {item["finding_id"]: idx for idx, item in enumerate(existing)}
    for raw in incoming:
        validated = AttachedScoutingFinding.model_validate(raw).model_dump(mode="json")
        if validated["attached_at"] is None:
            validated["attached_at"] = now
        fid = validated["finding_id"]
        if fid in by_id:
            existing[by_id[fid]] = validated
        else:
            by_id[fid] = len(existing)
            existing.append(validated)
    state["attached_scouting_findings"] = existing


def scouting_plan_assumptions(state: dict) -> tuple[list[str], list[str]]:
    assumptions: list[str] = []
    evidence_ids: list[str] = []
    for item in state.get("attached_scouting_findings") or []:
        assumptions.append(
            f"[{item['decision_effect']}] {item['target_assumption']} — {item['summary']} "
            f"(as of {item['as_of']}, n={item['denominator']}, {item['evidence_basis']}, {item['visibility']})."
        )
        if item["finding_id"] not in evidence_ids:
            evidence_ids.append(item["finding_id"])
    return assumptions, evidence_ids


def _assessment(state: dict, intent: dict, author_kind: str, pools=None) -> dict:
    from .domain import DomainError

    if fixture.is_manual(state):
        match_patch = state["patch_id"]
        patch = PatchDependency(
            source_id=f"manual-patch-{match_patch}",
            from_patch=match_patch,
            to_patch=match_patch,
            champion_id=intent["required_pick"],
            change=f"Manual series on patch {match_patch}; no automated champion timing delta is applied.",
            available_at=state["history_cutoff"],
            previous_ready_ms=START_RIVER_MS,
            current_ready_ms=START_RIVER_MS,
        )
    else:
        try:
            patch = PatchDependency.model_validate(SOURCE.get("patch"))
        except ValidationError as error:
            raise DomainError("SOURCE_UNAVAILABLE", "The fictional patch dependency has invalid evidence.", 503) from error
        match_patch = SOURCE.get("match_patch")
        if patch.to_patch != match_patch:
            raise DomainError("SOURCE_UNAVAILABLE", "The fictional patch dependency does not match the assessed patch.", 503)
        if datetime.fromisoformat(patch.available_at) > datetime.fromisoformat(state["history_cutoff"]):
            raise DomainError("SOURCE_UNAVAILABLE", "The fictional patch dependency was unavailable at this cutoff.", 503)
        patch = patch.model_copy(update={"change": (
            f"The fictional {patch.champion_id} river setup becomes available at {_setup_clock(patch.current_ready_ms)}, "
            f"previously {_setup_clock(patch.previous_ready_ms)}."
        )})
    rules = fixture.rules_for(state)
    tendency = _scouting(state, intent["required_pick"])
    evidence_ids = [rules.ruleset_id, patch.source_id]
    if tendency["denominator"] is not None:
        evidence_ids.append(tendency["source_id"])
    from .draft_range import pool_basis_metadata

    pool_basis, pool_basis_caveats = pool_basis_metadata(official_verified=False)
    return AssessmentView.model_validate({
        "lineup_confirmed_at": lineup_stamp(state),
        "attached_scouting_findings": list(state.get("attached_scouting_findings") or []),
        "pool_basis": pool_basis,
        "pool_basis_caveats": pool_basis_caveats,
        "game_no": state["game_no"], "author_kind": author_kind, "intent": intent, "selected_branch_id": None,
        "cutoff": state["history_cutoff"],
        "ruleset_id": rules.ruleset_id, "patch_id": match_patch,
        "side": fixture.map_selection(state).side_for(fixture.staff_team(state)),
        "tendency": tendency, "patch": patch,
        "branches": [_branch(state, intent, branch_id, patch, evidence_ids, pools) for branch_id in ("primary", "substitute")],
        "limitations": [
            "Both drafts are hypothetical. Other roles use declared pools, matching patch history where available and illustrative fillers. Responses can change with role coverage."
            if fixture.is_manual(state)
            else "Both drafts simulate fictional choices and hold each opponent response fixed.",
            "Later pools assume the simulated picks become confirmed and another map is reached. Bans expire.",
            "Matchup strength, role fit, synergy, counters, lane priority, initiation, resource timings and roster proficiency have no admitted predictive model."
            if fixture.is_manual(state)
            else "The scouting sample describes opening bans. Matchup strength, role fit, synergy, counters, "
            "lane priority, initiation, resource timings and roster proficiency have no admitted evidence.",
            f"Manual series patch {match_patch} carries no automated champion timing shift."
            if fixture.is_manual(state)
            else f"The controlled patch changes only {patch.champion_id} river setup. Other champion-specific timings are unknown.",
        ],
    }).model_dump(mode="json")


def assess(state: dict, target: str, body: dict, *, actor_id=None, scouting=None) -> None:
    from . import domain

    domain.require_resource(state["workspace_id"], target)
    if body["operation"] == "ATTACH_SCOUTING":
        if state["stage"] not in ("DRAFT", "PLAN"):
            raise domain.DomainError(
                "ILLEGAL_ACTION",
                "Scouting findings can only be attached during draft or pre-activation plan preparation; confirmed history is immutable.",
            )
        _merge_scouting_findings(state, [body["scouting_finding"]])
        current = state.get("assessment")
        if current is not None and current["game_no"] == state["game_no"]:
            current["attached_scouting_findings"] = list(state["attached_scouting_findings"])
        domain.bump(state)
        if state["stage"] == "PLAN" or (state["plan"] is not None and state["plan"]["lifecycle"] == "PROPOSED"):
            domain.propose_plan(state, "The coach attached a dated scouting finding to a plan assumption; explicit activation remains required.")
        return
    if state["stage"] != "DRAFT" or state["draft"]["locked"] or state["draft"]["actions"]:
        raise domain.DomainError("ILLEGAL_ACTION", "Compare and choose alternatives before committing an actual draft action.")
    if body["operation"] == "ASSESS":
        if body.get("attached_scouting_findings"):
            _merge_scouting_findings(state, body["attached_scouting_findings"])
        intent = CoachIntent.model_validate(body["intent"]).model_dump()
        from .draft_simulation import archive_pools
        pools = archive_pools(state, scouting)
        state["assessment"] = _assessment(state, intent, "HUMAN", pools)
        if "_playbook_review" in body:
            from .playbook_assessment import apply_review
            apply_review(state, body["_playbook_review"], pools)
        carried = state.get("carried_adaptation")
        if carried and any(intent[key] != value for key, value in adaptation_intent(carried).items()):
            # A deliberate strategy edit supersedes the carried route, not the historical approval.
            state.pop("carried_adaptation")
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
    if body["operation"] == "MANUAL_DRAFT":
        current["manual_draft"] = True
        domain.bump(state)
        domain.propose_plan(state, "The coach retained the preparation and returned to the manual draft.")
        return
    if current.get("manual_draft"):
        raise domain.DomainError("ILLEGAL_ACTION", "Compare the preparation again before choosing a complete branch.")
    branch = next((option for option in current["branches"] if option["branch_id"] == body["branch_id"]), None)
    if branch is None:
        raise domain.DomainError("ILLEGAL_ACTION", "Select one of the assessed draft alternatives.")
    fit = readiness(state, branch)
    if fit["stale"]:
        raise domain.DomainError("STALE_CONTEXT", fit["reason"], 409, fit["fallback"])
    if fit["status"] == "POOL_CONFLICT":
        raise domain.DomainError("ILLEGAL_ACTION", fit["reason"], recovery_hint=fit["fallback"])
    current["selected_branch_id"] = branch["branch_id"]
    comparison = state.get("revision_comparison")
    if comparison and comparison["game_no"] == state["game_no"]:
        state["revision_comparison"] = {**comparison, "selected_pick": branch["pick_id"]}
    draft = state["draft"]
    for action in branch["actions"]:
        domain.draft_action(state, draft["draft_id"], {
            "expected_draft_version": draft["draft_version"], "action": action, "context_ref": body.get("context_ref"),
        }, actor_id=actor_id or domain.ACTOR_ID)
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
    evidence_ids = [assessment["patch"]["source_id"]]
    if assessment["tendency"]["denominator"] is not None:
        evidence_ids.insert(0, assessment["tendency"]["source_id"])
    assumptions = []
    if chosen:
        evidence_ids = list(chosen["evidence_ids"])
        assumptions.append(chosen["assumption"])
        if intent["window"] == "RIVER_09" and chosen["pick_id"] == assessment["patch"]["champion_id"]:
            assumptions.append(chosen["patch_effect"])
    return {
        "author_kind": "HUMAN" if chosen else assessment["author_kind"], "series_intent": intent["objective"],
        "map_objectives": [intent["win_condition"], intent["priority"]], "constraints": constraints,
        "assumptions": assumptions,
        "scenario_options": [intent["fallback"]], "evidence_ids": evidence_ids,
        "timing_window_ids": [f"{state['map_id']}-river-window"] if intent["window"] == "RIVER_09" else [],
    }


def adaptation_intent(adaptation: dict) -> dict[str, str]:
    """Convert the versioned review delta to intent. Never infer policy from prose."""
    diff = {item["field"]: item["after"] for item in adaptation["plan_diff"]}
    # The river detector cannot establish a top wave crash, an early redundant
    # ward check, or a mid-wave crash. Never inherit its permission on other routes.
    return {
        "objective": diff["objective_focus"],
        "priority": diff["prerequisite_threshold"],
        "fallback": diff["fallback"],
        "window": "MANUAL",
    }


def apply_approved_revision(state: dict, approved: dict) -> None:
    comparison = state.get("revision_comparison")
    if not comparison or approved["status"] != "ACTIVATED":
        return
    intent = adaptation_intent(approved)
    changes = [row for row in comparison["changes"] if row["field"] not in intent]
    for field, after in intent.items():
        before = comparison["previous_intent"][field]
        if before != after:
            changes.append({
                "field": field, "before": before, "after": after, "basis": "COACH_EDIT",
                "reason": (
                    "The approved route requires manual verification; the default river timer does not apply."
                    if field == "window" else
                    f"Coach activated review v{approved['proposed_plan_version']} from {approved['mark_id']}."
                ),
                "evidence_ids": approved["evidence_ids"],
            })
    state["revision_comparison"] = RevisionComparison.model_validate({
        **comparison, "changes": changes, "proposed_intent": {**comparison["proposed_intent"], **intent}
    }).model_dump(mode="json")


def window_settings(state: dict) -> dict | None:
    carried = state.get("carried_adaptation")
    if carried and carried["target_game_no"] == state["game_no"]:
        intent = adaptation_intent(carried)
        return {"enabled": False, "goal": intent["objective"], "fallback": intent["fallback"]}
    assessment = state.get("assessment")
    if assessment is None or assessment["game_no"] != state["game_no"]:
        return None
    patch, intent = assessment["patch"], assessment["intent"]
    if assessment.get("manual_draft"):
        picks = {a["champion_id"] for a in state["draft"]["actions"] if a["kind"] == "PICK" and a["acting_team_id"] == fixture.staff_team(state)}
        dependencies = picks.intersection((intent["required_pick"], intent["flexible_pick"]))
    else:
        dependencies = {b["pick_id"] for b in assessment["branches"] if b["branch_id"] == assessment["selected_branch_id"]}
    earliest = patch["current_ready_ms"] if patch["champion_id"] in dependencies else START_RIVER_MS
    return {"enabled": bool(dependencies) and intent["window"] == "RIVER_09", "earliest_game_ms": earliest,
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
        candidates = [cid for cid in next_pool if cid != proposed["required_pick"]]
        if fixture.is_manual(state):
            from .draft_simulation import reserve_example
            proposed["flexible_pick"] = reserve_example(candidates, selected_pick)
        else:
            proposed["flexible_pick"] = candidates[0]
    spent_action = next(action for action in state["draft"]["actions"]
                        if action["kind"] == "PICK" and action["champion_id"] == selected_pick)
    evidence = [spent_action["action_id"], assessment["ruleset_id"]]
    reasons = {
        "required_pick": f"The confirmed {selected_pick} pick is excluded by carryover. The coach's flexible pick remains available.",
        "flexible_pick": f"The confirmed draft used {selected_pick}. This reserve is available in the next pool. Verify role and roster fit.",
    }
    return RevisionComparison.model_validate({
        "prior_plan_version": state["plan"]["plan_version"], "game_no": state["game_no"] + 1,
        "spent_evidence_ids": evidence, "previous_pick": selected_pick, "previous_branch_id": assessment["selected_branch_id"],
        "previous_intent": previous, "proposed_intent": proposed, "next_pool": next_pool,
        "changes": [{"field": field, "before": previous[field], "after": proposed[field], "evidence_ids": evidence,
                     "reason": reasons[field], "basis": "AVAILABLE_CANDIDATE" if field == "flexible_pick" else "CONFIRMED_HISTORY"}
                    for field in previous if previous[field] != proposed[field]],
    }).model_dump(mode="json")


def choose_reserve(state: dict, reserve: str) -> None:
    from .domain import DomainError

    comparison = state.get("revision_comparison")
    if (not comparison or reserve not in comparison["next_pool"]
            or reserve == comparison["proposed_intent"]["required_pick"]):
        raise DomainError("ILLEGAL_ACTION", "Choose an available reserve distinct from the next required pick.")
    original = comparison["previous_intent"]["flexible_pick"]
    changes = [change for change in comparison["changes"] if change["field"] != "flexible_pick"]
    if reserve != original:
        changes.append({"field": "flexible_pick", "before": original, "after": reserve, "basis": "COACH_EDIT",
                        "reason": "The coach chose this available reserve for the next draft.", "evidence_ids": []})
    comparison["changes"] = changes
    comparison["proposed_intent"] = {**comparison["proposed_intent"], "flexible_pick": reserve}


def carry_revision(state: dict) -> None:
    comparison = state.get("revision_comparison")
    if comparison is None or comparison["game_no"] != state["game_no"]:
        state.pop("assessment", None)
        return
    state["confirmed_revision_changes"] = comparison["changes"]
    state["assessment"] = _assessment(state, comparison["proposed_intent"], "SYSTEM")
