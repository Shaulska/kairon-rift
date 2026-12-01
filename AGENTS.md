# Rift Oracle — agent entry point

Rift Oracle is an integrated League of Legends coaching decision-support system. Optimize for map and series victory. Draft, opponent scouting, timing, live/replay context, review, and the next plan share one versioned state. The coach retains final authority.

## Start with the smallest useful context

1. Read this file and [PROJECT_STATE](docs/PROJECT_STATE.md).
2. Run `git status --short` and inspect the relevant recent diff. Preserve unrelated work.
3. Pick one route below. Read relevant headings before expanding to full documents.
4. Load additional contracts only when the change touches their behavior. A requested full audit still requires full coverage.
5. End with changed files, checks actually run, limitations, and the next concrete task. Update state only when it changed.

Use `rg --files` to locate files and `rg -n '^##|symbol' path` to find sections. Bound tool output. Do not dump the documentation directory into context. Read the implementation coverage record before assuming that the full design is implemented.

## File map and reading routes

| Task | Read first | Expand when needed |
|---|---|---|
| Current progress and next task | [PROJECT_STATE](docs/PROJECT_STATE.md), [DEVELOPMENT_BACKLOG](docs/DEVELOPMENT_BACKLOG.md) | [IMPLEMENTATION_ROADMAP](docs/IMPLEMENTATION_ROADMAP.md) |
| Implemented HTTP behavior | [FIRST_SLICE_API](docs/FIRST_SLICE_API.md), [backend/rift_oracle/app.py](backend/rift_oracle/app.py) | [http_models.py](backend/rift_oracle/http_models.py), [API_CONTRACTS](docs/API_CONTRACTS.md) |
| Shared types and generation | [CONTRACT_TOOLCHAIN](docs/CONTRACT_TOOLCHAIN.md), [models.py](contracts/python/rift_contracts/models.py) | [generator](scripts/generate_contracts.py), [contract tests](tests/contracts/test_contracts.py) |
| Domain transitions and persistence | [domain.py](backend/rift_oracle/domain.py), [store.py](backend/rift_oracle/store.py) | [backend tests](tests/backend/test_connected_workflow.py), relevant domain specification |
| Fixture, runtime and verification | [fixture README](fixtures/synthetic/README.md), [FIRST_SLICE_VERIFICATION](docs/FIRST_SLICE_VERIFICATION.md) | [dev runner](scripts/dev.py), [database helper](scripts/local_postgres.py), [checks](scripts/check_all.py) |
| Client implementation | [frontend README](frontend/README.md), [App.tsx](frontend/src/App.tsx) | [API client](frontend/src/api.ts), [styles](frontend/src/styles.css), [browser check](scripts/check_browser.mjs) |
| Product intent and scope | [PRODUCT_VISION](docs/PRODUCT_VISION.md) | [STRATEGIC_FOUNDATION](docs/STRATEGIC_FOUNDATION.md), [PRODUCT_SPECIFICATION](docs/PRODUCT_SPECIFICATION.md) |
| Interfaces, identity, writes, jobs | [API_CONTRACTS](docs/API_CONTRACTS.md) | [ENGINEERING_DECISIONS](docs/ENGINEERING_DECISIONS.md), [SYSTEM_ARCHITECTURE](docs/SYSTEM_ARCHITECTURE.md) |
| GRID source-state reconstruction | [GRID_RECONSTRUCTION](docs/GRID_RECONSTRUCTION.md), [reducer](backend/rift_oracle/adapters/grid/reconstruct.py), [fictional tests](tests/adapters/test_grid_reconstruct.py) | [prefix checker](scripts/check_grid_prefixes.py), [scaling harness](scripts/benchmark_grid_reconstruction.py), [GRID_ADAPTER](docs/GRID_ADAPTER.md), [DATA_AUDIT](docs/DATA_AUDIT.md), [LIVE_CORE](docs/LIVE_CORE.md) |
| GRID acquisition, staging and audit | [GRID_ADAPTER](docs/GRID_ADAPTER.md), [current audit](docs/audits/GRID_LOL_AUDIT_2026_11_30.md) | [source manifest](data_sources/grid_starter_sample_v1.json), [adapter code](backend/rift_oracle/adapters/grid/), [adapter tests](tests/adapters/), [source admission](docs/GRID_SOURCE_ADMISSION.md) |
| Ingest, availability, data rights | [DATA_ARCHITECTURE](docs/DATA_ARCHITECTURE.md) | [DATA_AUDIT](docs/DATA_AUDIT.md), [COMPETITIVE_INTEGRITY](docs/COMPETITIVE_INTEGRITY.md) |
| Draft legality and series pools | [FEARLESS_RULES](docs/FEARLESS_RULES.md) | API contracts and the relevant product journey |
| State, replay, freshness, timing | [LIVE_CORE](docs/LIVE_CORE.md) | API contracts, data architecture, system architecture |
| Models, targets, experiment design | [DECISION_METHODOLOGY](docs/DECISION_METHODOLOGY.md) | [MATHEMATICAL_CORE](docs/MATHEMATICAL_CORE.md), [RESEARCH_PROTOCOL](docs/RESEARCH_PROTOCOL.md) |
| Candidate actions and explanations | [STRATEGIC_AGENT](docs/STRATEGIC_AGENT.md) | Live Core, Decision Methodology, active plan contract |
| Coach interface and user journeys | [PRODUCT_SPECIFICATION](docs/PRODUCT_SPECIFICATION.md) | API contracts, Strategic Agent |
| JetBrains setup and agent workflow | [JETBRAINS_WORKFLOW](docs/JETBRAINS_WORKFLOW.md) | [CONTRIBUTING](CONTRIBUTING.md) |
| Contest submission | [HACKATHON_SCOPE](docs/HACKATHON_SCOPE.md) | Competitive Integrity, JetBrains Workflow |
| Record completed AI-assisted work | Latest relevant entry in [AI_WORKFLOW_LOG](AI_WORKFLOW_LOG.md) | Referenced evidence only; do not reread the whole journal by default |
| Documentation checks | [scripts/check_docs.py](scripts/check_docs.py) | [CONTRIBUTING](CONTRIBUTING.md) |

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
- Work within the requested Rift Oracle scope. Include only relevant, authorized project materials and third-party notices.

