# Engineering Decisions

**Kairon Rift** · v0.9 · 2026-12-07

These decisions resolve the owner-approved readiness recommendations. The first synthetic implementation follows them where noted below; broader capabilities retain their design status. Executed checks are recorded in [FIRST_SLICE_VERIFICATION](FIRST_SLICE_VERIFICATION.md). Acceptance of a design alone does not establish code, tests, or performance.

## ADR-001 — Repository baseline and context loading

**Status:** accepted design.

Maintain the development baseline in this English repository. Keep AGENTS.md as a short map and PROJECT_STATE.md as the current handoff. Detailed behavior stays in the owning specification. Agent-specific entry files point to AGENTS.md instead of duplicating the full policy. Earlier planning copies remain historical reference material; reconcile substantive changes into the repository before implementation.

The repository stays private during preparation. The competition's public-source and license requirements are release gates, not authorization to change visibility now. No project-wide license choice is implied by the license notices attached to a third-party skill.

**Consequences:** agents can retrieve only relevant sections, version changes are reviewable, and a small handoff does not replace the underlying contracts. Actual context or cost savings require measurements.

## ADR-002 — Initial implementation profile

**Status:** implemented for the local first slice; analytical storage and asynchronous work remain planned.

Use a modular Python backend with FastAPI and a React/TypeScript web client. PostgreSQL stores authoritative transactional workspace, draft, plan, and decision metadata. Parquet/DuckDB analytical datasets and asynchronous job metadata remain planned. Keep logical domains separate within one backend deployment initially. The implemented runtime pins Python 3.12.14 and Node.js 24.22.3; exact dependencies are in pyproject.toml, uv.lock and the package manifests/locks.

Start with an explicit local single-user actor and a loopback-only development configuration. A network-exposed or shared deployment requires real identity, authorization, tenant/workspace isolation, and secret configuration. Persist accepted plan and draft transitions atomically. Process-local caches cannot be the sole source of committed state. Define job recovery behavior before adding asynchronous inference.

Maintain a versioned, machine-readable shared schema source. ADR-008 records the implemented generator/toolchain; do not maintain independent handwritten contracts that can drift.

**Consequences:** one operational starting point supports transactions and a tablet web client. The first workflow needs neither microservices nor a cloud provider. Runtime behavior has been checked in the recorded development environment; production performance has not been measured.

## ADR-003 — Stable branches and execution epochs

**Status:** accepted design; [API_CONTRACTS](API_CONTRACTS.md) owns the detailed envelope.

DecisionContext includes workspace_id, stable branch_id, and nullable replay_session_id alongside execution generation and content versions. A branch represents a scenario lineage. A replay session represents one execution context; generation_id changes on seek/reset and other documented epoch changes. A branch is not recreated for every cursor movement.

Active-plan ownership is per workspace and branch. Writes and asynchronous work retain the appropriate branch and context identity. Cache reuse and concurrency rules must explicitly account for those boundaries. Keep logical content fingerprints distinct from execution identity; identical canonical content can have the same content hash in different sessions without making their permissions or jobs interchangeable.

**Required evidence:** the first slice checks stable branch identity across rewind, changed execution generations, immutable historical contexts, deterministic semantic hashes, and workspace isolation. Branch forks and independent active plans across branches remain unimplemented; their checks remain planned.

## ADR-004 — Observed state and admitted calculations

**Status:** accepted design.

Separate the latest observed ingest head from the frozen context admitted for a calculation. A result must match its request and preserve the original state version, as-of time, visibility, and evidence. Never label an older calculation as a new state.

Typed dependencies determine whether a new event changes a decision's basis. Invalidate or cancel work on relevant changes; coalesce pending triggers and bound the queue. Until a dependency is classified, use conservative invalidation or abstention. At publication, verify permissions, freshness, prerequisites, and continuing applicability. Strict context matching is not replaced with a blanket permission to serve stale advice.

Under continuously decision-changing events, explicit abstention can be correct. Progress means bounded, observable job handling and a clear user state; it does not promise that every long calculation will produce a recommendation.

**Required evidence:** continuous ingest with both relevant and irrelevant changes, a slow job, cancellation, result expiry, and bounded pending work. No runtime measurements exist yet.

## ADR-005 — State-changing commands and jobs

**Status:** accepted design.

