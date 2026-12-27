# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Team-scoped, expiring Riot links. Manual preparation and stage evidence remain independent."""
from datetime import UTC, datetime
from hashlib import sha256
import os
from uuid import uuid4

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .adapters.kb.riot_soloq import RiotRateLimitError
from .adapters.kb.riot_team_sync import QUEUES, RiotTeamSyncClient
from .auth import StaffPrincipal
from .clash_sync_models import RiotClashLinkSyncRequest, RiotClashLinkView, RiotClashSyncStatusResponse
from .domain import DomainError
from .store import Store

_COLUMNS = """
    link_id, role, platform, riot_game_name || '#' || riot_tag_line AS riot_id_display,
    consent_recorded_at_utc, synced_at_utc, expires_at_utc, summary_json AS summary
"""
_PRUNE = "DELETE FROM rift_clash_riot_links WHERE expires_at_utc <= NOW()"
_PENDING = "Live Riot API sync is waiting for Riot Production API Key approval. Use manual pool selection in the meantime."


def status():
    enabled = os.getenv("RIFT_RIOT_SYNC_ENABLED", "").strip().lower() in {"true", "1", "yes"}
    if enabled:
        key = os.getenv("RIFT_RIOT_API_KEY", "")
        enabled = bool(key.strip()) and key.isascii() and key.isprintable()
    return RiotClashSyncStatusResponse(
        sync_enabled=enabled, status="ACTIVE" if enabled else "RIOT_KEY_PENDING_PRODUCTION",
        supported_queues=list(QUEUES), cache_ttl_days=30, rso_status="PLANNED_ON_PRODUCTION_APPROVAL",
        own_team_consent_required=True,
    )


def _scope(actor: StaffPrincipal, *, write=False):
    team = "local" if actor.auth_mode == "LOCAL_LOOPBACK" else actor.team_id
    if not team or actor.role not in ("COACH", "ANALYST", "VIEWER") or (write and actor.role == "VIEWER"):
        raise DomainError("FORBIDDEN_ROLE", "A coaching team role is required for this operation.", 403)
    return actor.auth_mode, team


def _view(row):
    for field in ("consent_recorded_at_utc", "synced_at_utc", "expires_at_utc"):
        row[field] = row[field].astimezone(UTC).isoformat()
    return RiotClashLinkView(**row)


def prune(store: Store):
    with store.connect() as db:
        db.execute(_PRUNE)


def links(store: Store, actor):
    scope = _scope(actor)
    with store.connect() as db, db.cursor(row_factory=dict_row) as cur:
        # Reads hide expired links immediately. The periodic sweep removes them.
        cur.execute(f"""SELECT {_COLUMNS} FROM rift_clash_riot_links
                        WHERE auth_mode=%s AND team_scope=%s AND expires_at_utc > NOW() ORDER BY role""", scope)
        return {"links": [_view(row) for row in cur]}


def _lock(db, scope, *, wait):
    # Serialize refresh and unlink across workers. A pending refresh must never resurrect a deleted link.
    key = ("clash:" + ":".join(scope),)
    if wait:
        db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", key)
    elif not db.execute("SELECT pg_try_advisory_xact_lock(hashtextextended(%s, 0))", key).fetchone()[0]:
        raise DomainError("SYNC_BUSY", "A team sync is in progress. Try again when it finishes.", 409)


def delete(store: Store, actor, link_id=None):
    scope = _scope(actor, write=True)
    with store.connect() as db:
        _lock(db, scope, wait=True)
        db.execute(_PRUNE)
        removed = db.execute("""DELETE FROM rift_clash_riot_links WHERE auth_mode=%s AND team_scope=%s
                                AND (%s::text IS NULL OR link_id=%s)""", (*scope, link_id, link_id))
        return dict(deleted_count=removed.rowcount, deleted_at_utc=datetime.now(UTC).isoformat())


def sync(store: Store, actor, body: RiotClashLinkSyncRequest):
    scope = _scope(actor, write=True)
    if not body.consent_confirmed:
        raise DomainError("INVALID_SCHEMA", "Confirm explicit own-team consent before linking.", 400)
    if body.force_refresh and actor.auth_mode != "LOCAL_LOOPBACK":
        raise DomainError("FORBIDDEN_ROLE", "Only local verification permits a forced refresh.", 403)
    if not status().sync_enabled:
        raise DomainError("RIOT_SYNC_UNAVAILABLE", _PENDING, 503, _PENDING)
    with store.connect() as db:
        _lock(db, scope, wait=False)
        db.execute(_PRUNE)
        rows = db.execute("""
            SELECT role, puuid_hash, riot_game_name, riot_tag_line, synced_at_utc > NOW() - interval '10 minutes'
            FROM rift_clash_riot_links WHERE auth_mode=%s AND team_scope=%s
        """, scope).fetchall()

        def check_available(digest=None):
            for role, stored, name, tag, recent in rows:
                same_name = (name.casefold(), tag.casefold()) == (body.game_name.casefold(), body.tag_line.casefold())
                same_player = same_name if digest is None else digest == stored
                if same_player and recent and not body.force_refresh:
                    raise DomainError("RIOT_SYNC_COOLDOWN", "Wait ten minutes between refreshes for this player.", 429)
                if digest is not None and (role == body.role) != (stored == digest):
                    raise DomainError("RIOT_LINK_CONFLICT", "Unlink the existing player or role before replacing it.", 409)

        check_available()
        try:
            client = RiotTeamSyncClient()
            account = client.resolve_account(body.game_name, body.tag_line, body.platform)
            uid = account["puuid"]
            digest = sha256(uid.encode()).hexdigest()
            check_available(digest)
            summary = client.pool_summary(uid, body.platform, store.catalog_path)
        except RiotRateLimitError:
            raise
        except (ValueError, KeyError, TypeError, RuntimeError, OSError, AttributeError, OverflowError):
            raise DomainError("RIOT_SYNC_FAILED", "Could not verify this pool. Check the Riot ID, platform and catalog.",
                              502, "Keep manual picks and retry later.") from None
        with db.cursor(row_factory=dict_row) as cur:
            cur.execute(f"""
                INSERT INTO rift_clash_riot_links
                    (link_id, auth_mode, team_scope, owner_actor_id, role, platform, riot_game_name, riot_tag_line,
                     puuid_hash, puuid_value, consent_confirmed, consent_recorded_at_utc, summary_json,
                     synced_at_utc, expires_at_utc)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,TRUE,NOW(),%s,%s,%s)
                ON CONFLICT (auth_mode, team_scope, puuid_hash) DO UPDATE SET
                    owner_actor_id=excluded.owner_actor_id, platform=excluded.platform,
                    riot_game_name=excluded.riot_game_name, riot_tag_line=excluded.riot_tag_line,
                    consent_recorded_at_utc=excluded.consent_recorded_at_utc, summary_json=excluded.summary_json,
                    synced_at_utc=excluded.synced_at_utc, expires_at_utc=excluded.expires_at_utc
                RETURNING {_COLUMNS}
            """, (uuid4().hex, *scope, actor.actor_id, body.role, body.platform, account["gameName"],
                  account["tagLine"], digest, uid, Jsonb(summary.model_dump()), summary.synced_at_utc, summary.expires_at_utc))
            return _view(cur.fetchone())
