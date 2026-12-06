"""Stage 7 acceptance tests: autonomous ops intake, fault recovery, patch diff, gated model registry, /v1/ops/health, and paired H06 kit."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
import json
import os
from pathlib import Path
import secrets
import stat

from fastapi.testclient import TestClient
import pytest

from rift_oracle.app import create_app
from rift_oracle.auth import hash_token
from rift_oracle.h06_cases import (
    FROZEN_CASE_IDS,
    H06_HUMAN_VALIDATION,
    H06_STUDY_MODE,
    build_h06_packets,
    export_blind_bundle,
    validate_and_unblind_scores,
)
from rift_oracle.ops_runner import (
    GateEvaluationInput,
    GridSeriesStateIntakeAdapter,
    IntakeBatch,
    IntakeFetchError,
    IntakeRecordInput,
    OpsRunner,
    RiotDataDragonIntakeAdapter,
    SyntheticIntakeAdapter,
)


def _shared_auth_config() -> tuple[dict[str, object], dict[str, str]]:
    tokens = {
        "coach": secrets.token_urlsafe(24),
        "analyst": secrets.token_urlsafe(24),
        "viewer": secrets.token_urlsafe(24),
    }
    cfg = {
        "session_secret": secrets.token_hex(32),
        "accounts": [
            {
                "actor_id": "coach-ops-1",
                "display_name": "Head Coach",
                "team_id": "team-aurora",
                "role": "COACH",
                "token": tokens["coach"],
            },
            {
                "actor_id": "analyst-ops-1",
                "display_name": "Lead Analyst",
                "team_id": "team-aurora",
                "role": "ANALYST",
                "token_sha256": hash_token(tokens["analyst"]),
            },
            {
                "actor_id": "viewer-ops-1",
                "display_name": "Observer",
                "team_id": "team-aurora",
                "role": "VIEWER",
                "token": tokens["viewer"],
            },
        ],
    }
    return cfg, tokens


def test_idempotent_cursor_intake_zero_duplicates_and_restart_persistence(tmp_path: Path):
    state_dir = tmp_path / "ops"
    t0 = datetime(2026, 12, 4, 12, 0, 0, tzinfo=UTC)
    runner = OpsRunner(state_dir, mode="SYNTHETIC")

    # Verify restricted SQLite file permissions (0o600).
    assert stat.S_IMODE(os.stat(runner.db_path).st_mode) == 0o600

    adapter = SyntheticIntakeAdapter(source_name="grid-central-test")
    first = runner.poll_adapter(adapter, now_utc=t0, sleep_fn=lambda _: None)
    assert first["admitted"] == 2
    assert first["duplicates_skipped"] == 0

    # Polling again at advanced cursor yields zero new records and zero duplicates.
    second = runner.poll_adapter(adapter, now_utc=t0 + timedelta(minutes=5), sleep_fn=lambda _: None)
    assert second["admitted"] == 0
    assert second["duplicates_skipped"] == 0

    # Replaying an already-seen record at the current cursor is deduplicated by (source, series, revision, sha256).
    replay = SyntheticIntakeAdapter(
        source_name="grid-central-test",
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
                    ),
                ],
                next_cursor="cursor-0002",
            )
        },
    )
    dup = runner.poll_adapter(replay, now_utc=t0 + timedelta(minutes=6), sleep_fn=lambda _: None)
    assert dup["admitted"] == 0
    assert dup["duplicates_skipped"] == 1
    assert runner.count_records(admission_status="ADMITTED") == 2

    # Simulate process restart: new OpsRunner resumes cleanly from persisted cursor-0002.
    restarted = OpsRunner(state_dir, mode="SYNTHETIC")
    next_page = SyntheticIntakeAdapter(
        source_name="grid-central-test",
        pages={
            "cursor-0002": IntakeBatch(
                records=[
                    IntakeRecordInput(
                        series_id="syn-series-1003",
                        revision_id="rev-1",
                        payload={"series_id": "syn-series-1003", "patch": "16.23", "status": "FINISHED"},
                        published_at_utc="2026-12-03T12:00:00Z",
                        declared_patch="16.23",
                    )
                ],
                next_cursor="cursor-0003",
            )
        },
    )
    resumed = restarted.poll_adapter(next_page, now_utc=t0 + timedelta(minutes=10), sleep_fn=lambda _: None)
    assert resumed["admitted"] == 1
    assert restarted.count_records(admission_status="ADMITTED") == 3

    # Verify +24h default embargo availability_time_utc on syn-series-1003.
    recs = {r["series_id"]: r for r in restarted.list_intake_records()}
    assert recs["syn-series-1003"]["availability_time_utc"] == "2026-12-04T12:00:00Z"


def test_fault_injection_429_401_network_drop_quarantine_and_stale_state(tmp_path: Path):
    state_dir = tmp_path / "ops-faults"
    t0 = datetime(2026, 12, 4, 14, 0, 0, tzinfo=UTC)
    runner = OpsRunner(state_dir, mode="SYNTHETIC", stale_threshold_seconds=600)

    # 1. 429 retry/backoff succeeds on second attempt + quarantines partial & unauthorized records.
    sleeps: list[float] = []
    adapter_429 = SyntheticIntakeAdapter(
        source_name="feed-429",
        pages={
            None: IntakeBatch(
                records=[
                    IntakeRecordInput(
                        series_id="syn-ok-1",
                        revision_id="rev-1",
                        payload={"ok": True},
                        published_at_utc="2026-12-03T10:00:00Z",
                    ),
                    IntakeRecordInput(
                        series_id="syn-partial-1",
                        revision_id="rev-1",
                        payload={"truncated": True},
                        published_at_utc="2026-12-03T10:05:00Z",
                        is_partial=True,
                    ),
                    IntakeRecordInput(
                        series_id="syn-unauth-1",
                        revision_id="rev-1",
                        payload={"private": True},
                        published_at_utc="2026-12-03T10:10:00Z",
                        authorized=False,
                    ),
                ],
                next_cursor="c-1",
            )
        },
        faults=[IntakeFetchError("RATE_LIMITED_429", "Too many requests", retry_after_seconds=3.0)],
    )
    res_429 = runner.poll_adapter(adapter_429, now_utc=t0, max_retries=2, sleep_fn=sleeps.append)
    assert res_429["status"] == "HEALTHY"
    assert res_429["retries"] == 1
    assert sleeps == [3.0]
    assert res_429["admitted"] == 1
    assert res_429["quarantined"] == 2
    assert any(a.code == "RATE_LIMITED_429" for a in res_429["alerts"])
    assert sum(1 for a in res_429["alerts"] if a.code == "QUARANTINED_INPUT") == 2

    recs = {r["series_id"]: r for r in runner.list_intake_records()}
    assert recs["syn-partial-1"]["admission_status"] == "QUARANTINED"
    assert recs["syn-partial-1"]["quarantine_reason"] == "PARTIAL_PAYLOAD_QUARANTINED"
    assert recs["syn-unauth-1"]["admission_status"] == "QUARANTINED"
    assert recs["syn-unauth-1"]["quarantine_reason"] == "UNAUTHORIZED_SOURCE_RECORD"

    # 2. 401 expired auth alert is never silently swallowed (also verify GridSeriesStateIntakeAdapter missing key).
    grid_missing_key = GridSeriesStateIntakeAdapter(series_id="3", api_key="")
    res_401 = runner.poll_adapter(grid_missing_key, now_utc=t0 + timedelta(minutes=1), sleep_fn=lambda _: None)
    assert res_401["status"] == "AUTH_BLOCKED"
    assert res_401["error_code"] == "AUTH_EXPIRED_401"
    assert any(a.code == "AUTH_EXPIRED_401" for a in res_401["alerts"])

    # 3. Network drop degrades feed without losing cursor.
    drop_adapter = SyntheticIntakeAdapter(
        source_name="feed-drop",
        faults=[
            IntakeFetchError("NETWORK_DROP", "TCP reset"),
            IntakeFetchError("NETWORK_DROP", "TCP reset"),
        ],
    )
    res_drop = runner.poll_adapter(drop_adapter, now_utc=t0 + timedelta(minutes=2), max_retries=1, sleep_fn=lambda _: None)
    assert res_drop["status"] == "DEGRADED"
    assert any(a.code == "NETWORK_DROP" for a in res_drop["alerts"])

    # 4. Stale state alert when advancing clock past threshold (600s).
    stale_alerts = runner.check_stale_state(now_utc=t0 + timedelta(minutes=20))
    assert any(a.code == "STALE_STATE" and a.source_name == "feed-429" for a in stale_alerts)

    # 5. RiotDataDragonIntakeAdapter offline versions_fetcher test (no network call).
    dd_adapter = RiotDataDragonIntakeAdapter(
        source_name="riot-dd-offline",
        versions_fetcher=lambda: json.dumps(["16.23.1", "16.22.1"]).encode("utf-8"),
    )
    dd_res = runner.poll_adapter(dd_adapter, now_utc=t0 + timedelta(minutes=3), sleep_fn=lambda _: None)
    assert dd_res["status"] == "HEALTHY"
    assert dd_res["admitted"] == 1


def test_patch_pair_diff_bindings_edge_cases_and_historical_cutoff(tmp_path: Path):
    runner = OpsRunner(tmp_path / "ops-patch", mode="SYNTHETIC")
    from_build, to_build = runner.patch_analyzer.seed_known_patch_pair()

    # Historical AS_KNOWN_THEN cutoff before 16.23.1 release (2026-12-03T18:00:00Z) excludes future changes.
    historical = runner.patch_analyzer.analyze_patch_pair(
        from_build,
        to_build,
        as_of_cutoff_utc="2026-11-26T00:00:00Z",
    )
    assert historical.historical_cutoff_preserved is True
    assert historical.official_verified_changes == []
    assert historical.early_hypotheses == []
    assert all(not check.affected for check in historical.plan_window_checks)

    # Current cutoff separates official_verified_changes, early_hypotheses, and later_observed_trends.
    current = runner.patch_analyzer.analyze_patch_pair(
        from_build,
        to_build,
        as_of_cutoff_utc="2026-12-04T12:00:00Z",
        observed_trends=[
            {
                "change_id": "trend-small-n",
                "champion_id": "Syndra",
                "mechanic": "Early pro mid pick rate shift",
                "before_value": "25%",
                "after_value": "19%",
                "sample_size": 6,
                "cutoff_utc": "2026-12-04T10:00:00Z",
            },
            {
                "change_id": "trend-sufficient-n",
                "champion_id": "Orianna",
                "mechanic": "Mid blind-pick frequency",
                "before_value": "30%",
                "after_value": "31%",
                "sample_size": 25,
                "cutoff_utc": "2026-12-04T10:00:00Z",
            },
            {
                "change_id": "trend-future-leak",
                "champion_id": "Syndra",
                "mechanic": "Post-cutoff future observation",
                "sample_size": 50,
                "cutoff_utc": "2026-12-06T00:00:00Z",
            },
        ],
        series_inputs=[
            {"series_id": "s-verified", "declared_patch": "16.23", "cutoff_utc": "2026-12-04T12:00:00Z"},
            {"series_id": "s-late-dd", "declared_patch": "16.24", "cutoff_utc": "2026-12-04T12:00:00Z"},
            {
                "series_id": "s-unknown",
                "declared_patch": None,
                "tournament_patch_verified": False,
                "cutoff_utc": "2026-12-04T12:00:00Z",
            },
            {
                "series_id": "s-hotfix",
                "declared_patch": "16.23",
                "hotfix_active": True,
                "cutoff_utc": "2026-12-04T12:00:00Z",
            },
        ],
    )
    assert current.serving_admission == "MODEL_NOT_ADMITTED"
    assert len(current.official_verified_changes) == 1
    assert current.official_verified_changes[0].tier == "OFFICIAL_VERIFIED_CHANGE"
    assert current.official_verified_changes[0].before_value == "15s"
    assert current.official_verified_changes[0].after_value == "17s"

    assert len(current.early_hypotheses) == 1
    assert current.early_hypotheses[0].tier == "EARLY_HYPOTHESIS"

    # Future trend is excluded by cutoff; small-n trend is unresolved; n>=20 trend is resolved.
    assert len(current.later_observed_trends) == 2
    by_trend = {t.change_id: t for t in current.later_observed_trends}
    assert by_trend["trend-small-n"].resolved is False
    assert by_trend["trend-small-n"].after_value == "UNRESOLVED_INSUFFICIENT_SUPPORT"
    assert by_trend["trend-sufficient-n"].resolved is True

    # One affected plan/window check and one unaffected comparison.
    assert any(c.affected for c in current.plan_window_checks)
    assert any(not c.affected for c in current.plan_window_checks)

    bindings = {b.series_id: b for b in current.series_bindings}
    assert bindings["s-verified"].binding_status == "VERIFIED"
    assert bindings["s-verified"].verified_build == "16.23.1"
    assert bindings["s-late-dd"].binding_status == "PENDING_LATE_DDRAGON"
    assert bindings["s-unknown"].binding_status == "PENDING_UNKNOWN_TOURNAMENT_PATCH"
    assert bindings["s-unknown"].verified_build is None
    assert bindings["s-hotfix"].binding_status == "PENDING_HOTFIX"

    sync = runner.patch_analyzer.sync_status()
    assert sync.bound_series_count == 1
    assert sync.pending_series_count == 3
    assert sync.late_ddragon_release_count == 1
    assert sync.unknown_tournament_patch_count == 1
    assert sync.pending_hotfix_count == 1


def test_prequential_frozen_refresh_gated_promotion_block_and_rollback(tmp_path: Path):
    runner = OpsRunner(tmp_path / "ops-registry", mode="SYNTHETIC")
    reg = runner.model_registry
    t0 = datetime(2026, 12, 4, 15, 0, 0, tzinfo=UTC)
    w1 = "sha256:" + "1" * 64
    w2 = "sha256:" + "2" * 64

    # Register v1 candidate and fail G4/G6/G8 -> blocked with DESCRIPTIVE_PLAN_ONLY / MODEL_NOT_ADMITTED fallback.
    reg.register_model(
        model_id="M02_L2_cond",
        version="v1.0-unvalidated",
        target_domain="draft_next_action",
        patch_domain="16.23",
        weights_sha256=w1,
        dataset_version="ds-1",
        feature_version="feat-1",
        as_of_cutoff_utc="2026-12-03T00:00:00Z",
        status="PROPOSED",
        now_utc=t0,
    )
    blocked_initial = reg.evaluate_and_gate_promotion(
        "M02_L2_cond",
        "v1.0-unvalidated",
        GateEvaluationInput(
            provenance_verified=True,
            target_data_valid=True,
            temporal_split_ok=True,
            leakage_free=True,
            delta_log_loss=-0.75,
            ece=0.08,
            multiclass_calibration_verified=False,
            coverage=0.95,
            support_series=56,
            subgroup_guardrails_passed=False,
            p95_latency_ms=18.0,
            independent_review_completed=False,
        ),
        now_utc=t0 + timedelta(minutes=1),
    )
    assert blocked_initial.decision == "BLOCKED"
    assert blocked_initial.failed_gates == ["G4", "G6", "G8"]
    assert blocked_initial.active_version is None
    assert blocked_initial.fallback_mode == "DESCRIPTIVE_PLAN_ONLY"
    assert blocked_initial.serving_admission == "MODEL_NOT_ADMITTED"

    # Prequential refresh updates runtime counts while keeping weights_sha256 frozen and status unchanged.
    refreshed = reg.refresh_prequential_state(
        "M02_L2_cond",
        "v1.0-unvalidated",
        new_observations_count=12,
        prior_delta={"C01": 3},
        now_utc=t0 + timedelta(minutes=2),
    )
    assert refreshed.weights_sha256 == w1
    assert refreshed.frozen_parameters is True
    assert refreshed.prequential_updates_count == 1
    assert refreshed.status == "EXPERIMENTAL"

    # Now promote a passing v1.1 candidate to test prior-version fallback & deterministic rollback.
    reg.register_model(
        model_id="M02_L2_cond",
        version="v1.1-admitted",
        target_domain="draft_next_action",
        patch_domain="16.23",
        weights_sha256=w1,
        dataset_version="ds-1.1",
        feature_version="feat-1",
        as_of_cutoff_utc="2026-12-03T12:00:00Z",
        status="EXPERIMENTAL",
        now_utc=t0 + timedelta(minutes=3),
    )
    admitted = reg.evaluate_and_gate_promotion(
        "M02_L2_cond",
        "v1.1-admitted",
        GateEvaluationInput(
            provenance_verified=True,
            target_data_valid=True,
            temporal_split_ok=True,
            leakage_free=True,
            delta_log_loss=-0.80,
            ece=0.02,
            multiclass_calibration_verified=True,
            coverage=0.98,
            support_series=60,
            subgroup_guardrails_passed=True,
            p95_latency_ms=15.0,
            independent_review_completed=True,
        ),
        now_utc=t0 + timedelta(minutes=4),
    )
    assert admitted.decision == "ADMITTED"
    assert admitted.resulting_status == "VALIDATED_FOR_SPECIFIC_USE"

    calc_id = reg.record_calculation_snapshot(
        model_id="M02_L2_cond",
        model_version="v1.1-admitted",
        context_hash="sha256:" + "d" * 64,
        output={"candidate": "C03", "p": 0.37},
        now_utc=t0 + timedelta(minutes=5),
    )

    # Candidate v2.0 fails G8 -> blocked, retaining v1.1-admitted as active_version.
    reg.register_model(
        model_id="M02_L2_cond",
        version="v2.0-candidate",
        target_domain="draft_next_action",
        patch_domain="16.23",
        weights_sha256=w2,
        dataset_version="ds-2",
        feature_version="feat-2",
        as_of_cutoff_utc="2026-12-04T00:00:00Z",
        status="EXPERIMENTAL",
        now_utc=t0 + timedelta(minutes=6),
    )
    blocked_v2 = reg.evaluate_and_gate_promotion(
        "M02_L2_cond",
        "v2.0-candidate",
        GateEvaluationInput(
            provenance_verified=True,
            target_data_valid=True,
            temporal_split_ok=True,
            leakage_free=True,
            delta_log_loss=-0.84,
            ece=0.02,
            multiclass_calibration_verified=True,
            coverage=0.98,
            support_series=60,
            subgroup_guardrails_passed=True,
            p95_latency_ms=16.0,
            independent_review_completed=False,
        ),
        now_utc=t0 + timedelta(minutes=7),
    )
    assert blocked_v2.decision == "BLOCKED"
    assert blocked_v2.failed_gates == ["G8"]
    assert blocked_v2.active_version == "v1.1-admitted"
    assert blocked_v2.fallback_mode == "PRIOR_ADMITTED_VERSION"

    # Diagnostic artifacts persisted for both blocked decisions.
    decisions = reg.list_promotion_decisions("M02_L2_cond")
    assert len(decisions) == 3
    assert any(d["diagnostic_artifact_id"] == blocked_v2.diagnostic_artifact_id for d in decisions)

    # Rollback to DESCRIPTIVE_PLAN_ONLY / MODEL_NOT_ADMITTED preserves historical calculation snapshot.
    rb = reg.rollback_model("M02_L2_cond", target_version=None, reason="Post-patch drift rollback")
    assert rb.decision == "ROLLED_BACK"
    assert rb.active_version is None
    assert rb.fallback_mode == "DESCRIPTIVE_PLAN_ONLY"
    assert rb.serving_admission == "MODEL_NOT_ADMITTED"

    snap = reg.read_calculation_snapshot(calc_id)
    assert snap is not None
    assert snap["model_version"] == "v1.1-admitted"
    assert snap["output"] == {"candidate": "C03", "p": 0.37}


def test_ops_health_endpoint_auth_cache_control_and_zero_secret_path_disclosure(postgres, tmp_path: Path):
    # 1. Default LOCAL_LOOPBACK unconfigured returns truthful UNCONFIGURED status with Cache-Control: no-store.
    app_default = create_app(postgres.get_uri())
    with TestClient(app_default) as client:
        resp = client.get("/v1/ops/health")
        assert resp.status_code == 200
        assert resp.headers.get("cache-control") == "no-store"
        body = resp.json()
        assert body["status"] == "UNCONFIGURED"
        assert body["unattended_24h_soak_status"] == "PENDING_DEPLOYMENT"
        assert body["serving_admission_summary"] == "MODEL_NOT_ADMITTED"
        assert body["scrim_admission_status"] == "SCRIM_FEED_NOT_PROVISIONED"
        assert body["m08_serving_admission"] == "M08_MODEL_NOT_ADMITTED"

    # 2. SHARED_STAFF mode enforces 401 without auth and 200 for COACH/ANALYST/VIEWER (workspace.read),
    #    with zero secret or raw filesystem path disclosure.
    ops_dir = tmp_path / "secret-local-ops-dir-xyz"
    runner = OpsRunner(ops_dir, mode="SYNTHETIC")
    runner.patch_analyzer.seed_known_patch_pair()
    runner.poll_adapter(SyntheticIntakeAdapter(source_name="syn-feed"), sleep_fn=lambda _: None)

    cfg, tokens = _shared_auth_config()
    app_shared = create_app(postgres.get_uri(), ops_state_dir=ops_dir, staff_auth=cfg)
    with TestClient(app_shared) as client:
        unauth = client.get("/v1/ops/health")
        assert unauth.status_code == 401
        assert unauth.headers.get("cache-control") == "no-store"

        for role, token in tokens.items():
            ok = client.get("/v1/ops/health", headers={"Authorization": f"Bearer {token}"})
            assert ok.status_code == 200, f"Expected 200 for {role}, got {ok.status_code}"
            assert ok.headers.get("cache-control") == "no-store"
            raw_text = ok.text
            assert str(ops_dir) not in raw_text
            assert "secret-local-ops-dir-xyz" not in raw_text
            for secret_val in tokens.values():
                assert secret_val not in raw_text
            payload = ok.json()
            assert payload["status"] == "HEALTHY"
            assert payload["mode"] == "SYNTHETIC"
            assert payload["patch_sync"]["latest_ddragon_build"] == "16.23.1"
            assert payload["feeds"][0]["admitted_count"] == 2


def test_h06_four_case_packet_builder_blind_export_and_unblind_scorer(postgres, tmp_path: Path):
    bundle = build_h06_packets(postgres.get_uri())
    assert bundle["study_mode"] == H06_STUDY_MODE
    assert bundle["human_coach_validation"] == H06_HUMAN_VALIDATION
    assert bundle["case_count"] == 4
    assert tuple(c["case_id"] for c in bundle["cases"]) == FROZEN_CASE_IDS

    by_id = {c["case_id"]: c for c in bundle["cases"]}
    for cid in FROZEN_CASE_IDS:
        assert by_id[cid]["baseline_packet"]["information_cutoff"] == by_id[cid]["kairon_packet"]["information_cutoff"]
        assert by_id[cid]["baseline_packet"]["raw_context"] == by_id[cid]["kairon_packet"]["raw_context"]
        assert by_id[cid]["baseline_packet"]["kairon_assistance"] is None

    # Verify H06-C4 TEAM perspective redaction and required abstention reason codes.
    c4_out = by_id["H06-C4"]["kairon_packet"]["kairon_outputs"]
    assert c4_out["team_monitor"]["perspective"]["kind"] == "TEAM"
    assert len(c4_out["team_monitor"]["redacted_observer_fields"]) > 0
    assert set(c4_out["combined_abstain_reason_codes"]) >= {
        "TEAM_VISION_UNKNOWN",
        "MODEL_NOT_ADMITTED",
        "CAUSAL_CLAIM_PROHIBITED",
    }

    # Verify blind export separates baseline, kairon, rubric, and blind_key.
    export_dir = tmp_path / "h06-blind"
    paths = export_blind_bundle(bundle, export_dir)
    assert set(paths.keys()) == {"baseline_prompts", "kairon_prompts", "rubric", "blind_key"}
    for path in paths.values():
        assert path.is_file()

    blind_key = json.loads(paths["blind_key"].read_text(encoding="utf-8"))
    # Construct mixed scores where Option A/B mapping varies per case to verify unblinding correctness.
    score_cases = []
    for cid in FROZEN_CASE_IDS:
        mapping = blind_key["assignments"][cid]
        kairon_opt = "Option A" if mapping["Option A"] == "KAIRON_RIFT" else "Option B"
        base_opt = "Option B" if kairon_opt == "Option A" else "Option A"
        score_cases.append(
            {
                "case_id": cid,
                base_opt: {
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
                "paired_outcome": "MATERIAL_IMPROVEMENT" if cid != "H06-C2" else "EQUIVALENT",
                "effort_metrics": {
                    "search_steps": 1,
                    "episode_location_verified": True,
                    "latency_ms": 14.2,
                },
            }
        )

    summary = validate_and_unblind_scores({"cases": score_cases}, blind_key)
    assert summary["study_mode"] == H06_STUDY_MODE
    assert summary["human_coach_validation"] == H06_HUMAN_VALIDATION
    assert summary["mean_total_score_out_of_10"]["KAIRON_RIFT"] == 10.0
    assert summary["mean_total_score_out_of_10"]["BASELINE"] == 6.75
    assert summary["paired_outcomes"] == {
        "MATERIAL_IMPROVEMENT": 3,
        "EQUIVALENT": 1,
        "MATERIAL_REGRESSION": 0,
    }
    assert summary["h06_c4_abstention_accuracy"] == {"BASELINE": False, "KAIRON_RIFT": True}

    # Invalid score range (>2) fails validation cleanly.
    bad_scores = json.loads(json.dumps({"cases": score_cases}))
    bad_scores["cases"][0]["Option A"]["dimensions"]["factual_correctness"] = 3
    with pytest.raises(ValueError, match="must be integer in 0..2"):
        validate_and_unblind_scores(bad_scores, blind_key)
