# Implementation Roadmap

**Kairon Rift — Competitive Strategy Intelligence** · v0.5 · 2026-11-30

**Status:** broader implementation and validation plan. The first connected synthetic slice now has executable schemas, a local PostgreSQL runtime, a client and recorded checks; [FIRST_SLICE_VERIFICATION](FIRST_SLICE_VERIFICATION.md) defines that evidence. Full work-package completion, real-source access, models, coach benefit, team capacity and budget remain separate questions. Calendar commitments and effort estimates are omitted until their inputs are known.

Related documents: [PRODUCT_VISION.md](PRODUCT_VISION.md), [PRODUCT_SPECIFICATION.md](PRODUCT_SPECIFICATION.md), [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md), [API_CONTRACTS.md](API_CONTRACTS.md), [DATA_AUDIT.md](DATA_AUDIT.md), [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md), [HACKATHON_SCOPE.md](HACKATHON_SCOPE.md), [ENGINEERING_DECISIONS.md](ENGINEERING_DECISIONS.md), [DEVELOPMENT_BACKLOG.md](DEVELOPMENT_BACKLOG.md).

## 1. Objective and Sequencing Principle

This roadmap translates the broad concept into dependent, verifiable work packages. Order follows what must be established for the next decision: honest replay requires a temporal model; legal-draft evaluation requires rules; between-map adaptation requires decision history.

Build shared contracts and verifiable transitions first, then deepen analytics and scenarios. Every stage stays connected to the full cycle: history → state → estimates and timing → coach decision → plan → new events → next map. Module implementation must not produce incompatible separate products.

Packages describe engineering readiness order, not a final feature ceiling. Independent work can proceed in parallel when resources allow. A calendar plan follows inventory of the actual starting point and assessment of available people, data and environment.

## 2. Starting Point and Uncertainties

| Input | Known | Still to establish |
|---|---|---|
| Product objective | Broad adaptive product; timing is primary; the coach decides | Priorities of concrete user studies |
| Specifications | English v0.4 baseline and accepted readiness decisions | Applicability of contracts during implementation and newly discovered inconsistencies |
| Application | Connected synthetic draft/plan/replay/review workflow and recorded checks | Remaining full-product capabilities and audited real-source integration |
| Data | Candidate sources and audit protocol defined | Actual access, rights, schemas, coverage and volume |
| Features and research objectives | Strategic objectives separated from intermediate measures | Exact definitions, input availability and incremental value for coaching decisions |
| Research | Hypotheses and procedures remain proposed | Executed experiments, results and limitations |
| JetBrains workflow | Starting workflow selected in [JETBRAINS_WORKFLOW.md](JETBRAINS_WORKFLOW.md) | Actual installation/entitlement, real tasks and evidence of product use |
| Deployment and cost | Local loopback runtime implemented; pinned dependencies and real PostgreSQL | Shared deployment, production capacity/cost and source constraints |

Refine sequencing using actually available Kairon Rift components, verified data coverage and test results. Every feature block and target needs its own definition, point-in-time contract and coaching-usefulness criterion. A specification does not establish implemented behavior or model quality.

## 3. Dependency Map

