# Implementation Roadmap

**Kairon Rift — Competitive Strategy Intelligence** · v0.18 · 2026-12-07

**Status:** approved product direction and staged delivery sequence. Stages 1–7, two independent Junie milestone audits (`WF-092`, `WF-098`), and both full remediation passes (`WF-093`, `WF-099`) are implemented and merged on `main@fd19df84`. Version **v0.18** (`WF-100`, [ADR-013](ENGINEERING_DECISIONS.md#adr-013)) establishes the post-Stage-7 two-phase delivery plan: **Phase A** closes core specification gaps (`P09` Research Lab, `P10` Export, workspace navigation refactor, `M02_L2_cond` `G4`/`G6`, optional LLM rephraser, and `27.01`-ready Patch Regime Reset engine) alongside **Stage 8** competition readiness (`2027-01-12` deadline); **Phase B** builds the Phase 0 blueprint-formation layer (`Auth v2` Personal/Team Playbook spaces, Tier-1 Pro Knowledge Base for `LCK/LPL/LEC/LCP/LCS`, `P12` Interactive Draft Forge, `PRO_PLAYER_SOLOQ` tracker, and private `.rofl` scrim metadata import). All v0.18 Phase A and Phase B deliverables are **planned / NOT YET IMPLEMENTED**.

Related documents: [PRODUCT_VISION.md](PRODUCT_VISION.md), [PRODUCT_SPECIFICATION.md](PRODUCT_SPECIFICATION.md), [DRAFT_FORGE_AND_KNOWLEDGE_BASE.md](DRAFT_FORGE_AND_KNOWLEDGE_BASE.md), [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md), [API_CONTRACTS.md](API_CONTRACTS.md), [DATA_AUDIT.md](DATA_AUDIT.md), [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md), [HACKATHON_SCOPE.md](HACKATHON_SCOPE.md), [ENGINEERING_DECISIONS.md](ENGINEERING_DECISIONS.md), [DEVELOPMENT_BACKLOG.md](DEVELOPMENT_BACKLOG.md).

## Post-Stage-7 delivery program (v0.18 — Phase A gap closure & Phase B Draft Forge)

**Execution & Audit Cadence (`WF-100`, owner directive 2026-12-07):** Each bounded stage is issued as a standalone English executor brief (with owned paths, contracts, acceptance criteria, and verification commands), executed and returned with an evidence report, verified by the architect, and merged only after checks pass. After closing a connected series of fundamental stages (**end of Phase A** and **end of Phase B**), an **independent Junie milestone audit** (explicitly requesting `/caveman` / `.agents/skills/caveman/SKILL.md` per `WF-036`) verifies the integrated milestone before promotion.

### Phase A — Core Gap Closure, Patch `27.01` Regime Readiness & Competition Delivery (Priority 1)

| Stage | Product & Engineering Scope | Acceptance & Verification Evidence |
|---|---|---|
| **Stage 0 (Current — `WF-100`)** | Complete Stage 0 architecture and specifications: [ADR-013](ENGINEERING_DECISIONS.md#adr-013), [DRAFT_FORGE_AND_KNOWLEDGE_BASE.md](DRAFT_FORGE_AND_KNOWLEDGE_BASE.md), and synchronized product, data, integrity, roadmap, and backlog docs. | Clean-copy `scripts/check_docs.py` (`0` errors, `--exclude='/skills'`), `git diff --check`, owner approval and PR merge to `main`. |
| **Phase A1 — Core Product Surfaces (`P09`, `P10`, Workspace Navigation)** | (1) `P09` **Research Lab** view exposing versioned `ModelRegistryService` entries, `G0–G8` gate status, `KR-GRID-02/03` evidence summaries, and explicit `MODEL_NOT_ADMITTED` transparency. (2) `P10` **Server-Side Export** (Markdown + Print-PDF) enforcing `PA37` `TEAM` redaction, `Cache-Control: no-store`, and zero raw-ID leakage. (3) Modular decomposition of `frontend/src/App.tsx` into multi-screen coach navigation (`Prepare / Scout / Draft / Series / Replay / Review / Research / Meta & Patches`) strictly adhering to Tactical Clarity v0.4 + Visual First v0.1. | Backend & contract tests on PostgreSQL, `PA19`/`PA37` negative export tests, Playwright Chromium visual/overflow/keyboard checks (`1440`/`720`/`360` px light & dark). |
| **Phase A2 — `M02` Gates (`F3`), Optional LLM Rephraser & Patch Regime Reset (`27.01`)** | (1) Evaluate `M02_L2_cond` `G4` multiclass calibration and `G6` subgroup stability (`WF-092 F3`) on frozen holdout/dev artifacts to determine admission or keep `MODEL_NOT_ADMITTED` with evidence. (2) Wire an opt-in, env-configured real LLM `LanguageRephraser` behind the hardened `ClaimVerifier` while keeping offline `UnavailableRephraser` (`DETERMINISTIC_TEMPLATE`) as default. (3) Implement the **Patch Regime Reset Engine (`27.01`-ready)** in `OpsRunner`/`PatchAnalyzer` (`MINOR_BALANCE` / `MID_SEASON_SHIFT` / `MAJOR_REGIME_RESET`, `PRE_RESET_ARCHIVAL`, `MODEL_NOT_ADMITTED_NEW_REGIME`, coach-selectable `from_patch` + `CROSSES_REGIME_RESET_BOUNDARY`). | Reproducible `G4`/`G6` audit report, live-mocked + fail-closed `ClaimVerifier` LLM fallback tests (`PA20`, `AG09`, `AG18`), `PA41` automated `27.01` regime-switch & historical `AS_KNOWN_THEN` immutability regressions. |
| **Phase A Audit (Junie)** | Independent Junie milestone audit of completed Phase A (`A1–A2`) with `/caveman` + remediation pass before competition freeze. | Zero `CRITICAL` findings; all actionable findings closed with regression tests. |
| **Phase A3 (`Stage 8`) — Competition Packaging & Verification (Before `2027-01-12 21:00 Kyiv`)** | Cross-OS / cross-browser matrix (`PA36`), persistent host 24-hour unattended soak (when host provisioned), human coach `H06` session (if qualified coaches available; otherwise explicit `NOT_RUN`), judge-accessible build, public repo license/rights review, AI Workflow Story, and 2:50 English video walkthrough (`SYNTHETIC` + `REPLAY`, Cloud9 Category 2 framing). | All `HG01–HG11` and `C01–C08` checks verified and truthfully scoped. |

### Phase B — Blueprint Formation Layer: Accounts, Tier-1 Knowledge Base, Draft Forge & Pro SoloQ (Priority 2)

| Stage | Product & Engineering Scope | Acceptance & Verification Evidence |
|---|---|---|
| **Phase B1 — Auth v2 & Playbook Spaces** | Layer **Google OAuth 2.0 / OIDC (PKCE + JWKS)** and **Email auth** over `backend/rift_oracle/auth.py` while preserving zero-login `LOCAL_LOOPBACK` and `SHARED_STAFF`. Add `PERSONAL` Sandbox vs `TEAM` Playbook ownership scopes with `Publish` (`PERSONAL -> TEAM`) and `Fork` (`TEAM -> PERSONAL`) transitions. | `PA44` isolation & RBAC tests on PostgreSQL, OIDC state/nonce/PKCE security tests, zero regression on `LOCAL_LOOPBACK` and `SHARED_STAFF`. |
| **Phase B2 — Tier-1 Pro Knowledge Base (`LCK/LPL/LEC/LCP/LCS`)** | Build pluggable Tier-1 ingestion pipeline starting with **Oracle's Elixir** (`NON_COMMERCIAL_RESEARCH_ONLY`), **Riot Data Dragon**, existing **GRID** corpus, and optional **Leaguepedia** (CC BY-SA 3.0). Enforce `TIER1_MAJOR_ONLY` (explicitly excluding `CBLOL`, Tier-2, and academy leagues), `Patch Regime Reset`, and `from_patch` horizon selection. Precompute external analytical store (`0o600`, outside Git) with pairwise synergy/matchup counts and structural champion profiles. | `PA42` cohort-exclusion & quarantine checks, deterministic rebuild checksums, sub-50 ms analytical read latency, strict non-commercial license tagging. |
| **Phase B3 — `P12` Interactive Draft Forge (1 -> 5 Tree) & Roster Comfort** | Implement 3-column Draft Forge UI & API: filterable left champion rail, center step-by-step `1 -> 2 -> 3 -> 4 -> 5` composition tree with Empirical Bayes shrinkage (`n`, Wilson 95% CI, `SPARSE_SUPPORT`) and optional opponent draft / `M02_L2_cond` range comparator, right Blueprint Passport (deterministic structural balance valid at `n = 0`, matchup matrix, Fearless resilience, `COACH_OVERRIDE` roster comfort tiers), and one-click `Send to Series Workspace` handoff into `PlanAssessment`/`DraftWorkspace`. | `PA40` sparse-sample shrinkage + Day-1 `n = 0` structural checks, Playwright UI checks across desktop/tablet and light/dark themes, end-to-end `Draft Forge -> Playbook -> Series Workspace` flow without auto-activation. |
| **Phase B4 — `PRO_PLAYER_SOLOQ` Early Signal & Private Scrim Metadata Import** | (1) Scoped Tier-1 pro-player SoloQ tracker (`Riot Account-V1 + Match-V5`, ~250–350 active `LCK/LPL/LEC/LCP/LCS` pros, gated on approved Riot Developer Portal product key) with `VERIFIED_PRO_ACCOUNT`/`UNVERIFIED_ALIAS` identity provenance and strict `SOLOQ_EARLY_SIGNAL` separation from `PRO_STAGE`. (2) Private club scrim import parsing unencrypted `.rofl` JSON metadata headers / LCU / GRID scrim JSON strictly scoped to `owner_team_id`. | `PA43` signal-separation & alias-provenance tests, cross-team scrim isolation tests, Riot API rate-limit/backoff handling. |
| **Phase B Audit (Junie)** | Independent Junie milestone audit of completed Phase B (`B1–B4`) with `/caveman` + full remediation pass. | Zero `CRITICAL` findings; full contract, PostgreSQL, privacy, and Playwright verification. |

## Product delivery sequence · 5 December 2026

**Decision.** Coaches and analysts use a shared browser workspace. Scouting profiles are prepared in advance. The server owns the current series, permissions, plan, and context-bound model results. The first research host is the owner's Mac. Live Core follows the active plan and produces timestamped review evidence. Historical replay is the first reproducible source. A permitted practice match is the first operational monitor case. Rehearsal and presentation follow a measured product slice. [Product vision](PRODUCT_VISION.md) · [Product acceptance](PRODUCT_SPECIFICATION.md#11-end-to-end-acceptance-scenarios) · [Hosting decision](ENGINEERING_DECISIONS.md#adr-011) · [Telemetry and methodology decision](ENGINEERING_DECISIONS.md#adr-012) · [Draft Forge and patch regimes](ENGINEERING_DECISIONS.md#adr-013)

**Starting evidence.** Private PRs #9–#19 are merged on `main@fd19df84`, completing Stages 1–7, independent Junie audits (`WF-092`, `WF-098`), and both remediation passes (`WF-093`, `WF-099`). Shared hosting, multi-browser staff acceptance, real scrim telemetry, `M02` `G4`/`G6`, `KR-GRID-03` sealed holdout, `H06` human coach validation, and v0.18 Phase A/B items remain open. [Project state](PROJECT_STATE.md) · [Historical coverage](SOURCE_BACKED_COACHING.md) · [Practice monitor](LIVE_CORE.md#coach-monitor-in-replay-and-training)

### Stages and evidence

| Stage | Product outcome | Evidence for completion |
|---|---|---|
| **1. Professional corpus and first integrated AutoML run** | The Mac holds all 745 pinned LoL archives. The same run yields model inputs and evidence marks that can be reopened at the original replay cutoff. | Integrity, processing and eligibility counts reconcile across the full corpus. Eligible models are fitted and compared on held-out series. The mathematical core reloads the chosen experimental scorer and reproduces a result or explains an abstention. Two different game-time cutoffs reproduce their original observations after restart. |
| **2. One real opponent in match preparation** | Staff can open a profile as of a specific date, inspect draft and early-objective tendencies, and attach a finding to an assumption in their series plan. | Each supported finding shows the eligible count, denominator, cutoff, comparison cohort and underlying episode. Exclusions and sparse support are visible. A coach can identify a decision the finding confirms or reopens. |
| **3. Real champions, patch dependencies and BO3/BO5 planning** | The main workspace connects Riot champion IDs, the applicable tournament pool, First Selection, patch evidence and Fearless reserves to two possible drafts. | A dated, eligible case verifies both branches, independent side/pick priority and the pool on a reachable later map. Unknown flex assignments and omitted probability mass remain visible. A plan change needs activation by the coach. |
| **4. Shared browser workspace for staff** | A coach and analyst open one series by URL on different operating systems. The common backend can run on a club server or authorized private hosting. | PA36/PA39 cover Windows with Edge, macOS with Safari and Linux with Firefox, concurrent actions, role and team isolation, stale writes and reconnect. Measure open, commit and inference latency under declared load, including a concurrent research job. Only this milestone supports a cross-platform team-use claim. |
| **5. Plan monitor, scrim and between-map review** | A marked episode shows the changed prerequisite, consequence, last feasible start and fallback. Map completion prepares the evidence for the next draft. | First, an archive replay exercises a supported window, loss of evidence, correction and review-to-plan transition. Then, a permitted scrim checks actual source fields, receipt times, visibility and staff use. PA37/PA38 cover review and activation. A missing training feed leaves the scrim checkpoint open while replay evidence stands. |
| **6. Grounded Strategic Agent** | Staff can ask why a branch or window changed and inspect the answer's evidence. | Answerable, unsupported and stale questions exercise claim verification, original values, permission checks and deterministic fallback. The assistant draws numbers from immutable results. Plan activation remains a coach command. |
| **7. Coaching effectiveness and operations** | The team understands which decisions improve and how much manual review effort the workspace saves. Operators can keep sources, patch context and admitted models current. | Paired H06 cases with qualified coaches, an independent rubric and uncertainty. Report episode search time and manual steps separately. Validate admitted source discovery, the planned 24-hour unattended run, restart, patch changes, candidate rejection and rollback. The long-lived deployment has rights for its data and model artifacts. |
| **8. Rehearsal and presentation** | The owner can show a consistent sequence from an opponent finding to the coach's next-map decision. | A measured product slice, rights-cleared materials, working review build and separately authorized release determine readiness. |

### What the first corpus run must establish

| Intended use | Unit and baseline | Result used downstream |
|---|---|---|
| M01 pre-draft map outcome | One eligible completed map with a documented pre-draft cutoff. Compare historical frequency and prior team strength with regularized logistic regression and CatBoost CPU. | Paired forward log loss, Brier score, calibration, coverage and performance on cold teams or patches. A useful gain or a negative result informs the next comparison. |
| M02 opponent draft range | One ordered pick or ban and its legal set before the action. Compare smoothed legal popularity and regularized conditional choice. | Report separate pick/ban log loss, Recall@5/10 and MRR, mass outside Top-K, eligibility by patch and independent series counts. Role-based Blind Pick % needs evidence available at the pick on both patches. |
| M06/M07 opponent tendency and plan evidence | One map and an explicit cutoff for a supported neutral-objective observation. Compare the opponent with a relevant earlier cohort. | A finding links to series, session, map, cursor and game time, with source perspective and freshness. A first objective records an event. Earlier river vision requires separate evidence. |

The pinned LoL event blobs total 370,955,023 compressed bytes. The publisher lists 1,741 map rows. Invalid sessions, incomplete coverage, unsupported draft rules and missing perspective can reduce each task's usable population. All 745 archives have a terminal processing status and reason. Final outcome tables supply eligible labels. Each earlier feature and monitor mark must be recoverable from its permitted prefix. [Source snapshot](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/tree/af2355877299e99b27e247951415e6fb5a40fc82) · [Data architecture](DATA_ARCHITECTURE.md)

The initial local selection stack is Python 3.12/uv, scikit-learn, SciPy, CatBoost CPU and Optuna. Machine inventory and measurements determine the practical budget. Time splits keep entire series together. Selection and calibration use earlier development series, followed by a sealed later test. Local weights, model versions, cutoff and eligibility scope identify each result. G0-G8 control any use in the staff workspace. A negative comparison still supports descriptive scouting. [Mathematical core](MATHEMATICAL_CORE.md) · [Research protocol](RESEARCH_PROTOCOL.md#15-promotion-gates-and-model-admission)

### Stage 1 methodology expansion and downstream stage adjustments (v0.17)

`KR-GRID-01` v1 verified full-corpus processing, reload parity and prefix replay, while exposing four methodological gaps: unused GRID telemetry already present in the pinned archives (2-second player `{x, y}` coordinates, `nonPlayerCharacters` objective timers, `unitKills`, `visionScore`, `World Atlas`, `Void Grubs`, `Rift Scuttler`, turret plates and `Control Ward` purchases), absent role resolution, a single-tier M02 pool gate that yielded zero admitted turns, and a frozen-history M01 evaluation regime without prequential updates or draft features. Version v0.17 expands Stage 1 through four shared engineering primitives (`ADR-012`) and updates downstream stage methodology and tooling while keeping every stage's product goal, authority boundary and honesty rules intact.

#### Four shared Stage 1 foundation primitives (`P0–P3`, planned)

1. **P0 — GRID hygiene boundary:** normalize trailing whitespace in player nicknames, quarantine stage test accounts (for example `LECTest*`), apply consistent `!`-prefixed reversal handling (`series-!started-game`, `team-!picked-character`, `player-!purchased-item`) and recover valid maps dropped only by unstable early identity matching.
2. **P1 — Point-in-time GRID-only role inference:** label completed maps solely from observed in-game telemetry (`neutralMinion` kills for Jungle; early `World Atlas` purchase, low `minion` CS and `visionScore` for Support; early `0–9 min` median `y - x` lane coordinate plus prior-map player-ID majority vote for Top/Mid/Bot), build strictly prior (`+24 h` embargo) `P(role | player_id, champion)` tables and resolve draft flex assignments via exact `5!` matching while retaining explicit uncertainty and unassigned mass.
3. **P2 — Spatial and NPC observer proxy layer:** extract 2-second `{x, y}` river/lane presence, `nonPlayerCharacters` (`*Drake`, `voidGrub1..3`, `riftHerald`, `riftScuttlerTop/Bot`, `baron`, `*Atakhan` `alive`/`respawnClock`/`position`), `slayVoidGrub`, `slayRiftScuttlerTop/Bot`, turret plates, early gold curves, `visionScore`, `Control Ward` purchases and ultimate (`-r`) cast timestamps. Tag river presence and ward-purchase signals explicitly as `OBSERVER_SPATIAL_PROXY` alongside `TEAM_VISION_UNKNOWN`, because GRID observer feeds do not contain ward-placement coordinates or `TEAM` visibility.
4. **P3 — `KR-GRID-02` evaluation and two-tier legal pool:** switch M01 to prequential walk-forward state updates (`+24 h` embargo, frozen hyperparameters, antisymmetric orientation-free features) and evaluate the `B0 → B1 → B2` ladder (adding draft, point-in-time inferred roles and Fearless pool state). Split M02 legal-pool provenance into `OFFICIAL_VERIFIED` (remains blocked without dated tournament disablement lists) and `PATCH_POOL_MINUS_FEARLESS` (pinned Riot Data Dragon patch roster minus Fearless carryover and current draft, tagged `DISABLEMENTS_UNVERIFIED`). Previously opened `kr-grid-01-v1` final series cannot be reused as an independent confirmatory test; `KR-GRID-02` work on the pinned 745-series corpus stays `EXPLORATORY_DEV` until confirmed on a fresh independent GRID frame.

#### Downstream Stage 2–8 adjustments (preserving stage goals and functions)

| Stage | Goal and function (unchanged) | Methodology, tooling and approach adjustment (v0.17) |
|---|---|---|
| **Stage 2 — Opponent preparation** | Dated opponent scouting profile attached to series-plan assumptions. | Build opponent profiles on four axes: role-resolved champion pools (P1), `0–10 min` **First Dragon vs Void Grubs** trade-off, 2-second `{x, y}` jungle/support river-entry timing (`OBSERVER_SPATIAL_PROXY`) and turret plates/gold curves. Serve profiles from a precomputed local analytical store (DuckDB/SQLite/Parquet outside Git) instead of re-streaming raw `.jsonl.zst` files per request. |
| **Stage 3 — Real champions, patches & BO3/BO5** | Connect Riot IDs, pools, First Selection, patch diffs and Fearless reserves across branches. | Support dual `pool_basis` (`OFFICIAL_VERIFIED` vs `PATCH_POOL_MINUS_FEARLESS` + `DISABLEMENTS_UNVERIFIED`) in draft assessment, cohort comparison and series projection so M02 and Blind Pick % operate transparently on real patches. Surface `5!` flex probabilities and `unassigned_mass` in Draft Workspace. Run M05 on deterministic Fearless depletion + M02 responses first; gate numerical `P(win)` behind `G0–G8` for `B2`. |
| **Stage 4 — Shared browser workspace** | Cross-OS staff access by URL with concurrency, isolation and measured latency. | Isolate interactive serving (precomputed profiles and checkpoints) from background ingest/research workers with strict CPU/RAM caps. Downsample positional timelines to 10 s for overview and load 2 s frames on demand around active windows to control PostgreSQL command-row and memory growth. |
| **Stage 5 — Plan monitor, scrim & review** | Action windows with prerequisites, lead time, fallback and review-to-next-draft loop. | Drive `TimingWindow` checks from real GRID `nonPlayerCharacters.*Drake.respawnClock`, 2 s `{x, y}` river proximity, pre-objective `Control Ward` inventory, `Void Grubs` trade status and ultimate cast proxies, all tagged `OBSERVER_SPATIAL_PROXY` in replay (`TEAM_VISION_UNKNOWN`). Add M08 dynamic win probability on 10 s snapshots with strictly causal smoothing. Switch to `TEAM_OBSERVED` only on an admitted scrim feed with verified `received_at`. |
| **Stage 6 — Grounded Strategic Agent** | Evidence-backed explanations of branch and window changes with deterministic fallback. | Ground `PLAN_DERIVED` and `DETERMINISTIC_RULE` cards in Stage 2/5 facts (Grubs vs Dragon trade-offs, role-level Fearless depletion, `respawnClock` and `{x, y}` approach). Require explicit `evidence_basis` and `pool_basis` provenance and prohibit turning `OBSERVER_SPATIAL_PROXY` into ward-placement claims or `DISABLEMENTS_UNVERIFIED` into official legality. |
| **Stage 7 — Coaching effectiveness & operations** | Paired H06 evaluation with coaches plus 24 h autonomous ingest, drift checks and rollback. | Anchor H06 cases in three concrete decisions: role-aware Fearless draft branches, Dragon vs Void Grubs early preparation, and between-map adaptation after a failed window. Separate automated prequential state refreshes (frozen parameters) from gated model retraining (`G0–G8`, rolling holdout, shadow mode). Keep ingestion adapters corpus-replaceable for post-hackathon operation beyond GRID Starter grant terms. |
| **Stage 8 — Rehearsal & presentation** | Consistent 2:50 walkthrough, reproducible judge build and truthful evidence table before `2027-01-12 21:00 Kyiv`. | Retain the `SYNTHETIC` + `REPLAY` demo narrative while presenting the expanded Stage 1–3 evidence sheet (role inference accuracy/coverage, M02 metrics under `PATCH_POOL_MINUS_FEARLESS`, prequential M01/M04 with series-bootstrap intervals, and strict `EXPLORATORY_DEV` vs `FRESH_HOLDOUT` separation). Keep all raw GRID records outside Git and public media. |

**Order within the programme.** Stage 1 is first. Its coverage determines whether the first opponent profile emphasizes draft or macro. Stage 3 depends on documented event rules and champion availability. Private browser delivery can progress alongside stage 3 once a useful shared case exists. Replay work can use the stage 1 evidence before a real scrim is available. Grounded answers can first use stage 2 findings. H06 case design starts with those decisions, while outcomes are measured once the working paths exist.

**Operating boundaries.** A scrim requires an admitted source, relevant consent and a permitted perspective. A delayed source retains its delay and observation time. Official-match live assistance remains disabled unless the specific source, audience, function and event rules permit it. The archive and Loopfeed do not supply that permission. GRID Starter use and affected models remain bound to the hackathon grant. Longer-lived operation needs continuation rights or a suitably licensed corpus and fresh training/evaluation. [Mode policy](COMPETITIVE_INTEGRITY.md) · [GRID source admission](GRID_SOURCE_ADMISSION.md)


### Verified engineering baseline · WF-069 through WF-071


| Scope | Status | Evidence and limits |
|---|---|---|
| 1–2. Baseline and timed replay | Verified | Connected synthetic workspace and timed replay. WF-061 and WF-068 record the historical observer's eight admitted cutoffs. [Replay](SOURCE_BACKED_COACHING.md#timed-local-playback) |
| 3. Coach-authored plan assessment | Verified on fictional cases | Compare two legal branches with a scoped opponent tendency, a typed patch dependency and an actionable window. [Rehearsal API](FIRST_SLICE_API.md#coach-authored-series-planning) |
| 4. BO3/BO5 continuity and First Selection | Verified on fictional cases | Confirmed Fearless history, next-map proposals with explicit activation, Red-first drafts and unknown states. [First Selection](FIRST_SLICE_API.md#first-selection-rehearsal) |
| Integrated audit | Complete | Independent audit of PR #8 identified ten findings. WF-069 maps each one to a correction and executed regression. |
| Stabilization and private integration | Complete | Items 01–10 passed in WF-069. WF-070 records publication. Private PR #9 is merged. |

### Recheck evidence

- Near the replay clock, show the actionable deadline, plan consequence and fallback. For the synthetic river window, the latest feasible start is 09:50.000 with a 10:50 ready deadline. One opportunity retains one coach decision through updated observations. Disclosed winner and projected score appear before the explicit, atomic map confirmation.
- A lost creation response can be retried safely. Draft comparison can return to manual drafting. The selected next-map reserve remains a proposal until coach activation. The stored previous-map review can be read without modifying the current draft.
- WF-069/WF-070 record seven passing project gates, 360 Python tests and 37 subtests against PostgreSQL, plus Chromium 28/29 in default/local archive modes. The local archived-source run supports only its admitted scope. Real live GRID on a specific match, professional Blind Pick %, and measured coach benefit remain open. [Per-finding verification](../AI_WORKFLOW_LOG.md#wf-069--pr-8-audit-corrections-and-demonstration-recheck) · [Publication](../AI_WORKFLOW_LOG.md#wf-070--private-publication-of-the-pr-8-corrections)

### Reference specifications and later work

The sections below retain previously designed behavior, research and deployment plans. The active sequence above gives the implementation order. Revisit the research, deployment and submission specifications as the relevant stages mature.

### Coach-authored plan assessment

In series preparation, let the coach record a series or map plan with its objective, win condition, required and flexible picks, intended pick order and fallback. Use the same plan and branch lineage for human-authored and system-proposed intent. Make the author visible. Compare against the actual match patch, side, rules, known roster and point-in-time opponent information. Keep unknowns visible in the assessment.

Check hard constraints first, including legal picks, availability and later-map restrictions under the selected ruleset. Compare eligible branches on champion fit for the role and draft, synergy and counters, lane priority, initiation, resource and power timings, team proficiency, and plausible opponent responses where evidence permits. Explain which assumption creates a material risk, what substitution preserves the win condition and how each branch expands or narrows the viable pool for subsequent maps. Use admitted evidence for effectiveness statements and identify missing support by dimension.

Let the coach confirm the original plan, accept a revision or predefine a fallback trigger. Preserve the original and show the evidence behind each proposed change. The activated plan supplies the conditions for map priorities and action windows. On an evidence or patch revision, flag affected assumptions and recheck feasibility. A coach-approved activation records a new strategic intent.

### Planning beyond the second game

Use the format and versioned ruleset in the series context from the first slice. Treat the two-map judge scenario as one playable example. Extend the same workflow through game 3 in a best-of-three and through games 4 and 5 in a best-of-five. For each compared branch, show the score conditions under which a later game can be reached, the available pool for each team and the effect on at least one coach-authored option or fallback. Use the same rule validation for the actual next draft and for each supported hypothetical continuation. [Fearless rules](FEARLESS_RULES.md)

After a confirmed map, update score and pool together, remove inapplicable continuations and propose a revision where relevant. The coach activates the revised intent. At series completion the workspace enters review. Later-map meta statistics use games actually reached, grouped by format, rules and map number with eligible counts. Keep planning hypotheses and historical observations separately labeled.

WF-068 separates side and draft priority in the synthetic profiles. The explicit Blue-first profile and paired Red-first regressions verify that a color-only swap leaves prefix-derived blind classification unchanged. The first patch-dependency slice stays bounded. Full First Selection rule profiles and a real tournament example require the verified competition rules and ordered match evidence. [Rules](FEARLESS_RULES.md#first-selection-and-map-side-independence) · [PA35](PRODUCT_SPECIFICATION.md#11-end-to-end-acceptance-scenarios)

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
