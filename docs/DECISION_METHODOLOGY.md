# Decision Methodology — From Observation to Coaching Decisions

**Kairon Rift — Competitive Strategy Intelligence** · v0.5 · 2026-12-02

**Status: PROPOSED / UNVALIDATED.** This methodology is designed for an independent coaching platform. This document does not establish implementation, training, causal recommendation effectiveness, or acceptance results.

Related specifications: [STRATEGIC_FOUNDATION.md](STRATEGIC_FOUNDATION.md), [MATHEMATICAL_CORE.md](MATHEMATICAL_CORE.md), [STRATEGIC_AGENT.md](STRATEGIC_AGENT.md), [API_CONTRACTS.md](API_CONTRACTS.md), [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md), [PRODUCT_SPECIFICATION.md](PRODUCT_SPECIFICATION.md).

## 1. Decision Objective and Three Horizons

The primary objective of a multi-map match is to win the series. The map plan specifies how the current draft and available resources support that objective. An action window connects intent to a concrete choice: what to prepare, when to act, and under which conditions to wait or switch to an alternative. In a single-map format, the map and series objectives coincide.

Searching for the optimal path means comparing feasible alternatives under the available information, constraints, and declared assumptions. The alternatives considered, support, and uncertainty must be visible. The system does not claim to have enumerated every possible opponent response or found a guaranteed best plan.

Kills, resources, territory, and objectives are intermediate variables. They can be predictive signals, describe execution, and, under a justified causal model, mediate the relationship between an action and an outcome. They do not independently replace victory as the objective. An alternative must not be preferred solely because it increases expected kills, gold, or objective count. When estimating a causal effect, using a post-action variable requires separate justification: it may contain part of the effect itself.

## 2. Four Distinct Analytical Tasks

| Task | Question | Permitted result |
|---|---|---|
| State assessment | What is known now, and how complete is the observation? | Confirmed facts, reconstruction, and explicitly unknown fields |
| Event prediction | What might happen, and over which horizon? | A conditional distribution or timing estimate from an admitted model |
| Alternative comparison | How do available decisions differ under the current assumptions? | Scenarios, requirements, risks, trade-offs, and conditional estimates |
| Causal effect | How would the outcome change because of the selected intervention? | A separately justified estimate under assessable causal assumptions |

Accurate event prediction does not establish the usefulness of a responding action. A difference between predictions for two alternatives is not automatically an intervention effect. Successful execution after advice does not establish that the alternative decision would have been worse. These boundaries remain visible in the card, ledger, and research report.

## 3. Shared Information and Verified Constraints

Alternatives being compared start from one admitted DecisionContext: the same history, perspective, cutoff, rules, active plan, and data/model versions, with explicit workspace_id and branch_id. Branches may diverge after a hypothetical action, but that difference must be explicit. A stable branch is distinct from a replay session or seek/reset generation. An alternative using information available to the coach cannot be compared with one using a future outcome or hidden state.

Before evaluation, validate draft and pool legality, mode, rights, knowledge of mandatory prerequisites, and timing feasibility. The source records when an observation became available; event time alone is insufficient. Missingness retains its reason: an absent field, unobservable area, stale source, and inapplicability are not equivalent to zero.

A stale result is not admitted merely because its minute or map matches. Canonical correlation, perspective, generation, and context/hash checks are defined in [API_CONTRACTS.md](API_CONTRACTS.md). New information creates a new context; the earlier decision remains available in its original information environment.

## 4. Feature Families

Each family exists to answer a specific coaching question. No family receives a universal numerical weight. Admission of a descriptive metric and admission of its use in recommendations are checked separately.

| Family | Coaching question and horizon | Availability | Missingness and admission |
|---|---|---|---|
| Team strength and form | What is the initial relative strength before the map and series? | Confirmed pre-cutoff history, accounting for opponents | Disclose small samples; validate the baseline and pooling method |
| Opponent style | Which responses must be considered in the draft and near-term game horizon? | Relevant history and already revealed observations from the current series | Unknown intent remains a hypothesis; opportunity definitions and support are required |
| Roster and execution | Which alternatives are realistic for these players? | Confirmed lineups, roles, and experience before the decision | Do not fill unknown roles/players from the future; validate individual signals separately |
| Patch and rules | Which interactions and constraints apply? | Rule versions and metadata available at decision time | An unknown version blocks dependent conclusions; test estimate transportability |
| Draft capabilities | Which plans does the composition support, and what remains for the series? | Current prefix, legal pool, feasible roles, and lineups | Preserve flex uncertainty; future picks are not inputs |
| Resources and tempo | What can the team prepare before the next event? | Observed resources, items, levels, and their changes | Missing telemetry is not resource loss; freshness and units matter |
| Visibility and objectives | Is there enough evidence to prepare space or contest an objective? | Only permitted events/positions from the selected perspective | No ward event does not prove no vision; verify coverage |
| Timing | Is an opportunity opening, and does preparation time remain? | Observed conditions or an explicitly stated plan hypothesis | Unknown lead time is not zero; distinguish conditions from time forecasts |
| Series memory | What does the previous map change in the next plan? | Confirmed previous maps before the inter-game cutoff | A short history is not a stable tendency; version belief updates |

