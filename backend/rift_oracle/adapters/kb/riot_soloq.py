"""Operator-only Riot transport and independent offline player-game admission."""
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime
from http.client import HTTPConnection, HTTPSConnection
from ipaddress import ip_address
import json
import os
from pathlib import Path
import re
import socket
import time
from typing import NamedTuple
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPHandler, HTTPSHandler, ProxyHandler, Request, build_opener

from ...llm_rephraser import _NoRedirects
from ...patch_regimes import normalize_source_patch
from .models import INVALID, INVALID_INPUT, ROLES, exclusion

_POOL = ThreadPoolExecutor(max_workers=3)
_CAP = 256 * 1024
_ROUTES = ("americas", "asia", "europe", "sea")


class RiotRateLimitError(RuntimeError):
    def __init__(self, retry_after):
        self.retry_after = retry_after
        super().__init__("Riot rate limit reached.")


def _fetch(request, deadline):
    origin = urlsplit(request.full_url)
    port = origin.port or (443 if origin.scheme == "https" else 80)
    local = origin.hostname in ("localhost", "127.0.0.1", "::1")
    addresses = socket.getaddrinfo(origin.hostname, port, type=socket.SOCK_STREAM)
    for *_, addr in addresses:
        ip = ip_address(addr[0])
        if not (ip.is_loopback if local else ip.is_global and not ip.is_multicast and not ip.is_reserved):
            raise ValueError

    def connection(host, **kwargs):
        cls = HTTPSConnection if origin.scheme == "https" else HTTPConnection
        conn = cls(host, **kwargs)
        # Retain the original TLS hostname while pinning the validated address.
        conn._create_connection = lambda _, *a, **kw: socket.create_connection((addresses[0][4][0], port), *a, **kw)
        return conn

    class Pinned(HTTPHandler, HTTPSHandler):
        def http_open(self, req):
            return self.do_open(connection, req)

        https_open = http_open

    opener = build_opener(ProxyHandler({}), Pinned(), _NoRedirects())
    try:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError
        with opener.open(request, timeout=remaining) as response:
            if response.status != 200 or int(response.headers.get("Content-Length", 0)) > _CAP:
                raise ValueError
            raw = bytearray()
            while time.monotonic() < deadline:
                chunk = response.read1(min(8192, _CAP + 1 - len(raw)))
                if not chunk:
                    return json.loads(raw.decode())
                raw.extend(chunk)
                if len(raw) > _CAP:
                    raise ValueError
            raise TimeoutError
    except HTTPError as exc:
        with exc:
            if exc.code != 429:
                raise ValueError
            delay = exc.headers.get("Retry-After", "1")
            if not re.fullmatch("[0-9]{1,9}", delay):
                raise ValueError
            raise RiotRateLimitError(int(delay)) from None


def _segment(value):
    if not value or value in (".", "..") or not value.isprintable() or "/" in value or "\\" in value:
        raise ValueError("Invalid Riot identifier.")
    return quote(value, safe="")


@dataclass(frozen=True)
class RiotMatchV5Client:
    api_key: str = field(default_factory=lambda: os.getenv("RIFT_RIOT_API_KEY", ""), repr=False)
    regional_routing: str = "asia"
    base_url: str | None = None  # Loopback fixture only. Never send credentials to arbitrary hosts.
    timeout: float = 10
    max_retries: int = 2
    sleeper: Callable[[float], None] = time.sleep

    def __post_init__(self):
        if not isinstance(self.api_key, str) or not self.api_key.strip() or not self.api_key.isascii() or not self.api_key.isprintable():
            raise ValueError("Invalid or absent Riot credential.")
        if (self.regional_routing not in _ROUTES or not 0 < self.timeout <= 60
                or type(self.max_retries) is not int or not 0 <= self.max_retries <= 5):
            raise ValueError("Invalid Riot client settings.")
        if self.base_url is not None and not re.fullmatch(
                r"https?://(?:127\.0\.0\.1|localhost|\[::1\])(?::[1-9][0-9]{0,4})?", self.base_url):
            raise ValueError("Only loopback fixtures may override routing.")

    def _get(self, path, routing):
        if routing not in _ROUTES:
            raise ValueError("Invalid Riot route.")
        return _request(self, path, routing, time.monotonic() + self.timeout)

    def resolve_account_puuid(self, game_name, tag_line, regional_routing=None):
        data = self._get(f"/riot/account/v1/accounts/by-riot-id/{_segment(game_name)}/{_segment(tag_line)}",
                         regional_routing or self.regional_routing)
        if not isinstance(data, dict) or not isinstance(data.get("puuid"), str) or not data["puuid"]:
            raise ValueError("Invalid Riot account response.")
        return data["puuid"]

    def list_match_ids(self, puuid, queue=420, count=20):
        if queue != 420 or type(count) is not int or not 1 <= count <= 100:
            raise ValueError("Invalid SoloQ query.")
        data = self._get(f"/lol/match/v5/matches/by-puuid/{_segment(puuid)}/ids?queue=420&count={count}",
                         self.regional_routing)
        if not isinstance(data, list) or not all(isinstance(item, str) and item for item in data):
            raise ValueError("Invalid Riot match list.")
        return data

    def fetch_match(self, match_id):
        data = self._get("/lol/match/v5/matches/" + _segment(match_id), self.regional_routing)
        if not isinstance(data, dict) or not isinstance(data.get("info"), dict):
            raise ValueError("Invalid Riot match response.")
        return data


