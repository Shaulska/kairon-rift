# API Contracts — Shared Context and Component Boundaries

**Kairon Rift — Competitive Strategy Intelligence** · v0.5 · 2026-11-30

Status: API v1 design contract with an implemented synthetic subset. [FIRST_SLICE_API](FIRST_SLICE_API.md) is the exact current route/behavior inventory; [CONTRACT_TOOLCHAIN](CONTRACT_TOOLCHAIN.md) identifies the executable schema sources. Unlisted design capabilities, including branch forks and asynchronous inference, remain unimplemented. This document owns consistent field names, correlation and lifecycles used by [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md), [LIVE_CORE.md](LIVE_CORE.md), [MATHEMATICAL_CORE.md](MATHEMATICAL_CORE.md) and [STRATEGIC_AGENT.md](STRATEGIC_AGENT.md).

## 1. General Rules

Use UTF-8 JSON, an explicit schema_version, string identifiers, UTC time in RFC 3339, and nonnegative integer milliseconds for game_ms and cursor_game_ms. Versions are opaque stable identifiers or monotonically increasing integers within a particular object; a client must not infer quality from a version number.

An unknown value is null with an explicit reason. Typed observation fields carry missing_reason on the field object. DecisionContext contains its own context_missing_reasons map keyed by nullable context field; it is not a sibling of context in the request. Not applicable and not observed are distinct. Zero is a measured value. The executable schemas fix the permitted representation for each object and reject inconsistent null/reason combinations. A client cannot grant itself permissions, perspective or a mode by changing JSON: the server resolves them from the authorized session.

The synthetic examples below demonstrate structure. Their IDs and hashes are not real artifacts, and null estimates are not model outputs.

## 2. DecisionContext

Pass either the complete context or an immutable context_ref that the server can resolve into the complete object. A nonexistent or changed reference is an error. Context identity cannot be reconstructed from map_id alone.

| Group | Fields | Rule |
|---|---|---|
| Workspace and scenario | workspace_id, branch_id, replay_session_id | workspace_id and stable branch_id are required; replay_session_id is nullable outside replay |
| Schema and series | schema_version, series_id, series_context_id, series_context_version | A series is required after workspace creation; context updates are versioned |
| Map and rules | map_id, game_no, ruleset_id, patch_id | map_id may be null before a map; an unverified patch requires a reason |
| State | state_id, state_version, generation_id, snapshot_hash | State is immutable; generation identifies an execution epoch and changes on rewind/reset, without changing branch identity |
| Time | as_of, cursor_game_ms, history_cutoff, availability_basis | Historical availability and virtual replay are distinct |
| Perspective | perspective, visibility_scope | perspective contains kind and team_id; permissions are checked before feature construction |
| Intent | plan_id, plan_version, opponent_belief_version | Plan and belief are separate versions of separate objects |
| Computation | feature_set_version, model_bundle_version, dataset_version | An unknown or disallowed version blocks dependent computation |
| Policy | policy_id, policy_version | Checked at request time and before publication |

mode: PRE_MATCH, DRAFT_SIMULATION, REPLAY, SCRIM, DELAYED_ANALYSIS, AUTHORIZED_LIVE, BETWEEN_GAMES, POST_MATCH.

perspective.kind: TEAM or OBSERVER. TEAM requires a team_id participating in the series context; OBSERVER requires team_id = null. visibility_scope references a verified access rule, not a permission granted by the client itself.

history_cutoff applies to historical features and preceding maps; cursor_game_ms applies to the revealed prefix of the current map. as_of alone does not replace these two restrictions.

branch_id is a durable scenario identity within workspace_id. A fork creates a new branch_id and records its parent and immutable divergence prefix. replay_session_id is an execution instance inside a branch; generation_id invalidates work from an earlier execution epoch. Branch ownership and active-plan ownership are checked server-side. Every write carries the target branch/context. Rewind does not create a new strategic branch, and a fork does not modify the parent branch's active plan.

## 3. Hashes, Instance Identity and Compatibility

snapshot_hash hashes the canonical permitted state contents, semantic versions, view_kind and observation-admissibility information. Exclude random state_id, request_id, generation_id, runtime timestamps and session-specific transport metadata. Exact canonicalization must specify key ordering, representation of null/numbers, units and schema/reducer/rules versions.

