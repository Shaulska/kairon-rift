# KR-GRID-03 · Stage 1 Player-Aware Uncertainty-Gated Map-Victory Protocol (`M01-v3`)

**Status:** `REGISTERED_FOR_DEV_AND_OPENED_DIAGNOSTIC` (WF-089).
**Serving Admission:** `MODEL_NOT_ADMITTED` (`G0–G8`, `PA24–PA27`, causal victory claims, and `H06` coach benefit remain OPEN / `NOT_MEASURED`).
**Predecessor Evidence:** [STAGE01_KR_GRID_02_PROTOCOL.md](STAGE01_KR_GRID_02_PROTOCOL.md) · [GRID_STAGE01_KR_GRID_02_HOLDOUT.md](audits/GRID_STAGE01_KR_GRID_02_HOLDOUT.md) (WF-088).
**Aligned Specifications:** [IMPLEMENTATION_ROADMAP.md](IMPLEMENTATION_ROADMAP.md) v0.17, [ENGINEERING_DECISIONS.md](ENGINEERING_DECISIONS.md) (ADR-012), [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md) v0.7 (§5.4), [MATHEMATICAL_CORE.md](MATHEMATICAL_CORE.md) v0.7 (§4–§8), [GRID_SOURCE_ADMISSION.md](GRID_SOURCE_ADMISSION.md).

---

## 1. Purpose and Remediation Scope

WF-088 single-shot prospective holdout evaluation showed that **M02-v2** (`M02_L2_cond`) passed its prospective log-loss and legality gates, whereas **M01-v2 / M04** failed confirmation (`B1`/`B2` lost to `B0_side`, `ECE = 0.0997–0.1338`, inverted `Warm` AUC `0.46–0.48`). `KR-GRID-03` registers the remediated map-victory family **`M01-v3`** while leaving M02-v2 and all `KR-GRID-02` artifacts untouched.

Four structural defects identified in the WF-089 Part A post-mortem motivate `M01-v3`:
1. **Removal of raw corpus-count `exp_diff`:** `log1p(n_A) - log1p(n_B)` rewarded historical corpus inclusion rather than team strength, dominating `B1_lr` logits (`mean |cal_logit| = 0.41–0.54`) with inverted `Warm` AUC and driving `ECE > 0.10`.
2. **Time-decayed player-level and team-level Glicko-2 ratings:** Starter teams partition into three disconnected regional components with median `382.2`-day staleness into WF-088, while active `player_id` rosters have higher cross-period overlap (`51.4%` player-maps vs `25.4%` both-team-seen maps) and exact 5-player parity across starter archives and Series State after filtering inactive no-champion bench rows.
3. **Uncertainty-aware shrinkage (`RD` / `g(RD)` & effective games `n_eff`):** Both rating mean (`mu`) and variance (`phi^2`) evolve under continuous-time Ornstein-Uhlenbeck decay (`half_life_days`), inflating `RD` back toward `RD_init` during inactivity so cold, stale, or weakly-connected matchups smoothly shrink toward `B0_side`.
4. **Compact, cold-unbiased draft features:** Replace sparse champion one-hots with Bayesian-shrunk player-champion comfort rate, decayed `(player_id, champion)` win rate, decayed global champion win rate, P1 flex features, and Fearless carryover.

---

## 2. Evaluation Regimes and Strict Custody Honesty

