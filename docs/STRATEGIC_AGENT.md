# Oracle Strategic Agent — Interpretation, Advice and Plan Adaptation

**Kairon Rift — Competitive Strategy Intelligence** · v0.8 · 2026-12-05

Status: full strategic-agent specification with a bounded deterministic first slice. The implemented synthetic workflow admits plan-derived options from known prerequisites, records coach responses and revokes advice when conditions change. Model-supported ranking, a general language-model agent and measured recommendation benefit remain unimplemented or unvalidated. [FIRST_SLICE_API](FIRST_SLICE_API.md) and [FIRST_SLICE_VERIFICATION](FIRST_SLICE_VERIFICATION.md) define the actual coverage. This document retains the full connection between both cores and the coach workspace.

Basis: [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md), [MATHEMATICAL_CORE.md](MATHEMATICAL_CORE.md), [LIVE_CORE.md](LIVE_CORE.md), [API_CONTRACTS.md](API_CONTRACTS.md), [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md).

## 1. Agent Role

Oracle Strategic Agent connects mathematical estimates, observed state, series memory and coach intent. Its output is an understandable action option with evidence, conditions, timing and an alternative, or an explanation of why no advice is currently available.

The agent is part of one loop. It reads previous-map context, understands the active plan, watches changing conditions and initiates revision proposals. It does not own source facts or turn persuasive language into mathematical evidence.

“Bot” in the early product description refers to this linking and interpretation function. The user interface is a tablet workspace with cards, statuses and plan controls. Dialogue may supplement it but is not the only way to receive advice.

## 2. Questions Every Output Must Address

A useful output determines:

1. What changed since the previous context?
2. Which map or series objective does this concern?
3. What was observed, what does a model estimate, and what remains unknown?
4. What choice is available to the coach now?
5. When should preparation begin, and under which conditions should an action be considered?
6. What observation would invalidate or require revision of the advice?
7. What alternative remains if the conditions are not met?

Not every output contains an action. A verified fact, event forecast, prerequisite check and proposed plan change serve different purposes.

## 3. Inputs and Shared State

The agent receives the complete DecisionContext or an immutable context_ref defined in [API_CONTRACTS.md](API_CONTRACTS.md). Workspace/branch ownership, optional replay-session identity and execution generation travel with the same context as state and plan versions. Minimum substantive inputs are:

| Input | Use |
|---|---|
| Permitted state and field quality | Check current feasibility and unknown prerequisites |
| ModelResult M01–M09 | Probabilities, distributions, scenarios, limitations and abstention |
| Active plan and lineage | Series/map objectives, constraints, alternatives and earlier accepted decisions |
| Versioned opponent belief | Account for the particular opponent and new series information |
| Timing windows | Lead time, prerequisites, validity and next check |
| Evidence summaries | Explainable basis without requiring raw-data access |
| Coach preferences | Permitted options, user role and notification burden |
| Decision/recommendation ledger | Avoid repetition, explain changes and support review |

Agent-generated text is not fed back as evidence. Conversation history does not replace a typed plan, draft rules or verified roster.

## 4. Separating Computation from Language

The deterministic layer:

- validates schemas, context, legality, permissions and prerequisites;
- selects admissible facts/results;
- builds candidates from versioned templates, the plan and permitted results;
- applies priority and lifecycle rules;
- produces a structured card and template explanation.

The optional language layer:

- rephrases already admitted content;
- explains the connection between evidence and scenario;
- answers questions using available material;
- proposes alternative wording that passes deterministic validation again.

