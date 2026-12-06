"""Bound the registered objective episode to its verified archive and two cutoffs."""
from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Literal

from pydantic import Field
from rift_contracts.models import Contract, Identifier, PositiveInt

from .adapters.grid import acquire
from .adapters.grid.coaching import observed_game, require


class ArchiveMark(Contract):
    source: str
    source_commit: Literal["af2355877299e99b27e247951415e6fb5a40fc82"]
    archive_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    session: Literal[1]
    game: Identifier
    game_number: PositiveInt
    cursor: int = Field(strict=True, ge=2, le=10_000)
    perspective: Literal["OBSERVER"]
    basis: Literal["VIRTUAL_FILE_ORDER"]
    historical_receipt: None
    cutoff_seconds: Literal[600]

class ObjectiveMark(ArchiveMark):
    target: Literal["Cloud9 dragon by 10:00"]
    seconds: int = Field(strict=True, ge=0, le=600)

    @property
    def cutoffs(self):
        return self.cursor - 1, self.cursor


class WindowMark(ArchiveMark):
    witness_seconds: float = Field(gt=600, allow_inf_nan=False)
    earlier_line: int = Field(strict=True, ge=1)
    teams: tuple[Identifier, Identifier]
    team: Identifier

    @property
    def cutoffs(self):
        return self.earlier_line, self.cursor


def dragon_count(team):
    observations = [objective["completionCount"] for objective in team.get("objectives", ())
                    if objective.get("type") == "slayDragon"
                    and type(objective.get("completionCount")) is int and objective["completionCount"] >= 0]
    return observations[0] if len(observations) == 1 else None


def target_dragon_event(event, game_id, team_id, seconds):
    if event["type"] != "player-completed-slayDragon":
        return False
    games = (event.get("seriesState") or {}).get("games") or ()
    return (len(games) == 1 and games[0].get("id") == game_id
            and (games[0].get("clock") or {}).get("currentSeconds") == seconds
            and (event.get("actor", {}).get("state") or {}).get("teamId") == team_id)


def objective_observation(mark, snapshot, history, frame, events, identity):
    game = observed_game(snapshot, history, mark.game_number)
    require(game["id"] == mark.game and frame.phase == "IN_GAME", "OBJECTIVE_MAP_MISMATCH")
    roster = tuple(team.get("id") for team in game["teams"])
    require(identity.pair(roster) is not None, "OBJECTIVE_TEAM_PAIR_UNVERIFIED")
    team_id = identity.cloud9_id()
    teams = [team for team in game["teams"] if team.get("id") == team_id]
    require(len(teams) == 1, "OBJECTIVE_TEAM_UNVERIFIED")
    team = teams[0]
    count = dragon_count(team)
    if frame.file_line == mark.cursor - 1:
        require(frame.clock_seconds < mark.seconds and (count is None or count == 0),
                "OBJECTIVE_BEFORE_MISMATCH")
        return "UNCONFIRMED"
    require(frame.clock_seconds == mark.seconds and (count or 0) > 0
            and any(target_dragon_event(event, mark.game, team["id"], mark.seconds) for event in events),
            "OBJECTIVE_MARK_MISMATCH")
    return "CONFIRMED"


def load_episode(source_root: Path, *, window=False):
    from .timed_replay import ReplaySource

    folder = source_root / "kairon-stage01-v016"
    if window:
        mark = WindowMark.model_validate_json((folder / "kr-grid-01-v3/negative-episode.json").read_bytes())
        require(mark.team in mark.teams and len(set(mark.teams)) == 2 and mark.earlier_line < mark.cursor,
                "OBJECTIVE_WINDOW_MARK_INVALID")
    else:
        mark = ObjectiveMark.model_validate_json((folder / "kr-grid-01-v1/objective-episode.json").read_bytes())
    match = re.fullmatch(r"lol/events_([0-9]{1,16})_grid\.jsonl\.zst", mark.source)
    require(match is not None, "OBJECTIVE_SOURCE_PATH_INVALID")
    series = match.group(1)
    path = acquire._target(source_root, mark.source)
    with (folder / "integrity" / f"{series}.json").open() as stream:
        receipt = json.load(stream)
    require(receipt["path"] == mark.source and receipt["source_commit"] == mark.source_commit
            and receipt["sha256"] == mark.archive_sha256 and acquire.verified_sha256(path, receipt) == mark.archive_sha256,
            "OBJECTIVE_ARCHIVE_MISMATCH")
    with (folder / "series" / f"{series}.json").open() as stream:
        preflight = json.load(stream)
    require(preflight["source_path"] == mark.source and preflight["source_commit"] == mark.source_commit
            and preflight["sha256"] == mark.archive_sha256 and preflight["reader"]["completed"]
            and any(session["ordinal"] == mark.session and session["status"] == "VALID_ENDED"
                    and session["start_line"] <= mark.cutoffs[0] < mark.cursor < session["end_line"]
                    for session in preflight["sessions"]), "OBJECTIVE_SESSION_NOT_VERIFIED")
    return ReplaySource("HISTORICAL", path, mark.source, mark.source_commit, mark.archive_sha256, series, 32,
                        objective=mark)