| Regime | Data Source | Confirmatory Status | Permitted Role in `KR-GRID-03` |
|---|---|---|---|
| **`EXPLORATORY_DEV`** | 745 pinned GRID Starter LoL archives (`train / tune / cal / late_dev`, excluding 3 regression series) | **Non-confirmatory** (`late_dev` previously opened) | Fit on `train`, tune hyperparameters on `tune`, fit post-hoc calibration and selective `RD` threshold on `cal`, evaluate `EXPLORATORY_DEV` on `late_dev`. |
| **`OPENED_DIAGNOSTIC`** | 56 already-opened WF-088 Series State series (`2026-10-14` – `2026-11-14`, `138` valid maps) | **Non-confirmatory (`ALREADY_OPENED`)** | Score **frozen** starter-trained models (`ZERO` refitting, `ZERO` retuning, `ZERO` recalibration) under `WALK_FORWARD_24H_EMBARGO` and `STATIC_STARTER_STATE` for remediation verification only. **NEVER** relabeled as `FRESH_HOLDOUT`. |
| **Future `FRESH_HOLDOUT`** | Brand-new unopened post-`2026-12-06` LoL tournament series (not yet available as of WF-089 Part C metadata check: `0` unopened series) | **Confirmatory (single-shot, pre-locked)** | Requires a separate future freeze manifest and lock document after new tournaments occur. |

All private artifacts, fitted models, and checksums live strictly outside Git under `../stl-hackathon-2026-grid-starter/kairon-stage01-v016/kr-grid-03-dev/` (`umask 077`). Repository docs contain aggregate metrics only.

---

## 3. Splits, Embargo, and Roster Extraction Parity

### 3.1. Chronological Whole-Series Splits (Starter `745` Corpus)

Identical to `KR-GRID-02` (excluding regression series `2754338`, `2885343`, `2953533`):
- `train`: `scheduled_start < 2025-08-13` (parameter estimation ONLY)
- `tune`: `[2025-08-13, 2026-01-24)` (hyperparameter selection ONLY)
- `cal`: `[2026-01-24, 2026-02-27)` (intercept-free `SymmetricCalibrator` & selective `RD` threshold ONLY)
- `late_dev`: `>= 2026-02-27` (`EXPLORATORY_DEV` evaluation ONLY)

### 3.2. Strict `+24 h` Disclosure Embargo

For every target map `m` at `as_of(m)`, completed series `s'` enters `PlayerTeamState` (team Glicko-2, player Glicko-2, decayed win rates, `(player_id, champion)` comfort/WR, global champion WR, P1 role priors) **if and only if**:
`released_at(s') + 24 hours < as_of(m)`.

Pending series are maintained in a deterministic `heapq` min-heap keyed by `(released_at, series_id)` so out-of-order `released_at` timestamps are never dropped or leaked early. Earlier maps of the same series never enter rating or comfort state before `released_at(s') + 24 h`; only mechanical Fearless carryover (`fearless_prior_picks`) is used within-series.

### 3.3. Active 5-Player Roster Extraction Parity

Both starter archives (`p1_players[team_id]`) and GRID Series State (`games[].teams[].players[]`) occasionally include a 6th inactive bench entry with `champion_name = None` (`13 / 2,670` starter team-maps; `2 / 276` WF-088 team-maps). `M01-v3` extracts the active playing roster deterministically by retaining players with non-empty `(player_id, champion_name)` (yielding exact 5-player rosters on `100.0%` of starter and WF-088 team-maps), with graceful fallback to available valid `player_id`s if champion names are absent. Note: `(player_id, champion_name)` pairing represents post-swap locked rosters at map start (`DRAFT_LOCK_POST_SWAP`); this provenance is retained explicitly.

---

## 4. `M01-v3` Model Architecture and Feature Ladder

### 4.1. Continuous-Time Decayed Glicko-2 State (`PlayerTeamState`)

With Glicko-2 scale `Q = 173.7178` (`400 / ln 10`), each team and each active `player_id` maintains `(mu, phi, sigma, w_eff, n_eff, last_at)` initialized at `mu = 0.0`, `phi = init_rd / Q`, `sigma = 0.06`, `w_eff = n_eff = 0.0`.

Given elapsed inactivity `dt_days = max(0, (as_of - last_at) / 86400)` and half-life `H = half_life_days`:
- Exponential decay: `decay = 0.5 ** (dt_days / H)`
- Mean reversion: `mu_eff = decay * mu`
- Stationary Ornstein-Uhlenbeck variance inflation: `phi_eff = sqrt(decay^2 * phi^2 + (1 - decay^2) * phi_init^2)`
- Decayed effective counts: `w_eff_now = decay * w_eff`, `n_eff_now = decay * n_eff`

