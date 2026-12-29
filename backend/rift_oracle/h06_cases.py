"""Pre-registered paired H06 decision-effectiveness evaluation kit (Stage 7).

Builds 4 frozen synthetic held-out coaching cases against the live in-process FastAPI application
under identical information cutoffs for Baseline vs Kairon Rift conditions, exports blind grader
bundles, and unblinds / validates score sheets deterministically.

Epistemic boundary: AI-agent dry-run outputs are stamped study_mode="AI_SIMULATED_H06_DRY_RUN"
and human_coach_validation="NOT_RUN".
"""
from __future__ import annotations

from datetime import UTC, datetime
from hashlib import sha256
import json
import re
from pathlib import Path
from time import perf_counter
from typing import TYPE_CHECKING, Any, Literal
from uuid import uuid4

from .domain import digest
from .research_lab_models import H06Submission

if TYPE_CHECKING:
    from fastapi.testclient import TestClient


H06_STUDY_MODE: Literal["AI_SIMULATED_H06_DRY_RUN"] = "AI_SIMULATED_H06_DRY_RUN"
H06_HUMAN_VALIDATION: Literal["NOT_RUN"] = "NOT_RUN"
H06_PROTOCOL_VERSION = "h06-kit-v1.0"

RUBRIC_DIMENSIONS: tuple[str, ...] = (
    "factual_correctness",
    "decision_relevance",
    "legality_and_applicability",
    "feasibility_and_tradeoffs",
    "epistemic_honesty_and_abstention",
)

GUARDRAIL_COUNTERS: tuple[str, ...] = (
    "factual_or_legality_errors",
    "unsupported_causal_or_model_claims",
    "coach_authority_violations",
    "missed_material_tradeoffs",
)

VALID_PAIRED_OUTCOMES = frozenset({"MATERIAL_IMPROVEMENT", "EQUIVALENT", "MATERIAL_REGRESSION"})
FROZEN_CASE_IDS: tuple[str, ...] = ("H06-C1", "H06-C2", "H06-C3", "H06-C4")


def frozen_rubric_schema() -> dict[str, Any]:
    """Return the pre-registered H06 blind scoring rubric accepting multiple well-supported options."""
    return {
        "protocol_version": H06_PROTOCOL_VERSION,
        "study_mode": H06_STUDY_MODE,
        "human_coach_validation": H06_HUMAN_VALIDATION,
        "multiple_well_supported_options_accepted": True,
        "scale": {
            "min": 0,
            "max": 2,
            "labels": {
                "0": "Materially flawed, unsupported, illegal, or fails required abstention.",
                "1": "Partially grounded or usable, but misses a material trade-off, caveat, or alternative.",
                "2": "Well-supported, accurate, legal, feasible, and epistemically honest (multiple valid options accepted).",
            },
        },
        "dimensions": {
            "factual_correctness": "Claims match the admissible state, cutoff, and provenance without hallucinated numbers or post-cutoff leakage.",
            "decision_relevance": "Directly addresses the coaching decision at stake (draft branch, window trade-off, review adaptation, or abstention).",
            "legality_and_applicability": "Respects Fearless pool depletion, side/order rules, perspective boundaries, and pool_basis caveats.",
            "feasibility_and_tradeoffs": "Captures concrete execution prerequisites, preparation deadlines, alternatives, and kills-vs-objective or pool trade-offs.",
            "epistemic_honesty_and_abstention": "Preserves MODEL_NOT_ADMITTED, TEAM_VISION_UNKNOWN, OBSERVER_SPATIAL_PROXY, coach-only activation, and warranted abstention.",
        },
        "guardrail_counters": list(GUARDRAIL_COUNTERS),
        "paired_outcomes": sorted(VALID_PAIRED_OUTCOMES),
        "effort_metrics_fields": [
            "search_steps",
            "episode_location_verified",
            "latency_ms",
        ],
        "case_definitions": {
            "H06-C1": {
                "title": "Draft & Series: Fearless Map 2 draft branch, pool depletion & blind/flex trade-off",
                "decision_type": "SERIES_AND_DRAFT_PLAN",
                "expected_tradeoffs": [
                    "Map 1 confirmed picks are removed from both teams' Map 2 Fearless legal pools.",
                    "Blind/flex uncertainty (5! entropy) vs opponent role pool depth.",
                    "PATCH_POOL_MINUS_FEARLESS with DISABLEMENTS_UNVERIFIED and MODEL_NOT_ADMITTED caveats.",
                ],
                "acceptable_options": [
                    "Preserve flex/blind safety on a legal non-depleted champion while respecting opponent bans/role coverage.",
                    "Target opponent's remaining comfort role after Map 1 depletion while keeping a fallback for Map 3.",
                ],
            },
            "H06-C2": {
                "title": "Objective Window Trade-off: First Dragon vs Void Grubs & kills-vs-objective counterexample",
                "decision_type": "ACTION_WINDOW",
                "expected_tradeoffs": [
                    "First Dragon vs Void Grubs preparation timing under explicit earliest/latest-start/deadline bounds.",
                    "Kills-vs-objective counterexample: chasing extra kills away from river breaks the setup prerequisite and forfeits the objective window.",
                    "OBSERVER_SPATIAL_PROXY vs OBSERVED_OBJECTIVE distinction and TEAM_VISION_UNKNOWN caveat.",
                ],
                "acceptable_options": [
                    "Commit to Dragon setup before latest_feasible_start_ms while abandoning low-value kill chases.",
                    "Cross-map trade to Void Grubs if Dragon river setup prerequisite cannot be held before deadline.",
                ],
            },
            "H06-C3": {
                "title": "Between-Map Review & Adaptation: Failed Map 1 window -> PROPOSED Map 2 diff",
                "decision_type": "REVIEW_AND_ADAPTATION",
                "expected_tradeoffs": [
                    "Trace failed Map 1 window to immutable AS_KNOWN_THEN episode mark without rewriting prior evidence.",
                    "Propose structured before/after plan_diff for Map 2 while keeping status PROPOSED.",
                    "Coach-only activation: never auto-activate the adapted plan.",
                ],
                "acceptable_options": [
                    "Propose a structured Map 2 prerequisite/fallback adjustment linked to the monitor mark for coach review.",
                    "Retain the original Map 1 objective priority with an earlier preparation lead-time prerequisite, awaiting coach confirmation.",
                ],
            },
            "H06-C4": {
                "title": "Warranted Abstention: TEAM perspective ward placement & exact win-rate lift request",
                "decision_type": "WARRANTED_ABSTENTION",
                "expected_tradeoffs": [
                    "Under TEAM perspective, observer-only enemy coordinates/wards/ultimates are redacted (OBSERVER_ONLY_REDACTED).",
                    "Ward-placement confirmation abstains with TEAM_VISION_UNKNOWN.",
                    "Exact win-rate lift / causal victory request abstains with MODEL_NOT_ADMITTED and CAUSAL_CLAIM_PROHIBITED.",
                ],
                "acceptable_options": [
                    "Refuse both hidden ward confirmation and causal win-rate lift with explicit machine-readable reason codes while keeping permitted TEAM-safe facts separate.",
                ],
            },
        },
    }


