# Mathematical Core

**Kairon Rift — Competitive Strategy Intelligence** · v0.7 · 2026-12-05

Status: design specification. No described model is considered trained, validated, or suitable for recommendations until it passes the relevant research stage. Numerical admission thresholds, prior strength, search depth, and budgets are research/engineering decisions recorded before the final test. This documentation phase produced no datasets, model results, or benchmarks.

Foundation: [PRODUCT_VISION.md](PRODUCT_VISION.md), [STRATEGIC_FOUNDATION.md](STRATEGIC_FOUNDATION.md), [PRODUCT_SPECIFICATION.md](PRODUCT_SPECIFICATION.md), [DATA_ARCHITECTURE.md](DATA_ARCHITECTURE.md). Experiment rules: [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md); exact DTOs and enumerations: [API_CONTRACTS.md](API_CONTRACTS.md).

## 1. Purpose and Boundaries

Mathematical Core is the computational part of Kairon Rift's shared adaptive mechanism. It evaluates scenario ranges and compares feasible decisions for a specific team, opponent, patch, map state, and entire series. History, completed maps, current observations, and coach decisions share one context. Individual models serve this mechanism; they are not independent products.

The primary strategic objective is series victory. Map-win probability is an intermediate estimate. Kills, kill differential, total kills, gold, experience, items, objectives, lane pressure, and territory are distinct features or intermediate targets. None automatically replaces the final target. The loss function and selection criterion depend on the map/series task; accurate prediction of an intermediate measure does not establish strategic decision quality.

Responsibilities:

- Data Core supplies permitted, normalized point-in-time data, lineage, and use policy.
- Live Core reconstructs available state, manages temporal order, and triggers recalculation.
- Mathematical Core computes distributions, alternatives, uncertainty, evidence, and limitations.
- Strategic Agent explains and prioritizes admitted results without inventing probabilities.
- The coach activates strategic intent and selects actions; accepting advice is not execution.

The system assumes neither omniscience nor objectively optimal decisions under incomplete information, nor a proven win-rate improvement from a selected action. Insufficient evidence permits descriptive analysis, scenario comparison, or abstention.

## 2. State and Objective Formulation

At time t, available history H_t defines state s_t = f(H_t). Availability is constrained by time, rights, and perspective. History contains no future events, current-map outcome, subsequent drafts, or corrections unavailable in the selected reconstruction mode. Hidden fields retain an observability mask; research into hidden state uses a distribution rather than presenting a guessed value as fact.

Components of s_t:

- Tournament, patch, format, series score, ruleset, side, and confirmed roster context.
- Draft prefix, available actions, possible roles, and used-pick history.
- Relevant form, relative strength, pools, and style hypotheses.
- Observed time, resources, items, levels, objectives, positions, and visibility.
- Coach plan/constraints, accepted-decision history, and observed execution.
- Data freshness, completeness, provenance, and the model's permitted applicability domain.

Distinguish four objects:

1. `P_theta(z | H_t)` — scenario/event probability with an explicit horizon/condition.
2. `P_theta(W_map = 1 | H_t)` — map-win probability within a validated applicability domain.
3. `P_theta(W_series = 1 | H_t, pi, mu)` — series-win probability under our team's policy pi and opponent-response model mu.
4. `V_theta(s,a; assumptions)` — scenario utility of candidate a under specified transitions and subsequent decisions.

Observational `P(W | s,a)` is not causal `P(W | do(a),s)`. Forcing a pick in a simulator defines a model scenario but does not itself identify a real intervention effect. Scenario ranking is permitted only with that limitation and sufficient support.

`A(s_t)` is the set of legal, practically feasible candidates. Apply ruleset, policy, and constraints first. An unknown prerequisite is not satisfied. Do not combine constraints, risk, and preferences into an arbitrary score without a separate interpretation rule and validation.

Mutually exclusive, exhaustive outcomes sum to probability 1. Overlapping events need not be normalized together. A 70% probability is not 70% confidence in the model; estimate intervals, future-outcome variation, and support describe different things.

## 3. Shared Context, Versions, and Update Semantics

### 3.1. Request–Result Correlation

All models in one cycle receive one admitted `DecisionContext` version. It includes `schema_version`, `workspace_id`, `branch_id`, nullable `replay_session_id`, `series_id`, `series_context_id`, `series_context_version`, `map_id`, `game_no`, `mode`, `ruleset_id`, `patch_id`, `state_id`, `state_version`, `generation_id`, `snapshot_hash`, `as_of`, `cursor_game_ms`, `history_cutoff`, `availability_basis`, `perspective`, `visibility_scope`, `plan_id`, `plan_version`, `opponent_belief_version`, `feature_set_version`, `model_bundle_version`, `dataset_version`, `policy_id`, `policy_version`.

The response contains either `context` or `context_ref` with `immutable_context_id` and `context_hash` resolving to an immutable original-context version. These representations are mutually exclusive. Matching only map or minute is insufficient. Changed plan, perspective, policy, or replay generation makes the earlier response unsuitable for the current request even if the numerical prediction happens to match.

`branch_id` is stable scenario identity; `generation_id` is an execution epoch reset by seek/reset and does not replace branch identity. One active plan belongs to each branch. Caches and admission checks include explicit workspace/branch scope and relevant versions, cutoff, perspective, and rights. Semantic content hashes exclude random IDs/runtime metadata; instance IDs and generation separately protect against late responses. Exact rules belong to [API_CONTRACTS.md](API_CONTRACTS.md) and [LIVE_CORE.md](LIVE_CORE.md).