Validation is read-only. A pick/ban commit must atomically verify expected versions, apply the legal action, append its history, and return the resulting context. Define repeat-delivery behavior, idempotency scope, request-content mismatch, and conflict responses in the API. Preserve the existing rule that the idempotency key scope excludes the request hash; compare the hash to detect conflicting reuse.

Branch and draft-lock commands have explicit preconditions. Job status and cancellation are explicit API operations. Cancellation is cooperative and idempotent; a cancel request does not prove a job stopped before a completed result was committed. Status transitions and result publication must agree.

**Required evidence:** concurrent picks, repeated request, same key with different content, cancellation/completion race, and branch ownership. See the endpoint contracts for exact paths and payloads.

## ADR-006 — Recommendation provenance and model-free operation

**Status:** accepted design.

Use `Recommendation.candidate_actions[i].action_basis` with explicit provenance: PLAN_DERIVED, DETERMINISTIC_RULE, or MODEL_DERIVED. A plan-derived action may describe a condition of an active coach plan. A deterministic rule can establish legal or directly observable conditions. These paths still require current evidence, known prerequisites, timing, permission, and a valid active context.

They do not establish strategic optimality, causal benefit, or a numeric win-rate lift. Model-derived ranking or prediction must pass the corresponding validation and support gate. An external language model can explain admitted structured results; it cannot manufacture missing evidence or raise their status.

**Required evidence:** the same candidate with missing prerequisites, an inactive plan, changed context, and different provenance; unsupported probabilities must be rejected.

## ADR-007 — JetBrains and concise agent communication

**Status:** selected workflow; real product use still needs evidence.

Follow [JETBRAINS_WORKFLOW](JETBRAINS_WORKFLOW.md). Use PyCharm as the proposed primary Python workspace, checking entitlement to its required web features after the organizer codes arrive. Use Air and a supported coding agent for bounded tasks and review when available. Tool installation, authentication, and actual IDE work must be recorded separately.

Caveman is used as a concise-response skill. Its rules explicitly preserve code and persisted artifacts. Repository text remains complete, grammatical English. The skill-only setup does not imply proxy compression, model routing, or a measured reduction in project cost. Keep upstream license notices and source revision in [THIRD_PARTY_NOTICES](../THIRD_PARTY_NOTICES.md).

## ADR-008 — Executable contract authority

**Status:** implemented and checked.

Core Pydantic models in `contracts/python/rift_contracts/models.py` own field/type validation. `backend/rift_oracle/http_models.py` reuses those types and defines transport DTOs for the implemented API. Python emits JSON Schema through `scripts/generate_contracts.py`; pinned `json-schema-to-typescript` 16.0.0 produces the shared TypeScript definitions. Both generation stages have drift checks. The frontend imports generated transport types rather than maintaining a second handwritten API shape.

`context_missing_reasons` belongs inside DecisionContext so a retained context carries its own null semantics. This resolves the earlier prose example that put the reasons beside context in a request. Recursive extra-field rejection, strict integer handling, finite probabilities, UTC timestamps, and consistent null/reason pairs are enforced. Schema validity does not establish source permission, trusted admission, model quality, or official rule correctness.

**Compatibility:** the repository had no released runtime clients before this milestone. The corrected example and generated consumers land together; no external migration is claimed. [CONTRACT_TOOLCHAIN](CONTRACT_TOOLCHAIN.md) owns generator commands and fixtures.

## ADR-009 — Local persistence and reproducible synthetic execution

**Status:** implemented and checked in the Linux development environment.

Use real PostgreSQL for the first slice, including tests. The default helper uses the PostgreSQL 16.2 binaries bundled in `pgserver` 0.1.4, creates an isolated loopback TCP instance with generated SCRAM credentials, and retains development data under the ignored `.local` directory. An explicit `RIFT_DATABASE_URL` can select an independently managed database. Unix sockets are disabled because the observed execution environment rejects them. No in-memory or SQLite substitute represents committed workflow state.

The store uses transactional JSONB workspace snapshots with retained immutable contexts, plan revisions, and append-only command/decision records. An idempotency lock precedes the workspace row lock. A repeated command returns its original committed response; reusing its key with different content fails. An expected-version conflict cannot partially commit a draft action or activation. This compact storage profile proves atomic behavior; a broader query model and database migrations remain later work.