During ingestion of a completed map (strictly after `released_at + 24 h`), pre-match effective states for both sides are computed simultaneously before applying exact Glicko-2 updates (`tau` volatility constraint, Illinois root-finder), ensuring exact Blue/Red update symmetry. Each player `p` on Team A updates against Team B's pre-match composite roster `(mu_roster_B, phi_roster_B)`:
- `mu_roster_A = mean(mu_eff_p for p in P_A)`
- `phi_roster_A = sqrt(mean(phi_eff_p^2 for p in P_A))` (mean variance preserves Glicko-2 scale and avoids treating 5 correlated teammates as independent draws).

### 4.2. Predictive Uncertainty Scaling (`g(RD)`)

For any pair `(A, B)` with rating deviations `(phi_A, phi_B)` and uncertainty scaling factor `rd_scale` (tuned on `tune` ONLY):
- `phi_pair = sqrt(phi_A^2 + phi_B^2)`
- `g_scaled(phi_pair) = 1.0 / sqrt(1.0 + 3.0 * (rd_scale * phi_pair)^2 / pi^2)`
- `glicko_diff = g_scaled(phi_pair) * (mu_A - mu_B)`

Because `phi_pair(A, B) == phi_pair(B, A)`, `glicko_diff(A, B) == -glicko_diff(B, A)` identically, and as `RD → RD_init` (cold start or prolonged inactivity), `glicko_diff → 0.0`.

### 4.3. Strictly Antisymmetric Model Ladder (ZERO `exp_diff`, ZERO Sparse One-Hots)

Every feature vector satisfies `f(A, B) = -f(B, A)` identically:

| Model | Estimators | Dim | Features |
|---|---|---:|---|
| **`B0_side`** | `SymmetricLogistic` | `1` | `[side]` (`+1` Blue, `-1` Red) |
| **`G1_team_glicko`** | `G1_team_lr`, `G1_team_cb` | `3` | `[side, team_glicko_diff, team_decayed_wr_diff]` |
| **`G2_player_glicko`** | `G2_player_lr`, `G2_player_cb` | `3` | `[side, player_glicko_diff, player_decayed_wr_diff]` |
| **`G3_hybrid_glicko`** | `G3_hybrid_lr`, `G3_hybrid_cb` | `5` | `[side, team_glicko_diff, team_decayed_wr_diff, player_glicko_diff, player_decayed_wr_diff]` |
| **`G4_hybrid_draft`** | `G4_hybrid_draft_lr`, `G4_hybrid_draft_cb` | `12` | `G3` (5) + `[player_champ_comfort_diff, player_champ_wr_diff, decayed_champ_wr_diff, p1_entropy_diff, p1_unassigned_diff, p1_resolved_diff, fearless_side]` |

Compact draft feature definitions (all strictly `+24 h` embargoed and cold-unbiased):
- `player_champ_comfort_diff`: `mean_A((n_eff(p, c) + m_c * p0) / (n_eff(p) + m_c)) - mean_B(...)` with `m_c = 5.0`, `p0 = 0.08` (cold player receives exact neutral `p0`, eliminating corpus-count bias).
- `player_champ_wr_diff`: `mean_A((w_eff(p, c) + 0.5 * 6) / (n_eff(p, c) + 6)) - mean_B(...)` (cold player receives exact neutral `0.5`).
- `decayed_champ_wr_diff`: `mean_A((w_eff(c) + 0.5 * 10) / (n_eff(c) + 10)) - mean_B(...)`.
- `p1_entropy_diff`, `p1_unassigned_diff`, `p1_resolved_diff`: point-in-time P1 `5!` flex features using strictly `+24 h` embargoed `build_priors` / `resolve_flex`.
- `fearless_side`: `side * log1p(len(fearless_prior_picks))`.

### 4.4. Hyperparameter Grids (`tune` ONLY) and Calibration (`cal` ONLY)