Register every feature's definition, source, horizon, temporal availability, perspective, quality, and dependencies. Data details are in [DATA_ARCHITECTURE.md](DATA_ARCHITECTURE.md). Failure of one family disables dependent conclusions while preserving independently admissible facts.

## 5. Coherent Scenarios Rather Than Independent Percentages

Objective preparation, movement, item completion, and opponent responses can depend on each other. Multiplying their individual probabilities does not give a valid joint plan probability without justified independence. Prefer coherent scenarios or conditional transitions that preserve shared resources, time, constraints, and both teams' responses.

A scenario contains a sequence of decisions and observations, transition conditions, and stopping conditions. Distinguish mutually exclusive complete outcomes from partial events that can coexist. If search is limited, show its coverage and unexamined alternatives; do not silently redistribute omitted probability mass across convenient options.

An event-count forecast can help describe tempo or the load placed on a plan. It remains auxiliary: the same number of events permits different sequences, resource consequences, and windows. Ranking requires evaluating these differences, not one counter. With insufficient support, structured trade-offs are permitted without a final “AI score” or invented confidence category.

## 6. Decisions Before, During, and After a Map

**Before the map**, the coach compares draft branches and execution approaches. Each alternative records the series objective, map requirements, preparation actions, expected opponent responses, and abandonment conditions. Preserving resources, continuing the current plan, and waiting for more information are alternatives. Waiting has a cost: the window can close; discuss that cost alongside the risk of acting prematurely.

**During the map**, new observations test prerequisites. For an available alternative, distinguish preparation, trigger conditions, and execution. The card specifies lead time, opening/closing, expiry, next check, risk, and fallback. An unknown critical prerequisite produces CHECK or UNKNOWN. An admissible fact appears as OBSERVATION regardless of whether a numerical model exists. ACTION_OPTION passes its own gate: action_basis is PLAN_DERIVED, DETERMINISTIC_RULE, or MODEL_DERIVED. Plan/rule-derived options may use an active coach plan or deterministic legal rule with known current prerequisites, evidence, and policy admission without a trained V(s,a). They make no unsupported superiority or win-uplift claim. Model-derived selection/ranking requires the relevant trusted model validation/admission. A change of intent is expressed as PLAN_REVISION.

**After the map**, compare the state known at the time, prediction, proposal, coach response, observed execution, and outcome. Update permitted series memory and the pool. A new belief version may change the next draft comparison, but does not imply automatic retraining of the global model. The system proposes changed intent and the coach activates it; preserve the original version.

## 7. Lifecycle and Execution Boundary

The Recommendation lifecycle retains the canonical values PROPOSED, ACTIVE, SUPERSEDED, EXPIRED, REVOKED. Coach response is separate: PENDING, ACKNOWLEDGED, ACCEPTED, DEFERRED, REJECTED. ACCEPTED records acceptance of a proposal; execution requires a separate ExecutionObservation. DEFERRED does not extend validity.

TimingWindow uses NOT_STARTED, OPEN, CLOSED, INVALIDATED, UNKNOWN. Loss of supporting evidence may invalidate a window and revoke dependent advice without changing the coach's intent. Replacing the strategic plan requires explicit revision activation under [STRATEGIC_AGENT.md](STRATEGIC_AGENT.md) and the API; automatically recalculating a condition does not substitute for that action.

ModelResult.status is OK, DESCRIPTIVE_ONLY, or NO_RECOMMENDATION. Retain the limiting reason. An inadmissible prediction cannot be replaced with more confident prose; an independent observation or condition check can still be useful.

## 8. Hypothetical Example: Equal Kills, Different Plans

The following example is entirely synthetic. Two states share teams, draft, game time, and kill score. Their resources and next-window conditions differ.

