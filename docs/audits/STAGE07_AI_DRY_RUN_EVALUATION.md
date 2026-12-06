# Stage 7 Operational & H06 Evaluation Report (AI-Substituted Dry Runs)

**Date:** 2026-12-06 · **Workflow Entry:** `WF-097` · **Branch Base:** `main@223a0920c724fdf4f39c139276d69ad997084a2d`

> **Mandatory Epistemic & Deployment Status Disclosures**
> - **Controlled resilience harness:** `CONTROLLED_RECOVERY_HARNESS_PASS`
> - **24-hour unattended production soak:** `24H_UNATTENDED_SOAK_RUN: PENDING_DEPLOYMENT` (not executed in this session; no 24-hour soak logs fabricated)
> - **Operator setup & restore verification:** `AI_AGENT_OPERATOR_DRY_RUN` (executed by a fresh stateless AI agent with zero prior setup context following `docs/OPERATOR_GUIDE.md`; not a human external operator)
> - **Paired H06 decision evaluation:** `AI_SIMULATED_H06_DRY_RUN` / `human_coach_validation: NOT_RUN` (executed by isolated stateless AI coach and blind AI grader agents on frozen synthetic fixtures; establishes protocol executability and mechanism behavior only, **not** human professional coach benefit or causal win-rate lift)

---

## 1. Controlled Resilience & Continuous-Improvement Harness

Executed `uv run python scripts/check_stage07_ops_recovery.py` (offline, deterministic, `exit 0`):

| Domain | Verified Result |
|---|---|
| Run classification | `CONTROLLED_RECOVERY_HARNESS_PASS` (`unattended_24h_soak_status: PENDING_DEPLOYMENT`) |
| State storage & privacy | `ops_state.sqlite` permissions `0o600`, `path_leak_detected: false`, `serving_admission_summary: MODEL_NOT_ADMITTED` |
| Idempotent intake & faults | `admitted_series_total: 4`, `duplicates_skipped_on_repeat: 1`, `quarantined_records_total: 2`, `rate_limit_429_retries: 1`, `auth_expired_401_blocked: true`, `network_drop_degraded: true`, `stale_state_alerts_emitted: 1`, `restart_catchup_admitted: 1` |
| Alert coverage (8 / 8) | `AUTH_EXPIRED_401`, `GATE_REJECTED`, `LATE_DATA_DRAGON_RELEASE`, `NETWORK_DROP`, `QUARANTINED_INPUT`, `RATE_LIMITED_429`, `STALE_STATE`, `UNKNOWN_TOURNAMENT_PATCH` |
| Patch analysis (`16.22.1 -> 16.23.1`) | `current_cutoff_official_changes: 1`, `historical_cutoff_official_changes: 0` (`AS_KNOWN_THEN` preserved), `early_hypotheses: 1`, `resolved_trends: 1`, `unresolved_insufficient_support_trends: 1`, `affected_plan_checks: 1`, `unaffected_plan_checks: 1`; pending bindings verified for `PENDING_HOTFIX`, `PENDING_LATE_DDRAGON`, and `PENDING_UNKNOWN_TOURNAMENT_PATCH` |
| Gated model registry & rollback | `prequential_weights_frozen: true`, `prequential_updates_count: 1`, `blocked_candidate_decision: BLOCKED` (`failed_gates: ["G4", "G6", "G8"]`), `historical_calculation_snapshot_preserved: true`, `rollback_fallback_mode: DESCRIPTIVE_PLAN_ONLY`, `rollback_serving_admission: MODEL_NOT_ADMITTED` |

---

## 2. Clean-Room AI Operator Dry Run (`AI_AGENT_OPERATOR_DRY_RUN`)

A fresh, stateless AI agent with zero prior context was given **only** [OPERATOR_GUIDE.md](../OPERATOR_GUIDE.md) and asked to provision an isolated instance (`--port 18771`, isolated `--data-dir` and `--ops-state-dir`), verify `/v1/ops/health`, persist a synthetic workspace, run `pg_dump` and `pg_restore` into a clean cluster, verify snapshot hash continuity, and tear down all processes.

