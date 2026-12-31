# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Stage 5 real-telemetry Plan Monitor engine, 10 s / 2 s downsampling, and PA37 perspective isolation.

Consumes MacroExtractor (backend/rift_oracle/adapters/grid/macro_extract.py) uniformly over:
- SYNTHETIC_FIXTURE (default): deterministic synthetic GRID-schema stream exercising all 4 Stage 5 cases
- LOCAL_GRID_ARCHIVE (optional): pinned external .jsonl.zst archive strictly prefix-bounded, zero raw IDs leaked.
"""
from __future__ import annotations

from contextlib import closing
from copy import deepcopy
import csv
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import io
import json
import math
from pathlib import Path
import threading
from typing import Any

from rift_contracts.models import Perspective

from .adapters.grid import GridArchiveReader
from .adapters.grid.macro_extract import MacroExtractor, OBSERVED, SPATIAL, VISIBILITY
from . import assessment
from .tactical_ruleset import clock, objective_seconds
from .domain import DomainError, PREPARATION_MS, READY_BY_MS, context_reference, current_context, river_clearance, team_clearance, team_deadline_known
from .fixture import TEAM_IDS, disclosed_outcome, is_manual, staff_team, team_ids_for, team_timer
from .plan_monitor_models import (
    AdaptationAlternative,
    M08DynamicWinAbstention,
    MacroTimingWindow,
    MonitorDetailFrame,
    MonitorDetailNpc,
    MonitorDetailPlayer,
    MonitorEpisodeMark,
    MonitorLaterCorrection,
    MonitorMarkEvidence,
    MonitorOverviewBin,
    MonitorPrerequisite,
    MonitorSourceMode,
    MonitorWindowDetailResponse,
    PlanMonitorResponse,
)

MAX_DETAIL_SPAN_SECONDS = 120
SYNTHETIC_MAX_SECONDS = 1200
SYNTHETIC_STREAM_END_SECONDS = 720
SYNTHETIC_EARLIEST_SECONDS = 540
SYNTHETIC_LATEST_START_SECONDS = 590
SYNTHETIC_READY_DEADLINE_SECONDS = 650
SYNTHETIC_REVERSAL_SECONDS = 610
SYNTHETIC_LOSS_SECONDS = 580
SYNTHETIC_INVALIDATED_SECONDS = 660

_RIVER_SECTORS = frozenset({"BOT_RIVER", "TOP_RIVER"})
_REHEARSAL = objective_seconds("fixture-2")
_GRUBS = _REHEARSAL["VOIDGRUBS"]
_SECOND_DRAKE = _REHEARSAL["SECOND_DRAGON"]
_GRUBS_FOCUS = f"Prioritize {clock(_GRUBS)} Void Grubs and upper-river plates before Second Drake."
_GRUBS_PREP = f"Jungle + Top in UPPER_PIT_PROXIMITY by {clock(_GRUBS - 15)} with wave priority."
_DRAKE_FOCUS = f"Prepare for Second Drake ({clock(_SECOND_DRAKE)}) at 08:40 with a Control Ward before river entry."
_PIT_ZONES = frozenset({"DRAGON_PIT_PROXIMITY", "UPPER_PIT_PROXIMITY"})
_REDACT_TAG = "OBSERVER_ONLY_REDACTED"

_SYNTHETIC_PLAYERS: dict[str, tuple[tuple[str, str], ...]] = {
    TEAM_IDS[0]: (
        ("aur-top", "TOP"),
        ("aur-jg", "JUNGLE"),
        ("aur-mid", "MID"),
        ("aur-bot", "BOT"),
        ("aur-sup", "SUPPORT"),
    ),
    TEAM_IDS[1]: (
        ("emb-top", "TOP"),
        ("emb-jg", "JUNGLE"),
        ("emb-mid", "MID"),
        ("emb-bot", "BOT"),
        ("emb-sup", "SUPPORT"),
    ),
}

_SAMPLE_MANIFEST_PATH = Path(__file__).resolve().parents[2] / "data_sources" / "grid_starter_sample_v1.json"


@dataclass(frozen=True)
class LocalArchiveSpec:
    archive_path: Path
    source_commit: str
    logical_path: str
    expected_sha256: str
    game_id: str
    team_ids: tuple[str, str]
    session_ordinal: int = 1
    max_seconds: int = 900


def _grid_event(
    seconds: int,
    teams: list[dict[str, Any]],
    *,
    kind: str = "grid-updated-state",
    eid: str,
    game_id: str,
    npcs: list[dict[str, Any]] | None = None,
    includes_full_state: bool = False,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    game_state: dict[str, Any] = {
        "id": game_id,
        "started": True,
        "valid": True,
        "clock": {"currentSeconds": seconds},
        "teams": teams,
    }
    if npcs is not None:
        game_state["nonPlayerCharacters"] = npcs
    payload: dict[str, Any] = {
        "type": kind,
        "id": eid,
        "seriesState": {"valid": True, "games": [game_state]},
    }
    if includes_full_state:
        payload["includesFullState"] = True
    if extra:
        payload.update(extra)
    return payload


def _player_positions_at(seconds: int) -> dict[str, dict[str, int]]:
    # Base lane positions on Summoner's Rift coordinates.
    coords: dict[str, dict[str, int]] = {
        "aur-top": {"x": 1100, "y": 11800},
        "aur-jg": {"x": 4200, "y": 6200},
        "aur-mid": {"x": 7400, "y": 7400},
        "aur-bot": {"x": 13200, "y": 1900},
        "aur-sup": {"x": 12900, "y": 2100},
        "emb-top": {"x": 2200, "y": 13400},
        "emb-jg": {"x": 5000, "y": 10400},
        "emb-mid": {"x": 7800, "y": 7800},
        "emb-bot": {"x": 13500, "y": 2400},
        "emb-sup": {"x": 13100, "y": 2500},
    }
    if _GRUBS - 10 <= seconds <= _GRUBS + 16:
        coords["aur-jg"] = {"x": 5050, "y": 10300}  # UPPER_PIT_PROXIMITY (Void Grubs trade)
        coords["emb-jg"] = {"x": 4980, "y": 10420}
    elif 536 <= seconds <= 572:
        # Case 1: OPEN window — allied jungler & support control bot river / dragon pit.
        coords["aur-jg"] = {"x": 9850, "y": 4400}  # DRAGON_PIT_PROXIMITY + BOT_RIVER
        coords["aur-sup"] = {"x": 9600, "y": 4700}  # BOT_RIVER
        coords["aur-mid"] = {"x": 8600, "y": 5900}  # BOT_RIVER approach
        coords["emb-jg"] = {"x": 5000, "y": 10400}  # UPPER_PIT_PROXIMITY (cross-map)
    elif 586 <= seconds <= 590:
        coords["aur-jg"] = {"x": 9700, "y": 4600}
        coords["aur-sup"] = {"x": 9500, "y": 4800}
    elif _SECOND_DRAKE <= seconds <= 656:
        # Enemy contests pit while Aurora pulls back toward mid/bot lane.
        coords["emb-jg"] = {"x": 9840, "y": 4420}
        coords["emb-sup"] = {"x": 9650, "y": 4680}
        coords["aur-jg"] = {"x": 7400, "y": 7400}
        coords["aur-sup"] = {"x": 12400, "y": 2600}
    return coords


def build_synthetic_macro_events(game_no: int = 1) -> tuple[str, tuple[str, str], list[dict[str, Any]]]:
    """Build deterministic GRID-schema events exercising all 4 Stage 5 cases through MacroExtractor."""
    game_id = f"syn-macro-map-{game_no}"
    ally_team, enemy_team = TEAM_IDS[0], TEAM_IDS[1]
    events: list[dict[str, Any]] = []
    seq = 0

    for seconds in range(0, SYNTHETIC_STREAM_END_SECONDS + 1, 2):
        # Case 2a: intentional spatial telemetry gap in [574, 584] before 09:50 start deadline.
        in_spatial_gap = 574 <= seconds <= 584

        ally_grubs = 1 if seconds >= _GRUBS + 4 else 0
        enemy_grubs = 2 if seconds >= _GRUBS + 8 else (1 if seconds >= _GRUBS else 0)
        enemy_drakes = 1 if seconds >= 656 else 0

        ally_objs = [
            {"type": "slayVoidGrub", "completionCount": ally_grubs},
            {"type": "slayDragon", "completionCount": int(seconds >= _REHEARSAL["FIRST_DRAGON"])},
        ]
        enemy_objs = [
            {"type": "slayVoidGrub", "completionCount": enemy_grubs},
            {"type": "slayDragon", "completionCount": enemy_drakes},
        ]

        coords = _player_positions_at(seconds)
        teams_payload: list[dict[str, Any]] = []
        for tid, objs in ((ally_team, ally_objs), (enemy_team, enemy_objs)):
            players_payload: list[dict[str, Any]] = []
            for idx, (pid, _role) in enumerate(_SYNTHETIC_PLAYERS[tid]):
                p_row: dict[str, Any] = {"id": pid}
                if not in_spatial_gap:
                    p_row["position"] = coords[pid]
                    p_row["money"] = 500 + seconds * 3 + idx * 40
                    p_row["netWorth"] = 500 + seconds * 6 + idx * 120
                    p_row["visionScore"] = round(seconds / 45.0 + (2.0 if pid.endswith("-sup") else 0.0), 1)
                players_payload.append(p_row)
            team_row: dict[str, Any] = {
                "id": tid,
                "objectives": objs,
                "players": players_payload,
            }
            if not in_spatial_gap:
                team_row["money"] = 2500 + seconds * 15
                team_row["netWorth"] = 2500 + seconds * 30
                team_row["visionScore"] = round(seconds / 10.0, 1)
            teams_payload.append(team_row)

        # The rehearsal assumes an immediate first clear. Its second pit window
        # stays at 09:00-10:00, with the observed capture at 10:56.
        if seconds < _SECOND_DRAKE:
            spawn = _REHEARSAL["FIRST_DRAGON"] if seconds < _REHEARSAL["FIRST_DRAGON"] else _SECOND_DRAKE
            drake_npc = {
                "id": "oceanDrake",
                "alive": False,
                "respawnClock": {"currentSeconds": spawn - seconds, "ticking": True, "ticksBackwards": True},
                "position": {"x": 9850, "y": 4400},
            }
        elif seconds < 656:
            drake_npc = {
                "id": "oceanDrake",
                "alive": True,
                "respawnClock": {"currentSeconds": 0, "ticking": False, "ticksBackwards": True},
                "position": {"x": 9850, "y": 4400},
            }
        else:
            drake_npc = {
                "id": "oceanDrake",
                "alive": False,
                "respawnClock": {"currentSeconds": max(0, 300 - (seconds - 656)), "ticking": True, "ticksBackwards": True},
                "position": {"x": 9850, "y": 4400},
            }
        npcs_payload = [drake_npc]

        seq += 1
        events.append(
            _grid_event(
                seconds,
                teams_payload,
                eid=f"syn-state-{game_no}-{seq}",
                game_id=game_id,
                npcs=npcs_payload,
                includes_full_state=(seconds in (360, 480, 540, 580, 600, 610, 660, 720)),
            )
        )

        # Objective kills, pre-objective Control Ward purchase, ultimate proxy, and late !-reversal.
        if seconds == _GRUBS:
            events.append(
                _grid_event(
                    seconds,
                    teams_payload,
                    kind="player-completed-slayVoidGrub",
                    eid="syn-grub-emb-1",
                    game_id=game_id,
                    extra={"actor": {"id": "emb-jg", "state": {"teamId": enemy_team}}},
                )
            )
        elif seconds == _GRUBS + 4:
            events.append(
                _grid_event(
                    seconds,
                    teams_payload,
                    kind="player-completed-slayVoidGrub",
                    eid="syn-grub-aur-1",
                    game_id=game_id,
                    extra={"actor": {"id": "aur-jg", "state": {"teamId": ally_team}}},
                )
            )
        elif seconds == _GRUBS + 8:
            events.append(
                _grid_event(
                    seconds,
                    teams_payload,
                    kind="player-completed-slayVoidGrub",
                    eid="syn-grub-emb-2",
                    game_id=game_id,
                    extra={"actor": {"id": "emb-jg", "state": {"teamId": enemy_team}}},
                )
            )
        elif seconds == 510:
            events.append(
                _grid_event(
                    seconds,
                    teams_payload,
                    kind="player-used-ability",
                    eid="syn-emb-ult-510",
                    game_id=game_id,
                    extra={
                        "actor": {"id": "emb-sup", "state": {"teamId": enemy_team}},
                        "target": {"id": "ember-engage-r"},
                    },
                )
            )
        elif seconds == 520:
            events.append(
                _grid_event(
                    seconds,
                    teams_payload,
                    kind="player-purchased-item",
                    eid="syn-cw-520",
                    game_id=game_id,
                    extra={
                        "actor": {"id": "aur-sup", "state": {"teamId": ally_team}},
                        "target": {"state": {"name": "Control Ward"}},
                    },
                )
            )
        elif seconds == SYNTHETIC_REVERSAL_SECONDS:
            # Case 3: Late !-reversal retracting the 08:40 Control Ward purchase proxy.
            events.append(
                _grid_event(
                    seconds,
                    teams_payload,
                    kind="player-!purchased-item",
                    eid="syn-cw-rev-610",
                    game_id=game_id,
                    extra={"revertedEventId": "syn-cw-520"},
                )
            )
        elif seconds == 656:
            events.append(
                _grid_event(
                    seconds,
                    teams_payload,
                    kind="player-completed-slayOceanDrake",
                    eid="syn-drake-emb-656",
                    game_id=game_id,
                    extra={"actor": {"id": "emb-jg", "state": {"teamId": enemy_team}}},
                )
            )

    return game_id, (ally_team, enemy_team), events


def _synthetic_role_lookup(team_id: str, player_id: str, _seconds: float, _line: int) -> dict[str, Any]:
    for pid, role in _SYNTHETIC_PLAYERS.get(team_id, ()):
        if pid == player_id:
            return {"role": role, "available_line": 1}
    return {}


def filter_for_perspective(
    snapshot: dict[str, Any],
    perspective: Perspective | dict[str, Any],
) -> tuple[dict[str, Any], list[str]]:
    """Enforce PA37 perspective isolation on a MacroExtractor snapshot.

    In TEAM perspective, strip/redact all observer-only enemy coordinates, economy,
    ward purchases, ultimate casts, and unseen NPC respawn timers so observer-only
    information can never enter team advice or exports.
    """
    validated = Perspective.model_validate(perspective)
    filtered = deepcopy(snapshot)
    if validated.kind == "OBSERVER":
        filtered["perspective"] = validated.model_dump(mode="json")
        filtered["redacted_observer_fields"] = []
        return filtered, []

    ally_team = validated.team_id
    redacted: set[str] = set()

    for frame in filtered.get("frames", ()):
        kept_teams = []
        for team_row in frame.get("teams", ()):
            if team_row.get("team_id") == ally_team:
                kept_teams.append(team_row)
            else:
                redacted.add(f"enemy_team_economy:{_REDACT_TAG}")
        frame["teams"] = kept_teams

        for player_row in frame.get("players", ()):
            if player_row.get("team_id") != ally_team:
                obs = player_row.get("observed_at")
                for field_name in ("position", "sector", "pit_proximity", "money", "netWorth", "visionScore"):
                    if field_name in player_row and player_row[field_name] is not None:
                        redacted.add(f"enemy_player_coordinates:{_REDACT_TAG}")
                    if field_name in player_row:
                        player_row[field_name] = None
                    if isinstance(obs, dict):
                        obs.pop(field_name, None)
                    player_row.setdefault("reasons", {})[field_name] = _REDACT_TAG
                if "observed_at" in player_row and not isinstance(obs, dict):
                    player_row["observed_at"] = None
                player_row["redaction_status"] = _REDACT_TAG

        for npc_row in frame.get("npcs", ()):
            # Observer-only NPC timers/positions are not guaranteed team-visible.
            if any(npc_row.get(k) is not None for k in ("alive", "respawnClock", "position")):
                redacted.add(f"unseen_npc_timers:{_REDACT_TAG}")
            obs = npc_row.get("observed_at")
            for field_name in ("alive", "respawnClock", "position"):
                if field_name in npc_row:
                    npc_row[field_name] = None
                if isinstance(obs, dict):
                    obs.pop(field_name, None)
                npc_row.setdefault("reasons", {})[field_name] = _REDACT_TAG
            if "observed_at" in npc_row and not isinstance(obs, dict):
                npc_row["observed_at"] = None
            npc_row["redaction_status"] = _REDACT_TAG

        frame["visibility_basis"] = _REDACT_TAG
        frame["visibility"] = _REDACT_TAG

    kept_wards = []
    for purchase in filtered.get("ward_purchases", ()):
        if purchase.get("team_id") == ally_team:
            kept_wards.append(purchase)
        else:
            redacted.add(f"enemy_ward_purchases:{_REDACT_TAG}")
    filtered["ward_purchases"] = kept_wards

    filtered["reversed_purchases"] = [
        item for item in filtered.get("reversed_purchases", ()) if item.get("team_id") == ally_team
    ]
    if "reversed_purchase_teams" in filtered:
        raw_rev_teams = [t for t in (filtered.get("reversed_purchase_teams") or ()) if isinstance(t, str)]
        enemy_rev_teams = [t for t in raw_rev_teams if t != ally_team]
        ally_rev_teams = [t for t in raw_rev_teams if t == ally_team]
        if enemy_rev_teams:
            redacted.add(f"enemy_ward_purchases:{_REDACT_TAG}")
        filtered["reversed_purchase_teams"] = ally_rev_teams
        if not ally_rev_teams and isinstance(filtered.get("reasons"), list):
            filtered["reasons"] = [r for r in filtered["reasons"] if r != "REVERSED_PURCHASE"]

    kept_casts = []
    for cast in filtered.get("ultimate_casts", ()):
        if cast.get("team_id") == ally_team:
            kept_casts.append(cast)
        else:
            redacted.add(f"enemy_ultimate_casts:{_REDACT_TAG}")
    filtered["ultimate_casts"] = kept_casts

    redacted_list = sorted(redacted)
    filtered["perspective"] = validated.model_dump(mode="json")
    filtered["visibility_basis"] = _REDACT_TAG
    filtered["visibility"] = _REDACT_TAG
    filtered["redacted_observer_fields"] = redacted_list
    return filtered, redacted_list


def _latest_drake_npc(frames: list[dict[str, Any]]) -> dict[str, Any] | None:
    for frame in reversed(frames):
        for npc in frame.get("npcs", ()):
            nid = npc.get("npc_id", "")
            if isinstance(nid, str) and nid.endswith("Drake"):
                return {**npc, "frame_seconds": frame.get("seconds")}
    return None


def _friendly_objective_count(snapshot: dict[str, Any], family: str, team_id: str) -> int | None:
    entry = snapshot.get("objectives", {}).get(family, {}).get(team_id)
    if not isinstance(entry, dict):
        return None
    if entry.get("count") is not None:
        return int(entry["count"])
    times = entry.get("times") or []
    return len(times) if times else None


def _objective_count_at(snapshot: dict[str, Any], family: str, team_id: str, sec: int) -> int | None:
    """Compute cumulative objective count strictly from events observed at t <= sec (AS_KNOWN_THEN)."""
    entry = snapshot.get("objectives", {}).get(family, {}).get(team_id)
    if not isinstance(entry, dict):
        return None
    times = entry.get("times")
    if isinstance(times, list) and times:
        return sum(1 for t in times if isinstance(t, (int, float)) and t <= sec)
    if entry.get("count") is not None and sec >= int(snapshot.get("cutoff_seconds", 0)):
        return int(entry["count"])
    return None


def _objective_allies(frame, team, objective):
    if objective == "DRAKE":
        river, pit = "BOT_RIVER", "DRAGON_PIT_PROXIMITY"
    elif objective in {"GRUBS", "HERALD", "BARON"}:
        river, pit = "TOP_RIVER", "UPPER_PIT_PROXIMITY"
    else:
        return set()
    return {p["player_id"] for p in frame.get("players", ())
            if p.get("player_id") and p.get("team_id") == team and p.get("alive") is not False
            and p.get("position") is not None and (p.get("sector") == river or p.get("pit_proximity") == pit)}


def _evaluate_window_at(
    snapshot: dict[str, Any],
    recent_frames: list[dict[str, Any]],
    *,
    as_of_seconds: int,
    ally_team: str,
    enemy_team: str,
    perspective: Perspective,
    plan_id: str | None,
    plan_version: int | None,
    window_id: str,
    fallback_text: str,
    sanitize_ids: bool = False,
) -> MacroTimingWindow:
    is_team_view = perspective.kind == "TEAM"
    spatial_vis = _REDACT_TAG if is_team_view else VISIBILITY

    # 1. Objective timer prerequisite (OBSERVED_OBJECTIVE from nonPlayerCharacters.*Drake)
    drake = _latest_drake_npc(recent_frames)
    earliest_ms = SYNTHETIC_EARLIEST_SECONDS * 1000
    latest_start_ms = SYNTHETIC_LATEST_START_SECONDS * 1000
    ready_deadline_ms = READY_BY_MS
    as_of_ms = as_of_seconds * 1000
    objective_name = "Ocean Drake"
    alive = False

    if drake is not None and drake.get("redaction_status") == _REDACT_TAG:
        timer_prereq = MonitorPrerequisite(
            prerequisite_id="objective_timer",
            label="Objective spawn timer",
            status="UNKNOWN",
            satisfied=False,
            required_for_window=True,
            evidence_basis=OBSERVED,
            visibility_basis=_REDACT_TAG,
            reason_code=_REDACT_TAG,
            detail="Unseen neutral objective respawn clock is redacted under TEAM perspective.",
            observed_at_seconds=None,
            evidence_ids=[],
        )
    elif drake is not None and (drake.get("alive") is not None or drake.get("respawnClock") is not None):
        raw_nid = drake.get("npc_id", "oceanDrake")
        objective_name = " ".join(
            part for part in (raw_nid[:-5].capitalize() if raw_nid.endswith("Drake") and len(raw_nid) > 5 else "First", "Drake") if part
        )
        alive = drake.get("alive") is True
        obs_sec = (drake.get("observed_at") or {}).get("alive" if alive else "respawnClock", {}).get("seconds")
        if obs_sec is None:
            obs_sec = drake.get("frame_seconds")
        clock = drake.get("respawnClock")
        respawn = clock if isinstance(clock, dict) else {}
        rem = respawn.get("currentSeconds")
        reason = None
        if obs_sec is None or not 0 <= as_of_seconds - obs_sec <= 2:
            alive = False
            reason = "OBJECTIVE_TIMER_UNOBSERVED"
        elif alive:
            t_status, t_sat = "UNMET", False
            t_detail = f"{objective_name} is alive. Preparation has ended."
        elif respawn.get("ticking") is not True or respawn.get("ticksBackwards") is not True:
            reason = "OBJECTIVE_TIMER_PAUSED_OR_INVALID"
        elif type(rem) not in (int, float) or not math.isfinite(rem) or rem < 0:
            reason = "OBJECTIVE_TIMER_UNOBSERVED"
        else:
            spawn_s = int(round((obs_sec if obs_sec is not None else as_of_seconds) + rem))
        if reason:
            t_status, t_sat = "UNKNOWN", False
            t_detail = f"No recent running countdown observed for {objective_name}."
        elif not alive:
            earliest_ms = max(0, (spawn_s - 60) * 1000)
            latest_start_ms = max(0, (spawn_s - 10) * 1000)
            ready_deadline_ms = (spawn_s + 50) * 1000
            t_sat = drake.get("alive") is not True and earliest_ms <= as_of_ms <= latest_start_ms
            t_status = "SATISFIED" if t_sat else "UNMET"
            if t_sat:
                t_detail = f"{objective_name} timer active ({spawn_s - as_of_seconds}s to spawn) within feasible start window."
            elif as_of_ms < earliest_ms:
                t_detail = f"{objective_name} preparation opens at {earliest_ms // 60000:02d}:{(earliest_ms // 1000) % 60:02d}."
            else:
                t_detail = f"Latest feasible start for {objective_name} has passed."
        timer_prereq = MonitorPrerequisite(
            prerequisite_id="objective_timer",
            label="Objective spawn timer",
            status=t_status,
            satisfied=t_sat,
            required_for_window=True,
            evidence_basis=OBSERVED,
            visibility_basis=VISIBILITY,
            reason_code=reason,
            detail=t_detail,
            observed_at_seconds=obs_sec,
            evidence_ids=[f"npc:{raw_nid}"],
        )
    else:
        timer_prereq = MonitorPrerequisite(
            prerequisite_id="objective_timer",
            label="Objective spawn timer",
            status="UNKNOWN",
            satisfied=False,
            required_for_window=True,
            evidence_basis=OBSERVED,
            visibility_basis=spatial_vis,
            reason_code="OBJECTIVE_TIMER_UNOBSERVED",
            detail="No authoritative Drake respawn clock observed at this cutoff.",
            observed_at_seconds=None,
            evidence_ids=[],
        )

    # 2. River / pit spatial proximity (OBSERVER_SPATIAL_PROXY + TEAM_VISION_UNKNOWN)
    observed_ally_frames = [
        frame for frame in recent_frames
        if any(
            p.get("team_id") == ally_team and p.get("position") is not None
            for p in frame.get("players", ())
        )
    ]
    if not observed_ally_frames:
        river_prereq = MonitorPrerequisite(
            prerequisite_id="river_pit_proximity",
            label="River & pit spatial presence",
            status="UNKNOWN",
            satisfied=False,
            required_for_window=True,
            evidence_basis=SPATIAL,
            visibility_basis=spatial_vis,
            reason_code="NO_SPATIAL_OBSERVATION_IN_BIN",
            detail="No allied 2 s position observations in the active bin; spatial setup cannot be verified.",
            observed_at_seconds=None,
            evidence_ids=[],
        )
    else:
        latest_frame = observed_ally_frames[-1]
        nearby = _objective_allies(latest_frame, ally_team, "DRAKE")
        spatial_ok = len(nearby) >= 2
        river_prereq = MonitorPrerequisite(
            prerequisite_id="river_pit_proximity",
            label="River & pit spatial presence",
            status="SATISFIED" if spatial_ok else "UNMET",
            satisfied=spatial_ok,
            required_for_window=True,
            evidence_basis=SPATIAL,
            visibility_basis=spatial_vis,
            reason_code=None,
            detail=(
                f"{len(nearby)} distinct allies in bot river or near Dragon pit "
                "(observer 2 s coordinate proxy; team vision remains unknown)."
            ),
            observed_at_seconds=latest_frame["seconds"],
            evidence_ids=[f"spatial-bin-{latest_frame['seconds']}s"],
        )

    # 3. Pre-objective Control Ward purchase proxy (OBSERVER_SPATIAL_PROXY + TEAM_VISION_UNKNOWN)
    def in_window(item):
        return (item.get("team_id") == ally_team and item.get("category") == "CONTROL_WARD"
                and max(0, as_of_seconds - 180) <= item.get("seconds", -1) <= as_of_seconds)

    ally_reversed_purchase = any(in_window(item) for item in snapshot.get("reversed_purchases", ()))
    ally_wards = [item for item in snapshot.get("ward_purchases", ()) if in_window(item)]
    if ally_wards:
        latest_ward = ally_wards[-1]
        ward_prereq = MonitorPrerequisite(
            prerequisite_id="control_ward_purchase_proxy",
            label="Pre-objective Control Ward purchase",
            status="SATISFIED",
            satisfied=True,
            required_for_window=True,
            evidence_basis=SPATIAL,
            visibility_basis=VISIBILITY,
            reason_code=None,
            detail=(
                f"{len(ally_wards)} allied Control Ward purchase(s) observed before objective "
                f"(latest at {int(latest_ward['seconds']) // 60:02d}:{int(latest_ward['seconds']) % 60:02d}); "
                "placement coordinates are unobserved."
            ),
            observed_at_seconds=latest_ward["seconds"],
            evidence_ids=[] if sanitize_ids else [f"ward-purchase-{int(latest_ward['seconds'])}s"],
        )
    elif ally_reversed_purchase:
        ward_prereq = MonitorPrerequisite(
            prerequisite_id="control_ward_purchase_proxy",
            label="Pre-objective Control Ward purchase",
            status="UNMET",
            satisfied=False,
            required_for_window=True,
            evidence_basis=SPATIAL,
            visibility_basis=VISIBILITY,
            reason_code="REVERSED_PURCHASE",
            detail="Prior Control Ward purchase was retracted by a source reversal (!purchased-item).",
            observed_at_seconds=None,
            evidence_ids=[],
        )
    else:
        ward_prereq = MonitorPrerequisite(
            prerequisite_id="control_ward_purchase_proxy",
            label="Pre-objective Control Ward purchase",
            status="UNMET",
            satisfied=False,
            required_for_window=True,
            evidence_basis=SPATIAL,
            visibility_basis=VISIBILITY,
            reason_code=None,
            detail="No allied pre-objective Control Ward purchase observed within the preparation window.",
            observed_at_seconds=None,
            evidence_ids=[],
        )

    # 4. Void Grubs trade status (OBSERVED_OBJECTIVE)
    ally_grubs = _friendly_objective_count(snapshot, "VOID_GRUB", ally_team)
    enemy_grubs = _friendly_objective_count(snapshot, "VOID_GRUB", enemy_team)
    if ally_grubs is not None or enemy_grubs is not None:
        grub_prereq = MonitorPrerequisite(
            prerequisite_id="void_grubs_trade",
            label="Void Grubs cross-map trade",
            status="SATISFIED",
            satisfied=True,
            required_for_window=False,
            evidence_basis=OBSERVED,
            visibility_basis=VISIBILITY,
            reason_code=None,
            detail=(
                f"Observed Void Grubs count: ally {ally_grubs if ally_grubs is not None else '?'} "
                f"vs opponent {enemy_grubs if enemy_grubs is not None else '?'}."
            ),
            observed_at_seconds=as_of_seconds,
            evidence_ids=["objective:VOID_GRUB"],
        )
    else:
        grub_prereq = MonitorPrerequisite(
            prerequisite_id="void_grubs_trade",
            label="Void Grubs cross-map trade",
            status="UNKNOWN",
            satisfied=False,
            required_for_window=False,
            evidence_basis=OBSERVED,
            visibility_basis=VISIBILITY,
            reason_code="NO_AUTHORITATIVE_CUTOFF_COUNT",
            detail="Void Grubs trade count is not yet observed at this cutoff.",
            observed_at_seconds=None,
            evidence_ids=[],
        )

    # 5. Ultimate (-r) cast proxy (OBSERVER_SPATIAL_PROXY + TEAM_VISION_UNKNOWN)
    if is_team_view:
        ult_prereq = MonitorPrerequisite(
            prerequisite_id="ultimate_cast_proxy",
            label="Enemy engage ultimate timing",
            status="UNKNOWN",
            satisfied=False,
            required_for_window=False,
            evidence_basis=SPATIAL,
            visibility_basis=_REDACT_TAG,
            reason_code=_REDACT_TAG,
            detail="Observer-only enemy ultimate casts are redacted under TEAM perspective.",
            observed_at_seconds=None,
            evidence_ids=[],
        )
    else:
        recent_enemy_ults = [
            cast for cast in snapshot.get("ultimate_casts", ())
            if cast.get("team_id") == enemy_team and max(0, as_of_seconds - 120) <= cast.get("seconds", -1) <= as_of_seconds
        ]
        if recent_enemy_ults:
            latest_ult = recent_enemy_ults[-1]
            ult_prereq = MonitorPrerequisite(
                prerequisite_id="ultimate_cast_proxy",
                label="Enemy engage ultimate timing",
                status="SATISFIED",
                satisfied=True,
                required_for_window=False,
                evidence_basis=SPATIAL,
                visibility_basis=VISIBILITY,
                reason_code=None,
                detail=(
                    f"Enemy ultimate cast proxy observed at "
                    f"{int(latest_ult['seconds']) // 60:02d}:{int(latest_ult['seconds']) % 60:02d} "
                    "(cooldown estimate unverified)."
                ),
                observed_at_seconds=latest_ult["seconds"],
                evidence_ids=[] if sanitize_ids else [f"ult-cast-{int(latest_ult['seconds'])}s"],
            )
        else:
            ult_prereq = MonitorPrerequisite(
                prerequisite_id="ultimate_cast_proxy",
                label="Enemy engage ultimate timing",
                status="UNKNOWN",
                satisfied=False,
                required_for_window=False,
                evidence_basis=SPATIAL,
                visibility_basis=VISIBILITY,
                reason_code="NO_ULTIMATE_CAST_OBSERVED",
                detail="No recent enemy ultimate (-r) cast observed within the last 120 s.",
                observed_at_seconds=None,
                evidence_ids=[],
            )

    # 6. Ward placement & team vision — ALWAYS UNKNOWN under observer telemetry (PA37 / ADR-012)
    vision_prereq = MonitorPrerequisite(
        prerequisite_id="ward_placement_vision",
        label="River ward placement & team vision",
        status="UNKNOWN",
        satisfied=False,
        required_for_window=False,
        evidence_basis=SPATIAL,
        visibility_basis=spatial_vis,
        reason_code=VISIBILITY,
        detail=(
            "Ward placement coordinates and team fog-of-war are unavailable in observer telemetry; "
            "an UNKNOWN prerequisite is never satisfied."
        ),
        observed_at_seconds=None,
        evidence_ids=[],
    )

    prerequisites = [timer_prereq, river_prereq, ward_prereq, grub_prereq, ult_prereq, vision_prereq]
    required_prereqs = [p for p in prerequisites if p.required_for_window]
    unknown_required = [p for p in required_prereqs if p.status == "UNKNOWN"]
    unmet_required = [p for p in required_prereqs if p.status == "UNMET"]

    # Determine window status & recommendation lifecycle cleanly.
    if ally_reversed_purchase and ward_prereq.status == "UNMET":
        status = "INVALIDATED"
        lifecycle = "REVOKED"
        changed = "control_ward_purchase_proxy"
        status_reason = (
            "Control Ward purchase proxy was retracted by a source reversal; "
            "prior preparation option is revoked."
        )
        consequence = "Dragon setup lost its pre-objective Control Ward proxy and can no longer be treated as supported."
    elif alive:
        status = "CLOSED"
        lifecycle = "EXPIRED"
        changed = "objective_timer"
        status_reason = timer_prereq.detail
        consequence = "Check the live pit state before committing."
    elif unknown_required:
        status = "UNKNOWN"
        lifecycle = "REVOKED"
        changed = unknown_required[0].prerequisite_id
        status_reason = (
            f"Required prerequisite '{unknown_required[0].label}' is UNKNOWN ({unknown_required[0].reason_code}); "
            "window option withdrawn."
        )
        consequence = "Loss of telemetry evidence withdraws active advice until observations resume."
    elif as_of_ms < earliest_ms:
        status = "NOT_STARTED"
        lifecycle = "SUPERSEDED"
        changed = "objective_timer"
        status_reason = f"Preparation window for {objective_name} has not opened yet."
        consequence = "Track Void Grubs trade and prepare wave/ward timing ahead of the earliest start."
    elif as_of_ms > latest_start_ms:
        if river_prereq.status == "UNMET":
            status = "INVALIDATED"
            lifecycle = "REVOKED"
            changed = "river_pit_proximity"
            status_reason = "River proximity ended and the latest feasible start passed."
            consequence = "Setup cannot complete by the readiness deadline; switch to fallback."
        else:
            status = "CLOSED"
            lifecycle = "EXPIRED"
            changed = "objective_timer"
            status_reason = "Latest feasible start passed before setup completed."
            consequence = "Preparation lead time is exhausted; do not force late river entry."
    elif unmet_required:
        status = "INVALIDATED"
        lifecycle = "REVOKED"
        changed = unmet_required[0].prerequisite_id
        status_reason = f"Required prerequisite '{unmet_required[0].label}' is unmet."
        consequence = "Active preparation option is withdrawn until prerequisites recover."
    else:
        status = "OPEN"
        lifecycle = "ACTIVE"
        changed = "river_pit_proximity"
        status_reason = (
            f"{objective_name} timer, river proximity, and Control Ward purchase proxy hold within feasible start; "
            "team ward placement remains UNKNOWN."
        )
        consequence = (
            "Observer setup evidence is present. Only the active plan at the current replay cursor "
            "can authorize a preparation option."
        )

    return MacroTimingWindow(
        window_id=window_id,
        plan_id=plan_id,
        plan_version=plan_version,
        objective_name=objective_name,
        status=status,
        recommendation_lifecycle=lifecycle,
        earliest_game_ms=earliest_ms if not alive and timer_prereq.status != "UNKNOWN" else None,
        latest_feasible_start_ms=latest_start_ms if not alive and timer_prereq.status != "UNKNOWN" else None,
        ready_deadline_ms=ready_deadline_ms if not alive and timer_prereq.status != "UNKNOWN" else None,
        preparation_lead_time_ms=PREPARATION_MS,
        changed_prerequisite=changed,
        consequence=consequence,
        fallback=fallback_text,
        status_reason=status_reason,
        evidence_basis=SPATIAL,
        visibility_basis=spatial_vis,
        prerequisites=prerequisites,
    )


def _adaptation_alternatives_for_mark(
    mark_id: str,
    *,
    synthetic_cutoff_seconds: int = 0,
    archive_cutoff_seconds: int | None = None,
) -> list[AdaptationAlternative]:
    if archive_cutoff_seconds is not None:
        ev = f"archive-cutoff-{archive_cutoff_seconds}s"
        return [
            AdaptationAlternative(
                alternative_id="alt-archive-early-river-buffer",
                label="Shift river setup earlier with verified ward check",
                rationale=(
                    f"Archive cutoff at {archive_cutoff_seconds} s shows observer spatial setup risk while "
                    "team vision remains unknown (TEAM_VISION_UNKNOWN); an earlier purchase buffer reduces brittle setup."
                ),
                proposed_objective_focus="Shift neutral objective setup 20 s earlier with redundant pre-entry ward check.",
                proposed_prerequisite_threshold="2+ allies in river sector + verified pre-setup Control Ward + mid wave pushed.",
                proposed_fallback="Concede contested neutral objective if prerequisites fail; trade cross-map plates or objectives.",
                evidence_basis=SPATIAL,
                evidence_ids=[ev],
            ),
            AdaptationAlternative(
                alternative_id="alt-archive-crossmap-trade",
                label="Pivot next-map priority to upper-river cross-map trade",
                rationale=(
                    f"Archive cutoff at {archive_cutoff_seconds} s indicates contested river setup; prioritizing "
                    "upper-river objective trade stabilizes early tempo when bot-river vision is unverified."
                ),
                proposed_objective_focus="Prioritize upper-river objective stack and turret plates over a contested Drake.",
                proposed_prerequisite_threshold="Jungle + Top in upper pit proximity ahead of spawn with lane priority.",
                proposed_fallback="Reset for second neutral objective cycle after securing cross-map tempo.",
                evidence_basis=OBSERVED,
                evidence_ids=[ev, "objective:VOID_GRUB"],
            ),
        ]
    reversal_visible = synthetic_cutoff_seconds >= SYNTHETIC_REVERSAL_SECONDS
    if mark_id == "mark-open-540":
        rationale_540 = (
            "09:00 river setup was observed by spatial proxy, then suffered a late Control Ward reversal; "
            "adding an earlier purchase check and mid-wave buffer reduces brittle single-ward reliance."
            if reversal_visible
            else (
                "09:00 river setup was observed by spatial proxy while ward placement remains unknown (TEAM_VISION_UNKNOWN); "
                "adding an earlier purchase check and mid-wave buffer reduces brittle single-ward reliance."
            )
        )
        ev_540 = (
            ["syn-cw-520", "syn-cw-rev-610", "spatial-bin-540s"]
            if reversal_visible
            else ["syn-cw-520", "spatial-bin-540s"]
        )
        return [
            AdaptationAlternative(
                alternative_id="alt-early-ward-buffer",
                label="Shift river setup 20 s earlier with double Control Ward check",
                rationale=rationale_540,
                proposed_objective_focus=_DRAKE_FOCUS,
                proposed_prerequisite_threshold="2+ allies in BOT_RIVER + verified pre-08:40 Control Ward + mid wave pushed.",
                proposed_fallback="Concede Second Drake if mid priority or Control Ward check fails; trade top turret plates.",
                evidence_basis=SPATIAL,
                evidence_ids=ev_540,
            ),
            AdaptationAlternative(
                alternative_id="alt-grubs-crossmap-trade",
                label="Pivot next-map priority to Void Grubs cross-map trade",
                rationale=(
                    "Observed Void Grubs split (1 vs 2); compare upper-river "
                    "objectives when bot-river vision cannot be verified."
                ),
                proposed_objective_focus=_GRUBS_FOCUS,
                proposed_prerequisite_threshold=_GRUBS_PREP,
                proposed_fallback="Reset for Second Drake after securing upper-river Void Grubs tempo.",
                evidence_basis=OBSERVED,
                evidence_ids=["syn-grub-emb-1", "syn-grub-aur-1", "syn-grub-emb-2"],
            ),
        ]
    if mark_id in ("mark-loss-580", "mark-invalidated-660"):
        rationale_loss = "River setup evidence was missing at 09:40. "
        ev_loss = ["spatial-bin-580s"]
        if reversal_visible:
            rationale_loss += "The Control Ward purchase was reversed at 10:10. "
            ev_loss.append("syn-cw-rev-610")
        if synthetic_cutoff_seconds >= SYNTHETIC_INVALIDATED_SECONDS:
            rationale_loss += "The river window was invalidated at 11:00. "
            ev_loss.append("syn-drake-emb-656")
        rationale_loss += "Check the mid wave before river entry to preserve the fallback."
        return [
            AdaptationAlternative(
                alternative_id="alt-mid-wave-reset",
                label="Require mid-wave crash before committing support to river",
                rationale=rationale_loss,
                proposed_objective_focus="Gate Dragon setup on mid-wave crash by 09:10 with mandatory 09:40 abort check.",
                proposed_prerequisite_threshold="Mid wave crashed + 2 allies in BOT_RIVER before 09:30 (abort if spatial gap).",
                proposed_fallback="Abandon pit immediately at 09:40, hold mid tower, and cross-map upper river.",
                evidence_basis=SPATIAL,
                evidence_ids=ev_loss,
            ),
            AdaptationAlternative(
                alternative_id="alt-grubs-crossmap-trade",
                label="Pivot next-map priority to Void Grubs cross-map trade",
                rationale=(
                    "Conceding contested Second Drake when pre-objective ward proxy fails leaves upper-river tempo as an alternative to evaluate."
                    if reversal_visible
                    else "Consider an upper-river trade if Second Drake setup loses spatial evidence."
                ),
                proposed_objective_focus=_GRUBS_FOCUS,
                proposed_prerequisite_threshold=_GRUBS_PREP,
                proposed_fallback="Reset for Second Drake after securing upper-river Void Grubs tempo.",
                evidence_basis=OBSERVED,
                evidence_ids=["syn-grub-emb-1", "syn-grub-aur-1", "syn-grub-emb-2"],
            ),
        ]
    return [
        AdaptationAlternative(
            alternative_id="alt-early-ward-buffer",
            label="Shift river setup 20 s earlier with double Control Ward check",
            rationale=(
                "The replay contains a 09:00 river observation and a later purchase reversal; "
                "consider an earlier next-map check if Second Drake remains the goal."
            ),
            proposed_objective_focus=_DRAKE_FOCUS,
            proposed_prerequisite_threshold="2+ allies in BOT_RIVER + verified pre-08:40 Control Ward + mid wave pushed.",
            proposed_fallback="Concede Second Drake if mid priority or Control Ward check fails; trade top turret plates.",
            evidence_basis=SPATIAL,
            evidence_ids=["syn-cw-520", "syn-cw-rev-610", "syn-drake-emb-656"],
        ),
        AdaptationAlternative(
            alternative_id="alt-grubs-crossmap-trade",
            label="Pivot next-map priority to Void Grubs cross-map trade",
            rationale=(
                "Observed Void Grubs split (1 vs 2); shifting next-map focus to upper river "
                "is an alternative to discuss, not an observed improvement."
            ),
            proposed_objective_focus=_GRUBS_FOCUS,
            proposed_prerequisite_threshold=_GRUBS_PREP,
            proposed_fallback="Reset for Second Drake after securing upper-river Void Grubs tempo.",
            evidence_basis=OBSERVED,
            evidence_ids=["syn-grub-emb-1", "syn-grub-aur-1", "syn-grub-emb-2"],
        ),
    ]


def _extract_synthetic_at(game_no: int, cutoff_seconds: int) -> tuple[MacroExtractor, dict[str, Any]]:
    game_id, team_ids, events = build_synthetic_macro_events(game_no)
    extractor = MacroExtractor(
        game_id,
        team_ids,
        cutoff_seconds=min(cutoff_seconds, SYNTHETIC_STREAM_END_SECONDS),
        role_lookup=_synthetic_role_lookup,
    )
    for line, ev in enumerate(events, 1):
        extractor.observe(ev, line)
    return extractor, extractor.snapshot()


@lru_cache(maxsize=64)
def allied_setup_evidence(game_no: int, seconds: int) -> tuple[str, str, tuple[str, ...]]:
    """Only team-visible synthetic inputs may restrict the coach's scheduled window.

    Cache a bounded tuple, never a workspace, private stream, plan or permission.
    The plan clock is explicit; neither enemy casts nor unseen NPC clocks are inputs.
    """
    extractor, snapshot = _extract_synthetic_at(game_no, seconds)
    frames = extractor.frame_slice(max(0, seconds - 6), seconds, step_seconds=2)
    team = Perspective(kind="TEAM", team_id=TEAM_IDS[0])
    filtered, _ = filter_for_perspective({**snapshot, "frames": frames}, team)
    monitor = _evaluate_window_at(
        filtered, filtered["frames"], as_of_seconds=seconds, ally_team=TEAM_IDS[0],
        enemy_team=TEAM_IDS[1], perspective=team, plan_id=None, plan_version=None,
        window_id="synthetic-setup", fallback_text="Hold for verification.",
    )
    required = [p for p in monitor.prerequisites
                if p.prerequisite_id in {"river_pit_proximity", "control_ward_purchase_proxy"}]
    ids = tuple(eid for p in required for eid in p.evidence_ids)
    if len(required) != 2 or any(p.status == "UNKNOWN" for p in required):
        return "UNKNOWN", "Allied setup evidence is missing. Hold until river presence and ward purchase are verified.", ids
    if not all(p.satisfied for p in required):
        return "INVALIDATED", "Allied river presence or the pre-entry ward purchase is no longer supported.", ids
    return "OPEN", "Team conditions and allied setup evidence support this preparation option.", ids


def _align_synthetic_window(
    state: dict, window: MacroTimingWindow, seconds: int, perspective: Perspective, *, inspection: bool
) -> MacroTimingWindow:
    """Observe telemetry separately; never turn a detector into independent advice."""
    plan = state.get("plan")
    settings = assessment.window_settings(state)
    if plan is None or plan["lifecycle"] != "ACTIVE":
        return window.model_copy(update={
            "status": "UNKNOWN", "recommendation_lifecycle": "REVOKED",
            "changed_prerequisite": "active_plan", "status_reason": "No activated map plan.",
            "earliest_game_ms": None, "latest_feasible_start_ms": None,
            "ready_deadline_ms": None, "preparation_lead_time_ms": None,
            "consequence": "Telemetry only. A coach must explicitly activate the proposed plan.",
        })
    if not plan["timing_window_ids"] or (settings is not None and not settings["enabled"]):
        carried = state.get("carried_adaptation") or {}
        name = {
            "alt-grubs-crossmap-trade": f"Void Grubs · upper river ({clock(_GRUBS)})",
            "alt-early-ward-buffer": "Second Drake · ward check (08:40)",
            "alt-mid-wave-reset": "Mid wave · crash check (09:10)",
        }.get(carried.get("alternative_id"), "Manual plan")
        requirement = (
            assessment.adaptation_intent(carried)["priority"] if carried else
            "The current draft has no supported automatic action window."
        )
        verification = MonitorPrerequisite(
            prerequisite_id="manual_verification", label="Coach verification",
            status="UNKNOWN", satisfied=False, required_for_window=True,
            evidence_basis=SPATIAL, visibility_basis=window.visibility_basis,
            reason_code="MANUAL_CONFIRMATION_REQUIRED", detail=requirement,
        )
        return window.model_copy(update={
            "window_id": f"{state['map_id']}-manual-review", "objective_name": name,
            "status": "UNKNOWN", "recommendation_lifecycle": "REVOKED",
            "earliest_game_ms": None, "latest_feasible_start_ms": None, "ready_deadline_ms": None,
            "preparation_lead_time_ms": None, "changed_prerequisite": "manual_verification",
            "prerequisites": [verification], "status_reason": requirement,
            "consequence": "Manual plan. The required checks are not monitored; no action is authorized.",
        })
    earliest = settings["earliest_game_ms"] if settings else SYNTHETIC_EARLIEST_SECONDS * 1000
    update = {"earliest_game_ms": earliest, "window_id": plan["timing_window_ids"][0],
              "objective_name": "Second Drake"}
    cursor = state.get("cursor_game_ms")
    at_cursor = not inspection and state["stage"] == "REPLAY" and cursor is not None and cursor // 1000 == seconds
    # Preserve sub-second deadlines when following the replay's whole-second clock.
    instant = cursor if at_cursor else seconds * 1000
    if perspective.kind == "TEAM" and perspective.team_id == TEAM_IDS[0]:
        status, reason, _ = team_clearance(state, instant, earliest)
        lifecycle = {"CLOSED": "EXPIRED", "NOT_STARTED": "SUPERSEDED", "OPEN": "ACTIVE"}.get(status, "REVOKED")
        signal = team_timer(state, instant)
        if signal:
            timer = MonitorPrerequisite(
                prerequisite_id="objective_timer", label="Team objective timer", status="SATISFIED",
                satisfied=True, required_for_window=True, evidence_basis=OBSERVED, visibility_basis=VISIBILITY,
                observed_at_seconds=signal["available_game_ms"] // 1000, evidence_ids=[signal["source_id"]],
                detail="Independent synthetic team confirmation is current.",
            )
            update["prerequisites"] = [timer if p.prerequisite_id == "objective_timer" else p
                                       for p in window.prerequisites]
        # The team's independent confirmation alone can supply the synthetic plan deadline.
        known = team_deadline_known(state, instant, status)
        update.update(latest_feasible_start_ms=READY_BY_MS - PREPARATION_MS if known else None,
                      ready_deadline_ms=READY_BY_MS if known else None)
        update.update(status=status, status_reason=reason, recommendation_lifecycle=lifecycle,
                      changed_prerequisite="objective_timer" if not signal else "river_pit_proximity",
                      consequence="Team preparation is available." if status == "OPEN" else "Hold and verify manually.",
                      fallback=settings["fallback"] if settings else plan["scenario_options"][-1])
    elif window.status == "OPEN":
        status, reason, _ = river_clearance(state, instant, earliest)
        if status != "OPEN":
            update.update(status=status, changed_prerequisite="active_plan",
                          recommendation_lifecycle={"CLOSED": "EXPIRED", "NOT_STARTED": "SUPERSEDED"}.get(status, "REVOKED"),
                          status_reason=reason)
    if perspective.kind == "OBSERVER" or perspective.team_id != TEAM_IDS[0] or not at_cursor:
        update["consequence"] = "Inspection only. This observation cannot authorize team action."
        if update.get("status", window.status) == "OPEN":
            update["recommendation_lifecycle"] = "SUPERSEDED"
    return window.model_copy(update=update)


def load_local_grid_archive_spec(source_root: Path, *, series_id: str | None = None) -> LocalArchiveSpec:
    """Resolve and verify a pinned local GRID archive outside Git using data_sources/grid_starter_sample_v1.json."""
    manifest = json.loads(_SAMPLE_MANIFEST_PATH.read_text(encoding="utf-8"))
    entries = {item["path"]: item for item in manifest["files"]}
    target_series = series_id or manifest["selection"]["series_ids"][0]
    logical_path = f"lol/events_{target_series}_grid.jsonl.zst"
    if logical_path not in entries:
        raise DomainError("SOURCE_UNAVAILABLE", "Requested archive is not in the pinned sample manifest.", 503)
    archive_entry = entries[logical_path]
    archive_path = source_root / logical_path
    if not archive_path.is_file():
        raise DomainError("SOURCE_UNAVAILABLE", "Pinned local GRID archive file is unavailable.", 503)

    digest_sha256 = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    if digest_sha256 != archive_entry["sha256"]:
        raise DomainError("SOURCE_UNAVAILABLE", "Pinned local GRID archive SHA-256 verification failed.", 503)

    games_csv = source_root / "meta/games.csv"
    if not games_csv.is_file():
        raise DomainError("SOURCE_UNAVAILABLE", "Pinned local GRID games metadata is unavailable.", 503)
    games_bytes = games_csv.read_bytes()
    if hashlib.sha256(games_bytes).hexdigest() != entries["meta/games.csv"]["sha256"]:
        raise DomainError("SOURCE_UNAVAILABLE", "Pinned local GRID metadata SHA-256 verification failed.", 503)

    rows = [
        row for row in csv.DictReader(io.StringIO(games_bytes.decode("utf-8-sig")))
        if row.get("title", "lol") == "lol"
        and row.get("series_id") == target_series
        and row.get("session_valid", "").lower() == "true"
        and row.get("game_number") == "1"
    ]
    if not rows:
        raise DomainError("SOURCE_UNAVAILABLE", "No valid Map 1 row found for the pinned archive.", 503)
    game_row = rows[0]
    return LocalArchiveSpec(
        archive_path=archive_path,
        source_commit=manifest["source_commit"],
        logical_path=logical_path,
        expected_sha256=digest_sha256,
        game_id=game_row["game_id"],
        team_ids=(game_row["team1_id"], game_row["team2_id"]),
        session_ordinal=int(game_row["session"]),
        max_seconds=900,
    )


def _extract_archive_at(spec: LocalArchiveSpec, cutoff_seconds: int) -> tuple[MacroExtractor, dict[str, Any]]:
    bounded_cutoff = min(max(0, cutoff_seconds), spec.max_seconds)
    reader = GridArchiveReader(spec.archive_path, spec.source_commit, spec.logical_path)
    extractor = MacroExtractor(spec.game_id, spec.team_ids, cutoff_seconds=bounded_cutoff)
    session = 0
    with closing(reader.iter_envelopes()) as stream:
        for envelope in stream:
            if envelope.line_number == 1 and reader.stats.compressed_sha256 != "sha256:" + spec.expected_sha256:
                raise DomainError("SOURCE_UNAVAILABLE", "Archive digest mismatch during streaming read.", 503)
            for ev in envelope.data.get("events", ()):
                if isinstance(ev, dict) and ev.get("type") == "grid-started-feed":
                    session += 1
                if session == spec.session_ordinal:
                    extractor.observe(ev, envelope.line_number)
                    if extractor._closed:
                        break
            if extractor._closed:
                break
    return extractor, extractor.snapshot()


def _detail_frames_from_slice(
    raw_frames: list[dict[str, Any]],
    *,
    ally_team: str,
    perspective: Perspective,
    sanitize_ids: bool,
) -> list[MonitorDetailFrame]:
    # Build deterministic sanitized player aliases (zero raw GRID IDs leaked).
    ally_aliases: dict[str, str] = {}
    enemy_aliases: dict[str, str] = {}
    results: list[MonitorDetailFrame] = []
    vis = _REDACT_TAG if perspective.kind == "TEAM" else VISIBILITY

    for frame in raw_frames:
        players: list[MonitorDetailPlayer] = []
        for p in frame.get("players", ()):
            tid = p.get("team_id")
            pid = str(p.get("player_id", "unknown"))
            is_ally = tid == ally_team
            if sanitize_ids:
                table = ally_aliases if is_ally else enemy_aliases
                if pid not in table:
                    table[pid] = f"{'ally' if is_ally else 'enemy'}-p{len(table) + 1}"
                label = table[pid]
            else:
                label = pid
            pos = p.get("position") or {}
            players.append(
                MonitorDetailPlayer(
                    player_label=label,
                    team_side="ALLY" if is_ally else "ENEMY",
                    role=p.get("role"),
                    x=pos.get("x") if isinstance(pos, dict) else None,
                    y=pos.get("y") if isinstance(pos, dict) else None,
                    sector=p.get("sector"),
                    pit_proximity=p.get("pit_proximity"),
                    vision_score=p.get("visionScore"),
                    redaction_status=p.get("redaction_status"),
                )
            )
        npcs: list[MonitorDetailNpc] = []
        for npc in frame.get("npcs", ()):
            pos = npc.get("position") or {}
            rc = npc.get("respawnClock") or {}
            npcs.append(
                MonitorDetailNpc(
                    npc_id=str(npc.get("npc_id", "unknown")),
                    alive=npc.get("alive"),
                    respawn_seconds=rc.get("currentSeconds") if isinstance(rc, dict) else None,
                    x=pos.get("x") if isinstance(pos, dict) else None,
                    y=pos.get("y") if isinstance(pos, dict) else None,
                    redaction_status=npc.get("redaction_status"),
                )
            )
        frame_reasons = frame.get("reasons") or {}
        frame_reason = (
            frame.get("reason")
            or frame_reasons.get("players")
            or ("NO_PLAYER_OBSERVATION_IN_BIN" if not players else None)
        )
        results.append(
            MonitorDetailFrame(
                seconds=int(frame["seconds"]),
                players=players,
                npcs=npcs,
                reason=frame_reason,
                evidence_basis=SPATIAL,
                visibility_basis=vis,
            )
        )
    return results


class PlanMonitorService:
    """Evaluates real MacroExtractor telemetry for workspace plan monitoring and 2 s on-demand drill-down."""

    def __init__(self, *, archive_spec: LocalArchiveSpec | None = None, source_root: Path | None = None):
        if archive_spec is not None:
            self._archive_spec: LocalArchiveSpec | None = archive_spec
        elif source_root is not None:
            self._archive_spec = load_local_grid_archive_spec(source_root)
        else:
            self._archive_spec = None
        self._lock = threading.Lock()
        self._archive_cache: dict[int, tuple[MacroExtractor, dict[str, Any]]] = {}

    @property
    def source_mode(self) -> MonitorSourceMode:
        return "LOCAL_GRID_ARCHIVE" if self._archive_spec is not None else "SYNTHETIC_FIXTURE"

    def _get_extractor_and_snapshot(
        self,
        *,
        game_no: int,
        cutoff_seconds: int,
        force_synthetic: bool = False,
    ) -> tuple[MacroExtractor, dict[str, Any], tuple[str, str], MonitorSourceMode, bool]:
        if force_synthetic or self._archive_spec is None:
            ext, snap = _extract_synthetic_at(game_no, cutoff_seconds)
            return ext, snap, (TEAM_IDS[0], TEAM_IDS[1]), "SYNTHETIC_FIXTURE", True

        bounded = min(max(0, cutoff_seconds), self._archive_spec.max_seconds)
        with self._lock:
            cached = self._archive_cache.get(bounded)
            if cached is None:
                cached = _extract_archive_at(self._archive_spec, bounded)
                if len(self._archive_cache) >= 16:
                    self._archive_cache.clear()
                self._archive_cache[bounded] = cached
            ext, snap = cached
        return ext, deepcopy(snap), self._archive_spec.team_ids, "LOCAL_GRID_ARCHIVE", False

    def _build_synthetic_marks(
        self,
        *,
        state: dict[str, Any],
        as_of_seconds: int,
        include_correction: bool,
        perspective: Perspective,
        fallback_text: str,
        inspection: bool = False,
        ally_team: str = TEAM_IDS[0],
        enemy_team: str = TEAM_IDS[1],
    ) -> list[MonitorEpisodeMark]:
        plan = state.get("plan")
        plan_id = plan["plan_id"] if plan else None
        plan_version = plan["plan_version"] if plan else None
        game_no = state["game_no"]
        is_team = perspective.kind == "TEAM"
        deadline = None
        vis = _REDACT_TAG if is_team else VISIBILITY
        reveal_correction = include_correction and as_of_seconds >= SYNTHETIC_REVERSAL_SECONDS

        marks: list[MonitorEpisodeMark] = []

        # Mark 1 (09:00 / 540 s): OPEN supported window (AS_KNOWN_THEN preserved verbatim; optional later correction).
        if as_of_seconds >= SYNTHETIC_EARLIEST_SECONDS:
            ext_540, snap_540 = _extract_synthetic_at(game_no, SYNTHETIC_EARLIEST_SECONDS)
            filt_540, _ = filter_for_perspective(snap_540, perspective)
            recent_540 = [f for f in filt_540["frames"] if 534 <= f["seconds"] <= 540]
            win_540 = _evaluate_window_at(
                filt_540,
                recent_540,
                as_of_seconds=SYNTHETIC_EARLIEST_SECONDS,
                ally_team=ally_team,
                enemy_team=enemy_team,
                perspective=perspective,
                plan_id=plan_id,
                plan_version=plan_version,
                window_id=f"{state['map_id']}-macro-window",
                fallback_text=fallback_text,
            )
            win_540 = _align_synthetic_window(state, win_540, SYNTHETIC_EARLIEST_SECONDS, perspective, inspection=True)
            if not is_team:
                deadline = win_540.latest_feasible_start_ms
            correction = None
            if reveal_correction:
                # Verify against real MacroExtractor reversal at 610 s without mutating original_evidence.
                _, snap_610 = _extract_synthetic_at(game_no, SYNTHETIC_REVERSAL_SECONDS)
                rev_teams_610 = snap_610.get("reversed_purchase_teams")
                ally_rev_610 = (
                    "REVERSED_PURCHASE" in snap_610.get("reasons", ())
                    and (rev_teams_610 is None or ally_team in rev_teams_610)
                )
                if ally_rev_610:
                    correction = MonitorLaterCorrection(
                        correction_id="corr-syn-cw-rev-610",
                        reverted_event_id="syn-cw-520",
                        arrived_at_seconds=SYNTHETIC_REVERSAL_SECONDS,
                        source_cursor=SYNTHETIC_REVERSAL_SECONDS,
                        reason_code="REVERSED_PURCHASE",
                        corrected_prerequisite_status="UNMET",
                        impact_summary=(
                            "Late player-!purchased-item reversal at 10:10 retracted the 08:40 Control Ward "
                            "purchase proxy; the original 09:00 AS_KNOWN_THEN mark is preserved verbatim."
                        ),
                    )
            marks.append(
                MonitorEpisodeMark(
                    mark_id="mark-open-540",
                    plan_id=plan_id,
                    plan_version=plan_version,
                    game_clock_seconds=SYNTHETIC_EARLIEST_SECONDS,
                    source_cursor=273,
                    availability_basis="VIRTUAL_FILE_ORDER",
                    perspective=perspective,
                    evidence_basis=SPATIAL,
                    visibility_basis=vis,
                    changed_prerequisite="river_pit_proximity",
                    consequence=win_540.consequence,
                    latest_feasible_start_ms=win_540.latest_feasible_start_ms,
                    fallback=fallback_text,
                    original_evidence=MonitorMarkEvidence(
                        game_clock_seconds=SYNTHETIC_EARLIEST_SECONDS,
                        source_cursor=273,
                        window_status=win_540.status,
                        changed_prerequisite="control_ward_purchase_proxy",
                        prerequisite_status="SATISFIED",
                        summary=(
                            "At 09:00 AS_KNOWN_THEN: 2 allies in BOT_RIVER/DRAGON_PIT_PROXIMITY, "
                            "Control Ward purchase proxy syn-cw-520 observed at 08:40; "
                            "team ward placement remained UNKNOWN."
                        ),
                        evidence_ids=["syn-cw-520", "spatial-bin-540s", "objective:VOID_GRUB"],
                        evidence_basis=SPATIAL,
                        visibility_basis=vis,
                    ),
                    later_correction=correction,
                    adaptation_alternatives=_adaptation_alternatives_for_mark(
                        "mark-open-540",
                        synthetic_cutoff_seconds=as_of_seconds,
                    ),
                )
            )

        # Mark 2 (09:40 / 580 s): Loss of spatial telemetry evidence -> UNKNOWN & REVOKED.
        if as_of_seconds >= SYNTHETIC_LOSS_SECONDS:
            marks.append(
                MonitorEpisodeMark(
                    mark_id="mark-loss-580",
                    plan_id=plan_id,
                    plan_version=plan_version,
                    game_clock_seconds=SYNTHETIC_LOSS_SECONDS,
                    source_cursor=293,
                    availability_basis="VIRTUAL_FILE_ORDER",
                    perspective=perspective,
                    evidence_basis=SPATIAL,
                    visibility_basis=vis,
                    changed_prerequisite="river_pit_proximity",
                    consequence="The 2 s river observation is missing. This cannot support a Dragon setup option.",
                    latest_feasible_start_ms=deadline,
                    fallback=fallback_text,
                    original_evidence=MonitorMarkEvidence(
                        game_clock_seconds=SYNTHETIC_LOSS_SECONDS,
                        source_cursor=293,
                        window_status="UNKNOWN",
                        changed_prerequisite="river_pit_proximity",
                        prerequisite_status="UNKNOWN",
                        summary=(
                            "At 09:40 AS_KNOWN_THEN: spatial telemetry gap (NO_SPATIAL_OBSERVATION_IN_BIN); "
                            "Missing evidence cannot authorize an action."
                        ),
                        evidence_ids=["spatial-bin-580s"],
                        evidence_basis=SPATIAL,
                        visibility_basis=vis,
                    ),
                    later_correction=None,
                    adaptation_alternatives=_adaptation_alternatives_for_mark(
                        "mark-loss-580",
                        synthetic_cutoff_seconds=as_of_seconds,
                    ),
                )
            )

        # Mark 3 (11:00 / 660 s): Window invalidated after reversal & enemy Drake capture.
        if as_of_seconds >= SYNTHETIC_INVALIDATED_SECONDS:
            marks.append(
                MonitorEpisodeMark(
                    mark_id="mark-invalidated-660",
                    plan_id=plan_id,
                    plan_version=plan_version,
                    game_clock_seconds=SYNTHETIC_INVALIDATED_SECONDS,
                    source_cursor=334,
                    availability_basis="VIRTUAL_FILE_ORDER",
                    perspective=perspective,
                    evidence_basis=SPATIAL,
                    visibility_basis=vis,
                    changed_prerequisite="control_ward_purchase_proxy",
                    consequence=(
                        "Observed a 10:10 Control Ward reversal and 10:56 opponent Drake capture; "
                        "verify the approved fallback manually."
                    ),
                    latest_feasible_start_ms=deadline,
                    fallback=fallback_text,
                    original_evidence=MonitorMarkEvidence(
                        game_clock_seconds=SYNTHETIC_INVALIDATED_SECONDS,
                        source_cursor=334,
                        window_status="INVALIDATED",
                        changed_prerequisite="control_ward_purchase_proxy",
                        prerequisite_status="UNMET",
                        summary=(
                            "At 11:00 AS_KNOWN_THEN: Control Ward proxy retracted (REVERSED_PURCHASE), "
                            "allies exited river, and opponent captured Ocean Drake at 10:56."
                        ),
                        evidence_ids=["syn-cw-rev-610", "syn-drake-emb-656"],
                        evidence_basis=SPATIAL,
                        visibility_basis=vis,
                    ),
                    later_correction=None,
                    adaptation_alternatives=_adaptation_alternatives_for_mark(
                        "mark-invalidated-660",
                        synthetic_cutoff_seconds=as_of_seconds,
                    ),
                )
            )

        # Mark 4 (20:00 / 1200 s or REVIEW/COMPLETE): Map completion review mark.
        if as_of_seconds >= SYNTHETIC_MAX_SECONDS:
            # An explicit telemetry cutoff cannot include a later disclosure or coach decision.
            consequence = "Observation ended. Awaiting disclosure of the map result."
            alternatives = []
            if not inspection and state["stage"] == "REVIEW":
                consequence = "Coach confirmed the map result. Preview a change for the next map before approval."
                alternatives = _adaptation_alternatives_for_mark(
                    "mark-map-complete-1200", synthetic_cutoff_seconds=as_of_seconds,
                )
            elif not inspection and state["stage"] == "COMPLETE":
                consequence = "Coach confirmed the map result. The series is complete."
            elif not inspection and disclosed_outcome(state) is not None:
                consequence = "Map result disclosed. Awaiting coach confirmation before review."
            marks.append(
                MonitorEpisodeMark(
                    mark_id="mark-map-complete-1200",
                    plan_id=plan_id,
                    plan_version=plan_version,
                    game_clock_seconds=SYNTHETIC_MAX_SECONDS,
                    source_cursor=365,
                    availability_basis="VIRTUAL_FILE_ORDER",
                    perspective=perspective,
                    evidence_basis=OBSERVED,
                    visibility_basis=vis,
                    changed_prerequisite="objective_timer",
                    consequence=consequence,
                    latest_feasible_start_ms=deadline,
                    fallback=fallback_text,
                    original_evidence=MonitorMarkEvidence(
                        game_clock_seconds=SYNTHETIC_MAX_SECONDS,
                        source_cursor=365,
                        window_status="CLOSED",
                        changed_prerequisite="objective_timer",
                        prerequisite_status="UNMET",
                        summary=(
                            "Observation ended at 20:00. The record includes the 09:00 setup, "
                            "09:40 evidence gap and 10:10 Control Ward reversal."
                        ),
                        evidence_ids=["syn-cw-520", "syn-cw-rev-610", "syn-drake-emb-656", "objective:VOID_GRUB"],
                        evidence_basis=OBSERVED,
                        visibility_basis=vis,
                    ),
                    later_correction=None,
                    adaptation_alternatives=alternatives,
                )
            )

        return marks

    def evaluate_workspace(
        self,
        state: dict[str, Any],
        *,
        as_of_seconds: int | None = None,
        include_correction: bool = False,
        perspective_kind: str = "TEAM",
        perspective_team_id: str | None = None,
        use_archive: bool | None = None,
    ) -> dict[str, Any]:
        """Evaluate 10 s downsampled plan monitor overview, active window, and immutable marks."""
        if perspective_kind not in ("OBSERVER", "TEAM"):
            raise DomainError("INVALID_SCHEMA", "perspective_kind must be OBSERVER or TEAM.", 422)

        context = current_context(state)
        context_ref = context_reference(context)
        game_no = state["game_no"]
        if state.get("reviewed_plan") is not None:
            state = {**state, "plan": state["reviewed_plan"]}
        if is_manual(state):
            valid_teams = team_ids_for(state)
            ally_team = staff_team(state)
            if perspective_kind == "TEAM" and perspective_team_id is not None:
                if perspective_team_id not in valid_teams:
                    raise DomainError(
                        "INVALID_SCHEMA",
                        f"Unknown team_id '{perspective_team_id}' for TEAM perspective.",
                        422,
                        f"Use one of the workspace teams: {', '.join(valid_teams)}.",
                    )
                ally_team = perspective_team_id
            public_perspective = Perspective(
                kind=perspective_kind,
                team_id=ally_team if perspective_kind == "TEAM" else None,
            )
            vis = _REDACT_TAG if perspective_kind == "TEAM" else VISIBILITY
            plan = state.get("plan")
            fallback_text = (
                plan["scenario_options"][-1]
                if plan and plan.get("scenario_options")
                else "Verify map conditions manually; no telemetry feed is connected to this manual series."
            )
            effective_s = max(0, as_of_seconds) if as_of_seconds is not None else 0
            window = MacroTimingWindow(
                window_id=f"{state['map_id']}-manual-window",
                plan_id=plan["plan_id"] if plan else None,
                plan_version=plan["plan_version"] if plan else None,
                objective_name="Manual series plan",
                status="UNKNOWN",
                recommendation_lifecycle="EXPIRED",
                earliest_game_ms=None,
                latest_feasible_start_ms=None,
                ready_deadline_ms=None,
                preparation_lead_time_ms=None,
                changed_prerequisite="manual_verification",
                consequence="No automated replay or live telemetry stream is attached to this manual series.",
                fallback=fallback_text,
                status_reason="Manual series mode records coach notes, tasks, and results directly without replay telemetry.",
                evidence_basis=OBSERVED,
                visibility_basis=vis,
                prerequisites=[],
            )
            return PlanMonitorResponse(
                schema_version="1.0",
                workspace_id=state["workspace_id"],
                branch_id=state["branch_id"],
                map_id=state["map_id"],
                game_no=game_no,
                context_hash=context_ref["context_hash"],
                as_of_seconds=effective_s,
                max_seconds=0,
                include_correction=include_correction,
                source_mode="MANUAL_NO_TELEMETRY",
                synthetic=False,
                availability_basis="manual_coach_entry",
                perspective=public_perspective,
                scrim_admission_status="SCRIM_FEED_NOT_PROVISIONED",
                recommended_detail_start_seconds=0,
                recommended_detail_end_seconds=0,
                redacted_observer_fields=[],
                active_window=window,
                overview_timeline=[],
                marks=[],
                m08_dynamic_win=M08DynamicWinAbstention(),
                limitations=[
                    "Manual series workspace has no attached replay or live telemetry stream.",
                    "M08_MODEL_NOT_ADMITTED: dynamic win probability abstains.",
                    "SCRIM_FEED_NOT_PROVISIONED: no automated scrim telemetry is active.",
                ],
            ).model_dump(mode="json")
        force_synthetic = (self._archive_spec is None) if use_archive is None else (not use_archive or self._archive_spec is None)

        max_s = SYNTHETIC_MAX_SECONDS if force_synthetic else self._archive_spec.max_seconds
        if as_of_seconds is None:
            if state["stage"] in ("REVIEW", "COMPLETE"):
                effective_as_of = max_s
            elif state.get("cursor_game_ms") is not None:
                effective_as_of = min(max_s, max(0, int(state["cursor_game_ms"] // 1000)))
            else:
                effective_as_of = 0
        else:
            if as_of_seconds < 0 or as_of_seconds > max_s:
                raise DomainError(
                    "INVALID_CURSOR",
                    f"as_of_seconds must be between 0 and {max_s}.",
                    422,
                    f"Choose a monitor timestamp within 0..{max_s} seconds.",
                )
            effective_as_of = as_of_seconds

        extractor, raw_snapshot, (ally_team, enemy_team), source_mode, synthetic = self._get_extractor_and_snapshot(
            game_no=game_no,
            cutoff_seconds=effective_as_of,
            force_synthetic=force_synthetic,
        )
        if perspective_kind == "TEAM" and perspective_team_id is not None:
            if synthetic:
                if perspective_team_id not in TEAM_IDS:
                    raise DomainError(
                        "INVALID_SCHEMA",
                        f"Unknown team_id '{perspective_team_id}' for TEAM perspective.",
                        422,
                        f"Use one of the workspace teams: {', '.join(TEAM_IDS)}.",
                    )
                ally_team = perspective_team_id
                enemy_team = next(t for t in TEAM_IDS if t != ally_team)
            elif perspective_team_id not in ("team-ally", *TEAM_IDS):
                raise DomainError(
                    "INVALID_SCHEMA",
                    f"Unknown team_id '{perspective_team_id}' for TEAM perspective.",
                    422,
                )

        # Internal filter perspective uses the true extractor team ID; public perspective sanitizes private archive IDs.
        filter_perspective = Perspective(
            kind=perspective_kind,
            team_id=ally_team if perspective_kind == "TEAM" else None,
        )
        public_perspective = Perspective(
            kind=perspective_kind,
            team_id=(ally_team if synthetic else "team-ally") if perspective_kind == "TEAM" else None,
        )

        # Build 10 s overview slice directly from real MacroExtractor.frame_slice(..., step_seconds=10).
        stream_cutoff = min(effective_as_of, extractor.cutoff_seconds)
        overview_raw = extractor.frame_slice(0, stream_cutoff, step_seconds=10)
        overview_snap = {**raw_snapshot, "frames": overview_raw}
        filtered_overview, redacted_fields = filter_for_perspective(overview_snap, filter_perspective)

        # Preserve AS_KNOWN_THEN pre-reversal ward counts for historical bins sec < 610 s.
        pre_reversal_wards: list[dict[str, Any]] | None = None
        if synthetic and stream_cutoff >= SYNTHETIC_REVERSAL_SECONDS:
            _, pre_rev_snap = _extract_synthetic_at(game_no, SYNTHETIC_REVERSAL_SECONDS - 1)
            pre_rev_filtered, _ = filter_for_perspective(pre_rev_snap, filter_perspective)
            pre_reversal_wards = list(pre_rev_filtered.get("ward_purchases", ()))

        # Recent 2 s slice strictly around effective_as_of for active window evaluation.
        recent_start = max(0, stream_cutoff - 6)
        recent_raw = extractor.frame_slice(recent_start, stream_cutoff, step_seconds=2)
        recent_snap = {**raw_snapshot, "frames": recent_raw}
        filtered_recent, recent_redacted = filter_for_perspective(recent_snap, filter_perspective)
        all_redacted = sorted(set(redacted_fields) | set(recent_redacted))

        plan = state.get("plan")
        plan_id = plan["plan_id"] if plan else None
        plan_version = plan["plan_version"] if plan else None
        fallback_text = (
            plan["scenario_options"][-1]
            if plan and plan.get("scenario_options")
            else "Hold mid wave and trade upper-river Void Grubs / turret plates when setup prerequisites fail."
        )

        active_window = _evaluate_window_at(
            filtered_recent,
            filtered_recent["frames"],
            as_of_seconds=effective_as_of,
            ally_team=ally_team,
            enemy_team=enemy_team,
            perspective=filter_perspective,
            plan_id=plan_id,
            plan_version=plan_version,
            window_id=f"{state['map_id']}-macro-window",
            fallback_text=fallback_text,
            sanitize_ids=(not synthetic),
        )

        if synthetic:
            active_window = _align_synthetic_window(
                state, active_window, effective_as_of, filter_perspective, inspection=as_of_seconds is not None,
            )
        elif active_window.status == "OPEN":
            active_window = active_window.model_copy(update={
                "status": "UNKNOWN", "recommendation_lifecycle": "REVOKED",
                "status_reason": "Archive observations are not bound to this rehearsal's active plan.",
                "consequence": "Inspect evidence only. An archive cannot authorize a rehearsal action.",
            })

        # Build 10 s downsampled overview timeline rows strictly using per-bin AS_KNOWN_THEN evidence.
        vis_overview = _REDACT_TAG if filter_perspective.kind == "TEAM" else VISIBILITY
        overview_bins: list[MonitorOverviewBin] = []

        for frame in filtered_overview["frames"]:
            sec = int(frame["seconds"])
            ally_players = [p for p in frame.get("players", ()) if p.get("team_id") == ally_team]
            enemy_players = [p for p in frame.get("players", ()) if p.get("team_id") == enemy_team]
            frame_reasons = frame.get("reasons") or {}
            no_player_obs = (not ally_players) and (
                frame_reasons.get("players") == "NO_PLAYER_OBSERVATION_IN_BIN"
                or frame.get("reason") == "NO_OBSERVATION_IN_BIN"
                or (synthetic and 574 <= sec <= 584)
            )
            if no_player_obs:
                allied_river = None
                allied_pit = None
                bin_reason = frame.get("reason") or frame_reasons.get("players") or "NO_PLAYER_OBSERVATION_IN_BIN"
            else:
                allied_river = sum(1 for p in ally_players if p.get("sector") in _RIVER_SECTORS)
                allied_pit = sum(1 for p in ally_players if p.get("pit_proximity") in _PIT_ZONES)
                bin_reason = frame.get("reason")

            if filter_perspective.kind == "TEAM":
                enemy_river = None
            elif no_player_obs and not enemy_players:
                enemy_river = None
            else:
                enemy_river = sum(1 for p in enemy_players if p.get("sector") in _RIVER_SECTORS)

            ward_source = (
                pre_reversal_wards
                if (pre_reversal_wards is not None and sec < SYNTHETIC_REVERSAL_SECONDS)
                else filtered_overview.get("ward_purchases", ())
            )
            wards_so_far = sum(
                1 for w in ward_source
                if w.get("team_id") == ally_team and w.get("category") == "CONTROL_WARD" and w.get("seconds", 0) <= sec
            )
            ults_so_far = sum(
                1 for u in filtered_overview.get("ultimate_casts", ())
                if u.get("seconds", 0) <= sec
            )
            drake = _latest_drake_npc([frame])
            drake_alive = drake.get("alive") if drake and drake.get("redaction_status") != _REDACT_TAG else None
            rc = (drake.get("respawnClock") or {}) if drake and drake.get("redaction_status") != _REDACT_TAG else {}
            drake_respawn = rc.get("currentSeconds") if isinstance(rc, dict) else None

            if active_window.earliest_game_ms is None:
                # Manual or inactive plans have observations but no automatic window to evaluate.
                bin_status = "UNKNOWN"
            elif filter_perspective.kind == "TEAM":
                # A separate team source can confirm the timer. Never use the NPC clock.
                bin_status = "UNKNOWN"
                if (synthetic and ally_team == TEAM_IDS[0] and plan and plan["lifecycle"] == "ACTIVE"
                        and plan["timing_window_ids"] and team_timer(state, sec * 1000)):
                    bin_status, _, _ = team_clearance(state, sec * 1000, active_window.earliest_game_ms)
            elif sec < SYNTHETIC_EARLIEST_SECONDS:
                bin_status = "NOT_STARTED"
            elif no_player_obs or (synthetic and 574 <= sec <= 584):
                bin_status = "UNKNOWN"
            elif sec <= SYNTHETIC_LATEST_START_SECONDS and (allied_river or 0) >= 2 and wards_so_far >= 1:
                bin_status = "OPEN"
            elif sec >= SYNTHETIC_REVERSAL_SECONDS:
                bin_status = "INVALIDATED"
            elif sec > SYNTHETIC_LATEST_START_SECONDS:
                bin_status = "CLOSED"
            else:
                bin_status = "UNKNOWN"

            if bin_status == "OPEN":
                if not synthetic:
                    bin_status = "UNKNOWN"
                elif sec * 1000 < active_window.earliest_game_ms:
                    bin_status = "NOT_STARTED"

            ally_grubs_bin = _objective_count_at(filtered_overview, "VOID_GRUB", ally_team, sec) if sec >= (_GRUBS if synthetic else 360) else None
            enemy_grubs_bin = _objective_count_at(filtered_overview, "VOID_GRUB", enemy_team, sec) if sec >= (_GRUBS if synthetic else 360) else None

            overview_bins.append(
                MonitorOverviewBin(
                    seconds=sec,
                    window_status=bin_status,
                    drake_alive=drake_alive,
                    drake_respawn_seconds=drake_respawn,
                    allied_river_count=allied_river,
                    allied_pit_count=allied_pit,
                    enemy_river_count=enemy_river,
                    control_wards_purchased=wards_so_far,
                    void_grubs_allied=ally_grubs_bin,
                    void_grubs_enemy=enemy_grubs_bin,
                    ultimate_casts_observed=ults_so_far,
                    reason=bin_reason,
                    evidence_basis=SPATIAL,
                    visibility_basis=vis_overview,
                )
            )

        if synthetic:
            marks = self._build_synthetic_marks(
                state=state,
                as_of_seconds=effective_as_of,
                include_correction=include_correction,
                perspective=public_perspective,
                fallback_text=fallback_text,
                inspection=as_of_seconds is not None,
                ally_team=ally_team,
                enemy_team=enemy_team,
            )
        else:
            # Archive mode emits a single sanitized current-cutoff mark with zero private IDs or synthetic IDs.
            marks = [
                MonitorEpisodeMark(
                    mark_id=f"mark-archive-{effective_as_of}",
                    plan_id=plan_id,
                    plan_version=plan_version,
                    game_clock_seconds=effective_as_of,
                    source_cursor=effective_as_of,
                    availability_basis="VIRTUAL_FILE_ORDER",
                    perspective=public_perspective,
                    evidence_basis=SPATIAL,
                    visibility_basis=vis_overview,
                    changed_prerequisite=active_window.changed_prerequisite or "objective_timer",
                    consequence=active_window.consequence,
                    latest_feasible_start_ms=active_window.latest_feasible_start_ms,
                    fallback=fallback_text,
                    original_evidence=MonitorMarkEvidence(
                        game_clock_seconds=effective_as_of,
                        source_cursor=effective_as_of,
                        window_status=active_window.status,
                        changed_prerequisite=active_window.changed_prerequisite or "objective_timer",
                        prerequisite_status="UNKNOWN" if active_window.status == "UNKNOWN" else "SATISFIED" if active_window.status == "OPEN" else "UNMET",
                        summary=active_window.status_reason,
                        evidence_ids=[f"archive-cutoff-{effective_as_of}s"],
                        evidence_basis=SPATIAL,
                        visibility_basis=vis_overview,
                    ),
                    later_correction=None,
                    adaptation_alternatives=_adaptation_alternatives_for_mark(
                        f"mark-archive-{effective_as_of}",
                        archive_cutoff_seconds=effective_as_of,
                    ),
                )
            ]

        if state["stage"] in ("DRAFT", "PLAN"):
            detail_cap = 0
        elif state["stage"] == "REPLAY" and state.get("cursor_game_ms") is not None:
            detail_cap = min(stream_cutoff, max(0, int(state["cursor_game_ms"]) // 1000))
        else:
            detail_cap = stream_cutoff
        rec_end = max(0, detail_cap)
        rec_start = max(0, rec_end - 20)

        limitations = [
            "River/pit {x, y} proximity, Control Ward purchases, and ultimate (-r) casts are OBSERVER_SPATIAL_PROXY with TEAM_VISION_UNKNOWN.",
            "Missing ward-placement coordinates always yield status UNKNOWN (TEAM_VISION_UNKNOWN) and are never treated as satisfied.",
            "Scrim live telemetry is not provisioned (SCRIM_FEED_NOT_PROVISIONED); monitoring runs on replay telemetry only.",
            "Dynamic win probability M08 abstains strictly (M08_MODEL_NOT_ADMITTED / MODEL_NOT_ADMITTED).",
        ]

        return PlanMonitorResponse(
            schema_version="1.0",
            workspace_id=state["workspace_id"],
            branch_id=state["branch_id"],
            map_id=state["map_id"],
            game_no=game_no,
            context_hash=context_ref["context_hash"],
            as_of_seconds=effective_as_of,
            max_seconds=max_s,
            include_correction=include_correction,
            source_mode=source_mode,
            synthetic=synthetic,
            availability_basis="VIRTUAL_FILE_ORDER",
            perspective=public_perspective,
            scrim_admission_status="SCRIM_FEED_NOT_PROVISIONED",
            overview_step_seconds=10,
            detail_step_seconds=2,
            recommended_detail_start_seconds=rec_start,
            recommended_detail_end_seconds=rec_end,
            redacted_observer_fields=all_redacted,
            active_window=active_window,
            overview_timeline=overview_bins,
            marks=marks,
            m08_dynamic_win=M08DynamicWinAbstention(),
            limitations=limitations,
        ).model_dump(mode="json")

    def evaluate_window_detail(
        self,
        state: dict[str, Any],
        *,
        start_seconds: int,
        end_seconds: int,
        perspective_kind: str = "TEAM",
        perspective_team_id: str | None = None,
        use_archive: bool | None = None,
    ) -> dict[str, Any]:
        """Load bounded on-demand 2 s positional/NPC detail frames around an active window (<= 120 s span)."""
        if perspective_kind not in ("OBSERVER", "TEAM"):
            raise DomainError("INVALID_SCHEMA", "perspective_kind must be OBSERVER or TEAM.", 422)
        if state["stage"] in ("DRAFT", "PLAN") or state.get("cursor_game_ms") is None:
            raise DomainError(
                "WINDOW_NOT_AVAILABLE",
                "2 s spatial detail is unavailable before replay starts (DRAFT/PLAN stage).",
                409,
                "Lock the draft, activate a plan, and advance the replay cursor before loading 2 s detail.",
            )
        if start_seconds < 0 or end_seconds < start_seconds:
            raise DomainError(
                "INVALID_WINDOW_SPAN",
                "start_seconds must be non-negative and less than or equal to end_seconds.",
                422,
                "Request a valid non-empty 2 s window range.",
            )
        if end_seconds - start_seconds > MAX_DETAIL_SPAN_SECONDS:
            raise DomainError(
                "WINDOW_SPAN_TOO_LARGE",
                f"On-demand 2 s detail span cannot exceed {MAX_DETAIL_SPAN_SECONDS} seconds.",
                422,
                f"Narrow the requested [start_seconds, end_seconds] span to at most {MAX_DETAIL_SPAN_SECONDS} seconds.",
            )

        context = current_context(state)
        context_ref = context_reference(context)
        force_synthetic = (self._archive_spec is None) if use_archive is None else (not use_archive or self._archive_spec is None)
        max_s = SYNTHETIC_STREAM_END_SECONDS if force_synthetic else self._archive_spec.max_seconds
        if start_seconds > max_s:
            raise DomainError(
                "INVALID_WINDOW_SPAN",
                f"start_seconds ({start_seconds}) exceeds stream maximum ({max_s}).",
                422,
                f"Choose a window start within 0..{max_s} seconds.",
            )
        if state["stage"] == "REPLAY":
            cursor_s = min(max_s, max(0, int(state["cursor_game_ms"]) // 1000))
            if start_seconds > cursor_s:
                raise DomainError(
                    "WINDOW_NOT_AVAILABLE",
                    f"Requested start_seconds ({start_seconds}) exceeds current AS_KNOWN_THEN replay cursor ({cursor_s}s).",
                    409,
                    f"Advance the replay cursor to at least {start_seconds}s or query within 0..{cursor_s}s.",
                )
            bounded_end = min(end_seconds, cursor_s, max_s)
        else:
            bounded_end = min(end_seconds, max_s)
        bounded_start = start_seconds

        if is_manual(state):
            valid_teams = team_ids_for(state)
            ally_team = staff_team(state)
            if perspective_kind == "TEAM" and perspective_team_id is not None:
                if perspective_team_id not in valid_teams:
                    raise DomainError(
                        "INVALID_SCHEMA",
                        f"Unknown team_id '{perspective_team_id}' for TEAM perspective.",
                        422,
                    )
                ally_team = perspective_team_id
            public_perspective = Perspective(
                kind=perspective_kind,
                team_id=ally_team if perspective_kind == "TEAM" else None,
            )
            vis = _REDACT_TAG if perspective_kind == "TEAM" else VISIBILITY
            return MonitorWindowDetailResponse(
                schema_version="1.0",
                workspace_id=state["workspace_id"],
                map_id=state["map_id"],
                game_no=state["game_no"],
                context_hash=context_ref["context_hash"],
                source_mode="MANUAL_NO_TELEMETRY",
                synthetic=False,
                perspective=public_perspective,
                step_seconds=2,
                start_seconds=start_seconds,
                end_seconds=end_seconds,
                max_span_seconds=MAX_DETAIL_SPAN_SECONDS,
                frame_count=0,
                evidence_basis=SPATIAL,
                visibility_basis=vis,
                redacted_observer_fields=[],
                frames=[],
            ).model_dump(mode="json")
        extractor, raw_snapshot, (ally_team, _enemy_team), source_mode, synthetic = self._get_extractor_and_snapshot(
            game_no=state["game_no"],
            cutoff_seconds=bounded_end,
            force_synthetic=force_synthetic,
        )
        if perspective_kind == "TEAM" and perspective_team_id is not None:
            if synthetic:
                if perspective_team_id not in TEAM_IDS:
                    raise DomainError(
                        "INVALID_SCHEMA",
                        f"Unknown team_id '{perspective_team_id}' for TEAM perspective.",
                        422,
                    )
                ally_team = perspective_team_id
            elif perspective_team_id not in ("team-ally", *TEAM_IDS):
                raise DomainError(
                    "INVALID_SCHEMA",
                    f"Unknown team_id '{perspective_team_id}' for TEAM perspective.",
                    422,
                )

        filter_perspective = Perspective(
            kind=perspective_kind,
            team_id=ally_team if perspective_kind == "TEAM" else None,
        )
        public_perspective = Perspective(
            kind=perspective_kind,
            team_id=(ally_team if synthetic else "team-ally") if perspective_kind == "TEAM" else None,
        )
        raw_frames = extractor.frame_slice(bounded_start, bounded_end, step_seconds=2)
        filtered, redacted_fields = filter_for_perspective({**raw_snapshot, "frames": raw_frames}, filter_perspective)
        detail_frames = _detail_frames_from_slice(
            filtered["frames"],
            ally_team=ally_team,
            perspective=filter_perspective,
            sanitize_ids=(not synthetic),
        )
        vis = _REDACT_TAG if filter_perspective.kind == "TEAM" else VISIBILITY
        return MonitorWindowDetailResponse(
            schema_version="1.0",
            workspace_id=state["workspace_id"],
            map_id=state["map_id"],
            game_no=state["game_no"],
            context_hash=context_ref["context_hash"],
            source_mode=source_mode,
            synthetic=synthetic,
            perspective=public_perspective,
            step_seconds=2,
            start_seconds=bounded_start,
            end_seconds=bounded_end,
            max_span_seconds=MAX_DETAIL_SPAN_SECONDS,
            frame_count=len(detail_frames),
            evidence_basis=SPATIAL,
            visibility_basis=vis,
            redacted_observer_fields=redacted_fields,
            frames=detail_frames,
        ).model_dump(mode="json")

    def resolve_review_alternative(
        self,
        state: dict[str, Any],
        mark_id: str,
        alternative_id: str,
    ) -> tuple[MonitorEpisodeMark, AdaptationAlternative]:
        """Validate mark_id and alternative_id for POST /v1/workspaces/{id}/review/adapt."""
        fallback_text = (
            state["plan"]["scenario_options"][-1]
            if state.get("plan") and state["plan"].get("scenario_options")
            else "Hold mid wave and trade upper-river objectives when setup prerequisites fail."
        )
        marks = self._build_synthetic_marks(
            state=state,
            as_of_seconds=SYNTHETIC_MAX_SECONDS,
            include_correction=True,
            perspective=Perspective(kind="OBSERVER", team_id=None),
            fallback_text=fallback_text,
        )
        mark = next((item for item in marks if item.mark_id == mark_id), None)
        if mark is None and mark_id.startswith("mark-archive-") and self._archive_spec is not None:
            try:
                sec = int(mark_id.removeprefix("mark-archive-"))
            except ValueError:
                sec = -1
            if 0 <= sec <= self._archive_spec.max_seconds:
                alts = _adaptation_alternatives_for_mark(mark_id, archive_cutoff_seconds=sec)
                plan = state.get("plan")
                mark = MonitorEpisodeMark(
                    mark_id=mark_id,
                    plan_id=plan["plan_id"] if plan else None,
                    plan_version=plan["plan_version"] if plan else None,
                    game_clock_seconds=sec,
                    source_cursor=sec,
                    availability_basis="VIRTUAL_FILE_ORDER",
                    perspective=Perspective(kind="OBSERVER", team_id=None),
                    evidence_basis=SPATIAL,
                    visibility_basis=VISIBILITY,
                    changed_prerequisite="objective_timer",
                    consequence="Archived cutoff mark selected for between-map adaptation.",
                    latest_feasible_start_ms=None,
                    fallback=fallback_text,
                    original_evidence=MonitorMarkEvidence(
                        game_clock_seconds=sec,
                        source_cursor=sec,
                        window_status="CLOSED",
                        changed_prerequisite="objective_timer",
                        prerequisite_status="UNMET",
                        summary=f"Archived cutoff mark at {sec} s.",
                        evidence_ids=[f"archive-cutoff-{sec}s"],
                        evidence_basis=SPATIAL,
                        visibility_basis=VISIBILITY,
                    ),
                    later_correction=None,
                    adaptation_alternatives=alts,
                )
        if mark is None:
            raise DomainError(
                "NOT_FOUND",
                f"Monitor mark '{mark_id}' does not exist for this map review.",
                404,
                "Select one of the completed map's monitor marks.",
            )
        alt = next((item for item in mark.adaptation_alternatives if item.alternative_id == alternative_id), None)
        if alt is None:
            raise DomainError(
                "ILLEGAL_ACTION",
                f"Adaptation alternative '{alternative_id}' is not valid for mark '{mark_id}'.",
                422,
                "Choose one of the listed adaptation alternatives for the selected mark.",
            )
        return mark, alt
