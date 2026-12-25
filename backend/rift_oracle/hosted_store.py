# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Hosted multi-tenant PostgreSQL authority, sessions, tickets, and tamper-evident audit checkpoints."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
from typing import Any, Literal
from urllib.parse import urlparse
from uuid import uuid4

import psycopg
from psycopg.errors import LockNotAvailable, UniqueViolation
from psycopg.types.json import Jsonb

from .accounts_auth import Attempts, hash_password, normalize_email, verify_password
from .auth import StaffPrincipal, hash_token
from .domain import DomainError
from .hosted_models import (
    HostedEnvironment,
    HostedGrant,
    HostedInviteResponse,
    HostedMemberStatus,
    HostedMemberView,
    HostedRole,
    HostedSessionView,
    validate_hosted_role_grants,
)
from .store import Store

HOSTED_MODE: Literal["HOSTED_TEAM"] = "HOSTED_TEAM"
HOSTED_COOKIE = "__Host-kairon-team"
HOSTED_SCHEMA_REV = 1
SESSION_TTL_SECONDS = 8 * 3600
INVITE_TTL_SECONDS = 24 * 3600
RECOVER_TTL_SECONDS = 3600
RECOVER_COOLDOWN_SECONDS = 300

_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_UNSET = object()


def _iso_utc(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _validate_https_origin(raw: str) -> str:
    if not isinstance(raw, str):
        raise ValueError("Hosted origin must be an HTTPS URL string.")
    origin = raw.strip()
    if not origin or "*" in origin or any(ch.isspace() for ch in origin):
        raise ValueError("Hosted origin cannot be empty, contain whitespace, or use wildcards.")
    parsed = urlparse(origin)
    if (
        parsed.scheme.lower() != "https"
        or not parsed.netloc
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError(f"Hosted origin must be a bare https:// origin without credentials: {raw!r}")
    return f"https://{parsed.netloc.lower()}"


def ensure_private_inbox(path: Path, *, create: bool = True) -> Path:
    """Verify inbox is an absolute, non-symlink directory restricted to mode 0o700."""
    if not path.is_absolute():
        raise ValueError(f"Hosted inbox path must be absolute: {path}")
    if path.is_symlink():
        raise DomainError("UNAVAILABLE", "Hosted inbox cannot be a symbolic link.", 503)
    if not path.exists():
        if not create:
            raise DomainError("UNAVAILABLE", "Hosted inbox directory does not exist.", 503)
        path.mkdir(parents=True, mode=0o700, exist_ok=True)
        os.chmod(path, 0o700)
    st = os.lstat(path)
    if not stat.S_ISDIR(st.st_mode) or stat.S_ISLNK(st.st_mode):
        raise DomainError("UNAVAILABLE", "Hosted inbox must be a private directory.", 503)
    mode = stat.S_IMODE(st.st_mode)
    if mode != 0o700:
        raise DomainError("UNAVAILABLE", f"Hosted inbox must have 0o700 permissions (found {oct(mode)}).", 503)
    return path


def write_inbox_ticket(inbox: Path, ticket_id: str, payload: dict[str, Any]) -> Path:
    """Atomically write a single-use ticket payload to the private inbox with mode 0o600."""
    ensure_private_inbox(inbox, create=True)
    if not _SAFE_ID_RE.fullmatch(ticket_id):
        raise ValueError(f"Invalid ticket_id: {ticket_id!r}")
    target = inbox / f"{ticket_id}.json"
    tmp_path = inbox / f".{ticket_id}.{secrets.token_hex(6)}.tmp"
    encoded = (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8")
    fd = os.open(tmp_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target)
    except BaseException:
        with suppress_os_error():
            tmp_path.unlink(missing_ok=True)
        raise
    return target


class suppress_os_error:
    def __enter__(self):
        return None

    def __exit__(self, exc_type, _exc, _tb):
        return exc_type is not None and issubclass(exc_type, OSError)


@dataclass(frozen=True)
class HostedSettings:
    url: str = field(repr=False)
    origin: str
    inbox: Path
    environment: HostedEnvironment
    build: str
    installation_id: str | None = None
    trust_proxy_proto: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.url, str) or not self.url.strip():
            raise ValueError("HostedSettings.url must be a non-empty PostgreSQL connection URL.")
        normalized_origin = _validate_https_origin(self.origin)
        object.__setattr__(self, "origin", normalized_origin)
        inbox_path = self.inbox if isinstance(self.inbox, Path) else Path(self.inbox)
        if not inbox_path.is_absolute():
            raise ValueError("HostedSettings.inbox must be an absolute Path.")
        object.__setattr__(self, "inbox", inbox_path)
        if self.environment not in ("test", "staging", "production"):
            raise ValueError(f"Invalid hosted environment: {self.environment!r}")
        build_clean = self.build.strip() if isinstance(self.build, str) else ""
        if not build_clean or len(build_clean) > 120:
            raise ValueError("HostedSettings.build must be a non-empty string.")
        object.__setattr__(self, "build", build_clean)
        if self.installation_id is not None:
            inst = self.installation_id.strip()
            if not _SAFE_ID_RE.fullmatch(inst):
                raise ValueError(f"Invalid installation_id: {self.installation_id!r}")
            object.__setattr__(self, "installation_id", inst)

    @property
    def origin_netloc(self) -> str:
        return urlparse(self.origin).netloc.lower()

    @property
    def origin_host(self) -> str:
        return (urlparse(self.origin).hostname or "").lower()

    @classmethod
    def from_env(cls) -> HostedSettings:
        url = os.environ.get("RIFT_DATABASE_URL", "").strip()
        origin = os.environ.get("RIFT_HOSTED_ORIGIN", "").strip()
        inbox_raw = os.environ.get("RIFT_HOSTED_INBOX", "").strip()
        environment = os.environ.get("RIFT_HOSTED_ENV", "production").strip()
        build = os.environ.get("RIFT_HOSTED_BUILD", "0.1.0").strip()
        installation_id = os.environ.get("RIFT_HOSTED_INSTALLATION_ID", "").strip() or None
        trust_proxy = os.environ.get("RIFT_TRUST_PROXY_PROTO", "").strip().lower() in ("1", "true", "yes")
        if not url:
            raise RuntimeError("RIFT_DATABASE_URL is required in hosted mode.")
        if not origin:
            raise RuntimeError("RIFT_HOSTED_ORIGIN (https://...) is required in hosted mode.")
        if not inbox_raw:
            raise RuntimeError("RIFT_HOSTED_INBOX (absolute 0o700 path) is required in hosted mode.")
        return cls(
            url=url,
            origin=origin,
            inbox=Path(inbox_raw),
            environment=environment,  # type: ignore[arg-type]
            build=build,
            installation_id=installation_id,
            trust_proxy_proto=trust_proxy,
        )


def compute_audit_hash(
    *,
    action: str,
    actor: str | None,
    team_id: str | None,
    request_id: str | None,
    method: str | None,
    path: str | None,
    status: int | None,
    detail: dict[str, Any],
) -> str:
    """Compute canonical SHA-256 hash over every mutable hosted.audit column."""
    payload = {
        "action": action,
        "actor": actor,
        "team_id": team_id,
        "request_id": request_id,
        "method": method,
        "path": path,
        "status": status,
        "detail": detail,
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def record_audit(
    db: psycopg.Connection,
    action: str,
    *,
    actor: str | None = None,
    team_id: str | None = None,
    request_id: str | None = None,
    method: str | None = None,
    path: str | None = None,
    status: int | None = None,
    detail: dict[str, Any] | None = None,
) -> tuple[int, str]:
    """Append an audit row and matching checkpoint atomically within the active transaction."""
    clean_detail = detail or {}
    ref_hash = compute_audit_hash(
        action=action,
        actor=actor,
        team_id=team_id,
        request_id=request_id,
        method=method,
        path=path,
        status=status,
        detail=clean_detail,
    )
    row = db.execute(
        """
        INSERT INTO hosted.audit (action, actor, team_id, request_id, method, path, status, ref_hash, detail)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING seq, at
        """,
        (action, actor, team_id, request_id, method, path, status, ref_hash, Jsonb(clean_detail)),
    ).fetchone()
    assert row is not None
    seq, at = row
    db.execute(
        """
        INSERT INTO hosted.audit_checkpoints (seq, at, ref_hash, retired_before)
        VALUES (%s, %s, %s, NULL)
        """,
        (seq, at, ref_hash),
    )
    return int(seq), ref_hash


def migrate(cfg: HostedSettings) -> dict[str, Any]:
    """Idempotently initialize unified public.rift_* tables and hosted schema."""
    ensure_private_inbox(cfg.inbox, create=True)
    Store(cfg.url).initialize()
    ddl = Path(__file__).with_name("hosted.sql").read_text(encoding="utf-8")
    with psycopg.connect(cfg.url, connect_timeout=5) as db:
        db.execute(ddl)
        with db.transaction():
            existing = db.execute(
                "SELECT environment, installation, revision, build, ready FROM hosted.release WHERE singleton = TRUE FOR UPDATE"
            ).fetchone()
            if existing is not None:
                env_val, inst_val, _rev, _build, _ready = existing
                if env_val != cfg.environment:
                    raise DomainError(
                        "POLICY_DENIED",
                        f"Existing release environment {env_val!r} does not match {cfg.environment!r}.",
                        409,
                    )
                if cfg.installation_id is not None and cfg.installation_id != inst_val:
                    raise DomainError(
                        "POLICY_DENIED",
                        "Configured installation_id does not match existing hosted.release binding.",
                        409,
                    )
                # Park existing release cleanly during upgrade, then mark ready.
                db.execute("UPDATE hosted.release SET ready = FALSE WHERE singleton = TRUE")
                db.execute(
                    """
                    UPDATE hosted.release
                    SET revision = %s, build = %s, ready = TRUE, verified_at = NOW()
                    WHERE singleton = TRUE
                    """,
                    (HOSTED_SCHEMA_REV, cfg.build),
                )
                installation = str(inst_val)
            else:
                installation = cfg.installation_id or ("inst-" + uuid4().hex[:16])
                db.execute(
                    """
                    INSERT INTO hosted.release (singleton, environment, installation, revision, build, ready, verified_at)
                    VALUES (TRUE, %s, %s, %s, %s, TRUE, NOW())
                    """,
                    (cfg.environment, installation, HOSTED_SCHEMA_REV, cfg.build),
                )
            record_audit(
                db,
                "migrate",
                actor="system:migrate",
                detail={
                    "environment": cfg.environment,
                    "installation": installation,
                    "revision": HOSTED_SCHEMA_REV,
                    "build": cfg.build,
                },
            )
    return {
        "environment": cfg.environment,
        "installation": installation,
        "revision": HOSTED_SCHEMA_REV,
        "build": cfg.build,
        "ready": True,
    }


def check_ready(
    db: psycopg.Connection,
    cfg: HostedSettings,
    *,
    offline: bool = False,
    worker: bool = False,
    exclusive: bool = False,
) -> dict[str, Any]:
    """Verify hosted.release matches cfg and is ready; fail closed with 503 UNAVAILABLE."""
    if exclusive:
        try:
            db.execute("LOCK TABLE hosted.release IN EXCLUSIVE MODE NOWAIT")
        except LockNotAvailable as exc:
            raise DomainError("UNAVAILABLE", "Hosted release is locked for maintenance.", 503) from exc
    try:
        row = db.execute(
            """
            SELECT environment, installation, revision, build, ready, worker_at, backup_at, verified_at
            FROM hosted.release
            WHERE singleton = TRUE
            """
        ).fetchone()
    except psycopg.Error as exc:
        raise DomainError("UNAVAILABLE", "Hosted release table is unavailable.", 503) from exc
    if row is None:
        raise DomainError("UNAVAILABLE", "Hosted release is not initialized; run migrate first.", 503)
    env_val, installation, revision, build, ready, worker_at, backup_at, verified_at = row
    if env_val != cfg.environment or int(revision) != HOSTED_SCHEMA_REV or build != cfg.build:
        raise DomainError("UNAVAILABLE", "Hosted release version or environment mismatch.", 503)
    if cfg.installation_id is not None and cfg.installation_id != installation:
        raise DomainError("UNAVAILABLE", "Hosted installation binding mismatch.", 503)
    if not offline and not bool(ready):
        raise DomainError("UNAVAILABLE", "Hosted release is currently parked for maintenance.", 503)
    if worker and worker_at is None:
        raise DomainError("UNAVAILABLE", "Hosted background worker heartbeat is not recorded.", 503)
    if not offline:
        ensure_private_inbox(cfg.inbox, create=False)
    return {
        "release": str(build),
        "schema": int(revision),
        "environment": str(env_val),
        "installation": str(installation),
        "ready": bool(ready),
        "mode": HOSTED_MODE,
        "worker_at": _iso_utc(worker_at) if worker_at else None,
        "backup_at": _iso_utc(backup_at) if backup_at else None,
        "verified_at": _iso_utc(verified_at) if verified_at else None,
    }


def _validate_id(value: str, label: str) -> str:
    cleaned = value.strip() if isinstance(value, str) else ""
    if not _SAFE_ID_RE.fullmatch(cleaned):
        raise DomainError("INVALID_SCHEMA", f"Invalid {label}: {value!r}", 422)
    return cleaned


def _validate_label(value: str, label: str) -> str:
    cleaned = value.strip() if isinstance(value, str) else ""
    if not cleaned or len(cleaned) > 120 or any(ord(ch) < 32 for ch in cleaned):
        raise DomainError("INVALID_SCHEMA", f"Invalid {label}.", 422)
    return cleaned


def _validate_email_or_422(email: str) -> str:
    try:
        return normalize_email(email)
    except ValueError:
        raise DomainError("INVALID_SCHEMA", "Enter a valid email address.", 422) from None


def provision_team(
    cfg: HostedSettings,
    *,
    team_id: str,
    team_label: str,
    organization_id: str,
    organization_name: str,
    admin_email: str,
) -> dict[str, Any]:
    """Create a hosted team and issue an initial MEMBERSHIP_ADMIN invite ticket."""
    tid = _validate_id(team_id, "team_id")
    tlabel = _validate_label(team_label, "team_label")
    oid = _validate_id(organization_id, "organization_id")
    oname = _validate_label(organization_name, "organization_name")
    email = _validate_email_or_422(admin_email)
    ensure_private_inbox(cfg.inbox, create=True)

    raw_token = secrets.token_urlsafe(32)
    ticket_id = "tkt-" + uuid4().hex[:16]
    fingerprint = hash_token(raw_token)
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=INVITE_TTL_SECONDS)

    with psycopg.connect(cfg.url, connect_timeout=5) as db:
        with db.transaction():
            check_ready(db, cfg, offline=True)
            try:
                db.execute(
                    """
                    INSERT INTO hosted.teams (team_id, team_label, organization_id, organization_name)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (tid, tlabel, oid, oname),
                )
            except UniqueViolation as exc:
                raise DomainError("CONFLICT", f"Hosted team {tid!r} already exists.", 409) from exc
            db.execute(
                """
                INSERT INTO hosted.tickets (id, fingerprint, kind, email, team_id, role, grants, expires_at, status, issuer)
                VALUES (%s, %s, 'INVITE', %s, %s, NULL, %s, %s, 'PENDING', 'system:provision')
                """,
                (ticket_id, fingerprint, email, tid, ["MEMBERSHIP_ADMIN"], expires_at),
            )
            record_audit(
                db,
                "provision_team",
                actor="system:provision",
                team_id=tid,
                detail={
                    "team_id": tid,
                    "organization_id": oid,
                    "ticket_id": ticket_id,
                    "email_sha256": hash_token(email),
                },
            )

    inbox_payload = {
        "ticket_id": ticket_id,
        "kind": "INVITE",
        "token": raw_token,
        "email": email,
        "team_id": tid,
        "team_label": tlabel,
        "role": None,
        "grants": ["MEMBERSHIP_ADMIN"],
        "expires_at": _iso_utc(expires_at),
    }
    inbox_path = write_inbox_ticket(cfg.inbox, ticket_id, inbox_payload)
    return {
        "team_id": tid,
        "team_label": tlabel,
        "organization_id": oid,
        "organization_name": oname,
        "ticket_id": ticket_id,
        "token": raw_token,
        "email": email,
        "expires_at": _iso_utc(expires_at),
        "inbox_path": str(inbox_path),
    }


def provision_active_member(
    cfg: HostedSettings,
    *,
    team_id: str,
    team_label: str,
    organization_id: str,
    organization_name: str,
    email: str,
    password: str,
    display_name: str | None = None,
    role: HostedRole | None = "COACH",
    grants: list[HostedGrant] | tuple[HostedGrant, ...] = ("EXPORT_STAFF", "EXPORT_PLAYERS"),
) -> dict[str, Any]:
    """Offline operator helper: create (or reuse) a team and activate a member directly without a 24 h ticket."""
    tid = _validate_id(team_id, "team_id")
    tlabel = _validate_label(team_label, "team_label")
    oid = _validate_id(organization_id, "organization_id")
    oname = _validate_label(organization_name, "organization_name")
    normalized_email = _validate_email_or_422(email)
    if not isinstance(password, str) or not (12 <= len(password) <= 128):
        raise DomainError("INVALID_SCHEMA", "Password must be between 12 and 128 characters.", 422)
    try:
        canonical_grants = validate_hosted_role_grants(role, list(grants))
    except ValueError as exc:
        raise DomainError("INVALID_SCHEMA", str(exc), 422) from exc
    explicit_display = display_name.strip() if isinstance(display_name, str) and display_name.strip() else None

    with psycopg.connect(cfg.url, connect_timeout=5) as db:
        with db.transaction():
            check_ready(db, cfg, offline=True)
            existing_team = db.execute(
                "SELECT team_id FROM hosted.teams WHERE team_id = %s FOR UPDATE",
                (tid,),
            ).fetchone()
            created_team = existing_team is None
            if created_team:
                db.execute(
                    """
                    INSERT INTO hosted.teams (team_id, team_label, organization_id, organization_name)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (tid, tlabel, oid, oname),
                )
                record_audit(
                    db,
                    "provision_team",
                    actor="system:provision",
                    team_id=tid,
                    detail={
                        "team_id": tid,
                        "organization_id": oid,
                        "email_sha256": hash_token(normalized_email),
                        "mode": "direct_active_member",
                    },
                )

            existing_user = db.execute(
                "SELECT user_id, display_name, password_hash, status FROM public.rift_users WHERE email = %s FOR UPDATE",
                (normalized_email,),
            ).fetchone()
            if existing_user is None:
                chosen_display = explicit_display or normalized_email.split("@", 1)[0]
                uid = "usr-" + uuid4().hex[:16]
                db.execute(
                    """
                    INSERT INTO public.rift_users (user_id, email, email_verified, password_hash, display_name, status)
                    VALUES (%s, %s, TRUE, %s, %s, 'ACTIVE')
                    """,
                    (uid, normalized_email, hash_password(password), chosen_display),
                )
            else:
                uid = str(existing_user[0])
                existing_display = str(existing_user[1])
                existing_pw_hash = existing_user[2]
                if str(existing_user[3]) != "ACTIVE":
                    raise DomainError("UNAUTHENTICATED", "Account is disabled and cannot be provisioned.", 401)
                chosen_display = explicit_display or existing_display
                if existing_pw_hash is not None:
                    if not verify_password(password, existing_pw_hash):
                        raise DomainError(
                            "UNAUTHENTICATED",
                            "Existing account password does not match; refusing to overwrite password.",
                            401,
                        )
                    db.execute(
                        "UPDATE public.rift_users SET email_verified = TRUE, display_name = %s WHERE user_id = %s",
                        (chosen_display, uid),
                    )
                else:
                    db.execute(
                        """
                        UPDATE public.rift_users
                        SET email_verified = TRUE, password_hash = %s, display_name = %s
                        WHERE user_id = %s
                        """,
                        (hash_password(password), chosen_display, uid),
                    )
                    db.execute("DELETE FROM hosted.sessions WHERE uid = %s", (uid,))

            db.execute("INSERT INTO hosted.accounts (uid) VALUES (%s) ON CONFLICT (uid) DO NOTHING", (uid,))
            member_id = "mem-" + uuid4().hex[:16]
            try:
                db.execute(
                    """
                    INSERT INTO hosted.members (id, team_id, uid, role, grants, status, revision)
                    VALUES (%s, %s, %s, %s, %s, 'ACTIVE', 1)
                    """,
                    (member_id, tid, uid, role, canonical_grants),
                )
            except UniqueViolation as exc:
                raise DomainError(
                    "CONFLICT",
                    f"An active or suspended membership already exists for {normalized_email!r} in team {tid!r}.",
                    409,
                ) from exc

            record_audit(
                db,
                "member.provision_active",
                actor="system:provision",
                team_id=tid,
                detail={
                    "member_id": member_id,
                    "user_id": uid,
                    "email_sha256": hash_token(normalized_email),
                    "role": role,
                    "grants": canonical_grants,
                    "created_team": created_team,
                },
            )

    return {
        "team_id": tid,
        "team_label": tlabel,
        "organization_id": oid,
        "organization_name": oname,
        "created_team": created_team,
        "user_id": uid,
        "member_id": member_id,
        "email": normalized_email,
        "display_name": chosen_display,
        "role": role,
        "grants": canonical_grants,
        "status": "ACTIVE",
    }


def _build_hosted_principal(
    db: psycopg.Connection,
    *,
    uid: str,
    email: str,
    display_name: str,
    member_id: str,
    team_id: str,
    role: HostedRole | None,
    grants: list[str] | tuple[str, ...],
    session_id: str,
    selection: str,
) -> StaffPrincipal:
    rows = db.execute(
        """
        SELECT team_id, role
        FROM hosted.members
        WHERE uid = %s AND status = 'ACTIVE' AND role IS NOT NULL
        ORDER BY created_at, team_id
        """,
        (uid,),
    ).fetchall()
    coaching_memberships = tuple((str(r[0]), r[1]) for r in rows)
    return StaffPrincipal(
        actor_id=uid,
        display_name=display_name,
        team_id=team_id,
        role=role,
        auth_mode=HOSTED_MODE,
        user_id=uid,
        email=email,
        memberships=coaching_memberships,
        credential_fingerprint=selection,
        grants=tuple(sorted(grants)),
        member_id=member_id,
        session_id=session_id,
    )


def _create_session_row(
    db: psycopg.Connection,
    *,
    uid: str,
    member_id: str,
) -> tuple[str, str, str]:
    raw_session = secrets.token_urlsafe(32)
    session_id = "ses-" + uuid4().hex[:16]
    selection = "sel-" + secrets.token_hex(12)
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=SESSION_TTL_SECONDS)
    db.execute(
        """
        INSERT INTO hosted.sessions (id, fingerprint, uid, member, selection, expires_at)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (session_id, hash_token(raw_session), uid, member_id, selection, expires_at),
    )
    return raw_session, session_id, selection


def authenticate_session(
    db: psycopg.Connection,
    cookie_value: str | None,
    team_context_header: str | None = None,
) -> StaffPrincipal | None:
    """Resolve an active hosted session cookie into a unified StaffPrincipal."""
    if not isinstance(cookie_value, str) or len(cookie_value) < 16:
        return None
    row = db.execute(
        """
        SELECT s.id, s.selection, s.expires_at,
               m.id, m.team_id, m.role, m.grants, m.status,
               u.user_id, u.email, u.display_name, u.status
        FROM hosted.sessions s
        JOIN hosted.members m ON m.id = s.member
        JOIN hosted.accounts a ON a.uid = s.uid
        JOIN public.rift_users u ON u.user_id = a.uid
        WHERE s.fingerprint = %s
        """,
        (hash_token(cookie_value),),
    ).fetchone()
    if row is None:
        return None
    (
        session_id,
        selection,
        expires_at,
        member_id,
        team_id,
        role,
        grants,
        member_status,
        uid,
        email,
        display_name,
        user_status,
    ) = row
    if user_status != "ACTIVE" or member_status != "ACTIVE":
        return None
    if expires_at <= datetime.now(timezone.utc):
        return None
    if team_context_header and team_context_header != team_id:
        return None
    return _build_hosted_principal(
        db,
        uid=str(uid),
        email=str(email),
        display_name=str(display_name),
        member_id=str(member_id),
        team_id=str(team_id),
        role=role,
        grants=list(grants or ()),
        session_id=str(session_id),
        selection=str(selection),
    )


def login_password(
    db: psycopg.Connection,
    cfg: HostedSettings,
    *,
    email: str,
    password: str,
    client_ip: str,
    attempts: Attempts,
) -> tuple[StaffPrincipal, str]:
    """Authenticate an onboarded hosted account via salted scrypt password + brute-force throttling."""
    clean_email = _validate_email_or_422(email)
    key = (client_ip, clean_email)
    reservation = attempts.reserve(key)
    row = db.execute(
        """
        SELECT u.user_id, u.display_name, u.password_hash, u.status
        FROM public.rift_users u
        JOIN hosted.accounts a ON a.uid = u.user_id
        WHERE u.email = %s
        FOR SHARE
        """,
        (clean_email,),
    ).fetchone()
    encoded = row[2] if row else None
    password_ok = verify_password(password, encoded)
    if not row or not password_ok or row[3] != "ACTIVE":
        raise DomainError("UNAUTHENTICATED", "Sign-in failed. Check your email and password.", 401)
    uid, display_name = str(row[0]), str(row[1])
    member = db.execute(
        """
        SELECT id, team_id, role, grants
        FROM hosted.members
        WHERE uid = %s AND status = 'ACTIVE'
        ORDER BY (role IS NULL), created_at, id
        LIMIT 1
        """,
        (uid,),
    ).fetchone()
    if member is None:
        raise DomainError("UNAUTHENTICATED", "No active team membership is available for this account.", 401)
    member_id, team_id, role, grants = str(member[0]), str(member[1]), member[2], list(member[3] or ())
    raw_session, session_id, selection = _create_session_row(db, uid=uid, member_id=member_id)
    record_audit(
        db,
        "auth.login",
        actor=uid,
        team_id=team_id,
        detail={"session_id": session_id, "member_id": member_id},
    )
    attempts.success(key, reservation)
    principal = _build_hosted_principal(
        db,
        uid=uid,
        email=clean_email,
        display_name=display_name,
        member_id=member_id,
        team_id=team_id,
        role=role,
        grants=grants,
        session_id=session_id,
        selection=selection,
    )
    return principal, raw_session


def redeem_invite(
    db: psycopg.Connection,
    cfg: HostedSettings,
    *,
    ticket_token: str,
    password: str,
    display_name: str | None = None,
) -> tuple[StaffPrincipal, str]:
    """Redeem a single-use INVITE ticket, onboard account into hosted.accounts, and issue a session."""
    if not isinstance(ticket_token, str) or len(ticket_token.strip()) < 16:
        raise DomainError("UNAUTHENTICATED", "Invalid or expired invite ticket.", 401)
    if not isinstance(password, str) or not (12 <= len(password) <= 128):
        raise DomainError("INVALID_SCHEMA", "Password must be between 12 and 128 characters.", 422)

    row = db.execute(
        """
        SELECT id, email, team_id, role, grants, expires_at, status
        FROM hosted.tickets
        WHERE fingerprint = %s AND kind = 'INVITE'
        FOR UPDATE
        """,
        (hash_token(ticket_token.strip()),),
    ).fetchone()
    if row is None or row[6] != "PENDING":
        raise DomainError("UNAUTHENTICATED", "Invalid or already used invite ticket.", 401)
    ticket_id, email, team_id, role, grants, expires_at, _status = row
    if expires_at <= datetime.now(timezone.utc):
        db.execute("UPDATE hosted.tickets SET status = 'EXPIRED' WHERE id = %s", (ticket_id,))
        raise DomainError("UNAUTHENTICATED", "Invite ticket has expired.", 401)

    existing_user = db.execute(
        "SELECT user_id, display_name, password_hash, status FROM public.rift_users WHERE email = %s FOR UPDATE",
        (email,),
    ).fetchone()
    explicit_display = display_name.strip() if isinstance(display_name, str) and display_name.strip() else None
    if existing_user is None:
        chosen_display = explicit_display or str(email).split("@", 1)[0]
        pw_hash = hash_password(password)
        uid = "usr-" + uuid4().hex[:16]
        db.execute(
            """
            INSERT INTO public.rift_users (user_id, email, email_verified, password_hash, display_name, status)
            VALUES (%s, %s, TRUE, %s, %s, 'ACTIVE')
            """,
            (uid, email, pw_hash, chosen_display),
        )
    else:
        uid = str(existing_user[0])
        existing_display = str(existing_user[1])
        existing_pw_hash = existing_user[2]
        existing_status = str(existing_user[3])
        if existing_status != "ACTIVE":
            raise DomainError("UNAUTHENTICATED", "Account is disabled and cannot accept invitations.", 401)
        chosen_display = explicit_display or existing_display
        if existing_pw_hash is not None:
            if not verify_password(password, existing_pw_hash):
                raise DomainError(
                    "UNAUTHENTICATED",
                    "Verify your existing account password to join an additional team.",
                    401,
                )
            db.execute(
                """
                UPDATE public.rift_users
                SET email_verified = TRUE, display_name = %s
                WHERE user_id = %s
                """,
                (chosen_display, uid),
            )
        else:
            pw_hash = hash_password(password)
            db.execute(
                """
                UPDATE public.rift_users
                SET email_verified = TRUE, password_hash = %s, display_name = %s
                WHERE user_id = %s
                """,
                (pw_hash, chosen_display, uid),
            )
            db.execute("DELETE FROM hosted.sessions WHERE uid = %s", (uid,))
    db.execute("INSERT INTO hosted.accounts (uid) VALUES (%s) ON CONFLICT (uid) DO NOTHING", (uid,))

    member_id = "mem-" + uuid4().hex[:16]
    grant_list = list(grants or ())
    try:
        db.execute(
            """
            INSERT INTO hosted.members (id, team_id, uid, role, grants, status, revision)
            VALUES (%s, %s, %s, %s, %s, 'ACTIVE', 1)
            """,
            (member_id, team_id, uid, role, grant_list),
        )
    except UniqueViolation as exc:
        raise DomainError("CONFLICT", "An active or suspended membership already exists for this team.", 409) from exc

    db.execute("UPDATE hosted.tickets SET status = 'ACCEPTED' WHERE id = %s", (ticket_id,))
    raw_session, session_id, selection = _create_session_row(db, uid=uid, member_id=member_id)
    record_audit(
        db,
        "invite.accept",
        actor=uid,
        team_id=str(team_id),
        detail={"ticket_id": str(ticket_id), "member_id": member_id, "role": role, "grants": grant_list},
    )
    principal = _build_hosted_principal(
        db,
        uid=uid,
        email=str(email),
        display_name=chosen_display,
        member_id=member_id,
        team_id=str(team_id),
        role=role,
        grants=grant_list,
        session_id=session_id,
        selection=selection,
    )
    return principal, raw_session


def request_recovery(db: psycopg.Connection, cfg: HostedSettings, *, email: str) -> dict[str, Any] | None:
    """Issue a single-use RECOVER ticket if the email belongs to an active hosted account.

    Returns the inbox payload to write after transaction commit, or None (non-enumerating).
    """
    try:
        clean_email = normalize_email(email)
    except ValueError:
        return None
    row = db.execute(
        """
        SELECT u.user_id
        FROM public.rift_users u
        JOIN hosted.accounts a ON a.uid = u.user_id
        WHERE u.email = %s AND u.status = 'ACTIVE'
          AND EXISTS (SELECT 1 FROM hosted.members m WHERE m.uid = u.user_id AND m.status = 'ACTIVE')
        FOR UPDATE OF u
        """,
        (clean_email,),
    ).fetchone()
    if row is None:
        return None
    uid = str(row[0])
    recent_pending = db.execute(
        """
        SELECT 1
        FROM hosted.tickets
        WHERE kind = 'RECOVER'
          AND email = %s
          AND status = 'PENDING'
          AND expires_at > NOW()
          AND created_at > NOW() - make_interval(secs => %s)
        LIMIT 1
        """,
        (clean_email, RECOVER_COOLDOWN_SECONDS),
    ).fetchone()
    if recent_pending is not None:
        return None
    db.execute(
        "UPDATE hosted.tickets SET status = 'REPLACED' WHERE kind = 'RECOVER' AND email = %s AND status = 'PENDING'",
        (clean_email,),
    )
    raw_token = secrets.token_urlsafe(32)
    ticket_id = "rec-" + uuid4().hex[:16]
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=RECOVER_TTL_SECONDS)
    db.execute(
        """
        INSERT INTO hosted.tickets (id, fingerprint, kind, email, team_id, role, grants, expires_at, status, issuer)
        VALUES (%s, %s, 'RECOVER', %s, NULL, NULL, ARRAY[]::TEXT[], %s, 'PENDING', 'self:recover')
        """,
        (ticket_id, hash_token(raw_token), clean_email, expires_at),
    )
    record_audit(
        db,
        "recover.request",
        actor=uid,
        detail={"ticket_id": ticket_id, "email_sha256": hash_token(clean_email)},
    )
    return {
        "ticket_id": ticket_id,
        "kind": "RECOVER",
        "token": raw_token,
        "email": clean_email,
        "expires_at": _iso_utc(expires_at),
    }


def redeem_recovery(
    db: psycopg.Connection,
    cfg: HostedSettings,
    *,
    ticket_token: str,
    password: str,
) -> tuple[StaffPrincipal, str]:
    """Redeem a RECOVER ticket, rotate password, wipe all prior sessions, and issue one fresh session."""
    if not isinstance(ticket_token, str) or len(ticket_token.strip()) < 16:
        raise DomainError("UNAUTHENTICATED", "Invalid or expired recovery ticket.", 401)
    if not isinstance(password, str) or not (12 <= len(password) <= 128):
        raise DomainError("INVALID_SCHEMA", "Password must be between 12 and 128 characters.", 422)

    row = db.execute(
        """
        SELECT id, email, expires_at, status
        FROM hosted.tickets
        WHERE fingerprint = %s AND kind = 'RECOVER'
        FOR UPDATE
        """,
        (hash_token(ticket_token.strip()),),
    ).fetchone()
    if row is None or row[3] != "PENDING":
        raise DomainError("UNAUTHENTICATED", "Invalid or already used recovery ticket.", 401)
    ticket_id, email, expires_at, _status = row
    if expires_at <= datetime.now(timezone.utc):
        db.execute("UPDATE hosted.tickets SET status = 'EXPIRED' WHERE id = %s", (ticket_id,))
        raise DomainError("UNAUTHENTICATED", "Recovery ticket has expired.", 401)

    user = db.execute(
        """
        SELECT u.user_id, u.display_name, u.status
        FROM public.rift_users u
        JOIN hosted.accounts a ON a.uid = u.user_id
        WHERE u.email = %s
        FOR UPDATE
        """,
        (email,),
    ).fetchone()
    if user is None or user[2] != "ACTIVE":
        raise DomainError("UNAUTHENTICATED", "Account is unavailable for password recovery.", 401)
    uid, display_name = str(user[0]), str(user[1])

    member = db.execute(
        """
        SELECT id, team_id, role, grants
        FROM hosted.members
        WHERE uid = %s AND status = 'ACTIVE'
        ORDER BY (role IS NULL), created_at, id
        LIMIT 1
        """,
        (uid,),
    ).fetchone()
    if member is None:
        raise DomainError("UNAUTHENTICATED", "No active team membership exists for this account.", 401)

    pw_hash = hash_password(password)
    db.execute("UPDATE public.rift_users SET password_hash = %s WHERE user_id = %s", (pw_hash, uid))
    db.execute("UPDATE hosted.tickets SET status = 'ACCEPTED' WHERE id = %s", (ticket_id,))
    revoked = db.execute("DELETE FROM hosted.sessions WHERE uid = %s", (uid,)).rowcount or 0

    member_id, team_id, role, grants = str(member[0]), str(member[1]), member[2], list(member[3] or ())
    raw_session, session_id, selection = _create_session_row(db, uid=uid, member_id=member_id)
    record_audit(
        db,
        "recover.reset",
        actor=uid,
        team_id=team_id,
        detail={"ticket_id": str(ticket_id), "revoked_sessions": int(revoked), "session_id": session_id},
    )
    principal = _build_hosted_principal(
        db,
        uid=uid,
        email=str(email),
        display_name=display_name,
        member_id=member_id,
        team_id=team_id,
        role=role,
        grants=grants,
        session_id=session_id,
        selection=selection,
    )
    return principal, raw_session


def list_sessions(
    db: psycopg.Connection,
    uid: str,
    *,
    current_session_id: str | None = None,
) -> list[HostedSessionView]:
    rows = db.execute(
        """
        SELECT s.id, m.team_id, m.role, s.created_at, s.expires_at
        FROM hosted.sessions s
        JOIN hosted.members m ON m.id = s.member
        WHERE s.uid = %s AND s.expires_at > NOW() AND m.status = 'ACTIVE'
        ORDER BY s.created_at DESC, s.id
        """,
        (uid,),
    ).fetchall()
    return [
        HostedSessionView(
            session_id=str(r[0]),
            team_id=str(r[1]),
            role=r[2],
            created_at=_iso_utc(r[3]),
            expires_at=_iso_utc(r[4]),
            current=(str(r[0]) == current_session_id),
        )
        for r in rows
    ]


def terminate_sessions(db: psycopg.Connection, uid: str, sid: str | None = None) -> int:
    if sid is not None:
        deleted = db.execute("DELETE FROM hosted.sessions WHERE uid = %s AND id = %s", (uid, sid)).rowcount or 0
    else:
        deleted = db.execute("DELETE FROM hosted.sessions WHERE uid = %s", (uid,)).rowcount or 0
    record_audit(
        db,
        "auth.session_end",
        actor=uid,
        detail={"session_id": sid, "all_sessions": sid is None, "deleted": int(deleted)},
    )
    return int(deleted)


def switch_team(db: psycopg.Connection, sid: str, uid: str, team_id: str | None) -> StaffPrincipal:
    if not team_id:
        raise DomainError("INVALID_SCHEMA", "Select a team to switch into.", 422)
    member = db.execute(
        """
        SELECT m.id, m.team_id, m.role, m.grants, u.email, u.display_name
        FROM hosted.members m
        JOIN public.rift_users u ON u.user_id = m.uid
        WHERE m.uid = %s AND m.team_id = %s AND m.status = 'ACTIVE' AND u.status = 'ACTIVE'
        """,
        (uid, team_id),
    ).fetchone()
    if member is None:
        raise DomainError("FORBIDDEN_TEAM", "No active membership for that team.", 403)
    member_id, resolved_team, role, grants, email, display_name = (
        str(member[0]),
        str(member[1]),
        member[2],
        list(member[3] or ()),
        str(member[4]),
        str(member[5]),
    )
    new_selection = "sel-" + secrets.token_hex(12)
    updated = db.execute(
        "UPDATE hosted.sessions SET member = %s, selection = %s WHERE id = %s AND uid = %s",
        (member_id, new_selection, sid, uid),
    ).rowcount
    if not updated:
        raise DomainError("UNAUTHENTICATED", "Session is no longer active.", 401)
    record_audit(
        db,
        "auth.team_switch",
        actor=uid,
        team_id=resolved_team,
        detail={"session_id": sid, "member_id": member_id},
    )
    return _build_hosted_principal(
        db,
        uid=uid,
        email=email,
        display_name=display_name,
        member_id=member_id,
        team_id=resolved_team,
        role=role,
        grants=grants,
        session_id=sid,
        selection=new_selection,
    )


def require_membership_admin(principal: StaffPrincipal) -> None:
    if principal.auth_mode != HOSTED_MODE or "MEMBERSHIP_ADMIN" not in principal.grants:
        raise DomainError(
            "FORBIDDEN_ROLE",
            "MEMBERSHIP_ADMIN grant is required to manage team memberships.",
            403,
            "Sign in with a team membership administrator account.",
        )


def list_members(db: psycopg.Connection, team_id: str) -> list[HostedMemberView]:
    rows = db.execute(
        """
        SELECT m.id, m.team_id, m.uid, u.email, u.display_name, m.role, m.grants, m.status, m.revision
        FROM hosted.members m
        JOIN public.rift_users u ON u.user_id = m.uid
        WHERE m.team_id = %s
        ORDER BY m.created_at, m.id
        """,
        (team_id,),
    ).fetchall()
    return [
        HostedMemberView(
            member_id=str(r[0]),
            team_id=str(r[1]),
            user_id=str(r[2]),
            email=str(r[3]),
            display_name=str(r[4]),
            role=r[5],
            grants=sorted(r[6] or ()),
            status=r[7],
            revision=int(r[8]),
        )
        for r in rows
    ]


def invite_member(
    db: psycopg.Connection,
    cfg: HostedSettings,
    team_id: str,
    issuer: str,
    email: str,
    role: HostedRole | None,
    grants: list[HostedGrant],
) -> tuple[HostedInviteResponse, dict[str, Any]]:
    """Issue a team invite ticket and return (public metadata view, private inbox payload)."""
    clean_email = _validate_email_or_422(email)
    try:
        clean_grants = validate_hosted_role_grants(role, list(grants))
    except ValueError as exc:
        raise DomainError("INVALID_SCHEMA", str(exc), 422) from exc

    existing = db.execute(
        """
        SELECT 1
        FROM hosted.members m
        JOIN public.rift_users u ON u.user_id = m.uid
        WHERE m.team_id = %s AND u.email = %s AND m.status <> 'REMOVED'
        """,
        (team_id, clean_email),
    ).fetchone()
    if existing is not None:
        raise DomainError("CONFLICT", "This user already has an active or suspended membership on this team.", 409)

    db.execute(
        """
        UPDATE hosted.tickets
        SET status = 'REPLACED'
        WHERE kind = 'INVITE' AND team_id = %s AND email = %s AND status = 'PENDING'
        """,
        (team_id, clean_email),
    )

    raw_token = secrets.token_urlsafe(32)
    ticket_id = "tkt-" + uuid4().hex[:16]
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=INVITE_TTL_SECONDS)
    db.execute(
        """
        INSERT INTO hosted.tickets (id, fingerprint, kind, email, team_id, role, grants, expires_at, status, issuer)
        VALUES (%s, %s, 'INVITE', %s, %s, %s, %s, %s, 'PENDING', %s)
        """,
        (ticket_id, hash_token(raw_token), clean_email, team_id, role, clean_grants, expires_at, issuer),
    )
    record_audit(
        db,
        "member.invite",
        actor=issuer,
        team_id=team_id,
        detail={
            "ticket_id": ticket_id,
            "email_sha256": hash_token(clean_email),
            "role": role,
            "grants": clean_grants,
        },
    )
    view = HostedInviteResponse(
        ticket_id=ticket_id,
        email=clean_email,
        team_id=team_id,
        role=role,
        grants=clean_grants,
        expires_at=_iso_utc(expires_at),
        status="PENDING",
    )
    inbox_payload = {
        "ticket_id": ticket_id,
        "kind": "INVITE",
        "token": raw_token,
        "email": clean_email,
        "team_id": team_id,
        "role": role,
        "grants": clean_grants,
        "expires_at": _iso_utc(expires_at),
    }
    return view, inbox_payload


def update_member(
    db: psycopg.Connection,
    team_id: str,
    member_id: str,
    expected_revision: int,
    *,
    role: HostedRole | None | object = _UNSET,
    grants: list[HostedGrant] | object = _UNSET,
    status: HostedMemberStatus | object = _UNSET,
    actor_id: str = "system",
) -> HostedMemberView:
    row = db.execute(
        """
        SELECT m.id, m.team_id, m.uid, u.email, u.display_name, m.role, m.grants, m.status, m.revision
        FROM hosted.members m
        JOIN public.rift_users u ON u.user_id = m.uid
        WHERE m.id = %s AND m.team_id = %s
        FOR UPDATE OF m
        """,
        (member_id, team_id),
    ).fetchone()
    if row is None:
        raise DomainError("NOT_FOUND", "Member does not exist in this team.", 404)
    cur_id, cur_team, uid, email, display_name, cur_role, cur_grants, cur_status, cur_rev = row
    if int(cur_rev) != expected_revision:
        raise DomainError("VERSION_CONFLICT", "Member revision changed; refresh and retry.", 409)
    if cur_status == "REMOVED":
        raise DomainError("ILLEGAL_ACTION", "Removed memberships are permanent; issue a new invite instead.", 409)

    new_role: HostedRole | None = cur_role if role is _UNSET else role  # type: ignore[assignment]
    raw_grants: list[HostedGrant] = list(cur_grants or ()) if grants is _UNSET else list(grants)  # type: ignore[arg-type]
    new_status: HostedMemberStatus = cur_status if status is _UNSET else status  # type: ignore[assignment]
    try:
        new_grants = validate_hosted_role_grants(new_role, raw_grants)
    except ValueError as exc:
        raise DomainError("INVALID_SCHEMA", str(exc), 422) from exc

    was_admin = cur_status == "ACTIVE" and "MEMBERSHIP_ADMIN" in (cur_grants or ())
    stays_admin = new_status == "ACTIVE" and "MEMBERSHIP_ADMIN" in new_grants
    if was_admin and not stays_admin:
        other_admins = db.execute(
            """
            SELECT COUNT(*)
            FROM hosted.members
            WHERE team_id = %s AND id <> %s AND status = 'ACTIVE' AND 'MEMBERSHIP_ADMIN' = ANY(grants)
            """,
            (team_id, member_id),
        ).fetchone()
        if not other_admins or int(other_admins[0]) == 0:
            raise DomainError(
                "ILLEGAL_ACTION",
                "Cannot remove or suspend the last active MEMBERSHIP_ADMIN for this team.",
                409,
            )

    new_rev = int(cur_rev) + 1
    db.execute(
        """
        UPDATE hosted.members
        SET role = %s, grants = %s, status = %s, revision = %s, updated_at = NOW()
        WHERE id = %s
        """,
        (new_role, new_grants, new_status, new_rev, cur_id),
    )
    revoked_sessions = 0
    if new_status in ("SUSPENDED", "REMOVED"):
        revoked_sessions = db.execute("DELETE FROM hosted.sessions WHERE member = %s", (cur_id,)).rowcount or 0
    record_audit(
        db,
        "member.update",
        actor=actor_id,
        team_id=str(cur_team),
        detail={
            "member_id": str(cur_id),
            "role": new_role,
            "grants": new_grants,
            "status": new_status,
            "revision": new_rev,
            "revoked_sessions": int(revoked_sessions),
        },
    )
    return HostedMemberView(
        member_id=str(cur_id),
        team_id=str(cur_team),
        user_id=str(uid),
        email=str(email),
        display_name=str(display_name),
        role=new_role,
        grants=new_grants,
        status=new_status,
        revision=new_rev,
    )
