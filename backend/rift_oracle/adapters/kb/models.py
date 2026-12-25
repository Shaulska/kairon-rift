"""One admission boundary for all match providers."""
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from math import isfinite
from typing import TYPE_CHECKING, Protocol

from ..grid.roles import ROLES
from ...domain import DomainError
from ...kb_models import LEAGUES
from ...patch_regimes import normalize_source_patch

if TYPE_CHECKING:
    from .ddragon_structural import Catalog

SIDES = ("BLUE", "RED")
INVALID = "INCOMPLETE_OR_INVALID_MATCH"
INVALID_INPUT = (ValueError, TypeError, AttributeError, KeyError, IndexError, OverflowError, DomainError)
# Standard professional draft, including the reversal after the second ban phase.
PRIORITY = "12121212211221212112"
PICK_TURNS = (7, 8, 9, 10, 11, 12, 17, 18, 19, 20)


def exclusion(league: str) -> str | None:
    if league in LEAGUES:
        return None
    if league in {"LCK CL", "LCKC", "LDL", "ERL", "NACL", "LFL", "PRM", "SL", "LVP"} or any(
        term in league for term in ("ACADEMY", "CHALLENGER", "YOUTH")
    ):
        return "ACADEMY_OR_TIER2_EXCLUDED"
    return "NON_TIER1_LEAGUE"


def utc(value: str) -> str:
    stamp = datetime.fromisoformat(value.strip())
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=UTC)
    return stamp.astimezone(UTC).isoformat().replace("+00:00", "Z")


@dataclass(frozen=True)
class Quarantine:
    provider: str
    reason: str


@dataclass(frozen=True)
class Action:
    side: str
    champion_id: str
    role: str | None  # None for bans
    turn: int | None
    gold: float | None = None
    prefix_role: str | None = None  # only explicit role evidence available at this turn
    side_slot: int | None = None


@dataclass(frozen=True)
class Match:
    match_id: str
    provider: str
    license_tag: str
    league: str
    patch_id: str
    source_patch: str
    game_date: str
    released: str | None
    teams: tuple[str, str]
    winner_side: str
    game_no: int | None
    actions: tuple[Action, ...]


class KbSourceAdapter(Protocol):
    def records(self, catalog: "Catalog") -> Iterable[Match | Quarantine]: ...


def normalize(catalog: "Catalog", provider: str, license: str, identity: str, league: str,
              patch: str, date: str, teams: tuple[str, str], winner: str, game_no,
              actions: list[Action], released: str | None = None) -> Match:
    source_patch = patch
    patch = normalize_source_patch(patch)
    number = int(game_no) if game_no else None
    if (not identity.strip() or league not in LEAGUES or winner not in SIDES or not all(teams)
            or teams[0] == teams[1] or (number is not None and not 1 <= number <= 99)):
        raise ValueError
    seen = set()
    turns = set()
    resolved = []
    first = None
    for a in actions:
        cid = catalog.resolve(patch, a.champion_id)
        if (cid in seen or a.side not in SIDES or (a.gold is not None and not isfinite(a.gold))
                or (a.prefix_role is not None and a.prefix_role not in ROLES)):
            raise ValueError
        if a.turn is not None:
            if (a.turn in turns or not 1 <= a.turn <= 20
                    or (a.turn in PICK_TURNS) != (a.role is not None)):
                raise ValueError
            other = "BLUE" if a.side == "RED" else "RED"
            implied = a.side if PRIORITY[a.turn-1] == "1" else other
            if first and first != implied:
                raise ValueError
            first = implied
            turns.add(a.turn)
        seen.add(cid)
        resolved.append(Action(a.side, cid, a.role, a.turn, a.gold, a.prefix_role, a.side_slot))
    for side in SIDES:
        picks = [a.role for a in resolved if a.side == side and a.role is not None]
        if sorted(picks) != sorted(ROLES):
            raise ValueError
    if released and datetime.fromisoformat(utc(released)) < datetime.fromisoformat(utc(date)):
        raise ValueError
    key = sha256(f"{provider}:{identity}".encode()).hexdigest()
    return Match(key, provider, license, league, patch, source_patch, utc(date), utc(released) if released else None,
                 teams, winner, number, tuple(sorted(resolved, key=lambda a: (a.turn or 21, a.champion_id))))


def ordered_actions(players, slots, first) -> list[Action]:
    """Join side-relative draft columns to players. Never substitute CSV row order."""
    actions = []
    seen = set()
    counters = {}
    if first is not None and first not in SIDES:
        raise ValueError
    sides = SIDES[::-1] if first == "RED" else SIDES
    for turn, priority in enumerate(PRIORITY, 1):
        side = sides[int(priority)-1]
        kind = "pick" if turn in PICK_TURNS else "ban"
        key = side, kind
        counters[key] = counters.get(key, 0) + 1
        cid, prefix = slots(side, kind, counters[key])
        if not cid:
            continue
        # Side-relative columns alone establish no global order under First Selection.
        step = turn if first else None
        if kind == "ban":
            actions.append(Action(side, cid, None, step, side_slot=counters[key]))
        else:
            role, gold = players[side, cid]
            actions.append(Action(side, cid, role, step, gold, prefix, counters[key]))
            seen.add((side, cid))
    for (side, cid), (role, gold) in players.items():
        if (side, cid) not in seen:
            actions.append(Action(side, cid, role, None, gold))
    return actions


def classify_prefix(actions: tuple[Action, ...]) -> dict[str, str]:
    """Final lane assignments never enter the decision-time prefix."""
    prior = {side: [] for side in SIDES}
    result = {}
    for a in actions:
        if a.role is None:
            continue
        status = "UNKNOWN"
        if a.turn is not None:
            opp = prior["RED" if a.side == "BLUE" else "BLUE"]
            expected = sum(t < a.turn and PRIORITY[t-1] != PRIORITY[a.turn-1] for t in PICK_TURNS)
            if a.prefix_role and len(opp) == expected:
                if a.prefix_role in opp:
                    status = "RESPONSE"
                elif None not in opp:
                    status = "BLIND"
            prior[a.side].append(a.prefix_role)
        result[a.champion_id] = status
    return result