context_hash is computed separately over the full canonical DecisionContext, including instance correlation. The same game prefix can therefore have one snapshot_hash and different context_hash values in different session generations.

The external API supports two mutually exclusive representations:

- context: the full DecisionContext;
- context_ref: immutable_context_id and context_hash, resolved by the server.

For context_ref, the server logs the complete resolved context, and the client can retrieve it with a detail request. A hash does not replace authorization.

The receiving service checks request_id, context_hash, generation_id, state_id/state_version, plan_version, perspective, policy and the versions used. In v1 a mismatch means STALE_CONTEXT and publication is forbidden. Automatic acceptance of a “similar enough” result is not supported.

Exact matching is against the admitted request's frozen calculation context, not an instruction to replace every running job whenever the ingest head advances. The latest observed state and the admitted calculation context are distinct. The scheduler coalesces pending triggers within bounded queues. Explicit typed dependencies classify relevant changes; before publication, current authorization, freshness and prerequisites are rechecked. Unknown relevance causes conservative invalidation/abstention. Relevant plan, branch, generation, perspective or policy changes supersede incompatible jobs.

A published result retains its original state/version/as_of and is never relabeled as computed from the newest observed state. No result is copied into a different context by a similarity heuristic. Continuous decision-changing events may yield cancellation, supersession or visible abstention. Bounded processing and honest status reporting are required; publication of an action under permanently unstable conditions is not guaranteed. Dependency schemas, scheduling budgets and test vectors remain implementation work.

## 4. Synthetic InferenceRequest

```json
{
  "schema_version": "1.0",
  "request_id": "synthetic-request-1",
  "synthetic": true,
  "requested_models": ["M02", "M04", "M05"],
  "context": {
    "schema_version": "1.0",
    "workspace_id": "synthetic-workspace-1",
    "branch_id": "synthetic-main-branch",
    "replay_session_id": null,
    "series_id": "synthetic-series-1",
    "series_context_id": "synthetic-series-context",
    "series_context_version": 2,
    "map_id": "synthetic-map-2",
    "game_no": 2,
    "mode": "DRAFT_SIMULATION",
    "ruleset_id": "synthetic-fearless-v1",
    "patch_id": null,
    "state_id": "synthetic-state-2",
    "state_version": 4,
    "generation_id": "synthetic-generation-1",
    "snapshot_hash": "sha256:0000000000000000000000000000000000000000000000000000000000000000",
    "as_of": "2026-11-30T10:00:00Z",
    "cursor_game_ms": null,
    "history_cutoff": "2026-11-30T09:59:59Z",
    "availability_basis": "synthetic_fixture",
    "perspective": {"kind": "TEAM", "team_id": "synthetic-team-a"},
    "visibility_scope": "synthetic-team-visible",
    "plan_id": "synthetic-plan",
    "plan_version": 2,
    "opponent_belief_version": "synthetic-belief-2",
    "feature_set_version": "proposed-v1",
    "model_bundle_version": "unvalidated",
    "dataset_version": "synthetic-fixture-v1",
    "policy_id": "synthetic-policy",
    "policy_version": 1,
    "context_missing_reasons": {
      "patch_id": "NOT_ESTABLISHED",
      "replay_session_id": "NOT_APPLICABLE",
      "cursor_game_ms": "NOT_APPLICABLE"
    }
  },
  "idempotency_key": "synthetic-key-1"
}
```

The zero sequence in snapshot_hash is a visible example placeholder, not a calculated checksum. This example is not a valid historical request. An unknown patch blocks a model requiring a verified patch, even when fixtures allow rules-engine mechanics to be checked.

## 5. ModelResult

Required fields: schema_version, result_id, request_id, model_id, model_version, context or context_ref, status, target, target_definition_id, estimate_kind, estimate, uncertainty, support, evidence_ids, evidence_class, assumptions, reason_codes, validity.

status: OK, DESCRIPTIVE_ONLY, NO_RECOMMENDATION. OK means this particular result is admitted to a specified use under the current gates; it is neither absolute certainty nor authorization for every action.

