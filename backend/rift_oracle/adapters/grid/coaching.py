"""Bounded observer projections. Only prefix observations may populate a frame."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from ...http_models import ObservedDraftAction, ObservedTeam, RetrospectiveFrame


class AdmissionError(ValueError):
    """Stable reason, with no source payload or provider identifiers."""


def require(condition, code: str):
    if not condition:
        raise AdmissionError(code)


def identity(value):
    require(isinstance(value, str) and bool(value.strip()), "MISSING_IDENTITY")
    return value


@dataclass
class DraftHistory:
    games: dict[int, str] = field(default_factory=dict)
    actions: dict[int, list[ObservedDraftAction]] = field(default_factory=lambda: defaultdict(list))
    participants: dict[int, dict[str, tuple[str, str]]] = field(default_factory=lambda: defaultdict(dict))

    bindings: dict[int, list[tuple[int, str, str, str]]] = field(default_factory=lambda: defaultdict(list))

    def check_final(self, number, complete_actions):
        observed = [(a["sequenceNumber"], a["type"], a["drafter"]["id"], a["draftable"]["id"])
                    for a in complete_actions]
        require(observed == self.bindings[number], "FINAL_DRAFT_MISMATCH")

    def observe(self, event: dict) -> int:
        actor, target = event["actor"], event["target"]
        games = event["seriesState"]["games"]
        require(len(games) == 1, "AMBIGUOUS_DRAFT_MAP")
        game = games[0]
        number, game_id = game["sequenceNumber"], identity(game["id"])
        require(type(number) is int and number > 0, "INVALID_MAP_NUMBER")
        require(self.games.setdefault(number, game_id) == game_id and
                len(set(self.games.values())) == len(self.games), "MAP_IDENTITY_MISMATCH")
        require(len(game["draftActions"]) == 1, "AMBIGUOUS_DRAFT_ACTION")
        action = game["draftActions"][0]
        kind = {"team-picked-character": "pick", "team-banned-character": "ban"}[event["type"]]
        number_in_draft = len(self.actions[number]) + 1
        require(type(action["sequenceNumber"]) is int and action["sequenceNumber"] == number_in_draft
                and number_in_draft <= 20 and action["type"] == kind, "DRAFT_ORDER_MISMATCH")
        for entity, relation, expected in ((actor, "drafter", "team"), (target, "draftable", "character")):
            require(entity["type"] == action[relation]["type"] == expected and
                    identity(entity["id"]) == entity["state"]["id"] == action[relation]["id"], "DRAFT_IDENTITY_MISMATCH")
        require(actor["id"] in [t["id"] for t in game["teams"]], "TEAM_NOT_IN_MAP")
        name, side = identity(actor["state"]["name"]), actor["state"]["side"]
        require(side in ("blue", "red") and self.participants[number].setdefault(actor["id"], (name, side))
                == (name, side), "DRAFT_SIDE_MISMATCH")
        self.bindings[number].append((number_in_draft, kind, actor["id"], target["id"]))
        self.actions[number].append(ObservedDraftAction(sequence=number_in_draft, kind=kind, team=name,
                                    side=side, champion=identity(target["state"]["name"])))
        return number


def observed_game(snapshot, history, number):
    state = snapshot["observed_state"]
    require(snapshot["segment_ordinal"] == 1 and state.get("valid") is True, "INVALID_SEGMENT")
    require(snapshot["has_observed_full_state"], "MISSING_BASELINE")
    games = [g for g in state.get("games", []) if g.get("sequenceNumber") == number]
    require(len(games) == 1 and history.games.get(number) == games[0].get("id"), "MAP_IDENTITY_MISMATCH")
    return games[0]


def validate_completion(game, corroborated_id):
    teams = game.get("teams", [])
    require(game.get("started") is True and game.get("finished") is True
            and len(teams) == 2 and all(type(t.get("won")) is bool for t in teams), "COMPLETION_UNVERIFIED")
    winners = [t for t in teams if t["won"]]
    require(len(winners) == 1 and identity(winners[0]["id"]) == corroborated_id, "OUTCOME_MISMATCH")
    return identity(winners[0]["name"])


def project_frame(snapshot, history, number, label, line, *, confirmed_winner=None):
    game = observed_game(snapshot, history, number)
    teams = []
    seen = set()
    for t in game.get("teams", []):
        tid = identity(t["id"])
        actor_name, actor_side = history.participants[number].get(tid, (None, None))
        name, side = t.get("name", actor_name), t.get("side", actor_side)
        require(tid not in seen and side in ("blue", "red", None) and
                (actor_side is None or (name, side) == (actor_name, actor_side)), "PARTICIPANT_MISMATCH")
        seen.add(tid)
        players = t.get("players", [])
        known = len(players) == 5 and len({p.get("id") for p in players if p.get("id")}) == 5
        money = sum(p["money"] for p in players) if known and all(type(p.get("money")) is int for p in players) else None
        teams.append(ObservedTeam(name=name, side=side, observed_money=money))
    known_sides = [t.side for t in teams if t.side is not None]
    require(len(teams) == 2 and len(known_sides) == len(set(known_sides)), "SIDE_MISMATCH")
    clock = (game.get("clock") or {}).get("currentSeconds")
    phase = "UNKNOWN"
    if game.get("started") is True:
        if game.get("finished") is True:
            phase = "FINISHED"
        elif game.get("finished") is False and type(clock) is int and clock >= 0:
            phase = "IN_GAME"
    elif game.get("started") is False and game.get("finished") is False:
        phase = "PREGAME"
    winner = validate_completion(game, confirmed_winner) if label == "Map review" else None
    return RetrospectiveFrame(map_number=number, checkpoint=label, file_line=line,
        clock_seconds=clock if type(clock) is int else None, phase=phase,
        teams=teams, draft=list(history.actions[number]),
        previous_map_draft=list(history.actions.get(number - 1, ())), winner=winner)


@dataclass(frozen=True)
class CoachingScenario:
    revision: str
    file_sha256: str
    frames: tuple[RetrospectiveFrame, ...]