| Package | Contents | Main dependencies | Output that resolves uncertainty |
|---|---|---|---|
| W01 | Contracts, repository and initial inventory | Consistent specifications | Verifiable engineering foundation and actual boundaries of existing code |
| W02 | Data, rights and coverage audit | [DATA_AUDIT.md](DATA_AUDIT.md), source access | Selected dataset/fixture and verified available fields |
| W03 | Canonical data and temporal ingest | W01, W02 for real-source integration | Reproducible data with provenance and availability |
| W04 | Rules engine and Draft Workspace logic | W01; verified regulations for official use, explicit custom rules for synthetic checks | Deterministic legal actions for current and subsequent maps |
| W05 | Series Context, state reducer and replay | W01, W03, W04 for draft state | Consistent snapshot and honest temporal reconstruction |
| W06 | Plan, revisions and decision ledger | W01; integration with W05 | Distinct intent, decision, execution and history |
| W07 | Evidence, descriptive scouting and baselines | W03, W04 for eligible opportunities | Reproducible basis for conclusions and initial research evaluation |
| W08 | Timing, macro context and condition tracking | W03, W05, W06; W07 for model conditions | State changes update window applicability |
| W09 | Strategic Agent and admission gates | W05–W08 | Verifiable proposals, abstentions and explanations |
| W10 | Coach workspace and tablet UI | W01; progressive W04–W09 integration | Working journeys with understandable decisions and evidence |
| W11 | Between-map adaptation | W04–W10 | Connected review → context → plan → next-draft transition |
| W12 | Research and model promotion | W03, W07; W08 for dynamic tasks | Justified admission or rejection for each candidate |
| W13 | Modes, export and operational readiness | W02, W05, W06, W09, W10 | Controlled use, recovery and publication |
| W14 | End-to-end verification and contest delivery | Verified demonstrated W01–W13 capabilities | Reproducible release and truthful demonstration path |

W12 need not finish completely before checking W11: system integration can be tested using permitted descriptive outputs and explicit plan conditions. A numerical forecast enters a user workflow only after its admission procedure. This sequencing retains full modeling as part of the product.

## 4. Implementation Packages

### W01. Contracts and Engineering Foundation

**Work.** Inspect existing code if supplied and record the starting point. Align schemas from [API_CONTRACTS.md](API_CONTRACTS.md), versions, write rules and module boundaries from [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md). Prepare the repository, local startup, dependencies, configuration and type/schema checks. Record the selected stack as a design decision, not as a previously implemented fact.

**Readiness evidence.** A clean checkout starts the minimal scaffold; a synthetic DecisionContext validates; identical canonical payloads yield reproducible content hashes independently of session/generation identity. Actual evidence of the JetBrains tool used is available.

**Boundary.** Scaffold and schemas do not prove analytical usefulness. Downstream modules cannot be marked ready merely because their interfaces return fixtures.

**Current progress.** The English baseline, agent navigation, shared executable schemas, pinned local runtime and first integration/browser checks are implemented. Real JetBrains usage evidence remains open, so this package is not claimed complete against its entire readiness definition. See the verification report and current backlog for bounded coverage.

### W02. Data Audit and Demonstration Basis

**Work.** Execute [DATA_AUDIT.md](DATA_AUDIT.md): rights, manifest, checksums, schemas, completeness, draft order, series/later maps, roster/patch, telemetry, timestamps and corrections. Select a real permitted scenario. Prepare independently created synthetic fixtures with explicit provenance for contract checks.

**Readiness evidence.** An actual coverage table includes numerators and denominators; available fields and prohibited uses are known; every required demonstration fact has an identified source. Limitations are not hidden behind a generic “GRID connected” status.

**If data is insufficient.** Retain unavailable-capability descriptions, identify another permitted source or demonstrate mechanics on a synthetic fixture. Do not transfer synthetic values into factual team claims. Reconsider the demonstration series, not the overall mission.

### W03. Normalization and Temporal Availability

**Work.** Implement raw/canonical/feature/serving layers under [DATA_ARCHITECTURE.md](DATA_ARCHITECTURE.md), stable identity mappings, schema versioning, idempotent ingest, quarantine and derived-data provenance. Distinguish game time, source availability, receipt and ingest. Implement late-correction policy and point-in-time queries.

**Readiness evidence.** Repeated ingest does not duplicate events; conflicts are preserved; unknown fields do not become zero. An as-of query uses only information available then, and corrections do not change originally published evidence. Derived-artifact rights trace to their inputs.

**Dependent value.** This package enables research without hidden future knowledge and reproduction of a card's basis, not merely creation of a local table.

