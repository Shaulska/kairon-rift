# Research Protocol

**Kairon Rift — Competitive Strategy Intelligence** · v0.7 · 2026-12-05

Status: proposed protocol. The proposed studies cover model validity and decision effectiveness. Results belong to individual registered runs. Empty parameters below denote future decisions, not zero results.

Purpose: make H01–H06 hypotheses and M01–M09 modules from [STRATEGIC_FOUNDATION.md](STRATEGIC_FOUNDATION.md) and [MATHEMATICAL_CORE.md](MATHEMATICAL_CORE.md) testable. Sources, temporal availability, and rights are governed by [DATA_ARCHITECTURE.md](DATA_ARCHITECTURE.md) and [DATA_AUDIT.md](DATA_AUDIT.md); context/results by [API_CONTRACTS.md](API_CONTRACTS.md).

## 1. What Counts as a Research Result

A research task names its target quantity, available information, application population, baseline, comparison procedure, and permissible conclusion. “The model produced an attractive demo prediction” is not quality validation. Draft legality, probability quality and the effect of evidence on a coach's choices are distinct testable properties.

Four distinct levels:

| Level | Example | What it does not establish |
|---|---|---|
| Mechanism correctness | Illegal pick blocked; replay reveals no future | Predictive accuracy |
| Descriptive reliability | Frequency uses correct denominator/cutoff | Effect of changing strategy |
| Predictive usefulness | Challenger improves preregistered holdout metric | Increased win rate after advice |
| Decision effectiveness | Evidence helps confirm, improve or revise a coach choice under a declared rubric | Causal game effect requires a separate study |

Causal action effectiveness requires separate identification and is not assumed by default. Calibrating a win model also does not turn arbitrary-action simulation into a valid intervention model.

Fix every numerical model gate before final test. Unselected values use `TBD_AFTER_DATA_AUDIT` or `TBD_BY_VALIDATION`. This is not production admission; promotion remains blocked until the relevant gate is fixed. Mathematical invariants such as probabilities in [0,1] and normalization are established contracts, not tuned thresholds.

## 2. Research Register and Preregistration

Every study receives an immutable registration record. Before examining final-test labels/metrics, record:

| Field | Contents |
|---|---|
| Identity | experiment_id, protocol_version, date, owner, reviewer |
| Hypothesis | H-ID, statement, confirmatory/exploratory status, intended permissible conclusion |
| Use case | Module, mode, target, horizon, series rules, perspective, domain |
| Data | Dataset manifest/version, sources, policy, as-of availability, coverage report |
| Sample | Observation unit, eligibility, exclusions, denominator, invalid-session handling |
| Labels | Exact definition, available_at, outcome/censoring policy, target_definition_id |
| Features | feature_set_version, permitted temporal joins, normalization, missingness |
| Splits | Series IDs/date ranges and grouping, embargo, train/tune/calibration/test |
| Baselines | Fixed list and equal-comparison conditions |
| Challengers | Candidate algorithms, search budget, selection rules |
| Metrics | Declared primary, secondary, and subgroup measures |
| Uncertainty | Estimator, resampling unit, selected level/repetition count, limitations |
| Gates | Quality, support, calibration, coverage, OOD, latency, rights, stopping criteria |
| Adaptation | Permitted state updates and forbidden parameter updates within test series |
| Reproducibility | Code/commit, environment, configuration, seeds, artifact versions |
| Conclusion | Report template, permissible claims, failure fallback |

Later additions create a reasoned protocol_version. A change motivated by test results is not original preregistration: it becomes exploratory or requires a new independent future holdout. Retain failed experiments; do not delete their history and rename a repeated test the first test.

Restricted manifests/artifacts need not be public. The internal ledger must support reproduction by an authorized reviewer; public reports include permitted methodology, aggregates, and limitations.

## 3. Data Readiness Before Modeling

The complete procedure is in [DATA_AUDIT.md](DATA_AUDIT.md). A study must establish:

1. Which series, maps, teams, rosters, leagues, seasons, patches, and rulesets actually exist.
2. Which events/fields are observable, at what cadence, from which perspective.
3. Whether draft sequence is reliable and C_i can be reconstructed before each action.
4. How restarts, canceled/invalid records, repeated feeds, and confirmed outcomes are distinguished.
5. How historical availability of roster/patch/role metadata and external additions is established.
6. Remaining sample counts after each exclusion, and why exclusions do not depend on convenient outcomes.
7. Which data/artifacts are permitted for training, inference, demo, retention, and publication.

A manifest includes checksum, source, time range, schema version, and use status. Unknown patches, roles, coordinates, or timestamps are not guessed to increase sample size. For every missing field, determine whether a baseline remains permitted, fallback is required, or the request is out of scope.

### Historical Availability

`occurred_at`, `received_at`, `available_at`, `ingest_at`, and game time differ. A later-imported record may describe a past event, but its fields were not necessarily available to the decision-maker then. As-known-then requires a confirmed availability rule. Without it, use a conservative field set or explicitly label reconstructed analysis.

