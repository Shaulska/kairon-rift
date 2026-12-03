# Implementation Roadmap

**Kairon Rift — Competitive Strategy Intelligence** · v0.12 · 2026-12-03

**Status:** active delivery roadmap and broader implementation plan. The dated section below records the accepted route, verified baseline, coach-authored plan assessment, the Meta and Patches module, and milestones for patch-aware 24/7 operation. [FIRST_SLICE_VERIFICATION](FIRST_SLICE_VERIFICATION.md) holds the original slice evidence.

Related documents: [PRODUCT_VISION.md](PRODUCT_VISION.md), [PRODUCT_SPECIFICATION.md](PRODUCT_SPECIFICATION.md), [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md), [API_CONTRACTS.md](API_CONTRACTS.md), [DATA_AUDIT.md](DATA_AUDIT.md), [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md), [HACKATHON_SCOPE.md](HACKATHON_SCOPE.md), [ENGINEERING_DECISIONS.md](ENGINEERING_DECISIONS.md), [DEVELOPMENT_BACKLOG.md](DEVELOPMENT_BACKLOG.md).

## Current delivery roadmap — 2026-12-03

**Now.** The connected two-map fixture, bounded historical observer and timed archive playback are implemented. WF-061 verified the local replay checkpoint. Next, assess the coach's prepared plan across two legal branches with one opponent tendency, one controlled patch dependency and one monitored action window. Continue through full supported BO3 and BO5, then deepen the Meta and Patches workspace, automate fully admitted sources and evaluate coaching usefulness. [Project state](PROJECT_STATE.md)

### Implemented and verified

