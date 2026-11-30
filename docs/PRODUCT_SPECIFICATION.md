# Product Specification

**Rift Oracle — Competitive Strategy Intelligence** · v0.3 · 2026-11-30

**Status:** product design specification. No criterion below is marked completed; the application, data, models and user effect were not evaluated during this documentation stage. P01–P10 identifiers are retained from v0.1. The former MVP acceptance column is replaced by product criteria and related readiness scenarios: all ten modules belong to the broad concept, while implementation status is tracked separately.

Related documents: [PRODUCT_VISION.md](PRODUCT_VISION.md), [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md), [API_CONTRACTS.md](API_CONTRACTS.md), [STRATEGIC_AGENT.md](STRATEGIC_AGENT.md), [LIVE_CORE.md](LIVE_CORE.md), [MATHEMATICAL_CORE.md](MATHEMATICAL_CORE.md), [FEARLESS_RULES.md](FEARLESS_RULES.md), [HACKATHON_SCOPE.md](HACKATHON_SCOPE.md).

## 1. Product contract

The coach must be able to form a series plan, explain its evidence, compare admissible alternatives, observe changing conditions during a map and transfer confirmed observations into the next plan revision. Every screen uses a shared admitted context version; cross-screen changes retain provenance and require no manual copying of numbers.

Timing accompanies every proposal whose feasibility depends on time: prerequisites, preparation, opportunity opening/closure, validity and next check. An action proposal connects an observation to an available choice; event probability alone is not an action justification. A separate information card can be OBSERVATION, and a request to confirm a prerequisite can be CHECK.

State, forecasts, conditions and proposal validity update automatically. Strategic intent changes through a controlled revision activated by the coach. Accepting advice neither changes facts nor marks an action executed.

## 2. Users and action permissions

| Product role | Main actions | Responsibility boundary |
|---|---|---|
| Coach / plan editor | Activates plans, accepts/rejects recommendations, defines constraints and alternatives | Final decision on team intent |
| Analyst / analysis editor | Checks evidence, prepares options, adds annotations, proposes revisions | Observation, hypothesis and personal note remain distinguishable |
| Viewer | Reads the available plan, outputs and history | Cannot change the shared active version |
| Public demo visitor | Follows an authorized demonstration scenario | Published materials and isolated simulations only |

These are proposed interface roles; server policy defines actual access. Plan-editing permission does not allow fact-source changes, another perspective or an unavailable mode. One user may combine roles.

Public demonstration access does not modify saved team plans. If visitors may edit a draft, their actions belong to a separate temporary branch. Mode and branch isolation are visible.

## 3. Shared context and working objects

### 3.1. Context on every screen

A persistent context bar shows team/opponent, map number, series score, selected ruleset, patch, mode, perspective, available-data time and active-plan version. Data availability/freshness is displayed separately from model-estimate quality.

[API_CONTRACTS.md](API_CONTRACTS.md) defines the technical contract. The product uses these field groups without incompatible local names:

| Group | DecisionContext fields | User or behavioral significance |
|---|---|---|
| Series and rules | series_id, series_context_id, series_context_version, map_id, game_no, ruleset_id, patch_id, mode | Output concerns a particular map, pool and ruleset |
| State and generation | state_id, state_version, generation_id, snapshot_hash | Old asynchronous responses cannot replace results after seek or branch change |
| Temporal availability | as_of, cursor_game_ms, history_cutoff, availability_basis | Information known at evaluation time is identifiable |
| Perspective | perspective, visibility_scope | Observations are limited to the chosen side or explicit observer view |
| Plan and knowledge | plan_id, plan_version, opponent_belief_version, feature_set_version, model_bundle_version, dataset_version | Explains why the same game minute can produce different outputs |
| Policy and schema | policy_id, policy_version, schema_version | Rights and format are checked together with content |

Every card need not display every field. A compact bar shows mode, time, plan and quality; an expandable panel exposes reproducible context. Request and result share the complete version or a hash resolving to an immutable context. Matching only map_id and minute is insufficient.

