# KR-GRID-02 · Stage 1 Multi-Module Research Protocol

**Status:** `PREREGISTERED_FOR_EXPLORATORY_DEV` (WF-086); prospective `FRESH_HOLDOUT` (60 sealed Series State series from WF-085) remains **100% SEALED** for separately authorized WF-087.
**Serving Admission:** `MODEL_NOT_ADMITTED` (G0–G8, PA24–PA27, causal victory claims, and H06 coach benefit remain OPEN / NOT_MEASURED).
**Aligned Specifications:** [IMPLEMENTATION_ROADMAP.md](IMPLEMENTATION_ROADMAP.md) v0.17, [ENGINEERING_DECISIONS.md](ENGINEERING_DECISIONS.md) (ADR-012), [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md) v0.7 (§5.4), [MATHEMATICAL_CORE.md](MATHEMATICAL_CORE.md) v0.7 (§4–§8), [GRID_SOURCE_ADMISSION.md](GRID_SOURCE_ADMISSION.md).

## 1. Execution Regimes and Custody Boundary

KR-GRID-02 separates exploratory development from prospective confirmation:

1. **`EXPLORATORY_DEV` (WF-086):** Executes on the 745 pinned GRID Starter LoL archives (`af2355877299e99b27e247951415e6fb5a40fc82`, 370,955,023 compressed bytes). Because the `kr-grid-01-v1` late split (`>= 2026-02-27`) was previously opened, **every 745-corpus result is strictly `EXPLORATORY_DEV`** and cannot support confirmatory promotion.
2. **Prospective `FRESH_HOLDOUT` (reserved for WF-087):** Uses the 60 fresh LoL Series State series outside the 745 starter archives discovered in WF-085. WF-086 makes zero requests against those 60 series; they remain 100% SEALED until a separately authorized registration freezes the WF-086 model artifacts and opens the frame.

All raw GRID rows, per-series diagnostics, and fitted private model files stay outside Git under `../stl-hackathon-2026-grid-starter/kairon-stage01-v016/kr-grid-02-exp/` (`0o700`) with a SHA-256 checksum manifest. Repository reports contain aggregate metrics only.

## 2. Splits, Observation Units, and Prequential Embargo

### 2.1. Chronological Whole-Series Splits (`kr-grid-01-v1` Preserved)

All modeling excludes the three regression series (`2754338`, `2885343`, `2953533`) and partitions admitted completed series by `scheduled_start` date (UTC):

| Partition | Date boundary (UTC) | Role in `EXPLORATORY_DEV` |
|---|---|---|
| `train` | `< 2025-08-13` | Parameter estimation |
| `tune` | `[2025-08-13, 2026-01-24)` | Hyperparameter & regularization selection |
| `cal` | `[2026-01-24, 2026-02-27)` | Post-hoc calibration fit (intercept-free symmetric scaling) |
| `late_dev` | `>= 2026-02-27` | Exploratory out-of-time evaluation (`EXPLORATORY_DEV`, non-confirmatory) |

No series crosses a partition boundary. Within-series maps stay in their series partition.

### 2.2. Strict `+24 h` Disclosure Embargo and Prequential State Updates

For every target map `m`, define `as_of(m)` as `first_draft_at(m)` (falling back to `started_at(m)` if draft timestamps are absent). For every completed series `s'`, define `released_at(s')` as the latest admitted event timestamp in `s'`.

- **Embargo invariant:** Observations from series `s'` may enter prequential state (Elo ratings, historical win rates, P1 role priors, champion action frequencies) for target map `m` if and only if:
  `released_at(s') + 24 hours < as_of(m)`.
- **Frozen hyperparameters during walk-forward evaluation:** Model weights, Elo update rate `K`, Elo scale, smoothing priors, and calibrator parameters are frozen after `train`/`tune`/`cal`. During `tune`, `cal`, `late_dev`, and future `FRESH_HOLDOUT`, only deterministic historical state counters update sequentially as earlier series cross the `+24 h` embargo.
- **No same-series or future leakage:** Earlier maps in the same series do not enter pre-series rating state unless explicitly modeled as mechanical Fearless carryover (`used_champions_prior_maps`), which is verified as available before map `m` draft starts.

## 3. M01-v2 / M04 — Orientation-Free Map Victory (`B0 → B1 → B2`)

### 3.1. Target and Denominator

- **Observation unit:** One valid completed map from an admitted session with P0 stable team IDs (`team_blue`, `team_red`), `started=True`, `finished=True`, and a unique boolean winner.
- **Target:** `Y = 1[Team A wins map]`. During training and evaluation, canonical pair ordering `(A, B) = (blue, red)` is paired with strict antisymmetry verification against the swapped orientation `(B, A) = (red, blue)`.

### 3.2. Antisymmetric Features and Exact Orientation Invariance