### W04. Rules and Draft Transitions

**Work.** Formalize the selected ruleset under [FEARLESS_RULES.md](FEARLESS_RULES.md). Implement pick/ban order, pool availability, current-map constraints and between-map carryover, terminal series states and flex feasibility. Add simulation branching and undo/redo while isolating confirmed history. Implement the accepted transactional action/lock/branch commands.

**Readiness evidence.** Reference legal and illegal sequences pass server-side checks. Every restriction has a reason; Games 3/4/5 behave correctly in the supported format. Earlier-map bans are not treated as between-map prohibitions without the applicable rule.

**Boundary.** A legal action is not synonymous with a strategically advantageous action. A correct validator defines the candidate space but does not prove recommendation strength. Synthetic mechanical checks do not establish official tournament compliance.

### W05. Series State and Replay

**Work.** Build shared versioned Series Context, event journal, reducer, checkpoints and replay sessions. Implement cursor, generation and perspective commands with availability-aware reconstruction. Model requests use the complete correlation envelope; caches separate context, rights, visibility and versions. Preserve stable branch identity across seek/reset and distinguish the observed ingest head from a frozen admitted calculation context.

**Readiness evidence.** A complete file and its admissible prefix yield the same state before the cursor. Late correction does not enter as-known-then through a checkpoint. Seek, reset, new maps and perspective changes exclude old responses. Score and pool update after confirmed outcome. Bounded asynchronous processing preserves original calculation as_of, uses typed dependencies and shows abstention when relevant changes invalidate work.

**Boundary.** Sending a complete future replay to the browser and hiding elements is not temporal-integrity validation. Server sessions control state and admissible events. Continuously changing decision conditions do not guarantee a publishable recommendation.

### W06. Intent, Revisions and Decision History

**Work.** Implement three plan horizons: series, map and action window. Retain PlanRevision, active revision, parent lineage, diff and optimistic concurrency. Separate recommendation lifecycle, coach response and ExecutionObservation. Store human notes with distinct authorship. Active-plan ownership belongs to the workspace/branch.

**Readiness evidence.** A proposal never activates itself; version conflicts are visible and do not erase another person's work. ACCEPTED does not populate execution. An outdated proposal loses validity while response history remains. Changing intent does not change the event log.

**Dependent value.** This creates an explainable temporal history of user work, necessary for honest review and study of the coaching process.

### W07. Scouting, Evidence and Baseline Models

**Work.** Implement P02/self-scouting, filters and reproducible metrics. Define eligible-opportunity denominators, small-sample handling and roster/patch versions. Build initial baselines for selected research tasks under [MATHEMATICAL_CORE.md](MATHEMATICAL_CORE.md); results do not automatically enter recommendations.

**Readiness evidence.** A card links to permitted evidence and a reproducible metric; sample size and coverage are distinct. A model experiment, if executed, includes a point-in-time baseline and split description. Own-team history follows the same rules as opponent history.

**Boundary.** A first working model is not an improvement without comparison. An unconditional popularity list is not presented as a sequential draft model.

### W08. Timing and Macro Context

**Work.** Implement TimingWindow and condition watchers: prerequisites, lead time, opening/closing, expiry, next check and fallback. Add macro features only with verified coverage. Distinguish coach-defined conditions, computed observations and model forecasts.

**Readiness evidence.** One event consistently updates state, window and dependent proposal. Insufficient information yields UNKNOWN; loss of the basis yields the appropriate state without an invented timer. Preparation matters: a future event does not promise an available opportunity if preparation can no longer begin in time.

**Boundary.** Unknown cooldowns, coordinates and intentions are not reconstructed as facts. Game timings come from the appropriate patch/rules context rather than being permanently hard-coded in the UI.

### W09. Strategic Agent and Controlled Proposals

