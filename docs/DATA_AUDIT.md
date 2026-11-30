# Data Audit — Protocol, Coverage & Readiness Register

**Rift Oracle — Competitive Strategy Intelligence** · v0.4 · 2026-11-30

**Current status: first bounded structural audit completed.** Run GRID-LOL-2026-11-30-01 inventories all supplied LoL metadata and completely profiles three selected feeds at a pinned source commit. Actual measurements and limits are in the [dated report](audits/GRID_LOL_AUDIT_2026_11_30.md). The remaining semantic, reconstruction, perspective and model-admission checks retain their own status; completion of this run does not close the full protocol.

Reviewing a published source's description is distinct from examining archive observations. The current run has both a [source-use record](GRID_SOURCE_ADMISSION.md) and empirical measurements. It does not establish a production model, historical TEAM information set, or final demonstration ruleset.

Related documents: [DATA_ARCHITECTURE.md](DATA_ARCHITECTURE.md), [LIVE_CORE.md](LIVE_CORE.md), [FEARLESS_RULES.md](FEARLESS_RULES.md), [MATHEMATICAL_CORE.md](MATHEMATICAL_CORE.md), [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md), [COMPETITIVE_INTEGRITY.md](COMPETITIVE_INTEGRITY.md), [HACKATHON_SCOPE.md](HACKATHON_SCOPE.md), [API_CONTRACTS.md](API_CONTRACTS.md).

## 1. Audit Objective

The audit establishes which parts of the shared strategic cycle actual permitted data can support: opponent profile → draft preparation → series state → timing/action context → replay/live → review → next plan.

It must provide four separate answers:

1. **Rights:** Are acquisition, storage, computation, demonstration, and the required usage period permitted?
2. **Observability:** Which facts are actually present, with what quality, time, and perspective?
3. **Suitability:** Can the specified feature or label be constructed without future information or ambiguous transformations?
4. **Task support:** Are there enough admissible independent observations to investigate a specific model or coaching scenario?

A field's presence does not establish model usefulness. A good model estimate does not establish causal effectiveness of a recommended action. Data Audit does not replace Research Protocol or competitive-use checks.

## 2. Statuses and Inference Boundaries

| Execution status | Meaning |
|---|---|
| NOT_RUN | Check not performed; conclusions and numbers absent |
| RUNNING | Check started; intermediate results are not final acceptance |
| PASS | Declared check completed and its expected invariant satisfied |
| FAIL | Verified violation with evidence and affected scope |
| BLOCKED | Check cannot proceed because of access, rights, incompleteness, or a dependency |
| NOT_APPLICABLE | Check inapplicable, with recorded rationale |

Record coverage classification separately: PRESENT, PARTIAL, ABSENT, UNDETERMINED. ABSENT means verified absence within a stated scope. UNDETERMINED and NOT_RUN must not become ABSENT or 0.

PASS applies only to the stated invariant and scope. Successfully parsing JSON does not establish correct draft reconstruction. Examining a few files must not be described as “the entire dataset verified.”

Usage readiness is separate: NOT_ASSESSED, READY_FOR_DESCRIPTIVE, READY_FOR_RESEARCH, BLOCKED. READY_FOR_RESEARCH permits a research run; admitting numerical ModelResult values into the product requires RESEARCH_PROTOCOL results.

## 3. Run Register

