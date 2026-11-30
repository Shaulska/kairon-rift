"""Rebuild named synthetic schema examples; these are not match observations."""
from __future__ import annotations

import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIGEST = "sha256:" + "1" * 64
REFERENCE = {"immutable_context_id": "fixture-context-1", "context_hash": DIGEST}
CONDITION = {"condition_id": "river-vision", "expected": True, "description": "River vision is confirmed in the permitted perspective."}
CONTEXT = {
    "schema_version": "1.0", "workspace_id": "fixture-workspace", "branch_id": "main",
    "replay_session_id": "fixture-replay", "series_id": "fixture-series",
    "series_context_id": "fixture-series-context", "series_context_version": 1,
    "map_id": "fixture-map-1", "game_no": 1, "mode": "REPLAY", "ruleset_id": "fixture-rules-v1",
    "patch_id": None, "state_id": "fixture-state-1", "state_version": 0,
    "generation_id": "fixture-generation-1", "snapshot_hash": DIGEST,
    "as_of": "2026-11-30T12:10:00Z", "cursor_game_ms": 600000,
    "history_cutoff": "2026-11-30T12:00:00Z", "availability_basis": "synthetic_fixture",
    "perspective": {"kind": "TEAM", "team_id": "synthetic-team-a"},
    "visibility_scope": "synthetic-team-visible", "plan_id": "fixture-plan", "plan_version": 1,
    "opponent_belief_version": None, "feature_set_version": None, "model_bundle_version": None,
    "dataset_version": "synthetic-fixture-v1", "policy_id": "local-synthetic-v1", "policy_version": 1,
    "context_missing_reasons": {"patch_id": "NOT_ESTABLISHED", "opponent_belief_version": "NOT_ESTABLISHED", "feature_set_version": "NOT_IMPLEMENTED", "model_bundle_version": "NOT_VALIDATED"},
}
VALIDITY = {"clock_basis": "CONTEXT", "valid_until": None, "condition": "Recheck required conditions against the current context.", "state_dependency_ids": ["river-vision"], "model_use_gate": "NOT_ADMITTED"}
VALID = {
    "DecisionContext": CONTEXT,
    "ContextReference": REFERENCE,
    "CanonicalEvent": {
        "schema_version": "1.0", "event_id": "fixture-event-1", "event_revision": 1,
        "source_id": "synthetic-fixture", "source_session_id": "fixture-stream", "source_seq": 1,
        "correction_id": None, "license_id": "synthetic-owned-v1", "allowed_purposes": ["replay_demo"],
        "series_id": "fixture-series", "map_id": "fixture-map-1", "game_ms": 600000,
        "occurred_at": "2026-11-30T12:10:00Z", "received_at": "2026-11-30T12:10:01Z",
        "available_at": "2026-11-30T12:10:01Z", "ingest_at": "2026-11-30T12:10:01Z",
        "availability_basis": "synthetic_fixture", "event_type": "CONDITION_OBSERVED",
        "actor_id": None, "target_id": None, "coords": None, "visibility_mask": "synthetic-team-visible",
        "payload": {"condition_id": "river-vision", "value": True, "missing_reason": None},
        "lineage": ["synthetic-fixture-v1"], "missing_reasons": {"correction_id": "NOT_APPLICABLE", "actor_id": "NOT_APPLICABLE", "target_id": "NOT_APPLICABLE", "coords": "NOT_PROVIDED"},
    },
    "Ruleset": {
        "schema_version": "1.0", "ruleset_id": "fixture-rules-v1", "label": "Synthetic global history fixture",
        "semantic_version": "1.0.0", "provenance": "SYNTHETIC_FIXTURE", "verification_status": "UNVERIFIED",
        "source_references": [], "effective_scope": "Self-defined schema fixture; no tournament claim.",
        "engine_schema_version": "1.0", "validation_status": "NOT_RUN", "wins_required": 2, "max_games": 3,
        "champion_universe": [f"synthetic-champion-{number:02d}" for number in range(1, 31)],
        "disabled_champions": [],
        "draft_order": [{"team_id": "synthetic-team-a", "kind": "BAN"}, {"team_id": "synthetic-team-b", "kind": "BAN"}] + [{"team_id": team, "kind": "PICK"} for _ in range(5) for team in ["synthetic-team-a", "synthetic-team-b"]],
        "current_map_unique": True, "history_pick_scope": "BOTH_TEAMS", "history_ban_scope": "NONE",
        "history_eligibility": "CONFIRMED_COMPLETED",
    },
    "PlanRevision": {
        "schema_version": "1.0", "workspace_id": "fixture-workspace", "branch_id": "main",
        "plan_id": "fixture-plan", "plan_version": 1, "parent_version": None, "lifecycle": "ACTIVE",
        "author_kind": "HUMAN", "originating_context_ref": REFERENCE,
        "series_intent": "Preserve an explicit series plan through changing map conditions.",
        "map_objectives": ["Prepare river vision before the synthetic objective window."],
        "constraints": ["Proceed only when the required conditions are known."],
        "assumptions": ["This is a synthetic scenario."], "scenario_options": ["Prepare vision or defer the contest."],
        "timing_window_ids": ["fixture-window"], "evidence_ids": [], "change_reason": "Initial synthetic coach plan.",
        "activation": {"actor_id": "local-coach", "activated_at": "2026-11-30T12:00:00Z", "context_hash": DIGEST},
    },
    "TimingWindow": {
        "schema_version": "1.0", "window_id": "fixture-window", "plan_id": "fixture-plan", "plan_version": 1,
        "origin_context_ref": REFERENCE, "clock_basis": "GAME", "goal": "Prepare the accepted objective setup.",
        "opening_conditions": [CONDITION], "closing_conditions": [], "prerequisites": [CONDITION],
        "preparation_lead_time": 30000, "earliest_game_ms": 570000, "latest_game_ms": 630000,
        "expiry_condition": "The objective window has passed or a required condition is false.",
        "next_check": {"clock_basis": "GAME", "game_ms": 610000, "condition": "Recheck river vision."},
        "fallback": "Defer the contest and reassess the next window.", "evidence_ids": ["fixture-event-1"],
        "status": "OPEN", "missing_reasons": {},
    },
    "Recommendation": {
        "schema_version": "1.0", "recommendation_id": "fixture-recommendation", "revision": 1,
        "context_ref": REFERENCE, "plan_id": "fixture-plan", "plan_version": 1, "kind": "ACTION_OPTION",
        "goal": "Prepare the accepted objective setup.",
        "candidate_actions": [{"action_id": "prepare-vision", "label": "Prepare vision", "description": "Check the approach described in the active coach plan.", "action_basis": "PLAN_DERIVED", "prerequisites": [CONDITION], "evidence_ids": ["fixture-event-1"], "model_result_ids": [], "rule_id": None, "admission": "ADMITTED", "admission_reason_codes": []}],
        "prerequisites": [CONDITION], "timing_window_ids": ["fixture-window"], "evidence_ids": ["fixture-event-1"],
        "model_result_ids": [], "uncertainty_summary": "No validated outcome model is available.",
        "alternatives": ["Defer the contest."], "limitations": ["Plan-derived option; no measured win-rate effect."],
        "lifecycle": "ACTIVE", "validity": VALIDITY, "supersedes_id": None, "withdrawal_reason": None,
    },
    "ModelResult": {
        "schema_version": "1.0", "result_id": "fixture-result", "request_id": "fixture-request", "synthetic": True,
        "model_id": "M04", "model_version": "unvalidated", "context_ref": REFERENCE, "status": "NO_RECOMMENDATION",
        "target": "map_win", "target_definition_id": "map-win-proposed-v1", "estimate_kind": "PROBABILITY",
        "estimate": None, "uncertainty": None,
        "support": {"unit": "series", "n": None, "effective_n": None, "cutoff": None, "coverage": None, "support_groups": [], "missing_reasons": {"n": "NOT_MEASURED", "effective_n": "NOT_MEASURED", "cutoff": "NOT_ESTABLISHED", "coverage": "NOT_MEASURED"}},
        "evidence_ids": [], "evidence_class": None, "assumptions": [],
        "reason_codes": ["MODEL_NOT_VALIDATED", "MISSING_FIELDS"], "validity": VALIDITY,
    },
}


