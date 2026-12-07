"""Poll one permitted GRID Series State snapshot and keep its projection in memory."""
from __future__ import annotations

from asyncio import sleep, to_thread
from collections.abc import Callable
from datetime import datetime, timezone
from functools import partial
from http.client import HTTPException
import json
import re
from time import monotonic
from urllib.error import HTTPError
from urllib.request import build_opener, HTTPRedirectHandler, Request

from ...http_models import DelayedSeriesFailure, DelayedSeriesSnapshot, DelayedSeriesView


SERIES_STATE_URL = "https://api-op.grid.gg/live-data-feed/series-state/graphql"
OPEN_ACCESS_KEY_ENV = "RIFT_GRID_OPEN_ACCESS_KEY"
LOOPFEED_SERIES_ID = "3"
POLL_SECONDS = 15
RATE_LIMIT_BACKOFF_SECONDS = 60
FRESH_FOR_SECONDS = 30
MAX_RESPONSE_BYTES = 1_048_576
SERIES_ID = re.compile(r"[0-9]{1,18}")


class SeriesStateError(Exception):
    def __init__(self, reason: DelayedSeriesFailure):
        super().__init__(reason)
        self.reason = reason


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def parse_snapshot(body: bytes, series_id: str) -> DelayedSeriesSnapshot:
    try:
        payload = json.loads(body)
        if payload.get("errors"):
            raise SeriesStateError("STATE_UNAVAILABLE")
        state = payload["data"]["seriesState"]
        if state is None:
            raise SeriesStateError("STATE_UNAVAILABLE")
        if state["id"] != series_id or not isinstance(state["games"], list) or not isinstance(state["teams"], list):
            raise SeriesStateError("INVALID_RESPONSE")
        if len(state["teams"]) > 16:
            raise SeriesStateError("INVALID_RESPONSE")
        game_ids = [game["id"] for game in state["games"]]
        if len(game_ids) > 32 or not all(isinstance(game_id, str) and game_id for game_id in game_ids):
            raise SeriesStateError("INVALID_RESPONSE")
        if len(set(game_ids)) != len(game_ids):
            raise SeriesStateError("INVALID_RESPONSE")
        teams = [
            {"team_id": team["id"], "name": team.get("name"), "score": team.get("score"), "kills": team.get("kills")}
            for team in state["teams"]
        ]
        snapshot = DelayedSeriesSnapshot.model_validate({
            "started": state["started"], "finished": state["finished"],
            "games_observed": len(state["games"]), "teams": teams,
        })
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise SeriesStateError("INVALID_RESPONSE") from None
    if len({team.team_id for team in snapshot.teams}) != len(snapshot.teams):
        raise SeriesStateError("INVALID_RESPONSE")
    return snapshot.model_copy(update={"teams": sorted(snapshot.teams, key=lambda team: team.team_id)})


def fetch_snapshot(series_id: str, api_key: str) -> DelayedSeriesSnapshot:
    if not isinstance(series_id, str) or not SERIES_ID.fullmatch(series_id):
        raise ValueError("A numeric GRID series ID is required.")
    query = f'''query {{
      seriesState(id: "{series_id}") {{
        id started finished teams {{ id name score kills }} games {{ id }}
      }}
    }}'''
    request = Request(SERIES_STATE_URL, data=json.dumps({"query": query}).encode(),
                      headers={"Content-Type": "application/json", "x-api-key": api_key}, method="POST")
    try:
        with build_opener(NoRedirects()).open(request, timeout=8) as response:
            body = response.read(MAX_RESPONSE_BYTES + 1)
    except HTTPError as exc:
        if exc.code in (401, 403):
            raise SeriesStateError("ACCESS_DENIED") from None
        if exc.code == 429:
            raise SeriesStateError("RATE_LIMITED") from None
        raise SeriesStateError("TRANSPORT_UNAVAILABLE") from None
    except (OSError, HTTPException):
        raise SeriesStateError("TRANSPORT_UNAVAILABLE") from None
    if len(body) > MAX_RESPONSE_BYTES:
        raise SeriesStateError("INVALID_RESPONSE")
    return parse_snapshot(body, series_id)


class SeriesStateObserver:
    def __init__(self, series_id: str | None = None, fetch: Callable[[], DelayedSeriesSnapshot] | None = None):
        if series_id is not None and not SERIES_ID.fullmatch(series_id):
            raise ValueError("A numeric GRID series ID is required.")
        self.series_id = series_id
        self._fetch = fetch if series_id is not None else None
        self._snapshot: DelayedSeriesSnapshot | None = None
        self._revision = 0
        self._last_success: float | None = None
        self._last_success_at: str | None = None
        self._failure: DelayedSeriesFailure | None = None

    @classmethod
    def open_access(cls, series_id: str, api_key: str | None) -> SeriesStateObserver:
        key = (api_key or "").strip()
        if key and (len(key) > 1024 or not all(33 <= ord(character) <= 126 for character in key)):
            raise ValueError("The server's GRID Open Access key has invalid characters or length.")
        fetch = partial(fetch_snapshot, series_id, key) if key else None
        return cls(series_id, fetch)

    @property
    def configured(self) -> bool:
        return self._fetch is not None

    async def poll(self) -> None:
        if self._fetch is None:
            return
        while True:
            try:
                snapshot = await to_thread(self._fetch)
            except SeriesStateError as exc:
                self._failure = exc.reason
                if exc.reason == "ACCESS_DENIED":
                    self._snapshot = None
                    self._last_success = None
                    self._last_success_at = None
                    return
            else:
                if snapshot != self._snapshot:
                    self._snapshot = snapshot
                    self._revision += 1
                self._last_success = monotonic()
                self._last_success_at = datetime.now(timezone.utc).isoformat()
                self._failure = None
            await sleep(RATE_LIMIT_BACKOFF_SECONDS if self._failure == "RATE_LIMITED" else POLL_SECONDS)

    def view(self) -> DelayedSeriesView:
        mode = None
        if self.series_id is not None:
            mode = "LOOPFEED" if self.series_id == LOOPFEED_SERIES_ID else "DELAYED_ANALYSIS"
        age = None if self._last_success is None else int(monotonic() - self._last_success)
        if self.series_id is None:
            status = "disabled"
        elif not self.configured:
            status = "key_missing"
        elif self._snapshot is None:
            status = "waiting" if self._failure is None else "unavailable"
        else:
            status = "stale" if self._failure is not None or (age is not None and age >= FRESH_FOR_SECONDS) else "ready"
        return DelayedSeriesView(
            schema_version="1.0", mode=mode, status=status, series_id=self.series_id,
            declared_source_delay_seconds=300 if mode == "DELAYED_ANALYSIS" else None,
            revision=self._revision, last_successful_fetch_at=self._last_success_at,
            last_successful_fetch_age_seconds=age, failure=self._failure, snapshot=self._snapshot,
        )
