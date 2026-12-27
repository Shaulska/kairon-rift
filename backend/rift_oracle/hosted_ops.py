# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Hosted operational and disaster-recovery tooling wired onto unified public.rift_* + hosted.* tables."""
from __future__ import annotations

import argparse
from datetime import timedelta
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

import psycopg
from psycopg.errors import LockNotAvailable

from .domain import DomainError
from .hosted_store import (
    HOSTED_SCHEMA_REV,
    HostedSettings,
    check_ready,
    compute_audit_hash,
    migrate,
    provision_active_member,
    provision_team,
    record_audit,
)

# Fixed table inventory in FK-safe COPY order (hosted.sessions is intentionally excluded and wiped on restore).
RESTORE_TABLES: tuple[str, ...] = (
    "public.rift_users",
    "public.rift_team_memberships",
    "public.rift_workspaces",
    "public.rift_contexts",
    "public.rift_commands",
    "public.rift_decision_ledger",
    "public.rift_playbook_blueprints",
    "public.rift_roster_comfort_overrides",
    "public.rift_scrim_match_metadata",
    "hosted.teams",
    "hosted.accounts",
    "hosted.members",
    "hosted.tickets",
    "hosted.deleted",
    "hosted.incidents",
    "hosted.audit",
    "hosted.audit_checkpoints",
)

TRUNCATE_TARGET_TABLES: tuple[str, ...] = (
    "public.rift_clash_riot_links",
    "hosted.sessions",
    "public.rift_auth_oidc_states",
    "public.rift_observer_commands",
    "public.rift_observer_sessions",
    *reversed(RESTORE_TABLES),
)

MIN_AUDIT_RETENTION_DAYS = 30


def close_release(cfg: HostedSettings) -> dict[str, Any]:
    """Park hosted.release.ready=false under an exclusive lock and record a close audit entry."""
    with psycopg.connect(cfg.url, connect_timeout=5) as db:
        with db.transaction():
            info = check_ready(db, cfg, offline=True, exclusive=True)
            db.execute("UPDATE hosted.release SET ready = FALSE WHERE singleton = TRUE")
            record_audit(
                db,
                "close",
                actor="system:close",
                detail={"installation": info["installation"], "build": info["release"]},
            )
    return {"installation": info["installation"], "build": info["release"], "ready": False}


def delete_workspace(cfg: HostedSettings, team_id: str, workspace_id: str) -> dict[str, Any]:
    """Delete a team workspace, record tombstone, scrub create receipt, invalidate team sessions, and audit."""
    ws_hash = hashlib.sha256(workspace_id.encode("utf-8")).hexdigest()
    with psycopg.connect(cfg.url, connect_timeout=5) as db:
        with db.transaction():
            check_ready(db, cfg, offline=True)
            tombstone = db.execute(
                "SELECT team FROM hosted.deleted WHERE workspace = %s FOR UPDATE",
                (workspace_id,),
            ).fetchone()
            if tombstone is not None:
                if str(tombstone[0]) != team_id:
                    raise DomainError("NOT_FOUND", "Workspace does not exist for this team.", 404)
                return {
                    "workspace_id": workspace_id,
                    "team_id": team_id,
                    "deleted": True,
                    "already_deleted": True,
                    "workspace_sha256": ws_hash,
                }

            ws_row = db.execute(
                "SELECT owner_team_id FROM public.rift_workspaces WHERE workspace_id = %s FOR UPDATE",
                (workspace_id,),
            ).fetchone()
            if ws_row is None or str(ws_row[0]) != team_id:
                raise DomainError("NOT_FOUND", "Workspace does not exist for this team.", 404)

            db.execute(
                "INSERT INTO hosted.deleted (workspace, team) VALUES (%s, %s)",
                (workspace_id, team_id),
            )
            db.execute("DELETE FROM public.rift_decision_ledger WHERE workspace_id = %s", (workspace_id,))
            db.execute("DELETE FROM public.rift_contexts WHERE workspace_id = %s", (workspace_id,))
            db.execute("DELETE FROM public.rift_commands WHERE workspace_id = %s", (workspace_id,))
            db.execute(
                """
                UPDATE public.rift_commands
                SET response = '{"deleted": true}'::jsonb
                WHERE operation = 'workspace.create' AND response->>'workspace_id' = %s
                """,
                (workspace_id,),
            )
            db.execute(
                "UPDATE public.rift_playbook_blueprints SET linked_workspace_id = NULL WHERE linked_workspace_id = %s",
                (workspace_id,),
            )
            db.execute("DELETE FROM public.rift_workspaces WHERE workspace_id = %s", (workspace_id,))

            invalidated = (
                db.execute(
                    """
                    DELETE FROM hosted.sessions
                    WHERE member IN (SELECT id FROM hosted.members WHERE team_id = %s)
                    """,
                    (team_id,),
                ).rowcount
                or 0
            )

            record_audit(
                db,
                "delete",
                actor="system:delete",
                team_id=team_id,
                detail={"workspace_sha256": ws_hash, "invalidated_sessions": int(invalidated)},
            )
    return {
        "workspace_id": workspace_id,
        "team_id": team_id,
        "deleted": True,
        "already_deleted": False,
        "workspace_sha256": ws_hash,
        "invalidated_sessions": int(invalidated),
    }


