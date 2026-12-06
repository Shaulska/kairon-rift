"""Check LoL Series State IDs and ready GRID event file listings outside the starter.

Run with the project Python. Stdout contains aggregate counts only. A readable
ID establishes Series State access at probe time. File listing reads metadata
only. Custody and unopened history require separate evidence.
"""
from collections import Counter
from datetime import UTC, datetime, timedelta
from http.client import HTTPException
import json
import os
from urllib.error import HTTPError
from urllib.request import Request, build_opener

from rift_oracle.adapters.grid.series_state import (
    LOOPFEED_SERIES_ID, NoRedirects, OPEN_ACCESS_KEY_ENV, SERIES_ID, SERIES_STATE_URL,
)
import stage01_grid_extract as src

CENTRAL_URL = "https://api-op.grid.gg/central-data/graphql"
FILE_LIST_URL = "https://api.grid.gg/file-download/list/"
TARGET = 60
MAX_PAGES = 10
MAX_PROBES = 120
PAGE_SIZE = 50
MAX_BYTES = 65536


class ProbeError(Exception):
    """A reportable status without server content or credential material."""

    def __init__(self, code, http_status=None):
        super().__init__(code)
        self.http_status = http_status


def request_data(url, query, key):
    request = Request(url)
    if query is not None:
        request.data = json.dumps({"query": query}).encode()
        request.add_header("Content-Type", "application/json")
    request.add_unredirected_header("x-api-key", key)
    try:
        with build_opener(NoRedirects()).open(request, timeout=8) as response:
            status = response.status
            body = response.read(MAX_BYTES + 1)
    except HTTPError as exc:
        exc.close()
        raise ProbeError({401: "AUTH_REJECTED", 403: "ACCESS_DENIED", 429: "RATE_LIMITED"}.get(
            exc.code, "HTTP_UNAVAILABLE"), exc.code) from None
    except (OSError, HTTPException):
        raise ProbeError("TRANSPORT_UNAVAILABLE") from None
    if not body.strip():
        raise ProbeError("EMPTY_RESPONSE", status)
    if len(body) > MAX_BYTES:
        raise ProbeError("RESPONSE_TOO_LARGE", status)
    try:
        payload = json.loads(body)
    except (ValueError, UnicodeError, RecursionError):
        raise ProbeError("NON_JSON_RESPONSE", status) from None
    if not isinstance(payload, dict):
        raise ProbeError("INVALID_RESPONSE", status)
    if query is None:
        return status, payload
    if payload.get("errors"):
        raise ProbeError("GRAPHQL_UNAVAILABLE", status)
    if not isinstance(payload.get("data"), dict):
        raise ProbeError("GRAPHQL_DATA_UNAVAILABLE", status)
    return status, payload["data"]