| Field | Current value |
|---|---|
| audit_run_id | GRID-LOL-2026-11-30-01 |
| audit_status | COMPLETE_SELECTED_SCOPE for structural reading; semantic/gameplay admission remains open |
| started_at / completed_at | 2026-11-30 session date, Europe/Kyiv; exact activity times not retained as audit evidence |
| operator / reviewer | Primary coding agent; independent reader/audit/source-boundary review by delegated agents |
| source scope | Full LoL metadata; selected complete feeds 2953533, 2885343 and 2754338 |
| source/license verification | Pinned terms and registered-participant basis in GRID_SOURCE_ADMISSION; raw files remain external |
| dataset_version | Official source commit af2355877299e99b27e247951415e6fb5a40fc82; 13-file acquisition manifest |
| tool/code version | grid-structural-audit-1.0; source modules and executed checks linked in GRID_ADAPTER and the dated report |
| compressed/uncompressed bytes | Selected feeds: 1,918,379 / 77,589,213 bytes; source-document and metadata bytes excluded from these two totals |
| series/maps/events examined | Metadata: 745 series / 1,741 game rows. Selected feeds: 8,298 envelopes / 9,243 events; eleven observed game IDs include one invalid unfinished fragment |
| selected demo series | 2953533 is a Cloud9 five-map structural candidate; final scenario/rules admission remains open |
| empirical blockers | Unknown historical receipt and TEAM visibility; partial states, reversals, restart fragment, roster anomalies and semantic objective duplication require mapping |
| readiness decision | READY_FOR_DESCRIPTIVE for scoped source inventory; product, historical feature and model admission remain blocked or unassessed as detailed below |

After execution, each result contains a run ID, source, checked scope, time, tool/version, query/check definition, measurement, conclusion, and reviewer. Changing a result creates a reasoned revision; the earlier record is not replaced.

## 4. Execution Protocol

### AUD01. Source Admission

Check account/channel-specific access and usage terms. Register source_id, license_id, policy_id/policy_version, accepted/verified date, scope, duration, and permitted research/demo/model/export uses. Verify that the audit procedure itself is permitted.

Output: an authorized technical scope or BLOCKED with a reason. Until established, do not attempt a public upload or treat a private repository as a universal exception allowing data copying.

### AUD02. Source Snapshot and Reproducibility

Record the source dataset reference/version, acquisition metadata, checksums, and object structure. If the source changes, define a snapshot boundary rather than mixing downloads from different versions under one dataset_version.

Measure compressed and decompressed sizes separately. Begin decompression with bounded streaming parsing and a resource budget; compressed-file size does not establish full memory requirements. Measurements apply to the measured snapshot.

### AUD03. Series, Map, and Attempt Inventory

Inventory series_id, map_id, game_no, league/event/stage, date, teams, patch_id, format, outcome, and status. Account for canceled/incomplete maps, remakes, and repeated feed sessions; file count is not the number of valid independent matches.

Break down coverage by team, Cloud9 and its opponents, patch, roster, and map number. Analyze later series maps together with the conditions for reaching them, not as a random sample of all games.

Output: an inventory with quality flags and coverage tables. Until series format/ruleset is confirmed, the field remains unknown; BO3/BO5 alone does not define Fearless rules.

### AUD04. Schema and Event Taxonomy

Identify actual event containers, full/partial snapshot semantics, field types, units, nullable values, nested revisions, and schema versions. Check unknown event types and schema-drift frequency.

Assign each canonical field a source path, transformation, units, valid value domain, and missing_reason. A README example does not guarantee presence in every series. Before as-of use, inspect full-state source payloads for future outcomes/fields.

### AUD05. Identity and Source Sessions

Verify stability of team/player/champion/item IDs in the available namespace and patch version. Identify name changes, player transfers, reused names, and ambiguous mappings.

Establish the source_seq domain: file, stream session, map, or another scope. Check restarts, reconnects, redelivery, identical events, and ID collisions. Separately determine how the source indicates stream-session start and end.

Output: versioned mapping and session segmentation with rationale. Unconfirmed matches remain quarantined.

### AUD06. Draft, Roles, and Fearless

Check pick/ban sequence, acting side/team, locks, swaps, reversals, and disclosure timestamps. A final champion list is not equivalent to complete draft order.

Distinguish source-assigned roles, confirmed played roles, model hypotheses, and potential flex assignments. Verify whether a role is available at selection time or only after map start/end.

Match series history to a ruleset verified for the tournament and date. Determine whether the legal pool can be reconstructed without future-map information. Assess Game 3–5 representation together with score and roster changes.