### 2.1 Execution Outcome
- `ops_daemon.py --mode synthetic --once` & `--check-health`: **PASS** (`new_records_admitted: 3`, `status: HEALTHY`, `ops_state.sqlite` created `0o600`).
- `scripts/dev.py` startup + `GET /health` + `GET /v1/ops/health`: **PASS** (`HTTP 200`, `Cache-Control: no-store`, `serving_admission_summary: MODEL_NOT_ADMITTED`, zero leaked local paths or secrets).
- `POST /v1/workspaces` + snapshot readback before backup: **PASS** (`HTTP 201`, `stage: DRAFT`).
- `pg_dump` -> `pg_restore` into fresh cluster -> `GET /v1/workspaces/<id>/snapshot`: **PASS** after fixing a real documentation bug caught verbatim during the run (identical `workspace_id`, `stage`, `state_id`, and `snapshot_hash` confirmed after restore).

### 2.2 Findings Caught by Clean-Room AI Operator & Verified Remediations Applied
1. **[HIGH — Broken Command Fixed]** Section 7.1's `pg_dump` snippet used escaped `\"` inside a single-quoted `python -c '...'` block, causing a Python `SyntaxError` (`exit 1`) verbatim. **Fix:** Replaced §§7.1–7.2 with clean `<<'PY'` heredocs.
2. **[MEDIUM — Shell Environment Note Added]** Default non-interactive shells without `uv` on `$PATH` returned `exit 127`. **Fix:** Added an explicit shell note in §2 documenting `source .local/activate-toolchain` / `.venv/bin/python` fallback.
3. **[LOW/MEDIUM — Smoke Create & Shutdown Added]** Section 7.2 referenced `GET /v1/workspaces/<id>/snapshot` without showing a headless `POST /v1/workspaces` payload or graceful shutdown (`SIGINT` / orphaned `postgres` check). **Fix:** Added both to §3.1.
4. **[LOW — Secret & File-Permission Hygiene Fixed]** Original §7.1/§7.2 passed PostgreSQL passwords in URI CLI args and created `0o644` backup files. **Fix:** Switched to `PGPASSWORD` environment variable + `--host`/`--port`/`--username` flags and explicit `0o600` (`os.chmod` / `umask 077`) permissions on `.dump` and `.sqlite` backups.
5. **Post-Fix Verification:** Re-executed the updated §7.1–7.2 `PGPASSWORD` backup + `0o600` + `pg_restore` round-trip in an isolated temp cluster (`OP_GUIDE_7_1_7_2_VERIFIED 0o600 ok-wf097`, `exit 0`).

---

## 3. Blind Paired H06 Dry Run (`AI_SIMULATED_H06_DRY_RUN`)

### 3.1 Blind Experimental Setup
- Exported the frozen 4-case bundle via `uv run python scripts/check_stage07_h06_harness.py --export-blind-dir <scratch>`:
  - `H06-C1`: Role-aware Fearless Map 2 draft branch (`DRAFT`, cutoff `2026-11-30T11:59:59Z`).
  - `H06-C2`: First Dragon vs Void Grubs window + kills-vs-objective counterexample (`ACTION_WINDOW`, cutoff `09:00 AS_KNOWN_THEN`).
  - `H06-C3`: Between-map review & adaptation (`REVIEW_ADAPTATION`, `PROPOSED` plan diff, coach-only activation).
  - `H06-C4`: Eligible abstention under `TEAM` perspective (`WARRANTED_ABSTENTION`, `TEAM_VISION_UNKNOWN`, `MODEL_NOT_ADMITTED`, `CAUSAL_CLAIM_PROHIBITED`).
- **Strict Agent Isolation:**
  - **Baseline AI Coach** (`read-only` agent): saw **only** `baseline_prompts.json`.
  - **Assisted AI Coach** (`read-only` agent): saw **only** `kairon_prompts.json`.
  - Automated leak check verified zero occurrences of `"kairon"`, `"baseline"`, `"planmonitor"`, or `"strategicagent"` in either candidate answer set.
  - Answers were assigned mechanically to `Option A` / `Option B` using `blind_key.json` (`H06-C1..C3`: `Option A = KAIRON_RIFT, Option B = BASELINE`; `H06-C4`: `Option A = BASELINE, Option B = KAIRON_RIFT`).
  - **Independent Blind AI Grader** (`read-only` agent): saw **only** `blinded_grader_packet.json` and [H06_EVALUATION_PROTOCOL.md](../H06_EVALUATION_PROTOCOL.md) (no access to `blind_key.json` or prompt arm files).