def _request(client: RiotMatchV5Client, path, routing, deadline):
    """Send a bounded GET after the endpoint owner validates its routing allowlist."""
    url = (client.base_url or f"https://{routing}.api.riotgames.com") + path
    for attempt in range(client.max_retries + 1):
        request = Request(url, headers={"X-Riot-Token": client.api_key})
        future = _POOL.submit(_fetch, request, deadline)
        try:
            return future.result(timeout=max(0, deadline-time.monotonic()))
        except RiotRateLimitError as exc:
            delay = exc.retry_after
        except Exception:
            raise RuntimeError("Riot request failed.") from None
        finally:
            future.cancel()
        if attempt == client.max_retries or delay > 5 or time.monotonic() + delay >= deadline:
            raise RiotRateLimitError(delay)
        client.sleeper(delay)


def patch_version(raw):
    if not re.fullmatch(r"[0-9]+\.[0-9]+(?:\.[0-9]{1,10}){0,2}", raw):
        raise ValueError
    return normalize_source_patch(".".join(raw.split(".")[:2]))


def instant(value):
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError
    return stamp.astimezone(UTC).isoformat().replace("+00:00", "Z")


def game_time(milliseconds):
    if type(milliseconds) is not int or milliseconds <= 0:
        raise ValueError
    return datetime.fromtimestamp(milliseconds / 1000, UTC).isoformat().replace("+00:00", "Z")


def role(value):
    result = {"UTILITY":"SUPPORT", "MID":"MIDDLE", "BOT":"BOTTOM"}.get(value, value)
    if result not in ROLES:
        raise ValueError
    return result


def _text(value):
    if not isinstance(value, str) or not value.strip() or not value.isprintable() or len(value) > 240:
        raise ValueError
    return value.strip()


def _ids(values):
    if any(type(n) is not int or n < 0 for n in values):
        raise ValueError
    return json.dumps(sorted(n for n in values if n))


def _bundle(path, key):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if isinstance(data, dict):
        data = data[key]
    if not isinstance(data, list):
        raise ValueError("Expected a JSON array.")
    return data


class _Account(NamedTuple):
    pro_player_id: str
    player_name: str
    team_id: str
    league: str
    role: str
    provider_puuid: str
    region: str
    link_status: str
    verified_at_utc: str | None
    verification_source: str


@dataclass(frozen=True)
class RiotSoloqAdapter:
    roster: Path
    matches: Path

    def records(self, catalog):
        accounts, games, rejected = {}, {}, []
        candidates = []
        for a in _bundle(self.roster, "accounts"):
            try:
                league = _text(a["league"])
                if reason := exclusion(league):
                    rejected.append(reason)
                    continue
                pid, uid = _text(a["pro_player_id"]), _text(a["provider_puuid"])
                candidates.append((a, league, pid, uid))
            except INVALID_INPUT:
                rejected.append(INVALID)

        # Only in-scope identities can conflict with a Tier-1 link.
        ids = Counter(pid for _, _, pid, _ in candidates)
        puuids = Counter(uid for _, _, _, uid in candidates)
        long_ids = [key for key in puuids if len(key) >= 8]
        for a, league, pid, uid in candidates:
            try:
                status = a["link_status"]
                verified = instant(a["verified_at_utc"]) if a.get("verified_at_utc") is not None else None
                public = (pid, _text(a["player_name"]), _text(a["team_id"]), _text(a["verification_source"]))
                if (ids[pid] != 1 or puuids[uid] != 1
                        or any(uid in value or value in puuids for value in public)
                        or any(key in value for key in long_ids for value in public)
                        or status not in ("VERIFIED_PRO_ACCOUNT", "UNVERIFIED_ALIAS", "RETIRED")
                        or status == "VERIFIED_PRO_ACCOUNT" and not verified):
                    raise ValueError
                accounts[uid] = _Account(*public[:3], league, role(a["role"]), uid, _text(a["region"]),
                                         status, verified, public[3])
            except INVALID_INPUT:
                rejected.append(INVALID)

        for match in _bundle(self.matches, "matches"):
            try:
                info = match["info"]
                if type(info["queueId"]) is not int or info["queueId"] != 420:
                    rejected.append("NON_SOLOQ_QUEUE")
                    continue
                declared = [source["league"] for source in (match, info) if "league" in source]
                reason = next(filter(None, (exclusion(_text(label)) for label in declared)), None)
                if reason:
                    rejected.append(reason)
                    continue
                mid = _text(match["metadata"]["matchId"])
                patch = patch_version(info["gameVersion"])
                played = game_time(info.get("gameStartTimestamp") or info.get("gameCreation"))
                players = info["participants"]
                if not isinstance(players, list) or not players:
                    raise ValueError
            except INVALID_INPUT + (OSError,):
                rejected.append(INVALID)
                continue
            for p in players:
                try:
                    account = accounts.get(p["puuid"])
                    if account is None:
                        rejected.append("UNTRACKED_SOLOQ_ACCOUNT")
                        continue
                    if "league" in p and (reason := exclusion(_text(p["league"]))):
                        rejected.append(reason)
                        continue
                    if any(label != account.league for label in declared) or p.get("league", account.league) != account.league:
                        raise ValueError
                    cid = catalog.resolve(patch, p.get("championId") or p.get("championName"))
                    if type(p["win"]) is not bool:
                        raise ValueError
                    position = role(p.get("teamPosition") or p.get("individualPosition"))
                    items = _ids([p.get(f"item{i}", 0) for i in range(7)])
                    runes = _ids([s["perk"] for style in p.get("perks", {}).get("styles", []) for s in style["selections"]])
                    key = mid, account.pro_player_id
                    row = patch, account.league, played, cid, position, int(p["win"]), items, runes
                except INVALID_INPUT:
                    rejected.append(INVALID)
                    continue
                if games.setdefault(key, row) != row:
                    raise ValueError("Conflicting SoloQ player-game identity.")
        return sorted(accounts.values()), sorted(games.items()), sorted(rejected)