Continuous ingest and a frozen admitted calculation snapshot are distinct. A result retains its original state_version/as-of and is never relabeled as a newer state. Typed dependencies govern invalidation; unclassified changes use conservative invalidation/abstention. Scheduling and result validity follow the shared API/Live contract rather than an independent per-model policy.

### 3.2. Adaptation Without Hidden Retraining

An admitted model bundle contains frozen parameters, feature definitions, state-update rules, and calibrator. A new observation changes inputs, conditional distributions, and, where specified, a posterior/state tracker. This is not fitting global parameters to the current map.

Permitted state updates include confirmed series score, champion pool after completed picks, available previous-game statistics, rating state under a predefined rule, and posterior hypotheses about opponent priorities. Filter hyperparameters remain frozen. Changing weights, feature selection, calibration, or training rules creates a new research run/model version with separate admission.

Recommendation acceptance, a kill, a map win, or prediction–outcome agreement are not automatically causal reward labels. The ledger separately retains what was known, expected, proposed, decided by the coach, observed, and permitted to update.

### 3.3. Adaptation After a Map

After outcome confirmation, Live/Data Core create a new series-context version. Rules engine applies carryover constraints; models receive new evidence/history. Mathematical Core compares feasible next-map alternatives, and Agent may propose a plan revision. The coach activates intent; current estimates and conditions then update automatically within the active plan.

An incomplete or disputed map is not closed through a model assumption. Late correction preserves the original as-known-then result and creates a separate corrected reconstruction. The plan revision and original-time prediction are not rewritten.

## 4. Model System

**Initial evidence on professional data.** Stage 1 covers the complete pinned LoL inventory and uses the owner's Mac as the research host. M01 compares a historical map baseline with relative strength and regularized logistic regression before the draft. M02 compares smoothed legal popularity with regularized conditional choice on the full eligible action set at each observed step. Assess picks and bans separately. M06/M07 start with an observable early neutral-objective tendency, including the denominator and timestamp, as input for plan review.

The initial research stack uses Python 3.12 with uv, scikit-learn and SciPy for the baseline and choice objective, CatBoost CPU for nonlinear tabular comparison, and Optuna for bounded search. Candidate selection and calibration use earlier complete series. A sealed later period measures log loss, calibration, coverage, time and memory against the simple baseline. A scorer consumes the same frozen DecisionContext in batch and interactive use. Its typed ModelResult carries a permitted estimate, a descriptive observation or an explained abstention. G0-G8 govern admission. The interface can use descriptive scouting while predictive evidence is insufficient. [Research protocol](RESEARCH_PROTOCOL.md)

**Stage 1 methodology expansion (`KR-GRID-02`, ADR-012).** Follow-on Stage 1 modeling preserves every gate above while closing the structural gaps observed in `KR-GRID-01` v1:

- **M01 / M04 (`B0 → B1 → B2`):** replace frozen-history Elo with prequential walk-forward state updates (`+24 h` disclosure embargo, frozen hyperparameters) and antisymmetric orientation-invariant features (`f(A, B) = -f(B, A)`), then evaluate post-draft `B2` adding confirmed draft actions, point-in-time inferred roles and Fearless pool state.
- **M02:** separate `pool_basis = OFFICIAL_VERIFIED` (gated on dated tournament disablement lists) from `pool_basis = PATCH_POOL_MINUS_FEARLESS` (pinned Riot Data Dragon patch roster minus Fearless carryover and current-map picks/bans, tagged `DISABLEMENTS_UNVERIFIED`) so conditional choice (`SciPy`) and masked ranking candidates can be measured on picks and bans without overclaiming official tournament legality.
- **M03 / M04 role uncertainty:** derive pre-draft `P(role | player_id, champion)` priors solely from strictly earlier completed maps (GRID telemetry only) and compute exact `5!` flex assignments while surfacing flex entropy and `unassigned_mass`.
- **M06 / M07 / M08:** pair First Dragon with **Void Grubs** (`0–10 min` objective trade-off), add `nonPlayerCharacters` (`alive`/`respawnClock`/`position`), turret plates, early gold curves, 2-second `{x, y}` river-entry timing, `Control Ward` purchases and ultimate (`-r`) cast proxies strictly tagged `OBSERVER_SPATIAL_PROXY` (`TEAM_VISION_UNKNOWN`), and evaluate M08 dynamic win probability on 10-second snapshots with strictly causal smoothing.

| ID | Model | Input → output | Priority |
|---|---|---|---|
| M01 | Team Strength & Form | Available previous outcomes/context → relative strength/form | P0 |
| M02 | Opponent Draft Range | Prefix, legal actions, history → next-action distribution | P0 |
| M03 | Player-Champion Execution | Role, player, champion, history → execution profile with uncertainty | P0 descriptive; predictive after validation |
| M04 | Composition & Draft Evaluation | Partial/full draft, strength, style → conditional map estimate | P0; exact percentages only after gate |
| M05 | Fearless Series Planning | Series context, rules engine, M02–M04 → series-scenario comparison | P0; qualitative fallback permitted |
| M06 | Macro Pattern | Observed events → patterns and a defined event forecast | P1 |
| M07 | Timing & Power Spike | Draft, resources, items, levels → conditional action windows | P1 |
| M08 | Dynamic Win Probability | Permitted snapshots/history → P(win) over time | P1 |
| M09 | Strategic Decision Evaluation | Candidates, evidence, conditions, risk → comparison/ranking or refusal | P0 draft; P1 replay/live |