### AUD07. Game Observations

Check economy, experience, CS, levels, inventory, combat, objectives, positions, and ward events separately. For every field, establish snapshot/delta semantics, cadence, missing intervals, corrections, and ability to reconstruct current state.

Do not infer ward presence from absence of a ward event. Do not equate a purchase with current inventory without handling sales/reversals. Do not build an exact trajectory between sparse position observations without an explicit method and limitations.

Examine joint prerequisite coverage: items and positions may each exist but not simultaneously for the required time window.

### AUD08. Time Fields and Availability

Check game_ms, occurred_at, received_at, ingest_at, and their clock domains. Determine which timestamps were preserved historically, which were created during the current import, and which are missing.

Actual archive-import time is not historical event-receipt time. If only game timestamps exist, define an honest replay availability_basis; observed live latency remains NOT_MEASURED.

Check timestamp resets, pauses/resumes, map transitions, timezones, and units. Do not resolve ambiguity through “looks like seconds” scaling without a recorded rule and validation.

### AUD09. Late Events, Remakes, and Corrections

Find documentable semantics for retraction, supersession, revisions, and canceled maps. Check whether original events remain in the stream, whether outcomes change, and how correction availability is determined.

Check AS_KNOWN_THEN and CORRECTED_RECONSTRUCTION separately. If original disclosure/correction time is unknown, explicitly limit supported replay/review views.

Output: correction-frontier and safe-checkpoint rules. A normal game_ms seek alone does not reconstruct what was known then.

### AUD10. Visibility and Perspective

Determine whether the source is team-specific, observer-only, or mixed. Check for a real team visibility mask, the meaning of a missing mask, and whether a particular TEAM perspective can be constructed.

Create field-level TEAM and OBSERVER allowlists. Check derived features and model inputs through lineage; hiding raw coordinates in the UI does not make a model that used them team-visible.

Unknown visibility permits only descriptive/replay uses explicitly allowed by policy. It does not support a claim that “the player had this information.”

### AUD11. Outcome and Label Consistency

Verify map winner, series winner, score, and completion separately. Do not infer the final series result from the last present event without checking completeness.

Define label availability and observation unit for each research target. Total kills, team kills, kill differential, objective/resource exchanges, map win, and series win are distinct targets. An incomplete map must not receive a false zero outcome; record censoring/unknown status.

For future events, check leakage from final-state tables, final duration, subsequent items, and late roster mappings. Observed association with outcome is not a causal label for action usefulness.

### AUD12. Suitability by Model Task

For M01–M09 in MATHEMATICAL_CORE, map required inputs/labels to fields that actually passed audit. Determine the unit of independence, eligible series/map/snapshot counts, temporal span, and coverage by domain.

Do not select hyperparameters, minimum samples, out-of-domain boundaries, or promotion thresholds to produce an attractive readiness percentage. Their rationale and validation belong to RESEARCH_PROTOCOL. This stage can establish technical research feasibility, limit a task, or defer it.

### AUD13. Within-Series Context

Check which completed maps are available at the BETWEEN_GAMES cutoff and how roster, side, and patch/ruleset references change. Sequentially reconstruct series_context using the available past of each map.

Prevent future maps from entering pre-match statistics. With complete-series holdout, separately document permissible conditioning on earlier maps of the test series without fitting global parameters.

### AUD14. Demonstration Suitability

Select a candidate historical series only after checking rights, rules, draft coverage, and a sufficient dynamic-event segment. It must show the connected preparation, condition-change, and next-map cycle.

If coverage is insufficient, label the historical component descriptive and use independent SYNTHETIC fixtures for specific mechanics. Synthetic data must not enter historical model-quality metrics.

### AUD15. Review and Scope Approval

Independently reread lineage and disputed mappings; decide readiness per capability. The result includes limitations, excluded records/reasons, permitted projections, and the next check. Signing the protocol does not replace model validation.

