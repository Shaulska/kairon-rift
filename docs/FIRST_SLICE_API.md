# Connected Synthetic Workflow API

This document describes the bounded first implementation. It includes the original fictional two-map fixture and additional BO3/BO5 rehearsals under versioned custom global Fearless rules. It does not establish official tournament legality, real match knowledge, or a validated model.

The optional observer session has its own typed routes, admission gate and file-order cutoffs. [Local retrospective API](SOURCE_BACKED_COACHING.md)

## Local transport

The backend listens on loopback. All API requests use JSON. `POST /v1/workspaces` accepts `{"schema_version":"1.0","idempotency_key":"<client UUID>"}` and creates a workspace with the fixed local coach actor. `GET /v1/workspaces/{id}/snapshot` returns the current state. `GET /v1/demo/fixture` returns public synthetic catalog metadata only, never undisclosed future events or outcomes.

Every successful mutation returns the complete workspace snapshot. Every state-changing request after creation includes `schema_version`, `workspace_id`, `context_ref`, `expected_state_version`, and `idempotency_key`. The server resolves actor and permission; the client cannot supply them.

```json
{
  "schema_version": "1.0",
  "workspace_id": "workspace-id",
  "context_ref": {"immutable_context_id": "context-id", "context_hash": "sha256:..."},
  "expected_state_version": 0,
  "idempotency_key": "client-uuid"
}
```

## Snapshot shape

The response contains:

- `schema_version`, `workspace_id`, `synthetic: true`, `stage`: `DRAFT | PLAN | REPLAY | REVIEW | COMPLETE`.
- `context`: canonical DecisionContext; `context_ref`: its immutable reference.
- `series`: `{series_id, label, game_no, wins_required, teams:[{team_id,name,score}], completed_maps:[...]}`. Only confirmed maps enter this list.
- `ruleset`: `{ruleset_id,label,provenance,history_pick_restriction,history_ban_restriction}`.
- `draft`: `{draft_id,draft_version,locked,complete,actions:[{action_id,kind,acting_team_id,champion_id}],next_action:{kind,acting_team_id}|null,pool:[{champion_id,name,available,reasons:[string]}],picks:{team_id:[champion_id]},bans:[champion_id]}`. The pool always has the whole fictional catalog, including unavailable reasons.
- `plan`: `{plan_id,plan_version,lifecycle,title,series_intent,map_objectives,change_reason,originating_context_ref,activation}` or null. A plan proposal appears after draft lock and after a map transition. Activation is permitted after the next draft is locked.
- `replay`: `{session_id,cursor_game_ms,max_game_ms,checkpoints:[{game_ms,label}],revealed_events:[{event_id,game_ms,available_game_ms,label}],facts:{mid_priority:{value,missing_reason},river_vision:{value,missing_reason},objective_spawned:{value,missing_reason}},outcome_available:boolean,outcome_preview}` or null. Public checkpoints identify disclosure times, not future outcomes.
- `recommendations`: entries with `{recommendation_id,opportunity_id,revision,kind,goal,lifecycle,action_basis,action_text,reason_codes,withdrawal_reason,coach_response,latest_response_id,execution_status,context_ref,earliest_game_ms,latest_game_ms}`. `execution_status` remains `UNKNOWN` without separate evidence.
- `model_result`: `{status:"NO_RECOMMENDATION",estimate:null,reason_codes:["MODEL_NOT_VALIDATED"],message}`.
- `review`: `{map_id,game_no,winner_team_id,summary,accepted_options,observed_executions,lessons:[string]}` or null.
- `notice`: plain-language synthetic scope.

## Commands

| Route | Additional request fields | Behavior |
|---|---|---|
| POST /v1/drafts/{draft_id}/actions | `expected_draft_version`, `action:{kind,acting_team_id,champion_id}` | Validate and append one pick/ban atomically |
| POST /v1/drafts/{draft_id}/lock | `expected_draft_version` | Lock complete draft and create/refine proposed plan |
| POST /v1/plans/{plan_id}/activate | `expected_plan_version`, `selected_revision`, `originating_context_hash` | Explicit local-coach activation; starts replay at 00:00 |
| POST /v1/replay/sessions/{session_id}/commands | `command:"step"|"seek"|"reset"`, `cursor_game_ms` only for seek | Advance to next checkpoint or seek; backward seek/reset changes generation, branch stays stable |
| POST /v1/recommendations/{recommendation_id}/responses | `response`, nullable `expected_response_id` | Compare the prior decision ID and append the new response atomically |
| POST /v1/maps/{map_id}/review | none | Confirm disclosed fixture outcome; freeze review and update series score once |
| GET /v1/workspaces/{workspace_id}/reviews/{map_id} | none | Read the original successful map review receipt for this workspace and map |
| POST /v1/workspaces/{workspace_id}/next-map | optional `reserve_pick` | After review, start next draft with eligible pick history and proposed next plan; terminal series rejects transition |

The response value is `ACKNOWLEDGED`, `ACCEPTED`, `DEFERRED` or `REJECTED`. A new opportunity initially has a null `latest_response_id`. Send that value as `expected_response_id` (omission also means first decision). Each saved decision has a new ID. To revise it, send the latest ID from the snapshot with a new key. A stale ID returns `409 VERSION_CONFLICT` and preserves both decision and ledger. An exact retry returns its original receipt, including receipts created before the ID field existed. Coach-only writes preserve the game state version, immutable context and unknown execution status.

The first fixture uses 20 draft actions (ten picks, ten bans) and a fictional champion universe. Both teams' prior confirmed picks become unavailable; prior bans do not carry forward. The second fixture map ends the best-of-three rehearsal at two wins for the same fictional team.