A final roster/role export is not guaranteed pre-match truth. Final role can label role inference but cannot be an early-draft feature. Current-map outcome can be a target, never that map's pre-completion model input.

### Selecting the Contest Case Versus the Research Sample

Select an illustrative Cloud9 case for an explainable workflow. It does not replace holdout. If selected after inspecting model quality, disclose that in the demo; it cannot be an independent example of typical accuracy. Synthetic fixtures test mechanics, not empirical model properties.

## 4. Observation Units, Labels, and Eligibility

| Module/task | Unit | Target / label | Main eligibility |
|---|---|---|---|
| M01, full M04 | Map with pre-match context | Selected team's victory | Confirmed outcome, permitted context, temporal availability |
| M02 | One draft step | Next pick/ban action y_i | Known type, turn, prefix, and pre-step C_i |
| Partial M04 | Preselected map prefix | Map outcome after availability | No future decisions in prefix; map/series does not cross splits |
| M03 | Historical player/champion/role observation or as-of aggregate | Descriptive metric; predictive value through H02 | Confirmed identity/role, permitted window |
| M05 | Series state before a selected map/decision | Actual series outcome | Confirmed history, score, ruleset; reached states only |
| M06 | Snapshot/window in a defined risk set | Event within horizon or time-to-event | Event still possible; competing events/censoring defined |
| M07 | Window/state with specified conditions | Time/occurrence of condition fulfillment; actionability separately | Known definition, available prerequisites, observable label |
| M08 | Map snapshot under declared sampling plan | Map outcome | Cursor-available fields only, known outcome, feed quality |
| M09 | Admissible selection request | Evidence/legality/scenario-comparison quality | No causal-success label created from advice acceptance |
| H06 | Eligible coaching decision with matched case and cutoff | Decision relevance, evidence quality, feasibility and material effect on the choice | Comparable evidence and preregistered independent rubric |

One map may supply many snapshots/prefixes; these do not become independent matches. Separately report rows, maps, series, teams, and players. If effective_n is estimated, disclose method/assumptions and retain raw counts.

### Event Labels

For an event within a horizon, define time zero, possible outcomes, presence of an objective/opportunity, and observation end. Feed loss, map completion, and “no event under complete observation” differ. The last may be a negative label; the first is not automatically one. Map completion may be a competing event or part of the target definition; fix the choice in advance.

60/120/180-second horizons remain candidates from Mathematical Core v0.1. Do not select the most attractive final result; decide through readiness, task utility, and validation.

## 5. Temporal Splits and Leakage Protection

### 5.1. Primary Chronological Design

Baseline order: train → tuning/validation → calibration → final chronological test. Every map, prefix, and snapshot of a series belongs to one outer group. Dates/series IDs remain `TBD_AFTER_DATA_AUDIT`.

Prefer separating model selection, calibrator fitting, and final evaluation. With insufficient data, a predeclared temporal cross-fitting procedure is permitted; undisclosed mixing of calibration with train/test is not. Very small samples may correctly lead to restricted applicability or no promotion.

Embargo follows label-availability timing and possible overlapping windows, not an arbitrary customary number of days. A series spanning a split boundary is assigned as a whole under a preselected rule. An outcome unavailable when the feature is built is excluded from history regardless of split.

### 5.2. Prohibited Future Leakage

- Final picks/bans/roles in early-prefix features.
- Current/future-map outcome in pre-map rating or form.
- Purchases, levels, coordinates, cooldowns after the cursor.
- Future roster/patch or metadata corrections without proper availability.
- The entire season in normalization, imputation, vocabulary selection, or target encoding when part lies in holdout.
- Future-aware probability-chart smoothing.
- Snapshot, denominator, or exclusion selection based on future outcomes.
- Tuning a gate to final-test performance and presenting it as validation selection.

Transformers, calibrators, feature selection, vocabularies, and priors belong to a pipeline with explicit fit boundaries. Holdout unknown categories need a predefined fallback.

### 5.3. Historical State Trackers

Two distinct evaluation modes are possible:

| Mode | Permitted behavior |
|---|---|
| Frozen-history evaluation | Historical aggregates frozen at a declared cutoff; only current permitted context subsequently changes |
| Prequential evaluation | Newly confirmed outcomes/observations update a state tracker under a frozen rule; trained parameters are not refitted |

Preregister the mode. Baseline and challenger receive equally available history. Retraining on past test outcomes is a separate online-learning experiment, not hidden under “state update.”

### 5.4. KR-GRID-02 Holdout Integrity, Role Inference and Spatial-Proxy Checks