| Condition | State A | State B |
|---|---|---|
| Team preparation | Required resources restored; item prerequisite confirmed | Resources need restoration; purchase not yet confirmed |
| Space and information | Required positions observable from the permitted perspective | Some key positions unknown; a base threat needs checking |
| Window | Preparation time remains if conditions hold | Preparation for the same action may not finish in time |
| Plan under consideration | Prepare the objective; recheck conditions before execution | Check the threat, restore resources, defer the contest, and preserve an alternative |

These alternatives are conditional proposals to the coach. Equal kills do not make states strategically equivalent. In A, loss of position may cancel preparation; in B, a new observation may open another opportunity. The example tests the plan's sensitivity to context; it establishes neither win probability nor real action effectiveness.

## 9. Quality and Timeliness Evaluation

### Prediction and Feature Contribution

Research uses a temporal holdout with complete series assigned to one split. Define eligibility, targets, horizons, and sampling in advance. Within a held-out series, conditioning on already completed maps is allowed under a registered procedure; global parameters are not fitted to that series' outcomes.

Ablation compares variants pairwise on one eligible cohort with identical labels, splits, and evaluation times. Compare quality on shared coverage; separately report coverage of the entire eligible population, refusal reasons, and missingness differences. Improvement on a convenient subset does not replace that report. Metrics, uncertainty, and gates are defined in [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md).

Calibration checks the meaning of probabilities for specified events and conditions. It does not establish causal advice benefit, correct action ranking, or improved coaching outcomes.

### Timing Without Retrospectively Selecting a Favorable Moment

Before evaluation, define a prospective schedule: fixed points or event triggers available without future knowledge, plus recheck rules. Record every scheduled request in the ledger: context, time, option/refusal, window, lead time, prerequisites, evidence, and subsequent cancellation. Do not select only the moment that makes the model look most convincing after watching the match.

The report includes timely and late proposals, abstentions, and missed opportunities. A missed window is defined by a predeclared criterion for an observable opportunity; insufficient data leaves the result unknown. Evaluate successful event prediction separately from whether preparation time and a permissible decision remained. Also evaluate notification frequency and waiting costs.

### Coach Decisions

Use [Research Protocol H06](RESEARCH_PROTOCOL.md#12-h06--decision-effectiveness-for-coaches). At the same admitted cutoff, assess whether the product evidence helps a coach choose, confirm or revise a consequential option. Score factual basis, relevance, feasibility, material contribution and regressions against a prespecified rubric. Count justified abstentions and keep misses and inappropriate prompts in the evaluation. Track execution and outcome separately. Measure time where it determines action feasibility or runtime performance. A causal claim about victory requires separate evidence.

## 10. Acceptance Cases — NOT_RUN

| ID | Check | Expected result | Status |
|---|---|---|---|
| DM01 | Equal kills with different resources and windows | Plan alternatives account for context; the counter does not determine ranking | NOT_RUN |
| DM02 | One alternative uses future information or another perspective | Comparison rejected before publication | NOT_RUN |
| DM03 | A critical prerequisite is unknown | CHECK/UNKNOWN; no claim that the action is ready | NOT_RUN |
| DM04 | Dependent events represented by marginal probabilities | The joint plan is not evaluated by their unjustified product | NOT_RUN |
| DM05 | Coach accepts advice; execution is not observed | Coach response retained; execution remains unknown | NOT_RUN |
| DM06 | Validity expires or supporting evidence disappears after acceptance | Lifecycle and window updated; original decision preserved | NOT_RUN |
| DM07 | Ablation uses different convenient subsets | Paired comparison and a separate coverage report required | NOT_RUN |
| DM08 | Only favorable moments selected after seeing outcomes | Timing evaluation rejected without the complete prospective ledger, refusals, and missed windows | NOT_RUN |
| DM09 | Two matched decision records include valid but immaterial evidence and one supported trade-off | The evaluation credits the trade-off that informs the decision and records any unnecessary prompt. It accepts multiple well-supported choices. | NOT_RUN |

These cases specify future verification. Their presence does not establish execution, confirmed optimality, or measured improvement in team outcomes.

### v0.4 Clarifications

Aligned the English specification with explicit workspace/branch ownership and the accepted action_basis distinction. Supporting an active coach plan without a trained model does not authorize invented probabilities, unvalidated model ranking, or arbitrary LLM advice. Implementation and the listed acceptance checks remain unperformed.