Every feature vector satisfies `f(A, B) = -f(B, A)` by construction:

- **`B0` (Side baseline):** `s_AB = +1` if A is Blue side else `-1`. Intercept-free logit `beta_side * s_AB` captures exact Blue-vs-Red frequency prior without team or draft features.
- **`B1` (Team strength & experience):** `B0` + prequential `+24 h` Elo rating difference `(R_A - R_B) / 400`, smoothed historical map win-rate difference `wr_A - wr_B`, and log-experience difference `log1p(n_A) - log1p(n_B)`. Elo `K in {16, 24, 32, 48}` and shrinkage prior are selected on `tune` only.
- **`B2` (Draft + P1 role priors + Fearless context):** `B1` + antisymmetric confirmed pick/ban indicator vector `(x_picks_A - x_picks_B, x_bans_A - x_bans_B)`, point-in-time P1 `5!` flex entropy difference, P1 unassigned-mass difference, P1 resolved-pick fraction difference (computed from strictly `+24 h` embargoed `build_priors` / `resolve_flex` on champion-only draft picks), champion historical win-rate prior difference (shrinkage-smoothed, `+24 h` embargoed), and Fearless carryover interaction (`s_AB * log1p(fearless_pool_used)`).

### 3.3. Estimators, Calibration, and Invariance Checks

1. **Intercept-free L2 Logistic Regression (`B0`, `B1`, `B2`):** `P(A beats B) = sigmoid(w^T f(A, B))`. Because `f(B, A) = -f(A, B)` and intercept is fixed at `0`, `P(A beats B) + P(B beats A) == 1.0` holds identically within `1e-12`.
2. **Antisymmetric CatBoost CPU (`B1`, `B2`):** Trained on symmetric mirrored pairs `{(f(A, B), y), (-f(A, B), 1 - y)}` and scored via `0.5 * (g(f(A, B)) + (1 - g(-f(A, B))))`, guaranteeing `P(A beats B) + P(B beats A) == 1.0` within `1e-12`.
3. **Symmetric Calibration:** Intercept-free temperature scaling `logit(p_cal) = a * logit(p_raw)` (`a > 0`) fitted exclusively on `cal` split by minimizing log loss.

### 3.4. Metrics and Uncertainty

- **Primary metric:** Binary Log Loss.
- **Secondary metric:** Brier Score.
- **Supplements:** ROC AUC, 10-bin ECE, map coverage, cold-team (`min(n_A, n_B) == 0`) vs warm-team breakdown, and seen-patch vs unseen-patch breakdown.
- **Paired uncertainty:** **2,000-draw whole-series clustered paired bootstrap** (`seed = 20261206`) for `B1 - B0` and `B2 - B1` (negative delta = improvement).

## 4. M02-v2 — Opponent Draft Range (`PATCH_POOL_MINUS_FEARLESS`)

### 4.1. Two-Tier Legal Action Set `C_i`

- **Observation unit:** One confirmed draft step `i` in a complete 20-step ordered draft (`turns 1..20`), evaluated **separately for Picks (10/map) and Bans (10/map)**.
- **Legal pool provenance:** `pool_basis = "PATCH_POOL_MINUS_FEARLESS"`, `pool_basis_caveats = ["DISABLEMENTS_UNVERIFIED"]`. Official historical champion rosters `P(patch)` are fetched read-only from Riot Data Dragon `/api/versions.json` and `/cdn/{build}/data/en_US/champion.json` matched to each map's exact historical patch (`15.1`–`16.17`) and cached locally with SHA-256 checksums. Maps with empty or unmapped patch strings are excluded with explicit reason (never substituted with latest patch).
- **Step mask `C_i`:** `P(patch)` minus champions already picked or banned at earlier turns `< t` of the current map, minus champions picked in earlier completed maps of the same Fearless series (`map_number > 1`).
- **Quarantine invariant:** Any observed action `y_i not in C_i` is quarantined and reported explicitly; `C_i` is never expanded post hoc.
- **Probability mask invariant:** Every candidate model enforces `sum_{c in C_i} p(c | x_i, C_i) == 1.0` within `1e-12` and `p(c | x_i, C_i) == 0.0` for all `c not in C_i`.

### 4.2. Candidate Models (Separate Fits for Picks and Bans)