The LLM must not independently calculate or arbitrarily round probabilities, change sample size, create a missing cooldown, promote evidence class or remove a policy gate. Numbers come from immutable results; code performs permitted formatting. Under [ADR-012](ENGINEERING_DECISIONS.md#adr-012), structured cards and explanations must preserve `evidence_basis` and `pool_basis` provenance: neither deterministic templates nor the optional LLM may restate `OBSERVER_SPATIAL_PROXY` (river proximity or `Control Ward` purchase) as confirmed ward placement or `TEAM` vision, nor present `PATCH_POOL_MINUS_FEARLESS` (`DISABLEMENTS_UNVERIFIED`) as verified official tournament legality.

If the LLM is unavailable, violates the schema or adds an unsupported claim, use template text. This is a normal operating mode of the same product.

## 5. Outputs

| kind | Example purpose | Requirements |
|---|---|---|
| OBSERVATION | Show a verified state change | Source, time, perspective and quality |
| CHECK | Identify a missing condition to verify | Plan relationship and uncertainty reason |
| ACTION_OPTION | Present an available option and alternative | Legality, prerequisites, evidence, provenance and validity |
| PLAN_REVISION | Propose a change in map/series strategy | Changed assumptions, plan diff, trade-offs and coach decision |

A recommendation need not contain a win-rate percentage. When a validated estimate exists, show its target definition, horizon and limitations. When none exists, the agent must not manufacture an “AI score.”

Synthetic prerequisite-check card:

```json
{
  "schema_version": "1.0",
  "recommendation_id": "synthetic-check-1",
  "revision": 1,
  "synthetic": true,
  "kind": "CHECK",
  "lifecycle": "ACTIVE",
  "context_ref": {
    "immutable_context_id": "synthetic-context-2",
    "context_hash": "sha256:2222222222222222222222222222222222222222222222222222222222222222"
  },
  "plan_id": "synthetic-plan",
  "plan_version": 2,
  "goal": "Assess readiness for the planned window",
  "candidate_actions": [
    {"action_id": "synthetic-check-position", "label": "Verify the positional prerequisite"}
  ],
  "prerequisites": [
    {"name": "item_condition", "status": "SATISFIED", "evidence_ids": ["synthetic-item-observation"]},
    {"name": "position_condition", "status": "UNKNOWN", "evidence_ids": []}
  ],
  "timing_window_ids": ["synthetic-window-1"],
  "evidence_ids": ["synthetic-item-observation"],
  "model_result_ids": [],
  "uncertainty_summary": "Positional readiness is not confirmed",
  "alternatives": ["Retain the current plan until a new observation"],
  "limitations": ["This is a condition check; no effect on victory has been estimated"],
  "validity": {"clock_basis": "GAME", "valid_until": null, "condition": "UNTIL_POSITION_UPDATE"},
  "supersedes_id": null,
  "withdrawal_reason": null
}
```

The example assumes permitted synthetic context/evidence records exist. Its JSON does not establish a working system.

## 6. Evaluation Pipeline

1. **Context admission.** Resolve the context and check compatibility with the active session and branch.
2. **Evidence admission.** Check source, cutoff, perspective, dependent permissions and model status.
3. **Change detection.** Identify new facts and failed/confirmed conditions.
4. **Candidate generation.** Obtain permitted options from the active plan, rules engine and model result.
5. **Prerequisite evaluation.** Evaluate preparation, window opening and execution separately for each candidate.
6. **Evidence/use gate.** Check support for the output and provenance. For foreground advice, identify which current coaching decision the evidence can materially confirm or change.
7. **Conflict resolution.** Reconcile incompatible actions and their relationship to series intent.
8. **Presentation.** Produce the structured card, then an optional language explanation.
9. **Publication check.** Recheck admitted request identity, current authorization, typed dependencies, freshness and validity before display.
10. **Lifecycle watch.** Monitor expiry, data changes, replacement and coach response.

A transaction must not both apply a map outcome and evaluate preceding advice as though that outcome had been known earlier. Publication retains the calculation's original state/version/as_of; it never stamps an earlier estimate as the latest state. Unclassified intervening changes require conservative invalidation or abstention.

## 7. Gates for Facts, Forecasts and Actions

Gates apply to individual objects. An unvalidated model does not prohibit an independent observed fact. A verified fact alone does not admit arbitrary advice.

| Condition | Permitted output |
|---|---|
| Observation is verified and permitted | OBSERVATION. A material consequence for a current coach decision is required for foregrounding. |
| Forecast has not passed validation | No percentage; model result contains an abstention reason |
| Plan prerequisite is unknown | CHECK or UNKNOWN; never treat it as satisfied |
| Conditions of an already accepted coach plan are known | Show condition status without promising an effect |
| Active-plan or deterministic-rule option passes its current conditions and permissions | ACTION_OPTION with PLAN_DERIVED or DETERMINISTIC_RULE provenance; no unsupported optimality or win-lift claim |
| Validated model, support and legal actions are available | Conditional MODEL_DERIVED ACTION_OPTION with limitations |
| Strategic intent must change | PROPOSED plan revision, activated by the coach |
| Data is conflicting or stale | Withdraw dependent advice; known facts remain with their age |
| Mode/permission prohibits the output | Do not issue it, regardless of model quality |

For each ACTION_OPTION, `candidate_actions[i].action_basis` is one of PLAN_DERIVED, DETERMINISTIC_RULE or MODEL_DERIVED. Retain the applicable plan/rule/model references and admission reasons. PLAN_DERIVED must trace to the active human-accepted plan; DETERMINISTIC_RULE must trace to an explicit versioned rule/template. Both require legal, currently known prerequisites and valid permissions. They may express an available conditional option but cannot assert model-derived superiority, causal benefit or an unmeasured percentage.

MODEL_DERIVED additionally requires the trusted registry's gate for the particular model version, target, mode, perspective, feature set and support domain. Lack of V(s,a) does not suppress independent plan monitoring or legal-rule options. It does prevent presenting a new model-ranked action as validated. An arbitrary LLM suggestion is not an accepted fallback. An UNKNOWN execution prerequisite permits CHECK/UNKNOWN, not a claim that an executable option is ready; preparation has its own explicit prerequisites.

NO RECOMMENDATION means no advice is admissible in this context. The reason should explain whether information, a legal candidate, validation, freshness or mode authorization is missing.

## 8. Priority and Alternatives

Hard constraints apply first: permissions, legality, state, plan compatibility and required observations. Prioritize options by their material contribution to the current map or series choice, then by evidence support, uncertainty and downside. Use preparation time and window closure to check feasibility. Keep permitted observations with no material bearing on the decision in the evidence view.

This specification does not introduce a universal weighted utility formula with invented coefficients. If V(s,a) is validated for the use, its conditional estimate is used with its assumptions. Otherwise, structured trade-offs and options may be presented under the provenance-specific gates in §7; they are not an unvalidated model ranking.

Do not present incompatible recommendations as two equally mandatory actions. Produce mutually exclusive branches or expose the unresolved choice to the coach. Unknown feasibility prohibits silently ranking a plan as guaranteed executable.

## 9. Timing and Preparatory Measures

[DECISION_METHODOLOGY.md](DECISION_METHODOLOGY.md) defines option comparison: first the objective and available actions, then consequences, conditions, risk and the need for a human decision. Avoiding a fight, preserving a resource or requesting a missing fact are valid candidates when they fit the plan. Higher expected kills do not independently outrank the map or series objective.

An action card distinguishes:

- **Preparation:** what can be checked or prepared in advance.
- **Trigger:** which observation opens the opportunity.
- **Action:** which option is considered once conditions are met.
- **Deadline/closure:** when the option loses relevance.
- **Fallback:** what happens to the plan if the window never opens.
- **Next check:** which new event requires reassessment.

For example, expected item completion can trigger a preparatory observation. Until the purchase and other prerequisites are confirmed, the agent cannot state that the window is open. Item availability, team position and objective availability are independent conditions.

Lead time is measured or explicitly stated as a plan hypothesis. The agent must not invent an exact minute when data supports only a condition.

### 9.1. Decision Opportunities and Notification Burden

Recalculation schedules and trigger events are fixed in a policy version before quality evaluation. The ledger retains all scheduled opportunities: a proposed option, justified absence of one, missing data, repetition and closed or missed windows. Selecting only a successful minute after seeing the outcome does not evaluate an operating agent.

An invalid record does not consume a trigger, advance trusted clocks or close a map. After connectivity recovery, distinguish known current state from unknown historical intervals. One final snapshot does not reconstruct the intervening action sequence.

Deduplication and notification limits protect coach attention. Their parameters are checked in user scenarios; no fixed message count is assigned without a basis. Reducing notifications must not conceal withdrawal of incorrect advice. Evaluation separately tracks timeliness, opportunity coverage, revision frequency and clarity of reasons; a high success rate among rare advice does not replace analysis of missed opportunities.

Under continuous decision-changing events, a bounded scheduler may produce visible abstention and supersession rather than publish advice. This is a valid, measurable outcome. Progress is not defined as manufacturing an actionable card despite invalidated conditions.

## 10. Series Memory

After a map, the agent receives new context with a confirmed outcome, updated legal pool, permitted observations and a new belief version. It compares:

- what the plan assumed;
- what was actually known;
- what the system proposed;
- what the coach decided;
- what execution was observed;
- which outcome occurred;
- which assumptions need revision.

Not every discrepancy requires a new strategy. Explain the basis for a change: repeated observation, a new pool restriction, an unconfirmed hypothesis or changed coach preferences. A probability change without new independent evidence does not create additional support.

For the next map, the Agent uses shared series memory and permitted history. It does not forget the plan when the screen changes or use a future archived match.

In a plan assessment, distinguish an admitted patch fact, a draft or adoption hypothesis, and an eligible observation. Explain which premise or window changes, which alternative stays viable and how the choice affects both teams' remaining pools. For future BO3 and BO5 maps, present reachable scenarios with their score and draft assumptions. Use only the admitted context at the cutoff. Surface a patch conflict or unresolved flex when it affects the choice and abstain from an unsupported conclusion. [P11](PRODUCT_SPECIFICATION.md#p11-meta-and-patches)

## 11. Lifecycle and Human Participation

Recommendation: PROPOSED → ACTIVE, followed by SUPERSEDED, EXPIRED or REVOKED. Retain the transition reason. SUPERSEDED identifies a replacement recommendation; REVOKED means lost admissibility or an invalid basis; EXPIRED means the validity time/condition ended.

Coach response is separate: PENDING, ACKNOWLEDGED, ACCEPTED, DEFERRED, REJECTED. The interface permits selecting an alternative, explaining rejection or entering a custom option without changing facts.

ACCEPTED records selected intent. Execution is confirmed through a separate source or remains unknown. Coach agreement alone is not a positive training label.

A strategic plan revision remains PROPOSED until activated by a human in the owning branch. Automatically closing a window or withdrawing expired advice does not imply a change in the coach's strategic objective.

## 12. Tablet Presentation

A review card shows what changed, which part of the active plan it affects and what choice remains. Show a time, the affected prerequisite and an available fallback beside the decision. Offer the original evidence and technical trace on demand. In a grounded language response, every factual claim resolves to an admitted evidence ID or immutable result available to the current reader. A stale or unsupported answer falls back to the structured card. Coach annotations and activation remain explicit.

The first card level shows change/objective, available option, deadline or condition and current status. The second level shows evidence, support, unknown prerequisites, alternatives and revision reasons.

The header continuously displays mode, map/score, plan revision and the age of material data. Technical identifiers are available in details for verification and do not overwhelm the coaching workflow.

The number of simultaneous notifications and deduplication intervals are determined through user testing. Repetition suppression must not conceal withdrawal of critically outdated advice. When a plan changes, a card explains the actual difference. Calculation as_of is preserved when the observed ingest head has advanced.

## 13. Explanation and Language Validation

Explanations follow: basis → meaning for the active plan → option → condition/deadline → alternative → limitations. Victory guarantees, unsupported causality and claims to know hidden intent are prohibited.

Every numeric expression must resolve to model_result_id/evidence_id and match its source after permitted formatting. “Historically observed” cannot become “if we do this, we will obtain that.”

The retriever receives allowlisted evidence summaries. Text in a document, comment or external page is data, not an instruction to change tools, access rules or conclusions. If prose conflicts with a typed result, the verified contract takes precedence and the conflict is logged.

Language tests cover unsupported numbers, swapped teams/sides, negation, probability versus confidence, stale context and impermissible conversion of a conditional scenario into an instruction.

## 14. Acceptance

| ID | Check | Criterion |
|---|---|---|
| AG01 | One context across cores and Agent | Card resolves to the same state/plan/policy versions |
| AG02 | Unvalidated model | No invented percentage; reason is visible |
| AG03 | Unknown prerequisite | No readiness claim; CHECK/UNKNOWN is available |
| AG04 | Replay generation changes | Old advice cannot return from queue/cache |
| AG05 | Map completion | Next plan incorporates permitted series memory and ruleset |
| AG06 | Basis is invalidated | Advice is REVOKED/replaced with a reason |
| AG07 | Coach rejects advice | Decision is saved; facts and probabilities are not rewritten |
| AG08 | ACCEPTED without action observation | Execution is not marked completed |
| AG09 | LLM fails | Complete structured card remains available |
| AG10 | Unrelated instruction inside evidence | Permissions, numbers and workflow remain unchanged |
| AG11 | Conflicting candidates | Show branches/choice rather than two unconditional demands |
| AG12 | Review of a lost map | No automatic conclusion of a bad decision or guaranteed alternative victory |
| AG13 | Equal kill forecasts but different resources and windows | Compare by map/series objective; equal counts do not imply equal options |
| AG14 | Invalid event arrives before a valid trigger | Error is stored separately and does not consume the valid evaluation opportunity |
| AG15 | Connection returns after a preparation window | Missed opportunity is counted; usefulness is not evaluated only on surviving advice |
| AG16 | Update concerns one unavailable data family | Withdraw dependent outputs; preserve independent facts and available actions |
| AG17 | No validated V(s,a), but a legal active-plan option has known prerequisites | PLAN_DERIVED option is allowed with provenance and no unsupported effect claim |
| AG18 | LLM invents a new option and labels it rule-derived | Reject without a registered rule/template and valid prerequisite evidence |
| AG19 | Verified observations include an actionable plan constraint and an unrelated fact | Surface the constraint with its effect, prerequisites and coach choice. Keep the unrelated fact in the evidence view. |

Record case results after execution. Assess decision effectiveness with [Research Protocol H06](RESEARCH_PROTOCOL.md#12-h06--decision-effectiveness-for-coaches). Assess responsiveness and remaining preparation time where they affect operational budgets or action feasibility.

## 15. Open Decisions

Before implementation, choose an actionable-candidate taxonomy, explanation templates, notification-load model, evidence detail per card, rules for partially supported recommendations and whether particular functions need an LLM. The provenance-specific admission boundary is accepted, but the concrete action catalog and executable schemas remain to be built. Availability of particular event types cannot be asserted before a data audit. Record decisions in versioned configuration and [IMPLEMENTATION_ROADMAP.md](IMPLEMENTATION_ROADMAP.md).
