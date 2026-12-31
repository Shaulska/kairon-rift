"""Convert local Leaguepedia Cargo rows into the shared scouting-store input shape."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
import hashlib
import json
import re
from typing import Any

from ...champion_names import champion_key
from ...patch_regimes import normalize_source_patch
from .ddragon_structural import Catalog
from .leaguepedia_sync import normalize_cargo_row
from .models import ROLES, exclusion, utc

_PICK_TURNS = frozenset({7, 8, 9, 10, 11, 12, 17, 18, 19, 20})
_PRIORITY = "12121212211221212112"
_GAME_ID_SUFFIX = re.compile(r"^(?P<series>.+)_(?P<game>[1-9][0-9]?)$")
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


def _team_identity(name: str) -> tuple[str, str]:
    display = " ".join(name.split())
    if not display or len(display) > 160 or not display.isprintable():
        raise ValueError("Leaguepedia team name is empty or invalid.")
    raw_slug = re.sub(r"[^a-z0-9]+", "-", display.casefold()).strip("-")
    if not raw_slug:
        raw_slug = f"international-{hashlib.sha256(display.casefold().encode('utf-8')).hexdigest()[:12]}"
    elif len(raw_slug) > 48:
        suffix = hashlib.sha256(display.casefold().encode("utf-8")).hexdigest()[:12]
        raw_slug = f"{raw_slug[:35].rstrip('-')}-{suffix}"
    slug = raw_slug
    return f"team-{slug}", display


def _game_end(row: dict[str, Any]) -> str:
    started = datetime.fromisoformat(utc(str(row.get("DateTime UTC") or row.get("DateTime_UTC") or ""))).astimezone(UTC)
    seconds = row.get("GameLengthSeconds")
    in_seconds = seconds not in ("", None)
    raw = str(seconds if in_seconds else row.get("GameLengthMinutes", "")).strip()
    if ":" in raw:
        match = re.fullmatch(r"([0-9]+):([0-5][0-9])", raw)
        if not match:
            raise ValueError("Invalid Leaguepedia MM:SS duration.")
        duration = int(match[1]) * 60 + int(match[2])
    else:
        duration = int(raw) if in_seconds else float(raw) * 60
    if not 0 < duration <= 7200:
        raise ValueError("Leaguepedia game length is missing or out of range.")
    return utc((started + timedelta(seconds=duration)).isoformat())


def _draft_actions(row: dict[str, Any], team_ids: dict[str, str]) -> list[dict[str, Any]]:
    first_side = str(row.get("FirstPickSide") or "").upper()
    if first_side not in {"BLUE", "RED"}:
        return []
    sides = ("BLUE", "RED") if first_side == "BLUE" else ("RED", "BLUE")
    slots: Counter[tuple[str, str]] = Counter()
    actions = []
    for turn, priority in enumerate(_PRIORITY, 1):
        side = sides[int(priority) - 1]
        kind = "Pick" if turn in _PICK_TURNS else "Ban"
        slots[(side, kind)] += 1
        field_side = "1" if side == "BLUE" else "2"
        champion = str(row.get(f"Team{field_side}{kind}{slots[(side, kind)]}") or "").strip()
        if not champion:
            return []
        team_id = team_ids[side]
        opponent_id = team_ids["RED" if side == "BLUE" else "BLUE"]
        actions.append({
            "turn": turn,
            "type": kind.casefold(),
            "team_id": team_id,
            "opponent_id": opponent_id,
            "side": side.casefold(),
            "champion_id": champion,
            "champion_name": champion,
        })
    if len({champion_key(action["champion_name"]) for action in actions}) != 20:
        return []
    return actions


def _reported_roles(row: dict[str, Any], team_ids: dict[str, str]) -> dict[str, dict[str, str]]:
    """Keep a team's recorded pick roles only when they cover all five roles once."""
    result = {}
    for field_side, side in (("1", "BLUE"), ("2", "RED")):
        roles = {
            str(row.get(f"Team{field_side}Pick{slot}") or "").strip(): str(row.get(f"Team{field_side}Role{slot}") or "")
            for slot in range(1, 6)
        }
        if len(roles) == 5 and set(roles.values()) == set(ROLES):
            result[team_ids[side]] = roles
    return result


def game_numbered_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Read the explicit series/map suffix from Leaguepedia's composite GameId."""
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    result: list[dict[str, Any]] = []
    for raw in rows:
        if not isinstance(raw, dict):
            continue
        row = raw.get("title") if isinstance(raw.get("title"), dict) else raw
        normalized = normalize_cargo_row(row)
        game_id = str(normalized.get("GameId") or "").strip()
        match = _GAME_ID_SUFFIX.fullmatch(game_id)
        if not match:
            raise ValueError("Leaguepedia GameId does not expose a series and map number suffix.")
        series_id = match.group("series")
        normalized["SeriesId"] = series_id
        normalized["GameNumber"] = match.group("game")
        grouped[series_id].append(normalized)
    for series_id in sorted(grouped):
        matches = sorted(grouped[series_id], key=lambda row: int(row["GameNumber"]))
        game_numbers = [int(row["GameNumber"]) for row in matches]
        if len(set(game_numbers)) != len(game_numbers):
            raise ValueError("Leaguepedia series contains duplicate map numbers.")
        for row in matches:
            result.append(row)
    return result


