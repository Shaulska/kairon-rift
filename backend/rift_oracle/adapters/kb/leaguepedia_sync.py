# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Rate-limited Leaguepedia Cargo API client emitting LeaguepediaAdapter-compatible JSON."""
from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from http.client import HTTPConnection, HTTPSConnection
from ipaddress import ip_address
import json
import re
import socket
import time
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPHandler, HTTPSHandler, ProxyHandler, Request, build_opener

from ...kb_models import LEAGUES
from ...llm_rephraser import _NoRedirects
from .models import exclusion, utc

DEFAULT_CARGO_BASE_URL = "https://lol.fandom.com/api.php"
_RESPONSE_CAP = 4 * 1024 * 1024
_DEFAULT_USER_AGENT = "KaironRift-LeaguepediaSync/1.0 (CC-BY-SA-3.0 offline KB research)"
_LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
_CARGO_FIELDS = (
    "GameId,League,Patch,DateTime_UTC=DateTime UTC,Team1,Team2,Winner,GameNumber,"
    "Team1Picks,Team1Bans,Team1Roles,Team2Picks,Team2Bans,Team2Roles"
)


class LeaguepediaRateLimitError(RuntimeError):
    def __init__(self, retry_after: float) -> None:
        self.retry_after = retry_after
        super().__init__(f"Leaguepedia Cargo API rate limit reached (Retry-After={retry_after}s).")


def _is_loopback_url(url: str) -> bool:
    parsed = urlsplit(url)
    return parsed.scheme in ("http", "https") and (parsed.hostname or "").lower() in _LOOPBACK_HOSTS


def _validated_fetch_json(url: str, *, timeout: float) -> dict[str, Any]:
    origin = urlsplit(url)
    if origin.scheme not in ("http", "https") or not origin.hostname:
        raise ValueError("Leaguepedia base URL must use http or https with a valid hostname.")
    local = origin.hostname.lower() in _LOOPBACK_HOSTS
    if not local and origin.scheme != "https":
        raise ValueError("Non-loopback Leaguepedia Cargo API endpoints must use https.")
    port = origin.port or (443 if origin.scheme == "https" else 80)
    addresses = socket.getaddrinfo(origin.hostname, port, type=socket.SOCK_STREAM)
    if not addresses:
        raise ValueError("Could not resolve Leaguepedia host.")
    for *_, addr in addresses:
        ip = ip_address(addr[0])
        if local:
            if not ip.is_loopback:
                raise ValueError("Loopback hostname resolved to non-loopback address.")
        elif not (ip.is_global and not ip.is_multicast and not ip.is_reserved):
            raise ValueError("Refusing to connect to non-public IP address.")

    pinned_ip = addresses[0][4][0]

    def connection(host: str, **kwargs):
        cls = HTTPSConnection if origin.scheme == "https" else HTTPConnection
        conn = cls(host, **kwargs)
        conn._create_connection = lambda _, *a, **kw: socket.create_connection((pinned_ip, port), *a, **kw)
        return conn

    class Pinned(HTTPHandler, HTTPSHandler):
        def http_open(self, req):
            return self.do_open(connection, req)

        https_open = http_open

    opener = build_opener(ProxyHandler({}), Pinned(), _NoRedirects())
    request = Request(url, headers={"Accept": "application/json", "User-Agent": _DEFAULT_USER_AGENT})
    try:
        with opener.open(request, timeout=timeout) as response:
            if response.status != 200:
                raise ValueError(f"Unexpected HTTP status {response.status}")
            declared = response.headers.get("Content-Length")
            if declared and int(declared) > _RESPONSE_CAP:
                raise ValueError("Response exceeds maximum allowed byte cap.")
            raw = bytearray()
            while True:
                chunk = response.read(min(16384, _RESPONSE_CAP + 1 - len(raw)))
                if not chunk:
                    break
                raw.extend(chunk)
                if len(raw) > _RESPONSE_CAP:
                    raise ValueError("Response exceeds maximum allowed byte cap.")
            parsed = json.loads(raw.decode("utf-8"))
            if not isinstance(parsed, dict):
                raise ValueError("Expected JSON object from Cargo API.")
            return parsed
    except HTTPError as exc:
        with exc:
            if exc.code == 429:
                header = (exc.headers.get("Retry-After") or "2").strip()
                if not re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,3})?", header):
                    delay = 2.0
                else:
                    delay = float(header)
                raise LeaguepediaRateLimitError(delay) from None
            raise RuntimeError(f"Leaguepedia Cargo request failed with HTTP {exc.code}.") from None


def normalize_cargo_row(raw: dict[str, Any]) -> dict[str, Any]:
    """Expand comma-delimited Cargo pick/ban/role lists to Team{1,2}{Pick,Ban,Role}{1..5}."""
    row = dict(raw)
    if "DateTime_UTC" in row and "DateTime UTC" not in row:
        row["DateTime UTC"] = row["DateTime_UTC"]
    for side_idx in (1, 2):
        for plural, singular in (("Picks", "Pick"), ("Bans", "Ban"), ("Roles", "Role")):
            key = f"Team{side_idx}{plural}"
            if key in row and isinstance(row[key], str):
                items = [part.strip() for part in row[key].split(",") if part.strip()]
                for slot_idx, value in enumerate(items[:5], start=1):
                    row.setdefault(f"Team{side_idx}{singular}{slot_idx}", value)
    return row


