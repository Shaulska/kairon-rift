# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""PostgreSQL transactions, immutable contexts, and exact idempotent responses."""
from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb

from .adapters.riot_catalog import DEFAULT_CACHE
from .auth import LOCAL_PRINCIPAL, StaffPrincipal, require_operation, require_team_access
from .fixture import DEFAULT_FIXTURE
from .scouting import ScoutingService
from .domain import (
    DomainError, TRANSITIONS, context_reference, current_context, digest,
    new_manual_state, new_state, restore_open_replay, snapshot, seed_cloud9_practice,
    fill_practice, detach_practice,
)


def _project_workspace(value: dict, principal: StaffPrincipal, *, ledger: bool = False) -> dict:
    """Project freshly decoded state and ledger snapshots, including embedded plan copies."""
    if principal.auth_mode == "LOCAL_LOOPBACK" or principal.role in ("COACH", "ANALYST"):
        return value

    # Preserve the persisted calculation identity when hiding inputs to its digest.
    # Ledger snapshots already have their own immutable context and reference.
    if not ledger:
        value["_viewer_snapshot_hash"] = current_context(value)["snapshot_hash"]

    # Activated plans copy scouting summaries into assumptions and evidence IDs.
    # Remove those copies too, including older revisions with withdrawn findings.
    def redact(node):
        if isinstance(node, list):
            for child in node:
                redact(child)
        elif isinstance(node, dict):
            has_scouting = bool(node.get("attached_scouting_findings")) or any(
                str(item).startswith("scout:") for item in node.get("evidence_ids") or []
            )
            for key, child in node.items():
                if key in {"staff_action_history", "map_notes", "carried_notes", "attached_scouting_findings"}:
                    node[key] = []
                elif key == "draft_rationale":
                    node[key] = None
                elif key == "assumptions" and has_scouting:
                    # Stored assumptions are untyped prose. Do not guess which strings are safe.
                    node[key] = []
                elif key == "evidence_ids" and isinstance(child, list):
                    node[key] = [item for item in child if not str(item).startswith("scout:")]
                elif key == "role_tasks":
                    node[key] = [t for t in child or [] if t.get("audience") == "PLAYER_VISIBLE"
                                 and t.get("revoked_at") is None]
                else:
                    redact(child)

    redact(value)
    return value


