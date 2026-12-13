# Data Architecture & Governance

**Kairon Rift — Competitive Strategy Intelligence** · v0.8 · 2026-12-07

**Status:** broader design specification with a verified Stages 1–7 implementation checkpoint (`main@fd19df84`). Version v0.7 aligned data governance with [ADR-012](ENGINEERING_DECISIONS.md#adr-012) (implemented across Stages 1–5). Version **v0.8** (`WF-100`, [ADR-013](ENGINEERING_DECISIONS.md#adr-013)) adds the planned architectural contracts for the Patch Regime Reset engine (`27.01+`), Tier-1 major-league Knowledge Base (`TIER1_MAJOR_ONLY`: `LCK/LPL/LEC/LCP/LCS`, excluding `CBLOL`, Tier-2, and academy leagues), `PRO_PLAYER_SOLOQ` verified pro-account tracking, and team-scoped `.rofl` scrim metadata ingestion ([DRAFT_FORGE_AND_KNOWLEDGE_BASE.md](DRAFT_FORGE_AND_KNOWLEDGE_BASE.md)). All v0.8 / ADR-013 extensions remain planned until implemented and verified. Naming a source does not admit every capability described here.

Related documents: [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md), [DRAFT_FORGE_AND_KNOWLEDGE_BASE.md](DRAFT_FORGE_AND_KNOWLEDGE_BASE.md), [API_CONTRACTS.md](API_CONTRACTS.md), [DATA_AUDIT.md](DATA_AUDIT.md), [LIVE_CORE.md](LIVE_CORE.md), [MATHEMATICAL_CORE.md](MATHEMATICAL_CORE.md), [STRATEGIC_AGENT.md](STRATEGIC_AGENT.md), [FEARLESS_RULES.md](FEARLESS_RULES.md), [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md), [COMPETITIVE_INTEGRITY.md](COMPETITIVE_INTEGRITY.md).

## 1. Purpose and Boundaries

Rift Data Core provides a shared, verifiable foundation for the continuous strategic cycle. Opponent history, current-map state, earlier maps in the series, the coach's active plan, model results, and new observations connect through a versioned DecisionContext. PRE_MATCH, DRAFT_SIMULATION, REPLAY, permitted live/scrim modes, and review use a consistent context; moving to the next map preserves series history rather than restarting analysis from scratch.

Data Core owns provenance, identity, temporal availability, quality, and permitted information use. Live Core reconstructs state and controls the cursor; Mathematical Core computes estimates; Strategic Agent produces explainable proposals. The first implementation may use modules in one application with a shared transactional database. Logical separation does not require separate network services.

Core rule: **facts, model expectations, system proposals, coach decisions, and execution observations are stored separately**. Accepting a recommendation does not turn a prediction into a fact or prove execution. A confirmed map outcome updates series context but does not overwrite earlier predictions or create a causal label for advice usefulness.

## 2. Sources and Access Register

| Source | Known status on the document date | Next verification | Use |
|---|---|---|---|
| GRID Hackathon Dataset | Pinned external 745-archive corpus verified and integrated into local Stage 1–5 analytical stores outside Git; see GRID_ADAPTER and Stage 1–2 reports | Preserve hackathon-period scope and fresh-window admission for `KR-GRID-03` | The entrant's contest project during the permitted period, including judging; pinned terms and handling in GRID_SOURCE_ADMISSION |
| GRID Riot Open Access | Central Data and Loopfeed Series State return HTTP 200 on Keychain-provisioned credential (`WF-088`); File Download returns HTTP 403 `ACCESS_DENIED` | Verify tournament entitlement and archival access when available | Bounded catalog and delayed snapshot ingestion after admission. Use separate terms for the contest archive. |
| Official Riot Data Dragon and Patch Notes | Champion catalog, offline cache, and `16.22.1 -> 16.23.1` diff verified; `MAJOR_REGIME_RESET` (`27.01+`) classification planned (`ADR-013`) | Resolve game mode, data build, official label, hotfix, `regime_class`, and event patch separately | Versioned evidence for patch diffs, regime boundaries, and assets. Competitive activation needs separate verification. |
| Oracle's Elixir (Phase B2 MVP adapter) | Planned pluggable Tier-1 professional match source (`LCK/LPL/LEC/LCP/LCS` only; `CBLOL`/Tier-2/academy quarantined) | Audit cohort coverage, stable IDs, and enforce `NON_COMMERCIAL_RESEARCH_ONLY` tag before serving | Non-commercial/research MVP knowledge base; replaceable without schema changes before commercial deployment. |
| Leaguepedia (Cargo API, optional Phase B2/B3) | Candidate source for Tier-1 schedules, tournament patch bindings, roster transactions, and ordered drafts | Audit rate limits, CC BY-SA 3.0 attribution, and join uniqueness | Metadata and ordered-draft enrichment for Tier-1 cohorts only. |
| CommunityDragon | Community-exported versioned client assets and data. | Review source terms and confirm candidate field meaning, source build, mode, units and conflicts. | Candidate differences for validation. Verified rules and changes use admitted evidence. |
| Riot Account-V1 and Match-V5 (`PRO_PLAYER_SOLOQ`, Phase B4) | Planned expansion scoped strictly to verified SoloQ accounts of active Tier-1 pro players (`LCK/LPL/LEC/LCP/LCS`, ~250–350 players) | Require Riot Developer Portal product approval, `VERIFIED_PRO_ACCOUNT` provenance (`§14.4`), rate limits, and patch/region coverage | Strictly separated `SOLOQ_EARLY_SIGNAL` cohort (never silently pooled into `PRO_STAGE`). |
| Private Club Scrim Metadata (`.rofl` header / JSON, Phase B4) | Planned team-private ingestion of unencrypted `.rofl` JSON metadata headers / LCU / GRID scrim summaries | Enforce strict `owner_team_id` isolation, zero cross-team leakage, and local-only server parsing | Team-private Draft Forge roster comfort, synergies, and matchup history; does not establish live scrim telemetry (`SCRIM_FEED_NOT_PROVISIONED`). |
| Independent project synthetic fixtures | Two-map fixture and independent adapter test inputs implemented and checked | Expand only for newly implemented behavior; retain explicit SYNTHETIC provenance | Contract tests and demonstrations of mechanics/errors; not historical results |
| Authorized live/scrim telemetry | Full-product capability, not provisioned (`SCRIM_FEED_NOT_PROVISIONED`) | Collection/processing rights, consent, and competition-environment rules | Only explicitly admitted modes and perspectives |

Primary verification references: [contest dataset license](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/main/LICENSE.md) and [GRID Riot Open Access](https://grid.gg/riot-open-access/). Record conclusions about effective rights in [COMPETITIVE_INTEGRITY.md](COMPETITIVE_INTEGRITY.md); this document does not replace checking the accepted license.

The source register stores source_id, owner/provider, channel, terms document and checksum, review/acceptance dates, license_id, policy_id/policy_version, allowed_purposes, duration, permitted storage/export/model uses, and the reviewer responsible. UNKNOWN permission blocks that particular action. Permission to read data is not permission to publish it.

A dependent artifact retains lineage from every source and their combined-use constraints. Until a separately confirmed interpretation exists, apply all relevant constraints jointly; conversion into a table, aggregate, embedding, or model does not itself remove them. Expiry or policy revocation blocks the affected serving/export/model uses. Ending use and physical deletion are distinct requirements: delete when required by the terms or a confirmed notice, not automatically merely because the contest has ended.

### Meta and patch evidence identity

Keep provider identifiers, original patch label and values in provenance. Map official patch label, Data Dragon build, mode and hotfix/revision to canonical identities and store verified per-competition applicability separately. Combine series and games across providers only on evidence strong enough for a unique mapping. Record ambiguous or conflicting joins and their impact on coverage. Roster identity, time-bounded aliases, in-game role and resolution time are distinct facts. Source release, source observation, ingestion and coaching-availability timestamps remain distinct.

Keep the prior and current patch snapshots and the exact revision used by each comparison. A validated semantic change identifies entity, field, units, old/new values, applicable patch and mode, source and validation state. Unknown or conflicting fields keep dependent output unresolved. Never admit a new revision to an earlier replay cutoff. A raw client diff can nominate a change for validation. [Data Dragon documentation](https://developer.riotgames.com/docs/lol#data-dragon) · [Patch notes](https://www.leagueoflegends.com/en-us/news/tags/patch-notes/) · [CommunityDragon assets](https://communitydragon.org/docs/assets)

A published comparison retains its dataset and query version, league, rules, actual competitive patch, stage and per-field coverage. Track actual played maps, draft opportunities and hypothetical branches separately. Preserve the branch and context used to judge historical role visibility. Admission for ranking, export and training is tracked per source and purpose. A club's credential does not establish a commercial data license. [GRID access and commercial licensing](https://grid.gg/riot-open-access/) · [GRID API scope](https://grid.helpjuice.com/client-help/what-apis-does-an-open-access-developer-have-access-to) · [Riot developer policies](https://developer.riotgames.com/policies/general)

### Draft order and map side

Normalize stable team identity, Blue/Red map side, First/Second Pick draft priority, the first-selection entitlement and actual ordered draft actions as separate facts. Keep original provider identifiers and slot labels, confirmed sequence, provenance, ruleset version and applicability, and each fact's availability. Validate provider slot semantics against a complete known draft or scoped rule. Preserve unknown order from missing actions and any conflicts between sources. Use side or priority as separate analytical dimensions. Blind-pick classification requires the admitted prefix and role evidence at the selected pick. [First Selection rules](FEARLESS_RULES.md#first-selection-and-map-side-independence)

Under [ADR-012](ENGINEERING_DECISIONS.md#adr-012), GRID normalization applies a shared hygiene boundary (nickname whitespace normalization, quarantine of stage test accounts such as `LECTest*`, and uniform `!`-reversal reconciliation), separates `pool_basis = OFFICIAL_VERIFIED` from `PATCH_POOL_MINUS_FEARLESS` (`DISABLEMENTS_UNVERIFIED`), and distinguishes `OBSERVED_OBJECTIVE` from `OBSERVER_SPATIAL_PROXY` (2-second `{x, y}` river presence, `nonPlayerCharacters` timers and `Control Ward` purchases) while keeping `TEAM_VISION_UNKNOWN` until an admitted scrim/team feed provides verified ward coordinates and receipt times.

## 3. Data Audit — Development Entry Gate

The detailed protocol and current scoped register are in [DATA_AUDIT.md](DATA_AUDIT.md). [GRID_ADAPTER](GRID_ADAPTER.md) owns implemented acquisition/staging behavior. The broader audit must establish which promises actual data can support:

- Which series/maps are available by league, patch, time, team, and roster; which include Cloud9 and selected opponents.
- Whether pick/ban order, draft locks, player roles at selection time, and confirmed series rules are available.
- Whether items, levels, economy, objectives, positions, and warding are observed, with what completeness and time precision.
- Which fields are snapshots versus deltas; how corrections, remakes, cancellations, and repeated source sessions are reported.
- Whether perspective/visibility can be reconstructed; what is observer-only and what remains unknown.
- Whether sufficient admissible data exists for a specific target, such as the next objective; total archive size does not answer this question.

Do not fill absent fields with estimates without an explicit model or replace unknown coverage with zero. Each capability has a dependency set: required fields, transformation versions, temporal contract, and visibility contract. If dependencies fail audit, the capability remains DESCRIPTIVE_ONLY, NO_RECOMMENDATION, or unavailable according to its own contract.

## 4. Layers and Materializations

| Layer | Contents | Invariant | Typical consumer |
|---|---|---|---|
| Source landing / Raw | Permitted originals, checksums, acquisition metadata | Immutable objects; separate restricted namespace | Adapters and audit |
| Canonical | Normalized entities and append-only revisions | Stable identity, units, times, and lineage | Live Core and research queries |
| State / context | Map snapshots, series context, admitted context, checkpoints | Each snapshot belongs to one input version and one perspective | Replay and inference |
| Feature Store | Point-in-time features and computation definitions | No future events, rosters, or later source revisions | Mathematical Core |
| Research artifacts | Dataset/split manifests, model bundles, validation reports | Reproducible versions, separate labels, admission status | Research Lab and model registry |
| Decision journal | Plans, model results, recommendations, coach decisions, review | Published records are not overwritten | Agent, interface, subsequent evaluation |
| Serving / export | Permitted projections, summary API, cache | Rights and visibility filtered before delivery | Web/tablet and authorized export |

Proposed baseline stack: Python, Parquet/Zstd, DuckDB, FastAPI, React/TypeScript, and Docker. Local MVP operational transactions may use SQLite; PostgreSQL is introduced when concurrent multi-user writes and operation require it. Interactive Stage 2–4 opponent profiles and replay overviews read from precomputed local analytical tables (DuckDB/SQLite/Parquet outside Git) rather than re-streaming raw `.jsonl.zst` archives on request paths, isolating serving latency from background ingest and research workers. Hosting, disk, and memory choices follow an audit of size and workload. These are design options, not deployment facts.

Complete raw archives are not included in the public repository or sent to the browser for rendering. Analytical and operational data have different lifecycles: safely changing a plan must not rewrite match history, and removing an inadmissible source artifact must make its dependent projections unavailable.

## 5. Canonical Schema

This is the logical model. [API_CONTRACTS.md](API_CONTRACTS.md) governs wire formats, mandatory fields, and error schemas.

| Entity | Key / relationship | Contents and purpose |
|---|---|---|
| source / source_session | source_id; source_session_id | Channel, license, connection/session, source_seq rules, availability |
| series | series_id | Format, time, league/event, teams, ruleset_id, confirmed score |
| map | map_id → series_id; game_no | Patch, sides, start/end, attempt status, outcome only after admissible disclosure |
| roster_membership | player_id + team_id + interval | Role, valid_from/to, observed_at/available_at, identity source |
| draft_action | Draft branch + sequence position | Pick/ban/lock, team/side, champion_id, role_if_known, provenance and availability |
| game_event | Source namespace + stream session + event identity | Event time, source sequence, payload, revision/correction, visibility |
| state_snapshot | state_id; state_version | Reconstructed current-map state and quality; semantic snapshot_hash |
| series_context | series_context_id; series_context_version | Confirmed series history, Fearless state, opponent beliefs, plan links |
| patch / ruleset | patch_id; ruleset_id | Rule version, verified source, applicability date, verification status |
| feature | Entity + feature definition + as_of | Value, missing_reason, history_cutoff, version, lineage, visibility |
| evidence | evidence_id | Sources, snapshot/query, sample numerator/denominator, cutoff, limitations |
| plan_revision | plan_id; plan_version | Coach intent, conditions, alternatives, lifecycle, author, activation |
| model_result | result_id → admitted DecisionContext | Target, estimate/interval, support, status, evidence, model versions |
| recommendation | recommendation_id → model results/context | Proposed action, timing, lifecycle, evidence |
| coach_response | response_id → recommendation/plan revision | Human response; not an execution fact |
| execution_observation | observation_id | Confirmed execution or unknown status, evidence, time |
| review_record | review_id | What was known, expected, proposed, chosen, observed, and revised |

Source-dependent records carry source_id, license_id or sets of those IDs, allowed_purposes, available_at or explicit availability_basis, ingest_at, lineage, and schema_version. Multi-source conclusions retain the complete dependency set. Every nullable field has schema-defined absence semantics; no event does not prove that no game action occurred.

Separate model targets—total kills, team kills, kill differential, objective/resource exchange, map win, and series win—are not collapsed into one score column. Kill differential, for example, does not determine map victory or replace its label. Each target specifies units, horizon, permissible prediction time, and label-availability rule.

## 6. Identity, Versions, and Corrections

### 6.1. Stable Identity

Team/player names are display values, not join keys. Identity mapping stores source namespace, source ID, canonical ID, validity interval, evidence, and mapping-verification status. If quantitative match confidence is used, record its method and meaning separately. Quarantine ambiguous records; affected aggregates must not receive an arbitrary mapping.

Source sequence is not assumed globally monotonic. The adapter declares its sequence domain, such as source_session_id. Distinguish session restart, connection recovery, and redelivery. If the source lacks a stable session ID, the adapter constructs an observable session boundary and documents the basis without presenting it as a native identifier.

### 6.2. Append-only Corrections

A duplicate with the same identity and normalized content is idempotent. The same identity with different content requires classification as a documented correction, supersession/retraction, or conflict. Never silently overwrite before classification.

A correction links correction_id, corrected record/version, source, reason, arrival time, and new version. The event journal retains both versions. State materialization may be recomputed; an already published ModelResult remains unchanged. Review may compare the original estimate with a corrected reconstruction using explicit labels.

### 6.3. Hash and Instance Identity

state_id identifies a snapshot instance. workspace_id identifies the workspace, and branch_id identifies a stable scenario branch. replay_session_id is nullable outside replay. generation_id is an execution epoch changed by seek/reset; the branch survives that epoch change. snapshot_hash identifies the snapshot's canonical permitted content. Exclude random IDs, generation/session instance IDs, request IDs, execution time, and other volatile runtime metadata from the content hash. Workspace/branch ownership remains part of correlation and isolation, independently of semantic content equality.

Canonical content includes values, missingness types, semantic source/revision references, view_kind, availability/correction boundary, perspective, and relevant rules/transformation versions. If source_session_id determines event identity, it retains semantic meaning; exclude replay runtime-session metadata, not event provenance. The canonicalization algorithm specifies key order, ordering of order-insensitive arrays, numerical representation, and null handling. Different instances of the same reconstruction may have different state_id values and the same snapshot_hash.

The context correlation hash has a different purpose: it includes DecisionContext versions needed to admit an asynchronous result. Equal snapshot_hash alone does not permit applying a recommendation to a different plan or policy.

## 7. Time and Point-in-Time Access

**One corpus, two consumers.** The first full GRID run supplies both research examples and time-addressable plan evidence. A local evidence record identifies source revision and archive, series/session/map, physical cursor, game clock, event time, availability basis, perspective, field validity and permitted use. Link observations to a plan only through its versioned context. A later correction adds a new reference. Reading the same permitted prefix must reproduce the original evidence.

The corpus inventory, valid reconstructed maps, eligible model rows and admissible coach-visible episodes have separate denominators. Reconcile every archive with a terminal status, retain per-task exclusion reasons and keep outcome labels apart from pre-decision features. The staff service receives only destination-authorized artifacts. Raw archives, row-level extracts and training weights remain subject to source restrictions. [GRID terms and provenance](GRID_SOURCE_ADMISSION.md)

### 7.1. Clock System

| Field | Meaning | What it does not establish |
|---|---|---|
| game_ms | Time within the map | UTC or historical observation availability |
| occurred_at | Event time from verified source clocks | Immediate system receipt |
| received_at | Receipt by a specific adapter | Completed event validation |
| ingest_at | Write to a particular system layer | Pre-match availability to the coach |
| available_at | Confirmed admissible availability time for the task/perspective | Universal availability in every mode |
| as_of / history_cutoff | Decision time and admissible historical-information boundary | Permission to use the entire current database |
| cursor_game_ms | Replay cursor | Actual historical live-feed delay |

available_at can depend on task, policy, and perspective. Distinguish a general source timestamp from computed eligibility for a particular request. Unknown wall-clock availability remains unknown; replay uses the declared availability_basis and virtual disclosure order.

### 7.2. Two Views of the Past

AS_KNOWN_THEN reconstructs what was available in the specified decision context. CORRECTED_RECONSTRUCTION reconstructs a past game moment using admissible later corrections. They have separate manifests, UI labels, and caches; corrected reconstruction must not silently replace original history.

A checkpoint is usable only when more than game_ms ≤ cursor holds. Its sources, correction frontier, availability watermark, perspective, policy, and reducer versions must match the target view. Otherwise use an earlier compatible checkpoint or replay from the beginning of the admissible prefix.

### 7.3. Series History

PRE_MATCH uses only information before history_cutoff. After a map's end is confirmed, its outcome and permitted observations can enter the next BETWEEN_GAMES context. The next map is not disclosed in advance.

Materialized series_context stores available previous-map outcomes, Fearless pool state, opponent-belief version, and plan references. Updating beliefs from new observations is contextual adaptation of a frozen model, not automatic global-parameter retraining.

Research train/test splits by complete series remain intact. Within a held-out series, sequential conditioning on already finished maps may be evaluated separately; this does not permit future-map inputs or fitting parameters to test outcomes.

## 8. Perspective and Inherited Visibility

DecisionContext uses perspective = { kind: TEAM | OBSERVER, team_id: string|null } and visibility_scope. TEAM requires a specific team. TEAM_VISIBLE without team_id is insufficient to reconstruct admissible knowledge.

At field level, OBSERVED, DERIVED, ESTIMATED, UNKNOWN, CONFLICTING describe value provenance quality. TEAM_VISIBLE, OBSERVER_ONLY, UNKNOWN describe accessibility and do not replace quality.

Apply visibility **before** feature construction and inference-input delivery. A derived feature using observer-only coordinates remains dependent on that visibility scope, even if the API returns one number. Dataset/model manifests specify the permissible perspective; a model expecting hidden information does not become team-visible merely by hiding a few UI fields.

Separate caches, checkpoints, and exports by perspective, policy, and allowed purpose. Unknown visibility blocks claims about player knowledge and dependent advice. Observer replay can support coaching analysis if authorized and explicitly labeled; it does not simulate actual team information without further transformation.

## 9. Shared DecisionContext Admission

The cores consume one immutable admitted context. Correlation fields are used consistently across documents:

schema_version; workspace_id; branch_id; replay_session_id; series_id; series_context_id; series_context_version; map_id; game_no; mode; ruleset_id; patch_id; state_id; state_version; generation_id; snapshot_hash; as_of; cursor_game_ms; history_cutoff; availability_basis; perspective; visibility_scope; plan_id; plan_version; opponent_belief_version; feature_set_version; model_bundle_version; dataset_version; policy_id; policy_version.

Full typing is defined in [API_CONTRACTS.md](API_CONTRACTS.md). Context admission follows state validation, feature-availability checks, and applicable policy checks. Clients must not assemble a context from the “latest” version of each component: that could combine a new series score with an old champion pool, or a new plan with an old recommendation.

Result admission uses either the full context or an immutable context_ref containing immutable_context_id and context_hash, resolvable to the stored full context. These representations are mutually exclusive; a hash without a resolvable record is insufficient. Comparing only map_id or game time is invalid. Model caches include relevant versions, perspective, and rights to prevent reuse from another branch or admission scope.

The latest observed ingest head is separate from the frozen admitted calculation context. Results retain the original state_version/as-of; they are not relabeled as current merely because a newer snapshot exists. Typed dependencies determine invalidation. Until relevance is classified, use conservative invalidation/abstention; continuous relevant changes do not guarantee that an actionable result will be emitted. Scheduling and progress behavior follow API/Live Core.

An inter-game commit combines the confirmed map outcome, applied carryover rules, updated opponent context, and a new series_context version within the workspace/branch. One active plan belongs to each branch. A proposed plan revision remains PROPOSED until coach activation. Observations and computed plan conditions update automatically; coach intent changes through a separate command. Branch identity participates in the mutation body and body hash; it does not alter the canonical idempotency tuple (actor, operation, workspace, idempotency_key).

## 10. Ingestion and Operation

Normal ingest is automated: authorized fetch/stream/archive discovery, retries with backoff and jitter, checksums, idempotent admission, schema validation, quarantine, and metrics. A one-off archive import is a reproducible command with a manifest, not untracked manual file loading.

Unknown schema changes must not enter Canonical silently. The adapter must support the new version through a testable transformation or limit affected functions. Source failure must not cause the UI to present the last estimate as fresh.

Operational metrics include accepted/rejected events, duplicate/conflict counts, gaps, source sessions, required-field availability, watermark lag, feature freshness, materialization errors, context admission, and policy-denied requests. Metric values must not contain raw payloads, credentials, or private scrim identifiers. Investigation uses a protected reference to an admissible record.

Isolate credentials, storage volumes, and namespaces by Kairon Rift environment, source, and access mode. Supply secrets through a secret manager/environment; documentation and the AI log contain no keys, tokens, or raw private data. Backups require source permission, encryption, and restoration checks. Retention/deletion events invalidate dependent caches and materializations.

## 11. Serving, Export, and Reproducibility

The public demo uses only artifacts cleared for that form of display: permitted summaries/excerpts or independent labeled synthetic fixtures. Ability to compute an aggregate does not establish permission to publish it; record the policy decision.

Every research run contains a dataset manifest, source/license snapshot references, feature/model versions, split rules, random seed where needed, computation code, and verification results. A manifest may expose safe hashes and identifiers without publishing the dataset. A researcher's raw-data access differs from a reviewer's report access.

Plan export includes coach-selected intent, conditions, explanations, and permitted evidence summaries. A non-exportable evidence reference must not turn into a copied raw payload. Preserve SYNTHETIC/REPLAY labels, time, mode, versions, and estimate limitations.

## 12. Data Core Acceptance

All checks below are an **acceptance plan, NOT_RUN**.

| ID | Scenario | Expected result |
|---|---|---|
| DA01 | Repeat an authorized import | Same canonical records; aggregates not doubled |
| DA02 | Same source ID in two confirmed sessions | No erroneous deduplication across sessions |
| DA03 | Late correction | New reconstruction version; previous predictions retained |
| DA04 | Prefix invariance for history/current-map features | Suffix does not affect as-of values |
| DA05 | Unknown/null versus measured 0 | Distinct values/quality and explainable missing_reason |
| DA06 | TEAM and OBSERVER from one archive | Separate admissible features/checkpoints/caches |
| DA07 | Derived feature depends on restricted field | Dependency policy and visibility retained |
| DA08 | Inter-game outcome confirmation | New atomic series_context; future map not disclosed |
| DA09 | PROPOSED plan without coach activation | Previous ACTIVE plan remains effective |
| DA10 | Same content in a new replay generation | New instance ID; identical semantic hash |
| DA11 | policy_version change / permission expiry | Prohibited serving/export uses do not use old cache |
| DA12 | Ambiguous identity mapping / schema drift | Quarantine and dependent conclusions blocked |
| DA13 | Research manifest | Splits and computations reproducible without mixing labels/features |
| DA14 | Public-report export | Only permitted projection, preserving labels and provenance |

## 13. Open Decisions and Implementation Order

For real-source integration, first perform rights/source registration and the Data Audit, then select a verified historical series. Independently created synthetic contract fixtures, schemas, and the shared mechanism may start in parallel without waiting for historical-data readiness. Implement Canonical, event/context journals, point-in-time projections, and subsequently model features under their applicable data gates.

Open: actual source coverage; source-session/revision rules; receipt-time and visibility availability; number/order canonicalization; archive size; checkpoint-compaction policy; multi-user transactional database; permitted exports and model-artifact retention. Every decision receives a date, rationale, owner, and verification rather than an implicit default.

## 14. Strict Admission of Features, Identity, and Temporal Facts

This section refines materialization/serving boundaries. Requirements are not yet implemented; proposed checks are in DATA_AUDIT. Admissible source metadata and valid JSON alone do not prove that feature-family content is suitable for a particular prediction.

### 14.1. Recursive Feature-Family Schemas

Register a versioned schema for every feature family: permitted keys, nested objects, array elements, types, units, missingness, and semantic roles. Validation traverses the entire structure to its leaves. Do not admit an undeclared object under an allowed scalar-field name or pass unknown keys to the model through unrestricted metadata/extra payloads.

The original record may remain in an authorized Raw/quarantine scope for investigation. This does not automatically make undeclared parts inference inputs. The feature builder emits only the declared schema projection; the model-use gate rechecks the feature manifest.

Leakage restrictions depend on **entity, target event, temporal horizon, and availability**, not merely a field-name denylist. The outcome of a target map not yet disclosed is forbidden anywhere in the input structure. Historical win frequency or kills from already completed admissible maps can nevertheless be lawful pre-match features even if the source table uses the word outcome.

Semantic admission records:

| Condition | Check |
|---|---|
| Value subject | Which map, series, team, or permitted aggregate the fact describes |
| Temporal support | Events and intervals used in computation |
| Availability | All dependencies admitted at history_cutoff/current-map boundary |
| Field role | Inference feature, observation, label, or operational metadata |
| Target relation | Value does not disclose an unknown target or its future components |
| Provenance | Computation version and complete dependency lineage known |

The label dataset remains a separate evaluation input. Do not join it wholesale into an inference row in the hope that the model “will ignore the extra columns.”

### 14.2. Observation and Final-Outcome Chronology

Temporal validation compares normalized instants in compatible clock domains. A final outcome cannot be available before it actually occurred when both boundaries are reliably established. For example, a completed-map record whose confirmed end time follows its receipt requires CONFLICT, correction, or timestamp-semantic review; it does not pass merely because both values precede current as_of.

If only a calendar date is known, retain its precision, timezone/unknown status, and admissible interval. Do not insert midnight as a measured game_end_time. Assert a contradiction only when the intervals are incompatible; otherwise record insufficient precision. A historical fact may support later descriptive analysis through a confirmed final-status observation, but not a claim of exact availability at an earlier boundary.

Current warehouse observed_at does not replace each field's time and revision. Outcome correction receives a new knowledge time. The original value remains available only in the corresponding AS_KNOWN_THEN view.

### 14.3. UTC Cutoff and Two Kinds of History

Normalize every timezone-aware timestamp to a UTC instant **before** comparison, calendar-date extraction, materialization, and temporal-cache-key construction. Different textual offsets representing the same instant must yield identical eligible sets. The original source representation may remain as provenance but cannot change selection results.

A calendar embargo is permitted as an explicitly selected research-split rule for coarse temporal annotations. It is not a universal prohibition on using the previous map of the same series. BETWEEN_GAMES relies on the confirmed end/disclosure of that map and the current series cutoff. Global training on complete held-out series remains distinct from permitted conditioning on already known maps within a series.

### 14.4. Provider-Scoped Identity and Ambiguous Aliases

Primary source identity uses provider namespace, entity type, and stable source ID; add namespace version or stream/session domain when necessary. Equal numeric IDs at different providers do not identify one entity.

Normalizing case, whitespace, punctuation, and commercial suffixes helps find candidates. It does not create a canonical ID. Even a single alias match remains a candidate until a confirmed crosswalk exists; multiple matches receive explicit ambiguous status. Preserve original variants and mapping evidence rather than merging different teams for reporting convenience.

A display-name change need not change identity; a roster change need not change the team ID. Alias validity time, mapping publication time, and system-observation time are different. A crosswalk discovered later does not automatically become known in earlier replay.

### 14.5. Membership and Role Assignment Are Distinct Objects

A membership fingerprint answers “are the same players present?” A role-aware assignment answers “are the same players performing the same roles?” Player/champion/role analysis needs both. Role swaps can preserve the membership fingerprint while changing the assignment fingerprint.

Build fingerprints from canonically serialized typed structures, such as a sorted array of provider-scoped player identities and a separate array of role → player mappings. Do not concatenate arbitrary IDs using a delimiter: that character may occur within a valid ID. Algorithm, namespace, and schema version are part of the fingerprint definition.

An unknown role remains UNKNOWN; five participants do not prove role assignment or the next map's starting roster. Store map-specific participation, team registration, and pre-decision lineup confirmation separately. Dated membership does not replace game-participation evidence.

### 14.6. Missingness and Continuous-History Boundaries

At minimum distinguish not observed, unsupported source field, prohibited perspective/policy, stale, conflicting, and inapplicable. Do not use measured 0 for these states. An empty array must also have defined semantics: confirmed empty or unavailable data.

A full snapshot after a gap can restore current state but does not automatically restore the missing event sequence. Current items and score, for example, do not establish purchase times, exact fight order, or movement during the missing interval. Materialization retains the continuity boundary and the scope of restored fields.

Every model/card declares its dependency set: values, time, perspective, and required history continuity. An unavailable family blocks related conclusions; independently verified facts and interface actions remain operational. A model specifically trained to handle particular missingness may use it only under its own verified contract, without inventing replacement facts.

### v0.2 Changes

Expanded shared series-context lifetime, entity schema, and separation of facts/decisions; added stream sessions, correction-aware time, two historical views, semantic hashing, derived visibility, context admission, and DA01–DA14. Retained proposed layers/technologies, separate Data Audit, provenance, and source-use constraints. This revision declares no new integration or measurement result implemented.

### v0.3 Changes

Refined recursive feature-family schemas, semantic target-leakage control, final-outcome/availability chronology, UTC cutoff normalization, provider-scoped identity, alias ambiguity, structured membership/role hashes, and separate dependency admission during gaps. These are independent design requirements; implementation and verification in Kairon Rift remain unperformed.

### v0.4 Clarifications

Added mandatory workspace/branch context scope and nullable replay-session identity, separated execution generations from stable branches, and aligned data admission with frozen calculation snapshots, typed invalidation, and one active plan per branch. These accepted design decisions are not evidence of implementation.