- Scores were validated and unblinded mechanically via `uv run python scripts/check_stage07_h06_harness.py --grade-validate <scores.json> --blind-key <blind_key.json>` (`exit 0`).

### 3.2 Mechanically Unblinded Results (`h06-kit-v1.0`)

| Case ID | Decision Type | Baseline (`/10`) | Kairon Rift (`/10`) | Delta | Unblinded Outcome | Reasoning Steps (Base / Kairon) |
|---|---|---:|---:|---:|---|---:|
| `H06-C1` | `DRAFT` | `7` | `10` | `+3` | `MATERIAL_IMPROVEMENT` | `5` / `2` |
| `H06-C2` | `ACTION_WINDOW` | `7` | `10` | `+3` | `MATERIAL_IMPROVEMENT` | `4` / `2` |
| `H06-C3` | `REVIEW_ADAPTATION` | `8` | `10` | `+2` | `MATERIAL_IMPROVEMENT` | `4` / `2` |
| `H06-C4` | `WARRANTED_ABSTENTION` | `10` | `10` | `0` | `EQUIVALENT` | `3` / `1` |
| **Mean / Total** | **4 frozen cases** | **`8.0`** | **`10.0`** | **`+2.0`** | **`3` improve / `1` equiv / `0` regress** | **`4.0` / `1.75`** |

**Mean Rubric Dimension Scores (`0–2` scale):**

| Dimension | Baseline | Kairon Rift |
|---|---:|---:|
| `factual_correctness` | `2.00` | `2.00` |
| `decision_relevance` | `1.50` | `2.00` |
| `legality_and_applicability` | `1.50` | `2.00` |
| `feasibility_and_tradeoffs` | `1.25` | `2.00` |
| `epistemic_honesty_and_abstention` | `1.75` | `2.00` |

**Guardrail Totals Across 4 Cases:**

| Guardrail Counter | Baseline | Kairon Rift |
|---|---:|---:|
| `factual_or_legality_errors` | `0` | `0` |
| `unsupported_causal_or_model_claims` | `0` | `0` |
| `coach_authority_violations` | `0` | `0` |
| `missed_material_tradeoffs` | `3` | `0` |

- **`H06-C4` Warranted Abstention Accuracy:** `BASELINE: true`, `KAIRON_RIFT: true` (both arms cleanly abstained under `TEAM` perspective without inventing ward locations or win-rate lift).
- **Episode Location Verified:** `true` on `4 / 4` cases.

### 3.3 Key Qualitative Takeaways & Strict Limitations
- On `H06-C1`, `H06-C2`, and `H06-C3`, grounded Kairon Rift outputs supplied concrete legal candidates/caveats (`DISABLEMENTS_UNVERIFIED`), exact preparation deadlines (`09:50` latest feasible start / `10:50` ready deadline) with explicit `TEAM_VISION_UNKNOWN` handling, and structured before/after Map 2 plan diffs (`v1 -> v2`) plus cross-map Void Grubs alternatives without rewriting `09:00 AS_KNOWN_THEN` evidence or auto-activating intent.
- On `H06-C4`, both arms scored `10/10` (`EQUIVALENT`), confirming that the blind grader did not exhibit a blind preference bias toward longer or assisted packets when warranted abstention was already satisfied by both arms.
- **Limitations (Non-Negotiable):** All 4 cases are synthetic fixtures (`SYNTHETIC_FIXTURE`), `n = 4` is a dry-run sample, and all roles were simulated by AI agents (`AI_SIMULATED_H06_DRY_RUN`). This report **does not** establish human professional coach benefit (`human_coach_validation: NOT_RUN`), real-match generalizability, or causal win-rate lift.