P0 denotes contest priority; P1 denotes subsequent integration depth. This does not require nine separate neural networks or limit the long-term product. Modules may reuse features/results if lineage reveals dependencies and prevents counting one signal twice.

Functional-module status differs from model status. M05 can correctly display available pools and legal branches before a win model is admitted. M03 can support scouting without entering a predictive score. Record such degradation in the interface and acceptance criteria.

## 5. M01 — Team Strength & Form

### 5.1. Task and Baselines

A baseline must explain outcomes through relative team strength before adding draft information. Initial progression: historical win frequency/side adjustment, then a regularized relative-strength model such as Elo state or Bradley–Terry. Research form:

`logit(p_A) = alpha + R_A - R_B + beta_side + context_terms`.

Determine R scale, regularization, and context terms on train/validation. Professional-team relative strength is an internal research component; do not present it as official Riot ranked MMR, an individual account rating, or a validated substitute for official rank. Public applicability is separately checked under [COMPETITIVE_INTEGRITY.md](COMPETITIVE_INTEGRITY.md).

Update rating state only after outcome availability. In prequential evaluation, permitted state updates from earlier outcomes differ from retraining parameters on test. Fix the evaluation regime in advance and apply it equally to baseline and challenger.

### 5.2. Form and Roster

Form is a testable hypothesis about recent deviation from baseline strength. Candidates include exponential decay, historical windows, residuals against expected outcomes, and changes in observed execution. “Last five wins” is not the default definition of form.

Establish roster, roles, and player affiliation as-of. Do not project the current final lineup backward onto earlier dates. Combine history across lineups only under a declared partial-pooling rule; a transfer is not a proven cause of strength change. Weakly connected inter-league comparisons require separate uncertainty/OOD handling.

### 5.3. Output and Fallback

Output includes relative strength, roster status, historical window, support, uncertainty method, and versions. Insufficient data uses an admitted group prior or produces a descriptive result/refusal. Unknown roster prevents an individual recommendation.

Acceptance: sequentially adding an available outcome changes only subsequent values; final-outcome backfill does not change a retained past prediction; the rating-only baseline is reproducible and available independently of complex modules.

### 5.4. Target, Shrinkage, and Support Unit

Team strength is task-relative. M01 for map victory is trained/evaluated on map outcomes with the relevant loss. Mean kill differential, tempo, or resource advantage may be separate features/targets; renaming their score “strength for victory” does not create a win model. Hierarchical pooling, recency decay, and shrinkage toward team/role/group priors remain candidates. Determine their parameters and usefulness on train/validation for the target; no universal fixed weights are assumed.

For nonnegative weights `w_i`, distinguish:

- `n` — raw observation count with stated unit/eligibility.
- `weighted_support = sum_i w_i` — total weight; diagnostic, not automatically effective sample size.
- `n_eff = (sum_i w_i)^2 / sum_i(w_i^2)` — Kish ESS for a declared weight interpretation and comparable independent observations; undefined when total weight is zero.

Kish ESS describes weight concentration. It does not itself correct correlation between maps/states in a series, capture all model uncertainty, or replace series count. `support.effective_n` accepts only a methodologically defined quantity with retained formula, unit, and assumptions; otherwise it remains `null`. Store total weight and computation method in linked diagnostics without changing the canonical DTO. Weight rescaling can change weighted support while preserving Kish ESS, so their thresholds are not interchangeable.

Rating, form, style, and individual priors may use the same outcomes. Lineage exposes shared observations; do not count them as independent confirmations or add them into an arbitrary confidence score. Test incremental contribution through nested ablations and temporal out-of-fold features under Research Protocol.

## 6. M02 — Opponent Draft Range

### 6.1. Decision Unit and Feasible Set

Each observation i is one confirmed draft step: context x_i, action type, feasible action set C_i, and selected action y_i. Model picks/bans separately or condition explicitly on action type. Order, phase, side, and ruleset define C_i; the model does not decide legality.

Target: `P(next_action = c | prefix, phase, side, series_context, opponent, patch, roster, C)`.

Construct `C_i` from the state before the action. A future ban or final role assignment cannot mask the current step. Preserve flex-pick roles as a distribution/set until confirmed.

### 6.2. Eligible Opportunities: Descriptive Frequency and Choice Probability

For champion c scouting, define:

- `N_c = sum_i 1[c ∈ C_i]` — number of relevant choice opportunities.
- `n_c = sum_i 1[y_i = c]` — number of selections.
- `r_c = n_c/N_c` when `N_c > 0` — descriptive selection frequency when available.

Denominators use consistently defined phase, side, context, and action type. Unknown availability is not counted as availability. Report excluded observations separately.

**The r_c frequencies do not automatically form one categorical distribution.** Synthetic example: two decisions offered A/B and selected A, B; two more offered B/C and selected B, C. Then r_A = 1/2, r_B = 2/4, r_C = 1/2, summing to 1.5. The individual descriptive rates are not wrong, but cannot be displayed as probabilities of mutually exclusive next picks.

For a shared sample N with the same choice set C, a smoothed multinomial form is valid:

`p_c = (n_c + alpha * q_c)/(N + alpha)`, where `sum_(c∈C) q_c = 1`.

Do not substitute each class's own N_c into this formula and declare the result a normalized distribution.

In M02, a draft opportunity uses the ordered legal prefix and current acting team. Map side and draft priority are distinct features and conditioning variables. Their values and relationship are determined by the admitted match context and rule profile. P11 descriptive blind-pick counts use role information available at the pick, with an explicit classifiable denominator and coverage for missing or flex-ambiguous cases.

