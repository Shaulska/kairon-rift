"""Opt-in database accounts and a fixed-provider OIDC authorization code client."""
from __future__ import annotations

import base64
from collections import Counter, OrderedDict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import hmac
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from ipaddress import ip_address
import json
import os
import re
import secrets
import socket
from threading import Lock
import time
from typing import Literal
from urllib.parse import unquote, urlencode, urlsplit
from urllib.request import HTTPHandler, HTTPSHandler, ProxyHandler, Request, build_opener
from uuid import uuid4

from fastapi import Request as WebRequest
from psycopg.errors import UniqueViolation
from pydantic import Field, ValidationError
from rift_contracts.models import Contract, Identifier

from .auth import SHARED_AUTH_ENV, StaffAuthenticator, StaffPrincipal, resolve_authenticator
from .domain import DomainError
from .llm_rephraser import _NoRedirects
from .playbook_models import EmailLoginRequest, EmailRegisterRequest, TeamMembershipView
from .store import Store

ACCOUNTS_ENV = "RIFT_ACCOUNTS_AUTH_JSON"
STATE_COOKIE = "kairon_oidc"
_GOOGLE = ("https://accounts.google.com", "accounts.google.com")
_POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="oidc")
_DER = bytes.fromhex("3031300d060960864801650304020105000420")


def denied():
    return DomainError("UNAUTHENTICATED", "Sign-in failed. Check your credentials or start again.", 401)


def normalize_email(value: str) -> str:
    if not isinstance(value, str) or not value.isprintable():
        raise ValueError("Invalid email")
    email = value.strip().lower()
    local, _, domain = email.partition("@")
    if (len(email) > 254 or len(local) > 64 or not re.fullmatch(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+", local)
            or local.startswith(".") or local.endswith(".") or ".." in local
            or "." not in domain or not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part)
                                             for part in domain.split("."))):
        raise ValueError("Invalid email")
    return email


def _derive(password: str, salt: bytes) -> bytes:
    if not 12 <= len(password) <= 128:
        raise ValueError("Invalid password length")
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return "scrypt$16384$8$1$" + "$".join(base64.b64encode(v).decode() for v in (salt, _derive(password, salt)))


def _decode_hash(encoded: str) -> tuple[bytes, bytes]:
    prefix, salt, key = encoded.rsplit("$", 2)
    raw = base64.b64decode(salt, validate=True), base64.b64decode(key, validate=True)
    if prefix != "scrypt$16384$8$1" or len(raw[0]) < 16 or len(raw[1]) != 32:
        raise ValueError("Invalid password hash")
    return raw


def verify_password(password: str, encoded: str | None) -> bool:
    try:
        salt, expected = _decode_hash(encoded or "")
    except ValueError:
        # Absent, OIDC-only and malformed credentials take the same scrypt path.
        salt, expected = bytes(16), bytes(32)
        encoded = None
    return hmac.compare_digest(_derive(password, salt), expected) and encoded is not None


class Attempts:
    """Reserve a slot before hashing so simultaneous failures count too."""
    def __init__(self):
        self.lock = Lock()
        self.pending = OrderedDict()
        self.pairs = Counter()
        self.ips = Counter()
        self.emails = Counter()

    def _windows(self, key):
        ip, email, *scope = key
        windows = [(self.pairs, key, 10), (self.ips, ip, 30)]
        if email is not None:
            windows.append((self.emails, (email, *scope), 20))
        return windows

    def _release(self, token):
        _, key = self.pending.pop(token)
        for counts, value, _ in self._windows(key):
            counts[value] -= 1
            if not counts[value]:
                del counts[value]

    def reserve(self, key):
        with self.lock:
            now = time.monotonic()
            # One chronological queue expires all dimensions without scanning live keys.
            while self.pending:
                oldest = next(iter(self.pending))
                if self.pending[oldest][0] > now - 60:
                    break
                self._release(oldest)
            windows = self._windows(key)
            if any(counts[value] >= limit or (value not in counts and len(counts) >= 4096)
                   for counts, value, limit in windows):
                raise DomainError("RATE_LIMITED", "Too many attempts. Retry in one minute.", 429)
            # Equal clock readings must still identify separate in-flight requests.
            token = object()
            self.pending[token] = (now, key)
            for counts, value, _ in windows:
                counts[value] += 1
            return token

    def success(self, key, token):
        with self.lock:
            if token in self.pending and self.pending[token][1] == key:
                self._release(token)


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _decode(value: str) -> bytes:
    if not isinstance(value, str) or not re.fullmatch("[A-Za-z0-9_-]+", value):
        raise ValueError
    raw = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    if _b64(raw) != value:
        raise ValueError
    return raw