## Efficient collaboration

- Give each agent a bounded task, owned paths, relevant contract versions, and acceptance criteria. Use separate worktrees when editing overlapping areas.
- Share concise findings and artifact paths. Do not forward entire transcripts or all specifications to every agent.
- Review a diff before claiming completion. Run the smallest check that resolves the actual risk.
- Keep the project private during development. A later public release is a separate owner-controlled action.
- Do not commit credentials, organizer codes, raw restricted datasets, personal IDE state, or private prompts.
- Keep GRID source files and full structural reports outside the repository. Full reports can contain provider-defined keys; use reviewed aggregate projections for agent context or publication. The staging reader does not admit historical receipt time, TEAM visibility, canonical gameplay, or training inputs.
- Use Caveman for concise conversation when available. Its own rules preserve code and persisted documents; do not compress away technical requirements.
- The vendored skill is [.agents/skills/caveman/SKILL.md](.agents/skills/caveman/SKILL.md). Load it only when relevant. Proxy, model routing, and runtime compression are not part of this repository setup.

## Agent allocation and Junie credit conservation (owner decision, 2026-12-01)

- ChatGPT owns planning, architecture and evidence review. Codex is the default implementation agent for features, routine bug fixes, small refinements and regression checks.
- Reserve Junie and JetBrains AI credits for independent audits of completed major development milestones and the integrated prototype, including final competition-readiness review. Do not automatically launch Junie for each PR, minor fix, documentation edit or follow-up polish. Any exception requires explicit owner approval; do not invoke a separate CLI session to bypass this allocation.
- For minor closing changes, use targeted regressions, diff review and proportionate verification instead. Do not waive safety, source-rights or material correctness checks. Escalate material newly discovered risks to the owner; distinguish independent review from implementation-agent verification.
- PR #3: WF-032 is the completed milestone audit. WF-034 has Codex verification of N1-N3; the separate closing Junie check is not requested under the owner's WF-036 allocation decision. Record it as NOT_RUN, not PASS. Reconcile this policy and WF-035/WF-036 into the local checkout without changing historical evidence. Owner code acceptance, commit, push and merge remain separate decisions.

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

- **Every AI development agent must maintain `AI_WORKFLOW_LOG.md` continuously.** Read its latest relevant entries at task start. This is the authoritative working evidence journal for the Best AI-Powered Workflow Story award. Update it at each meaningful task/checkpoint (including failures, fixes, review and owner decisions), before declaring completion or handing off. Preserve prior entries; add unique WF IDs and record actual agent/tool, task, input revision, output, checks, limitations, human decision and next step. Mark unmeasured effects `NOT_MEASURED`; distinguish reported from reproduced results.
- Preserve durable AI-created and AI-modified project artifacts, code, tests and documentation in the owner-designated Google Drive mirror, `Rift Oracle/PycharmProjects/rift-oracle/`, or the appropriate `PycharmProjects/` subfolder for non-repository deliverables. Preserve relative paths and record the branch, revision and uncommitted diff. Compare the existing mirror before writing and verify the resulting files. Keep the working journal and root convenience copy in agreement. Git remains authoritative. Never overwrite a newer or dirty worktree, commit, push or merge without appropriate owner approval. If Drive access is unavailable, supply the permitted files/manifest for handoff, record `DRIVE_SYNC_PENDING`, and do not claim a completed upload.
- Do not sync raw GRID feeds, restricted source derivatives, full private diagnostics, secrets, credentials, license codes, personal IDE state, `.git`, `.local`, `.venv`, dependencies, caches, or runtime databases. Keep licensed data outside the repository and cloud-sync folders. These exclusions override the general artifact-backup rule.
- Detailed standing owner policy: [AI_WORKFLOW_AND_DRIVE_POLICY.md on Google Drive](https://docs.google.com/document/d/17oTDdTMgFZ-eoZqp082qQZVGTaABvEKT/edit). Durable artifact destination: [PycharmProjects](https://drive.google.com/drive/folders/1w7IsgeX2ECiZdjhJ7QYKanIZL-dw8vDg).