When a later methodological iteration (`KR-GRID-02`, aligned with [ADR-012](ENGINEERING_DECISIONS.md#adr-012) and roadmap v0.17) revises features, legal-pool framing, or state-tracking mode after an earlier final partition has already been opened:

1. **No reuse of opened final splits as fresh confirmation.** The 112 late series opened in `KR-GRID-01` v1 remain historical evidence only. Evaluating revised models (`M01-v2`, `M02-v2`, `M04 B0→B2`, `M06/M07-v2`) on the pinned 745-series corpus must be labeled `EXPLORATORY_DEV`. Confirmatory admission requires a fresh, previously unopened GRID series frame acquired after `KR-GRID-02` registration.
2. **Prequential walk-forward separation.** Updating team ratings, player-role priors, or opponent macro profiles strictly after each completed series plus the `+24 h` disclosure embargo with frozen hyperparameters is permitted prequential evaluation (`§5.3`). Refitting model weights or calibrators on post-split outcomes remains prohibited inside confirmatory evaluation and belongs to a separate rolling-retrain protocol.
3. **Zero-leakage checks for GRID-only role inference.** Every role-inference pipeline must pass: (a) future-map deletion invariance (removing or mutating later series leaves all earlier pre-draft role priors byte-identical), (b) completed-map accuracy verification on held-out series, and (c) separate pick-time reporting of `RESOLVED`, `FLEX_AMBIGUOUS` (preserving `5!` entropy) and `UNKNOWN` coverage.
4. **Prefix invariance and provenance for 2-second spatial and NPC signals.** Every extracted positional, `nonPlayerCharacters`, plate, gold, or `Control Ward` feature at game time `t` must reproduce identically from the admissible prefix `[:t]` and the full archive (`full[:t] == prefix[:t]`). River presence and ward-purchase proxies must carry `OBSERVER_SPATIAL_PROXY` and `TEAM_VISION_UNKNOWN`, never ward-placement or `TEAM` visibility labels.
5. **Two-tier legal pool reporting for M02.** When evaluating M02 under `PATCH_POOL_MINUS_FEARLESS`, reports must retain `DISABLEMENTS_UNVERIFIED` provenance, verify zero illegal in-sample actions against the Data Dragon patch roster, and keep `OFFICIAL_VERIFIED` pool status visibly distinct.

## 6. Within-Series Adaptation: Separate Protocol

### 6.1. Testable Hypothesis

Does using confirmed earlier maps in the same series to update opponent beliefs/plan add value beyond permitted pre-match history? This refines H03/H05 and, with sufficient coverage, H01. A changed forecast alone is not evidence of usefulness.

### 6.2. Paired Variants

For every completely held-out series, compare:

- **Static-context baseline:** historical pre-series profile; mechanical score/pool/ruleset update for legality, but earlier series maps do not strengthen learned opponent hypotheses.
- **Adaptive-context challenger:** the same model bundle and available data, plus a predefined posterior/context update using confirmed earlier maps.

Do not weaken baseline by hiding mechanical Fearless blocks or score. The test concerns incremental knowledge adaptation, not compliance with rules.

### 6.3. Sequential Execution

1. Before the held-out series, freeze global parameters, calibrator, shrinkage rules, and admission.
2. On map 1, both variants see the same admissible starting context.
3. After each prediction, preserve context reference, target definition, probability/refusal, and time before label arrival.
4. After map 1 confirmation, update both variants' mechanical fields; challenger applies the preregistered belief update.
5. Before map 2, admit only confirmed previous maps and changes received before inter-game cutoff.
6. Repeat until terminal state; add no unplayed maps.
7. Compare paired metrics on identical reached states, with uncertainty grouped by series.

Global weights, feature selection, and calibration are not trained on map 1 of the held-out series. Map 1 can inform map 2 context because that matches product availability order. Complete-series splits and inter-game adaptation are therefore compatible.

### 6.4. Required Ablations and Limitations

Separately test rules/context only; history-only belief; belief + earlier maps; and, when justified, coach-constraint effects without statistical refitting. An effect confined to one rare late stage cannot generalize to all series.

Apply data-quality corrections at their availability time. A map-1 correction arriving after a map-2 decision cannot enter the original as-known-then experiment. Publish corrected reconstruction separately. Correlated observations from one map are not independent support increases.

## 7. H01 — Draft, Style, and Relative Strength

**Hypothesis:** draft features and style add predictive signal beyond team strength. Primary target is map outcome; the relationship to series outcome is evaluated separately through M05.

**Sample:** eligible maps and predefined prefixes; every feature uses pre-match/draft cutoff. Roles are either confirmed at request time or represented as uncertainty. Version the historical composition taxonomy.

**Baseline ladder:** B0 frequency/side; B1 strength and form separately; B2 + draft; B3 + style/interactions; B4 + execution. Primary challenger is regularized logistic regression; other algorithms become candidates after baseline comparison. All variants receive identical splits/admissible rows.

**Ablations:** strength with/without form; champion identities; roles; interactions; taxonomy; style; player execution. Do not simultaneously change algorithm/features and attribute all improvement to one block without a controlled comparison.

**Metrics:** a preregistered primary proper-scoring metric and a second as secondary; Brier, log loss, reliability, coverage. Accuracy/AUC may supplement but do not replace probability evaluation. Partial drafts require prefix-depth and search-coverage reports.

**Conclusion:** success permits a claim of improved prediction within the tested domain/procedure. It does not permit “choosing champion X increases real win rate by Y” or a claim of coach-policy effectiveness.

## 8. H02 — Individual Execution

**Hypothesis:** player–champion–role context adds information beyond team strength and draft.

**Candidate features:** relevant experience, available tempo/resource/objective metrics, contextual residuals, all historical. Do not use the current map both to construct the profile and as the predicted row.

**Comparison:** B3 versus B4 with identical model/pipeline, or a separately comparable ablation. Champion-only, role-level prior, and player-aware shrinkage help identify signal origin. Report unknown players/roles, transfers, and rare combinations separately.

**Uncertainty:** raw counts and series counts mandatory; effective_n only with a defined method. Select shrinkage strength/minimum support on validation and register before test.

**Fallback:** if predictive benefit is unconfirmed, retain verified descriptive pool/experience facts while disabling individual predictive contribution. Missing observations do not justify calling a rare player weak.

## 9. H03 — Fearless, Pool Depletion, and Series Strategies

### 9.1. Separate Three Questions

1. **Mechanical:** which champions are available under a specific ruleset/history? Rules/fixtures verify this, not statistical significance.
2. **Behavioral:** how does next-choice distribution relate to availability, score, stage, side, and earlier maps?
3. **Strategic:** how do conditional model estimates differ between specified series policies?

Success on the first establishes neither the second nor the third; historical association in the second does not identify the third's effect.

### 9.2. Draft Opportunity Analysis

M02's unit is one choice step with C_i. Retain n_c/N_c for each c and excluded unknown opportunities separately. Descriptive rates with different N_c values are not one shared distribution.

The predictive baseline is conditional categorical probability over current C_i; Mathematical Core defines likelihood/smoothing. Compare prior-only/context-only, historical opponent, and adaptive opponent. Metrics: log loss, multiclass Brier, top-k recall, calibration, coverage; picks/bans reported separately.

### 9.3. Later Maps and Selection

Game 3/4/5 exist only if the series reaches them. Stratify/condition on format, score, side, ruleset, and reached stage. BO3 Game 3 and BO5 Game 3 are not identical merely because their map numbers match. Do not attribute every win-rate change to pool depletion without this structure.

Too few later maps require broad limitations and no promotion. Artificially duplicated snapshots or bootstrap rows create no new independent series.

### 9.4. M05 and Policy Evaluation

First use exact synthetic trees: terminal states, determinism, next-side/pool dependence on outcome, draft-step versus map-step. Then predict actual series outcomes from historically reached states under frozen policy assumptions.

Check Monte Carlo/beam-search correctness against a small exact tree; numerical error is distinct from model error. Sensitivity analysis changes opponent policy, pool availability, side selection, and win model within declared feasible ranges.

A counterfactual strategy without observed support remains a conditional scenario. Calibration on played series does not prove a new proposed policy beats the historical coach. Policy evaluation needs separate design, available decision traces, and assumption/overlap checks.

### Patch-cohort comparisons for P11

Register the comparison unit and inclusion rules before examining results. Start with one league segment and role and two confirmed competition patches. Report whether denominators count complete maps, eligible draft opportunities or reached later maps. Keep both raw counts and coverage losses and report changes by side and phase where support permits. Account for roster, opposition, stage, format, role, availability and simultaneous changes where possible. Use uncertainty appropriate to the observation unit and dependence within series. Compare any pooled or smoothed estimate to a relevant baseline and disclose the prior. A small sample yields an explicitly limited result.

Check invariance to future information by rerunning a draft prefix with a post-match role assignment and later patch correction present in the archive. As-of classification and the original suggestion remain unchanged. Compare exact synthetic series with outcomes at 2–0, 2–1, 3–0, 3–1 and 3–2, and then audit actual later-map cohorts for selection. For early adoption, anchor time to verified competitive activation and separate SoloQ from professional data. Patch associations support observed differences and hypotheses. Causal claims and numerical forecast admission retain their existing evaluation gates. [P11](PRODUCT_SPECIFICATION.md#p11-meta-and-patches)

For First Selection, stratify or control for map side and draft priority separately, and record ruleset and stage. Include a pair of synthetic prefixes where map colors swap while the acting teams, exact pick order and role evidence stay fixed. Blind/revealed status must stay fixed. Include a missing-order test and report the classifiable count and unresolved count for each relevant cohort. If earlier datasets entangle map side and draft priority, report the lack of overlap before interpreting their individual associations.

## 10. H04 — Items, Levels, and Timing Windows

**Hypothesis:** observed items/levels add signal beyond time, gold, and draft.

**Sample:** snapshots on a predefined schedule; state includes only available items/levels. Preserve missingness/freshness. Do not insert a post-cursor purchase known from complete replay.

**Baseline:** minute + gold + draft; additions are levels, items, contextual interactions, and objective-related targets. If needed, hold a baseline strength block identical across variants. Do not change features, labels, and sampling together with an ablation without a separate comparison.

**Metrics:** selected win/event target; timing forecasts use MAE/quantile loss and predictive-interval coverage. Separately assess window opening/closing, unknown prerequisites, timely detection of lost conditions, and available lead time.

**Task distinction:** accurately forecasting purchase time does not prove the team could use the window. Test actionability with preparation/travel conditions and mode-specific legality. Unsupported lead time produces UNKNOWN/conditional alternatives, not zero.

## 11. H05 — Opponent-Specific Event Prediction and Adaptation

**Hypothesis:** a conditional opponent profile improves a predefined event forecast over contextual frequencies.

**Baseline ladder:** risk-set/stage frequencies → contextual logistic/hazard model → historical opponent effect → permitted within-series belief update. Select algorithm after readiness; freeze selection strategy before test.

**Controls:** own team, opposition strength, patch, side, roster only when available. Self-scouting comparison helps describe specificity but does not prove opponent intent. Similar patterns may arise from the same situation.

**Metrics:** proper scoring, reliability, coverage, and time-to-event metrics for applicable targets. Event types that can coexist are not normalized as mutually exclusive. Competing outcomes need their own correct formulation.

**Adaptation report:** §6 results, static/adaptive comparison on identical reached states, support by series-map number, cases of increased uncertainty and refusals. A won map alone does not prove correct opponent-belief updating.

## 12. H06 — Decision Effectiveness for Coaches

**Hypothesis:** At the same information cutoff, Kairon Rift improves the quality of the evidence and choices available to a coach for a series plan, map plan, action window or review. A meaningful result helps the coach choose, verify, revise or abandon a concrete option that matters to winning the map or series.

### Design

Predefine eligible coaching decisions, the expected trade-offs and a rubric that accepts multiple well-supported options. Pair held-out cases with the same admissible data and cutoff under usual coaching preparation and product-assisted conditions. Freeze the cases, reference evidence, scoring and meaningful improvement criterion before evaluation. Use independent scoring and mask output origin when practical. If the same coaches see both conditions, use comparable cases and balance their order. Report the number and roles of coaches and reviewers, cases, eligible decisions, missing data and uncertainty.

### Measurements

- Primary: quality of decision support. Grade factual correctness, relevance to the present choice, applicability, feasibility and whether the evidence usefully supports or changes the choice. Count material improvements and regressions relative to the comparison.
- Guardrails: track errors, unsupported conclusions, missed material opportunities, and irrelevant, repeated, stale or invalid advice. Include eligible abstentions in the denominator and evaluate whether silence was warranted.
- Action window: verify that the decision is still executable, allowing for preparation and expiry. Measure system timing separately from decision quality.
- Supplementary: record how a coach used or rejected a finding and the reason where available. Evaluate use alongside the quality rubric.

A fictional demonstration establishes mechanism correctness. An analyst-only review establishes only the rubric results in that setting. A claim of usefulness to coaches needs coach evidence for the tested decisions, and a claim of a causal win-rate effect needs a separately identified study.

### Review effort and interactive performance

Decision quality remains the primary H06 outcome. For each comparable opportunity, time how long staff take to locate the decisive episode and prepare a justified next-map choice. Record manual searches, missing episodes and reviewer role, then compare matched cases under the same information cutoff. Separately count useful, missed and unsupported marks and whether a retained timestamp opens the correct episode. Report sample and uncertainty. Professional coaching benefit, time saved and study feasibility each require their own evidence.

Measure interactive latency for opening a series, committing a draft action and receiving a context-valid update under a declared browser, machine, network, cache state and concurrent research load. Measure Mac acquisition, fitting time and peak memory as research costs. Source delay and age of the last observation describe data freshness.

## 13. Feature and Research-Target Design

Kairon Rift investigates features and auxiliary targets in relation to concrete coaching decisions. Every candidate records purpose, definition, units, horizon, input provenance, rights, availability time, and limitations. Intermediate-target accuracy is evaluated separately from usefulness in choosing a path to victory. A model/method becomes validated only through an actually executed study.

Recommended research sequence:

1. Describe the coaching question, target, observation unit, horizon, and relationship to map/series objectives.
2. Define feature/method, data requirements, computation rules, provenance, permitted use domain.
3. Verify invariants, point-in-time availability, and absence of label leakage for the selected schema.
4. Introduce the feature/method as a separate challenger with the same baseline/split.
5. Test incremental signal and applicability limits; record negative results equally with positive ones.
6. Admit a specific component version only for validated targets, conditions, and uses.

Distinguish total kills, team kills, kill differential, event tempo, resource exchange, map win, and series win. Predictive relationships between them do not establish the effect of an action that increases a counter.

Strategic review requires a trade-off counterexample: extra kills may accompany loss of position/objective/base; abandoning a chase may preserve a plan condition. This is a synthetic objective-function check, not an empirical claim about a particular match. A model that always ranks more kills as better regardless of other conditions fails the strategic contract.

### 13.1. Nested Ablations and Temporal Out-of-Fold Features

In B0–B4, every next variant retains previous blocks and changes only the declared component. A separate study may remove one block from the full model; that asks a different question from sequential addition and is registered separately. Priors, recency/shrinkage, rating, style, and player features can reuse the same history; their weights are not independent evidence. Test the original baseline, added block, and interactions separately. Tune each variant only within the permitted temporal boundary and declared budget.

Compute paired metrics on the compared variants' common eligible cohort, defined through preregistered data/availability requirements without outcome or prediction-quality selection. Also report **each** variant's coverage over the full original eligible population: inclusions/exclusions, refusals, fallback, and lost series stages. The common cohort does not replace this denominator. Analysis of different variant-specific cohorts is not the effect of adding a feature.

If a challenger uses another model's prediction/residual, construct its training inputs through temporal out-of-fold prediction: at each point, the base model, preprocessing, and calibration use only admissible earlier history/labels. Series do not cross outer folds; all hyperparameter selection remains within inner temporal folds. Residuals from a model already trained on the same row's label cannot substitute for these inputs. Separately compare joint training with admissible residual/stacked variants; use ablation to study double-counted priors/signals. Open final test once for the fixed pipeline. §6 within-series context updates do not change global-parameter fit boundaries.

## 14. Metrics, Comparisons, and Uncertainty

### 14.1. Main Metric Families

| Task | Primary/candidates | Additional checks |
|---|---|---|
| Binary win/event | Brier, log loss; register primary | Reliability, subgroup calibration, coverage |
| Next pick/ban | Multiclass log loss/Brier | Top-k recall, OTHER, legal masks, calibration |
| Timing | MAE for point target or quantile loss | Predictive-interval coverage, lead time, conditions |
| Series | Proper scoring on reached states | Exact-tree invariants, policy sensitivity |
| Coaching decision | Paired rubric scores and material improvements or regressions per eligible decision | Evidence errors, feasibility, unnecessary prompts, useful abstentions and coach use |
| Serving | Latency/cost under defined load | Cancel/stale-context and fallback correctness |

For binary probability p and outcome y, Brier loss is `(p-y)^2`; log loss is `-[y*log(p)+(1-y)*log(1-p)]`. Lower loss on a comparable sample improves the corresponding predictive property. Declare numerical-extreme handling; it must not conceal catastrophically confident errors.

Calibration is specific to target/domain/time horizon. One averaged score is insufficient: retain reliability plots, group counts, and uncertainty. ECE or another scalar summary, if used, has fixed binning and does not replace the full report.

### 14.2. Paired Comparison

For identical requests, define, for example, `delta_loss = loss_challenger - loss_baseline`; a negative value improves the selected loss. Compare pairwise and resample with complete series/snapshot dependence respected. Separately report effect magnitude and uncertainty; the mean's sign alone is insufficient for promotion.

If models abstain on different requests, publish two views: quality on comparable common coverage and whole-system behavior on a common eligible population with refusal counts/reasons. Do not declare challenger superiority by showing only its convenient subset.

Series bootstrap is an uncertainty candidate, subject to possible dependence between series within tournaments/time. Investigate larger time/event blocks if needed. Select and record method, repetitions, and interval level before final test. Snapshot rows are not resampled as independent series.

### 14.3. Multiple Testing and Negative Results

Each hypothesis declares a primary comparison and exploratory family. Searching many targets, horizons, or subgroups requires disclosure of search volume and a preselected multiple-comparison method, or an explicit exploratory label. Do not select one winning patch and generalize to all patches.

A null/uncertain effect does not establish that a capability is useless descriptively. It means this study lacks evidence for the claimed predictive inclusion or general claim.

### 14.4. Inference Unit and Interval Scope

Before test, choose the estimand: mean quality by series, map, or scheduled decision opportunity. Frequent reissue of a map's forecast must not silently increase its weight: fix sampling/aggregation beforehand and report row/map/series counts separately. The minimum resampling unit for related maps, prefixes, and snapshots is a complete series; dependent series require justified larger blocks or explicit limits on inference. More snapshots, weighted support, or ESS do not repair too few series.

An interval for mean loss, paired effect, or group frequency describes that aggregate quantity under the method's assumptions. Its lower bound is not a personal lower bound on win probability for every card in the group. Per-case uncertainty needs a separate estimator, coverage target, assumptions, and validation; absent these, do not display that interval. Bootstrap does not eliminate model error, selection bias, or insufficient observability. Actual intervals, repetition counts, and conclusions appear only after a registered run.

## 15. Promotion Gates and Model Admission

Promotion authorizes a particular model for a specific target, domain, mode, perspective, and use case; it is not universal algorithm certification. The full gate record is bound to the model bundle in a trusted registry and checked at inference. A client “validated” flag or confidence-method name does not replace that record and its scope.

| Gate | Condition | Pre-study status |
|---|---|---|
| G0 Provenance/policy | Sources, training, inference, relevant artifact permitted | Audit required |
| G1 Target/data validity | Labels, risk sets, exclusions, availability defined | Registration/audit required |
| G2 Leakage/invariants | Temporal, legality, normalization, identity, context checks pass | Implementation absent |
| G3 Predictive utility | Preregistered baseline-relative criterion satisfied | Numerical boundary TBD_BY_VALIDATION |
| G4 Calibration/uncertainty | Acceptable probability/interval quality in stated domain | Method/bounds TBD_BY_VALIDATION |
| G5 Support/coverage/OOD | Sufficient support; refusals/outside-domain behavior defined | Policy after audit/validation |
| G6 Robustness | Acceptable relevant subgroup robustness/sensitivity | Criteria before final test |
| G7 Serving | Correctness, freshness, context, budget requirements met | Future measurements needed |
| G8 Review/claim | Independent review and permissible claim wording | No promotion performed |

A numerical gate may account for effect uncertainty, practically meaningful improvement, and tolerable subgroup degradation. Fix the criterion's form in advance too. Do not choose the boundary after final test, even if called a “business requirement.”

If G3/G4 fail, a descriptive-only module may remain when data/policy/correctness requirements pass. Without a valid win model, Fearless planner can still show rules, pools, scenarios, and evidence without percentages. Missing rights or violated visibility prevent admission regardless of good metrics.

### Model Statuses

`proposed → experimental → validated_for_specific_use → retired`.

Changed weights, calibrator, feature semantics, target definition, or applicability domain require a new admission decision. Cosmetic explanation changes must not alter mathematical values. New datasets/patches are not automatically within the previous domain.

## 16. Abstention, Coverage, and Fallback

A request passes sequential checks:

1. Mode/policy/perspective and resolvable context reference.
2. Action legality and ruleset consistency.
3. Freshness, completeness, prerequisites, required features.
4. Model admission for target/domain when a model-derived estimate or action ranking is requested.
5. Support, uncertainty, calibration domain, conflicting evidence.
6. Context validity before publication.

`OK`, `DESCRIPTIVE_ONLY`, and `NO_RECOMMENDATION` retain API meanings. Preserve machine-readable refusal reasons. Permitted facts and active-plan conditions may be shown separately from a prohibited computation. ACTION_OPTION with action_basis PLAN_DERIVED or DETERMINISTIC_RULE may be admitted under its own plan/rule, current-prerequisite, evidence, and policy contract without a trained V(s,a); MODEL_DERIVED remains subject to relevant model admission. This does not permit unsupported superiority or benefit claims. LLM cannot replace refusal with more confident prose.

Coverage report includes:

- All requests and target-eligible counts.
- Fraction with admitted estimates.
- Fraction with actionable recommendations.
- Descriptive-result/refusal fractions.
- Reasons and overlapping reasons.
- Patch, roster, series stage, perspective, source breakdowns.
- Quality on admitted requests and limitations on generalizing to others.

Tune gate thresholds on validation under a declared selection task; test evaluates the frozen policy. Do not make the system “accurate” by hiding almost every request without coverage disclosure.

### 16.1. Decision-Opportunity and Delayed-Outcome Ledger

Define the denominator before evaluating model responses. Preregister fixed points or triggers recognizable from available history, re-request/deduplication rules, prerequisites, expected action window, required lead time, and miss criterion. Retain every scheduled opportunity, including technically unexecuted requests, model abstention, and responses after the window closes. These are distinct reasons for no useful answer; a technical miss is not a computed `ModelResult`. Do not retrospectively select convenient recalculation moments after observing outcomes.

The ledger links each opportunity to original `DecisionContext`, trigger/publication time, eligibility and rationale, request/result IDs where present, refusal/miss, action window, and admission record. Forecast/decision remain immutable. Outcome/label, availability time, censoring, and late correction are separate records; evaluation joins them by identity and selected data version without rewriting inputs. Advice acceptance does not fill missing execution or causal-effect labels.

Report quality on the paired common cohort, coverage of all scheduled eligible opportunities, abstention, technical misses, and responses arriving while action remained feasible. Historical reconstruction preserves unknown latency or actual-window availability as unknown; do not invent timeliness. This protocol introduces no new public DTOs/statuses; alignment with API is part of implementation. Until ledger/measurements exist, cases remain `NOT_RUN`.

## 17. Counterfactual Scenarios and Causal Claims

In the MVP, comparing action a with b means the model evaluates these scenarios differently under specified context/assumptions. Label this a conditional model estimate/scenario forecast. Do not automatically write “the ban increases win rate by X%.”

Future causal research requires a separate protocol: intervention, estimand, population, time zero, confounders, overlap, identification method, sensitivity, assumption checks. Historical games with/without a champion are insufficient. A calibrated win model is also insufficient.

Post-match review does not learn true advice effectiveness from “advice accepted and match won.” Historical coach plans, intent, and action alternatives may be absent. Then evaluate explanation/legality and scenario reproducibility separately; unknown counterfactual outcomes remain unknown.

## 18. Reproducibility, Artifacts, and Reporting

Every run retains the permitted set: protocol hash/version, dataset/split manifests, target/feature definitions, code commit, environment, configuration, seeds, model/calibrator versions, metrics, uncertainty, coverage, failures, disposition. External LLMs are optional; when used for explanation, document their role, version/available details, and evidence limits separately from mathematical estimates.

Research Lab displays:

1. Question and exact permissible claim.
2. Data, time range, eligibility, exclusion waterfall.
3. Baselines/challenger and fixed differences.
4. Splits and information-availability order.
5. Primary/secondary results, uncertainty, subgroup breakdowns.
6. Calibration/coverage, including refusals.
7. Sensitivity to assumptions/limitations.
8. Promotion/fallback decision and reason.
9. Links to reproducible artifacts/reviewer record within permitted rights.

No section is filled with synthetic metrics that look like a real experiment. Clearly label permitted synthetic fixtures and separate them from empirically evaluated runs. Data/integrity documents govern publication and artifact-use duration.

## 19. Protocol Checks and Acceptance Criteria

These specify future checks; all RP-01–RP-22 are `NOT_RUN`. No application tests were executed here.

| ID | Scenario | Expected behavior |
|---|---|---|
| RP-01 | Two snapshots from one series cross splits | Manifest check rejects study |
| RP-02 | Feature uses current-map outcome | Temporal audit blocks run/admission |
| RP-03 | Opportunity rates with different denominators do not sum to 1 | Remain descriptive; categorical predictor checked separately |
| RP-04 | Labels contain an unavailable champion pick | Row/series quarantined with reason; ruleset not silently changed |
| RP-05 | Adaptive test uses map 1 before map 2 | Permitted only through preregistered state update after confirmation |
| RP-06 | Global weights fitted on map 1 of test series | Frozen-parameter experiment violated; result not confirmatory |
| RP-07 | Final replay exposes future purchase | Feature excluded; original forecast not rewritten |
| RP-08 | Challenger wins only on its own small subset | Report common coverage and entire eligible population |
| RP-09 | Threshold changed after final-test metric | New exploratory version or independent holdout |
| RP-10 | Insufficient Game 4/5 | Restrict/refuse claim; row count not presented as series count |
| RP-11 | Accepted advice followed by victory | Decision/outcome retained; no causal-success label |
| RP-12 | Coach decision-effectiveness evidence pending | Report mechanism and internal rubric results at their observed scope. Coach claims await coach evidence. |
| RP-13 | Metric improvement unconfirmed | Negative result retained; baseline/descriptive fallback available |
| RP-14 | Beam search discards mass | Numerical uncertainty/OTHER separate from model uncertainty |
| RP-15 | Late correction arrives after historical decision | As-known-then unchanged; corrected reconstruction separate |
| RP-16 | No rights to current artifact | Inference/publication blocked regardless of performance |
| RP-17 | Fixture strategy maximizes kills while losing Nexus | Objective-hierarchy check identifies error |
| RP-18 | ModelResult references unresolvable context_ref | Result rejected regardless of numerical validity |
| RP-19 | Residual/stacked feature computed by model trained on same row's label | Reject run or rebuild with admissible temporal out-of-fold inputs |
| RP-20 | Report includes advice only, excluding abstentions/missed windows | Restore denominator from preregistered opportunities; report coverage/misses |
| RP-21 | Repeated snapshots presented as independent series or group interval as per-case bound | Reject/recompute support/uncertainty for declared unit/estimand |
| RP-22 | Client asserts admission or late outcome replaces original prediction | Check trusted registry; retain prediction, version outcome separately |

## 20. Open Parameters and Next Actions

| Decision | Current status | Decision location |
|---|---|---|
| Actual research sample composition/size | Unestablished | DATA_AUDIT |
| Historical availability rules | Not confirmed for every field | Data/Live audit |
| Specific ruleset and late-game coverage | Unestablished | FEARLESS_RULES + audit |
| Train/tune/calibration/test dates and embargo | TBD_AFTER_DATA_AUDIT | Run preregistration |
| Primary macro/replay targets/horizons | Candidates | Task definition + readiness |
| Priors, shrinkage, feature blocks | Candidates | Train/validation |
| Calibration/uncertainty method and numerical gates | TBD_BY_VALIDATION | Before opening final test |
| H06 coach and eligible-decision count | Unestablished | Decision-effectiveness preregistration |
| Actual latency/cost and serving budget | Not measured | Implementation/benchmark |
| Feature-block and auxiliary-target definitions | Need specification/validation | Task registration, point-in-time checks, ablation |

Next: fill readiness/registration with actual data, then implement minimal baseline/invariant pipelines. Documentation specifies the evidence sequence; it does not replace experiments. Delivery of the integrated mechanism and scheduling follow [HACKATHON_SCOPE.md](HACKATHON_SCOPE.md) and [IMPLEMENTATION_ROADMAP.md](IMPLEMENTATION_ROADMAP.md).

### v0.4 Clarification

Aligned admission wording with the accepted action_basis distinction: permitted plan/rule-derived options can support the first integrated workflow before model validation, while model-derived estimates/rankings retain their research gates. No experiment, model admission, or application check is claimed completed by this clarification.