## 5. Current Structural Coverage and Remaining Admission

These measurements apply only to the scope in Section 3. Player-field denominators count occurrences in full and partial game-player objects, not unique people, game seconds or coaching opportunities. The dated report gives per-file n/N and null/type details.

| Field / group | Measured scope and result | Remaining admission |
|---|---|---|
| Series/map identity and outcome | 745 indexed series; 1,741 metadata game keys; selected feeds include ten finished game keys with one last-observed winner and one invalid unstarted fragment | Outcome chronology, corrections and source-specific canonical identity |
| Game number / format / ruleset | Metadata game-number distribution measured; tournament rules not verified | Official Fearless rules and admissible prior-map history |
| Patch | Nonempty in 1,739 / 1,741 metadata game rows; 28 versions | Patch identity, applicability and complete legal champion universe |
| Roster and role as-of | 17,427 roster rows; five game keys have eleven active rows. Roles present in 3,210 / 67,310 player-object occurrences in the two 2026 samples, absent at this path in the 2025 sample | Historical availability, active lineup and confirmed versus hypothesized roles |
| Pick/ban events | 100 pick and 101 ban event objects in the three feeds | Ordered legal drafts, acting team/side, invalid-fragment exclusion and appropriate denominators |
| Draft lock/swap/correction | No semantic reconstruction run | NOT_RUN for capability admission |
| Economy / XP / CS / level | money 94,860 / 94,860; experiencePoints and unitKills each 4,330 / 94,860 player-object occurrences | Gold semantics, absolute level, CS definition and valid temporal reconstruction |
| Inventory | 7,940 / 94,860 player-object occurrences; 67 explicit purchase reversals resolve to prior purchases in the observed segment | Partial-state merge, rollback, sales/use and consistent inventory reconstruction |
| Objectives | Relevant event families observed; overlapping semantic families identified | Distinct-objective identity, event times, cadence and labels |
| Position | 92,840 / 94,860 player-object occurrences; ten present values are null | Coordinate meaning, sampling gaps, visibility and admissible trajectories |
| Ward/vision | visionScore 4,330 / 94,860 player-object occurrences | Ward locations and TEAM vision cannot be inferred from this scalar |
| Visibility / receipt / availability | No configured recognized keys found in selected scope | UNVERIFIED; a bounded name search is not a universal absence proof |
| Corrections / sessions | Four explicit feed segments; one sequence decrease; all 67 reversal references resolve inside their segment | Canonical ordering, deduplication, rollback and historical disclosure |
| Joint prerequisites | No task-window coverage computed | NOT_RUN; marginal field counts do not establish usable action windows |

Report proportions with absolute n/N and the eligible-scope definition. For sampled inspection, separately report checked_sample_n and total_inventory_n; sample coverage does not substitute for population coverage.

## 6. Quality and Time Registers

### 6.1. Incidents

| Incident ID | Category | Affected scope | Evidence / reproduction | Decision | Status |
|---|---|---|---|---|---|
| GRID-01 | Restart / invalid fragment | Series 2885343 | Two observed segments; second has six envelopes and final invalid flag | Separate segment identity; exclude from valid history only under explicit admission | Observed; reconstruction pending |
| GRID-02 | Partial state / purchase rollback | Three selected feeds | 190 full-state events out of 9,243; 67 explicit reversal links | Preserve omission and reference identity; do not infer empty inventory | Observed; reducer pending |
| GRID-03 | Lineup ambiguity | Full LoL metadata | Five game keys have eleven source-labeled active participants | Retain and investigate; do not arbitrarily trim | Observed; identity review pending |
| GRID-04 | Unknown knowledge boundary | Three selected feeds | No recognized receipt or visibility key | Keep historical receipt and TEAM perspective unverified | Product admission blocked |
| GRID-05 | Negative clock / duplicate objective families | Three selected feeds | 121 negative clock observations; coexisting tower/dragon families | Define phase mapping and semantic event reconciliation | Observed; transformations pending |

