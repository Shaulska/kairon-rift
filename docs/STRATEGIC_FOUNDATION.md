# Strategic Foundation

**Kairon Rift — Competitive Strategy Intelligence** · v0.4 · 2026-12-02

Status: design specification. This document formalizes product and research decisions; it does not establish system implementation, trained models, experimental results or recommendation effects.

Foundation: [PRODUCT_VISION.md](PRODUCT_VISION.md), [PRODUCT_SPECIFICATION.md](PRODUCT_SPECIFICATION.md), [DATA_ARCHITECTURE.md](DATA_ARCHITECTURE.md). Mathematical detail: [MATHEMATICAL_CORE.md](MATHEMATICAL_CORE.md); hypothesis evaluation: [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md). [API_CONTRACTS.md](API_CONTRACTS.md) defines canonical fields and enumerations.

## 1. Strategic thesis: one continuous mechanism

Kairon Rift combines historical knowledge, current observed state, completed maps in the series, opponent profile and coach decisions into a shared context. The system uses it to revise scenario ranges, forecasts, action windows and plans. Pre-match, draft, replay/live and review are different access points to one cycle; transitions must preserve the grounds of previous decisions.

The engineering structure is modular: Data Core, Live Core, Mathematical Core, Strategic Agent and coach interface. Modules exchange versioned context and typed results. Product unity does not require a fully connected call graph, a separate microservice for every model or one monolithic neural network. Separated responsibilities make adaptation reproducible: which observations changed, which computation ran again and why a new plan was proposed can be identified.

Working cycle:

1. Freeze the available information and current decision objective.
2. Construct several admissible scenarios and assess their evidence.
3. Identify an action, feasibility conditions, deadline and alternative.
4. Obtain the coach's decision and retain the accepted version of intent.
5. Observe execution and state changes without conflating them with intent.
6. Recompute estimates and propose adaptation when conditions change.
7. After the map, review the outcome and choices available at the time; transfer authorized knowledge into next-map preparation.

The competition demonstration uses draft and replay. Full SCRIM/AUTHORIZED_LIVE remains part of the architecture where sources and permissions are verified. This bounds the demonstration method, not the long-term product; [COMPETITIVE_INTEGRITY.md](COMPETITIVE_INTEGRITY.md) defines mode conditions.

## 2. Range-based reasoning and signal design

### 2.1. Strategic Range Modeling

Professional poker provides a useful reasoning analogy: assess distributions of possibilities, resources, position and opponent behavior instead of guessing one future. In LoL, a range may concern the next pick, a flex champion's possible role, a composition, a game plan or an event within a specified horizon.

The analogy does not make the games' rules identical. The LoL tree changes with observations, interactions between both teams and incomplete information; exhaustive enumeration is not assumed. Poker formulas, metrics and optimality claims must not be transferred without independently defining the problem.

### 2.2. Features, targets and applicability

Kairon Rift research components serve coaching decisions about maps and series. Every component defines the user question, prediction target or descriptive metric, available inputs, temporal restrictions and evaluation method. Documentation records proposed design; code, data and model quality require separate implementation and research evidence.

Research directions include historical feature organization, event-driven state updates, tempo modeling, prediction/outcome comparison, uncertainty and team/opponent context. Every component is checked for input provenance and rights, target validity, point-in-time behavior and incremental value for its coaching task. Feature usefulness for one target does not establish usefulness for another.

The system aims to expand coverage of relevant observable signals. It does not assume knowledge of hidden positions, unknown intentions, unavailable cooldowns or future events. Each new signal receives a source, visibility scope, availability time and quality assessment.

## 3. Objective hierarchy and the role of kills

