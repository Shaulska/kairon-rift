"""Single-user paced playback of a pinned archive, with prefix-only observer output."""
from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
import time
from uuid import uuid4

from fastapi import APIRouter
from pydantic import ValidationError

from .adapters.grid import GridArchiveReader
from .adapters.grid.coaching import AdmissionError, DraftHistory, observed_game, project_frame, require
from .adapters.grid.envelopes import GridReadError
from .adapters.grid.reconstruct import GridStateReducer, ReconstructionError
from .domain import DomainError
from .http_models import (ControlTimedReplay, PlaybackCommand, ReplaySourceMode, RetrospectiveFrame,
                          StartTimedReplay, TimedReplayView)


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


_FIXTURE = "fixtures/synthetic/timed_replay.jsonl"
FICTION = ReplaySource("SYNTHETIC", Path(__file__).resolve().parents[2] / _FIXTURE, _FIXTURE,
                       "5404195c8932f71fd169ab4ea2fbad0c23be516b",
                       "bcb18b3389288184dd663c5f4b8fb802e63743d7f1b8ec8dbb72db5184969980",
                       "offline-rehearsal", 1)


def projected_prefixes(source: ReplaySource) -> Iterator[tuple[int, RetrospectiveFrame | None]]:
    reader = GridArchiveReader(source.path, source.revision, source.logical_path)
    reducer = GridStateReducer(source.series, source.revision, source.logical_path)
    history = DraftHistory()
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
                    frame = None
                if segment == 1 and kind in ("team-picked-character", "team-banned-character"):
                    history.observe(event)
                if kind == "series-ended-game" and event.get("includesFullState") is True:
                    target = event.get("target", {})
                    if target.get("type") == "game" and event["seriesState"].get("valid") is True:
                        completion = target.get("id")

            witness = source.admitted.get(line) if source.admitted is not None else None
            fictional_update = source.mode == "SYNTHETIC" and bool(history.games) and bool(events)
            if segment == 1 and (witness is not None or fictional_update):
                number = witness.map_number if witness else max(history.games)
                snapshot = reducer.snapshot()
                require(not snapshot["warnings"], "UNRESOLVED_SOURCE_WARNING")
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
                    yield line, frame
                    continue
                else:
                    label = "In game" if game.get("started") else "Draft in progress"
                candidate = project_frame(snapshot, history, number, label, line, confirmed_winner=winner_id)
                if witness:
                    require(candidate == witness, "ADMITTED_FRAME_MISMATCH")
                frame = candidate
            yield line, frame
    require(reader.stats.completed, "SOURCE_FILE_INCOMPLETE")


class TimedReplay:
    """One physical line per virtual tick. No reader activity while paused."""
    def __init__(self, source: ReplaySource, clock: Callable[[], float] = time.monotonic):
        self.clock = clock
        self.rate = source.lines_per_second
        self.stream = projected_prefixes(source)
        self.anchor = clock()
        self.fraction = 0.0
        self.view = TimedReplayView(session_id=uuid4().hex, source=source.mode, mode="REPLAY",
            perspective="RETROSPECTIVE_OBSERVER" if source.mode == "HISTORICAL" else "FICTIONAL_OBSERVER",
            availability="VIRTUAL_FILE_ORDER", source_revision=source.revision, source_file_sha256=source.sha256,
            cursor=0, speed=1, status="PAUSED", error=None, frame=None)

    def close(self):
        self.stream.close()

    def read(self, command: PlaybackCommand | None = None) -> TimedReplayView:
        view = self.view
        now = self.clock()
        if view.status == "PLAYING":
            ticks = self.fraction + (now - self.anchor) * self.rate * view.speed
            self.fraction = ticks % 1
            # A sleeping tab resumes with at most one bounded batch. No lines are skipped.
            try:
                for _ in range(min(int(ticks), 64)):
                    cursor, frame = next(self.stream)
                    view = view.model_copy(update={"cursor": cursor, "frame": frame})
            except StopIteration:
                view = view.model_copy(update={"status": "EOF"})
            except (GridReadError, ReconstructionError, AdmissionError, ValidationError,
                    KeyError, TypeError, IndexError, AttributeError) as exc:
                self.close()
                code = str(exc) if isinstance(exc, AdmissionError) else getattr(exc, "code", "INVALID_PROJECTION")
                view = view.model_copy(update={"status": "ERROR", "error": code})
        self.anchor = now
        if command and view.status in ("PAUSED", "PLAYING"):
            if command in ("play", "pause"):
                view = view.model_copy(update={"status": "PLAYING" if command == "play" else "PAUSED"})
            else:
                view = view.model_copy(update={"speed": 2 if command == "speed_2" else 1})
        self.view = view
        return view


class ReplayObserver:
    """The loopback workspace owns one active reader. A fresh session supersedes it."""
    def __init__(self, historical: ReplaySource | None = None, clock: Callable[[], float] = time.monotonic):
        self.historical = historical
        self.clock = clock
        self.active: TimedReplay | None = None
        self.lock = Lock()

    def close(self):
        with self.lock:
            if self.active:
                self.active.close()
                self.active = None

    def routes(self):
        router = APIRouter(prefix="/v1/retrospective/replay")

        @router.post("", status_code=201, response_model=TimedReplayView)
        def start(body: StartTimedReplay):
            source = FICTION if body.source == "SYNTHETIC" else self.historical
            if source is None:
                raise DomainError("SOURCE_UNAVAILABLE", "Start the admitted local source-coaching server.", 503)
            with self.lock:
                if self.active:
                    self.active.close()
                self.active = TimedReplay(source, self.clock)
                return self.active.read()

        def current(session: str, command: PlaybackCommand | None = None):
            with self.lock:
                if self.active is None or session != self.active.view.session_id:
                    raise DomainError("SESSION_REPLACED", "Open a new replay session.", 409)
                return self.active.read(command)

        @router.get("/{session}", response_model=TimedReplayView)
        def read(session: str):
            return current(session)

        @router.post("/{session}", response_model=TimedReplayView)
        def control(session: str, body: ControlTimedReplay):
            return current(session, body.command)

        return router