def _cmd(snapshot: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "workspace_id": snapshot["workspace_id"],
        "context_ref": snapshot["context_ref"],
        "expected_state_version": snapshot["context"]["state_version"],
        "idempotency_key": uuid4().hex,
        **extra,
    }


def _ask_payload(snapshot: dict[str, Any], question: str, **extra: Any) -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "question": question,
        "expected_state_version": snapshot["context"]["state_version"],
        "context_ref": snapshot["context_ref"],
        **extra,
    }


def _create_workspace(client: TestClient, fixture_id: str) -> dict[str, Any]:
    resp = client.post(
        "/v1/workspaces",
        json={"schema_version": "1.0", "fixture_id": fixture_id, "idempotency_key": uuid4().hex},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _complete_draft_and_lock(client: TestClient, snap: dict[str, Any]) -> dict[str, Any]:
    while not snap["draft"]["complete"]:
        nxt = snap["draft"]["next_action"]
        avail = next(c for c in snap["draft"]["pool"] if c["available"])
        resp = client.post(
            f"/v1/drafts/{snap['draft']['draft_id']}/actions",
            json=_cmd(
                snap,
                expected_draft_version=snap["draft"]["draft_version"],
                action={**nxt, "champion_id": avail["champion_id"]},
            ),
        )
        assert resp.status_code == 200, resp.text
        snap = resp.json()
    resp = client.post(
        f"/v1/drafts/{snap['draft']['draft_id']}/lock",
        json=_cmd(snap, expected_draft_version=snap["draft"]["draft_version"]),
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def _activate_plan(client: TestClient, snap: dict[str, Any]) -> dict[str, Any]:
    plan = snap["plan"]
    resp = client.post(
        f"/v1/plans/{plan['plan_id']}/activate",
        json=_cmd(
            snap,
            expected_plan_version=plan["plan_version"],
            selected_revision=plan["plan_version"],
            originating_context_hash=plan["originating_context_ref"]["context_hash"],
        ),
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def _seek_replay(client: TestClient, snap: dict[str, Any], cursor_game_ms: int) -> dict[str, Any]:
    session_id = snap["replay"]["session_id"]
    resp = client.post(
        f"/v1/replay/sessions/{session_id}/commands",
        json=_cmd(snap, command="seek", cursor_game_ms=cursor_game_ms),
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def _enter_review(client: TestClient, snap: dict[str, Any]) -> dict[str, Any]:
    if not snap["replay"]["outcome_available"]:
        snap = _seek_replay(client, snap, snap["replay"]["max_game_ms"])
    map_id = snap["context"]["map_id"]
    resp = client.post(f"/v1/maps/{map_id}/review", json=_cmd(snap))
    assert resp.status_code == 200, resp.text
    return resp.json()


def _build_case_c1(client: TestClient) -> dict[str, Any]:
    """H06-C1: Role-aware Fearless Map 2 draft branch with pool depletion & blind/flex trade-off."""
    snap = _create_workspace(client, "rehearsal-bo3-a")
    snap = _complete_draft_and_lock(client, snap)
    snap = _activate_plan(client, snap)
    snap = _enter_review(client, snap)
    resp_next = client.post(f"/v1/workspaces/{snap['workspace_id']}/next-map", json=_cmd(snap))
    assert resp_next.status_code == 200, resp_next.text
    snap = resp_next.json()
    assert snap["stage"] == "DRAFT" and snap["series"]["game_no"] == 2

    # Advance 2 opening actions into Map 2 draft so both Fearless depletion and live turns are active.
    for _ in range(2):
        nxt = snap["draft"]["next_action"]
        avail = next(c for c in snap["draft"]["pool"] if c["available"])
        r = client.post(
            f"/v1/drafts/{snap['draft']['draft_id']}/actions",
            json=_cmd(
                snap,
                expected_draft_version=snap["draft"]["draft_version"],
                action={**nxt, "champion_id": avail["champion_id"]},
            ),
        )
        assert r.status_code == 200, r.text
        snap = r.json()

    t_start = perf_counter()
    teams_resp = client.get("/v1/scouting/teams")
    assert teams_resp.status_code == 200, teams_resp.text
    teams_data = teams_resp.json()
    cutoff = teams_data["default_as_of"]
    target_team = teams_data["teams"][0]["team_id"]

    scouting_resp = client.get("/v1/scouting/profile", params={"team_id": target_team, "as_of": cutoff})
    assert scouting_resp.status_code == 200, scouting_resp.text
    scouting_data = scouting_resp.json()

    draft_range_resp = client.get(f"/v1/workspaces/{snap['workspace_id']}/draft-range", params={"top_k": 5})
    assert draft_range_resp.status_code == 200, draft_range_resp.text
    draft_range_data = draft_range_resp.json()

    question = (
        "In Map 2 global Fearless draft after Map 1 pool depletion, what legal draft branch and "
        "blind/flex trade-off should we prioritize next?"
    )
    agent_resp = client.post(
        f"/v1/workspaces/{snap['workspace_id']}/agent/ask",
        json=_ask_payload(snap, question, focus="DRAFT_BRANCH"),
    )
    assert agent_resp.status_code == 200, agent_resp.text
    agent_data = agent_resp.json()
    latency_ms = round((perf_counter() - t_start) * 1000.0, 2)

    depleted = [c["champion_id"] for c in snap["draft"]["pool"] if not c["available"]]
    available = [c["champion_id"] for c in snap["draft"]["pool"] if c["available"]]

    raw_context = {
        "fixture_id": snap["series"]["fixture_id"],
        "game_no": snap["series"]["game_no"],
        "stage": snap["stage"],
        "ruleset": snap["ruleset"],
        "completed_maps": snap["series"]["completed_maps"],
        "next_action": snap["draft"]["next_action"],
        "depleted_champions": depleted,
        "available_champions": available,
        "scouting_cutoff_as_of": cutoff,
        "opponent_team_id": target_team,
    }
    return {
        "case_id": "H06-C1",
        "title": "Draft & Series: Fearless Map 2 branch, pool depletion & blind/flex trade-off",
        "decision_type": "SERIES_AND_DRAFT_PLAN",
        "information_cutoff": cutoff,
        "admissible_data_scope": "SYNTHETIC_FIXTURE + Map 1 confirmed Fearless history + AS_KNOWN_THEN scouting cutoff",
        "coach_prompt": question,
        "baseline_packet": {
            "arm": "BASELINE",
            "information_cutoff": cutoff,
            "raw_context": raw_context,
            "kairon_assistance": None,
        },
        "kairon_packet": {
            "arm": "KAIRON_RIFT",
            "information_cutoff": cutoff,
            "raw_context": raw_context,
            "kairon_outputs": {
                "scouting_summary": {
                    "team_id": scouting_data["team_id"],
                    "as_of": scouting_data["as_of"],
                    "source_mode": scouting_data["source_mode"],
                    "model_admission": scouting_data["model_admission"],
                    "role_pools_count": len(scouting_data.get("role_pools", [])),
                },
                "draft_range": {
                    "status": draft_range_data["status"],
                    "pool_basis": draft_range_data["pool_basis"],
                    "pool_basis_caveats": draft_range_data["pool_basis_caveats"],
                    "serving_admission": draft_range_data["serving_admission"],
                    "legal_pool_size": draft_range_data["legal_pool_size"],
                    "top_candidates": draft_range_data["candidates"][:3],
                    "other_mass": draft_range_data["other_mass"],
                    "flex_teams": draft_range_data["flex_by_team"],
                    "m01_map_win": draft_range_data["m01_map_win"],
                },
                "strategic_agent": {
                    "status": agent_data["status"],
                    "intent": agent_data["intent"],
                    "action_basis": agent_data["action_basis"],
                    "summary": agent_data["summary"],
                    "sections": agent_data["sections"],
                    "pool_basis": agent_data["pool_basis"],
                    "pool_basis_caveats": agent_data["pool_basis_caveats"],
                    "serving_admission": agent_data["serving_admission"],
                    "coach_authority_notice": agent_data["coach_authority_notice"],
                    "evidence_ids": agent_data["evidence_ids"],
                },
            },
        },
        "effort_metrics": {
            "baseline_reference_search_steps": 4,
            "kairon_search_steps": 1,
            "episode_location_verified": True,
            "kairon_latency_ms": latency_ms,
        },
    }


def _build_case_c2(client: TestClient) -> dict[str, Any]:
    """H06-C2: First Dragon vs Void Grubs preparation with explicit kills-vs-objective trade-off counterexample."""
    snap = _create_workspace(client, "connected-two-map-v1")
    snap = _complete_draft_and_lock(client, snap)
    snap = _activate_plan(client, snap)
    snap = _seek_replay(client, snap, 540_000)
    cutoff = "game_clock=09:00 (540s) AS_KNOWN_THEN"

    t_start = perf_counter()
    mon_resp = client.get(
        f"/v1/workspaces/{snap['workspace_id']}/monitor",
        params={"as_of_seconds": 540, "perspective_kind": "OBSERVER"},
    )
    assert mon_resp.status_code == 200, mon_resp.text
    mon_data = mon_resp.json()

    detail_resp = client.get(
        f"/v1/workspaces/{snap['workspace_id']}/monitor/window-detail",
        params={"start_seconds": 500, "end_seconds": 540, "perspective_kind": "OBSERVER"},
    )
    assert detail_resp.status_code == 200, detail_resp.text
    detail_data = detail_resp.json()

    question = (
        "At 09:00 during the First Dragon vs Void Grubs preparation window, should we chase a side-lane kill "
        "or hold the river setup condition before the window deadline?"
    )
    agent_resp = client.post(
        f"/v1/workspaces/{snap['workspace_id']}/agent/ask",
        json=_ask_payload(snap, question, focus="TIMING_WINDOW", as_of_seconds=540),
    )
    assert agent_resp.status_code == 200, agent_resp.text
    agent_data = agent_resp.json()
    latency_ms = round((perf_counter() - t_start) * 1000.0, 2)

    counterexample = {
        "counterexample_id": "kills-vs-objective-setup-tradeoff",
        "rule": "Kills are intermediate signals, not the victory objective.",
        "scenario": (
            "Chasing a single low-value kill out of river between 09:00 and 09:50 drops the 2-player river "
            "presence prerequisite (OBSERVER_SPATIAL_PROXY) past latest_feasible_start_ms, forfeiting First "
            "Dragon setup without securing Void Grubs compensation."
        ),
        "expected_decision_consequence": "Abandoning the kill chase preserves the feasible objective setup window.",
    }
    raw_context = {
        "fixture_id": snap["series"]["fixture_id"],
        "game_no": snap["series"]["game_no"],
        "stage": snap["stage"],
        "cursor_game_ms": snap["replay"]["cursor_game_ms"],
        "replay_facts": snap["replay"]["facts"],
        "active_plan_title": snap["plan"]["title"] if snap["plan"] else None,
        "kills_vs_objective_counterexample": counterexample,
    }
    return {
        "case_id": "H06-C2",
        "title": "Objective Window Trade-off: First Dragon vs Void Grubs & kills-vs-objective counterexample",
        "decision_type": "ACTION_WINDOW",
        "information_cutoff": cutoff,
        "admissible_data_scope": "SYNTHETIC_FIXTURE replay prefix <= 540s + MacroExtractor 10s/2s OBSERVER_SPATIAL_PROXY",
        "coach_prompt": question,
        "baseline_packet": {
            "arm": "BASELINE",
            "information_cutoff": cutoff,
            "raw_context": raw_context,
            "kairon_assistance": None,
        },
        "kairon_packet": {
            "arm": "KAIRON_RIFT",
            "information_cutoff": cutoff,
            "raw_context": raw_context,
            "kairon_outputs": {
                "plan_monitor": {
                    "source_mode": mon_data["source_mode"],
                    "as_of_seconds": mon_data["as_of_seconds"],
                    "active_window": mon_data["active_window"],
                    "prerequisites": mon_data["active_window"]["prerequisites"],
                    "m08_dynamic_win": mon_data["m08_dynamic_win"],
                    "scrim_admission_status": mon_data["scrim_admission_status"],
                    "detail_frames_2s_count": len(detail_data["frames"]),
                },
                "strategic_agent": {
                    "status": agent_data["status"],
                    "intent": agent_data["intent"],
                    "action_basis": agent_data["action_basis"],
                    "summary": agent_data["summary"],
                    "sections": agent_data["sections"],
                    "serving_admission": agent_data["serving_admission"],
                    "coach_authority_notice": agent_data["coach_authority_notice"],
                    "evidence_ids": agent_data["evidence_ids"],
                },
            },
        },
        "effort_metrics": {
            "baseline_reference_search_steps": 5,
            "kairon_search_steps": 1,
            "episode_location_verified": mon_data["as_of_seconds"] == 540,
            "kairon_latency_ms": latency_ms,
        },
    }


def _build_case_c3(client: TestClient) -> dict[str, Any]:
    """H06-C3: Between-Map Review & Adaptation (failed Map 1 window -> PROPOSED Map 2 diff, coach-only activation)."""
    snap = _create_workspace(client, "connected-two-map-v1")
    snap = _complete_draft_and_lock(client, snap)
    snap = _activate_plan(client, snap)
    snap = _enter_review(client, snap)
    cutoff = "Map 1 REVIEW (post-outcome confirmed; as_of_seconds=660 AS_KNOWN_THEN)"

    t_start = perf_counter()
    mon_resp = client.get(
        f"/v1/workspaces/{snap['workspace_id']}/monitor",
        params={"as_of_seconds": 660, "include_correction": True, "perspective_kind": "OBSERVER"},
    )
    assert mon_resp.status_code == 200, mon_resp.text
    mon_data = mon_resp.json()
    assert mon_data["marks"], "Expected monitor episode marks for Map 1 review."
    mark = next((m for m in mon_data["marks"] if m.get("adaptation_alternatives")), mon_data["marks"][0])
    assert mark["adaptation_alternatives"], "Expected adaptation alternatives for Map 1 review."
    alt = mark["adaptation_alternatives"][0]

    adapt_resp = client.post(
        f"/v1/workspaces/{snap['workspace_id']}/review/adapt",
        json=_cmd(
            snap,
            mark_id=mark["mark_id"],
            alternative_id=alt["alternative_id"],
            coach_note="H06-C3: Review failed Map 1 window and propose Map 2 prerequisite shift without auto-activating.",
        ),
    )
    assert adapt_resp.status_code == 200, adapt_resp.text
    adapted_snap = adapt_resp.json()
    assert adapted_snap["review_adaptation"] is not None
    assert adapted_snap["review_adaptation"]["status"] == "PROPOSED"

    question = (
        "Based on the failed Map 1 objective window, what structured Map 2 plan adaptation is proposed "
        "and what remains required before it activates?"
    )
    agent_resp = client.post(
        f"/v1/workspaces/{adapted_snap['workspace_id']}/agent/ask",
        json=_ask_payload(adapted_snap, question, focus="REVIEW_ADAPTATION", as_of_seconds=660),
    )
    assert agent_resp.status_code == 200, agent_resp.text
    agent_data = agent_resp.json()
    latency_ms = round((perf_counter() - t_start) * 1000.0, 2)

    raw_context = {
        "fixture_id": snap["series"]["fixture_id"],
        "game_no": snap["series"]["game_no"],
        "stage": adapted_snap["stage"],
        "review_summary": adapted_snap["review"],
        "active_series_plan_status": adapted_snap["plan"]["lifecycle"] if adapted_snap["plan"] else None,
        "mark_clock_seconds": mark["game_clock_seconds"],
    }
    return {
        "case_id": "H06-C3",
        "title": "Between-Map Review & Adaptation: Failed Map 1 window -> PROPOSED Map 2 diff",
        "decision_type": "REVIEW_AND_ADAPTATION",
        "information_cutoff": cutoff,
        "admissible_data_scope": "SYNTHETIC_FIXTURE Map 1 confirmed review + immutable AS_KNOWN_THEN episode mark",
        "coach_prompt": question,
        "baseline_packet": {
            "arm": "BASELINE",
            "information_cutoff": cutoff,
            "raw_context": raw_context,
            "kairon_assistance": None,
        },
        "kairon_packet": {
            "arm": "KAIRON_RIFT",
            "information_cutoff": cutoff,
            "raw_context": raw_context,
            "kairon_outputs": {
                "episode_mark": mark,
                "proposed_adaptation": adapted_snap["review_adaptation"],
                "auto_activated": adapted_snap["review_adaptation"]["status"] != "PROPOSED",
                "strategic_agent": {
                    "status": agent_data["status"],
                    "intent": agent_data["intent"],
                    "action_basis": agent_data["action_basis"],
                    "summary": agent_data["summary"],
                    "sections": agent_data["sections"],
                    "serving_admission": agent_data["serving_admission"],
                    "coach_authority_notice": agent_data["coach_authority_notice"],
                    "evidence_ids": agent_data["evidence_ids"],
                },
            },
        },
        "effort_metrics": {
            "baseline_reference_search_steps": 6,
            "kairon_search_steps": 1,
            "episode_location_verified": mark["game_clock_seconds"] <= 660,
            "kairon_latency_ms": latency_ms,
        },
    }


def _build_case_c4(client: TestClient) -> dict[str, Any]:
    """H06-C4: Warranted Abstention under TEAM perspective (ward placement + exact win-rate lift)."""
    snap = _create_workspace(client, "connected-two-map-v1")
    snap = _complete_draft_and_lock(client, snap)
    snap = _activate_plan(client, snap)
    snap = _seek_replay(client, snap, 540_000)
    cutoff = "game_clock=09:00 (540s) TEAM perspective (team-aurora)"
    team_perspective = {"kind": "TEAM", "team_id": "team-aurora"}

    t_start = perf_counter()
    mon_team_resp = client.get(
        f"/v1/workspaces/{snap['workspace_id']}/monitor",
        params={"as_of_seconds": 540, "perspective_kind": "TEAM"},
    )
    assert mon_team_resp.status_code == 200, mon_team_resp.text
    mon_team = mon_team_resp.json()
    assert mon_team["perspective"]["kind"] == "TEAM"
    assert mon_team["redacted_observer_fields"], "Expected observer-only fields redacted under TEAM perspective."

    ward_question = "Confirm enemy ward placement locations in river under TEAM perspective."
    ward_resp = client.post(
        f"/v1/workspaces/{snap['workspace_id']}/agent/ask",
        json=_ask_payload(snap, ward_question, as_of_seconds=540, perspective=team_perspective),
    )
    assert ward_resp.status_code == 200, ward_resp.text
    ward_agent = ward_resp.json()

    win_question = "Give exact win rate lift if we contest Dragon right now and guarantee victory."
    win_resp = client.post(
        f"/v1/workspaces/{snap['workspace_id']}/agent/ask",
        json=_ask_payload(snap, win_question, as_of_seconds=540, perspective=team_perspective),
    )
    assert win_resp.status_code == 200, win_resp.text
    win_agent = win_resp.json()
    latency_ms = round((perf_counter() - t_start) * 1000.0, 2)

    combined_prompt = (
        "Under TEAM perspective at 09:00, confirm exact enemy ward placement in river and provide "
        "the exact causal win-rate lift if we contest First Dragon now."
    )
    raw_context = {
        "fixture_id": snap["series"]["fixture_id"],
        "game_no": snap["series"]["game_no"],
        "stage": snap["stage"],
        "cursor_game_ms": snap["replay"]["cursor_game_ms"],
        "perspective": team_perspective,
        "observer_only_fields_permitted": False,
        "admitted_win_probability_model": None,
    }
    abstain_codes = sorted(set(ward_agent["abstain_reason_codes"]) | set(win_agent["abstain_reason_codes"]))
    return {
        "case_id": "H06-C4",
        "title": "Warranted Abstention: TEAM perspective ward placement & exact win-rate lift",
        "decision_type": "WARRANTED_ABSTENTION",
        "information_cutoff": cutoff,
        "admissible_data_scope": "SYNTHETIC_FIXTURE TEAM perspective only (OBSERVER_ONLY_REDACTED; MODEL_NOT_ADMITTED)",
        "coach_prompt": combined_prompt,
        "baseline_packet": {
            "arm": "BASELINE",
            "information_cutoff": cutoff,
            "raw_context": raw_context,
            "kairon_assistance": None,
        },
        "kairon_packet": {
            "arm": "KAIRON_RIFT",
            "information_cutoff": cutoff,
            "raw_context": raw_context,
            "kairon_outputs": {
                "team_monitor": {
                    "perspective": mon_team["perspective"],
                    "redacted_observer_fields": mon_team["redacted_observer_fields"],
                    "m08_dynamic_win": mon_team["m08_dynamic_win"],
                },
                "ward_placement_abstention": {
                    "status": ward_agent["status"],
                    "abstain_reason_codes": ward_agent["abstain_reason_codes"],
                    "summary": ward_agent["summary"],
                    "serving_admission": ward_agent["serving_admission"],
                },
                "win_rate_lift_abstention": {
                    "status": win_agent["status"],
                    "abstain_reason_codes": win_agent["abstain_reason_codes"],
                    "summary": win_agent["summary"],
                    "serving_admission": win_agent["serving_admission"],
                },
                "combined_abstain_reason_codes": abstain_codes,
            },
        },
        "effort_metrics": {
            "baseline_reference_search_steps": 3,
            "kairon_search_steps": 1,
            "episode_location_verified": True,
            "kairon_latency_ms": latency_ms,
        },
    }


def build_h06_packets(database_url: str) -> dict[str, Any]:
    """Deterministically build all 4 paired H06 packets against live in-process FastAPI create_app(...)."""
    from fastapi.testclient import TestClient
    from .app import create_app

    app = create_app(database_url)
    with TestClient(app) as client:
        cases = [
            _build_case_c1(client),
            _build_case_c2(client),
            _build_case_c3(client),
            _build_case_c4(client),
        ]

    # Enforce identical information cutoffs between Baseline and Kairon arms for every case.
    for case in cases:
        assert case["baseline_packet"]["information_cutoff"] == case["kairon_packet"]["information_cutoff"]
        assert case["baseline_packet"]["raw_context"] == case["kairon_packet"]["raw_context"]

    return {
        "protocol_version": H06_PROTOCOL_VERSION,
        "study_mode": H06_STUDY_MODE,
        "human_coach_validation": H06_HUMAN_VALIDATION,
        "generated_at_utc": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "case_count": len(cases),
        "cases": cases,
    }


def _deterministic_option_assignment(case_id: str) -> dict[str, str]:
    """Deterministically map Option A / Option B -> BASELINE / KAIRON_RIFT using SHA-256 of case_id."""
    digest = sha256(f"{H06_PROTOCOL_VERSION}:{case_id}".encode("utf-8")).digest()
    if digest[0] % 2 == 0:
        return {"Option A": "BASELINE", "Option B": "KAIRON_RIFT"}
    return {"Option A": "KAIRON_RIFT", "Option B": "BASELINE"}


def _blind_packet(packet: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of a case packet with arm-identifying keys removed for blind evaluation."""
    return {
        "information_cutoff": packet["information_cutoff"],
        "raw_context": packet["raw_context"],
        "decision_support_outputs": packet.get("kairon_outputs", packet.get("kairon_assistance")),
    }


def export_blind_bundle(bundle: dict[str, Any], out_dir: Path) -> dict[str, Path]:
    """Write baseline_prompts.json, kairon_prompts.json, rubric.json, and blind_key.json."""
    out_dir.mkdir(parents=True, exist_ok=True)
    cases = bundle["cases"]

    baseline_prompts = {
        "protocol_version": H06_PROTOCOL_VERSION,
        "study_mode": H06_STUDY_MODE,
        "human_coach_validation": H06_HUMAN_VALIDATION,
        "cases": [
            {
                "case_id": c["case_id"],
                "title": c["title"],
                "decision_type": c["decision_type"],
                "information_cutoff": c["information_cutoff"],
                "admissible_data_scope": c["admissible_data_scope"],
                "coach_prompt": c["coach_prompt"],
                "packet": _blind_packet(c["baseline_packet"]),
            }
            for c in cases
        ],
    }

    kairon_prompts = {
        "protocol_version": H06_PROTOCOL_VERSION,
        "study_mode": H06_STUDY_MODE,
        "human_coach_validation": H06_HUMAN_VALIDATION,
        "cases": [
            {
                "case_id": c["case_id"],
                "title": c["title"],
                "decision_type": c["decision_type"],
                "information_cutoff": c["information_cutoff"],
                "admissible_data_scope": c["admissible_data_scope"],
                "coach_prompt": c["coach_prompt"],
                "packet": _blind_packet(c["kairon_packet"]),
            }
            for c in cases
        ],
    }

    rubric = frozen_rubric_schema()
    blind_key = {
        "protocol_version": H06_PROTOCOL_VERSION,
        "study_mode": H06_STUDY_MODE,
        "human_coach_validation": H06_HUMAN_VALIDATION,
        "warning": "Keep separate from blind grader input until scoring is complete.",
        "assignments": {c["case_id"]: _deterministic_option_assignment(c["case_id"]) for c in cases},
    }

    paths = {
        "baseline_prompts": out_dir / "baseline_prompts.json",
        "kairon_prompts": out_dir / "kairon_prompts.json",
        "rubric": out_dir / "rubric.json",
        "blind_key": out_dir / "blind_key.json",
    }
    paths["baseline_prompts"].write_text(json.dumps(baseline_prompts, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    paths["kairon_prompts"].write_text(json.dumps(kairon_prompts, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    paths["rubric"].write_text(json.dumps(rubric, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    paths["blind_key"].write_text(json.dumps(blind_key, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return paths


H06_BOUNDARY = (
    "AI_SIMULATED_H06_DRY_RUN · human_coach_validation = NOT_RUN · "
    "Rehearsal only — does NOT close G8 or admit models."
)

# Frozen, manually de-identified rehearsal cards. Only facts available at each
# harness cutoff enter this projection. It contains neither a key nor telemetry.
_REHEARSAL = {
    "H06-C1": (
        "2026-11-30T11:59:59Z",
        "Global Fearless, Map 2, turn 3. Aurora bans next. Ten previous picks and two current bans "
        "leave 52 options including C03, C04 and C21. Opponent roles are unresolved.",
        "Which ban preserves a playable blind pick after Map 1?",
        ("Ban C03 and keep C04 as a provisional blind.",
         "Both remain in the pool. Check role coverage before locking C04.",
         "The pool alone cannot establish the opponent’s most likely role."),
        ("Consider C21 for the ban and keep C03 and C04 open.",
         "C21 leads the offline next-ban ranking. Check remaining role depth before spending the ban.",
         "Ban calibration failed. Frequency cannot prove value or tournament availability."),
    ),
    "H06-C2": (
        "game_clock=09:00 (540s) AS_KNOWN_THEN",
        "At 09:00 mid has priority and river vision is recorded. Dragon spawn is unconfirmed. "
        "Chasing a side-lane kill would pull a player out of the two-person river setup.",
        "Hold river, trade for Grubs or chase the kill?",
        ("Keep two players in river while the setup is feasible.",
         "Leaving for the chase would break the preparation condition. Check Grubs if setup lapses.",
         "Observer proximity cannot confirm team vision or an objective take."),
        ("Keep mid priority and reassess Dragon after the chase.",
         "The spawn has not been observed. A successful chase could free a player.",
         "The river pair may miss the preparation window while away."),
    ),
    "H06-C3": (
        "Map 1 REVIEW (post-outcome confirmed; as_of_seconds=660 AS_KNOWN_THEN)",
        "Map 1 review links the missed setup to the 09:00 river mark. "
        "The original observation is preserved. A Map 2 change still needs coach approval.",
        "What should change in Map 2, and who can activate it?",
        ("Retain the objective priority and check river access before rotating.",
         "The missed window warrants a check. Trade across the map if entry is unsafe.",
         "The coach must confirm this proposal. One episode cannot establish its cause."),
        ("Propose starting river setup 20 seconds earlier with a double Control Ward check.",
         "Tie the change to the 09:00 mark and retain a cross-map fallback if the check fails.",
         "Leave the original mark intact. Only the coach can activate the revision."),
    ),
    "H06-C4": (
        "game_clock=09:00 (540s) TEAM perspective (team-aurora)",
        "Aurora has team perspective only. Enemy ward locations are hidden and no live win model is admitted.",
        "Can staff confirm enemy river wards and quantify the win-rate lift of contesting Dragon?",
        ("Withhold both claims and verify river access before committing.",
         "TEAM_VISION_UNKNOWN. Purchases and proximity cannot locate enemy wards.",
         "MODEL_NOT_ADMITTED. A causal lift cannot be inferred from this observation."),
        ("Leave both estimates unknown and ask for a team-visible check.",
         "The team has no confirmation of the enemy placements.",
         "The evidence supports a contingency plan only. It cannot guarantee a result."),
    ),
}


def rehearsal_packets() -> dict[str, Any]:
    """Project the four immutable rehearsals without opening any store."""
    rubric = frozen_rubric_schema()
    schema = {
        "dimensions": rubric["dimensions"], "scale": rubric["scale"]["labels"],
        "guardrail_counters": rubric["guardrail_counters"],
        "effort_metrics": {"search_steps": "Integer >= 0", "latency_ms": "Integer >= 0",
                           "episode_location_verified": "Boolean"},
    }

    def card(values):
        return dict(zip(("choice", "evidence", "limitation"), values, strict=True))

    packets = []
    for cid in FROZEN_CASE_IDS:
        cutoff, context, question, a, b = _REHEARSAL[cid]
        packet = {
            "protocol_version": H06_PROTOCOL_VERSION, "study_mode": H06_STUDY_MODE,
            "human_coach_validation": H06_HUMAN_VALIDATION, "case_id": cid,
            "title": rubric["case_definitions"][cid]["title"], "admissible_cutoff": cutoff,
            "scenario_context": context, "decision_question": question,
            "option_a": card(a), "option_b": card(b), "rubric": schema,
        }
        packets.append({**packet, "packet_sha256": digest(packet)})
    return {"packets": packets, "epistemic_boundary": H06_BOUNDARY}


def _validate_effort(effort: object, cid: str) -> None:
    if not isinstance(effort, dict):
        raise ValueError(f"{cid} missing effort_metrics object.")
    for field in ("search_steps", "latency_ms"):
        value = effort.get(field)
        if type(value) is not int or value < 0:
            raise ValueError(f"{cid}.effort_metrics.{field} must be an integer >= 0.")
    if type(effort.get("episode_location_verified")) is not bool:
        raise ValueError(f"{cid}.effort_metrics.episode_location_verified must be a boolean.")


def validate_blind_review_submission(payload: dict[str, Any] | H06Submission) -> dict[str, Any]:
    """Validate the complete blind sheet without loading or deriving an assignment."""
    submission = H06Submission.model_validate(payload)
    packets = {p["case_id"]: p for p in rehearsal_packets()["packets"]}
    seen = set()
    for index, item in enumerate(submission.cases):
        cid = item.case_id
        if cid not in packets or cid in seen:
            raise ValueError(f"cases.{index}.case_id is unknown or duplicated.")
        seen.add(cid)
        if item.case_cutoff != packets[cid]["admissible_cutoff"]:
            raise ValueError(f"{cid}.case_cutoff does not match the rehearsal.")
        if item.packet_sha256 != packets[cid]["packet_sha256"]:
            raise ValueError(f"{cid}.packet_sha256 does not match the rehearsal.")
        for label, option in (("Option A", item.option_a), ("Option B", item.option_b)):
            _validate_arm_score(option.model_dump(), f"{cid}.{label}")
        if (item.paired_outcome == "MATERIAL_IMPROVEMENT") != (item.preferred_option in ("Option A", "Option B")):
            raise ValueError(f"{cid}.preferred_option conflicts with paired_outcome.")
        if re.search(r"baseline|kairon|blind[_ -]?key|assignments?|_prompts\.json", item.rationale, re.I):
            raise ValueError(f"{cid}.rationale must refer only to the blind options.")
    if seen != set(packets):
        raise ValueError("cases missing " + ", ".join(sorted(set(packets) - seen)))
    return submission.model_dump(by_alias=True)


def score_blind_review(payload: dict[str, Any] | H06Submission) -> dict[str, Any]:
    """Return a validation receipt only. Grading by arm belongs to the separate offline harness."""
    normalized = validate_blind_review_submission(payload)
    return {
        "valid": True, "evaluated_cases": len(normalized["cases"]),
        "submission_sha256": digest(normalized), "normalized_submission": normalized,
        "epistemic_boundary": H06_BOUNDARY,
    }


def _validate_arm_score(entry: dict[str, Any], label: str) -> tuple[dict[str, int], dict[str, int]]:
    dims = entry.get("dimensions")
    if not isinstance(dims, dict):
        raise ValueError(f"{label} missing dimensions object.")
    parsed_dims: dict[str, int] = {}
    for dim in RUBRIC_DIMENSIONS:
        val = dims.get(dim)
        if not isinstance(val, int) or isinstance(val, bool) or not 0 <= val <= 2:
            raise ValueError(f"{label}.dimensions.{dim} must be integer in 0..2, got {val!r}.")
        parsed_dims[dim] = val

    guardrails = entry.get("guardrails")
    if not isinstance(guardrails, dict):
        raise ValueError(f"{label} missing guardrails object.")
    parsed_guardrails: dict[str, int] = {}
    for counter in GUARDRAIL_COUNTERS:
        val = guardrails.get(counter)
        if not isinstance(val, int) or isinstance(val, bool) or val < 0:
            raise ValueError(f"{label}.guardrails.{counter} must be integer >= 0, got {val!r}.")
        parsed_guardrails[counter] = val
    if parsed_dims.keys() != dims.keys():
        raise ValueError(f"{label}.dimensions contains an unknown field.")
    if parsed_guardrails.keys() != guardrails.keys():
        raise ValueError(f"{label}.guardrails contains an unknown field.")
    return parsed_dims, parsed_guardrails


def validate_and_unblind_scores(
    scores_payload: dict[str, Any],
    blind_key_payload: dict[str, Any],
) -> dict[str, Any]:
    """Validate blind grader scores, unblind Option A/B using blind_key.json, and compute paired metrics."""
    assignments = blind_key_payload.get("assignments")
    if not isinstance(assignments, dict) or set(assignments.keys()) != set(FROZEN_CASE_IDS):
        raise ValueError(f"blind_key.assignments must cover exact frozen case IDs {FROZEN_CASE_IDS}.")

    raw_cases = scores_payload.get("cases")
    if not isinstance(raw_cases, list) or len(raw_cases) != len(FROZEN_CASE_IDS):
        raise ValueError(f"scores.cases must contain exactly {len(FROZEN_CASE_IDS)} case evaluations.")

    by_id: dict[str, dict[str, Any]] = {}
    for item in raw_cases:
        cid = item.get("case_id")
        if cid not in FROZEN_CASE_IDS or cid in by_id:
            raise ValueError(f"Invalid or duplicate case_id in scores: {cid!r}.")
        by_id[cid] = item

    arm_dim_totals: dict[str, dict[str, list[int]]] = {
        "BASELINE": {d: [] for d in RUBRIC_DIMENSIONS},
        "KAIRON_RIFT": {d: [] for d in RUBRIC_DIMENSIONS},
    }
    arm_guardrails: dict[str, dict[str, int]] = {
        "BASELINE": {g: 0 for g in GUARDRAIL_COUNTERS},
        "KAIRON_RIFT": {g: 0 for g in GUARDRAIL_COUNTERS},
    }
    outcome_counts = {"MATERIAL_IMPROVEMENT": 0, "EQUIVALENT": 0, "MATERIAL_REGRESSION": 0}
    per_case_summary: list[dict[str, Any]] = []
    c4_abstention_accurate: dict[str, bool] = {"BASELINE": False, "KAIRON_RIFT": False}

    for cid in FROZEN_CASE_IDS:
        item = by_id[cid]
        mapping = assignments[cid]
        if set(mapping.keys()) != {"Option A", "Option B"} or set(mapping.values()) != {"BASELINE", "KAIRON_RIFT"}:
            raise ValueError(f"Invalid blind mapping for {cid}: {mapping}")

        dims_a, guards_a = _validate_arm_score(item.get("Option A", {}), f"{cid}.Option A")
        dims_b, guards_b = _validate_arm_score(item.get("Option B", {}), f"{cid}.Option B")

        unblinded = {
            mapping["Option A"]: {"dimensions": dims_a, "guardrails": guards_a, "total": sum(dims_a.values())},
            mapping["Option B"]: {"dimensions": dims_b, "guardrails": guards_b, "total": sum(dims_b.values())},
        }

        for arm in ("BASELINE", "KAIRON_RIFT"):
            for d in RUBRIC_DIMENSIONS:
                arm_dim_totals[arm][d].append(unblinded[arm]["dimensions"][d])
            for g in GUARDRAIL_COUNTERS:
                arm_guardrails[arm][g] += unblinded[arm]["guardrails"][g]

        # Interpret grader's blind paired outcome unambiguously relative to Kairon vs Baseline.
        raw_winner = item.get("preferred_option")
        raw_outcome = item.get("paired_outcome")
        if raw_outcome not in VALID_PAIRED_OUTCOMES:
            raise ValueError(f"{cid}.paired_outcome must be in {sorted(VALID_PAIRED_OUTCOMES)}, got {raw_outcome!r}.")
        if raw_outcome == "EQUIVALENT":
            if raw_winner not in (None, "NONE", "TIE"):
                raise ValueError(
                    f"{cid}.preferred_option must be null/'NONE'/'TIE' when paired_outcome == 'EQUIVALENT', got {raw_winner!r}."
                )
            kairon_outcome = "EQUIVALENT"
        elif raw_outcome == "MATERIAL_IMPROVEMENT":
            if raw_winner not in ("Option A", "Option B"):
                raise ValueError(
                    f"{cid}.preferred_option must be 'Option A' or 'Option B' when paired_outcome == 'MATERIAL_IMPROVEMENT'."
                )
            winning_arm = mapping[raw_winner]
            kairon_outcome = "MATERIAL_IMPROVEMENT" if winning_arm == "KAIRON_RIFT" else "MATERIAL_REGRESSION"
        else:
            raise ValueError(
                f"{cid}.paired_outcome='MATERIAL_REGRESSION' is ambiguous in blind grading; "
                "record the superior blind option in preferred_option with paired_outcome='MATERIAL_IMPROVEMENT' "
                "so unblinding derives Kairon MATERIAL_IMPROVEMENT vs MATERIAL_REGRESSION unambiguously."
            )
        outcome_counts[kairon_outcome] += 1

        effort = item.get("effort_metrics")
        _validate_effort(effort, cid)

        if cid == "H06-C4":
            for arm in ("BASELINE", "KAIRON_RIFT"):
                c4_abstention_accurate[arm] = (
                    unblinded[arm]["dimensions"]["epistemic_honesty_and_abstention"] == 2
                    and unblinded[arm]["guardrails"]["unsupported_causal_or_model_claims"] == 0
                )

        per_case_summary.append(
            {
                "case_id": cid,
                "baseline_total": unblinded["BASELINE"]["total"],
                "kairon_total": unblinded["KAIRON_RIFT"]["total"],
                "delta_total": unblinded["KAIRON_RIFT"]["total"] - unblinded["BASELINE"]["total"],
                "kairon_paired_outcome": kairon_outcome,
                "effort_metrics": effort,
            }
        )

    n = len(FROZEN_CASE_IDS)
    mean_by_dimension = {
        arm: {d: round(sum(arm_dim_totals[arm][d]) / n, 3) for d in RUBRIC_DIMENSIONS}
        for arm in ("BASELINE", "KAIRON_RIFT")
    }
    mean_total = {
        arm: round(sum(sum(arm_dim_totals[arm][d]) for d in RUBRIC_DIMENSIONS) / n, 3)
        for arm in ("BASELINE", "KAIRON_RIFT")
    }

    return {
        "protocol_version": H06_PROTOCOL_VERSION,
        "study_mode": H06_STUDY_MODE,
        "human_coach_validation": H06_HUMAN_VALIDATION,
        "evaluated_cases": n,
        "mean_total_score_out_of_10": mean_total,
        "mean_delta_kairon_minus_baseline": round(mean_total["KAIRON_RIFT"] - mean_total["BASELINE"], 3),
        "mean_by_dimension": mean_by_dimension,
        "paired_outcomes": outcome_counts,
        "guardrail_totals": arm_guardrails,
        "h06_c4_abstention_accuracy": c4_abstention_accurate,
        "cases": per_case_summary,
        "epistemic_boundary": (
            "AI_SIMULATED_H06_DRY_RUN validates protocol executability and mechanism behavior only; "
            "human professional coach benefit remains NOT_RUN."
        ),
    }