def verify_audit_integrity(db: psycopg.Connection) -> dict[str, int]:
    """Verify 1-to-1 integrity between hosted.audit and hosted.audit_checkpoints (409 on tamper)."""
    audits = db.execute(
        """
        SELECT seq, at, action, actor, team_id, request_id, method, path, status, ref_hash, detail
        FROM hosted.audit
        ORDER BY seq
        """
    ).fetchall()
    checkpoints = db.execute(
        """
        SELECT seq, at, ref_hash, retired_before
        FROM hosted.audit_checkpoints
        ORDER BY seq
        """
    ).fetchall()

    cp_by_seq: dict[int, tuple[Any, str, Any]] = {
        int(seq): (at, str(ref_hash), retired_before) for seq, at, ref_hash, retired_before in checkpoints
    }
    audit_seqs: set[int] = set()

    for seq, at, action, actor, team_id, request_id, method, path, status, ref_hash, detail in audits:
        seq_int = int(seq)
        audit_seqs.add(seq_int)
        expected = compute_audit_hash(
            action=str(action),
            actor=actor,
            team_id=team_id,
            request_id=request_id,
            method=method,
            path=path,
            status=status,
            detail=detail if isinstance(detail, dict) else {},
        )
        if str(ref_hash) != expected:
            raise DomainError(
                "AUDIT_INTEGRITY_VIOLATION",
                f"Audit row {seq_int} hash does not match row contents.",
                409,
            )
        cp = cp_by_seq.get(seq_int)
        if cp is None:
            raise DomainError(
                "AUDIT_INTEGRITY_VIOLATION",
                f"Audit row {seq_int} is missing its checkpoint.",
                409,
            )
        cp_at, cp_hash, retired_before = cp
        if retired_before is not None:
            raise DomainError(
                "AUDIT_INTEGRITY_VIOLATION",
                f"Audit row {seq_int} still exists despite retired checkpoint.",
                409,
            )
        if cp_hash != str(ref_hash) or cp_at != at:
            raise DomainError(
                "AUDIT_INTEGRITY_VIOLATION",
                f"Audit row {seq_int} does not match its checkpoint hash or timestamp.",
                409,
            )

    retired_count = 0
    for seq_int, (cp_at, _cp_hash, retired_before) in cp_by_seq.items():
        if retired_before is None:
            if seq_int not in audit_seqs:
                raise DomainError(
                    "AUDIT_INTEGRITY_VIOLATION",
                    f"Active audit row {seq_int} was unexpectedly deleted.",
                    409,
                )
        else:
            retired_count += 1
            if seq_int in audit_seqs:
                raise DomainError(
                    "AUDIT_INTEGRITY_VIOLATION",
                    f"Retired checkpoint {seq_int} still has a live audit row.",
                    409,
                )
            if retired_before - cp_at < timedelta(days=MIN_AUDIT_RETENTION_DAYS):
                raise DomainError(
                    "AUDIT_INTEGRITY_VIOLATION",
                    f"Checkpoint {seq_int} was retired before the {MIN_AUDIT_RETENTION_DAYS}-day retention minimum.",
                    409,
                )

    return {
        "audit_rows": len(audits),
        "checkpoints": len(checkpoints),
        "retired_checkpoints": retired_count,
    }


