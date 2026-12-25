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
_LEAGUE_ALIASES = {
    "lck": "LCK",
    "lol champions korea": "LCK",
    "league of legends champions korea": "LCK",
    "lpl": "LPL",
    "tencent lol pro league": "LPL",
    "league of legends pro league": "LPL",
    "lec": "LEC",
    "lol emea championship": "LEC",
    "league of legends emea championship": "LEC",
    "lcp": "LCP",
    "league of legends championship pacific": "LCP",
    "lcs": "LCS",
    "north america league championship series": "LCS",
    "league championship series": "LCS",
    "league of legends championship series": "LCS",
}
_CARGO_TABLES = "ScoreboardGames=SG,PicksAndBansS7=PB,Tournaments=T"
_CARGO_JOIN_ON = "SG.GameId=PB.GameId,SG.OverviewPage=T.OverviewPage"
_TIER1_LEAGUES = (
    "LoL Champions Korea",
    "Tencent LoL Pro League",
    "LoL EMEA Championship",
    "League of Legends Championship Pacific",
    "North America League Championship Series",
    "League of Legends Championship Series",
)
_CARGO_FIELDS = (
    "SG.GameId=GameId,SG.OverviewPage=OverviewPage,SG.Team1=ScoreTeam1,SG.Team2=ScoreTeam2,"
    "SG.Patch=Patch,SG.DateTime_UTC=DateTime UTC,SG.Gamelength_Number=GameLengthMinutes,"
    "PB.Team1=DraftTeam1,PB.Team2=DraftTeam2,PB.Winner=DraftWinner,PB.SwitchedSides=SwitchedSides,"
    "T.League=League,"
    + ",".join(
        f"PB.Team{side}{kind}{slot}=Team{side}{kind}{slot}"
        for side in (1, 2)
        for kind in ("Pick", "Ban", "Role")
        for slot in range(1, 6)
    )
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

    if row.get("League"):
        raw_league = str(row["League"]).strip()
        row["League"] = _LEAGUE_ALIASES.get(raw_league.casefold(), raw_league.upper())

    if row.get("_kairon_normalized_sides") is True:
        return row

    if row.get("DraftTeam1") and row.get("DraftTeam2"):
        switched = str(row.get("SwitchedSides", "false")).strip().casefold() in {"1", "true", "yes"}
        team1_side = "RED" if switched else "BLUE"
        team1, team2 = str(row["DraftTeam1"]).strip(), str(row["DraftTeam2"]).strip()
        if not team1 or not team2 or team1.casefold() == team2.casefold():
            raise ValueError("Cargo returned invalid draft team identities.")
        scoreboard_names = (str(row.get("ScoreTeam1") or "").strip(), str(row.get("ScoreTeam2") or "").strip())
        if all(scoreboard_names) and {name.casefold() for name in scoreboard_names} != {team1.casefold(), team2.casefold()}:
            raise ValueError("Scoreboard and draft team identities disagree.")
        expected_blue, expected_red = (team2, team1) if switched else (team1, team2)
        already_oriented = (
            str(row.get("FirstPickSide") or "").upper() == team1_side
            and str(row.get("Team1") or "").strip().casefold() == expected_blue.casefold()
            and str(row.get("Team2") or "").strip().casefold() == expected_red.casefold()
        )
        row["Team1"], row["Team2"] = expected_blue, expected_red
        row["FirstPickSide"] = team1_side
        winner_raw = str(row.get("DraftWinner", "")).strip()
        if winner_raw in {"1", "2"}:
            winner_index = int(winner_raw)
        elif winner_raw.casefold() in {"team1", team1.casefold()}:
            winner_index = 1
        elif winner_raw.casefold() in {"team2", team2.casefold()}:
            winner_index = 2
        else:
            raise ValueError("Cargo returned an invalid draft winner.")
        if winner_index not in (1, 2):
            raise ValueError("Cargo returned an invalid draft winner.")
        winner_side = team1_side if winner_index == 1 else ("BLUE" if team1_side == "RED" else "RED")
        row["Winner"] = "1" if winner_side == "BLUE" else "2"
        if switched and not already_oriented:
            for kind in ("Pick", "Ban", "Role"):
                for slot in range(1, 6):
                    left, right = f"Team1{kind}{slot}", f"Team2{kind}{slot}"
                    row[left], row[right] = row.get(right), row.get(left)
        row["_kairon_normalized_sides"] = True

    for side_idx in (1, 2):
        for plural, singular in (("Picks", "Pick"), ("Bans", "Ban"), ("Roles", "Role")):
            key = f"Team{side_idx}{plural}"
            if key in row and isinstance(row[key], str):
                items = [part.strip() for part in row[key].split(",") if part.strip()]
                for slot_idx, value in enumerate(items[:5], start=1):
                    row.setdefault(f"Team{side_idx}{singular}{slot_idx}", value)
        for slot_idx in range(1, 6):
            role_key = f"Team{side_idx}Role{slot_idx}"
            if role_key in row and row[role_key] is not None:
                role = str(row[role_key]).strip().upper()
                row[role_key] = {
                    "TOP": "TOP", "JUNGLE": "JUNGLE", "MID": "MIDDLE", "MIDDLE": "MIDDLE",
                    "BOT": "BOTTOM", "BOTTOM": "BOTTOM", "SUP": "SUPPORT", "SUPPORT": "SUPPORT",
                }.get(role, role)
    return row


@dataclass(frozen=True)
class LeaguepediaCargoClient:
    base_url: str = DEFAULT_CARGO_BASE_URL
    rate_limit_seconds: float = 2.0
    timeout: float = 15.0
    max_retries: int = 5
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
        league_list = ",".join(f"'{league}'" for league in _TIER1_LEAGUES)
        clauses = [f"T.League IN ({league_list})"]
        if since_utc:
            clauses.append(f"SG.DateTime_UTC >= '{since_utc.replace('T', ' ').removesuffix('Z')}'")
        params: dict[str, str] = {
            "action": "cargoquery",
            "format": "json",
            "tables": _CARGO_TABLES,
            "join_on": _CARGO_JOIN_ON,
            "fields": _CARGO_FIELDS,
            "where": " AND ".join(clauses),
            "order_by": "SG.DateTime_UTC ASC, SG.GameId ASC",
            "limit": str(page_size),
            "offset": str(offset),
        }
        sep = "&" if "?" in self.base_url else "?"
        url = f"{self.base_url}{sep}{urlencode(params)}"
        for attempt in range(self.max_retries + 1):
            try:
                payload = _validated_fetch_json(url, timeout=self.timeout)
                error = payload.get("error")
                if error:
                    code = str(error.get("code") or "") if isinstance(error, dict) else ""
                    if code.casefold() in {"ratelimited", "ratelimit"}:
                        retry_after = error.get("retry_after") if isinstance(error, dict) else None
                        if retry_after is None and isinstance(error, dict):
                            retry_after = error.get("retry-after")
                        try:
                            delay = float(retry_after)
                        except (TypeError, ValueError):
                            delay = self.rate_limit_seconds or 2.0
                        if not 0 <= delay <= self.max_retry_after_seconds:
                            delay = self.rate_limit_seconds or 2.0
                        raise LeaguepediaRateLimitError(delay)
                    raise RuntimeError(f"Leaguepedia Cargo API error ({code or 'unspecified'}).")
                rows = payload.get("cargoquery")
                if not isinstance(rows, list):
                    raise RuntimeError("Leaguepedia Cargo API response did not contain a cargoquery list.")
                return rows
            except LeaguepediaRateLimitError as exc:
                if attempt >= self.max_retries:
                    raise
                delay = min(max(exc.retry_after, self.rate_limit_seconds) * (2**attempt), self.max_retry_after_seconds)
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
                try:
                    row = normalize_cargo_row(raw)
                except ValueError:
                    excluded["INCOMPLETE_OR_INVALID_MATCH"] += 1
                    continue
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