### 3.2. Workspace objects

- **Series workspace:** teams, ruleset, rosters, map history, available pool, initial cutoff and admitted knowledge versions.
- **Draft branch:** action sequence and hypothetical continuations, distinct from confirmed historical draft.
- **Strategy plan:** series/map objective, win conditions, coach constraints, timing windows, alternatives and evidence.
- **Plan revision:** immutable intent version with author, time, parent version, reason and changes.
- **Recommendation:** concrete proposal associated with context, evidence, plan and applicability time.
- **Decision record:** proposal, coach response and separately observed execution.
- **Evidence record:** verifiable basis with provenance, sample, availability and publication restrictions.

Manual notes may refine intent and hypotheses. They do not replace the event log or automatically verified statistical results. Unknown roster, patch or role requires explicit uncertainty; a team name is not a stable identifier.

### 3.3. Three horizons of one plan

| Horizon | Main content | Relationship |
|---|---|---|
| Series | Objective, opponent ranges, available champions, later-map strategies | Constrains the current map and updates after confirmed completion |
| Map | Draft, win conditions, relative priorities, main plan and alternatives | Translates series intent into execution conditions |
| Action window | What to prepare/check now, lead time, opening/closure and fallback | References the active map plan and series intent |

A temporarily closed window need not change long-term strategy. If a proposed action conflicts with active intent, the system explains the conflict and proposes a revision. The horizons share lineage; three unrelated text fields do not satisfy this requirement.

## 4. End-to-end user journeys

### J01. Series preparation

1. The coach opens Match Preparation Center and chooses the team; Cloud9 is the competition-case default. They specify opponent, format, patch, ruleset and historical cutoff.
2. The workspace shows match, roster and field availability. Missing data is listed before dependent conclusions appear.
3. In Opponent Intelligence, the analyst identifies a tendency, opens its sample and checks the denominator: which matches or eligible opportunities are counted.
4. The coach compares the tendency with the team's capabilities. Moving to Draft Workspace preserves context and evidence.
5. After comparing legal alternatives, the coach saves and activates a plan with execution conditions and a fallback. The series plan contains hypotheses about later maps, not future facts.

**Completion:** a reproducible active plan exists with evidence, open assumptions and the next check. Merely opening a dashboard does not complete preparation.

### J02. Changing a draft decision

1. The user adds a manual pick/ban in an isolated branch. The server validates it against rules and series-pool versions.
2. Legal alternatives, uncertain roles, composition estimates and consequences for later maps update.
3. The coach compares branches on the same starting context. Differences in history, models or rules are not presented as the isolated effect of one pick.
4. If the action violates active-plan conditions, the system identifies the changed prerequisite and proposes a revision. The coach activates it or retains the original intent with an explicit limitation.

**Completion:** the chosen branch and intent are saved; previously considered options remain comparable and confirmed historical draft is not overwritten.

### J03. Adaptation during a map

Illustrative scenario, not a claim about a real game: the plan requires objective preparation with sufficient resources, control of relevant space and preparation time. A replay observation invalidates one prerequisite.

1. Live Core updates state and the monitored condition. The old window closes or becomes unknown for the corresponding reason.
2. Mathematical Core updates admissible estimates on the same context. The Agent checks whether action remains possible given lead time.
3. The card explains what changed, which plan component is affected, which actions remain feasible and when another check is needed.
4. The coach may accept, defer or reject the proposal. A strategic-intent change separately requires activation of the proposed plan revision.
5. Later events establish observed execution. If the window expires beforehand, the proposal ceases to be active regardless of the earlier coach response.

**Completion:** a connected context → proposal → decision → observation record is preserved, and the user need not manually connect a state graph with plan text.

### J04. Moving to the next map

1. The source confirms completion and outcome. Before confirmation, score and series pool are not updated as final facts.
2. Review shows original forecasts and decisions as-known-then. Match outcome is separate from decision-quality assessment.
3. Pick history is applied to the next map under the ruleset. Observations add evidence and refine opponent beliefs with small-sample uncertainty; the global model retains its version.
4. A proposed revision explains changes in pool, opponent hypotheses, execution conditions and series plan.
5. The coach reviews the diff, retains an alternative and activates next-map intent. Draft Workspace uses the updated pool and context.

