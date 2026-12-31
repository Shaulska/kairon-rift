# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Atomic series reset. Keep the original identity, context and review ledger intact."""
from datetime import UTC, datetime
from uuid import uuid4

from psycopg.types.json import Jsonb

from . import domain, fixture
from .auth import require_operation, require_team_access


def _fresh_series(state, workspace_id, actor_id, catalog_path):
    if not fixture.is_manual(state):
        return domain.new_state(workspace_id, state["fixture_id"])
    source = state["manual_series"]
    home, away = source["teams"]
    first = source["map_selections"]["1"]
    clean = domain.new_manual_state(workspace_id, {
        "home_team_id": home["team_id"], "home_team_name": home["name"],
        "away_team_id": away["team_id"], "away_team_name": away["name"],
        "staff_team_id": state["staff_team_id"], "series_format": source["series_format"],
        "ruleset_id": source["ruleset_id"], "patch_id": source["patch_id"],
        "blue_team_id": first["blue_team_id"], "first_pick_team_id": first["first_pick_team_id"],
        "champion_pool": [c["champion_id"] for c in source["champions"]],
    }, actor_id=actor_id, catalog_path=catalog_path)
    # Preserve the original edition even if the local catalog has been refreshed.
    for key in ("champions", "universe_source"):
        clean["manual_series"][key] = source[key]
    return clean


def _record(db, store, state, operation, request_hash, actor):
    view = domain.snapshot(state)
    store._save_context(db, state["workspace_id"], view)
    db.execute(
        "INSERT INTO rift_decision_ledger(workspace_id,operation,request_hash,snapshot,actor_id,actor_role) "
        "VALUES (%s,%s,%s,%s,%s,%s)",
        (state["workspace_id"], operation, request_hash, Jsonb(view), actor.actor_id, actor.role),
    )
    return view


def change_series(store, actor, body, *, restore):
    require_operation(actor, "draft.lock")
    require_operation(actor, "workspace.create")
    source = body["workspace_id"]
    # Creation receipts are subject to the normal hosted deletion tombstone protocol.
    operation = "workspace.restore" if restore else "workspace.create"
    request_hash = domain.digest({"series": "restore" if restore else "clear", "command": body})
    key = body["idempotency_key"]
    with store.connect() as db:
        row = db.execute("SELECT state, owner_team_id FROM rift_workspaces WHERE workspace_id=%s FOR UPDATE",
                         (source,)).fetchone()
        if not row:
            raise domain.DomainError("NOT_FOUND", "Series not found.", 404)
        require_team_access(actor, row[1])
        previous = store._lookup_command(db, operation, source, key, request_hash, actor_id=actor.actor_id)
        if previous == {"deleted": True}:
            raise domain.DomainError("NOT_FOUND", "The new series was deleted.", 404)
        if previous is not None:
            return previous
        state = domain.restore_open_replay(row[0])
        store._check_context(db, state, body, restoring=restore)
        now = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        if restore:
            state["series_backup"]["restored_at"] = now
        else:
            successor = _fresh_series(state, "ws-" + uuid4().hex, actor.actor_id, store.catalog_path)
            successor["reset_from"] = source
            successor["reset_at"] = now
            state["series_backup"] = {"saved_at": now, "successor_id": successor["workspace_id"]}
        # As with a role-task edit, rebind only a current proposal. Never revive
        # a stale proposal or modify the context of a coach's past approval.
        plan = state.get("plan")
        current_proposal = (plan and plan["lifecycle"] == "PROPOSED"
                            and plan["originating_context_ref"] == body["context_ref"])
        domain.bump(state)
        if current_proposal:
            plan["originating_context_ref"] = domain.context_reference(domain.current_context(state))
        db.execute("UPDATE rift_workspaces SET state=%s WHERE workspace_id=%s", (Jsonb(state), source))
        response = _record(db, store, state, "series.restore" if restore else "series.archive", request_hash, actor)
        if not restore:
            db.execute("INSERT INTO rift_workspaces (workspace_id,state,owner_team_id) VALUES (%s,%s,%s)",
                       (successor["workspace_id"], Jsonb(successor), row[1]))
            response = _record(db, store, successor, "series.reset", request_hash, actor)
        store._save_command(db, operation, source, key, request_hash, response, actor_id=actor.actor_id)
        return response


def series_history(store, actor, offset):
    """Only reset-related series. Do not enumerate other workspaces or return staff notes."""
    require_operation(actor, "draft.lock")
    require_operation(actor, "workspace.create")
    owner = None if actor.auth_mode == "LOCAL_LOOPBACK" else actor.team_id
    if actor.auth_mode != "LOCAL_LOOPBACK":
        require_team_access(actor, owner)
    with store.connect() as db:
        rows = db.execute("""
            SELECT workspace_id, state->'series_backup', state->>'reset_at',
                   state->>'game_no', state->>'stage', state->'scores',
                   state #> '{manual_series,teams}', state->>'patch_id', state->>'fixture_id'
            FROM rift_workspaces
            WHERE owner_team_id IS NOT DISTINCT FROM %s AND (state ? 'series_backup' OR state ? 'reset_from')
            ORDER BY COALESCE(state #>> '{series_backup,saved_at}', state->>'reset_at') DESC, workspace_id
            LIMIT 21 OFFSET %s
        """, (owner, offset)).fetchall()
    entries = []
    for wid, backup, reset_at, game, stage, scores, teams, patch, fixture_id in rows[:20]:
        teams = teams or fixture.teams_for({"fixture_id": fixture_id})
        entries.append({
            "workspace_id": wid, "game_no": int(game), "stage": stage,
            "label": " vs ".join(t["name"] for t in teams),
            "score": "–".join(str(scores[t["team_id"]]) for t in teams),
            "patch_id": patch, "saved_at": backup["saved_at"] if backup else reset_at,
            "status": "ACTIVE" if not backup else "RESTORED" if backup.get("restored_at") else "BACKUP",
        })
    return {"entries": entries, "has_more": len(rows) > 20}


def practice_series(store, actor):
    """Return only team-owned preset summaries, newest confirmed revision first."""
    require_operation(actor, "workspace.read")
    owner = None if actor.auth_mode == "LOCAL_LOOPBACK" else actor.team_id
    require_team_access(actor, owner)
    with store.connect() as db:
        rows = db.execute("""
            SELECT w.workspace_id, state->>'game_no', state->>'stage', state->'scores',
                   state #> '{manual_series,teams}', state->>'patch_id', state->>'state_version',
                   latest.recorded_at
            FROM rift_workspaces w
            CROSS JOIN LATERAL (
                SELECT recorded_at FROM rift_decision_ledger
                WHERE workspace_id = w.workspace_id ORDER BY sequence DESC LIMIT 1
            ) latest
            WHERE owner_team_id IS NOT DISTINCT FROM %s
              AND state->>'fixture_id' = 'practice-cloud9-g2' AND NOT (state ? 'series_backup')
            ORDER BY latest.recorded_at DESC, w.workspace_id DESC
            LIMIT 20
        """, (owner,)).fetchall()
    return {"entries": [
        {
            "workspace_id": wid, "game_no": int(game), "stage": stage,
            "label": " vs ".join(team["name"] for team in teams),
            "score": "–".join(str(scores[team["team_id"]]) for team in teams),
            "patch_id": patch, "state_version": int(version),
            "saved_at": saved.astimezone(UTC).isoformat().replace("+00:00", "Z"),
        }
        for wid, game, stage, scores, teams, patch, version, saved in rows
    ]}