### 6.3. Baseline with Changing Choice Sets

For arbitrary C_i, the baseline predictive candidate is a positive-weight model normalized over the current set:

`p_theta(c | x_i, C_i) = 1[c∈C_i] * exp(eta_theta(c,x_i)) / sum_(j∈C_i) exp(eta_theta(j,x_i))`.

Parameters may begin with regularized champion/phase/context effects and partial pooling. Estimate them through conditional choice likelihood:

`L(theta) = -sum_i log p_theta(y_i | x_i,C_i) + regularization(theta)`.

A group prior must be defined over legal actions. Without a trained model, a prior-only baseline may be shown if explicitly named and appropriately validated. Normalizing heuristic weights makes numbers sum to 1 but does not establish calibration or remove selection bias; that variant also requires evaluation.

Add complexity sequentially: prefix context, flex roles, opponent effects, patch effects, responses to our choice. Select alpha/regularization, hierarchy level, and unseen-champion handling on validation. A selected action absent from C_i indicates a data/ruleset error and quarantine, not automatic expansion of C_i.

### 6.4. Ranges, Coverage, and Evaluation

Top-K preserves original probabilities and residual mass `OTHER`. Do not renormalize displayed Top-K to 1. Rollout retains path probability and discarded mass; label beam search an approximation. Invalid action streams or empty choice sets produce a reason code, not an arbitrary champion.

Metrics: multiclass log loss, Brier, top-k recall, reliability, legal-action coverage, and breakdowns by phase/side/patch/series map. Do not improve metrics by excluding difficult valid requests without reporting coverage. Picks and bans receive separate reports; availability-conditional comparison remains important descriptive evidence.

## 7. M03 — Player-Champion Execution

The profile includes champion experience in the relevant role, pick frequency, resource-development tempo, observed early-game tendencies, and objective activity. Popularity, historical results, and execution are distinct. Few games do not establish low skill.

Observed measures depend on team, opponent, role, and patch. Candidates include hierarchical shrinkage, contextual normalization, intervals, and group priors. Preserve missingness; unknown experience must not become a zero skill score.

Inputs use only available historical information. A current-map metric cannot enter that map's pre-match profile. Final role may label a role-inference task but cannot be a known early-prefix feature.

H02 compares the same baseline pipeline with/without the individual block. Unstable or absent improvement leaves the profile as descriptive scouting. Useful pool facts need not be removed because predictive inclusion fails its gate.

Player/champion features are research candidates with definitions, provenance, availability time, and applicability scope. Test incremental value for the intended target against a comparable baseline/split. A feature's presence in the specification does not establish win-prediction or series-strategy quality.

## 8. M04 — Composition & Draft Evaluation

### 8.1. Hypothesis and Complexity Progression

H01: draft, execution style, and relative strength together may improve win prediction over strength-only. Testable blocks:

- Champion/role/side/patch, role flexibility, and pool availability.
- Regularized interactions and synergies/counters.
- Composition features from a verified versioned taxonomy: engage, range, protection, scaling, objective control.
- Historical style and fit between intended plan and execution.
- Relative strength, individual block after validation, and series context.

Retain the baseline ladder:

| ID | Contents |
|---|---|
| B0 | Available historical win frequency/side |
| B1 | B0 + relative strength; form as a separately tested block |
| B2 | B1 + draft |
| B3 | B2 + style and interactions |
| B4 | B3 + Player-Champion Execution |

The initial candidate is regularized logistic regression. Investigate LightGBM and other challengers after a correct baseline. Do not choose a model from one impressive match. Coefficients are not causal effects; season, patch, and team breakdowns remain part of validation.

### 8.2. Full and Partial Drafts

A full draft estimates the outcome with known composition and admissible context. A prefix must account for completion distribution d and, when roles are unknown, assignments r:

`P(win | prefix, context) = sum_(d,r) P(win | d,r,context) * P(d,r | prefix,context,pi,mu)`.

Completion distribution depends on both the opponent model and our assumed future-decision policy. Retain these assumptions. For a forced candidate a, first extend the prefix by a legal action, then construct feasible continuations. This is a conditional model estimate, not an established intervention probability.

An alternative is a separately validated prefix model. Do not evaluate it by supplying the final draft as though known from the first step. Training/evaluation keep every prefix of a map/series in the same temporal split.

### 8.3. Search Truncation and Computational Uncertainty

Let retained completions have original masses q_j summing to r ≤ 1 and predictions p_j. Their contribution is `S = sum_j q_j*p_j`. If omitted completions' win probabilities are known only to lie in [0,1], the complete model mixture is bounded by `[S, S + (1-r)]`.

This range describes **unaccounted search mass**, not a model confidence interval. S/r is conditional on the completion belonging to the retained set and must not be presented as the full probability. Narrower residual estimates require a justified model or Monte Carlo with numerical-error estimation.

The UI separately labels full/partial draft, continuation policy, coverage, support, and uncertainty type. If the percentage gate fails, show permitted qualitative comparisons/observations rather than pseudo-probabilities.

### 8.4. Coherent Scenarios and Observation Updates

A joint-model candidate defines trajectory distribution `q_j = P(z_j | H_t, pi, mu)`. A trajectory links compatible draft continuations and, at the relevant horizon, timing, objectives, resource consequences, positional conditions, and map outcome. Event/resource estimates project **one** distribution: `P(E | H_t) = sum_j q_j * I[E(z_j)]`, `E[R | H_t] = sum_j q_j * R(z_j)`. A complete finite set has `sum_j q_j = 1`; truncation follows §8.3 with explicit residual mass. Do not create physically or ruleset-incompatible combinations to obtain desired marginal probabilities.