Plan versions are independent of map numbers. Map 1 uses proposal version 1. The between-map proposal is version 2; locking the next draft archives that proposal and creates version 3 with a new origin context. Activation never rewrites an earlier proposal under the same version.

## Coach-authored series planning

Create a synthetic series from the preparation screen. The original fixture is the default. The scenario selector also offers BO3 A–C and BO5 A–F. To reproduce a full series, choose scenario A for its format. Select **Assess a series plan** before the first draft action. Enter the objective, win condition, priority, fallback and pick order. The offline example uses C07 as the required pick, C21 as the flexible pick and the river preparation window. Compare the branches, inspect the draft and later pools, choose **Lock all 20 actions**, then **Activate plan**. The marked option depends on the selected pick, the patch and the currently disclosed vision and mid-priority conditions.

- Workspace creation accepts an optional `fixture_id` such as `rehearsal-bo5-a`. Old workspaces resolve to the original fixture. The series projection identifies the configured maximum games, win target and remaining reachable game numbers. The fixture's private winner sequence stays behind the disclosure clock.
- `POST /v1/workspaces/{id}/assessment` uses the usual command envelope. `operation: ASSESS` takes the coach's `intent`. It creates a proposed version and compares two complete drafts from the same empty draft checkpoint. `operation: SELECT` takes `branch_id` of `primary` or `substitute`. The server validates and locks the selected draft in one transaction. Before selection, `operation: MANUAL_DRAFT` retains the submitted intent and releases individual picks and bans. All three operations use the workspace version, immutable context and idempotency checks.
- In `series_projection`, each hypothetical draft has its own simulated score and pick history. Its reachable-score conditions and both teams' pools are inspectable. `later_map_meta` separately counts reached fictional sample games with known pick records for a particular patch, ruleset, format, map number and starting score. It reports distinct reached, known, available and picked counts. Role fit and a win estimate remain unknown.
- A successful map review confirms the result, picks, score, cutoff and next-map pool in the same transaction. The receipt exposes that pool in `review.next_pool` for manual and assessed drafts. The list is empty once the series closes. At the win target the series enters terminal review. Otherwise, `revision_comparison` shows the proposed changes, their evidence and the resulting next pool. A later coach edit has its own attribution. `active_series_plan` retains the previous activation through draft selection. The new map uses its revision only after an explicit activation against the current context. The receipt for an identical retry preserves its original result.

The creation screen retains the pending request body and key in the tab until it receives the workspace ID. A retry after a lost response replays that body. Explicitly starting a different creation allocates a fresh key.

In the synthetic river window, `latest_game_ms` is the readiness deadline of 650,000 ms. `latest_start_game_ms` is 590,000 ms after subtracting the 60,000 ms lead time. The server admits an action at the exact last start with both prerequisites present. Each subsequent observation retains its own immutable context. A continuous action opportunity retains its ID and coach response across observations in the same map, plan version and generation. An interrupted prerequisite or rewind requires a fresh decision. Review counts the final acceptance once per opportunity in the confirmed generation.

At 20:00 the replay has no result preview. At 20:01 the disclosed completion event supplies the winner, map, disclosure time, current score and projected score. Only the review write changes confirmed history. Series review reads that stored receipt when the coach inspects an earlier map from the current draft.

The between-map comparison records the spent pick and its evidence separately from an available reserve candidate. Pool order supplies an unranked placeholder. The coach can choose or confirm a distinct available reserve when preparing the map. The resulting map plan starts as a proposal.

[Series and assessment fixtures](../fixtures/synthetic/README.md) · [HTTP workflow tests](../tests/backend/test_series_cycle.py)

### First Selection rehearsal

Choose **First Selection · Red picks first** to play a BO3 in which Ember opens on Red. Confirm map one and advance to see Aurora open on Red. Each draft rail shows the stable team, map side and pick priority. Confirmed picks remain attached to the selecting team and excluded for both teams under global Fearless. **First Selection · Draft priority unknown** lets the coach inspect the eligible pool while draft commands and plan comparison wait for an assigned actor.

Choose **First Selection · Map sides unknown** to rehearse the converse. Ember holds first pick and draft actions can proceed. The assessment withholds side-specific scouting until the map sides are known.

Workspace creation accepts `rehearsal-first-selection-bo3`, `rehearsal-first-selection-unresolved` and `rehearsal-first-selection-unknown-side`. The server returns the selection in `draft.selection` and records it with each confirmed map. Branch continuations carry their assumed selection, ruleset and assessment cutoff. The original profiles retain their fixed order. Existing idempotent responses retain their original payload. [HTTP acceptance cases](../tests/backend/test_first_selection.py)

## Conflicts and retained evidence

Errors follow `{error:{code,message,request_id,context_ref,recovery_hint,retryable}}`. Expected version and context mismatches return 409. Identical idempotency key/body returns its original response; conflicting reuse returns `IDEMPOTENCY_CONFLICT`. The key scope is local actor, operation, workspace, and key. A replay rewind never removes prior decision records. Undisclosed outcomes are not exposed in a snapshot.

PostgreSQL stores workspace state, immutable contexts, exact idempotent responses, and an append-only command snapshot ledger. Successful mutations lock the workspace row and commit all affected records together. The development profile retains these records without automatic expiry. A read or draft validation never advances the authoritative state.

The current replay projection contains only recommendations from the current execution generation whose creation cursor has been reached. A rewind retains older recommendations and responses in the audit store, while removing them from the current as-known-then projection. Review metrics count the current generation; a prior rehearsal's acceptance does not become current-pass execution or acceptance. Immutable context detail reads are explicit audit access, not implicit replay seeks.