def _is_fresh_empty_installation(db: psycopg.Connection) -> bool:
    """Return True only when dest has zero tenant data and only bootstrap migrate/close audit entries."""
    for table in ("hosted.teams", "hosted.accounts", "hosted.members", "hosted.deleted", "public.rift_workspaces", "public.rift_commands"):
        count = db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
        if count and int(count[0]) > 0:
            return False
    non_bootstrap = db.execute(
        "SELECT COUNT(*) FROM hosted.audit WHERE action NOT IN ('migrate', 'close')"
    ).fetchone()
    return not non_bootstrap or int(non_bootstrap[0]) == 0


def verify_history(source_db: psycopg.Connection, dest_db: psycopg.Connection) -> dict[str, Any]:
    """Verify monotonic, tamper-free history from dest_db into source_db (raises 409 on rollback/tamper)."""
    src_audit = verify_audit_integrity(source_db)
    dst_audit = verify_audit_integrity(dest_db)

    overlap = source_db.execute(
        """
        SELECT d.workspace
        FROM hosted.deleted d
        JOIN public.rift_workspaces w ON w.workspace_id = d.workspace
        LIMIT 1
        """
    ).fetchone()
    if overlap is not None:
        raise DomainError(
            "HISTORY_INTEGRITY_VIOLATION",
            "Source authority contains a workspace present in hosted.deleted.",
            409,
        )

    if _is_fresh_empty_installation(dest_db):
        return {
            "fresh_target": True,
            "source_audit": src_audit,
            "dest_audit": dst_audit,
        }

    # 1. Monotonic hosted.audit_checkpoints
    src_cps = {
        int(seq): str(ref_hash)
        for seq, ref_hash in source_db.execute("SELECT seq, ref_hash FROM hosted.audit_checkpoints")
    }
    dst_cps = list(dest_db.execute("SELECT seq, ref_hash FROM hosted.audit_checkpoints ORDER BY seq"))
    for seq, ref_hash in dst_cps:
        seq_int = int(seq)
        if src_cps.get(seq_int) != str(ref_hash):
            raise DomainError(
                "HISTORY_CONFLICT",
                f"Audit checkpoint {seq_int} diverged or regressed between source and destination.",
                409,
            )

    # 2. Preserved hosted.deleted tombstones (never resurrected)
    src_deleted = {
        str(ws): str(team)
        for ws, team in source_db.execute("SELECT workspace, team FROM hosted.deleted")
    }
    src_workspaces = {
        str(ws): (owner_team, int((state or {}).get("state_version", 0)))
        for ws, owner_team, state in source_db.execute("SELECT workspace_id, owner_team_id, state FROM public.rift_workspaces")
    }
    for ws, team in dest_db.execute("SELECT workspace, team FROM hosted.deleted"):
        ws_id = str(ws)
        if src_deleted.get(ws_id) != str(team):
            raise DomainError(
                "HISTORY_CONFLICT",
                f"Deletion tombstone for workspace {ws_id} is missing in source.",
                409,
            )
        if ws_id in src_workspaces:
            raise DomainError(
                "HISTORY_CONFLICT",
                f"Deleted workspace {ws_id} was resurrected in source.",
                409,
            )

    # 3. Monotonic hosted.members revisions (cannot revert a REMOVED member)
    src_members = {
        str(mid): (str(status), int(rev))
        for mid, status, rev in source_db.execute("SELECT id, status, revision FROM hosted.members")
    }
    for mid, dst_status, dst_rev in dest_db.execute("SELECT id, status, revision FROM hosted.members"):
        m_key = str(mid)
        src_entry = src_members.get(m_key)
        if src_entry is None:
            raise DomainError("HISTORY_CONFLICT", f"Member {m_key} disappeared in source.", 409)
        src_status, src_rev = src_entry
        if src_rev < int(dst_rev):
            raise DomainError(
                "HISTORY_CONFLICT",
                f"Member {m_key} revision regressed ({src_rev} < {int(dst_rev)}).",
                409,
            )
        if str(dst_status) == "REMOVED" and src_status != "REMOVED":
            raise DomainError(
                "HISTORY_CONFLICT",
                f"Removed member {m_key} was reverted to {src_status}.",
                409,
            )

    # 4. Immutable public.rift_commands receipts (respecting hosted.deleted tombstones)
    src_cmds = {
        (str(a), str(op), str(ws), str(key)): (str(req_hash), resp)
        for a, op, ws, key, req_hash, resp in source_db.execute(
            "SELECT actor_id, operation, workspace_id, idempotency_key, request_hash, response FROM public.rift_commands"
        )
    }
    for a, op, ws, key, dst_hash, dst_resp in dest_db.execute(
        "SELECT actor_id, operation, workspace_id, idempotency_key, request_hash, response FROM public.rift_commands"
    ):
        cmd_key = (str(a), str(op), str(ws), str(key))
        src_cmd = src_cmds.get(cmd_key)
        if str(ws) in src_deleted:
            # Workspace-scoped commands are removed on workspace deletion.
            continue
        if str(op) == "workspace.create" and isinstance(dst_resp, dict):
            created_ws = dst_resp.get("workspace_id")
            if isinstance(created_ws, str) and created_ws in src_deleted:
                if src_cmd is None or src_cmd[0] != str(dst_hash) or src_cmd[1] != {"deleted": True}:
                    raise DomainError(
                        "HISTORY_CONFLICT",
                        f"Deleted workspace create receipt {created_ws} is missing or altered in source.",
                        409,
                    )
                continue
        if src_cmd is None or src_cmd[0] != str(dst_hash) or src_cmd[1] != dst_resp:
            raise DomainError(
                "HISTORY_CONFLICT",
                f"Command receipt {cmd_key} was altered or lost in source.",
                409,
            )

    # 5. Monotonic public.rift_workspaces state_version
    for ws, dst_team, dst_state in dest_db.execute(
        "SELECT workspace_id, owner_team_id, state FROM public.rift_workspaces"
    ):
        ws_id = str(ws)
        if ws_id in src_deleted:
            continue
        src_ws = src_workspaces.get(ws_id)
        if src_ws is None:
            raise DomainError(
                "HISTORY_CONFLICT",
                f"Workspace {ws_id} vanished without a deletion tombstone.",
                409,
            )
        src_team, src_ver = src_ws
        dst_ver = int((dst_state or {}).get("state_version", 0))
        if src_team != dst_team or src_ver < dst_ver:
            raise DomainError(
                "HISTORY_CONFLICT",
                f"Workspace {ws_id} regressed (version {src_ver} < {dst_ver} or team mismatch).",
                409,
            )

    return {
        "fresh_target": False,
        "source_audit": src_audit,
        "dest_audit": dst_audit,
    }


