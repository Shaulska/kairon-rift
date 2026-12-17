# Draft Forge, Tier-1 Knowledge Base, Patch Regimes & Playbook Spaces

**Kairon Rift — Competitive Strategy Intelligence** · v0.2 · 2026-12-17

**Status:** **Implemented & Verified** across Phase A (`WF-101`–`WF-104`), Phase B (`WF-105`–`WF-110`), and parallel feature consolidation (`PR 0`–`PR 5`, `WF-111`–`WF-116`) — including the `27.01+` Patch Regime Reset engine (`GET /v1/patch-regimes`), pluggable Tier-1 Pro Knowledge Base (`/v1/kb/*`, `Matchups 1v1 & 2v2`, `TIER1_MAJOR_ONLY` quarantine), 3-column Draft Forge on a `20px` dot-grid workbench with `COACH_OVERRIDE` roster comfort, `PRO_PLAYER_SOLOQ` separation and sync CLI, private club BYOD `.rofl`/CSV/JSON scrim metadata import, and Personal/Team Playbook spaces.

**Explicitly gated / unadmitted capabilities (strictly preserved):** Predictive models remain `MODEL_NOT_ADMITTED` (`M01`/`M04`/`M08` `estimate: null`), live scrim telemetry remains `SCRIM_FEED_NOT_PROVISIONED`, stage coordinate feeds remain `COORDINATE_FEED_NOT_PROVISIONED`, Riot Match-v5 production approval remains `CI03` `NOT_VERIFIED_PRODUCTION_KEY_REQUIRED`, and `human_coach_validation` remains `NOT_RUN`. See [PROJECT_STATE.md](PROJECT_STATE.md) for verified commits and evidence.