Categories: missing field, feed gap, duplicate, identity conflict, source session reset, schema drift, invalidated attempt, correction ambiguity, visibility unknown, timestamp ambiguity, incomplete outcome. Retain exclusion reasons in the dataset manifest rather than hiding them in an unlogged filter.

### 6.2. Temporal and Visibility Contract

| Check | Required record | Current status |
|---|---|---|
| Game clock | Unit, pause/reset semantics | Integer currentSeconds in 9,486 / 9,486 game-state objects; negative values retained; semantic conversion pending |
| Source clock | Timezone, precision, synchronization | occurredAt parses as UTC with three fractional digits in 8,298 / 8,298 envelopes; synchronization unverified |
| Receipt history | Actual preserved receipt times or their absence | No recognized key found; historical receipt remains UNVERIFIED |
| Correction disclosure | When the change became available | Explicit reference events observed; historical delivery/disclosure not established |
| Replay basis | Virtual disclosure method and limitations | NOT_ADMITTED; future retrospective replay needs an explicit virtual policy |
| TEAM perspective | Specific team and field allowlist | UNVERIFIED |
| OBSERVER perspective | Admissible fields and prohibited uses | Source field presence measured; capability-specific projection not admitted |
| Derived visibility | Restriction inheritance through feature lineage | NOT_RUN |
| Knowledge-aware checkpoint | Compatible cursor and correction/availability frontier | NOT_RUN |

## 7. Capability Readiness

| Capability | Minimum evidence for a readiness decision | Current result |
|---|---|---|
| Source inventory and structural discovery | Pinned files, complete checked scope, explicit denominators | READY_FOR_DESCRIPTIVE for this run |
| Opponent pick/ban tendencies | Draft order/context, teams, cutoff, admissible denominators | BLOCKED pending source reconstruction and draft admission |
| Fearless legal pool | Confirmed ruleset and history of admissibly used picks | BLOCKED pending ruleset and legal champion universe |
| Draft candidate comparison | Legal-action support, champion/roster/patch features, testable baselines | BLOCKED pending legal/context mapping |
| Inter-game adaptation | Confirmed previous maps and series_context transition | BLOCKED for real-source use pending outcome/disclosure mapping |
| Descriptive macro pattern | Observed events/context and verified time/visibility | BLOCKED for product use pending temporal/semantic reconstruction |
| Timing condition tracking | Joint prerequisite coverage and clock mode | BLOCKED pending joint prerequisites and knowledge policy |
| Event probability | Admissible features, label/censoring contract, sufficient research sample | NOT_ASSESSED |
| Map/series win estimate | Independent splits, team/context baseline, suitable labels | NOT_ASSESSED |
| Historical decision review | Original published predictions or honestly labeled retrospective replay | NOT_ASSESSED |
| Authorized live/scrim | Separate admission, actual feed, measured observability | NOT_ASSESSED |
| Public demo/export | Confirmed rights for every artifact and projection | NOT_ASSESSED |

There is no global “dataset ready” status. One capability may be READY_FOR_DESCRIPTIVE while another is BLOCKED. A public model-quality number requires separate validation and a stated applicability domain.

## 8. Reproducibility Checks

These checks govern full data/replay behavior. The current structural reader tests do not close canonical reducer, feature or perspective cases. AU12 may be closed only for the stated inventory/report scope when the repeated real runs match; the dated report and summary own that evidence.