**Work.** Implement [STRATEGIC_AGENT.md](STRATEGIC_AGENT.md): facts/estimates, admissible action candidates, gates, priority, explanation, lifecycle and abstention. Check consistency with series/map intent. Deterministic explanations work without an external LLM; a generative layer uses only admitted results. Apply the accepted PLAN_DERIVED, DETERMINISTIC_RULE and MODEL_DERIVED admission distinctions.

**Readiness evidence.** Every ACTION_OPTION exposes evidence, conditions, alternative and validity. OBSERVATION and CHECK do not look like proven strategies. Plan incompatibility produces a revision proposal; an unsupported effect does not become a percentage of guaranteed improvement. Valid plan/rule-derived options work without fabricating model estimates.

**Boundary.** An external LLM cannot promote model status, invent missing facts or change strategic intent without coach activation.

### W10. Coach Workspace

**Work.** Connect Prepare, Scout, Draft, Series, Replay, Review and Research progressively. Implement the context header, cards, evidence drawer, plan diff, coach actions and tablet layout. Explicitly synthetic fixtures are acceptable early; integration replaces them with contract results.

**Readiness evidence.** J01–J06 from [PRODUCT_SPECIFICATION.md](PRODUCT_SPECIFICATION.md) use shared versions without manual copying. Tablet users can inspect evidence and activate a plan. Loading, unknown, stale, conflict and permission refusal have distinct understandable states. A public visitor cannot change a team's shared plan.

**User evaluation.** Fix a scenario and completion criterion; observe an available participant and record actual difficulties. Until coaches participate, do not describe the exercise as a study with professional coaching staffs.

### W11. Completing Between-Map Adaptation

**Work.** Connect outcome confirmation, review snapshot, score/pool updates, new evidence, changed opponent beliefs, proposed revision and next draft. Preserve frozen model_bundle_version; separate posterior/context updates from parameter fitting.

**Readiness evidence.** One series demonstrates the complete transition from pre-outcome knowledge to the next plan. Every change exposes its basis. The coach activates updated intent, and the next draft actually uses new availability rules and versions. Future maps do not leak into the series workflow.

**Separate check.** During holdout-series evaluation, permitted conditional adaptation to earlier maps must not become fitting a global model on test outcomes. Record the selected evaluation procedure in the research protocol.

### W12. Research and Model Admission

**Work.** Execute H01–H06 and additional questions under [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md). Separate win forecasts, event forecasts, kills and candidate evaluation. Check baselines, chronological/series splits, calibration, coverage, robustness and computational cost. Link results to immutable configuration and dataset/model versions.

**Readiness evidence.** Every admitted result states its task, validation data and abstention boundary. Negative results are documented too; they may justify a descriptive mode or another model.

**Boundary.** This roadmap assigns no arbitrary minimum accuracy, acceptable error or sample size. Task-specific parameters are fixed before the relevant evaluation. Better prediction alone does not prove a recommendation's causal effect.

### W13. Permitted Modes, Export and Operations

**Work.** Apply server-side capability, perspective and export policies. Implement available export formats, public role, secret management, rate limiting, health/observability, long-computation budgets, recovery and permitted backups. Connect live/scrim adapters after source and use conditions are verified; DELAYED_ANALYSIS shows actual or unknown delay.

**Readiness evidence.** A prohibited mode cannot be enabled with a client flag; export reveals no hidden payloads. Reconnect/restart preserves consistency; an LLM outage does not destroy the main workflow. If a performance target is claimed, load and p95 are measured on the declared configuration.

**Boundary.** Architectural support for AUTHORIZED_LIVE is not a connected live feed. An unavailable adapter remains visibly unavailable; replay is not renamed live.

### W14. End-to-End Delivery and Demonstration

**Work.** Fix a release candidate and demonstration workspace. Verify clean start, access, reproducibility, sources and agreement between claims and implementation. Prepare materials under [HACKATHON_SCOPE.md](HACKATHON_SCOPE.md); the contest-requirement list is not duplicated here.

