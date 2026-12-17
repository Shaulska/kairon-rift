# System Architecture — One Adaptive Decision Loop

**Kairon Rift — Competitive Strategy Intelligence** · v0.6 · 2026-12-17

**Status:** **Core adaptive loop implemented & verified** across Stages 1–7, Phase A/B, and consolidation `PR 0`–`PR 5` on one unified React/TypeScript (`Visual System v1.1`), FastAPI, and PostgreSQL engine (Manual BO3/BO5 & synthetic series, Dual Staff/Player-Safe Briefs, Draft Forge & Tier-1 KB, 3-cohort Scouting, `MacroExtractor` Plan Monitor with `PA37` redaction, Claim-Verified Strategic Agent, `OpsRunner`, and opt-in `SHARED_STAFF` / `ACCOUNTS_OIDC_EMAIL` / `HOSTED_TEAM` access modes).

**Explicitly gated / unadmitted boundaries:** `MODEL_NOT_ADMITTED` (`M01`/`M04`/`M08` `estimate: null`), `SCRIM_FEED_NOT_PROVISIONED`, `COORDINATE_FEED_NOT_PROVISIONED`, `human_coach_validation: NOT_RUN`, and `PENDING_CROSS_OS_MATRIX` remain strictly enforced. See [PROJECT_STATE.md](PROJECT_STATE.md) and [DEPLOY.md](DEPLOY.md) for verified implementation boundaries.

Related documents: [PRODUCT_VISION.md](PRODUCT_VISION.md), [PRODUCT_SPECIFICATION.md](PRODUCT_SPECIFICATION.md), [DATA_ARCHITECTURE.md](DATA_ARCHITECTURE.md), [MATHEMATICAL_CORE.md](MATHEMATICAL_CORE.md), [LIVE_CORE.md](LIVE_CORE.md), [STRATEGIC_AGENT.md](STRATEGIC_AGENT.md), [API_CONTRACTS.md](API_CONTRACTS.md).

## 1. Architectural Goal

The coach works with one series and an evolving plan. Selecting an opponent creates shared context; the draft, current-map observations, completed maps, new estimates and coach decisions refine it. The next recommendation must use a current, internally consistent version of that context.

PRE_MATCH, DRAFT_SIMULATION, REPLAY and BETWEEN_GAMES are states of one workflow. Where permitted, the same mechanism operates in SCRIM, DELAYED_ANALYSIS and AUTHORIZED_LIVE. Different sources and permissions do not create disconnected products.

Conceptual unity does not require one enormous class, unrestricted access to every table or a network of calls without ownership. Module boundaries support reproducibility, testing and replacement of implementations. User value comes from their coordinated operation.

## 2. Information and Decision Loop

```mermaid
flowchart TD
  A["New observations"] --> B["Series and map context"]
  B --> C["Mathematical estimates"]
  C --> D["Agent and recommendation gates"]
  D --> E["Coach decision"]
  E --> F["Plan revision"]
  F --> C
  F --> G["Conditions and action windows"]
  B --> G
  G --> D
  B --> H["Completed-map review"]
  H --> B
```

Arrows represent versioned information, not automatic execution of a game action. Players change the external match; Oracle receives verified observations and presents options to the coach.

Every cycle distinguishes observation, estimate, proposal, human decision, confirmed execution, outcome and the conclusion for the next step. These records have different sources and cannot replace one another.

## 3. Three Horizons of One Plan

The methodological contract for objectives and option comparison is in [DECISION_METHODOLOGY.md](DECISION_METHODOLOGY.md). Every component distinguishes state reconstruction, event prediction, option comparison and evidence of an action's effect. Passing a result between services must not change its epistemic category.

| Horizon | Contents | Revision triggers |
|---|---|---|
| Series | Objective, expected opponent ranges, available pools, coach constraints, alternative strategies for later maps | Map completion, new rules/side, confirmed roster, changed opponent assessment |
| Map | Draft, win conditions, priority allocation, power conditions, primary and alternative plans | Draft action, resource change, confirmation or failure of an assumption |
| Action window | What to assess or prepare now, preparation time, opening/closing condition, fallback | Purchase, level, objective, observed position, delayed/missing information, coach response |

Tactical advice references the active map-plan revision and series intent. A conflict does not silently become a new strategy: the agent explains the conflict and proposes a revision. A temporarily unreachable window may close without changing long-term intent.