Request JSON rejects duplicate keys, non-finite numbers, unknown fields, and boolean values where integer versions are required. The fixed local actor is guarded by loopback peer/host and origin checks. This is a local development profile, not shared authentication.

## Verification

Run `.venv/bin/python -m pytest tests/backend -q` from the repository after installing the pinned development dependencies. The suite starts real PostgreSQL using the local runtime helper and covers the connected two-map loop, draft races, idempotency, human plan activation, unavailable outcomes, rewind isolation, immutable contexts, review provenance, source manifest checkpoints, and an actual database process restart.

The canonical HTTP models live in `backend/rift_oracle/http_models.py`; generated TypeScript and JSON schemas are produced by the shared contract workflow. Full canonical recommendation records remain attached to their typed UI projections.

## Implementation boundary

The executable contract source and tests determine implementation coverage. The full specification also includes arbitrary sources, role constraints, source corrections, branch forks, asynchronous inference, and shared authorization; these are not implied by this slice.

## Local static reference catalog

In **Draft workspace → Preparation catalog → Patch 26.23 · Syndra E**, a coach can inspect Riot's verified base cooldowns and test the consequence for a fictional second cast. The read-only `GET /v1/catalog/patch-evidence` accepts the `PatchQuery` context. Reported tournament applicability requires independent assignment evidence. Public lookups neither ingest data nor change a workspace. [Sources and reproducible lookup](PATCH_CROSSWALK.md)

`GET /v1/catalog/champions` reads the cached current build. Historical reads require `scope=historical` and an admitted Data Dragon patch or pinned version. `GET /v1/catalog/images/{version}/{locale}/{filename}` serves an immutable verified PNG or a 404. All catalog metadata responses and errors carry `Cache-Control: no-store`. Successful versioned portraits carry `private, max-age=31536000, immutable`. These routes read the local cache. Only the explicit refresh CLI makes public network requests. [Catalog operation](VISUAL_FIRST_CANDIDATE.md)

## Timed archive observer