- **State hyperparameters (selected on `tune` via `G3_hybrid_lr` log loss):**
  - `half_life_days in {60.0, 120.0, 240.0}`
  - `init_rd in {250.0, 350.0}`
  - `tau in {0.3, 0.5}`
  - `rd_scale in {1.0, 1.5, 2.0}`
  - `wr_prior = 6.0` (fixed)
- **Estimator regularization (selected on `tune` per model):**
  - `SymmetricLogistic` (intercept-free L2): `l2 in {0.1, 1.0, 5.0, 20.0, 50.0}`
  - `SymmetricCatBoost` (mirrored training + pair-averaged scoring): `(depth, l2_leaf_reg) in {(3, 10.0), (3, 20.0), (4, 15.0), (4, 30.0)}`, `iterations = 200`, `lr = 0.05`
- **Post-hoc calibration (`cal` ONLY):** Intercept-free `SymmetricCalibrator` (`logit(p_cal) = a * logit(p_raw)`, `a in [0.05, 5.0]`), preserving `|P(A>B) + P(B>A) - 1| <= 1e-12`.

---

## 5. Explicit Selective-Coverage / Low-Support Abstention Policy

For each map, compute the symmetric combined roster rating deviation (in Glicko-2 RD points):
`rd_pair_roster = sqrt(rd_roster_A^2 + rd_roster_B^2)`.

- **Threshold tuning (`cal` ONLY):** From candidate thresholds `RD_THRESH_GRID = (260.0, 300.0, 340.0, 380.0, 420.0, 460.0)`, select per model the threshold achieving `>= 50%` coverage on `cal` that minimizes gated `cal` log loss (falling back to the minimum threshold meeting `>= 50%` coverage if ties occur).
- **Two mandatory evaluation views:**
  1. **Full coverage (`100%` maps):** Uncertainty-shrunk `M01-v3` probabilities across all valid maps.
  2. **Selective / gated coverage:**
     - `HIGH_CONFIDENCE_SUPPORT` slice (`rd_pair_roster <= rd_threshold`): evaluated directly against `B0_side` on the exact same slice, reporting map count and coverage `%`.
     - `GATED_100PCT` policy (`100%` maps): emits `M01-v3` when `rd_pair_roster <= rd_threshold` and emits `B0_side` (`LOW_SUPPORT_ABSTAIN`) otherwise. Because `rd_pair_roster(A, B) == rd_pair_roster(B, A)`, `GATED_100PCT` preserves exact orientation symmetry `<= 1e-12`.

---

## 6. Pre-Registered Confirmatory Bars for Any Future Sealed `KR-GRID-03` Holdout

These bars apply ONLY to a future brand-new, pre-locked, single-shot `FRESH_HOLDOUT` (post-`2026-12-06` tournaments); they do **NOT** confer confirmatory status to `EXPLORATORY_DEV` (`late_dev`) or `OPENED_DIAGNOSTIC` (`56` WF-088 series):

1. **Primary discrimination & calibration beat:** On valid completed fresh maps (`>= 95%` coverage), a pre-registered `M01-v3` candidate (full-coverage or `GATED_100PCT`) beats `B0_side` on BOTH binary Log Loss and Brier Score with **2,000-draw whole-series clustered paired bootstrap 95% CI upper bound `< 0.0`**.
2. **Calibration bar:** 10-bin `ECE <= 0.08` overall (and on `HIGH_CONFIDENCE_SUPPORT`).
3. **Exact orientation symmetry:** `max |P(A>B) + P(B>A) - 1.0| <= 1e-12` across all evaluated regimes.
4. **Warm-subgroup non-degradation:** No AUC inversion on `Warm` maps (`ROC AUC >= 0.55` on `Warm` subgroup).
5. **Admission boundary:** Passing a future sealed `FRESH_HOLDOUT` qualifies `M01-v3` for independent `G0–G8` audit and offline shadow review only; serving promotion (`MODEL_NOT_ADMITTED`), `PA24–PA27`, and `H06` remain separate owner-controlled gates.