## 4. Shared State: What Is Linked

The logical Series Context references the following objects rather than copying all history:

| Object | Purpose | Source of change |
|---|---|---|
| Series identity and ruleset | Teams, format, score, map number, legal transitions, champion availability | Rules engine and confirmed events |
| Historical context | History before cutoff, patch, roster, team strength, historical pools and patterns | Permitted point-in-time sources |
| Opponent belief | Current hypotheses about draft ranges, style and execution | Mathematical Core using history and revealed series events |
| Current map state | Observed state, field quality and visibility perspective | Live Core |
| Plan lineage | Active plan, proposed changes, parent versions and coach constraints | Plan service after a coach decision |
| Evidence graph | Links between facts, computations, model versions and sources | Data Core and the computing component |
| Prediction ledger | What was actually predicted in a particular context | Result-publication service |
| Decision ledger | What was proposed, what the coach decided and what was later observed | Agent, coach workspace and confirmed events |

Shared context means a consistent version of references. It does not mean complete observability of the game. Missing or inadmissible data retain missingness reasons and inference boundaries.

## 5. Owners and Write Boundaries

### Browser, service and research host

| Location | Responsibility | State and performance boundary |
|---|---|---|
| Coach or analyst browser | Render the permitted plan, issue explicit commands, open evidence by time and reconnect to a series. | Receives the authorized projection and server revision. Access keys, source archives and training dependencies stay on the server or research host. |
| Club server or private hosting | Authenticate staff, isolate team workspaces, commit commands in PostgreSQL, serve precomputed scouting and admitted inference. | Run the same service for both hosting options. Concurrent writes carry their original version and idempotency key. |
| Research host, initially the owner's Mac | Read compressed archives, reconstruct permitted prefixes, train and calibrate models, retain the restricted artifacts. | Transfer only artifacts admitted for the destination, purpose and time period. Research jobs can finish while coaches continue working. |