`POST /v1/retrospective/replay` accepts `source` of `SYNTHETIC` or `HISTORICAL`. It creates the local active session at cursor zero. Historical mode requires source-enabled admission. `GET /v1/retrospective/replay/{session}` returns the confirmed cursor, playback status, speed, source identity, perspective and latest admissible frame. `POST` to the same session accepts one `command` of `play`, `pause`, `speed_1` or `speed_2`. EOF and ERROR are terminal. Superseded session IDs return 409. All responses use no-store. [Playback and disclosure](SOURCE_BACKED_COACHING.md#timed-local-playback)

## Stage 2 opponent scouting and plan-assumption attachment

Read-only loopback endpoints serve point-in-time opponent scouting profiles from either a local precomputed SQLite store (`LOCAL_GRID_ARCHIVE`, opened read-only via `file:...?mode=ro` with `PRAGMA query_only = ON` when `--scouting-db` or `RIFT_SCOUTING_DB_PATH` is supplied) or the self-contained offline fixture (`SYNTHETIC_FIXTURE`, default for portable/CI/judge runs). All `/v1/scouting/*` responses and errors carry `Cache-Control: no-store`, remain loopback-only, and enforce `model_admission: "MODEL_NOT_ADMITTED"`.

- `GET /v1/scouting/teams` (optional `?as_of=...`) returns available teams, map/series counts, observed patch list, release date bounds, `default_as_of`, and explicit `source_mode` / `synthetic` provenance. When `as_of` is supplied, counts, patches, and release bounds filter strictly to `released_at + 24h < as_of` so post-cutoff series are never disclosed. Bare `YYYY-MM-DD` cutoffs are interpreted conservatively as `T00:00:00Z`.
- `GET /v1/scouting/profile?team_id=...&as_of=...&patch=...` enforces strict `AS_KNOWN_THEN` filtering (`released_at + 24h < as_of`) and returns four v0.17 axes: (1) P1 role-resolved champion pools and point-in-time Blind Pick % (`RESOLVED / BLIND / RESPONSE / FLEX_AMBIGUOUS / UNKNOWN`), (2) `0–10 min` First Dragon × Void Grubs (`OBSERVED_OBJECTIVE`) compared against matched-patch non-team peers at the identical cutoff with numerators, denominators, Wilson 95% intervals, and censoring bounds, (3) early river-entry proximity (`240–600 s` / `300–360 s`, strictly tagged `OBSERVER_SPATIAL_PROXY` and `TEAM_VISION_UNKNOWN`), and (4) bounded traceable episode references, exclusions, and `SPARSE_SUPPORT` warnings when eligible team-maps `< 5`. Missing observations remain `null` rather than coerced to zero.
- `POST /v1/workspaces/{id}/assessment` also accepts `operation: "ATTACH_SCOUTING"` with a dated `scouting_finding` (`finding_id`, `team_id`, `team_name`, `as_of`, `cutoff`, `axis`, `evidence_basis`, `visibility`, `source_mode`, `summary`, `target_assumption`, `decision_effect: "CONFIRMS" | "CHALLENGES" | "REOPENS"`, `denominator`), as well as optional `attached_scouting_findings` on `operation: "ASSESS"`. Attached findings persist on `WorkspaceSnapshot.attached_scouting_findings` and flow into proposed plan assumptions and evidence IDs without ever auto-activating a plan. Attaching findings is permitted in `DRAFT` and `PLAN` stages only and returns `422 ILLEGAL_ACTION` once a map enters `REPLAY`, `REVIEW`, or `COMPLETE`. [Scouting tests](../tests/backend/test_scouting_profile.py)

## Stage 3 shadow draft-range (M02_L2_cond), 5! flex & dual pool_basis

Read-only loopback `GET /v1/workspaces/{workspace_id}/draft-range` (`Cache-Control: no-store`, query param `top_k` in `1..10` defaulting to `5`) scores the current draft turn's server-validated legal champion pool `C_i` using a pure-Python stdlib (`math`) implementation of the 10-feature conditional multinomial logit `M02_L2_cond` (`backend/rift_oracle/draft_range.py`, zero `numpy`/`scipy`/`catboost` runtime dependency) plus exact `5!` flex role assignment (`backend/rift_oracle/adapters/grid/roles.py:resolve_flex`).

- **Two runtime data modes:** `SYNTHETIC_FIXTURE` (default for portable/CI/judge runs; deterministic self-contained 10-weight profile and fictional legal pool) and `LOCAL_GRID_ARCHIVE` (explicit `--m02-frozen-dir` / `RIFT_M02_FROZEN_DIR` loading frozen starter `kr-grid-02-frozen/` weights verified against `checksums.json` alongside `+24 h` embargoed counts from read-only `scouting_stage02.sqlite`). Synthetic workspaces always evaluate and report `SYNTHETIC_FIXTURE` (`synthetic: true`) even when the service is configured with `LOCAL_GRID_ARCHIVE`, and zero-support `LOCAL_GRID_ARCHIVE` queries surface an explicit `ZERO_ARCHIVE_SUPPORT_UNIFORM_FALLBACK` limitation.
- **Dual `pool_basis` provenance & status:** `GET /v1/workspaces/{workspace_id}/draft-range`, `WorkspaceSnapshot.series_projection`, and `WorkspaceSnapshot.assessment` propagate explicit `pool_basis` (`OFFICIAL_VERIFIED` vs `PATCH_POOL_MINUS_FEARLESS`) and `pool_basis_caveats` (`["DISABLEMENTS_UNVERIFIED"]` whenever official tournament disablements are not verified). Status distinguishes `ACTIVE_TURN`, `EMPTY_LEGAL_POOL`, `PRIORITY_UNRESOLVED`, and `DRAFT_COMPLETE`. Probabilities strictly normalize over legal `C_i` (`|sum(p) - 1.0| <= 1e-12`, zero mass on banned, picked, or Fearless-carried-over champions, clamped to `[0, 1]` after assertion) and emit explicit `other_mass = 1 - sum(top_k)` and `other_count`.
- **Governance & coach authority:** Every response carries `model_id: "M02_L2_cond"`, `serving_admission: "MODEL_NOT_ADMITTED"`, `shadow_status: "OFFLINE_PROSPECTIVE_CANDIDATE_PENDING_G0_G8"`, per-team `5!` flex marginals (`status: "RESOLVED" | "FLEX_AMBIGUOUS" | "UNKNOWN"`, `entropy_bits`, `unassigned_mass`), and an explicit `m01_map_win` abstention block (`status: "ABSTAIN"`, `serving_admission: "MODEL_NOT_ADMITTED"`, `reason_code: "KR_GRID_03_AWAITING_SEALED_HOLDOUT"`, `estimate: null`). Clicking a candidate in Draft Workspace only populates Candidate preview; nothing auto-picks or auto-locks.
- **Archival legacy scorer:** `backend/rift_oracle/stage01_model.py` (`Stage01Scorer`, `kr-grid-01-v1`) is marked `ARCHIVAL_SUPERSEDED` while keeping `/v1/retrospective/map-strength` backward-compatible for `scripts/check_stage01_integration.py`; active Stage 2–3 coaching flows never consume `kr-grid-01-v1`. [Stage 3 draft-range tests](../tests/backend/test_draft_range_stage03.py)

## Stage 4 shared browser workspace (opt-in staff auth, team/role isolation & URL sync)

The default local runtime preserves `LOCAL_LOOPBACK` single-user behavior (`actor_id="local-coach"`, `role="COACH"`, `team_id=null`) with zero login friction or breaking changes to loopback tooling. Opt-in `SHARED_STAFF` mode is enabled via `create_app(..., staff_auth=...)`, `scripts/dev.py --shared-auth-config <path>`, or `RIFT_SHARED_AUTH_JSON` (fail-closed `ValueError` on duplicate, weak `<16`-char, or empty tokens). Non-loopback `--host` bindings require shared authentication; `RIFT_ALLOWED_HOSTS` and `RIFT_ALLOWED_ORIGINS` enforce an explicit allowlist (wildcard `*` rejected).

- **Authentication & session endpoints (`Cache-Control: no-store`):**
  - `GET /v1/auth/me` returns `AuthStatusResponse` (`auth_mode`, `authenticated`, `principal`, `allowed_operations`).
  - `POST /v1/auth/session` exchanges a staff access token (`Authorization: Bearer` or JSON `token`) validated via constant-time SHA-256 `secrets.compare_digest` for an HMAC-SHA256 signed `HttpOnly`, `SameSite=Lax` cookie (`kairon_staff_session`). Tokens are never echoed in responses, logs, or browser storage.
  - `POST /v1/auth/logout` clears the session cookie (`Max-Age=0`).
  - All `/v1/*` routes emit `Cache-Control: no-store` except successful `200` immutable versioned portraits under `/v1/catalog/images/*`.
- **Team isolation & server-authoritative role checks:** Workspaces created in `SHARED_STAFF` mode bind `rift_workspaces.owner_team_id = principal.team_id`, and `rift_decision_ledger` records `actor_id` and `actor_role`.
  - Unauthenticated calls to workspace or scouting routes return `401 UNAUTHENTICATED`.
  - Cross-team access on any workspace-scoped route returns `403 FORBIDDEN_TEAM` without disclosing target team state.
  - **`COACH`:** all reads and all mutations.
  - **`ANALYST`:** all reads plus team-scoped `POST /v1/workspaces`, `POST /v1/drafts/validate`, and `POST /v1/workspaces/{id}/assessment` (`ASSESS` / `ATTACH_SCOUTING`). Blocked (`403 FORBIDDEN_ROLE`) on `draft.action`, `draft.lock`, `plan.activate`, `replay.command`, `coach.response`, `map.review`, `series.next_map`, and `SELECT_BRANCH`.
  - **`VIEWER`:** reads only; all mutations return `403 FORBIDDEN_ROLE`.
- **Per-actor idempotency, URL sync & concurrency (`PA36`, `PA39`):** Idempotency namespaces key on `(actor_id, operation, workspace_id, idempotency_key)` so concurrent staff never collide on keys, while optimistic concurrency (`expected_state_version` + `context_ref`) returns `409 VERSION_CONFLICT` / `STALE_CONTEXT` on racing writes. The React client syncs `?workspace=<id>`, polls snapshots every 3 s while visible in `SHARED_STAFF` mode, refreshes on `online` / `visibilitychange`, surfaces non-destructive `409` recovery, and disables Coach-only controls with `"Coach authority required"` hints for `ANALYST`/`VIEWER`. [Stage 4 backend tests](../tests/backend/test_stage04_shared_workspace.py) · [Concurrency harness](../scripts/check_stage04_concurrency.py) · [3-context UI check](../scripts/check_stage04_shared_ui.mjs)

## Stage 5 real-telemetry plan monitor, 10 s / 2 s spatial windows & review-to-next-draft loop

Stage 5 connects `MacroExtractor` (`backend/rift_oracle/adapters/grid/macro_extract.py`) directly into replay monitoring and between-map review (`PA37`, `PA38`, `ADR-012`), supporting both the deterministic offline `SYNTHETIC_FIXTURE` stream (default) and optional pinned `LOCAL_GRID_ARCHIVE` `.jsonl.zst` files (`scripts/dev.py --source-root <path>` / `RIFT_MONITOR_SOURCE_ROOT`, strictly prefix-bounded, zero raw archive/team/player IDs exposed). All endpoints enforce Stage 4 `SHARED_STAFF` auth (`401 UNAUTHENTICATED`, `403 FORBIDDEN_TEAM`, `403 FORBIDDEN_ROLE`) and `Cache-Control: no-store`, while preserving `LOCAL_LOOPBACK` backward compatibility.

- **`GET /v1/workspaces/{workspace_id}/monitor`** (optional `?as_of_seconds=<int>&include_correction=<bool>&perspective_kind=OBSERVER|TEAM`):
  - Returns a 10 s downsampled overview timeline (`frame_slice(..., step_seconds=10)`), the active `MacroTimingWindow` (`NOT_STARTED | OPEN | CLOSED | INVALIDATED | UNKNOWN`) with `earliest_game_ms`, `latest_feasible_start_ms`, `ready_deadline_ms`, `changed_prerequisite`, `consequence`, and `fallback`, plus prerequisite evaluations with strict provenance (`OBSERVER_SPATIAL_PROXY` + `TEAM_VISION_UNKNOWN` for river/pit proximity, `Control Ward` purchases, and `-r` ultimate cast proxies; `OBSERVED_OBJECTIVE` for direct Void Grub / Drake kills and timers).
  - Enforces strict honesty contracts: missing ward-placement evidence yields `status: "UNKNOWN"` (`reason_code: "TEAM_VISION_UNKNOWN"`) and is never marked satisfied; `scrim_admission_status: "SCRIM_FEED_NOT_PROVISIONED"`; `m08_dynamic_win: { status: "ABSTAIN", estimate: null, serving_admission: "MODEL_NOT_ADMITTED", reason_code: "M08_MODEL_NOT_ADMITTED" }`.
  - Records immutable episode marks (`AS_KNOWN_THEN`) binding `plan_id`, `plan_version`, `game_clock_seconds`, `source_cursor`, and `original_evidence`; when a late reversal/correction arrives after the original cutoff, `original_evidence` remains verbatim and the update is attached separately under `later_correction`.
  - Enforces `PA37` perspective isolation via `filter_for_perspective`: under `perspective_kind=TEAM`, observer-only enemy coordinates, enemy ward purchases, enemy ultimate casts, and unseen NPC timers are stripped and listed under `redacted_observer_fields` (`OBSERVER_ONLY_REDACTED`) so observer-only information never leaks into `TEAM` advice or exports.
- **`GET /v1/workspaces/{workspace_id}/monitor/window-detail`** (`?start_seconds=<int>&end_seconds=<int>&perspective_kind=OBSERVER|TEAM`):
  - Loads on-demand 2 s positional/NPC detail frames (`frame_slice(..., step_seconds=2)`) bounded strictly to `end_seconds - start_seconds <= 120` (wider spans return `422 WINDOW_SPAN_TOO_LARGE`), keeping default monitoring lightweight while preserving fine-grained spatial inspection around active objective windows.
- **`POST /v1/workspaces/{workspace_id}/review/adapt`** (`COACH` or `ANALYST`; `VIEWER` blocked with `403 FORBIDDEN_ROLE`; permitted only during `REVIEW` stage):
  - Links a specific monitor `mark_id` and `alternative_id` to a proposed next-map plan revision (`status: "PROPOSED"`) and structured `plan_diff` (before/after objective focus, prerequisite threshold, and fallback).
  - **Never auto-activates:** explicit `POST /v1/plans/{plan_id}/activate` by `COACH` is required during `REVIEW` (activating the revised plan in place without advancing stage); once activated, `POST /v1/workspaces/{workspace_id}/next-map` carries the activated revision into Map 2 Draft as `WorkspaceSnapshot.carried_adaptation` (unactivated proposals are dropped), syncing to authorized team staff in `SHARED_STAFF` mode (`PA38`). [Stage 5 backend tests](../tests/backend/test_stage05_plan_monitor.py) · [Stage 5 UI check](../scripts/check_stage05_monitor_ui.mjs)

## Stage 6 grounded strategic agent (deterministic Q&A, claim verification & prompt-injection resistance)

Stage 6 connects Stages 2–5 (`ScoutingService`, `DraftRangeService`, `PlanMonitorService`, `assessment`, `series_projection`, and `domain`) into one strictly read-only, deterministic Q&A and explanation service (`backend/rift_oracle/strategic_agent_models.py`, `backend/rift_oracle/strategic_agent.py`; `STRATEGIC_AGENT.md` §1–§14, `AG01–AG19`, `ADR-012`, `PA20`, `PA24–PA27`) with zero external LLM network calls or new runtime dependencies.

- **`POST /v1/workspaces/{workspace_id}/agent/ask`** (`workspace.read` — authorized `COACH`, `ANALYST`, and `VIEWER` in `SHARED_STAFF` mode; `401 UNAUTHENTICATED` without auth, `403 FORBIDDEN_TEAM` across teams; `Cache-Control: no-store`; zero state mutation):
  - Accepts `AgentAskRequest` (`schema_version: "1.0"`, `question` `1..500` chars, `expected_state_version`, `context_ref`, optional `focus: "AUTO" | "DRAFT_BRANCH" | "TIMING_WINDOW" | "SCOUTING" | "REVIEW_ADAPTATION"`, optional `as_of_seconds`, optional `include_correction`, optional `perspective`).
  - **Strict context & generation binding (`AG01`, `AG04`):** verifies `expected_state_version` and `context_ref` (`immutable_context_id` + `context_hash`, which includes replay `generation_id`). Any mismatch returns `409 STALE_CONTEXT` (or structured `ABSTAIN_STALE_CONTEXT` via the service helper `allow_stale_abstain=True`) rather than answering from superseded state.
  - **Deterministic routing & grounded evidence assembly:** routes questions without following instructions embedded in question or evidence text (`AG10`) across four evidence domains (`DRAFT_BRANCH`, `TIMING_WINDOW`, `SCOUTING`, `REVIEW_ADAPTATION`) and explicit refusal intents (`UNSUPPORTED_FORECAST`, `UNSUPPORTED_ACTION`, `PROMPT_INJECTION`). Returns `AgentAnswerResponse` with plain coach summary, 6 structured sections (`what_changed`, `plan_impact`, `available_option`, `condition_or_deadline`, `alternative`, `unknowns_and_limitations`), `citations` (`source_module`, `evidence_basis`, `pool_basis`, `visibility_basis`, `as_of`, `immutable_values`), `evidence_ids`, `pool_basis` + `pool_basis_caveats`, `serving_admission: "MODEL_NOT_ADMITTED"`, `verification`, `coach_authority_notice`, `abstain_reason_codes`, and `limitations`.
  - **Honest abstentions & `PA37` perspective isolation:** requests for win-rate percentages or victory guarantees abstain with `MODEL_NOT_ADMITTED` and `CAUSAL_CLAIM_PROHIBITED`; enemy ward-placement / fog-of-war questions abstain (`ABSTAIN_MISSING_EVIDENCE`, `TEAM_VISION_UNKNOWN`); official tournament disablement guarantees abstain (`DISABLEMENTS_UNVERIFIED`); embedded mutation/prompt-injection instructions abstain (`PROMPT_INJECTION_IGNORED`, `COACH_AUTHORITY_REQUIRED`) with zero state mutation. Under `perspective.kind = "TEAM"`, timing-window citations and prose strictly exclude observer-only enemy coordinates, enemy ward purchases, enemy ultimate casts, and unseen NPC timers (`OBSERVER_ONLY_REDACTED`).
  - **Computation vs. language separation (`AG09`, `AG18`, `PA20`):** defaults to `UnavailableRephraser` (`language_mode: "DETERMINISTIC_TEMPLATE"`). An injected `LanguageRephraser` may propose rephrased prose, which must pass deterministic `verify_candidate_prose` (`ClaimVerifier`) checking numeric grounding (`UNGROUNDED_NUMBER`), spatial-proxy honesty (`PROVENANCE_VIOLATION_SPATIAL_PROXY`), pool-basis honesty (`PROVENANCE_VIOLATION_POOL_BASIS`), causal/guarantee & unadmitted-model prohibition (`PROHIBITED_CAUSAL_OR_GUARANTEE_CLAIM`, `UNADMITTED_MODEL_CLAIM`), team/side consistency (`TEAM_SIDE_MISMATCH`), `TEAM` redaction integrity (`PERSPECTIVE_REDACTION_VIOLATION`), and coach authority (`UNAUTHORIZED_ACTIVATION_CLAIM`). Any rephraser error or verifier rejection logs reason codes and falls back cleanly to the deterministic template (`language_mode: "DETERMINISTIC_FALLBACK"`, `fallback_used: true`). [Stage 6 backend tests](../tests/backend/test_stage06_strategic_agent.py) · [Stage 6 UI check](../scripts/check_stage06_agent_ui.mjs)

## Stage 7 autonomous ops health, patch refresh, gated registry & paired H06 kit

Stage 7 adds persistent SQLite-backed operational intake, versioned patch analysis, a `G0–G8` gated model registry (`backend/rift_oracle/ops_models.py`, `backend/rift_oracle/ops_runner.py`, `scripts/ops_daemon.py`), clean-host operator setup & recovery documentation ([OPERATOR_GUIDE](OPERATOR_GUIDE.md)), and the pre-registered paired `H06` decision-evaluation kit ([H06_EVALUATION_PROTOCOL](H06_EVALUATION_PROTOCOL.md), `backend/rift_oracle/h06_cases.py`, `scripts/check_stage07_h06_harness.py`) with zero new runtime dependencies.

- **`GET /v1/ops/health`** (`response_model=OpsHealthResponse`, `Cache-Control: no-store`, enforces `workspace.read` — `401 UNAUTHENTICATED` without auth in `SHARED_STAFF`, `200` for authorized `COACH`/`ANALYST`/`VIEWER` and in `LOCAL_LOOPBACK`):
  - Backed by `<ops-state-dir>/ops_state.sqlite` (`0o600` permissions) when configured via `create_app(..., ops_state_dir=...)`, `scripts/dev.py --ops-state-dir`, or `RIFT_OPS_STATE_DIR`, and returns a truthful `UNCONFIGURED` default when omitted (never discloses secrets, tokens, private GRID IDs, or raw local filesystem paths).
  - Surfaces feed cursors, freshness age, admitted/quarantined/duplicate-skipped counts, patch sync & pending bindings (`PENDING_LATE_DDRAGON`, `PENDING_UNKNOWN_TOURNAMENT_PATCH`, `PENDING_HOTFIX`), versioned model lifecycle entries (`PROPOSED | EXPERIMENTAL | VALIDATED_FOR_SPECIFIC_USE | RETIRED`), active operational alerts (`RATE_LIMITED_429`, `AUTH_EXPIRED_401`, `NETWORK_DROP`, `STALE_STATE`, `QUARANTINED_INPUT`, `UNKNOWN_TOURNAMENT_PATCH`, `LATE_DATA_DRAGON_RELEASE`, `GATE_REJECTED`), and explicit honest status stamps (`unattended_24h_soak_status: "PENDING_DEPLOYMENT"`, `serving_admission_summary: "MODEL_NOT_ADMITTED"`, `scrim_admission_status: "SCRIM_FEED_NOT_PROVISIONED"`, `m08_serving_admission: "M08_MODEL_NOT_ADMITTED"`). [Stage 7 backend tests](../tests/backend/test_stage07_ops_and_h06.py) · [Ops recovery harness](../scripts/check_stage07_ops_recovery.py) · [H06 harness](../scripts/check_stage07_h06_harness.py)

## Phase A1 research and staff briefs

Both operations require an authenticated principal with `workspace.read`. They use the existing loopback identity or shared staff session and return `Cache-Control: no-store`, including errors. Neither operation mutates coaching state, trains a model or contacts a provider.

### GET /v1/research/runs

`ResearchRunsResponse` separates curated `runs` from the local `registry_models` and `promotion_decisions`. Each archive row identifies its source, split, dataset, features, baseline, calibration, coverage, limits and reason for withholding serving. The WF-092 and WF-102 rows use the WF-092 shadow G0–G8 checklist. Other rows use the research protocol. `PASS_OFFLINE` and `FAIL_OFFLINE` describe the named experiment only. `NOT_REPORTED` leaves an unreported gate undecided. The M08 row documents runtime abstention. It has no experiment results.

The historical WF-092 row preserves its original open findings. The [WF-102 audit](audits/GRID_M02_G4_G6_AUDIT.md) records G4 FAIL_OFFLINE on bans and G6 PASS_OFFLINE on the opened WF-088 data. G8 stays OPEN pending H06 and owner sign-off. Workspace serving stays locked at `MODEL_NOT_ADMITTED` and `M08_MODEL_NOT_ADMITTED` regardless of registry history. The archive requires a code update when new evidence is accepted. Without an ops runner, `registry_status` is `UNCONFIGURED` with empty lists. A configured runner with no database returns `CONFIGURED` with empty lists. Registry reads use SQLite read-only connections and omit diagnostic payloads. A read failure returns `503 SOURCE_UNAVAILABLE`.

### POST /v1/workspaces/{workspace_id}/export

An authorized coach, analyst or viewer can request a staff brief from the current workspace. Cross-team reads return `403 FORBIDDEN_TEAM`. Missing workspaces return `404 NOT_FOUND`. A minimal request uses the safe TEAM default.

```json
{"scope": "FULL_BRIEF", "format": "MARKDOWN"}
```

- `WorkspaceExportRequest` version `1.0` requires `PLAN`, `DECISION_REVIEW` or `FULL_BRIEF` and `MARKDOWN` or `PRINT_HTML`. The response includes `schema_version`, `export_id`, `context_hash`, `format` and server-rendered `content`. The browser downloads the returned Markdown or prints the escaped HTML in a script-disabled frame. Save as PDF uses the browser print facility.
- PA19 rejects `include_raw_payload`, `include_observer_only_telemetry` and `perspective_kind: OBSERVER` with `403 POLICY_DENIED` and a recovery hint. Connected rehearsal contexts currently authorize only `TEAM` with `synthetic-team-visible` visibility. No access upgrade follows from a request flag.
- PA37 uses the TEAM monitor projection, then selects status fields only. Observer telemetry, raw evidence, internal identifiers from the source, free-form monitor summaries and derived objective deadlines are excluded. Embedded scouting assumptions are withheld together when their individual visibility cannot be established. Coach-authored notes are included as text. Check those notes for sensitive content before sharing.
- `include_monitor` defaults to true. Optional nonnegative integer `as_of_seconds` applies only to the monitor. The default follows the replay cursor or review boundary. Invalid values return 422. The export separately labels the current workspace state, plan lifecycle, active series version, decision receipts and confirmed results. An earlier monitor cutoff does not rewind the workspace. `include_correction` defaults to false. When enabled, corrections disclosed by the monitor cutoff appear in a separate addendum. Omitting the monitor also omits its cutoff and addendum.

Verification uses `tests/backend/test_phase_a1_research_and_export.py` and `node scripts/check_phase_a1_ui.mjs` after the frontend build. These checks exercise technical behavior on synthetic workspaces. Coach effectiveness and causal benefit remain unmeasured.

## Phase A2 patch horizons and optional language transport

### GET /v1/patch-regimes

Requires `workspace.read` and returns `Cache-Control: no-store`. The service reads the same local ops database as `GET /v1/ops/health`. Both expose `active_regime`. With no database, the regime endpoint returns `configured=false`, empty `regimes`, and null active regime and default floor. An unreadable store returns `503 SOURCE_UNAVAILABLE`.

The response includes `regimes` in descending numeric order, `default_floor_policy=LATEST_MAJOR_REGIME_RESET`, `default_from_patch`, `pre_reset_status=PRE_RESET_ARCHIVAL` and `model_regime_status` for the frozen M02 starter domain and registered model versions. A compatibility flag cannot admit a model. Serving remains `MODEL_NOT_ADMITTED`.

The writer classifies each registered snapshot as `MINOR_BALANCE` by default. Season launches ending in `.1` or `.01` open a `MAJOR_REGIME_RESET` unless overridden at registration. For example, registering build `27.01.1` opens `2027-S1`, selects floor `27.01` and emits a `MAJOR_REGIME_RESET_OPENED` warning. This is a registration rule, independent of calendar date. An operator can classify a mid-season patch via `PatchAnalyzer.register_patch_regime`. A `MID_SEASON_SHIFT` retains the existing floor. A major overhaul opens a new boundary. Repeated builds and late historical snapshots cannot roll back the active floor.

### GET /v1/scouting/profile and draft range

`from_patch` is an optional inclusive numeric lower bound, applied together with optional exact `patch` and the strict `released_at + 24h < as_of` embargo. Malformed patch inputs return `422 INVALID_SCHEMA`. With no explicit horizon the active reset is the lower bound. Without a reset all previously eligible patches remain available. Teams and patch choices stay discoverable at the selected cutoff.

For example, with `27.01` active, selecting `from_patch=16.22` sets `regime.crosses_regime_reset_boundary` and adds `CROSSES_REGIME_RESET_BOUNDARY` to `regime.warnings`. Read `effective_from_patch`, `pre_reset_maps`, `active_era_maps` and `pre_reset_excluded_maps` before comparing tendencies. Counts refer to the selected team. Earlier episodes carry `archival_status=PRE_RESET_ARCHIVAL`. The same horizon constrains role pools, bans, objective and spatial comparisons. An empty cohort produces no findings. Horizon-specific findings keep separate identities and preserve scope in their summaries when attached to a plan.

`GET /v1/workspaces/{workspace_id}/draft-range` adds `regime_admission_status`. For an unpinned or current-era query with a pre-reset model, `MODEL_NOT_ADMITTED_NEW_REGIME` yields `status=REGIME_WITHHELD`, no candidates, null probability totals and no historical role priors. The legal pool remains available for manual decisions. A historical numeric pin before the floor retains its existing shadow behavior. Synthetic fixture labels do not establish a numeric patch pin. Reset registration never rewrites saved workspaces, replays or `AS_KNOWN_THEN` cutoffs.

### Optional language rephrasing for agent questions

The server resolves configuration when creating the app. An explicit `language_rephraser` takes precedence. Leave this disabled unless the selected provider is authorized to receive the coaching evidence.

| Server variable | Behavior |
|---|---|
| `RIFT_LLM_PROVIDER` | Unset, empty, `none` or `disabled` uses the offline `DETERMINISTIC_TEMPLATE`. Supported opt-ins are `openai_compatible` and `gemini`. |
| `RIFT_LLM_BASE_URL` | Defaults to `https://api.openai.com/v1` or `https://generativelanguage.googleapis.com` respectively. HTTP is allowed only on localhost, 127.0.0.1 or ::1. Embedded credentials, redirects, query strings and fragments are rejected. |
| `RIFT_LLM_MODEL` | Required when enabled. Use the model name without the Gemini `models/` prefix. |
| `RIFT_LLM_API_KEY` | Required remotely, optional on loopback. Sent only in the Authorization Bearer header or Gemini x-goog-api-key header. Keep it in the server environment. |
| `RIFT_LLM_TIMEOUT_SECONDS` | Default 5 seconds, clamped to 0.5–15 seconds per socket operation. |

Only the grounded template, sections, citation summaries and immutable values, pool basis, perspective and admission status are sent. The raw question is omitted. TEAM redaction precedes transport. Abstentions skip transport. The client reads at most 32 KiB and rejects a saturated buffer. Invalid configuration, transport errors, invalid output or ClaimVerifier rejection preserve the structured card with `DETERMINISTIC_FALLBACK` and `fallback_used=true`. Automated checks cover known claim patterns. Coach review remains essential for free-form language.

Verification uses `tests/backend/test_phase_a2_llm_rephraser.py` (loopback only), `tests/backend/test_phase_a2_patch_regimes.py` and `node scripts/check_phase_a2_ui.mjs` (synthetic reset and staff sessions). These checks establish technical behavior for PA20, AG09, AG18 and PA41. PA24–PA27 and H06 coaching effectiveness remain separate evaluation gates.
