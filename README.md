# Kairon Rift

**Cloud9 · Category 2 — League of Legends coaching.** Down 0–1 to FlyQuest, should Cloud9 spend Jayce in Game 2 if Rumble goes, or keep him for Game 3? In a Fearless BO5, a pick removes a champion from both teams for the rest of the series. A ban lasts one map.

One **Coaching IDE** connects scouting → Fearless draft branches → active plan → review → next map. The grounded voice and text Agent can explain the evidence. Only the coach confirms a draft and activates a plan.

[Live judge demo and Game 2 preview](https://kairon-rift.com) · [Product tour](https://kairon-rift.com/overview/) · [Judge / Team sign-in](https://kairon-rift.com/?signin=1)

## Two-minute judge walkthrough

1. **Open the scenario.** Sign in with your assigned account and select **Start Game 2 practice**. The score, ten spent champions and 05:20 note are scripted.
2. **Check FlyQuest.** In Scouting, compare Jayce picks in all Game 2 drafts with picks when open. Check how often he was the team's first pick.
3. **Compare branches.** In Draft, set the starting five, choose **Assess a series plan** and compare legal branches. Try Bram at TOP. Test a Rumble ban and a Jayce denial.
4. **Inspect the cost.** Ask Kairon “What stays open for TOP next game?” Check the remaining pool before confirming a branch. The deterministic tools work without an AI key.
5. **Carry the decision forward.** Review the plan and both brief audiences. Activate explicitly, log a manual result and check the next map's exclusions in **Review & Carry**.

## JetBrains tooling evidence

| Tool | Project evidence |
|---|---|
| PyCharm Professional | [PyCharm build and session record](docs/JETBRAINS_WORKFLOW.md) documents IDE use. Professional entitlement is unverified. |
| JetBrains Air | The owner directed Codex in PyCharm. [Three audit-to-fix examples](AI_SHOWCASE.md) trace changes to commits and tests. |
| Junie | Independent milestone reviews WF-028, WF-032, WF-092, WF-098, WF-103, WF-109, WF-118 and WF-202. See the [workflow log](AI_WORKFLOW_LOG.md). |
| Shared run configurations | [Dev](.idea/runConfigurations/Kairon_Rift_Dev.xml) and [Checks](.idea/runConfigurations/Kairon_Rift_Checks.xml) use the project interpreter and working directory. |

[AI workflow story](AI_SHOWCASE.md) · [Methodology, samples and data rights](docs/METHODOLOGY.md) · [Current verification and release status](docs/PROJECT_STATE.md#current-stage)

The historical sample describes past drafts. Predictive estimates remain null (`MODEL_NOT_ADMITTED`). Live scrim telemetry is `SCRIM_FEED_NOT_PROVISIONED`. Human evaluation remains `human_coach_validation: NOT_RUN` and cross-OS verification remains `PENDING_CROSS_OS_MATRIX`. The walkthrough is a suggested route. Completion time and coach benefit are unmeasured. The public links identify the demo destination. This branch needs review before deployment.

**Visual System v1.1** uses a dark-only Zero-Black Sapphire and Ice-Cyan palette on a grid-free canvas. Print and DOC keep white A4 paper. See the [brand transition](docs/BRAND_TRANSITION.md), [coaching decisions](docs/PRODUCT_SPECIFICATION.md#11-end-to-end-acceptance-scenarios) and [evaluation protocol](docs/RESEARCH_PROTOCOL.md#12-h06--decision-effectiveness-for-coaches).

**Kairon Rift 0.1.0** · [AGPL-3.0-only](LICENSE) · [Notices](NOTICE) · [Private repository](https://github.com/Shaulska/kairon-rift) pending owner-authorized release.

## Start here

- **Agents:** read [AGENTS.md](AGENTS.md) and [PROJECT_STATE.md](docs/PROJECT_STATE.md), then follow one task-specific route.
- **Project owner:** use the [delivery roadmap](docs/IMPLEMENTATION_ROADMAP.md) for current priorities and [project state](docs/PROJECT_STATE.md) for verified capabilities.
- **Developers:** read [CONTRIBUTING.md](CONTRIBUTING.md), [ENGINEERING_DECISIONS.md](docs/ENGINEERING_DECISIONS.md), and the relevant item in [DEVELOPMENT_BACKLOG.md](docs/DEVELOPMENT_BACKLOG.md).
- **Product review:** start with [PRODUCT_VISION.md](docs/PRODUCT_VISION.md) and [PRODUCT_SPECIFICATION.md](docs/PRODUCT_SPECIFICATION.md).

### Coach walkthrough for the local candidate

Select **Start Game 2 practice**. The fictional Cloud9–FlyQuest opener leaves a 0–1 score, ten spent picks and a staff note at 05:20. The real team names identify the matchup for this exercise. The opener and note were scripted.

1. Choose **Review & Carry** and **Map 1**. Check the result, spent picks and staff note. Return to **Draft** and select **Set starting five** to register the six-player preset.
2. Select **Assess a series plan** and **Compare legal branches**. Kira covers neither target. Use **Change starters** to put Bram in TOP, apply the change and **Reassess with current five**.
3. Compare the names left for each starter in Game 3. Stress-test FlyQuest banning Rumble and taking Jayce first. Try Ornn without committing turns.
4. Confirm **Lock Jayce** only if ready to record the entire draft. Ask Kairon **What stays open for TOP next game?** Both teams spend picks. Bans expire.
5. Turn the 05:20 note into a role task. Review player visibility before issuing a brief. Activate separately, log a manual result and record whether the condition occurred.

See the [timed rehearsal and pilot worksheet](docs/COACH_REHEARSAL.md) for the optional scouting step, failure cases and evaluation criteria. Ask Kairon supports deterministic questions without an API key.

After building the frontend, run `.venv/bin/python scripts/check_coach_experience.py` with Playwright Chromium installed or point `RIFT_BROWSER_EXECUTABLE` to an installed Chrome executable. This starts a temporary loopback database, creates 36 fictional maps and checks the workflow in Chrome (including the accessible in-app confirmation dialogs). Screenshots stay under `.test-artifacts/coach/`. The test needs no external source credentials.

## Run locally

Use Python **3.12.14**, Node.js **24.22.3**, npm and uv. Runtime pins and exact dependency locks are committed. From the repository root:

```bash
uv sync --frozen
npm ci --prefix contracts --ignore-scripts
npm ci --prefix frontend
uv run python scripts/check_all.py
uv run python scripts/dev.py
```

### Judge Evaluation Guide

Choose whichever evaluation path fits your environment. A clean clone always boots offline with zero credentials or external files:

| Path | Setup & Credentials | Command / Entry | What You Can Evaluate |
|---|---|---|---|
| **1. Hosted live demo** *(when provided in Devpost)* | Zero local setup; individual judge email and password from the private Devpost instructions | Open submitted HTTPS demo URL -> sign in with your judge email and password (`HOSTED_TEAM` isolated team workspace) | Live coach workspace on permitted public Leaguepedia + Data Dragon + built-in synthetic data without installing Python or Node; each judge has an isolated team workspace, playbooks, and timed replay session |
| **2. Clean offline clone** *(default)* | Zero API keys, zero external datasets | `uv run python scripts/dev.py` (optional portraits: `uv run python scripts/refresh_riot_catalog.py`) | Full connected cycle on built-in `SYNTHETIC` fixtures + `Manual BO3/BO5`, Draft Forge, Plan Monitor + Timed Replay, Review-to-Next-Draft Fearless carryover, Dual Staff/Player Briefs, Strategic Agent, Playbooks, BYOD `.rofl`/CSV/JSON scrim import |
| **3. Real Tier-1 pro teams** *(keyless, ~2 min)* | Zero API keys; outbound HTTPS to Riot Data Dragon + Leaguepedia | `uv run python scripts/sync_all_data.py --once` then `uv run python scripts/dev.py --local-data ../kairon-local-data` | Real Tier-1 major-league teams (`LCK/LPL/LEC/LCP/LCS`, e.g., Cloud9 vs FlyQuest) across `Meta & Patches`, `Matchups 1v1 & 2v2`, `Draft Forge`, and `Opponent scouting` (Games 1–5 pick/ban counts) |
| **4. Judge-supplied GRID / Oracle's Elixir / Riot sources** | Your own local `stl-hackathon-2026-grid-starter`, `RIFT_GRID_OPEN_ACCESS_KEY`, CSV, or `RIFT_RIOT_API_KEY` | See [Connecting your own GRID, Oracle's Elixir, or Riot sources](#connecting-your-own-grid-oracles-elixir-or-riot-sources) below | Verified Cloud9 historical retrospective (`--source-coaching`), direct archive Plan Monitor (`--source-root`), read-only GRID Series State (`--grid-series-id`), `@15m` Oracle's Elixir KB enrichment, and scoped SoloQ |

Open **http://127.0.0.1:8000**. Choose **Create synthetic series**, fill or enter the legal fixture draft, lock it, and explicitly activate the proposed plan. Use the replay checkpoints to inspect changing conditions, record a coach response, confirm the disclosed result, and prepare map 2. The second draft uses the reduced champion pool. [Frontend walkthrough](frontend/README.md)

Without a local Data Dragon cache, champion cards gracefully display clean text fallbacks. To download official Riot champion portraits for offline use (~3 s, public CDN, no API key), run:

```bash
uv run python scripts/refresh_riot_catalog.py
```

The default runner starts a real PostgreSQL 16.2 process from the development dependency and retains local workspace data in the ignored `.local/postgres` directory. It needs no Docker service. The full installation and check path above is verified on Linux and on macOS 26.2 arm64 with the bundled database. Credentials and local state stay outside version control. The server binds to loopback and provides one local actor; it is not a shared deployment.

For a platform without the bundled database wheel, use an independently managed PostgreSQL instance for the application. Set `RIFT_DATABASE_URL` in the shell, then use this runtime-only path:

```bash
uv sync --frozen --no-dev
npm ci --prefix frontend
npm run build --prefix frontend
uv run --no-dev python scripts/dev.py
```

`.env.example` is a template and is not loaded automatically. The contract/backend/browser verification commands still require the bundled development database; setting an external URI does not redirect those isolated tests or establish cross-platform verification.

### Optional local data-backed judge run

A clean clone stays offline on `SYNTHETIC_FIXTURE`; it starts without API keys or public-data requests. To build an optional private local archive, run the opt-in CLI from the repository root:

```bash
uv run python scripts/sync_all_data.py --once
uv run python scripts/dev.py --local-data ../kairon-local-data
```

Then open **http://127.0.0.1:8000**, pick two archive teams under **Coach match setup** (for example Cloud9 and FlyQuest), enter the patch you are preparing for, create the series, and open **Meta & Intel → Opponent scouting**. The opponent is preselected; Games 1–5 show separate pick and ban counts, and a finding can be attached to a plan assumption.

The first Leaguepedia sync starts at January 1 UTC of the current year, then uses a 14-day overlap; requests are spaced at least two seconds apart. Riot Data Dragon editions and the current champion catalog refresh from Riot's public static CDN. Databases, caches, downloaded portraits, and the CC BY-SA 3.0 Leaguepedia rows stay in `../kairon-local-data/`, outside Git. Leaguepedia publication timestamps are unavailable, so the 24-hour maturity proxy starts at match end; a row is additionally hidden until its first local receipt is at or before the requested `as_of`. Archive team IDs derive from normalized display names; rebrands are not merged automatically. A changed row for an already-seen `GameId` is withheld, reported, and does not replace the first local version. This work runs only when the CLI is invoked, never during an API request. `Open Kairon Rift.command` opts into discovery when it finds the sibling data directory or GRID starter; otherwise it starts without external archives.

### Connecting your own GRID, Oracle's Elixir, or Riot sources

- **Raw `stl-hackathon-2026-grid-starter` checkout (no ML dependencies required):** Place the official GRID starter repository beside this checkout at `../stl-hackathon-2026-grid-starter` (outside Git):
  - **Cloud9 historical retrospective & timed archive replay (pinned series `2953533`):**
    ```bash
    uv run python scripts/dev.py --build --source-coaching
    ```
    Open **Lab & Verification → Source-backed review** (or **Timed replay**) to inspect the verified 8-checkpoint historical prefixes. See [SOURCE_BACKED_COACHING.md](docs/SOURCE_BACKED_COACHING.md).
  - **Stage 5 Plan Monitor directly on local `.jsonl.zst` archives:**
    ```bash
    uv run python scripts/dev.py --source-root ../stl-hackathon-2026-grid-starter
    ```
    (Combine with `--local-data ../kairon-local-data --grid-starter ../stl-hackathon-2026-grid-starter` to run archive telemetry alongside real Tier-1 KB and Leaguepedia scouting.)
  - **GRID scouting store & frozen `M02_L2_cond` weights note:** A raw `stl-hackathon-2026-grid-starter` checkout does not bundle precomputed `scouting_stage02.sqlite` or `kr-grid-02-frozen/`. For fast real-team scouting without installing optional ML packages, use Path 3 (`scripts/sync_all_data.py --once`). Rebuilding GRID-backed scouting and frozen `M02` artifacts locally requires the optional research dependency group (`uv sync --frozen --group research`) plus the documented Stage 1/2 scripts (`scripts/stage01_kr_grid_02.py`, `scripts/build_stage02_scouting_store.py`), then passing `--scouting-db` / `--m02-frozen-dir`.
- **Your own GRID Open Access API key (`RIFT_GRID_OPEN_ACCESS_KEY`):** Configure the key in the local server environment (never commit it) and pass `--grid-series-id`:
  ```bash
  RIFT_GRID_OPEN_ACCESS_KEY="<your-key>" uv run python scripts/dev.py --build --grid-series-id 3
  ```
  Open **Source-backed review → Delayed series**. Series `3` is the public LoL Loopfeed test series; replace it with any entitled LoL `series_id` available to your key. Open Access keys authorize read-only Series State GraphQL, whereas GRID File Download (`.jsonl.zst`) returns `HTTP 403 ACCESS_DENIED` without elevated entitlement. [Delayed observer runtime](docs/LIVE_CORE.md#141-local-grid-series-state-observer)
- **Authorized Oracle's Elixir CSVs (`NON_COMMERCIAL_RESEARCH_ONLY`):** Oracle's Elixir is never downloaded automatically. Place authorized CSVs in `../kairon-local-data/oracles_elixir/` (or pass `--oracle-dir <external-dir>`) and run `uv run python scripts/sync_all_data.py --once` to add `@15m` lane deltas to `tier1_kb.sqlite`.
- **Optional Riot Match-v5 SoloQ (`RIFT_RIOT_API_KEY`):** Supply an external Tier-1 roster JSON via `--soloq-roster <external-path>` with `RIFT_RIOT_API_KEY` set in the shell environment when running `scripts/sync_all_data.py --once`.

A failed source refresh keeps the last good cache and is reported as a failed sync; judges can still launch the offline fixture path without any source access.

The check command validates generated contracts, contract fixtures, PostgreSQL integration behavior, client types/build, documentation, and whitespace. Browser verification is separate:

```bash
npm exec --prefix frontend -- playwright install chromium
node scripts/check_browser.mjs
```

The browser script starts its own isolated local database and server. See [FIRST_SLICE_VERIFICATION](docs/FIRST_SLICE_VERIFICATION.md) for the observed environment, results, and supported browser override. See [CONTRACT_TOOLCHAIN](docs/CONTRACT_TOOLCHAIN.md) before changing shared schemas.

## 1. Owner-approved product direction

| Decision | Meaning |
|---|---|
| Preserve the broad product vision | The competition demonstration is a proof of selected working capabilities, not the ceiling of the architecture |
| Components form one dynamic system | New evidence and map outcomes update shared context, the plan, and subsequent advice |
| Timing is central | Preparation, resources, items, macro actions, and countermeasures have conditions and deadlines |
| Prepare for a specific opponent | Form, style, draft ranges, habits, and observed execution inform context |
| Cover the complete coaching cycle | Preparation, draft, map analysis, and review feed the next iteration |
| Coaches retain final authority | Oracle proposes and explains; it does not control players or the game client |
| Optimize decisions toward victory | Compare admissible paths to map and series victory; coach activation establishes strategic intent |
| Assess the coach's own plan | Compare the submitted idea with legal alternatives using roster fit, opponent responses, patch evidence and the later-map pool |
| Make the meta and patch actionable | Explain which picks, compositions, plan assumptions or timing windows a verified change may affect and what evidence supports the conclusion |

The owner has approved the readiness recommendations and an English-only repository. Detailed design choices remain subject to implementation evidence. Acceptance of a design is not technical or empirical validation.

## 2. Documentation map

| Document | Question answered |
|---|---|
| [PRODUCT_VISION](docs/PRODUCT_VISION.md) | Who is the product for, and why does the connected adaptive cycle matter? |
| [DECISION_METHODOLOGY](docs/DECISION_METHODOLOGY.md) | How does a victory objective become comparable options and a timely decision? |
| [STRATEGIC_FOUNDATION](docs/STRATEGIC_FOUNDATION.md) | How do scenario ranges, timing, the series objective, and uncertainty interact? |
| [PRODUCT_SPECIFICATION](docs/PRODUCT_SPECIFICATION.md) | What does a coach do, and how should P01–P11 behave? |
| [SYSTEM_ARCHITECTURE](docs/SYSTEM_ARCHITECTURE.md) | How do components maintain shared context and feedback? |
| [DATA_ARCHITECTURE](docs/DATA_ARCHITECTURE.md) | How are data, provenance, availability, permissions, and versions represented? |
| [DATA_POLICY](docs/DATA_POLICY.md) | Which source cohorts, attribution rules, and privacy boundaries govern ingested data? |
| [DATA_AUDIT](docs/DATA_AUDIT.md) | How will actual source coverage be measured, and what remains unexamined? |
| [GRID_SOURCE_ADMISSION](docs/GRID_SOURCE_ADMISSION.md) | Which pinned source terms and handling boundaries govern the first audit? |
| [GRID_ADAPTER](docs/GRID_ADAPTER.md) | How do acquisition, bounded staging and reproducible audit commands work? |
| [GRID LoL audit](docs/audits/GRID_LOL_AUDIT_2026_11_30.md) | What was measured in the metadata and three complete selected feeds? |
| [FEARLESS_RULES](docs/FEARLESS_RULES.md) | How are draft legality, champion availability, and series transitions formalized? |
| [MATHEMATICAL_CORE](docs/MATHEMATICAL_CORE.md) | How are modules M01–M09 defined and evaluated? |
| [RESEARCH_PROTOCOL](docs/RESEARCH_PROTOCOL.md) | How are H01–H06 evaluated and models admitted for a specific use? |
| [LIVE_CORE](docs/LIVE_CORE.md) | How do state, clocks, replay, corrections, and between-map changes work? |
| [STRATEGIC_AGENT](docs/STRATEGIC_AGENT.md) | How do admissible observations and estimates become an explainable option? |
| [API_CONTRACTS](docs/API_CONTRACTS.md) | Which fields, versions, lifecycles, and routes connect the system? |
| [FIRST_SLICE_API](docs/FIRST_SLICE_API.md) | Which endpoints and synthetic behaviors are implemented now? |
| [CONTRACT_TOOLCHAIN](docs/CONTRACT_TOOLCHAIN.md) | How do Python contracts generate JSON Schema and TypeScript? |
| [FIRST_SLICE_VERIFICATION](docs/FIRST_SLICE_VERIFICATION.md) | What was executed, what passed, and what remains outside this milestone? |
| [QUALITY_PROTOCOL](docs/QUALITY_PROTOCOL.md) | Which verification gates, evidence standards, and UI QA rules govern releases? |
| [DEPLOY](docs/DEPLOY.md) | How is opt-in self-hosted multi-tenant mode (`RIFT_MODE=hosted`) deployed and recovered? |
| [COMPETITIVE_INTEGRITY](docs/COMPETITIVE_INTEGRITY.md) | Which modes and confirmed permissions govern data and advice? |
| [HACKATHON_SCOPE](docs/HACKATHON_SCOPE.md) | How will the competition version demonstrate readiness and fit? |
| [IMPLEMENTATION_ROADMAP](docs/IMPLEMENTATION_ROADMAP.md) | Which dependencies and evidence determine implementation order? |
| [JETBRAINS_WORKFLOW](docs/JETBRAINS_WORKFLOW.md) | How should the owner set up JetBrains and perform real agent-assisted development? |
| [ENGINEERING_DECISIONS](docs/ENGINEERING_DECISIONS.md) | Which startup choices and contract clarifications are accepted? |
| [DEVELOPMENT_BACKLOG](docs/DEVELOPMENT_BACKLOG.md) | What are the next bounded tasks and their acceptance evidence? |
| [AI_WORKFLOW_LOG](AI_WORKFLOW_LOG.md) | What was actually done with AI, reviewed by a human, and verified? |

All maintained repository content is in English. The agent map narrows routine reading; this index supports complete product or technical review.

## 3. Reading paths

**Product:** Product Vision, Decision Methodology, Strategic Foundation, then relevant Product Specification journeys.

**System integration:** System Architecture, API Contracts, then Strategic Agent. Live Core and Mathematical Core define their portions of the same cycle.

**Data and evidence:** GRID Adapter and the current GRID audit for implemented source work; Data Architecture, Data Audit, Fearless Rules, Research Protocol, and Competitive Integrity for the broader contracts.

**Implementation and demonstration:** Project State, Engineering Decisions, Development Backlog, Implementation Roadmap, Hackathon Scope, and relevant workflow-log entries.

Separate files describe different levels of one system. They do not represent disconnected products.

## 4. Core design commitments

### Decision methodology

Every feature or model starts with a coaching question, map/series objective, admissibility conditions, and an evaluation of its incremental value. Event prediction and the effect of taking an action are separate questions. Recursive feature schemas, availability chronology, identity uncertainty, and coverage over all eligible decision opportunities support reproducible analysis.

### Continuous series context

DecisionContext captures map state, historical cutoff, series memory, plan version, opponent beliefs, perspective, rules, and model versions. Workspace and branch identity are stable; replay sessions and execution generations are distinct. Previous maps enter only after their evidence becomes available. Future maps are excluded.

### Three decision horizons

Series plan, map plan, and action window are connected. A state change can close a window, produce a new proposal, and inform the next map's plan.

### Adaptation and authority

Observations, estimates, and conditions update automatically. A material change of intent creates a proposed revision that the coach activates. Local context or posterior updates do not imply global model retraining. Recommendation, coach response, observed execution, and outcome remain separate.

### Timing and actionable output

An option includes its objective, prerequisites, preparation time, opening and closing conditions, expiry, next check, and fallback. A probability alone does not satisfy this action contract. Plan-derived and deterministic options have explicit provenance; model-derived ranking requires its own validation.

### The role of kills

Total kills, team kills, kill difference, resources, objectives, and victory are distinct quantities. Features and auxiliary prediction targets must demonstrate additional value for the coaching task. The objective is better-supported decisions toward map and series victory.

### Reproducibility and access

AS_KNOWN_THEN and corrected reconstruction differ explicitly. Late corrections, checkpoints, seek races, visibility inheritance, content hashes, and instance identity have separate contracts. Results retain their original calculation context. Data rights and untested capabilities keep honest status labels.

## 5. Specifications and verified results

| Area | Available now | Not established by these documents |
|---|---|---|
| Product | Connected workflow and roles | Validated market demand |
| Architecture | Shared executable contracts and a connected local implementation | Full coverage of the long-term architecture |
| Data | Pinned external acquisition, bounded staging, complete metadata inventory and three-file structural audit | Population-wide feed coverage, canonical gameplay reconstruction or historical TEAM availability |
| Mathematics | Targets, baselines, evaluation procedures | Trained-model quality or causal advice effects |
| Live/replay | Synthetic checkpoint replay, disclosure boundaries, generation-aware advice and retained audit records | Arbitrary source corrections, branch forks, an authorized connected feed, or measured latency |
| User experience | Working draft/plan/replay/review client and browser checks | Results from professional coach studies |
| Competition | Fit matrix and demonstration route | A completed submission or judges' decision |
| AI workflow | Recorded implementation, independent review, and a local PyCharm Air / Codex verification session | Measured developer time savings or coach benefit |

Documentation checks validate links, English text, fences, and structured examples. Executed contract, integration, and browser checks are recorded separately in the first-slice verification report. The bounded real-source audit has its own report and checked denominators. Model experiments and coach studies remain NOT_RUN.

## 6. Change rules

- Product Vision owns the broad mission. Hackathon Scope owns the evidence needed for the shown capabilities.
- API Contracts owns shared field names and interface semantics. Reconcile domain changes with it.
- Preserve P01–P11, M01–M09, H01–H06, LC01–LC12, and other acceptance IDs for traceability.
- Do not promote a hypothesis to a result without the appropriate report and evaluation.
- Every empirical claim needs its source, version, sample/method, and limitations.
- Completed work belongs in the workflow log; planned work stays in the backlog/roadmap.
- Do not fill model thresholds, tournament rules, or data permissions with arbitrary values to avoid empty fields.
- Check the current version before replacing content affected by concurrent edits or an updated external source.

## 7. Implemented milestone and next work

The first slice connects a 20-action draft, proposed and coach-activated plans, replay with unknown prerequisites, a plan-derived timing option, revocation after a condition changes, delayed result disclosure, review, and a second draft with prior picks excluded under an explicit custom synthetic ruleset. The second map can complete the synthetic series. A rewind starts a new execution generation while preserving the branch and historical audit trail. Coach acceptance never becomes observed execution automatically.

Win forecasts remain unavailable with an explicit reason: no model is validated for this context. The fixture uses fictional teams and champions, and its rules are not a claim about a particular tournament. Supported endpoints and omissions are listed in [FIRST_SLICE_API](docs/FIRST_SLICE_API.md).

The first GRID milestone inventories 745 LoL series and 1,741 metadata game rows, and completely profiles three purposively selected feeds containing 8,298 envelopes and 9,243 nested events. The Cloud9 metadata cohort contains 53 series and 142 game rows. These are scoped structural measurements, not a representative research sample. See the [audit report](docs/audits/GRID_LOL_AUDIT_2026_11_30.md) for source hashes, denominators, invalid fragments and limitations.

The local candidate also supports [timed archive replay](docs/SOURCE_BACKED_COACHING.md#timed-local-playback) and the [BO3/BO5 series rehearsal](docs/FIRST_SLICE_API.md#coach-authored-series-planning). Historical receipt time and TEAM visibility remain unverified. Tournament-specific draft claims require the applicable ruleset and patch-specific legal champion universe.

## 8. Competition and release status

Target: Cloud9 x JetBrains: Sky's The Limit Hackathon 2026, Category 2 (LoL), with a separate AI workflow story. The development repository is intended to remain private until the owner approves publication. Official submission requires a public repository with an open-source license and the other deliverables listed in Hackathon Scope.

Official references: [competition](https://cloud9.devpost.com/), [rules](https://cloud9.devpost.com/rules), [submission specifics](https://cloud9.devpost.com/details/submission-specifics), [GRID starter](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter). External requirements were checked on 2026-11-30 and must be checked again before submission.

## License, Commercial Use & Trademarks

- **Open-source license:** Source code in this repository is licensed under the **GNU Affero General Public License v3.0 (`AGPL-3.0-only`)**. See [LICENSE](LICENSE) for the complete license text and [NOTICE](NOTICE) for copyright and legal disclosures.
- **Commercial licensing:** Alternative commercial licensing (without GNU AGPLv3 copyleft obligations) is available directly from the copyright holder (`Mykola Shaulskyi`) via `support@kairon-rift.com`.
- **Trademarks & brand exclusion:** [LICENSE](LICENSE) applies strictly to source code and grants no rights to use the **Kairon Rift** name, trademarks, wordmarks, Oracle Flow visual marks, or brand identity in third-party forks, products, or deployments.
- **Third-party notices:** Attributions for third-party skills, fonts, and external data sources are recorded in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). They do not license restricted datasets.
- **Riot Games notice:** Kairon Rift isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.