**Completion:** the previous map influences the next plan, that influence is explainable and future maps are excluded. This is the central product-continuity criterion.

### J05. Reviewing corrected history

A late event correction may change reconstruction. The user chooses between the original as-known-then view and corrected reconstruction. Previously published forecasts remain immutable. The interface explains the corrected observation and how replay would differ; the recomputed result does not replace the coach's historical decision.

### J06. Working with insufficient data

If data is insufficient for a forecast, the interface shows available description, reasons for the missing estimate and manual planning. An unknown critical action prerequisite prevents activation of the recommendation. The coach can add a note or assumption, which remains a human hypothesis. Server policy determines mode availability; changing tabs cannot expand permissions.

## 5. Functional modules P01–P10

| ID | Module | Input → output | Verifiable product criterion |
|---|---|---|---|
| P01 | Match Preparation | Teams, patch, series, cutoff → coherent workspace | Plan saved/reopened with original context, usable on tablet |
| P02 | Opponent Intelligence | Admissible history → tendencies, form, style and uncertainty | Filters, valid sample, sources, unknowns and self-scouting |
| P03 | Draft Workspace | Rules/actions → legal branches and comparisons | Undo/redo, lock, server validation, roles retained as hypotheses |
| P04 | Fearless Series Planner | Score, pick history, ruleset → pool and series options | Game 3/4/5 in eligible formats; explained restrictions |
| P05 | Strategy Plan | Context/estimates → intent, conditions, windows and alternatives | Evidence connected to plan; coach controls revisions |
| P06 | Macro Intelligence | Available events → patterns and verifiable decision context | Verified pattern connected to draft/execution; explicit coverage |
| P07 | Strategy Monitor | Replay/authorized stream → state, windows and proposals | Replay pause/seek/reset; no future data or foreign context |
| P08 | Strategic Decision Review | Plan, forecasts, observations → review and next-map revision | Outcome never overwrites forecast; review updates next-map context |
| P09 | Research Lab | Dataset/model versions → reports and admission status | Baseline, holdout, calibration, coverage and provenance available |
| P10 | Export | Admissible plan/report → Markdown/PDF/print | Export preserves meaning, versions and permitted data |

### P01. Match Preparation

A workspace uses explicit team, opponent, series and ruleset identifiers. Its cutoff determines admissible historical information; prior maps in the current series are explained separately. Rosters and patch retain provenance and confirmation status. Changing a computation-relevant parameter creates a new context and marks dependent results for refresh.

P01 acceptance: save/reopen reproduces active plan and versions; changing opponent does not retain old recommendations as current; disputed or unknown parameters are never silently supplied. Tablet users can select a workspace, inspect main conditions and act on the plan.

### P02. Opponent Intelligence

Where fields exist, filters include patch/period, roster, side, map number, role and ruleset. A metric shows observation count, denominator definition, eligible opportunities, coverage and exclusions. Games where a champion was available differ from all games played by the team; tendency cards explain this distinction.

Self-scouting uses symmetric definitions. A new map in the current series may update evidence/beliefs, while the interface distinguishes long-term history from brief within-series observations. Users can inspect sources and cutoff, not only the concluding sentence.

P02 acceptance: identical filters/snapshot reproduce the metric; missing events do not become zero activity without adequate coverage; conclusions about the current lineup do not silently include incompatible rosters without an explicit pooling rule.

### P03. Draft Workspace

Draft state has phase, action order, side and rules version. Champion availability accounts for prior series picks under the ruleset; ban history does not automatically become a cross-game restriction. A flex pick is not invalid merely because of its typical role. Until resolved, the interface retains admissible role assignments/distributions.

Undo/redo changes simulation branches, not historical events. Lock fixes a selected branch for the plan and prevents silent changes to its inputs. Continuing a locked branch requires an explicit new alternative. Comparisons include support quality; absent probability models are not replaced with arbitrary numbers.

