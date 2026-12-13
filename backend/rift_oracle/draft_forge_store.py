"""Session-owned comfort records. Upsert by immutable scope, player slot and champion."""
from uuid import uuid4

from psycopg.rows import dict_row

from .auth import require_operation
from .domain import DomainError
from .draft_forge_models import RosterComfortOverrideRequest, RosterComfortOverrideView
from .playbook_store import _team
from .store import Store


def _view(row):
    row.pop("auth_mode")
    row["updated_at_utc"] = row["updated_at_utc"].isoformat()
    return RosterComfortOverrideView(source="COACH_OVERRIDE", **row)


class DraftForgeStore:
    def __init__(self, store: Store):
        self.store = store

    def list(self, actor, scope):
        if scope == "NONE":
            return []
        with self.store.connect() as db, db.cursor(row_factory=dict_row) as cursor:
            rows = cursor.execute("""
                SELECT * FROM rift_roster_comfort_overrides WHERE auth_mode=%s
                AND (%s='ALL' OR scope=%s)
                AND ((scope='PERSONAL' AND owner_user_id=%s) OR (scope='TEAM' AND owner_team_id=%s))
                ORDER BY scope,player_slot,champion_id
            """, (actor.auth_mode, scope, scope, actor.actor_id, _team(actor)))
            return [_view(row) for row in rows]

    def read(self, actor, override_id, *, delete=False):
        with self.store.connect() as db, db.cursor(row_factory=dict_row) as cursor:
            row = cursor.execute(
                "SELECT * FROM rift_roster_comfort_overrides WHERE auth_mode=%s AND override_id=%s"
                + (" FOR UPDATE" if delete else ""), (actor.auth_mode, override_id),
            ).fetchone()
            if not row or (row["scope"] == "PERSONAL" and row["owner_user_id"] != actor.actor_id):
                raise DomainError("NOT_FOUND", "Roster override does not exist.", 404)
            if row["scope"] == "TEAM":
                if row["owner_team_id"] != _team(actor):
                    raise DomainError("FORBIDDEN_TEAM", "This override belongs to another team.", 403)
                if delete:
                    require_operation(actor, "workspace.assess")
            if delete:
                cursor.execute("DELETE FROM rift_roster_comfort_overrides WHERE override_id=%s", (override_id,))
            return _view(row)

    def save(self, actor, body: RosterComfortOverrideRequest):
        team = None
        conflict = "(auth_mode,owner_user_id,player_slot,champion_id) WHERE scope='PERSONAL'"
        if body.scope == "TEAM":
            require_operation(actor, "workspace.assess")
            team = _team(actor)
            if not team:
                raise DomainError("FORBIDDEN_TEAM", "Select a team first.", 403)
            conflict = "(auth_mode,owner_team_id,player_slot,champion_id) WHERE scope='TEAM'"
        with self.store.connect() as db, db.cursor(row_factory=dict_row) as cursor:
            return _view(cursor.execute(f"""
                INSERT INTO rift_roster_comfort_overrides (
                    override_id,auth_mode,scope,owner_user_id,owner_team_id,player_slot,player_label,
                    champion_id,comfort_tier,coach_weight_delta,note,author_user_id,author_display_name)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT {conflict} DO UPDATE SET
                    player_label=excluded.player_label, comfort_tier=excluded.comfort_tier,
                    coach_weight_delta=excluded.coach_weight_delta, note=excluded.note,
                    author_user_id=excluded.author_user_id, author_display_name=excluded.author_display_name,
                    updated_at_utc=clock_timestamp()
                RETURNING *
            """, (uuid4().hex, actor.auth_mode, body.scope, actor.actor_id, team, body.player_slot,
                  body.player_label, body.champion_id, body.comfort_tier, body.coach_weight_delta,
                  body.note, actor.actor_id, actor.display_name)).fetchone())
