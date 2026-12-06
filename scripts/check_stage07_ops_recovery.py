"""Stage 7 deterministic ops, patch-refresh, fault-recovery & gated-registry verification harness.

Runs wholly offline inside a temporary directory and prints a structured JSON summary stamped with:
  run_classification: "CONTROLLED_RECOVERY_HARNESS_PASS"
  unattended_24h_soak_status: "PENDING_DEPLOYMENT"
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
import json
import os
from pathlib import Path
import stat
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "contracts/python"))
sys.path.insert(0, str(ROOT / "backend"))

from rift_oracle.ops_runner import (
    GateEvaluationInput,
    IntakeBatch,
    IntakeFetchError,
    IntakeRecordInput,
    OpsRunner,
    SyntheticIntakeAdapter,
)


def run_recovery_harness() -> dict[str, object]:
    with tempfile.TemporaryDirectory(prefix="kairon-stage07-ops-") as tmp:
        state_dir = Path(tmp) / "ops-state"
        t0 = datetime(2026, 12, 4, 10, 0, 0, tzinfo=UTC)
        runner = OpsRunner(state_dir, mode="SYNTHETIC", stale_threshold_seconds=1800)

        # Verify SQLite file permissions (0o600).
        db_mode = stat.S_IMODE(os.stat(runner.db_path).st_mode)
        assert db_mode == 0o600, f"Expected 0o600 permissions on ops_state.sqlite, got {oct(db_mode)}"

        # 1. Incremental discovery + repeated poll = 0 duplicates.
        adapter = SyntheticIntakeAdapter(source_name="grid-central-synthetic")
        poll_1 = runner.poll_adapter(adapter, now_utc=t0, sleep_fn=lambda _: None)
        assert poll_1["admitted"] == 2
        assert poll_1["duplicates_skipped"] == 0

        # Force replay of identical page from None by creating a replaying adapter with same source_name
        # and also polling the existing adapter at advanced cursor.
        poll_2 = runner.poll_adapter(adapter, now_utc=t0 + timedelta(minutes=5), sleep_fn=lambda _: None)
        assert poll_2["admitted"] == 0
        assert poll_2["duplicates_skipped"] == 0

        replay_adapter = SyntheticIntakeAdapter(
            source_name="grid-central-synthetic",
            pages={
                "cursor-0002": IntakeBatch(
                    records=[
                        IntakeRecordInput(
                            series_id="syn-series-1001",
                            revision_id="rev-1",
                            payload={
                                "series_id": "syn-series-1001",
                                "format": "BO3",
                                "games": 2,
                                "patch": "16.22",
                                "status": "FINISHED",
                            },
                            published_at_utc="2026-11-28T18:00:00Z",
                            availability_time_utc="2026-11-29T18:00:00Z",
                            declared_patch="16.22",
                            tournament_scope="SYNTHETIC_CUP_SPLIT_A",
                            authorized=True,
                        ),
                    ],
                    next_cursor="cursor-0002",
                )
            },
        )
        poll_dup = runner.poll_adapter(replay_adapter, now_utc=t0 + timedelta(minutes=6), sleep_fn=lambda _: None)
        assert poll_dup["admitted"] == 0
        assert poll_dup["duplicates_skipped"] == 1
        assert runner.count_records(admission_status="ADMITTED") == 2

        # 2. Known patch pair diff, bindings, affected vs unaffected, edge cases, and AS_KNOWN_THEN cutoff.
        from_build, to_build = runner.patch_analyzer.seed_known_patch_pair()

        # Historical cutoff BEFORE 16.23.1 observation (2026-12-03T18:00:00Z) must NOT leak future change.
        historical_report = runner.patch_analyzer.analyze_patch_pair(
            from_build,
            to_build,
            as_of_cutoff_utc="2026-11-25T12:00:00Z",
            now_utc=t0,
        )
        assert historical_report.historical_cutoff_preserved is True
        assert len(historical_report.official_verified_changes) == 0
        assert all(not check.affected for check in historical_report.plan_window_checks)

        # Post-release cutoff sees verified Syndra E diff + affected/unaffected checks + insufficient support + bindings.
        current_report = runner.patch_analyzer.analyze_patch_pair(
            from_build,
            to_build,
            as_of_cutoff_utc="2026-12-04T10:00:00Z",
            observed_trends=[
                {
                    "change_id": "trend-syndra-early",
                    "champion_id": "Syndra",
                    "mechanic": "Pro mid pick share post-16.23",
                    "before_value": "24.0%",
                    "after_value": "18.5%",
                    "sample_size": 7,
                    "cutoff_utc": "2026-12-04T09:00:00Z",
                    "decision_link": "draft_mid_priority_pool",
                },
                {
                    "change_id": "trend-orianna-stable",
                    "champion_id": "Orianna",
                    "mechanic": "Pro mid blind-pick rate post-16.23",
                    "before_value": "31.0%",
                    "after_value": "31.5%",
                    "sample_size": 26,
                    "cutoff_utc": "2026-12-04T09:00:00Z",
                    "decision_link": "draft_mid_blind_pool",
                },
            ],
            series_inputs=[
                {
                    "series_id": "syn-series-1001",
                    "tournament_scope": "SYNTHETIC_CUP_SPLIT_A",
                    "declared_patch": "16.22",
                    "cutoff_utc": "2026-12-04T10:00:00Z",
                },
                {
                    "series_id": "syn-series-1002",
                    "tournament_scope": "SYNTHETIC_CUP_SPLIT_A",
                    "declared_patch": "16.23",
                    "cutoff_utc": "2026-12-04T10:00:00Z",
                },
                {
                    "series_id": "syn-series-late-dd",
                    "tournament_scope": "SYNTHETIC_CUP_SPLIT_B",
                    "declared_patch": "16.24",
                    "cutoff_utc": "2026-12-04T10:00:00Z",
                },
                {
                    "series_id": "syn-series-unknown-patch",
                    "tournament_scope": "SYNTHETIC_QUALIFIER",
                    "declared_patch": None,
                    "tournament_patch_verified": False,
                    "cutoff_utc": "2026-12-04T10:00:00Z",
                },
                {
                    "series_id": "syn-series-hotfix",
                    "tournament_scope": "SYNTHETIC_PLAYOFFS",
                    "declared_patch": "16.23",
                    "hotfix_active": True,
                    "cutoff_utc": "2026-12-04T10:00:00Z",
                },
            ],
            now_utc=t0,
        )
        assert len(current_report.official_verified_changes) == 1
        assert len(current_report.early_hypotheses) == 1
        assert any(c.affected for c in current_report.plan_window_checks)
        assert any(not c.affected for c in current_report.plan_window_checks)
        unresolved_trends = [t for t in current_report.later_observed_trends if not t.resolved]
        resolved_trends = [t for t in current_report.later_observed_trends if t.resolved]
        assert len(unresolved_trends) == 1 and "INSUFFICIENT_SUPPORT_UNRESOLVED" in (unresolved_trends[0].uncertainty_note or "")
        assert len(resolved_trends) == 1
        binding_map = {b.series_id: b.binding_status for b in current_report.series_bindings}
        assert binding_map["syn-series-1001"] == "VERIFIED"
        assert binding_map["syn-series-1002"] == "VERIFIED"
        assert binding_map["syn-series-late-dd"] == "PENDING_LATE_DDRAGON"
        assert binding_map["syn-series-unknown-patch"] == "PENDING_UNKNOWN_TOURNAMENT_PATCH"
        assert binding_map["syn-series-hotfix"] == "PENDING_HOTFIX"

        # 3. Fault injection: 429 retry/backoff, 401 expired auth alert, dropped connection,
        #    quarantine of partial & unauthorized inputs, stale state detection, and restart recovery.
        backoff_sleeps: list[float] = []
        adapter_429 = SyntheticIntakeAdapter(
            source_name="grid-central-synthetic",
            pages={
                "cursor-0002": IntakeBatch(
                    records=[
                        IntakeRecordInput(
                            series_id="syn-series-1003",
                            revision_id="rev-1",
                            payload={"series_id": "syn-series-1003", "patch": "16.23", "status": "FINISHED"},
                            published_at_utc="2026-12-03T12:00:00Z",
                            declared_patch="16.23",
                            authorized=True,
                        ),
                        IntakeRecordInput(
                            series_id="syn-series-partial",
                            revision_id="rev-1",
                            payload={"series_id": "syn-series-partial"},
                            published_at_utc="2026-12-03T12:30:00Z",
                            is_partial=True,
                            authorized=True,
                        ),
                        IntakeRecordInput(
                            series_id="syn-series-unauth",
                            revision_id="rev-1",
                            payload={"series_id": "syn-series-unauth"},
                            published_at_utc="2026-12-03T12:45:00Z",
                            authorized=False,
                        ),
                    ],
                    next_cursor="cursor-0003",
                )
            },
            faults=[
                IntakeFetchError("RATE_LIMITED_429", "429 Too Many Requests", retry_after_seconds=2.5),
            ],
        )
        res_429 = runner.poll_adapter(
            adapter_429,
            now_utc=t0 + timedelta(minutes=10),
            max_retries=2,
            sleep_fn=backoff_sleeps.append,
        )
        assert res_429["status"] == "HEALTHY"
        assert res_429["retries"] == 1
        assert backoff_sleeps == [2.5]
        assert res_429["admitted"] == 1
        assert res_429["quarantined"] == 2
        assert any(a.code == "RATE_LIMITED_429" for a in res_429["alerts"])
        assert sum(1 for a in res_429["alerts"] if a.code == "QUARANTINED_INPUT") == 2

        # 401 expired credential alert (must NOT silently swallow).
        adapter_401 = SyntheticIntakeAdapter(
            source_name="grid-series-state-authcheck",
            feed_kind="GRID_SERIES_STATE",
            faults=[IntakeFetchError("AUTH_EXPIRED_401", "Simulated 401 expired Open Access key.")],
        )
        res_401 = runner.poll_adapter(adapter_401, now_utc=t0 + timedelta(minutes=11), sleep_fn=lambda _: None)
        assert res_401["status"] == "AUTH_BLOCKED"
        assert res_401["error_code"] == "AUTH_EXPIRED_401"
        assert any(a.code == "AUTH_EXPIRED_401" for a in res_401["alerts"])

        # Dropped connection (NETWORK_DROP) followed by simulated process restart catch-up.
        adapter_drop = SyntheticIntakeAdapter(
            source_name="grid-central-synthetic",
            faults=[
                IntakeFetchError("NETWORK_DROP", "Simulated TCP reset 1"),
                IntakeFetchError("NETWORK_DROP", "Simulated TCP reset 2"),
            ],
        )
        res_drop = runner.poll_adapter(
            adapter_drop,
            now_utc=t0 + timedelta(minutes=12),
            max_retries=1,
            sleep_fn=lambda _: None,
        )
        assert res_drop["status"] == "DEGRADED"
        assert any(a.code == "NETWORK_DROP" for a in res_drop["alerts"])

        # Simulate process restart: new OpsRunner instance pointing at same state_dir resumes from cursor-0003!
        restarted_runner = OpsRunner(state_dir, mode="SYNTHETIC", stale_threshold_seconds=1800)
        catchup_adapter = SyntheticIntakeAdapter(
            source_name="grid-central-synthetic",
            pages={
                "cursor-0003": IntakeBatch(
                    records=[
                        IntakeRecordInput(
                            series_id="syn-series-1004",
                            revision_id="rev-1",
                            payload={"series_id": "syn-series-1004", "patch": "16.23", "status": "FINISHED"},
                            published_at_utc="2026-12-03T16:00:00Z",
                            declared_patch="16.23",
                            authorized=True,
                        ),
                    ],
                    next_cursor="cursor-0004",
                )
            },
        )
        res_catchup = restarted_runner.poll_adapter(
            catchup_adapter,
            now_utc=t0 + timedelta(minutes=15),
            sleep_fn=lambda _: None,
        )
        assert res_catchup["status"] == "HEALTHY"
        assert res_catchup["admitted"] == 1
        assert restarted_runner.count_records(admission_status="ADMITTED") == 4
        assert restarted_runner.count_records(admission_status="QUARANTINED") == 2

        # Stale state detection after advancing clock beyond threshold (1800s).
        stale_alerts = restarted_runner.check_stale_state(now_utc=t0 + timedelta(hours=2))
        assert any(a.code == "STALE_STATE" for a in stale_alerts)

        # 4. Continuous improvement loop: frozen prequential refresh -> gated candidate block -> rollback & snapshot preservation.
        weights_v1 = "sha256:" + "a" * 64
        weights_v2 = "sha256:" + "b" * 64
        reg = restarted_runner.model_registry
        reg.register_model(
            model_id="M02_L2_cond",
            version="v1.0-synthetic-admitted",
            target_domain="draft_next_action",
            patch_domain="16.22-16.23",
            weights_sha256=weights_v1,
            dataset_version="syn-ds-v1",
            feature_version="m02-10feat-v1",
            as_of_cutoff_utc="2026-12-03T00:00:00Z",
            status="EXPERIMENTAL",
            now_utc=t0,
        )
        # Promote v1.0 in controlled harness to verify prior-version fallback and rollback, then roll back to MODEL_NOT_ADMITTED.
        promo_v1 = reg.evaluate_and_gate_promotion(
            "M02_L2_cond",
            "v1.0-synthetic-admitted",
            GateEvaluationInput(
                provenance_verified=True,
                target_data_valid=True,
                temporal_split_ok=True,
                leakage_free=True,
                delta_log_loss=-0.72,
                ece=0.025,
                multiclass_calibration_verified=True,
                coverage=0.98,
                support_series=56,
                subgroup_guardrails_passed=True,
                p95_latency_ms=17.3,
                independent_review_completed=True,
            ),
            now_utc=t0 + timedelta(minutes=20),
        )
        assert promo_v1.decision == "ADMITTED"
        snap_id = reg.record_calculation_snapshot(
            model_id="M02_L2_cond",
            model_version="v1.0-synthetic-admitted",
            context_hash="sha256:" + "c" * 64,
            output={"top_candidate": "C02", "probability": 0.41},
            now_utc=t0 + timedelta(minutes=21),
        )

        # Frozen-parameter prequential refresh: updates counts without altering weights_sha256 or status.
        refreshed = reg.refresh_prequential_state(
            "M02_L2_cond",
            "v1.0-synthetic-admitted",
            new_observations_count=4,
            prior_delta={"Syndra": 2},
            now_utc=t0 + timedelta(minutes=22),
        )
        assert refreshed.weights_sha256 == weights_v1
        assert refreshed.frozen_parameters is True
        assert refreshed.prequential_updates_count == 1
        assert refreshed.status == "VALIDATED_FOR_SPECIFIC_USE"

        # Candidate v2.0 fails G4 (calibration), G6 (subgroup guardrails), and G8 (independent review) -> BLOCKED!
        reg.register_model(
            model_id="M02_L2_cond",
            version="v2.0-candidate",
            target_domain="draft_next_action",
            patch_domain="16.22-16.23",
            weights_sha256=weights_v2,
            dataset_version="syn-ds-v2",
            feature_version="m02-10feat-v2",
            as_of_cutoff_utc="2026-12-04T00:00:00Z",
            status="EXPERIMENTAL",
            now_utc=t0 + timedelta(minutes=25),
        )
        blocked_v2 = reg.evaluate_and_gate_promotion(
            "M02_L2_cond",
            "v2.0-candidate",
            GateEvaluationInput(
                provenance_verified=True,
                target_data_valid=True,
                temporal_split_ok=True,
                leakage_free=True,
                delta_log_loss=-0.83,
                ece=0.095,
                multiclass_calibration_verified=False,
                coverage=0.96,
                support_series=56,
                subgroup_guardrails_passed=False,
                p95_latency_ms=19.2,
                independent_review_completed=False,
            ),
            now_utc=t0 + timedelta(minutes=26),
        )
        assert blocked_v2.decision == "BLOCKED"
        assert set(blocked_v2.failed_gates) == {"G4", "G6", "G8"}
        assert blocked_v2.active_version == "v1.0-synthetic-admitted"
        assert blocked_v2.fallback_mode == "PRIOR_ADMITTED_VERSION"

        # Rollback v1.0 -> DESCRIPTIVE_PLAN_ONLY / MODEL_NOT_ADMITTED, preserving original calculation snapshot!
        rollback = reg.rollback_model(
            "M02_L2_cond",
            target_version=None,
            reason="Controlled Stage 7 fallback verification back to MODEL_NOT_ADMITTED.",
            now_utc=t0 + timedelta(minutes=30),
        )
        assert rollback.decision == "ROLLED_BACK"
        assert rollback.active_version is None
        assert rollback.fallback_mode == "DESCRIPTIVE_PLAN_ONLY"
        assert rollback.serving_admission == "MODEL_NOT_ADMITTED"

        preserved_snap = reg.read_calculation_snapshot(snap_id)
        assert preserved_snap is not None
        assert preserved_snap["model_version"] == "v1.0-synthetic-admitted"
        assert preserved_snap["output"]["top_candidate"] == "C02"

        health = restarted_runner.build_health_response(now_utc=t0 + timedelta(minutes=31))
        assert health.unattended_24h_soak_status == "PENDING_DEPLOYMENT"
        assert health.serving_admission_summary == "MODEL_NOT_ADMITTED"
        assert health.scrim_admission_status == "SCRIM_FEED_NOT_PROVISIONED"
        assert health.m08_serving_admission == "M08_MODEL_NOT_ADMITTED"
        assert str(state_dir) not in health.model_dump_json()

        return {
            "status": "PASS",
            "run_classification": "CONTROLLED_RECOVERY_HARNESS_PASS",
            "unattended_24h_soak_status": "PENDING_DEPLOYMENT",
            "human_coach_validation": "NOT_RUN",
            "db_permissions_octal": oct(db_mode),
            "intake_checks": {
                "admitted_series_total": restarted_runner.count_records(admission_status="ADMITTED"),
                "quarantined_records_total": restarted_runner.count_records(admission_status="QUARANTINED"),
                "duplicates_skipped_on_repeat": poll_dup["duplicates_skipped"],
                "rate_limit_429_retries": res_429["retries"],
                "auth_expired_401_blocked": res_401["status"] == "AUTH_BLOCKED",
                "network_drop_degraded": res_drop["status"] == "DEGRADED",
                "restart_catchup_admitted": res_catchup["admitted"],
                "stale_state_alerts_emitted": len(stale_alerts),
            },
            "patch_checks": {
                "patch_pair": f"{from_build}->{to_build}",
                "historical_cutoff_official_changes": len(historical_report.official_verified_changes),
                "current_cutoff_official_changes": len(current_report.official_verified_changes),
                "early_hypotheses": len(current_report.early_hypotheses),
                "unresolved_insufficient_support_trends": len(unresolved_trends),
                "resolved_trends": len(resolved_trends),
                "affected_plan_checks": sum(1 for c in current_report.plan_window_checks if c.affected),
                "unaffected_plan_checks": sum(1 for c in current_report.plan_window_checks if not c.affected),
                "series_bindings": binding_map,
            },
            "registry_checks": {
                "prequential_weights_frozen": refreshed.weights_sha256 == weights_v1 and refreshed.frozen_parameters,
                "prequential_updates_count": refreshed.prequential_updates_count,
                "blocked_candidate_decision": blocked_v2.decision,
                "blocked_candidate_failed_gates": blocked_v2.failed_gates,
                "rollback_fallback_mode": rollback.fallback_mode,
                "rollback_serving_admission": rollback.serving_admission,
                "historical_calculation_snapshot_preserved": preserved_snap["output"]["top_candidate"] == "C02",
            },
            "health_summary": {
                "status": health.status,
                "mode": health.mode,
                "serving_admission_summary": health.serving_admission_summary,
                "active_alert_codes": sorted({a.code for a in health.active_alerts}),
                "path_leak_detected": str(state_dir) in health.model_dump_json(),
            },
        }


def main() -> int:
    summary = run_recovery_harness()
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
