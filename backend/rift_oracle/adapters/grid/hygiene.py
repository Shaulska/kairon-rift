"""GRID identity and reversal handling shared by offline research projections."""
from collections import defaultdict
from collections.abc import Mapping, Set
from dataclasses import dataclass


def normalize_nickname(name: str | None) -> str | None:
    return (name.strip() or None) if isinstance(name, str) else None


def stable_id(value: object) -> str | None:
    """GRID participant IDs are opaque strings. Preserve leading zeros."""
    return value if isinstance(value, str) and value.strip() else None


def is_stage_test_account(player_id, nickname, *, denied_ids: Set[str] = frozenset(),
                          denied_prefixes: tuple[str, ...] = ("LECTest",)) -> bool:
    name = normalize_nickname(nickname)
    return player_id == "123346" or player_id in denied_ids or bool(name and name.startswith(denied_prefixes))


@dataclass(frozen=True)
class Reversal:
    base_name: str
    reverted_event_id: str | int | None


def is_reversal_event(kind: object) -> bool:
    if isinstance(kind, Mapping):
        kind = kind.get("type")
    if not isinstance(kind, str):
        return False
    parts = kind.split("-", 2)
    return (len(parts) == 3 and bool(parts[0]) and bool(parts[2])
            and parts[1].startswith("!") and len(parts[1]) > 1)


def classify_reversal(event: Mapping) -> Reversal | None:
    if not is_reversal_event(event):
        return None
    target = event.get("revertedEventId")
    if type(target) is not int and stable_id(target) is None:
        target = None
    return Reversal(event["type"].replace("-!", "-", 1), target)


class RosterIdentity:
    """Bind one session's pre-draft and observed players by source IDs and team membership."""

    def __init__(self):
        self.raw_names = defaultdict(set)
        self.teams = defaultdict(set)
        self.predraft = set()
        self.in_game = set()
        self.quarantined = set()

    def observe(self, team_id, player_id, nickname, *, predraft: bool) -> None:
        if stable_id(team_id) is None or stable_id(player_id) is None:
            return
        self.teams[player_id].add(team_id)
        if isinstance(nickname, str):
            self.raw_names[player_id].add(nickname)
        if is_stage_test_account(player_id, nickname):
            self.quarantined.add(player_id)
        (self.predraft if predraft else self.in_game).add((team_id, player_id))

    def reason(self, team_id, player_id) -> str | None:
        if stable_id(team_id) is None or stable_id(player_id) is None:
            return "MISSING_STABLE_ID"
        if player_id in self.quarantined:
            return "STAGE_TEST_ACCOUNT"
        if len(self.teams.get(player_id, ())) > 1:
            return "PLAYER_TEAM_CONFLICT"
        if (team_id, player_id) not in self.predraft:
            return "PREDRAFT_IDENTITY_UNOBSERVED"
        if (team_id, player_id) not in self.in_game:
            return "INGAME_IDENTITY_UNOBSERVED"
        return None