def _copy_table(src: psycopg.Connection, dst: psycopg.Connection, table: str) -> None:
    if table not in RESTORE_TABLES:
        raise ValueError(f"Unsupported restore table: {table!r}")
    with src.cursor() as src_cur, dst.cursor() as dst_cur:
        with src_cur.copy(f"COPY {table} TO STDOUT") as src_copy:
            with dst_cur.copy(f"COPY {table} FROM STDIN") as dst_copy:
                for data in src_copy:
                    dst_copy.write(data)


def _sync_serial_sequence(dst: psycopg.Connection, table: str, column: str) -> None:
    max_row = dst.execute(f"SELECT MAX({column}) FROM {table}").fetchone()
    max_val = max_row[0] if max_row else None
    seq_row = dst.execute("SELECT pg_get_serial_sequence(%s, %s)", (table, column)).fetchone()
    if seq_row and seq_row[0]:
        if max_val is None:
            dst.execute("SELECT setval(%s, 1, false)", (seq_row[0],))
        else:
            dst.execute("SELECT setval(%s, %s, true)", (seq_row[0], int(max_val)))


def reconcile_restore(target_cfg: HostedSettings, authority_cfg: HostedSettings) -> dict[str, Any]:
    """Reconcile and copy authoritative hosted state into a distinct target installation via PostgreSQL COPY."""
    if target_cfg.environment != authority_cfg.environment:
        raise DomainError("POLICY_DENIED", "Target and authority environments must match.", 409)
    if target_cfg.build != authority_cfg.build:
        raise DomainError("POLICY_DENIED", "Target and authority builds must match.", 409)

    with psycopg.connect(authority_cfg.url, connect_timeout=5) as src:
        src.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
        with src.transaction():
            try:
                src.execute("LOCK TABLE hosted.release IN EXCLUSIVE MODE NOWAIT")
            except LockNotAvailable as exc:
                raise DomainError("CONFLICT", "Authority release lock is currently held.", 409) from exc
            src_rel = check_ready(src, authority_cfg, offline=True)

            with psycopg.connect(target_cfg.url, connect_timeout=5) as dst:
                with dst.transaction():
                    try:
                        dst.execute("LOCK TABLE hosted.release IN EXCLUSIVE MODE NOWAIT")
                    except LockNotAvailable as exc:
                        raise DomainError("CONFLICT", "Target release lock is currently held.", 409) from exc
                    dst_rel = check_ready(dst, target_cfg, offline=True)

                    if src_rel["installation"] == dst_rel["installation"]:
                        raise DomainError(
                            "POLICY_DENIED",
                            "Restore target and authority must be distinct installations.",
                            409,
                        )
                    if (
                        src_rel["environment"] != dst_rel["environment"]
                        or src_rel["release"] != dst_rel["release"]
                        or src_rel["schema"] != HOSTED_SCHEMA_REV
                        or dst_rel["schema"] != HOSTED_SCHEMA_REV
                    ):
                        raise DomainError(
                            "POLICY_DENIED",
                            "Restore target and authority release metadata do not match.",
                            409,
                        )

                    history = verify_history(src, dst)

                    for table in TRUNCATE_TARGET_TABLES:
                        dst.execute(f"TRUNCATE TABLE {table} CASCADE")
                    for table in RESTORE_TABLES:
                        _copy_table(src, dst, table)

                    _sync_serial_sequence(dst, "public.rift_decision_ledger", "sequence")
                    _sync_serial_sequence(dst, "hosted.audit", "seq")

                    wiped_sessions = dst.execute("DELETE FROM hosted.sessions").rowcount or 0
                    cancelled_tickets = (
                        dst.execute(
                            "UPDATE hosted.tickets SET status = 'CANCELLED' WHERE status = 'PENDING'"
                        ).rowcount
                        or 0
                    )
                    dst.execute(
                        """
                        UPDATE hosted.release
                        SET environment = %s, installation = %s, revision = %s, build = %s,
                            ready = TRUE, verified_at = NOW()
                        WHERE singleton = TRUE
                        """,
                        (
                            dst_rel["environment"],
                            dst_rel["installation"],
                            HOSTED_SCHEMA_REV,
                            dst_rel["release"],
                        ),
                    )
                    seq, ref_hash = record_audit(
                        dst,
                        "reconcile",
                        actor="system:reconcile",
                        detail={
                            "source_installation": src_rel["installation"],
                            "target_installation": dst_rel["installation"],
                            "build": dst_rel["release"],
                            "cancelled_tickets": int(cancelled_tickets),
                            "wiped_sessions": int(wiped_sessions),
                        },
                    )
    return {
        "source_installation": src_rel["installation"],
        "target_installation": dst_rel["installation"],
        "cancelled_tickets": int(cancelled_tickets),
        "wiped_sessions": int(wiped_sessions),
        "audit_seq": seq,
        "audit_ref_hash": ref_hash,
        "history": history,
        "ready": True,
    }


