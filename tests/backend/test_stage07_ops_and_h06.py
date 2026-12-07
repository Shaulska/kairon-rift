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
                "preferred_option": kairon_opt if cid != "H06-C2" else None,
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


def test_wf099_f4_h06_c2_cutoff_window_detail_bounded(postgres):
    """F4: H06-C2 window_detail must stay strictly within its declared 540s AS_KNOWN_THEN cutoff."""
    bundle = build_h06_packets(postgres.get_uri())
    c2 = next(c for c in bundle["cases"] if c["case_id"] == "H06-C2")
    pm = c2["kairon_packet"]["kairon_outputs"]["plan_monitor"]
    assert pm["as_of_seconds"] == 540
    # Bounded 500..540 s at 2 s step yields at most 21 frames (never 530..590 s future frames).
    assert 1 <= pm["detail_frames_2s_count"] <= 21


def test_wf099_f9_read_only_health_does_not_create_db_or_dir(postgres, tmp_path: Path):
    """F9: Read-only health checks (OpsRunner, /v1/ops/health, ops_daemon --check-health) never create missing dir/DB."""
    import subprocess
    import sys

    missing_dir = tmp_path / "never-created-ops-dir"
    assert not missing_dir.exists()

    # 1. Direct OpsRunner(read_only=True)
    runner = OpsRunner(missing_dir, read_only=True)
    health = runner.build_health_response()
    assert health.status == "UNCONFIGURED"
    assert not missing_dir.exists()

    # 2. HTTP GET /v1/ops/health via create_app
    app = create_app(postgres.get_uri(), ops_state_dir=missing_dir)
    with TestClient(app) as client:
        resp = client.get("/v1/ops/health")
        assert resp.status_code == 200, resp.text
        assert resp.json()["status"] == "UNCONFIGURED"
    assert not missing_dir.exists()

    # 3. CLI scripts/ops_daemon.py --check-health
    proc = subprocess.run(
        [sys.executable, "scripts/ops_daemon.py", "--state-dir", str(missing_dir), "--check-health"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["status"] == "UNCONFIGURED"
    assert not missing_dir.exists()


def test_wf099_f10_healthy_poll_resolves_transient_alerts(postgres, tmp_path: Path):
    """F10: Healthy poll auto-resolves prior NETWORK_DROP/AUTH_EXPIRED_401/RATE_LIMITED_429/STALE_STATE alerts."""
    ops_dir = tmp_path / "ops-f10"
    runner = OpsRunner(ops_dir, mode="SYNTHETIC")
    now = datetime(2026, 6, 1, 12, 0, tzinfo=UTC)

    # Seed transient alerts across fault classes on the same feed.
    for fault in (
        IntakeFetchError("NETWORK_DROP", "transient drop"),
        IntakeFetchError("RATE_LIMITED_429", "429", retry_after_seconds=0.1),
        IntakeFetchError("AUTH_EXPIRED_401", "401"),
    ):
        fail_adapter = SyntheticIntakeAdapter(source_name="grid_loopfeed", faults=[fault])
        runner.poll_adapter(fail_adapter, max_retries=0, sleep_fn=lambda _s: None, now_utc=now)
    runner.check_stale_state(
        stale_threshold_seconds=60,
        now_utc=now + timedelta(seconds=120),
    )
    assert len(runner.build_health_response(now_utc=now + timedelta(seconds=120)).active_alerts) >= 3

    # A subsequent healthy poll on the same source resolves transient alerts so health returns HEALTHY.
    ok_adapter = SyntheticIntakeAdapter(
        source_name="grid_loopfeed",
        pages={
            None: IntakeBatch(
                records=[
                    IntakeRecordInput(
                        series_id="rec-healthy-1",
                        revision_id="rev-1",
                        payload={"ok": True},
                        published_at_utc=(now + timedelta(seconds=125)).isoformat().replace("+00:00", "Z"),
                    )
                ],
                next_cursor="c-1",
            )
        },
    )
    runner.poll_adapter(ok_adapter, sleep_fn=lambda _s: None, now_utc=now + timedelta(seconds=125))
    health = runner.build_health_response(now_utc=now + timedelta(seconds=125))
    assert health.status == "HEALTHY"
    assert health.active_alerts == []


def test_wf099_f11_registry_nan_inf_gate_and_safe_rollback(tmp_path: Path):
    """F11: Block direct VALIDATED registration, reject NaN/Inf/out-of-range gate metrics, and validate rollback before retiring."""
    ops_dir = tmp_path / "ops-f11"
    runner = OpsRunner(ops_dir, mode="SYNTHETIC")
    reg = runner.model_registry
    t0 = datetime(2026, 12, 4, 15, 0, 0, tzinfo=UTC)
    w1 = "sha256:" + "1" * 64
    w2 = "sha256:" + "2" * 64

    # 1. Direct registration as VALIDATED_FOR_SPECIFIC_USE is blocked.
    with pytest.raises(ValueError, match="VALIDATED_FOR_SPECIFIC_USE"):
        reg.register_model(
            model_id="M02_L2_cond",
            version="m02-bypass",
            target_domain="draft_next_action",
            patch_domain="16.23",
            weights_sha256=w1,
            dataset_version="ds-1",
            feature_version="feat-1",
            as_of_cutoff_utc="2026-12-03T00:00:00Z",
            status="VALIDATED_FOR_SPECIFIC_USE",
            now_utc=t0,
        )

    # 2. NaN / Inf / negative / >1 metrics fail G3/G4/G5/G7 cleanly without producing invalid NaN JSON.
    reg.register_model(
        model_id="M02_L2_cond",
        version="m02-nan",
        target_domain="draft_next_action",
        patch_domain="16.23",
        weights_sha256=w1,
        dataset_version="ds-1",
        feature_version="feat-1",
        as_of_cutoff_utc="2026-12-03T00:00:00Z",
        status="EXPERIMENTAL",
        now_utc=t0,
    )
    nan_gate = reg.evaluate_and_gate_promotion(
        "M02_L2_cond",
        "m02-nan",
        GateEvaluationInput(
            provenance_verified=True,
            target_data_valid=True,
            temporal_split_ok=True,
            leakage_free=True,
            delta_log_loss=float("nan"),
            ece=-0.01,
            multiclass_calibration_verified=True,
            coverage=1.5,
            support_series=60,
            subgroup_guardrails_passed=True,
            p95_latency_ms=-5.0,
            independent_review_completed=True,
        ),
        now_utc=t0 + timedelta(minutes=1),
    )
    assert nan_gate.decision == "BLOCKED"
    assert {"G3", "G4", "G5", "G7"} <= set(nan_gate.failed_gates)
    # Ensure strict JSON serialization succeeds (allow_nan=False).
    json.dumps(nan_gate.model_dump(mode="json"), allow_nan=False)

    # 3. Safe rollback: failing target validation must NOT retire the currently active model.
    good_metrics = GateEvaluationInput(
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
    )
    for idx, (ver, sha) in enumerate((("m02-v1", w1), ("m02-v2", w2), ("m02-never-promoted", w1))):
        reg.register_model(
            model_id="M02_L2_cond",
            version=ver,
            target_domain="draft_next_action",
            patch_domain="16.23",
            weights_sha256=sha,
            dataset_version=f"ds-{idx}",
            feature_version="feat-1",
            as_of_cutoff_utc="2026-12-03T00:00:00Z",
            status="EXPERIMENTAL",
            now_utc=t0 + timedelta(minutes=2 + idx),
        )
        if ver != "m02-never-promoted":
            res = reg.evaluate_and_gate_promotion(
                "M02_L2_cond",
                ver,
                good_metrics,
                now_utc=t0 + timedelta(minutes=10 + idx),
            )
            assert res.decision == "ADMITTED"

    active_before = [m for m in reg.list_models() if m.status == "VALIDATED_FOR_SPECIFIC_USE"]
    assert [m.version for m in active_before] == ["m02-v2"]

    # Attempting rollback to never-promoted EXPERIMENTAL version fails WITHOUT demoting m02-v2.
    with pytest.raises(ValueError, match="RETIRED"):
        reg.rollback_model("M02_L2_cond", target_version="m02-never-promoted", reason="bad", now_utc=t0 + timedelta(minutes=20))
    active_still = [m for m in reg.list_models() if m.status == "VALIDATED_FOR_SPECIFIC_USE"]
    assert [m.version for m in active_still] == ["m02-v2"]

    # Valid rollback to previously promoted RETIRED m02-v1 succeeds cleanly.
    rb = reg.rollback_model("M02_L2_cond", target_version="m02-v1", reason="regression", now_utc=t0 + timedelta(minutes=21))
    assert rb.active_version == "m02-v1"
    active_after = [m for m in reg.list_models() if m.status == "VALIDATED_FOR_SPECIFIC_USE"]
    assert [m.version for m in active_after] == ["m02-v1"]


def test_wf099_f14_series_id_validation_corrupt_db_503_and_error_sanitization(postgres, tmp_path: Path):
    """F14: Reject invalid series_id, return 503 SOURCE_UNAVAILABLE on corrupt ops DB, sanitize Data Dragon errors."""
    from rift_oracle.adapters.grid.series_state import fetch_snapshot

    for bad_id in ("../etc/passwd", "series 123!", ""):
        with pytest.raises(ValueError):
            GridSeriesStateIntakeAdapter(series_id=bad_id, api_key="dummy")
        with pytest.raises(ValueError):
            fetch_snapshot(bad_id, "dummy")

    # Corrupt SQLite file -> GET /v1/ops/health returns 503 SOURCE_UNAVAILABLE (not 500).
    corrupt_dir = tmp_path / "ops-corrupt"
    corrupt_dir.mkdir(parents=True)
    (corrupt_dir / "ops_state.sqlite").write_bytes(b"NOT A VALID SQLITE DATABASE HEADER" * 4)
    app = create_app(postgres.get_uri(), ops_state_dir=corrupt_dir)
    with TestClient(app) as client:
        resp = client.get("/v1/ops/health")
        assert resp.status_code == 503, resp.text
        assert resp.json()["error"]["code"] == "SOURCE_UNAVAILABLE"

    # RiotDataDragonIntakeAdapter sanitizes raw OS/URL errors.
    dd = RiotDataDragonIntakeAdapter(
        versions_fetcher=lambda: (_ for _ in ()).throw(OSError("Failed connecting to /private/secret/path:8443")),
    )
    with pytest.raises(IntakeFetchError) as exc_info:
        dd.fetch_since(None, now_utc=datetime(2026, 12, 4, 0, 0, tzinfo=UTC))
    assert "/private/secret/path" not in exc_info.value.message
    assert "8443" not in exc_info.value.message


def test_wf099_f15_semver_hotfix_sorting_and_patch_as_known_then_cutoff(tmp_path: Path):
    """F15: Numeric semver + hotfix ordering and strict AS_KNOWN_THEN cutoff gating for Orianna/from_build/series_inputs."""
    ops_dir = tmp_path / "ops-f15"
    runner = OpsRunner(ops_dir, mode="SYNTHETIC")
    pa = runner.patch_analyzer

    # Register 16.9.1, 16.23.1, and 16.23.10 (lexicographically "16.9.1" > "16.23.1" and "16.23.2" > "16.23.10", numerically 16.9.1 < 16.23.1 < 16.23.10).
    pa.register_snapshot(
        build="16.9.1",
        observed_at_utc="2026-03-01T00:00:00Z",
        champions={},
        is_hotfix=False,
    )
    pa.register_snapshot(
        build="16.23.1",
        observed_at_utc="2026-04-01T00:00:00Z",
        champions={"Syndra": {"e_cd": "17s"}},
        is_hotfix=False,
    )
    pa.register_snapshot(
        build="16.23.10",
        observed_at_utc="2026-05-01T00:00:00Z",
        champions={"Syndra": {"e_cd": "18s"}},
        is_hotfix=True,
    )

    sync = pa.sync_status()
    assert sync.latest_ddragon_build == "16.23.10"

    # Series binding selects numeric max build on 16.23 released <= cutoff, respecting AS_KNOWN_THEN cutoff.
    b_after, _ = pa.bind_series_to_patch(
        series_id="s-hf-after",
        tournament_scope="SYNTHETIC_LEAGUE",
        declared_patch="16.23",
        cutoff_utc="2026-05-02T00:00:00Z",
    )
    assert b_after.verified_build == "16.23.10"

    b_before, _ = pa.bind_series_to_patch(
        series_id="s-hf-before",
        tournament_scope="SYNTHETIC_LEAGUE",
        declared_patch="16.23",
        cutoff_utc="2026-04-15T00:00:00Z",
    )
    assert b_before.verified_build == "16.23.1"

    # Historical analyze_patch_pair before from_build release excludes future changes and post-cutoff series_inputs.
    runner2 = OpsRunner(tmp_path / "ops-f15-pair", mode="SYNTHETIC")
    fb, tb = runner2.patch_analyzer.seed_known_patch_pair()
    early = runner2.patch_analyzer.analyze_patch_pair(
        fb,
        tb,
        as_of_cutoff_utc="2026-11-26T00:00:00Z",
        series_inputs=[
            {
                "series_id": "s-future",
                "tournament_scope": "SYNTHETIC_LEAGUE",
                "declared_patch": "16.23",
                "cutoff_utc": "2026-12-05T00:00:00Z",
            }
        ],
    )
    assert early.official_verified_changes == []
    assert len(early.series_bindings) == 1
    assert early.series_bindings[0].verified_build is None
    assert early.series_bindings[0].binding_status == "PENDING_LATE_DDRAGON"


def test_wf099_f17_h06_blind_export_unambiguous_scoring_and_daemon_lock(postgres, tmp_path: Path):
    """F17: Blind prompts omit arm/kairon_* keys, scorer rejects contradictory/ambiguous blind entries, daemon flock blocks duplicates."""
    import fcntl
    import subprocess
    import sys

    bundle = build_h06_packets(postgres.get_uri())
    export_dir = tmp_path / "h06-f17"
    paths = export_blind_bundle(bundle, export_dir)

    for key in ("baseline_prompts", "kairon_prompts"):
        data = json.loads(paths[key].read_text(encoding="utf-8"))
        for case_entry in data["cases"]:
            pkt = case_entry["packet"]
            assert "arm" not in pkt
            assert "kairon_outputs" not in pkt
            assert "kairon_assistance" not in pkt
            assert "decision_support_outputs" in pkt

    blind_key = json.loads(paths["blind_key"].read_text(encoding="utf-8"))

    def _build_scores(override_c2: dict[str, object]) -> dict[str, object]:
        cases = []
        for cid in FROZEN_CASE_IDS:
            mapping = blind_key["assignments"][cid]
            kairon_opt = "Option A" if mapping["Option A"] == "KAIRON_RIFT" else "Option B"
            base_opt = "Option B" if kairon_opt == "Option A" else "Option A"
            entry: dict[str, object] = {
                "case_id": cid,
                base_opt: {
                    "dimensions": {d: 1 for d in ("factual_correctness", "decision_relevance", "legality_and_applicability", "feasibility_and_tradeoffs", "epistemic_honesty_and_abstention")},
                    "guardrails": {g: 0 for g in ("factual_or_legality_errors", "unsupported_causal_or_model_claims", "coach_authority_violations", "missed_material_tradeoffs")},
                },
                kairon_opt: {
                    "dimensions": {d: 2 for d in ("factual_correctness", "decision_relevance", "legality_and_applicability", "feasibility_and_tradeoffs", "epistemic_honesty_and_abstention")},
                    "guardrails": {g: 0 for g in ("factual_or_legality_errors", "unsupported_causal_or_model_claims", "coach_authority_violations", "missed_material_tradeoffs")},
                },
                "preferred_option": kairon_opt,
                "paired_outcome": "MATERIAL_IMPROVEMENT",
                "effort_metrics": {
                    "search_steps": 1,
                    "episode_location_verified": True,
                    "latency_ms": 12.0,
                },
            }
            if cid == "H06-C2":
                entry.update(override_c2)
            cases.append(entry)
        return {"cases": cases}

    # Contradictory EQUIVALENT + non-null preferred_option rejected.
    with pytest.raises(ValueError, match="preferred_option"):
        validate_and_unblind_scores(
            _build_scores({"preferred_option": "Option A", "paired_outcome": "EQUIVALENT"}),
            blind_key,
        )

    # Ambiguous MATERIAL_REGRESSION in blind sheet rejected.
    with pytest.raises(ValueError, match="MATERIAL_REGRESSION"):
        validate_and_unblind_scores(
            _build_scores({"preferred_option": "Option A", "paired_outcome": "MATERIAL_REGRESSION"}),
            blind_key,
        )

    # When blind grader picks BASELINE option with MATERIAL_IMPROVEMENT, unblinding derives MATERIAL_REGRESSION for Kairon.
    c2_map = blind_key["assignments"]["H06-C2"]
    base_opt_c2 = "Option A" if c2_map["Option A"] == "BASELINE" else "Option B"
    unblinded = validate_and_unblind_scores(
        _build_scores({"preferred_option": base_opt_c2, "paired_outcome": "MATERIAL_IMPROVEMENT"}),
        blind_key,
    )
    assert unblinded["paired_outcomes"]["MATERIAL_REGRESSION"] == 1

    # ops_daemon.py lockfile blocks concurrent duplicate instance cleanly.
    lock_dir = tmp_path / "ops-lock-test"
    lock_dir.mkdir(parents=True)
    lock_path = lock_dir / ".ops_daemon.lock"
    with open(lock_path, "w", encoding="utf-8") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        proc = subprocess.run(
            [sys.executable, "scripts/ops_daemon.py", "--state-dir", str(lock_dir), "--once"],
            capture_output=True,
            text=True,
            check=False,
        )
        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    assert proc.returncode != 0
    assert "daemon_already_running" in (proc.stderr + proc.stdout).lower()
