"""Single-user paced playback of a pinned archive, with prefix-only observer output."""
from __future__ import annotations

from collections import OrderedDict
from collections.abc import Callable, Iterator
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
import time
from uuid import uuid4

from fastapi import APIRouter, Request
from pydantic import ValidationError

from .adapters.grid import GridArchiveReader
from .adapters.grid.coaching import AdmissionError, DraftHistory, observed_game, project_frame, require
from .adapters.grid.envelopes import GridReadError
from .adapters.grid.dragon_window import DragonWindow
from .adapters.grid.reconstruct import GridStateReducer, ReconstructionError
from .auth import StaffAuthenticator, StaffPrincipal, require_operation, require_team_access
from .domain import DomainError
from .http_models import (ControlTimedReplay, PlaybackCommand, ReplaySourceMode, RetrospectiveFrame,
                          StartTimedReplay, TimedReplayView)
from .stage01_episode import ObjectiveMark, WindowMark, objective_observation
from .stage01_identity import PredraftTeams
from .synthetic_fixtures import synthetic_fixture_path


@dataclass(frozen=True)
class ReplaySource:
    mode: ReplaySourceMode
    path: Path
    logical_path: str
    revision: str
    sha256: str
    series: str
    lines_per_second: int
    admitted: dict[int, RetrospectiveFrame] | None = None
    objective: ObjectiveMark | WindowMark | None = None


_FIXTURE = "fixtures/synthetic/timed_replay.jsonl"
_PROJECTION_ERRORS = (GridReadError, ReconstructionError, AdmissionError, ValidationError,
                      KeyError, TypeError, IndexError, AttributeError)
FICTION = ReplaySource("SYNTHETIC", synthetic_fixture_path("timed_replay.jsonl"), _FIXTURE,
                       "5404195c8932f71fd169ab4ea2fbad0c23be516b",
                       "bcb18b3389288184dd663c5f4b8fb802e63743d7f1b8ec8dbb72db5184969980",
                       "offline-rehearsal", 1)


def projected_prefixes(source: ReplaySource) -> Iterator[tuple[int, RetrospectiveFrame | None, list[str]]]:
    reader = GridArchiveReader(source.path, source.revision, source.logical_path)
    reducer = GridStateReducer(source.series, source.revision, source.logical_path)
    history = DraftHistory()
    identity = PredraftTeams()
    mark = source.objective
    window = DragonWindow(mark.game, mark.teams) if isinstance(mark, WindowMark) else None
    frame = None
    segment = 0
    with closing(reader.iter_envelopes()) as stream:
        for envelope in stream:
            line = envelope.line_number
            if line == 1:
                require(reader.stats.compressed_sha256 == "sha256:" + source.sha256, "SOURCE_CHANGED")
            events = reducer.apply(envelope)
            completion = None
            for event in events:
                kind = event["type"]
                if kind == "grid-started-feed":
                    segment += 1
                    history = DraftHistory()
                    identity = PredraftTeams()
                    frame = None
                if segment == 1 and isinstance(mark, ObjectiveMark):
                    identity.observe(event, envelope.data["occurredAt"][:10])
                if segment == 1 and window is not None:
                    window.observe(event, line)
                if segment == 1 and kind in ("team-picked-character", "team-banned-character"):
                    history.observe(event)
                if kind == "series-ended-game" and event.get("includesFullState") is True:
                    target = event.get("target", {})
                    if target.get("type") == "game" and event["seriesState"].get("valid") is True:
                        completion = target.get("id")

            warnings = sorted(reducer.warnings)
            if "DOWNSTREAM_STATE_INVALIDATED" in warnings:
                frame = None
                yield line, frame, warnings
                if mark is not None and line == mark.cursor:
                    return
                continue
            witness = source.admitted.get(line) if source.admitted is not None else None
            fictional_update = source.mode == "SYNTHETIC" and bool(history.games) and bool(events)
            objective = mark if mark is not None and line in mark.cutoffs else None
            if segment == 1 and (witness is not None or fictional_update or objective is not None):
                if objective is not None:
                    number = objective.game_number
                else:
                    number = witness.map_number if witness else max(history.games)
                snapshot = reducer.snapshot()
                require(not set(warnings) - {"UNSUPPORTED_REVERSAL_SEMANTICS"}, "UNRESOLVED_SOURCE_WARNING")
                game = observed_game(snapshot, history, number)
                winner_id = None
                if completion == game["id"]:
                    label = "Map review"
                    winners = [t["id"] for t in game["teams"] if t.get("won") is True]
                    require(len(winners) == 1, "OUTCOME_MISMATCH")
                    winner_id = winners[0]
                elif witness:
                    label = witness.checkpoint
                elif frame and frame.winner and frame.map_number == number:
                    yield line, frame, warnings
                    continue
                else:
                    label = "In game" if game.get("started") else "Draft in progress"
                candidate = project_frame(snapshot, history, number, label, line, confirmed_winner=winner_id)
                if isinstance(objective, WindowMark):
                    team = next((t for t in game["teams"] if t["id"] == objective.team), None)
                    require(team is not None and team.get("side") in ("blue", "red") and game["id"] == objective.game
                            and {t["id"] for t in game["teams"]} == set(objective.teams)
                            and candidate.phase == "IN_GAME", "OBJECTIVE_TEAM_OR_MAP_UNVERIFIED")
                    result = window.result(objective.team)
                    if line == objective.earlier_line:
                        require(candidate.clock_seconds <= 600 and result.label == "UNKNOWN", "CUTOFF_PREFIX_MISMATCH")
                        detail = "unknown"
                    else:
                        require(candidate.clock_seconds > 600 and result.label == "NO" and result.available_line == line
                                and result.witness_seconds == candidate.clock_seconds == objective.witness_seconds,
                                "NEGATIVE_WITNESS_MISMATCH")
                        detail = "absence confirmed"
                    candidate.checkpoint = f"{team['side'].title()} side dragon by 10:00 — {detail}"
                elif objective is not None:
                    observation = objective_observation(objective, snapshot, history, candidate, events, identity)
                    candidate.dragon_observation = observation
                if witness:
                    require(candidate == witness, "ADMITTED_FRAME_MISMATCH")
                frame = candidate
            yield line, frame, warnings
            if mark is not None and line == mark.cursor:
                require(frame is not None and frame.file_line == line, "OBJECTIVE_CUTOFF_MISSING")
                return
    require(reader.stats.completed, "SOURCE_FILE_INCOMPLETE")