| Field | Meaning |
|---|---|
| target | map_win, series_win, next_pick, next_ban, event_in_horizon, time_to_event or a versioned descriptive target |
| target_definition_id | Event definition, horizon, risk conditions and observation unit |
| estimate_kind | PROBABILITY, CATEGORICAL_DISTRIBUTION, TIME_QUANTILE, DESCRIPTIVE_VALUE |
| estimate | Typed estimate; null when not admitted |
| uncertainty | Interval method/type, level, bounds and limitations; null with a reason when unavailable |
| support | unit, n, effective_n when computed, cutoff, coverage and support groups |
| evidence_class | OBSERVED, MODEL_ESTIMATE, CAUSAL_EVIDENCE or null |
| validity | clock_basis, valid_until/condition, state_dependency_ids, model use gate |
| reason_codes | Machine-readable limitation and abstention reasons |

A probability is in [0,1]; the UI converts it to a percentage. A categorical distribution preserves OTHER and truncated probability mass where applicable. Time estimates specify units and the reference event. confidence is not an unexplained substitute for all forms of uncertainty.

A parameter-estimation interval, an outcome prediction interval and calibration quality are not interchangeable. Their methods are defined by the research protocol. A missing interval does not authorize inventing a “high confidence” category.

An abstention example using a previously registered immutable synthetic context:

```json
{
  "schema_version": "1.0",
  "result_id": "synthetic-result-1",
  "request_id": "synthetic-request-1",
  "synthetic": true,
  "model_id": "M04",
  "model_version": "unvalidated",
  "context_ref": {
    "immutable_context_id": "synthetic-context-1",
    "context_hash": "sha256:1111111111111111111111111111111111111111111111111111111111111111"
  },
  "status": "NO_RECOMMENDATION",
  "target": "map_win",
  "target_definition_id": "map-win-proposed-v1",
  "estimate_kind": "PROBABILITY",
  "estimate": null,
  "uncertainty": null,
  "support": {"unit": "series", "n": null, "effective_n": null},
  "evidence_ids": [],
  "evidence_class": null,
  "assumptions": [],
  "reason_codes": ["MODEL_NOT_VALIDATED", "MISSING_FIELDS"],
  "validity": {"clock_basis": "CONTEXT", "valid_until": null, "condition": "NOT_ADMITTED"}
}
```

This context_ref assumes the complete context is recorded on the server. Without it, the result is rejected despite valid JSON. Flat fields from the early ModelResult v0.1 example move into context; incompatible versions are never silently combined.

## 6. EvidenceRecord

Minimum fields: evidence_id, evidence_class, source_ids, source_versions, query_or_computation_version, unit, numerator/denominator for a frequency, support_n, cutoff, availability_basis, perspective, parent_evidence_ids, lineage, license/policy references, quality flags.

User-facing evidence text is not its own source. The agent receives a summary and permitted references; raw event export is not required to demonstrate evidence. Repeating one source across multiple cards does not increase sample size.

Evidence access is checked independently of result access. Permission to view an aggregate estimate does not grant permission to download source events.

## 7. PlanRevision

PlanRevision contains workspace_id, branch_id, plan_id, plan_version, parent_version, lifecycle, author_kind, originating_context_ref, series_intent, map_objectives, constraints, assumptions, scenario_options, timing_window_ids, evidence_ids, change_reason and an activation record.

lifecycle: PROPOSED → ACTIVE → SUPERSEDED → ARCHIVED. A rejected PROPOSED version is archived with a reason; its audit record is retained. A plan_id can have only one ACTIVE version within a branch. Branching creates a distinct branch_id and does not change the main plan.

Creating a revision does not activate it. Activation requires expected_plan_version, originating_context_hash, selected_revision and an explicit human actor. The server rechecks legal prerequisites and current policy. A material state change between proposal and activation returns a conflict or requires a new proposal.

For a locked draft at the PLAN stage, a coach may supply optional `edits` with `POST /v1/plans/{plan_id}/activate`. The selected and expected versions identify the proposal under review. After the same context, policy and readiness checks, the transaction archives that proposal and activates a HUMAN child version. It stores `series_intent`, the `win_condition` as the first objective followed by one to five `map_objectives`, and `fallback_plan` as the scenario option. The source references remain attached. The coach must verify the revised objectives manually because the original timing predicates no longer apply. Record-only and review commands reject edits. Omitting edits preserves direct activation of the selected revision.