| ID | Synthetic/permitted input | Expected result | Execution |
|---|---|---|---|
| AU01 | Full archive and its admissible prefix | Identical early states/features | NOT_RUN |
| AU02 | One event delivered twice | No doubled statistics | NOT_RUN |
| AU03 | source_seq restarts in a new stream session | Correct identity/order separation | NOT_RUN |
| AU04 | Late correction to a game event | Separate AS_KNOWN_THEN and corrected views | NOT_RUN |
| AU05 | Observer-only field affects a derived feature | TEAM projection does not acquire derived access | NOT_RUN |
| AU06 | Purchase, purchase reversal, repeated snapshot | Consistent final inventory without double counting | NOT_RUN |
| AU07 | Remake/cancellation with retained events | Outcome and Fearless history follow ruleset/provenance | NOT_RUN |
| AU08 | Map outcome disclosed only at completion | Early features contain no label | NOT_RUN |
| AU09 | Transition to next map | Only completed admissible series history | NOT_RUN |
| AU10 | Role known only after lock/start | Early draft preserves unknown/flex state | NOT_RUN |
| AU11 | Policy/model/plan version changes | New context; old result not treated as current | NOT_RUN |
| AU12 | Repeat run with one manifest | Reproducible inventory/coverage/check results | PASS for GRID-LOL-2026-11-30-01 structural scope: two complete runs produced byte-identical reports; no canonical-state claim |

## 9. Final Report Format

Complete the final report after executing the protocol:

- Snapshot and checked volume: source, period, series/maps/events, rights.
- Coverage: n/N by field and joint prerequisites, breakdowns, exclusions.
- Temporal suitability: what is available as-of and what is possible only retrospectively.
- Perspective: observer/team capabilities and unknown areas.
- Confirmed defects: reproduction, affected models/capabilities, resolution.
- Permitted demonstration scenario: series/segment, ruleset, labels, limitations.
- Readiness per capability and next verifiable step.
- Reviewer, date, unresolved decisions, and re-audit conditions.

Re-audit is required for a new source/snapshot, schema, policy, ruleset, material adapter change, or new model target. Structural checks may reuse earlier results only when version compatibility is confirmed.

## 10. Current Findings and Open Decisions

The first source snapshot, acquisition manifest, metadata inventory and three-file structural profile now exist. The dated report records measured field presence, restart/reversal cases, negative clocks, roster incidents and source-use limits. A Cloud9 five-map file is a candidate for the next retrospective reconstruction.

Next, define and verify provider/feed/game identity, full/partial state reduction, explicit reversals, phase-aware clocks and outcome disclosure. Confirm rules and legal champions for the selected draft. Historical receipt and TEAM visibility remain unverified; no research split, trained model, numeric forecast or final demonstration admission has been established.

## 11. Additional Semantic and Temporal Contracts

This section extends AUD04–AUD13. Its semantic and temporal scenarios remain **NOT_RUN** unless separately recorded. The completed structural inventory does not establish these future implementation behaviors. A described scenario is not evidence of execution.

### 11.1. Recursive Schema and Target Relation

For each feature family, inspect not just metadata presence but complete nested object/array contents. The schema must constrain keys, types, units, and semantic roles at every level. Arbitrary extras must not reach the model or the agent's text context.

Determine the subject and target relation of potentially sensitive fields. A historical aggregate over completed, available maps is not rejected solely because it is named outcome. The undisclosed outcome of the current target map is rejected regardless of nesting depth or field name when lineage reveals its meaning.

Output: family/schema version, permitted projection, prohibited dependencies, and rationale. A record retained for source audit need not be admitted to inference.

### 11.2. Chronology and Time Precision

Check compatibility of event/final-status time, receipt, availability, and cutoff. received_at ≤ as_of alone is insufficient: data about a future event can have an erroneously early receipt timestamp.

Normalize complete timestamps to UTC instants before comparison and date extraction. Preserve calendar-only values with precision and timezone/unknown status; do not silently expand them into measured midnight timestamps. Disjoint temporal intervals produce conflict; partially specified intervals impose precision limitations.

For outcomes, separately record when the system first observed confirmed final status. Unknown exact game_end_time restricts corresponding early queries; it does not automatically prohibit later descriptive analysis that does not require that precision.

### 11.3. Historical Embargo and the Previous Map

Check global research splits and within-series availability separately. A day-level embargo can be part of research design but must not silently remove an already disclosed previous map from BETWEEN_GAMES. Its admission depends on confirmed final status, knowledge cutoff, and immutable series context.