@dataclass(frozen=True)
class LeaguepediaCargoClient:
    base_url: str = DEFAULT_CARGO_BASE_URL
    rate_limit_seconds: float = 2.0
    timeout: float = 15.0
    max_retries: int = 3
    max_retry_after_seconds: float = 30.0
    max_pages: int = 50
    sleeper: Callable[[float], None] = time.sleep

    def __post_init__(self) -> None:
        local = _is_loopback_url(self.base_url)
        if not local and self.rate_limit_seconds < 1.0:
            raise ValueError("Non-loopback Leaguepedia Cargo sync requires rate_limit_seconds >= 1.0.")
        if self.rate_limit_seconds < 0.0:
            raise ValueError("rate_limit_seconds must be non-negative.")
        if not 0 < self.timeout <= 120:
            raise ValueError("timeout must be in (0, 120].")
        if type(self.max_retries) is not int or not 0 <= self.max_retries <= 5:
            raise ValueError("max_retries must be an integer in [0, 5].")
        if type(self.max_pages) is not int or not 1 <= self.max_pages <= 500:
            raise ValueError("max_pages must be an integer in [1, 500].")

    def _request_page(self, *, offset: int, page_size: int, since_utc: str | None) -> list[dict[str, Any]]:
        league_list = ",".join(f"'{league}'" for league in LEAGUES)
        clauses = [f"League IN ({league_list})"]
        if since_utc:
            clauses.append(f"DateTime_UTC >= '{since_utc.replace('T', ' ').removesuffix('Z')}'")
        params: dict[str, str] = {
            "action": "cargoquery",
            "format": "json",
            "tables": "ScoreboardGames",
            "fields": _CARGO_FIELDS,
            "where": " AND ".join(clauses),
            "order_by": "DateTime_UTC ASC, GameId ASC",
            "limit": str(page_size),
            "offset": str(offset),
        }
        sep = "&" if "?" in self.base_url else "?"
        url = f"{self.base_url}{sep}{urlencode(params)}"
        for attempt in range(self.max_retries + 1):
            try:
                payload = _validated_fetch_json(url, timeout=self.timeout)
                rows = payload.get("cargoquery", [])
                if not isinstance(rows, list):
                    raise ValueError("Cargo response cargoquery field must be a list.")
                return rows
            except LeaguepediaRateLimitError as exc:
                if attempt >= self.max_retries:
                    raise
                delay = min(max(exc.retry_after, self.rate_limit_seconds), self.max_retry_after_seconds)
                self.sleeper(delay)
        raise LeaguepediaRateLimitError(self.rate_limit_seconds)

    def sync(
        self,
        *,
        since_utc: str | None = None,
        limit: int = 200,
        page_size: int = 100,
    ) -> dict[str, Any]:
        if not 1 <= limit <= 5000:
            raise ValueError("limit must be between 1 and 5000.")
        if not 1 <= page_size <= 500:
            raise ValueError("page_size must be between 1 and 500.")
        since_norm = utc(since_utc) if since_utc else None
        since_dt = datetime.fromisoformat(since_norm.replace("Z", "+00:00")) if since_norm else None

        admitted: list[dict[str, Any]] = []
        excluded: Counter[str] = Counter()
        seen_ids: set[str] = set()
        offset = 0
        pages_fetched = 0
        truncated_by_max_pages = False

        while len(admitted) < limit:
            if pages_fetched >= self.max_pages:
                truncated_by_max_pages = True
                break
            if pages_fetched > 0 and self.rate_limit_seconds > 0:
                self.sleeper(self.rate_limit_seconds)
            batch = self._request_page(offset=offset, page_size=min(page_size, limit), since_utc=since_norm)
            pages_fetched += 1
            if not batch:
                break
            for item in batch:
                raw = item.get("title", item) if isinstance(item, dict) else {}
                if not isinstance(raw, dict):
                    excluded["INCOMPLETE_OR_INVALID_MATCH"] += 1
                    continue
                row = normalize_cargo_row(raw)
                league = str(row.get("League") or "").strip().upper()
                reason = exclusion(league)
                if reason:
                    excluded[reason] += 1
                    continue
                stamp_raw = row.get("DateTime UTC") or row.get("DateTime_UTC")
                if since_dt is not None and stamp_raw:
                    try:
                        row_dt = datetime.fromisoformat(utc(str(stamp_raw)).replace("Z", "+00:00"))
                        if row_dt < since_dt:
                            excluded["BEFORE_SINCE_CURSOR"] += 1
                            continue
                    except ValueError:
                        excluded["INCOMPLETE_OR_INVALID_MATCH"] += 1
                        continue
                gid = str(row.get("GameId") or "").strip()
                if gid and gid in seen_ids:
                    excluded["DUPLICATE_MATCH"] += 1
                    continue
                if gid:
                    seen_ids.add(gid)
                row["League"] = league
                admitted.append({"title": row})
                if len(admitted) >= limit:
                    break
            if len(batch) < min(page_size, limit):
                break
            offset += len(batch)

        return {
            "license_tag": "CC_BY_SA_3_0",
            "source": "LEAGUEPEDIA_CARGO_API",
            "cohort_exclusion_policy": "TIER1_MAJOR_ONLY",
            "admitted_leagues": list(LEAGUES),
            "synced_at_utc": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            "since_utc": since_norm,
            "admitted_count": len(admitted),
            "excluded_counts": dict(sorted(excluded.items())),
            "pages_fetched": pages_fetched,
            "truncated_by_max_pages": truncated_by_max_pages,
            "cargoquery": admitted,
        }