Observed window states may update automatically without changing plan intent. See [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md).

## 8. TimingWindow and Recommendation

TimingWindow: window_id, plan_id/version, origin_context_ref, goal, opening_conditions, closing_conditions, prerequisites, preparation_lead_time, earliest_game_ms, latest_game_ms, expiry_condition, next_check, fallback, evidence_ids, status.

Numeric time may be null; the condition must remain interpretable. All timestamps include clock_basis. Statuses: NOT_STARTED, OPEN, CLOSED, INVALIDATED, UNKNOWN.

In the synthetic replay projection, `latest_game_ms` is the readiness deadline. The inclusive `latest_start_game_ms` subtracts preparation lead time. The server supplies the status and its reason and checks feasibility when saving acceptance. A continuous opportunity retains its response across observation contexts within one map, active plan revision and replay generation.

Recommendation: recommendation_id, revision, context/context_ref, plan_id/version, kind, goal, candidate_actions, prerequisites, timing_window_ids, evidence_ids, model_result_ids, uncertainty_summary, alternatives, limitations, lifecycle, validity, supersedes_id, withdrawal_reason.

kind: OBSERVATION, CHECK, ACTION_OPTION, PLAN_REVISION. An OBSERVATION is not presented as a prescribed action; a CHECK specifies a fact that needs confirmation. Each ACTION_OPTION has its own admission decision. A missing forecast does not prohibit displaying a verified fact or a condition of a plan already accepted by a human.

For ACTION_OPTION, each candidate has action_basis: PLAN_DERIVED, DETERMINISTIC_RULE or MODEL_DERIVED. PLAN_DERIVED references an active human-accepted plan; DETERMINISTIC_RULE references an explicit versioned rule/template. Both require permitted, legal, currently known prerequisites and retain their evidence and admission reasons. Neither can claim unmeasured optimality, causal uplift or a fabricated win percentage. MODEL_DERIVED additionally requires the trusted model-use gate. Arbitrary LLM advice cannot qualify by changing action_basis. Preparation and execution are separate candidates/conditions when their prerequisites differ.

lifecycle: PROPOSED, ACTIVE, SUPERSEDED, EXPIRED, REVOKED. Coach responses are stored separately: PENDING, ACKNOWLEDGED, ACCEPTED, DEFERRED, REJECTED. ACKNOWLEDGED means read; ACCEPTED means intent to select an option. Neither confirms execution. The local response command compares the expected prior response ID under the workspace lock. A new decision changes that ID independently of the game context and recommendation revision.

ExecutionObservation contains observed_action, occurred_at/game_ms, source/evidence and the degree of correspondence to the accepted option. Unknown execution remains unknown. It cannot be inferred from eventual victory.

## 9. Main Routes

| Method / route | Purpose | Principal check |
|---|---|---|
| GET /v1/teams, /v1/series | Directories and permitted series | Source scope and identity |
| POST /v1/workspaces | Create a preparation context | Teams, cutoff, ruleset, mode |
| GET /v1/workspaces/{id}/context | Read a consistent context | Perspective and role |
| GET /v1/scouting?team_id&as_of | Point-in-time scouting | Verified historical availability |
| POST /v1/workspaces/{workspace_id}/maps/{map_no}/tasks/batch | Commit one reviewed set of role tasks | Coach, workspace.role_task, current map, context and idempotency |
| POST /v1/drafts/validate | Validate a prefix and option | Ruleset version, pool, flex feasibility |
| POST /v1/drafts/{id}/actions | Commit one pick/ban action | Branch, expected versions, legality, idempotency |
| POST /v1/drafts/{id}/lock | Lock at the ruleset boundary | Expected versions, complete legal draft, allowed actor |
| POST /v1/workspaces/{id}/branches | Fork an immutable scenario prefix | Parent ownership, source context, idempotency |
| POST /v1/drafts/evaluate | Request estimates | Legality and model use gate |
| POST /v1/series/compare | Compare series scenarios | Terminal state, policy assumptions, budget |
| POST /v1/plans | Create a proposed revision | Context, ownership, idempotency |
| POST /v1/plans/{id}/activate | Activate the selected revision | Human actor and expected version |
| POST /v1/recommendations/evaluate | Obtain facts/options/abstention | Shared state and gates |
| POST /v1/recommendations/{id}/responses | Record a coach response | Current recommendation, role and expected prior response ID (null for first decision) |
| POST /v1/replay/sessions | Create a replay session | Source, view_kind, perspective |
| POST /v1/replay/sessions/{id}/commands | play/pause/step/seek/reset/speed | Cursor, generation, permissions |
| GET /v1/replay/sessions/{id}/state | Read a snapshot | Full context, visibility |
| GET /v1/replay/sessions/{id}/events | SSE/polling summaries | Never transmit the raw future stream |
| POST /v1/maps/{id}/review | Create a review after outcome availability | Separate as-known-then and corrected views |
| GET /v1/research/runs | Reports for permitted experiments | Model/dataset policy |
| GET /v1/jobs/{id} | Read job status and an authorized result reference | Owner/scope and original correlation envelope |
| POST /v1/jobs/{id}/cancel | Request cancellation | Owner/scope, idempotency and terminal-state semantics |

