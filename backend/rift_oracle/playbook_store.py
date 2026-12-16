"""PA44 preparation records. Lock the source through each copy or revision."""
from uuid import uuid4

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import ValidationError

from .auth import StaffPrincipal, require_operation
from .domain import DomainError, context_reference, current_context, restore_open_replay
from .playbook_assessment import proposal
from .playbook_models import (
    BlueprintFields, CreateBlueprintRequest, ForkBlueprintRequest, PlaybookBlueprintView,
    PublishBlueprintRequest, SendToWorkspaceRequest, UpdateBlueprintRequest,
)
from .store import Store


def _team(actor: StaffPrincipal):
    return "local-team" if actor.auth_mode == "LOCAL_LOOPBACK" else actor.team_id


def _view(row):
    row.pop("auth_mode")
    row["opponent_frame"] = row.pop("opponent_frame_json")
    row["structural_passport"] = row.pop("structural_passport_json")
    row["ally_slots"] = row.pop("ally_slots_json")
    for key in ("created_at_utc", "updated_at_utc"):
        row[key] = row[key].isoformat()
    return PlaybookBlueprintView.model_validate(row)


def _read(db, actor, blueprint_id, *, lock=False):
    with db.cursor(row_factory=dict_row) as cursor:
        row = cursor.execute(
            "SELECT * FROM rift_playbook_blueprints WHERE auth_mode=%s AND blueprint_id=%s"
            + (" FOR UPDATE" if lock else ""), (actor.auth_mode, blueprint_id),
        ).fetchone()
    if not row or (row["scope"] == "PERSONAL" and row["owner_user_id"] != actor.actor_id):
        raise DomainError("NOT_FOUND", "Blueprint does not exist.", 404)
    if row["scope"] == "TEAM" and row["owner_team_id"] != _team(actor):
        raise DomainError("FORBIDDEN_TEAM", "This blueprint belongs to another team.", 403)
    return _view(row)


def _values(fields):
    return (fields.title, fields.patch_id, fields.from_patch, fields.era_id, fields.league_cohort,
            Jsonb([slot.model_dump() for slot in fields.ally_slots]), fields.win_condition, fields.fallback_plan,
            Jsonb(fields.opponent_frame.model_dump()) if fields.opponent_frame else None,
            Jsonb(fields.structural_passport.model_dump()) if fields.structural_passport else None)


def _insert(db, actor, fields, scope, approve=False, source=None):
    if fields.opponent_frame and fields.opponent_frame.workspace_id:
        Store._authorize_workspace_row(db, fields.opponent_frame.workspace_id, actor)
    team = None
    status = "DRAFT"
    if scope == "TEAM":
        require_operation(actor, "workspace.assess")
        team = _team(actor)
        status = "APPROVED" if approve and actor.role == "COACH" else "PROPOSED"
    blueprint_id = uuid4().hex
    db.execute("""
        INSERT INTO rift_playbook_blueprints(
            blueprint_id,auth_mode,scope,owner_user_id,owner_team_id,status,author_user_id,author_display_name,
            source_blueprint_id,source_version,title,patch_id,from_patch,era_id,league_cohort,ally_slots_json,
            win_condition,fallback_plan,opponent_frame_json,structural_passport_json)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """, (blueprint_id, actor.auth_mode, scope, actor.actor_id, team, status,
          source.author_user_id if source and scope == "TEAM" else actor.actor_id,
          source.author_display_name if source and scope == "TEAM" else actor.display_name,
          source.blueprint_id if source else None, source.version if source else None, *_values(fields)))
    return _read(db, actor, blueprint_id)


