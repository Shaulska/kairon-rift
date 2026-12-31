# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Feature-flagged demo security guards: judge access gate, rate limiter, and read-only mode.

All three guards default to OFF (False) so local development and automated test suites run
with zero friction unless explicitly enabled via environment variables.
"""
from __future__ import annotations

import base64
from collections import OrderedDict, deque
from collections.abc import Mapping
from dataclasses import dataclass, field
import hashlib
import hmac
import json
import math
import os
import re
import threading
import time

from fastapi import Request, Response
from pydantic import Field, field_validator
from rift_contracts.models import Contract

from .accounts_auth import Attempts
from .auth import DEFAULT_SESSION_TTL_SECONDS
from .domain import DomainError

DEMO_GATE_COOKIE_NAME = "kairon_demo_gate"
MIN_CREDENTIAL_LENGTH = 12
DEFAULT_RATE_LIMIT_RPM = 120
DEFAULT_RATE_LIMIT_HEAVY_RPM = 20
DEFAULT_MAX_RATE_LIMIT_KEYS = 4096
RATE_LIMIT_WINDOW_SECONDS = 60.0

DEMO_GATE_EXEMPT_PATHS = frozenset({
    "/v1/demo/status",
    "/v1/demo/unlock",
    "/v1/demo/lock",
})

_HEAVY_EXACT_PATHS = frozenset({
    "/v1/copilot/chat",
    "/v1/copilot/transcribe",
    "/v1/draft-forge/evaluate",
    "/v1/clash/pool-evaluate",
    "/v1/clash/riot-links/sync",
    "/v1/scrims/import",
    "/v1/scrims/import-csv",
    "/v1/demo/unlock",
})
_HEAVY_PATH_PATTERNS = (
    re.compile(r"^/v1/workspaces/[^/]+/agent/ask$"),
    re.compile(r"^/v1/workspaces/[^/]+/export$"),
    re.compile(r"^/v1/workspaces/[^/]+/maps/[^/]+/brief/export$"),
)

_READ_ONLY_ALLOWED_POST_EXACT = frozenset({
    "/v1/demo/unlock",
    "/v1/demo/lock",
    "/v1/auth/session",
    "/v1/auth/login",
    "/v1/auth/logout",
    "/v1/drafts/validate",
    "/v1/draft-forge/evaluate",
    "/v1/clash/pool-evaluate",
})
_READ_ONLY_ALLOWED_POST_PATTERNS = (
    re.compile(r"^/v1/workspaces/[^/]+/agent/ask$"),
    re.compile(r"^/v1/workspaces/[^/]+/export$"),
)

_MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
_TRUTHY = frozenset({"true", "1", "yes"})
_B64_URL_RE = re.compile(r"^[A-Za-z0-9_-]+$")


def _parse_bool_env(environ: Mapping[str, str], name: str) -> bool:
    return environ.get(name, "").strip().lower() in _TRUTHY


def _parse_clamped_int_env(
    environ: Mapping[str, str],
    name: str,
    default: int,
    minimum: int,
    maximum: int,
) -> int:
    raw = environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer.") from exc
    return max(minimum, min(maximum, value))


def _has_control_chars(value: str) -> bool:
    return any(ord(ch) < 32 or ord(ch) == 127 for ch in value)


def _sha256_bytes(value: str) -> bytes:
    return hashlib.sha256(value.encode("utf-8")).digest()


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64url_decode(encoded: str) -> bytes:
    if not encoded or not _B64_URL_RE.fullmatch(encoded):
        raise ValueError("Invalid base64url segment.")
    padded = encoded + "=" * (-len(encoded) % 4)
    raw = base64.urlsafe_b64decode(padded.encode("ascii"))
    if _b64url_encode(raw) != encoded:
        raise ValueError("Non-canonical base64url segment.")
    return raw


def _derive_credential_digest(
    domain: bytes,
    access_token: str | None,
    access_user: str | None,
    access_password: str | None,
) -> bytes:
    hasher = hashlib.sha256()
    hasher.update(domain)
    for label, part in (
        (b"token", access_token or ""),
        (b"user", access_user or ""),
        (b"password", access_password or ""),
    ):
        encoded = part.encode("utf-8")
        hasher.update(label + b":" + str(len(encoded)).encode("ascii") + b":" + encoded + b"\x00")
    return hasher.digest()


def is_https_request(request: Request, *, trust_proxy_proto: bool = False) -> bool:
    if request.url.scheme.lower() == "https":
        return True
    if trust_proxy_proto:
        forwarded = request.headers.get("x-forwarded-proto", "").split(",", 1)[0].strip().lower()
        return forwarded == "https"
    return False


def resolve_client_ip(request: Request, *, trust_proxy_proto: bool = False) -> str:
    """Resolve client IP without trusting spoofable leftmost X-Forwarded-For hops."""
    if trust_proxy_proto:
        real_ip = request.headers.get("x-real-ip", "").strip()
        if real_ip and not _has_control_chars(real_ip):
            return real_ip[:128]
        xff = request.headers.get("x-forwarded-for", "")
        if xff:
            last_hop = xff.rsplit(",", 1)[-1].strip()
            if last_hop and not _has_control_chars(last_hop):
                return last_hop[:128]
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


class DemoStatusResponse(Contract):
    demo_auth_enabled: bool
    unlocked: bool
    read_only_demo: bool
    rate_limit_enabled: bool


class DemoUnlockRequest(Contract):
    token: str | None = Field(default=None, max_length=256)
    username: str | None = Field(default=None, max_length=128)
    password: str | None = Field(default=None, max_length=256)

    @field_validator("token", "username", "password")
    @classmethod
    def reject_control_chars(cls, value: str | None) -> str | None:
        if value is not None and _has_control_chars(value):
            raise ValueError("Control characters are not allowed in credentials.")
        return value


@dataclass(frozen=True)
class DemoGuardConfig:
    demo_auth_enabled: bool = False
    access_token: str | None = field(default=None, repr=False)
    access_user: str | None = field(default=None, repr=False)
    access_password: str | None = field(default=None, repr=False)
    gate_secret: bytes = field(default=b"", repr=False)
    credential_fingerprint: str = field(default="", repr=False)
    rate_limit_enabled: bool = False
    rate_limit_rpm: int = DEFAULT_RATE_LIMIT_RPM
    rate_limit_heavy_rpm: int = DEFAULT_RATE_LIMIT_HEAVY_RPM
    read_only_demo: bool = False
    trust_proxy_proto: bool = False
    cookie_ttl_seconds: int = DEFAULT_SESSION_TTL_SECONDS

    def __post_init__(self) -> None:
        rpm = max(1, min(10000, int(self.rate_limit_rpm)))
        heavy_rpm = max(1, min(1000, int(self.rate_limit_heavy_rpm)))
        object.__setattr__(self, "rate_limit_rpm", rpm)
        object.__setattr__(self, "rate_limit_heavy_rpm", heavy_rpm)

        token = self.access_token.strip() if isinstance(self.access_token, str) and self.access_token.strip() else None
        user = self.access_user.strip() if isinstance(self.access_user, str) and self.access_user.strip() else None
        password = (
            self.access_password
            if isinstance(self.access_password, str) and self.access_password.strip()
            else None
        )
        object.__setattr__(self, "access_token", token)
        object.__setattr__(self, "access_user", user)
        object.__setattr__(self, "access_password", password)

        if not self.demo_auth_enabled:
            object.__setattr__(self, "gate_secret", b"")
            object.__setattr__(self, "credential_fingerprint", "")
            return

        if token is not None:
            if len(token) < MIN_CREDENTIAL_LENGTH or _has_control_chars(token):
                raise ValueError(
                    f"DEMO_ACCESS_TOKEN must be at least {MIN_CREDENTIAL_LENGTH} printable characters."
                )

        if (user is None) != (password is None):
            raise ValueError("DEMO_ACCESS_USER and DEMO_ACCESS_PASSWORD must both be configured.")

        if user is not None and password is not None:
            if ":" in user or _has_control_chars(user):
                raise ValueError("DEMO_ACCESS_USER must be printable and must not contain ':'.")
            if len(password) < MIN_CREDENTIAL_LENGTH or _has_control_chars(password):
                raise ValueError(
                    f"DEMO_ACCESS_PASSWORD must be at least {MIN_CREDENTIAL_LENGTH} printable characters."
                )

        if token is None and user is None:
            raise ValueError(
                "DEMO_AUTH_ENABLED=true requires DEMO_ACCESS_TOKEN or both DEMO_ACCESS_USER and DEMO_ACCESS_PASSWORD."
            )

        fingerprint = _derive_credential_digest(
            b"kairon-rift:demo-gate-v1:fingerprint\x00", token, user, password
        ).hex()[:32]
        object.__setattr__(self, "credential_fingerprint", fingerprint)

        if self.gate_secret:
            derived_secret = hashlib.sha256(
                b"kairon-rift:demo-gate-v1:explicit-secret\x00" + bytes(self.gate_secret)
            ).digest()
        else:
            derived_secret = _derive_credential_digest(
                b"kairon-rift:demo-gate-v1:derived-secret\x00", token, user, password
            )
        object.__setattr__(self, "gate_secret", derived_secret)

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> DemoGuardConfig:
        env = os.environ if environ is None else environ
        demo_auth_enabled = _parse_bool_env(env, "DEMO_AUTH_ENABLED")
        raw_secret = env.get("DEMO_GATE_SECRET", "").strip()
        if raw_secret and _has_control_chars(raw_secret):
            raise ValueError("DEMO_GATE_SECRET must not contain control characters.")
        return cls(
            demo_auth_enabled=demo_auth_enabled,
            access_token=env.get("DEMO_ACCESS_TOKEN"),
            access_user=env.get("DEMO_ACCESS_USER"),
            access_password=env.get("DEMO_ACCESS_PASSWORD"),
            gate_secret=raw_secret.encode("utf-8") if raw_secret else b"",
            rate_limit_enabled=_parse_bool_env(env, "RATE_LIMIT_ENABLED"),
            rate_limit_rpm=_parse_clamped_int_env(env, "RATE_LIMIT_RPM", DEFAULT_RATE_LIMIT_RPM, 1, 10000),
            rate_limit_heavy_rpm=_parse_clamped_int_env(
                env, "RATE_LIMIT_HEAVY_RPM", DEFAULT_RATE_LIMIT_HEAVY_RPM, 1, 1000
            ),
            read_only_demo=_parse_bool_env(env, "READ_ONLY_DEMO"),
            trust_proxy_proto=_parse_bool_env(env, "RIFT_TRUST_PROXY_PROTO"),
        )


class SlidingWindowRateLimiter:
    """Thread-safe bounded-memory per-key sliding-window rate limiter with LRU eviction."""

    def __init__(
        self,
        limit: int,
        *,
        window_seconds: float = RATE_LIMIT_WINDOW_SECONDS,
        max_keys: int = DEFAULT_MAX_RATE_LIMIT_KEYS,
    ) -> None:
        if limit < 1:
            raise ValueError("Rate limit must be at least 1.")
        if window_seconds <= 0:
            raise ValueError("Rate limit window must be positive.")
        if max_keys < 1:
            raise ValueError("max_keys must be at least 1.")
        self.limit = int(limit)
        self.window_seconds = float(window_seconds)
        self.max_keys = int(max_keys)
        self._lock = threading.Lock()
        self._buckets: OrderedDict[str, deque[float]] = OrderedDict()

    def __len__(self) -> int:
        with self._lock:
            return len(self._buckets)

    def check(self, key: str, *, now: float | None = None) -> tuple[bool, int]:
        current = time.monotonic() if now is None else float(now)
        cutoff = current - self.window_seconds
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is not None:
                self._buckets.move_to_end(key)
                while bucket and bucket[0] <= cutoff:
                    bucket.popleft()
            else:
                while len(self._buckets) >= self.max_keys:
                    self._buckets.popitem(last=False)
                bucket = deque()
                self._buckets[key] = bucket

            if len(bucket) >= self.limit:
                retry_after = max(1, math.ceil(self.window_seconds - (current - bucket[0])))
                return False, retry_after

            bucket.append(current)
            return True, 0


class DemoGuard:
    """Runtime enforcement facade for optional demo access gate, rate limiting, and read-only mode."""

    def __init__(self, config: DemoGuardConfig) -> None:
        self.config = config
        self.attempts = Attempts()
        self.standard_limiter = SlidingWindowRateLimiter(config.rate_limit_rpm)
        self.heavy_limiter = SlidingWindowRateLimiter(config.rate_limit_heavy_rpm)
        self._token_digest = _sha256_bytes(config.access_token) if config.access_token is not None else None
        self._user_digest = _sha256_bytes(config.access_user) if config.access_user is not None else None
        self._password_digest = _sha256_bytes(config.access_password) if config.access_password is not None else None

    @staticmethod
    def is_heavy_path(path: str) -> bool:
        if path in _HEAVY_EXACT_PATHS:
            return True
        return any(pattern.match(path) is not None for pattern in _HEAVY_PATH_PATTERNS)

    @staticmethod
    def is_read_only_allowed(method: str, path: str) -> bool:
        upper = method.upper()
        if upper not in _MUTATING_METHODS:
            return True
        if upper != "POST":
            return False
        if path in _READ_ONLY_ALLOWED_POST_EXACT:
            return True
        return any(pattern.match(path) is not None for pattern in _READ_ONLY_ALLOWED_POST_PATTERNS)

    def client_ip(self, request: Request) -> str:
        return resolve_client_ip(request, trust_proxy_proto=self.config.trust_proxy_proto)

    def rate_limit_key(self, request: Request) -> str:
        return f"ip:{self.client_ip(request)}"

    def check_rate_limit(self, request: Request, path: str) -> tuple[bool, int]:
        if not self.config.rate_limit_enabled or not (path.startswith("/v1/") or path in {"/health", "/ready"}):
            return True, 0
        limiter = self.heavy_limiter if self.is_heavy_path(path) else self.standard_limiter
        return limiter.check(self.rate_limit_key(request))

    def verify_token(self, candidate: str) -> bool:
        if self._token_digest is None or not candidate or _has_control_chars(candidate):
            return False
        return hmac.compare_digest(_sha256_bytes(candidate), self._token_digest)

    def verify_basic(self, username: str, password: str) -> bool:
        if self._user_digest is None or self._password_digest is None:
            return False
        if not username or not password or _has_control_chars(username) or _has_control_chars(password):
            return False
        user_ok = hmac.compare_digest(_sha256_bytes(username), self._user_digest)
        pass_ok = hmac.compare_digest(_sha256_bytes(password), self._password_digest)
        return user_ok and pass_ok

    def issue_gate_cookie(self, *, now: int | None = None) -> str:
        if not self.config.demo_auth_enabled or not self.config.gate_secret:
            raise ValueError("Demo access gate is not enabled.")
        issued = int(time.time()) if now is None else int(now)
        payload = {
            "v": 1,
            "sub": "demo-judge",
            "fp": self.config.credential_fingerprint,
            "exp": issued + self.config.cookie_ttl_seconds,
        }
        raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
        encoded = _b64url_encode(raw)
        sig = hmac.new(self.config.gate_secret, encoded.encode("ascii"), hashlib.sha256).digest()
        return f"{encoded}.{_b64url_encode(sig)}"

    def verify_gate_cookie(self, raw_cookie: str | None, *, now: int | None = None) -> bool:
        if not self.config.demo_auth_enabled or not self.config.gate_secret:
            return False
        if not raw_cookie or len(raw_cookie) > 1024 or not raw_cookie.isascii() or "." not in raw_cookie:
            return False
        encoded, sep, provided_sig = raw_cookie.partition(".")
        if not sep or "." in provided_sig or not encoded or not provided_sig:
            return False
        expected_sig = _b64url_encode(
            hmac.new(self.config.gate_secret, encoded.encode("ascii"), hashlib.sha256).digest()
        )
        if not hmac.compare_digest(provided_sig, expected_sig):
            return False
        try:
            payload = json.loads(_b64url_decode(encoded).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return False
        if not isinstance(payload, dict):
            return False
        if payload.get("v") != 1 or payload.get("sub") != "demo-judge":
            return False
        fp = payload.get("fp")
        if not isinstance(fp, str) or not hmac.compare_digest(fp, self.config.credential_fingerprint):
            return False
        exp = payload.get("exp")
        current = int(time.time()) if now is None else int(now)
        return isinstance(exp, int) and not isinstance(exp, bool) and exp > current

    def _verify_authorization_header(self, header: str | None) -> bool:
        if not header:
            return False
        scheme, _, credential = header.strip().partition(" ")
        credential = credential.strip()
        if not credential:
            return False
        scheme_lower = scheme.lower()
        if scheme_lower == "bearer":
            return self.verify_token(credential)
        if scheme_lower == "basic":
            if len(credential) > 1024 or not credential.isascii():
                return False
            try:
                decoded = base64.b64decode(credential.encode("ascii"), validate=True).decode("utf-8")
            except (ValueError, UnicodeDecodeError):
                return False
            username, sep, password = decoded.partition(":")
            if not sep:
                return False
            return self.verify_basic(username, password)
        return False

    def is_request_unlocked(self, request: Request) -> bool:
        if not self.config.demo_auth_enabled:
            return False
        if self.verify_gate_cookie(request.cookies.get(DEMO_GATE_COOKIE_NAME)):
            return True
        auth_header = request.headers.get("authorization")
        if not auth_header:
            return False
        attempt_key = (self.client_ip(request), "auth-header")
        attempt_token = self.attempts.reserve(attempt_key)
        if self._verify_authorization_header(auth_header):
            self.attempts.success(attempt_key, attempt_token)
            return True
        return False

    def status_payload(self, request: Request) -> dict[str, bool]:
        return {
            "demo_auth_enabled": self.config.demo_auth_enabled,
            "unlocked": self.is_request_unlocked(request) if self.config.demo_auth_enabled else False,
            "read_only_demo": self.config.read_only_demo,
            "rate_limit_enabled": self.config.rate_limit_enabled,
        }

    def unlock(
        self,
        request: Request,
        response: Response,
        body: DemoUnlockRequest,
        *,
        force_secure_cookie: bool = False,
    ) -> dict[str, bool]:
        if not self.config.demo_auth_enabled:
            raise DomainError(
                "POLICY_DENIED",
                "Demo access gate is disabled on this instance.",
                403,
                "Enable DEMO_AUTH_ENABLED with judge credentials to use the demo access gate.",
            )
        token_val = body.token.strip() if body.token else ""
        user_val = body.username.strip() if body.username else ""
        pass_val = body.password or ""
        subject = f"user:{user_val}" if user_val else "token"
        attempt_key = (self.client_ip(request), subject)
        attempt_token = self.attempts.reserve(attempt_key)

        verified = False
        if token_val:
            verified = self.verify_token(token_val)
        elif user_val and pass_val:
            verified = self.verify_basic(user_val, pass_val)

        if not verified:
            raise DomainError(
                "UNAUTHENTICATED",
                "Invalid demo access credentials.",
                401,
                "Verify the judge access token or username and password and try again.",
            )

        self.attempts.success(attempt_key, attempt_token)
        cookie_value = self.issue_gate_cookie()
        response.set_cookie(
            key=DEMO_GATE_COOKIE_NAME,
            value=cookie_value,
            max_age=self.config.cookie_ttl_seconds,
            httponly=True,
            samesite="lax",
            secure=force_secure_cookie or is_https_request(request, trust_proxy_proto=self.config.trust_proxy_proto),
            path="/",
        )
        return {
            "demo_auth_enabled": True,
            "unlocked": True,
            "read_only_demo": self.config.read_only_demo,
            "rate_limit_enabled": self.config.rate_limit_enabled,
        }

    def lock(
        self,
        request: Request,
        response: Response,
        *,
        force_secure_cookie: bool = False,
    ) -> dict[str, bool]:
        response.delete_cookie(
            key=DEMO_GATE_COOKIE_NAME,
            path="/",
            httponly=True,
            samesite="lax",
            secure=force_secure_cookie or is_https_request(request, trust_proxy_proto=self.config.trust_proxy_proto),
        )
        return {
            "demo_auth_enabled": self.config.demo_auth_enabled,
            "unlocked": False,
            "read_only_demo": self.config.read_only_demo,
            "rate_limit_enabled": self.config.rate_limit_enabled,
        }
