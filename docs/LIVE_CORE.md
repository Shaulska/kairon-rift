# Live Core — Event-Driven Game State & Replay

**Kairon Rift — Competitive Strategy Intelligence** · v0.8 · 2026-12-05

**Status:** The local implementation covers synthetic disclosure checkpoints, immutable contexts, replay generations, timing conditions, two-map carryover and a read-only GRID Series State observer. WF-055 confirmed three LoL Loopfeed receipts on the Mac. Arbitrary source corrections, live latency, production performance, model quality and official-match entitlement remain unverified. [First-slice API](FIRST_SLICE_API.md) · [Verification](FIRST_SLICE_VERIFICATION.md)

Related documents: [PRODUCT_VISION.md](PRODUCT_VISION.md), [STRATEGIC_FOUNDATION.md](STRATEGIC_FOUNDATION.md), [PRODUCT_SPECIFICATION.md](PRODUCT_SPECIFICATION.md), [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md), [DATA_ARCHITECTURE.md](DATA_ARCHITECTURE.md), [DATA_AUDIT.md](DATA_AUDIT.md), [MATHEMATICAL_CORE.md](MATHEMATICAL_CORE.md), [STRATEGIC_AGENT.md](STRATEGIC_AGENT.md), [API_CONTRACTS.md](API_CONTRACTS.md), [FEARLESS_RULES.md](FEARLESS_RULES.md), [COMPETITIVE_INTEGRITY.md](COMPETITIVE_INTEGRITY.md), [HACKATHON_SCOPE.md](HACKATHON_SCOPE.md).