def scouting_payload(rows: list[dict[str, Any]], *, retrieved_at_utc: str | None = None,
                     catalog: Catalog | None = None) -> dict[str, Any]:
    """Return a source-labelled scouting payload; no telemetry or objectives are inferred."""
    default_retrieved_at = retrieved_at_utc or datetime.now(UTC).isoformat().replace("+00:00", "Z")
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    team_names: dict[str, str] = {}
    team_name_keys: dict[str, str] = {}
    excluded: Counter[str] = Counter()
    seen_games: set[str] = set()

    for raw in game_numbered_rows(rows):
        if not isinstance(raw, dict):
            excluded["INCOMPLETE_OR_INVALID_MATCH"] += 1
            continue
        try:
            if isinstance(raw.get("title"), dict):
                raw = raw["title"]
            row = normalize_cargo_row(raw)
            series_id = str(row.get("SeriesId") or "").strip()
            game_id = str(row.get("GameId") or "").strip()
            league = _LEAGUE_ALIASES.get(str(row.get("League") or "").strip().casefold(), "")
            team_blue_name = str(row.get("Team1") or "").strip()
            team_red_name = str(row.get("Team2") or "").strip()
            if not series_id or not game_id or not league or exclusion(league):
                raise ValueError
            blue_id, blue_name = _team_identity(team_blue_name)
            red_id, red_name = _team_identity(team_red_name)
            if blue_id == red_id:
                raise ValueError
            for identity, name in ((blue_id, blue_name), (red_id, red_name)):
                previous = team_name_keys.get(identity)
                if previous is not None and previous.casefold() != name.casefold():
                    raise ValueError("Distinct team names collide after normalization.")
                team_name_keys[identity] = name
                team_names[identity] = name
            if game_id in seen_games:
                excluded["DUPLICATE_MATCH"] += 1
                continue
            game_end = _game_end(row)
            retrieved_at = utc(str(row.get("_kairon_retrieved_at_utc") or default_retrieved_at))
            raw_patch = str(row.get("Patch") or "").strip()
            patch = normalize_source_patch(raw_patch) if raw_patch else None
            if catalog is not None:
                # Resolve against the historical edition before joining draft and role rows.
                try:
                    for side in (1, 2):
                        for kind in ("Pick", "Ban"):
                            for slot in range(1, 6):
                                field = f"Team{side}{kind}{slot}"
                                if row.get(field):
                                    row[field] = catalog.resolve(patch, row[field])
                except KeyError:
                    excluded["UNRESOLVED_CHAMPION_ALIAS"] += 1
                    continue
            actions = _draft_actions(row, {"BLUE": blue_id, "RED": red_id})
            winner = str(row.get("Winner") or "").strip().upper()
            winner_team_id = blue_id if winner in {"1", "BLUE"} else red_id if winner in {"2", "RED"} else None
            grouped[series_id].append({
                "game_id": game_id,
                "game_number": int(row["GameNumber"]),
                "game_start": utc(str(row.get("DateTime UTC") or row.get("DateTime_UTC") or "")),
                "released_at": game_end,
                "source_received_at": retrieved_at,
                "team_blue": blue_id,
                "team_red": red_id,
                "winner_team_id": winner_team_id,
                "patch": patch,
                "draft_actions": actions,
                "reported_roles": _reported_roles(row, {"BLUE": blue_id, "RED": red_id}),
            })
            seen_games.add(game_id)
        except (ValueError, TypeError, KeyError, OverflowError):
            excluded["INCOMPLETE_OR_INVALID_MATCH"] += 1

    series_records = []
    for series_id, maps in sorted(grouped.items()):
        maps.sort(key=lambda item: (item["game_number"], item["game_id"]))
        released_at = max(item["released_at"] for item in maps)
        mapped = []
        for item in maps:
            mapped.append({
                "session": 1,
                "game_id": item["game_id"],
                "game_number": item["game_number"],
                "released_at": item["released_at"],
                "source_received_at": item["source_received_at"],
                "as_of": item["game_start"],
                "patch": item["patch"],
                "team_blue": item["team_blue"],
                "team_red": item["team_red"],
                "winner_team_id": item["winner_team_id"],
                "outcome_valid": item["winner_team_id"] is not None,
                "draft_complete": len(item["draft_actions"]) == 20,
                "draft_actions": item["draft_actions"],
                "p1_players": {},
                "reported_roles": item["reported_roles"],
                "macro": {},
            })
        series_records.append({
            "series_id": series_id,
            "admitted": True,
            "split": "train",
            "released_at": released_at,
            "maps": mapped,
        })

    payload = {
        "source_mode": "LEAGUEPEDIA_ARCHIVE",
        "source_availability_basis": "Game end plus 24-hour maturity; source receipt must be at or before as_of",
        "team_names": team_names,
        "series": series_records,
        "excluded_counts": dict(sorted(excluded.items())),
    }
    corpus_identity = json.dumps(
        {"team_names": team_names, "series": series_records},
        sort_keys=True,
        separators=(",", ":"),
    )
    payload["corpus_sha256"] = hashlib.sha256(corpus_identity.encode("utf-8")).hexdigest()
    return payload