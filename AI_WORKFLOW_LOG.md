# AI Workflow Log — Rift Oracle

**Project:** Rift Oracle — Competitive Strategy Intelligence  
**Competition:** Cloud9 x JetBrains: Sky's The Limit Hackathon 2026, Category 2 (LoL)  
**Additional award:** Best AI-Powered Workflow Story  
**Started:** 2026-11-30  
**Last updated:** 2026-11-30  
**Log version:** 0.11  
**Date convention:** Europe/Kyiv; entries use the session date when exact activity timestamps were not recorded.  
**Status:** Active working evidence log. This is not yet a final bonus-prize case study.

## 1. Purpose and evidence boundary

This log records the work actually performed with AI assistance: the task, inputs, AI contribution, human direction, output, verification, limitations and measurable effect where available. It is the source material for a later concise AI workflow story.

The existing project specifications were supplied by the project owner. Their original v0.1 versions were reviewed and retained as the baseline; subsequent work extended them into v0.2 and the current v0.3 specifications. AI did not author their supplied original versions. Their authorship and earlier development history have not been independently established.

The project specifications describe intended behavior. Reading a specification does not establish that an application, model, integration or performance result exists.

The recorded work covers competition research, documentation discovery and authoring, methodological review, private repository preparation, the first connected synthetic implementation, independent code review, executed contract/PostgreSQL/browser checks, and the first pinned GRID acquisition, staging and structural audit. No trained coaching model, real-source coaching integration, coach study or JetBrains work session has been validated in this conversation. Historical entries retain their original evidence boundaries.

## 2. Recording rules

- Add an entry after each meaningful completed work unit. Planned work belongs in the separate backlog.
- Use stable entry IDs. Correct an earlier entry through a dated amendment that explains the correction.
- Record a concise task or prompt summary and the relevant inputs; do not record private internal reasoning.
- Name only tools actually used. Record a product/version or model identifier only when it is observed.
- Distinguish a user instruction from the user's acceptance of an AI proposal. Do not treat silence as acceptance.
- Link to the resulting document, diff, commit, test report or experiment when it exists.
- Separate verification of a document from verification of implementation or model quality.
- Record failed attempts, rejected suggestions, corrections and negative findings when relevant.
- Keep estimates separate from measured results. Do not invent hours saved, quality improvements, model accuracy or win-rate gains.
- Do not include credentials, restricted match data, private scrim content or unpublished personal information.
- Preserve uncertainty, provenance, temporal cutoffs and the distinction between observed evidence, model estimates and causal evidence.
- Before preparing a public submission, replace internal-only evidence references with deliberately published artifacts and review their contents.

## 3. Current verified status

| Area | Status as of 2026-11-30 | Evidence boundary |
|---|---|---|
| Contest and category review | Completed | Official overview, submission specifics, rules, schedule and GRID starter README reviewed in this conversation |
| Project folder discovery | Completed | Existing Google Drive folder titled Rift Oracle located |
| Initial project document review | Completed | All six Markdown files listed in Section 4 read in full |
| Cross-document analysis | Completed | Product/scope, mathematical and event/replay reviews reconciled |
| Existing specification edits | English baseline and implementation reconciliation | Earlier Drive specifications remain planning history; current entry points distinguish synthetic application, source tooling and the full design |
| New documentation | English baseline, startup guides, and implementation records | Current route coverage, contract generation and executed verification supplement the full specifications |
| AI workflow journal | Updated to v0.11 | First implementation, executed checks, private publication/merges, real-source audit, concrete review corrections and remaining evidence gaps recorded |
| Development-readiness review | Completed and owner-approved | The owner subsequently authorized development; executable schemas, fixtures and runtime now exist |
| English repository and first implementation | Merged into private main after explicit owner authorization | PR #1 is merged; its resulting tree exactly matched the verified 116-file implementation tree |
| GRID source-tooling publication | Merged into private main after explicit owner authorization | PR #2 is merged; its resulting tree exactly matches the verified 132-file source milestone |
| Rift Oracle code and application verification | Synthetic slice plus source tooling implemented and checked | Current Python suite: 133 tests and 32 subtests. Earlier generated-contract/client/browser evidence remains scoped to the synthetic app; no full-product or model-quality claim |
| GRID acquisition / staging / field audit | Bounded milestone completed | Pinned 13-file sample; complete LoL metadata and three complete event feeds. Source-backed gameplay and model admission remain open |
| Model training, calibration or measured improvement | Not performed | H01–H06 remain proposed research hypotheses |
| JetBrains IDE / Air / Junie evidence | Not yet recorded | No observed product use, screenshots, configuration or session records supplied |
| Time saved or coach benefit | Not measured | No baseline, timing study or user test collected |

## 4. Input evidence register

### Official competition references

- **C01 — Competition overview:** https://cloud9.devpost.com/
- **C02 — Submission specifics:** https://cloud9.devpost.com/details/submission-specifics
- **C03 — Official rules:** https://cloud9.devpost.com/rules
- **C04 — Schedule:** https://cloud9.devpost.com/details/dates
- **C05 — Official GRID starter repository and README:** https://github.com/cloud9esports/stl-hackathon-2026-grid-starter

These pages were reviewed on 2026-11-30. Requirements may change; recheck relevant requirements before submission.

### Project documents

All six reviewed documents were in the existing Rift Oracle Google Drive folder and were marked v0.1, dated 2026-11-30.

| Evidence ID | Document | Main content reviewed |
|---|---|---|
| D01 | PRODUCT_VISION.md | Mission, users, pre-match/live/post-match cycle, human control, value criteria, project horizons |
| D02 | STRATEGIC_FOUNDATION.md | Strategic ranges, series objective, conditional actions, timing windows, opponent context, H01–H06 |
| D03 | PRODUCT_SPECIFICATION.md | Coach workflow, P01–P10, interface, proposed API, non-functional goals |
| D04 | DATA_ARCHITECTURE.md | Source status, audit plan, provenance, point-in-time data, storage layers and proposed stack |
| D05 | MATHEMATICAL_CORE.md | M01–M09, baselines, draft and series modeling, result contract, validation and abstention |
| D06 | LIVE_CORE.md | Event processing, state, clocks, replay, visibility, freshness, model integration and LC01–LC12 |

The six documents are the evidence for intended architecture, not proof of implementation.

### Additional references checked during v0.2 authoring

- **C06 — GRID starter data license:** https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/main/LICENSE.md
- **C07 — Riot, How to Play:** https://www.leagueoflegends.com/en-us/how-to-play/
- **C08 — Riot Developer General Policies:** https://developer.riotgames.com/policies/general
- **C09 — Riot League of Legends developer documentation and game-integrity policy:** https://developer.riotgames.com/docs/lol
- **C10 — Games of Legends, supplied by the owner as a comparison:** https://gol.gg/esports/home/

Checked on 2026-11-30. C10 establishes the visible statistics/analyst offering; it does not substantiate a market-share claim or establish that all competing products lack predictive features. Policy and license interpretation is documented in [COMPETITIVE_INTEGRITY.md](docs/COMPETITIVE_INTEGRITY.md); no general authorization for a live deployment is inferred.

### v0.2 output register

The six D01–D06 files now have expanded v0.2 specifications. Ten new documents complete the current design package: [README.md](README.md), [SYSTEM_ARCHITECTURE.md](docs/SYSTEM_ARCHITECTURE.md), [STRATEGIC_AGENT.md](docs/STRATEGIC_AGENT.md), [API_CONTRACTS.md](docs/API_CONTRACTS.md), [DATA_AUDIT.md](docs/DATA_AUDIT.md), [FEARLESS_RULES.md](docs/FEARLESS_RULES.md), [RESEARCH_PROTOCOL.md](docs/RESEARCH_PROTOCOL.md), [COMPETITIVE_INTEGRITY.md](docs/COMPETITIVE_INTEGRITY.md), [HACKATHON_SCOPE.md](docs/HACKATHON_SCOPE.md) and [IMPLEMENTATION_ROADMAP.md](docs/IMPLEMENTATION_ROADMAP.md).