**Delivery decision, 5 December 2026.** The first operational use of Strategy Monitor is an authorized scrim followed by between-map review. Historical replay provides the reproducible development path. WF-061 verified timed playback at eight admitted historical cutoffs. Under [ADR-012](ENGINEERING_DECISIONS.md#adr-012), archive replay windows may consume `nonPlayerCharacters` timers, 2-second `{x, y}` river proximity, `Void Grubs` status, pre-objective `Control Ward` inventory and ultimate (`-r`) cast proxies strictly tagged `OBSERVER_SPATIAL_PROXY` (`TEAM_VISION_UNKNOWN`), downsampling interactive timelines to 10 s for overview and loading 2 s detail on demand around active windows. Switching prerequisites to `TEAM_OBSERVED` requires a permitted scrim feed with verified `received_at` and visibility. [Implementation roadmap](IMPLEMENTATION_ROADMAP.md)

## 1. Purpose

Live Core maintains continuous strategic context. It reconstructs available map state, carries confirmed information between maps, tracks active-plan conditions and prepares consistent inputs for Mathematical Core and Oracle Strategic Agent. Historical knowledge, new observations, opponent expectations and coach decisions meet in one versioned DecisionContext.

Preparation, draft, replay/live and review are different ways information enters and is revealed within one cycle. They are not independent calculators. After map completion, the system retains what was known and proposed, accepts the permitted outcome, refines series context and proposes changes to the next plan.

### 1.1. Responsibilities

| Component | Responsibility | Boundary |
|---|---|---|
| Rift Data Core | Normalized data, lineage, availability, rights and storage | Does not choose which plan the coach activates |
| Live Core | Time, state, event eligibility, freshness and transition context | Does not substitute a probability heuristic for a trained model |
| Mathematical Core | Estimates of objectives and alternatives on admitted context | Does not alter observed facts or human intent |
| Oracle Strategic Agent | Prioritization, timing and explanation of proposals | Does not remove gates or add invented facts |
| Coach | Action selection, plan activation and adjustment | A decision does not automatically confirm execution |

Modularity supports reproducibility and clear contracts; it does not require one microservice per block. The initial implementation may use one process/API and a shared transactional database.

### 1.2. Contest and Full Product

The contest workflow includes pre-match preparation, a manual Draft Workspace, Fearless planning, historical replay and between-map review. The full product retains scrim, delayed analysis and authorized live as directions requiring actual data and use permissions. Team consent and the coach's final decision alone do not establish compliance with Riot or organizer rules; detailed admission is covered in COMPETITIVE_INTEGRITY.

The dynamic component provides timely updates to the basis of a choice: what changed, which window opens or closes, which prerequisites are confirmed, which alternative to consider and when to recheck. A new event does not oblige the system to issue new advice.

## 2. Modes and Lifecycle

### 2.1. Processing Mode

| mode | Input | Output | Use condition |
|---|---|---|---|
| PRE_MATCH | History before history_cutoff | Opponent context, initial series plan and ranges | Future draft and outcomes are not revealed |
| DRAFT_SIMULATION | Manual/historical actions up to the cursor | Legal alternatives and updated draft assessment | Simulation branch is distinct from the observed draft |
| REPLAY | Permitted historical events | State as-of, plan tracking, gated results and ledger | Declared virtual clock and perspective |
| SCRIM | Permitted training telemetry | Dynamic analysis within authorized scope | Source, consent and applicable rules verified |
| DELAYED_ANALYSIS | Permitted delayed stream | Assessment of observed state, not presumed current state | Visible delay label and correct clock semantics |
| AUTHORIZED_LIVE | Verified source and authorized use | Dynamic analysis within policy | Server-side admission; disabled until verified |
| BETWEEN_GAMES | Confirmed map completion | New series_context version and next-plan proposals | Only already revealed maps are available |
| POST_MATCH | Confirmed completion of the analyzed segment | Review and research evaluation | Outcomes remain separate from earlier inference inputs |

The server assigns mode. Changing a client request's mode field grants no new permission and does not change data provenance. Policy considers source, time, tournament, role, purpose, perspective and export permission.

### 2.2. Domain Session Lifecycle

Session states: CREATED, READY, DRAFT, IN_GAME, MAP_COMPLETED, BETWEEN_GAMES, SERIES_COMPLETED. These are distinct from mode and technical health status.

| Transition | Condition | Recorded result |
|---|---|---|
| CREATED → READY | Sources/plan/rules admitted, or a synthetic scenario explicitly bounded | Initial admitted DecisionContext |
| READY → DRAFT | Map or draft branch created | game_no, ruleset_id, sides and initial legal pool |
| DRAFT → IN_GAME | Lock/start confirmed under the selected scenario | Immutable draft baseline and active plan |
| IN_GAME → MAP_COMPLETED | An admissible outcome is confirmed, not merely a lost connection | Outcome, eligible events and review boundary |
| MAP_COMPLETED → BETWEEN_GAMES | Series is not complete | Atomically updated score, pool, beliefs and series context |
| BETWEEN_GAMES → DRAFT | Next map begins | Context retained; new map_id/game_no and draft state |
| MAP_COMPLETED → SERIES_COMPLETED | Verified series-completion condition met | Series outcome and immutable ledger |
| SERIES_COMPLETED → POST_MATCH mode | Final review opened | Complete permitted review, not a new original forecast |

A remake, cancellation or administrative result change does not become an ordinary additional win. It follows the correction/ruleset path and may require revision of derived score and pools. Earlier publications are retained.

Technical statuses LOADING, DEGRADED, STALE, CONFLICT and UNAVAILABLE do not change the current-map fact. Losing the feed does not mean MAP_COMPLETED. Replay seek creates a generation_id and returns the displayed reconstruction to the selected position; the source match history is unchanged.

### 2.3. Plan and Recommendation Lifecycle

Plan revision: PROPOSED → ACTIVE → SUPERSEDED → ARCHIVED; a rejected PROPOSED revision is archived with a reason under API_CONTRACTS. A model proposes a revision; the coach separately activates it. Automatic updates to facts, probabilities and condition status do not automatically replace coach intent.

Recommendation lifecycle: PROPOSED, ACTIVE, SUPERSEDED, EXPIRED, REVOKED. Coach responses are separate: PENDING, ACKNOWLEDGED, ACCEPTED, DEFERRED, REJECTED. ACCEPTED is not observed execution. STRATEGIC_AGENT defines detailed transitions and messages.

## 3. Processing Flow and Shared Context

```mermaid
flowchart TD
  A["Permitted observations"] --> B["Journal and reducer"]
  B --> C["Admitted DecisionContext"]
  C --> D["Models and plan conditions"]
  D --> E["Agent and gates"]
  E --> F["Coach decision"]
  F --> G["Plan revision"]
  G --> C
  B --> H["Confirmed map outcome"]
  H --> I["Next-map context"]
  I --> C
```

A source adapter passes the policy/schema gate, normalizes, deduplicates and orders events, then writes an append-only journal. State Reducer is deterministic: previous_state + canonical_event + ruleset → new_state. Series, state, plan and feature versions are admitted as one consistent set rather than independently selected “latest” rows.

### 3.1. DecisionContext

Shared correlation-field vocabulary:

schema_version; workspace_id; branch_id; replay_session_id; series_id; series_context_id; series_context_version; map_id; game_no; mode; ruleset_id; patch_id; state_id; state_version; generation_id; snapshot_hash; as_of; cursor_game_ms; history_cutoff; availability_basis; perspective; visibility_scope; plan_id; plan_version; opponent_belief_version; feature_set_version; model_bundle_version; dataset_version; policy_id; policy_version.

The complete schema and nullability semantics are defined in [API_CONTRACTS.md](API_CONTRACTS.md). perspective = { kind: TEAM | OBSERVER, team_id: string|null }. The early name cutoff_history is replaced by the shared history_cutoff.

workspace_id and stable branch_id are required. replay_session_id is nullable outside replay. A branch is a durable scenario; a replay session is an execution instance inside it, and generation_id identifies its execution epoch. Rewind/reset changes generation while preserving branch identity. A fork creates a distinct branch with parent/prefix lineage. Active plans and writes belong to the target branch.

Every inference-result and recommendation publication binds to one immutable context. Request and response contain either the complete context or an immutable context_ref with immutable_context_id and context_hash resolving to that snapshot, never both. A matching map_id, minute or snapshot_hash alone is insufficient: plan, authorization, series context or replay generation may have changed within the same map.

### 3.2. Automatic and Human-Controlled Updates

| Event | Automatic update | Separate coach action required |
|---|---|---|
| Confirmed purchase/objective/position change | State, dependent features, conditions and permitted estimates | Change of strategic intent |
| New legal pick/ban | Draft state, legal pool, alternative estimates | Next manual choice |
| Changed evidential strength | Model status, uncertainty, withdrawal/replacement of advice | Activation of a proposed plan change |
| Confirmed map outcome | Series context, Fearless state, review inputs | Acceptance of the next map's revised plan |
| Coach response ACCEPTED | Response ledger and workflow UI | Creates no execution fact; execution needs an observation |

## 4. Canonical Event

Live Core is independent of GRID's native format. An adapter explicitly declares schema mapping, units, sequence semantics, availability and corrections. The example is a **synthetic design envelope**, not a claim about GRID's actual API:

```json
{
  "schema_version": "1.0",
  "event_id": "synthetic-event-001",
  "event_revision": 1,
  "source_id": "synthetic-fixture",
  "source_session_id": "synthetic-stream-session-1",
  "source_seq": 51,
  "correction_id": null,
  "license_id": "fixture-own-v1",
  "allowed_purposes": ["replay_demo", "research"],
  "series_id": "synthetic-series",
  "map_id": "synthetic-map-1",
  "game_ms": 600000,
  "occurred_at": null,
  "received_at": null,
  "available_at": null,
  "ingest_at": null,
  "availability_basis": "synthetic_replay_clock",
  "event_type": "ITEM_PURCHASED",
  "actor_id": "synthetic-player-1",
  "target_id": null,
  "coords": null,
  "visibility_mask": "UNKNOWN",
  "payload": {"item_id": "synthetic-item"},
  "lineage": ["fixture-v1"],
  "missing_reasons": {
    "correction_id": "NOT_APPLICABLE",
    "occurred_at": "NOT_PROVIDED_BY_SYNTHETIC_FIXTURE",
    "received_at": "NOT_PROVIDED_BY_SYNTHETIC_FIXTURE",
    "available_at": "VIRTUAL_REPLAY_CLOCK_ONLY",
    "ingest_at": "NOT_INGESTED",
    "target_id": "NOT_APPLICABLE",
    "coords": "NOT_PROVIDED_BY_SYNTHETIC_FIXTURE"
  }
}
```

Unknown fields are null with reasons; a measured zero is 0. Never invent source sequence, player identity, visibility or UTC timestamps. If an adapter needs its own internal order/ID, give it a separate name and documented basis rather than presenting it as native.

Logical identity includes the source namespace and a verified stream session where relevant to source semantics, map_id and event identity. Revision/correction is stored separately. If no stable event ID exists, use a documented deterministic identity with collision tests. Absence of a native session ID does not authorize merging all reconnects without verification.

| Family | Examples | Semantic check |
|---|---|---|
| Series / draft | Start, side, pick, ban, lock, map end | Order, team/side, legal pool, ruleset and branch |
| Combat | Kill, death, assist | Verified participants, time and no double counting |
| Economy | Gold, XP, CS, level | Snapshot/delta, units and gold type |
| Inventory | Purchase, sale, undo, swap | A purchase does not guarantee current ownership after undo |
| Objectives | Spawn, kill, tower, inhibitor | Owner/state and verified patch rules |
| Position / vision | Position sample, ward event | Frequency, missingness, perspective and no invented trajectories |
| Lifecycle | Pause, resume, end, remake | Game clock versus wall clock, map attempt and outcome |
| Source correction | Replace/retract/supersede | Link to original record, availability time and new revision |

These are analysis categories, not confirmation that every category exists in the dataset. Unknown event_type values enter quarantine; dependent features receive no guessed replacement event.

## 5. Time and No Look-Ahead

### 5.1. Clocks

- game_ms: map time for game events and horizons.
- occurred_at: source UTC time when known and reliable.
- received_at and ingest_at: adapter receipt and system persistence.
- available_at: verified permitted disclosure of a fact for the task/perspective.
- as_of and history_cutoff: decision instant and historical-knowledge boundary.
- cursor_game_ms and availability_basis: virtual instant and declared replay-disclosure method.

A historical archive may have been received after the match. Its game_ms does not establish historical live availability. Virtual-order replay tests sequential logic; prospective validation needs actual receipt times and outages. A delay-D hypothesis can be reproduced only with a declared delay model and suitable time fields.

### 5.2. Two Permitted Views

AS_KNOWN_THEN reconstructs information available at the decision instant. CORRECTED_RECONSTRUCTION reconstructs an earlier game instant using later corrections admitted to that view. The second cannot replace the first when evaluating historical decisions.

Synthetic example: an 08:20 event is first disclosed at 08:21; a correction arrives at 10:00. AS_KNOWN_THEN at 09:00 uses the original known event. A corrected view of the same game instant may use the correction, explicitly labeled as later information. The original prediction is not overwritten.

If a source does not retain correction-arrival time, corrected reconstruction may be supported, but exact reconstruction of what the team knew then cannot be claimed.

### 5.3. Point-in-Time Invariants

Historical features use information before history_cutoff; current-map features use the admissible prefix. Earlier maps of the same series enter inputs only after confirmed completion and disclosure. Future maps are unavailable.

Do not use the final draft before its disclosure/lock, future purchases or coordinates, final duration, an outcome before completion or a later roster mapping as though it already existed. Position interpolation between samples is impossible if the second sample has not yet been disclosed; permitted extrapolation is separately labeled as an uncertain estimate.

Prefix invariance: the complete archive and its truncated admissible prefix produce identical features and state before the cursor for identical versions and perspective. Post-match label generation is separate from the inference code path.

## 6. Event Reliability and Recovery

### 6.1. Idempotency, Ordering and Sessions

Repeating an identical event does not change state. The same identity with another payload is a documented correction or CONFLICT, never a silent overwrite. Compare source_seq only within its declared source_session_id/sequence domain. A sequence restart requires a new source boundary; continuation from an old watermark without verification is invalid.

Order follows a reliable sequence or documented tie-breaker. If simultaneous-action order matters and cannot be resolved, dependent computation is unavailable. Select the reorder window after measuring actual delays; do not invent a universal value.

Reconnect reconciles the latest verified checkpoint and admissible subsequent events. Resubscription must not double ingest. Retries are bounded, use backoff/jitter and stop for incompatible state or policy.

### 6.2. Late Events and Corrections

A late observation produces a new available state revision. A correction links to its original event and retains correction_id, reason, receipt instant and changed content. Recompute from a compatible checkpoint. Previously published ModelResult records, recommendations and coach responses remain intact.

If a correction affects series score, used pool or active map, recompute the dependent series_context. Related proposals are invalidated or superseded through their lifecycle; a human-plan change remains a separate revision.

A gap, unknown map, identity conflict, missing critical event or schema drift sets quality/dependency status. Block dependent conclusions rather than necessarily the entire interface. A last-known fact may remain visible with its timestamp and explanation.

### 6.3. Invariants

Check map–series association, draft legality, participant existence, time/unit ranges, snapshot/delta type and consistency of a confirmed outcome. Apply monotonicity only to semantically monotonic counters. Current gold is spent, inventory changes, and a source snapshot can be corrected.

## 7. Game State, Checkpoints and Quality

### 7.1. Snapshot Contents

A snapshot contains the shared DecisionContext and:

- draft_state: sequence, sides, lock, branch, rules and available pool;
- team_state/player_state: available economy, XP, CS, levels, inventory, positions, combat and status;
- objective_state: observed objectives and verified timers/rules;
- series_context projection: previous maps, score, pool and opponent-belief references;
- field_quality, missing_reasons, last_observed_at, source_health, evidence_ids and policy references.

Champion roles can remain unknown or multiple until sufficiently confirmed. Do not mix observed champion choices, inferred role assignments and a coach-selected simulation.

### 7.2. Semantic Hash and Instance ID

state_id identifies a snapshot instance; state_version identifies its revision; generation_id identifies an execution epoch. snapshot_hash covers canonical admissible content while excluding random instance IDs, generation_id, runtime-session metadata, request IDs, latency and other volatile metadata. Source-session identity determining event provenance may remain in the semantic manifest where required.

Semantic payload includes perspective, values/quality and relevant rules/transformations. Canonicalization defines ordering and numeric representation. Two replay runs can therefore have different instance IDs and the same content hash. Context hash serves correlation, includes required versions and workspace/branch/session/generation identity, and has a different purpose. A shared content hash never grants cross-branch write or publication authority.

### 7.3. Correction-Aware Checkpoint

A checkpoint manifest includes sequence position, admissible event frontier, availability watermark/basis, correction frontier, view kind, perspective, policy_version, reducer/schema/ruleset versions and semantic hash.

A seek selects a checkpoint that simultaneously:

1. Is not after the cursor in game time.
2. Contains no information disclosed after the target knowledge boundary.
3. Matches the selected reconstruction view and correction frontier.
4. Is compatible with perspective, policy, ruleset and transformation versions.

If none is compatible, reconstruct from an earlier safe point. Checkpoint spacing follows measured size and speed. An initial candidate to investigate is every 30 game seconds plus lock/map-end checkpoints; this is neither a measured optimum nor a mandatory SLA.

### 7.4. Quality and Visibility

Field quality: OBSERVED, DERIVED, ESTIMATED, UNKNOWN, CONFLICTING. DERIVED retains its formula version; ESTIMATED retains model, conditions and uncertainty. Visibility is separate.

TEAM perspective includes team_id. Observer-only information cannot be shown as available to the team. The restriction applies to feature construction and models, not just the UI. Derived conclusions inherit restrictions from their inputs. If the source does not establish whether a player saw a fact, review cannot claim the player “should have known.”

## 8. Freshness and Latency

| Metric | Definition |
|---|---|
| Transport lag | received_at − occurred_at with compatible clocks |
| Processing lag | state_published_at − received_at |
| Inference lag | model_completed_at − model_started_at |
| End-to-end lag | recommendation_published_at − occurred_at when comparison is valid |
| State age | Age of relevant observation/availability in the applicable clock |
| Replay lag | Difference between processed cursor and requested cursor |

Advertised provider latency, measured transport lag and a particular field's age are distinct. Unknown latency is not zero. DELAYED_ANALYSIS shows the known delay or UNKNOWN and is not labeled the current game state.

### 8.1. Freshness Clocks by Mode

| Situation | Behavior |
|---|---|
| Replay paused | Game cursor and game-time expiry are frozen; the current estimate may be inspected under the same permitted context |
| Replay seek/speed/step | Eligibility/generation changes according to the operation; earlier responses are not automatically carried forward |
| Actual game pause | Game clock may stop; transport/source health and permissions remain subject to wall-clock checks |
| Live/scrim connection lost | No new freshness is assumed; dependent ACTIVE recommendations are withdrawn/expired under the gate |
| Draft simulation without a new choice | Draft state is stable, but policy expiry and input-version changes still matter |
| License/policy expires | Wall-clock checks apply even to paused replay |

Set freshness thresholds by data class, task, model and mode after audit. A shared TTL cannot authorize advice with critically unknown prerequisites. The UI may show a last-known fact with its age; a cached fact is not automatically current.

## 9. Mathematical Core and Strategic Agent

### 9.1. Inference Contract

InferenceRequest contains the admitted DecisionContext, requested_models and request identifier. The response contains the full context or an immutable context_ref resolving to the complete immutable context; correlation uses request_id and a context_hash calculated or transmitted under the API contract. ModelResult.status: OK, DESCRIPTIVE_ONLY, NO_RECOMMENDATION. evidence_class: OBSERVED, MODEL_ESTIMATE, CAUSAL_EVIDENCE or null; a label does not bypass applicability checks or guarantee action effectiveness. uncertainty, support and validity use the typed semantics in API_CONTRACTS.

The Agent receives permitted results, alternatives, timing conditions, evidence and plan context. It does not calculate percentages from prose or remove a model abstention. Event probability, map-win probability, series-win probability and expected action value remain different targets.

### 9.2. Recalculation Triggers

| Trigger | Dependent components | Result |
|---|---|---|
| Legal pick/ban | M02–M05, M09 when admitted | Legal candidates, draft/series evaluation and scenarios |
| Lock / series-score change | M01–M05 | Next-decision context and available pool |
| Observation/valid snapshot | M06–M08 | Event forecasts, timing and state estimates when models are validated |
| Changed prerequisites/risk | M07–M09 and Agent | Updated conditions, alternative, withdrawal or abstention |
| Coach plan activation | Plan-dependent features/results/Agent | New plan_version; reassess proposals against selected intent |
| Confirmed map end | Review, M01–M05, belief update | Next series_context and proposed plan revision |
| Correction/policy change | All affected dependencies | Invalidation/recomputation while retaining earlier publication |

The model bundle remains frozen for its admitted version. A posterior/opponent-context update within a series is not automatic retraining. An accepted recommendation, kill or win is not an immediate causal reward label.

### 9.3. Asynchronous Work and Caching

Ingest does not block on heavy inference. Coalescing, debounce, bounded queues, periodic ticks and cancellation of superseded jobs are permitted scheduling mechanisms. A complete strategy search must not run for every coordinate sample.

The accepted v1 design distinguishes the latest observed ingest head from the frozen admitted calculation context. Request/result correlation must match exactly: workspace_id, branch_id, replay_session_id, generation_id, state_id/state_version, series_context_version, plan_version, model/feature/dataset versions, perspective, policy_version and context_hash. Results remain attached to their original request and state.

Pending triggers are coalesced under a bounded policy. Explicit typed state dependencies determine whether an intervening event invalidates the running calculation or existing advice. Until a dependency is classified, use conservative invalidation/abstention. A decision-relevant change, seek/reset, changed plan or changed authorization supersedes incompatible work. Before publication, recheck current permissions, dependency validity, freshness and typed prerequisites. Retain the original calculation state/version/as_of on every published result; never stamp it as computed from the latest observed state.

An older result may be retained in the ledger of its original context even when it cannot become current advice. Continuous decision-changing events do not guarantee an actionable publication. Acceptance requires bounded queued work, cancellation/supersession, visible abstention where needed and an auditable terminal outcome. Concrete scheduling limits and dependency test vectors are proposed implementation work, not measured performance.

Cache keys include relevant versions, workspace/branch/session/generation scope where required by correlation, perspective, permissions and purpose. Same map and minute is insufficient. A cache hit does not bypass fresh policy/lifecycle checks or grant a result publication rights in another branch.

GET /v1/jobs/{id} exposes authorized status and original correlation; POST /v1/jobs/{id}/cancel records idempotent cancellation intent. Intent is distinct from worker termination. A cancelled running job may finish computationally, but its late output cannot become current advice. Terminal historical results remain auditable under API_CONTRACTS.

### 9.4. Degradation Without a Model

For unvalidated M06–M09, verified descriptive facts and deterministic plan-condition checks remain permitted. PLAN_DERIVED and DETERMINISTIC_RULE action options may be admitted under their own known prerequisites, legal scope and evidence, without a trained V(s,a). They cannot claim unsupported optimality, win uplift or a fabricated percentage. New MODEL_DERIVED ranking still requires the corresponding model gate. Refusal by one model does not disable a useful draft validator, replay controls or preservation of the human plan.

## 10. Timing & Plan Tracking

### Coach monitor in replay and training

At each permitted observation, compare the evidence with the active plan. A review mark binds the plan revision, game clock, source cursor, receipt or replay basis, perspective, prerequisite and its transition. Include the latest feasible start and fallback when supported. Prioritize a material change on the coach screen. The evidence view retains the underlying observations, including later corrections. The same opportunity retains the coach's prior response.

For a plan requiring river vision before a dragon setup, a confirmed vision change can invalidate the window. A source gap makes that prerequisite unknown or stale. An objective kill alone cannot establish earlier vision. A training monitor can collect these episodes for review without delivering instructions to players. At confirmed map end the coach can open the mark, inspect any available execution evidence and propose or activate a revision for the next map. Keep the observed outcome, coach response and observed execution separate.

A team-view mark and every fact used to derive it must pass team-visibility policy. A permitted observer retrospective has its own context and access boundary. Source cadence, declared delay, local receipt age and time remaining in a plan window are distinct. Losing the stream withdraws affected current options. The retained episode remains available for authorized review. A VOD-only case can use manual timestamps and observations with explicit provenance.

Timing is central to action: advice must explain the choice, when preparation can begin, opening/closing conditions, deadline and next check.

| Window element | Meaning |
|---|---|
| window_id / plan_version | Associates the window with particular intent |
| prerequisites | Required observations or explicitly labeled estimates |
| opening_conditions / closing_conditions | Conditions under which the window applies |
| earliest_game_ms / latest_game_ms | Game-time bounds when justified |
| preparation_lead_time | Preparation time with observed/coach-defined/model-derived provenance |
| next_check | Event or instant for rechecking |
| fallback | Alternative when the window closes or conditions fail |
| evidence_ids | Basis for conditions, timing and uncertainty limitations |

TimingWindow states: NOT_STARTED, OPEN, CLOSED, INVALIDATED, UNKNOWN. UNKNOWN means insufficient information, not a closed window. An UNKNOWN prerequisite is not satisfied. Opening a window does not activate a new strategy without the current plan and recommendation gates.

Synthetic scenario: a plan calls for objective preparation after completing a key item and obtaining a suitable position. The purchase is confirmed; position is unknown. The UI shows the satisfied item prerequisite, UNKNOWN position and the next verification step. It does not automatically say “go to the objective.” Expected item timing is separate from the actual purchase.

A notification contains action/alternative, severity, basis, validity, next check and context reference. Deduplication uses logical recommendation, branch, generation and plan; cooldown uses the selected clock. A critical change in the basis makes an ACTIVE recommendation REVOKED or SUPERSEDED with an explicit link to the new record.

Coach response DEFERRED does not stop the map from changing. The system continues checking expiry and prerequisites. ACCEPTED records coach intent; execution observation requires separate confirmation. No UI action is automatically transmitted to an official game client.

## 11. Replay Mode and Between-Map Context Updates

### 11.1. Replay Controls

Replay and admitted streams use one reducer and point-in-time builder. Archives stay on the permitted server side. The browser receives admissible state/summary projections, not the full future timeline.

Operations: play, pause, speed, step, seek, reset. Speed changes disclosure pace, not eligibility. For backward seek:

1. The server creates a new generation_id inside the same branch/session and stops accepting responses from the earlier generation.
2. Active inference jobs are cancelled; technically uncancellable results are later rejected by the gate.
3. Select a checkpoint compatible with time, knowledge boundary, correction view, perspective and versions.
4. Reconstruct the admissible prefix and issue a new admitted context.
5. Earlier recommendations do not appear as current; their ledger is available only in an explicitly labeled review.

Forward seek also requires a new consistent disclosure boundary and checks of which commands/forecasts became irrelevant. Viewing the future relative to the former cursor is allowed as an explicit user command; it must not silently contaminate a later return to an earlier AS_KNOWN_THEN context.

### 11.2. Contest Demonstration

Use a local timed replay as the primary competition integration and demonstration path. For authorized historical input, stream `.jsonl` or `.jsonl.zst` through `GridArchiveReader` and `GridStateReducer` to the existing server-side observer projection. Each physical line is one envelope. Apply an envelope as a unit and advance its cursor in file order. Pace releases with a virtual replay clock. Play, Pause, 1× and accelerated playback must preserve the same cursor semantics. Keep the checkpoint reader as the reference for equivalent prefixes.

Historical replay uses `VIRTUAL_FILE_ORDER` and the admitted observer perspective. Label the source, cursor and speed. Preserve known game clocks as game facts. Original feed delivery timing and what a team could see require separate evidence. A later observation or final outcome may enter the context only once its admissible replay cursor is reached. Authenticated Open Access state polling remains a separate delayed snapshot diagnostic. A transport integration test can use a local sender later if an authorized WebSocket integration requires it.

Drive the public coaching demo with independently created `SYNTHETIC` data and label the run `REPLAY`. The same verified run must connect series intent, activated map plan and action window. A confirmed review supplies the evidence for a next-plan diff, coach activation and the next draft. [Hackathon scope](HACKATHON_SCOPE.md)

### 11.3. Between-Map Commit

A map transition is transactional:

1. Confirm outcome/status and completed-observation eligibility.
2. Fix the review boundary and prior active plan.
3. Apply the verified ruleset to pick history, score and next legal pool.
4. Update permitted evidence/opponent beliefs with uncertainty and no global retraining.
5. Issue a new series_context_version.
6. Recompute available scenarios and create a PROPOSED plan revision.
7. On the coach's command, activate that revision; the new map uses an explicitly selected plan_version.

If part of the result is inconsistent, the next context cannot combine half-applied updates. Retain the previous confirmed version and CONFLICT/UNAVAILABLE for affected actions.

### 11.4. Review

Review distinguishes what was known then, what the model expected, what the system proposed, what the coach selected, observed execution, outcome and later interpretation. A poor outcome does not prove a poor decision. A counterfactual alternative is labeled as model-derived, not a proven missed victory.

Review uses the complete permitted timeline only after the relevant disclosure. Its findings may update knowledge for the next map but cannot modify the original ledger or enter earlier training/inference features.

## 12. API and Interface

The complete authoritative contract is [API_CONTRACTS.md](API_CONTRACTS.md). This section defines behavior, not a competing wire format.

Proposed operations create replay sessions, issue session commands and retrieve permitted states/summaries through SSE or polling. Primary read: GET /v1/replay/sessions/{id}/state. Compatibility facade GET /v1/replay/{map_id}/state?at_ms requires session_id; the server uses that session's generation, view and perspective. Reads do not change the current cursor or perform implicit seek. Only a session command changes the cursor after expected-context/generation checks.

POST recommendations/evaluate uses an admitted context, plan reference and idempotency key under the API contract. The server checks state independently of the UI. A version conflict returns 409; prohibited access returns 403; invalid draft/cursor returns 422; unavailable resource/source returns the applicable 404/503 with reason_code and a safe recovery_hint.

Draft writes use POST /v1/drafts/{id}/actions and POST /v1/drafts/{id}/lock, with expected draft/state versions, branch ownership, idempotency and transactional checks. POST /v1/workspaces/{id}/branches forks a permitted immutable prefix. A copied plan remains a proposal until activated in the new branch. Job status and cancellation follow §9.3. Draft action/lock commands are implemented for the synthetic slice. Branch-fork and asynchronous-job routes remain design contracts.

Strategy Monitor shows mode, perspective, game clock, material-data age, map/score and active plan_version. Cards show action, timing window, prerequisites, evidence and alternatives. OBSERVED, ESTIMATED, REPLAY, DELAYED and SYNTHETIC are distinguishable through text and icons. The future graph segment is not filled in. A result's original as_of remains visible when observed state has advanced.

When critical information is missing, the interface explains the dependent abstention and an available next step: check the source, change a permitted filter, inspect a descriptive fact or move to another task. One unavailable forecast need not disable the whole workspace.

## 13. Engineering Tasks and Acceptance Criteria

All checks are a **proposed plan, NOT_RUN**. LC01–LC12 identifiers from v0.1 are preserved.

| ID | Check | Expected acceptance |
|---|---|---|
| LC01 | Deterministic replay | One admissible prefix/versions/perspective yields identical semantic snapshot_hash and features |
| LC02 | Prefix invariance | Full file and truncated prefix yield identical state/output before the cursor |
| LC03 | Idempotency | Repeated event does not alter counters/draft; conflict is recorded |
| LC04 | Reorder/reconnect | Recovery matches the reference under unambiguous order and correct session boundaries |
| LC05 | Missing telemetry | UNKNOWN does not become 0; dependent advice is blocked |
| LC06 | Freshness | Stale/unknown critical observation invalidates dependent advice under mode rules |
| LC07 | Seek/race | Late inference from an earlier generation does not appear after seek |
| LC08 | Fearless | Server rejects an illegal choice; series rules are versioned and explainable |
| LC09 | Access control | Server rejects prohibited mode, export and visibility |
| LC10 | Review | Published-prediction ledger does not change after outcome or corrections |
| LC11 | UI workflow | play/pause/step/seek, quality, plan comparison and review work |
| LC12 | Observability | Gaps, duplicates/conflicts, state age, lag, inference failures and abstentions are available without raw-data leaks |
| LC13 | Corrected checkpoint | Late correction does not enter earlier AS_KNOWN_THEN; corrected view is explicitly separate |
| LC14 | Stream session reset | source_seq reset neither discards new events nor duplicates old ones |
| LC15 | Perspective propagation | Observer-only input does not affect a team-visible feature/result without a permitted basis |
| LC16 | Context correlation | Plan, policy or series_context mismatch rejects a result even at the same map/minute |
| LC17 | Replay pause | Frozen game-time window persists, while wall-clock policy expiry still applies |
| LC18 | Plan activation | A model's PROPOSED revision does not become ACTIVE without a coach command |
| LC19 | Coach response | ACCEPTED creates no execution observation or causal reward label |
| LC20 | Between-games commit | Score, pool and beliefs share one new series_context_version; the next map is not revealed |
| LC21 | Recommendation lifecycle | A failed prerequisite withdraws advice with a reason; review preserves history |
| LC22 | Degraded model | Without an LLM/validated model, facts, replay and validator work without invented percentages |
| LC23 | Branch isolation | A simulated draft branch does not change the factual historical draft |
| LC24 | Plan timing | Lead time, expiry and next check use appropriate clocks and known prerequisites |

Independent-fixture unit/integration tests, permitted historical replay and a coverage report are needed. The initial proposed p95 interactive-draft-action target of under 2 seconds is retained from Product Specification; it has not been measured. Measure replay latency separately at p50/p95/p99 with specified load, environment, map size, versions and abstention proportion. Do not claim results or actual feature support before testing.

## 14. Implementation and Open Questions

Work sequence:

1. Establish sources/rights, run Data Audit and select a historical demonstrator. This proceeds in parallel with schemas and independent synthetic fixtures; it gates real-source claims, not the first synthetic implementation.
2. Define the canonical adapter, stream-session/revision semantics and synthetic fixtures.
3. Implement reducer, draft state, shared series context and semantic hashing.
4. Add availability/correction-aware checkpoints and replay controls.
5. Integrate admitted context with permitted models and the structured Agent.
6. Add human plan activation, timing tracking and between-map commit.
7. Test asynchronous races, visibility, degradation, export and measured performance.

P0/P1/P2 describe delivery order, not the product's final boundary; exact contest scope follows HACKATHON_SCOPE. Full authorized live/scrim capabilities remain in the architecture subject to separate verification of rights and data suitability.

Open issues: actual GRID event/time fields; session/correction conventions; visibility and position frequency; Open Access conditions; verified ruleset for the selected series; cross-stream ordering; acceptable checkpoint sizes; CPU/RAM/disk budgets; observable prerequisites and support for M06–M09. The v0.4 design fixes branch identity and the distinction between observed and calculation contexts; executable dependency schemas, scheduling parameters and test vectors remain open. Each decision needs a date, basis, owner and test.

### 14.1. Local GRID Series State observer

WF-054 is installed in the maintained Mac checkout. WF-055 verified Loopfeed and its duplicate receipt handling. Each additional series requires its own identity, entitlement and readable state. [Project state](PROJECT_STATE.md)

The local loopback app offers a separate read-only observer for one explicitly selected, permitted LoL series. Set `RIFT_GRID_OPEN_ACCESS_KEY` in the server environment. Use `uv run python scripts/dev.py --build --grid-series-id 3` for the LoL Loopfeed, then open **Source-backed review → Delayed series**. Set `--grid-series-id` to a covered real series only after confirming its identity, purpose and entitlement. Keep the key server-side. [GRID Open Access Quick Start](https://grid.helpjuice.com/client-help/open-access-quickstart) · [Test series IDs](https://grid.helpjuice.com/what-are-the-ids-that-we-can-use-for-the-test-loop-series)

`GET /v1/delayed-analysis/series` serves the in-memory projection with `Cache-Control: no-store`. The server polls Series State at least 15 seconds apart and backs off for 60 seconds on HTTP 429. HTTP 401 or 403 withdraws the snapshot and stops polling until restart. Browser refreshes share the same server state. A valid duplicate renews the local receipt time and retains the semantic revision. Other failed polls retain the previous confirmed snapshot and report it as stale. The status also becomes stale at 30 seconds without a successful fetch. The declared five-minute delay for real series and the age of the last local receipt are separate values. Loopfeed is labeled as test data. [GRID rate limits](https://grid.helpjuice.com/en_US/client-help/rate-limits-for-products) · [Riot Open Access delay](https://lolesports.com/en-US/news/build-with-official-league-of-legends-esports-data)

The projection contains the reported series start and finish flags, the count of observed game records and available team series score and kills. Unknown statistics remain unknown. Snapshots do not establish ordered events, a historical team view, ruleset eligibility or a basis for coaching recommendations. The existing replay remains the path for checking event cutoffs and the transition between maps. Confirm tournament coverage separately from catalog visibility. Actual GRID access requires a locally configured key and a provider check.

## 15. Semantic Admission and Gap Recovery

This section clarifies execution of existing gates. It adds no source permissions and does not claim implementation checks have been completed. Shared API vocabulary remains authoritative.

### 15.1. From Field to Admissible Dependency

Before creating an admitted DecisionContext, the feature builder checks each family's recursive schema and relationship to target, entity and temporal horizon. Checking only the top-level payload is insufficient: nested objects, lists and metadata may also contain an undisclosed target outcome or late correction.

A completed previous map may legitimately enter a historical aggregate or BETWEEN_GAMES context after confirmation. The gate distinguishes valid historical knowledge from a future result of the current target through lineage and availability rather than banning every field named outcome. Undeclared payloads are not passed to an LLM or numerical model as unrestricted additional context.

Checked dependencies include required field names, units, perspective, quality, clock basis and required continuous-history coverage. Failure of one family blocks dependent ModelResult/ACTION_OPTION objects. An independent OBSERVATION, CHECK or existing manual tool remains available when its own dependencies are verified.

### 15.2. Temporal Consistency and UTC

Normalize all comparable instants to UTC before cutoff checks. Two offset representations of one instant must not change map, lineup-history or event availability. A calendar-day rule applies only to a specifically defined research embargo, not hidden between-map transition logic.

MAP_COMPLETED requires confirmed completion and temporally consistent knowledge of the result. If reliable end time is later than receipt of a “final” result, do not transition automatically: mark CONFLICT/unresolved temporal semantics until resolved. If only a date is known or clock domains are incomparable, retain precision limits and do not manufacture a timestamp.

Missing exact game_end_time does not always make a later historical fact useless. Tasks needing only a confirmed final-status observation by the cutoff may receive limited admission. Tasks requiring exact availability before that boundary remain unavailable.

### 15.3. What Resynchronization Restores

After a gap, separately check:

1. **Current state:** fields actually restored by a new admissible snapshot.
2. **History:** missing-interval events actually obtained through replay/backfill.
3. **Continuity:** calculation windows for which complete required coverage is restored.
4. **Applicability:** dependent models and plan conditions now able to pass their gate.

A full new snapshot may restore OBSERVED current gold, inventory and score. It does not prove exact purchase times, kill order, paths or warding during the gap. State resynchronization and recovery of missing event history are different outcomes.

Retain continuity boundaries and missing intervals in provenance. A current-state-only feature may become available before one needing continuous history. If backfill later closes the gap, issue a new permitted reconstruction/context version; earlier published predictions are not retroactively recomputed as though the gap never existed.

An earlier ACTIVE recommendation does not revive merely because source health is green. Recheck prerequisites, timing, context and validity. A new proposal follows the normal lifecycle; resynchronization does not replace the active human plan.

### 15.4. Identity and Role-Aware Context

A display-name change or normalized-string match does not justify merging observations from different provider-scoped entities. An ambiguous alias remains a candidate/ambiguous mapping and blocks only dependent calculations.

Map participants and role assignments are versioned separately. A role change with the same players can change player/champion/role features without changing membership. It produces new context for dependent estimates. Until assignment is confirmed, role remains UNKNOWN/flex; a model assumption does not become factual mapping.

### 15.5. Additional Acceptance Scenarios

All scenarios below are **proposed Kairon Rift checks, NOT_RUN**.

| ID | Input / change | Expected behavior | Execution |
|---|---|---|---|
| LC25 | Nested field reveals an unknown target outside the family schema | Field/family excluded from inference with an explicit reason | NOT_RUN |
| LC26 | One family invalid, independent observation confirmed | Dependent conclusion blocked; independent fact available | NOT_RUN |
| LC27 | Previous map completed and disclosed on the same UTC day | Between-map context may use it under cutoff; global training split is unchanged | NOT_RUN |
| LC28 | One instant written with different timezone offsets | Same eligible set and temporal-state semantics | NOT_RUN |
| LC29 | Current-state snapshot arrives after a gap without missing events | Restored facts available; event-history windows remain incomplete | NOT_RUN |
| LC30 | Source health becomes green after resync | Earlier advice does not activate without new context/timing checks | NOT_RUN |
| LC31 | Same players receive a different confirmed role assignment | Membership retained; role-dependent features/context recomputed | NOT_RUN |
| LC32 | “Final” result contradicts confirmed chronology | No automatic MAP_COMPLETED or score/pool update | NOT_RUN |
| LC33 | Same normalized name for two source entities | No hidden merging of history and plans | NOT_RUN |
| LC34 | Later backfill closes an earlier gap | New reconstruction; original AS_KNOWN_THEN and published predictions retained | NOT_RUN |
| LC35 | Rewind within one branch and fork an alternative | Generation changes on rewind; new branch ID only on fork; parent active plan unchanged | NOT_RUN |
| LC36 | Slow calculation during continuous relevant updates | Bounded/coalesced queue, cancellation/supersession or visible abstention; original calculation as_of retained | NOT_RUN |
| LC37 | New event has an unclassified dependency relationship | Conservative invalidation/abstention; no assumed irrelevance | NOT_RUN |

### Changes in v0.2

Preserved §§1–14, the core pipeline/replay logic, limited-information examples and LC01–LC12. Added continuous series DecisionContext, between-map commit, human plan activation, precise lifecycles, source sessions and corrections, knowledge-aware checkpoints, semantic hashes, inherited visibility, pause-aware freshness, asynchronous context echo and LC13–LC24. These contracts remained proposed; this revision did not perform import, implementation or measurement.

### Changes in v0.3

Added semantic admission of nested features, UTC cutoff, final-outcome chronology checks, separation of state resync from event-history recovery, dependency-scoped abstention, role-aware context and LC25–LC34. Existing contracts and identifiers were preserved; new checks remained NOT_RUN.

### Changes in v0.4

Published the English specification; defined stable workspace/branch identity, separate replay-session/execution generation, frozen admitted calculation context versus ingest head, typed dependency invalidation, explicit cancellation/publication semantics and plan/rule-derived action admission. Added LC35–LC37 as NOT_RUN scenarios. No source import, executable fixture, runtime test or measured latency is implied.