**Readiness evidence.** An independent run reproduces the demonstrated adaptive loop, including the next map. Every claimed feature has a working path or an explicit research status. Video, README, methodology and accessible build refer to the same version.

**After changes.** Repeat checks for the affected risk. A text edit does not require the full research suite; changing temporal cutoff or pool semantics requires the relevant connected-scenario check.

## 5. Milestones Without Calendar Promises

| Milestone | What can meaningfully be checked | What cannot yet be claimed |
|---|---|---|
| R1 — aligned foundation | Contracts, sources, rules and actual starting assets | Product readiness or forecast quality |
| R2 — reproducible state | Draft, temporal reconstruction and plan lineage | Competitive usefulness of proposals |
| R3 — action with timing and evidence | Meaningful proposal changes under new conditions | Causal improvement in outcome |
| R4 — series adaptation | Earlier-map observations produce an explainable next revision | Proven coach effectiveness without a study |
| R5 — validated analytics | Results of individual tasks and applicability boundaries | Universal accuracy or generalization beyond validation |
| R6 — reproducible delivery | Accessible release and truthful demonstration route | Contest victory or guaranteed acceptance |

R3–R5 can progress iteratively: new models and signals pass the same contracts and update evidence. The entire research program need not be complete to check current integration.

## 6. Parallel Progress

Once W01 contracts are aligned, source audit W02, rules formalization W04, plan structure W06 and UI with explicit fixtures W10 can proceed in parallel. Real integration conclusions follow W03/W05.

Verified canonical data supports parallel historical scouting W07 and temporal/replay work W05. Timing W08 uses available plan conditions; model estimates follow admission. Research W12 continues alongside integration and UI improvement while admitted artifacts retain immutable versions.

Multiple contributors require one schema version and an explicit owner for every write. Every integration change records the contract changed, affected consumers, older results that lose compatibility and the check establishing the new transition. This does not require a separate organizational team for every module.

## 7. Risks and Evidence-Based Decisions

| Risk | Observable signal | Next justified action |
|---|---|---|
| Source lacks required events | Actual field audit | Reconsider source/example and identify unavailable conclusions |
| Screens use different versions | Context mismatch or race scenario | Fix shared contract before extending integration |
| Model does not beat baseline | Defined research result | Retain negative result; inspect hypothesis/data and permitted fallback |
| Advice arrives too late | Required lead time makes action infeasible | Change evaluation timing/priority and repeat the scenario |
| Coach cannot understand an update | Observed difficulty with a specified task | Improve diff/evidence/wording and repeat the same task |
| Long computation disrupts work | Measured latency and cancellations | Bound budget, use asynchronous work/caching with full context and measure again |
| Next map is manually updated outside context | Missing review-to-plan lineage | Complete W11 before claiming connected adaptation |
| Publication requires unavailable rights | Policy/export audit | Choose a permitted representation or independent fixture |

Product breadth is preserved. A detected risk changes implementation method, sequence or claim strength; changing the concept itself is a separate decision with the product owner.

## 8. Recording Actual Progress

Each package records input version, actual change, source code/artifact, checks actually executed, result, remaining limitations and next decision. Writing a specification does not change proposed to completed.

[AI_WORKFLOW_LOG.md](../AI_WORKFLOW_LOG.md) records completed work units, actual JetBrains/AI participation, accepted or corrected proposals and evidence links. Time, effect and quality are recorded only when measured; an empty measure remains “not measured.”

Assignments and calendar planning follow confirmation of the actual starting point. The current baseline establishes dependencies and acceptance criteria, not promised completion dates. [DEVELOPMENT_BACKLOG.md](DEVELOPMENT_BACKLOG.md) provides task-level outputs; [PROJECT_STATE.md](PROJECT_STATE.md) records the current handoff and evidence boundary.

## 9. Development Readiness — 2026-11-30

