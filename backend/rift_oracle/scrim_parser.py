"""Parse a bounded, unencrypted metadata block or BYOD CSV. Never open replay chunks."""
import base64
from collections import OrderedDict
import csv
from hashlib import sha256
import io
import json
import re
import struct

from .adapters.kb.models import INVALID_INPUT, utc
from .adapters.kb.oracles_elixir import POSITIONS
from .adapters.kb.riot_soloq import game_time, instant, patch_version, role
from .domain import DomainError
from .patch_regimes import canonical_patch
from .scrim_models import ScrimCsvImportRequest, ScrimCsvQuarantineRow, ScrimImportRequest, ScrimPick

CAP = 65536
CSV_CAP = 524288
CSV_MAX_GAMES = 200
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_CHAMPION_ID_RE = re.compile(r"^[A-Za-z0-9_]{1,64}$")
_DRAFT_ID_RE = re.compile(r"^[A-Za-z0-9._:@/-]{1,128}$")
_CSV_HEADER_ALIASES: dict[str, tuple[str, ...]] = {
    "gameid": ("gameid", "game_id", "match_id", "matchid"),
    "patch": ("patch", "patch_id", "gameversion"),
    "date": ("date", "played_at", "played_at_utc", "datetime", "datetime_utc"),
    "side": ("side", "team_side"),
    "position": ("position", "role", "lane"),
    "champion": ("champion", "champion_id", "championname"),
    "teamname": ("teamname", "team", "team_name"),
    "result": ("result", "win", "outcome"),
    "gamelength": ("gamelength", "duration", "duration_s"),
    "datacompleteness": ("datacompleteness", "data_completeness"),
    "firstpick": ("firstpick", "first_pick"),
    "first_pick_side": ("first_pick_side", "firstpickside"),
    **{f"pick{i}": (f"pick{i}",) for i in range(1, 6)},
}
_REQUIRED_CSV_FIELDS = ("gameid", "patch", "side", "position", "champion", "teamname", "result")


