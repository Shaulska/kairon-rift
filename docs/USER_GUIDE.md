# Kairon Rift — Complete User & Judge Guide

Kairon Rift is an **AI-native League of Legends Coaching IDE** built around one shared, versioned series state. Every screen—opponent scouting, matchup prep, Fearless draft rehearsal, conditional map plans, timed logs, post-map review, and the grounded staff agent—reads from and writes to the same underlying workspace while preserving strict **coach authority**.

- **Live demo:** [https://kairon-rift.com](https://kairon-rift.com) · [Product tour](https://kairon-rift.com/overview/) · [Team / Judge sign-in](https://kairon-rift.com/?signin=1)
- **Companion references:** [README](../README.md) · [Methodology & data rights](METHODOLOGY.md) · [AI Workflow Story](../AI_SHOWCASE.md) · [Coach Rehearsal Worksheet](COACH_REHEARSAL.md)

---

## 1. Architecture at a Glance: Three Layers of the Coaching IDE

| Layer | Role in the IDE | Availability | Key guarantees |
|---|---|---|---|
| **1. Workspace** | Stores the active BO3/BO5 series, roster & starters, Fearless exclusions, draft branches (`Branch A / B`), conditional map plan, timed log, review notes, backups, and playbooks. | Local & Hosted Team | Optimistic revision locking prevents silent overwrites; coach confirmation required for locks and plan activation. |
| **2. Deterministic Compiler** | Runs verifiable calculations: Fearless legality, Hall's marriage theorem pool depth, point-in-time scouting denominators, Blind Pick %, patch build diffs, and Season 2026 objective clocks. | **Free Public Tier** & Pro | Zero API keys required; zero hallucinations; identical reproducible results offline and online. |
| **3. Kairon Agent** | Docked right-hand text and voice copilot operating strictly over attached workspace evidence and verified fact IDs. | **Pro Team Staff** (`COACH` / `ANALYST`) | Cites verified facts, rejects unavailable champions or unsupported forecasts, falls back deterministically, and never auto-activates strategic intent. |

---

## 2. Access Tiers, Roles & Workspace Controls

### Free Public Tier (no account required)
Open `/` without signing in to use four deterministic tools immediately:
- **Clash** — five-player Fearless BO3 pool coverage, target-ban rehearsal, shared-fallback detection, and five-role brief copy. Your manual squad stays in local browser storage.
- **Draft Forge** — 5v5 composition sandbox, role-true filtering, Kit Inspector, and bulk paste.
- **Intel → Meta** — Tier-1 pro stage statistics filtered by league, patch window, and role, plus cached Data Dragon build comparisons.
- **Intel → Matchups** — ordered 1v1 lane and 2v2 Duo statistics with side-by-side Data Dragon ability and cooldown tables.

### Pro Team Workspaces (`COACH`, `ANALYST`, `VIEWER`)
Sign in at `/?signin=1` (judges use the private Devpost email/password; each judge receives an isolated team workspace):
- **`COACH`** — full read/write access across all four contours, draft locking, explicit plan activation, role task assignment, `STAFF_DRAFT` and `PLAYER_SAFE` brief issuance/exports, `Kairon Agent`, and series backup/restore.
- **`ANALYST`** — scouting, draft rehearsal, branch comparison, plan preparation, `Kairon Agent`, and permitted exports.
- **`VIEWER`** — read-only workspace access with **server-enforced redaction** of staff-only notes, staff-only role tasks, and staff exports (staff export endpoints return HTTP `403`).

### IDE Layout, Density & Keyboard Shortcuts
- **Left Sidebar (`[` to collapse/expand):** switches between the four contours (**Intel**, **Forge**, **Series**, **Lab**), series switcher (**New / Switch series**), **Series backups**, **Clear series**, and the **Show role names** toggle.
- **Top Bar:** displays the active series title, Fearless exclusion counter (`10 excluded`), **`Coach` / `Analyst` density toggle** (compact coaching view vs expanded analytical controls with identical panel layout), **Evidence Inspector** peek drawer (`Pool`, `Evidence`, `Scouting`), **Command Palette (`⌘K` / `Ctrl+K`)**, and account menu.
- **Right Docked Pane:** resizable **Kairon Agent** (`360–520 px` on desktop; full-screen sheet on mobile) that never overlaps Draft, Forge, or Plan controls.

---

## 3. Module 1 — Intel (`Meta`, `Matchups`, `Scouting`, `Scrims`)

### 3.1 Meta
- Filter historical Tier-1 pro stage data (`LCK`, `LPL`, `LEC`, `LCP`, `LCS`, `First Stand`, `MSI`, `Worlds`) by **league**, **patch range**, **role**, and **champion search**.
- Page through results with **25 / 50 / All** and sort by picks, bans, presence, or win rate (all descriptive stage frequencies, never win forecasts).
- Open **Cached Data Dragon build changes** to inspect verified stat and ability changes between cached official Data Dragon editions (for example, Nocturne armor growth `4.2 → 4.6`).

### 3.2 Matchups (1v1 & 2v2 Duo)
- **1v1 Mode:** select a lane (`TOP`, `JUNGLE`, `MIDDLE`, `BOTTOM`, `SUPPORT`), your champion, and the opposing champion. Inspect exact sample denominators and open **Abilities & Cooldowns Comparison** for a side-by-side Data Dragon kit table (base cooldowns by rank, damage/scaling text, and patch version note).
- **2v2 Duo Mode:** select `Bot + Sup` (or `Mid + Jg` / `Top + Jg`), choose allied duo and opposing duo in strict order, inspect sample size and individual match links in the details drawer.

### 3.3 Scouting
- Select any of the **63 pro teams** in the Leaguepedia archive (`2,135` drafts, `21,350` picks) or inspect the preselected opponent for your active series (such as **FlyQuest** in the Cloud9 Game 2 scenario).
- **Game 1–5 Breakdown with Explicit Access Denominators:** distinguishes total appearances from picks **when open** (excluding maps where the champion was already spent, banned, or picked by the opponent) and separates **first team pick** from later selections. For example, in the verified archive FlyQuest selected Jayce in **7 of 13 Game 2 drafts when open** (`7/25` overall, `0` as first team pick).
- **Blind Pick % with 95% Wilson Intervals:** uses Store v2.1 point-in-time role reconstruction (24-hour release embargo) to classify picks as **Blind**, **Response**, or **Unclassifiable** (when opposing flex ambiguity prevents certainty). Across the archive, `9,712` picks are classified (`48.97%` blind); FlyQuest records **85 / 148 (`57.4%`)** blind picks across `70` eligible maps.
- **Attach Finding to Plan:** click any scouting finding to link its evidence snapshot directly into the active series plan assumptions.

### 3.4 Scrims (BYOD Team Practice)
- Team practice remains strictly isolated from public stage statistics.
- Import authorized team practice logs (`.rofl`, CSV, or JSON) locally to review internal practice habits alongside stage prep.
- Hosted live demo keeps `Pro SoloQ` off (`SCRIM_FEED_NOT_PROVISIONED` / awaiting Riot Production approval and Riot Sign On). A fictional two-week practice walkthrough is available separately on `/overview/`.

---

## 4. Module 2 — Forge (`Draft Forge`, `Clash`, `Playbook`)

### 4.1 Draft Forge (5v5 Composition Sandbox)
- Build and compare allied and opposing 5-role drafts freely in **Sandbox mode** or bound to your active series (`as_of` cutoff enforced so future matches never leak into historical evaluations).
- **Role-True Filtering & Rare Picks:** champions with at least `5` observed role games appear in the main role pool; champions below that threshold fold cleanly into **`Rare (< 5 role games)`** so off-meta noise never obscures viable role picks (and zero-overlap custom fixtures remain browsable without collapsing).
- **Kit Inspector:** click **Kit** on any champion slot to inspect official Data Dragon passive and Q/W/E/R cooldowns across ranks.
- **Fast Bulk Paste:** paste a 5-champion or 10-champion draft string to populate slots in one step.
- **Series Handoff & Reversible Edits:** send a drafted lineup directly into an active series or revert agent-proposed sandbox changes with one-click **Undo**.

### 4.2 Clash (Fearless BO3 Pool Coverage & Ban Rehearsal)
- Enter manual champion pools (`Signature`, `Comfort`, `Practicing`) for all five roles—or click **Load sample Clash 5-stack** to evaluate immediately without typing.
- **Hall's Marriage Theorem Check:** runs maximum bipartite matching across **5 slots (Map 1)**, **10 slots (Maps 1–2)**, and **15 slots (full Fearless BO3)** after applying simulated target bans, surfacing shared-fallback collisions before draft day.
- **Ban Rehearsal & Export:** toggle enemy target bans live, inspect which role loses coverage first, copy a clean five-role brief, or send the primary lineup directly to **Draft Forge**.
- *(Own-team Riot ID sync is disabled in public hosted mode pending Riot Production API approval and Riot Sign On; see [RIOT_PRODUCT_REVIEW.md](RIOT_PRODUCT_REVIEW.md) for the local opt-in prototype.)*

### 4.3 Playbook
- Save named team compositions, draft priorities, counter-pick triggers, and coaching notes into a team-scoped Playbook library.
- Reopen any saved composition directly inside **Draft Forge** or reference it during series preparation.

---

## 5. Module 3 — Series (`01 Draft` → `02 Plan` → `03 Map Log / Replay` → `04 Review`)

The **Series** contour connects all four stages of a Fearless BO3 or BO5 match through a unified horizontal stepper (`01 Draft`, `02 Plan`, `03 Map Log` / `Replay`, `04 Review`).

### Starting or Resuming a Series
Open **New / Switch series** in the sidebar to choose from four paths:
1. **Cloud9 vs FlyQuest — Start Game 2 practice:** pre-configured Fearless BO5 rehearsal (Cloud9 trails `0–1`, `10` Game 1 picks excluded for both teams, `10` Game 1 bans returned to the pool, scripted `05:20` staff note carried from Map 1).
2. **Manual series (BO3 or BO5) — Any Teams, Any Starting Map:** pick any two teams from the 63-team archive or enter custom team names, choose BO3 or BO5, set the target patch, optionally enter a 5–15 player roster, and start at **Map 1** or **mid-series** (for example, `T1 vs Gen.G`, Map 2, score `0–1`, with prior Fearless picks recorded).
3. **Saved Series & Series Backups:** reopen any previously saved series or restore a cleared series from **Series backups** with server-side optimistic revision checks.
4. **Synthetic Rehearsal (Aurora vs Ember):** deterministic two-map fixture with scripted replay checkpoints and delayed result disclosure for offline verification.

### Step `01 Draft`
- **Roster & Starters:** register the starting five (or swap substitutes—for example, placing `Bram` at `TOP` in the Cloud9 rehearsal to expand Game 2/3 pool coverage).
- **Assess a Series Plan & Compare Branches:** enter the coach's tactical intent and compare legal draft branches side by side (`Branch A` vs `Branch B`) using the **Decision Card** directly inside Draft—inspecting remaining next-map reserves for every role under target bans (such as FlyQuest banning Rumble and threatening Jayce).
- **Draft Action Rail & Explicit Lock:** enter bans and picks manually (or via quick fill in rehearsals) with real-time Fearless legality enforcement. Locking a draft always requires explicit coach confirmation through an accessible in-app dialog (`ConfirmDialog`, never native browser popups).

### Step `02 Plan`
- **Proposed vs Activated Intent:** Kairon Rift strictly separates a proposed map plan from an **activated** plan. Review the draft-linked win conditions, early/mid priorities, fallback trigger, and attached scouting findings, then click **Activate plan** explicitly.
- **Per-Role Tasks (`TOP`, `JUNGLE`, `MIDDLE`, `BOTTOM`, `SUPPORT`):** convert map notes or agent suggestions into concrete role tasks with phase, trigger, fallback, and explicit audience (`STAFF_ONLY` vs `PLAYER_VISIBLE`).
- **Dual Briefs (`STAFF_DRAFT` vs `PLAYER_SAFE`) & Exports:**
  - Open **Briefs & Exports** to inspect a rendered **`Page preview`** (styled document view, not raw Markdown) with `Why this draft`, win conditions, role assignments, and provenance metadata.
  - **`STAFF_DRAFT`** contains full staff analysis, internal notes, and caveats; when AI is enabled, staff can also request **custom brief layouts** in their own language and format (e.g., bullet points for Jungle/Support before 2nd Drake, or an Early/Mid/Late comparison table).
  - **`PLAYER_SAFE`** is built from a server-enforced allowlist containing only `PLAYER_VISIBLE` tasks and approved draft facts—staff notes, caveats, and internal history are never included.
  - Export across **7 formats** (`Markdown`, `Clipboard`, `Chat`, `HTML / Print`, `PNG`, `JPEG`, `DOC`) plus **white A4 printable PDF**.

### Step `03 Map Log / Replay`
- **Season 2026 Objective Clocks:** tracks standard map anchors—**Scuttle (`02:55`)**, **First Drake (`05:00`, +5:00 respawn after confirmed kill)**, **Voidgrubs (`08:00`)**, **Rift Herald (`15:00`)**, and **Baron Nashor (`20:00`)**.
- **Map Notes & Carryover:** record timestamped coaching observations during review and toggle **Carry to next map** so critical adjustments automatically surface in the next game's Plan.
- **Controlled Replay & Action Windows (Synthetic / Local Archive):** step through timed checkpoints, observe prerequisite invalidations (withdrawn options remain visibly revoked rather than silently deleted), and confirm delayed map results.

### Step `04 Review`
- Record the confirmed map winner (or issue an audited correction with a reason if a manual log was entered in error).
- Mark whether the activated map plan's key condition held, inspect the **evidence-linked plan diff** for the next game, and click **Prepare next map**.
- The next map automatically locks all previously picked champions from **both teams** into Fearless exclusions while returning prior bans to the available pool.

---

## 6. Module 4 — Lab (`Research`)

The **Lab** contour enforces scientific honesty and separates descriptive statistics from unvalidated predictions:
- **Descriptive `B0_pop` Reference (Leaguepedia):** computes empirical smoothed pick popularity `(c + 50/K) / (N + 50)` across real pro stage drafts. Clearly labeled descriptive—never presented as optimal play or win probability.
- **Model Admission Gates (`G0–G8`):** displays live registry status for candidate models. Because `M02` failed `G4` calibration on bans (`DEFER`) and `G8` independent review remains open, all numeric win/pick forecasts remain withheld under **`MODEL_NOT_ADMITTED`** and **`M08_MODEL_NOT_ADMITTED`**.
- **H06 Rehearsal & Offline Runs:** inspect paired coaching decision evaluation templates (`human_coach_validation: NOT_RUN`) and recorded verification runs.
- **Local GRID Archive Playback (local CLI mode only):** when launched locally with an authorized sibling `stl-hackathon-2026-grid-starter` checkout (`--source-coaching` or `--source-root`), Lab enables verified 8-checkpoint historical retrospective and timed archive playback (`1×` / `2×`). Hosted production serves zero GRID rows or weights.

---

## 7. Kairon Agent — Grounded Text & Voice Copilot

Open the docked **Kairon Agent** from the bottom-right Orb or via `⌘K`:

### Modes & Privacy (`Settings` gear inside Agent)
1. **Server Demo AI:** enabled out of the box for hosted judge sessions using Google Gemini via the Kairon Rift server (`100` calls/day per team during judging; failed or unverified responses refund quota automatically). Use only with public or fictional examples.
2. **Bring Your Own Key (BYOK):** connect your own **Google Gemini**, **Anthropic (Claude)**, or **OpenAI (GPT)** API key. Keys stay strictly in the browser tab's `sessionStorage`, are sent per request over HTTPS headers, and are never stored in the database or server logs. Click **Test connection** to verify real JSON generation.
3. **Deterministic Offline:** processes coaching questions locally on the Kairon Rift server with zero external AI calls.

### Grounding Contract & Reversible IDE Commands
- Expand **`Inspect attached context`** at the top of the Agent pane at any time to verify the exact screen, active series/branch, patch, selected champions, and deterministic facts attached to your prompt.
- Every AI answer binds claims to verified **fact IDs** from the current workspace and active Fearless pool. If a model suggests an already-spent champion or invents unsupported numbers, the verifier strips or rejects the unverified claim and surfaces a question-relevant deterministic fallback.
- Supported IDE actions include **switching views/filters** (with an explicit navigation receipt and one-click **`Back`**), **proposing Draft Forge lineups** (reversible via **`Undo`**), **drafting custom `STAFF_DRAFT` briefs**, and **proposing per-role tasks** (coach selects which tasks to save). Kairon Agent never locks a draft or activates a plan automatically.

### Voice Dictation
- Click the microphone button inside the Agent composer to dictate commands or questions.
- Choose **Auto-detect** or any of **12 supported languages** (`English (US / Pro LoL)` first, followed by global popularity order through `Polish` and `Russian`).
- A built-in **LoL phonetic normalizer** corrects champion names, items, and draft jargon using live screen context before you review or send the transcript.
- Audio clips are never stored permanently; you can discard a recording without uploading or edit the transcript before sending. Optional local spoken confirmations are **off by default**.

---

## 8. Quick Troubleshooting & Honesty Boundaries

- **Why are win probabilities blank (`MODEL_NOT_ADMITTED`)?** Kairon Rift withholds numeric win forecasts until a model passes all `G0–G8` calibration, temporal integrity, and subgroup gates. See [METHODOLOGY.md](METHODOLOGY.md#model-admission).
- **Why did Kairon Agent show `Offline fallback`?** Either Deterministic Offline mode is selected, the upstream LLM provider returned an error/rate limit (surfaced cleanly as HTTP `424` / `429` without Cloudflare 502 masking), or the response failed fact-citation verification. Quota is not charged for undelivered Demo AI answers.
- **Why are `Pro SoloQ` and `Link Own-Team Riot ID` disabled on the hosted site?** Public Riot player sync remains off until Riot Production API approval and Riot Sign On (RSO) are completed. Manual Clash and stage reference workflows work fully without it.
- **Where does the live data come from?** Hosted `https://kairon-rift.com` serves public Leaguepedia Cargo (`CC BY-SA 3.0`), Riot Data Dragon static catalogs, built-in synthetic rehearsals, and coach-authored manual series—with zero raw GRID rows or GRID-trained weights.
