"""Opt-in shared staff authentication, role authorization, and team isolation.

Default mode (LOCAL_LOOPBACK) preserves the single-user local rehearsal actor
with loopback-only transport guards. Shared staff mode (SHARED_STAFF) is opt-in
via explicit configuration, CLI flag, or RIFT_SHARED_AUTH_JSON and enforces
constant-time token verification, HMAC-signed HttpOnly cookies, team ownership,
and server-authoritative role permissions.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass
import hashlib
import hmac
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import time
from typing import Literal
from urllib.parse import urlparse

from fastapi import Request

from .domain import ACTOR_ID, DomainError

AuthMode = Literal["LOCAL_LOOPBACK", "SHARED_STAFF", "ACCOUNTS_OIDC_EMAIL", "HOSTED_TEAM"]
StaffRole = Literal["COACH", "ANALYST", "VIEWER"]

SESSION_COOKIE_NAME = "kairon_staff_session"
SHARED_AUTH_ENV = "RIFT_SHARED_AUTH_JSON"
ALLOWED_HOSTS_ENV = "RIFT_ALLOWED_HOSTS"
ALLOWED_ORIGINS_ENV = "RIFT_ALLOWED_ORIGINS"
MIN_TOKEN_LENGTH = 16
DEFAULT_SESSION_TTL_SECONDS = 8 * 3600

LOOPBACK_PEERS = frozenset({"127.0.0.1", "::1", "testclient"})
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1", "testserver"})
LOOPBACK_ORIGIN_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})

_SHA256_HEX = re.compile(r"^[0-9a-f]{64}$")
_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_HOSTNAME_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*$")
_VALID_ROLES = frozenset({"COACH", "ANALYST", "VIEWER"})

ROLE_OPERATIONS: dict[StaffRole, tuple[str, ...]] = {
    "COACH": (
        "workspace.read",
        "workspace.create",
        "draft.validate",
        "workspace.assess",
        "workspace.attach_scouting",
        "workspace.select_branch",
        "workspace.map_lineup",
        "workspace.map_note",
        "workspace.role_task",
        "draft.action",
        "draft.lock",
        "plan.activate",
        "replay.command",
        "recommendation.response",
        "map.review",
        "map.result",
        "brief.issue",
        "brief.revoke",
        "workspace.review_adapt",
        "workspace.next-map",
        "workspace.retrospective_write",
    ),
    "ANALYST": (
        "workspace.read",
        "workspace.create",
        "draft.validate",
        "workspace.assess",
        "workspace.attach_scouting",
        "workspace.map_note",
        "workspace.role_task",
        "workspace.review_adapt",
        "workspace.retrospective_write",
    ),
    "VIEWER": (
        "workspace.read",
    ),
}


@dataclass(frozen=True)
class StaffPrincipal:
    actor_id: str
    display_name: str
    team_id: str | None
    role: StaffRole | None
    auth_mode: AuthMode
    user_id: str | None = None
    email: str | None = None
    memberships: tuple[tuple[str, StaffRole], ...] = ()
    credential_fingerprint: str = ""
    grants: tuple[str, ...] = ()
    member_id: str | None = None
    session_id: str | None = None

    def to_view(self) -> dict[str, object]:
        return {
            "actor_id": self.actor_id,
            "display_name": self.display_name,
            "team_id": self.team_id,
            "role": self.role,
        }


LOCAL_PRINCIPAL = StaffPrincipal(
    actor_id=ACTOR_ID,
    display_name="Local Coach",
    team_id=None,
    role="COACH",
    auth_mode="LOCAL_LOOPBACK",
)


def allowed_operations(role: StaffRole | None) -> list[str]:
    if role is None:
        return []
    return list(ROLE_OPERATIONS[role])


def can_perform(principal: StaffPrincipal, operation: str) -> bool:
    if principal.role is None:
        return False
    return operation in ROLE_OPERATIONS[principal.role]


def require_operation(principal: StaffPrincipal, operation: str) -> None:
    if can_perform(principal, operation):
        return
    if principal.role is None:
        raise DomainError(
            "FORBIDDEN_ROLE",
            "Membership administration accounts without a coaching role cannot access coaching workspace operations.",
            403,
            "Assign a COACH, ANALYST, or VIEWER role to perform coaching workspace operations.",
        )
    if principal.role == "VIEWER":
        raise DomainError(
            "FORBIDDEN_ROLE",
            "Viewer role is strictly read-only and cannot modify workspace state.",
            403,
            "Sign in with an Analyst or Coach account to perform permitted actions.",
        )
    raise DomainError(
        "FORBIDDEN_ROLE",
        f"Role {principal.role} is not permitted to perform {operation}; Coach authority is required.",
        403,
        "Ask an authorized Coach on your team to commit or activate this decision.",
    )


def require_team_access(principal: StaffPrincipal, owner_team_id: str | None) -> None:
    if principal.auth_mode == "LOCAL_LOOPBACK":
        return
    if owner_team_id is None or principal.team_id != owner_team_id:
        raise DomainError(
            "FORBIDDEN_TEAM",
            "This workspace belongs to another team and cannot be accessed with your credentials.",
            403,
            "Open a workspace owned by your team or sign in with an authorized team account.",
        )


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _parse_csv_env(name: str) -> list[str]:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]


def _normalize_host(raw: str) -> str:
    if not isinstance(raw, str):
        raise ValueError("Host entry must be a string.")
    host = raw.strip().lower()
    if not host or "*" in host:
        raise ValueError("Allowed hosts cannot be empty or contain wildcards.")
    if any(ch.isspace() for ch in host) or any(ch in host for ch in ("@", "/", "\\", "?", "#")):
        raise ValueError(f"Invalid host entry: {raw!r}")
    if "://" in host:
        raise ValueError(f"Invalid host entry: {raw!r}")

    # Bracketed IPv6 literal with optional port: [::1] or [::1]:8000
    if host.startswith("["):
        closing = host.find("]")
        if closing == -1:
            raise ValueError(f"Malformed IPv6 host entry: {raw!r}")
        addr_part = host[1:closing]
        rest = host[closing + 1 :]
        if rest:
            if not rest.startswith(":"):
                raise ValueError(f"Malformed IPv6 host port: {raw!r}")
            port_str = rest[1:]
            if not port_str.isdigit() or not (1 <= int(port_str) <= 65535):
                raise ValueError(f"Invalid host port: {raw!r}")
        try:
            return ipaddress.ip_address(addr_part).compressed
        except ValueError as exc:
            raise ValueError(f"Invalid IPv6 host entry: {raw!r}") from exc

    # Unbracketed IPv6 literal without port (e.g. ::1)
    if host.count(":") >= 2:
        try:
            return ipaddress.ip_address(host).compressed
        except ValueError as exc:
            raise ValueError(f"Invalid IPv6 host entry: {raw!r}") from exc

    # Hostname or IPv4 with optional :port
    name_part = host
    if ":" in host:
        name_part, port_str = host.split(":", 1)
        if not name_part or not port_str.isdigit() or not (1 <= int(port_str) <= 65535):
            raise ValueError(f"Invalid host or port: {raw!r}")

    try:
        return ipaddress.ip_address(name_part).compressed
    except ValueError:
        pass

    if not _HOSTNAME_RE.fullmatch(name_part):
        raise ValueError(f"Invalid host entry: {raw!r}")
    return name_part


def _normalize_origin(raw: str) -> str:
    origin = raw.strip()
    if not origin or "*" in origin:
        raise ValueError("Allowed origins cannot be empty or contain wildcards.")
    parsed = urlparse(origin)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        raise ValueError(f"Invalid allowed origin entry: {raw!r}")
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"


class StaffAuthenticator:
    """Authenticates staff principals and enforces mode-appropriate guards."""

    def __init__(
        self,
        *,
        mode: AuthMode,
        accounts: tuple[tuple[str, StaffPrincipal], ...] = (),
        session_secret: bytes | None = None,
        session_ttl_seconds: int = DEFAULT_SESSION_TTL_SECONDS,
        cookie_secure: bool = False,
        allowed_hosts: frozenset[str] = LOOPBACK_HOSTS,
        allowed_origins: frozenset[str] = frozenset(),
    ):
        self.mode: AuthMode = mode
        self.public_free_tier_enabled = False
        self._token_entries: tuple[tuple[str, StaffPrincipal], ...] = accounts
        self._by_actor: dict[str, StaffPrincipal] = {principal.actor_id: principal for _, principal in accounts}
        self._digest_by_actor: dict[str, str] = {principal.actor_id: digest for digest, principal in accounts}
        self._session_secret: bytes = session_secret if session_secret is not None else secrets.token_bytes(32)
        self.session_ttl_seconds: int = session_ttl_seconds
        self.cookie_secure: bool = cookie_secure
        self.allowed_hosts: frozenset[str] = allowed_hosts
        self.allowed_origins: frozenset[str] = allowed_origins

    @classmethod
    def local_loopback(cls) -> StaffAuthenticator:
        return cls(mode="LOCAL_LOOPBACK")

    @classmethod
    def from_dict(cls, data: object) -> StaffAuthenticator:
        if not isinstance(data, dict):
            raise ValueError("Shared staff auth configuration must be a JSON object.")
        raw_accounts = data.get("accounts")
        if not isinstance(raw_accounts, list) or not raw_accounts:
            raise ValueError("Shared staff auth configuration requires a non-empty 'accounts' list.")

        seen_actors: set[str] = set()
        seen_digests: set[str] = set()
        entries: list[tuple[str, StaffPrincipal]] = []
        for idx, entry in enumerate(raw_accounts):
            if not isinstance(entry, dict):
                raise ValueError(f"Account entry {idx} must be an object.")
            raw_actor = entry.get("actor_id")
            raw_display = entry.get("display_name")
            raw_team = entry.get("team_id")
            role = entry.get("role")
            if not isinstance(raw_actor, str) or not raw_actor.strip():
                raise ValueError(f"Account entry {idx} must define a non-empty string actor_id.")
            actor_id = raw_actor.strip()
            if not _SAFE_ID_RE.fullmatch(actor_id):
                raise ValueError(f"Account entry {idx} has invalid actor_id format: {actor_id!r}")
            if actor_id in seen_actors:
                raise ValueError(f"Duplicate actor_id in shared staff auth config: {actor_id}")
            if not isinstance(raw_display, str) or not raw_display.strip():
                raise ValueError(f"Account {actor_id} must define a non-empty string display_name.")
            display_name = raw_display.strip()
            if len(display_name) > 120 or any(ord(ch) < 32 for ch in display_name):
                raise ValueError(f"Account {actor_id} has invalid display_name.")
            if not isinstance(raw_team, str) or not raw_team.strip():
                raise ValueError(f"Account {actor_id} must define a non-empty string team_id.")
            team_id = raw_team.strip()
            if not _SAFE_ID_RE.fullmatch(team_id):
                raise ValueError(f"Account {actor_id} has invalid team_id format: {team_id!r}")
            if role not in _VALID_ROLES:
                raise ValueError(f"Account {actor_id} has invalid role: {role!r}")

            has_token = "token" in entry and entry["token"] is not None
            has_digest = "token_sha256" in entry and entry["token_sha256"] is not None
            if has_token == has_digest:
                raise ValueError(f"Account {actor_id} must define exactly one of 'token' or 'token_sha256'.")
            if has_token:
                token = entry["token"]
                if not isinstance(token, str) or len(token.strip()) < MIN_TOKEN_LENGTH or token != token.strip():
                    raise ValueError(
                        f"Account {actor_id} token must be a trimmed string of at least {MIN_TOKEN_LENGTH} characters."
                    )
                digest_hex = hash_token(token)
            else:
                digest_raw = entry["token_sha256"]
                if not isinstance(digest_raw, str) or not _SHA256_HEX.match(digest_raw):
                    raise ValueError(f"Account {actor_id} token_sha256 must be 64 lowercase hex characters.")
                digest_hex = digest_raw

            if digest_hex in seen_digests:
                raise ValueError("Duplicate staff credentials are not allowed.")
            seen_actors.add(actor_id)
            seen_digests.add(digest_hex)
            entries.append((
                digest_hex,
                StaffPrincipal(
                    actor_id=actor_id,
                    display_name=display_name,
                    team_id=team_id,
                    role=role,
                    auth_mode="SHARED_STAFF",
                ),
            ))

        return cls(mode="SHARED_STAFF", accounts=tuple(entries), **cls.session_options(data))

    @property
    def requires_authentication(self) -> bool:
        return self.mode != "LOCAL_LOOPBACK"

    @staticmethod
    def session_options(data: dict) -> dict:
        raw_secret = data.get("session_secret")
        if raw_secret is not None:
            if not isinstance(raw_secret, str) or len(raw_secret.strip()) < MIN_TOKEN_LENGTH:
                raise ValueError(f"session_secret must be at least {MIN_TOKEN_LENGTH} characters when provided.")
            secret_bytes = hashlib.sha256(raw_secret.encode("utf-8")).digest()
        else:
            secret_bytes = secrets.token_bytes(32)

        ttl = data.get("session_ttl_seconds", DEFAULT_SESSION_TTL_SECONDS)
        if isinstance(ttl, bool) or not isinstance(ttl, int) or ttl <= 0:
            raise ValueError("session_ttl_seconds must be a positive integer.")

        cookie_secure = data.get("cookie_secure", False)
        if not isinstance(cookie_secure, bool):
            raise ValueError("cookie_secure must be a boolean.")

        raw_hosts = data.get("allowed_hosts", [])
        if not isinstance(raw_hosts, list):
            raise ValueError("allowed_hosts must be a list of hostnames.")
        host_set = set(LOOPBACK_HOSTS)
        for item in [*raw_hosts, *_parse_csv_env(ALLOWED_HOSTS_ENV)]:
            if not isinstance(item, str):
                raise ValueError("allowed_hosts entries must be strings.")
            host_set.add(_normalize_host(item))

        raw_origins = data.get("allowed_origins", [])
        if not isinstance(raw_origins, list):
            raise ValueError("allowed_origins must be a list of origins.")
        origin_set: set[str] = set()
        for item in [*raw_origins, *_parse_csv_env(ALLOWED_ORIGINS_ENV)]:
            if not isinstance(item, str):
                raise ValueError("allowed_origins entries must be strings.")
            origin_set.add(_normalize_origin(item))

        return dict(
            session_secret=secret_bytes,
            session_ttl_seconds=ttl,
            cookie_secure=cookie_secure,
            allowed_hosts=frozenset(host_set),
            allowed_origins=frozenset(origin_set),
        )

    @classmethod
    def from_json(cls, raw: str) -> StaffAuthenticator:
        if not raw or not raw.strip():
            raise ValueError("Shared staff auth JSON cannot be empty.")
        try:
            parsed = json.loads(raw)
        except ValueError as exc:
            raise ValueError("Shared staff auth JSON is malformed.") from exc
        return cls.from_dict(parsed)

    @classmethod
    def from_file(cls, path: Path) -> StaffAuthenticator:
        if not path.is_file():
            raise ValueError(f"Shared staff auth config file not found: {path}")
        return cls.from_json(path.read_text(encoding="utf-8"))

    def verify_token(self, token: str) -> StaffPrincipal | None:
        if self.mode != "SHARED_STAFF" or not isinstance(token, str) or not token:
            return None
        presented = hash_token(token)
        matched: StaffPrincipal | None = None
        for stored_digest, principal in self._token_entries:
            if secrets.compare_digest(presented, stored_digest):
                matched = principal
        return matched

    def issue_session_cookie(self, principal: StaffPrincipal) -> str:
        token_fp = self._fingerprint(principal)
        payload = {
            "actor_id": principal.actor_id,
            "team_id": principal.team_id,
            "role": principal.role,
            "tfp": token_fp,
            "exp": int(time.time()) + self.session_ttl_seconds,
        }
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        encoded = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
        signature = hmac.new(self._session_secret, encoded.encode("ascii"), hashlib.sha256).hexdigest()
        return f"{encoded}.{signature}"

    def _fingerprint(self, principal: StaffPrincipal) -> str:
        return principal.credential_fingerprint or self._digest_by_actor.get(principal.actor_id, "")[:16]

    def _session_principal(self, actor_id: str, team_id: str | None) -> StaffPrincipal | None:
        return self._by_actor.get(actor_id)

    def verify_session_cookie(self, cookie_value: str | None) -> StaffPrincipal | None:
        if not self.requires_authentication or not isinstance(cookie_value, str) or not cookie_value or "." not in cookie_value:
            return None
        parts = cookie_value.split(".")
        if len(parts) != 2:
            return None
        encoded, signature = parts
        try:
            encoded_bytes = encoded.encode("ascii")
            signature.encode("ascii")
        except (UnicodeEncodeError, ValueError):
            return None
        expected = hmac.new(self._session_secret, encoded_bytes, hashlib.sha256).hexdigest()
        if not secrets.compare_digest(signature, expected):
            return None
        padding = "=" * (-len(encoded) % 4)
        try:
            payload = json.loads(base64.urlsafe_b64decode(encoded + padding).decode("utf-8"))
        except (ValueError, UnicodeDecodeError, TypeError):
            return None
        if not isinstance(payload, dict):
            return None
        exp = payload.get("exp")
        if isinstance(exp, bool) or not isinstance(exp, int) or exp <= int(time.time()):
            return None
        actor_id = payload.get("actor_id")
        if not isinstance(actor_id, str):
            return None
        principal = self._session_principal(actor_id, payload.get("team_id"))
        if principal is None:
            return None
        if payload.get("team_id") != principal.team_id or payload.get("role") != principal.role:
            return None
        expected_fp = self._fingerprint(principal)
        presented_fp = payload.get("tfp")
        if not isinstance(presented_fp, str) or not expected_fp or not secrets.compare_digest(presented_fp, expected_fp):
            return None
        return principal

    def authenticate_request(self, request: Request) -> StaffPrincipal | None:
        if self.mode == "LOCAL_LOOPBACK":
            return LOCAL_PRINCIPAL
        auth_header = request.headers.get("authorization")
        if auth_header is not None:
            scheme, _, token = auth_header.partition(" ")
            if scheme.lower() != "bearer" or not token.strip():
                return None
            return self.verify_token(token.strip())
        cookie_value = request.cookies.get(SESSION_COOKIE_NAME)
        if cookie_value:
            return self.verify_session_cookie(cookie_value)
        return None

    def require_principal(self, request: Request) -> StaffPrincipal:
        principal = getattr(request.state, "staff_principal", None) or self.authenticate_request(request)
        if principal is None:
            raise DomainError(
                "UNAUTHENTICATED",
                "Authentication is required to access this shared workspace.",
                401,
                "Sign in with your authorized staff token or send an Authorization: Bearer header.",
            )
        return principal

    def status_payload(self, principal: StaffPrincipal | None) -> dict[str, object]:
        if principal is None:
            return {
                "schema_version": "1.0",
                "auth_mode": self.mode,
                "authenticated": False,
                "public_free_tier_enabled": self.public_free_tier_enabled,
                "principal": None,
                "allowed_operations": [],
            }
        return {
            "schema_version": "1.0",
            "auth_mode": self.mode,
            "authenticated": True,
            "public_free_tier_enabled": self.public_free_tier_enabled,
            "principal": principal.to_view(),
            "allowed_operations": allowed_operations(principal.role),
        }

    def check_transport(self, request: Request) -> tuple[bool, str | None]:
        """Validate peer/host/origin policy. Returns (ok, allowed_cors_origin)."""
        peer = request.client.host if request.client else None
        raw_host = request.headers.get("host", "")
        try:
            host = _normalize_host(raw_host)
        except ValueError:
            return False, None
        origin = request.headers.get("origin")

        if self.mode == "LOCAL_LOOPBACK":
            if peer not in LOOPBACK_PEERS or host not in LOOPBACK_HOSTS:
                return False, None
            if origin:
                try:
                    normalized_origin = _normalize_origin(origin)
                except ValueError:
                    return False, None
                if (urlparse(normalized_origin).hostname or "").lower() not in LOOPBACK_ORIGIN_HOSTS:
                    return False, None
            return True, None

        # Authenticated modes: enforce strict host and origin allowlists (no wildcards).
        if not host or host not in self.allowed_hosts:
            return False, None
        if not origin:
            return True, None

        try:
            normalized_origin = _normalize_origin(origin)
        except ValueError:
            return False, None

        parsed_origin = urlparse(normalized_origin)
        same_origin = f"{request.url.scheme.lower()}://{raw_host.strip().lower()}"
        if normalized_origin == same_origin:
            return True, None
        if normalized_origin in self.allowed_origins:
            return True, normalized_origin
        if (parsed_origin.hostname or "").lower() in LOOPBACK_ORIGIN_HOSTS and host in LOOPBACK_HOSTS:
            return True, None
        return False, None


def resolve_authenticator(
    staff_auth: StaffAuthenticator | dict | Path | None = None,
) -> StaffAuthenticator:
    if isinstance(staff_auth, StaffAuthenticator):
        return staff_auth
    if isinstance(staff_auth, dict):
        return StaffAuthenticator.from_dict(staff_auth)
    if isinstance(staff_auth, Path):
        return StaffAuthenticator.from_file(staff_auth)
    env_raw = os.environ.get(SHARED_AUTH_ENV, "").strip()
    if env_raw:
        return StaffAuthenticator.from_json(env_raw)
    return StaffAuthenticator.local_loopback()
