# Kairon Rift

**Cloud9 x JetBrains: Sky's The Limit Hackathon 2026 · Category 2 — League of Legends Coaching IDE**

Down **0–1** to FlyQuest in a **Fearless BO5**, if FlyQuest bans Rumble, should Cloud9 spend **Jayce** in Game 2 or save him for Game 3? In global Fearless, every pick removes a champion from **both teams** for the rest of the series, while a ban expires after one map.

**Kairon Rift** is an **AI-native Coaching IDE** that connects opponent scouting, matchup kits, Fearless draft rehearsal, conditional map plans, timed logs, post-map review, and a grounded text/voice copilot over **one shared, versioned state**. Deterministic checks enforce legality and point-in-time evidence; **the coach always retains final authority** over every draft lock and plan activation.

[Live Judge Demo](https://kairon-rift.com) · [Product Tour & Guide](https://kairon-rift.com/overview/) · [Team / Judge Sign-In](https://kairon-rift.com/?signin=1) · [Complete User Guide](docs/USER_GUIDE.md) · [Methodology & Data Rights](docs/METHODOLOGY.md) · [AI Workflow Story](AI_SHOWCASE.md)

---

## Architecture: Three Layers of the Coaching IDE

```text
+-------------------------------------------------------------------------+
|  3. Kairon Agent (Staff Voice & Text Copilot · Demo AI / BYOK / Offline)|
|     Reads live screen context -> cites verified fact IDs -> reversible  |
|     IDE actions (Back / Undo) -> never auto-locks or auto-activates     |
+-----------------------------------+-------------------------------------+
                                    | strictly grounded on
+-----------------------------------v-------------------------------------+
|  2. Deterministic Compiler (Free Public Tier & Pro · Zero API Keys)     |
|     Fearless legality · Hall's theorem pool depth · Store v2.1 Blind    |
|     Pick % & Wilson CIs · Data Dragon kit diffs · Season 2026 clocks    |
+-----------------------------------+-------------------------------------+
                                    | reads & validates
+-----------------------------------v-------------------------------------+
|  1. Versioned Series Workspace (PostgreSQL · Optimistic Revisions)      |
|     Intel · Forge · Series (01 Draft -> 02 Plan -> 03 Log -> 04 Review) |
|     Dual Staff / Player-Safe briefs (7 formats + A4 PDF) · Backups      |
+-------------------------------------------------------------------------+
```

---

## What You Can Do Across All Four Modules

Read the full step-by-step handbook in **[docs/USER_GUIDE.md](docs/USER_GUIDE.md)**.

| Module | Views | Core Capabilities | Access |
|---|---|---|---|
| **Intel** | `Meta`, `Matchups`, `Scouting`, `Scrims` | Tier-1 pro stage filters (`2,135` drafts, `63` teams), cached Data Dragon build diffs, ordered `1v1` & `2v2 Duo` kit cooldown comparisons, opponent Game 1–5 **when-open** denominators & **Blind Pick %** (`95%` Wilson CI), attachable scouting findings, isolated BYOD `.rofl`/CSV/JSON scrim imports. | `Meta` & `Matchups`: Free · `Scouting` & `Scrims`: Team |
| **Forge** | `Draft Forge`, `Clash`, `Playbook` | 5v5 composition sandbox with role-true filtering (`Rare (< 5 role games)`), Kit Inspector, bulk 5/10-pick paste, Fearless BO3 15-slot pool check (Hall's marriage theorem / bipartite matching), target-ban rehearsal, and reusable team playbooks. | `Draft Forge` & `Clash`: Free · `Playbook`: Team |
| **Series** | `01 Draft`, `02 Plan`, `03 Map Log / Replay`, `04 Review` | Cloud9 vs FlyQuest Game 2 practice or custom BO3/BO5 from any map, starter swaps, Decision Card branch comparison, explicit draft lock & plan activation, per-role tasks, rendered `Page preview` dual briefs (`STAFF_DRAFT` vs `PLAYER_SAFE` across 7 formats + A4 PDF), Season 2026 objective clocks (`02:55`–`20:00`), carried map notes, Fearless exclusion carryover, and series backups. | Team (`COACH` / `ANALYST` / redacted `VIEWER`) |
| **Lab** | `Research` | Descriptive Leaguepedia `B0_pop` baseline, transparent `G0–G8` model admission diagnostics (`M02` `MODEL_NOT_ADMITTED`), paired `H06` rehearsal, and local authorized GRID archive retrospective / timed replay (`1×` / `2×`). | Team (local GRID archive via CLI only) |
| **Kairon Agent** | Docked right pane (`⌘K` / Orb) | Live `Inspect attached context` chip, Server Demo AI (`100`/day judging quota), BYOK (Gemini, Claude, OpenAI in tab `sessionStorage`), Deterministic Offline mode, 12-language + auto-detect voice dictation with LoL phonetic normalizer, fact-cited verification, custom `STAFF_DRAFT` brief formatting, and reversible `Back` / `Undo` actions. | Staff (`COACH` / `ANALYST`) |

---

## Two-minute judge walkthrough

1. **Try the Free Public Tier (no login):** open [https://kairon-rift.com](https://kairon-rift.com) → click **Load sample Clash 5-stack** in **Clash** to test target-ban fallbacks → switch to **Intel → Matchups** for side-by-side Data Dragon cooldown comparison → inspect **Draft Forge → Kit Inspector**.
2. **Sign in to the Cloud9 vs FlyQuest Game 2 scenario:** open [https://kairon-rift.com/?signin=1](https://kairon-rift.com/?signin=1) with your assigned judge account → choose **Start Game 2 practice** (Cloud9 trails `0–1`, `10` Game 1 picks excluded, `10` Game 1 bans returned, `05:20` staff note carried).
3. **Scout FlyQuest on real pro data:** open **Intel → Scouting** → verify FlyQuest's **Blind Pick %** (`85 / 148 = 57.4%` across `70` eligible maps) and Jayce Game 2 usage (**7 of 13 drafts when open**, `0` as first team pick).
4. **Compare branches & ask Kairon Agent:** open **Series → `01 Draft`** → set starters (try `Bram` at `TOP`), click **Assess a series plan**, compare legal branches in the Decision Card, and ask **Kairon Agent** *"What stays open for TOP next game?"* or test a custom `STAFF_DRAFT` brief. Inspect **`Inspect attached context`** to verify zero hallucinated picks.
5. **Close the loop into Game 3:** lock a draft, explicitly **Activate plan** in `02 Plan`, inspect rendered `Page preview` for both `STAFF_DRAFT` and `PLAYER_SAFE` (confirming staff notes never leak to players), log a map outcome in `04 Review`, and confirm Map 3 inherits all spent picks.

### Coach walkthrough for the local candidate

For the complete local Game 2 rehearsal script, failure cases, and verification criteria, see [docs/COACH_REHEARSAL.md](docs/COACH_REHEARSAL.md) and [docs/USER_GUIDE.md](docs/USER_GUIDE.md#5-module-3--series-01-draft--02-plan--03-map-log--replay--04-review). After building the frontend, run `.venv/bin/python scripts/check_coach_experience.py` to verify the full Game 2 → Game 3 workflow in Chrome with zero external credentials.

---

## JetBrains Tooling Evidence

| Tool | Repository Evidence |
|---|---|
| **PyCharm** | [JETBRAINS_WORKFLOW.md](docs/JETBRAINS_WORKFLOW.md) documents IDE build `2026.3.0.2` (`263.7307.351`) on macOS arm64 (Pro entitlement status recorded honestly as unverified). |
| **JetBrains Air** | Owner-directed implementation and verification sessions inside PyCharm; [AI_SHOWCASE.md](AI_SHOWCASE.md) traces three concrete audit-to-fix cycles to tests and source files. |
| **Junie** | Independent milestone and live-prototype audits (`WF-028`, `WF-032`, `WF-092`, `WF-098`, `WF-103`, `WF-109`, `WF-118`, `WF-202`) plus co-authored commits recorded in [AI_WORKFLOW_LOG.md](AI_WORKFLOW_LOG.md). |
| **Shared Run Configurations** | Non-personal [Kairon_Rift_Dev.xml](.idea/runConfigurations/Kairon_Rift_Dev.xml) and [Kairon_Rift_Checks.xml](.idea/runConfigurations/Kairon_Rift_Checks.xml) using the project `.venv` and repository root. |

---

## Run locally

A clean clone always boots **100% offline** with zero credentials, zero Docker requirement, and zero external datasets (using Python **3.12.14**, Node.js **24.22.3**, `npm`, `uv`, and a bundled local PostgreSQL 16.2 dev helper):

```bash
uv sync --frozen
npm ci --prefix contracts --ignore-scripts
npm ci --prefix frontend
uv run python scripts/check_all.py
uv run python scripts/dev.py
```

Open **http://127.0.0.1:8000**. Optional official Riot champion portraits (~3 s, public Data Dragon CDN, no API key):

```bash
uv run python scripts/refresh_riot_catalog.py
```

### Judge Evaluation Guide

| Evaluation Path | Setup & Credentials | Command / Entry | What You Can Verify |
|---|---|---|---|
| **1. Hosted live demo** | Zero local install; judge email & password from private Devpost notes | [https://kairon-rift.com](https://kairon-rift.com) & `/?signin=1` | Isolated `HOSTED_TEAM` workspace on real Leaguepedia + Data Dragon + synthetic rehearsals + Server Demo AI / BYOK |
| **2. Clean offline clone** *(default)* | Zero API keys, zero external files | `uv run python scripts/dev.py` | Full connected workflow on `SYNTHETIC` fixtures + Manual BO3/BO5, Draft Forge, Clash, Dual Briefs, Deterministic Agent, Playbooks, BYOD scrims |
| **3. Real Tier-1 pro teams** *(keyless, ~2 min)* | Zero API keys; HTTPS to Riot Data Dragon + Leaguepedia Cargo | `uv run python scripts/sync_all_data.py --once` then `uv run python scripts/dev.py --local-data ../kairon-local-data` | Real `LCK/LPL/LEC/LCP/LCS` teams (`63` teams, Cloud9 vs FlyQuest) across `Meta`, `Matchups`, `Draft Forge`, and `Scouting` |
| **4. Judge-supplied GRID / OE / Riot** | Local `stl-hackathon-2026-grid-starter`, `RIFT_GRID_OPEN_ACCESS_KEY`, OE CSVs, or `RIFT_RIOT_API_KEY` | See [Connecting Optional External Sources](#connecting-optional-external-sources) below | Verified Cloud9 historical retrospective (`--source-coaching`), direct archive Plan Monitor (`--source-root`), read-only GRID Series State (`--grid-series-id`), `@15m` OE enrichment |

### Optional local data-backed judge run

To build an optional local archive of real public Tier-1 pro stage games and Riot Data Dragon assets outside Git (`../kairon-local-data/`), run:

```bash
uv run python scripts/sync_all_data.py --once
uv run python scripts/dev.py --local-data ../kairon-local-data
```

Leaguepedia Cargo (`CC BY-SA 3.0`) requests are rate-spaced and never triggered during HTTP API calls; `Open Kairon Rift.command` automatically discovers sibling `../kairon-local-data` when present.

### External PostgreSQL Runtime Option

On platforms without the bundled PostgreSQL wheel, point `RIFT_DATABASE_URL` at an external PostgreSQL 16 instance:

```bash
uv sync --frozen --no-dev
npm ci --prefix frontend
npm run build --prefix frontend
uv run --no-dev python scripts/dev.py
```

### Browser & Packaging Verification

```bash
# Full Playwright coach rehearsal (accessible dialogs, Fearless Game 2 -> Game 3)
.venv/bin/python scripts/check_coach_experience.py

# Standalone wheel cold-start verification (outside repo checkout)
uv run python scripts/check_wheel_cold_start.py

# Public pages & zero-external-request check
node scripts/check_riot_review.mjs https://kairon-rift.com
```

*(Set `RIFT_BROWSER_EXECUTABLE` to an installed Chrome binary if Playwright Chromium is not downloaded locally.)*

---

## Connecting Optional External Sources

All external datasets stay **outside Git** (`../kairon-local-data/` or `../stl-hackathon-2026-grid-starter/`).

- **Local `stl-hackathon-2026-grid-starter` checkout:**
  - Cloud9 historical retrospective & timed archive replay (pinned series `2953533`): `uv run python scripts/dev.py --build --source-coaching` (see [SOURCE_BACKED_COACHING.md](docs/SOURCE_BACKED_COACHING.md)).
  - Stage 5 Plan Monitor directly on local `.jsonl.zst` archives: `uv run python scripts/dev.py --source-root ../stl-hackathon-2026-grid-starter`.
  - Optional offline research rebuild (`scouting_stage02.sqlite` / `kr-grid-02-frozen/`): install `--group research` and run `scripts/stage01_kr_grid_02.py` / `scripts/build_stage02_scouting_store.py`.
- **GRID Open Access API (`RIFT_GRID_OPEN_ACCESS_KEY`):** `RIFT_GRID_OPEN_ACCESS_KEY="<your-key>" uv run python scripts/dev.py --build --grid-series-id 3` (read-only Series State GraphQL; Series `3` is the public LoL Loopfeed test series; see [LIVE_CORE.md](docs/LIVE_CORE.md#141-local-grid-series-state-observer)).
- **Authorized Oracle's Elixir CSVs (`NON_COMMERCIAL_RESEARCH_ONLY`):** never auto-downloaded; place authorized CSVs in `../kairon-local-data/oracles_elixir/` and run `uv run python scripts/sync_all_data.py --once`.
- **Optional Riot Match-v5 SoloQ (`RIFT_RIOT_API_KEY`):** pass `--soloq-roster <external-path>` during `scripts/sync_all_data.py --once`.

---

## Honest Evidence & Data-Rights Boundaries

Kairon Rift visibly separates **observed pro stage history**, **deterministic rule checks**, **synthetic rehearsals**, **manual coach assumptions**, and **research candidates**:

- **No fabricated win forecasts:** predictive outputs remain explicitly null (`MODEL_NOT_ADMITTED` / `M08_MODEL_NOT_ADMITTED`) because `M02` failed `G4` calibration on bans (`DEFER`) and `G8` independent review remains open. The `B0_pop` Leaguepedia reference is purely descriptive.
- **No fabricated impact claims:** `human_coach_validation: NOT_RUN`, `SCRIM_FEED_NOT_PROVISIONED`, `PENDING_CROSS_OS_MATRIX`, and AI token/time savings are `NOT_MEASURED`.
- **GRID deployment boundary:** GRID data comes solely from Cloud9's approved `stl-hackathon-2026-grid-starter` repository for local offline analysis under its license. The public hosted site (`https://kairon-rift.com`) serves **no** raw GRID rows, row-level GRID databases, or GRID-trained weights.
- **Visual System v1.1:** Dark-only **Zero-Black Sapphire** and **Ice-Cyan** (`#BDF6FF` / `#E0FFFF` / `#F2FFFF`, contrast `>= 4.5:1`) on a grid-free canvas; white A4 paper preserved for print/PDF/DOC exports.

---

## Documentation Map

| Document | Purpose |
|---|---|
| [USER_GUIDE.md](docs/USER_GUIDE.md) | Complete module-by-module Coaching IDE manual (`Intel`, `Forge`, `Series`, `Lab`, `Kairon Agent`, roles, exports, shortcuts) |
| [METHODOLOGY.md](docs/METHODOLOGY.md) | Denominators, Store v2.1 Blind Pick %, Hall's theorem pool math, 2026 clocks, `G0–G8` gates, GRID declaration |
| [AI_SHOWCASE.md](AI_SHOWCASE.md) | JetBrains PyCharm, Air, and Junie workflow story with three audit-to-fix case studies |
| [COACH_REHEARSAL.md](docs/COACH_REHEARSAL.md) | Detailed Cloud9 vs FlyQuest Game 2 rehearsal script and evaluation worksheet |
| [PRODUCT_VISION.md](docs/PRODUCT_VISION.md) · [PRODUCT_SPECIFICATION.md](docs/PRODUCT_SPECIFICATION.md) | Coaching decision standard, user journeys `P01–P12`, acceptance scenarios `PA24–PA27` |
| [SYSTEM_ARCHITECTURE.md](docs/SYSTEM_ARCHITECTURE.md) · [API_CONTRACTS.md](docs/API_CONTRACTS.md) · [FIRST_SLICE_API.md](docs/FIRST_SLICE_API.md) | Shared versioned state, HTTP contracts, and contract generation ([CONTRACT_TOOLCHAIN.md](docs/CONTRACT_TOOLCHAIN.md)) |
| [MATHEMATICAL_CORE.md](docs/MATHEMATICAL_CORE.md) · [RESEARCH_PROTOCOL.md](docs/RESEARCH_PROTOCOL.md) · [H06_EVALUATION_PROTOCOL.md](docs/H06_EVALUATION_PROTOCOL.md) | Models `M01–M09`, hypotheses `H01–H06`, and paired coaching evaluation protocol |
| [FEARLESS_RULES.md](docs/FEARLESS_RULES.md) · [LIVE_CORE.md](docs/LIVE_CORE.md) · [STRATEGIC_AGENT.md](docs/STRATEGIC_AGENT.md) | Draft legality, replay chronology, corrections, and grounded agent action contracts |
| [DATA_POLICY.md](docs/DATA_POLICY.md) · [GRID_SOURCE_ADMISSION.md](docs/GRID_SOURCE_ADMISSION.md) · [COMPETITIVE_INTEGRITY.md](docs/COMPETITIVE_INTEGRITY.md) | Source rights, attribution, fair play, and privacy boundaries |
| [DEPLOY.md](docs/DEPLOY.md) · [OPERATOR_GUIDE.md](docs/OPERATOR_GUIDE.md) · [RIOT_PRODUCT_REVIEW.md](docs/RIOT_PRODUCT_REVIEW.md) | Multi-tenant hosted deployment, autonomous ops/recovery, and Riot review compliance |
| [PROJECT_STATE.md](docs/PROJECT_STATE.md) · [JETBRAINS_WORKFLOW.md](docs/JETBRAINS_WORKFLOW.md) · [AI_WORKFLOW_LOG.md](AI_WORKFLOW_LOG.md) | Current verified milestones, IDE setup evidence, and dated engineering workflow log |
| [HACKATHON_SCOPE.md](docs/HACKATHON_SCOPE.md) · [HACKATHON_RELEASE_CHECKLIST.md](docs/HACKATHON_RELEASE_CHECKLIST.md) | Competition alignment (`C01–C08`, `HG01–HG11`) and pre-freeze release checklist |

---

## Author, License, Commercial Use & Legal Notices

- **Author & copyright holder:** `Mykola Shaulskyi` (`support@kairon-rift.com`).
- **Open-source license:** First-party source code in this repository is licensed under the **GNU Affero General Public License v3.0 (`AGPL-3.0-only`)**. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
- **Commercial licensing:** Alternative commercial licensing (without GNU AGPLv3 copyleft obligations) is available directly from the copyright holder (`Mykola Shaulskyi`) via `support@kairon-rift.com`.
- **Trademarks & brand exclusion:** [LICENSE](LICENSE) applies strictly to source code and grants no rights to use the **Kairon Rift** name, trademarks, wordmarks, visual marks, or brand identity in third-party forks, products, or deployments.
- **Third-party notices:** Attributions for third-party skills, fonts, and external data sources are recorded in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). They do not license restricted datasets.
- **Riot Games notice:** Kairon Rift isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.
