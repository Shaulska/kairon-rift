# Connected Synthetic Workflow API

This document describes the bounded first implementation. It uses a fictional two-map fixture and a custom global Fearless ruleset. It does not establish official tournament legality, real match knowledge, or a validated model.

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
- `replay`: `{session_id,cursor_game_ms,max_game_ms,checkpoints:[{game_ms,label}],revealed_events:[{event_id,game_ms,available_game_ms,label}],facts:{mid_priority:{value,missing_reason},river_vision:{value,missing_reason},objective_spawned:{value,missing_reason}},outcome_available:boolean}` or null. Public checkpoints identify disclosure times, not future outcomes.
- `recommendations`: entries with `{recommendation_id,revision,kind,goal,lifecycle,action_basis,action_text,reason_codes,withdrawal_reason,coach_response,latest_response_id,execution_status,context_ref,earliest_game_ms,latest_game_ms}`. `execution_status` remains `UNKNOWN` without separate evidence.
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
| POST /v1/workspaces/{workspace_id}/next-map | none | After review, start next draft with eligible pick history and proposed next plan; terminal series rejects transition |

The response value is `ACKNOWLEDGED`, `ACCEPTED`, `DEFERRED` or `REJECTED`. A fresh recommendation has a null `latest_response_id`. Send that value as `expected_response_id` (omission also means first decision). Each saved decision has a new ID. To revise it, send the latest ID from the snapshot with a new key. A stale ID returns `409 VERSION_CONFLICT` and preserves both decision and ledger. An exact retry returns its original receipt, including receipts created before the ID field existed. Coach-only writes preserve the game state version, immutable context and unknown execution status.

The first fixture uses 20 draft actions (ten picks, ten bans) and a fictional champion universe. Both teams' prior confirmed picks become unavailable; prior bans do not carry forward. The second fixture map ends the best-of-three rehearsal at two wins for the same fictional team.

Plan versions are independent of map numbers. Map 1 uses proposal version 1. The between-map proposal is version 2; locking the next draft archives that proposal and creates version 3 with a new origin context. Activation never rewrites an earlier proposal under the same version.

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

`GET /v1/catalog/champions` reads the cached current build. Historical reads require `scope=historical` and an admitted Data Dragon patch or pinned version. `GET /v1/catalog/images/{version}/{locale}/{filename}` serves an immutable verified PNG or a 404. All catalog metadata responses and errors carry `Cache-Control: no-store`. Successful versioned portraits carry `private, max-age=31536000, immutable`. These routes read the local cache. Only the explicit refresh CLI makes public network requests. [Catalog operation](VISUAL_FIRST_CANDIDATE.md)