class TimedReplay:
    """One physical line per virtual tick. No reader activity while paused."""
    def __init__(self, source: ReplaySource, clock: Callable[[], float] = time.monotonic):
        self.source = source
        self.clock = clock
        self.rate = source.lines_per_second
        self.stream = projected_prefixes(source)
        self.anchor = clock()
        self.fraction = 0.0
        self.view = TimedReplayView(session_id=uuid4().hex, source=source.mode, mode="REPLAY",
            perspective="RETROSPECTIVE_OBSERVER" if source.mode == "HISTORICAL" else "FICTIONAL_OBSERVER",
            availability="VIRTUAL_FILE_ORDER", source_revision=source.revision, source_file_sha256=source.sha256,
            cursor=0, speed=1, status="PAUSED", error=None, frame=None, objective_review=source.objective is not None)

    def close(self):
        self.stream.close()

    def failed(self, view: TimedReplayView, exc: Exception) -> TimedReplayView:
        self.close()
        code = str(exc) if isinstance(exc, AdmissionError) else getattr(exc, "code", "INVALID_PROJECTION")
        return view.model_copy(update={"status": "ERROR", "error": code})

    def seek_objective(self, command: PlaybackCommand) -> TimedReplayView:
        mark = self.source.objective
        if mark is None:
            raise DomainError("INVALID_CUTOFF", "This archive has no objective review cutoffs.")
        target = mark.cutoffs[0 if command == "earlier_cutoff" else 1]
        self.close()
        self.stream = projected_prefixes(self.source)
        self.view = self.view.model_copy(update={"cursor": 0, "frame": None, "replay_warnings": [], "error": None, "status": "PAUSED"})
        self.fraction = 0.0
        self.anchor = self.clock()
        try:
            for cursor, frame, warnings in self.stream:
                if cursor == target:
                    require("DOWNSTREAM_STATE_INVALIDATED" in warnings or
                            (frame is not None and frame.file_line == target), "OBJECTIVE_CUTOFF_MISSING")
                    self.view = self.view.model_copy(update={"cursor": target, "frame": frame, "replay_warnings": warnings})
                    return self.view
            raise AdmissionError("OBJECTIVE_CUTOFF_MISSING")
        except _PROJECTION_ERRORS as exc:
            self.view = self.failed(self.view, exc)
            return self.view

    def read(self, command: PlaybackCommand | None = None) -> TimedReplayView:
        if command in ("earlier_cutoff", "later_cutoff"):
            return self.seek_objective(command)
        view = self.view
        now = self.clock()
        if view.status == "PLAYING":
            ticks = self.fraction + (now - self.anchor) * self.rate * view.speed
            self.fraction = ticks % 1
            # A sleeping tab resumes with at most one bounded batch. No lines are skipped.
            try:
                for _ in range(min(int(ticks), 64)):
                    cursor, frame, warnings = next(self.stream)
                    view = view.model_copy(update={"cursor": cursor, "frame": frame, "replay_warnings": warnings})
            except StopIteration:
                view = view.model_copy(update={"status": "EOF"})
            except _PROJECTION_ERRORS as exc:
                view = self.failed(view, exc)
        self.anchor = now
        if command and view.status in ("PAUSED", "PLAYING"):
            if command in ("play", "pause"):
                view = view.model_copy(update={"status": "PLAYING" if command == "play" else "PAUSED"})
            else:
                view = view.model_copy(update={"speed": 2 if command == "speed_2" else 1})
        self.view = view
        return view