def write(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n")


def main() -> None:
    for name, payload in VALID.items():
        write(ROOT / "fixtures/valid" / f"{name}.json", payload)
    cases = []

    def invalid(case_id: str, contract: str, updates: list[tuple[list[str | int], object]], expected: str) -> None:
        payload = copy.deepcopy(VALID[contract])
        for path, value in updates:
            target = payload
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
        filename = case_id + ".json"
        write(ROOT / "fixtures/invalid" / filename, payload)
        cases.append({"id": case_id, "contract": contract, "file": filename, "expected_error": expected})

    invalid("E01-C01-bool-version", "DecisionContext", [(["state_version"], True)], "state_version")
    invalid("E01-C02-missing-reason", "DecisionContext", [(["context_missing_reasons"], {})], "missing reasons")
    invalid("E01-C03-observer-team", "DecisionContext", [(["perspective", "kind"], "OBSERVER")], "OBSERVER")
    invalid("E01-C04-future-cutoff", "DecisionContext", [(["history_cutoff"], "2026-11-30T12:11:00Z")], "history_cutoff")
    invalid("E01-C05-negative-cursor", "DecisionContext", [(["cursor_game_ms"], -1)], "cursor_game_ms")
    invalid("E01-C06-nested-extra", "CanonicalEvent", [(["payload", "final_outcome"], "synthetic-team-a")], "extra_forbidden")
    invalid("E01-C07-event-payload-mismatch", "CanonicalEvent", [(["event_type"], "MAP_ENDED")], "payload do not match")
    invalid("E01-C08-availability-before-event", "CanonicalEvent", [(["available_at"], "2026-11-30T12:09:59Z")], "availability cannot precede")
    invalid("E01-C09-fake-official-rules", "Ruleset", [(["verification_status"], "VERIFIED")], "official source")
    invalid("E01-C10-proposed-activation", "PlanRevision", [(["lifecycle"], "PROPOSED")], "proposed plan")
    invalid("E01-C11-reversed-window", "TimingWindow", [(["earliest_game_ms"], 700000)], "earliest_game_ms")
    invalid("E01-C12-two-contexts", "Recommendation", [(["context"], CONTEXT)], "exactly one")
    invalid("E01-C13-unbacked-model-action", "Recommendation", [(["candidate_actions", 0, "action_basis"], "MODEL_DERIVED")], "model_result_ids")
    invalid("E01-C14-probability-in-abstention", "ModelResult", [(["estimate"], {"kind": "PROBABILITY", "value": 0.7})], "abstention requires")
    invalid("E01-C15-probability-out-of-range", "ModelResult", [(["estimate"], {"kind": "PROBABILITY", "value": 1.1})], "less_than_equal")
    invalid("E01-C16-boolean-probability", "ModelResult", [(["estimate"], {"kind": "PROBABILITY", "value": True})], "finite JSON number")
    invalid("E01-C17-unqualified-time", "DecisionContext", [(["as_of"], "2026-11-30T12:10:00")], "as_of")
    invalid("E01-C18-duplicate-champion", "Ruleset", [(["champion_universe"], ["alpha", "alpha"])], "unique identities")
    write(ROOT / "fixtures/invalid/manifest.json", cases)


if __name__ == "__main__":
    main()
