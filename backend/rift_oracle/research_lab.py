"""Curated offline evidence. Never discover files, run experiments or infer promotion."""
import os
import sqlite3
from datetime import UTC, datetime

from . import fixture
from .domain import DomainError
from .draft_range import EMBARGO, MODEL_ID, SERVING_ADMISSION
from .scouting import format_utc_sortable
from .ops_models import ModelPromotionDecision
from .ops_runner import ModelRegistryService, OpsRunner
from .research_lab_models import ResearchGate, ResearchRun, ResearchRunsResponse

_PROTOCOL = (
    "Provenance and policy", "Target and data", "Leakage and invariants", "Predictive utility",
    "Calibration", "Support and coverage", "Robustness", "Serving", "Review and claims",
)
# WF-092 used a specific shadow checklist, distinct from the general research protocol.
_SHADOW = (
    "Shadow disclosure", "Legal pool normalization", "24 h embargo", "Prospective ranking",
    "Multiclass calibration", "Scorer parity", "Subgroup stability", "Coach control", "H06 and owner sign-off",
)


def _gates(*, shadow=False, utility=None, audited=False):
    results = []
    for index, name in enumerate(_SHADOW if shadow else _PROTOCOL):
        status = "NOT_REPORTED"
        if shadow:
            status = "OPEN" if index in (4, 6, 8) else "PASS_OFFLINE"
            if audited and index in (4, 6):
                status = "FAIL_OFFLINE" if index == 4 else "PASS_OFFLINE"
        elif index == 3 and utility:
            status = utility
        results.append(ResearchGate(gate_id=f"G{index}", name=name, status=status))
    return results