The fixture has a retained checksum and explicit disclosure checkpoints. The semantic snapshot hash covers the admitted event prefix, normalized provenance/visibility/availability, permitted state and semantic versions. It excludes workspace/series/map instance IDs and unrevealed future events. Full context hashes retain instance identity. Rewind increments the execution generation, filters the current recommendation projection, and preserves old evidence in the audit store. Review counts describe the current generation; an earlier rehearsal response cannot become a current-pass action or execution.

**Boundaries:** one local actor, one branch per workspace, fixed synthetic event vocabulary and custom ruleset. Arbitrary source corrections, forks, official tournament rules, shared deployment, async jobs, and model validation are not established by this decision.

## ADR-010 — Pinned external source acquisition and immutable staging

**Status:** implemented for the first bounded GRID source audit; canonical gameplay admission remains open.

Keep the licensed source outside the project. A committed [sample manifest](../data_sources/grid_starter_sample_v1.json) identifies the official repository, immutable commit, exact paths, byte sizes, Git blob SHA-1 values and SHA-256 values. Acquisition constructs only pinned official HTTPS URLs, verifies content before atomic placement, preserves the license, rejects conflicting local files and records verification outside Git. The repository contains original code, independently fictional test inputs, source references and reviewed non-reconstructive summaries. [GRID_SOURCE_ADMISSION](GRID_SOURCE_ADMISSION.md) owns the current use and period boundary.

Use `zstandard==0.25.0` for bounded decompression. Validate complete frames as well as decoding: a stream reader alone can accept a truncated frame prefix. Enforce compressed, expanded, per-record and window limits; reject duplicate JSON keys, invalid UTF-8 and non-finite numbers. Retain immutable staged records with source path, source commit label, line ordinal, raw-record hash and current import timestamp. Import time is not historical receipt time. Acquisition establishes the bytes-to-pin binding; a reader called independently records a supplied pin without authenticating it.

The staging envelope preserves source types and missingness. It does not force feed-level or negative-clock events into the existing synthetic `CanonicalEvent`, which requires a map and nonnegative game time. Full and partial states, feed resets and explicit reversals must be reconciled under a later source-specific mapping. Preserve the current application contract until that mapping has evidence; no synthetic time, map, visibility or availability is invented to make a record fit.

The structural profiler counts eligible object occurrences and emits complete-versus-prefix status separately from gameplay admission. Its full diagnostic report stays external: provider-defined keys are not automatically safe to publish. Review an explicit aggregate projection for documentation and agent context. Reports use atomic replacement to avoid damaging a source inode through an external hardlink. Final-state metadata supports retrospective discovery, not point-in-time lineup or feature knowledge.

**Evidence:** [GRID_ADAPTER](GRID_ADAPTER.md), the [scoped real-source audit](audits/GRID_LOL_AUDIT_2026_11_30.md), adapter tests, and the recorded acquisition/hash/reproducibility checks. None establishes a connected live feed, historical TEAM perspective, model quality or coaching benefit.

## ADR-011

**Browser delivery and private team hosting · accepted direction, 5 December 2026.** React/TypeScript serves Windows, macOS and Linux staff browsers. One FastAPI application owns commands and inference. PostgreSQL owns committed workspace state. The first full-corpus experiment runs on the owner's Mac. A club server or an authorized private hosting environment can serve the team independently of that Mac. A coach device needs a supported browser and access to the host.

Bulk ingest, fitting and validation run outside interactive request handling. The online path uses precomputed opponent profiles, versioned admitted models and incremental evaluation of affected plan conditions. Before sharing a workspace, the server authenticates each user, authorizes team/workspace/role and filters data for the admitted perspective. Existing version checks and idempotent mutations protect concurrent edits and retries. Hosting and browser compatibility require measured acceptance under PA36 and PA39. The present loopback actor supports local development.

## ADR-012

**GRID telemetry expansion, point-in-time role inference, observer spatial proxies and two-tier legal pool basis · accepted design direction, 5 December 2026.** Stage 1 (`KR-GRID-01` v1) established full-corpus streaming, reload parity and prefix replay while showing that useful telemetry already present in the pinned GRID archives was left unextracted and that a single-tier M02 pool gate blocked all empirical draft-range evaluation. Rather than duplicating ad-hoc extractors across Stages 2–7, Kairon Rift standardizes four shared foundation primitives:

1. **GRID hygiene boundary (`backend/rift_oracle/adapters/grid/hygiene.py`, planned):** trim trailing whitespace in player nicknames, quarantine stage test accounts (for example `LECTest*`), handle `!`-prefixed reversal events (`series-!started-game`, `team-!picked-character`, `player-!purchased-item`) uniformly, and preserve stable team/player identity across pre-draft and in-game records.
2. **Point-in-time GRID-only role inference (`backend/rift_oracle/adapters/grid/roles.py`, planned):** infer completed-map roles strictly from observed GRID telemetry (`neutralMinion` kills for Jungle; early `World Atlas` purchase, low `minion` CS and `visionScore` for Support; early `0–9 min` median `y - x` coordinate plus strictly prior-map player-ID majority vote for Top/Mid/Bot). Construct pre-draft `P(role | player_id, champion)` priors exclusively from completed earlier maps after the disclosure embargo (`+24 h`), and resolve draft flex assignments via exact `5!` matching while exposing explicit flex entropy and `unassigned_mass`. Completed-map roles never leak backward into that map's pick-time features.
3. **Observer spatial and NPC proxy separation (`backend/rift_oracle/adapters/grid/macro_extract.py`, planned):** extract 2-second `player.position` (`{x, y}`), `nonPlayerCharacters` (`*Drake`, `voidGrub1..3`, `riftHerald`, `riftScuttlerTop/Bot`, `baron`, `*Atakhan` `alive`/`respawnClock`/`position`), `slayVoidGrub`, `slayRiftScuttlerTop/Bot`, turret plates, early gold curves, `visionScore`, `Control Ward` purchases and ultimate (`-r`) cast timestamps. Separate `OBSERVED_OBJECTIVE` from `OBSERVER_SPATIAL_PROXY` (river proximity and pre-objective ward purchases) and retain `TEAM_VISION_UNKNOWN`, because GRID observer feeds provide neither ward-placement coordinates nor `TEAM` visibility. Interactive views downsample positional timelines to 10 s for overview and load 2 s frames on demand around active windows.
4. **Two-tier legal pool basis (`pool_basis`, planned contract field):** keep `OFFICIAL_VERIFIED` strictly gated on dated tournament rules and official disablement lists, while adding `PATCH_POOL_MINUS_FEARLESS` (pinned Riot Data Dragon patch roster minus Fearless carryover and current-map picks/bans) with mandatory `DISABLEMENTS_UNVERIFIED` provenance so M02, Blind Pick % and M05 Fearless planning can be validated honestly without claiming official tournament legality.

