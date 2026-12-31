# Hackathon Scope & Demonstration Readiness

[Judge walkthrough](../README.md#two-minute-judge-walkthrough) · [AI workflow story](../AI_SHOWCASE.md) · [Methodology and data boundaries](METHODOLOGY.md)

**Kairon Rift — Competitive Strategy Intelligence** · v0.8 · 2026-12-05

**Status:** competition scope and later presentation requirements. The local synthetic series workflow, timed replay and bounded historical observer have recorded evidence. The current development priority is the professional corpus, mathematical core and staff workspace. The presentation follows a measured product slice. [Roadmap](IMPLEMENTATION_ROADMAP.md) · [Project state](PROJECT_STATE.md)

## 1. Purpose and document boundary

Kairon Rift is a broad adaptive strategy system. Its competition demonstration must make its value to a Cloud9 coach verifiable: how history and draft form series intent, how observations change action conditions, and how a completed map refines the next plan. Replay, timing, review and Research Lab support this cycle and remain part of the product.

Published conditions permit an entrant's own professional coaching/analytics innovation. We interpret that as permitting a broad product with explicit category alignment; this is our reading of the text, not an organizer ruling. Demonstration planning selects evidence order and the readiness level of each claim. It does not impose an architectural ceiling or prohibit further functions.

## 2. Verified competition requirements

The submission rules and specifics were rechecked on 2026-12-02. Recheck primary sources before submission.

| ID | Requirement / condition | Source |
|---|---|---|
| C01 | Working application using at least one JetBrains tool; an existing project needs substantial updates after 2026-11-17, beyond documentation/bug fixes | [Overview](https://cloud9.devpost.com/), [Rules](https://cloud9.devpost.com/rules) |
| C02 | Category 2: demonstrate useful Cloud9 draft preparation; own coaching/analytics innovation permitted; GRID optional | [Submission Specifics](https://cloud9.devpost.com/details/submission-specifics) |
| C03 | Public GitHub/GitLab/Bitbucket repository, open-source LICENSE and run instructions | [Overview](https://cloud9.devpost.com/) |
| C04 | Working website demo or judge-accessible build; functionality/JetBrains and methodology explanations; English or translation | [Overview](https://cloud9.devpost.com/), [Rules](https://cloud9.devpost.com/rules) |
| C05 | Public YouTube video; Rules specifies less than three minutes | [Rules](https://cloud9.devpost.com/rules) |
| C06 | Deadline: 2027-01-12, 11:00 PST / 21:00 Kyiv | [Schedule](https://cloud9.devpost.com/details/dates) |
| C07 | Initial theme/JetBrains screening, then five equally weighted criteria: implementation, design, impact, idea, presentation | [Rules](https://cloud9.devpost.com/rules), [Overview](https://cloud9.devpost.com/) |
| C08 | Optional AI Workflow Story: direct URL to a case study/video about the actual role of a JetBrains IDE, Air or Junie | [Overview](https://cloud9.devpost.com/), [Submission Specifics](https://cloud9.devpost.com/details/submission-specifics) |

These are official primary sources. Check remaining eligibility and rights conditions in the full Rules; this document does not replace them. The competition deadline is not an agreed internal team schedule.

**Development setup clarification, 2026-11-30.** The owner requested a private repository during development and English-only repository content. Public visibility and an appropriate open-source license are submission release gates, not claims about the current repository. At least one qualifying JetBrains tool is required; using every tool or a specific IDE is not required. The selected practical workflow is described in [JETBRAINS_WORKFLOW.md](JETBRAINS_WORKFLOW.md).

## 3. Kairon Rift alignment matrix

This table is our design interpretation and evidence plan, not additional organizer requirements.

| Connection | What Kairon Rift demonstrates | Evidence to obtain | Current state |
|---|---|---|---|
| C02 → P01/P02 | Opponent preparation considering the team's own capabilities | Selected workspace, reproducible tendency, filters and evidence | Multi-match tendency with traceable evidence pending |
| C02 → P03/P04 | Concrete draft decision and series consequences | Working pick/ban, legality check, branch comparison, next-map pool | Two legal branches and pool consequences verified on fictional series. Professional cohort admission remains open |
| C02 → P05/P06 | Composition connected to execution plan | Conditional evidence-based plan, lead time, win conditions, alternative | Explicit activation after branch selection verified on fictional cases. Professional decision assessment remains open |
| Planned scope → P11 | Explain how a verified patch affects a pick or a timing | One controlled case tied to the coach’s plan | Fictional dependency verified. Professional patch and role coverage require separate admission. |
| Product concept → P07/P08 | Continuous current/next-map adaptation | Replay window change, saved decision, review, proposed/activated revisions | Synthetic window, review and carryover verified. Timed archive playback is verified within the admitted observer scope |
| Credibility → P09 | Clear boundary between verified and research output | Model/data versions, admission report or explicit descriptive-only mode | Descriptive observer evidence admitted in scope. Forecasts and coach benefit unverified |
| C01 | Actual engineering contribution and JetBrains workflow | Dated commits/diffs, completed task, tool and verification | JetBrains IDE and Air/agent work recorded in the journal. Public example pending |
| C03/C04 → P10 and release | Reproducible startup and permitted publication | Repository, build/demo, permitted assets, instructions, clean-start check | Private candidate verified. Judge handoff and owner-approved publication pending |
| C05/C07 | Understandable demonstration of a working cycle | Recorded route matching the available application and claims | Not recorded |
| C08 | Verifiable process narrative | [AI_WORKFLOW_LOG.md](../AI_WORKFLOW_LOG.md), actual artifacts, final public story | Workflow journal records engineering and planning checkpoints. Public case study pending |

Working means observable application behavior. A specification or screen mockup proves a design choice, not a functioning scenario.

## 4. Demonstrating the broad product

The demonstration follows three connected horizons: **series intent → map plan → concrete action window**. Feeding a map's result back to the series plan makes adaptation visible. Individual screens are used to explain a change in the coach's decision.

**Approved demo route, 2026-12-02.** Run a local timed event replay from a versioned fixture through the server-side observer and keep the replay clock and source label visible. The judge build and the video use the same independently created, two-map `SYNTHETIC` scenario. Authorized historical GRID archives are used for local source verification. Public real-source excerpts require disclosure clearance. The demo runs without provider credentials or match availability. [Live core](LIVE_CORE.md)

In the planned story, the coach opens a prepared idea for the series, checks one opponent tendency and compares two legal draft branches with their later pools. One fictional patch change affects a pick dependency or timing. The coach activates a plan and starts replay. When a timing prerequisite changes, the system explains the consequence and offers a supported alternative. After confirmed map completion, new evidence and an updated pool support a next-plan revision. The coach inspects the diff and activates the selected intent.

This example makes no claim about real matches or model accuracy. Select the actual series, pattern, consequences and rules version after [DATA_AUDIT.md](DATA_AUDIT.md). If data does not support the selected episode, choose another supported episode while preserving the adaptive cycle.

In each part of the walkthrough, name the coach's choice, evidence, trade-off and selected action. Use [PA24–PA28](PRODUCT_SPECIFICATION.md#11-end-to-end-acceptance-scenarios) and the controlled patch-change portion of PA29 to verify the demonstration. Test the transition to an observed professional trend separately with eligible data. Report an assessed contribution to coach decisions within the scope supported by H06.

Other capabilities may be explored in the application/repository during longer review. The video limit does not require listing every module; it requires a clear causal and temporal relationship between shown user actions.

Use the bounded, fictional patch-plan dependency on the judge route. Fictional BO3 and BO5 scenarios have verification records. Professional patch comparison requires field-level evidence. Public statements about observed meta changes require eligible data, an explicit denominator and source permission.

## 5. Capability readiness and permitted claims

| Capability state | What may be shown | What must remain explicit |
|---|---|---|
| Specification / proposed | Specification, schemas, concept | Implementation unverified |
| Implemented, behavior verified | Interactive scenario and technical-check results | User effectiveness/prediction quality may remain unverified |
| Descriptive analytics | Reproducible frequencies, legal alternatives, explicit plan conditions | Observation does not prove action effect |
| Research model | Method and results of an admissible experiment | Candidate may not be admitted for user recommendations |
| Admitted model | Forecast for a specified task/applicability scope | Uncertainty, coverage, version and limits retained |
| Evaluated user benefit | Actual study with method | Generalization limited to participants, tasks and conditions |

This table defines statuses, not a new organizer procedure. The alignment matrix and dated implementation roadmap track the evidence status of each capability. Numerical promotion thresholds belong to [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md); this document invents no minimum accuracy or improvement.

## 6. Conditions for an evidence-based demonstration

| Gate | Condition | Evidence | Action if unverified |
|---|---|---|---|
| HG01 | Source, rights and public-data scope known | Source/export audit | Use independently created, explicitly synthetic fixtures for mechanics; make no real-tendency claim |
| HG02 | Ruleset selected/formalized | Verifiable specification and reference sequences | Clarify rules before claiming Fearless correctness |
| HG03 | Shared context consistent | One context/hash in connected scenario; stale-response checks | Resolve mismatch before recording an integrated scenario |
| HG04 | Evidence reproducible | Admissible source matches/events, filters, denominator, cutoff | Remove unsupported factual wording while retaining a labeled example |
| HG05 | Plans/decisions have history | Original version, proposal, coach response, separate execution observation | Do not equate interface clicks with team execution |
| HG06 | Timing affects action | Window opening/closure/invalidation changes proposal validity | Show implemented condition monitoring; do not promise missing forecasts |
| HG07 | Replay respects time/perspective | Prefix/correction/seek checks; explicit REPLAY label | Do not present replay as live or as coach-available information without verification |
| HG08 | Between-map adaptation closes the cycle | Confirmed outcome → pool/evidence/beliefs → revision → activation → next draft | Remove inconsistent manual data transfer before claiming automatic continuity |
| HG09 | Numerical estimate admitted | Task/version/sample report | Use explained DESCRIPTIVE_ONLY/NO_RECOMMENDATION |
| HG10 | Demo reproducible and accessible | Clean start, links, public role, understandable recovery | Fix access/run instructions before submission |
| HG11 | Development history supported | Actual JetBrains/AI journal, changes and checks | Leave unsupported fields unconfirmed instead of inventing a plausible story |

Descriptive-only behavior preserves the goal of full models. It defines honest interface behavior until the required evidence exists. Data restrictions must not be hidden behind artificially precise percentages.

## 7. Demonstration data and provenance

For the judge build, version the fictional two-map fixture and its rules so the replay is repeatable. For historical verification, select audited and authorized input. Teams, rosters, patch, format, applicable ruleset, draft order and event availability must be known for claims that rely on them. Add telemetry only after coverage checks.

Every screen/export distinguishes:

- Real authorized historical evidence.
- Model result with version/admission.
- Independently created synthetic illustration.
- Manual coach assumption.

A synthetic fixture can establish transition/interface mechanics. It cannot establish Cloud9 tendencies, ban effects, forecast quality or real-tournament compliance without a separate rules check. Selecting Cloud9 in a workspace does not make synthetic values its real statistics.

Publishing original code does not grant permission to publish third-party datasets or restricted models. Review demo/repository contents against [DATA_ARCHITECTURE.md](DATA_ARCHITECTURE.md) and [COMPETITIVE_INTEGRITY.md](COMPETITIVE_INTEGRITY.md). Do not commit archives or credentials for judging convenience.

## 8. Video route — target duration 2:50

The internal 2:50 target leaves margin below C05. This is an editing/verification plan, not an existing video. Intervals include transitions and brief explanations.

| Time | Frame content | Intended understanding |
|---|---|---|
| 0:00–0:15 | Coaching task, series workspace, three plan horizons | Preparation, timing and series adaptation are connected |
| 0:15–0:40 | Coach's prepared idea, one opponent tendency, evidence expanded | Why the plan deserves assessment in this series |
| 0:40–1:10 | Two legal draft branches, their later pools and one fictional patch impact | How patch and series constraints affect the draft choice |
| 1:10–1:25 | Confirmed draft, win condition, fallback, coach activation | A specific draft produces an active map plan |
| 1:25–1:55 | Labeled local replay, action window, prerequisite change and withdrawal | Timing determines whether the advice still applies |
| 1:55–2:30 | Confirmed map review, evidence-linked plan diff, coach activation, next draft and updated pool | The coach can trace how the previous map changes the next |
| 2:30–2:50 | Evidence behind one material coaching decision, judge quick start and one actual JetBrains example | Where to verify the decision evidence, application and workflow |

Between-map adaptation receives a continuous segment because it is central to the concept. Estimate changes, proposed revision and coach activation must be visually distinguishable; otherwise the workflow may appear to be manually prepared pages.

Editing may fit the duration, but must not conceal manual data substitution or suggest an unimplemented function works. Label acceleration and synthetic fixtures. Describe probability accuracy and coach benefit only at the level supported by actual results.

## 9. Submission materials plan

| Kairon Rift material | Content | Readiness evidence |
|---|---|---|
| Repository/release | Source, license for original code, authorized assets, instructions, dependencies | Startup verified from the published state |
| Demo/build | Coherent demonstration workspace and judge-accessible role | Link opens; scenario runs without developer secrets |
| Project description | Problem, user, adaptive cycle, implemented capabilities, JetBrains contribution | Claims match application/evidence |
| Methodology and decision effectiveness | Sources, temporal limits, rules, model assumptions and paired decision evidence for series intent, map plan, action window and review | Show the decision, material evidence, judged relevance and feasibility, denominator, benefit and errors at the observed scope. Record reviewer roles and findings. |
| Operator guide and update evidence | One-time setup, approved GRID and Riot sources, unattended ingestion, patch analysis, model monitoring and recovery | Independent setup and restore, unattended-run record, observed update and source coverage. Provide credential-free judge quick start. |
| Main video | Section 8 route with English explanation/translation | Duration/access/release consistency checked |
| AI workflow story | Selected supported journal episodes | Separate direct URL and actual tooling artifacts |

For existing Kairon Rift code, establish the initial state and substantial C01 changes. Report mechanism correctness, assessed decision quality and predictive validity at the scope of their respective evaluation. Competition development is evidenced by concrete working-application changes and their verification. [Delivery and evaluation roadmap](IMPLEMENTATION_ROADMAP.md)

## 10. Submission and quality risks

Formal readiness, research validity and presentation quality are different evidence types. Successful startup does not establish calibration; calibration does not establish coach benefit; clear presentation does not replace a working application.

Main risks for a broad product are inconsistent module versions, disconnected screens without a closed cycle, unsupported numerical promises and invisible coach decisions. Shared contracts and integrated acceptance address them while preserving the mission.

Permission for additional capabilities does not remove the need for concrete draft assistance. Demonstrate C02 directly and explain replay/review's connection to the next draft in the same route. Do not calculate invented probabilities of acceptance or winning the competition.

## 11. Open decisions and next review

Select the real/synthetic demonstration basis, historical series, verified ruleset, public-data scope, implemented function set, admitted model outputs, JetBrains tool/evidence and demo hosting approach.

Mark readiness only after obtaining results. [IMPLEMENTATION_ROADMAP.md](IMPLEMENTATION_ROADMAP.md) orders dependencies; [AI_WORKFLOW_LOG.md](../AI_WORKFLOW_LOG.md) records completed work. Before submission, recheck C01–C08 in official sources, release access and video/application consistency.

## v0.3 — Demonstrating decision logic

Explain the connection to victory through [DECISION_METHODOLOGY.md](DECISION_METHODOLOGY.md): plan objective, specific constraint, timely preparation, alternative and reassessment after new information. Show numerical forecasts only after task-specific model admission. A synthetic equal-kills/different-resources-and-windows example may illustrate interface mechanics but cannot prove predictive accuracy or advice benefit.