**Original review conclusion:** the eighteen-document v0.3/v0.3.1 package was sufficient to begin the engineering foundation and first connected scenario. A further large conceptual package was unnecessary. Shared contracts needed concrete decisions before independent component implementation; real-source integration needed an actual audit. Full validation of every model was not a prerequisite for schemas, rules, replay, plans and UI.

**Owner-approved follow-up:** the owner accepted the recommendations. The English v0.4 baseline records the selected starting profile and resolves the four design ambiguities through [ENGINEERING_DECISIONS.md](ENGINEERING_DECISIONS.md) and the owning specifications. Acceptance of those choices does not create executable schemas or passing checks. The original review did not run an application, dataset or integration scenario.

### 9.1. Startup Decisions and Verifiable Outputs

| ID / current status | Area | Required output and remaining work | Required phase |
|---|---|---|---|
| S01 — DESIGN DECIDED; implementation OPEN | Initial environment and foundation | ADR-001/002/007 select the English repository baseline, modular backend/client, PostgreSQL operational store, analytical storage and JetBrains workflow. Still needed: pinned runtime, startup/configuration, actual local actor/session, restart recovery and real tool-use evidence; remote/setup state is recorded in PROJECT_STATE | W01; real user isolation and authorization before shared deployment |
| S02 — PARTIAL; executable schemas OPEN | Contracts and state identity | ADR-003 fixes workspace/branch/session/generation semantics. Build the shared schema source for DecisionContext, CanonicalEvent, Ruleset, PlanRevision, TimingWindow, Recommendation and ModelResult; fix null/missing/unknown representations. For the chosen adapter define order, corrections, cutoff, time precision, canonical serialization and hash vectors | W01/W03/W05, before parallel consumers implement the same contract |
| S03 — OPEN | One verifiable series workflow | Independent two-map synthetic fixture with stable IDs, event/availability times, explicit ruleset, control snapshots, legal pools, plans and timing windows; expected proposals, abstention and withdrawal; run command and verified outputs | W01/W04–W11; real data is not required for this contract scenario |
| S04 — OPEN | First real source | Permitted concrete snapshot, manifest/checksums, inventory and mapping for the chosen scenario; availability_basis, observation perspective and explicit unavailable fields. The selected historical series requires a separate check | W02/W03, before real-data/historical-replay claims; does not block S03 |
| S05 — DESIGN DECIDED; runtime checks OPEN | Scheduling under continuous events | ADR-004 separates ingest head and frozen calculation context, preserves original as_of and requires typed dependency invalidation, bounded/coalesced work and visible abstention. Implement scheduling budgets, cancellation/supersession, publication checks and slow-job/continuous-ingest scenarios | W05/W08/W09, before live inference |
| S06 — DESIGN DECIDED; schemas/tests OPEN | Draft mutations and jobs | API v0.4 names action/lock/branch and job-read/cancel commands with expected versions, idempotency and conflicts. Implement request/response validation, atomic transitions, repeat-delivery and concurrent-write checks; finish undo/redo serialization when used | W04/W05/W09; validate does not replace commit |
| S07 — PARTIAL; action catalog OPEN | Initial actions and model-free admission | ADR-006 distinguishes PLAN_DERIVED, DETERMINISTIC_RULE and MODEL_DERIVED. Build a small structured catalog with actor/target, source, observable prerequisites, true/false/unknown, lead time, trigger, expiry and fallback; verify the appropriate admission path | W06/W08/W09, before the first substantive card |
| S08 — TASKS DRAFTED; execution evidence OPEN | Initial iteration and evidence | E01–E12 in DEVELOPMENT_BACKLOG specify inputs/dependencies, outputs and acceptance evidence. Add exact fixture/test IDs and executable commands during implementation; UI states follow the selected path. Assign contributors and dates from actual capacity | W01 and further decomposition of W01–W14 |

### 9.2. Four Review Findings and Their Accepted Resolutions