class Store:
    def __init__(self, database_url: str, *, scouting: ScoutingService | None = None, catalog_path: Path = DEFAULT_CACHE):
        self.database_url = database_url
        self.scouting = scouting
        self.catalog_path = catalog_path

    def connect(self):
        return psycopg.connect(self.database_url, connect_timeout=5)

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS rift_clash_riot_links (
                    link_id TEXT PRIMARY KEY,
                    auth_mode TEXT NOT NULL, team_scope TEXT NOT NULL, owner_actor_id TEXT NOT NULL,
                    role TEXT NOT NULL CHECK (role IN ('TOP','JUNGLE','MIDDLE','BOTTOM','SUPPORT')),
                    platform TEXT NOT NULL, riot_game_name TEXT NOT NULL, riot_tag_line TEXT NOT NULL,
                    puuid_hash TEXT NOT NULL, puuid_value TEXT NOT NULL,
                    consent_confirmed BOOLEAN NOT NULL CHECK (consent_confirmed = TRUE),
                    consent_recorded_at_utc TIMESTAMPTZ NOT NULL,
                    summary_json JSONB NOT NULL,
                    synced_at_utc TIMESTAMPTZ NOT NULL, expires_at_utc TIMESTAMPTZ NOT NULL,
                    UNIQUE (auth_mode, team_scope, role),
                    UNIQUE (auth_mode, team_scope, puuid_hash)
                );
                CREATE INDEX IF NOT EXISTS rift_clash_riot_expiry ON rift_clash_riot_links(expires_at_utc);
                CREATE TABLE IF NOT EXISTS rift_users (
                    user_id TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL,
                    email_verified BOOLEAN NOT NULL DEFAULT FALSE, google_sub TEXT UNIQUE,
                    password_hash TEXT, display_name TEXT NOT NULL,
                    created_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(), status TEXT NOT NULL DEFAULT 'ACTIVE'
                );
                CREATE TABLE IF NOT EXISTS rift_team_memberships (
                    team_id TEXT NOT NULL, user_id TEXT NOT NULL REFERENCES rift_users,
                    role TEXT NOT NULL CHECK (role IN ('COACH','ANALYST','VIEWER')),
                    joined_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(), status TEXT NOT NULL DEFAULT 'ACTIVE',
                    PRIMARY KEY (user_id, team_id)
                );
                -- Apply the same checks to existing Phase B1 databases and new installations.
                DO $$
                BEGIN
                    IF NOT EXISTS (SELECT FROM pg_constraint WHERE conrelid = 'rift_users'::regclass
                                   AND conname = 'rift_users_status_check') THEN
                        ALTER TABLE rift_users ADD CONSTRAINT rift_users_status_check
                            CHECK (status IN ('ACTIVE', 'DISABLED'));
                    END IF;
                    IF NOT EXISTS (SELECT FROM pg_constraint WHERE conrelid = 'rift_team_memberships'::regclass
                                   AND conname = 'rift_team_memberships_status_check') THEN
                        ALTER TABLE rift_team_memberships ADD CONSTRAINT rift_team_memberships_status_check
                            CHECK (status IN ('ACTIVE', 'DISABLED'));
                    END IF;
                END $$;
                CREATE TABLE IF NOT EXISTS rift_auth_oidc_states (
                    state TEXT PRIMARY KEY, nonce TEXT NOT NULL, code_verifier TEXT NOT NULL,
                    return_to TEXT NOT NULL, expires_at_utc TIMESTAMPTZ NOT NULL
                );
                CREATE INDEX IF NOT EXISTS rift_oidc_expiry ON rift_auth_oidc_states(expires_at_utc);
                CREATE TABLE IF NOT EXISTS rift_roster_comfort_overrides (
                    override_id TEXT PRIMARY KEY, auth_mode TEXT NOT NULL,
                    scope TEXT NOT NULL CHECK (scope IN ('PERSONAL','TEAM')),
                    owner_user_id TEXT NOT NULL, owner_team_id TEXT,
                    CHECK ((scope='PERSONAL' AND owner_team_id IS NULL) OR
                           (scope='TEAM' AND owner_team_id IS NOT NULL)),
                    player_slot TEXT NOT NULL CHECK (player_slot IN ('TOP','JUNGLE','MIDDLE','BOTTOM','SUPPORT')),
                    player_label TEXT NOT NULL DEFAULT '', champion_id TEXT NOT NULL,
                    comfort_tier TEXT NOT NULL CHECK (comfort_tier IN ('SIGNATURE','COMFORT','PRACTICING','AVOID')),
                    coach_weight_delta REAL NOT NULL CHECK (coach_weight_delta BETWEEN -1.0 AND 1.0),
                    note TEXT NOT NULL DEFAULT '', author_user_id TEXT NOT NULL, author_display_name TEXT NOT NULL,
                    updated_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                CREATE UNIQUE INDEX IF NOT EXISTS rift_comfort_personal ON rift_roster_comfort_overrides
                    (auth_mode,owner_user_id,player_slot,champion_id) WHERE scope='PERSONAL';
                CREATE UNIQUE INDEX IF NOT EXISTS rift_comfort_team ON rift_roster_comfort_overrides
                    (auth_mode,owner_team_id,player_slot,champion_id) WHERE scope='TEAM';
                CREATE TABLE IF NOT EXISTS rift_scrim_match_metadata (
                    scrim_id TEXT PRIMARY KEY, auth_mode TEXT NOT NULL, owner_team_id TEXT NOT NULL,
                    source_format TEXT NOT NULL CHECK (source_format IN ('ROFL_HEADER','LCU_JSON','GRID_SCRIM','ORACLES_ELIXIR_CSV')),
                    ally_side TEXT NOT NULL CHECK (ally_side IN ('BLUE','RED')), opponent_label TEXT NOT NULL,
                    note TEXT NOT NULL, patch_id TEXT NOT NULL, played_at_utc TIMESTAMPTZ, duration_s INTEGER,
                    outcome TEXT NOT NULL CHECK (outcome IN ('WIN','LOSS')),
                    ally_picks_json JSONB NOT NULL, enemy_picks_json JSONB NOT NULL,
                    draft_id TEXT NULL, draft_order_known BOOLEAN NOT NULL DEFAULT FALSE,
                    file_sha256 TEXT NOT NULL, ingested_by_user_id TEXT NOT NULL, author_display_name TEXT NOT NULL,
                    ingested_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    UNIQUE (auth_mode,owner_team_id,file_sha256)
                );
                ALTER TABLE rift_scrim_match_metadata ADD COLUMN IF NOT EXISTS draft_id TEXT NULL;
                ALTER TABLE rift_scrim_match_metadata ADD COLUMN IF NOT EXISTS draft_order_known BOOLEAN NOT NULL DEFAULT FALSE;
                ALTER TABLE rift_scrim_match_metadata DROP CONSTRAINT IF EXISTS rift_scrim_match_metadata_source_format_check;
                ALTER TABLE rift_scrim_match_metadata ADD CONSTRAINT rift_scrim_match_metadata_source_format_check
                    CHECK (source_format IN ('ROFL_HEADER','LCU_JSON','GRID_SCRIM','ORACLES_ELIXIR_CSV'));
                CREATE INDEX IF NOT EXISTS rift_scrim_team ON rift_scrim_match_metadata
                    (auth_mode,owner_team_id,played_at_utc DESC NULLS LAST,ingested_at_utc DESC);
                CREATE TABLE IF NOT EXISTS rift_playbook_blueprints (
                    blueprint_id TEXT PRIMARY KEY, version INTEGER NOT NULL DEFAULT 1,
                    auth_mode TEXT NOT NULL, scope TEXT NOT NULL CHECK (scope IN ('PERSONAL','TEAM')),
                    owner_user_id TEXT NOT NULL, owner_team_id TEXT,
                    CHECK ((scope='PERSONAL' AND owner_team_id IS NULL) OR
                           (scope='TEAM' AND owner_team_id IS NOT NULL)),
                    status TEXT NOT NULL CHECK (status IN ('DRAFT','PROPOSED','APPROVED','ARCHIVED')),
                    author_user_id TEXT NOT NULL, author_display_name TEXT NOT NULL,
                    source_blueprint_id TEXT, source_version INTEGER,
                    title TEXT NOT NULL, patch_id TEXT NOT NULL, era_id TEXT, league_cohort TEXT NOT NULL,
                    from_patch TEXT, ally_slots_json JSONB NOT NULL, opponent_frame_json JSONB,
                    win_condition TEXT NOT NULL, fallback_plan TEXT NOT NULL, structural_passport_json JSONB,
                    linked_workspace_id TEXT, created_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    updated_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                CREATE INDEX IF NOT EXISTS rift_blueprint_personal ON rift_playbook_blueprints(owner_user_id)
                    WHERE scope='PERSONAL';
                CREATE INDEX IF NOT EXISTS rift_blueprint_team ON rift_playbook_blueprints(owner_team_id)
                    WHERE scope='TEAM';
                CREATE TABLE IF NOT EXISTS rift_observer_sessions (
                    id TEXT PRIMARY KEY,
                    admission TEXT NOT NULL,
                    creation_key TEXT NOT NULL,
                    owner_team_id TEXT,
                    actor_id TEXT
                );
                ALTER TABLE rift_observer_sessions ADD COLUMN IF NOT EXISTS owner_team_id TEXT;
                ALTER TABLE rift_observer_sessions ADD COLUMN IF NOT EXISTS actor_id TEXT;
                ALTER TABLE rift_observer_sessions DROP CONSTRAINT IF EXISTS rift_observer_sessions_admission_creation_key_key;
                CREATE UNIQUE INDEX IF NOT EXISTS rift_observer_sessions_team_creation
                    ON rift_observer_sessions (admission, COALESCE(owner_team_id, ''), creation_key);
                CREATE TABLE IF NOT EXISTS rift_observer_commands (
                    session_id TEXT NOT NULL REFERENCES rift_observer_sessions(id),
                    version INTEGER NOT NULL, generation INTEGER NOT NULL, cursor INTEGER NOT NULL,
                    command_key TEXT NOT NULL, request_hash TEXT NOT NULL,
                    actor_id TEXT,
                    PRIMARY KEY (session_id, version), UNIQUE (session_id, command_key)
                );
                ALTER TABLE rift_observer_commands ADD COLUMN IF NOT EXISTS actor_id TEXT;
                CREATE TABLE IF NOT EXISTS rift_workspaces (
                    workspace_id TEXT PRIMARY KEY,
                    state JSONB NOT NULL,
                    owner_team_id TEXT
                );
                ALTER TABLE rift_workspaces ADD COLUMN IF NOT EXISTS owner_team_id TEXT;
                CREATE TABLE IF NOT EXISTS rift_contexts (
                    context_id TEXT PRIMARY KEY,
                    workspace_id TEXT NOT NULL REFERENCES rift_workspaces(workspace_id),
                    context_hash TEXT NOT NULL,
                    context JSONB NOT NULL
                );
                CREATE TABLE IF NOT EXISTS rift_commands (
                    actor_id TEXT NOT NULL,
                    operation TEXT NOT NULL,
                    workspace_id TEXT NOT NULL,
                    idempotency_key TEXT NOT NULL,
                    request_hash TEXT NOT NULL,
                    response JSONB NOT NULL,
                    PRIMARY KEY(actor_id, operation, workspace_id, idempotency_key)
                );
                CREATE TABLE IF NOT EXISTS rift_decision_ledger (
                    sequence BIGSERIAL PRIMARY KEY,
                    workspace_id TEXT NOT NULL REFERENCES rift_workspaces(workspace_id),
                    operation TEXT NOT NULL,
                    request_hash TEXT NOT NULL,
                    snapshot JSONB NOT NULL,
                    actor_id TEXT,
                    actor_role TEXT,
                    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                ALTER TABLE rift_decision_ledger ADD COLUMN IF NOT EXISTS actor_id TEXT;
                ALTER TABLE rift_decision_ledger ADD COLUMN IF NOT EXISTS actor_role TEXT;
                CREATE INDEX IF NOT EXISTS rift_contexts_workspace ON rift_contexts(workspace_id);
                CREATE INDEX IF NOT EXISTS rift_decision_ledger_workspace ON rift_decision_ledger(workspace_id, sequence);
                CREATE INDEX IF NOT EXISTS rift_workspaces_owner_team ON rift_workspaces(owner_team_id);
            """)

    @staticmethod
    def _lookup_command(
        connection,
        operation: str,
        workspace_id: str,
        key: str,
        request_hash: str,
        *,
        actor_id: str = LOCAL_PRINCIPAL.actor_id,
    ) -> dict | None:
        # Serialize duplicate deliveries per actor even before the workspace row exists.
        scope = "|".join((actor_id, operation, workspace_id, key))
        connection.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (scope,))
        row = connection.execute(
            "SELECT request_hash, response FROM rift_commands WHERE actor_id=%s AND operation=%s AND workspace_id=%s AND idempotency_key=%s",
            (actor_id, operation, workspace_id, key),
        ).fetchone()
        if row:
            if row[0] != request_hash:
                raise DomainError("IDEMPOTENCY_CONFLICT", "This idempotency key was already used with different content.", 409, "Use the original request for a retry, or a new key for a new action.")
            return row[1]
        return None

    @staticmethod
    def _save_command(
        connection,
        operation: str,
        workspace_id: str,
        key: str,
        request_hash: str,
        response: dict,
        *,
        actor_id: str = LOCAL_PRINCIPAL.actor_id,
    ) -> None:
        connection.execute(
            "INSERT INTO rift_commands (actor_id,operation,workspace_id,idempotency_key,request_hash,response) VALUES (%s,%s,%s,%s,%s,%s)",
            (actor_id, operation, workspace_id, key, request_hash, Jsonb(response)),
        )

    @staticmethod
    def _save_context(connection, workspace_id: str, response: dict) -> None:
        ref = response["context_ref"]
        connection.execute(
            "INSERT INTO rift_contexts(context_id,workspace_id,context_hash,context) VALUES (%s,%s,%s,%s) ON CONFLICT(context_id) DO NOTHING",
            (ref["immutable_context_id"], workspace_id, ref["context_hash"], Jsonb(response["context"])),
        )

    @staticmethod
    def _authorize_workspace_row(connection, workspace_id: str, principal: StaffPrincipal) -> str | None:
        row = connection.execute(
            "SELECT owner_team_id FROM rift_workspaces WHERE workspace_id=%s",
            (workspace_id,),
        ).fetchone()
        if row is None:
            raise DomainError("NOT_FOUND", "Workspace does not exist.", 404)
        require_team_access(principal, row[0])
        return row[0]

    def create_workspace(self, body: dict, *, principal: StaffPrincipal = LOCAL_PRINCIPAL) -> dict:
        require_operation(principal, "workspace.create")
        request_hash = digest(body)
        owner_team_id = principal.team_id if principal.auth_mode != "LOCAL_LOOPBACK" else None
        creation_scope = f"creation:{owner_team_id}" if owner_team_id else "creation"
        with self.connect() as connection:
            previous = self._lookup_command(
                connection,
                "workspace.create",
                creation_scope,
                body["idempotency_key"],
                request_hash,
                actor_id=principal.actor_id,
            )
            if previous is not None:
                if previous == {"deleted": True}:
                    raise DomainError("NOT_FOUND", "Workspace was deleted and cannot be replayed.", 404)
                return previous
            workspace_id = "ws-" + uuid4().hex
            opener = None
            if body.get("origin") == "MANUAL":
                state = new_manual_state(
                    workspace_id,
                    body["manual_setup"],
                    actor_id=principal.actor_id,
                    catalog_path=self.catalog_path,
                )
                if body.get("fixture_id") == "practice-cloud9-g2":
                    require_operation(principal, "draft.lock")
                    opener = seed_cloud9_practice(state, principal.actor_id)
            else:
                state = new_state(workspace_id, body.get("fixture_id", DEFAULT_FIXTURE))
            response = snapshot(state)
            connection.execute(
                "INSERT INTO rift_workspaces(workspace_id,state,owner_team_id) VALUES (%s,%s,%s)",
                (workspace_id, Jsonb(state), owner_team_id),
            )
            if opener is not None:
                self._save_context(connection, workspace_id, opener)
                connection.execute(
                    "INSERT INTO rift_decision_ledger(workspace_id,operation,request_hash,snapshot,actor_id,actor_role) "
                    "VALUES (%s,%s,%s,%s,%s,%s)",
                    (workspace_id, "practice.opener", request_hash, Jsonb(opener), principal.actor_id, principal.role),
                )
            self._save_context(connection, workspace_id, response)
            self._save_command(
                connection,
                "workspace.create",
                creation_scope,
                body["idempotency_key"],
                request_hash,
                response,
                actor_id=principal.actor_id,
            )
            connection.execute(
                "INSERT INTO rift_decision_ledger(workspace_id,operation,request_hash,snapshot,actor_id,actor_role) VALUES (%s,%s,%s,%s,%s,%s)",
                (workspace_id, "workspace.create", request_hash, Jsonb(response), principal.actor_id, principal.role),
            )
            return response

    def read_state(self, workspace_id: str, *, principal: StaffPrincipal = LOCAL_PRINCIPAL) -> dict:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT state, owner_team_id FROM rift_workspaces WHERE workspace_id=%s",
                (workspace_id,),
            ).fetchone()
            if row is None:
                raise DomainError("NOT_FOUND", "Workspace does not exist.", 404)
            require_team_access(principal, row[1])
            state = restore_open_replay(row[0])
            return _project_workspace(state, principal)

    def read_snapshot(self, workspace_id: str, *, principal: StaffPrincipal = LOCAL_PRINCIPAL) -> dict:
        return snapshot(self.read_state(workspace_id, principal=principal))

    def read_review(self, workspace_id: str, map_id: str, *, principal: StaffPrincipal = LOCAL_PRINCIPAL) -> dict:
        with self.connect() as connection:
            if principal.auth_mode != "LOCAL_LOOPBACK":
                self._authorize_workspace_row(connection, workspace_id, principal)
            row = connection.execute(
                "SELECT snapshot FROM rift_decision_ledger WHERE workspace_id=%s AND operation IN ('map.review', 'map.result', 'practice.opener') "
                "AND snapshot->'review'->>'map_id'=%s ORDER BY sequence LIMIT 1",
                (workspace_id, map_id),
            ).fetchone()
        if row is None:
            raise DomainError("NOT_FOUND", "No confirmed review exists for this map in the workspace.", 404)
        return _project_workspace(row[0], principal, ledger=True)

    def read_context(self, workspace_id: str, context_id: str, *, principal: StaffPrincipal = LOCAL_PRINCIPAL) -> dict:
        with self.connect() as connection:
            if principal.auth_mode != "LOCAL_LOOPBACK":
                self._authorize_workspace_row(connection, workspace_id, principal)
            row = connection.execute(
                "SELECT context,context_hash FROM rift_contexts WHERE workspace_id=%s AND context_id=%s",
                (workspace_id, context_id),
            ).fetchone()
            if row is None:
                raise DomainError("NOT_FOUND", "Context does not exist in this workspace.", 404)
            return {"context": row[0], "context_ref": {"immutable_context_id": context_id, "context_hash": row[1]}}

    @staticmethod
    def _check_context(connection, state: dict, body: dict, *, restoring: bool = False) -> None:
        backup = state.get("series_backup")
        frozen = bool(backup and not backup.get("restored_at"))
        if frozen != restoring:
            message = ("Series is backed up and read-only. Restore it before editing." if frozen
                       else "Only a read-only backup can be restored.")
            raise DomainError("VERSION_CONFLICT", message, 409)
        if state["state_version"] != body["expected_state_version"]:
            raise DomainError("VERSION_CONFLICT", "Workspace state changed after this command was prepared.", 409)
        current = context_reference(current_context(state))
        if body["context_ref"] != current:
            raise DomainError("STALE_CONTEXT", "The supplied context is not the current admitted context.", 409)
        row = connection.execute(
            "SELECT 1 FROM rift_contexts WHERE context_id=%s AND workspace_id=%s AND context_hash=%s",
            (current["immutable_context_id"], state["workspace_id"], current["context_hash"]),
        ).fetchone()
        if row is None:
            raise DomainError("STALE_CONTEXT", "The immutable context reference cannot be resolved.", 409)

    @staticmethod
    def _permission_for_mutation(operation: str, body: dict) -> str:
        if operation == "recommendation.observe":
            return "recommendation.response"
        if operation in ("workspace.lineup", "draft.undo", "draft.reset"):
            return "draft.lock"  # Coach authority, not the analyst assessment capability.
        if operation == "workspace.assess":
            assess_op = body.get("operation")
            if assess_op == "ATTACH_SCOUTING":
                return "workspace.attach_scouting"
            if assess_op == "SELECT":
                return "workspace.select_branch"
            return "workspace.assess"
        return operation

    def mutate(
        self,
        operation: str,
        target: str,
        body: dict,
        *,
        principal: StaffPrincipal = LOCAL_PRINCIPAL,
    ) -> dict:
        with self.connect() as connection:
            return self.mutate_in_transaction(connection, operation, target, body, principal=principal)

    def mutate_in_transaction(self, connection, operation: str, target: str, body: dict, *, principal: StaffPrincipal) -> dict:
        workspace_id = body["workspace_id"]
        permission = self._permission_for_mutation(operation, body)
        request_hash = digest({"target": target, "body": body})
        with connection.transaction():
            if principal.auth_mode != "LOCAL_LOOPBACK":
                # Check workspace team ownership before touching idempotency or role details.
                self._authorize_workspace_row(connection, workspace_id, principal)
            require_operation(principal, permission)
            if operation == "workspace.role_task" and "tasks" in body and principal.role != "COACH":
                raise DomainError("FORBIDDEN_ROLE", "Only the coach can save a role task batch.", 403)
            previous = self._lookup_command(
                connection,
                operation,
                workspace_id,
                body["idempotency_key"],
                request_hash,
                actor_id=principal.actor_id,
            )
            if previous is not None:
                if previous == {"deleted": True}:
                    raise DomainError("NOT_FOUND", "Workspace was deleted and cannot be replayed.", 404)
                return previous
            row = connection.execute(
                "SELECT state, owner_team_id FROM rift_workspaces WHERE workspace_id=%s FOR UPDATE",
                (workspace_id,),
            ).fetchone()
            if row is None:
                raise DomainError("NOT_FOUND", "Workspace does not exist.", 404)
            require_team_access(principal, row[1])
            state = restore_open_replay(row[0])
            if (
                operation == "workspace.review_adapt"
                and isinstance(state.get("review_adaptation"), dict)
                and state["review_adaptation"].get("status") == "ACTIVATED"
                and principal.role != "COACH"
            ):
                raise DomainError(
                    "FORBIDDEN_ROLE",
                    "Coach authority required to supersede an activated adaptation.",
                    403,
                    "Ask an authorized Coach on your team to revise an already-activated adaptation.",
                )
            if operation == "workspace.role_task" and principal.role != "COACH":
                requested_audience = body.get("audience", "STAFF_ONLY")
                requested_revoke = bool(body.get("revoke", False))
                existing_task = None
                if body.get("task_id") and state.get("plan"):
                    existing_task = next(
                        (item for item in state["plan"].get("role_tasks") or [] if item["task_id"] == body["task_id"]),
                        None,
                    )
                existing_player_visible = existing_task is not None and existing_task.get("audience") == "PLAYER_VISIBLE"
                existing_revoked = existing_task is not None and existing_task.get("revoked_at") is not None
                if requested_audience == "PLAYER_VISIBLE" or existing_player_visible or requested_revoke or existing_revoked:
                    raise DomainError(
                        "FORBIDDEN_ROLE",
                        "Coach authority is required to mark role tasks PLAYER_VISIBLE, toggle visibility, or modify revoked tasks.",
                        403,
                        "Ask an authorized Coach on your team to approve player-visible or revoked role tasks.",
                    )
            self._check_context(connection, state, body)
            # Check the same server-side source that served the profile, after
            # idempotency and authorization, before mutating any plan or ledger.
            withdrawn = 0
            if operation in ("workspace.assess", "workspace.review_adapt", "workspace.next-map", "draft.lock", "plan.activate"):
                incoming = ([body["scouting_finding"]] if body.get("scouting_finding")
                            else body.get("attached_scouting_findings", []))
                existing = state.get("attached_scouting_findings", [])
                if existing or incoming:
                    if self.scouting is None:
                        raise DomainError("SOURCE_UNAVAILABLE", "No scouting source configured for this workspace.", 503)
                    if incoming:
                        self.scouting.validate_plan_findings(state, incoming, attaching=True)
                    if operation == "plan.activate" or body.get("operation") == "SELECT":
                        # Never silently change the revision a coach chose.
                        self.scouting.validate_plan_findings(state, existing, attaching=False)
                    else:
                        withdrawn = self.scouting.refresh_plan_findings(state)
            options = {"scouting": self.scouting} if operation == "workspace.assess" else {}
            if operation == "brief.issue":
                options["display_name"] = principal.display_name
            TRANSITIONS[operation](state, target, body, actor_id=principal.actor_id, **options)
            if withdrawn and state.get("plan") and state["plan"]["lifecycle"] == "PROPOSED":
                state["plan"]["change_reason"] += (
                    f" Withdrawn scouting findings: {withdrawn}. The evidence no longer matches the current scope."
                )
            response = snapshot(state)
            connection.execute("UPDATE rift_workspaces SET state=%s WHERE workspace_id=%s", (Jsonb(state), workspace_id))
            self._save_context(connection, workspace_id, response)
            self._save_command(
                connection,
                operation,
                workspace_id,
                body["idempotency_key"],
                request_hash,
                response,
                actor_id=principal.actor_id,
            )
            connection.execute(
                "INSERT INTO rift_decision_ledger(workspace_id,operation,request_hash,snapshot,actor_id,actor_role) VALUES (%s,%s,%s,%s,%s,%s)",
                (workspace_id, operation, request_hash, Jsonb(response), principal.actor_id, principal.role),
            )
            return response

    def preview_practice(self, target: str, body: dict, *, principal: StaffPrincipal) -> dict:
        require_operation(principal, "draft.lock")
        state = self.read_state(body["workspace_id"], principal=principal)
        with self.connect() as connection:
            self._check_context(connection, state, body)
        preview = fill_practice(state, target, body, actor_id=principal.actor_id, scouting=self.scouting)
        return {**snapshot(state)["draft"], **preview}

    def copy_practice(self, target: str, body: dict, *, principal: StaffPrincipal) -> dict:
        """Create a separate draft under the source owner. Lock the source only for the version check."""
        require_operation(principal, "workspace.create")
        require_operation(principal, "draft.lock")
        source = body["workspace_id"]
        request_hash = digest({"target": target, "body": body})
        with self.connect() as connection:
            row = connection.execute(
                "SELECT state, owner_team_id FROM rift_workspaces WHERE workspace_id=%s FOR UPDATE",
                (source,),
            ).fetchone()
            if row is None:
                raise DomainError("NOT_FOUND", "Workspace does not exist.", 404)
            require_team_access(principal, row[1])
            # A creation receipt also participates in the normal deletion tombstone protocol.
            previous = self._lookup_command(
                connection, "workspace.create", source, body["idempotency_key"], request_hash,
                actor_id=principal.actor_id,
            )
            if previous == {"deleted": True}:
                raise DomainError("NOT_FOUND", "Practice copy was deleted.", 404)
            if previous is not None:
                return previous
            state = restore_open_replay(row[0])
            self._check_context(connection, state, body)
            fill_practice(state, target, body, actor_id=principal.actor_id, scouting=self.scouting)
            workspace_id = "ws-" + uuid4().hex
            detach_practice(state, workspace_id)
            response = snapshot(state)
            connection.execute(
                "INSERT INTO rift_workspaces(workspace_id,state,owner_team_id) VALUES (%s,%s,%s)",
                (workspace_id, Jsonb(state), row[1]),
            )
            self._save_context(connection, workspace_id, response)
            self._save_command(
                connection, "workspace.create", source, body["idempotency_key"], request_hash,
                response, actor_id=principal.actor_id,
            )
            connection.execute(
                "INSERT INTO rift_decision_ledger(workspace_id,operation,request_hash,snapshot,actor_id,actor_role) VALUES (%s,%s,%s,%s,%s,%s)",
                (workspace_id, "draft.practice", request_hash, Jsonb(response), principal.actor_id, principal.role),
            )
            return response

    def validate_draft_action(self, body: dict, *, principal: StaffPrincipal = LOCAL_PRINCIPAL) -> dict:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT state, owner_team_id FROM rift_workspaces WHERE workspace_id=%s",
                (body["workspace_id"],),
            ).fetchone()
            if row is None:
                raise DomainError("NOT_FOUND", "Workspace does not exist.", 404)
            require_team_access(principal, row[1])
            require_operation(principal, "draft.validate")
            state = restore_open_replay(row[0])
            self._check_context(connection, state, body)
            TRANSITIONS["draft.action"](state, state["draft"]["draft_id"], body, actor_id=principal.actor_id)
            return {"valid": True, "notice": "Legal under the selected synthetic ruleset. Validation does not commit or reserve an action."}
