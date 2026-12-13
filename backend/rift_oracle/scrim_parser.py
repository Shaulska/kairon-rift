"""Parse a bounded, unencrypted metadata block. Never open replay chunks."""
import base64
from hashlib import sha256
import json
import struct

from .adapters.kb.models import INVALID_INPUT
from .adapters.kb.riot_soloq import game_time, instant, patch_version, role
from .domain import DomainError
from .patch_regimes import canonical_patch
from .scrim_models import ScrimImportRequest, ScrimPick

CAP = 65536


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
            team = {"100":100, "200":200}[str(p["TEAM"])]
            win = {"Win":True, "Fail":False}[p["WIN"]]
            pick = _pick(p["SKIN"], p.get("INDIVIDUAL_POSITION"), p.get("TEAM_POSITION"))
        else:
            team, win = p["teamId"], p["win"]
            if type(team) is not int or team not in (100,200) or type(win) is not bool:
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
        if body.source_format == "GRID_SCRIM":
            patch = canonical_patch(data["patch_id"])
            played = instant(data["played_at_utc"]) if data["played_at_utc"] is not None else None
            allies = _grid_picks(data["ally_picks"])
            enemies = _grid_picks(data.get("enemy_picks", []))
            duration = data.get("duration_s")
            outcome = data["outcome"]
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
                played = game_time(data["gameCreation"]) if data["gameCreation"] is not None else None
            allies, enemies, outcome = _participants(players, body.ally_side, rofl)
        if not allies or outcome not in ("WIN","LOSS"):
            raise ValueError
        if duration is not None or body.source_format != "GRID_SCRIM":
            if type(duration) is not int or not 0 < duration <= 86400:
                raise ValueError
        if len({p["champion_id"].casefold() for p in allies+enemies}) != len(allies)+len(enemies):
            raise ValueError
        for picks in (allies, enemies):
            positions = [p["role"] for p in picks if p["role"]]
            if len(picks) > 5 or len(set(positions)) != len(positions):
                raise ValueError
        return dict(patch_id=patch, played_at_utc=played, duration_s=duration, ally_picks=allies,
                    enemy_picks=enemies, outcome=outcome, file_sha256=sha256(raw).hexdigest())
    except INVALID_INPUT + (OSError, RecursionError, struct.error):
        raise DomainError("INVALID_SCHEMA", "Check the scrim format, header bounds, patch, picks and outcome.") from None