_HOLDOUT = "docs/audits/GRID_STAGE01_KR_GRID_02_HOLDOUT.md"
_SAMPLE = "56 finished series, 138 maps on 16.18, 16.20 and 16.22"
_SPLIT = "FRESH_HOLDOUT · single shot, frozen starter models, static and walk-forward (+24 h)"
_M02 = "Walk-forward log loss vs M02_B0_pop: −0.8322 picks, −0.9756 bans."
_POOL = "PATCH_POOL_MINUS_FEARLESS · DISABLEMENTS_UNVERIFIED"
_RUNS = [
    ResearchRun(
        run_id="WF-092-shadow", protocol_id="KR-GRID-02", model_id=MODEL_ID,
        lifecycle_status="EXPERIMENTAL", serving_admission=SERVING_ADMISSION,
        dataset_scope=_SAMPLE, split_description="Shadow audit using WF-088 evidence. No new holdout.",
        feature_summary="Conditional draft ranking over the legal pool with embargoed priors.",
        baseline_comparison=_M02, calibration_summary="Multiclass reliability unverified.",
        coverage_summary="2,760 actions checked, none quarantined.", checklist="SHADOW", gate_results=_gates(shadow=True),
        limitations=[_POOL, "Gate labels follow AI_WORKFLOW_LOG.md WF-092. H06 NOT_MEASURED."],
        source_audit_doc=_HOLDOUT, rejection_reason="WF-092 F3 · G4 calibration and G6 subgroup stability open.",
    ),
    ResearchRun(
        run_id="WF-102-m02-g4-g6", protocol_id="KR-GRID-02", model_id=MODEL_ID,
        lifecycle_status="EXPERIMENTAL", serving_admission=SERVING_ADMISSION,
        dataset_scope=_SAMPLE, split_description="Opened WF-088 diagnostic, walk-forward (+24 h) and static.",
        feature_summary="Frozen conditional draft ranking. No recalibration.",
        baseline_comparison=_M02 + " All 29 subgroup differences negative.",
        calibration_summary="Top-1 ECE 0.011828 picks, 0.015633 bans. Ban top-5/10 gaps 0.052458/0.063958.",
        coverage_summary="1,380 picks and 1,380 bans per regime. 2,000 series bootstrap draws.",
        checklist="SHADOW", gate_results=_gates(shadow=True, audited=True),
        limitations=[_POOL, "Opened data. H06 NOT_MEASURED."],
        source_audit_doc="docs/audits/GRID_M02_G4_G6_AUDIT.md",
        rejection_reason="G4 failed on bans. G8 awaits H06 and owner sign-off.",
    ),
    ResearchRun(
        run_id="WF-095-abstention", protocol_id="PA37", model_id="M08", lifecycle_status="PROPOSED",
        serving_admission="M08_MODEL_NOT_ADMITTED", dataset_scope="Replay plan monitor",
        split_description="No admitted dynamic win experiment.", feature_summary="No serving features.",
        baseline_comparison="Not evaluated.", calibration_summary="Not evaluated.",
        coverage_summary="No probability served.", gate_results=_gates(),
        limitations=["Runtime boundary only. No model audit or trained artifact claimed."],
        source_audit_doc="docs/PROJECT_STATE.md", rejection_reason="No dynamic win model has passed G0–G8.",
    ),
    ResearchRun(
        run_id="WF-089", protocol_id="KR-GRID-03", model_id="M01-v3", lifecycle_status="EXPERIMENTAL",
        serving_admission=SERVING_ADMISSION, dataset_scope="Starter and opened WF-088 series",
        split_description="EXPLORATORY_DEV then OPENED_DIAGNOSTIC · walk-forward (+24 h)",
        feature_summary="Time-decayed team and player Glicko-2, comfort and compact draft.",
        baseline_comparison="G4_hybrid_draft_lr diagnostic loss 0.6759 vs B0_side 0.6880.",
        calibration_summary="Diagnostic ECE 0.0428.", coverage_summary="282 late development and 138 diagnostic maps.",
        gate_results=_gates(), limitations=["Paired interval includes zero. F10 holdout lock required."],
        source_audit_doc="docs/audits/GRID_STAGE01_KR_GRID_03_DEV.md", rejection_reason="Needs an unopened holdout.",
    ),
    ResearchRun(
        run_id="WF-088-draft", protocol_id="KR-GRID-02", model_id=MODEL_ID, lifecycle_status="EXPERIMENTAL",
        serving_admission=SERVING_ADMISSION, dataset_scope=_SAMPLE, split_description=_SPLIT,
        feature_summary="Conditional action scores, patch pools and Fearless exclusions.",
        baseline_comparison=_M02, calibration_summary="Multiclass calibration open.",
        coverage_summary="2,760 actions. Walk-forward Recall@10 54.6% picks, 63.4% bans.",
        gate_results=_gates(utility="PASS_OFFLINE"), limitations=[_POOL], source_audit_doc=_HOLDOUT,
        rejection_reason="Prospective ranking passed. Calibration and subgroup evidence still required.",
    ),
    ResearchRun(
        run_id="WF-088-map", protocol_id="KR-GRID-02", model_id="M01-v2 / M04", lifecycle_status="EXPERIMENTAL",
        serving_admission=SERVING_ADMISSION, dataset_scope=_SAMPLE, split_description=_SPLIT,
        feature_summary="Side, pre-series strength and compact draft.",
        baseline_comparison="No challenger beat B0_side loss 0.6880.",
        calibration_summary="B0_side ECE 0.0034. Challengers overconfident.",
        coverage_summary="138/138 maps.", gate_results=_gates(utility="FAIL_OFFLINE"),
        limitations=["Cold-team shift."], source_audit_doc=_HOLDOUT, rejection_reason="Failed prospective confirmation.",
    ),
    ResearchRun(
        run_id="WF-086", protocol_id="KR-GRID-02", model_id="M01 / M04 / M02", lifecycle_status="EXPERIMENTAL",
        serving_admission=SERVING_ADMISSION, dataset_scope="745 pinned starter archives",
        split_description="EXPLORATORY_DEV · prequential late_dev, 24 h embargo",
        feature_summary="Side, strength, draft and conditional action histories.",
        baseline_comparison="M02 vs popularity: −0.7290 picks, −0.8858 bans in log loss.",
        calibration_summary="No confirmatory calibration.", coverage_summary="28/28 patch rosters.",
        gate_results=_gates(), limitations=[_POOL], source_audit_doc="docs/audits/GRID_STAGE01_KR_GRID_02_DEV.md",
        rejection_reason="Development evidence only.",
    ),
    ResearchRun(
        run_id="WF-082", protocol_id="KR-GRID-01 v3", model_id="M06 / M07", lifecycle_status="EXPERIMENTAL",
        serving_admission=SERVING_ADMISSION, dataset_scope="114 early maps",
        split_description="Development and portability cohorts reused.",
        feature_summary="First full snapshot, direct zero evidence at 600 s.",
        baseline_comparison="171/228 outcomes resolved vs v2 97/228.",
        calibration_summary="Descriptive coverage only.", coverage_summary="112/148 development, 59/80 portability.",
        gate_results=_gates(), limitations=["Independent agreement not measured."],
        source_audit_doc="docs/audits/GRID_STAGE01B.md", rejection_reason="Exposed frame.",
    ),
    ResearchRun(
        run_id="WF-081", protocol_id="KR-GRID-01 v2", model_id="M06 / M07", lifecycle_status="EXPERIMENTAL",
        serving_admission=SERVING_ADMISSION, dataset_scope="Early dragon team outcomes",
        split_description="Development and portability, v1 final already opened.",
        feature_summary="Revised objective attribution and stable identity.",
        baseline_comparison="65/148 development outcomes known vs v1 54/148.",
        calibration_summary="Descriptive coverage only.", coverage_summary="32/80 portability outcomes known.",
        gate_results=_gates(), limitations=["Missing observations remain unknown."],
        source_audit_doc="docs/audits/GRID_STAGE01_REMEDIATION.md", rejection_reason="Insufficient coverage.",
    ),
    ResearchRun(
        run_id="WF-077", protocol_id="KR-GRID-01 v1", model_id="M01", lifecycle_status="EXPERIMENTAL",
        serving_admission=SERVING_ADMISSION, dataset_scope="Pinned GRID starter",
        split_description="Chronological late final, frozen histories.", feature_summary="Pre-series Elo.",
        baseline_comparison="Elo loss 0.6621, −0.0311 vs frequency.",
        calibration_summary="Five-bin ECE 0.0726.", coverage_summary="297 maps in 107 series.",
        gate_results=_gates(), limitations=["Orientation bias. M02 had no verified pools."],
        source_audit_doc="docs/audits/GRID_STAGE01_RESEARCH.md", rejection_reason="Paired interval includes zero.",
    ),
]