The v0.2 package comprised sixteen design/index documents plus the log. The current v0.3 package adds [DECISION_METHODOLOGY.md](docs/DECISION_METHODOLOGY.md) and comprises seventeen design/index documents plus this v0.4 log. Historical WF entries retain the evidence boundary of their work unit; current wording follows the project owner's documentation scope.

## 5. Completed workflow entries

### WF-001 — Competition requirements research

- **Date:** 2026-11-30
- **Human direction:** The project owner supplied the LoL category description and requested an initial study of the competition.
- **Inputs:** Supplied brief; C01–C05.
- **Tools actually used:** ChatGPT; web retrieval of official pages; an independent AI-assisted review of the supplied brief.
- **AI contribution:** Compared the supplied excerpt with the full category page and global requirements; distinguished mandatory deliverables from optional blueprints and stretch capabilities; identified the need to demonstrate a concrete Cloud9 draft-preparation capability.
- **Output:** A Russian-language briefing in the conversation covering the category, GRID optionality, JetBrains requirement, judging criteria, submission materials and deadline.
- **Verification:** Claims about the competition were checked against its official pages. The starter repository documentation was read; match archives were not parsed.
- **Findings retained:** A useful draft capability is central; use of at least one JetBrains tool is required; GRID and a live draft win-probability model are optional; illustrative Sejuani percentages are not empirical project results.
- **Human decision:** The subsequent user instruction identified the existing project documentation as the next source to study. No technical stack or implementation scope was approved in this step.
- **Limitations:** No dataset coverage verification, implementation or predictive validation.
- **Measured effect:** Not measured.

### WF-002 — Project folder discovery and complete document reading

- **Date:** 2026-11-30
- **Human direction:** Locate the Rift Oracle folder on Google Drive, study what exists first, establish development context, and prepare to extend the documentation. The user also requested AI_WORKFLOW_LOG.md.
- **Inputs:** Existing Rift Oracle folder; D01–D06.
- **Tools actually used:** ChatGPT; Google Drive connector; local text-processing tools for a temporary review copy and link inventory.
- **AI contribution:** Located the folder, inspected file types and contents, read all six Markdown documents and mapped their responsibilities.
- **Output:** A complete document inventory and a shared understanding of the four components: Data Core, Live Core, Mathematical Core and Strategic Agent.
- **Verification:** Reviewed full document text, not only titles or search snippets. Matched internal Markdown references against the six-file inventory.
- **Findings retained:** The project is a coach-controlled strategic decision-support platform; the contest workflow prioritizes preparation, draft/Fearless planning and bounded replay; implementation and research results are explicitly unconfirmed.
- **Human decision:** Reading and review were explicitly authorized. No claim is made that the user accepted every resulting recommendation.
- **Limitations:** The review establishes what is documented, not what is implemented. No access to an unseen codebase or earlier work history is implied.
- **Measured effect:** Not measured.

### WF-003 — Cross-document architecture and methodology review

- **Date:** 2026-11-30
- **Human direction:** Build sufficient understanding to continue and improve the documentation.
- **Inputs:** D01–D06 and the verified contest context from WF-001.
- **Tools actually used:** ChatGPT; independent AI-assisted reviews of mathematical methodology, live/replay contracts, and product scope; local reference checks.
- **AI contribution:** Compared the component responsibilities, research gates, scope statements, result contracts and replay rules; reconciled the reviewers' findings.
- **Output:** The review findings below and a proposed order for documentation development.
- **Verification:** Findings were checked against named document sections and the actual folder inventory. Proposed additional documents were distinguished from existing broken references.
- **Human decision:** Recommendations are pending project-owner review. They are not silently promoted into approved requirements.
- **Limitations:** This is a specification audit. No application behavior, statistical result or actual latency was tested.
- **Measured effect:** Not measured.

**Missing documents already referenced by the specifications:**

| Missing document | Existing references |
|---|---|
| HACKATHON_SCOPE.md | PRODUCT_VISION.md; PRODUCT_SPECIFICATION.md |
| RESEARCH_PROTOCOL.md | STRATEGIC_FOUNDATION.md; MATHEMATICAL_CORE.md |
| STRATEGIC_AGENT.md | PRODUCT_SPECIFICATION.md; LIVE_CORE.md |
| COMPETITIVE_INTEGRITY.md | MATHEMATICAL_CORE.md; LIVE_CORE.md |

AI_WORKFLOW_LOG.md was separately requested by the user and is initialized by WF-004.

**Substantive findings for the next documentation stage:**

1. **Scope:** P01–P10 all have MVP acceptance language, while model and replay documents contain conditional P0/P1/P2 capabilities. Create one explicit release scope and capability/gate/fallback matrix.
2. **Data:** A real field and coverage audit is still required. The documentation must not promise warding, position, item or level analysis before confirming the relevant data.
3. **Fearless:** Define a versioned ruleset and legal transitions for the chosen competition format; distinguish pick history from ban history and preserve role uncertainty.
4. **Mathematics:** Clarify eligible-opportunity denominators in M02, the unit of action/transition in M05, and the shared uncertainty vocabulary. The current text correctly treats these as research work.
5. **Async contracts:** Align InferenceRequest and ModelResult correlation metadata, including state/generation, plan, visibility and policy context.
6. **Replay:** Specify availability-aware checkpoints and corrections; distinguish event time from when an observation or correction became available.
7. **Visibility and identity:** Bind visibility to a team or observer perspective; define the content included in deterministic state hashes separately from session identity.
8. **Recommendations:** Specify recommendation IDs, transitions, expiry, replacement/revocation, human actions and deterministic explanations without an LLM.

**Principles to preserve:**

- Coach control and a series-level strategic objective.
- No look-ahead; unknown values remain unknown.
- Separate observed facts, model estimates and causal claims.
- Validation and abstention gates before predictive claims.
- Useful fallbacks when a model is unvalidated or data is insufficient.
- Replay clearly distinguished from a real authorized live feed.
- No unmeasured performance or benefit claims.

### WF-004 — Workflow log initialization

- **Date:** 2026-11-30
- **Human direction:** Create AI_WORKFLOW_LOG.md for the additional award and document the work process.
- **Inputs:** Visible conversation history, WF-001–WF-003 and the six-document review.
- **Tools actually used:** ChatGPT; Markdown authoring; file handling and Google Drive delivery.
- **AI contribution:** Created this English-language journal with a provenance boundary, completed entries, evidence register, pending work, JetBrains evidence gaps and a reusable entry template.
- **Output:** AI_WORKFLOW_LOG.md, version 0.1.
- **Verification:** Checked that entries describe performed actions; separated proposed work and unavailable evidence; checked the existing-document inventory and missing-reference list.
- **Human decision:** Journal creation was explicitly requested. The user has not yet reviewed the wording of this initial version.
- **Limitations:** This file is source material for a future case study, not proof of JetBrains use or bonus-prize readiness.
- **Measured effect:** Not measured.

### WF-005 — Broad product concept and contest eligibility assessment

- **Date:** 2026-11-30
- **Human direction:** Before continuing the specifications, assess the concept's suitability for the contest and whether its deliberately broader scope could cause rejection.
- **Owner clarification:** The wider product vision is intentional. Do not treat the contest brief as an automatic upper limit on Rift Oracle's architecture or functionality.
- **Inputs:** D01–D06; current C01–C03; the user's clarification.
- **Tools actually used:** ChatGPT; fresh retrieval and search of official competition pages; an independent AI-assisted product-fit review.
- **AI contribution:** Distinguished category eligibility from judging quality; mapped the planned capabilities to the LoL coaching problem; evaluated how the additional capabilities could strengthen or obscure the demonstrated coach workflow.
- **Output:** A reasoned contest-fit assessment and a proposed requirement-to-evidence mapping for the future submission.
- **Verification:** Rechecked the permission for an original coaching/analytics innovation, the draft-preparation requirement, the initial theme-fit screening and the judging criteria.
- **Assessment:** The published wording supports a broader coaching platform; extra functionality is not identified as a standalone exclusion. The relevant draft-preparation capability must still be demonstrated. This is an interpretation of published requirements, not an organizer ruling.
- **Human decision:** The owner explicitly confirmed the broad vision. Specific presentation recommendations and implementation choices remain proposals.
- **Limitations:** No guarantee of admission or prize outcome; no code or model validation performed. No organizer was contacted.
- **Measured effect:** Not measured.
- **Follow-up:** Preserve the full concept in subsequent documentation; describe the contest demonstration and its evidence explicitly without redefining the whole product as a minimal hackathon tool.