P03 acceptance: duplicates, wrong turn and unavailable champions are rejected server-side with an adjacent reason; branches do not contaminate each other; branch changes cannot admit stale recalculation responses.

### P04. Fearless Series Planner

The planner retains confirmed score/history, current map and hypothetical future decisions. Later-map scenarios are conditional on reaching that map and on preceding actions/outcomes. The coach sees pool constraints, key dependencies and uncertainty; unvalidated series estimates are not presented as reliable probabilities.

Ruleset changes require explicit recomputation and explanation of changed constraints. [FEARLESS_RULES.md](FEARLESS_RULES.md) defines semantics. Exploring an alternative ruleset does not change the ruleset of a confirmed series.

P04 acceptance: the pool after each completed map matches reference cases for the selected rules; a block reason traces to the map/rule; Game 3/4/5 is reproducible in eligible formats; future outcomes never inform current advice.

### P05. Strategy Plan

A plan includes objective, win conditions, execution constraints, evidence, timing windows, if-condition-holds/if-it-fails alternatives and reassessment grounds. Intent may be human-authored or system-proposed; authorship and status remain explicit.

The system proposes strategic-intent changes through PlanRevision. Its diff shows changed conditions, priorities and alternatives with reasons. Coach activation records the starting context. If context changes while the coach reviews the proposal, applicability is rechecked and the updated alternative requires meaningful confirmation.

P05 acceptance: the plan contains at least one verifiable conclusion and an alternative scenario when evidence exists; synthetic examples are clearly instructional. A new active revision never overwrites the previous one and is unique for its plan scope and branch.

### P06. Macro Intelligence

A pattern describes event, conditions, observed behavior, eligible-opportunity count, coverage, alternative explanations and connection to a decision. Depending on audit, it may concern objective setups, movement sequences, exchange tempo or another available property. Warding tendencies and jungle pathing may be promised only after confirming the necessary data.

Temporal/spatial uncertainty is retained. Absence of an observed ward event does not establish absence of a ward. Plan comparisons use the same perspective as the original conclusion.

P06 acceptance: at least one pattern is reproducible from an admissible source and connected to a draft/plan alternative; UI shows coverage adequacy; new observations refine applicability without rewriting the original sample.

### P07. Strategy Monitor

The Monitor combines state, active plan, upcoming windows and proposals. Replay supports play/pause/step/seek/reset, explicit REPLAY labeling and game cursor. Playback speed does not change timestamp meaning. Seek creates a new generation; previous-generation state, cards and requests cannot mix with the current generation.

Delayed streams show observation time and available delay estimates. Unknown freshness is never displayed as current information. Losing a critical source makes dependent windows unknown or invalidated; the previous result remains accessible only as clearly labeled history.

P07 acceptance: the same admissible prefix reproduces state; future events do not alter earlier outputs; stale asynchronous responses are rejected; changed prerequisites explainably update recommendations and timing.

### P08. Strategic Decision Review

Review links six separate records: what was known, expected, proposed, decided, observed and ultimately occurred. Acceptance cannot fill missing execution. A bad outcome alone does not establish a bad decision.

After a map, a change summary prepares the next context: confirmed results, pool, new evidence, refined hypotheses and proposed revision. Every material change has provenance. One match is not an automatic model reward and does not trigger uncontrolled learning.

P08 acceptance: original forecasts survive outcome disclosure and data corrections; next-map transitions use only available history; plan changes include diff, evidence and human activation.

### P09. Research Lab

Research Lab exposes questions and artifact states: proposed method, completed experiment with evidence, admitted model version or rejected admission with a reason. It stores dataset, split, features, baseline, calibration, coverage and limitations.

A chart/report is not evidence of improvement. Only an artifact that passes the relevant procedure in [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md) reaches the product. Numerical thresholds require task-specific justification; this document does not invent them.

P09 acceptance: results trace to reproducible configuration/sources; the UI-serving version is distinct from a research candidate; model replacement creates a new context without rewriting earlier recommendation archives.