@dataclass
class _ReplayEntry:
    replay: TimedReplay
    actor_id: str
    team_id: str | None


class ReplayObserver:
    """Per-actor timed replay sessions with a bounded LRU cap and strict team/actor isolation."""
    MAX_SESSIONS = 16
    _MAX_HISTORY = 256

    def __init__(
        self,
        historical: ReplaySource | None = None,
        clock: Callable[[], float] = time.monotonic,
        *,
        max_sessions: int = MAX_SESSIONS,
    ):
        self.historical = historical
        self.clock = clock
        self.max_sessions = max_sessions
        self._sessions: OrderedDict[tuple[str, str], _ReplayEntry] = OrderedDict()
        self._active_by_actor: dict[str, str] = {}
        self._session_meta: OrderedDict[str, tuple[str, str | None]] = OrderedDict()
        self.lock = Lock()

    def close(self):
        with self.lock:
            for entry in self._sessions.values():
                entry.replay.close()
            self._sessions.clear()
            self._active_by_actor.clear()
            self._session_meta.clear()

    def routes(self, authenticator: StaffAuthenticator | None = None):
        auth = authenticator or StaffAuthenticator.local_loopback()
        router = APIRouter(prefix="/v1/retrospective/replay")

        def actor_key(principal: StaffPrincipal) -> str:
            return "local-loopback" if principal.auth_mode == "LOCAL_LOOPBACK" else principal.actor_id

        def team_key(principal: StaffPrincipal) -> str | None:
            return principal.team_id if principal.auth_mode != "LOCAL_LOOPBACK" else None

        @router.post("", status_code=201, response_model=TimedReplayView)
        def start(body: StartTimedReplay, request: Request):
            principal = auth.require_principal(request)
            require_operation(principal, "workspace.retrospective_write")
            source = FICTION if body.source == "SYNTHETIC" else self.historical
            if source is None:
                raise DomainError("SOURCE_UNAVAILABLE", "Start the admitted local source-coaching server.", 503)
            actor = actor_key(principal)
            owner_team = team_key(principal)
            with self.lock:
                prev_sid = self._active_by_actor.get(actor)
                if prev_sid is not None:
                    prev_entry = self._sessions.pop((actor, prev_sid), None)
                    if prev_entry is not None:
                        prev_entry.replay.close()
                while len(self._sessions) >= self.max_sessions:
                    (evicted_actor, evicted_sid), evicted = self._sessions.popitem(last=False)
                    evicted.replay.close()
                    if self._active_by_actor.get(evicted_actor) == evicted_sid:
                        del self._active_by_actor[evicted_actor]
                replay = TimedReplay(source, self.clock)
                sid = replay.view.session_id
                self._sessions[(actor, sid)] = _ReplayEntry(replay=replay, actor_id=actor, team_id=owner_team)
                self._active_by_actor[actor] = sid
                self._session_meta[sid] = (actor, owner_team)
                self._session_meta.move_to_end(sid)
                while len(self._session_meta) > self._MAX_HISTORY:
                    self._session_meta.popitem(last=False)
                return replay.read()

        def current(session: str, principal: StaffPrincipal, command: PlaybackCommand | None = None):
            caller = actor_key(principal)
            with self.lock:
                meta = self._session_meta.get(session)
                if meta is None:
                    raise DomainError("NOT_FOUND", "Replay session not found.", 404)
                owner_actor, owner_team = meta
                require_team_access(principal, owner_team)
                if caller != owner_actor and (command is not None or principal.role != "VIEWER"):
                    raise DomainError(
                        "FORBIDDEN_ACTOR",
                        "This replay session belongs to another user.",
                        403,
                        "Start your own timed replay session.",
                    )
                key = (owner_actor, session)
                entry = self._sessions.get(key)
                if entry is None:
                    raise DomainError("SESSION_REPLACED", "Open a new replay session.", 409)
                self._sessions.move_to_end(key)
                return entry.replay.read(command)

        @router.get("/{session}", response_model=TimedReplayView)
        def read(session: str, request: Request):
            principal = auth.require_principal(request)
            require_operation(principal, "workspace.read")
            return current(session, principal)

        @router.post("/{session}", response_model=TimedReplayView)
        def control(session: str, body: ControlTimedReplay, request: Request):
            principal = auth.require_principal(request)
            require_operation(principal, "workspace.retrospective_write")
            return current(session, principal, body.command)

        return router