def retire_expired_audit(cfg: HostedSettings, *, retention_days: int = MIN_AUDIT_RETENTION_DAYS) -> dict[str, Any]:
    """Atomically retire hosted.audit rows older than retention_days (>= 30) while stamping checkpoints."""
    if retention_days < MIN_AUDIT_RETENTION_DAYS:
        raise DomainError(
            "POLICY_DENIED",
            f"Audit retention cannot be shorter than {MIN_AUDIT_RETENTION_DAYS} days.",
            409,
        )
    with psycopg.connect(cfg.url, connect_timeout=5) as db:
        with db.transaction():
            check_ready(db, cfg, offline=True)
            rows = db.execute(
                """
                WITH retired AS (
                    DELETE FROM hosted.audit
                    WHERE at <= NOW() - make_interval(days => %s)
                    RETURNING seq
                )
                UPDATE hosted.audit_checkpoints c
                SET retired_before = NOW()
                FROM retired r
                WHERE c.seq = r.seq AND c.retired_before IS NULL
                RETURNING c.seq
                """,
                (int(retention_days),),
            ).fetchall()
            retired_count = len(rows)
            record_audit(
                db,
                "audit.retire",
                actor="system:retire",
                detail={"retention_days": int(retention_days), "retired_rows": retired_count},
            )
    return {"retention_days": int(retention_days), "retired_rows": retired_count}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Kairon Rift hosted mode operations CLI.")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("migrate", help="Idempotently initialize unified + hosted PostgreSQL schema.")

    prov = sub.add_parser("provision-team", help="Provision a hosted team and initial MEMBERSHIP_ADMIN invite.")
    prov.add_argument("--team-id", required=True)
    prov.add_argument("--team-label", required=True)
    prov.add_argument("--org-id", required=True)
    prov.add_argument("--org-name", required=True)
    prov.add_argument("--admin-email", required=True)

    active = sub.add_parser(
        "provision-active-member",
        help="Offline operator helper: create/reuse a team and immediately activate a member (reads password from stdin).",
    )
    active.add_argument("--team-id", required=True)
    active.add_argument("--team-label", required=True)
    active.add_argument("--org-id", required=True)
    active.add_argument("--org-name", required=True)
    active.add_argument("--email", required=True)
    active.add_argument("--display-name", default=None)
    active.add_argument("--role", choices=("COACH", "ANALYST", "VIEWER", "NONE"), default="COACH")
    active.add_argument(
        "--grants",
        default="EXPORT_STAFF,EXPORT_PLAYERS",
        help="Comma-separated grants (default EXPORT_STAFF,EXPORT_PLAYERS; empty string for none).",
    )
    active.add_argument(
        "--password-stdin",
        action="store_true",
        required=True,
        help="Read the account password from stdin (single line) so it never appears in process arguments.",
    )

    sub.add_parser("close-release", help="Park hosted.release.ready=false for maintenance or backup.")

    del_ws = sub.add_parser("delete-workspace", help="Delete a workspace and write tombstone + scrubbed receipt.")
    del_ws.add_argument("--team-id", required=True)
    del_ws.add_argument("--workspace-id", required=True)

    rec = sub.add_parser("reconcile-restore", help="Reconcile and restore from an authoritative PostgreSQL DB.")
    rec.add_argument("--authority-url", required=True)
    rec.add_argument("--authority-inbox", type=Path, required=True)
    rec.add_argument("--authority-origin", default=None)

    ret = sub.add_parser("retire-audit", help="Retire audit rows older than retention_days (>= 30).")
    ret.add_argument("--retention-days", type=int, default=MIN_AUDIT_RETENTION_DAYS)

    sub.add_parser("verify-audit", help="Verify 1-to-1 audit and checkpoint integrity.")

    args = parser.parse_args(argv)
    cfg = HostedSettings.from_env()

    if args.command == "migrate":
        out = migrate(cfg)
    elif args.command == "provision-team":
        res = provision_team(
            cfg,
            team_id=args.team_id,
            team_label=args.team_label,
            organization_id=args.org_id,
            organization_name=args.org_name,
            admin_email=args.admin_email,
        )
        # Never print raw invite secrets to stdout; operator reads the 0o600 inbox file directly.
        out = {k: v for k, v in res.items() if k != "token"}
    elif args.command == "provision-active-member":
        raw_pw = sys.stdin.readline().rstrip("\r\n")
        parsed_role = None if args.role == "NONE" else args.role
        parsed_grants = [item.strip() for item in args.grants.split(",") if item.strip()]
        out = provision_active_member(
            cfg,
            team_id=args.team_id,
            team_label=args.team_label,
            organization_id=args.org_id,
            organization_name=args.org_name,
            email=args.email,
            password=raw_pw,
            display_name=args.display_name,
            role=parsed_role,
            grants=parsed_grants,
        )
    elif args.command == "close-release":
        out = close_release(cfg)
    elif args.command == "delete-workspace":
        out = delete_workspace(cfg, args.team_id, args.workspace_id)
    elif args.command == "reconcile-restore":
        authority_cfg = HostedSettings(
            url=args.authority_url,
            origin=args.authority_origin or cfg.origin,
            inbox=args.authority_inbox,
            environment=cfg.environment,
            build=cfg.build,
        )
        out = reconcile_restore(cfg, authority_cfg)
    elif args.command == "retire-audit":
        out = retire_expired_audit(cfg, retention_days=args.retention_days)
    elif args.command == "verify-audit":
        with psycopg.connect(cfg.url, connect_timeout=5) as db:
            out = verify_audit_integrity(db)
    else:
        raise SystemExit(2)

    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