### P10. Export

Authorized plan, decision and report views can be exported as Markdown, PDF or print according to the implemented format. Include mode, cutoff, plan version, provenance and material limitations. Hidden fields or raw payloads must not leak through technical metadata.

P10 acceptance: export policy is enforced server-side; prohibited content is rejected with an explainable reason; missing/hidden values never become zeros; temporal conditions/statuses remain readable outside the interactive interface. Implementing one format does not imply all three exist.

## 6. Decision and revision semantics

### 6.1. Recommendation

| Lifecycle | User meaning |
|---|---|
| PROPOSED | Created and awaiting required checks/activation |
| ACTIVE | Applicable to current context and available for decision |
| SUPERSEDED | Replaced by another proposal with replacement linkage retained |
| EXPIRED | Validity period or applicability window ended |
| REVOKED | Basis withdrawn, such as critical correction or policy prohibition |

Coach response is separate: PENDING, ACKNOWLEDGED, ACCEPTED, DEFERRED, REJECTED. ACKNOWLEDGED means seen; ACCEPTED means acceptance of intent/proposal. Observed execution has separate evidence/time. DEFERRED does not extend validity. A renewed opportunity creates a newly evaluated context and proposal instead of erasing the historical transition.

### 6.2. Plan

Plan revision lifecycle: PROPOSED → ACTIVE → SUPERSEDED → ARCHIVED; a rejected PROPOSED revision is archived with a reason. One branch permits only one ACTIVE revision per plan_id. Automatic event-estimate changes do not require acceptance of every number. Changes in intent—priorities, execution approach or material alternatives—are proposed as revisions and activated by the coach.

Concurrent edits preserve both starting versions. A write based on an outdated plan_version cannot overwrite the active version. The user sees the conflict, compares changes and creates a reconciled revision. [API_CONTRACTS.md](API_CONTRACTS.md) defines transport semantics.

### 6.3. Timing window

States: NOT_STARTED, OPEN, CLOSED, INVALIDATED, UNKNOWN. OPEN requires known, satisfied conditions; an unknown critical prerequisite is not true. CLOSED means closure under a defined time/condition, INVALIDATED means lost basis, and UNKNOWN means applicability cannot be established from available state.

The UI shows preparation, opening condition, closing deadline/condition, next check and fallback. If lead time no longer permits preparation, an upcoming scheduled event is not automatically a feasible opportunity.

## 7. Decision and evidence UX

### 7.1. Decision card

Compact layer: proposed action, plan connection, why now, window state and remaining time/condition if known. Then show the main prerequisite, risk, alternative and coach actions. Wording must remain useful without a numerical probability.

Expanded layer: evidence, sample, cutoff, visibility, context versions, model/admission status and related prior decisions. Sources are opened within permissions; lack of raw-source access is explained without exposing content.

Evidence class: OBSERVED, MODEL_ESTIMATE, CAUSAL_EVIDENCE. The label describes the basis of a particular claim. An observed win, high model probability or coach agreement does not elevate it to causal evidence.

Recommendation.kind distinguishes OBSERVATION, CHECK, ACTION_OPTION and PLAN_REVISION. Observation may help without an admitted forecast; CHECK asks to verify a necessary fact; ACTION_OPTION needs independent admission; PLAN_REVISION proposes an intent change. Card type is visible before acceptance and separate from lifecycle.

### 7.2. Probability, uncertainty and unavailable output

ModelResult.status is OK, DESCRIPTIVE_ONLY or NO_RECOMMENDATION. OK means successful completion of the defined contract, not universal causal validity. DESCRIPTIVE_ONLY supplies admissible observations without unsupported advisory conclusions. NO_RECOMMENDATION explains unmet grounds.

Probability is shown only for a defined event/horizon with an admitted model. Confidence/uncertainty is separate. Comparing options is described as a forecast difference under assumptions; subtracting two predictions does not establish causal improvement.