The v0.1 route GET /v1/replay/{map_id}/state?at_ms remains a compatibility facade: session_id is required, and the server uses that session's generation/view/perspective. map_id alone grants no authority. Only a session command changes the cursor; a read endpoint never performs an implicit seek.

### 9.1. Initial Mutation Contracts

These are accepted design contracts awaiting executable schemas and implementation.

| Command | Required request content | Success and conflict behavior |
|---|---|---|
| Commit draft action | schema_version, context or context_ref, expected_draft_version, expected_state_version, action, idempotency_key; action includes kind PICK/BAN, acting_team_id and champion_id, plus a role only when applicable | Transaction rechecks ownership, branch, phase, rules and versions, then returns action_id, new draft_version/state_version and the resulting context/legal-pool reference. A stale expectation returns 409 VERSION_CONFLICT with a permitted current reference; no action or phase advance occurs |
| Lock draft | schema_version, context or context_ref, expected_draft_version, expected_state_version, idempotency_key | One legal lock transition under the ruleset; return the lock record and new versions/context. Missing prerequisites yield 422 ILLEGAL_ACTION; a stale version yields 409 VERSION_CONFLICT |
| Fork branch | schema_version, parent_branch_id, source_context_ref, fork_from_draft_version when a draft prefix is used, idempotency_key | Create a new branch_id and generation_id, retain parent/prefix lineage and return its new context. Parent state and active plan are unchanged. A copied plan is a proposal requiring activation in the new branch; missing or inaccessible source context is rejected |

All mutations check current policy inside the transaction. A successful validation preview provides no lock or authorization for a later commit. Existing idempotency identity in §10 remains unchanged; branch and expected versions are part of the canonical request body, so reuse of a key with different branch/body is a conflict. Undo/redo serialization is resolved with the first draft schema; it must preserve immutable history and the stable branch semantics above.

### 9.2. Staff Copilot and role task batches