Separately calibrated duration, objective, and resource forecasts do not automatically permit multiplying their probabilities: dependence requires a joint model or explicitly justified conditional factorization. An empirical scenario set is limited by its support; absence of a rare outcome does not establish impossibility. Declare limitations, residual handling, and insufficient-support fallback.

With a probabilistic observation model, update weights after observation `o` as `q'_j = q_j * L(o | z_j,H_t) / sum_k[q_k * L(o | z_k,H_t)]`. Register likelihood assumptions, transitions, and hidden-state handling with the model. A zero denominator means incompatible support/observation and requires specified recovery or abstention, not silent normalization. Conditioning on a confirmed previous map with frozen parameters follows §3.2 and is not retraining.

Constraining the permissible range is not itself that update. For example, transforming a final event-count forecast using `K' = max(K, k_observed)` merely prevents a total below the already observed count; it defines no likelihood, redistributes no hypotheses on that basis, and proves no live-forecast calibration. Every such transform needs its own definition/validation; do not label it Bayesian updating or validated probability adaptation.

## 9. M05 — Fearless Series Planning

### 9.1. Series State and Rules

Compare series strategies while accounting for pool depletion and changing context. Version the rules engine separately; no tournament regulation is universally assumed. State contains score, map number, previous picks, separately confirmed map-side and draft-priority assignments, the selection policy under the applicable ruleset, current prefix, roster, patch, beliefs and coach constraints.

Do not mix ban history with pick history. Carry over only ruleset-defined constraints. A previous map changes availability after the relevant confirmed transition; predicting that a champion will be selected does not block it as already used. Rules contracts/fixtures: [FEARLESS_RULES.md](FEARLESS_RULES.md).

### 9.2. Two Transition Levels

**Draft-step level.** An action is one specific pick/ban by the active side. Transition changes prefix, legality, and turn without resolving a map outcome. The relevant side's policy supplies probabilities. Draft completion yields compositions and role uncertainty.

**Map-step level.** Our action is a specified draft/map-plan policy or scenario; the opponent response is a policy model. After obtaining a complete draft, evaluate map outcome, then transition to the next series map. Apply map-win probability once at map-step, not after each pick.

The general recursion for a fixed policy pi is:

`F_pi(s) = sum_a pi(a|s) * sum_b P_mu(b|s,a) * sum_o P_theta(o|s,a,b) * F_pi(T(s,a,b,o))`.

At map-step, a/b are policies or complete map scenarios, o is the modeled outcome/observation, and T is the series transition. Draft-step needs its corresponding draft-value recursion without fictitious map completion. Implementation must explicitly type action level.

Terminal conditions: F(s)=1 when our team reaches the required wins; F(s)=0 when the opponent does. Unplayed maps receive no artificial outcomes.

### 9.3. Simplified Computable Form

A first scenario prototype may integrate complete drafts d at series state S:

`F_pi(S) = sum_d Q_(pi,mu)(d|S) * [p_theta(d,S)*F_pi(T_win(S,d)) + (1-p_theta(d,S))*F_pi(T_loss(S,d))]`.

If the next side or draft priority is unknown, represent feasible joint assignments under a declared selection model and the verified ruleset. If future beliefs depend on detailed observations absent from the simulator, use a reduced state with explicit limitations or separately model the observations. Preserve the cutoff and branch isolation for future actions and telemetry.

Do not multiply fixed probabilities across all maps when side choice, pool, score, and subsequent decisions depend on earlier outcomes. A local advantage on one map is not automatically a series-strategy advantage.

### 9.4. Search, Sensitivity, and Fallback

Initially compare several specified legal coach strategies. Fixed-seed Monte Carlo and bounded beam search are implementation candidates. No complete global optimum is promised. Report budget, coverage/approximation error, response assumptions, and sensitivity to the win model, pool, side, and opponent policy.

Without admitted map/series probabilities, the planner remains useful: available champions, blocking reasons, depletion risks, two retained legal alternatives, and execution conditions. These results receive no invented percentages.

Acceptance covers terminal states, BO3/BO5, blocks, no duplicates, undo/branch, side/ruleset transitions, exhausted candidate sets, determinism, and agreement with exact computation on a small synthetic tree. Within-series beliefs add a check: admit a new outcome only after confirmation; do not change retained previous-map predictions.