**Status:** accepted design direction; implementation, contract regeneration and `KR-GRID-02` verification remain open. Local probes across 10 pinned archives verified field presence and cadence; full-corpus coverage, role accuracy and predictive gain require executed validation under [RESEARCH_PROTOCOL](RESEARCH_PROTOCOL.md#54-kr-grid-02-holdout-integrity-role-inference-and-spatial-proxy-checks).

## ADR-013

**Draft Forge (Phase 0), Tier-1 Knowledge Base, Patch Regime Reset (`27.01+`), Pro-Player SoloQ & Playbook Spaces · accepted design direction (`WF-100`, 2026-12-07) — NOT YET IMPLEMENTED.** Detailed schema, mathematical shrinkage rules, licensing boundaries, and acceptance criteria (`PA40–PA44`) live in [DRAFT_FORGE_AND_KNOWLEDGE_BASE.md](DRAFT_FORGE_AND_KNOWLEDGE_BASE.md).

Following completion and independent audit remediation of Stages 1–7 (`main@fd19df84`), the owner authorized a two-phase expansion program ([roadmap v0.18](IMPLEMENTATION_ROADMAP.md#post-stage-7-delivery-program-v018--phase-a-gap-closure--phase-b-draft-forge)): **Phase A** closes core specification gaps (`P09` Research Lab, `P10` Export, workspace navigation refactor, `M02_L2_cond` `G4`/`G6`, optional LLM `LanguageRephraser`, Patch Regime Reset engine) and Stage 8 competition readiness; **Phase B** adds the Phase 0 blueprint-formation workbench. Five architectural decisions are fixed upfront:

1. **Patch Regime Reset Engine (`27.01+`) & Coach `from_patch` Horizon:** Classify admitted patches into `MINOR_BALANCE`, `MID_SEASON_SHIFT`, and `MAJOR_REGIME_RESET` (such as Season 2027 Patch `27.01`, expected ~2027-01-06/07). On a `MAJOR_REGIME_RESET`, `OpsRunner`/`PatchAnalyzer` automatically opens a new active regime era, flags pre-reset statistical priors and models `PRE_RESET_ARCHIVAL` / `MODEL_NOT_ADMITTED_NEW_REGIME`, excludes pre-reset data from active defaults without mutating historical `AS_KNOWN_THEN` workspaces or replays, and lets coaches explicitly select `from_patch` (emitting `CROSSES_REGIME_RESET_BOUNDARY` whenever a custom query spans a reset).
2. **Tier-1 Major League Knowledge Base (`TIER1_MAJOR_ONLY`):** Restrict professional knowledge-base advice cohorts to coach-selectable `LCK`, `LPL`, `LEC`, `LCP`, `LCS`, or `ALL_TIER1`, and explicitly exclude `CBLOL`, Tier-2, and academy/challengers leagues (`LCK CL`, `LDL`, `ERL`, `NACL`, etc.) with transparent provenance. Start Phase B2 on pluggable adapters for `Oracle's Elixir` (tagged `NON_COMMERCIAL_RESEARCH_ONLY`), Riot Data Dragon, existing GRID archives, and optional Leaguepedia (CC BY-SA 3.0) so commercial sources can replace non-commercial inputs cleanly.
3. **Pro-Player High-Elo SoloQ Signal (`PRO_PLAYER_SOLOQ`):** Track verified SoloQ accounts (`puuid`) exclusively for active Tier-1 pro players in `LCK/LPL/LEC/LCP/LCS` (~250–350 players) rather than noisy generic GM+ ladders. Keep `PRO_PLAYER_SOLOQ` strictly separated (`evidence_basis: "SOLOQ_EARLY_SIGNAL"`) from `PRO_STAGE` and `SCRIM` cohorts, enforce `VERIFIED_PRO_ACCOUNT` vs `UNVERIFIED_ALIAS` identity provenance (`DATA_ARCHITECTURE.md §14.4`), and gate automated `Match-V5` polling on approved Riot Developer Portal product credentials.
4. **Interactive Draft Forge (`P12`) & Multi-Layer Sparsity Handling:** Replace brittle 3–5 champion raw table lookups with four separated layers: (a) regularized Tier-1 pairwise synergy/matchup evidence using Empirical Bayes shrinkage with raw `n`, Wilson 95% CI, and `SPARSE_SUPPORT`, (b) deterministic Structural Composition Passport (AD/AP split, engage, range, waveclear, scaling, lane priority — valid at `n = 0` on Day 1 of `27.01`), (c) factorized `M04` ML evaluation gated strictly under `G0–G8`, and (d) explicit coach roster comfort overrides (`COACH_OVERRIDE`) plus optional private club `.rofl` header / JSON scrim metadata isolated by `owner_team_id`.
5. **Personal Accounts & Collaborative Playbook Spaces (`Auth v2`):** Layer Google OAuth 2.0 / OIDC (PKCE + JWKS) and Email authentication over existing [auth.py](../backend/rift_oracle/auth.py) `HttpOnly`/`SameSite=Lax` sessions while preserving zero-login `LOCAL_LOOPBACK`. Separate `PERSONAL` (private sandbox for individual experiments) from `TEAM` (shared `Team Playbook` and `Shared Series Workspaces` with existing `COACH`/`ANALYST`/`VIEWER` RBAC) via explicit `Publish` and `Fork` transitions.

**Required evidence:** `PA40–PA44`, clean-start verification of `LOCAL_LOOPBACK` backward compatibility, zero cross-team or `PERSONAL` blueprint leakage, automated `27.01` regime reset + `AS_KNOWN_THEN` immutability tests, and independent Junie milestone audits after Phase A and Phase B.

## Change process

Revise a decision when implementation evidence warrants it. Record the reason, affected contracts, compatibility/migration effect, and targeted check. Update PROJECT_STATE and the relevant backlog item; do not mark a proposed test as executed merely because its description changed.
