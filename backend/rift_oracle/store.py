"""PostgreSQL transactions, immutable contexts, and exact idempotent responses."""
from __future__ import annotations

from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb

from .fixture import DEFAULT_FIXTURE
from .domain import ACTOR_ID, DomainError, TRANSITIONS, context_reference, current_context, digest, new_state, restore_open_replay, snapshot


class Store:
    def __init__(self, database_url: str):
        self.database_url = database_url

    def connect(self):
        return psycopg.connect(self.database_url, connect_timeout=5)

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS rift_observer_sessions (
                    id TEXT PRIMARY KEY, admission TEXT NOT NULL, creation_key TEXT NOT NULL,
                    UNIQUE (admission, creation_key)
                );
                CREATE TABLE IF NOT EXISTS rift_observer_commands (
                    session_id TEXT NOT NULL REFERENCES rift_observer_sessions(id),
                    version INTEGER NOT NULL, generation INTEGER NOT NULL, cursor INTEGER NOT NULL,
                    command_key TEXT NOT NULL, request_hash TEXT NOT NULL,
                    PRIMARY KEY (session_id, version), UNIQUE (session_id, command_key)
                );
                CREATE TABLE IF NOT EXISTS rift_workspaces (
                    workspace_id TEXT PRIMARY KEY,
                    state JSONB NOT NULL
                );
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
                    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                CREATE INDEX IF NOT EXISTS rift_contexts_workspace ON rift_contexts(workspace_id);
                CREATE INDEX IF NOT EXISTS rift_decision_ledger_workspace ON rift_decision_ledger(workspace_id, sequence);
            """)

    @staticmethod
    def _lookup_command(connection, operation: str, workspace_id: str, key: str, request_hash: str) -> dict | None:
        # Serialize duplicate deliveries even before the workspace row exists.
        scope = "|".join((ACTOR_ID, operation, workspace_id, key))
        connection.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (scope,))
        row = connection.execute("SELECT request_hash, response FROM rift_commands WHERE actor_id=%s AND operation=%s AND workspace_id=%s AND idempotency_key=%s", (ACTOR_ID, operation, workspace_id, key)).fetchone()
        if row:
            if row[0] != request_hash:
                raise DomainError("IDEMPOTENCY_CONFLICT", "This idempotency key was already used with different content.", 409, "Use the original request for a retry, or a new key for a new action.")
            return row[1]
        return None

    @staticmethod
    def _save_command(connection, operation: str, workspace_id: str, key: str, request_hash: str, response: dict) -> None:
        connection.execute("INSERT INTO rift_commands (actor_id,operation,workspace_id,idempotency_key,request_hash,response) VALUES (%s,%s,%s,%s,%s,%s)", (ACTOR_ID, operation, workspace_id, key, request_hash, Jsonb(response)))

    @staticmethod
    def _save_context(connection, workspace_id: str, response: dict) -> None:
        ref = response["context_ref"]
        connection.execute("INSERT INTO rift_contexts(context_id,workspace_id,context_hash,context) VALUES (%s,%s,%s,%s) ON CONFLICT(context_id) DO NOTHING", (ref["immutable_context_id"], workspace_id, ref["context_hash"], Jsonb(response["context"])))

    def create_workspace(self, body: dict) -> dict:
        request_hash = digest(body)
        with self.connect() as connection:
            previous = self._lookup_command(connection, "workspace.create", "creation", body["idempotency_key"], request_hash)
            if previous is not None:
                return previous
            workspace_id = "ws-" + uuid4().hex
            state = new_state(workspace_id, body.get("fixture_id", DEFAULT_FIXTURE))
            response = snapshot(state)
            connection.execute("INSERT INTO rift_workspaces(workspace_id,state) VALUES (%s,%s)", (workspace_id, Jsonb(state)))
            self._save_context(connection, workspace_id, response)
            self._save_command(connection, "workspace.create", "creation", body["idempotency_key"], request_hash, response)
            connection.execute("INSERT INTO rift_decision_ledger(workspace_id,operation,request_hash,snapshot) VALUES (%s,%s,%s,%s)", (workspace_id, "workspace.create", request_hash, Jsonb(response)))
            return response

    def read_state(self, workspace_id: str) -> dict:
        with self.connect() as connection:
            row = connection.execute("SELECT state FROM rift_workspaces WHERE workspace_id=%s", (workspace_id,)).fetchone()
            if row is None:
                raise DomainError("NOT_FOUND", "Workspace does not exist.", 404)
            return restore_open_replay(row[0])

    def read_snapshot(self, workspace_id: str) -> dict:
        return snapshot(self.read_state(workspace_id))

    def read_review(self, workspace_id: str, map_id: str) -> dict:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT snapshot FROM rift_decision_ledger WHERE workspace_id=%s AND operation='map.review' "
                "AND snapshot->'review'->>'map_id'=%s ORDER BY sequence LIMIT 1", (workspace_id, map_id)
            ).fetchone()
        if row is None:
            raise DomainError("NOT_FOUND", "No confirmed review exists for this map in the workspace.", 404)
        return row[0]

    def read_context(self, workspace_id: str, context_id: str) -> dict:
        with self.connect() as connection:
            row = connection.execute("SELECT context,context_hash FROM rift_contexts WHERE workspace_id=%s AND context_id=%s", (workspace_id, context_id)).fetchone()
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
        row = connection.execute("SELECT 1 FROM rift_contexts WHERE context_id=%s AND workspace_id=%s AND context_hash=%s", (current["immutable_context_id"], state["workspace_id"], current["context_hash"])).fetchone()
        if row is None:
            raise DomainError("STALE_CONTEXT", "The immutable context reference cannot be resolved.", 409)

    def mutate(self, operation: str, target: str, body: dict) -> dict:
        workspace_id = body["workspace_id"]
        request_hash = digest({"target": target, "body": body})
        with self.connect() as connection:
            previous = self._lookup_command(connection, operation, workspace_id, body["idempotency_key"], request_hash)
            if previous is not None:
                return previous
            row = connection.execute("SELECT state FROM rift_workspaces WHERE workspace_id=%s FOR UPDATE", (workspace_id,)).fetchone()
            if row is None:
                raise DomainError("NOT_FOUND", "Workspace does not exist.", 404)
            state = restore_open_replay(row[0])
            self._check_context(connection, state, body)
            TRANSITIONS[operation](state, target, body)
            response = snapshot(state)
            connection.execute("UPDATE rift_workspaces SET state=%s WHERE workspace_id=%s", (Jsonb(state), workspace_id))
            self._save_context(connection, workspace_id, response)
            self._save_command(connection, operation, workspace_id, body["idempotency_key"], request_hash, response)
            connection.execute("INSERT INTO rift_decision_ledger(workspace_id,operation,request_hash,snapshot) VALUES (%s,%s,%s,%s)", (workspace_id, operation, request_hash, Jsonb(response)))
            return response

    def validate_draft_action(self, body: dict) -> dict:
        with self.connect() as connection:
            row = connection.execute("SELECT state FROM rift_workspaces WHERE workspace_id=%s", (body["workspace_id"],)).fetchone()
            if row is None:
                raise DomainError("NOT_FOUND", "Workspace does not exist.", 404)
            state = restore_open_replay(row[0])
            self._check_context(connection, state, body)
            TRANSITIONS["draft.action"](state, state["draft"]["draft_id"], body)
            return {"valid": True, "notice": "Legal under the selected synthetic ruleset. Validation does not commit or reserve an action."}