### WF-006 — Owner-approved adaptive product vision

- **Date:** 2026-11-30
- **Human direction:** The owner accepted the preceding recommendations and authorized continuing the documentation. They supplied earlier concept sketches and clarified that mathematical knowledge, current-map observations, previous maps, opponent tendencies, timing, plans and coaching decisions form one continuously adapting mechanism.
- **Inputs:** D01–D06; the owner's new explanation and concept sketches; earlier contest-fit assessment; C07 and C10.
- **Tools actually used:** ChatGPT; web retrieval; Google Drive reads.
- **AI contribution:** Translated the broad concept into three linked decision horizons—series, map and action window—and distinguished automatic factual/forecast updates from a coach's activation of changed strategic intent. Defined how historical and series-local evidence should affect the next recommendation.
- **Human acceptance, rejection or correction:** The broad product scope and human final authority are explicit owner decisions. Detailed schemas, model families, operating policies and implementation thresholds remain proposed engineering specifications.
- **Methodological clarifications:** Total kills, team kills, kill difference, resources and victory are different targets. Correlation does not establish that forcing an additional kill improves the result. The product tracks available evidence and uncertainty rather than claiming complete knowledge of every aspect of a game.
- **Output:** The adaptive-loop principles incorporated throughout the v0.2 package.
- **Verification:** Compared the concept across product, mathematical, live and agent roles. Checked the supplied comparison site without adopting the unverified claim that most coaches use it.
- **Limitations:** This work unit did not inspect application code, import match data or validate a model. The adaptive-loop specification remains a design rather than evidence of implementation or performance.
- **Measured effect:** Not measured.

### WF-007 — v0.2 authoring and independent cross-document review

- **Date:** 2026-11-30
- **Human direction:** Continue and deepen the documentation while preserving the full integrated product vision and documenting the AI-assisted workflow.
- **Inputs and versions:** Six supplied v0.1 specifications, log v0.2, the owner's current clarification and the checked primary references.
- **Tools actually used:** ChatGPT with coordinated AI review/authoring subtasks; local Markdown authoring; Python for document inspection; connected Google Drive reads; web retrieval of the cited primary references.
- **AI contribution:** Extended all six original specifications and wrote ten missing documents. Defined the common DecisionContext, series memory, typed model outputs, timing contracts, recommendation and plan lifecycles, replay semantics, Fearless rule parameters, data audit, research protocol and implementation dependencies.
- **Material design clarifications:** Adaptation of context/posterior beliefs is distinct from global retraining. Conditional model predictions are distinct from causal effects. Selection rates with different eligible choice sets are not treated as a single categorical distribution. Draft-step and map-step transitions are separate. A forecast from an obsolete map, plan, generation or perspective cannot be published into the current context.
- **Independent review actually performed:** Product/API review; mathematical/agent/API review; live/data/API alignment. Existing IDs P01–P10, M01–M09, H01–H06 and LC01–LC12 were retained for traceability.
- **Correction found and made:** The API's draft idempotency wording placed the request-body hash inside the lookup scope while also requiring a conflict for the same key with a different body. The revised contract identifies records by actor, operation, workspace and idempotency key; it stores the canonical body hash separately and rejects mismatched reuse with 409 IDEMPOTENCY_CONFLICT.
- **Output:** Six updated and ten new design/index documents; this log's v0.3 update. [README.md](README.md) provides the full inventory and reading order.
- **Verification boundary:** Cross-document review checks specified behavior and consistency. Proposed fixtures, acceptance cases and research experiments are not marked as executed.
- **Human review status:** The direction is accepted; the owner has not yet reviewed the final wording of the newly authored v0.2 files.
- **Limitations:** No application, trained model, GRID field coverage, latency figure, coach benefit, tournament ruleset or deployment permission was validated by writing these specifications.
- **Measured effect:** Artifact counts and the corrected contract inconsistency are observable outputs. Time savings, accuracy improvements and impact on match outcomes were not measured.

### WF-008 — Documentation checks and saving the v0.2 package

- **Date:** 2026-11-30
- **Human direction:** Complete the approved documentation work in the existing Rift Oracle folder and keep the workflow record current.
- **Inputs:** The sixteen v0.2 specification/index files, this updated log, the retained v0.1 baseline and existing Drive file identities.
- **Tools actually used:** Python for inventory/link/fence/JSON checks; Google Drive metadata, file replacement, upload and full-text readback; local comparison of saved and retrieved contents.
- **Verification actually performed:** All seventeen Markdown files were included in the document check. All relative Markdown file links resolved, code fences were balanced and all five JSON examples parsed. P01–P10, M01–M09, H01–H06 and LC01–LC12 remained present. Independent semantic reviews and the material correction are recorded in WF-007.
- **Concurrent-edit check:** Metadata for the six original files and the existing log matched the fresh review baseline before replacement; no intervening owner edit was detected at that check.
- **Saved output:** Six existing specifications updated in place, preserving their Drive IDs; ten new design/index documents created in the same folder. The README provides both portable relative links and direct Drive links. This log is updated in place separately.
- **Readback evidence:** The sixteen saved specification/index files were fetched again and compared byte-for-byte with their local sources; all matched. The log's own save and readback occur after this entry is finalized.
- **Minor process failure and recovery:** A local publication-manifest checkpoint initially used an invalid patch form and was rejected. The patch was corrected; successful Drive writes were retained and not repeated.
- **Human review status:** The files are ready for the owner's review. Saving them does not assert acceptance of every newly proposed technical detail.
- **Limitations:** This is document validation and delivery. No proposed application acceptance test, dataset audit, model experiment or performance benchmark was executed.
- **Measured effect:** Seventeen Markdown documents in the current package, comprising six expanded originals, ten new documents and the log; five syntactically valid JSON examples. Time savings and downstream implementation or coaching effects remain unmeasured.

### WF-009 — Coaching objective and documentation scope clarified

- **Date:** 2026-11-30
- **Human direction:** Continue development with Rift Oracle's own objective: identify and compare feasible paths toward map and series victory. Keep the documentation and workflow story focused on this product.
- **Inputs:** The owner's clarification and current v0.2 project specifications.
- **AI contribution:** Removed unrelated product-history references from current specifications and the log; rewrote feature/target sections around Rift Oracle's independent coaching questions. Preserved the distinction between kills, resources, map outcomes and series outcomes.
- **Output:** Revised project vision, strategy, research, data, integrity, roadmap and scope wording. Historical statements of unperformed experiments remain unperformed.
- **Verification:** Reviewed all project Markdown files for editorial scope; retained model, hypothesis and acceptance IDs. No false claim of original authorship, completed model validation or measured coaching benefit was introduced.
- **Human acceptance:** The objective and editorial boundary are explicit owner instructions. Newly proposed technical details remain available for review.
- **Measured effect:** Document changes are observable; time savings and outcome improvements are not measured.

### WF-010 — Decision methodology and stricter evidence contracts