[Staff Copilot](FIRST_SLICE_API.md#staff-copilot) reads a snapshot. A mismatch returns 409 `STALE_CONTEXT`. The caller may refresh and resubmit explicitly. A verified reply can contain up to 2,000 characters. Percentages require exact decimal equivalence within the stated entity, role and metric. Objective clocks use their event in the tactical reference. Verification limits apply separately to each retained string. A rejected reply falls back to deterministic guidance. A provider has no write authority.

Only navigation can apply automatically. The optional Matchups fields are `matchup_mode` (1v1 or 2v2), `matchup_lane` (a single role, BOT_2V2 or MID_JGL_2V2) and `opponent_champion` (the opposing side to `champion_search`). A missing compatible role may come from one unambiguous request. Explicit `auto_apply=false` remains manual.

`RoleTaskBatchRequest` extends `WorkspaceCommand` with one to five `RoleTaskInput` records and optional `revoke_active_brief` (default false). Each record has the same content and visibility rules as a single task. The service requires the Coach role and `workspace.role_task`. The existing single-task permissions remain unchanged. The command checks team ownership, `context_ref`, `expected_state_version` and the current map. The locked workspace row, one version increment, one context, the ledger and the response commit together. Player visibility changes or an explicit revocation request revoke the current brief at most once. Failure rolls the batch back. An identical replay under the same actor, workspace, operation and `idempotency_key` returns the stored snapshot. A different payload under that key conflicts.

## 10. Asynchronous Work and Idempotency

A heavy request returns job_id, request_id, context_hash and status ACCEPTED, without an invented intermediate probability. Reading the result or receiving an SSE message carries the same correlation envelope. Job statuses are QUEUED, RUNNING, COMPLETED, CANCELLED, FAILED, SUPERSEDED; these describe computation, not ModelResult.status.

An idempotency record is identified by `(actor, operation, workspace, idempotency_key)`. The canonical request-body hash is stored separately in the record. Repeating the same key and hash returns the original result; repeating the key with a different hash returns `409 IDEMPOTENCY_CONFLICT` without executing the command again. Key and queue retention must be defined by operational policy before implementation.

Cancel does not guarantee immediate termination of a CPU job, so the context check at publication remains mandatory after cancellation. A seek/reset changes generation before new results are exposed.

GET /v1/jobs/{id} returns job_id, status, request_id, original context_hash/context_ref, cancellation-request state and an authorized result/error reference when available. It does not expose another actor's raw input or source data. POST /v1/jobs/{id}/cancel accepts an idempotency_key and records cancellation intent. A queued job can transition to CANCELLED; a running worker may stop later, but cancellation intent prevents publication as current advice. A terminal job returns its current terminal state and is not rewritten from COMPLETED to CANCELLED. Historical completed results remain auditable. The cancellation response must distinguish intent recorded from worker stopped; no extra ModelResult status is implied.

## 11. Errors and Explanations

Error structure: error.code, message, request_id, context_ref when permitted, recovery_hint, retryable. Do not return secrets, raw events or data from another perspective.

403 POLICY_DENIED; 404 NOT_FOUND for an inaccessible object; 409 VERSION_CONFLICT / STALE_CONTEXT / IDEMPOTENCY_CONFLICT; 422 ILLEGAL_ACTION / INVALID_CURSOR / INVALID_SCHEMA; 429 BUDGET_EXCEEDED; 503 SOURCE_UNAVAILABLE.

A ModelResult can return successfully over HTTP with NO_RECOMMENDATION: the request was handled; this is not a server crash. reason_codes include MODEL_NOT_VALIDATED, INSUFFICIENT_SUPPORT, OUT_OF_DOMAIN, STALE_DATA, MISSING_FIELDS, ILLEGAL_ACTION, POLICY_DENIED, CONFLICTING_EVIDENCE, UNKNOWN_RULESET, UNKNOWN_PERSPECTIVE, NO_FEASIBLE_ACTION.

Additions to the set are versioned. The UI shows a localized explanation and does not require coaches to interpret a technical enum.

## 12. Contract Acceptance Scenarios

| ID | Case | Expected behavior |
|---|---|---|
| AC01 | Response from an earlier generation | Not published; job/result retained with a reason |
| AC02 | Plan version changed during computation | STALE_CONTEXT; a new computation uses the new plan |
| AC03 | Client substitutes OBSERVER | Server checks scope and rejects an unauthorized request |
| AC04 | Unknown patch for a patch-dependent model | Null estimate and MISSING_FIELDS, or execution is refused |
| AC05 | UI reads a null field | Display unknown with a reason, not 0% |
| AC06 | Command repeated with the same idempotency key | One revision/one coach response |
| AC07 | Two coaches activate different versions | Only one consistent transaction; the other receives a conflict |
| AC08 | NO_RECOMMENDATION result with an admissible fact | Fact remains separately available; inadmissible advice is absent |
| AC09 | ACCEPTED without execution evidence | Execution remains unknown |
| AC10 | Legacy replay route without a session | Cannot obtain a snapshot with an arbitrary perspective |
| AC11 | A new map in the series | Context changes; previous map/plan/predictions cannot be mistaken for current ones |
| AC12 | Context reference cannot resolve | Reject the result despite valid JSON |
| AC13 | An undeclared outcome field is hidden inside a nested feature family | Recursive schema rejects the payload before feature computation |
| AC14 | Final outcome marked available before confirmed map completion | Chronology error; exclude the record from the historical profile |
| AC15 | One cutoff supplied in two time zones | UTC normalization yields the same admissible information |
| AC16 | Normalized names of distinct teams collide | Alias does not become verified identity; a crosswalk is required |
| AC17 | Different structured lineups produce the same delimiter-based string | Keep distinct identities; hash a canonical structure |
| AC18 | Client supplies its own model-admission flag | Server registry decides by version, target, mode and scope |
| AC19 | Rewind within one scenario, then fork an alternative | Rewind preserves branch_id and changes generation_id; fork allocates a separate branch and active-plan scope |
| AC20 | Continuous ingest while a calculation is slow | Bounded/coalesced work; invalidated result is not relabeled; visible abstention is permitted |
| AC21 | Competing draft actions at one expected version | Exactly one commit; loser receives VERSION_CONFLICT without phase advancement |
| AC22 | Cancel request races a running worker | Cancellation intent is distinct from termination; late output cannot be published as current advice |
| AC23 | No validated model, but an active-plan option meets known prerequisites | Provenanced PLAN_DERIVED option may be shown without an invented superiority estimate |
| AC24 | A client's unregistered option claims DETERMINISTIC_RULE | Reject unsupported provenance; the enum does not create admission |

This catalog defines the full acceptance scope. Only the concrete contract and first-slice scenarios recorded in [FIRST_SLICE_VERIFICATION](FIRST_SLICE_VERIFICATION.md) have been executed. A passing schema or synthetic workflow check does not establish unimplemented jobs, source corrections, authorization modes, or model admission.

## 13. Feature Schemas and Trusted Admission

### 13.1. Positive Schema Registry

InferenceRequest references a server-side DecisionContext. An arbitrary feature dictionary supplied by a client does not become trusted model input. The `feature_set_version` registry defines feature families, permitted nested fields, types, units, provenance and dependent targets. Unknown fields, duplicate JSON keys and nonnumeric values disguised as finite numbers are rejected; an unknown schema is not automatically included in an older feature set.

Validation is recursive: checking only the top level does not prevent a future outcome entering a nested object. Prohibition follows semantics and the specific schema, not a search for the word `outcome` throughout the document. For example, a previously available aggregate of earlier series outcomes is valid under the proper cutoff; the final result of the map being predicted is invalid in that map's pre-match prediction input. Prediction inputs, decision records and target labels use separate schemas and storage scopes.

### 13.2. Field Chronology

For each family, check event time or aggregation period, source availability, local receipt and derived-feature availability. Derived availability cannot precede its dependencies. A final outcome cannot be known before confirmed map completion; if the source provides only a date, retain boundary uncertainty and apply a preselected conservative policy.

Compare RFC 3339 timestamps as normalized UTC instants. The same instant expressed with different offsets must not change sample membership. Calendar dates are used only in an explicitly registered coarse-precision mode; they do not replace exact time when series context updates between maps.

### 13.3. Identity and Lineup

Identity uses provider-scoped IDs and a verified crosswalk. A normalized name is a search aid; a string match does not authorize merging two teams or players. Preserve ambiguity until resolved.

A lineup fingerprint is computed from a canonical structure: schema version, team, participant identifiers and explicit role–player mappings when roles are required. Delimiter-based concatenation does not define an unambiguous representation. Membership and role assignment have different meanings: switching roles preserves participant membership but invalidates role-dependent features. Hashes do not replace checks of historical lineup availability.

### 13.4. Admission Belongs to the Server

ModelResult admission uses a trusted registry: the particular model version, target definition, mode, perspective, feature version, support domain and current policy. A client “validated” flag, a correct hash or a textual explanation does not create permission. A hash establishes a content association; producer authenticity and usage authorization are checked separately.

An inadmissible family blocks only dependent estimates and actions. Independent observations, draft legality and verifiable conditions of an already accepted plan may remain available. Coverage and limitation reasons are retained with the result. Decision semantics are defined in [DECISION_METHODOLOGY.md](DECISION_METHODOLOGY.md); data checks are defined in [DATA_AUDIT.md](DATA_AUDIT.md).
