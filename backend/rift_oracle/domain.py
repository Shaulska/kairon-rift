# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Deterministic domain transitions for the connected synthetic rehearsal.

Persistence and concurrency live in store.py. These functions never fetch future
source data and never infer execution or a numerical probability.
"""
from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from rift_contracts.models import DecisionContext, ModelResult, PlanRevision, Recommendation, RoleTask

from . import assessment, brief_service, series_projection
from .adapters.riot_catalog import DEFAULT_CACHE
from .fixture import (
    CHECKPOINTS, DEFAULT_FIXTURE, FIXTURE, MAX_GAME_MS, PROFILES, TEAM_IDS, champions_for,
    disclosed_events, disclosed_outcome, draft_order_for, facts_at, game_time, has_map, is_manual,
    map_selection, resolve_manual_champions, rules_for, staff_team, team_ids_for, team_timer, teams_for,
)
from .http_models import ManualSeriesSetup, MapNote, ReplayWindow, ResultCorrection, StaffActionHistoryEntry, WorkspaceSnapshot
from .roster_rules import LineupRecord, _can_fill, assessment_view, confirm_lineup, patch_map_lineup, readiness, roster_view

ACTOR_ID = "local-coach"
READY_BY_MS = 650_000
PREPARATION_MS = 60_000


class DomainError(Exception):
    def __init__(self, code: str, message: str, status: int = 422, recovery_hint: str = "Refresh the workspace and retry the intended action."):
        super().__init__(message)
        self.code, self.message, self.status, self.recovery_hint = code, message, status, recovery_hint


def digest(value: object) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def context_reference(context: dict) -> dict:
    value = digest(context)
    return {"immutable_context_id": "ctx-" + value[7:], "context_hash": value}


def record_staff_action(
    state: dict, command: dict, actor_id: str, kind: str, revision: int, summary: str, *,
    decision: str = "CONFIRMED", action_id: str | None = None, parent: str | None = None,
    map_no: int | None = None,
) -> None:
    """Use the command's checked cutoff. Never include request prose or feed receipts into gameplay hashes."""
    reference = command.get("context_ref") or context_reference(current_context(state))
    entry = StaffActionHistoryEntry(
        action_id=action_id or "receipt-" + uuid4().hex, parent_action_id=parent, kind=kind,
        decision_state=decision, map_no=map_no or state["game_no"], actor_id=actor_id,
        recorded_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        source_revision=revision, context_hash=reference["context_hash"], summary=summary,
    )
    history = state.setdefault("staff_action_history", [])
    history.append(entry.model_dump(mode="json"))
    del history[:-200]


def new_draft(workspace_id: str, game_no: int) -> dict:
    return {"draft_id": f"{workspace_id}-draft-{game_no}", "draft_version": 0, "actions": [], "locked": False}


def new_state(workspace_id: str, fixture_id: str = DEFAULT_FIXTURE) -> dict:
    if fixture_id != DEFAULT_FIXTURE and fixture_id not in PROFILES:
        raise DomainError("UNKNOWN_FIXTURE", "Select a supported local rehearsal.")
    return {
        "origin": "SYNTHETIC",
        "fixture_id": fixture_id,
        "schema_version": "1.0", "workspace_id": workspace_id, "branch_id": f"{workspace_id}-main",
        "series_id": f"{workspace_id}-series", "series_context_version": 1, "game_no": 1,
        "map_id": f"{workspace_id}-map-1", "state_version": 0, "generation_id": "gen-" + uuid4().hex,
        "stage": "DRAFT", "draft": new_draft(workspace_id, 1), "plan": None, "plan_history": [],
        "replay_session_id": None, "cursor_game_ms": None, "history_cutoff": "2026-11-30T11:59:59Z",
        "scores": {team_id: 0 for team_id in TEAM_IDS}, "completed_maps": [], "recommendations": [],
        "coach_responses": [], "review": None, "last_plan_version": 0,
        "map_notes": [], "carried_notes": [], "briefs": [], "brief_bundles": {}, "result_corrections": [],
    }


def new_manual_state(
    workspace_id: str,
    setup: dict | ManualSeriesSetup,
    *,
    actor_id: str = ACTOR_ID,
    catalog_path: Path = DEFAULT_CACHE,
) -> dict:
    """Start a manual draft after any staff-attested Fearless history."""
    validated = setup if isinstance(setup, ManualSeriesSetup) else ManualSeriesSetup.model_validate(setup)
    champions, universe_source = resolve_manual_champions(validated.champion_pool, catalog_path=catalog_path)
    universe = {item["champion_id"] for item in champions}
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

    prior = validated.prior_maps or []
    game_no = len(prior) + 1
    scores = {validated.home_team_id: 0, validated.away_team_id: 0}
    completed = []
    spent = set()
    for game in prior:
        scores[game.winner_team_id] += 1
        spent.update(game.home_picks + game.away_picks)
        completed.append({
            "map_id": f"{workspace_id}-map-{game.game_no}", "game_no": game.game_no,
            "winner_team_id": game.winner_team_id, "confirmed_at": now,
            "history_basis": "STAFF_ATTESTED", "blue_team_id": game.blue_team_id,
            "picks": {validated.home_team_id: game.home_picks, validated.away_team_id: game.away_picks},
            "selection": None, "bans": None,
        })
    if spent:
        canonical = universe
        if validated.champion_pool is not None:
            catalog, _ = resolve_manual_champions(None, catalog_path=catalog_path)
            canonical = {item["champion_id"] for item in catalog}
        if not spent <= universe & canonical:
            raise DomainError("ILLEGAL_ACTION", "Use canonical series champion IDs for prior maps.", 422)

    roster_state: dict | None = None
    if validated.roster is not None:
        if any(not set(player.champion_ids).issubset(universe) for player in validated.roster):
            raise DomainError("INVALID_ROSTER", "Use only champion IDs from this series champion pool.")
        players = [player.model_dump(mode="json") for player in validated.roster]
        lineups: list[dict] = []
        if validated.starter_ids is not None:
            by_id = {p["player_id"]: p for p in players}
            starters = [by_id[pid] for pid in validated.starter_ids]
            if not _can_fill([[cid for cid in p["champion_ids"] if cid not in spent] for p in starters], []):
                raise DomainError(
                    "LINEUP_UNAVAILABLE",
                    "These five starters cannot cover five distinct champions from the series pool.",
                    recovery_hint="Adjust starter_ids or register wider champion pools.",
                )
            lineups.append(
                LineupRecord(
                    game_no=game_no,
                    starter_ids=list(validated.starter_ids),
                    confirmed_by=actor_id,
                    confirmed_at=now,
                ).model_dump(mode="json")
            )
        roster_state = {"players": players, "lineups": lineups}

    wins_required = 2 if validated.series_format == "BO3" else 3
    max_games = 3 if validated.series_format == "BO3" else 5
    blue_team = validated.blue_team_id or validated.home_team_id
    first_pick_team = validated.first_pick_team_id or blue_team
    teams = [
        {"team_id": validated.home_team_id, "name": validated.home_team_name},
        {"team_id": validated.away_team_id, "name": validated.away_team_name},
    ]
    state = {
        "origin": "MANUAL",
        "fixture_id": f"manual-{validated.series_format.lower()}",
        "patch_id": validated.patch_id,
        "staff_team_id": validated.staff_team_id,
        "manual_series": {
            "series_format": validated.series_format,
            "wins_required": wins_required,
            "max_games": max_games,
            "ruleset_id": validated.ruleset_id,
            "patch_id": validated.patch_id,
            "teams": teams,
            "champions": champions,
            "universe_source": universe_source,
            "map_selections": {str(game_no): {"blue_team_id": blue_team, "first_pick_team_id": first_pick_team}},
        },
        "schema_version": "1.0",
        "workspace_id": workspace_id,
        "branch_id": f"{workspace_id}-main",
        "series_id": f"{workspace_id}-series",
        "series_context_version": 1,
        "game_no": game_no,
        "map_id": f"{workspace_id}-map-{game_no}",
        "state_version": 0,
        "generation_id": "gen-" + uuid4().hex,
        "stage": "DRAFT",
        "draft": new_draft(workspace_id, game_no),
        "plan": None,
        "plan_history": [],
        "replay_session_id": None,
        "cursor_game_ms": None,
        "as_of": now,
        "history_cutoff": now,
        "scores": scores,
        "completed_maps": completed,
        "recommendations": [],
        "coach_responses": [],
        "review": None,
        "last_plan_version": 0,
        "map_notes": [],
        "carried_notes": [],
        "briefs": [],
        "brief_bundles": {},
        "result_corrections": [],
    }
    if roster_state is not None:
        state["roster"] = roster_state
    return state


def picks_and_bans(state: dict) -> tuple[dict, list]:
    picks = {team_id: [] for team_id in team_ids_for(state)}
    bans = []
    for action in state["draft"]["actions"]:
        if action["kind"] == "PICK":
            picks[action["acting_team_id"]].append(action["champion_id"])
        else:
            bans.append(action["champion_id"])
    return picks, bans


def pool(state: dict) -> list[dict]:
    picks, bans = picks_and_bans(state)
    current_picks = set().union(*map(set, picks.values()))
    prior = {champion: previous["game_no"] for previous in state["completed_maps"] for values in previous["picks"].values() for champion in values}
    result = []
    for champion in champions_for(state):
        champion_id = champion["champion_id"]
        reasons = []
        if champion_id in current_picks:
            reasons.append("ALREADY_PICKED")
        if champion_id in bans:
            reasons.append("CURRENT_MAP_BAN")
        if champion_id in prior:
            reasons.append(f"FEARLESS_MAP_{prior[champion_id]}_PICK")
        result.append({**champion, "available": not reasons, "reasons": reasons})
    return result


def next_pool_after_review(state: dict) -> list[str]:
    if max(state["scores"].values()) >= rules_for(state).wins_required:
        return []
    empty_draft = {**state, "draft": {"actions": []}}
    return [champion["champion_id"] for champion in pool(empty_draft) if champion["available"]]