- **Date:** 2026-11-30
- **Human direction:** Develop methodology, tools and decisions around the full coaching problem and use useful mathematical and engineering principles where appropriate.
- **Tools actually used:** ChatGPT with independent AI review subtasks; read-only GitHub inspection; local Python analysis and controlled synthetic checks; Markdown editing. These activities did not implement or validate a Rift Oracle coaching model.
- **AI contribution:** Wrote Decision Methodology and refined the separation between state estimation, event prediction, option comparison and causal effect. Defined feature families through a coaching question, target, horizon, availability, missingness and model-use gate.
- **Design improvements:** Added recursive feature schemas; event/availability chronology; UTC-normalized cutoff comparisons; provider-scoped identity; structured role-aware roster fingerprints; selective handling of missing data; coherent joint scenarios; clearly defined support; paired comparisons and full coverage reporting; preregistered decision opportunities including abstentions and missed windows.
- **Independent review:** Numerical/research, data/event and product/API perspectives were examined separately. Candidate patterns were assessed against the new targets; no fitted parameters, inherited performance figures or production modules were introduced as validated Rift Oracle components.
- **Verification boundary:** Local exploratory checks informed contract requirements. Their results are not recorded as Rift Oracle application tests, calibration results or recommendation-effectiveness evidence. New DM, AC, AG, PA, AU and LC acceptance cases remain NOT_RUN until their corresponding implementation exists.
- **Output:** [DECISION_METHODOLOGY.md](docs/DECISION_METHODOLOGY.md), refined model/research/data/live/agent/API contracts and linked product/implementation specifications.
- **Limitations:** No coaching dataset audit, trained victory model, live feed deployment, coach study or measured causal effect was performed.
- **Measured effect:** Added concrete definitions and proposed checks; model quality, time saved and team benefit remain unmeasured.

### WF-011 — v0.3 documentation verification and delivery

- **Date:** 2026-11-30
- **Human direction:** Complete the current documentation iteration and keep the workflow evidence aligned with the project's objective and editorial scope.
- **Inputs:** Eighteen current Markdown documents: seventeen specifications/index files and this log.
- **Verification actually performed:** All relative file links resolved; all five JSON examples parsed; code fences and preserved acceptance/model/hypothesis identifiers were checked. The current editorial-scope scan found no excluded references. Independent product/API review found no material contract contradiction.
- **Concurrent-edit check:** Current metadata for all seventeen previously saved Drive files matched the starting versions before replacement.
- **Saved output:** Sixteen existing specification/index files replaced in place, one new Decision Methodology document added, and this log updated separately. Existing Drive IDs are preserved and README navigation includes the new document.
- **Readback evidence:** All seventeen specification/index files were retrieved after saving and matched their prepared bytes exactly. This log's own readback follows its final write.
- **Archive scope:** The current downloadable package contains the current documents and documentation-check evidence. Historical draft copies are excluded from this distribution so superseded editorial wording is not reintroduced through attachments.
- **Limitations:** These are documentation and delivery checks. Application tests, source-data audit, model calibration and coach-benefit validation remain NOT_RUN for Rift Oracle.
- **Measured effect:** Eighteen current documents and five valid structured examples; no measured development-time savings or team-outcome improvement.

### WF-012 — Development readiness review

- **Date and time basis:** 2026-11-30, session date in Europe/Kyiv; no elapsed-time measurement was recorded.
- **Human direction:** Assess whether the current documentation needs additions or corrections before full development begins, preserving the integrated product vision.
- **Inputs and versions:** All eighteen current project Markdown documents were retrieved again from the project Drive folder. Specifications were v0.3 and the workflow log was v0.4 at the start of the review.
- **Tools actually used:** Connected file retrieval and metadata checks, local text analysis, three independent AI reviews covering product readiness, data/methodology and engineering, and local documentation validation. No JetBrains session was observed in this work unit.
- **AI contribution:** Distinguished work that can begin now from decisions required before a particular integration. Identified unresolved branch/context ownership, inference scheduling under continuous ingest, draft mutation/job interfaces and admission of plan-derived options without a trained model. Specified the need for executable schemas, a two-map fixture, a real source manifest and task-level acceptance evidence.
- **Human acceptance, rejection or correction:** The owner requested the readiness assessment. Newly listed implementation choices remain OPEN; this entry does not claim that the owner selected a stack, dataset or contract policy.
- **Output:** Added Section 9 and corrected a stale package-version reference in [IMPLEMENTATION_ROADMAP.md](docs/IMPLEMENTATION_ROADMAP.md), revision v0.3.1. Updated this log to v0.5. No new conceptual document was required.
- **Verification actually performed:** Reviewed the fresh source texts and reconciled independent findings. Checked local document links, structured JSON examples, code fences and editorial scope for the updated package. The saved-file readbacks and package manifest are recorded in the accompanying documentation-check evidence after publication; they do not represent application tests.
- **Limitations / unresolved work:** Source-data audit, runnable schemas, the integration fixture, code implementation, application tests, model validation and coach-benefit measurements remain unperformed in this work unit. The scheduling concern is a design risk, not an observed runtime failure.
- **Measured effect:** Eight startup decision records and four explicit contract ambiguities documented. No development-time savings, model-quality gain or competitive benefit measured.
- **Planned follow-up:** Close the applicable startup decisions during W01 and subsequent dependent work, implement the first connected two-map workflow, and retain actual test and JetBrains evidence as development proceeds.


### WF-013 — Approved readiness work and JetBrains workflow design

- **Date and time basis:** 2026-11-30, session date in Europe/Kyiv; elapsed time was not measured.
- **Human direction:** The owner approved the readiness recommendations, supplied an organizer onboarding email, requested a separate JetBrains guide, and specified an English-only private repository.
- **Inputs:** The current eighteen-document baseline, the quoted organizer email, and current official competition and JetBrains documentation. The email states delivery of free codes within five business days after registration; the owner reported that the codes had not arrived.
- **AI contribution:** Rechecked the qualifying JetBrains-tool requirement and the public/open-source submission gate. Prepared a practical PyCharm and Air workflow with one initial coding agent, separate IDE and AI entitlements, task scoping, review, and evidence capture. Reconciled four contract ambiguities through stable branch identity, admitted calculation contexts, state-changing draft/job APIs, and explicit action provenance.
- **Human decision versus implementation choice:** The owner accepted the readiness direction and delegated the tooling recommendation. Detailed starting choices are recorded in ENGINEERING_DECISIONS; no unobserved owner-device activation or runtime validation is implied.
- **Output:** [JETBRAINS_WORKFLOW](docs/JETBRAINS_WORKFLOW.md), [ENGINEERING_DECISIONS](docs/ENGINEERING_DECISIONS.md), [DEVELOPMENT_BACKLOG](docs/DEVELOPMENT_BACKLOG.md), and the revised affected specifications.
- **Verification:** Primary official pages were reviewed. Independent product, engineering, and methodology work preserved the original requirements and acceptance identifiers while preparing English versions. Source references and retrieval date are recorded in the guide.
- **Limitations:** Organizer-code entitlement, the owner's OS/setup, actual JetBrains use, application implementation, and real data coverage remain unverified. No registration date was invented and no code-delivery deadline was calculated.
- **Measured effect:** A documented setup path and explicit design decisions. No time, token, model-quality, or coach-benefit gain measured.

### WF-014 — Caveman skill installation and bounded context navigation

- **Date and time basis:** 2026-11-30, session date in Europe/Kyiv.
- **Human direction:** Install the named Caveman skill to reduce unnecessary token use and add an AGENTS.md project map so agents avoid rereading the full documentation package.
- **Inputs:** The upstream Caveman skill at revision 41d4d9afb04a62a4ced3285326998b44895493b1, its license notices, and the current Rift Oracle document structure.
- **AI contribution:** Inspected the actual skill scope and installed the concise-response skill through the personal-skill workflow. Added an unchanged project copy with source/license notices, a short AGENTS routing table, a compact PROJECT_STATE handoff, and an adapter for Claude that references the shared rules.
- **Output:** [AGENTS](AGENTS.md), [PROJECT_STATE](docs/PROJECT_STATE.md), [CLAUDE](CLAUDE.md), the [project skill](.agents/skills/caveman/SKILL.md), and [THIRD_PARTY_NOTICES](THIRD_PARTY_NOTICES.md).
- **Verification actually performed:** The personal skill passed its format validator and the saved active skill path was verified after installation reconciliation. A first metadata-refresh attempt failed; a subsequent read succeeded and verified the active installation. The project skill copy retains its upstream content.
- **Scope and limits:** This installs the skill, not the upstream proxy, compression runtime, desktop app, automatic model routing, or other skills. The skill explicitly preserves persisted artifacts. Installation here does not prove discovery on the owner's computer; the JetBrains guide includes that local check.
- **Measured effect:** Installation and navigation artifacts verified. Project token use, cost savings, and effects on quality have not been measured; upstream benchmark claims are not presented as Rift Oracle results.