def _public_snapshot(scouting):
    if getattr(scouting, "source_mode", None) != "LEAGUEPEDIA_ARCHIVE":
        return {}
    now = datetime.now(UTC)
    with scouting._connection() as db:
        # A real pair from a complete disclosed draft, without replaying its turns.
        matchup = db.execute("""
            SELECT m.patch AS patch_id, m.team_id AS blue_team_id, b.name AS blue_team_name,
                   m.opponent_id AS red_team_id, r.name AS red_team_name
            FROM team_maps m JOIN teams b ON b.team_id=m.team_id JOIN teams r ON r.team_id=m.opponent_id
            WHERE m.side='blue' AND m.draft_complete AND m.patch IS NOT NULL
              AND m.released_at < ? AND m.source_received_at <= ?
            GROUP BY m.patch, m.team_id, m.opponent_id, b.name, r.name
            ORDER BY max(m.released_at) DESC, count(*) DESC, m.team_id, m.opponent_id LIMIT 1
        """, (format_utc_sortable(now - EMBARGO), format_utc_sortable(now))).fetchone()
        latest, receipt = db.execute("""
            SELECT max(as_of), max(source_received_at) FROM team_maps WHERE source_received_at <= ?
        """, (format_utc_sortable(now),)).fetchone()
        built = db.execute("SELECT value FROM meta WHERE key='built_at_utc'").fetchone()
    return dict(public_matchup=dict(matchup) if matchup else None,
                latest_match_utc=latest, latest_receipt_utc=receipt, built_at_utc=built[0] if built else None)


def research_runs(runner: OpsRunner | None, *, scouting=None, local=False,
                  archive_admitted=False, frozen_matched=False) -> ResearchRunsResponse:
    # A host can inject a writable runner. Always read its database via mode=ro.
    registry = ModelRegistryService(runner.db_path, read_only=True) if runner else None
    try:
        models = registry.list_models() if registry else []
        decisions = registry.list_promotion_decisions() if registry else []
        preflight = None
        if local:
            preflight = dict(grid_archive_admitted=archive_admitted, scouting_mode=scouting.source_mode,
                             scouting_schema_v2=scouting._source_received_available,
                             frozen_m02_matched=frozen_matched,
                             grid_open_access_key_present=bool(os.getenv("RIFT_GRID_OPEN_ACCESS_KEY", "").strip()))
        return ResearchRunsResponse(
            local_preflight=preflight, **_public_snapshot(scouting),
            draft_order=fixture.FIRST_SELECTION_RULES.draft_order,
            fixture_roster={c["champion_id"]: c["name"] for c in fixture.SERIES_CHAMPIONS},
            runs=_RUNS, registry_status="CONFIGURED" if registry else "UNCONFIGURED",
            registry_models=models,
            promotion_decisions=[ModelPromotionDecision.model_validate(
                {key: row[key] for key in ModelPromotionDecision.model_fields}
            ) for row in decisions],
        )
    except (sqlite3.Error, OSError, ValueError, KeyError) as exc:
        raise DomainError("SOURCE_UNAVAILABLE", "Research registry unavailable.", 503,
                          "Check the local registry and retry.") from exc