def preflight(key, now):
    report = {"status": "AUTH_NOT_PROVISIONED", "requests": 0, "pages": 0,
              "outside_starter_seen": None, "state_probes": 0, "readable_outside_starter": None,
              "file_list_probes": 0, "file_list_denied": 0, "file_lists_readable": 0,
              "ready_grid_events": None, "state_and_ready_grid_events": None, "state_or_ready_grid_events": None,
              "http_statuses": {k: Counter() for k in ("loopfeed", "catalog", "state", "files")},
              "state_failures": Counter(), "file_list_failures": Counter(),
              "file_download_entitlement": "NOT_CHECKED", "archives_acquired": 0,
              "unopened_history": "NOT_VERIFIED"}
    key = (key or "").strip()
    if not key:
        return report
    if len(key) > 1024 or not all(33 <= ord(c) <= 126 for c in key):
        return report | {"status": "AUTH_INVALID"}

    def fetch(endpoint, url, query):
        report["requests"] += 1
        statuses = report["http_statuses"][endpoint]
        try:
            status, data = request_data(url, query, key)
        except ProbeError as err:
            if err.http_status is not None:
                statuses[str(err.http_status)] += 1
            raise
        statuses[str(status)] += 1
        return data

    def state_readable(sid, endpoint="state"):
        payload = fetch(endpoint, SERIES_STATE_URL, f'{{seriesState(id: "{sid}") {{id}}}}')
        if "seriesState" not in payload:
            raise ProbeError("GRAPHQL_DATA_UNAVAILABLE")
        state = payload["seriesState"]
        if state is None:
            return False
        if not isinstance(state, dict) or state.get("id") != sid:
            raise ProbeError("INVALID_RESPONSE")
        return True

    try:
        if not state_readable(LOOPFEED_SERIES_ID, "loopfeed"):
            return report | {"status": "LOOPFEED_UNAVAILABLE"}
        starter = set(src.schedule()) | {LOOPFEED_SERIES_ID}
        seen = set()
        cursors = set()
        cursor = None
        start = now - timedelta(days=90)
        for _ in range(MAX_PAGES):
            # GRID documents titleId, startTimeScheduled, first and after on allSeries.
            # The League of Legends title ID equals its Loopfeed series ID.
            query = f'''{{allSeries(first: {PAGE_SIZE}, after: {json.dumps(cursor)}, filter: {{
                titleId: "{LOOPFEED_SERIES_ID}", startTimeScheduled: {{
                    gte: "{start.isoformat()}", lte: "{now.isoformat()}" }}
                }}, orderBy: StartTimeScheduled) {{
                edges {{node {{id title {{id}} startTimeScheduled}}}} pageInfo {{hasNextPage endCursor}}
            }} }}'''
            page = fetch("catalog", CENTRAL_URL, query)["allSeries"]
            edges = page["edges"]
            info = page["pageInfo"]
            if not isinstance(edges, list) or len(edges) > PAGE_SIZE or type(info["hasNextPage"]) is not bool:
                raise ProbeError("INVALID_RESPONSE")
            candidates = []
            for edge in edges:
                node = edge["node"]
                sid = node["id"]
                scheduled = datetime.fromisoformat(node["startTimeScheduled"])
                if (not SERIES_ID.fullmatch(sid) or node["title"]["id"] != LOOPFEED_SERIES_ID
                        or not start <= scheduled <= now):
                    raise ProbeError("INVALID_RESPONSE")
                if sid not in starter and sid not in seen:
                    candidates.append(sid)
                    seen.add(sid)
            report["pages"] += 1
            report["outside_starter_seen"] = len(seen)
            if report["readable_outside_starter"] is None:
                report["readable_outside_starter"] = 0
                report["state_and_ready_grid_events"] = 0
                report["state_or_ready_grid_events"] = 0
            for sid in candidates:
                report["state_probes"] += 1
                readable = False
                try:
                    readable = state_readable(sid)
                    report["readable_outside_starter"] += readable
                except ProbeError as err:
                    report["state_failures"][str(err)] += 1
                    if str(err) in ("AUTH_REJECTED", "RATE_LIMITED", "TRANSPORT_UNAVAILABLE"):
                        raise
                # GRID's hackathon File Download API documents GET /file-download/list/{seriesId}.
                # Never follow a fullURL, even when the provider marks a file ready.
                report["file_list_probes"] += 1
                ready = False
                try:
                    files = fetch("files", FILE_LIST_URL + sid, None).get("files")
                    if not isinstance(files, list) or not all(isinstance(f, dict) for f in files):
                        raise ProbeError("INVALID_RESPONSE")
                except ProbeError as err:
                    report["file_list_failures"][str(err)] += 1
                    if str(err) in ("RATE_LIMITED", "TRANSPORT_UNAVAILABLE"):
                        raise
                    if str(err) in ("ACCESS_DENIED", "AUTH_REJECTED"):
                        report["file_list_denied"] += 1
                        if not report["file_lists_readable"]:
                            report["file_download_entitlement"] = "LIST_ACCESS_DENIED"
                else:
                    ready = any(f.get("id") in ("events-grid", "events-grid-compressed")
                                and f.get("status") == "ready" for f in files)
                    report["file_lists_readable"] += 1
                    report["ready_grid_events"] = (report["ready_grid_events"] or 0) + ready
                    report["state_and_ready_grid_events"] += readable and ready
                    report["file_download_entitlement"] = "LISTING_METADATA_ONLY"
                report["state_or_ready_grid_events"] += readable or ready
                if report["state_and_ready_grid_events"] == TARGET:
                    return report | {"status": "TARGET_REACHED"}
                if report["state_or_ready_grid_events"] == TARGET:
                    return report | {"status": "STATE_OR_FILE_TARGET_REACHED"}
                if report["state_probes"] >= MAX_PROBES:
                    return report | {"status": "PROBE_LIMIT"}
            if not info["hasNextPage"]:
                return report | {"status": "WINDOW_EXHAUSTED"}
            cursor = info["endCursor"]
            if not isinstance(cursor, str) or not cursor or len(cursor) > 1024 or cursor in cursors:
                raise ProbeError("INVALID_RESPONSE")
            cursors.add(cursor)
        return report | {"status": "PAGE_LIMIT"}
    except ProbeError as err:
        return report | {"status": str(err)}
    except (OSError, KeyError, ValueError, TypeError, AttributeError, RecursionError):
        return report | {"status": "INVALID_RESPONSE_OR_LOCAL_CATALOG"}


LOOPFEED_SCHEMA_QUERY = (
    '{seriesState(id: "' + LOOPFEED_SERIES_ID + '") {'
    'id games {id sequenceNumber finished '
    'draftActions {sequenceNumber type drafter {id} draftable {id}} '
    'teams {id won side players {id character {id}}}}}}'
)


