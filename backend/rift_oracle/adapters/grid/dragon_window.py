"""Direct, prefix-only retrospective team/map evidence for KR-GRID-01 v3."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from math import isfinite
from typing import Literal

WINDOW_START = 300
CUTOFF = 600
MAX_GAP = 30


def is_dragon(kind):
    return isinstance(kind, str) and (kind in {"slayDragon", "slayElderDragon"}
                                      or (kind.startswith("slay") and kind.endswith("Drake")))


def is_dragon_action(kind, prefix):
    return kind.startswith(prefix) and is_dragon(kind.removeprefix(prefix))


@dataclass(frozen=True)
class DragonResult:
    label: Literal["YES", "NO", "UNKNOWN"]
    reason: str
    outcome_seconds: float | None = None
    available_line: int | None = None
    witness_seconds: float | None = None


@dataclass
class _Team:
    positive: DragonResult | None = None
    negative: DragonResult | None = None
    counts: dict[str, int] = field(default_factory=dict)
    conflict: str | None = None
    uncertain: str | None = None
    witness_order: str | None = None
    blocked_witness: str | None = None


class DragonWindow:
    """One selected map in one admitted session. Apply source events in physical order."""

    def __init__(self, game_id, team_ids, *, cutoff_seconds=CUTOFF):
        if len(team_ids) != 2 or len(set(team_ids)) != 2 or not all(team_ids):
            raise ValueError("TWO_DISTINCT_TEAM_IDS_REQUIRED")
        if type(cutoff_seconds) is not int or cutoff_seconds < 0:
            raise ValueError("NONNEGATIVE_INTEGER_CUTOFF_REQUIRED")
        self.cutoff_seconds = cutoff_seconds
        # At early custom cutoffs, require the full observable clock interval from zero.
        self.window_start = WINDOW_START if cutoff_seconds > WINDOW_START else 0
        self.game_id = game_id
        self.teams = {team_id: _Team() for team_id in team_ids}
        self._capture_ids = {}
        self._last_clock = None
        self._window_clocks = set()
        self._before_window = None
        self._after_window = None
        self.cutoff_line = None
        self._invalid = None
        self._first_full_seen = False
        self._ambiguous_order = None
        self._witness_rollback = False
        self.reached_cutoff = False

    @property
    def max_gap(self):
        if self._before_window is None or self._after_window is None:
            return None
        points = sorted({self._before_window, self._after_window} | self._window_clocks)
        return max((b - a for a, b in zip(points, points[1:])), default=0)

    def covered_through(self, seconds):
        """Test the registered maximum gap up to a clock already present in this prefix."""
        if self._before_window is None or seconds not in self._window_clocks:
            return False
        points = sorted({self._before_window} | {s for s in self._window_clocks if s <= seconds})
        return all(b - a <= MAX_GAP for a, b in zip(points, points[1:]))

    def observe(self, event, line):
        state = event.get("seriesState") or {}
        games = state.get("games") or ()
        matches = [g for g in games if g.get("id") == self.game_id]
        kind = event.get("type", "")
        undo = is_dragon_action(kind, "player-!completed-")
        reverted = event.get("revertedEventId")
        if undo and reverted in self._capture_ids:
            self.teams[self._capture_ids[reverted]].conflict = "DRAGON_REVERSAL"
        if not matches:
            return
        if len(matches) != 1 or state.get("valid") is False:
            self._invalid = "INVALID_MAP_OR_SESSION"
            return
        game = matches[0]
        if game.get("started") is False:
            return
        raw_clock = (game.get("clock") or {}).get("currentSeconds")
        seconds = raw_clock if type(raw_clock) in (int, float) and isfinite(raw_clock) and raw_clock >= 0 else None
        if seconds is not None:
            if self._last_clock is not None and seconds < self._last_clock:
                if seconds <= self.cutoff_seconds:
                    self._invalid = "RELEVANT_CLOCK_ROLLBACK"
                elif not self._first_full_seen:
                    self._witness_rollback = True
            self._last_clock = seconds
            self.reached_cutoff |= seconds >= self.cutoff_seconds
            if seconds <= self.window_start:
                self._before_window = seconds
            if seconds <= self.cutoff_seconds:
                self.cutoff_line = line
            if seconds >= self.cutoff_seconds and self._after_window is None:
                self._after_window = seconds
            if self.window_start <= seconds <= self.cutoff_seconds:
                self._window_clocks.add(seconds)
        capture = is_dragon_action(kind, "player-completed-")
        actor = (event.get("actor") or {}).get("state") or {}
        actor_id = actor.get("teamId") if len(games) == 1 else None
        participant = self.teams.get(actor_id)
        if undo and reverted not in self._capture_ids:
            for team in ([participant] if participant else self.teams.values()):
                team.conflict = "DRAGON_REVERSAL"
        if capture:
            if participant is not None and event.get("id") is not None:
                self._capture_ids[event["id"]] = actor_id
            if seconds is None:
                self._ambiguous_order = "DRAGON_COUNT_TIMING_UNRESOLVED"
            if seconds is not None and seconds > self.cutoff_seconds:
                if participant is None:
                    self._ambiguous_order = "POST_CUTOFF_CAPTURE_BEFORE_WITNESS"
                else:
                    participant.witness_order = "POST_CUTOFF_CAPTURE_BEFORE_WITNESS"
            elif participant is None:
                for team in self.teams.values():
                    team.uncertain = "DRAGON_ATTRIBUTION_UNKNOWN"
            elif seconds is None:
                participant.uncertain = "DRAGON_TIME_UNKNOWN"
            else:
                participant.positive = participant.positive or DragonResult("YES", "ATTRIBUTED_EVENT", seconds, line)

        entries = game.get("teams") or ()
        team_ids = [t.get("id") for t in entries]
        if len(team_ids) != len(set(team_ids)):
            self._invalid = "AMBIGUOUS_GAME_TEAMS"
            return
        full = (event.get("includesFullState") is True and state.get("valid") is True
                and set(team_ids) == self.teams.keys())
        witnesses = []
        for entry in entries:
            team = self.teams.get(entry.get("id"))
            if team is None:
                continue
            objectives = entry.get("objectives")
            if not isinstance(objectives, (list, tuple)):
                continue
            counters = {}
            complete = True
            for obj in objectives:
                if not isinstance(obj, Mapping) or not isinstance(obj.get("type"), str):
                    complete = False
                    continue
                objective = obj["type"]
                if not is_dragon(objective):
                    continue
                n = obj.get("completionCount")
                if type(n) is not int or n < 0 or objective in counters:
                    team.conflict = "INVALID_DRAGON_COUNTER"
                    complete = False
                    continue
                counters[objective] = n
            positive = any(counters.values())
            if positive and seconds is None:
                team.uncertain = "DRAGON_TIME_UNKNOWN"
            if positive and seconds is not None and seconds <= self.cutoff_seconds:
                team.positive = team.positive or DragonResult("YES", "TYPED_CUMULATIVE_COUNT", seconds, line)
            if seconds is not None and seconds > self.cutoff_seconds and any(
                n > team.counts.get(key, 0) for key, n in counters.items()
            ):
                # The time of an observed cumulative count need not be the capture time.
                team.witness_order = team.witness_order or "DRAGON_COUNT_TIMING_UNRESOLVED"
            if full and complete and not positive and any(team.counts.values()):
                team.conflict = "DRAGON_COUNTER_CONFLICT"
            if any(n < team.counts.get(key, 0) for key, n in counters.items()):
                team.conflict = "DRAGON_COUNTER_CONFLICT"
            if team.positive and (counters.get("slayDragon") == 0 or (full and complete and not positive)):
                team.conflict = "DRAGON_COUNTER_CONFLICT"
            team.counts.update(counters)
            # A newly observed total covers all cumulative subtype counts, including Elder.
            if "slayDragon" in counters and counters["slayDragon"] < sum(
                n for kind, n in team.counts.items() if kind != "slayDragon"
            ):
                team.conflict = "DRAGON_COUNTER_CONFLICT"
            if full and complete:
                witnesses.append((team, positive))

        # Finish this event for both teams before accepting its full snapshot.
        if full and seconds is not None and seconds >= self.cutoff_seconds and not self._first_full_seen:
            self._first_full_seen = True
            if self.max_gap is None or self.max_gap > MAX_GAP:
                return
            for team, positive in witnesses:
                reason = "WITNESS_CLOCK_ROLLBACK" if self._witness_rollback else (self._ambiguous_order or team.witness_order)
                if reason:
                    team.blocked_witness = reason
                elif not positive and team.negative is None:
                    team.negative = DragonResult("NO", "AUTHORITATIVE_FULL_STATE", self.cutoff_seconds, line, seconds)

    def result(self, team_id):
        team = self.teams[team_id]
        if self._invalid or team.conflict:
            return DragonResult("UNKNOWN", self._invalid or team.conflict)
        if team.positive:
            return team.positive
        if team.uncertain:
            return DragonResult("UNKNOWN", team.uncertain)
        if team.negative:
            return team.negative
        if not self.reached_cutoff:
            return DragonResult("UNKNOWN", "CUTOFF_NOT_REACHED")
        if self.max_gap is None or self.max_gap > MAX_GAP:
            return DragonResult("UNKNOWN", "OBSERVATION_GAP")
        return DragonResult("UNKNOWN", team.blocked_witness or "NO_AUTHORITATIVE_WITNESS")