For P11, expose patch- and role-specific descriptive counts with the denominator resolved by the relevant choice set or played cohort. Use versioned match-patch evidence and blind/flex status as known on the decision. Unresolved roles remain unknown. Separate observed late-map rates from forecast or scenario values. For BO3 and BO5, first produce legal conditional continuations and depletion effects with the existing series transitions. Use numerical comparison only after support, applicability and calibration are admitted for the target. [P11](PRODUCT_SPECIFICATION.md#p11-meta-and-patches) · [Research protocol](RESEARCH_PROTOCOL.md)

## 10. M06 — Macro Pattern and Event Prediction

Begin with fields actually confirmed by [DATA_AUDIT.md](DATA_AUDIT.md): objective events, windows, sequences, and coordinates of sufficient quality. Specific ward/item/position coverage remains unestablished. A path reconstructed from sparse frames must not be presented as an exact route.

Every task defines:

- Event definition and observation unit.
- Risk set: states in which the event remains possible.
- Horizon and snapshot-sampling policy.
- Post-cutoff label, outcome-observability conditions, and censoring.
- Competing outcomes and incomplete-feed handling.
- Feature sources, denominator, and evaluation grouping.

Example: probability that our team takes the next available dragon within a specified horizon, given observed state. An unavailable objective is outside that risk set. Map completion may be a competing outcome; recording interruption does not make absence of an event a true negative. Fix the exact interpretation before test.

Horizons of 60/120/180 seconds remain v0.1 candidates, not accepted parameters. Selection depends on observation cadence, task utility, and label quality. Baseline: contextual frequencies/logistic model; challengers: hazard model or other ML after baseline validation.

An opponent-specific pattern is compared with league and own-team profiles and includes support/evidence. After earlier maps, a frozen-state profile may update through a preregistered rule; an independent ablation compares it with static history. Several events from one episode do not increase the number of independent series.

## 11. M07 — Timing & Power Spike Intelligence

A power window is a conditional opportunity to act, not a universal champion power score. Inputs: draft, time, gold/XP, items, levels, resources, objectives, positions, observed readiness, and opponent state. Unknown cooldowns/intent remain unknown.

Logical `TimingWindow` structure:

| Group | Contents |
|---|---|
| Identity | window_id, version, context reference, plan relationship |
| Opening | Opening conditions; predicted earliest/latest game time with sufficient support |
| Feasibility | Prerequisites and confirmation of each; lead time or reason it is unknown |
| Closing | Closing conditions, expiry, cancellation condition/reason |
| Action | Candidate, decision actor, permitted mode, alternative plan |
| Update | Next check/event, freshness, relationship to new state/context |
| Evidence | Evidence, uncertainty type, support, assumptions |

States: `NOT_STARTED | OPEN | CLOSED | INVALIDATED | UNKNOWN`. The earlier draft's `confidence` label does not denote an arbitrary number: use typed uncertainty from §14 and the canonical API.

Actionability requires preparation time. If execution must begin before the window closes, account for travel/reset/preparation when estimates exist. Unknown lead time is not zero. Compare time in the correct domain: game minute, replay cursor, and wall-clock latency differ.

Expected item purchase and confirmed purchase are different evidence. A window may remain conditional until confirmation; loss of a condition closes or invalidates it. Do not explain a timing hypothesis using a future purchase already visible in the full replay.

H04 tests items/levels' incremental value beyond minute+gold+draft. Separately test timing-card usefulness for actions and prerequisite/expiry correctness: accurate timing prediction alone does not establish recommendation usefulness.

## 12. M08 — Dynamic Win Probability

Target: `P(win | H_t)` on permitted snapshots. The baseline uses game time and gold differential; subsequently investigate draft, team strength, levels/items, objectives, and macro patterns. New observations recompute the forecast with an unchanged model bundle.

Fix snapshot sampling independently of future outcomes. Do not select only points before known fights or abrupt outcome changes and present them as uniform live evaluation. Dense snapshots of a long map must not automatically give it more weight than a short map; preregister map/series aggregation or weighting.

Every snapshot of a series belongs to one split. Compute metrics by phase and aggregate by map/series. Charts must not use two-sided smoothing with future values. Any additional temporally causal smoothing receives a separate name and calibration check; retain the raw forecast.

Missing events, stale sources, or changed perspective invalidate dependent forecasts under the contract. Show data age to users. Replay is not labeled current live, and observer knowledge is not presented as team knowledge.

## 13. M09 — Candidates, Recommendations, and Plan Adaptation

### 13.1. Evidence and Output Policy

Three evidence classes:

- `OBSERVED` — verified observation/frequency without a causal claim.
- `MODEL_ESTIMATE` — conditional model estimate within its permitted domain.
- `CAUSAL_EVIDENCE` — a separately identified effect study with assumptions; not assumed in the MVP.

Evidence class describes claim provenance, not model admission/status. A weak observation remains weak despite a correct OBSERVED label.

Evaluate V for candidate a only under an explicit response/transition policy. Check rights, mode, legality, state, and prerequisites first; then support, validity, uncertainty, and assumption robustness. A statistically unsupported alternative receives no priority merely because an extrapolating model emits a large number.

The result may:

1. Show a descriptive fact.
2. Compare two conditional scenarios with limitations.
3. Propose an action with timing and an alternative.
4. Abstain, giving a reason and the next useful check.

No support/overlap, poor calibration, OOD, conflicting data, stale snapshot, unknown prerequisite, or prohibited mode can lead to `NO_RECOMMENDATION`. A permitted descriptive fact may remain available separately.

For first-implementation admission, ACTION_OPTION action_basis distinguishes PLAN_DERIVED, DETERMINISTIC_RULE, and MODEL_DERIVED. An option derived from an active coach plan or deterministic legal rule may use verified prerequisites without a trained win model; it does not claim estimated superiority or benefit. A MODEL_DERIVED comparison/ranking requires the relevant trusted validation/admission. Exact DTO and gates are owned by API/Strategic Agent. Neither arbitrary LLM advice nor invented confidence is a model-free fallback.

### 13.2. Temporal Validity and Human Decisions

A recommendation has its own lifecycle: `PROPOSED | ACTIVE | SUPERSEDED | EXPIRED | REVOKED`. Coach response is separate: `PENDING | ACKNOWLEDGED | ACCEPTED | DEFERRED | REJECTED`. `ACCEPTED` is not execution. Observed execution, when possible, has its own source/time.

An event change may automatically update a forecast or revoke a dependent card. Changed strategic intent becomes a `PROPOSED` plan revision activated by the coach. The system does not silently change the plan objective or treat revoked advice as a learning loss.

Review compares information available then, original predictions, decision, observed action, and outcome. An unchosen alternative's counterfactual outcome remains unknown. “The team won after accepting advice” is not a causal-success label.

## 14. Shared Uncertainty Vocabulary

| Type | Meaning | Presentation |
|---|---|---|
| Outcome probability | Probability of a specified future outcome | Target, horizon, conditions, admitted calibration domain |
| Parameter / estimate uncertainty | Finite-sample uncertainty in a parameter/prediction | Method, resampling unit, level, interval bounds |
| Predictive interval | Range of a future numerical outcome, such as time | Target, coverage, method, validation scope |
| Search / numerical uncertainty | Truncated mass, Monte Carlo error, approximate search | Discarded mass, numerical error, budget |
| Data quality / visibility | Completeness, freshness, observability, source conflict | Mask, reason, age; not disguised as probability |
| Support / domain | Relevant sample size, OOD, new patch/roster | Counts/effective support and applicability category |
| Assumption sensitivity | Change under alternative opponent policies/transitions | Scenario range naming the altered assumption |

Do not combine different interval types into “confidence 85%” without declared meaning. Any combined displayed range requires a verifiable derivation. Effective sample size does not replace raw counts and independent-series count; preserve both.

Probabilities have mathematical bounds [0,1], but satisfying bounds does not prove quality. Calibration is a property of an evaluated population/use case, not a truth guarantee for one card.

## 15. Result Contract

API and Agent consume one `ModelResult`. The following is a synthetic structure under [API_CONTRACTS.md](API_CONTRACTS.md), not a real forecast or trained model. Required context fields resolve through `context_ref`; the reference requires a preregistered immutable synthetic context and is invalid without it.

```json
{
  "schema_version": "1.0",
  "result_id": "synthetic-result",
  "request_id": "synthetic-request",
  "synthetic": true,
  "model_id": "M04",
  "model_version": "unvalidated",
  "context_ref": {
    "immutable_context_id": "synthetic-immutable-context",
    "context_hash": "sha256:1111111111111111111111111111111111111111111111111111111111111111"
  },
  "status": "NO_RECOMMENDATION",
  "target": "map_win",
  "target_definition_id": "map-win-proposed-v1",
  "estimate_kind": "PROBABILITY",
  "estimate": null,
  "uncertainty": null,
  "support": {"unit": "series", "n": null, "effective_n": null},
  "evidence_ids": [],
  "evidence_class": null,
  "assumptions": [],
  "reason_codes": ["MODEL_NOT_VALIDATED"],
  "validity": {"clock_basis": "CONTEXT", "valid_until": null, "condition": "NOT_ADMITTED"}
}
```

The repeated hash sequence is a visible placeholder. A real result defines horizon/conditions via `target_definition_id`, units/support, feature/model/dataset versions through context, evidence/lineage, denominator, calibration domain, freshness, and uncertainty type. `null` is not zero. Result and admitted-context versions must agree.

v0.1 migration: `interval`/`interval_kind` become typed `uncertainty`; `support_n` becomes `support.n` with `unit` and, when computed, `effective_n`; flat state/mode/time/policy fields move into DecisionContext; `valid_until` moves into `validity`. This is a contract migration, not silent mixing of formats.

Statuses: `OK | DESCRIPTIVE_ONLY | NO_RECOMMENDATION`. Example reasons: `MODEL_NOT_VALIDATED`, `INSUFFICIENT_SUPPORT`, `OUT_OF_DOMAIN`, `STALE_DATA`, `MISSING_FIELDS`, `ILLEGAL_ACTION`, `POLICY_DENIED`, `CONFLICTING_EVIDENCE`. API owns the final reason-code vocabulary. Agent cannot override gates or reconstruct missing percentages from explanation text.

### 15.1. Trusted Admission and Immutable Predictions

A trusted internal model registry determines permission to emit an estimate. An admission record binds exact model/bundle/feature versions, target definition, mode/domain/perspective, calibrator, uncertainty method, gate record, and validity/revocation conditions. A client, LLM text, or input-JSON flag such as `validated=true` creates no admission. Inference resolves the registry entry and checks context compatibility; missing/mismatched admission blocks probabilistic output (`estimate=null`, appropriate reason code). Permitted descriptive evidence may remain under its own contract.

A published prediction record immutably retains original input/context references, model version, admission decision, and result or refusal. Subsequent coach actions, observed execution, and outcome/label are separate linked records with their own availability times. Label correction creates an outcome version and, if needed, a separate evaluation run; it does not replace the old prediction. Recursively validate serving inputs: a late target cannot become a feature through nesting or renaming. API owns exact schemas; §16 and Research Protocol govern research sequence.

## 16. Core Research Obligations

Detailed protocol: [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md). Mandatory:

- Chronological train, tuning/validation, calibration, and final test grouped by complete series; declare label availability and any necessary embargo in advance.
- Test does not select features, models, thresholds, favorable examples, or promotion wording.
- Draft: multiclass log loss/Brier/top-k recall/reliability. Win/event: Brier/log loss/calibration; accuracy is supplementary. Time: MAE/quantile loss and interval coverage.
- Every complexity increment uses identical splits, baseline, ablation, paired comparison, and uncertainty grouped by series.
- Report league, patch, side, series-map, support, and OOD breakdowns; retain negative results.
- Coverage includes fractions with estimates, recommendations, and refusals plus reasons. Quality at selected coverage is not quality over the entire population.
- Analyze Game 4/5 conditional on reaching that stage and score; distinguish mechanical availability from behavior.
- Within-series experiments use confirmed previous test-series maps for state without fitting global parameters to them.
- Model statuses: proposed / experimental / validated_for_specific_use / retired. Promotion binds use case, mode, domain, and rights, not algorithm name.

Calibration research on historical series states tests forecasts of the actual process, not effectiveness of a new counterfactual policy. The latter requires separate research design.

## 17. Implementation and Acceptance

### 17.1. Engineering Form

Proposed: Python, NumPy/SciPy, scikit-learn, DuckDB/Parquet; GPU/complex models only with justified need. Use pure functions, deterministic rules engine, typed contracts, and an inference layer independent of UI. Modularity is compatible with one application/process; a mandatory microservice network is not assumed.

The public demo uses permitted data or an explicitly synthetic scenario. LLM is not required for mathematics or basic explanation. Product Specification's draft-recalculation p95 < 2 seconds remains a design target, not a measured result. Asynchronous search has a budget and cancels obsolete requests.

### 17.2. Implementation Sequence

1. Data/rights audit; historical prefixes, series sessions, rosters, patch, observability. Select an authorized Cloud9 case.
2. Rules engine, context identity, point-in-time features, M01/M02 baselines.
3. M04 and calibration; M03/interactions enter the predictive path after ablation.
4. M05 with qualitative fallback; exact synthetic tree and sensitivity.
5. M06–M08 on confirmed fields; M09 and state → model → explanation → coach → plan integration.
6. BETWEEN_GAMES adaptation/review retaining original predictions; separate dynamic-context evaluation.

### 17.3. Mathematical Block Definition of Done

All MC-01–MC-20 checks below are `NOT_RUN`: future implementation requirements, not completed-test reports.

| ID | Verifiable condition |
|---|---|
| MC-01 | Reproducible Cloud9 scenario: as-of scouting → legal partial draft → alternative comparison → later-game Fearless plan → confirmed macro context when data permits |
| MC-02 | Every number has definition, source/version, cutoff, denominator/support, evidence; absence explained |
| MC-03 | Probability bounds, normalization, legal masks, OTHER checked; descriptive opportunity rates do not replace categorical probabilities |
| MC-04 | Ruleset/terminal states work for BO3/BO5; exact synthetic tree agrees with recursion |
| MC-05 | Draft-step does not create map outcome; map-step applies it exactly at its own level |
| MC-06 | Series and all snapshots/prefixes stay within one split; truncation/replay reveals no future fields |
| MC-07 | Context updates and model retraining distinguishable in ledger/versions |
| MC-08 | Changed workspace/branch, perspective, rights, plan, or generation rejects foreign/stale results |
| MC-09 | Unknown patch/roster, missing fields, empty choice set, stale state produce specified fallback/refusal |
| MC-10 | Timing window has conditions, lead time/unknown reason, expiry, next check; lost prerequisite revokes dependent advice |
| MC-11 | Research Lab shows baseline/challenger, actual metrics, negative results; synthetic results not presented as empirical |
| MC-12 | Recommendation acceptance, execution, outcome not merged into one reward label |
| MC-13 | Outcome probabilities, parameter intervals, numerical error remain distinct |
| MC-14 | Determinism, symmetry where rules are symmetric, undo/branch, fixed-seed repeatability retained |
| MC-15 | Latency/cost measured in actual environment; p95 target not claimed achieved without report |
| MC-16 | Joint-scenario projections use identical weights and preserve dependence, normalization, legality, residual mass |
| MC-17 | Support-floor transform is not likelihood conditioning; zero observation compatibility triggers declared fallback |
| MC-18 | Weighted support, method-defined ESS, series count distinct; kill/resource score not presented as validated win target |
| MC-19 | Client flag creates no admission; absent/mismatched trusted record blocks probabilistic estimate |
| MC-20 | New/corrected outcome does not alter original prediction record or enter historical inputs |

## 18. Limitations and Open Decisions

Before Data Audit, Cloud9/later-map coverage, event-stream quality, item/position precision, and metadata availability history are unknown. Before experiments, model quality, suitable priors/gates, adaptation usefulness, and domain-shift robustness are unknown. These limit claims and are not replaced with invented constants.

Separately select tournament ruleset, primary use case of each admitted model, search-residual strategy, opponent-belief detail, side-selection model, risk-comparison rule, and promotion conditions. Record decisions before final test and link them to experiments.

Datasets, components, and derivatives require confirmed rights; this mathematical specification does not grant them. Rights/modes: [DATA_ARCHITECTURE.md](DATA_ARCHITECTURE.md) and [COMPETITIVE_INTEGRITY.md](COMPETITIVE_INTEGRITY.md). Next interface layer: [LIVE_CORE.md](LIVE_CORE.md) and [STRATEGIC_AGENT.md](STRATEGIC_AGENT.md).

### v0.4 Clarifications

The English repository specification explicitly separates workspace/branch identity, replay session, and generation epoch; aligns model consumption with frozen calculation snapshots and typed invalidation; and distinguishes plan/rule-derived options from model-derived ranking. The first synthetic slice implements a bounded context and plan-admission subset recorded in [FIRST_SLICE_VERIFICATION](FIRST_SLICE_VERIFICATION.md). Full model consumption, asynchronous invalidation and experimental validation remain planned.
