# JetBrains Development Workflow

**Rift Oracle — Competitive Strategy Intelligence** · v0.2 · 2026-11-30

**Purpose:** a practical setup and daily workflow for the project owner, who is new to JetBrains. Repository documents, code, tests, issues and commits use English. This guide separates verified vendor/competition facts from project recommendations and completed work.

**Current evidence boundary:** the owner supplied an organizer email stating that free JetBrains codes arrive within five business days of hackathon registration; receipt and the owner's activated entitlements have not been verified. The repository now contains a runnable synthetic two-map workflow and executable checks. Its implementation does not establish an installed owner-side IDE, an activated license, an authenticated local agent or a completed JetBrains development session. Record those actions when actually performed.

Related: [AGENTS.md](../AGENTS.md), [PROJECT_STATE.md](PROJECT_STATE.md), [ENGINEERING_DECISIONS.md](ENGINEERING_DECISIONS.md), [DEVELOPMENT_BACKLOG.md](DEVELOPMENT_BACKLOG.md), [HACKATHON_SCOPE.md](HACKATHON_SCOPE.md), [AI_WORKFLOW_LOG.md](../AI_WORKFLOW_LOG.md).

## 1. Recommended starting setup

**Use PyCharm as the main workspace, Air inside the IDE to coordinate coding agents, and one primary agent initially.** Codex is the proposed primary agent if the owner's existing account provides suitable access. Junie can provide an additional implementation or review session after its available entitlement is confirmed.