### WF-015 — English repository baseline prepared and checked

- **Date and time basis:** 2026-11-30, session date in Europe/Kyiv.
- **Human direction:** Prepare the project for development, add an agent file map and rules, and create a private GitHub repository maintained in English for eventual competition review.
- **AI contribution:** Produced full English versions of the sixteen existing specification files, rebuilt the English repository index, retained the English workflow history, and added the JetBrains guide, state handoff, engineering decisions, bounded backlog, contribution rules, and concise agent entry points. Added a dependency-free documentation checker and ordinary local file exclusions.
- **Independent review:** Product/navigation review corrected the persisted draft and plan tasks to depend on the runtime/store scaffold. The recommendation decision now uses the exact candidate action_basis field name. Engineering and methodology reviews reconciled context identity and model-free admission.
- **Verification actually performed:** All original requirement, work-package, and acceptance identifiers were retained in the sixteen translated specifications. The repository documentation command passed link, English/Cyrillic, fence and JSON-example checks. The editorial-scope scan found no excluded references. These checks do not validate an application, model, data audit, or local JetBrains installation.
- **Output:** The English repository working tree, including [README](README.md), [AGENTS](AGENTS.md), [PROJECT_STATE](docs/PROJECT_STATE.md), and the complete docs directory. The initial Git branch is main.
- **Remote status at this checkpoint:** GitHub repository creation has not occurred. The connected GitHub tools support repository-content operations but do not expose repository creation; the browser opened the normal GitHub sign-in screen. Remote creation and upload await authorized sign-in.
- **Evidence boundary:** A local prepared repository is not a verified remote private repository. The final remote URL, visibility, commit and readback must be recorded after those actions succeed. Application implementation remains NOT_IMPLEMENTED; dataset and model checks remain NOT_RUN.
- **Measured effect:** English preparation and documentation validation completed. Token savings, development-time savings and competitive benefit remain unmeasured.


### WF-016 — Private GitHub repository created and baseline verified