def _object(raw: bytes) -> dict:
    def unique(items):
        result = dict(items)
        if len(result) != len(items):
            raise ValueError
        return result

    data = json.loads(raw.decode(), object_pairs_hook=unique)
    if not isinstance(data, dict):
        raise ValueError
    return data


def _safe_return(path: str) -> str:
    decoded = path
    for _ in range(5):
        if (len(decoded) > 2048 or not decoded.startswith("/") or decoded.startswith("//")
                or not decoded.isprintable() or "\\" in decoded or ":" in decoded):
            break
        if unquote(decoded) == decoded:
            return path
        decoded = unquote(decoded)
    raise DomainError("INVALID_SCHEMA", "Choose a relative return path.", 422)


def _endpoint(url: str):
    parsed = urlsplit(url)
    local = parsed.hostname in {"localhost", "127.0.0.1", "::1"}
    if (not parsed.hostname or parsed.username is not None or parsed.port == 0
            or re.search(r"[\s\\?#%]", url) or not url.isprintable()
            or not (parsed.scheme == "https" or (local and parsed.scheme == "http"))):
        raise ValueError("Invalid OIDC endpoint")
    try:
        address = ip_address(parsed.hostname)
    except ValueError:
        return parsed, local
    if not local and (not address.is_global or address.is_multicast or address.is_reserved):
        raise ValueError("Non-public OIDC endpoint")
    return parsed, local


def _fetch(req: Request, deadline: float) -> dict:
    parsed, local = _endpoint(req.full_url)
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    addresses = socket.getaddrinfo(parsed.hostname, port, type=socket.SOCK_STREAM)
    for *_, sockaddr in addresses:
        ip = ip_address(sockaddr[0])
        if not (ip.is_loopback if local else ip.is_global and not ip.is_multicast and not ip.is_reserved):
            raise ValueError("Unsafe OIDC address")

    # Connect to the checked numeric address, retaining the original TLS SNI and Host.
    def connection(host, **options):
        cls = HTTPSConnection if parsed.scheme == "https" else HTTPConnection
        conn = cls(host, **options)
        conn._create_connection = lambda addr, *a, **kw: socket.create_connection(
            (addresses[0][4][0], port), *a, **kw)
        return conn

    class Pinned(HTTPHandler, HTTPSHandler):
        def http_open(self, request):
            return self.do_open(connection, request)

        https_open = http_open

    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError
    with build_opener(ProxyHandler({}), Pinned(), _NoRedirects()).open(req, timeout=remaining) as response:
        if response.status != 200:
            raise ValueError
        raw = bytearray()
        while time.monotonic() < deadline:
            chunk = response.read1(min(4096, 65537 - len(raw)))
            if not chunk:
                return _object(raw)
            raw.extend(chunk)
            if len(raw) > 65536:
                raise ValueError
        raise TimeoutError


def _request(url: str, deadline: float, form: dict | None = None) -> dict:
    request = Request(url, data=urlencode(form).encode() if form else None, headers={"Accept": "application/json"})
    pending = _POOL.submit(_fetch, request, deadline)
    try:
        return pending.result(timeout=max(0, deadline - time.monotonic()))
    finally:
        pending.cancel()


class Provider(Contract):
    client_id: str = Field(min_length=1)
    client_secret: str = Field(min_length=1, repr=False)
    redirect_uri: str
    authorization_endpoint: str = "https://accounts.google.com/o/oauth2/v2/auth"
    token_endpoint: str = "https://oauth2.googleapis.com/token"
    jwks_uri: str = "https://www.googleapis.com/oauth2/v3/certs"
    issuer: str = Field(default=_GOOGLE[0], min_length=1)