def current_context(state: dict) -> dict:
    manual = is_manual(state)
    active = state["plan"] if state["plan"] and state["plan"]["lifecycle"] == "ACTIVE" else None
    cursor = state["cursor_game_ms"]
    # Only the admitted prefix enters the semantic hash. Source identity and
    # disclosure basis matter even when the reduced boolean facts are equal.
    event_basis_fields = ("event_id", "event_revision", "source_id", "source_session_id", "source_seq",
        "correction_id", "license_id", "allowed_purposes", "game_ms", "occurred_at", "available_at",
        "availability_basis", "event_type", "actor_id", "target_id", "coords", "visibility_mask", "payload", "lineage")
    event_basis = [{name: item["canonical"][name] for name in event_basis_fields} for item in disclosed_events(state)]
    semantic = {
        "schema_version": "1.0",
        "reducer_version": "manual-v1" if manual else "synthetic-v1",
        "ruleset_version": rules_for(state).ruleset_id,
        "view_kind": "AS_KNOWN_THEN",
        "availability_basis": "manual_coach_entry" if manual else "synthetic_disclosure_clock",
        "game_no": state["game_no"], "cursor_game_ms": cursor, "facts": facts_at(state), "admitted_event_basis": event_basis,
        "scores": state["scores"], "confirmed_history": [{"game_no": item["game_no"], "picks": item["picks"], "bans": item["bans"], "winner_team_id": item["winner_team_id"]} for item in state["completed_maps"]],
        "draft": [{key: action[key] for key in ("kind", "acting_team_id", "champion_id")} for action in state["draft"]["actions"]],
        "draft_locked": state["draft"]["locked"], "active_plan_version": active["plan_version"] if active else None,
    }
    if manual:
        semantic["origin"] = "MANUAL"
    if signal := team_timer(state, cursor):
        semantic["team_timer"] = signal
    selection = map_selection(state)
    if selection.basis in ("SYNTHETIC_FIRST_SELECTION", "MANUAL_SELECTION"):
        semantic["selection"] = selection.model_dump(exclude_defaults=True)
        for item, previous in zip(semantic["confirmed_history"], state["completed_maps"]):
            item["selection"] = previous["selection"]
            if previous.get("history_basis"):
                item.update(history_basis=previous["history_basis"], blue_team_id=previous["blue_team_id"])
    if state.get("roster"):
        semantic["roster"] = state["roster"]
    assessment_view = state.get("assessment")
    if assessment_view:
        semantic["assessment"] = assessment_view
    attached_scouting = state.get("attached_scouting_findings") or []
    if attached_scouting:
        semantic["attached_scouting_findings"] = attached_scouting
    prior = state.get("prior_active_plan")
    if prior:
        semantic["active_series_plan_version"] = prior["plan_version"]
    review_adaptation = state.get("review_adaptation")
    if review_adaptation:
        semantic["review_adaptation"] = review_adaptation
    carried_adaptation = state.get("carried_adaptation")
    if carried_adaptation:
        semantic["carried_adaptation"] = carried_adaptation
    if state.get("map_notes"):
        semantic["map_notes"] = state["map_notes"]
    if state.get("carried_notes"):
        semantic["carried_notes"] = state["carried_notes"]
    if state.get("plan") and state["plan"].get("role_tasks"):
        semantic["role_tasks"] = state["plan"]["role_tasks"]
    if state.get("briefs"):
        semantic["briefs"] = [
            {
                "brief_id": b["brief_id"],
                "map_no": b["map_no"],
                "brief_version": b["brief_version"],
                "status": b["status"],
                "revoked_at": b["revoked_at"],
            }
            for b in state["briefs"]
        ]
    if state.get("result_corrections"):
        semantic["result_corrections"] = state["result_corrections"]

    if state["stage"] == "REPLAY" and state["replay_session_id"] is not None:
        ctx_mode = "REPLAY"
    elif state["stage"] == "REPLAY":
        ctx_mode = "PRE_MATCH"
    elif state["stage"] in ("REVIEW", "COMPLETE"):
        ctx_mode = "POST_MATCH"
    else:
        ctx_mode = "DRAFT_SIMULATION"

    context = {
        "schema_version": "1.0", "workspace_id": state["workspace_id"], "branch_id": state["branch_id"],
        "replay_session_id": state["replay_session_id"], "series_id": state["series_id"],
        "series_context_id": state["series_id"] + "-context", "series_context_version": state["series_context_version"],
        "map_id": state["map_id"], "game_no": state["game_no"],
        "mode": ctx_mode,
        "ruleset_id": rules_for(state).ruleset_id, "patch_id": state["patch_id"] if manual else None,
        "state_id": f"{state['workspace_id']}-state-{state['state_version']}", "state_version": state["state_version"],
        "generation_id": state["generation_id"], "snapshot_hash": state.get("_viewer_snapshot_hash") or digest(semantic),
        "as_of": (state.get("as_of") or state["history_cutoff"]) if manual else game_time(state["game_no"], cursor or 0),
        "cursor_game_ms": cursor,
        "history_cutoff": state["history_cutoff"],
        "availability_basis": "manual_coach_entry" if manual else "synthetic_disclosure_clock",
        "perspective": {"kind": "TEAM", "team_id": staff_team(state)},
        "visibility_scope": "manual-team-visible" if manual else "synthetic-team-visible",
        "plan_id": active["plan_id"] if active else None, "plan_version": active["plan_version"] if active else None,
        "opponent_belief_version": None, "feature_set_version": None, "model_bundle_version": None,
        "dataset_version": None if manual else state.get("fixture_id", DEFAULT_FIXTURE),
        "policy_id": "manual-series-v1" if manual else "local-synthetic-v1", "policy_version": 1,
    }
    reasons = {
        "opponent_belief_version": "NOT_IMPLEMENTED",
        "feature_set_version": "NOT_IMPLEMENTED",
        "model_bundle_version": "MODEL_NOT_VALIDATED",
    }
    if manual:
        reasons["dataset_version"] = "MANUAL_SERIES"
    else:
        reasons["patch_id"] = "SYNTHETIC_NO_PATCH"
    if assessment_view:
        context["patch_id"] = assessment_view["patch_id"]
        reasons.pop("patch_id", None)
        if assessment_view["tendency"]["denominator"] is None:
            reasons["opponent_belief_version"] = "MAP_SIDE_UNRESOLVED"
        else:
            context["opponent_belief_version"] = assessment_view["tendency"]["source_id"]
            del reasons["opponent_belief_version"]
    for field in ("replay_session_id", "cursor_game_ms"):
        if context[field] is None:
            reasons[field] = "NOT_APPLICABLE"
    for field in ("plan_id", "plan_version"):
        if context[field] is None:
            reasons[field] = "NO_ACTIVE_PLAN"
    context["context_missing_reasons"] = reasons
    return DecisionContext.model_validate(context).model_dump(mode="json")


def bump(state: dict) -> None:
    state["state_version"] += 1


def _append_plan_history(state: dict, entry: dict) -> None:
    version = entry.get("plan_version")
    state["plan_history"] = [
        item for item in state["plan_history"] if item.get("plan_version") != version
    ]
    state["plan_history"].append(entry)


def propose_plan(state: dict, change_reason: str) -> None:
    manual = is_manual(state)
    existing_tasks: list[dict] = []
    if state["plan"] is not None:
        existing_tasks = copy.deepcopy(state["plan"].get("role_tasks") or [])
        previous = copy.deepcopy(state["plan"])
        # Opening a review proposal must not supersede the still-approved plan.
        if previous != state.get("prior_active_plan"):
            previous["lifecycle"] = "ARCHIVED" if previous["lifecycle"] == "PROPOSED" else "SUPERSEDED"
            _append_plan_history(state, previous)
        state["plan"] = None
    parent_version = state["last_plan_version"] or None
    state["last_plan_version"] += 1
    if manual:
        manual_meta = state["manual_series"]
        default_assumptions = [
            f"Manual {manual_meta['series_format']} series on patch {manual_meta['patch_id']}. No validated win-rate model is available."
        ]
        default_windows: list[str] = []
    else:
        default_assumptions = ["Synthetic custom rules and fictional fixture only."]
        default_windows = [f"{state['map_id']}-river-window"]
    plan = {
        "schema_version": "1.0", "workspace_id": state["workspace_id"], "branch_id": state["branch_id"],
        "plan_id": state["workspace_id"] + "-plan", "plan_version": state["last_plan_version"],
        "parent_version": parent_version, "lifecycle": "PROPOSED", "author_kind": "SYSTEM",
        "originating_context_ref": context_reference(current_context(state)),
        "series_intent": "Create repeatable objective preparation while preserving options across the series.",
        "map_objectives": ["River access depends on verified team timing, priority, vision and allied setup.", "Reassess immediately when a prerequisite becomes unavailable."],
        "constraints": ["Coach activation is required.", "No validated win-rate or action-value model is available."],
        "assumptions": default_assumptions,
        "scenario_options": ["River preparation requires current team clearance.", "Confirm missing information or defer when prerequisites fail."],
        "timing_window_ids": default_windows, "evidence_ids": [], "change_reason": change_reason,
        "activation": None,
        "role_tasks": existing_tasks,
    }
    plan.update(assessment.authored_plan_fields(state))
    scouting_assumptions, scouting_evidence = assessment.scouting_plan_assumptions(state)
    if scouting_assumptions:
        plan["assumptions"] = [*plan["assumptions"], *scouting_assumptions]
        plan["evidence_ids"] = [*plan["evidence_ids"], *(eid for eid in scouting_evidence if eid not in plan["evidence_ids"])]
    adaptation = state.get("review_adaptation") if state["stage"] == "REVIEW" else state.get("carried_adaptation")
    if adaptation:
        intent = assessment.adaptation_intent(adaptation)
        plan.update(
            series_intent=intent["objective"],
            map_objectives=[intent["objective"]],
            assumptions=[intent["priority"], *plan["assumptions"]],
            scenario_options=[intent["fallback"]],
            timing_window_ids=[],
        )
        plan["constraints"].append("Manual verification required. No automated window covers this objective.")
        for eid in adaptation.get("evidence_ids", ()):
            if eid not in plan["evidence_ids"]:
                plan["evidence_ids"].append(eid)
    state["plan"] = PlanRevision.model_validate(plan).model_dump(mode="json")


def replay_checkpoints(state: dict) -> list[dict]:
    settings = assessment.window_settings(state)
    if not settings or not settings["enabled"]:
        return CHECKPOINTS
    start = settings["earliest_game_ms"]
    if any(point["game_ms"] == start for point in CHECKPOINTS):
        return CHECKPOINTS
    extra = {"game_ms": start, "label": "Selected pick preparation checkpoint"}
    return sorted([*CHECKPOINTS, extra], key=lambda point: point["game_ms"])


