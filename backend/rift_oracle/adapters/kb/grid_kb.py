"""Map explicitly authorized Stage 1/2 extractions to the common local shape."""
import json
from pathlib import Path

from ...scouting import _reconstruct_team_evidence
from ..grid.roles import label_team
from .models import (Action, INVALID, INVALID_INPUT, LEAGUES, PICK_TURNS, Quarantine,
                     SIDES, normalize)

PROVIDER = "GRID"


def map_record(catalog, series, game, league):
    if (series.get("admitted") is not True or series.get("split") == "regression"
            or not series.get("released_at") or game.get("outcome_valid") is not True
            or game.get("draft_complete") is not True):
        raise ValueError
    if any(game.get(k) in (None, "") for k in ("team_blue", "team_red", "winner_team_id", "game_id")):
        raise ValueError
    teams = (str(game["team_blue"]), str(game["team_red"]))
    winner = SIDES[teams.index(str(game["winner_team_id"]))]
    roles = {}
    for team in teams:
        if game.get("p1_players"):
            players = _reconstruct_team_evidence(game["p1_players"][team])
            for pid, label in label_team(players).items():
                if not label.role:
                    raise ValueError
                roles[team, players[pid].champion] = label.role
    draft = game.get("draft_actions") or game["draft"]
    turns = sorted(int(step["turn"]) for step in draft)
    if turns not in (list(range(1, 21)), list(range(1, 11)), list(PICK_TURNS)):
        raise ValueError
    actions = []
    for step in draft:
        side = SIDES[teams.index(str(step["team_id"]))]
        name = step.get("champion_name") or step["champion_id"]
        turn = int(step["turn"])
        if step["type"].lower() == "pick":
            role = roles[str(step["team_id"]), name] if roles else game["roles"][name]
            if not role:
                raise ValueError
            if len(draft) == 10 and turns[0] == 1:
                turn = PICK_TURNS[turn-1]
        elif step["type"].lower() == "ban":
            role = None
        else:
            raise ValueError
        actions.append(Action(side, name, role, turn, prefix_role=step.get("prefix_role")))
    key = json.dumps([series["series_id"], game.get("session"), game["game_id"]])
    return normalize(catalog, PROVIDER, "GRID_AUTHORIZED_LOCAL", key, league, game["patch"],
                     game["as_of"], teams, winner, game["game_number"], actions, series["released_at"])


class GridAdapter:
    def __init__(self, path: Path, tournament_to_league: dict[str, str]):
        self.path = path
        self.mapping = tournament_to_league

    def records(self, catalog):
        for series in json.loads(self.path.read_text())["series"]:
            bindings = {self.mapping[str(series[k])] for k in ("series_id", "tournament_id", "tournament")
                        if k in series and str(series[k]) in self.mapping}
            league = next(iter(bindings)) if len(bindings) == 1 else None
            for game in series.get("maps", []):
                if league not in LEAGUES:
                    yield Quarantine(PROVIDER, "UNMAPPED_OR_NON_TIER1_LEAGUE")
                    continue
                try:
                    yield map_record(catalog, series, game, league)
                except INVALID_INPUT:
                    yield Quarantine(PROVIDER, INVALID)