def _verify_signature(key: dict, signing: bytes, signature: bytes):
    if key["kty"] != "RSA" or key.get("use", "sig") != "sig" or key.get("alg", "RS256") != "RS256":
        raise ValueError
    n, e = (int.from_bytes(_decode(key[field]), "big") for field in ("n", "e"))
    size = (n.bit_length() + 7) // 8
    value = int.from_bytes(signature, "big")
    if (not 2048 <= n.bit_length() <= 8192 or not n % 2 or not 3 <= e < 2**32 or not e % 2
            or len(signature) != size or value >= n):
        raise ValueError
    digest = _DER + hashlib.sha256(signing).digest()
    expected = b"\x00\x01" + b"\xff" * (size - len(digest) - 3) + b"\x00" + digest
    if not hmac.compare_digest(pow(value, e, n).to_bytes(size, "big"), expected):
        raise ValueError


class GoogleClient:
    def __init__(self, config: Provider):
        self.config = config
        for url in (config.authorization_endpoint, config.redirect_uri, config.token_endpoint, config.jwks_uri):
            _endpoint(url)
        self.cache = (0.0, {})

    def key(self, kid: str, deadline: float) -> dict:
        expiry, keys = self.cache
        if time.monotonic() >= expiry or kid not in keys:
            items = _request(self.config.jwks_uri, deadline)["keys"]
            if not isinstance(items, list):
                raise ValueError
            keys = {item["kid"]: item for item in items}
            if len(keys) != len(items):
                raise ValueError
            self.cache = time.monotonic() + 300, keys
        return keys[kid]

    def exchange(self, code: str, verifier: str, nonce: str) -> dict:
        deadline = time.monotonic() + 8
        cfg = self.config
        token = _request(cfg.token_endpoint, deadline, {
            "grant_type": "authorization_code", "code": code, "code_verifier": verifier,
            "client_id": cfg.client_id, "client_secret": cfg.client_secret, "redirect_uri": cfg.redirect_uri,
        })["id_token"]
        if not isinstance(token, str):
            raise ValueError
        head, body, sig = token.split(".")
        header = _object(_decode(head))
        kid = header["kid"]
        if header["alg"] != "RS256" or not isinstance(kid, str) or not kid.strip() or "crit" in header:
            raise ValueError
        _verify_signature(self.key(kid, deadline), f"{head}.{body}".encode(), _decode(sig))
        claims = _object(_decode(body))
        now = time.time()
        aud = claims["aud"]
        issuers = _GOOGLE if cfg.issuer in _GOOGLE else (cfg.issuer,)
        if (claims["iss"] not in issuers or claims.get("azp", cfg.client_id) != cfg.client_id
                or not (aud == cfg.client_id or (isinstance(aud, list) and cfg.client_id in aud
                                                and claims.get("azp") == cfg.client_id))
                or type(claims["exp"]) is not int or claims["exp"] <= now - 60
                or type(claims["iat"]) is not int or claims["iat"] > now + 300
                or not isinstance(claims["nonce"], str) or not hmac.compare_digest(claims["nonce"], nonce)
                or not isinstance(claims["sub"], str) or not claims["sub"].strip()
                or not claims["sub"].isprintable() or len(claims["sub"]) > 255
                or claims["email_verified"] is not True):
            raise ValueError
        claims["email"] = normalize_email(claims["email"])
        return claims


class BootstrapUser(EmailRegisterRequest):
    user_id: Identifier | None = None
    password: str | None = Field(default=None, min_length=12, max_length=128, repr=False)
    password_hash: str | None = Field(default=None, repr=False)
    email_verified: bool = False
    status: Literal["ACTIVE", "DISABLED"] = "ACTIVE"


class BootstrapMembership(TeamMembershipView):
    user_id: Identifier | None = None
    email: str | None = None
    status: Literal["ACTIVE", "DISABLED"] = "ACTIVE"