def _canonical(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()
    if len(raw) > CAP:
        raise ValueError
    return raw


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError
    return result


def _header(encoded):
    raw = base64.b64decode(encoded, validate=True)
    if not 272 <= len(raw) <= CAP or not raw.startswith(b"RIOT\x00\x00"):
        raise ValueError
    size, offset, length = struct.unpack_from("<HII", raw, 262)
    if not 272 <= size <= offset or not length or offset + length > len(raw):
        raise ValueError
    return json.loads(raw[offset:offset+length].decode(), object_pairs_hook=_unique)


def _pick(champion, position, fallback=None):
    if type(champion) is int and champion > 0:
        champion = str(champion)
    assigned = None
    for value in (position, fallback):
        if value is None or value.strip().upper() in ("", "INVALID", "NONE"):
            continue
        assigned = role(value)
        break
    return ScrimPick(champion_id=champion, role=assigned).model_dump()


def _grid_picks(values):
    if not isinstance(values, list):
        raise ValueError
    return [_pick(p["champion_id"], p.get("role")) if isinstance(p, dict) else _pick(p, None) for p in values]


def _participants(players, ally_side, rofl):
    if not isinstance(players, list):
        raise ValueError
    allies, enemies, wins = [], [], set()
    for p in players:
        if rofl:
            team = {"100": 100, "200": 200}[str(p["TEAM"])]
            win = {"Win": True, "Fail": False}[p["WIN"]]
            pick = _pick(p["SKIN"], p.get("INDIVIDUAL_POSITION"), p.get("TEAM_POSITION"))
        else:
            team, win = p["teamId"], p["win"]
            if type(team) is not int or team not in (100, 200) or type(win) is not bool:
                raise ValueError
            pick = _pick(p.get("championName") or p.get("championId"),
                         p.get("teamPosition"), p.get("individualPosition"))
        ally = (team == 100) == (ally_side == "BLUE")
        wins.add(win == ally)
        (allies if ally else enemies).append(pick)
    if len(wins) != 1:
        raise ValueError
    return allies, enemies, "WIN" if wins.pop() else "LOSS"


def parse_scrim(body: ScrimImportRequest):
    if body.source_format == "ORACLES_ELIXIR_CSV":
        raise DomainError("INVALID_SCHEMA", "Use POST /v1/scrims/import-csv for Oracle's Elixir CSV uploads.")
    try:
        rofl = body.source_format == "ROFL_HEADER"
        data = body.payload
        if body.rofl_header_base64 is not None:
            if not rofl or data is not None:
                raise ValueError
            data = _header(body.rofl_header_base64)
        if not isinstance(data, dict):
            raise ValueError
        raw = _canonical(data)
        draft_id = None
        draft_order_known = False
        if body.source_format == "GRID_SCRIM":
            patch = canonical_patch(data["patch_id"])
            played = instant(data["played_at_utc"]) if data["played_at_utc"] is not None else None
            allies = _grid_picks(data["ally_picks"])
            enemies = _grid_picks(data.get("enemy_picks", []))
            duration = data.get("duration_s")
            outcome = data["outcome"]
            raw_draft_id = data.get("draft_id")
            if raw_draft_id is not None:
                if not isinstance(raw_draft_id, str) or not _DRAFT_ID_RE.fullmatch(raw_draft_id.strip()):
                    raise ValueError
                draft_id = raw_draft_id.strip()
                draft_order_known = bool(data.get("draft_order_known", True))
        else:
            patch = patch_version(data["gameVersion"])
            if rofl:
                duration = data["gameLength"]
                if type(duration) is not int:
                    raise ValueError
                duration //= 1000
                players = data["statsJson"]
                if isinstance(players, str):
                    players = json.loads(players, object_pairs_hook=_unique)
                raw = _canonical(data | {"statsJson": players})
                played = game_time(data["gameCreation"]) if data.get("gameCreation") is not None else None
            else:
                players = data["participants"]
                duration = data["gameDuration"]
                played = game_time(data["gameCreation"]) if data.get("gameCreation") is not None else None
            allies, enemies, outcome = _participants(players, body.ally_side, rofl)
        if not allies or outcome not in ("WIN", "LOSS"):
            raise ValueError
        if duration is not None or body.source_format != "GRID_SCRIM":
            if type(duration) is not int or not 0 < duration <= 86400:
                raise ValueError
        if len({p["champion_id"].casefold() for p in allies + enemies}) != len(allies) + len(enemies):
            raise ValueError
        for picks in (allies, enemies):
            positions = [p["role"] for p in picks if p["role"]]
            if len(picks) > 5 or len(set(positions)) != len(positions):
                raise ValueError
        return dict(
            patch_id=patch, played_at_utc=played, duration_s=duration, ally_picks=allies,
            enemy_picks=enemies, outcome=outcome, draft_id=draft_id,
            draft_order_known=draft_order_known, file_sha256=sha256(raw).hexdigest(),
        )
    except INVALID_INPUT + (OSError, RecursionError, struct.error):
        raise DomainError("INVALID_SCHEMA", "Check the scrim format, header bounds, patch, picks and outcome.") from None


def _normalize_csv_champion(raw: str) -> str:
    cleaned = re.sub(r"[\s'.-]+", "", raw.strip())
    if not _CHAMPION_ID_RE.fullmatch(cleaned):
        raise ValueError("Invalid champion identifier")
    return cleaned


def _normalize_csv_role(raw: str) -> str | None:
    text = raw.strip()
    if not text or text.upper() in ("INVALID", "NONE"):
        return None
    low = text.lower()
    if low in POSITIONS:
        return POSITIONS[low]
    return role(text.upper())


def _normalize_csv_result(raw: str) -> str:
    low = raw.strip().lower()
    if low in ("1", "win", "true"):
        return "1"
    if low in ("0", "loss", "fail", "false"):
        return "0"
    raise ValueError("Invalid result")


def _normalize_csv_patch(raw: str) -> str:
    text = raw.strip()
    try:
        return patch_version(text)
    except ValueError:
        return canonical_patch(text)


def _normalize_csv_duration(raw: str) -> int | None:
    text = raw.strip()
    if not text:
        return None
    val = int(float(text))
    if not 0 < val <= 86400:
        raise ValueError("Duration out of bounds")
    return val


def _resolve_csv_mapping(headers: list[str], overrides: dict[str, str] | None) -> dict[str, str]:
    header_lookup = {h.strip().casefold(): h for h in headers if h.strip()}
    resolved: dict[str, str] = {}
    for canonical, aliases in _CSV_HEADER_ALIASES.items():
        for alias in aliases:
            if alias in header_lookup:
                resolved[canonical] = header_lookup[alias]
                break
    if overrides:
        for logical, column in overrides.items():
            key = logical.strip().casefold()
            col = column.strip()
            if key not in _CSV_HEADER_ALIASES:
                raise DomainError("INVALID_SCHEMA", f"Unsupported CSV column mapping key: {logical}.")
            if col not in headers:
                raise DomainError("INVALID_SCHEMA", f"Mapped CSV column '{col}' does not exist in header.")
            resolved[key] = col
    return resolved


def parse_oracles_elixir_scrim_csv(
    body: ScrimCsvImportRequest,
) -> tuple[list[str], dict[str, str], int, list[dict], list[ScrimCsvQuarantineRow]]:
    raw_text = body.csv_text
    if len(raw_text.encode("utf-8")) > CSV_CAP:
        raise DomainError("INVALID_SCHEMA", "CSV upload exceeds the 512 KB size limit.")
    if raw_text.startswith("\ufeff"):
        raw_text = raw_text[1:]
    if _CONTROL_CHARS.search(raw_text):
        raise DomainError("INVALID_SCHEMA", "CSV contains unsupported control characters.")
    try:
        reader = csv.reader(io.StringIO(raw_text, newline=""), strict=True)
        rows = list(reader)
    except csv.Error as exc:
        raise DomainError("INVALID_SCHEMA", f"Malformed CSV syntax: {exc}.") from None
    if not rows:
        raise DomainError("INVALID_SCHEMA", "CSV must include a header row and at least one data row.")
    detected_headers = [h.strip() for h in rows[0]]
    if not any(detected_headers) or len(set(detected_headers)) != len(detected_headers):
        raise DomainError("INVALID_SCHEMA", "CSV header row must contain distinct non-empty column names.")
    resolved = _resolve_csv_mapping(detected_headers, body.column_mapping)
    missing = [field for field in _REQUIRED_CSV_FIELDS if field not in resolved]
    if missing:
        raise DomainError(
            "INVALID_SCHEMA",
            f"CSV is missing required columns ({', '.join(missing)}). Supply column_mapping if headers differ.",
        )

    col_index = {name: idx for idx, name in enumerate(detected_headers)}

    def cell(row_vals: list[str], field: str) -> str:
        col = resolved.get(field)
        if col is None:
            return ""
        idx = col_index[col]
        return row_vals[idx].strip() if idx < len(row_vals) else ""

    quarantined: list[ScrimCsvQuarantineRow] = []
    groups: OrderedDict[str, list[tuple[int, list[str]]]] = OrderedDict()
    for row_no, row_vals in enumerate(rows[1:], start=2):
        if not any(v.strip() for v in row_vals):
            continue
        if len(row_vals) != len(detected_headers):
            gid = cell(row_vals, "gameid") or f"row-{row_no}"
            quarantined.append(ScrimCsvQuarantineRow(
                row_no=row_no, game_id=gid, field="row", reason="COLUMN_COUNT_MISMATCH",
            ))
            continue
        gid = cell(row_vals, "gameid")
        if not gid:
            quarantined.append(ScrimCsvQuarantineRow(
                row_no=row_no, game_id=f"row-{row_no}", field="gameid", reason="MISSING_GAME_ID",
            ))
            continue
        groups.setdefault(gid, []).append((row_no, row_vals))

    total_games_seen = len(groups) + len({q.game_id for q in quarantined if q.game_id not in groups})
    if len(groups) > CSV_MAX_GAMES:
        raise DomainError("INVALID_SCHEMA", f"CSV upload exceeds the {CSV_MAX_GAMES}-game batch limit.")

    ally_target = body.ally_team_name.strip().casefold()
    valid_games: list[dict] = []

    for gid, entries in groups.items():
        first_row = entries[0][0]
        if any(q.game_id == gid for q in quarantined):
            continue
        if len(entries) > 12:
            quarantined.append(ScrimCsvQuarantineRow(
                row_no=first_row, game_id=gid, field="gameid", reason="TOO_MANY_ROWS_FOR_GAME",
            ))
            continue
        parsed_game, failure = _parse_single_csv_game(gid, entries, cell, ally_target, body.opponent_label.strip())
        if failure is not None:
            quarantined.append(failure)
        elif parsed_game is not None:
            valid_games.append(parsed_game)

    return detected_headers, resolved, total_games_seen, valid_games, quarantined


def _parse_single_csv_game(
    gid: str,
    entries: list[tuple[int, list[str]]],
    cell,
    ally_target: str,
    opponent_override: str,
) -> tuple[dict | None, ScrimCsvQuarantineRow | None]:
    first_row = entries[0][0]
    patches: set[str] = set()
    dates: set[str] = set()
    durations: set[int] = set()
    sides_rows: dict[str, list[tuple[int, list[str]]]] = {"BLUE": [], "RED": []}
    side_teams: dict[str, set[str]] = {"BLUE": set(), "RED": set()}
    side_results: dict[str, set[str]] = {"BLUE": set(), "RED": set()}
    picks_by_side: dict[str, list[dict]] = {"BLUE": [], "RED": []}

    for row_no, r in entries:
        comp = cell(r, "datacompleteness")
        if comp and comp.lower() != "complete":
            return None, ScrimCsvQuarantineRow(
                row_no=row_no, game_id=gid, field="datacompleteness", reason="INCOMPLETE_DATA",
            )
        raw_patch = cell(r, "patch")
        try:
            patches.add(_normalize_csv_patch(raw_patch))
        except INVALID_INPUT:
            return None, ScrimCsvQuarantineRow(
                row_no=row_no, game_id=gid, field="patch", reason="INVALID_PATCH",
            )
        raw_date = cell(r, "date")
        if raw_date:
            try:
                dates.add(utc(raw_date))
            except INVALID_INPUT:
                return None, ScrimCsvQuarantineRow(
                    row_no=row_no, game_id=gid, field="date", reason="INVALID_TIMESTAMP",
                )
        raw_dur = cell(r, "gamelength")
        if raw_dur:
            try:
                dur = _normalize_csv_duration(raw_dur)
                if dur is not None:
                    durations.add(dur)
            except INVALID_INPUT:
                return None, ScrimCsvQuarantineRow(
                    row_no=row_no, game_id=gid, field="gamelength", reason="INVALID_DURATION",
                )
        side = cell(r, "side").upper()
        if side not in ("BLUE", "RED"):
            return None, ScrimCsvQuarantineRow(
                row_no=row_no, game_id=gid, field="side", reason="INVALID_SIDE",
            )
        team_name = cell(r, "teamname")
        if not team_name:
            return None, ScrimCsvQuarantineRow(
                row_no=row_no, game_id=gid, field="teamname", reason="MISSING_TEAM_NAME",
            )
        side_teams[side].add(team_name)
        raw_res = cell(r, "result")
        try:
            side_results[side].add(_normalize_csv_result(raw_res))
        except ValueError:
            return None, ScrimCsvQuarantineRow(
                row_no=row_no, game_id=gid, field="result", reason="INVALID_RESULT",
            )
        sides_rows[side].append((row_no, r))

        pos_raw = cell(r, "position")
        if pos_raw.lower() == "team":
            continue
        champ_raw = cell(r, "champion")
        try:
            cid = _normalize_csv_champion(champ_raw)
        except ValueError:
            return None, ScrimCsvQuarantineRow(
                row_no=row_no, game_id=gid, field="champion", reason="INVALID_CHAMPION",
            )
        try:
            assigned_role = _normalize_csv_role(pos_raw)
        except ValueError:
            return None, ScrimCsvQuarantineRow(
                row_no=row_no, game_id=gid, field="position", reason="INVALID_ROLE",
            )
        picks_by_side[side].append(ScrimPick(champion_id=cid, role=assigned_role).model_dump())

    if len(patches) != 1:
        return None, ScrimCsvQuarantineRow(
            row_no=first_row, game_id=gid, field="patch", reason="CONFLICTING_PATCHES",
        )
    if len(dates) > 1:
        return None, ScrimCsvQuarantineRow(
            row_no=first_row, game_id=gid, field="date", reason="CONFLICTING_TIMESTAMPS",
        )
    if len(durations) > 1:
        return None, ScrimCsvQuarantineRow(
            row_no=first_row, game_id=gid, field="gamelength", reason="CONFLICTING_DURATIONS",
        )
    for side in ("BLUE", "RED"):
        if len(side_teams[side]) > 1:
            return None, ScrimCsvQuarantineRow(
                row_no=first_row, game_id=gid, field="teamname", reason="CONFLICTING_TEAM_NAMES",
            )
        if len(side_results[side]) > 1:
            return None, ScrimCsvQuarantineRow(
                row_no=first_row, game_id=gid, field="result", reason="INCONSISTENT_OUTCOME",
            )

    blue_team = next(iter(side_teams["BLUE"]), "")
    red_team = next(iter(side_teams["RED"]), "")
    blue_match = bool(blue_team) and blue_team.casefold() == ally_target
    red_match = bool(red_team) and red_team.casefold() == ally_target
    if not blue_match and not red_match:
        return None, ScrimCsvQuarantineRow(
            row_no=first_row, game_id=gid, field="teamname", reason="ALLY_TEAM_NOT_FOUND",
        )
    if blue_match and red_match:
        return None, ScrimCsvQuarantineRow(
            row_no=first_row, game_id=gid, field="teamname", reason="AMBIGUOUS_ALLY_TEAM",
        )
    ally_side = "BLUE" if blue_match else "RED"
    enemy_side = "RED" if ally_side == "BLUE" else "BLUE"
    ally_res = next(iter(side_results[ally_side]), None)
    enemy_res = next(iter(side_results[enemy_side]), None)
    if ally_res is None or (enemy_res is not None and ally_res == enemy_res):
        return None, ScrimCsvQuarantineRow(
            row_no=first_row, game_id=gid, field="result", reason="INCONSISTENT_OUTCOME",
        )

    ally_picks = picks_by_side[ally_side]
    enemy_picks = picks_by_side[enemy_side]
    if not ally_picks or len(ally_picks) > 5 or len(enemy_picks) > 5:
        return None, ScrimCsvQuarantineRow(
            row_no=first_row, game_id=gid, field="champion", reason="INVALID_PICK_COUNT",
        )
    all_cids = [p["champion_id"].casefold() for p in ally_picks + enemy_picks]
    if len(set(all_cids)) != len(all_cids):
        return None, ScrimCsvQuarantineRow(
            row_no=first_row, game_id=gid, field="champion", reason="DUPLICATE_CHAMPION",
        )
    for side_picks in (ally_picks, enemy_picks):
        roles_list = [p["role"] for p in side_picks if p["role"]]
        if len(set(roles_list)) != len(roles_list):
            return None, ScrimCsvQuarantineRow(
                row_no=first_row, game_id=gid, field="position", reason="DUPLICATE_ROLE",
            )

    # Preserve draft_id = None / draft_order_known = False when explicit pick order is absent.
    draft_order_known = False
    draft_id = None
    first_pick_resolved: set[str] = set()
    for _, r in entries:
        fps = cell(r, "first_pick_side").upper()
        if fps in ("BLUE", "RED"):
            first_pick_resolved.add(fps)
    for side in ("BLUE", "RED"):
        for _, r in sides_rows[side]:
            fp = cell(r, "firstpick")
            if fp == "1":
                first_pick_resolved.add(side)
            elif fp == "0":
                first_pick_resolved.add("RED" if side == "BLUE" else "BLUE")
    has_all_pick_slots = True
    for side in ("BLUE", "RED"):
        for i in range(1, 6):
            if not any(cell(r, f"pick{i}") for _, r in sides_rows[side]):
                has_all_pick_slots = False
                break
    if has_all_pick_slots and len(first_pick_resolved) == 1 and _DRAFT_ID_RE.fullmatch(gid):
        draft_order_known = True
        draft_id = f"oe:{gid}"

    patch = next(iter(patches))
    played_at = next(iter(dates), None)
    duration = next(iter(durations), None)
    outcome = "WIN" if ally_res == "1" else "LOSS"
    opponent_name = opponent_override or (red_team if ally_side == "BLUE" else blue_team)
    fingerprint_payload = dict(
        source_format="ORACLES_ELIXIR_CSV",
        game_id=gid,
        patch_id=patch,
        ally_side=ally_side,
        outcome=outcome,
        played_at_utc=played_at,
        duration_s=duration,
        ally_picks=ally_picks,
        enemy_picks=enemy_picks,
    )
    digest = sha256(
        json.dumps(fingerprint_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    return dict(
        patch_id=patch,
        played_at_utc=played_at,
        duration_s=duration,
        ally_side=ally_side,
        opponent_label=opponent_name,
        outcome=outcome,
        ally_picks=ally_picks,
        enemy_picks=enemy_picks,
        draft_id=draft_id,
        draft_order_known=draft_order_known,
        file_sha256=digest,
    ), None