Related documents: [PRODUCT_VISION.md](PRODUCT_VISION.md), [PRODUCT_SPECIFICATION.md](PRODUCT_SPECIFICATION.md), [ENGINEERING_DECISIONS.md](ENGINEERING_DECISIONS.md#adr-013), [DATA_ARCHITECTURE.md](DATA_ARCHITECTURE.md), [MATHEMATICAL_CORE.md](MATHEMATICAL_CORE.md), [COMPETITIVE_INTEGRITY.md](COMPETITIVE_INTEGRITY.md), [IMPLEMENTATION_ROADMAP.md](IMPLEMENTATION_ROADMAP.md), [DEVELOPMENT_BACKLOG.md](DEVELOPMENT_BACKLOG.md).

---

## 1. Strategic Motivation: Completing Phase 0 of the Coaching Cycle

Stages 1–7 of Kairon Rift establish the connected series workflow once a coach already holds a draft or series concept: opponent scouting (`Stage 2`), legal draft-branch comparison and shadow draft range (`Stage 3`), shared staff access (`Stage 4`), real-telemetry plan monitoring and review adaptation (`Stage 5`), grounded Strategic Agent explanations (`Stage 6`), and autonomous operations and paired `H06` evaluation (`Stage 7`).

What remained missing is **Phase 0 — Blueprint Formation**: a structured coaching workbench where coaches and analysts explore current-regime Tier-1 professional data, early pro-player SoloQ practice signals, and their own roster's champion pools to **assemble, stress-test, and save draft blueprints** before attaching them to a live series plan.

```mermaid
flowchart LR
    KB["Tier-1 Pro KB + Patch Regime (27.01+)"] --> DF["Phase 0: Draft Forge (1 -> 5 Tree)"]
    SQ["PRO_PLAYER_SOLOQ Early Signal"] --> DF
    SC["Private Club Scrim Metadata"] --> DF
    RO["Roster Comfort & COACH_OVERRIDE"] --> DF
    DF --> PB["Personal Sandbox / Team Playbook"]
    PB --> WS["Series Workspace (Draft, PlanAssessment, Monitor, Review)"]
```

In official tournament play, third-party software is prohibited on stage (coaches carry only paper notes). Kairon Rift's primary operational value therefore sits in **pre-match Draft Prep, scrim/replay review, and permitted between-map preparation** — replacing fragmented `gol.gg` lookups and fragile Google Sheets with one versioned, auditable, coach-overridable workbench.

---

## 2. Patch Regime Reset Engine (`27.01+`) & Coach-Selectable Patch Horizon

Not every biweekly Riot patch invalidates prior competitive statistics. However, major seasonal overhauls — such as **Patch `27.01`** (expected around **January 6–7, 2027**, altering map geometry, item systems, and champion mechanics) — create a **structural regime break** where pre-reset win rates, champion presence priors, objective timings, and trained models cease to describe the current game.

### 2.1. Patch Impact Classification

Every admitted Riot patch receives an explicit `regime_class` in `patch_regimes`:

| `regime_class` | Meaning | Default statistical behavior |
|---|---|---|
| `MINOR_BALANCE` | Standard biweekly champion/item number tuning | Accumulates within the current active regime era (`era_id`). |
| `MID_SEASON_SHIFT` | Significant objective, item, or systemic tuning mid-split | Remains in current era or opens a sub-regime tag; surfaces a shift notice and per-patch comparison prompt. |
| `MAJOR_REGIME_RESET` | Full season or structural map/item/champion overhaul (e.g., `27.01`) | Opens a **new hard regime boundary** (`era_id`, `era_reset_patch`). Pre-reset statistics and models are marked `PRE_RESET_ARCHIVAL` and excluded from active defaults. |

### 2.2. Automatic Regime Switch Behavior

When `OpsRunner` / `PatchAnalyzer` detects a `MAJOR_REGIME_RESET` build (e.g., Data Dragon `27.01.1` + official patch-note confirmation, or a versioned operator/config rule flagging `X.01` season launches):

1. **New Era Activation:** The registry creates a new active `PatchRegime` record (`era_id = "2027-S1"`, `reset_patch = "27.01"`, `status = "ACTIVE"`).
2. **Pre-Reset Isolation:** All statistical aggregates, synergy/matchup tables, and predictive models trained solely on pre-`27.01` data are automatically tagged `PRE_RESET_ARCHIVAL` / `MODEL_NOT_ADMITTED_NEW_REGIME` and **excluded from active Draft Forge, Scouting, and Model Serving defaults**.
3. **Graceful Day-1 Operation (Zero-Sample Honesty):** On Day 1 of `27.01` (when zero official Tier-1 stage games exist on `27.01`), Kairon Rift never fabricates win rates or silently falls back to 2026 priors. Instead it surfaces:
   - Verified `27.01` Data Dragon / Patch Notes mechanical diffs (`OFFICIAL_VERIFIED_CHANGE`).
   - Deterministic Structural Composition evaluation (damage split, engage, range, waveclear, scaling, lane priority — valid at `n = 0`).
   - Early `PRO_PLAYER_SOLOQ` practice signals on `27.01` once Tier-1 pro games appear (`SOLOQ_EARLY_SIGNAL`).
   - Explicit `NEW_REGIME_INSUFFICIENT_PRO_SAMPLE` and `MODEL_NOT_ADMITTED_NEW_REGIME` notices.
4. **Historical Immutability (`AS_KNOWN_THEN`):** Previously saved workspaces, pre-`27.01` replays, historical scouting cutoffs, and audit ledgers are **never mutated** by a new regime reset; they remain bound to their original `patch_id` and `history_cutoff`.

### 2.3. Coach-Selectable Patch Horizon (`from_patch` / `to_patch`)

Across Match Preparation, Opponent Scouting, Meta & Patches (`P11`), and Draft Forge (`P12`), coaches explicitly control the statistical horizon:

- **Default:** `from_patch = active_regime.reset_patch` (for example, `27.01+` once `27.01` is active), `to_patch = latest_admitted_patch`.
- **Custom Selection:** The coach may select any admitted `from_patch` (e.g., single current patch `27.01`, last two patches, or a historical range such as `16.20..16.23`).
- **Cross-Regime Guardrail:** If the coach deliberately selects a range spanning a `MAJOR_REGIME_RESET` boundary (e.g., `from_patch = "16.22"` while `27.01` is included), the API and UI attach a mandatory warning `CROSSES_REGIME_RESET_BOUNDARY` and report pre-reset and post-reset sample counts separately rather than hiding the regime shift.

Canonical `PatchRegime` JSON contract example:

```json
{
  "schema_version": "1.0",
  "era_id": "2027-S1",
  "reset_patch": "27.01",
  "ddragon_build": "27.01.1",
  "regime_class": "MAJOR_REGIME_RESET",
  "detected_at_utc": "2027-01-07T06:00:00Z",
  "applies_as_default_floor": true,
  "pre_reset_status": "PRE_RESET_ARCHIVAL",
  "model_admission_effect": "MODEL_NOT_ADMITTED_NEW_REGIME",
  "notes": "Season 2027 structural map, item, and champion overhaul."
}
```

---

## 3. Tier-1 Professional Knowledge Base (`LCK`, `LPL`, `LEC`, `LCP`, `LCS`)

### 3.1. Owner-Defined League Scope and Explicit Exclusions

To maintain signal quality and competitive comparability, the Kairon Rift professional knowledge base uses a strict, owner-defined Tier-1 cohort policy (`cohort_exclusion_policy: "TIER1_MAJOR_ONLY"`):

- **Admitted selectable cohorts:**
  - `LCK` (Korea)
  - `LPL` (China)
  - `LEC` (EMEA)
  - `LCP` (Asia-Pacific)
  - `LCS` (Americas — Tier-1 North)
  - `ALL_TIER1` (union of the five Tier-1 leagues above, with per-league breakdown retained in provenance)
- **Explicitly excluded from advice and knowledge-base aggregates:**
  - `CBLOL` (Brazil) and other non-Tier-1 regional leagues.
  - All Tier-2 and academy/challengers ecosystems (including `LCK CL`, `LDL`, `ERL`, `NACL`, and youth/academy rosters).
- **Honest documentation & UI provenance:** Every Knowledge Base and Draft Forge response discloses `admitted_leagues`, `selected_cohort`, and `excluded_scope: "NON_TIER1_AND_ACADEMY_EXCLUDED"`. This exclusion is an explicit product-scope decision by the project owner, recorded transparently in code and documentation.

### 3.2. Pluggable Source Adapters & Phased Ingestion

All knowledge-base inputs flow through normalized, replaceable adapters so no single third-party provider locks the product or violates license boundaries:

| Priority | Source Adapter | Role in Knowledge Base | License / Governance Boundary |
|---|---|---|---|
| **Phase B2 (MVP)** | **Oracle's Elixir** (CSV/Parquet local mirror outside Git) | Clean historical & current-season Tier-1 pro match records (leagues, patches, sides, draft picks/bans, roles, outcomes, macro summary stats) | **Non-commercial / research MVP only.** Tagged `NON_COMMERCIAL_SOURCE`; pluggable adapter replaceable before commercial release. Raw files remain outside Git. |
| **Phase B2 (MVP)** | **Riot Data Dragon** (existing [riot_catalog.py](../backend/rift_oracle/adapters/riot_catalog.py)) | Official champion IDs, versioned stats, spell cooldowns, tags, portraits, and semantic patch diffs | Public static CDN; versioned local cache, zero credentials. |
| **Phase B2 (MVP)** | **GRID Starter / Authorized GRID** (existing adapter) | High-resolution event/spatial telemetry and Fearless draft sequences where entitled | Bound by [GRID_SOURCE_ADMISSION.md](GRID_SOURCE_ADMISSION.md) and active entitlement; raw archives remain outside Git. |
| **Phase B2/B3 (Optional)** | **Leaguepedia (Cargo API)** | Authoritative Tier-1 schedules, tournament patch bindings, roster transactions, and ordered drafts | CC BY-SA 3.0 attribution required; strict rate-limit compliance. |
| **Phase B4** | **Riot Account-V1 + Match-V5 (`PRO_PLAYER_SOLOQ`)** | High-Elo SoloQ matches strictly for verified Tier-1 pro player accounts (`LCK/LPL/LEC/LCP/LCS`) | Requires Riot Developer Portal product registration and approval before production polling; strict separate cohort label. |
| **Phase B4** | **Private Club Scrim Import (`.rofl` header / JSON)** | Private team scrim champion pools, pairwise synergies, matchups, and outcomes | Stays strictly inside team-scoped private storage (`owner_team_id`); never pooled into global cohorts or exported cross-team. |

---

## 4. Pro-Player High-Elo SoloQ Early Signal (`PRO_PLAYER_SOLOQ`)

Competitive League of Legends meta rarely originates on stage. Professional players explore, iterate, and refine new patch mechanics and pocket picks in High-Elo SoloQ first, test selected options in scrims (sometimes deliberately concealing pocket picks even in scrims to avoid leaks), and only later deploy them on stage.

### 4.1. Scoped Pro-Roster Tracking (Not Generic Ladder Scraping)

Rather than ingesting noisy generic Master/Grandmaster/Challenger ladders (dominated by non-pro one-tricks and solo-queue pubstompers), Kairon Rift tracks **only verified SoloQ accounts of active Tier-1 pro players** in `LCK`, `LPL`, `LEC`, `LCP`, and `LCS` (~250–350 players):

- **Dramatically higher signal-to-noise ratio** for competitive draft preparation.
- **Feasible API footprint** under Riot rate limits (daily incremental polling per tracked `puuid`).
- **Three direct coaching questions answered:**
  1. *New-patch meta discovery (especially on `27.01` Day 1–14):* Which champions, roles, runes, and item paths are Tier-1 pro players actively spamming on the new patch before stage matches begin?
  2. *Opponent pocket-pick detection:* Has an upcoming opponent's player spiked practice volume (`last_7d_games`, `first_seen_on_patch`) on an off-meta or hidden champion?
  3. *Own-roster readiness:* How many recent reps do our own 5 players have on the champions in a Draft Forge blueprint?

### 4.2. Strict Epistemic & Identity Separation

- `PRO_PLAYER_SOLOQ` is **never silently pooled** into `PRO_STAGE` win rates or presence counts. It renders as a distinct, explicitly labeled signal layer (`source_cohort: "PRO_PLAYER_SOLOQ"`, `evidence_basis: "SOLOQ_EARLY_SIGNAL"`).
- Account-to-player links follow [DATA_ARCHITECTURE.md §14.4](DATA_ARCHITECTURE.md#144-provider-scoped-identity-and-ambiguous-aliases): every `pro_player_accounts` row records `provider_puuid`, `region`, `pro_player_id`, `team_id`, `league`, `link_status` (`VERIFIED_PRO_ACCOUNT | UNVERIFIED_ALIAS | RETIRED`), `verified_at_utc`, and `verification_source`. Unverified aliases are excluded from default alerts or tagged explicitly as unverified.

---

## 5. Interactive Draft Forge (`P12`) & Solving Combinatorial Sparsity

### 5.1. Coach Workbench Layout (Tactical Clarity v0.4 + Visual First v0.1)

The Draft Forge is a three-column workbench designed for desktop and tablet preparation:

1. **Left Rail — Filterable Champion Universe:**
   - Filters: **League cohort** (`LCK | LPL | LEC | LCP | LCS | ALL_TIER1`), **Patch window** (`from_patch` defaulting to active regime reset e.g. `27.01+`), **Role** (`TOP | JUNGLE | MID | BOT | SUPPORT | FLEX`), **Metric sort** (Pro Presence %, Blind Pick %, Pro SoloQ 7d Spike, Roster Comfort), and **Fearless / Availability toggle**.
   - Visual First champion cards using official Data Dragon portraits, role tags, sample counts (`n`), and own-roster comfort badges.
2. **Center Canvas — Step-by-Step Composition Tree (`1 -> 2 -> 3 -> 4 -> 5`) & Opponent Frame:**
   - Selecting Champion 1 reveals ranked, legally available candidates for Slot 2; selecting Slot 2 updates Slot 3, through Slot 5, forming an inspectable **draft tree** where coaches can branch, compare alternatives, and step backward without losing prior nodes.
   - **Optional Opponent Context:** The coach can either leave the opponent blank (evaluating general meta resilience), enter a specific expected opponent draft (1–5 champions), or bind an opponent team's **Stage 2 scouting profile + Stage 3 `M02_L2_cond` draft range** so candidate rankings and matchup checks respond to realistic enemy threats.
3. **Right Rail — Live Blueprint Passport & Coach Overrides:**
   - **Structural Composition Passport** (always available, even at `n = 0` on a fresh regime reset).
   - **Matchup & Threat Matrix** (lane-by-lane + team-fight interaction against the configured opponent draft or range).
   - **Roster Fit & `COACH_OVERRIDE` Panel** (our 5 players' historical reps, recent `PRO_PLAYER_SOLOQ` reps, private scrim reps, plus manual coach comfort tiers `SIGNATURE | COMFORT | PRACTICING | AVOID` and free-text notes).
   - **Fearless Series Resilience:** Highlights single-point-of-failure picks and suggests legal substitutions for Maps 2–5.
   - **Action Bar:** `Save to Personal Sandbox`, `Publish to Team Playbook`, `Fork`, and **`Send to Series Workspace`** (pre-populates a coach-authored plan in `PlanAssessment` / `DraftWorkspace`, never auto-activating an active series plan).

### 5.2. Mathematical & Statistical Architecture of the Composition Tree

Direct table lookups of 3-, 4-, or 5-champion combinations fail immediately on a single 2-week patch (~150–300 Tier-1 pro games total yield `n = 0` or `n = 1` for nearly every triplet). Kairon Rift solves this through **four explicitly separated layers** rather than hiding tiny samples behind fake percentages:

1. **Layer 1 — Regularized Tier-1 Pro Pairwise Evidence (Descriptive, Always Auditable):**
   - Computes single-champion presence/blind-pick rates and all pairwise synergy (`c_a, c_b` on same team) and matchup (`c_a` vs `c_e`) statistics strictly within the selected `(leagues, from_patch..to_patch)` cohort.
   - Applies **Empirical Bayes shrinkage** toward neutral prior `0.50` with explicit shrinkage weight `m`:
     $$\hat{p}_{\text{shrunk}} = \frac{w + m \cdot p_0}{n + m}$$
   - Always displays raw `wins / n`, Wilson 95% confidence interval, and `SPARSE_SUPPORT` whenever `n < 5` (never showing `100% WR` from 1 game as strong evidence).
2. **Layer 2 — Deterministic Structural Composition Passport (Valid at `n = 0`):**
   - Uses versioned champion structural attributes (Data Dragon base stats/tags + reviewed archetype metadata): damage profile (`AD / AP / Mixed / True`), hard engage, disengage/peel, poke/range, waveclear, early/mid/late power curve, and lane-priority tags.
   - Flags concrete structural gaps (e.g., `NO_RELIABLE_ENGAGE`, `SINGLE_DAMAGE_PROFILE_HEAVY_AP`, `LOW_WAVECLEAR_DEFENSE`) immediately on Day 1 of Patch `27.01`.
3. **Layer 3 — Factorized ML Composition Scoring (`M04` Extension, Gated by `G0–G8`):**
   - Evaluates a full or partial 5-champion draft through a factorized model combining: (a) patch-conditioned champion baseline, (b) sum of regularized pairwise internal synergies (up to 10 pairs), (c) lane + team-wide pairwise matchups against opponent draft/range, and (d) structural composition balance features.
   - Remains strictly governed by [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md) `G0–G8` gates and `Patch Regime Reset`: any model trained before a `MAJOR_REGIME_RESET` is locked to `MODEL_NOT_ADMITTED_NEW_REGIME`; any unvalidated candidate displays `MODEL_NOT_ADMITTED` with descriptive/structural signals only.
4. **Layer 4 — Coach Subjective Weights (`COACH_OVERRIDE`) & Separate `PRO_PLAYER_SOLOQ` / `SCRIM` Signals:**
   - Coaches can override champion priority or player comfort (`SIGNATURE`, `COMFORT`, `PRACTICING`, `AVOID`, or custom numeric weight modifier for sorting candidates in their Draft Forge view).
   - Every override is stored and rendered with explicit `source: "COACH_OVERRIDE"`, author `actor_id`, and timestamp — preserving full separation from objective statistics while matching the real-world flexibility that keeps coaches in Google Sheets today.

---

## 6. Personal Accounts & Collaborative Spaces (`Auth v2`)

To allow individual coaches and analysts to experiment freely **without breaking real-time staff collaboration**, Kairon Rift extends Stage 4 `SHARED_STAFF` ([auth.py](../backend/rift_oracle/auth.py)) with a two-tier ownership model:

### 6.1. Authentication Providers

- **Local Development & Judge Demo (`LOCAL_LOOPBACK` — Preserved):** Zero-login loopback mode remains intact for portable testing, CI, and credential-free judge evaluation.
- **Staff Token Mode (`SHARED_STAFF` — Existing):** Existing SHA-256 Bearer token + HMAC `HttpOnly`/`SameSite=Lax` cookie flow remains supported for self-hosted club deployments without external identity providers.
- **Account Mode (`ACCOUNTS_OIDC_EMAIL` — Phase B1):**
  - **Google OAuth 2.0 / OpenID Connect** using Authorization Code Flow with **PKCE**, state/nonce CSRF protection, and cryptographic `id_token` verification against Google's official JWKS endpoint (no untrusted third-party login templates).
  - **Email Authentication** (salted Argon2id/scrypt password hashes or single-use expiring magic links, rate-limited, no plaintext credential storage).
  - Issues the same server-verified `HttpOnly`, `SameSite=Lax`, `Secure` (on HTTPS) session cookie with credential-fingerprint revocation.

### 6.2. Two Ownership Scopes: `PERSONAL` vs `TEAM`

| Scope | Visibility & Ownership | Primary Use | Role Rules |
|---|---|---|---|
| **`PERSONAL` (Personal Sandbox)** | Owned by one `user_id`; invisible to other staff unless explicitly promoted | Private draft-tree experiments, unpolished ideas, personal patch notes | Full read/write by owning user only |
| **`TEAM` (Team Playbook & Shared Series)** | Owned by `team_id`; visible to all authorized staff of that team | Approved draft blueprints, shared Roster Comfort profiles, live Series Workspaces & Plans | Existing Stage 4 RBAC: `COACH` (activate plans, publish/approve official blueprints, commit draft/review), `ANALYST` (propose blueprints, attach scouting, run assessments), `VIEWER` (read-only) |

Explicit collaboration transitions:
- **Publish (`PERSONAL -> TEAM`):** Copies a blueprint into `Team Playbook` as a versioned `PROPOSED` (by `ANALYST`) or `APPROVED` (by `COACH`) blueprint, retaining `author_user_id` and source lineage.
- **Fork (`TEAM -> PERSONAL`):** Clones a team blueprint or series draft into the user's `Personal Sandbox` so experiments never pollute live team preparation.

---

## 7. Data Storage & Schema Blueprint

Operational/user state remains in **PostgreSQL** (atomic transactions, RBAC, concurrent staff writes); bulk analytical aggregates live in an external versioned **analytical SQLite/Parquet store** outside Git (`0o600` file permissions, opened read-only by serving paths):

### 7.1. PostgreSQL Tables (Operational & Collaborative State)

- `rift_users`: `user_id`, `email`, `email_verified`, `google_sub` (nullable unique), `password_hash` (nullable), `display_name`, `created_at_utc`, `status`.
- `rift_team_memberships`: `team_id`, `user_id`, `role` (`COACH | ANALYST | VIEWER`), `joined_at_utc`.
- `rift_patch_regimes`: `era_id`, `reset_patch`, `ddragon_build`, `regime_class` (`MINOR_BALANCE | MID_SEASON_SHIFT | MAJOR_REGIME_RESET`), `detected_at_utc`, `applies_as_default_floor`, `status`.
- `rift_playbook_blueprints`: `blueprint_id`, `version`, `scope` (`PERSONAL | TEAM`), `owner_user_id`, `owner_team_id` (nullable), `status` (`DRAFT | PROPOSED | APPROVED | ARCHIVED`), `title`, `patch_id`, `era_id`, `league_cohort`, `from_patch`, `ally_slots_json`, `opponent_frame_json`, `win_condition`, `fallback_plan`, `structural_passport_json`, `linked_workspace_id` (nullable), `created_at_utc`.
- `rift_roster_comfort_overrides`: `override_id`, `scope` (`PERSONAL | TEAM`), `owner_team_id`, `player_slot_or_id`, `champion_id`, `comfort_tier` (`SIGNATURE | COMFORT | PRACTICING | AVOID`), `coach_weight_delta`, `note`, `author_user_id`, `updated_at_utc`.
- `rift_scrim_match_metadata`: `scrim_id`, `owner_team_id`, `source_format` (`ROFL_HEADER | LCU_JSON | GRID_SCRIM`), `patch_id`, `played_at_utc`, `ally_picks_json`, `enemy_picks_json`, `outcome`, `duration_s`, `file_sha256`, `ingested_by_user_id` (strictly isolated by `owner_team_id`).

### 7.2. External Analytical Store (Read-Only Serving, Outside Git, `0o600`)

- `kb_pro_matches`: `match_id`, `provider`, `league` (strictly constrained to `LCK | LPL | LEC | LCP | LCS`), `patch_id`, `era_id`, `game_date_utc`, `released_at_utc`, `blue_team`, `red_team`, `winner_side`, `license_tag`.
- `kb_pro_draft_actions`: `match_id`, `step_order`, `action_type` (`PICK | BAN`), `side`, `champion_id`, `role`, `blind_status`, `fearless_game_no`.
- `kb_pairwise_synergy`: precomputed `(era_id, patch_id, league, champ_a, role_a, champ_b, role_b, games, wins)` for fast sub-50 ms Draft Forge tree queries.
- `kb_pairwise_matchup`: precomputed `(era_id, patch_id, league, champ_a, role_a, champ_enemy, role_enemy, games, wins, lane_delta_15m_avg)`.
- `kb_champion_structural`: versioned `(patch_id, champion_id, damage_ad_pct, damage_ap_pct, engage_score, disengage_score, range_band, waveclear_band, scaling_profile, tags_json)`.
- `kb_pro_player_accounts`: `pro_player_id`, `player_name`, `team_id`, `league`, `role`, `provider_puuid`, `region`, `link_status`, `verified_at_utc`, `verification_source`.
- `kb_pro_soloq_matches`: `match_id`, `pro_player_id`, `league`, `patch_id`, `era_id`, `played_at_utc`, `champion_id`, `role`, `win`, `items_json`, `runes_json`, `queue_id` (strictly Ranked Solo/Duo `420`).

---

## 8. Competitive Integrity, Licensing & Privacy Guardrails

1. **Pre-Match & Review Scope:** Official stage play prohibits software. Draft Forge, Knowledge Base, and Pro SoloQ Tracker are strictly preparation and post-match/scrim review tools (`PRE_MATCH`, `DRAFT_SIMULATION`, `POST_MATCH`, `SCRIM`).
2. **Source License Separation:** `Oracle's Elixir` records carry `license_tag: "NON_COMMERCIAL_RESEARCH_ONLY"` so commercial deployments can swap to licensed B2B feeds (e.g., GRID Commercial) without schema changes. Raw datasets never enter Git or public releases.
3. **Riot Developer Policy Compliance:** Automated `PRO_PLAYER_SOLOQ` polling against `Match-V5` requires an approved Riot Developer Portal product key and obeys published rate limits and policy constraints; temporary 24-hour dev keys are restricted strictly to local developer testing and never committed or documented as production infrastructure.
4. **Private Club Scrim Privacy (`.rofl` Header Only):** Local `.rofl` ingestion parses only the unencrypted JSON metadata header (champions, roles, items, summary stats, duration, result) on the club's own server, binds it to `owner_team_id`, never transmits scrim payloads to external APIs, and never leaks scrim statistics into global cohorts or cross-team responses.
5. **Policy Locks Preserved:** Adding Draft Forge and Knowledge Base never relaxes `G1–G6` (`MODEL_NOT_ADMITTED`, `M08_MODEL_NOT_ADMITTED`, `SCRIM_FEED_NOT_PROVISIONED` for live telemetry, `PA37` `TEAM` redaction, coach-only plan activation, or `AS_KNOWN_THEN`).

---

## 9. Acceptance Criteria (`PA40–PA44`)

| ID | Scenario | Expected Verified Behavior |
|---|---|---|
| `PA40` | Coach builds a 1 -> 5 blueprint in Draft Forge on sparse current-patch data (`n = 1` on a champion pair) | Tree stays operable through all 5 slots using regularized Empirical Bayes shrinkage + deterministic Structural Composition Passport; UI displays exact `n`, Wilson 95% CI, and `SPARSE_SUPPORT` rather than `100% WR`. Sending to Series Workspace creates a `PROPOSED` plan without auto-activating. |
| `PA41` | A `MAJOR_REGIME_RESET` patch (`27.01`) is published via Data Dragon / Patch Notes while historical `16.22–16.23` data and saved workspaces exist | `OpsRunner` opens `era_id = "2027-S1"` (`from_patch = "27.01"` default), marks pre-`27.01` priors and models `PRE_RESET_ARCHIVAL` / `MODEL_NOT_ADMITTED_NEW_REGIME`, preserves all pre-`27.01` workspaces and replays intact, and emits `CROSSES_REGIME_RESET_BOUNDARY` if a coach manually widens `from_patch` across `27.01`. |
| `PA42` | Coach switches Tier-1 league filter (`LCK` vs `ALL_TIER1`) while raw source CSV contains `CBLOL`, `LCK CL`, and `ERL` matches | Ingestion rejects/quarantines non-Tier-1 and academy leagues per `TIER1_MAJOR_ONLY`; serving returns only the selected Tier-1 cohort with explicit exclusion provenance. |
| `PA43` | Tier-1 pro player plays 12 SoloQ games on a newly buffed champion on Patch `27.01` before any official stage match occurs | Signal appears strictly under `PRO_PLAYER_SOLOQ` (`SOLOQ_EARLY_SIGNAL`) with account verification status (`VERIFIED_PRO_ACCOUNT`), never altering `PRO_STAGE` counts (`0` stage games remain `0`). |
| `PA44` | Analyst drafts an experimental blueprint in `Personal Sandbox`, publishes it to `Team Playbook`, and Coach activates it in a shared series | Un-published `PERSONAL` blueprint is invisible to other staff (`403`/`404` isolated); publishing creates a `PROPOSED` team blueprint with author attribution; only `COACH` can approve/activate it in the shared workspace; `LOCAL_LOOPBACK` continues working without sign-in. |