A pick changes the legal pool and dependent comparisons. An incoming observation can change a condition of the active plan. The request handler returns the committed state and a pending status when further computation is needed. Before publishing a completed result, the server rechecks context version, perspective and permissions. A reopened browser retrieves current state and its own permitted history. The club-hosted option keeps sensitive scrim data within its authorized boundary. [Deployment decision](ENGINEERING_DECISIONS.md#adr-011)

| Component | Writes | Reads | Does not substitute for |
|---|---|---|---|
| Data Core | Canonical data, provenance, policies, manifests | Permitted sources | Game outcomes or coach intent |
| Live Core | States and replay generations, quality, event order | Canonical events and ruleset | Unknown positions or intentions |
| Mathematical Core | ModelResult, hypothesis/belief updates, uncertainty | Frozen DecisionContext and admissible features | Causal evidence without a study |
| Strategic Agent | Structured proposals, explanations, evidence links | Results, active plan, constraints, conditions | Model numbers or policy verdicts |
| Plan service | Plan revisions and activation | Agent proposals and coach decisions | Observed facts |
| Review service | Comparison of expectations, decisions and outcomes | Immutable ledgers and an already available outcome | Historical predictions |
| Coach workspace | Explicit user commands and annotations | Permitted representation of shared context | Server-side legality and authorization |

An orchestrator connects these operations. An initial implementation may use a modular backend with a transactional operational store and a computation queue inside one deployable system. Microservices are not required; introducing them should address an observed load or ownership problem.

### Meta and patch evidence in the decision loop

Extend the existing catalog and admitted Data Core inputs. A versioned preprocessing path produces validated semantic changes and reproducible draft cohorts. The coach workspace uses these in Meta and Patches, draft comparison and plan assessment with the same competitive patch, rules and cutoff. Live Core surfaces their effect on eligible plan conditions. The Agent explains the decision and the Mathematical Core supplies numerical estimates only when admitted. The existing FastAPI, PostgreSQL and React application remains the implementation path for the first slices.

Resolve draft and series state in the existing transactional boundaries. Hypothetical BO3 and BO5 paths keep isolated assumptions, scores and pools. Match confirmation updates actual history and eligibility before evaluating the next plan revision. A new data version can trigger reassessment and a proposed revision. Coach activation governs strategic intent. [P11](PRODUCT_SPECIFICATION.md#p11-meta-and-patches) · [Data architecture](DATA_ARCHITECTURE.md)

## 6. Versions and Atomicity

DecisionContext from [API_CONTRACTS.md](API_CONTRACTS.md) is the unit of a consistent request. It links workspace_id, stable branch_id, nullable replay_session_id, series_context_version, state_id/state_version, generation_id, snapshot_hash, plan_version, opponent_belief_version, model and feature versions, perspective, cutoff and policy.

A branch is a durable scenario identity inside a workspace. Rewind/reset creates a new execution generation inside that branch; it does not create a new strategic branch. A replay session is an execution instance and may be absent outside replay. Active-plan ownership and transactional writes are scoped to the branch; an alternative branch does not change the main branch's active plan.

Updates have two stages:

1. Accept and validate an event; obtain a new admissible observed state/context.
2. Run dependent computations on a frozen admitted calculation context and publish only admissible results.

A card must not combine a probability from an old state with text from a new plan. Every card carries its complete correlation metadata. In v1 the response must exactly match its active admitted request; a result is never reassigned to another context merely because it looks similar.

The latest observed ingest head and the admitted calculation context are distinct. A scheduler coalesces pending triggers and limits work. Explicit typed dependencies determine whether an intervening change invalidates a calculation or recommendation; an unclassified change is treated conservatively. Publication preserves the original state/version/as_of and rechecks current authorization, freshness, dependencies and prerequisites. Rewind, reset, branch/perspective/policy changes and relevant plan changes supersede incompatible jobs. A late response cannot become current advice by changing its label.

Progress under continuous ingest means bounded queues, cancellation or supersession, visible abstention when necessary and completion records. It does not promise a published action when decision-changing events continue without a stable admissible opportunity. Scheduling parameters and dependency test vectors must be implemented and tested; this document is not evidence of runtime behavior.

A plan-activation transaction checks expected_plan_version and the originating context_hash. Concurrent editing returns a conflict and a request to reload state. An accepted plan creates a new revision; the original remains available for comparison.

## 7. Automatic and Human-Controlled Updates

| Change | Behavior |
|---|---|
| New observation | Automatically update available state and quality |
| New admissible state | Recompute related estimates and conditions within budget |
| Changed prerequisites | Open, close or invalidate a window |
| Outdated recommendation | Automatically revoke, expire or supersede it with a reason |
| New opponent information | Bounded, versioned update of a contextual hypothesis |
| Revision of strategic intent | New PROPOSED plan revision; activated by the coach |
| Changed coach constraints | Recorded human-authored change with legality checks |
| Newly trained model | Separate research procedure and promotion; never a side effect of a game |

The system continuously adapts its assessment while strategy remains a human decision. Rejecting advice does not change a mathematical probability or an observation.

## 8. Series Memory and Between-Map Transition

After confirmed map completion:

1. Store the outcome separately from published predictions and decisions.
2. Update score, champion history and availability under the ruleset.
3. Create a review identifying information available at each moment.
4. Add confirmed observations to series memory and update opponent hypotheses.
5. Compare preserved and failed assumptions of the series plan.
6. Propose next-map plans with change reasons and the alternative of retaining current intent.
7. After the coach decides, activate the new revision and prepare the next draft and initial context.

One map is limited evidence. A win does not prove every decision was correct; a loss does not prove the reverse. Series history supplements historical priors, and update strength and stability are evaluated under [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md).

Globally trained parameters are not automatically retrained after each map. Belief updates, ratings updated by a defined procedure and local-state updates are separate operations with their own versions and audit records.

## 9. End-to-End Example Without Invented Forecasts

The following is a design scenario, not analysis of a real match.

**Before the series.** History supports a hypothesis about the opponent's preferred direction of early pressure. The coach saves plan A and alternative B with switching conditions.

**Map 1 draft.** An observed opponent choice changes the range of possible completions. Mathematical Core recalculates options; the Agent connects them to the plan; the coach selects a branch.

**Map 1.** Replay reveals an observation inconsistent with an assumption. The window becomes INVALIDATED, related advice is withdrawn and a priority revision is proposed. An unknown position remains unknown.

**After map 1.** Confirmed facts enter series memory. The reason for a hypothesis update is shown separately from the map outcome. The rules engine accounts for pick history.

**Map 2.** The new plan uses historical data and specific observations from map 1. An item prerequisite is met, while a positional prerequisite remains unconfirmed. The interface shows partial readiness and the next observation needed to assess the action.

**After the series.** Saved plans, proposals, decisions and observed outcomes are compared. A research conclusion about strategy quality remains a separate procedure.

## 10. Timing as an Operational Mechanism

For each action, the system must explain four times: when preparation should start, when the opportunity opens, when it ceases to be relevant and when to recheck conditions. These values need not all be numeric; verifiable conditions are acceptable.

An item purchase confirms only that particular prerequisite. It does not prove position, resources, information or team-wide readiness. Show the source of each prerequisite and uncertainty in its timing separately.

An event forecast, a preparatory action and a recommendation to execute are distinct objects. A possible future objective may create a preparation window, but an action is admitted only after checking prerequisites, mode permissions and evidence.

## 11. Feedback Without Self-Reinforcing Errors

Invalid cycles include treating a displayed recommendation as a new fact, interpreting coach agreement as evidence of effectiveness, adding the system's own prediction to history as an observed outcome or increasing confidence because one source was repeated.

The evidence graph distinguishes primary sources from derived representations. One episode displayed in multiple metrics does not become multiple independent confirmations. Each update records new_evidence_ids, origin, prior_version and an assumption.

A proposal may be accepted but not executed, partially executed, executed differently or unobservable. Preserve these states separately. Learning from coach feedback requires a dedicated protocol and does not start automatically.

## 12. Failures and Coordinated Degradation

A missing field disables dependent estimates without removing known facts or draft legality. LLM unavailability preserves a template explanation of the structured result. An insufficiently validated win model preserves descriptive scouting and comparison of legal scenarios.

Plan-derived and deterministic-rule options may remain available when their typed current prerequisites, authorization and evidence are satisfied. They retain their provenance and make no unsupported optimality or win-lift claim. A new model-ranked action remains subject to its model admission gate. See [STRATEGIC_AGENT.md](STRATEGIC_AGENT.md).

These are capability reductions within one mechanism. Every state preserves series context, plan revision, provenance and reasons for unavailable conclusions. The UI must not create an independent fallback probability or conceal changed data quality.

Late corrections, rewind and perspective changes create a new permitted context. Old jobs are cancelled or rejected at publication. Historical ledgers remain immutable.

## 13. Architectural Acceptance

| ID | Scenario to test | Expected result |
|---|---|---|
| SA01 | Complete map 1 and open the map 2 draft | New context contains only permitted history and the correct Fearless pool |
| SA02 | Change data after inference starts | Incompatible old response does not appear in an active card |
| SA03 | Break a prerequisite | Window and related advice change state with one consistent reason |
| SA04 | Reject a proposed plan revision | Active revision is preserved; observations do not roll back |
| SA05 | Accept a new revision | Active plan and context change atomically; old plan is retained |
| SA06 | Disable the LLM | Evidence, reasons, alternatives and template text remain available |
| SA07 | Replay the same prefix again | Canonical data and features agree; instance IDs may differ |
| SA08 | Change perspective | Cache and features are rebuilt with availability checks; hidden information is not carried over |
| SA09 | Compare decision and outcome | Review does not rewrite the prediction ledger or claim an alternative was a proven win |
| SA10 | Repeat one evidence item in several views | Support does not increase as though these were independent events |
| SA11 | Rewind within a scenario and fork an alternative | Rewind changes generation; a fork changes branch identity and isolates active-plan ownership |
| SA12 | Continuous ingest while a calculation is slow | Bounded work, explicit supersession/abstention and preserved calculation as_of; no relabeling of an old result |

This is a test plan, not a passing-test report. Links to LC01–LC12, research and release readiness are specified by [LIVE_CORE.md](LIVE_CORE.md), [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md) and [HACKATHON_SCOPE.md](HACKATHON_SCOPE.md).

## 14. Accepted Decisions and Open Parameters

Accepted: shared context, distinct write owners, three plan horizons, human activation of strategic revisions, immutable ledgers, a shared correlation envelope and limited interpretation of feedback. The v0.4 decisions additionally establish stable workspace/branch identity, an execution generation separate from branch identity, frozen calculation contexts distinct from ingest heads, explicit draft/job commands and provenance-specific admission for plan/rule-derived options.

Open until implementation/audit: physical transaction schema, concurrency budget, checkpoint frequency, opponent-belief update model, the detailed typed-dependency registry and scheduling limits, actual telemetry source and the selected permitted ruleset. These do not prevent describing the architecture but must be resolved before the relevant release. Proposed algorithms and test vectors are not verified implementation artifacts.
