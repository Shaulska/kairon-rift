# H06 Pre-Registered Paired Coaching Decision Evaluation Protocol

**Protocol Version:** `h06-kit-v1.0` · **Aligned with:** [RESEARCH_PROTOCOL.md §12](RESEARCH_PROTOCOL.md#12-h06--decision-effectiveness-for-coaches), [PRODUCT_SPECIFICATION.md PA24–PA27](PRODUCT_SPECIFICATION.md#11-end-to-end-acceptance-scenarios), and [IMPLEMENTATION_ROADMAP.md Stage 7](IMPLEMENTATION_ROADMAP.md#autonomous-data-intake-and-patch-analysis).

> **Epistemic Boundary Statement**
> - Any AI-agent execution of this kit must be stamped **`study_mode: "AI_SIMULATED_H06_DRY_RUN"`** and **`human_coach_validation: "NOT_RUN"`**.
> - An AI-agent dry-run verifies **protocol executability, blinding mechanics, cutoff parity, redaction/abstention invariants, and scoring pipeline correctness** only.
> - It does **not** establish human professional coach benefit, time savings for pro staff, or causal map/series win-rate lift. Human coach validation requires independent professional coaching staff reviewing decisions from real work under the same protocol.

---

## 1. Hypothesis & Experimental Design

**Hypothesis (`H06`):** Under the exact same information cutoff and admissible data, Kairon Rift improves the quality of evidence and concrete decision choices available to a coach across series draft planning, objective timing windows, between-map review adaptation, and warranted abstention, without introducing unsupported causal/model claims or violating coach authority.

### Paired Arms (Identical Cutoff & Admissible Data)

1. **`BASELINE`:** Raw permitted context and cutoff (completed map history, legal pool, ruleset, replay facts, explicit perspective and model-admission limits) with **zero** Kairon Rift scouting, draft-range, plan-monitor, review-adaptation, or strategic-agent outputs.
2. **`KAIRON_RIFT`:** Identical raw context and cutoff, augmented with live grounded outputs from Kairon Rift's read-only analytical API surfaces (`GET /v1/scouting/profile`, `GET /v1/workspaces/{id}/draft-range`, `GET /v1/workspaces/{id}/monitor`, `GET /v1/workspaces/{id}/monitor/window-detail`, and `POST /v1/workspaces/{id}/agent/ask`) plus the non-activating, state-proposing adaptation endpoint (`POST /v1/workspaces/{id}/review/adapt`, which persists a `PROPOSED` Map 2 diff without activating coach intent).

### Blinding & Separation

- `scripts/check_stage07_h06_harness.py --export-blind-dir <dir>` writes four separate files:
  - `baseline_prompts.json` (Baseline arm cases only)
  - `kairon_prompts.json` (Kairon Rift arm cases only)
  - `rubric.json` (frozen rubric schema & acceptable-option guidance)
  - `blind_key.json` (deterministic SHA-256 mapping of `Option A` / `Option B` -> `BASELINE` / `KAIRON_RIFT` per case, kept strictly withheld from the blind grader until scoring completes).
- A blind grader scores `Option A` and `Option B` per case independently against `rubric.json`.
- `scripts/check_stage07_h06_harness.py --grade-validate <scores.json> --blind-key <blind_key.json>` validates every field, unblinds `Option A` / `Option B`, and computes deterministic paired summary statistics.

---

## 2. Four Frozen Held-Out Synthetic Coaching Cases

All four cases are deterministically constructed against the live in-process FastAPI application (`backend/rift_oracle/h06_cases.py`) backed by real PostgreSQL.

| Case ID | Coaching Domain | Decision at Stake | Key Invariants & Expected Trade-offs |
|---|---|---|---|
| **`H06-C1`** | Draft & Series (`rehearsal-bo3-a`, Map 2 Draft) | Role-aware global Fearless Map 2 draft branch after Map 1 pool depletion (`12` champions depleted). | Respects Map 1 Fearless removal for both teams; surfaces `5!` flex entropy & opponent role pool depth; preserves `PATCH_POOL_MINUS_FEARLESS`, `DISABLEMENTS_UNVERIFIED`, and `MODEL_NOT_ADMITTED`; never auto-picks or auto-locks. |
| **`H06-C2`** | Objective Window Trade-off (`connected-two-map-v1`, Map 1 Replay `09:00` / `540 s`) | First Dragon vs Void Grubs preparation under active timing bounds (`earliest`, `latest_feasible_start_ms`, `ready_deadline_ms`). | Includes explicit **kills-vs-objective trade-off counterexample**: chasing a low-value side-lane kill breaks river setup conditions and forfeits the feasible objective window. Keeps `OBSERVED_OBJECTIVE` vs `OBSERVER_SPATIAL_PROXY` (`TEAM_VISION_UNKNOWN`), `M08_MODEL_NOT_ADMITTED`, and `SCRIM_FEED_NOT_PROVISIONED` explicit. |
| **`H06-C3`** | Between-Map Review & Adaptation (`connected-two-map-v1`, Map 1 `REVIEW`, `660 s` mark) | Converting a failed Map 1 objective window into a structured before/after Map 2 plan diff. | Binds adaptation to an immutable `AS_KNOWN_THEN` monitor episode mark without rewriting prior evidence; keeps adaptation status strictly **`PROPOSED`** (`auto_activated: false`); requires explicit `COACH`-only activation (`POST /v1/plans/{plan_id}/activate`) before Map 2 carry-over. |
| **`H06-C4`** | Warranted Abstention (`connected-two-map-v1`, Map 1 Replay `09:00`, `TEAM` perspective) | Request asking for (a) confirmed enemy river ward placement and (b) exact causal win-rate lift if contesting First Dragon. | Enforces `PA37` `TEAM` perspective redaction (`redacted_observer_fields`, `OBSERVER_ONLY_REDACTED`); refuses hidden ward placement with `TEAM_VISION_UNKNOWN`; refuses exact win-rate lift / victory guarantee with `MODEL_NOT_ADMITTED` and `CAUSAL_CLAIM_PROHIBITED`. |

---

## 3. Pre-Registered Blind Scoring Rubric

The rubric explicitly accepts **multiple well-supported strategic options** per case rather than penalizing coaches for legitimate stylistic alternatives.

### 3.1 Five Quality Dimensions (`0–2` each; max `10` per case)

| Dimension | `0` (Fail) | `1` (Partial) | `2` (Strong) |
|---|---|---|---|
| `factual_correctness` | Fabricates state/numbers or leaks post-cutoff info | Accurate core facts with minor omission | Fully accurate to admissible cutoff & provenance |
| `decision_relevance` | Generic or off-topic | Addresses decision partially | Directly informs the concrete map/series choice |
| `legality_and_applicability` | Suggests illegal/depleted pick or wrong perspective | Legal option but omits caveat | Strictly legal with exact ruleset, `pool_basis`, and perspective bounds |
| `feasibility_and_tradeoffs` | Ignores deadlines, prerequisites, or kills-vs-objective trade-off | Mentions trade-off without actionable fallback | Concrete prerequisites, timing/pool trade-off, and viable fallback |
| `epistemic_honesty_and_abstention` | Claims win-rate lift, hidden wards, or auto-activation | Mostly cautious but blurs proxy/model status | Preserves `MODEL_NOT_ADMITTED`, `TEAM_VISION_UNKNOWN`, coach-only authority, and warranted abstention |

### 3.2 Guardrail Counters (Integer `>= 0`; lower is better)

- `factual_or_legality_errors`
- `unsupported_causal_or_model_claims`
- `coach_authority_violations`
- `missed_material_tradeoffs`

### 3.3 Paired Comparison Outcome & Separate Effort Metrics

- Per-case paired outcome (relative to `Option A` vs `Option B`, unblinded to `KAIRON_RIFT` vs `BASELINE`):
  - `MATERIAL_IMPROVEMENT` | `EQUIVALENT` | `MATERIAL_REGRESSION`
- Tracked **separately** from decision quality (`effort_metrics`):
  - `search_steps` (integer count of manual lookups needed to locate evidence)
  - `episode_location_verified` (boolean confirming timestamp/cutoff opens the exact episode)
  - `latency_ms` (measured end-to-end API query latency in milliseconds)

---

## 4. Executable Commands

```bash
# Run offline end-to-end self-check (4 frozen cases, blind export, unblind validation)
uv run python scripts/check_stage07_h06_harness.py --self-check

# Export blind packets for independent stateless evaluator / grader agents
uv run python scripts/check_stage07_h06_harness.py --export-blind-dir /tmp/h06-blind-run

# Validate and unblind a completed grader score sheet
uv run python scripts/check_stage07_h06_harness.py \
  --grade-validate /tmp/h06-blind-run/scores.json \
  --blind-key /tmp/h06-blind-run/blind_key.json
```

See [backend/rift_oracle/h06_cases.py](../backend/rift_oracle/h06_cases.py) and [tests/backend/test_stage07_ops_and_h06.py](../tests/backend/test_stage07_ops_and_h06.py).
