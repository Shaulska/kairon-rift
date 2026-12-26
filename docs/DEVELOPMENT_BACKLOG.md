# Initial Development Backlog

**Baseline:** v0.12 · 2026-12-13 · **Status:** Stages 1–7 (`PR #19`), Stage 0 (`WF-100`, `PR #20`, [ADR-013](ENGINEERING_DECISIONS.md#adr-013), [DRAFT_FORGE_AND_KNOWLEDGE_BASE.md](DRAFT_FORGE_AND_KNOWLEDGE_BASE.md), [roadmap v0.18](IMPLEMENTATION_ROADMAP.md#post-stage-7-delivery-program-v018--phase-a-gap-closure--phase-b-draft-forge)), **Phase A (`A1` `PR #21`, `A2` `PR #22`, `A-AUD` `PR #23`)**, and **Phase B (`B1` `WF-105`, `B2` `WF-106`, `B3` `WF-107`, `B4` `WF-108`, `B-AUD` `WF-109` + `WF-110`, ready for `PR #24`)** are verified. Sole remaining prioritized backlog item is **A3** (Stage 8 competition packaging before `2027-01-12 21:00 Kyiv`). All policy-locked governance items (`G1–G6`) remain strictly intact: `MODEL_NOT_ADMITTED` (`M02_L2_cond` `G4 FAIL_OFFLINE` on bans & `G8 OPEN`; `M04` `estimate: null`), `M08_MODEL_NOT_ADMITTED`, `SCRIM_FEED_NOT_PROVISIONED`, `CI03` Riot product registration (`NOT_VERIFIED_PRODUCTION_KEY_REQUIRED`), `CI06` real club scrim permissions, `24H_UNATTENDED_SOAK_RUN: PENDING_DEPLOYMENT`, `human_coach_validation: NOT_RUN`, File Download `HTTP_403_UNPROVISIONED`, `PENDING_CROSS_OS_MATRIX`, **F10**, and Stage 8 remain open.

The owner approved the readiness recommendations and the `WF-100` two-phase v0.18 expansion plan. This backlog translates them into bounded executor tasks. W01–W14 in [IMPLEMENTATION_ROADMAP](IMPLEMENTATION_ROADMAP.md) remain the broader dependency map.

## Hosted walkthrough follow-up (WF-127–131)

The implementation, deployed image, signed-in checks and limitations are recorded in [WF-128](../AI_WORKFLOW_LOG.md#wf-128--draft-legality-coach-practice-and-usability-regressions) through WF-131. Next review asymmetric roster coverage and novel flex assignments on late maps. Compare time to decision and illegal actions in independent moderated H06 trials. Keep practice lineups labeled as hypothetical.

## Coach workflow follow-up (WF-123–126 local candidate)

- Test the submitted journey with coaches and analysts on the judge configuration. Measure time to the first legal decision, unassisted return to the original, mistakes on the next-map pool and whether the coach distinguishes a historical rate from a forecast. Record anonymized observations only with consent. H06 remains NOT_MEASURED.
- Verify the hosted team boundaries, review the detached practice workflow, exercise real patch gaps and recheck the judge guide against the exact release before deployment. Keep the Leaguepedia exercise descriptive. The held-out map is excluded from its comparison set but still appears in the broader profile.
- Confirm the new UI with keyboard and phone users, including longer team names, staff-only note editing, signed-in navigation and player briefs. Conduct independent review before claiming release readiness.

## Post-Stage-7 prioritized backlog (v0.18 · `ADR-013`, planned)

### Phase A — Core Gap Closure, Patch `27.01` Readiness & Competition Delivery (Priority 1)

| ID | Work & Dependencies | Concrete Output | Acceptance & Verification Evidence |
|---|---|---|---|
| **A1** | **COMPLETED (`WF-101`, PR #21)** — `P09` Research Lab, `P10` Server-Side Export & Multi-Screen Workspace Navigation (`App.tsx` refactor `2,196 -> 634` lines) | (1) Read-only `P09` Research Lab UI & `GET /v1/research/runs` backed by read-only `ModelRegistryService` & 9 curated offline records (`MODEL_NOT_ADMITTED` / `M08_MODEL_NOT_ADMITTED` visible). (2) `P10` `POST /v1/workspaces/{id}/export` Markdown & print-PDF enforcing `PA19`/`PA37` `TEAM` redaction and `Cache-Control: no-store`. (3) Grouped navigation across `Prepare & Scout`, `Active Series`, and `Verification & Archives` with dedicated `Research lab` and `Meta & patches` screens. | Verified (`WF-101`): `11` new backend tests (`605` total pytest + `5` research-venv), contracts regenerated, `check_phase_a1_ui.mjs` (`6` viewport/theme pairs, `6.04`/`15.70` contrast, A4 PDF), `check_browser.mjs` (`30` checks), Stages 4/5/6 UI suites. Two minor `401` LOW polish items deferred to `A2`. |
| **A2** | **COMPLETED (`WF-102`, PR #22)** — `M02` `G4`/`G6` Audit (`WF-092 F3`), Optional LLM `LanguageRephraser` & **Patch Regime Reset Engine (`27.01`-ready)** | (1) Reproducible offline `G4`/`G6` audit ([GRID_M02_G4_G6_AUDIT.md](audits/GRID_M02_G4_G6_AUDIT.md)): `G4 FAIL_OFFLINE` (ban top-5/10 gaps `0.0525/0.0640 > 0.05`), `G6 PASS_OFFLINE` (`29/29` subgroups `ΔLL < 0`), `G8 OPEN`, `MODEL_NOT_ADMITTED` preserved. (2) Opt-in stdlib `EnvHttpRephraser` (`openai_compatible`/`gemini`, offline default) behind `ClaimVerifier`. (3) Persistent `PatchRegime` engine in `OpsRunner`/`PatchAnalyzer`, automatic `27.01` switch (`2027-S1`, `PRE_RESET_ARCHIVAL`, `MODEL_NOT_ADMITTED_NEW_REGIME` / `REGIME_WITHHELD`), `GET /v1/patch-regimes`, coach `from_patch` with `CROSSES_REGIME_RESET_BOUNDARY`, and `WF-101` `401` redirects. | Verified (`WF-102`): `4` audit tests + `9` backend A2 tests (`618` total pytest + `5` research-venv), contracts regenerated, `check_phase_a2_ui.mjs` (`6` viewport/theme pairs, `401` redirects), `check_phase_a1_ui.mjs`, `check_browser.mjs` (`30` checks), Stages 4/5/6 UI suites, clean-copy `check_docs.py`. |
| **A-AUD** | **COMPLETED (`WF-103` + `WF-104`, PR #23)** — Independent Junie Milestone Audit of Phase A (`A1–A2`) & Full Remediation | Independent Junie read-only audit (`WF-103`, Caveman `LOADED_FROM_FILE`, `0 CRITICAL`, `F1–F8`: `4 HIGH`, `2 MEDIUM`, `2 LOW`, all `G1–G6` `INTACT`) + full root-cause remediation (`WF-104`) across backend, LLM transport, patch regimes, and frontend. | Verified (`WF-104`): `17` dedicated regressions (`635` total pytest + `5` research-venv), contracts, `vite build`, all 6 Playwright suites (`REGIME_WITHHELD` + abort/`401`/`FORBIDDEN_TEAM`), clean-copy `check_docs.py`. |
| **A3** | Stage 8 Competition Packaging (`2027-01-12` deadline) | Cross-OS browser verification (`PA36`), persistent-host 24h unattended soak (when host provisioned), judge build, public repo license/rights check, AI Workflow Story, and 2:50 English video walkthrough (`SYNTHETIC` + `REPLAY`, Cloud9 Category 2). | `HG01–HG11`, `C01–C08`, honest reporting of any unexecuted external gates. |

### Phase B — Blueprint Formation Layer: Accounts, Tier-1 Knowledge Base, Draft Forge & Pro SoloQ (Priority 2)

| ID | Work & Dependencies | Concrete Output | Acceptance & Verification Evidence |
|---|---|---|---|
| **B1** | **COMPLETED (`WF-105`, PR #24)** — Auth v2 (Google OAuth OIDC PKCE + Email) & `Personal Sandbox` / `Team Playbook` Spaces | Extended `auth.py` with `accounts_auth.py` (salted `scrypt` email + Google OIDC PKCE `S256` & pure-Python `RS256` JWKS verification), PostgreSQL `rift_users`, `rift_team_memberships`, `rift_auth_oidc_states`, `rift_playbook_blueprints` (`PERSONAL` vs `TEAM`), `Publish`, `Fork`, `Approve`, `Archive`, atomic `PROPOSED`-only `Send to Series Workspace`, and `PlaybookPanel.tsx`; preserved `LOCAL_LOOPBACK` and `SHARED_STAFF`. | Verified (`WF-105` + `WF-110`): `test_phase_b1_auth_v2.py` + `test_phase_b1_playbook_spaces.py` (`6 passed`), `check_phase_b1_ui.mjs` (`48/48` screenshots, `0 px` overflow, contrast `>= 5.18:1`, archived read-only). |
| **B2** | **COMPLETED (`WF-106`, PR #24)** — Tier-1 Pro Knowledge Base (`LCK/LPL/LEC/LCP/LCS`, `TIER1_MAJOR_ONLY`) | Pluggable offline ingestion adapters (`Oracle's Elixir` `NON_COMMERCIAL_RESEARCH_ONLY`, Riot Data Dragon structural, local GRID, local Leaguepedia `CC_BY_SA_3_0`), strict `TIER1_MAJOR_ONLY` quarantine (`CBLOL`, Tier-2, academy, overlaps), deterministic `0o600` external SQLite + `.sha256.json` receipt, `mode=ro&immutable=1` `/v1/kb/*` respecting `Patch Regime Reset`/`from_patch`, Empirical Bayes (`m = 10`), Wilson 95% CI, Day-1 `n = 0` structural profiles, and `Meta & patches` UI. | Verified (`WF-106` + `WF-110`): `test_phase_b2_kb_adapters.py` + `test_phase_b2_kb_serving.py` (`15 passed`), byte-identical rebuild SHA-256 `ad0e1d53...`, p95 HTTP `< 11 ms`, `check_phase_b2_ui.mjs` (`25/25` screenshots, `0 px` overflow, contrast `>= 5.15:1`). |
| **B3** | **COMPLETED (`WF-107`, PR #24)** — `P12` Interactive Draft Forge (`1 -> 5` Composition Tree) & Roster Comfort (`COACH_OVERRIDE`) | 3-column `DraftForgePanel.tsx` & `/v1/draft-forge/*`: filterable champion rail, `1 -> 5` tree with Branch A/B & undo, regularized synergy/matchup (`n`, Wilson 95% CI, `SPARSE_SUPPORT`), `NONE`/`MANUAL_DRAFT`/`WORKSPACE_SCOUTING` opponent frame, deterministic Structural Composition Passport (valid at `n = 0`), `M04` `MODEL_NOT_ADMITTED` lock, PostgreSQL `COACH_OVERRIDE` roster comfort (`PA44`), Fearless substitutes, and `PROPOSED`-only `Send to Series Workspace`. | Verified (`WF-107` + `WF-110`): `test_phase_b3_draft_forge.py` (`6 passed`), `check_phase_b3_ui.mjs` (`14/14` screenshots, `3/2/1` responsive columns, `0 px` overflow, contrast `5.48:1`/`5.18:1`, `PROPOSED` with `activation: null`). |
| **B4** | **COMPLETED (`WF-108`, PR #24)** — `PRO_PLAYER_SOLOQ` Early Signal & Private Club Scrim Metadata Import | (1) Scoped Tier-1 `PRO_PLAYER_SOLOQ` (`queue_id = 420`, strict separation from `PRO_STAGE`, `VERIFIED_PRO_ACCOUNT` default vs opt-in `UNVERIFIED_ALIAS`, hardened opt-in `RiotMatchV5Client` with `429 Retry-After` backoff & `CI03` lock). (2) Private `.rofl` JSON header / `LCU_JSON` / `GRID_SCRIM` import in PostgreSQL `rift_scrim_match_metadata` strictly isolated by `(auth_mode, owner_team_id)` (`TEAM_PRIVATE`, `PA37` export non-leak, `SCRIM_FEED_NOT_PROVISIONED` lock preserved) + `SoloqScrimsPanel.tsx` & Draft Forge secondary strips. | Verified (`WF-108` + `WF-110`): `test_phase_b4_soloq_and_scrim_parsers.py` + `test_phase_b4_soloq_and_scrims.py` (`10 passed`), `check_phase_b4_ui.mjs` (`24/24` screenshots, `0 px` overflow, contrast `5.18–6.21`). |
| **B-AUD** | **COMPLETED (`WF-109` + `WF-110`, PR #24)** — Independent Junie Milestone Audit of Phase B (`B1–B4`) & Full Remediation | Independent Junie read-only audit (`WF-109`, Caveman `LOADED_FROM_FILE`, `0 CRITICAL`, `F1–F12`: `3 HIGH`, `6 MEDIUM`, `3 LOW`, all `G1–G6` & `120` CSS tokens `INTACT`) + full root-cause remediation (`WF-110`) across packaging, rate limiting, streaming body caps, symlink/WAL safety, archived immutability, scrim/SoloQ/Leaguepedia parsing, NUL validation, SSRF, and OIDC cookie deletion. | Verified (`WF-110`): `39` dedicated regressions (`76` combined Phase B, `711` total pytest + `5/5` research-venv ML tests), contracts, `vite build`, `10/10` Playwright suites, clean-copy `check_docs.py` (`0` errors), `git diff --check`. |

## Execution checkpoint

E01, E02 and E03 have working artifacts. E04–E09 have an integrated, verified subset: custom two-map draft legality, atomic commands, explicit plan activation, point-in-time replay, generation-aware advice, timing prerequisites, review, and next-map carryover. This does not close each task's full acceptance catalog. [FIRST_SLICE_API](FIRST_SLICE_API.md) defines the implemented boundary; [FIRST_SLICE_VERIFICATION](FIRST_SLICE_VERIFICATION.md) records executed checks.

Remaining E04–E09 work includes official ruleset and role-feasibility coverage, arbitrary event ingestion and late corrections, branch forks, asynchronous work, richer plan comparison, additional user/permission states, and real coaching scenarios. WF-120's opt-in Leaguepedia sync keeps the first locally observed row and detects, but does not yet version or admit, later corrections; it is not the full E05 correction workflow. E10 now has a completed bounded source milestone: verified external acquisition, full metadata inventory, three complete structural profiles and a strict staging adapter. [GRID_ADAPTER](GRID_ADAPTER.md) and the [audit report](audits/GRID_LOL_AUDIT_2026_11_30.md) define the exact scope. This does not close every semantic admission check in DATA_AUDIT. E11 research remains open. WF-026 records the first local E12 Air/Codex session. Human review is pending.

Private PR #3 merged at `b38e56f` after the WF-032 audit, WF-034 closure and WF-037 owner acceptance. WF-038 verified the merged tree. The extra Junie check is NOT_RUN under WF-036. [Reconstruction evidence](GRID_RECONSTRUCTION.md)

### E04/E05/E10 local observer slice

WF-068 adds three synthetic First Selection profiles and a public, revision-pinned patch comparison. The full-corpus research stage measures eligible ordered drafts and pick-time role evidence by patch, including the bounded professional segment. Verify tournament/stage applicability and coverage on each patch before enabling professional role statistics. Those checks govern role-based output. The corpus-wide inventory also supports outcome research and time-addressable replay evidence. [Patch evidence](PATCH_CROSSWALK.md) · [Cohort coverage command](../scripts/compare_draft_cohorts.py)

The local candidate admits descriptive draft, replay, review and observed next-map comparison for two consecutive maps. The official pool remains blocked on dated tournament rules, patch roster and exceptions. Review the eight coach cutoffs and the separation from the custom synthetic rehearsal before any publication of the coaching branch. [Coverage and verification](SOURCE_BACKED_COACHING.md)

WF-053 measured one local catalog edition (`16.23.1/en_US`), 173 portraits, 4,866,217 PNG bytes and a 5,058,560-byte SQLite file. Refresh bounds an edition to 512 champions and 256 KiB per portrait. Each distinct build and locale retains its own edition without eviction. Before adding scheduled refreshes or a second supported locale, measure retained bytes across builds and define a retention budget that preserves pinned historical reads.

The observer retains eight frames in memory for the admitted scenario. PostgreSQL retains one session row per new admission/creation key and one command row per successful new seek/reset key, including repeated visits to one cutoff. Exact retries reuse the stored row. Before supporting shared or long-running sessions, measure command rows, storage and restore latency over the expected session lifetime and define a retention policy that preserves receipt replay.

WF-039 measures the selected four-frame cadence per map, including reducer apply, state-size validation, snapshots, peak traced memory and retained projection bytes. Larger workloads still need explicit budgets and measurements. Junie's WF-032 fictional snapshot-after-every-envelope test took 10.8679 seconds for 4,000 purchases. That workload has a different state shape and cadence.

## Task definitions and full acceptance scope

| ID | Work and dependencies | Concrete output | Acceptance evidence |
|---|---|---|---|
| E01 | Shared contracts; start here | Schema source, generator decision, valid/invalid examples for core DTOs, aligned Python/TypeScript consumers | Required identity and missing-value semantics validate; incompatible examples fail for the intended reason; schemas regenerate reproducibly |
| E02 | Runtime scaffold; after E01 decisions | Backend, client, configuration, pinned dependencies, local actor, transactional store, start/check commands | A clean checkout starts the scaffold; state survives the documented restart; no secret is required in source control |
| E03 | Deterministic two-map fixture; E01 | Synthetic source manifest, explicit custom ruleset, event/availability times, fixed IDs and expected checkpoints | Fixture and expected outputs distinguish facts from unknowns; no real team or patch claim is inferred |
| E04 | Draft rule engine; E01/E02/E03 | Legal pools, action order, transactional commit, branch and lock behavior | Supported [Fearless acceptance cases](FEARLESS_RULES.md) plus concurrency and idempotency checks; old-map bans carry forward only if the ruleset says so |
| E05 | Event reducer and replay; E01/E03 | Canonical order/corrections, as-of queries, checkpoints, session/generation handling | Relevant [Live Core checks](LIVE_CORE.md): prefix invariance, late correction, seek/reset, cross-branch isolation, replay with unknown availability |
| E06 | Plans and decision ledger; E01/E02/E05 | Plan revisions, diff, active-plan ownership, coach response and execution records | Proposed revision stays inactive until coach action; acceptance never fills execution automatically; conflicts preserve both users' intent |
| E07 | Timing and initial action templates; E05/E06 | Typed prerequisites, opening/expiry, preparation time, fallback, explicit provenance | UNKNOWN suppresses unsupported advice; changed condition closes or revokes the correct card; no fabricated probability |
| E08 | Coach interface; E01, integrate E04–E07 | Series/draft/replay/plan views and tablet states | Selected J01–J06 journey uses real contract results; loading, unknown, stale, conflict, and permission failure remain distinct |
| E09 | Complete the two-map loop; E04–E08 | Confirmed outcome, review snapshot, updated context/pool, proposed next plan, next draft | A scripted run verifies expected checkpoints, an abstention, a withdrawn recommendation, and human activation before the next plan takes effect |
| E10 | Audit first real source; can start alongside E01 | Permissioned snapshot, manifest/checksums, field mapping, coverage denominators, explicit perspective/availability | [DATA_AUDIT](DATA_AUDIT.md) contains actual measurements and unavailable fields; no source name alone is treated as an audit |
| E11 | First baseline experiment; after E10 and point-in-time features | Prespecified target/horizon, split, baseline, evaluation and coverage report | [RESEARCH_PROTOCOL](RESEARCH_PROTOCOL.md) evidence supports acceptance or rejection; no recommendation promotion follows merely from training completion |
| E12 | First JetBrains evidence unit; after owner setup | Real task, tool/build/agent context, reviewed diff, check output, human decision | [AI_WORKFLOW_LOG](../AI_WORKFLOW_LOG.md) links actual evidence; no invented time/token saving or claim based only on a configuration file |
| E13 | Decision effectiveness across the coaching workflow | Four fixtures/case records for series intent, map plan, action window and review. Each has a material decision, evidence cutoff, alternatives, applicability and expected decision consequence. | Execute [PA24–PA27](PRODUCT_SPECIFICATION.md#11-end-to-end-acceptance-scenarios) and [AG19](STRATEGIC_AGENT.md#14-acceptance). Include a valid but immaterial fact, an unsupported/expired option and a justified abstention. Apply [H06](RESEARCH_PROTOCOL.md#12-h06--decision-effectiveness-for-coaches) for claims about contribution to coach decisions. |

### Meta and Patches and whole-series planning

The four items below preserve the scope agreed on 3 December. WF-062 and WF-068 provide bounded fictional and patch evidence for these items. The v0.18 roadmap governs sequencing and the remaining professional-data checks.

1. Connect coach-authored plan assessment to two legal branches and one controlled patch dependency. Verify the affected and unaffected alternatives and the action-window consequence. Use PA28, the controlled part of PA29 and the existing decision-effectiveness gates.
2. Extend E04 and E09 through full supported BO3 and BO5 with early termination, cumulative pools and isolated hypothetical paths. Use FR19–FR24 and PA30. Include Red-side first pick and stable team carryover after side/order changes, and preserve the existing explicit Blue-first fixture.
3. Extend E10 for a bounded professional cohort and verified patch pair. Measure rights and coverage by field. Validate semantic diffs, hotfix handling, exact cutoffs and model abstention. Use PA29, PA31–PA33 and PA35. Calculate blind picks from the admitted action prefix and publish separate side and priority dimensions and classification coverage.
4. Add match-stage cohorts for late Fearless maps, then expand methods and automation when evidence supports them. Use PA34 and the current roadmap. Keep SoloQ and minimap dependent on separate source, access and coverage checks.

### Stage 1 methodology expansion (`P0–P3`, `KR-GRID-02`)

Aligned with [ADR-012](ENGINEERING_DECISIONS.md#adr-012) and roadmap v0.17, the four shared Stage 1 foundation primitives were implemented and verified across `WF-084–WF-091`:

1. **P0 — GRID hygiene boundary (`backend/rift_oracle/adapters/grid/hygiene.py`):** normalize nickname whitespace, quarantine stage test accounts (`LECTest*`), unify `!`-reversal handling and recover valid maps dropped only by unstable early identity matching, without altering `kr-grid-01-v1` immutable receipts.
2. **P1 — Point-in-time GRID-only role inference (`backend/rift_oracle/adapters/grid/roles.py`):** completed-map role labeler (`neutralMinion`, early `World Atlas`, `minion` CS / `visionScore`, `0–9 min` median `y - x` + prior-map majority vote), strictly prior (`+24 h`) `P(role | player_id, champion)` tables and exact `5!` flex resolution with explicit entropy.
3. **P2 — 2-second spatial and NPC observer proxy extractor (`backend/rift_oracle/adapters/grid/macro_extract.py`):** extract 2-second `{x, y}` river/lane presence, `nonPlayerCharacters` timers (`*Drake`, `voidGrub1..3`, `riftHerald`, `riftScuttlerTop/Bot`, `baron`, `*Atakhan`), plates, gold curves, `visionScore`, `Control Ward` purchases and `-r` casts tagged `OBSERVER_SPATIAL_PROXY` (`TEAM_VISION_UNKNOWN`).
4. **P3 — `KR-GRID-02` registration and evaluation:** added `pool_basis` (`OFFICIAL_VERIFIED` vs `PATCH_POOL_MINUS_FEARLESS` + `DISABLEMENTS_UNVERIFIED`) and `evidence_basis` to shared contracts, executed `EXPLORATORY_DEV` + single-shot `FRESH_HOLDOUT` (`WF-088`) and `KR-GRID-03` `M01-v3` dev/diagnostic (`WF-089`).

The first slice uses existing contracts, stores and visual conventions. [Product acceptance](PRODUCT_SPECIFICATION.md#11-end-to-end-acceptance-scenarios) · [Delivery roadmap](IMPLEMENTATION_ROADMAP.md)

## Task handoff template

Write the assignment as standalone English text. Follow the [Stateless Agent Workflow](AI_WORKFLOW_AND_DRIVE_POLICY.md#11-stateless-agent-workflow).

```text
Task ID and outcome:
For coach-facing behavior, decision at stake, evidence, and expected contribution:
Owned paths:
Relevant contracts and versions:
Exact source paths or private URLs, dependencies and required revisions or hashes:
Expected behavior and failure cases:
Acceptance IDs or fixture checkpoints:
Commands to execute (only if implemented):
Evidence to retain:
Authorization boundaries, approvals required and explicit exclusions:
```

Read the relevant acceptance catalog before implementing its behavior. Keep fixture IDs and test names stable, and add a case when a new behavior is introduced. Record successful checks only after execution.

## Definition of done

A task is complete when its artifact exists, its relevant check has run successfully or a documented rejection is the intended outcome, the diff has been reviewed, and the state/log reflect the evidence. A stub response, a specification, or a screenshot alone does not establish the behavior of an integrated component.

Completion of a coach-facing task requires a case showing how the feature affects a concrete decision and a corresponding boundary case. H06 comparisons determine which decision-quality claims are supported.

Research and real-source work continue in parallel with the connected workflow. Precise model promotion thresholds are set before their corresponding evaluation after the necessary pilot/audit information is available.