| Area | Verified scope and remaining work |
|---|---|
| Core and coaching workflow | Typed contracts and a local PostgreSQL runtime. The two-map synthetic workspace supports pick/ban, a custom prior-pick restriction, coach activation, action conditions, withdrawal, map review and carryover. An outdated coach decision returns 409 and preserves the saved decision and context. |
| Historical GRID observer | The admitted first two maps of a Cloud9 series render at eight verified file-order cutoffs. The observer shows observed drafts and the previous map comparison. The scope is descriptive, with observer perspective and no verified historical TEAM disclosure or original delivery timing. |
| Verified baseline | At WF-055 intake, private draft PR #6 contained owner-accepted WF-053 at `dd777b611742955a873852ea649039fa762aeb96`. Its tree matched the Mac checkout. Seven project checks passed with 268 tests and 32 subtests. The default browser mode passed 17 checks, the source-enabled mode passed 18, and all eight historical cutoffs matched the reference aggregate. [Private PR #6](https://github.com/Shaulska/kairon-rift/pull/6) · [Project state](PROJECT_STATE.md) |
| External GRID access | The orchestration preflight reached Central Data. On the Mac, an initial Loopfeed attempt rejected the response. The repeat preflight accepted five samples. The app then confirmed three receipts at revision 1. Official-match coverage and low-latency WebSocket access remain unverified. |
| Timed archive replay | WF-061 verified that the local fictional and admitted historical archives use physical file cursors and visible evidence cutoffs. [Replay operation](SOURCE_BACKED_COACHING.md#timed-local-playback) |
| Decision features to complete | A reproducible multi-match opponent tendency, assessment of a coach-authored plan across two legal branches, full BO3 and BO5 planning, patch-aware meta analysis and a field-by-field plan revision with evidence. Forecast quality and coach benefit have yet to be measured. |

### Work order and acceptance

| Milestone | What to deliver | What closes it |
|---|---|---|
| 1. Preserve the baseline | WF-055 reconciled the pinned WF-054 bundle and original journal entry and ran the delayed observer on the Mac. | Strict replay matched the candidate tree. Real Loopfeed receipt and duplicate renewal passed. The historical replay and its acceptance evidence are separate. [Workflow journal](../AI_WORKFLOW_LOG.md) |
| 2. Timed local event replay — verified in WF-061 | The existing server-side archive reader, reducer and observer projection apply complete envelopes in file order. The offline fictional and admitted historical runs use a virtual clock, physical cursor and explicit source context. | Verification evidence and run instructions are in [Project state](PROJECT_STATE.md) and [Replay operation](SOURCE_BACKED_COACHING.md#timed-local-playback). Preserve the approved historical prefix regression and speed-invariant cursor behavior. |
| 3. Assess a coach-authored plan and connect the three horizons | After timed replay, use one two-map fictional scenario. **Series intent.** Enter the coach's plan, show one inspectable opponent tendency with filters, numerator, denominator and cutoff, and compare two legal branches, including their later-map pools. Trace one versioned patch change to a specific pick dependency or map timing. **Map plan.** Choose the branch and explicitly activate its draft, win condition, priorities and fallback. **Action window.** Confirm prerequisites, show the 09:00 fictional window when applicable and withdraw it if an essential prerequisite changes. | The coach can trace how an opponent response or a patch change affects the submitted plan, what can replace a threatened pick, and what remains available on map two. Both branches preserve their stated rules and information cutoff. The window follows the activated plan. This slice uses a controlled patch example and can run offline. |
| 4. Close the loop across a series | Start with the two-map plan diff and coach activation. Extend the same transition and Fearless pool logic to supported best-of-three and best-of-five formats. Compare bounded future draft branches through every reachable game, then re-evaluate them after a confirmed result. | Complete one offline 2–1 series and one offline 3–2 series. Verify early completion at 2–0, 3–0 and 3–1, the pool and plan at every reached game, and the separation of hypothetical branches from confirmed history. Reject stale changes and retain explicit coach activation. Verify a Red-first synthetic draft and preserve stable team history across side/order changes. |
| 5. Verify decision effectiveness | Evaluate the quality of the evidence and the resulting coach choices for the four mechanisms on held-out decision opportunities with equal information cutoffs. | Independent scoring establishes whether the system helps confirm, improve or revise a real choice under the predefined rubric. Run [PA24–PA27](PRODUCT_SPECIFICATION.md#11-end-to-end-acceptance-scenarios) for mechanism correctness. In the H06 comparison report material gains, regressions, false prompts and justified abstentions. |
| 6. Deliver Meta and Patches and automate sources | Admit a bounded pro draft cohort and compare two versions for one league segment and one role. Add point-in-time blind/flex classification with independent side and draft-priority filters, and later-map Fearless cohorts. Expand leagues, roles and versioned sources after audit. Schedule incremental Riot and permitted GRID inputs and qualify SoloQ as a later, separate signal. | Reproduce the official-to-structured patch mapping, cohort denominators and late-map filters. Show the linked effect of a documented change on a pick or plan. Keep missing terms, coverage or model support visible. Demonstrate restartable ingestion after access and source checks. |
| 7. Operate the mathematical core | Automatically refresh admitted inputs, run drift checks and evaluate versioned candidates with independent comparison and rollback. Start with a bounded task with admissible data. | Demonstrate candidate evaluation and safe refusal or fallback. Promote only a version that passes its existing evidence and review gates. A model with insufficient evidence stays in research. |
| 8. Rehearse and release | Codex supplies reproducible verification. Junie independently reviews the candidate. The orchestrator aligns the recording, evidence and operator guide with the release. The owner approves publication. Use December 5 as an internal rehearsal opportunity for the available candidate. | Verify the offline judge scenario and the configured 24/7 service separately. Collect the scoped decision-quality evidence and record the deployment and recovery results. A match enabled for the rehearsal is optional. |

### How we will test

| Layer | Evidence to record |
|---|---|
| Replay and time | A controlled clock verifies file order, whole envelopes, pause/resume, duplicates, reset and end of stream. Verify that no later envelope leaks a draft action or winner to an earlier cursor. Check matching state and recommendations at the same cursor across playback speeds. |
| Product and source regression | Run `uv run python scripts/check_all.py`, `node scripts/check_browser.mjs` and `node scripts/check_browser.mjs --source-coaching`. In the authorized local source environment run `uv run python scripts/check_grid_coaching.py --prefixes` and compare the eight-cutoff aggregate to the pinned reference. Any intentional reference change requires an explained review. |
| Coach scenario | Run the two-map path from a clean state. Enter the coach's plan, inspect opponent evidence, compare two legal branches and their later-map pools, and trace one patch change to a pick dependency or game timing. Activate a plan, observe the window and its withdrawal, confirm the map, inspect the diff and activate the revised plan for map two. Exercise a banned key pick, an insufficiently supported matchup, a failed prerequisite and a stale confirmation. Test the offline judge setup, keyboard access and the recording layout. |
| Series length and continuity | In the extended workflow, run best-of-three through 2–1 and best-of-five through 3–2 and test the shorter endings. Verify game 3 at 1–1 in best-of-three, game 4 at 2–1 or 1–2 and game 5 at 2–2 in best-of-five. Check both teams, per-branch pool isolation, repeated result submission, no future disclosure and coach activation before a plan revision carries forward. |
| Reported performance | Where measured, record local event-to-render timings with environment, speed and sample size. Treat these as local playback results. Historical first receipt, TEAM disclosure and external WebSocket latency require separate evidence. |

### Coach-authored plan assessment

In series preparation, let the coach record a series or map plan with its objective, win condition, required and flexible picks, intended pick order and fallback. Use the same plan and branch lineage for human-authored and system-proposed intent. Make the author visible. Compare against the actual match patch, side, rules, known roster and point-in-time opponent information. Keep unknowns visible in the assessment.

Check hard constraints first, including legal picks, availability and later-map restrictions under the selected ruleset. Compare eligible branches on champion fit for the role and draft, synergy and counters, lane priority, initiation, resource and power timings, team proficiency, and plausible opponent responses where evidence permits. Explain which assumption creates a material risk, what substitution preserves the win condition and how each branch expands or narrows the viable pool for subsequent maps. Use admitted evidence for effectiveness statements and identify missing support by dimension.

Let the coach confirm the original plan, accept a revision or predefine a fallback trigger. Preserve the original and show the evidence behind each proposed change. The activated plan supplies the conditions for map priorities and action windows. On an evidence or patch revision, flag affected assumptions and recheck feasibility. A coach-approved activation records a new strategic intent.

### Planning beyond the second game

Use the format and versioned ruleset in the series context from the first slice. Treat the two-map judge scenario as one playable example. Extend the same workflow through game 3 in a best-of-three and through games 4 and 5 in a best-of-five. For each compared branch, show the score conditions under which a later game can be reached, the available pool for each team and the effect on at least one coach-authored option or fallback. Use the same rule validation for the actual next draft and for each supported hypothetical continuation. [Fearless rules](FEARLESS_RULES.md)

After a confirmed map, update score and pool together, remove inapplicable continuations and propose a revision where relevant. The coach activates the revised intent. At series completion the workspace enters review. Later-map meta statistics use games actually reached, grouped by format, rules and map number with eligible counts. Keep planning hypotheses and historical observations separately labeled.

Implement the separate side and draft-priority fields when extending the series rules. The existing Blue-first fictional fixture remains an explicit profile. Add a paired Red-first regression and confirm that a color-only swap leaves prefix-derived blind classification unchanged. The first patch-dependency slice stays bounded. Full First Selection rule profiles and a real tournament example require the verified competition rules and ordered match evidence. [Rules](FEARLESS_RULES.md#first-selection-and-map-side-independence) · [PA35](PRODUCT_SPECIFICATION.md#11-end-to-end-acceptance-scenarios)

### Decision effectiveness and competition evidence

Kairon Rift helps the coach make effective decisions about winning a map or series. It surfaces a focused finding when that finding gives the coach a sound basis to choose, confirm, revise or abandon a concrete option. Lead with the consequence for the decision and show the evidence, prerequisites, trade-off and material uncertainty on demand. A finding can be valuable when it confirms the current plan with material evidence. Keep information with no bearing on the present choice in the evidence view, and abstain when evidence or applicability is insufficient. The coach chooses and activates the plan.

| Mechanism | What useful assistance looks like | Evidence of decision quality |
|---|---|---|
| Series plan | A verified opponent tendency, draft constraint or applicable patch finding affects a coach-authored plan or the choice between two legal branches. Show the trade-off for the current draft and future pool. | Trace the claim to its patch version or eligible games, denominator and cutoff. Check whether it usefully confirms or changes a priority, whether both paths are legal and whether the pool trade-off is correct. |
| Map plan | For the selected draft and opponent, surface an achievable win condition, the resource or timing constraint that determines the priority, and a viable alternative if that condition fails. | Check that the information changes or validates a meaningful plan choice. Score context fit, prerequisites and fallback feasibility. Flag generic, conflicting or infeasible advice. |
| Action window | Identify what can be done, why it applies now, the preparation needed and what closes the window. Revoke advice when an essential condition changes. | Score valid, missed, false and expired windows across all eligible opportunities. An alert counts as actionable only if the coach can still act within the window. Track repeated or distracting prompts. |
| Post-map and post-series review | Identify a confirmed event that changes what the coach should retain or revise. Show the relevant plan change and carry the approved revision into the next draft. | Trace each material revision to available evidence. Check that the change addresses the finding, carries through to the next map, and keeps unsupported retrospective explanations outside the plan. |

Evaluate paired, held-out decision opportunities with the same permitted information and cutoff in the usual coaching preparation and Kairon Rift conditions. Define acceptable options and grading criteria in advance and score both conditions independently, masking the origin when feasible. Measure material decision improvements and regressions, factual or legality errors, inapplicable advice and useful abstentions. Examples of improvements are revealing a relevant trade-off, ruling out a flawed option or supporting a more appropriate decision. Record the eligible denominator, reviewer role, sample and uncertainty. Coach use or acceptance is a separate observation. Assess benefit to professional coaches with coaches reviewing decisions from their work.

The jury should see one case from evidence to a concrete coach choice and the consequence for the next decision. Show the scoped findings of the comparison when measured. A fictional scenario establishes mechanism correctness. A quality comparison supports only the decision types and conditions evaluated. A claim of improved win rate requires its own causal evidence. Clock measurements belong to action-window feasibility and system performance. [Research protocol §12](RESEARCH_PROTOCOL.md) · [Decision methodology](DECISION_METHODOLOGY.md)

### Autonomous data intake and patch analysis

Operate collection on a persistent deployment with background jobs. Startup configuration provisions approved sources and scope once. Reuse the existing GRID acquisition/admission and Riot catalog paths. Use incremental cursors, checksums and source/series/revision identities for idempotency. Preserve the original artifact and acquisition time where permitted. Use a retry schedule with rate-limit handling, deterministic catch-up after restarts and quarantine for partial, incompatible or unauthorized input. Surface last success, source/patch freshness, verified coverage, gaps, backfill and recovery status in the operator view.

| Official input | Scheduled ingestion and acceptance |
|---|---|
| GRID Central Data | Discover covered LoL series and schedule changes, link stable IDs, and track new or completed series. Demonstrate that new catalog records arrive automatically and repeated polls create no duplicate series. |
| GRID completed-series data and delayed snapshots | Import any authorized new state/event archives via the documented File Download path if the provisioned account permits it. Validate scope and field availability separately for replay, research and training before admission. Use Series State/Loopfeed for the supported delayed status path. Check entitlement by tournament, historical coverage and endpoint using the actual deployment credential. Record missing archives or telemetry, and request access where needed to support the evaluation corpus. Preserve the observer's separate low-latency transport gate. |
| Riot Data Dragon and official patch notes | Check the official version index and versioned data snapshots automatically, and capture patch-note releases or corrections from the official publication. Data Dragon can lag and regional versions may differ. Bind the competitive patch and rules to each actual series from verified match or tournament evidence. Unknown or mismatched versions stay visibly pending. |

24/7 refers to the collection, checks and recovery services. Riot and GRID's published Open Access path covers Central Data and delayed Series State/Loopfeed. Prove any archive and match entitlement separately. The competition deployment needs a real, authorized source connection and a demonstrated automatic update path. The portable judge build retains the credential-free replay route. [GRID Open Access](https://lolesports.com/en-US/news/build-with-official-league-of-legends-esports-data) · [GRID File Download](https://docs.grid.gg/public/documentation/api-documentation/in-game-data/grid-file-download-api) · [Riot Data Dragon](https://developer.riotgames.com/docs/lol#data-dragon) · [Official patch notes](https://www.leagueoflegends.com/en-us/news/tags/patch-notes/)

#### Meta and Patches module

The coach workspace shows the supported pro draft range by patch, role, style and applicable competition rules. Let a coach narrow it to their roster, opponent, side and available pool. For each composition archetype, show core and flexible picks, substitutes, counters, execution requirements and later-map trade-offs. Include viable options supported by the available mechanics and team evidence when pro pick frequency is low. Mark gaps in sample or coverage. Use the same versioned patch and meta evidence in the workspace, draft comparison, plan assessment and action windows.

| Patch assessment criterion | System behavior |
|---|---|
| Verified change and applicability | Version official notes, structured before/after snapshots and hotfixes. Identify affected champions, items, runes and map or objective mechanics where supported. Record source and observed time. Mark unparsed or contradictory changes. Bind a series to its verified competition patch. |
| Material decision impact | Trace the changed mechanic to a draft feature, role, matchup, synergy, power timing, plan dependency or window. Prioritize changes that invalidate a requirement, remove important alternatives or shift a meaningful choice. Explain the affected condition and options. Recheck the impacted aggregates and model applicability. |
| Strength of evidence | On release, show verified mechanics and source-linked hypotheses about how drafts could change. Update observed trends as eligible pro games arrive. Report sample size, cutoff and uncertainty, comparing comparable leagues, sides, rosters and rules where feasible. Keep underpowered or mismatched cases unresolved. Enable numerical forecasts only when the model is admitted for the target patch and domain. |

An officially verified mechanical change can trigger an immediate check of a concrete prerequisite. An emerging pick/ban, composition or objective-timing trend requires relevant observations. Keep the evidence available as of the decision and retain the prior explanation for historical replays.

**Delivery sequence.** Start with the controlled two-branch case. Next verify one patch pair and a small admitted comparison cohort. Then add point-in-time blind/flex, pick-order profiles and conditional late-map Fearless evidence. Broaden and schedule sources after these outputs reproduce from their manifests. Add SoloQ only as a separately labeled signal once the source and project use are approved. Minimap and scrim review belong to the replay track after telemetry and rights checks. [P11](PRODUCT_SPECIFICATION.md#p11-meta-and-patches) · [Research protocol](RESEARCH_PROTOCOL.md)

**Source choices.** Extend the existing Riot catalog. Use semantic diffs of versioned inputs and verify the competitive version from event evidence. Oracle's Elixir and Leaguepedia are candidates for complementary aggregates and draft order after a coverage, identity and terms audit. CommunityDragon can expose candidate fields for review. Access to GRID Central Data and delayed Series State does not establish archival or event-telemetry entitlement. [Data architecture](DATA_ARCHITECTURE.md)

**Patch acceptance.** A known patch pair and sample matches produce a repeatable diff, correct match-to-patch assignment, one affected plan or window and one unaffected comparison. Verify visible distinctions between an official change, an early hypothesis and a later observation. Exercise a late Data Dragon release, unknown tournament patch, hotfix, insufficient support and restart. Check that the draft-range view and plan assessment use the same patch context, preserve historical cutoffs and keep unsupported forecasts unavailable. [Data architecture](DATA_ARCHITECTURE.md)

### Continuous improvement of the mathematical core

Automatically queue new admitted games and changed patches for feature refresh, drift checks and candidate evaluation. Bind every run to dataset and feature versions, as-of cutoffs, code, target, calibration and exact patch domain. Detect distribution or coverage changes and open a recalibration or retraining candidate when the registered policy calls for it. Use block splits by time and complete series, keep final test series beyond training and tuning, and replay decisions with the information available at the time. Use rolling future holdouts for later versions and preserve the original evaluation. Verified outcomes become labels after they are available. Coach feedback is a separate signal and coach acceptance alone does not prove that an action worked.

Compare the candidate to the production model where admitted and to a simple task baseline. Preregister the primary score, useful gain, minimum coverage, subgroup guardrails and service budget. Use calibration and proper loss for win/event estimates, legal-mask ranking quality for draft, and usable lead time and error rates for action windows. Check relevant patch, league and side breakdowns as well as aggregate scores. Evaluate in shadow mode with the current serving path. Apply existing model admission gates and independent review before promotion. Record failed runs and keep their artifacts for diagnosis.

Version promotion and rollback in the registry. Production forecasts require a version admitted for the exact target and domain. For an unsupported patch or failing quality/availability gate, use an applicable previously admitted version or show descriptive results and plan-based options with an explicit reason for unavailable forecasts. Prior decisions keep their original model, data and evidence. The coach continues to activate plans. Acceptance is an end-to-end run from automatic intake through candidate comparison, blocked promotion on a failed gate and a verified rollback or fallback. [Mathematical core](MATHEMATICAL_CORE.md) · [Research protocol](RESEARCH_PROTOCOL.md)

### Deployment and operator guide before submission

Deliver a tested setup guide that a new operator can follow on a clean persistent host. Document runtime and storage prerequisites, one-time GRID credential provisioning, the Riot public source URLs, allowed tournaments/series scope, polling and backfill configuration, and how to confirm successful first ingest. Include deployment and restart commands, feed and model health views, alerts for a gap or expired credentials, secret rotation, backup/restore, rollback and recovery without manual data uploads. Include a separate quick start for the offline judge scenario.

Record a 24-hour unattended acceptance run on the configured host, with the environment and actual sources named. Prove unattended discovery and import of eligible new input, patch refresh, and resumption after a controlled outage without lost or duplicate records. Exercise rate limits, temporarily unavailable data, expired authorization, a dropped connection and stale state. Staging fixtures can trigger rare events during failure tests. Record the real-source events that arrived and which external paths still await coverage or entitlement. Ask an operator unfamiliar with the setup to complete first configuration and restore from the guide before public handoff.

### Competition presentation

Record an English 2:50 walkthrough of one independently created two-map scenario, tagged `SYNTHETIC` and `REPLAY`. Frame the task as Cloud9 draft preparation within Category 2 and use fictional teams and observations in the example. Use the same scenario for the judge-accessible build. Keep authorized historical verification local, and include any real-source excerpt in public materials only after its disclosure has been cleared.

| Video time | What the jury sees |
|---|---|
| 0:00–0:15 | One coaching objective and the series workspace. |
| 0:15–1:10 | Open the coach's draft idea. Compare two legal branches and their later pools. Show how one fictional patch change affects the choice. |
| 1:10–1:25 | Map plan. Confirm the draft, show the win condition and fallback, then activate the plan. |
| 1:25–1:55 | Action window. Start visible local replay, show a concrete recommendation when its prerequisites hold and its withdrawal when one changes. |
| 1:55–2:30 | Adaptation. Confirm the review, inspect the plan diff and its source facts, activate the revision and start the next map's draft with the updated pool. |
| 2:30–2:50 | Show one verified contribution to a coach decision, the judge quick start and one actual JetBrains example. Link the evidence sheet, operations guide and workflow story separately. |

Prepare the public repository with an open-source license and run instructions, a working judge-accessible build, the public YouTube video under three minutes and the actual JetBrains evidence. Use the journal to document agent handoff, Junie findings, the fix and verification. Attach the evidence table and a reproducible evaluation recipe. Show patch-aware automatic ingestion and recovery in the working build or supporting evidence when verified. Present completed results with their scope and list pending evaluation separately. The official deadline is **January 12, 2027 at 21:00 Kyiv time**. [Hackathon scope](HACKATHON_SCOPE.md) · [Official rules](https://cloud9.devpost.com/rules) · [Submission specifics](https://cloud9.devpost.com/details/submission-specifics)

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

**Work.** Execute H01–H06 and additional questions under [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md). Separate win forecasts, event forecasts, kills and candidate evaluation. Check baselines, chronological/series splits, calibration, coverage, robustness and computational cost. Link results to immutable configuration and dataset/model versions. Implement the scheduled candidate lifecycle, comparison, admission and rollback described in the current delivery roadmap.

**Readiness evidence.** Every admitted result states its task, validation data and abstention boundary. Negative results are documented too; they may justify a descriptive mode or another model.

**Boundary.** This roadmap assigns no arbitrary minimum accuracy, acceptable error or sample size. Task-specific parameters are fixed before the relevant evaluation. Better prediction alone does not prove a recommendation's causal effect.

### W13. Permitted Modes, Export and Operations

**Work.** Apply server-side capability, perspective and export policies. Implement available export formats, public role, secret management, rate limiting, health/observability, long-computation budgets, recovery and permitted backups. Connect live/scrim adapters after source and use conditions are verified. DELAYED_ANALYSIS shows actual or unknown delay. Deliver scheduled GRID intake, Riot patch tracking, operations health and an independently tested operator guide as defined in the current delivery roadmap.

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

Start with schemas, synthetic rules, reducer/replay, plans and UI while auditing the real source in parallel. Forecast validity, a trained policy, a connected permitted live feed and decision effectiveness are checked as their stages mature. They remain part of the full product and are not prerequisites for writing the first integrated implementation.

## v0.3 — Methodological Dependency Clarifications

Before implementing a feature or model, record the coaching question, target, horizon, field availability and comparison criterion in [DECISION_METHODOLOGY.md](DECISION_METHODOLOGY.md). Priority follows necessity for a connected coaching scenario and verifiability of the result.

The data/context foundation includes recursive feature schemas, event/availability chronology checks, UTC-normalized cutoffs, provider-scoped identity and structured lineup fingerprints. These requirements neither introduce new data sources nor confirm actual coverage. Proposed API/Data Audit/Live Core cases execute after their code exists.

The modeling stage separately requires a baseline, paired ablation, full coverage report, support checks and immutable prediction records with outcomes joined later. Evaluate timing over predefined decision opportunities, including abstention and missed windows. Model admission does not follow from passing technical unit checks.

## v0.4 — Accepted Startup Decisions and English Baseline

Preserved W01–W14, R1–R6 and the readiness-review history. Linked accepted ADR-001–ADR-007 and planned E01–E12 tasks; reconciled the four formerly open contract ambiguities with their v0.4 owning specifications. The English repository baseline and agent navigation prepare implementation. Executable schemas, the first integrated fixture, application checks, real-source audit and model validation remain open.