This is a project recommendation for the Python backend, future research work and React/TypeScript interface. One main workspace makes it easier to inspect code, run checks, debug failures and review AI changes. PyCharm supports Python work and JavaScript/TypeScript tooling; some frontend runtime/debugger features require Pro. Check the actual entitlement before relying on those features. [PyCharm TypeScript documentation](https://www.jetbrains.com/help/pycharm/running-and-debugging-typescript.html)

| Tool | Plain-language role | Rift Oracle use |
|---|---|---|
| JetBrains Toolbox | Installs and manages JetBrains applications | Install/update the selected IDE |
| PyCharm | Editor, project navigation, run/debug and change review | Main project workspace |
| Air in IDEs | Workspace for agent sessions inside the IDE | Give focused tasks, inspect progress, review proposed changes |
| Codex | Coding agent | Proposed primary implementation agent, subject to available authorization |
| Junie | JetBrains coding agent | Optional second agent or reviewer |
| AI Assistant | Separate IDE assistance plugin | Optional; not required by this workflow |
| WebStorm | Dedicated JavaScript/TypeScript IDE | Optional later if frontend work benefits from a separate environment |
| DataGrip | Database-oriented IDE | Optional later; not a prerequisite for the first integrated scenario |

Air is not itself the model that writes every change. It hosts/orchestrates agents; each agent has its own supported models, authorization and capabilities. Current JetBrains documentation distinguishes **Air in IDEs** from the separate **Air desktop app**. This guide uses the IDE route. [Air in IDEs overview](https://www.jetbrains.com/help/air/air-in-ides-overview.html)

## 2. What the competition actually requires

The reviewed rules require a working project built with **at least one qualifying JetBrains tool**. An IDE, Air or Junie may satisfy the tooling category; using all of them is unnecessary. Other editors may also be used. Official GRID data is optional. For Category 2, the demonstration must show useful Cloud9 draft preparation through draft analysis, organization or another clearly useful draft capability. [Submission Specifics](https://cloud9.devpost.com/details/submission-specifics)

The repository may remain private during development as requested by the owner. Before submission it must be public, contain an open-source license and provide the source/assets/instructions needed to run the project. A website needs a working demo; the submission also needs methodology/tooling explanations and a public video. The rules specify a video shorter than three minutes. The optional workflow award requires a direct link to a supported account of actual JetBrains/AI use. [Official Rules](https://cloud9.devpost.com/rules)

Opening an IDE once, adding a configuration folder or writing this guide is not evidence of a meaningful development contribution. Our evidence plan records actual work, changes, review and verification. The release checklist remains in [HACKATHON_SCOPE.md](HACKATHON_SCOPE.md).

## 3. Understand accounts, licenses and costs before activation

There are separate access layers:

| Layer | What it controls | What remains unknown now |
|---|---|---|
| JetBrains Account / IDE entitlement | Access to licensed IDE features | Products and expiry dates shown in the owner's activated entitlement |
| Agent authorization | Whether Codex, Junie or another agent can run | Which existing account/plan the owner chooses |
| Model usage allowance | Provider limits, credits or API billing | Available limits and any organizer-provided AI allowance |
| GitHub account | Access to the private project repository | Local IDE authentication until performed |
| GRID/source permission | Access and permitted uses of esports data | Concrete dataset access and completed audit |

An IDE license code should not be interpreted as unlimited AI usage. Air's IDE plugin has no separate plugin license; agent access still depends on its supported authorization. Codex supports agent login through ChatGPT methods in the current Air authorization documentation; eligible JetBrains AI or configured provider credentials are other possible routes. Inspect the active authorization source in the session rather than assuming which balance is being used. [Air authorization](https://www.jetbrains.com/help/air/air-in-ides-authorization.html)

For local Air sessions, JetBrains documents support for existing provider access without a mandatory JetBrains AI subscription; provider limits/charges remain separate. Cloud execution has different requirements. The local IDE workflow is sufficient for our initial work and does not require cloud-agent setup. [Air in IDEs practical questions](https://www.jetbrains.com/air/ides/)

**Owner action when codes arrive:** follow the organizer's redemption instructions, inspect activated product names and expiry dates, and record only that nonsecret information. Never put codes, account tokens or API keys into the repository, prompts or screenshots. If five business days have passed since the actual registration date, check spam and use the organizer's support channel. No delivery date can be calculated until registration date is known.

## 4. First-time setup

### Step 1 — Install the main workspace

Use the official [PyCharm installation guide](https://www.jetbrains.com/help/pycharm/installation-guide.html) and select the owner's operating system. PyCharm supports Windows, macOS and Linux. JetBrains recommends Toolbox for application/version management; installers differ by OS and, where applicable, processor architecture. The unified PyCharm product offers free core functionality and an initial Pro trial according to the current guide. Organizer codes can be activated when received.

For this project, choose a compatible stable IDE release. Record its exact version once installed; do not write an unobserved build number into the workflow log. Use the actual system requirements on the download page rather than assumptions about the owner's device.

### Step 2 — Activate the available entitlement

Follow the redemption path supplied with the organizer code. In PyCharm, license management is available through **Help → Manage Subscriptions** or the welcome-screen license controls. Sign in to the relevant JetBrains Account and refresh its license list if required. Activation-code entry is also supported, but a promotional redemption code and an offline activation code are not necessarily the same artifact; use the instructions supplied with the code. [Register PyCharm](https://www.jetbrains.com/help/pycharm/register.html)

Record the result as `ACTIVATED` only after the IDE shows the entitlement. Implementation can proceed while codes are pending. Use the available free or trial IDE access and an actually authorized agent route; verify the received entitlement when the organizer email arrives.

### Step 3 — Open the private repository

Use the confirmed repository URL from [README.md](../README.md). Clone it through the IDE's Git/VCS entry point or open an existing local checkout. Authenticate through the normal GitHub flow when requested. Open the repository root so the agent can find `AGENTS.md` and the project documents.

First inspect:

1. `README.md` for current repository scope.
2. `AGENTS.md` for the file map and working rules.
3. `docs/PROJECT_STATE.md` for completed work, current decisions and the next task.

The checkout contains shared executable contracts, a FastAPI backend, a React/TypeScript client, a PostgreSQL store and the connected synthetic rehearsal. [FIRST_SLICE_API.md](FIRST_SLICE_API.md) identifies the implemented behavior and limits. Real source adapters, trained models and shared deployment authentication remain separate work.

### Step 4 — Enable Air for the installed IDE version

The current Air overview specifies Marketplace installation for JetBrains IDE 2026.2 and a bundled plugin starting with 2026.3. Check **Settings → Plugins** for the actual build: enable the bundled Air plugin, or install the compatible Marketplace version and restart if requested. The IDE and plugin compatibility shown locally take precedence over an old screenshot. [Air in IDEs overview](https://www.jetbrains.com/help/air/air-in-ides-overview.html)

Open **Agent Sessions** or use the main toolbar's **New Session** action. Choose an installed agent or an available registry entry. The Air quickstart supports attaching specific project files, commits and skills to a task; use that to provide the small context set identified by AGENTS.md. [Air quickstart](https://www.jetbrains.com/help/air/air-in-ides-quickstart.html)

### Step 5 — Authorize one primary agent

For Codex, choose an available ChatGPT sign-in method if the owner's account is eligible. Otherwise choose a supported, deliberately selected authorization source. Complete sign-in in the provider flow; do not paste credentials into a task. Verify the session's account/provider selection before the first substantial run. Authentication choices differ by agent and can change with versions. [Air authorization](https://www.jetbrains.com/help/air/air-in-ides-authorization.html)

Do not activate several subscriptions merely to obtain more agent choices. Start with one working route and evaluate its actual quality and usage. Add Junie or another agent when a concrete task benefits from it and access is available.

### Step 6 — Verify project instructions and Caveman discovery

The shared source of project rules is root `AGENTS.md`. Claude uses the small root `CLAUDE.md` adapter to point to those rules. Current Junie discovery prefers `.junie/AGENTS.md` exclusively if it exists; otherwise it can read root `AGENTS.md` with optional Junie playbook/rule files. Legacy `.junie/guidelines.md` is a fallback. Keep root instructions authoritative and avoid an unrelated `.junie/AGENTS.md` shadow. [Junie guidelines](https://junie.jetbrains.com/docs/guidelines-and-memory.html)

The project skill copy is [Caveman](../.agents/skills/caveman/SKILL.md). Air documents `.agents/skills` as a shared project skill location, with skills managed under **Settings → AI → Skills**. Check that Caveman appears and attach it explicitly to a short test request if needed. A skill installed in the assistant's environment is not automatically installed on the owner's computer; cloning the project copy and verifying local discovery closes that gap. [Air skills](https://www.jetbrains.com/help/air/air-in-ides-extend-agent-capabilities.html)

Use the skill only within its actual scope: concise agent conversation. Keep persistent documents, code, identifiers, comments and commits clear and complete under project rules. This setup uses no Caveman proxy or model-routing service and makes no measured token-savings claim.

### Step 7 — Configure and run the implemented workflow

Use **Python 3.12.14** and **Node.js 24.22.3**, as recorded in `.python-version` and `.nvmrc`. In the repository-root terminal, install the locked dependencies and run the checks:

```bash
uv sync --frozen
npm ci --prefix contracts --ignore-scripts
npm ci --prefix frontend
uv run python scripts/check_all.py
uv run python scripts/dev.py
```

Select the repository's `.venv` interpreter in PyCharm and the pinned Node runtime for the client. The check script validates schemas and generated consumers, runs contract and PostgreSQL workflow tests, builds the production client, and checks documentation and whitespace. The development runner serves the built client and API at `http://127.0.0.1:8000`.

The runner starts real local PostgreSQL when `RIFT_DATABASE_URL` is absent; the validated bundled development server is PostgreSQL 16.2. Its data persists under `.local/postgres` across restarts. If the bundled helper is unavailable on the owner's platform, configure a suitable PostgreSQL connection through `RIFT_DATABASE_URL` instead. This first slice runs with a fixed local coach actor and loopback access.

A useful PyCharm run configuration executes `scripts/dev.py` with the repository root as its working directory and `.venv` as its interpreter. A second configuration can execute `scripts/check_all.py`. Record successful local configuration and execution only after observing them on the owner's machine. Clean-checkout evidence belongs in the workflow log; the existence of these commands alone does not establish it.

PyCharm's frontend debugger/runtime plugins may require Pro; if unavailable, use the repository terminal commands and record the actual limitation. [PyCharm TypeScript tooling](https://www.jetbrains.com/help/pycharm/running-and-debugging-typescript.html)

## 5. A normal development task

The full development check sequence currently uses the bundled PostgreSQL helper and has been verified on Linux. For a platform without that wheel, the root README provides a runtime-only external PostgreSQL path. The owner's operating system and local verification status must be recorded when observed.

The sequence below is a Rift Oracle working agreement, not a vendor requirement.

1. **Select one backlog item.** State the user-visible behavior or contract to implement and its acceptance IDs.
2. **Give the agent a narrow reading route.** Start with AGENTS.md and current project state, then attach only the required sections/files.
3. **State the boundaries.** Identify allowed paths, dependencies, any API/schema change and the check that demonstrates completion.
4. **Let the agent implement.** It should resolve routine reversible choices within the accepted architecture and surface only material unresolved decisions.
5. **Review the diff.** Inspect changed files and behavior; request corrections where the change departs from the task or an invariant.
6. **Run the relevant checks.** Confirm the exact command, environment and result. A written test plan is not a passed test.
7. **Commit a coherent change in English.** Include why and what changed; keep changes reviewable.
8. **Update project state and workflow evidence.** Record completed facts and the next focused task without copying the entire chat.

Air provides a code-review surface for inspecting changes and sending line notes back to an agent. Review before committing and repeat only for unresolved findings. Generated commit messages can be guided by project conventions, but must describe the actual change. [Review and commit changes](https://www.jetbrains.com/help/air/air-in-ides-review-changes.html)

### Example next source-adapter and audit prompt

```text
Read AGENTS.md, docs/PROJECT_STATE.md and the data/audit reading route.
Select one named, authorized source snapshot and one event family to inspect.
Retain its source version, permitted uses and checksum before mapping fields.
Report observed IDs, units, perspective, occurrence and availability semantics.
Implement only the confirmed mapping into the canonical event contract,
with rejection or quarantine for missing prerequisites and unknown event types.
If no authorized sample is available, complete the source-access inventory
and intake validation harness; leave provider mapping and coverage unverified.
Change only the agreed adapter, fixture, test and audit-report paths.
Run the relevant checks and report their exact results and denominators.
Update the current state and AI workflow evidence with completed facts.
Preserve the existing synthetic scenario and do not infer live feed access,
real-data completeness or model quality from an adapter test.
```

The exact backlog item and paths must be filled from the repository at task time. This prompt is a template, not evidence that the task has run.

## 6. How to use multiple agents without losing coherence

Begin with one implementation agent and one review pass. Parallelize work only when ownership is clear. For example, after a shared schema is fixed, one task can implement a deterministic rules engine while another builds UI states from the same fixtures.

Use separate branches/worktrees or strictly disjoint file ownership for simultaneous edits. A shared filename must have one active writer. At integration, verify that all components use the same schema, ruleset, context and fixture versions. A reviewer should inspect the actual diff and evidence rather than trust the implementing agent's summary.

Agent roles are workflow assignments, not proven rankings of vendors:

| Role | Responsibility | Expected handoff |
|---|---|---|
| Planner | Turn the next accepted objective into a bounded task | Paths, inputs, outputs, acceptance checks |
| Implementer | Create the change | Diff, exact checks, remaining limitation |
| Reviewer | Examine correctness and contract consistency | Specific findings or bounded approval |
| Owner | Resolve product choices and review delivered behavior | Accepted intent, corrections or priorities |

Do not have every agent reread all specifications at startup. The AGENTS map identifies which source governs each kind of change. Full-file reads are justified only when the task needs the complete contract or a structural rewrite.

## 7. Context and token discipline

The main project strategy is selective context, reinforced by concise communication:

- Read the short current-state record before exploring historical work.
- Use the AGENTS task map and targeted text search to find the relevant section.
- Attach a contract, fixture or diff instead of the whole documentation folder.
- Reuse stable identifiers and point to files rather than repeat their contents.
- End tasks with changed paths, checks, unresolved facts and next action.
- Start a new focused task when the current conversation no longer helps the next change.
- Update the map when files move or authority changes.

Caveman may reduce conversational wording when invoked. Its presence does not establish lower total cost: input context, failed attempts, repeated searches, model choice and actual provider accounting also matter. Any savings statement in the final story needs a measured baseline and method; until then, record `NOT_MEASURED`.

## 8. Evidence for Best AI-Powered Workflow Story

Start collecting evidence from the first real IDE task. Use [AI_WORKFLOW_LOG.md](../AI_WORKFLOW_LOG.md) as the factual journal and prepare the final public story later.

For a meaningful work unit, record:

| Field | Example of what to record |
|---|---|
| Task | The specific coaching workflow or engineering problem |
| Tool | Actual IDE/version, Air surface, selected agent/model when known |
| Starting point | Commit or relevant input version |
| AI contribution | Proposed implementation, investigation or review |
| Human contribution | Accepted choice, corrected assumption or review finding |
| Artifact | Commit, diff, issue or permissible short recording |
| Verification | Command and result actually observed |
| Limitation | What the result does not establish |
| Measured effect | Method and result, or NOT_MEASURED |

Useful stories could involve resolving a context mismatch, correcting an invalid Fearless transition or preventing future-information leakage. These are proposed evidence opportunities, not completed achievements. Preserve unsuccessful attempts or corrected suggestions when they explain the eventual improvement.

Capture only necessary, sanitized screens or recordings on the owner's device when useful. A public example should show the task, reviewed change and verification without exposing credentials or restricted match data. Repository configuration supports reproducibility, but is not proof of actual IDE use by itself.

## 9. Configuration and data boundaries

Keep portable, nonsecret project settings under version control only when useful. Machine paths, account state, tokens and personal IDE workspace files stay local. If committing selected `.idea`, `.air` or agent settings as evidence, inspect their contents and document what they configure. Do not create decorative folders solely to imply tool usage.

Private repository visibility does not by itself authorize sending restricted data to a model provider. Use synthetic fixtures for initial agent tasks. Real GRID data follows [DATA_AUDIT.md](DATA_AUDIT.md) and [COMPETITIVE_INTEGRITY.md](COMPETITIVE_INTEGRITY.md), including source terms and processing restrictions. Do not give an agent bulk match archives just because it can read the filesystem.

## 10. Troubleshooting

| Situation | Next action |
|---|---|
| Organizer codes have not arrived | Continue implementation with available IDE/agent access; check elapsed business days from registration and organizer support if overdue |
| Local PostgreSQL helper cannot start on this platform | Check the actual startup error and configure `RIFT_DATABASE_URL` for a suitable PostgreSQL server; preserve existing data |
| The runner reports a missing client build | Run `uv run python scripts/check_all.py` or `npm run build --prefix frontend`, then start `scripts/dev.py` again |
| Air is not visible | Check installed IDE version, plugin compatibility and whether Air is enabled |
| Agent asks for payment or credentials | Inspect the selected authorization source and actual entitlement; do not assume the IDE code includes AI allowance |
| Caveman is not listed | Check AI → Skills and the project skill directory; attach the exact skill or follow that agent's supported import flow |
| Agent ignores the project map | Start at repository root, attach AGENTS.md explicitly and check for a higher-priority custom/agent-specific instruction file |
| Agent rereads all documents | Narrow the task, specify the route and ask it to report only the files needed for that task |
| Agent changes unrelated files | Review the diff, retain intended changes and request a scoped correction |
| Frontend debugging unavailable | Verify Pro/plugin entitlement; use the project's actual terminal workflow meanwhile |
| Task completes without tests | Ask for the specific acceptance check or an explicit reason it cannot run; do not record PASS |
| Parallel tasks collide | Stop overlapping writes, reconcile the shared contract, assign one writer per affected path |

## 11. Setup completion record

These entries start as unverified and must be updated only with observed evidence:

| Item | Status at guide creation |
|---|---|
| Owner operating system and machine requirements checked | NOT_VERIFIED |
| JetBrains code received and entitlement inspected | PENDING_OWNER_RECEIPT |
| PyCharm installed/version recorded | NOT_VERIFIED |
| Private repository cloned on owner's machine | NOT_VERIFIED |
| Air enabled in owner's IDE | NOT_VERIFIED |
| Primary agent authorized | NOT_VERIFIED |
| AGENTS.md and project Caveman discovered locally | NOT_VERIFIED |
| First code change reviewed and verified in JetBrains | NOT_RUN |
| Actual JetBrains evidence entered in the log | NOT_RECORDED |
| Token/time savings measured | NOT_MEASURED |

This guide and repository setup can be completed before those owner-device steps. Update the journal as each real step is performed rather than rewriting the preparation stage as completed IDE use.

## 12. Official references and refresh policy

Reviewed on **2026-11-30**. Vendor UI, supported versions, entitlements and offers may change; verify the relevant page when the local step is performed.

- [Competition Rules](https://cloud9.devpost.com/rules)
- [Competition Submission Specifics](https://cloud9.devpost.com/details/submission-specifics)
- [Air in IDEs overview](https://www.jetbrains.com/help/air/air-in-ides-overview.html)
- [Air in IDEs practical questions](https://www.jetbrains.com/air/ides/)
- [Install PyCharm](https://www.jetbrains.com/help/pycharm/installation-guide.html)
- [Register PyCharm](https://www.jetbrains.com/help/pycharm/register.html)
- [PyCharm TypeScript runtime/debugger setup](https://www.jetbrains.com/help/pycharm/running-and-debugging-typescript.html)
- [Air quickstart](https://www.jetbrains.com/help/air/air-in-ides-quickstart.html)
- [Air authorization](https://www.jetbrains.com/help/air/air-in-ides-authorization.html)
- [Air review and commit workflow](https://www.jetbrains.com/help/air/air-in-ides-review-changes.html)
- [Air agent capabilities and skills](https://www.jetbrains.com/help/air/air-in-ides-extend-agent-capabilities.html)
- [Junie guidelines and memory](https://junie.jetbrains.com/docs/guidelines-and-memory.html)
- [Junie environment variables and instruction precedence](https://junie.jetbrains.com/docs/environment-variables.html)

The organizer-email delivery promise is user-supplied correspondence, not an independently verified entitlement. Its tracking URLs, codes and private headers are not reproduced.