Without model admission, draft, history and manual planning remain available alongside descriptive data. Unavailable forecasts must not be replaced with false precision, nor uncertainty hidden through color.

### 7.3. Changes, notifications and attention

Foreground changes affect action: a critical prerequisite, window closure, revoked recommendation, plan conflict or availability of the next map. Repeated updates are aggregated; a change in the last probability digit alone does not require a notification.

A notification opens the affected condition and diff. The coach can defer attention to a noncritical proposal. Priority, debounce and audio policies remain design choices for user testing; no numerical thresholds are claimed here.

## 8. Navigation and tablet experience

Navigation: Prepare, Scout, Draft, Series, Replay, Review, Research. Strategy Plan is available from every relevant screen, and transitions preserve context. The main overview includes Threats, Recommended actions and Timing windows linked to evidence. Series plan and current map remain visibly connected.

Competition UI is English. Desktop may show parallel panels; tablet reveals them sequentially without losing context. Critical actions cannot depend on hover, drag-only interactions or keyboard shortcuts. A minimum 44px interaction target is a chosen design requirement, not a completed standards audit.

Color is supplemented by text/icons. Support keyboard navigation, visible focus and clear loading/error/empty/unknown states. Picks and pool remain touch-operable. Activate revision and accept proposal are distinct actions, never one ambiguous button.

During a temporary disconnect, show the age of saved state; the last card must not look current. Reconnection restores confirmed versions; local edits require conflict checks. Offline editing is not promised before implementation.

## 9. Modes and transitions

| Mode | Main behavior | Availability condition |
|---|---|---|
| PRE_MATCH | Planning from admissible history | Starting parameters and policy available |
| DRAFT_SIMULATION | Manual/historical draft branches | Verifiable ruleset selected |
| REPLAY | Controlled cursor and honest reconstruction | Authorized events and defined availability basis |
| SCRIM | Training observation/adaptation | Source, permission and perspective confirmed |
| DELAYED_ANALYSIS | Analysis of available delayed state | Delay/unknown status clearly labeled |
| AUTHORIZED_LIVE | Adaptation from current authorized stream | Policy and usage conditions satisfied |
| BETWEEN_GAMES | Update knowledge and next-map plan | Completion and available results confirmed |
| POST_MATCH | Review without changing original records | Review object and authorized history selected |

A navigation item does not grant mode access. The server checks access when creating context and requesting results. Architecture retains all modes; demonstration selects by actual readiness and rights.

## 10. API and nonfunctional requirements

Original v0.1 operations remain contract purposes: teams/series/scouting retrieval; draft validation/evaluation; series comparison; plan creation/versioning; replay state by cursor; research runs; recommendation evaluation. Proposed routes include GET /v1/teams, GET /v1/series, GET /v1/scouting, POST /v1/drafts/validate, POST /v1/drafts/evaluate, POST /v1/series/compare, POST /v1/plans, GET /v1/research/runs, POST /v1/recommendations/evaluate. Plan activation and coach response have separate commands: POST /v1/plans/{id}/activate and POST /v1/recommendations/{id}/responses.

Replay uses POST /v1/replay/sessions, /v1/replay/sessions/{id}/commands and /v1/replay/sessions/{id}/state reads. Legacy GET /v1/replay/{map_id}/state?at_ms is a compatibility facade requiring session_id and context validation; reads never perform a hidden seek. These are proposed interfaces, not a running API; [API_CONTRACTS.md](API_CONTRACTS.md) defines final schemas/errors.

Invalid drafts are rejected server-side; HTTP 422 is proposed for semantically invalid requests. Unavailable results include reason_code. Transport failure, insufficient evidence and lack of permission must not become the same generic no-data message.