1. **Scenario branch.** The v0.3.1 review found branch_id required for PlanRevision branching but absent from DecisionContext. API v0.4 and ADR-003 add workspace_id, stable branch_id and nullable replay_session_id; generation_id remains an execution epoch. The accepted relationship is workspace → branch → replay session/generation → plan. Active-plan ownership, writes and correlation retain branch identity. The original finding was a design ambiguity, not an observed application collision; executable isolation/hash checks remain planned.
2. **Freshness and calculation progress.** Earlier contracts rejected incompatible context while Live Core allowed coalescing/debounce and bounded queues. ADR-004 now distinguishes latest observed state, admitted calculation snapshot and displayed advice validity. Typed dependencies govern invalidation; unknown relevance is conservative. Publication preserves the original state/version/as_of and checks current permissions and prerequisites. Continuous decision-changing events may result in explicit abstention. Bounded progress is required; no runtime starvation or latency measurement has yet been observed.
3. **Draft validation and writes.** The previous API list had validate/evaluate/compare while Fearless Rules described transactional commit, undo/redo and branches. API v0.4 now defines the initial pick/ban action, lock and branch commands plus job status/cancellation. Expected versions, conflicts, idempotency and cancellation/completion semantics are recorded. Executable schemas and transactional tests remain open; endpoint names are not evidence that an API exists.
4. **Action options without a model.** Earlier ACTION_OPTION gates emphasized a validated model while fallback text allowed structured alternatives without V(s,a). ADR-006 and Strategic Agent v0.4 admit properly grounded active-plan or deterministic-rule options under their own known current prerequisites and permissions. New model-derived ranking still needs its model gate. Showing a plan condition does not prove optimality; arbitrary LLM advice and invented percentages are not fallbacks. The catalog and admission checks remain implementation work.

The authoritative behavior is in the owning specifications, with executable schemas and checks to follow. This section retains review history and the accepted design response; it does not declare those mechanisms implemented.

### 9.3. First Development Result

First integration objective: series workspace → legal draft commit → coach plan activation → event replay → changed timing window and proposal → confirmed map completion → review → updated context and pool → proposed next revision → coach decision → next draft.

The fixture includes at least one unavailable input producing UNKNOWN/abstention, one invalidated proposal and expected transition checkpoints. A synthetic ruleset is explicitly labeled; passing the fixture does not establish compliance with a particular tournament.

Start with schemas, synthetic rules, reducer/replay, plans and UI while auditing the real source in parallel. Forecast validity, a trained policy, a connected permitted live feed and measured coaching benefit are checked as their stages mature. They remain part of the full product and are not prerequisites for writing the first integrated implementation.

## v0.3 — Methodological Dependency Clarifications

Before implementing a feature or model, record the coaching question, target, horizon, field availability and comparison criterion in [DECISION_METHODOLOGY.md](DECISION_METHODOLOGY.md). Priority follows necessity for a connected coaching scenario and verifiability of the result.

The data/context foundation includes recursive feature schemas, event/availability chronology checks, UTC-normalized cutoffs, provider-scoped identity and structured lineup fingerprints. These requirements neither introduce new data sources nor confirm actual coverage. Proposed API/Data Audit/Live Core cases execute after their code exists.

The modeling stage separately requires a baseline, paired ablation, full coverage report, support checks and immutable prediction records with outcomes joined later. Evaluate timing over predefined decision opportunities, including abstention and missed windows. Model admission does not follow from passing technical unit checks.

## v0.4 — Accepted Startup Decisions and English Baseline

Preserved W01–W14, R1–R6 and the readiness-review history. Linked accepted ADR-001–ADR-007 and planned E01–E12 tasks; reconciled the four formerly open contract ambiguities with their v0.4 owning specifications. The English repository baseline and agent navigation prepare implementation. Executable schemas, the first integrated fixture, application checks, real-source audit and model validation remain open.