def diagnose_key(key, starter_series_id=None):
    """Run at most 2 read-only requests: 1 pinned starter file-list + Loopfeed Series State schema probe."""
    report = {
        "mode": "DIAGNOSE_KEY",
        "status": "AUTH_NOT_PROVISIONED",
        "requests": 0,
        "starter_series_checked": False,
        "starter_file_list_status": None,
        "starter_file_list_http_status": None,
        "starter_ready_grid_events": None,
        "loopfeed_schema_status": None,
        "loopfeed_schema_http_status": None,
        "loopfeed_schema_fields": {
            "games_present": False,
            "draft_actions_present": False,
            "teams_won_side_present": False,
            "players_character_present": False,
            "game_count": 0,
        },
        "fresh_series_touched": 0,
        "archives_acquired": 0,
    }
    key = (key or "").strip()
    if not key:
        return report
    if len(key) > 1024 or not all(33 <= ord(c) <= 126 for c in key):
        return report | {"status": "AUTH_INVALID"}

    starter = sorted(src.schedule())
    if not starter:
        return report | {"status": "LOCAL_STARTER_CATALOG_EMPTY"}
    if starter_series_id is None:
        sid = starter[0]
    elif starter_series_id in set(starter):
        sid = starter_series_id
    else:
        return report | {"status": "STARTER_SERIES_REQUIRED"}

    # Request 1: metadata-only File Download listing on one pinned starter series. Never follow fullURL.
    report["starter_series_checked"] = True
    report["requests"] += 1
    try:
        status, payload = request_data(FILE_LIST_URL + sid, None, key)
        report["starter_file_list_http_status"] = status
        files = payload.get("files")
        if not isinstance(files, list) or not all(isinstance(f, dict) for f in files):
            raise ProbeError("INVALID_RESPONSE", status)
        report["starter_file_list_status"] = "LISTING_METADATA_ONLY"
        report["starter_ready_grid_events"] = any(
            f.get("id") in ("events-grid", "events-grid-compressed") and f.get("status") == "ready"
            for f in files
        )
    except ProbeError as err:
        report["starter_file_list_http_status"] = err.http_status
        report["starter_file_list_status"] = str(err)

    # Request 2: Series State GraphQL schema probe on public Loopfeed series 3 only.
    report["requests"] += 1
    try:
        status, data = request_data(SERIES_STATE_URL, LOOPFEED_SCHEMA_QUERY, key)
        report["loopfeed_schema_http_status"] = status
        state = data.get("seriesState")
        if not isinstance(state, dict) or state.get("id") != LOOPFEED_SERIES_ID:
            raise ProbeError("INVALID_RESPONSE", status)
        games = state.get("games")
        if isinstance(games, list):
            report["loopfeed_schema_fields"]["games_present"] = True
            report["loopfeed_schema_fields"]["game_count"] = len(games)
            report["loopfeed_schema_fields"]["draft_actions_present"] = any(
                isinstance(g, dict) and isinstance(g.get("draftActions"), list) for g in games
            )
            report["loopfeed_schema_fields"]["teams_won_side_present"] = any(
                isinstance(g, dict) and isinstance(g.get("teams"), list)
                and any(isinstance(t, dict) and "won" in t and "side" in t for t in g["teams"])
                for g in games
            )
            report["loopfeed_schema_fields"]["players_character_present"] = any(
                isinstance(g, dict) and isinstance(g.get("teams"), list)
                and any(
                    isinstance(t, dict) and isinstance(t.get("players"), list)
                    and any(isinstance(p, dict) and "character" in p for p in t["players"])
                    for t in g["teams"]
                )
                for g in games
            )
        report["loopfeed_schema_status"] = "SCHEMA_OK"
    except ProbeError as err:
        report["loopfeed_schema_http_status"] = err.http_status
        report["loopfeed_schema_status"] = str(err)

    report["status"] = "COMPLETED"
    return report


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--diagnose-key",
        action="store_true",
        help="Run a 2-request read-only check on one pinned starter series file-list and public Loopfeed schema.",
    )
    parser.add_argument(
        "--starter-series-id",
        default=None,
        help="Optional already-pinned starter series ID for --diagnose-key (rejected if outside pinned starter).",
    )
    args = parser.parse_args()
    key = os.environ.get(OPEN_ACCESS_KEY_ENV)
    if args.diagnose_key:
        print(json.dumps(diagnose_key(key, starter_series_id=args.starter_series_id), sort_keys=True))
    else:
        print(json.dumps(preflight(key, datetime.now(UTC)), sort_keys=True))


if __name__ == "__main__":
    main()