| Property | Design requirement | Evidence |
|---|---|---|
| Reproducibility | Identical admitted inputs/versions produce identical canonical state | Snapshot hash comparison excluding random IDs/runtime metadata |
| Asynchrony | Old results cannot apply to new state | Seek, plan, perspective, ruleset and policy-change scenarios |
| Speed | Draft recalculation target p95 < 2 seconds on selected demo environment | Measurement with load/cache/configuration documented; not yet performed |
| Long computations | Bounded compute budget and cancellation of obsolete work | Visible status; heavy tasks do not block editing/ingest |
| Reliability | Consistent recovery and explicit errors | Restart/reconnect/duplicate/correction checks |
| Operation without LLM | Template-based evidence explanations available | External-model failure preserves plans and evidence |
| Access | Authorization, mode boundaries, export policy, secret management | Server-side negative cases; UI is not the sole protection |
| Observability | Health endpoint, limited diagnostic logs, refusal reasons | Diagnosis without publishing restricted raw data |

Unsupported scale or SLA claims are excluded. Target workloads and numerical quality settings follow environment selection and audit.

## 11. End-to-end acceptance scenarios

| ID | Given / action | Expected behavior |
|---|---|---|
| PA01 | Saved plan; reopen workspace | Restore active version, branch, cutoff and evidence |
| PA02 | Change opponent or patch | New context; old recommendation no longer current |
| PA03 | Ruleset prohibits action | Server rejects and explains rule/source |
| PA04 | Flex pick roles unresolved | Preserve uncertainty without false rejection |
| PA05 | Recommendation accepted; execution unobserved | Save coach response; execution remains unknown |
| PA06 | Accepted proposal loses its window | Update lifecycle and retain acceptance history |
| PA07 | System proposes new strategy | Active intent changes only after coach activation |
| PA08 | Two editors modify one version | Visible conflict; no silent overwrite |
| PA09 | Seek occurs during inference | Old generation_id response never reaches current card |
| PA10 | Remove future replay portion | Earlier result stays identical for the same prefix/versions |
| PA11 | Critical observation missing/stale | Preserve unknown; block/revoke dependent advice |
| PA12 | Map completion confirmed | Update score, pool, available evidence; propose next-map plan |
| PA13 | Beliefs change after a map | Visible diff; no automatic global retraining |
| PA14 | Late correction arrives | Preserve historical forecast; separate reconstruction |
| PA15 | Numerical model fails admission | Descriptive mode and reasons, no fictitious win rate |
| PA16 | Change perspective or policy | Recheck data/cache/output; reject old response |
| PA17 | Public visitor edits demo draft | Only isolated visitor branch changes |
| PA18 | Open plan on tablet | Context, evidence, alternatives and meaningful activation available |
| PA19 | Export requests prohibited data | Server rejects or produces an explicitly permitted policy view |
| PA20 | External LLM unavailable | Main workflow continues with deterministic explanations |

This is a behavior evaluation plan. Successful execution needs separate implementation evidence; the documentation does not mark these checks passed.

## 12. Open product decisions

Before the relevant implementation, determine the historical series/dataset, ruleset and verification method, concrete editor roles, notification priorities, public-evidence scope, user-testing sequence, implemented export formats and latency measurement environment. Research parameters and admission thresholds follow [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md).

[IMPLEMENTATION_ROADMAP.md](IMPLEMENTATION_ROADMAP.md) defines work order. [HACKATHON_SCOPE.md](HACKATHON_SCOPE.md) defines competition readiness. These documents identify evidence collected for demonstration while preserving reciprocal adaptation and broad scope.

## v0.3 — Decision methodology requirements

[DECISION_METHODOLOGY.md](DECISION_METHODOLOGY.md) connects product journeys with map/series objectives. The interface distinguishes observation, event forecast, alternative comparison and causal conclusion. Compared alternatives show their common information basis, preparation, alternatives, restrictions and validity period. Waiting or requesting another observation can be useful output.

Additional scenarios are **NOT_RUN**:

| ID | Scenario | Expected behavior |
|---|---|---|
| PA21 | Same kill score with different resources, positions and windows | Proposals reflect active-plan conditions and available information |
| PA22 | Missing data prevented advice | Preserve reason and decision opportunity; coverage reports retain abstentions |
| PA23 | Same players change roles | Recompute role-dependent estimates; unchanged roster is not treated as unchanged role assignment |
