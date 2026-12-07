"""PostgreSQL transactions, immutable contexts, and exact idempotent responses."""
from __future__ import annotations

from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb

from .auth import LOCAL_PRINCIPAL, StaffPrincipal, require_operation, require_team_access
from .fixture import DEFAULT_FIXTURE
from .domain import DomainError, TRANSITIONS, context_reference, current_context, digest, new_state, restore_open_replay, snapshot


class Store:
    def __init__(self, database_url: str):
        self.database_url = database_url

    def connect(self):
        return psycopg.connect(self.database_url, connect_timeout=5)

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.execute("""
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
        owner_team_id = principal.team_id if principal.auth_mode == "SHARED_STAFF" else None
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
                return previous
            workspace_id = "ws-" + uuid4().hex
            state = new_state(workspace_id, body.get("fixture_id", DEFAULT_FIXTURE))
            response = snapshot(state)
            connection.execute(
                "INSERT INTO rift_workspaces(workspace_id,state,owner_team_id) VALUES (%s,%s,%s)",
                (workspace_id, Jsonb(state), owner_team_id),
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
            return restore_open_replay(row[0])

    def read_snapshot(self, workspace_id: str, *, principal: StaffPrincipal = LOCAL_PRINCIPAL) -> dict:
        return snapshot(self.read_state(workspace_id, principal=principal))

    def read_review(self, workspace_id: str, map_id: str, *, principal: StaffPrincipal = LOCAL_PRINCIPAL) -> dict:
        with self.connect() as connection:
            if principal.auth_mode == "SHARED_STAFF":
                self._authorize_workspace_row(connection, workspace_id, principal)
            row = connection.execute(
                "SELECT snapshot FROM rift_decision_ledger WHERE workspace_id=%s AND operation='map.review' "
                "AND snapshot->'review'->>'map_id'=%s ORDER BY sequence LIMIT 1",
                (workspace_id, map_id),
            ).fetchone()
        if row is None:
            raise DomainError("NOT_FOUND", "No confirmed review exists for this map in the workspace.", 404)
        return row[0]

    def read_context(self, workspace_id: str, context_id: str, *, principal: StaffPrincipal = LOCAL_PRINCIPAL) -> dict:
        with self.connect() as connection:
            if principal.auth_mode == "SHARED_STAFF":
                self._authorize_workspace_row(connection, workspace_id, principal)
            row = connection.execute(
                "SELECT context,context_hash FROM rift_contexts WHERE workspace_id=%s AND context_id=%s",
                (workspace_id, context_id),
            ).fetchone()
            if row is None:
                raise DomainError("NOT_FOUND", "Context does not exist in this workspace.", 404)
            return {"context": row[0], "context_ref": {"immutable_context_id": context_id, "context_hash": row[1]}}

    @staticmethod
    def _check_context(connection, state: dict, body: dict) -> None:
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
        workspace_id = body["workspace_id"]
        permission = self._permission_for_mutation(operation, body)
        request_hash = digest({"target": target, "body": body})
        with self.connect() as connection:
            if principal.auth_mode == "SHARED_STAFF":
                # Check workspace team ownership before touching idempotency or role details.
                self._authorize_workspace_row(connection, workspace_id, principal)
            require_operation(principal, permission)
            previous = self._lookup_command(
                connection,
                operation,
                workspace_id,
                body["idempotency_key"],
                request_hash,
                actor_id=principal.actor_id,
            )
            if previous is not None:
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
            self._check_context(connection, state, body)
            TRANSITIONS[operation](state, target, body, actor_id=principal.actor_id)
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