- **Date and time basis:** 2026-11-30, session date in Europe/Kyiv.
- **Human direction:** Create the private English repository and continue after the owner completed the required sign-in confirmations.
- **Completed action:** Created [Shaulska/rift-oracle](https://github.com/Shaulska/rift-oracle) with private visibility and main as the development branch. Uploaded the prepared English baseline through the connected GitHub tools.
- **Workflow adjustment:** Automatic action review rejected the optional autogenerated README selection during repository creation. The repository was created empty, then initialized with the already prepared project README. No visibility expansion or additional permission request was needed.
- **Publication evidence:** Initial content commit [568204f227d844351559068ff4c09a52900d96ff](https://github.com/Shaulska/rift-oracle/commit/568204f227d844351559068ff4c09a52900d96ff). The remote recursive tree contained all 34 expected files; every blob SHA matched the corresponding local bytes. The branch ref pointed to that commit and repository metadata confirmed private visibility.
- **Documentation verification:** The documentation command passed for 27 Markdown files, 314 relative links and five JSON examples, with zero errors. All original identifiers in sixteen translated specifications had been preserved. These are documentation and publication checks.
- **Output:** The private repository, complete English specifications, agent map, JetBrains guide, installed/vendored concise-response skill, and recorded startup decisions/backlog. This entry and the project-state publication note are a subsequent documentation update to the verified baseline.
- **Limits:** No runnable coaching application, source-data audit, model training, actual owner-device JetBrains use, or measured token/time savings were established by repository creation.
- **Next work:** Complete the owner's JetBrains setup when entitlement is available, then implement E01 executable contracts and the connected two-map workflow in dependency order.


### WF-017 — Connected synthetic workflow implemented and verified

- **Date and time basis:** 2026-11-30, session date in Europe/Kyiv; elapsed work time and token cost were not measured.
- **Human direction:** After accepting the preparation recommendations and deciding not to wait for organizer codes, the owner explicitly instructed development to begin. The owner preserved the connected product vision, victory-oriented objective, English repository, and coach authority. This authorization does not claim that the owner has reviewed every resulting line or used the application.
- **Inputs:** The private documentation baseline at `cd5604360849e9d6a5fee783670ebe2703fb588e`, accepted ADRs, the agent map, and relevant API/draft/live/strategy specifications. Existing preparation files were preserved; implementation used a separate checkout matching the verified remote baseline.
- **Tools actually used:** ChatGPT coding-agent execution, terminal/file tools, Python/uv, Node/npm, PostgreSQL, Pydantic/JSON Schema generation, React/TypeScript/Vite, pytest, and Playwright with Chromium. No JetBrains IDE, Air or Junie session is claimed for this work unit.
- **AI contribution and division of work:** One bounded agent owned shared contracts and fixtures; another owned backend/domain/storage and integration tests; another owned the client. The primary agent owned runtime integration, browser checks, documentation and publication preparation. Independent reviews examined contract consistency, temporal leakage, review provenance, version identity and runner isolation. Agents shared typed interfaces and concrete findings instead of each rereading the complete specification set.
- **Implemented behavior:** A real PostgreSQL-backed workflow connects the 20-action draft, proposed plan, explicit coach activation, point-in-time replay, condition-gated plan advice, revocation, result disclosure, review, reduced next-map pool, revised plan and second-map completion. Eight canonical core types generate JSON Schema and TypeScript. The model forecast remains unavailable with an explicit reason.
- **Corrections from review:** Future advice is removed from the current view after rewind; old-generation coach responses do not become current-pass review metrics; direct seeks to completion do not invent earlier advice; revised proposals receive new immutable versions; admitted event provenance/availability enters the semantic hash; duplicated narrow-screen navigation labels were removed. Each behavioral finding has a targeted regression or browser assertion.
- **Environment findings:** Unix socket creation failed, so the helper uses real PostgreSQL over loopback TCP. The normal Playwright browser download returned HTTP 403; browser verification used the official npm-distributed Chromium runtime. The runner and test clients execute in the same process environment. These are recorded environment adaptations, not product capability or performance claims.
- **Verification actually performed:** `uv run python scripts/check_all.py` passed generated-schema/TypeScript checks, **29 Python tests and 32 subtests**, the client type check and production build, documentation checks, and whitespace checks. The Playwright scenario completed both maps, reload/recovery, rewind isolation, and 1024px/390px overflow checks with no browser script errors. PostgreSQL restart persistence and concurrent-command behavior were checked against the real server. Exact versions, findings and boundaries are retained in [FIRST_SLICE_VERIFICATION](docs/FIRST_SLICE_VERIFICATION.md).
- **Reproducibility review:** A fresh source copy installed its own locked Python/Node dependencies and passed the complete check runner and browser scenario. The staged-whitespace gate caught and prompted removal of one trailing blank line. Independent runner review found that a fixed port could reach a pre-existing server and that cleanup could be skipped; the corrected harness selects an unused port, waits for its owned process to bind, uses bounded nested cleanup, and replaces stale success reports. An occupied-port negative check made zero requests to the existing service and recorded the expected failure. The external-database runtime instructions now distinguish application startup from bundled-database verification.
- **Output:** Application code, shared schemas, synthetic fixture/manifest, test suites, runtime/check scripts, [FIRST_SLICE_API](docs/FIRST_SLICE_API.md), [CONTRACT_TOOLCHAIN](docs/CONTRACT_TOOLCHAIN.md), updated entry points and this log. Remote publication is recorded separately after verification.
- **Human review status:** The owner authorized implementation. Code review and automated verification in this entry were performed by AI agents; no coach study or subsequent owner acceptance of the running interface is asserted.
- **Limits and measurement:** Data are fictional, rules are explicitly custom, and no forecast, win-rate lift, causal benefit, training result, real GRID field coverage, JetBrains use, or token/time saving is claimed. Full correction/fork/job/shared-identity behavior remains outside this milestone.
- **Next work:** Audit the first permissioned real source and define its adapter contract; extend remaining event/rules coverage from observed needs; capture an actual JetBrains task when the owner's setup is available.

### WF-018 — Private implementation branch published; merge awaiting authorization

- **Date and time basis:** 2026-11-30, session date in Europe/Kyiv.
- **Human authorization:** The owner authorized development and private repository publication. No public release or visibility change was requested.
- **Tools actually used:** Connected GitHub repository tools and local Git object/hash verification. No messages were sent to third parties.
- **Published output:** Implementation commit [d70e2fe78d5a10930ff7545f3291bcfb61417bd2](https://github.com/Shaulska/rift-oracle/commit/d70e2fe78d5a10930ff7545f3291bcfb61417bd2) on [feat/connected-synthetic-workflow](https://github.com/Shaulska/rift-oracle/tree/feat/connected-synthetic-workflow), with [PR #1](https://github.com/Shaulska/rift-oracle/pull/1). The commit changes 97 files from the documentation baseline; the complete published tree contains 116 files.
- **Readback verification:** Remote tree `e89ae245d3ede09f44326f653fc9bf0940f62349` exactly matched the locally staged Git tree. Recursive remote listing was not truncated. The PR head/base matched the expected commits and GitHub reported a clean mergeable state. Repository metadata confirmed private visibility. The local feature-branch commit was reconciled to the exact remote Git object.
- **Automatic approval decision:** A merge request for PR #1 was rejected by automatic approval review. Its stated reason was that development/private publication authorization did not explicitly authorize a consequential change to the default main branch, and leaving the verified PR open was a lower-risk alternative. The merge was not retried through another mechanism. Main remains at `cd5604360849e9d6a5fee783670ebe2703fb588e`; the implementation remains available in the private branch and PR.
- **Completed unaffected work:** Updated the README and compact project state to point to the runnable branch and record the pending merge. This entry and those status notes are a documentation follow-up to the verified implementation commit.
- **Remaining owner decision:** Explicit authorization is required by this automatic review to merge PR #1 into main. Publication of the repository to the public remains a separate future decision.
- **Evidence boundary:** Git publication and byte/hash verification preserve the checked artifacts. They do not add data-audit, model-quality, coach-benefit or JetBrains-use evidence.

### WF-019 — Owner-authorized merge into main

- **Date and time basis:** 2026-11-30, session date in Europe/Kyiv.
- **Human authorization:** The owner explicitly approved the request to merge PR #1 into main. This resolved the automatic approval review recorded in WF-018. Public repository visibility was not requested or authorized.
- **Preflight:** Re-read the current PR, main ref and repository metadata. PR #1 was open and mergeable; its head was `c09b179dd2710a2b504703908383565e4ca9d202`, its base was `cd5604360849e9d6a5fee783670ebe2703fb588e`, and the repository remained private. The local working tree was clean.
- **Action and output:** Merged [PR #1](https://github.com/Shaulska/rift-oracle/pull/1) with its expected head SHA, preserving commit history. GitHub returned merge commit [e8b9e187e86fe7b8db42ef8496c6b568cf386d82](https://github.com/Shaulska/rift-oracle/commit/e8b9e187e86fe7b8db42ef8496c6b568cf386d82). No force update or approval workaround was used.
- **Verification actually performed:** Readback confirmed that the PR was closed and merged and that main pointed to the returned merge commit. Its tree `2e0e0d3689adb25b08ffeb31b7fd9ec1cf79a7ea` exactly matched the previously verified implementation/documentation tree. The exact signed Git merge object was reproduced locally and the clean checkout moved to main.
- **Documentation reconciliation:** Updated the current README checkpoint, compact project state and status table to direct development to main. Preserved WF-018 as the historical record of the earlier blocked merge. An independent read-only agent checked for other current pending-merge instructions and found none. Documentation and whitespace checks passed: 33 Markdown files, 377 relative links and six JSON examples, with zero errors.
- **Evidence boundary:** This was a merge and status-documentation update. Existing application, PostgreSQL and browser results remain the evidence for the unchanged implementation; those suites were not rerun merely to repeat an unchanged-tree check. Real-source auditing, model validation, coach studies, measured savings and actual JetBrains use remain unperformed.
- **Next bounded task:** Audit the first permissioned real source and define the source-adapter contract described in E10.

### WF-020 — Pinned GRID source acquired and use boundaries recorded

- **Date and time basis:** 2026-11-30, session date in Europe/Kyiv. Source acquisition records retain actual per-file timestamps externally; elapsed work time and token cost were not measured.
- **Human direction:** After the first implementation merge, the owner instructed work to proceed on the proposed real-source audit and adapter task. The owner had reported registered-participant status and organizer onboarding correspondence. No public data redistribution, public repository release or raw-record submission to an AI service was requested.
- **Inputs:** Official GRID starter repository at `af2355877299e99b27e247951415e6fb5a40fc82`, its license/README/source guidance, current official competition period, the E10 backlog and audit protocol. Primary-source use boundaries are retained in [GRID_SOURCE_ADMISSION](docs/GRID_SOURCE_ADMISSION.md).
- **Tools actually used:** Connected GitHub read tools, official web-source checks, terminal/Python HTTPS acquisition, hashing and local deterministic CSV/stream inspection. No JetBrains use is claimed.
- **AI contribution:** One delegated agent reviewed source admission while the primary agent inventoried the pinned repository and selected a bounded sample. Selection targeted a Cloud9 five-map series, a known feed restart/invalid fragment and an earlier-year schema comparison. The complete metadata files were inspected locally; only necessary structural and aggregate findings entered agent context.
- **Output:** The committed [13-file manifest](data_sources/grid_starter_sample_v1.json), exact external source copies and acquisition record, source-admission document, and external-data ignore rules. Manifest files total 7,560,009 bytes. The original sample acquisition checked pinned Git blob identity, SHA-256 and size for every file; a later implemented CLI independently repeated verification.
- **Use boundary:** Raw archives, CSVs, decompressed streams, source-document copies and full diagnostic reports remain outside the project and outside Library. Registered participation is owner-reported, not independently established eligibility. AI account training/retention settings remain NOT_VERIFIED; the workflow did not submit raw match or roster records to an LLM.
- **Interpretation:** Source access and local structural processing do not establish broader commercial or post-period rights, valid gameplay reconstruction, coach knowledge or model readiness. Final-state metadata was identified as retrospective evidence and excluded from early feature contexts.
- **Measured effect:** A reproducible source scope and content identities now exist. Time saved, token savings, coaching benefit and model improvement are NOT_MEASURED.

### WF-021 — Bounded GRID staging and audit implemented, reviewed and measured

- **Date and time basis:** 2026-11-30, session date in Europe/Kyiv.
- **Inputs:** The pinned sample, E10 acceptance scope, executable synthetic contracts and the data/replay admission requirements. The existing coaching API requires map-bound nonnegative game time and was not broadened to force incompatible source events into it.
- **AI division of work:** One agent owned immutable staging, bounded Zstandard/JSON parsing and acquisition; another owned metadata/stream profiling, CLI behavior and the technical guide; an independent agent reviewed use boundaries and audit defects. The primary agent integrated package/dependency changes, ran the actual source acquisition/audits, checked the source binding and aggregate calculations, reviewed output scope, and reconciled documentation. This division is recorded as workflow evidence without an invented cost saving.
- **Implemented artifacts:** [GRID_ADAPTER](docs/GRID_ADAPTER.md), acquisition/staging/audit modules, two CLIs, pinned `zstandard==0.25.0`, independently fictional tests, the [dated measured report](docs/audits/GRID_LOL_AUDIT_2026_11_30.md), its reviewed aggregate JSON, and updated agent/state/backlog/architecture records. No new real-data HTTP route, PostgreSQL import or gameplay reducer is claimed.
- **Concrete reader findings:** The pinned decompressor's streaming reader can accept a truncated frame prefix, so the adapter validates complete frame boundaries as well as decoding. The implementation checks the library's actual window-limit units, uses bounded compressed spooling, rejects malformed/duplicate-key/non-finite JSON, preserves immutable payloads and distinguishes EOF completion from a stopped consumer. Current import time is never relabeled as historical receipt time.
- **Independent review corrections:** Team matching now uses a token boundary and handles non-first semicolon aliases as well as supported literal/JSON aliases. JSON string booleans remain separate from actual flags, while CSV literal normalization is explicit. A private report can contain identifiers in provider-defined keys, so the overly broad sanitization guarantee was removed and only a reviewed aggregate projection is published. Atomic report replacement prevents an external hardlink from truncating a source inode. Focused fictional regressions verify the behavioral corrections.
- **Measured source findings:** All supplied LoL metadata covers 745 series and 1,741 game rows; the retrospective Cloud9 discovery cohort contains 53 series and 142 rows. Three complete selected feeds contain 8,298 envelopes, 9,243 events and 77,589,213 expanded bytes. They expose partial states, 67 explicit purchase reversals with prior same-segment targets, a restart/invalid fragment, negative clock values, schema differences and objective-counting hazards. Historical receipt and TEAM visibility remain unverified. Per-field denominators and limitations are in the dated report.
- **Verification actually performed:** A fresh acquisition via the implemented CLI downloaded and verified all 13 files; cache verification reused the same 13 only after checking them. Exact parsed-byte hashes/sizes for all seven CSVs and three feeds matched the manifest. Two finalized real-file audits produced byte-identical reports with content hash `sha256:225a8cba73f3da5d4fbad665d1d8f36409a7f15800b011d7b15b46942833245d`. The Python suite passed **133 tests and 32 subtests**, including **104 adapter tests**, with one upstream Starlette/httpx deprecation warning. The complete `scripts/check_all.py` gate passed schema/TypeScript drift, Python tests, client types/build, documentation and working/staged whitespace checks. A built wheel contains all GRID modules. Staged-file and English/scope review found no source payloads, metadata CSVs or row-level extracts among the 28 changed artifacts. The browser scenario was not repeated because this milestone changes no UI or HTTP behavior.
- **Correction to progress reporting:** An intermediate chat message transcribed the summed envelope count as 7,898. The correct sum is 4,300 + 1,585 + 2,413 = 8,298. The correction was communicated; final measured artifacts use 8,298. Event and byte totals were unaffected.
- **Human review status:** The owner authorized the work. Implementation review and checks were performed by AI agents; no claim is made that the owner or a professional coach has reviewed or accepted every change.
- **Boundaries and next work:** This is a staging and structural evidence milestone. Next come source-specific identity, game phases, partial-state reduction, explicit rollback, honest retrospective disclosure and tournament/patch rules. No trained model, source-backed live advice, causal benefit, coach study, JetBrains session or measured savings is established.

### WF-022 — Source-audit branch published and verified

- **Date and time basis:** 2026-11-30, session date in Europe/Kyiv.
- **Human authorization:** The owner authorized continued development and private repository publication. The earlier explicit merge authorization applied to PR #1; this entry does not treat it as blanket approval for future default-branch changes or public release.
- **Tools actually used:** Connected GitHub repository tools and local Git tree/commit-object verification.
- **Published output:** Commit [2fca41c0e95846e80cb8e2cba283e8be98c062d6](https://github.com/Shaulska/rift-oracle/commit/2fca41c0e95846e80cb8e2cba283e8be98c062d6) on [feat/grid-source-audit](https://github.com/Shaulska/rift-oracle/tree/feat/grid-source-audit), with [PR #2](https://github.com/Shaulska/rift-oracle/pull/2). The source milestone changes 28 files; the full tree contains 132 files. The earlier main checkpoint is `43049c56911ebc467bf31cfe3e5278ee22e21864`.
- **Verification actually performed:** Created remote tree `30673fe44c61bef7b28496ca414677994671a972` exactly matched the staged local tree. Recursive readback contained all 132 files without truncation. The commit parent, PR head/base and private repository visibility matched the intended values; GitHub subsequently reported `mergeable: true` and a clean merge state. The exact unsigned remote commit object was reproduced locally, leaving a clean feature checkout before this documentation follow-up.
- **Documentation follow-up:** Updated the README and compact handoff to point to the source feature branch and PR, and recorded the completed publication here. Implementation checks remain those in WF-021; status-only edits do not create new source or model evidence.
- **Approval boundary:** PR #2 remains open for the owner's merge decision. No merge was attempted or rejected for this PR, and no alternative ref update was used to bypass the earlier automatic-review requirement. The repository remains private.
- **Evidence boundary:** Publication preserves reviewed code, fictional tests, source references and non-reconstructive summaries. It does not publish licensed source files, admit gameplay/model use or establish JetBrains activity.

### WF-023 — Owner-authorized source milestone merge

- **Date and time basis:** 2026-11-30, session date in Europe/Kyiv.
- **Human authorization:** The owner explicitly authorized merging PR #2 and instructed development to continue with source-state reconstruction. This resolved the pending owner decision in WF-022. Public repository visibility was not requested.
- **Preflight:** Re-read PR #2, main and repository metadata. The PR was open and cleanly mergeable at head `c267004ff45679a9b1123ba44712b1be64203ef8`; main was `43049c56911ebc467bf31cfe3e5278ee22e21864`. The repository remained private and the local checkout was clean.
- **Action and output:** Merged [PR #2](https://github.com/Shaulska/rift-oracle/pull/2) using its expected head SHA and the merge method, producing commit [dfe6681cc46de63606464157546cadd8af4d4a3c](https://github.com/Shaulska/rift-oracle/commit/dfe6681cc46de63606464157546cadd8af4d4a3c).
- **Verification actually performed:** Readback confirmed main at the returned commit and a closed, merged PR. The merge tree `e26493f03839ea09dc93aee4ffad2587bdc60117` exactly matched the previously verified 132-file tree. The signed remote commit object was reproduced locally and the clean checkout synchronized. The README and compact handoff now direct source-tooling use to main.
- **Evidence boundary:** This merge preserves the executed checks and measured source evidence in WF-021. It adds no new model, gameplay, historical TEAM, coach-benefit or JetBrains evidence. Historical WF-022 retains the earlier pending-approval state.
- **Next work:** Implement and verify observed source-state reconstruction under an explicit virtual file-order policy, retaining unresolved historical availability and perspective. The owner authorized this development; design acceptance is not implementation evidence.

### WF-025 — Manifest-bound offline GRID reconstruction gate (PR #3)

- **Date:** 2026-11-30. The owner provided the official public [Cloud9 GRID starter](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter) and asked the project to proceed.
- **Source rights review:** Read exact pinned official `LICENSE.md` and upstream `AGENTS.md`/`README.md`. The data remain proprietary; files must stay outside the project Git history even when the working repository is private. No licensed source bytes or event records were committed.
- **Live source evidence:** Through the connected GitHub source, confirmed the official repository, pinned 40-character revision, all three selected binary Git blob SHA identities and base64-derived original byte lengths against the existing manifest. This proves the referenced Git objects/lengths, not a local SHA-256, parse or semantic reconstruction.
- **Implementation:** Added `scripts/check_grid_reconstruction.py` and `tests/adapters/test_grid_reconstruction_gate.py`. The offline-by-default gate verifies expected repository/commit, selected series and license, disjoint external file location, no symlinks, exact SHA-256 + size, and compares the reader's independent compressed SHA-256 after parsing to reject changes between checks. Output is limited to aggregate counters, statuses and fingerprints with no original source payloads.
- **Executed checks:** `PYTHONPATH=backend:. python -m pytest -q tests/adapters/test_grid_reconstruct.py tests/adapters/test_grid_reconstruction_gate.py` using a local isolated copy of existing `StagedEnvelope`: **31 tests passed** (22 reducer + 9 new gate). Python compile check passed.
- **Not run:** Actual 2025/2026 `.zst` local replay, the pinned full environment, `scripts/check_all.py`, browser, PostgreSQL, wheel, real coach or JetBrains testing. The local executor had no network access to fetch the source binaries and did not have the pinned zstandard dependency; no false real-data check is claimed. Local verification CLI usage is documented in [GRID_RECONSTRUCTION](docs/GRID_RECONSTRUCTION.md).
- **Human decision:** Continued development of existing PR #3 only. Remains a draft, with no merge or repository visibility change.
- **Next:** Run the documented gate on an authorized machine with external source bytes; investigate and fix any real-source deviations before app integration. Keep provider IDs, records, raw errors and confidential extracts out of shared logs and commits.

### WF-024 — First conservative GRID state reducer and isolated tests (PR #3)

- **Date / task:** 2026-11-30, owner requested development to proceed after PR #2 merge. Scope: E10/E05 observed source state, not live/TEAM replay.
- **Inputs:** Private `main` at `8e0811e8199ae71dd73b202d86e6add05dd83428`, verified source-audit findings, GRID reader/staging interface, Data Architecture/Live Core and previous acceptance restrictions.
- **Tools actually used:** ChatGPT, connected private GitHub inspection/writes, isolated local Python 3.13.5 and pytest 9.0.2; no JetBrains session is asserted.
- **AI implementation:** Created `reconstruct.py`, `test_grid_reconstruct.py` and `GRID_RECONSTRUCTION.md`. Uses explicit local feed segments, full/partial state updates keyed by typed IDs, observed purchase reversal ledger, phase hints, virtual file-order disclosure, source lineage, atomic envelope rejection, bounded errors and explicit non-admission of historical availability/TEAM/official outcomes.
- **Verification actually run:** `PYTHONPATH=backend pytest -q tests/adapters/test_grid_reconstruct.py` with an isolated local copy of the previous StagedEnvelope contract: **22 tests passed**. Also ran Python syntax compilation. The initial 11-case run had four failures (immutable fixture JSON encoding, duplicate diagnostic hashing, rejection code, and test limit setup), which were corrected; a later phase-consistency change required adjusting its fictional test input. The final isolated run had 22 passes.
- **Not run:** The full pinned Python 3.12.14 environment and test runner, PostgreSQL/browser suites, wheel packaging, checked real GRID feed replay, source semantic validation and coach study. Network/package access for the pinned zstandard package was unavailable in the isolated execution runtime. Earlier completed 133 tests are not claimed to have been rerun.
- **Human decision:** Owner requested continuation and authorized development; PR review/merge remain separate. No claim of owner or coach acceptance of this new code.
- **Evidence boundary:** No licensed source rows/archives or private diagnostics are committed; no historical TEAM availability, official draft legality, trained model, measured time saving or win-rate benefit is asserted.
- **Next task:** Run complete pinned checks and a private, manifest-verified real-source reconstruction; examine reducer mapping discrepancies and correct them before source-backed app integration. Review PR #3 before any merge.

## 6. Remaining implementation and evidence work — not completed

The documentation work proposed in v0.2 of this log has been carried out and refined by the current methodology review. The items below are future implementation/evidence work, not claims of completion or an approved calendar.

1. Complete the owner-device JetBrains setup and record an actual bounded development/review task; preserve the distinction from the implementation already completed in WF-017.
2. Extend the bounded GRID audit to the chosen coaching scenario: confirm source-specific identity, temporal/visibility policy, transformations, joint prerequisites and an applicable Fearless ruleset. The first acquisition and structural inventory are complete; semantic admission is not.
3. Extend the implemented synthetic reducer/replay/plan loop to audited source events, corrections, branch scenarios and the remaining shared contracts.
4. Extend deterministic, integrity and integration coverage for each newly implemented capability; retain failing cases and fixes without treating the first slice as the complete acceptance catalog.
5. Run preregistered research from RESEARCH_PROTOCOL; compare baselines, calibration, coverage and series adaptation without invented uplift or hidden future data.
6. Evaluate the tablet workflow with coaches when access is available; measure clarity, decision timing and usability through a stated method.
7. Gather actual JetBrains and AI workflow evidence, prepare the end-to-end product demo and publish the deliberately reviewed final case study when authorized.
8. Continue this log after meaningful completed work, preserving negative findings and distinguishing proposals from results.

## 7. JetBrains evidence and bonus-story readiness

The official competition pages identify JetBrains IDEs, JetBrains Air and Junie in the AI workflow award context. The final story should show the actual development workflow and the relevant tools' contribution.

Current evidence covers ChatGPT-assisted research, specification authoring, parallel implementation, independent code review, executed integration/browser checks, and real-source acquisition/staging/audit. It does not yet establish JetBrains use. The table below concerns evidence attributable to an actual JetBrains session; implementation evidence outside that product is recorded in WF-017 and WF-020–WF-021.

| Evidence to collect when it exists | Current status |
|---|---|
| Actual JetBrains product and version used | Not recorded |
| Specific task performed in that product | Not recorded |
| Relevant AI/agent interaction and reviewed change | Not recorded |
| Commit/diff, implementation artifact or resolved issue | Not recorded |
| Tests or experiments verifying the change | Not recorded |
| Human acceptance, rejection or correction | Not recorded for future implementation |
| Sanitized screenshots or short workflow recording | Not collected |
| Measured effect with a stated method | Not measured |
| Public final case-study or video URL | Not created |

The retained v0.1 baseline, expanded v0.2 specifications and the documented idempotency correction provide concrete examples of AI-assisted specification work and independent review. Claims that this saved development time, improved a trained model or benefited coaches still require measurements. JetBrains-specific contribution remains unrecorded until actual use is evidenced.

The three-minute main product demo and the separate workflow story are different deliverables. This log is an input to the latter, not a replacement for either final presentation.

## 8. Entry template

### WF-NNN — Specific completed work unit

- **Date and time basis:**
- **Human direction / task summary:**
- **Inputs and versions:**
- **Tools actually used:**
- **AI contribution:**
- **Human acceptance, rejection or correction:**
- **Output / artifact / commit / diff:**
- **Verification actually performed and result:**
- **Limitations / failure / unresolved issue:**
- **Measured effect and measurement method, or not measured:**
- **Follow-up that remains planned:**

## 9. Amendment history

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-11-30 | Initialized from the visible contest review and six-document audit; no earlier development history invented |
| 0.2 | 2026-11-30 | Added contest-fit review and the owner's explicit decision to preserve the wider product concept |
| 0.3 | 2026-11-30 | Added owner-approved adaptive architecture, v0.2 authoring, cross-document review, document checks and Drive delivery; recorded the corrected idempotency contract and updated completed versus pending work |
| 0.4 | 2026-11-30 | Applied the owner's current editorial scope, clarified the victory-oriented methodology and added stricter evidence/feature/research contracts; preserved the distinction between specifications and implementation; verified and delivered the current package |
| 0.5 | 2026-11-30 | Reviewed all eighteen current documents for development readiness; added the targeted startup decision register to the existing roadmap, preserved OPEN implementation choices and distinguished documentation evidence from unperformed application/data/model checks |
| 0.6 | 2026-11-30 | Recorded approval of readiness work, current JetBrains guidance, installed Caveman skill, bounded-context navigation, and English repository preparation; retained explicit boundaries for unperformed implementation and measurements |
| 0.7 | 2026-11-30 | Recorded private GitHub creation, the permitted empty-repository initialization path, exact remote blob verification and the published English baseline |
| 0.8 | 2026-11-30 | Recorded the first connected synthetic implementation, parallel agent ownership, concrete review corrections, real PostgreSQL/browser/clean-install checks, private branch publication, the pending merge authorization, and remaining data/model/JetBrains evidence gaps |
| 0.9 | 2026-11-30 | Recorded explicit owner authorization, the verified merge of PR #1 into private main, exact source-tree preservation, and current-status documentation reconciliation |
| 0.10 | 2026-11-30 | Recorded pinned GRID acquisition, source-use boundaries, bounded staging/audit tools, independent review corrections, measured metadata and three-feed coverage, repeated byte-identical reports, and remaining gameplay/model/JetBrains gates |
| 0.11 | 2026-11-30 | Recorded explicit owner authorization, verified PR #2 merge into private main, exact tree preservation and continued source-reconstruction work |