class PlaybookStore:
    def __init__(self, store: Store):
        self.store = store

    def list(self, actor, scope):
        with self.store.connect() as db, db.cursor(row_factory=dict_row) as cursor:
            rows = cursor.execute("""
                SELECT * FROM rift_playbook_blueprints WHERE auth_mode=%s
                AND (%s='ALL' OR scope=%s)
                AND ((scope='PERSONAL' AND owner_user_id=%s) OR (scope='TEAM' AND owner_team_id=%s))
                ORDER BY updated_at_utc DESC,blueprint_id
            """, (actor.auth_mode, scope, scope, actor.actor_id, _team(actor)))
            return {"blueprints": [_view(row) for row in rows]}

    def read(self, actor, blueprint_id):
        with self.store.connect() as db:
            return _read(db, actor, blueprint_id)

    def create(self, actor, body: CreateBlueprintRequest):
        with self.store.connect() as db:
            return _insert(db, actor, body, body.scope, body.approve)

    def change(self, actor, blueprint_id, action, body):
        with self.store.connect() as db:
            current = _read(db, actor, blueprint_id, lock=True)
            team = current.scope == "TEAM"
            if team and action != "fork":
                require_operation(actor, "workspace.assess")
                if actor.role != "COACH" and (action in ("approve", "archive")
                                              or (action == "update" and current.status != "PROPOSED")):
                    raise DomainError("FORBIDDEN_ROLE", "Coach authority required.", 403)
            if body.expected_version is not None and body.expected_version != current.version:
                raise DomainError("VERSION_CONFLICT", "Blueprint changed. Reload and compare versions.", 409)
            status = current.status
            linked = current.linked_workspace_id
            fields = current
            workspace = None
            if isinstance(body, PublishBlueprintRequest):
                if team or status == "ARCHIVED":
                    raise DomainError("ILLEGAL_ACTION", "Publish a personal draft.")
                return _insert(db, actor, current, "TEAM", body.approve, current)
            if isinstance(body, ForkBlueprintRequest):
                return _insert(db, actor, current, "PERSONAL", source=current)
            if isinstance(body, UpdateBlueprintRequest) and status != "ARCHIVED":
                changes = body.model_dump(exclude_unset=True, exclude={"expected_version"})
                if not changes:
                    raise DomainError("INVALID_SCHEMA", "Supply fields to update.")
                if any(key in changes and changes[key] != current.model_dump()[key]
                       for key in ("ally_slots", "patch_id", "from_patch", "era_id")):
                    changes.setdefault("structural_passport", None)
                try:
                    fields = BlueprintFields.model_validate({
                        **current.model_dump(include=set(BlueprintFields.model_fields)), **changes,
                    })
                except ValidationError:
                    raise DomainError("INVALID_SCHEMA", "Invalid blueprint fields or duplicate slots.") from None
                if fields.opponent_frame and fields.opponent_frame.workspace_id:
                    self.store._authorize_workspace_row(db, fields.opponent_frame.workspace_id, actor)
                linked = None
            elif action == "approve" and team and status == "PROPOSED":
                status = "APPROVED"
            elif action == "archive" and status != "ARCHIVED":
                status = "ARCHIVED"
            elif isinstance(body, SendToWorkspaceRequest) and status != "ARCHIVED":
                workspace = self._send(db, actor, current, body)
                linked = body.workspace_id
            else:
                raise DomainError("ILLEGAL_ACTION", "Unavailable for this blueprint status or scope.")
            db.execute("""
                UPDATE rift_playbook_blueprints SET title=%s,patch_id=%s,from_patch=%s,era_id=%s,
                    league_cohort=%s,ally_slots_json=%s,win_condition=%s,fallback_plan=%s,
                    opponent_frame_json=%s,structural_passport_json=%s,
                    status=%s,linked_workspace_id=%s,version=version+1,updated_at_utc=clock_timestamp()
                WHERE blueprint_id=%s
            """, (*_values(fields), status, linked, blueprint_id))
            result = _read(db, actor, blueprint_id)
            return {"blueprint": result, "workspace": workspace} if workspace else result

    def _send(self, db, actor, current, body):
        workspace_id = body.workspace_id
        self.store._authorize_workspace_row(db, workspace_id, actor)
        require_operation(actor, "workspace.assess")
        if len(current.ally_slots) < 2:
            raise DomainError("ILLEGAL_ACTION", "Provide a required and a flexible pick before sending.")
        state = restore_open_replay(db.execute(
            "SELECT state FROM rift_workspaces WHERE workspace_id=%s FOR UPDATE", (workspace_id,)
        ).fetchone()[0])
        review, reserve = proposal(state, current, body)
        command = {
            "_playbook_review": review,
            "schema_version": "1.0", "workspace_id": workspace_id, "operation": "ASSESS",
            "idempotency_key": uuid4().hex,
            "expected_state_version": state["state_version"] if body.expected_state_version is None else body.expected_state_version,
            "context_ref": body.context_ref.model_dump() if body.context_ref else context_reference(current_context(state)),
            "intent": {
                "objective": current.title, "win_condition": current.win_condition,
                "priority": f"Review {len(current.ally_slots)} submitted slots from {current.patch_id} "
                            f"blueprint v{current.version} against the series pool. Verify role fit.",
                "fallback": current.fallback_plan, "required_pick": current.ally_slots[0].champion_id,
                "flexible_pick": reserve, "pick_order": body.pick_order, "window": "MANUAL",
            },
        }
        return self.store.mutate_in_transaction(db, "workspace.assess", workspace_id, command, principal=actor)
