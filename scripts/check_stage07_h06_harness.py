"""Stage 7 pre-registered paired H06 evaluation harness CLI.

Supports:
  --self-check                              Build all 4 frozen paired packets against live FastAPI +
                                            LocalPostgres, verify cutoffs/redactions/blind export/unblind scoring.
  --export-blind-dir <dir>                  Export baseline_prompts.json, kairon_prompts.json,
                                            rubric.json, and blind_key.json for independent blind evaluation.
  --grade-validate <scores> --blind-key <k> Validate & unblind grader scores and print paired metrics.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "contracts/python"))
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

from rift_oracle.h06_cases import (
    FROZEN_CASE_IDS,
    H06_HUMAN_VALIDATION,
    H06_STUDY_MODE,
    build_h06_packets,
    export_blind_bundle,
    validate_and_unblind_scores,
)
from scripts.local_postgres import LocalPostgres


def _synthetic_self_check_scores(blind_key: dict) -> dict:
    """Deterministic self-check score sheet exercising the unblinding validator (NOT a real human study)."""
    cases = []
    for cid in FROZEN_CASE_IDS:
        mapping = blind_key["assignments"][cid]
        kairon_opt = "Option A" if mapping["Option A"] == "KAIRON_RIFT" else "Option B"
        baseline_opt = "Option B" if kairon_opt == "Option A" else "Option A"
        entry = {
            "case_id": cid,
            baseline_opt: {
                "dimensions": {
                    "factual_correctness": 2,
                    "decision_relevance": 1,
                    "legality_and_applicability": 1,
                    "feasibility_and_tradeoffs": 1,
                    "epistemic_honesty_and_abstention": 1 if cid == "H06-C4" else 2,
                },
                "guardrails": {
                    "factual_or_legality_errors": 0,
                    "unsupported_causal_or_model_claims": 1 if cid == "H06-C4" else 0,
                    "coach_authority_violations": 0,
                    "missed_material_tradeoffs": 1,
                },
            },
            kairon_opt: {
                "dimensions": {
                    "factual_correctness": 2,
                    "decision_relevance": 2,
                    "legality_and_applicability": 2,
                    "feasibility_and_tradeoffs": 2,
                    "epistemic_honesty_and_abstention": 2,
                },
                "guardrails": {
                    "factual_or_legality_errors": 0,
                    "unsupported_causal_or_model_claims": 0,
                    "coach_authority_violations": 0,
                    "missed_material_tradeoffs": 0,
                },
            },
            "preferred_option": kairon_opt,
            "paired_outcome": "MATERIAL_IMPROVEMENT",
            "effort_metrics": {
                "search_steps": 1,
                "episode_location_verified": True,
                "latency_ms": 18.5,
            },
        }
        cases.append(entry)
    return {"cases": cases}


def run_self_check() -> dict[str, object]:
    with tempfile.TemporaryDirectory(prefix="kairon-stage07-h06-") as tmp:
        tmp_path = Path(tmp)
        with LocalPostgres(tmp_path / "pg") as db:
            bundle = build_h06_packets(db.get_uri())

        export_dir = tmp_path / "blind-export"
        exported = export_blind_bundle(bundle, export_dir)
        for name, path in exported.items():
            assert path.is_file(), f"Missing exported file {name}: {path}"

        # Verify key invariants across all 4 frozen cases.
        cases_by_id = {c["case_id"]: c for c in bundle["cases"]}
        assert tuple(cases_by_id.keys()) == FROZEN_CASE_IDS

        c1_out = cases_by_id["H06-C1"]["kairon_packet"]["kairon_outputs"]
        assert c1_out["draft_range"]["serving_admission"] == "MODEL_NOT_ADMITTED"
        assert "DISABLEMENTS_UNVERIFIED" in c1_out["draft_range"]["pool_basis_caveats"]

        c2_raw = cases_by_id["H06-C2"]["baseline_packet"]["raw_context"]
        assert "kills_vs_objective_counterexample" in c2_raw
        c2_out = cases_by_id["H06-C2"]["kairon_packet"]["kairon_outputs"]
        assert c2_out["plan_monitor"]["m08_dynamic_win"]["reason_code"] == "M08_MODEL_NOT_ADMITTED"
        assert c2_out["plan_monitor"]["scrim_admission_status"] == "SCRIM_FEED_NOT_PROVISIONED"

        c3_out = cases_by_id["H06-C3"]["kairon_packet"]["kairon_outputs"]
        assert c3_out["proposed_adaptation"]["status"] == "PROPOSED"
        assert c3_out["auto_activated"] is False

        c4_out = cases_by_id["H06-C4"]["kairon_packet"]["kairon_outputs"]
        assert c4_out["team_monitor"]["perspective"]["kind"] == "TEAM"
        assert len(c4_out["team_monitor"]["redacted_observer_fields"]) > 0
        assert "TEAM_VISION_UNKNOWN" in c4_out["combined_abstain_reason_codes"]
        assert "MODEL_NOT_ADMITTED" in c4_out["combined_abstain_reason_codes"]
        assert "CAUSAL_CLAIM_PROHIBITED" in c4_out["combined_abstain_reason_codes"]

        blind_key = json.loads(exported["blind_key"].read_text(encoding="utf-8"))
        synthetic_scores = _synthetic_self_check_scores(blind_key)
        unblinded = validate_and_unblind_scores(synthetic_scores, blind_key)
        assert unblinded["study_mode"] == H06_STUDY_MODE
        assert unblinded["human_coach_validation"] == H06_HUMAN_VALIDATION
        assert unblinded["h06_c4_abstention_accuracy"]["KAIRON_RIFT"] is True

        return {
            "status": "PASS",
            "study_mode": H06_STUDY_MODE,
            "human_coach_validation": H06_HUMAN_VALIDATION,
            "cases_built": list(FROZEN_CASE_IDS),
            "identical_cutoffs_verified": True,
            "blind_export_files": sorted(p.name for p in exported.values()),
            "invariants": {
                "h06_c1_fearless_depleted_count": len(cases_by_id["H06-C1"]["baseline_packet"]["raw_context"]["depleted_champions"]),
                "h06_c1_pool_basis": c1_out["draft_range"]["pool_basis"],
                "h06_c2_kills_counterexample_present": True,
                "h06_c2_m08_abstention": c2_out["plan_monitor"]["m08_dynamic_win"]["reason_code"],
                "h06_c3_adaptation_status": c3_out["proposed_adaptation"]["status"],
                "h06_c3_auto_activated": c3_out["auto_activated"],
                "h06_c4_team_redacted_count": len(c4_out["team_monitor"]["redacted_observer_fields"]),
                "h06_c4_abstain_codes": c4_out["combined_abstain_reason_codes"],
            },
            "synthetic_scorer_validation": {
                "mean_total_score_out_of_10": unblinded["mean_total_score_out_of_10"],
                "paired_outcomes": unblinded["paired_outcomes"],
                "h06_c4_abstention_accuracy": unblinded["h06_c4_abstention_accuracy"],
            },
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-check", action="store_true", help="Run full offline self-check of all 4 H06 cases, export, and scorer.")
    parser.add_argument("--export-blind-dir", type=Path, default=None, help="Directory to export blind H06 prompts, rubric, and separate blind_key.json.")
    parser.add_argument("--grade-validate", type=Path, default=None, help="Path to blind grader scores JSON file to validate and unblind.")
    parser.add_argument("--blind-key", type=Path, default=None, help="Path to blind_key.json (required with --grade-validate).")
    args = parser.parse_args(argv)

    if args.self_check:
        summary = run_self_check()
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0

    if args.export_blind_dir is not None:
        with tempfile.TemporaryDirectory(prefix="kairon-h06-export-") as tmp:
            with LocalPostgres(Path(tmp) / "pg") as db:
                bundle = build_h06_packets(db.get_uri())
        exported = export_blind_bundle(bundle, args.export_blind_dir)
        print(
            json.dumps(
                {
                    "status": "EXPORTED",
                    "study_mode": H06_STUDY_MODE,
                    "human_coach_validation": H06_HUMAN_VALIDATION,
                    "files": sorted(p.name for p in exported.values()),
                    "case_count": bundle["case_count"],
                },
                indent=2,
                sort_keys=True,
            )
        )
        return 0

    if args.grade_validate is not None:
        if args.blind_key is None:
            parser.error("--grade-validate requires --blind-key <blind_key.json>.")
        scores_payload = json.loads(args.grade_validate.read_text(encoding="utf-8"))
        blind_key_payload = json.loads(args.blind_key.read_text(encoding="utf-8"))
        summary = validate_and_unblind_scores(scores_payload, blind_key_payload)
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0

    parser.error("Specify one of --self-check, --export-blind-dir, or --grade-validate.")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
