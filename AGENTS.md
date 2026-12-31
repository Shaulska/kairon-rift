# Kairon Rift — agent entry point

**Current working product name:** Kairon Rift (formerly Rift Oracle). Read [BRAND_TRANSITION](docs/BRAND_TRANSITION.md) before editing naming or visual assets. Preserve technical identifiers, historical evidence and existing private checkout and Drive paths.

Kairon Rift is an integrated League of Legends coaching decision-support system. Optimize for map and series victory. Draft, opponent scouting, timing, live/replay context, review, and the next plan share one versioned state. The coach retains final authority.

## Required product decision standard

Kairon Rift helps a coach make a more effective map or series decision. The mathematical core, live/replay context and earlier maps provide evidence for one connected coaching workflow. Apply this requirement to scouting and draft, the active map plan, action windows and review.

- For each coach-facing change, state the decision at stake, what the evidence helps the coach choose, confirm or revise, and how the result is verified. Context, provenance, applicability, uncertainty and available alternatives belong with the finding.
- Keep observations without a material consequence for the current choice in the evidence view. A prominent suggestion needs a concrete, feasible option and sufficient current evidence. Withhold or withdraw unsupported and expired options. The coach chooses and activates intent.
- Evaluate the quality and applicability of decision support. Timing measures whether an action remains feasible or whether the system meets its runtime budget. Keep technical correctness, forecast validity, decision quality and causal victory claims distinct.
- Use [Product Vision §9](docs/PRODUCT_VISION.md#9-how-value-is-evaluated), [Product Specification PA24–PA27](docs/PRODUCT_SPECIFICATION.md#11-end-to-end-acceptance-scenarios) and [Research Protocol H06](docs/RESEARCH_PROTOCOL.md#12-h06--decision-effectiveness-for-coaches) for implementation briefs, verification and review. Record the relevant acceptance cases and evidence alongside the result.

## Stateless Agent Workflow

Start every session from its standalone task brief, this file and [PROJECT_STATE](docs/PROJECT_STATE.md). Check the actual branch, HEAD, staged and unstaged diffs, and relevant untracked files. Preserve existing work. Prior chats and agent memory confer no context or authority.

Write briefs with the objective, exact source paths or private URLs, required versions or hashes, scope, acceptance criteria and authorization boundaries. Use the map below to load relevant sections and WF entries. Compare manifests, hashes and historical entries mechanically. Load an entire journal, documentation collection or evidence archive into context only when the assigned task requires full coverage.

Close with changed paths, checks run, limitations and the next concrete task. Update project state when facts change. Follow the [workflow policy](docs/AI_WORKFLOW_AND_DRIVE_POLICY.md#11-stateless-agent-workflow) for handoff and recovery.

## File map and reading routes

| Task | Read first | Expand when needed |
|---|---|---|
| Current progress and next task | [PROJECT_STATE](docs/PROJECT_STATE.md), [DEVELOPMENT_BACKLOG](docs/DEVELOPMENT_BACKLOG.md) | [IMPLEMENTATION_ROADMAP](docs/IMPLEMENTATION_ROADMAP.md) |
| Implemented HTTP behavior | [FIRST_SLICE_API](docs/FIRST_SLICE_API.md), [backend/rift_oracle/app.py](backend/rift_oracle/app.py) | [http_models.py](backend/rift_oracle/http_models.py), [API_CONTRACTS](docs/API_CONTRACTS.md) |
| Shared types and generation | [CONTRACT_TOOLCHAIN](docs/CONTRACT_TOOLCHAIN.md), [models.py](contracts/python/rift_contracts/models.py) | [generator](scripts/generate_contracts.py), [contract tests](tests/contracts/test_contracts.py) |
| Domain transitions and persistence | [domain.py](backend/rift_oracle/domain.py), [store.py](backend/rift_oracle/store.py) | [backend tests](tests/backend/test_connected_workflow.py), relevant domain specification |
| Fixture, runtime and verification | [fixture README](fixtures/synthetic/README.md), [FIRST_SLICE_VERIFICATION](docs/FIRST_SLICE_VERIFICATION.md), [QUALITY_PROTOCOL](docs/QUALITY_PROTOCOL.md) | [dev runner](scripts/dev.py), [database helper](scripts/local_postgres.py), [checks](scripts/check_all.py) |
| Opt-in local data sync and launch | [README local data-backed judge run](README.md#optional-local-data-backed-judge-run), [sync_all_data.py](scripts/sync_all_data.py) | [dev discovery](scripts/dev.py), [launcher](Open%20Kairon%20Rift.command), source-specific rights and sync tests |
| Game 2 coach practice | [Coach rehearsal](docs/COACH_REHEARSAL.md), [browser scenario](scripts/check_coach_experience.mjs) | [Next game reserves](frontend/src/NextReserves.tsx), [pool answers](backend/rift_oracle/reserve_answer.py), [review persistence](backend/rift_oracle/store.py) |
| Client implementation | [frontend README](frontend/README.md), [App.tsx](frontend/src/App.tsx) | [API client](frontend/src/api.ts), [role symbols](frontend/src/RoleMark.tsx), [styles](frontend/src/styles.css), [browser check](scripts/check_browser.mjs) |
| Staff Kairon Agent and Evidence Inspector | [Staff Copilot](docs/FIRST_SLICE_API.md#staff-copilot), [docked pane](frontend/src/KaironCopilotDrawer.tsx) | [Live context](frontend/src/AgentContext.tsx), [voice capture](frontend/src/useVoice.ts), [speech context](frontend/src/speechContext.ts), [deterministic inspector](frontend/src/StrategicAgentPanel.tsx) |
| UI quality | [Visual QA](docs/VISUAL_QA.md), active design references | [Visual First candidate](docs/VISUAL_FIRST_CANDIDATE.md), existing browser checks |
| Coach-facing identity, catalog and verification | [Brand transition](docs/BRAND_TRANSITION.md), [Visual First candidate](docs/VISUAL_FIRST_CANDIDATE.md) | [Refresh command](scripts/refresh_riot_catalog.py), [draft UI](frontend/src/DraftWorkspace.tsx), [offline catalog](backend/rift_oracle/adapters/riot_catalog.py) |
| Product intent and scope | [PRODUCT_VISION](docs/PRODUCT_VISION.md) | [STRATEGIC_FOUNDATION](docs/STRATEGIC_FOUNDATION.md), [PRODUCT_SPECIFICATION](docs/PRODUCT_SPECIFICATION.md) |
| Interfaces, identity, writes, jobs | [API_CONTRACTS](docs/API_CONTRACTS.md) | [ENGINEERING_DECISIONS](docs/ENGINEERING_DECISIONS.md), [SYSTEM_ARCHITECTURE](docs/SYSTEM_ARCHITECTURE.md) |
| Local source-backed coach review | [SOURCE_BACKED_COACHING](docs/SOURCE_BACKED_COACHING.md), [scenario gate](scripts/check_grid_coaching.py) | [prefix projection](backend/rift_oracle/adapters/grid/coaching.py), [observer sessions](backend/rift_oracle/retrospective.py), [coach view](frontend/src/Retrospective.tsx) |
| Timed archive replay | [Playback guide](docs/SOURCE_BACKED_COACHING.md#timed-local-playback), [runner](backend/rift_oracle/timed_replay.py) | [Observer controls](frontend/src/TimedReplay.tsx), [clock and prefix checks](tests/adapters/test_timed_replay.py) |
| Delayed GRID observer | [Live Core runtime](docs/LIVE_CORE.md#141-local-grid-series-state-observer), [server adapter](backend/rift_oracle/adapters/grid/series_state.py) | [observer view](frontend/src/DelayedSeries.tsx), [checks](tests/backend/test_delayed_series.py) |
| GRID source-state reconstruction | [GRID_RECONSTRUCTION](docs/GRID_RECONSTRUCTION.md), [reducer](backend/rift_oracle/adapters/grid/reconstruct.py), [fictional tests](tests/adapters/test_grid_reconstruct.py) | [prefix checker](scripts/check_grid_prefixes.py), [scaling harness](scripts/benchmark_grid_reconstruction.py), [GRID_ADAPTER](docs/GRID_ADAPTER.md), [DATA_AUDIT](docs/DATA_AUDIT.md), [LIVE_CORE](docs/LIVE_CORE.md) |
| GRID acquisition, staging and audit | [GRID_ADAPTER](docs/GRID_ADAPTER.md), [sample audit](docs/audits/GRID_LOL_AUDIT_2026_11_30.md) | [full corpus command](scripts/process_grid_corpus.py), [source manifest](data_sources/grid_starter_sample_v1.json), [adapter code](backend/rift_oracle/adapters/grid/), [adapter tests](tests/adapters/), [source admission](docs/GRID_SOURCE_ADMISSION.md) |
| Ingest, availability, data rights | [DATA_ARCHITECTURE](docs/DATA_ARCHITECTURE.md), [DATA_POLICY](docs/DATA_POLICY.md) | [DATA_AUDIT](docs/DATA_AUDIT.md), [COMPETITIVE_INTEGRITY](docs/COMPETITIVE_INTEGRITY.md) |
| Draft legality and series pools | [FEARLESS_RULES](docs/FEARLESS_RULES.md), [series rehearsal](docs/FIRST_SLICE_API.md#coach-authored-series-planning), [brief_service.py](backend/rift_oracle/brief_service.py) | [Plan assessment](backend/rift_oracle/assessment.py), [conditional paths](backend/rift_oracle/series_projection.py), [series cycle tests](tests/backend/test_series_cycle.py) |
| Patch mechanics and blind-pick coverage | [Patch crosswalk](docs/PATCH_CROSSWALK.md), [cohort comparison](docs/DRAFT_COHORT_COMPARISON.md) | [Reviewed lookup](backend/rift_oracle/patch_crosswalk.py), [prefix classification](backend/rift_oracle/draft_cohort.py) |
| Public competitive preparation | [Guest boundary and Clash API](docs/FIRST_SLICE_API.md#public-competitive-free-tier-and-clash-preparation), [pool evaluation](backend/rift_oracle/clash_prep.py) | [Clash panel](frontend/src/ClashPrepPanel.tsx), [hosted browser check](scripts/check_wf159_free_tier_ui.mjs) |
| Own-team Riot sync and production review | [Application packet](docs/RIOT_PRODUCTION_APPLICATION_PACKET.md), [team cache](backend/rift_oracle/clash_sync.py), [adapter](backend/rift_oracle/adapters/kb/riot_team_sync.py) | [Local preflight](scripts/verify_clash_riot_sync.py), [consent panel](frontend/src/RiotClashSync.tsx), [isolation tests](tests/backend/test_wf160_riot_clash_sync.py) |
| Draft Forge, Tier-1 KB, Patch Regimes (`27.01+`) & Playbook Spaces | [DRAFT_FORGE_AND_KNOWLEDGE_BASE](docs/DRAFT_FORGE_AND_KNOWLEDGE_BASE.md), [ADR-013](docs/ENGINEERING_DECISIONS.md#adr-013) | [PRODUCT_SPECIFICATION P11–P12](docs/PRODUCT_SPECIFICATION.md#p12-draft-forge-and-playbook), [IMPLEMENTATION_ROADMAP v0.18](docs/IMPLEMENTATION_ROADMAP.md#post-stage-7-delivery-program-v018--phase-a-gap-closure--phase-b-draft-forge) |
| Role-based champion selection | [Forge evaluation](docs/FIRST_SLICE_API.md#evaluation), [Clash and Playbook picker](frontend/src/RoleChampionPicker.tsx) | [Navigation walkthrough](scripts/check_wf163_meta_navigation_ui.mjs), [sorting tests](tests/backend/test_wf163_navigation_and_sorting.py) |
| State, replay, freshness, timing | [LIVE_CORE](docs/LIVE_CORE.md) | API contracts, data architecture, system architecture |
| Models, targets, experiment design | [DECISION_METHODOLOGY](docs/DECISION_METHODOLOGY.md) | [MATHEMATICAL_CORE](docs/MATHEMATICAL_CORE.md), [RESEARCH_PROTOCOL](docs/RESEARCH_PROTOCOL.md), [Stage 1 registration](docs/STAGE01_GRID_PROTOCOL.md), [research command](scripts/stage01_grid_research.py), [Stage 1 acceptance](docs/audits/GRID_STAGE01_ACCEPTANCE.md), [Stage 1A protocol and gates](docs/STAGE01_REMEDIATION_PROTOCOL.md), [Stage 1A results](docs/audits/GRID_STAGE01_REMEDIATION.md), [Stage 1B protocol](docs/STAGE01B_PROTOCOL.md), [v3 registrar](scripts/stage01b_register.py), [Stage 1B verification](docs/audits/GRID_STAGE01B.md) |
| Candidate actions and explanations | [STRATEGIC_AGENT](docs/STRATEGIC_AGENT.md) | Live Core, Decision Methodology, active plan contract |
| Autonomous ops, patch refresh & recovery | [OPERATOR_GUIDE](docs/OPERATOR_GUIDE.md), [ops_runner.py](backend/rift_oracle/ops_runner.py), [demo patch index](backend/rift_oracle/patch_registry.py) | [ops_models.py](backend/rift_oracle/ops_models.py), [ops_daemon.py](scripts/ops_daemon.py), [recovery harness](scripts/check_stage07_ops_recovery.py) |
| Public Riot product review | [Review procedure](docs/RIOT_PRODUCT_REVIEW.md), [overview](frontend/overview/index.html), [privacy](frontend/privacy/index.html), [terms](frontend/terms/index.html) | [Read-only browser check](scripts/check_riot_review.mjs), [practice isolation](tests/backend/test_riot_review.py) |
| Self-hosted multi-tenant deployment | [DEPLOY](docs/DEPLOY.md), [hosted.py](backend/rift_oracle/hosted.py) | [hosted_store.py](backend/rift_oracle/hosted_store.py), [hosted_ops.py](backend/rift_oracle/hosted_ops.py), [hosted.sql](backend/rift_oracle/hosted.sql), [docker-compose.yml](docker-compose.yml) |
| Public demo security guards & wheel packaging | [demo_guards.py](backend/rift_oracle/demo_guards.py), [wheel verifier](scripts/check_wheel_cold_start.py) | [PR 6 tests](tests/backend/test_pr6_demo_guards_and_packaging.py), [.env.example](.env.example) |
| Paired H06 coaching evaluation | [H06_EVALUATION_PROTOCOL](docs/H06_EVALUATION_PROTOCOL.md), [h06_cases.py](backend/rift_oracle/h06_cases.py) | [H06 harness](scripts/check_stage07_h06_harness.py), [RESEARCH_PROTOCOL §12](docs/RESEARCH_PROTOCOL.md#12-h06--decision-effectiveness-for-coaches) |
| Coach interface and user journeys | [PRODUCT_SPECIFICATION](docs/PRODUCT_SPECIFICATION.md) | API contracts, Strategic Agent |
| JetBrains setup and agent workflow | [JETBRAINS_WORKFLOW](docs/JETBRAINS_WORKFLOW.md) | [CONTRIBUTING](CONTRIBUTING.md) |
| Judge walkthrough, user manual, AI workflow and data sources | [README](README.md), [USER_GUIDE](docs/USER_GUIDE.md), [AI showcase](AI_SHOWCASE.md) | [Methodology](docs/METHODOLOGY.md) |
| Contest submission & release freeze | [HACKATHON_SCOPE](docs/HACKATHON_SCOPE.md), [HACKATHON_RELEASE_CHECKLIST](docs/HACKATHON_RELEASE_CHECKLIST.md) | Competitive Integrity, JetBrains Workflow, [wheel verifier](scripts/check_wheel_cold_start.py) |
| Record completed AI-assisted work | Latest relevant entry in [AI_WORKFLOW_LOG](AI_WORKFLOW_LOG.md) | Referenced evidence only; do not reread the whole journal by default |
| Documentation checks | [scripts/check_docs.py](scripts/check_docs.py) | [CONTRIBUTING](CONTRIBUTING.md) |
| Documentation and artifact synchronization | [AI workflow and Drive policy](docs/AI_WORKFLOW_AND_DRIVE_POLICY.md) | Latest relevant WF entry and handoff manifest |

## Source of truth and language

- All repository content, identifiers, comments, commits, issues, and pull requests use English. User conversation may use the user's language.
- Repository specifications and accepted engineering decisions are the development baseline. Earlier planning copies are reference material.
- API_CONTRACTS owns shared interface semantics; domain documents own their domain behavior. A disagreement must be reconciled, not silently interpreted.
- Pydantic models in `contracts/python/rift_contracts/models.py` own core field/type validation; `backend/rift_oracle/http_models.py` owns the implemented transport types. Regenerate JSON Schema and TypeScript consumers in the same change. Never hand-edit generated files.
- Update this map when adding, moving, or deleting a maintained entry point. Keep it short; put detailed rules in the owning document.

## Non-negotiable product and evidence rules

- Recommendations, coach acceptance, and observed execution are separate records. Never auto-activate strategic intent.
- Kills are intermediate signals. Do not substitute kill totals for the victory objective or infer causality from correlation.
- Preserve source, availability time, event time, perspective, uncertainty, and version identity. Missing values are not zero.
- AS_KNOWN_THEN excludes future knowledge. Corrections do not rewrite the evidence originally shown to a coach.
- Keep workspace/branch/session/generation identities distinct. Plans are active per branch. Results keep their original calculation snapshot.
- Numeric probabilities require the specified validation and support. Plan-derived options must not imply measured optimality or win-rate lift.
- Keep observation, inference, simulation, synthetic data, and verified implementation visibly distinct.
- Record only checks actually executed. Do not fabricate data coverage, model quality, JetBrains use, tokens saved, or coach benefit.
- Work within the requested Kairon Rift scope. Include only relevant, authorized project materials and third-party notices.

### GRID Open Access credentials

- For assigned Kairon Rift tasks that require authenticated GRID Open Access, use the owner-authorized credential in the private `GRID API` folder referenced in the private executor handoff under the project Drive root. Use an already provisioned `RIFT_GRID_OPEN_ACCESS_KEY` or an authorized secret transfer into the local server or test process environment.
- Keep the credential value out of prompts, chat, visible tool output, command arguments, shell history, logs, screenshots, the browser, tracked IDE settings, Git, and evidence artifacts. Keep the folder and credential private. A new executor session needs its own authorized access or local provisioning. If neither is available, report the authentication blocker and continue checks using permitted fixtures.
- Verify the connection on the LoL Loopfeed first. A successful test series establishes access for that series. Each real match needs its own catalog identity, entitlement and readable Series State. Keep source handling subject to [GRID Source Admission](docs/GRID_SOURCE_ADMISSION.md).

## Efficient collaboration

- Give each agent a bounded task, owned paths, relevant contract versions, and acceptance criteria. Use separate worktrees when editing overlapping areas.
- Share concise findings and artifact paths. Do not forward entire transcripts or all specifications to every agent.
- Review a diff before claiming completion. Run the smallest check that resolves the actual risk.
- Keep the project private during development. A later public release is a separate owner-controlled action.
- Do not commit credentials, organizer codes, raw restricted datasets, personal IDE state, or private prompts.
- Keep GRID source files and full structural reports outside the repository. Full reports can contain provider-defined keys; use reviewed aggregate projections for agent context or publication. The staging reader does not admit historical receipt time, TEAM visibility, canonical gameplay, or training inputs.
- Use Caveman for concise conversation when available. Its own rules preserve code and persisted documents; do not compress away technical requirements.
- The vendored skill is [.agents/skills/caveman/SKILL.md](.agents/skills/caveman/SKILL.md). Load it only when relevant. Proxy, model routing, and runtime compression are not part of this repository setup.

## Engineering Ownership

- Take ownership of the requested outcome, not merely
  the first implementation. Persist until the acceptance
  criteria are satisfied or a genuine blocker is reached.
- Make reasonable, reversible decisions within the
  authorized scope. Avoid unnecessary clarification.
- Inspect the result, fix material defects, and verify
  the affected behavior before declaring completion.
- Prefer correctness, simplicity, and maintainability
  over superficial completeness or unnecessary complexity.
- Never trade evidence integrity or authorization
  boundaries for the appearance of success.

## Engineering Minimalism

- Implement the smallest complete, correct and maintainable change that satisfies accepted requirements. Do not optimize for line count or token count at the expense of correctness, readability or lifecycle cost.
- Before adding code, inspect the relevant implementations, callers, contracts and tests. Prefer, in order, existing project code and conventions, standard-library or native platform capabilities, already installed dependencies, then new code. Add dependencies, abstractions, wrappers, configuration or speculative features only for a demonstrated need or accepted architectural requirement.
- Fix the root cause once at the appropriate boundary. Trace affected callers, downstream consumers, generated artifacts and fixtures; preserve unrelated behavior. Prefer removing unnecessary code to adding compensating complexity.
- Test non-trivial logic and bug fixes with meaningful regression coverage. Choose verification by actual risk, domain invariants, workload and acceptance criteria, not an arbitrary test count. Run the applicable project gates and report checks that were not run.
- In reviews and audits, prioritize correctness, security and data integrity, realistic workload, test adequacy, performance and then simplicity. Trace connected paths beyond the diff; substantiate findings with concrete evidence, impact and the smallest sound fix. Do not cap or omit material findings or reduce required audit coverage.
- Record deliberate simplifications with their limits, residual risk and explicit revisit triggers in the existing backlog or engineering decision record; link material decisions in the workflow log. Do not silently defer accepted requirements or introduce a parallel debt ledger.
- Accepted specifications, architecture, source rights, provenance, temporal integrity, competitive integrity, reproducibility, coach authority, accessibility and mandatory verification take precedence over minimalism. Retain Caveman for communication; preserve the existing agent allocation and milestone-only independent review policy.

## Mandatory design system, Riot static assets and audit style (owner directive, Visual System v1.1)

- Every coach-facing UI and presentation task must use **Visual System v1.1** (`frontend/src/design/v1.1/{fonts,tokens,surfaces}.css`, `frontend/public/brand/v1.1/kairon-rift-mark.svg`, and the 46 custom SVG/React icons in `frontend/src/components/icons/`). Historical Tactical Clarity v0.4 and Visual First v0.1 archives remain preserved in the owner-designated private design system folder (legacy Drive name) as provenance references only; runtime frontend code must NOT import legacy `design/v0.4/` tokens, v0.4 fonts (`Poppins`, `Space Grotesk`, `Inter`), or `bridge.css`.
- Visual System v1.1 uses only **Zero-Black Sapphire** Dark (`#010a1d`–`#041b42` canvas, `#f8fafc` primary ink, `#bdf6ff` / `#e0ffff` Ice-Cyan accents, `#f2ffff` hover and `#010a1d` ink on filled controls). Use a smooth radial canvas and solid Forge surfaces with no background grids. Remove stale theme preferences on startup. Keep white A4 paper for print and DOC. Keep text contrast at least 4.5:1 and verify five distinct win-rate inks on Z0 and Z1. Preserve `Z0–Z3` depth surfaces, `[data-perf="low-blur"]`, `prefers-reduced-motion`, `prefers-reduced-transparency`, and `forced-colors: active`.
- Typography is strictly locked to three local self-hosted families: **Kairon Rift Heading** (owner-authored display typeface for `.brand-name` and `.series-score`), **Plus Jakarta Sans** (`@fontsource-variable/plus-jakarta-sans` for UI, headings, body, and tabular numerals), and **IBM Plex Mono** (`@fontsource/ibm-plex-mono` as the single monospace family for clocks, metadata, and IDs). Use the pure-vector `currentColor` geometric mark beside live `KAIRON RIFT` text, squircle (`12px` `--radius-slot`) champion cards/slots with vacant crosshair cues, and the tactile stopwatch dial on opaque `Z0` surfaces for replay timing. Design is the visual source of truth; executable API contracts, temporal integrity, coach authority, and source rights still govern behavior.
- Visual First: show the game, explain the decision, reveal the evidence. Prioritize game context/turn, labeled portrait rails and searchable pool, visible constraints, candidate preview and server-validated confirmation, then on-demand evidence. Preserve text, keyboard controls, provenance and unknown states. Reference prototypes are fictional; do not import mock legality, role assumptions, local state logic or unsupported features into real modes. See WF-043 implementation handoff.
- Use official Riot Games [Data Dragon](https://developer.riotgames.com/docs/lol#data-dragon) for champion catalog and official art. Build reusable champion cards and draft slots; keep labels, side, action order, status, unknowns and reasons. Resolve by stable Riot ID/key and catalog filenames, not guessed names. Refresh the current static catalog using the official versions endpoint; pin the verified version and locale for each snapshot, use the known historical patch for historical analysis, and keep cosmetic fallback separate from rules/model evidence. Use bounded, versioned local caching and graceful offline/missing-image behavior; avoid sending GRID-derived selections or private match context to third parties. Never use the latest catalog as proof of historical availability or event-specific legality. Verify Riot policies, visible required legal notice, and registration/asset/font rights before release. No API keys needed for public Data Dragon static downloads; do not solicit or store credentials for this task.
- Every independent audit brief must explicitly request the installed Caveman skill (use `/caveman` where supported or load `.agents/skills/caveman/SKILL.md` / the installed skill instructions). Do not assume default activation. Record actual activation or unavailable/fallback status; keep audit output concise but retain all material findings, severity, exact evidence, reproduction, commands, limitations and readiness verdict. Persist normal complete code and English evidence documents. This does not change WF-036: use Junie only for major milestone/prototype audits, not routine fixes.

## Visual Quality Assurance (WF-045)

- For UI work, read the [Visual QA procedure](docs/VISUAL_QA.md) alongside the active Tactical Clarity and Visual First specifications. Review the coach's actual task, truthful state, platform fit, accessibility, product specificity, token fidelity and evidence access. Preserve meaningful analytical density, official art and brand identity.
- Verify changed screens with existing Playwright/browser checks and comparable permitted screenshots at supported sizes and startup profiles. Check keyboard, zoom, contrast, recovery and uncertainty. Record evidence and unverified dimensions; critical defects block readiness regardless of a score. Never invent a score, measured benefit or conformance claim.
- The pinned Unslop Anything v3.4.0 pilot is advisory. WF-048 did not execute or incorporate the prepared `scripts/check_visual_qa.py` wrapper. Review the WF-045 handoff and WF-047 execution-boundary findings before any local preparation or execution; proceed only with a verified frontend-only, bounded, isolated scan. Otherwise record NOT_RUN and use the manual rubric. No global installation, automatic redesign, new dependency or CI gate. Triage findings against actual code and screens; preserve mandatory checks and narrow justified exceptions.

## Agent allocation and Junie credit conservation (owner decision, 2026-12-01)

- ChatGPT owns planning, architecture and evidence review. Codex is the default implementation agent for features, routine bug fixes, small refinements and regression checks.
- Reserve Junie and JetBrains AI credits for independent audits of completed major development milestones and the integrated prototype, including final competition-readiness review. Do not automatically launch Junie for each PR, minor fix, documentation edit or follow-up polish. Any exception requires explicit owner approval; do not invoke a separate CLI session to bypass this allocation.
- For minor closing changes, use targeted regressions, diff review and proportionate verification instead. Do not waive safety, source-rights or material correctness checks. Escalate material newly discovered risks to the owner; distinguish independent review from implementation-agent verification.
- PR #3 is merged; WF-032 is its independent review and the extra N1-N3 review remains NOT_RUN under WF-036. The WF-048 combined milestone awaits owner visual review and one independent audit. Use the WF-052 documentation checkpoint when preparing the audit brief. Code acceptance and publication remain separate owner decisions.

## Commands available now

```bash
uv sync --frozen
npm ci --prefix contracts --ignore-scripts
npm ci --prefix frontend
uv run python scripts/check_all.py
uv run python scripts/dev.py
```

For targeted changes:

```bash
uv run python -m pytest tests/contracts -q
uv run python -m pytest tests/backend -q
uv run python -m pytest tests/adapters -q
npm run build --prefix frontend
python3 scripts/check_docs.py
git diff --check
```

Browser checking is `node scripts/check_browser.mjs` after installing the Playwright Chromium runtime; see the verification report. The backend tests run against real temporary PostgreSQL instances. Do not mistake synthetic integration checks for a real-data audit or model validation.

`uv run python scripts/fetch_grid_sample.py` verifies or acquires the pinned sample in an external sibling directory. Follow GRID_ADAPTER for rights, resource limits and the separate audit command; never add source payloads to Git.

## Mandatory AI workflow log and Google Drive handoff

- Maintain `AI_WORKFLOW_LOG.md` at each meaningful checkpoint. Preserve earlier entries and assign a unique WF ID. Record the actor, input revision, result, executed checks, limitations, owner decision and next step. Mark unmeasured effects `NOT_MEASURED`.
- ChatGPT prepares one versioned handoff and reviews the receipt. Codex reconciles the actual checkout and writes the private Drive checkpoint. GitHub holds owner-authorized published revisions. Check versions before writing, preserve stable IDs and verify each destination by SHA-256 readback. Keep an itemized receipt and resume outstanding items. See the [single-writer procedure](docs/AI_WORKFLOW_AND_DRIVE_POLICY.md#10-single-writer-documentation-and-artifact-synchronization-wf-051-owner-approved-2026-12-02).

- Do not sync raw GRID feeds, restricted source derivatives, full private diagnostics, secrets, credentials, license codes, personal IDE state, `.git`, `.local`, `.venv`, dependencies, caches, or runtime databases. Keep licensed data outside the repository and cloud-sync folders. These exclusions override the general artifact-backup rule.