### 11.4. Identity, Aliases, and Roster Fingerprints

Check equal IDs across providers, matching normalized names, and alias collisions. Source identity includes namespace and entity type. Display-name cleanup generates search candidates, not a proven crosswalk.

Check two fingerprints: participant membership and role-aware assignment. Serialization must remain unambiguous if a valid ID contains a delimiter, whitespace, Unicode, or looks numeric. Retain schema/namespace versions. Do not fill unknown roles merely to obtain a complete hash.

Treat dated registration, participation in a specific map, and a future starting lineup as distinct evidence types. The latest record in the current archive does not automatically become the roster state at an earlier cutoff.

### 11.5. Gaps, Resync, and Dependency Coverage

After resync, separately measure state-field and event-history restoration. A new snapshot does not close an event-order gap unless the missing events were actually received and verified.

Capability coverage includes required dependencies and window continuity. Current score may be known while the exact time of the last objective exchange is unknown. Refusal applies to the dependent conclusion. An independently confirmed card or validator must not automatically be disabled by another incomplete family.

### 11.6. Additional Scenarios

| ID | Design input | Expected result | Execution |
|---|---|---|---|
| AU13 | Undisclosed target outcome hidden in nested feature-family structure | Not admitted to inference; nesting depth does not bypass validation | NOT_RUN |
| AU14 | Permitted historical outcome aggregate from completed maps with known lineage/cutoff | Admitted under its own schema; the name outcome alone is not a prohibition | NOT_RUN |
| AU15 | One cutoff instant represented in UTC and an offset timezone | Identical eligible set after normalization | NOT_RUN |
| AU16 | Final-result observation reliably precedes event completion | Conflict/invalid chronology; no automatic admission | NOT_RUN |
| AU17 | Event has a date but no exact time | Preserve precision/interval and limitations; do not invent measured midnight | NOT_RUN |
| AU18 | Same source ID in two provider namespaces | Entities remain distinct until a confirmed crosswalk | NOT_RUN |
| AU19 | Different teams share a normalized name | Ambiguous mapping without merged history | NOT_RUN |
| AU20 | Different valid player-ID sets produce the same naive joined string | Canonical structured serialization distinguishes sets; hash conflict not hidden | NOT_RUN |
| AU21 | Same membership, confirmed roles swapped | Membership fingerprint retained; assignment version changes | NOT_RUN |
| AU22 | Only current-state snapshot restored after a gap | State fields separated from incomplete event history | NOT_RUN |
| AU23 | One dependency missing, independent fact fully verified | Selective abstention for the dependent conclusion; fact not hidden without reason | NOT_RUN |
| AU24 | Previous map ended on the same day and is available at inter-game cutoff | Admissible series context includes it without changing global split | NOT_RUN |
| AU25 | Late mapping/correction improves current reconstruction | Earlier AS_KNOWN_THEN does not retrospectively acquire that knowledge | NOT_RUN |

When these results exist, record run ID, schema version, concrete input, expected/actual result, and reviewer. They do not replace empirical match-dataset coverage or coaching-recommendation quality.

### v0.2 Changes

New document: AUD01–AUD15 protocol, execution/coverage/readiness statuses, unfilled registers, coverage matrix, and AU01–AU12 checks. All measurements remain NOT_RUN; a proposed protocol is not described as a completed audit.

### v0.3 Changes

Added recursive semantic feature-family audit, chronology/UTC/precision checks, provider-scoped identity, membership/role fingerprints, resync continuity, and selective dependency coverage. AU13–AU25 remain NOT_RUN; original AUD01–AUD15 and AU01–AU12 retained.

### v0.4 Changes

Recorded the first pinned GRID acquisition and bounded structural run, populated actual metadata/field/incident/time measurements, linked the executable tooling and report, and separated completed descriptive work from pending canonical, visibility, feature and research admission. Historical v0.2/v0.3 status notes remain their original authoring record.