class AccountsAuthenticator(StaffAuthenticator):
    def __init__(self, store: Store, data: dict):
        super().__init__(mode="ACCOUNTS_OIDC_EMAIL", **self.session_options(data))
        self.store = store
        self.attempts = Attempts()
        self.registration = data.get("allow_email_registration", True)
        if not isinstance(self.registration, bool):
            raise ValueError("allow_email_registration must be boolean")
        try:
            config = data.get("google_oidc")
            self.google = GoogleClient(Provider.model_validate(config)) if config is not None else None
            self.users = [BootstrapUser.model_validate(item) for item in data.get("bootstrap_users", [])]
            self.memberships = [BootstrapMembership.model_validate(item) for item in data.get("bootstrap_memberships", [])]
        except (ValidationError, TypeError):
            raise ValueError("Invalid account provisioning or Google configuration") from None

    def initialize(self):
        with self.store.connect() as db:
            for user in self.users:
                email = normalize_email(user.email)
                if user.password_hash:
                    _decode_hash(user.password_hash)
                if user.password and user.password_hash:
                    raise ValueError("Provide only one bootstrap credential")
                encoded = hash_password(user.password) if user.password else user.password_hash
                db.execute("""
                    INSERT INTO rift_users(user_id,email,email_verified,password_hash,display_name,status)
                    VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (email) DO NOTHING
                """, (user.user_id or uuid4().hex, email, user.email_verified, encoded,
                      user.display_name or email.split("@")[0], user.status))
                row = db.execute("SELECT user_id FROM rift_users WHERE email=%s", (email,)).fetchone()
                if user.user_id and row[0] != user.user_id:
                    raise ValueError("Bootstrap identity mismatch")
            for membership in self.memberships:
                user_id = membership.user_id
                if membership.email:
                    row = db.execute("SELECT user_id,email_verified FROM rift_users WHERE email=%s",
                                     (normalize_email(membership.email),)).fetchone()
                    if not row or (user_id and user_id != row[0]) or (not user_id and not row[1]):
                        raise ValueError("Email-only membership requires an existing verified identity")
                    user_id = row[0]
                if not user_id:
                    raise ValueError("Missing membership identity")
                db.execute("""
                    INSERT INTO rift_team_memberships(user_id,team_id,role,status)
                    VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING
                """, (user_id, membership.team_id, membership.role, membership.status))
        self.users.clear()

    def status_payload(self, principal):
        return {
            **super().status_payload(principal),
            "user_id": principal.user_id if principal else None,
            "email": principal.email if principal else None,
            "memberships": [{"team_id": team, "role": role} for team, role in principal.memberships] if principal else [],
            "google_oidc_enabled": self.google is not None,
            "email_registration_enabled": self.registration,
        }

    def _principal(self, db, user_id, team_id=None, *, initial=False):
        row = db.execute("""
            SELECT email,display_name,password_hash,google_sub FROM rift_users
            WHERE user_id=%s AND status='ACTIVE'
        """, (user_id,)).fetchone()
        if not row:
            return None
        email, display, encoded, sub = row
        fingerprint = hmac.digest(self._session_secret, json.dumps([encoded, sub]).encode(), "sha256").hex()
        teams = tuple(db.execute("""
            SELECT team_id,role FROM rift_team_memberships WHERE user_id=%s AND status='ACTIVE'
            ORDER BY joined_at_utc, team_id
        """, (user_id,)))
        if initial and teams:
            team_id = teams[0][0]
        role = dict(teams).get(team_id) if team_id is not None else "VIEWER"
        if not role:
            return None
        return StaffPrincipal(user_id, display, team_id, role, self.mode, user_id, email, teams, fingerprint)

    def _session_principal(self, actor_id, team_id):
        with self.store.connect() as db:
            return self._principal(db, actor_id, team_id)

    def switch(self, principal, team_id):
        updated = self._session_principal(principal.actor_id, team_id)
        if not updated:
            raise DomainError("FORBIDDEN_TEAM", "No active membership for that team.", 403)
        if updated.credential_fingerprint != principal.credential_fingerprint:
            raise denied()
        return updated

    def email_session(self, request: WebRequest, body: EmailLoginRequest):
        try:
            email = normalize_email(body.email)
        except ValueError:
            raise DomainError("INVALID_SCHEMA", "Enter a valid email address.", 422) from None
        key = (request.client.host if request.client else "", email)
        reservation = self.attempts.reserve(key)
        with self.store.connect() as db:
            if isinstance(body, EmailRegisterRequest):
                if not self.registration:
                    raise DomainError("POLICY_DENIED", "Registration is disabled.", 403)
                user_id = uuid4().hex
                try:
                    db.execute("""
                        INSERT INTO rift_users(user_id,email,password_hash,display_name)
                        VALUES (%s,%s,%s,%s)
                    """, (user_id, email, hash_password(body.password), body.display_name or email.split("@")[0]))
                except UniqueViolation:
                    raise DomainError("EMAIL_ALREADY_REGISTERED", "Email already registered.", 409) from None
            else:
                row = db.execute("SELECT user_id,password_hash FROM rift_users WHERE email=%s FOR SHARE",
                                 (email,)).fetchone()
                if not verify_password(body.password, row[1] if row else None) or not row:
                    raise denied()
                user_id = row[0]
            principal = self._principal(db, user_id, initial=True)
            if not principal:
                raise denied()
        self.attempts.success(key, reservation)
        return principal

    def start(self, path: str):
        if not self.google:
            raise DomainError("POLICY_DENIED", "Google sign-in is disabled.", 403)
        path = _safe_return(path)
        state, nonce, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(32), secrets.token_urlsafe(48)
        with self.store.connect() as db:
            db.execute("DELETE FROM rift_auth_oidc_states WHERE expires_at_utc <= NOW()")
            db.execute("INSERT INTO rift_auth_oidc_states VALUES (%s,%s,%s,%s,NOW()+INTERVAL '600 seconds')",
                       (state, nonce, verifier, path))
        cfg = self.google.config
        query = urlencode({
            "client_id": cfg.client_id, "redirect_uri": cfg.redirect_uri, "response_type": "code",
            "scope": "openid email profile", "state": state, "nonce": nonce,
            "code_challenge_method": "S256", "code_challenge": _b64(hashlib.sha256(verifier.encode()).digest()),
        })
        return {"authorization_url": cfg.authorization_endpoint + "?" + query, "state": state}

    def binding(self, state: str):
        return hmac.digest(self._session_secret, b"oidc:" + state.encode(), "sha256").hex()

    def callback(self, code: str, state: str, binding: str):
        if not code.strip() or not self.google or not hmac.compare_digest(self.binding(state).encode(), binding.encode()):
            raise denied()
        # Commit consumption before doing any network I/O, even for failed exchanges.
        with self.store.connect() as db:
            row = db.execute("""
                DELETE FROM rift_auth_oidc_states WHERE state=%s
                RETURNING nonce,code_verifier,return_to,expires_at_utc > NOW()
            """, (state,)).fetchone()
        if not row or not row[3]:
            raise denied()
        try:
            claims = self.google.exchange(code, row[1], row[0])
            principal = self._bind_google(claims["sub"], claims["email"])
        except (KeyError, ValueError, TypeError, OSError, HTTPException, RecursionError, UniqueViolation):
            raise denied() from None
        return principal, _safe_return(row[2])

    def _bind_google(self, sub, email):
        with self.store.connect() as db:
            row = db.execute("SELECT user_id FROM rift_users WHERE google_sub=%s FOR UPDATE", (sub,)).fetchone()
            if row:
                user_id = row[0]
            else:
                existing = db.execute(
                    "SELECT user_id,email_verified,google_sub FROM rift_users WHERE email=%s FOR UPDATE", (email,)
                ).fetchone()
                if existing:
                    if not existing[1] or existing[2] is not None:
                        raise denied()
                    user_id = existing[0]
                    db.execute("UPDATE rift_users SET google_sub=%s WHERE user_id=%s", (sub, user_id))
                else:
                    user_id = uuid4().hex
                    db.execute("""
                        INSERT INTO rift_users(user_id,email,email_verified,google_sub,display_name)
                        VALUES (%s,%s,TRUE,%s,%s)
                    """, (user_id, email, sub, email.split("@")[0]))
            principal = self._principal(db, user_id, initial=True)
            if not principal:
                raise denied()
            return principal


def resolve_accounts(store, staff_auth, accounts_auth):
    raw = os.getenv(ACCOUNTS_ENV)
    if accounts_auth is None and raw is None:
        return resolve_authenticator(staff_auth)
    if staff_auth is not None or os.getenv(SHARED_AUTH_ENV, "").strip():
        raise ValueError("SHARED_STAFF and ACCOUNTS_OIDC_EMAIL cannot both be enabled")
    try:
        data = accounts_auth if accounts_auth is not None else json.loads(raw)
    except ValueError:
        raise ValueError("Malformed accounts auth JSON") from None
    if not isinstance(data, dict):
        raise ValueError("Accounts auth configuration must be a JSON object")
    return AccountsAuthenticator(store, data)