LoL victory is defined through destruction of the enemy Nexus; a champion kill is not itself the final victory condition. Definition source: [Riot's official How to Play guide](https://www.leagueoflegends.com/en-us/how-to-play/), checked in the project's primary research on 2026-11-30.

The strategic model must distinguish:

| Quantity | Definition | Possible use |
|---|---|---|
| Series victory | Reaching the required wins under the ruleset | Primary objective in series preparation |
| Map victory | Outcome of an individual game | Intermediate objective and input to series-strategy comparison |
| Total kills | Kills by both teams over an explicitly specified interval | Tempo description or a separate event forecast |
| Team kills | Kills by the selected side | One intermediate outcome |
| Kill differential | Kills by A minus kills by B | Part of observed state |
| Resource exchange | Changes in gold, experience, objectives, territory, time and player availability | Strategic evaluation context |
| Confidence/support | Quality of the estimate's basis, not a game outcome | Whether and how to show a result, or abstain |

More kills do not mechanically mean a greater chance of victory, and fewer kills do not imply defeat. Even a predictive association does not identify the effect of an instruction to seek more kills.

**Synthetic counterexample.** A team pursues and kills one champion, but several players end up far from their base while the opponent finishes through the Nexus. In this hypothetical trajectory, the kill count increases and the team loses the map. In another scenario, the team declines a risky pursuit to secure position before an objective. Compare these alternatives through state, conditions and consequences rather than one kill counter. This is not analysis of a real match and does not establish that a particular trade is always correct.

Candidate evaluation order:

1. Check mode/data authorization, legality and physical feasibility.
2. Check whether required conditions are known, fresh and sufficiently supported.
3. Estimate conditional map/series outcomes under explicit assumptions.
4. Show risks, sensitivity to assumptions and alternatives.
5. Offer the choice to the coach or abstain.

Risk and coach preferences can be hard constraints or an explicitly agreed selection rule. They must not become an arbitrary sum of kills, gold and objectives. A proposed risk penalty, robustness rule or preference for a simpler plan needs a name, interpretation and separate evaluation. Without admitted probability estimates, compare legality, champion-pool requirements, resource availability and scenario trade-offs without an invented aggregate score.

## 4. What the system knows, assumes and changes

| Object | Meaning | Invalid substitution |
|---|---|---|
| Observation | Event or field available from an authorized source under the specified perspective | Unknown as zero; observer information as player knowledge |
| Belief / hypothesis | Conditional distribution or hypothesis about opponent/hidden state | Likely route as a confirmed position |
| Forecast | Outcome/time distribution with a defined target and horizon | Event probability as model confidence |
| Scenario | Admissible development under specified decisions and responses | Scenario estimate as a proven intervention effect |
| Recommendation | Proposed choice with conditions and evidence | Automatic order or guaranteed result |
| Coach decision | Acceptance, deferral, rejection or plan change | ACCEPTED as proof of execution |
| Execution observation | Confirmed observation of action/condition | Coach intent as executed action |
| Outcome | Confirmed result after it becomes available | Victory as proof every recommendation was correct |
| Learning record | Recorded change in context/hypothesis or experimental result | Any outcome as automatic global-model learning |

The coach can change the objective, permitted alternatives, priority or active plan. This updates intent and constraints, not historical observations or previously published forecasts. Acceptance of a recommendation remains separate from its lifecycle and from execution observations.

## 5. Shared context and temporal causality

At decision time, available history is H_t, constrained by time, source, access rules and perspective. State s_t = f(H_t) includes series context, map, draft, observed resources and data quality. The system retains an availability mask; absence of an observation does not establish absence of an event.

All consumers of one computation use one admitted `DecisionContext`. Material field groups:

- Series and rules: `series_id`, `series_context_id`, `series_context_version`, `game_no`, `ruleset_id`, `patch_id`.
- State: `map_id`, `state_id`, `state_version`, `generation_id`, `snapshot_hash`.
- Time: `as_of`, `cursor_game_ms`, `history_cutoff`, `availability_basis`.
- Visibility/mode: `mode`, `perspective`, `visibility_scope`.
- Decisions/knowledge: `plan_id`, `plan_version`, `opponent_belief_version`, `feature_set_version`, `model_bundle_version`, `dataset_version`.
- Rights: `policy_id`, `policy_version`; format: `schema_version`.

[API_CONTRACTS.md](API_CONTRACTS.md) defines field representation and null handling. A result returns `context` or `context_ref` with `immutable_context_id` and `context_hash` resolving to an immutable context version. Matching only `map_id` or the game minute is insufficient: the coach may have changed the plan, perspective may differ, or replay may have moved to another state generation.

`snapshot_hash` describes canonical content; random identifiers, `generation_id` and mutable runtime metadata are excluded from the content hash. They separately isolate requests and lifecycles. `context_hash` includes the full DecisionContext correlation and can differ for identical content in different session generations. Recomputing the same content and creating a new UI session must be compatible concepts.

Historical data availability and late archive import are different facts. A backtest must not automatically replace event availability with archive loading time or game time. If reliable as-of provenance is unknown, exclude the field from that evaluation or use it in explicitly labeled reconstruction. See [DATA_AUDIT.md](DATA_AUDIT.md) and [LIVE_CORE.md](LIVE_CORE.md).

## 6. Scenario distributions and belief adaptation

For scenario z, the system estimates P_theta(z | H_t). Parameters theta belong to the admitted model version; a new observation changes the conditioning information even when parameters remain fixed. Mutually exclusive, exhaustive scenarios have probabilities summing to 1. Partial events may overlap and need not sum to 1.

An abstract Bayesian update is:

`b_(t+1)(z) ∝ P_theta(e_(t+1) | z, H_t) * b_t(z)`.

This defines a research mechanism, not an assertion that a usable likelihood already exists. Without modeling dependence, observations must not be multiplied as independent evidence. Several events in one episode are not several independent matches. Duplicate event delivery does not increase evidence strength.

Useful within-series updates include:

- Refining the available pool after confirmed picks.
- Revising likely roles after another selection is revealed.
- Adjusting an objective-priority hypothesis after a relevant observation.
- Closing a timing window when a necessary condition disappears.
- Widening uncertainty when roster, patch, source or coverage quality changes.

Strengthening a hypothesis after one map is bounded by its small support. Proposed approaches include shrinkage toward historical context, explicit effective sample size and sensitivity analysis; the mechanism and parameters are selected under [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md). Adaptive does not mean consistently confident.

### Context update and model training

| Operation | What changes | Admission condition |
|---|---|---|
| State/context update | Observed state, score, pool, active conditions | Confirmed event, correct reducer, context version |
| Belief/posterior update | Conditional distribution under frozen update rules | Predefined method, availability time, support |
| Plan adaptation | Proposed strategic revision | Evidence, explanation, coach activation |
| Model retraining | Learned parameters, features, calibrator or hyperparameters | New research run, checks and separate version promotion |

The first three operations can occur within a series. The last is not automatically triggered by a win, kill, accepted recommendation or map completion. An online learning model may be a separate future experiment, but is not a hidden property of the base mechanism.

## 7. Timing & Power Spike Intelligence

Timing depends on items, levels, resources, position, lane priority, available abilities, objectives and opponent state. Some factors may be unknown. A claim that a composition is strong after minute X is insufficient for a practical recommendation unless required conditions and the team's ability to act in time are explained.

An action window describes:

- **Opening condition** and possible start range.
- **Prerequisites:** observed resources/conditions and required confirmation.
- **Lead time:** preparation, movement or reset time where estimable.
- **Latest useful start**, if derivable from conditions.
- **Closure, cancellation or invalidation condition.**
- **Action and decision actor:** what the coach can change in this mode.
- **Alternative** for an unknown condition or closed window.
- **Next check:** an event or time requiring reassessment.
- **Evidence**, uncertainty and connection to the active plan.

Canonical states: `NOT_STARTED`, `OPEN`, `CLOSED`, `INVALIDATED`, `UNKNOWN`. Expiry differs from refutation of a premise: in the former, an opportunity may have existed; in the latter, its basis was incorrect. Unknown must not silently become OPEN or CLOSED.

**Synthetic scenario.** A plan calls for preparing the next objective after completing an item. The purchase is unconfirmed, so the window remains conditional. Confirmation can open preparation if other prerequisites are known and lead time fits the remaining time. Losing a player or stale positional information can revoke the advice. The system records the exact changed conditions while preserving the original forecast. This example does not specify universal minutes, movement durations or win-rate improvements.

In replay, actions are reviewed alternatives at the selected historical cutoff. In BETWEEN_GAMES, they change the next-map plan. In authorized live/scrim environments, they follow actual capabilities and communication rules; identical card presentation does not imply identical action permissions in every mode.

## 8. Opponent-specific execution and the team's own capabilities

Opponent profiles use relevant history, current roster, form, side, patch and opposition strength. Composition effectiveness depends on who executes it and how. Few games imply limited support, not automatically weak player ability.

Use partial pooling: an individual profile with sufficient support, a relevant role/league/context group prior otherwise. Prior hierarchy and shrinkage strength are research decisions. Historical pick frequency, results on a champion and execution estimates are three different characteristics.

Self-scouting is symmetric: the team's own pool, preferences and recurring behavior can constrain recommendations. Do not recommend champions solely from global forecasts when feasibility for the current roster is unknown. Coach constraints are explicit restrictions, not replacements for skill statistics.

After each map, the system updates score, availability rules, new confirmed observations and hypothesis versions. It separately records changes caused by rules, evidence and coach decisions. A changed map outcome does not itself prove a changed opponent style.

## 9. Between-map adaptation and series memory

In BETWEEN_GAMES, previously confirmed maps in the same series belong to available history. They may inform the next map while retaining `series_context_id` and incrementing `series_context_version`. Future maps and corrections unavailable at the selected cutoff are excluded.

The transition includes:

1. Confirm current-map completion and outcome; disputed state does not become fact.
2. Preserve original forecasts, coach decisions and observed execution.
3. Apply the selected ruleset to used picks, score and side selection.
4. Update hypotheses while bounding new evidence strength.
5. Recompute admissible strategies for the next map and remaining series.
6. Create a proposed plan revision with reasons and differences.
7. Obtain coach activation of intent; conditions and forecasts then update automatically within that active plan.

Plan revision lifecycle: `PROPOSED → ACTIVE → SUPERSEDED/ARCHIVED`, with exact transitions defined by the API. Automatic recomputation must not silently replace the coach's selected strategy. A rejected recommendation must not return without a materially new basis.

Training/test splits still keep whole series together. Using map 1 before map 2 in a held-out series is temporal conditioning, not permission to train global parameters on map 1 of that test series. Such an experiment receives a separate protocol and comparison with static context.

## 10. Key hypotheses

All hypotheses are `proposed`. [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md) defines detailed samples, baselines, metrics, promotion criteria and limits.

| ID | Hypothesis | Evaluation and inference limits |
|---|---|---|
| H01 | Draft × style × relative strength improves victory prediction | Chronological holdout; strength-only and nested ablations; predictive gain does not establish recommendation effect |
| H02 | Player/champion context adds useful information | Same base pipeline with and without the individual block; account for small support |
| H03 | Fearless pool depletion is associated with changed available strategies and behavior | Rules and eligible opportunities; comparison conditional on reached stage and score; separate mechanical unavailability from behavioral hypothesis |
| H04 | Items/levels add signal beyond time, gold and draft | Temporal ablation on admissible snapshots with identical sampling and availability rules |
| H05 | Opponent profile improves event prediction | Baseline context frequencies versus conditional model; separate adaptation test using previous maps |
| H06 | Decision-relevant evidence improves the quality of choices available to a coach for the current map or series | Compare matched decisions at the same evidence cutoff. Score factual basis, material decision impact, feasibility and errors. A causal victory effect needs its own study. |

Within-series adaptation is evaluated as a separate preregistered ablation in H03/H05 and, if data volume permits, H01. An interface changing its forecast after an event does not establish usefulness.

## 11. Verifiable strategic invariants

| ID | Acceptance condition |
|---|---|
| SF-01 | One context reproduces the same admissible candidates and estimates under fixed versions and seed |
| SF-02 | A new event changes relevant results explainably; unrelated results receive no invented evidence |
| SF-03 | Hidden/unknown information remains unknown; expanded perspective creates another context |
| SF-04 | ACCEPTED, observed execution and successful outcome are stored separately |
| SF-05 | A forecast shown before a map/event is not overwritten after the outcome arrives |
| SF-06 | A plan change creates a revision; original plan and evidence remain available for review |
| SF-07 | Series victory is not replaced by a kill-count objective |
| SF-08 | Insufficient support yields limitations or abstention, not a precise percentage |
| SF-09 | A timing card connects an action with prerequisites, lead time or its unknown status, expiry and next check |
| SF-10 | Previous series maps become admissible only after confirmation; future maps and late corrections never enter as-known-then |
| SF-11 | A new global-model version passes separate admission; a context update cannot substitute for it |
| SF-12 | A recommendation unavailable in the mode cannot become available through alternative Agent wording |

## 12. Open decisions and next level of detail

Before audit, completeness of Cloud9 history, later Fearless maps, warding observations, movement accuracy and item events is unknown. Experiments must determine opponent-profile detail, shrinkage strength, search depth, uncertainty representation and numerical promotion gates. These gaps must not be filled with assumptions presented as results.

Immediate sequence: [DATA_AUDIT.md](DATA_AUDIT.md) → [FEARLESS_RULES.md](FEARLESS_RULES.md) and point-in-time contracts → [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md) → a verifiable integrated scenario. [HACKATHON_SCOPE.md](HACKATHON_SCOPE.md) and [IMPLEMENTATION_ROADMAP.md](IMPLEMENTATION_ROADMAP.md) define delivery order without abandoning the unity of the adaptive system.

## v0.3 — Methodology for selecting a path to victory

[DECISION_METHODOLOGY.md](DECISION_METHODOLOGY.md) defines the common sequence: coaching question → target and horizon → admissible alternatives → required information → execution conditions → risk comparison → human decision → evaluation using information available then. Every feature is selected relative to this formulation. Association with an intermediate metric does not create an independent optimization objective.

Strength, style, execution and tempo profiles have distinct definitions and may use overlapping events. Evaluate their incremental contribution before combining them so that one signal is not counted as several independent grounds. Plan comparison retains uncertainty and the option to wait; universal utility weights require separate justification.