1. **`M02-B0` (Smoothed Legal Popularity Baseline):** Embargoed `+24 h` action-type frequencies smoothed with uniform prior over `C_i`: `p(c | C_i) = (n_c + alpha / |C_i|) / (sum_{j in C_i} n_j + alpha)`, `alpha` selected on `tune`.
2. **`M02-L2` (SciPy L2 Conditional Multinomial Choice on `C_i`):** Conditional logit `p_theta(c | x_i, C_i) = 1[c in C_i] exp(w^T phi(c, x_i)) / sum_{j in C_i} exp(w^T phi(j, x_i))` fitted via `scipy.optimize.minimize(..., method="L-BFGS-B")` on `train` (L2 penalty tuned on `tune`). Features `phi(c, x_i)` use strictly `+24 h` embargoed counts: global action log-rate, acting-team action log-rate, opponent-team action log-rate (ban target / counter signal), side-specific action log-rate, draft-phase action log-rate, same-patch action log-rate, and acting-team pick-count indicator.
3. **`M02-CB` (Masked Nonlinear Ranker — CatBoost CPU):** Pointwise/listwise candidate scorer over `(step, c)` features for `c in C_i` (with exact softmax normalization over `C_i`), trained on `train` with early stopping / depth tuned on `tune`.

### 4.3. Metrics and P11 Blind Pick %

- **Primary metric:** Multiclass Log Loss over `C_i`.
- **Ranking & Top-K coverage:** Recall@5, Recall@10, Mean Reciprocal Rank (MRR), mean residual `OTHER` probability mass outside Top-5 and Top-10 (never renormalized to 1), eligible step counts by patch, quarantined out-of-set count, and 2,000-draw whole-series clustered paired bootstrap 95% CIs vs `M02-B0`.
- **P11 Blind Pick %:** For every pick in complete drafts, classify role state at pick time using embargoed P1 `resolve_flex` (`RESOLVED / FLEX_AMBIGUOUS / UNKNOWN`). Among `RESOLVED` picks, classify `BLIND` if the opponent team has not yet resolved a pick in that same role at the time of the pick, else `RESPONSE`. Report `RESOLVED`, `FLEX_AMBIGUOUS`, and `UNKNOWN` counts separately by side and pick phase.

## 5. M06 / M07-v2 — First Dragon vs Void Grubs Trade-Off & Spatial Proxies

- **Outcome extraction:** Uses P2 Option A monotone-zero witness (`allow_post_cutoff_witness=True`, `cutoff_seconds=600`), keeping `cutoff_seconds=600` strictly separate from `witness_seconds` and `witness_line` and retaining `OBSERVED_OBJECTIVE` provenance.
- **Joint table:** Full 3×3 team-map counts and rates across First Dragon (`YES / NO / UNKNOWN`) and Void Grubs (`YES / NO / UNKNOWN`), alongside any-dragon-by-600s × Void Grubs.
- **Spatial proximity timing (`OBSERVER_SPATIAL_PROXY`, `TEAM_VISION_UNKNOWN`):** First observed 2-second bin in `[240, 600]` s where a team places `>= 2` players in `BOT_RIVER` / `DRAGON_PIT_PROXIMITY` or `TOP_RIVER` / `UPPER_PIT_PROXIMITY`, plus player count in river/pit proximity around `[300, 360]` s and `[480, 540]` s. All spatial features carry `evidence_basis = "OBSERVER_SPATIAL_PROXY"` and `visibility = "TEAM_VISION_UNKNOWN"`; no ward placement or team-vision claims are permitted.
- **Cloud9 vs matched earlier-opponent cohort:** Compare Cloud9 team-maps against non-Cloud9 opponents from the same patch/season window on First Dragon rate, Void Grubs rate, joint Dragon+Grubs trade-off rates, and early river-entry proximity timing, reporting **explicit censoring sensitivity bounds** (imputing all `UNKNOWN` as `NO` vs all `UNKNOWN` as `YES`) alongside descriptive intervals.

## 6. Prospective `FRESH_HOLDOUT` Confirmatory Gates (WF-087 Only)

No gate below is evaluated on `late_dev` as confirmatory; these gates govern the future separately authorized opening of the 60 sealed fresh Series State series (WF-087):

1. **Custody & artifact freeze:** Protocol hash, frozen model weights, calibrators, Data Dragon patch roster SHA-256s, and exact candidate series IDs must be committed and hashed before reading any fresh match outcome or draft.
2. **M01-v2 / M04 confirmatory bar:** On valid completed fresh maps (`>= 95%` coverage), prequential `B1` or `B2` must beat `B0` on binary log loss with upper 95% series-bootstrap CI `< 0.0`, orientation symmetry error `<= 1e-12`, and ECE `<= 0.08`.
3. **M02-v2 confirmatory bar:** Separately for Picks and Bans, `M02-L2` or `M02-CB` must beat `M02-B0` on multiclass log loss with upper 95% series-bootstrap CI `< 0.0`, zero illegal probability mass (`<= 1e-12`), and zero silent `C_i` expansions.
4. **Admission boundary:** Passing prospective `FRESH_HOLDOUT` qualifies a model bundle for independent audit (G0–G8) and offline shadow review only; serving promotion and coach-benefit claims remain governed by PA24–PA27 and H06.