def river_clearance(state: dict, cursor: int, earliest: int) -> tuple[str, str, tuple[str, ...]]:
    """Evaluate one disclosed prefix without constructing a new decision context."""
    facts = facts_at({**state, "cursor_game_ms": cursor})
    required = [facts[name]["value"] for name in ("mid_priority", "river_vision")]
    last_start = READY_BY_MS - PREPARATION_MS
    setup_evidence: tuple[str, ...] = ()
    if False in required:
        status = "INVALIDATED"
        reason = "River vision lost." if required[1] is False else "Mid priority lost."
        if cursor > last_start:
            reason += " The start deadline has also passed."
    elif cursor > last_start:
        status, reason = "CLOSED", "Too late to finish preparation by the readiness deadline."
    elif earliest > last_start:
        status, reason = "CLOSED", "The selected pick becomes ready after the last feasible start."
    elif None in required:
        status, reason = "UNKNOWN", "Mid priority and river vision need confirmation."
    elif cursor < earliest:
        status, reason = "NOT_STARTED", "Priority and vision confirmed. Wait for the selected pick’s setup time."
    else:
        from .plan_monitor import allied_setup_evidence

        status, reason, setup_evidence = allied_setup_evidence(state["game_no"], cursor // 1000)
    return status, reason, setup_evidence


def team_clearance(state: dict, cursor: int, earliest: int) -> tuple[str, str, tuple[str, ...]]:
    """Single TEAM gate. Evaluate the exact replay prefix, never an observer clock."""
    status, reason, ids = river_clearance(state, cursor, earliest)
    if status != "OPEN":
        return status, reason, ids
    fit = readiness(state)
    if fit["status"] != "POOL_FITS" or fit["stale"]:
        return "UNKNOWN", fit["reason"] + " " + fit["fallback"], ids
    # A restored receipt is valid only for its original evidence revision. During a
    # seek the preceding row belongs to another cursor or generation.
    if state["stage"] == "REPLAY" and cursor == state["cursor_game_ms"] and state["recommendations"]:
        row = state["recommendations"][-1]
        if (row["map_id"] == state["map_id"] and row["generation_id"] == state["generation_id"]
                and row["created_cursor_game_ms"] == cursor
                and row["record"]["context_ref"] != context_reference(current_context(state))):
            return "UNKNOWN", "Evidence revision changed. Reassess at a fresh replay observation.", ids
    signal = team_timer(state, cursor)
    if not signal:
        return "UNKNOWN", "Required objective timer unavailable to TEAM. Verify manually or use the fallback.", ids
    return status, reason, (*ids, signal["source_id"])


def team_deadline_known(state: dict, cursor: int, status: str) -> bool:
    # Preserve a confirmed past deadline for review. Never infer it from observer telemetry.
    return status != "UNKNOWN" and team_timer(state, min(cursor, READY_BY_MS - PREPARATION_MS)) is not None


def timing_window(state: dict) -> dict | None:
    plan = state["plan"]
    if (not plan or plan["lifecycle"] != "ACTIVE" or not plan["timing_window_ids"]
            or state["cursor_game_ms"] is None):
        return None
    settings = assessment.window_settings(state)
    if settings and not settings["enabled"]:
        return None
    earliest = settings["earliest_game_ms"] if settings else 540000
    cursor = state["cursor_game_ms"]
    last_start = READY_BY_MS - PREPARATION_MS
    status, reason, setup_evidence = team_clearance(state, cursor, earliest)
    if state["stage"] != "REPLAY" and status == "OPEN":
        status, reason = "CLOSED", "The map is no longer in replay."
    deadline_known = team_deadline_known(state, cursor, status)
    conditions = [
        {"condition_id": "objective_timer", "expected": True, "description": "The team has a current objective timer confirmation."},
        {"condition_id": "mid-priority", "expected": True, "description": "Mid priority is known to be available."},
        {"condition_id": "river-vision", "expected": True, "description": "River vision is known to be available."},
        {"condition_id": "river_pit_proximity", "expected": True, "description": "Recent allied river proximity is observed."},
        {"condition_id": "control_ward_purchase_proxy", "expected": True, "description": "Allied ward purchase is observed; placement is not inferred."},
    ]
    return ReplayWindow.model_validate({
        "schema_version": "1.0", "window_id": f"{state['map_id']}-river-window", "plan_id": plan["plan_id"],
        "plan_version": plan["plan_version"], "origin_context_ref": context_reference(current_context(state)),
        "clock_basis": "GAME", "goal": settings["goal"] if settings else "Prepare river access for the objective window.",
        "opening_conditions": conditions, "closing_conditions": [{"condition_id": "river-vision", "expected": False, "description": "River vision is lost."}],
        "prerequisites": conditions, "preparation_lead_time": PREPARATION_MS, "earliest_game_ms": earliest,
        "latest_game_ms": READY_BY_MS if deadline_known else None,
        "latest_start_game_ms": last_start if deadline_known else None, "status_reason": reason,
        "expiry_condition": "The last feasible start passes, a prerequisite fails, or the map ends.",
        "next_check": {"clock_basis": "GAME", "game_ms": min(MAX_GAME_MS, cursor + 1000), "condition": "Recheck on a relevant observation or before preparation."},
        "fallback": settings["fallback"] if settings else plan["scenario_options"][-1],
        "evidence_ids": [event["canonical"]["event_id"] for event in disclosed_events(state)] + list(setup_evidence),
        "status": status,
        "missing_reasons": {} if deadline_known else {"latest_game_ms": "NOT_OBSERVED"},
    }).model_dump(mode="json")


def same_opportunity(previous: dict, current: dict, events: list[dict]) -> bool:
    if previous.get("timer_revision") != current.get("timer_revision"):
        return False
    if any(previous[key] != current[key] for key in ("map_id", "generation_id")):
        return False
    if any(previous["record"][key] != current["record"][key] for key in ("plan_id", "plan_version", "timing_window_ids")):
        return False
    from .plan_monitor import SYNTHETIC_LOSS_SECONDS

    # This fixture's known spatial interruption breaks continuity even if a seek
    # jumped from before the gap to a recovered observation.
    if previous["created_cursor_game_ms"] < SYNTHETIC_LOSS_SECONDS * 1000 <= current["created_cursor_game_ms"]:
        return False
    for event in events:
        if previous["created_cursor_game_ms"] < event["available_game_ms"] <= current["created_cursor_game_ms"]:
            record = event["canonical"]
            if (record["event_type"] == "CONDITION_OBSERVED" and record["payload"]["condition_id"] in ("mid-priority", "river-vision")
                    and record["payload"]["value"] is not True):
                return False
    return True


def inherit_opportunity(item: dict, previous: dict, response_ids: dict) -> None:
    item["opportunity_id"] = previous.get("opportunity_id") or previous["record"]["recommendation_id"]
    if item["coach_response"] == "PENDING":
        item["coach_response"] = previous["coach_response"]
        item["inherited_response_id"] = response_ids.get(previous["record"]["recommendation_id"]) or previous.get("inherited_response_id")


def restore_open_replay(state: dict) -> dict:
    # Older workspaces stored a new pending row at every seek. Reconnect the working view
    # only. PostgreSQL retains each command receipt, observation and confirmed review.
    rows = state["recommendations"]
    if state["stage"] != "REPLAY" or not rows or "opportunity_id" in rows[-1]:
        return state
    events, ids = disclosed_events(state), latest_response_ids(state)
    previous = None
    for row in rows:
        if row["map_id"] != state["map_id"] or row["generation_id"] != state["generation_id"]:
            continue
        row["opportunity_id"] = None
        if row["record"]["kind"] != "ACTION_OPTION":
            previous = None
            continue
        row["opportunity_id"] = row["record"]["recommendation_id"]
        if previous and same_opportunity(previous, row, events):
            inherit_opportunity(row, previous, ids)
        previous = row
    return state


def refresh_advice(state: dict) -> None:
    window = timing_window(state)
    can_act = window is not None and window["status"] == "OPEN"
    previous = next((row for row in reversed(state["recommendations"]) if row["record"]["lifecycle"] == "ACTIVE"), None)
    if previous:
        old = previous["record"]
        if old["kind"] == "ACTION_OPTION" and not can_act:
            old["lifecycle"] = "REVOKED"
            old["withdrawal_reason"] = window["status_reason"] if window else "The plan no longer schedules this option."
        else:
            old["lifecycle"] = "SUPERSEDED"
            old["withdrawal_reason"] = "A new admitted context superseded this record."
        old["revision"] += 1
    if state["stage"] != "REPLAY":
        return
    context_ref = context_reference(current_context(state))
    plan = state["plan"]
    events = disclosed_events(state)
    event_ids = window["evidence_ids"] if window else [event["canonical"]["event_id"] for event in events]
    identifier = f"{state['workspace_id']}-advice-{state['state_version']}"
    if can_act:
        kind = "ACTION_OPTION"
        goal = window["goal"]
        action_text = ("Prepare river access while mid priority and river vision hold. "
                       f"Coach priority: {goal}" if state.get("assessment") else
                       "Use the active plan's river preparation option; reassess if vision or priority changes.")
        codes = []
        candidates = [{"action_id": identifier + "-option", "label": "Prepare river access", "description": action_text,
            "action_basis": "PLAN_DERIVED", "prerequisites": window["prerequisites"], "evidence_ids": event_ids,
            "model_result_ids": [], "rule_id": None, "admission": "ADMITTED", "admission_reason_codes": []}]
    else:
        kind = "CHECK"
        missing = any(facts_at(state)[name]["value"] is None for name in ("mid_priority", "river_vision"))
        goal = "Confirm the plan's prerequisites." if missing else "Reassess the closed preparation window."
        action_text = "Mid priority and river vision need confirmation; no movement option is admitted." if missing else "The prior preparation option is unavailable. The coach may defer or revise the plan."
        codes = ["MISSING_FIELDS"] if missing else ["NO_FEASIBLE_ACTION"]
        if window and window["status"] == "UNKNOWN":
            goal = "Confirm the plan's prerequisites."
            action_text = window["status_reason"]
            codes = ["MISSING_FIELDS"]
        if window and window["status"] == "NOT_STARTED":
            goal = "Wait for the selected pick's preparation window."
            action_text = "Priority and vision are present. The selected setup time has not arrived."
        if window is None:
            goal = plan["series_intent"]
            action_text = f"Manual verification required: {goal} No automatic action window is scheduled."
            codes = ["NO_FEASIBLE_ACTION"]
        candidates = []
    record = Recommendation.model_validate({
        "schema_version": "1.0", "recommendation_id": identifier, "revision": 1, "context_ref": context_ref,
        "plan_id": plan["plan_id"], "plan_version": plan["plan_version"], "kind": kind, "goal": goal,
        "candidate_actions": candidates, "prerequisites": window["prerequisites"] if window else [],
        "timing_window_ids": [window["window_id"]] if window else [], "evidence_ids": event_ids, "model_result_ids": [],
        "uncertainty_summary": "No trained model or measured improvement supports this option.",
        "alternatives": [window["fallback"]] if window else plan["scenario_options"],
        "limitations": ["Synthetic fixture only.", "Coach acceptance does not establish execution."],
        "lifecycle": "ACTIVE", "validity": {"clock_basis": "CONTEXT", "valid_until": None,
            "condition": "Only while the admitted context and prerequisites remain current.",
            "state_dependency_ids": [p["condition_id"] for p in window["prerequisites"]] + ["game-clock", "active-plan"] if window else ["active-plan"], "model_use_gate": "NOT_USED"},
        "supersedes_id": None, "withdrawal_reason": None,
    }).model_dump(mode="json")
    item = {"record": record, "opportunity_id": identifier if can_act else None,
            "map_id": state["map_id"], "generation_id": state["generation_id"],
            "created_cursor_game_ms": state["cursor_game_ms"], "action_text": action_text,
            "reason_codes": codes, "coach_response": "PENDING", "execution_status": "UNKNOWN",
            "earliest_game_ms": window["earliest_game_ms"] if window else None,
            "latest_game_ms": window["latest_game_ms"] if window else None}
    if can_act:
        item["timer_revision"] = digest(team_timer(state, state["cursor_game_ms"]))
    if can_act and previous and previous["record"]["kind"] == "ACTION_OPTION":
        if same_opportunity(previous, item, events):
            inherit_opportunity(item, previous, latest_response_ids(state))
        else:
            previous["record"]["lifecycle"] = "REVOKED"
            previous["record"]["withdrawal_reason"] = "The prior opportunity ended before this observation."
    state["recommendations"].append(item)


def model_abstention(state: dict) -> dict:
    result = ModelResult.model_validate({
        "schema_version": "1.0", "result_id": f"{state['workspace_id']}-model-{state['state_version']}",
        "request_id": f"{state['workspace_id']}-evaluation-{state['state_version']}", "synthetic": not is_manual(state),
        "model_id": "M04", "model_version": "unvalidated", "context_ref": context_reference(current_context(state)),
        "status": "NO_RECOMMENDATION", "target": "map_win", "target_definition_id": "map-win-proposed-v1",
        "estimate_kind": "PROBABILITY", "estimate": None, "uncertainty": None,
        "support": {"unit": "series", "n": None, "effective_n": None, "cutoff": None, "coverage": None, "support_groups": [],
                    "missing_reasons": {name: "NOT_EVALUATED" for name in ("n", "effective_n", "cutoff", "coverage")}},
        "evidence_ids": [], "evidence_class": None, "assumptions": [], "reason_codes": ["MODEL_NOT_VALIDATED"],
        "validity": {"clock_basis": "CONTEXT", "valid_until": None, "condition": "NOT_ADMITTED", "state_dependency_ids": [], "model_use_gate": "NOT_ADMITTED"},
    }).model_dump(mode="json")
    return {**result, "message": "Win probability is unavailable. No model has passed validation for this context."}


def latest_response_ids(state: dict) -> dict[str, str]:
    # Append order is the decision history, including in previously stored workspaces.
    return {row["recommendation_id"]: row["response_id"] for row in state["coach_responses"]}


def outcome_preview(state: dict) -> dict | None:
    if state["stage"] != "REPLAY":
        return None
    for event in disclosed_events(state):
        record = event["canonical"]
        if record["event_type"] == "MAP_ENDED":
            winner = record["payload"]["winner_team_id"]
            scores = state["scores"]
            return {"game_no": state["game_no"], "winner_team_id": winner, "event_id": record["event_id"],
                    "available_game_ms": event["available_game_ms"], "current_scores": scores.copy(),
                    "projected_scores": {**scores, winner: scores[winner] + 1}}
    return None


def snapshot(state: dict) -> dict:
    context = current_context(state)
    rules = rules_for(state)
    actions = state["draft"]["actions"]
    order = draft_order_for(state)
    next_step = order[len(actions)] if order and len(actions) < len(order) else None
    picks, bans = picks_and_bans(state)
    replay = None
    if state["replay_session_id"] is not None:
        checkpoints = replay_checkpoints(state)
        at_end = state["cursor_game_ms"] >= MAX_GAME_MS or not any(
            item["game_ms"] > state["cursor_game_ms"] for item in checkpoints
        )
        replay = {"session_id": state["replay_session_id"], "cursor_game_ms": state["cursor_game_ms"], "max_game_ms": MAX_GAME_MS,
            "at_end": at_end, "checkpoints": checkpoints, "revealed_events": [{"event_id": e["canonical"]["event_id"], "game_ms": e["canonical"]["game_ms"], "available_game_ms": e["available_game_ms"], "label": e["label"]} for e in disclosed_events(state)],
            "facts": facts_at(state), "outcome_available": disclosed_outcome(state) is not None, "outcome_preview": outcome_preview(state)}
    window = timing_window(state)
    response_ids = latest_response_ids(state)
    observed = observed_opportunities(state["recommendations"])
    recommendations = []
    for item in state["recommendations"]:
        if (item["map_id"] != state["map_id"] or item["generation_id"] != state["generation_id"]
                or state["cursor_game_ms"] is None or item["created_cursor_game_ms"] > state["cursor_game_ms"]):
            continue
        record = item["record"]
        # An old persisted active option may predate the feasibility rule. Keep its receipt immutable.
        if record["kind"] == "ACTION_OPTION" and record["lifecycle"] == "ACTIVE" and (not window or window["status"] != "OPEN"):
            record = {**record, "lifecycle": "REVOKED", "withdrawal_reason": window["status_reason"] if window else "No scheduled window."}
        recommendations.append({"created_cursor_game_ms": item["created_cursor_game_ms"],
            "opportunity_id": item.get("opportunity_id"), "recommendation_id": record["recommendation_id"], "revision": record["revision"],
            "kind": record["kind"], "goal": record["goal"], "lifecycle": record["lifecycle"],
            "action_basis": record["candidate_actions"][0]["action_basis"] if record["candidate_actions"] else None,
            "action_text": item["action_text"], "reason_codes": item["reason_codes"], "withdrawal_reason": record["withdrawal_reason"],
            "latest_response_id": response_ids.get(record["recommendation_id"]) or item.get("inherited_response_id"),
            "coach_response": item["coach_response"],
            "execution_status": "COACH_OBSERVED" if item.get("opportunity_id") in observed else "UNKNOWN",
            "context_ref": record["context_ref"],
            "earliest_game_ms": item["earliest_game_ms"], "latest_game_ms": item["latest_game_ms"], "record": record})
    reachable = [] if max(state["scores"].values()) >= rules.wins_required else list(
        range(len(state["completed_maps"]) + 1, rules.max_games + 1))
    review = state["review"]
    if review is not None and "next_pool" not in review:
        review = {**review, "next_pool": next_pool_after_review(state)}
    manual = is_manual(state)
    fixture_id = state.get("fixture_id", DEFAULT_FIXTURE)
    active_series_plan = state["plan"] if state["plan"] and state["plan"]["lifecycle"] == "ACTIVE" else state.get("prior_active_plan")
    champion_pool = pool(state)
    teams = teams_for(state)
    series_label = (
        f"{teams[0]['name']} vs {teams[1]['name']} · {state['manual_series']['series_format']}"
        if manual
        else (FIXTURE["label"] if fixture_id == DEFAULT_FIXTURE else f"Fictional best of {rules.max_games}")
    )
    current_map_notes = [n for n in state.get("map_notes") or [] if n["map_no"] == state["game_no"]]
    carried_notes = list(state.get("carried_notes") or [])
    briefs_view = brief_service.brief_snapshots(state)
    active_brief = brief_service.active_brief_for_map(state, state["game_no"])
    value = {"schema_version": "1.0", "workspace_id": state["workspace_id"], "synthetic": not manual, "stage": state["stage"],
        "staff_action_history": state.get("staff_action_history", []),
        "roster": roster_view(state, champion_pool, picks),
        "context": context, "context_ref": context_reference(context),
        "series": {"origin": state.get("origin", "SYNTHETIC"), "series_id": state["series_id"], "fixture_id": fixture_id,
            "backup": state.get("series_backup"), "reset_from": state.get("reset_from"),
            **({"practice_source_id": state["practice_source_id"]} if state.get("practice_source_id") else {}),
            "label": series_label,
            "game_no": state["game_no"], "wins_required": rules.wins_required, "max_games": rules.max_games,
            "reachable_games": reachable,
            "teams": [{**team, "score": state["scores"][team["team_id"]]} for team in teams],
            "completed_maps": [
                {
                    **(item if "selection" in item else {**item, "selection": map_selection({**state, "game_no": item["game_no"]})}),
                    "corrections": list(item.get("corrections") or []),
                }
                for item in state["completed_maps"]
            ],
            "result_corrections": list(state.get("result_corrections") or [])},
        "ruleset": {"ruleset_id": rules.ruleset_id, "label": rules.label, "provenance": rules.provenance, "history_pick_restriction": "BOTH_TEAMS", "history_ban_restriction": "NONE"},
        "draft": {**state["draft"], "selection": map_selection(state), "complete": order is not None and len(actions) == len(order),
            "next_action": {"kind": next_step.kind, "acting_team_id": next_step.team_id} if next_step else None,
            "pool": champion_pool, "picks": picks, "bans": bans},
        "series_projection": series_projection.project_series(state, state.get("assessment")),
        "later_map_meta": series_projection.later_map_meta(state, state.get("assessment")),
        "assessment": assessment_view(state), "readiness": readiness(state),
        "attached_scouting_findings": state.get("attached_scouting_findings", []),
        "revision_comparison": state.get("revision_comparison"),
        "review_adaptation": state.get("review_adaptation"),
        "carried_adaptation": state.get("carried_adaptation"),
        "active_series_plan": active_series_plan,
        "map_notes": current_map_notes,
        "carried_notes": carried_notes,
        "briefs": briefs_view,
        "active_brief": active_brief,
        "plan": {
            **state["plan"],
            "title": (
                f"Map {state['game_no'] + 1} · review adaptation"
                if state["stage"] == "REVIEW" and state.get("review_adaptation")
                else f"Map {state['game_no']} · objective preparation"
            ),
        } if state["plan"] else None,
        "replay": replay, "recommendations": recommendations, "timing_window": window,
        "model_result": model_abstention(state), "review": review,
        "notice": (
            "Manual series workspace · coach-authored teams, draft, notes and briefs · no validated predictions."
            if manual
            else "Synthetic rehearsal · fictional teams, champions and events · custom rules · no validated predictions."
        ),
    }
    return WorkspaceSnapshot.model_validate(value).model_dump(mode="json")


def require_resource(actual: str | None, target: str) -> None:
    if actual != target:
        raise DomainError("NOT_FOUND", "The requested object is not part of this workspace.", 404)


def require_draft_order(state: dict):
    order = draft_order_for(state)
    if order is None:
        raise DomainError("DRAFT_PRIORITY_UNRESOLVED", "The draft priority assignment is missing.",
                          recovery_hint="Inspect the synthetic selection record or choose a profile with confirmed priority.")
    return order


def apply_draft_turn(state: dict, target: str, body: dict) -> str:
    """Validate and advance a turn, also used by hypothetical continuations without receipts."""
    draft = state["draft"]
    require_resource(draft["draft_id"], target)
    if body["expected_draft_version"] != draft["draft_version"]:
        raise DomainError("VERSION_CONFLICT", "The draft version changed.", 409)
    order = require_draft_order(state)
    if state["stage"] != "DRAFT" or draft["locked"] or len(draft["actions"]) >= len(order):
        raise DomainError("ILLEGAL_ACTION", "This draft no longer accepts picks or bans.")
    action = body["action"]
    expected = order[len(draft["actions"])]
    if action["kind"] != expected.kind or action["acting_team_id"] != expected.team_id:
        raise DomainError("ILLEGAL_ACTION", "Action kind or acting team does not match the current draft step.")
    champion = next((item for item in pool(state) if item["champion_id"] == action["champion_id"]), None)
    if champion is None or not champion["available"]:
        reason = ", ".join(champion["reasons"]) if champion else "UNKNOWN_CHAMPION"
        raise DomainError("ILLEGAL_ACTION", f"Champion is unavailable: {reason}.")
    compared = state.get("assessment")
    if compared and not compared.get("manual_draft") and compared["selected_branch_id"] is None:
        compared["manual_draft"] = True
        compared["assessment_stale"] = True
    draft["actions"].append({**action, "action_id": f"{draft['draft_id']}-action-{draft['draft_version'] + 1}"})
    draft["draft_version"] += 1
    bump(state)
    return champion["name"]


def draft_action(state: dict, target: str, body: dict, *, actor_id: str = ACTOR_ID) -> None:
    name = apply_draft_turn(state, target, body)
    draft = state["draft"]
    action = draft["actions"][-1]
    side = "Home" if action["acting_team_id"] == team_ids_for(state)[0] else "Away"
    record_staff_action(state, body, actor_id, "DRAFT_ACTION", draft["draft_version"],
                        f"Confirmed {side} {action['kind']} {name} (Turn {len(draft['actions'])})",
                        action_id=action["action_id"])


def seed_cloud9_practice(state: dict, actor_id: str) -> dict:
    """Replay an explicitly requested fictional first map, without activating any plan."""
    home, away = team_ids_for(state)
    if ((home, away) != ("team-cloud9", "team-flyquest") or state["staff_team_id"] != home
            or state["manual_series"]["series_format"] != "BO5"):
        raise DomainError("ILLEGAL_ACTION", "The practice scenario requires Cloud9 vs FlyQuest BO5.")
    state["fixture_id"] = "practice-cloud9-g2"
    draft = state["draft"]
    script = (
        "Rumble", "Azir", "Caitlyn", "Nocturne", "Aurora", "Vi",
        "Orianna", "Ezreal", "Karma", "Jinx", "Braum", "Taliyah",
        "Jax", "Sejuani", "Gwen", "Viego",
        "Maokai", "Gnar", "JarvanIV", "KSante",
    )
    for step, champion in zip(require_draft_order(state), script, strict=True):
        draft_action(state, draft["draft_id"], {
            "expected_draft_version": draft["draft_version"],
            "action": {"kind": step.kind, "acting_team_id": step.team_id, "champion_id": champion},
        }, actor_id=actor_id)
    lock_draft(state, draft["draft_id"], {"expected_draft_version": draft["draft_version"]}, actor_id=actor_id)
    ws = state["workspace_id"]
    upsert_map_note(state, f"{ws}:1", {
        "source": "MANUAL", "carry_to_next": True, "game_ms": 320_000,
        "text": "Practice · Bot could not move. Check mid and bot priority before entering river.",
    }, actor_id=actor_id)
    record_map_result(state, f"{ws}:1", {"winner_team_id": away}, actor_id=actor_id)
    opener = snapshot(state)
    next_map(state, ws, {"blue_team_id": away, "first_pick_team_id": away}, actor_id=actor_id)
    return opener


def fill_practice(state: dict, target: str, body: dict, *, actor_id: str = ACTOR_ID, scouting=None) -> dict:
    """Apply the same deterministic continuation to a private preview or a locked transaction."""
    draft = state["draft"]
    require_resource(draft["draft_id"], target)
    if body["expected_draft_version"] != draft["draft_version"]:
        raise DomainError("VERSION_CONFLICT", "Refresh the practice preview.", 409)
    order = require_draft_order(state)
    if not is_manual(state) or draft["locked"] or len(draft["actions"]) >= len(order):
        raise DomainError("ILLEGAL_ACTION", "Select an unfinished manual draft.")
    from .draft_simulation import archive_pools, continuation

    turns, assignments = continuation(state, pools=archive_pools(state, scouting))
    preview_hash = digest([draft["draft_version"], turns, assignments])
    if body.get("preview_hash") and body["preview_hash"] != preview_hash:
        raise DomainError("STALE_CONTEXT", "The practice scenario changed. Preview the draft again.", 409)
    for i in range(len(draft["actions"]), len(order)):
        step = order[i]
        apply_draft_turn(state, target, {
            "expected_draft_version": draft["draft_version"],
            "action": {"kind": step.kind, "acting_team_id": step.team_id, "champion_id": turns[i]},
        })
    return {"assignments": assignments, "preview_hash": preview_hash}


def detach_practice(state: dict, workspace_id: str) -> None:
    """Keep the position and staff notes, never carry approvals or publication into a rehearsal."""
    for key in ("series_backup", "reset_from", "reset_at"):
        state.pop(key, None)
    state.update(
        practice_source_id=state["workspace_id"],
        workspace_id=workspace_id,
        branch_id=f"{workspace_id}-practice",
        series_id=f"{workspace_id}-series",
        map_id=f"{workspace_id}-map-{state['game_no']}",
        generation_id="gen-" + uuid4().hex,
        plan=None, plan_history=[], last_plan_version=0,
        briefs=[], brief_bundles={}, recommendations=[], coach_responses=[], staff_action_history=[],
    )
    state["draft"]["draft_id"] = new_draft(workspace_id, state["game_no"])["draft_id"]
    for key in ("prior_active_plan", "assessment", "revision_comparison", "carried_adaptation",
                "review_adaptation", "attached_scouting_findings"):
        state.pop(key, None)


def _reverse_turn(state: dict, body: dict, actor_id: str) -> None:
    draft = state["draft"]
    turn = len(draft["actions"])
    action = draft["actions"].pop()
    record_staff_action(state, body, actor_id, "DRAFT_CORRECTION", draft["draft_version"],
                        f"Corrected Turn {turn} · reversed {action['champion_id']} {action['kind'].lower()}",
                        decision="CORRECTED", parent=action["action_id"])


def undo_draft_action(state: dict, target: str, body: dict, *, actor_id: str = ACTOR_ID) -> None:
    """Correct the last manual turn. The decision ledger retains the original snapshot."""
    draft = state["draft"]
    require_resource(draft["draft_id"], target)
    if body["expected_draft_version"] != draft["draft_version"]:
        raise DomainError("VERSION_CONFLICT", "The draft version changed.", 409)
    if (state.get("origin") != "MANUAL" or state["stage"] != "DRAFT"
            or draft["locked"] or not draft["actions"]):
        raise DomainError("ILLEGAL_ACTION", "Only an unlocked manual turn can be corrected.")
    draft["draft_version"] += 1
    _reverse_turn(state, body, actor_id)
    bump(state)


def reset_draft_actions(state: dict, target: str, body: dict, *, actor_id: str = ACTOR_ID) -> None:
    """Clear all turns on the current map. The decision ledger retains the original snapshot."""
    draft = state["draft"]
    require_resource(draft["draft_id"], target)
    if body["expected_draft_version"] != draft["draft_version"]:
        raise DomainError("VERSION_CONFLICT", "The draft version changed.", 409)
    if (state.get("origin") != "MANUAL" or state["stage"] != "DRAFT"
            or draft["locked"] or not draft["actions"]):
        raise DomainError("ILLEGAL_ACTION", "Only an unlocked manual draft with turns can be reset.", 400)
    draft["draft_version"] += 1
    while draft["actions"]:
        _reverse_turn(state, body, actor_id)
    bump(state)


def lock_draft(state: dict, target: str, body: dict, *, actor_id: str = ACTOR_ID) -> None:
    draft = state["draft"]
    require_resource(draft["draft_id"], target)
    if body["expected_draft_version"] != draft["draft_version"]:
        raise DomainError("VERSION_CONFLICT", "The draft version changed.", 409)
    order = require_draft_order(state)
    if state["stage"] != "DRAFT" or draft["locked"] or len(draft["actions"]) != len(order):
        raise DomainError("ILLEGAL_ACTION", "Lock requires one complete, unlocked draft.")
    picks, _ = picks_and_bans(state)
    if any(len(values) != 5 for values in picks.values()):
        raise DomainError("ILLEGAL_ACTION", "Both teams must have five unique picks.")
    draft["locked"] = True
    draft["draft_version"] += 1
    state["stage"] = "PLAN"
    bump(state)
    propose_plan(state, "Draft locked; the coach must activate the proposed map plan." if state["game_no"] == 1 else "Previous map review and reduced champion pool informed this next-map proposal; the new draft is now locked.")


def activate_plan(state: dict, target: str, body: dict, *, actor_id: str = ACTOR_ID) -> None:
    plan = state["plan"]
    require_resource(plan["plan_id"] if plan else None, target)
    review_adaptation = state.get("review_adaptation")
    is_review_activation = (
        state["stage"] == "REVIEW"
        and review_adaptation is not None
        and plan is not None
        and plan["lifecycle"] == "PROPOSED"
    )
    is_plan_activation = (
        state["stage"] == "PLAN"
        and state["draft"]["locked"]
        and plan is not None
        and plan["lifecycle"] == "PROPOSED"
    )
    if not (is_plan_activation or is_review_activation):
        raise DomainError("ILLEGAL_ACTION", "Only a proposed plan for a locked draft or a proposed review adaptation can be activated.")
    if body["expected_plan_version"] != plan["plan_version"] or body["selected_revision"] != plan["plan_version"]:
        raise DomainError("VERSION_CONFLICT", "The selected plan revision changed.", 409)
    origin = plan["originating_context_ref"]["context_hash"]
    if body["originating_context_hash"] != origin or origin != context_reference(current_context(state))["context_hash"]:
        raise DomainError("STALE_CONTEXT", "The plan was proposed under another context.", 409)
    edits = body.get("edits")
    if edits and (not is_plan_activation or body.get("record_only")):
        raise DomainError("ILLEGAL_ACTION", "Plan edits require coach activation of a locked draft.")
    if is_plan_activation:
        fit = readiness(state)
        if body.get("record_only"):
            # The factual draft can reach the result without a coach approval.
            _start_replay(state)
            return
        if fit["stale"]:
            raise DomainError("STALE_CONTEXT", fit["reason"], 409, fit["fallback"])
        if fit["status"] == "POOL_CONFLICT":
            raise DomainError("ILLEGAL_ACTION", fit["reason"], recovery_hint=fit["fallback"])
    elif body.get("record_only"):
        raise DomainError("ILLEGAL_ACTION", "Only a locked draft can be recorded without approval.")
    if edits:
        # Keep the originally displayed proposal and its evidence immutable.
        _append_plan_history(state, {**plan, "lifecycle": "ARCHIVED"})
        state["last_plan_version"] += 1
        plan = state["plan"] = {
            **plan, "author_kind": "HUMAN", "parent_version": plan["plan_version"],
            "plan_version": state["last_plan_version"], "series_intent": edits["series_intent"],
            "map_objectives": [edits["win_condition"], *edits["map_objectives"]],
            "scenario_options": [edits["fallback_plan"]],
            "change_reason": "Coach edited the map plan at activation.",
            # Free text cannot inherit a validated timing predicate from a different intent.
            "timing_window_ids": [],
            "constraints": [*plan["constraints"], "Verify the revised objectives manually."],
        }
    previous = state.pop("prior_active_plan", None)
    if previous is not None:
        _append_plan_history(state, {**previous, "lifecycle": "SUPERSEDED"})
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    plan["lifecycle"] = "ACTIVE"
    plan["activation"] = {"actor_id": actor_id, "activated_at": now, "context_hash": origin}
    PlanRevision.model_validate(plan)
    record_staff_action(state, body, actor_id, "PLAN_ACTIVATION", plan["plan_version"],
                        f"Activated {'review adaptation' if is_review_activation else 'Plan'} v{plan['plan_version']}",
                        map_no=state["game_no"] + int(is_review_activation))
    if is_review_activation:
        from .plan_monitor_models import ReviewAdaptationView

        updated = {
            **review_adaptation,
            "status": "ACTIVATED",
            "activated_by_actor_id": actor_id,
            "activated_at": now,
        }
        approved = ReviewAdaptationView.model_validate(updated).model_dump(mode="json")
        state["review_adaptation"] = approved
        state["approved_review_adaptation"] = copy.deepcopy(approved)
        assessment.apply_approved_revision(state, approved)
        bump(state)
        return
    _start_replay(state)


def _start_replay(state: dict) -> None:
    if is_manual(state):
        state["replay_session_id"] = None
        state["cursor_game_ms"] = None
        state["stage"] = "REPLAY"
        bump(state)
        return
    state["replay_session_id"] = f"{state['workspace_id']}-replay-{state['game_no']}"
    state["cursor_game_ms"] = 0
    state["stage"] = "REPLAY"
    bump(state)
    refresh_advice(state)


def replay_command(state: dict, target: str, body: dict, *, actor_id: str = ACTOR_ID) -> None:
    require_resource(state["replay_session_id"], target)
    if state["stage"] != "REPLAY":
        raise DomainError("ILLEGAL_ACTION", "Replay commands are available only before map review.")
    old = state["cursor_game_ms"]
    command = body["command"]
    checkpoints = replay_checkpoints(state)
    if command == "reset":
        cursor = 0
    elif command == "seek":
        cursor = body["cursor_game_ms"]
    elif command == "prev":
        cursor = max((item["game_ms"] for item in checkpoints if item["game_ms"] < old), default=0)
    else:
        cursor = next((item["game_ms"] for item in checkpoints if item["game_ms"] > old), old)
    if cursor < 0 or cursor > MAX_GAME_MS:
        raise DomainError("INVALID_CURSOR", "The cursor is outside this fixture map.")
    if command == "reset" or cursor < old:
        state["generation_id"] = "gen-" + uuid4().hex
    if cursor == old and command != "reset":
        return
    state["cursor_game_ms"] = cursor
    bump(state)
    refresh_advice(state)


def coach_response(state: dict, target: str, body: dict, *, actor_id: str = ACTOR_ID) -> None:
    item = next((item for item in state["recommendations"] if item["record"]["recommendation_id"] == target), None)
    if item is None:
        raise DomainError("NOT_FOUND", "Recommendation is not part of this workspace.", 404)
    record = item["record"]
    plan = state.get("plan") or {}
    if (record["lifecycle"] != "ACTIVE" or item["map_id"] != state["map_id"]
            or item["generation_id"] != state["generation_id"]
            or record["plan_version"] != plan.get("plan_version") or record["plan_id"] != plan.get("plan_id")
            or record["context_ref"] != context_reference(current_context(state))):
        raise DomainError("STALE_CONTEXT", "This recommendation is no longer current.", 409)
    if body["response"] == "ACCEPTED" and record["kind"] != "ACTION_OPTION":
        raise DomainError("ILLEGAL_ACTION", "An information check is not an executable action option.")
    if body["response"] == "ACCEPTED":
        window = timing_window(state)
        if not window or window["status"] != "OPEN" or record["timing_window_ids"] != [window["window_id"]]:
            raise DomainError("ILLEGAL_ACTION", window["status_reason"] if window else "No scheduled window.")
    if (latest_response_ids(state).get(target) or item.get("inherited_response_id")) != body.get("expected_response_id"):
        raise DomainError("VERSION_CONFLICT", "The coach response changed. Refresh and review the current decision.", 409)
    item["coach_response"] = body["response"]
    state["coach_responses"].append({"response_id": "response-" + uuid4().hex, "recommendation_id": target,
        "revision": record["revision"], "response": body["response"], "actor_id": actor_id,
        "responded_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "context_ref": record["context_ref"], "observed_execution": None})


def observed_opportunities(records: list[dict]) -> set[str]:
    return {item["opportunity_id"] for item in records if item.get("execution_observation")}


def observe_execution(state: dict, target: str, body: dict, *, actor_id: str = ACTOR_ID) -> None:
    """A manual observation is independent of accepting an option or disclosing a result."""
    item = next((row for row in state["recommendations"] if row["record"]["recommendation_id"] == target), None)
    if item is None:
        raise DomainError("NOT_FOUND", "Recommendation is not part of this workspace.", 404)
    record = item["record"]
    response_id = latest_response_ids(state).get(target) or item.get("inherited_response_id")
    if (state["stage"] != "REPLAY" or state["cursor_game_ms"] != body["game_ms"]
            or record["lifecycle"] != "ACTIVE" or item["map_id"] != state["map_id"]
            or item["generation_id"] != state["generation_id"] or record["context_ref"] != body["context_ref"]
            or response_id != body["expected_response_id"]):
        raise DomainError("STALE_CONTEXT", "Refresh the replay and review the current option.", 409)
    if (record["kind"] != "ACTION_OPTION" or item["coach_response"] != "ACCEPTED"
            or not any(action["action_id"] == body["observed_action_id"] for action in record["candidate_actions"])):
        raise DomainError("ILLEGAL_ACTION", "Select the accepted action you observed.")
    window = timing_window(state)
    if not window or window["status"] != "OPEN" or record["timing_window_ids"] != [window["window_id"]]:
        raise DomainError("STALE_CONTEXT", "This replay option is no longer current.", 409)
    if item["opportunity_id"] in observed_opportunities(state["recommendations"]):
        raise DomainError("VERSION_CONFLICT", "This opportunity already has an observation.", 409)
    item["execution_observation"] = {
        "action_id": body["observed_action_id"], "source": body["source"], "game_ms": body["game_ms"],
        "response_id": response_id, "actor_id": actor_id, "correspondence": "EXACT",
    }
    item["execution_status"] = "COACH_OBSERVED"
    seconds = body["game_ms"] // 1000
    record_staff_action(state, body, actor_id, "EXECUTION_OBSERVED", state["state_version"],
                        f"Coach observed the accepted action at {seconds // 60:02}:{seconds % 60:02} in replay",
                        decision="OBSERVED", parent=target)


def _record_result_receipt(state: dict, body: dict, actor_id: str, winner: str, map_no: int, *, correction=False) -> None:
    result_id = f"{state['workspace_id']}-result-{map_no}"
    side = "Home" if winner == team_ids_for(state)[0] else "Away"
    record_staff_action(state, body, actor_id, "RESULT_CORRECTED" if correction else "RESULT_RECORDED",
                        state["state_version"], f"{'Corrected' if correction else 'Recorded'} Map {map_no} result · {side} won",
                        map_no=map_no, decision="CORRECTED" if correction else "CONFIRMED",
                        action_id=None if correction else result_id, parent=result_id if correction else None)


def review_map(state: dict, target: str, body: dict, *, actor_id: str = ACTOR_ID) -> None:
    require_resource(state["map_id"], target)
    winner = disclosed_outcome(state)
    if state["stage"] != "REPLAY" or winner is None:
        raise DomainError("ILLEGAL_ACTION", "Review requires the disclosed map completion; no outcome is inferred.")
    picks, bans = picks_and_bans(state)
    state["completed_maps"].append({"map_id": state["map_id"], "game_no": state["game_no"], "winner_team_id": winner,
        "picks": copy.deepcopy(picks), "bans": list(bans), "selection": map_selection(state).model_dump(exclude_defaults=True),
        "confirmed_at": game_time(state["game_no"], state["cursor_game_ms"])})
    state["scores"][winner] += 1
    state["series_context_version"] += 1
    state["history_cutoff"] = game_time(state["game_no"], state["cursor_game_ms"])
    map_records = [item for item in state["recommendations"] if item["map_id"] == state["map_id"] and item["generation_id"] == state["generation_id"]]
    action_records = [item for item in map_records if item["record"]["kind"] == "ACTION_OPTION"]
    responses = {item.get("opportunity_id") or item["record"]["recommendation_id"]: item["coach_response"] for item in action_records}
    accepted = sum(response == "ACCEPTED" for response in responses.values())
    revoked_records = [item for item in action_records if item["record"]["lifecycle"] == "REVOKED"]
    lessons = [
        f"In this replay generation, the decision ledger contains {len(action_records)} admitted preparation option record(s) and {len(revoked_records)} revoked option record(s) for this map. Earlier generations remain separate audit history.",
        "Retrospective fixture observation: priority and vision were disclosed at 09:00, and vision loss was disclosed at 11:00. This does not establish that the coach acted.",
        "Confirmed picks reduce the next map's pool under this custom global Fearless profile; bans do not carry over.",
    ]
    if not action_records:
        lessons.insert(1, "No preparation option was evaluated during its open window in this replay session; hindsight must not be recorded as prior advice.")
    state["review"] = {"map_id": state["map_id"], "game_no": state["game_no"], "winner_team_id": winner,
        "summary": "The fictional map result is confirmed. Review records decision handling, not causal coaching effectiveness.",
        "accepted_options": accepted, "observed_executions": len(observed_opportunities(action_records)) or None,
        "lessons": lessons, "next_pool": next_pool_after_review(state)}
    state["stage"] = "COMPLETE" if state["scores"][winner] >= rules_for(state).wins_required else "REVIEW"
    # Later review proposals belong to the next map, never to the completed map's monitor.
    state["reviewed_plan"] = copy.deepcopy(state["plan"])
    state["revision_comparison"] = assessment.prepare_revision(state)
    bump(state)
    _record_result_receipt(state, body, actor_id, winner, state["game_no"])
    refresh_advice(state)


def review_adapt(state: dict, target: str, body: dict, *, actor_id: str = ACTOR_ID) -> None:
    require_resource(state["workspace_id"], target)
    if (state["stage"] != "REVIEW"
            or not any(item["game_no"] == state["game_no"] for item in state["completed_maps"])
            or any(score >= rules_for(state).wins_required for score in state["scores"].values())):
        raise DomainError("ILLEGAL_ACTION", "Review adaptation requires a nonterminal confirmed map review.")
    if state["plan"] is None:
        raise DomainError("ILLEGAL_ACTION", "An existing map plan is required before proposing a review adaptation.")

    from .plan_monitor import PlanMonitorService
    from .plan_monitor_models import PlanDiffEntry, ReviewAdaptationView

    mark, alt = PlanMonitorService().resolve_review_alternative(state, body["mark_id"], body["alternative_id"])
    base_plan = (
        state["plan"]
        if state["plan"]["lifecycle"] == "ACTIVE"
        else state.get("prior_active_plan") or state["plan"]
    )
    if state["plan"]["lifecycle"] == "ACTIVE":
        state["prior_active_plan"] = copy.deepcopy(state["plan"])

    before_objective = base_plan["series_intent"]
    before_threshold = (
        base_plan["assumptions"][0] if not base_plan["timing_window_ids"] and base_plan["assumptions"]
        else (state.get("assessment") or {}).get("intent", {}).get("priority")
        or "Mid priority and river vision, plus recent allied setup evidence."
    )
    before_fallback = (
        base_plan["scenario_options"][-1]
        if base_plan.get("scenario_options")
        else "Confirm missing information or defer when prerequisites fail."
    )
    mark_mm = mark.game_clock_seconds // 60
    mark_ss = mark.game_clock_seconds % 60
    diff_entries = [
        PlanDiffEntry(
            field="objective_focus",
            label="Objective focus",
            before=before_objective,
            after=alt.proposed_objective_focus,
            reason=alt.rationale,
            evidence_basis=alt.evidence_basis,
            evidence_ids=list(alt.evidence_ids),
        ).model_dump(mode="json"),
        PlanDiffEntry(
            field="prerequisite_threshold",
            label="Prerequisite threshold",
            before=before_threshold,
            after=alt.proposed_prerequisite_threshold,
            reason=f"Derived from {mark.mark_id} at {mark_mm:02d}:{mark_ss:02d}.",
            evidence_basis=alt.evidence_basis,
            evidence_ids=list(alt.evidence_ids),
        ).model_dump(mode="json"),
        PlanDiffEntry(
            field="fallback",
            label="Fallback action",
            before=before_fallback,
            after=alt.proposed_fallback,
            reason="Preserves a concrete fallback when setup prerequisites fail or become UNKNOWN.",
            evidence_basis=alt.evidence_basis,
            evidence_ids=list(alt.evidence_ids),
        ).model_dump(mode="json"),
    ]
    proposed_version = state["last_plan_version"] + 1
    adaptation = ReviewAdaptationView.model_validate({
        "adaptation_id": f"{state['workspace_id']}-adapt-{state['game_no']}-{proposed_version}",
        "source_map_id": state["map_id"],
        "source_game_no": state["game_no"],
        "target_game_no": state["game_no"] + 1,
        "mark_id": mark.mark_id,
        "mark_game_clock_seconds": mark.game_clock_seconds,
        "alternative_id": alt.alternative_id,
        "alternative_label": alt.label,
        "alternative_rationale": alt.rationale,
        "plan_id": base_plan["plan_id"],
        "prior_plan_version": base_plan["plan_version"],
        "proposed_plan_version": proposed_version,
        "status": "PROPOSED",
        "proposed_by_actor_id": actor_id,
        "activated_by_actor_id": None,
        "activated_at": None,
        "evidence_ids": list(alt.evidence_ids),
        "plan_diff": diff_entries,
        "coach_note": body.get("coach_note"),
    }).model_dump(mode="json")

    state["review_adaptation"] = adaptation
    # Project the pending delta in its own plan. Only activate_plan may
    # change the next draft's intent or its confirmed-history comparison.
    bump(state)
    propose_plan(
        state,
        f"Review adaptation proposed from {mark.mark_id} ({alt.alternative_id}); Coach activation is required before applying to Map {state['game_no'] + 1}.",
    )


def upsert_map_note(state: dict, target: str, body: dict, *, actor_id: str = ACTOR_ID) -> None:
    """Create or update a map note usable in both replay/telemetry and manual series modes."""
    ws_id, map_str = target.rsplit(":", 1)
    require_resource(state["workspace_id"], ws_id)
    map_no = int(map_str)
    if map_no < 1 or map_no > state["game_no"]:
        raise DomainError("STALE_CONTEXT", "Notes can only target the current or an earlier map.", 409)
    notes = state.setdefault("map_notes", [])
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    requested_id = body.get("note_id")
    existing_idx = next((idx for idx, item in enumerate(notes) if item["note_id"] == requested_id), None) if requested_id else None
    if existing_idx is not None and notes[existing_idx]["map_no"] != map_no:
        raise DomainError("NOT_FOUND", "The requested note does not belong to this map.", 404)
    note_id = requested_id or ("note-" + uuid4().hex[:12])
    created_by = notes[existing_idx]["created_by"] if existing_idx is not None else actor_id
    record = MapNote(
        note_id=note_id,
        map_no=map_no,
        game_ms=body.get("game_ms"),
        text=body["text"],
        source=body.get("source", "MANUAL"),
        carry_to_next=bool(body.get("carry_to_next", False)),
        created_by=created_by,
        updated_at=now,
    ).model_dump(mode="json")
    if existing_idx is not None:
        notes[existing_idx] = record
    else:
        notes.append(record)
    if map_no < state["game_no"]:
        state["carried_notes"] = [
            copy.deepcopy(item) for item in notes if item["map_no"] < state["game_no"] and item.get("carry_to_next")
        ]
    bump(state)
    if state.get("plan") and state["plan"].get("lifecycle") == "PROPOSED":
        state["plan"]["originating_context_ref"] = context_reference(current_context(state))


def upsert_role_task(state: dict, target: str, body: dict, *, actor_id: str = ACTOR_ID) -> None:
    """Create or update a RoleTask on the current map's plan; revokes active brief on player-visibility changes."""
    ws_id, map_str = target.rsplit(":", 1)
    require_resource(state["workspace_id"], ws_id)
    map_no = int(map_str)
    if map_no != state["game_no"]:
        raise DomainError("STALE_CONTEXT", "Role tasks can only be modified for the current map.", 409)
    if state["stage"] in ("REVIEW", "COMPLETE"):
        raise DomainError("ILLEGAL_ACTION", "Cannot modify role tasks after the map result is recorded.")
    plan = state.get("plan")
    if plan is None:
        raise DomainError(
            "ILLEGAL_ACTION",
            "Lock the draft or propose a plan before adding role tasks for this map.",
            422,
            "Lock the current map draft first, then add role tasks.",
        )
    # Store.mutate holds one workspace row lock and commits one version and receipt.
    if "tasks" in body and plan["lifecycle"] != "ACTIVE":
        raise DomainError("ILLEGAL_ACTION", "Activate the map plan before saving a role task batch.")
    revoke = False
    tasks = body.get("tasks", [body])
    for item in tasks:
        if _apply_role_task(state, plan, item, actor_id):
            revoke = True
    PlanRevision.model_validate(plan)
    visible = sum(item.get("audience") == "PLAYER_VISIBLE" for item in tasks)
    verb = "Updated" if any(t.get("task_id") or t.get("revoke") for t in tasks) else "Added"
    if all(t.get("revoke") for t in tasks):
        verb = "Revoked"
    record_staff_action(state, body, actor_id, "ROLE_TASK_BATCH", state["state_version"] + 1,
                        f"{verb} {len(tasks)} role task{'s' if len(tasks) != 1 else ''} "
                        f"({visible} player-visible, {len(tasks) - visible} staff-only) · Plan v{plan['plan_version']}")
    if revoke:
        brief_service.revoke_active_brief(state, map_no, body, actor_id, reason="TASK_VISIBILITY_CHANGED")
    bump(state)
    if plan.get("lifecycle") == "PROPOSED":
        plan["originating_context_ref"] = context_reference(current_context(state))


def _apply_role_task(state: dict, plan: dict, body: dict, actor_id: str) -> bool:
    tasks = plan.setdefault("role_tasks", [])
    requested_id = body.get("task_id")
    existing_idx = next((idx for idx, item in enumerate(tasks) if item["task_id"] == requested_id), None) if requested_id else None
    existing = tasks[existing_idx] if existing_idx is not None else None
    was_player_visible = (
        existing is not None
        and existing.get("audience") == "PLAYER_VISIBLE"
        and existing.get("revoked_at") is None
    )
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    task_id = requested_id or ("task-" + uuid4().hex[:12])
    audience = body.get("audience", "STAFF_ONLY")
    revoked_at = now if body.get("revoke") else None
    source_id = body.get("source_note_id") or (existing or {}).get("source_note_id")
    if source_id and not any(n["note_id"] == source_id for n in state.get("carried_notes", [])):
        raise DomainError("ILLEGAL_ACTION", "Select a note carried to this map.")
    record = RoleTask(
        source_note_id=source_id,
        task_id=task_id,
        role=body["role"],
        phase=body["phase"],
        trigger=body["trigger"],
        fallback=body["fallback"],
        audience=audience,
        revoked_at=revoked_at,
        updated_by=actor_id,
        updated_at=now,
    ).model_dump(mode="json")
    if existing_idx is not None:
        tasks[existing_idx] = record
    else:
        tasks.append(record)
    return was_player_visible or (record["audience"] == "PLAYER_VISIBLE" and record["revoked_at"] is None)


def record_map_result(state: dict, target: str, body: dict, *, actor_id: str = ACTOR_ID) -> None:
    """Single-click coach map result recording and versioned audited corrections."""
    ws_id, map_str = target.rsplit(":", 1)
    require_resource(state["workspace_id"], ws_id)
    map_no = int(map_str)
    valid_teams = team_ids_for(state)
    winner = body["winner_team_id"]
    if winner not in valid_teams:
        raise DomainError("ILLEGAL_ACTION", "Winner team_id must be one of the two teams in this series.")
    rules = rules_for(state)
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

    existing = next((item for item in state["completed_maps"] if item["game_no"] == map_no), None)
    if existing is not None:
        reason = body.get("reason")
        if not reason or not str(reason).strip():
            raise DomainError(
                "REASON_REQUIRED",
                "A non-empty reason is required to correct an already recorded map result.",
                422,
                "Provide a concise audit reason explaining the result correction.",
            )
        previous_winner = existing["winner_team_id"]
        if winner == previous_winner:
            raise DomainError("ILLEGAL_ACTION", "The corrected winner must differ from the currently recorded winner.")
        correction = ResultCorrection(
            correction_id="corr-" + uuid4().hex[:12],
            map_no=map_no,
            previous_winner_team_id=previous_winner,
            new_winner_team_id=winner,
            reason=str(reason).strip(),
            recorded_by=actor_id,
            recorded_at=now,
        ).model_dump(mode="json")
        state.setdefault("result_corrections", []).append(correction)
        existing.setdefault("corrections", []).append(correction)
        existing["winner_team_id"] = winner

        recomputed = {tid: 0 for tid in valid_teams}
        for item in state["completed_maps"]:
            recomputed[item["winner_team_id"]] += 1
        state["scores"] = recomputed

        if state.get("review") and state["review"]["game_no"] == map_no:
            state["review"]["winner_team_id"] = winner
            state["review"]["next_pool"] = next_pool_after_review(state)

        series_decided = max(state["scores"].values()) >= rules.wins_required
        completed_nos = {item["game_no"] for item in state["completed_maps"]}
        if series_decided:
            if state["stage"] in ("DRAFT", "PLAN", "REPLAY"):
                state["pre_clinch_stage"] = state["stage"]
            state["stage"] = "COMPLETE"
        elif state["stage"] == "COMPLETE":
            previous = state.pop("pre_clinch_stage", None)
            state["stage"] = "REVIEW" if state["game_no"] in completed_nos else (previous or "DRAFT")

        if state["game_no"] not in completed_nos and state.get("assessment"):
            state["assessment"]["assessment_stale"] = True
        for brief in state.get("briefs") or []:
            if brief["status"] == "ACTIVE" and brief["map_no"] not in completed_nos:
                brief_service.revoke_active_brief(state, brief["map_no"], body, actor_id, reason="RESULT_CORRECTED")

        state["series_context_version"] += 1
        if is_manual(state):
            state["as_of"] = now
        bump(state)
        _record_result_receipt(state, body, actor_id, winner, map_no, correction=True)
        return

    if map_no != state["game_no"]:
        raise DomainError("STALE_CONTEXT", "Map result must target the current map or a completed map.", 409)
    if (not state["draft"]["locked"] or state["stage"] not in ("PLAN", "REPLAY")
            or state.get("plan") is None or max(state["scores"].values()) >= rules.wins_required):
        raise DomainError("ILLEGAL_ACTION", "Recording a map result requires a locked draft on an uncompleted map.")
    manual = is_manual(state)
    if not manual and state["replay_session_id"] is not None:
        disclosed = disclosed_outcome(state)
        if disclosed is None:
            raise DomainError("ILLEGAL_ACTION", "Replay outcome is not yet disclosed at the current cursor.")

    picks, bans = picks_and_bans(state)
    confirmed_at = now if manual else game_time(state["game_no"], state["cursor_game_ms"] or 0)
    state["completed_maps"].append({
        "map_id": state["map_id"],
        "game_no": state["game_no"],
        "winner_team_id": winner,
        "picks": copy.deepcopy(picks),
        "bans": list(bans),
        "selection": map_selection(state).model_dump(exclude_defaults=True),
        "confirmed_at": confirmed_at,
        "corrections": [],
    })
    state["scores"][winner] += 1
    state["series_context_version"] += 1
    state["history_cutoff"] = confirmed_at
    if manual:
        state["as_of"] = confirmed_at

    map_records = [item for item in state["recommendations"] if item["map_id"] == state["map_id"] and item["generation_id"] == state["generation_id"]]
    action_records = [item for item in map_records if item["record"]["kind"] == "ACTION_OPTION"]
    responses = {item.get("opportunity_id") or item["record"]["recommendation_id"]: item["coach_response"] for item in action_records}
    accepted = sum(response == "ACCEPTED" for response in responses.values())
    lessons = (
        [
            "Coach recorded the map result directly in manual series mode; no automated replay ticks were fabricated.",
            "Confirmed picks reduce the next map's pool under global Fearless rules; bans do not carry over.",
        ]
        if manual
        else [
            "Coach recorded the map result; confirmed picks reduce the next map's pool under global Fearless rules.",
        ]
    )
    state["review"] = {
        "map_id": state["map_id"],
        "game_no": state["game_no"],
        "winner_team_id": winner,
        "summary": (
            "Map result recorded by the coach. Confirmed picks enter cumulative Fearless exclusions."
            if manual
            else "The fictional map result is confirmed. Review records decision handling, not causal coaching effectiveness."
        ),
        "accepted_options": accepted,
        "observed_executions": len(observed_opportunities(action_records)) or None,
        "lessons": lessons,
        "next_pool": next_pool_after_review(state),
    }
    state["stage"] = "COMPLETE" if state["scores"][winner] >= rules.wins_required else "REVIEW"
    state["reviewed_plan"] = copy.deepcopy(state["plan"])
    state["revision_comparison"] = assessment.prepare_revision(state)
    bump(state)
    _record_result_receipt(state, body, actor_id, winner, map_no)
    if not manual:
        refresh_advice(state)


def next_map(state: dict, target: str, body: dict, *, actor_id: str = ACTOR_ID) -> None:
    require_resource(state["workspace_id"], target)
    if (state["stage"] != "REVIEW"
            or not any(item["game_no"] == state["game_no"] for item in state["completed_maps"])
            or any(score >= rules_for(state).wins_required for score in state["scores"].values())):
        raise DomainError("ILLEGAL_ACTION", "A nonterminal confirmed map review is required before the next map.")
    next_game_no = state["game_no"] + 1
    if not has_map(state, next_game_no):
        raise DomainError("SOURCE_UNAVAILABLE", "This series does not contain another map.", 503)

    manual = is_manual(state)
    blue_override = body.get("blue_team_id")
    first_override = body.get("first_pick_team_id")
    if manual:
        valid_teams = team_ids_for(state)
        if blue_override is not None and blue_override not in valid_teams:
            raise DomainError("ILLEGAL_ACTION", "blue_team_id must be one of the two series teams.")
        if first_override is not None and first_override not in valid_teams:
            raise DomainError("ILLEGAL_ACTION", "first_pick_team_id must be one of the two series teams.")
        next_blue = blue_override or valid_teams[0]
        next_first = first_override or next_blue
        state["manual_series"].setdefault("map_selections", {})[str(next_game_no)] = {
            "blue_team_id": next_blue,
            "first_pick_team_id": next_first,
        }
    elif blue_override is not None or first_override is not None:
        raise DomainError("ILLEGAL_ACTION", "Side and draft priority overrides are supported only in manual series.")

    if body.get("reserve_pick") is not None:
        assessment.choose_reserve(state, body["reserve_pick"])
    state.pop("reviewed_plan", None)
    proposal = state.pop("review_adaptation", None)
    approved = state.pop("approved_review_adaptation", None)
    if state["plan"] is not None:
        if state["plan"]["lifecycle"] == "ACTIVE":
            state["prior_active_plan"] = state["plan"]
            if proposal and proposal["status"] == "ACTIVATED":
                approved = proposal
        else:
            _append_plan_history(state, {**state["plan"], "lifecycle": "ARCHIVED"})
    if approved is not None:
        prior = state.get("prior_active_plan")
        if (approved["status"] != "ACTIVATED" or approved["target_game_no"] != next_game_no
                or not prior or prior["lifecycle"] != "ACTIVE"
                or prior["plan_version"] != approved["proposed_plan_version"]):
            raise DomainError("STALE_CONTEXT", "The approved adaptation no longer matches this map.", 409)
        state["carried_adaptation"] = approved
    else:
        state.pop("carried_adaptation", None)

    old_game_no = state["game_no"]
    state["carried_notes"] = [
        copy.deepcopy(note)
        for note in state.get("map_notes") or []
        if note["map_no"] <= old_game_no and note.get("carry_to_next")
    ]
    state["game_no"] = next_game_no
    state["map_id"] = f"{state['workspace_id']}-map-{state['game_no']}"
    state["draft"] = new_draft(state["workspace_id"], state["game_no"])
    state["generation_id"] = "gen-" + uuid4().hex
    state["replay_session_id"] = None
    state["cursor_game_ms"] = None
    state["stage"] = "DRAFT"
    state["plan"] = None
    state["review"] = None
    state["series_context_version"] += 1
    if manual:
        state["as_of"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    bump(state)
    assessment.carry_revision(state)
    propose_plan(
        state,
        (
            f"Activated review adaptation (plan v{state['carried_adaptation']['proposed_plan_version']}) carried into Map {state['game_no']}; coach activation remains required after locking the new draft."
            if state.get("carried_adaptation")
            else "The confirmed previous map and reduced pool produced this proposed next-map plan; coach activation remains required after the draft."
        ),
    )


def assess_plan(state: dict, target: str, body: dict, *, actor_id: str = ACTOR_ID, scouting=None) -> None:
    assessment.assess(state, target, body, actor_id=actor_id, scouting=scouting)


TRANSITIONS = {
    "workspace.lineup": confirm_lineup,
    "workspace.map_lineup": patch_map_lineup,
    "workspace.map_note": upsert_map_note,
    "workspace.role_task": upsert_role_task,
    "workspace.assess": assess_plan,
    "workspace.review_adapt": review_adapt,
    "draft.action": draft_action,
    "draft.undo": undo_draft_action,
    "draft.reset": reset_draft_actions,
    "draft.lock": lock_draft,
    "plan.activate": activate_plan,
    "replay.command": replay_command,
    "recommendation.response": coach_response,
    "recommendation.observe": observe_execution,
    "map.review": review_map,
    "map.result": record_map_result,
    "brief.issue": brief_service.issue_brief,
    "brief.revoke": brief_service.revoke_brief,
    "workspace.next-map": next_map,
}
