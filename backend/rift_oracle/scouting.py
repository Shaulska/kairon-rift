# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Stage 2 precomputed local opponent scouting store and point-in-time query service.

Serves strictly AS_KNOWN_THEN opponent profiles (released_at + 24h < as_of) from a
read-only local SQLite archive outside Git, or from a self-contained SYNTHETIC_FIXTURE
in-memory database when no external store is configured.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
import heapq
import math
from pathlib import Path
import sqlite3
from statistics import median
import threading
from typing import Any, Callable
from urllib.parse import quote

from .adapters.grid.roles import (
    EMBARGO, ROLES, PlayerEvidence, RoleObservation, TeamEvidence, build_priors, label_team, resolve_flex,
)
from .domain import DomainError, digest
from .fixture import DEFAULT_FIXTURE, PROFILES, TEAM_IDS, is_manual, opponent_team
from .patch_regimes import canonical_patch, evaluate_patch_horizon, parse_patch_version
from .scouting_models import ScoutingProfileResponse, ScoutingTeamsResponse

SPATIAL_CAVEAT = "Observer-perspective 2-second coordinates only. Team vision and ward placement are unknown."
SPARSE_THRESHOLD = 5
ADAPTATION_ALPHA = 0.05
MAX_EPISODES = 20
SCOUTING_STORE_VERSION = "2.1"
SCOUTING_SOURCE_MODES = frozenset({"LOCAL_GRID_ARCHIVE", "LEAGUEPEDIA_ARCHIVE", "SYNTHETIC_FIXTURE"})

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS teams (
    team_id TEXT PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS team_maps (
    series_id TEXT NOT NULL,
    session INTEGER NOT NULL,
    game_id TEXT NOT NULL,
    game_number INTEGER NOT NULL,
    team_id TEXT NOT NULL,
    opponent_id TEXT NOT NULL,
    released_at TEXT NOT NULL,
    source_received_at TEXT,
    as_of TEXT NOT NULL,
    patch TEXT,
    side TEXT NOT NULL,
    outcome_valid INTEGER NOT NULL,
    won INTEGER,
    draft_complete INTEGER NOT NULL,
    first_dragon TEXT NOT NULL,
    any_dragon TEXT NOT NULL,
    void_grub_label TEXT NOT NULL,
    void_grub_basis TEXT,
    spatial_observed_bins INTEGER,
    spatial_first_bot_2p_sec REAL,
    spatial_first_top_2p_sec REAL,
    spatial_mean_bot_300_360 REAL,
    spatial_mean_top_300_360 REAL,
    spatial_mean_bot_480_540 REAL,
    spatial_mean_top_480_540 REAL,
    episode_ref TEXT NOT NULL,
    PRIMARY KEY (series_id, session, game_id, team_id)
);

CREATE TABLE IF NOT EXISTS role_picks (
    series_id TEXT NOT NULL,
    session INTEGER NOT NULL,
    game_id TEXT NOT NULL,
    team_id TEXT NOT NULL,
    released_at TEXT NOT NULL,
    source_received_at TEXT,
    patch TEXT,
    side TEXT NOT NULL,
    champion_name TEXT NOT NULL,
    p1_role TEXT,
    p1_basis TEXT NOT NULL,
    quarantined INTEGER NOT NULL,
    turn INTEGER,
    draft_role_status TEXT,
    draft_resolved_role TEXT,
    blind_status TEXT
);

CREATE TABLE IF NOT EXISTS draft_actions (
    series_id TEXT NOT NULL,
    session INTEGER NOT NULL,
    game_id TEXT NOT NULL,
    team_id TEXT NOT NULL,
    opponent_id TEXT NOT NULL,
    released_at TEXT NOT NULL,
    source_received_at TEXT,
    patch TEXT,
    side TEXT NOT NULL,
    turn INTEGER NOT NULL,
    action_type TEXT NOT NULL,
    champion_name TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_team_maps_team_rel ON team_maps(team_id, released_at, source_received_at);
CREATE INDEX IF NOT EXISTS idx_team_maps_patch_rel ON team_maps(patch, released_at, source_received_at);
CREATE INDEX IF NOT EXISTS idx_team_maps_rel ON team_maps(released_at, source_received_at);
CREATE INDEX IF NOT EXISTS idx_role_picks_team_rel ON role_picks(team_id, released_at, source_received_at);
CREATE INDEX IF NOT EXISTS idx_draft_actions_team_rel ON draft_actions(team_id, released_at, source_received_at, action_type);
CREATE INDEX IF NOT EXISTS idx_draft_actions_opp_rel ON draft_actions(opponent_id, released_at, source_received_at, action_type);
"""


def parse_utc(value: str) -> datetime:
    text = value.strip()
    if len(text) == 10 and text[4] == "-" and text[7] == "-":
        # Interpret bare YYYY-MM-DD dates conservatively as start-of-day UTC (T00:00:00Z)
        # so selecting a match date can never admit intra-day (<24h) matches;
        # full RFC3339 timestamps preserve exact instants.
        text = text + "T00:00:00Z"
    if "T" not in text or not (text.endswith("Z") or "+" in text[10:] or "-" in text[10:]):
        raise ValueError("Timestamp must include date, time, and UTC offset (or YYYY-MM-DD).")
    parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Timestamp must be timezone-aware.")
    return parsed.astimezone(timezone.utc)


def format_utc_sortable(dt: datetime) -> str:
    """SQLite compares timestamps as text. Keep identical precision on both sides."""
    if dt.utcoffset() is None:
        raise ValueError("Timestamp must be timezone-aware.")
    return dt.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def format_utc_wire(dt: datetime) -> str:
    iso = dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    return iso


def wilson_ci(successes: int, total: int, z: float = 1.959963984540054) -> list[float] | None:
    if total <= 0:
        return None
    p = successes / total
    denom = 1.0 + z * z / total
    center = (p + z * z / (2.0 * total)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * total)) / total)) / denom
    return [round(max(0.0, center - half), 4), round(min(1.0, center + half), 4)]


def rate_with_bounds(yes: int, no: int, unknown: int) -> dict[str, Any]:
    known = yes + no
    total = known + unknown
    return {
        "yes": int(yes),
        "no": int(no),
        "unknown": int(unknown),
        "known_denominator": int(known),
        "total_denominator": int(total),
        "known_rate": round(float(yes) / known, 4) if known else None,
        "wilson_95": wilson_ci(yes, known),
        "censoring_bounds": [round(float(yes) / total, 4), round(float(yes + unknown) / total, 4)] if total else None,
    }


def _reconstruct_team_evidence(raw_team: dict[str, dict[str, Any]]) -> TeamEvidence:
    te = TeamEvidence()
    te.completed = True
    te.invalid = False
    for pid, row in raw_team.items():
        te[pid] = PlayerEvidence(
            champion=row.get("champion_name") or row.get("champion_id"),
            neutral=row.get("neutral"),
            cs=row.get("cs"),
            vision=row.get("vision"),
            early_atlas_inventory=bool(row.get("atlas_early", False)),
            early_median=row.get("early_median"),
            quarantined=bool(row.get("quarantined", False)),
        )
    return te


def classify_blind_picks_point_in_time(
    draft_actions: list[dict[str, Any]],
    priors: dict[str, Any],
) -> dict[tuple[str, str], dict[str, Any]]:
    """Classify each team pick as BLIND/RESPONSE/UNCLASSIFIABLE using strictly prior P1 tables."""
    picks_by_team: dict[str, list[str]] = defaultdict(list)
    prefix_roles: dict[str, list[set[str]]] = defaultdict(list)
    result: dict[tuple[str, str], dict[str, Any]] = {}
    for step in sorted(draft_actions, key=lambda item: int(item["turn"])):
        if step["type"] != "pick":
            continue
        tid = str(step["team_id"])
        opp = str(step["opponent_id"])
        champ = str(step["champion_name"])
        picks_by_team[tid].append(champ)
        flex = resolve_flex([(None, c) for c in picks_by_team[tid]], priors)
        pick_marginal = flex.marginals[-1]
        resolved_role: str | None = None
        if len(pick_marginal) == 1:
            resolved_role = next(iter(pick_marginal))
            role_status = "RESOLVED"
        elif len(pick_marginal) > 1:
            role_status = "FLEX_AMBIGUOUS"
        else:
            role_status = "UNKNOWN"
        blind_status = "UNCLASSIFIABLE"
        if resolved_role is not None:
            if {resolved_role} in prefix_roles[opp]:
                blind_status = "RESPONSE"
            elif all(roles and resolved_role not in roles for roles in prefix_roles[opp]):
                blind_status = "BLIND"
        # The new prefix may resolve an earlier flex without changing its historical classification.
        prefix_roles[tid] = [set(m) for m in flex.marginals]
        result[(tid, champ)] = {
            "turn": int(step["turn"]),
            "side": str(step["side"]),
            "draft_role_status": role_status,
            "draft_resolved_role": resolved_role,
            "blind_status": blind_status,
        }
    return result


def populate_scouting_db(
    conn: sqlite3.Connection,
    payload: dict[str, Any],
    *,
    team_names: dict[str, str] | None = None,
    corpus_sha256: str = "",
) -> dict[str, int]:
    """Populate a fresh Stage 2 scouting SQLite DB deterministically from extracted_corpus.json."""
    source_mode = str(payload.get("source_mode") or "LOCAL_GRID_ARCHIVE")
    if source_mode not in SCOUTING_SOURCE_MODES:
        raise ValueError("Invalid scouting source mode.")
    conn.executescript(SCHEMA_SQL)
    names = dict(team_names or {})
    names.update({str(k): str(v) for k, v in (payload.get("team_names") or {}).items()})

    # Collect admitted maps with valid release timestamps in deterministic chronological order.
    all_maps: list[dict[str, Any]] = []
    admitted_series_ids: set[str] = set()
    for series in payload.get("series", ()):
        if not series.get("admitted") or series.get("split") == "regression" or not series.get("released_at"):
            continue
        sid = str(series["series_id"])
        admitted_series_ids.add(sid)
        series_released_at = series["released_at"]
        for m in series.get("maps", ()):
            rel_dt = parse_utc(m.get("released_at") or series_released_at)
            rel_iso = format_utc_sortable(rel_dt)
            source_received_at = m.get("source_received_at")
            received_dt = parse_utc(source_received_at) if source_received_at else None
            if source_mode == "LEAGUEPEDIA_ARCHIVE" and received_dt is None:
                # No admissible availability instant, even for later role priors.
                continue
            as_of_dt = parse_utc(m["as_of"])
            if as_of_dt > rel_dt:
                raise ValueError("Scouting map cannot be released before it starts")
            if received_dt is not None and received_dt < as_of_dt:
                raise ValueError("Scouting source receipt cannot precede the map's event time")
            if m.get("draft_complete"):
                # Validate before updating priors or aggregating either side.
                actions = m.get("draft_actions") or []
                labels = [a.get("champion_name") for a in actions]
                if (not labels or not all(labels) or len(set(labels)) != len(labels)
                        or sum(a.get("type") == "pick" for a in actions) != 10
                        or any(a.get("type") not in ("pick", "ban") for a in actions)):
                    raise ValueError("Invalid complete scouting draft: missing or reused champion or malformed actions")
            all_maps.append({
                **m,
                "series_id": sid,
                "_received_dt": received_dt,
                "_received_iso": format_utc_sortable(received_dt) if received_dt else None,
                "_released_dt": rel_dt,
                "_released_iso": rel_iso,
                "_as_of_dt": as_of_dt,
                "_as_of_iso": format_utc_sortable(as_of_dt),
            })

    reconstruct = source_mode == "LEAGUEPEDIA_ARCHIVE"
    anchor = "_released_dt" if reconstruct else "_as_of_dt"
    all_maps.sort(key=lambda m: (m[anchor], m["series_id"], int(m["session"]), int(m["game_number"]), str(m["game_id"])))

    # Chronological +24h embargoed P1 role labeling and point-in-time blind-pick classification.
    role_history: list[RoleObservation] = []
    pending_heap: list[tuple[datetime, int, list[RoleObservation]]] = []
    heap_seq = 0
    seen_teams: set[str] = set()
    team_map_rows: list[tuple[Any, ...]] = []
    role_pick_rows: list[tuple[Any, ...]] = []
    draft_action_rows: list[tuple[Any, ...]] = []

    for m in all_maps:
        as_of_dt = m["_as_of_dt"]
        rel_dt = m["_released_dt"]
        rel_iso = m["_released_iso"]
        received_iso = m["_received_iso"]
        as_of_iso = m["_as_of_iso"]
        cutoff = m[anchor] - EMBARGO
        while pending_heap and pending_heap[0][0] <= cutoff:
            role_history.extend(heapq.heappop(pending_heap)[2])
        if reconstruct:
            # Reconstruct from mature releases available by this row's batch receipt.
            # A later backfill cannot change a label visible at an earlier receipt.
            priors = build_priors(role_history, m["_received_dt"], released_through=cutoff)
        else:
            priors = build_priors(role_history, as_of_dt)

        sid = m["series_id"]
        session = int(m["session"])
        gid = str(m["game_id"])
        gno = int(m["game_number"])
        patch = str(m["patch"]) if m.get("patch") else None
        t_blue = str(m["team_blue"])
        t_red = str(m["team_red"])
        side_of = {t_blue: "blue", t_red: "red"}
        opp_of = {t_blue: t_red, t_red: t_blue}
        outcome_valid = 1 if m.get("outcome_valid") else 0
        draft_complete = 1 if m.get("draft_complete") else 0
        winner_team = str(m["winner_team_id"]) if m.get("winner_team_id") is not None else None
        macro = m.get("macro") or {}
        first_dragon_team = str(macro["first_dragon_team"]) if macro.get("first_dragon_team") is not None else None
        first_dragon_by_team = macro.get("first_dragon_by_team") or {}
        void_grub_by_team = macro.get("void_grub_by_team") or {}
        spatial_by_team = macro.get("spatial") or {}

        for tid in (t_blue, t_red):
            seen_teams.add(tid)
            f_lbl = "UNKNOWN" if first_dragon_team is None else ("YES" if first_dragon_team == tid else "NO")
            a_lbl = str((first_dragon_by_team.get(tid) or {}).get("label") or "UNKNOWN")
            g_obj = void_grub_by_team.get(tid) or {}
            g_cnt = g_obj.get("count")
            g_lbl = "UNKNOWN" if g_cnt is None else ("YES" if int(g_cnt) > 0 else "NO")
            g_basis = g_obj.get("count_basis")
            sp = spatial_by_team.get(tid) or {}
            won = None if not outcome_valid or winner_team is None else (1 if winner_team == tid else 0)
            episode_ref = f"grid:{sid}:s{session}:g{gno}:{gid}"
            if source_mode == "LEAGUEPEDIA_ARCHIVE":
                # Page titles contain spaces and non-ASCII names that Identifier rejects.
                episode_ref = f"leaguepedia:{quote(gid, safe='')}"
                if len(episode_ref) > 160:
                    episode_ref = f"leaguepedia:{digest(gid)[7:]}"
            team_map_rows.append((
                sid, session, gid, gno, tid, opp_of[tid], rel_iso, received_iso, as_of_iso, patch, side_of[tid],
                outcome_valid, won, draft_complete, f_lbl, a_lbl, g_lbl, g_basis,
                sp.get("observed_bins_240_600"), sp.get("first_bot_river_2p_sec"),
                sp.get("first_top_river_2p_sec"), sp.get("mean_bot_300_360"),
                sp.get("mean_top_300_360"), sp.get("mean_bot_480_540"), sp.get("mean_top_480_540"),
                episode_ref,
            ))

        blind_by_pick: dict[tuple[str, str], dict[str, Any]] = {}
        if draft_complete:
            actions = m.get("draft_actions") or []
            blind_by_pick = classify_blind_picks_point_in_time(actions, priors)
            for step in sorted(actions, key=lambda item: int(item["turn"])):
                draft_action_rows.append((
                    sid, session, gid, str(step["team_id"]), str(step["opponent_id"]),
                    rel_iso, received_iso, patch, str(step["side"]), int(step["turn"]),
                    str(step["type"]), str(step["champion_name"]),
                ))

        new_obs: list[RoleObservation] = []
        p1_players = m.get("p1_players") or {}
        handled_picks: set[tuple[str, str]] = set()
        if outcome_valid and p1_players:
            for tid in (t_blue, t_red):
                raw_team = p1_players.get(tid)
                if not raw_team:
                    continue
                te = _reconstruct_team_evidence(raw_team)
                labels = label_team(te, priors=priors, window="120_420")
                for pid in sorted(raw_team):
                    raw_player = raw_team[pid]
                    cname = str(raw_player.get("champion_name") or raw_player.get("champion_id") or "UNKNOWN")
                    lbl = labels[pid]
                    binfo = blind_by_pick.get((tid, cname))
                    handled_picks.add((tid, cname))
                    role_pick_rows.append((
                        sid, session, gid, tid, rel_iso, received_iso, patch, side_of[tid], cname,
                        lbl.role, lbl.basis, 1 if raw_player.get("quarantined") else 0,
                        binfo["turn"] if binfo else None,
                        binfo["draft_role_status"] if binfo else None,
                        binfo["draft_resolved_role"] if binfo else None,
                        binfo["blind_status"] if binfo else None,
                    ))
                    if lbl.role is not None:
                        new_obs.append(RoleObservation(pid, cname, lbl.role, rel_dt, m["_received_dt"]))

        # Preserve draft_complete blind classifications even when outcome_valid=0 or p1_players absent.
        reported_roles = m.get("reported_roles") or {}
        for (tid, cname), binfo in sorted(blind_by_pick.items()):
            if (tid, cname) in handled_picks:
                continue
            role = (reported_roles.get(tid) or {}).get(cname)
            role_pick_rows.append((
                sid, session, gid, tid, rel_iso, received_iso, patch, binfo["side"], cname,
                role, "SOURCE_REPORTED" if role else "OUTCOME_INVALID_OR_MISSING_P1", 0,
                binfo["turn"], binfo["draft_role_status"], binfo["draft_resolved_role"], binfo["blind_status"],
            ))
            if role:
                new_obs.append(RoleObservation(None, cname, role, rel_dt, m["_received_dt"]))

        if new_obs:
            heap_seq += 1
            heapq.heappush(pending_heap, (rel_dt, heap_seq, new_obs))

    # Deterministic insert ordering for reproducible SQLite files.
    team_map_rows.sort(key=lambda r: (r[6], r[0], r[1], r[2], r[4]))
    role_pick_rows.sort(key=lambda r: (r[4], r[0], r[1], r[2], r[3], r[12] or 0, r[8]))
    draft_action_rows.sort(key=lambda r: (r[5], r[0], r[1], r[2], r[9]))

    conn.executemany(
        "INSERT INTO teams(team_id, name) VALUES (?, ?)",
        [(tid, names.get(tid, f"Team {tid}")) for tid in sorted(seen_teams)],
    )
    conn.executemany(
        """INSERT INTO team_maps VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        team_map_rows,
    )
    conn.executemany(
        """INSERT INTO role_picks VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        role_pick_rows,
    )
    conn.executemany(
        """INSERT INTO draft_actions VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        draft_action_rows,
    )

    counts = {
        "admitted_series": len(admitted_series_ids),
        "admitted_maps": len(all_maps),
        "teams": len(seen_teams),
        "team_maps": len(team_map_rows),
        "role_picks": len(role_pick_rows),
        "draft_actions": len(draft_action_rows),
    }
    meta_rows = [
        ("schema_version", SCOUTING_STORE_VERSION),
        ("source_mode", source_mode),
        ("source_commit", str(payload.get("source_commit") or "")),
        ("corpus_sha256", corpus_sha256),
        *[(k, str(v)) for k, v in sorted(counts.items())],
    ]
    conn.executemany("INSERT INTO meta(key, value) VALUES (?, ?)", meta_rows)
    conn.commit()
    return counts


def _synthetic_scouting_payload() -> dict[str, Any]:
    """Deterministic, credential-free fictional scouting corpus aligned with fixture.py."""
    team_names = {
        "team-ember": "Ember",
        "team-aurora": "Aurora",
        "team-solstice": "Solstice",
        "team-vanguard": "Vanguard",
    }

    def make_players(team_prefix: str, champs: list[str], *, unresolved_top: bool = False) -> dict[str, dict[str, Any]]:
        # Five deterministic players whose P1 telemetry resolves TOP/JUNGLE/MIDDLE/BOTTOM/SUPPORT.
        return {
            f"{team_prefix}-top": {
                "champion_id": champs[0], "champion_name": champs[0],
                "neutral": 8, "cs": 240, "vision": 28.0, "atlas_early": False,
                "early_median": None if unresolved_top else -9200.0, "quarantined": False,
            },
            f"{team_prefix}-jg": {
                "champion_id": champs[1], "champion_name": champs[1],
                "neutral": 185, "cs": 24, "vision": 56.0, "atlas_early": False,
                "early_median": 2100.0, "quarantined": False,
            },
            f"{team_prefix}-mid": {
                "champion_id": champs[2], "champion_name": champs[2],
                "neutral": 14, "cs": 265, "vision": 34.0, "atlas_early": False,
                "early_median": 120.0, "quarantined": False,
            },
            f"{team_prefix}-bot": {
                "champion_id": champs[3], "champion_name": champs[3],
                "neutral": 18, "cs": 285, "vision": 36.0, "atlas_early": False,
                "early_median": 9400.0, "quarantined": False,
            },
            f"{team_prefix}-sup": {
                "champion_id": champs[4], "champion_name": champs[4],
                "neutral": 2, "cs": 32, "vision": 124.0, "atlas_early": True,
                "early_median": 8800.0, "quarantined": False,
            },
        }

    def make_draft(blue: str, red: str, b_bans: list[str], r_bans: list[str], b_picks: list[str], r_picks: list[str], at: str) -> list[dict[str, Any]]:
        order = [
            ("ban", blue, red, b_bans[0]), ("ban", red, blue, r_bans[0]),
            ("ban", blue, red, b_bans[1]), ("ban", red, blue, r_bans[1]),
            ("ban", blue, red, b_bans[2]), ("ban", red, blue, r_bans[2]),
            ("pick", blue, red, b_picks[0]), ("pick", red, blue, r_picks[0]),
            ("pick", red, blue, r_picks[1]), ("pick", blue, red, b_picks[1]),
            ("pick", blue, red, b_picks[2]), ("pick", red, blue, r_picks[2]),
            ("ban", red, blue, r_bans[3]), ("ban", blue, red, b_bans[3]),
            ("ban", red, blue, r_bans[4]), ("ban", blue, red, b_bans[4]),
            ("pick", red, blue, r_picks[3]), ("pick", blue, red, b_picks[3]),
            ("pick", blue, red, b_picks[4]), ("pick", red, blue, r_picks[4]),
        ]
        return [
            {
                "turn": idx, "type": kind, "team_id": tid, "opponent_id": opp,
                "side": "blue" if tid == blue else "red",
                "champion_id": champ, "champion_name": champ, "at": at,
            }
            for idx, (kind, tid, opp, champ) in enumerate(order, 1)
        ]

    # Eight fictional series:
    # - 7 released strictly before 2026-11-30T11:59:59Z - 24h (eligible at default fixture cutoff)
    # - 1 released at 2026-11-30T08:00:00Z (inside 24h embargo for default cutoff, eligible at 2026-12-02)
    specs = [
        # (sid, released_at, as_of, patch, blue, red, winner, f_drag, grub_b, grub_r, sp_b, sp_r, b_picks, r_picks, b_bans, r_bans, unresolved_top)
        ("syn-ser-01", "2026-11-10T16:00:00Z", "2026-11-10T14:00:00Z", "26.22", "team-ember", "team-solstice", "team-ember",
         "team-ember", 0, 3, (332, 410, 1.45, 0.35), (420, 310, 0.45, 1.55),
         ["C01", "C02", "C07", "C04", "C05"], ["C06", "C08", "C09", "C10", "C11"],
         ["C12", "C13", "C14", "C15", "C16"], ["C03", "C17", "C18", "C19", "C20"], False),
        ("syn-ser-02", "2026-11-13T16:00:00Z", "2026-11-13T14:00:00Z", "26.22", "team-vanguard", "team-ember", "team-ember",
         "team-ember", 2, 0, (415, 318, 0.50, 1.40), (326, 404, 1.52, 0.40),
         ["C06", "C08", "C09", "C10", "C11"], ["C01", "C02", "C21", "C04", "C05"],
         ["C07", "C12", "C13", "C14", "C15"], ["C16", "C17", "C18", "C19", "C20"], False),
        ("syn-ser-03", "2026-11-16T16:00:00Z", "2026-11-16T14:00:00Z", "26.23", "team-ember", "team-vanguard", "team-vanguard",
         "team-ember", 1, 2, (338, 396, 1.38, 0.55), (410, 322, 0.62, 1.30),
         ["C01", "C02", "C07", "C04", "C05"], ["C06", "C08", "C09", "C10", "C11"],
         ["C12", "C13", "C14", "C15", "C16"], ["C21", "C17", "C18", "C19", "C20"], False),
        ("syn-ser-04", "2026-11-19T16:00:00Z", "2026-11-19T14:00:00Z", "26.23", "team-solstice", "team-ember", "team-ember",
         "team-ember", 2, None, (428, 305, 0.48, 1.60), (322, 412, 1.60, 0.30),
         ["C06", "C08", "C09", "C10", "C11"], ["C01", "C02", "C07", "C04", "C05"],
         ["C21", "C12", "C13", "C14", "C15"], ["C16", "C17", "C18", "C19", "C20"], False),
        ("syn-ser-05", "2026-11-22T16:00:00Z", "2026-11-22T14:00:00Z", "26.23", "team-ember", "team-aurora", "team-aurora",
         "team-aurora", 3, 0, (390, 312, 0.72, 1.48), (344, 398, 1.32, 0.60),
         ["C22", "C02", "C21", "C04", "C05"], ["C06", "C08", "C07", "C10", "C11"],
         ["C12", "C13", "C14", "C15", "C16"], ["C01", "C17", "C18", "C19", "C20"], True),
        ("syn-ser-06", "2026-11-25T16:00:00Z", "2026-11-25T14:00:00Z", "26.23", "team-aurora", "team-ember", "team-ember",
         "team-ember", 2, 0, (370, 336, 0.90, 1.25), (318, 418, 1.66, 0.28),
         ["C06", "C08", "C09", "C10", "C11"], ["C01", "C02", "C07", "C04", "C05"],
         ["C21", "C12", "C13", "C14", "C15"], ["C16", "C17", "C18", "C19", "C20"], False),
        ("syn-ser-07", "2026-11-27T16:00:00Z", "2026-11-27T14:00:00Z", "26.23", "team-solstice", "team-vanguard", "team-solstice",
         "team-vanguard", 3, 0, (412, 308, 0.55, 1.62), (355, 392, 1.15, 0.65),
         ["C06", "C08", "C09", "C10", "C11"], ["C22", "C02", "C21", "C04", "C05"],
         ["C07", "C12", "C13", "C14", "C15"], ["C16", "C17", "C18", "C19", "C20"], False),
        # Post-embargo future series relative to 2026-11-30T11:59:59Z (released within 24h!)
        ("syn-ser-08-future", "2026-11-30T08:00:00Z", "2026-11-30T06:00:00Z", "26.23", "team-ember", "team-solstice", "team-solstice",
         "team-solstice", 3, 0, (440, 290, 0.20, 1.90), (310, 420, 1.80, 0.20),
         ["C23", "C24", "C25", "C26", "C27"], ["C06", "C08", "C09", "C10", "C11"],
         ["C12", "C13", "C14", "C15", "C16"], ["C01", "C17", "C18", "C19", "C20"], False),
    ]

    series_list = []
    for (sid, rel, as_of, patch, blue, red, winner, f_drag, grub_b, grub_r, sp_b, sp_r,
         b_picks, r_picks, b_bans, r_bans, unresolved_top) in specs:
        series_list.append({
            "series_id": sid,
            "admitted": True,
            "released_at": rel,
            "scheduled_start": as_of,
            "split": "synthetic",
            "maps": [{
                "series_id": sid,
                "session": 1,
                "game_id": f"{sid}-g1",
                "game_number": 1,
                "as_of": as_of,
                "patch": patch,
                "team_blue": blue,
                "team_red": red,
                "team1_id": blue,
                "team2_id": red,
                "outcome_valid": True,
                "winner_team_id": winner,
                "draft_complete": True,
                "blue_picks": b_picks,
                "red_picks": r_picks,
                "blue_bans": b_bans,
                "red_bans": r_bans,
                "draft_actions": make_draft(blue, red, b_bans, r_bans, b_picks, r_picks, as_of),
                "p1_players": {
                    blue: make_players(blue, b_picks, unresolved_top=unresolved_top),
                    red: make_players(red, r_picks, unresolved_top=False),
                },
                "macro": {
                    "first_dragon_team": f_drag,
                    "first_dragon_by_team": {
                        blue: {"label": "YES" if f_drag == blue else "NO"},
                        red: {"label": "YES" if f_drag == red else "NO"},
                    },
                    "void_grub_by_team": {
                        blue: {"count": grub_b, "count_basis": "OBSERVED_LOWER_BOUND" if grub_b else ("AUTHORITATIVE_ZERO_MONOTONE" if grub_b == 0 else None)},
                        red: {"count": grub_r, "count_basis": "OBSERVED_LOWER_BOUND" if grub_r else ("AUTHORITATIVE_ZERO_MONOTONE" if grub_r == 0 else None)},
                    },
                    "spatial": {
                        blue: {
                            "evidence_basis": "OBSERVER_SPATIAL_PROXY",
                            "visibility": "TEAM_VISION_UNKNOWN",
                            "observed_bins_240_600": 90,
                            "first_bot_river_2p_sec": sp_b[0],
                            "first_top_river_2p_sec": sp_b[1],
                            "mean_bot_300_360": sp_b[2],
                            "mean_top_300_360": sp_b[3],
                            "mean_bot_480_540": round(sp_b[2] + 0.35, 3),
                            "mean_top_480_540": round(sp_b[3] + 0.15, 3),
                        },
                        red: {
                            "evidence_basis": "OBSERVER_SPATIAL_PROXY",
                            "visibility": "TEAM_VISION_UNKNOWN",
                            "observed_bins_240_600": 90,
                            "first_bot_river_2p_sec": sp_r[0],
                            "first_top_river_2p_sec": sp_r[1],
                            "mean_bot_300_360": sp_r[2],
                            "mean_top_300_360": sp_r[3],
                            "mean_bot_480_540": round(sp_r[2] + 0.35, 3),
                            "mean_top_480_540": round(sp_r[3] + 0.15, 3),
                        },
                    },
                },
            }],
        })
    return {
        "source_commit": "synthetic-stage02-v1",
        "team_names": team_names,
        "series": series_list,
    }


def _aggregate_objectives(rows: list[sqlite3.Row]) -> dict[str, Any]:
    d_yes = d_no = d_unk = 0
    g_yes = g_no = g_unk = 0
    gy_yes = gy_no = gy_unk = 0
    gn_yes = gn_no = gn_unk = 0
    joint: Counter[str] = Counter()
    for row in rows:
        d = row["first_dragon"]
        g = row["void_grub_label"]
        joint[f"dragon_{d}_grub_{g}"] += 1
        if d == "YES":
            d_yes += 1
            if g == "YES":
                gy_yes += 1
            elif g == "NO":
                gy_no += 1
            else:
                gy_unk += 1
        elif d == "NO":
            d_no += 1
            if g == "YES":
                gn_yes += 1
            elif g == "NO":
                gn_no += 1
            else:
                gn_unk += 1
        else:
            d_unk += 1
        if g == "YES":
            g_yes += 1
        elif g == "NO":
            g_no += 1
        else:
            g_unk += 1
    return {
        "team_maps": len(rows),
        "first_dragon": rate_with_bounds(d_yes, d_no, d_unk),
        "void_grub": rate_with_bounds(g_yes, g_no, g_unk),
        "joint_counts": dict(sorted(joint.items())),
        "grub_given_first_dragon_yes": rate_with_bounds(gy_yes, gy_no, gy_unk),
        "grub_given_first_dragon_no": rate_with_bounds(gn_yes, gn_no, gn_unk),
    }


def _aggregate_spatial(rows: list[sqlite3.Row]) -> dict[str, Any]:
    observed = 0
    bot_2p: list[float] = []
    top_2p: list[float] = []
    bot_300: list[float] = []
    top_300: list[float] = []
    bot_480: list[float] = []
    top_480: list[float] = []
    for row in rows:
        bins = row["spatial_observed_bins"]
        if bins is not None and bins > 0:
            observed += 1
        if row["spatial_first_bot_2p_sec"] is not None:
            bot_2p.append(float(row["spatial_first_bot_2p_sec"]))
        if row["spatial_first_top_2p_sec"] is not None:
            top_2p.append(float(row["spatial_first_top_2p_sec"]))
        if row["spatial_mean_bot_300_360"] is not None:
            bot_300.append(float(row["spatial_mean_bot_300_360"]))
        if row["spatial_mean_top_300_360"] is not None:
            top_300.append(float(row["spatial_mean_top_300_360"]))
        if row["spatial_mean_bot_480_540"] is not None:
            bot_480.append(float(row["spatial_mean_bot_480_540"]))
        if row["spatial_mean_top_480_540"] is not None:
            top_480.append(float(row["spatial_mean_top_480_540"]))
    return {
        "team_maps": len(rows),
        "observed_maps": observed,
        "bot_river_2p_observed": len(bot_2p),
        "bot_river_2p_median_sec": round(float(median(bot_2p)), 1) if bot_2p else None,
        "top_river_2p_observed": len(top_2p),
        "top_river_2p_median_sec": round(float(median(top_2p)), 1) if top_2p else None,
        "mean_bot_300_360": round(sum(bot_300) / len(bot_300), 3) if bot_300 else None,
        "mean_top_300_360": round(sum(top_300) / len(top_300), 3) if top_300 else None,
        "mean_bot_480_540": round(sum(bot_480) / len(bot_480), 3) if bot_480 else None,
        "mean_top_480_540": round(sum(top_480) / len(top_480), 3) if top_480 else None,
    }


def _draft_exercise(team_id, selected_maps, rows, games, *, adaptation=None, later_champion=None):
    """Descriptive replay on already disclosed public rows. No claim of historical service access."""
    turns = defaultdict(list)
    for row in rows:
        key = (str(row["series_id"]), int(row["session"]), str(row["game_id"]))
        if key in selected_maps:
            turns[key].append(row)
    history = defaultdict(list)
    by_game = defaultdict(list)
    for key, number in selected_maps.items():
        ordered = sorted(turns[key], key=lambda row: row["turn"])
        valid = ([r["turn"] for r in ordered] == list(range(1, 21))
                 and len({r["champion_name"] for r in ordered}) == 20
                 and sum(r["action_type"] == "pick" for r in ordered) == 10
                 and sum(r["action_type"] == "pick" and r["team_id"] == team_id for r in ordered) == 5)
        if valid:
            history[key[0], number].append(ordered)
            by_game[number].append((ordered[0]["released_at"], key[0], ordered))
    names = dict.fromkeys(c["champion_name"] for game in games for c in game["top_picks"])
    if later_champion:
        names[later_champion] = None
    samples = defaultdict(dict)
    bans, follow_ups = Counter(), Counter()
    for game in games:
        number = game["game_number"]
        examples = sorted(by_game[number], key=lambda item: (item[0], item[1]))
        for _, _, actions in examples:
            for ban in actions:
                if ban["action_type"] != "ban" or ban["team_id"] == team_id:
                    continue
                bans[ban["champion_name"]] += 1
                for pick in actions:
                    if pick["team_id"] == team_id and pick["action_type"] == "pick" and pick["turn"] > ban["turn"]:
                        follow_ups[ban["champion_name"], pick["champion_name"]] += 1
        top = {row["champion_name"]: row for row in game["top_picks"]}
        for name in names:
            candidate = top.get(name, {})
            counts = dict.fromkeys(("open_maps", "picked_when_open", "prior_pick", "banned", "taken",
                                    "first_team_pick", "b1_first", "b1_open", "b1_picked"), 0)
            unknown = game["maps"] - len(examples)
            for stamp, sid, actions in examples:
                previous = [history[sid, i] for i in range(1, number)]
                if any(len(m) != 1 or m[0][0]["released_at"] >= stamp for m in previous):
                    unknown += 1
                    continue
                spent = {a["champion_name"] for m in previous for a in m[0] if a["action_type"] == "pick"}
                if any(a["champion_name"] in spent for a in actions if a["action_type"] == "pick"):
                    unknown += 1  # Observed picks contradict the assumed global lockout.
                    continue
                first = next(a["turn"] for a in actions if a["team_id"] == team_id and a["action_type"] == "pick")
                early = next((a for a in actions if a["turn"] < first and a["champion_name"] == name), None)
                if name in spent:
                    counts["prior_pick"] += 1
                elif early:
                    counts["banned" if early["action_type"] == "ban" else "taken"] += 1
                else:
                    counts["open_maps"] += 1
                    pick = next((a for a in actions if a["champion_name"] == name and
                                 a["action_type"] == "pick" and a["team_id"] == team_id), None)
                    counts["picked_when_open"] += int(bool(pick))
                    counts["first_team_pick"] += int(bool(pick) and pick["turn"] == first)
                    if first == next(a["turn"] for a in actions if a["action_type"] == "pick"):
                        counts["b1_open"] += 1
                        counts["b1_picked"] += int(bool(pick))
                        counts["b1_first"] += int(bool(pick) and pick["turn"] == first)
            n_open = counts["open_maps"]
            picked = counts["picked_when_open"]
            candidate.update(
                k_picked=picked, n_open=n_open, n_total=game["maps"], unknown_count=unknown,
                first_turn_k=counts["first_team_pick"],
                access_exclusions={key: counts[key] for key in ("prior_pick", "banned", "taken")},
                pick_when_open_rate=picked / n_open if n_open else None,
            )
            samples[name][number] = candidate
            if name in top:
                game["opening_access"].append(dict(champion_name=name, unknown=unknown, **counts))
        if not examples:
            continue
        stamp, sid, last = examples[-1]
        earlier = [actions for date, series, actions in examples if date < stamp and series != sid]
        if earlier:
            def own_picks(actions):
                return [a["champion_name"] for a in actions if a["team_id"] == team_id and a["action_type"] == "pick"]
            frequency = Counter(c for actions in earlier for c in own_picks(actions))
            game["recall"] = {
                "released_at": stamp, "earlier_maps": len(earlier),
                "frequent_picks": [row["champion_name"] for row in _top_champions(frequency, len(earlier))],
                "actual_picks": own_picks(last),
                "missed_access": {},
            }
            previous = [history[sid, i] for i in range(1, number)]
            complete = all(len(m) == 1 and m[0][0]["released_at"] < stamp for m in previous)
            spent = {a["champion_name"] for m in previous if len(m) == 1 for a in m[0] if a["action_type"] == "pick"}
            conflict = any(a["champion_name"] in spent for a in last if a["action_type"] == "pick")
            first = next(a["turn"] for a in last if a["team_id"] == team_id and a["action_type"] == "pick")
            for name in game["recall"]["frequent_picks"]:
                if name in game["recall"]["actual_picks"]:
                    continue
                early = next((a for a in last if a["turn"] < first and a["champion_name"] == name), None)
                reason = "open at first team pick"
                if not complete or conflict:
                    reason = "prior access unknown"
                elif name in spent:
                    reason = "spent earlier"
                elif early:
                    reason = "banned before first team pick" if early["action_type"] == "ban" else "taken before first team pick"
                game["recall"]["missed_access"][name] = reason

    if adaptation is None:
        return None

    def combine(records):
        picked = sum(r["k_picked"] for r in records)
        opened = sum(r["n_open"] for r in records)
        return dict(k_picked=picked, n_open=opened, unknown_count=sum(r["unknown_count"] for r in records),
                    wilson_95=wilson_ci(picked, opened))

    adaptation["comparisons"] = [
        dict(champion_name=name, game_one=combine([records[1]]),
             game_three_plus=combine([records[n] for n in (3, 4, 5)]))
        for name, records in samples.items()
    ]
    adaptation["after_ban"] = [
        dict(ban=ban, pick=pick, count=count, maps=bans[ban])
        for (ban, pick), count in sorted(follow_ups.items(), key=lambda pair: (-pair[1], pair[0]))[:5]
    ]
    return (samples[later_champion][1] if later_champion else None), by_game[1]


def _opening_ban_findings(team_id, game, drafts, team_maps, role_rows, cutoff):
    """Compare observed Game 1 branches using only the profile's eligible Leaguepedia rows."""
    def key(row):
        return row["series_id"], row["session"], row["game_id"]

    tops = defaultdict(list)
    for row in role_rows:
        if row["p1_role"] == "TOP" and row["p1_basis"] == "SOURCE_REPORTED" and not row["quarantined"]:
            tops[key(row)].append(row)
    series = defaultdict(list)
    for row in team_maps:
        series[row["series_id"], row["session"], row["game_number"]].append(row)

    observations = []
    for stamp, sid, actions in drafts:
        identity = key(actions[0])
        first = series[sid, identity[1], 1]
        if len(first) != 1 or key(first[0]) != identity:
            continue
        second = series[sid, identity[1], 2]
        won = None
        if (len(second) == 1 and stamp < second[0]["released_at"] and second[0]["outcome_valid"]
                and second[0]["opponent_id"] == first[0]["opponent_id"]):
            won = second[0]["won"]
        top = tops[identity][0] if len(tops[identity]) == 1 else None
        bans = {a["champion_name"]: a for a in actions if a["action_type"] == "ban"}
        observations.append((bans, top, won))

    findings = {}
    for pick in game["top_picks"]:
        name = pick["champion_name"]
        # Compare the same champions in both cohorts. A self-ban belongs in neither.
        picks = [Counter(), Counter()]
        results = [Counter(), Counter()]
        for bans, top, won in observations:
            ban = bans.get(name)
            if ban and ban["team_id"] == team_id:
                continue
            group = 0 if ban else 1
            if top and top["turn"] is not None and (not ban or top["turn"] > ban["turn"]):
                picks[group][top["champion_name"]] += 1
            if won in (0, 1):
                results[group][won] += 1

        after, without = picks
        leaders = sorted(after, key=lambda c: (-after[c], c))[:3]
        comparison = ", ".join(
            f"{c} {after[c]}/{after.total()} vs "
            + (f"{without[c]}/{without.total()}" if without else "unknown") for c in leaders
        ) or "No reported top picks after this ban"
        records = [f"{r[1]}–{r[0]}" if r else "unknown" for r in results]
        sparse = min(c.total() for c in (*picks, *results)) < SPARSE_THRESHOLD
        findings[f"1:ban:{name}"] = {
            "finding_id": f"game-1-ban-{name}", "axis": "SERIES_ADAPTATION",
            "title": f"Game 1 · {name} ban vs no ban",
            "summary": (
                f"Top picks after an opposing {name} ban vs no {name} ban by either team · {comparison}. "
                f"Excluded {game['maps'] - after.total() - without.total()} drafts from the top comparison."
            ),
            "evidence_basis": "OBSERVED_DRAFT", "visibility": "PUBLIC_DRAFT",
            "denominator": after.total() + without.total(), "cutoff": cutoff,
            "suggested_assumption": (
                "Small sample. No ban recommendation." if sparse or pick["n_open"] < SPARSE_THRESHOLD
                or pick["k_picked"] < 3 else
                f"Option for Game 1 · Ban {name} early and prepare a Game 2 answer."
            ),
            "caveat": (
                f"Game 2 W–L after an opposing Game 1 {name} ban · {records[0]} vs {records[1]} without a ban. "
                + ("Small sample. " if sparse else "")
                + "Only known results in the same series count. Opponents, patches and sides vary. "
                "These records cannot establish the effect of the ban."
            ),
        }
    return findings


def _top_champions(counts: Counter[str], total: int, limit: int = 5) -> list[dict[str, Any]]:
    if total <= 0:
        return []
    ordered = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:limit]
    return [
        {"champion_name": name, "count": int(count), "share": round(float(count) / total, 4)}
        for name, count in ordered
    ]


def _series_adaptation_finding(
    team_id: str,
    team_name: str,
    cutoff: str,
    series_picks: dict[str, dict[int, list[str]]],
    *, adaptation=None,
) -> dict[str, Any] | None:
    """Test whether the team uses a champion more often in Games 2-5 than under random map order.

    Within one series every order of the maps is equally likely under chance, so the
    number of Game 1 picks has an exact distribution. The team pool holds dozens of
    champions; the result is corrected for each one checked.
    """
    paired = [games for games in series_picks.values() if 1 in games and len(games) > 1]
    early = Counter(champion for games in paired for champion in games[1])
    later = Counter(champion for games in paired for number, picks in games.items() if number > 1 for champion in picks)
    chances: dict[str, list[float]] = defaultdict(list)
    for games in paired:
        for champion, maps in Counter(champion for picks in games.values() for champion in picks).items():
            chances[champion].append(maps / len(games))
    tested = {champion: values for champion, values in chances.items() if len(values) >= SPARSE_THRESHOLD}
    results = []
    if adaptation is not None:
        adaptation.update(paired_series_count=len(paired), champions_tested=len(tested))
    for champion, values in tested.items():
        distribution = [1.0]
        for chance in values:
            distribution = [
                (distribution[k] * (1 - chance) if k < len(distribution) else 0.0)
                + (distribution[k - 1] * chance if k else 0.0)
                for k in range(len(distribution) + 1)
            ]
        results.append((min(1.0, sum(distribution[:early[champion] + 1]) * len(tested)), champion))
    if not results or min(results)[0] > ADAPTATION_ALPHA:
        return None
    champion = min(results)[1]
    if adaptation is not None:
        adaptation["later_champion"] = champion
    later_maps = sum(len(games) - 1 for games in paired)
    return {
        "finding_id": f"scout:{team_id}:SERIES_ADAPTATION:{cutoff[:10]}",
        "axis": "SERIES_ADAPTATION",
        "title": "Observed later-game usage",
        "adjusted_p_value": min(results)[0],
        "summary": (
            f"{champion} was used more often in later games. {team_name} picked {champion} in {early[champion]}/{len(paired)} Game 1 maps "
            f"({_pct(early[champion] / len(paired))}) and {later[champion]}/{later_maps} maps in Games 2–5 "
            f"({_pct(later[champion] / later_maps)}) of the same {len(paired)} series."
        ),
        "evidence_basis": "OBSERVED_DRAFT",
        "visibility": "PUBLIC_DRAFT",
        "denominator": len(paired) + later_maps,
        "cutoff": cutoff,
        "suggested_assumption": (
            f"Review whether to reserve a ban for {champion} in later maps if it remains legal and available; "
            "confirm against today's opponent pool before locking."
        ),
        "caveat": (
            f"Map order alone would explain this in under {ADAPTATION_ALPHA:.0%} of cases after correcting for the "
            f"{len(tested)} champions checked. Not adjusted for side, opponent, bans or roster changes. "
            "Verify the current patch, roster and draft state."
        ),
    }


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{round(value * 100, 1)}%"


def _build_decision_findings(
    team_id: str,
    team_name: str,
    as_of_wire: str,
    cutoff_wire: str,
    eligible_maps: int,
    role_summary: dict[str, Any],
    blind_summary: dict[str, Any],
    objectives: dict[str, Any],
    spatial: dict[str, Any],
    *,
    source_mode: str,
) -> list[dict[str, Any]]:
    reported_roles = source_mode == "LEAGUEPEDIA_ARCHIVE"
    date_tag = as_of_wire[:10]
    findings: list[dict[str, Any]] = []
    if eligible_maps == 0:
        return findings

    # 1. Objective trade-off finding (OBSERVED_OBJECTIVE)
    team_fd = objectives["team"]["first_dragon"]
    peer_fd = objectives["matched_patch_peers"]["first_dragon"]
    team_vg = objectives["team"]["void_grub"]
    peer_vg = objectives["matched_patch_peers"]["void_grub"]
    fd_known = team_fd["known_denominator"]
    if fd_known > 0 or team_vg["known_denominator"] > 0:
        findings.append({
            "finding_id": f"scout:{team_id}:OBJECTIVE_TRADEOFF:{date_tag}",
            "axis": "OBJECTIVE_TRADEOFF",
            "title": "0-10 min First Dragon vs Void Grubs trade-off",
            "summary": (
                f"{team_name} took First Dragon in {team_fd['yes']}/{fd_known} known maps ({_pct(team_fd['known_rate'])}, "
                f"peers {_pct(peer_fd['known_rate'])}) and Void Grubs in {team_vg['yes']}/{team_vg['known_denominator']} "
                f"known maps ({_pct(team_vg['known_rate'])}, peers {_pct(peer_vg['known_rate'])})."
            ),
            "evidence_basis": "OBSERVED_OBJECTIVE",
            "visibility": "OBSERVER_OBJECTIVE",
            "denominator": eligible_maps,
            "cutoff": cutoff_wire,
            "suggested_assumption": (
                f"Prepare early bot/top trade around {team_name}'s 0-10 min Dragon vs Void Grubs priority "
                f"(eligible n={eligible_maps})."
            ),
            "caveat": "Descriptive 0-10 min count only; censoring bounds reflect unknown maps and MODEL_NOT_ADMITTED applies.",
        })

    # 2. Role pool & blind pick finding
    top_role_bits = []
    for entry in role_summary["roles"]:
        if entry["top_champions"]:
            champ = entry["top_champions"][0]
            top_role_bits.append(f"{entry['role']}: {champ['champion_name']} ({champ['count']}/{entry['resolved_picks']})")
    blind_known = blind_summary["blind_picks"] + blind_summary["response_picks"]
    if role_summary["resolved_picks"] > 0 or blind_known > 0:
        lead_roles = ", ".join(top_role_bits[:3]) if top_role_bits else "No resolved role lead"
        findings.append({
            "finding_id": f"scout:{team_id}:ROLE_POOL_BLIND:{date_tag}",
            "axis": "ROLE_POOL_BLIND",
            "title": "Role-resolved champion pool and Blind Pick %",
            "summary": (
                f"{team_name} {'role' if reported_roles else 'P1'} pool leads: {lead_roles}. Point-in-time Blind Pick rate: "
                f"{blind_summary['blind_picks']}/{blind_known} resolved picks ({_pct(blind_summary['blind_rate_among_resolved'])}; "
                f"{blind_summary['flex_ambiguous']} flex-ambiguous, {blind_summary['unknown_role']} unknown)."
            ),
            "evidence_basis": "OBSERVED_DRAFT" if reported_roles else "OBSERVED_OBJECTIVE",
            "visibility": "PUBLIC_DRAFT" if reported_roles else "OBSERVER_OBJECTIVE",
            "denominator": eligible_maps,
            "cutoff": cutoff_wire,
            "suggested_assumption": (
                f"Account for {team_name}'s role-resolved comfort picks and blind-pick flexibility when locking opening bans."
            ),
            "caveat": (
                "Roles are the ones Leaguepedia editors recorded for each pick; blind status is inferred from earlier maps only."
                if reported_roles else
                "P1 roles come from GRID telemetry heuristics (independent role accuracy NOT_MEASURED); flex uncertainty remains explicit."
            ),
        })

    # 3. Spatial river-entry proxy finding (OBSERVER_SPATIAL_PROXY + TEAM_VISION_UNKNOWN)
    team_sp = spatial["team"]
    peer_sp = spatial["matched_patch_peers"]
    if team_sp["observed_maps"] > 0:
        bot_med = f"{team_sp['bot_river_2p_median_sec']}s" if team_sp["bot_river_2p_median_sec"] is not None else "n/a"
        peer_bot_med = f"{peer_sp['bot_river_2p_median_sec']}s" if peer_sp["bot_river_2p_median_sec"] is not None else "n/a"
        top_med = f"{team_sp['top_river_2p_median_sec']}s" if team_sp["top_river_2p_median_sec"] is not None else "n/a"
        findings.append({
            "finding_id": f"scout:{team_id}:RIVER_ENTRY_PROXY:{date_tag}",
            "axis": "RIVER_ENTRY_PROXY",
            "title": "Early river-entry proximity (observer spatial proxy)",
            "summary": (
                f"{team_name} median first 2-player river entry: bot {bot_med} (peers {peer_bot_med}), "
                f"top {top_med}; mean 300-360s river presence bot={team_sp['mean_bot_300_360']} / top={team_sp['mean_top_300_360']}."
            ),
            "evidence_basis": "OBSERVER_SPATIAL_PROXY",
            "visibility": "TEAM_VISION_UNKNOWN",
            "denominator": team_sp["observed_maps"],
            "cutoff": cutoff_wire,
            "suggested_assumption": (
                f"Set early river-contest timing against {team_name}'s observed 2-player entry window while verifying vision in game."
            ),
            "caveat": SPATIAL_CAVEAT,
        })

    return findings


class ScoutingService:
    """Read-only point-in-time opponent scouting service (external SQLite or synthetic fixture)."""

    def __init__(self, db_path: Path | None = None):
        self.active_reset_patch: Callable[[], str | None] = lambda: None
        self._lock = threading.Lock()
        self._mem_conn: sqlite3.Connection | None = None
        if db_path is not None:
            resolved = Path(db_path).resolve()
            if not resolved.is_file():
                raise FileNotFoundError(f"Scouting SQLite store not found: {resolved}")
            self._db_path: Path | None = resolved
            quoted_path = quote(resolved.as_posix(), safe="/:")
            with closing(sqlite3.connect(f"file:{quoted_path}?mode=ro", uri=True)) as conn:
                row = conn.execute("SELECT value FROM meta WHERE key = 'source_mode'").fetchone()
                version = conn.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
                receipt_schemas = []
                for table in ("team_maps", "role_picks", "draft_actions"):
                    columns = {column[1] for column in conn.execute(f"PRAGMA table_info({table})")}
                    receipt_schemas.append("source_received_at" in columns)
            self.source_mode = str(row[0]) if row else "LOCAL_GRID_ARCHIVE"
            if self.source_mode not in SCOUTING_SOURCE_MODES - {"SYNTHETIC_FIXTURE"}:
                raise ValueError("Scouting SQLite store has an unsupported source mode.")
            if any(receipt_schemas) and not all(receipt_schemas):
                raise ValueError("Scouting SQLite store has an incomplete receipt-time schema.")
            self._source_received_available = all(receipt_schemas)
            if self._source_received_available and version != (SCOUTING_STORE_VERSION,):
                raise ValueError("Rebuild the derived scouting store with per-map receipts before use.")
            if self.source_mode == "LEAGUEPEDIA_ARCHIVE" and not self._source_received_available:
                raise ValueError("Leaguepedia scouting store must be rebuilt with source receipt timestamps.")
            self.synthetic = False
        else:
            self._db_path = None
            self.source_mode = "SYNTHETIC_FIXTURE"
            self.synthetic = True
            self._source_received_available = True
            conn = sqlite3.connect(":memory:", check_same_thread=False)
            conn.row_factory = sqlite3.Row
            populate_scouting_db(conn, _synthetic_scouting_payload(), corpus_sha256="synthetic-stage02-v1")
            conn.execute("PRAGMA query_only = ON")
            self._mem_conn = conn

    @contextmanager
    def _connection(self):
        if self._mem_conn is not None:
            with self._lock:
                yield self._mem_conn
            return
        assert self._db_path is not None
        quoted_path = quote(self._db_path.as_posix(), safe="/:")
        uri = f"file:{quoted_path}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only = ON")
        try:
            yield conn
        finally:
            conn.close()

    def close(self) -> None:
        with self._lock:
            if self._mem_conn is not None:
                self._mem_conn.close()
                self._mem_conn = None

    def validate_plan_findings(self, state: dict, findings: list[dict], *, attaching: bool) -> None:
        """Resolve client references against server evidence in the locked workspace."""
        if is_manual(state):
            opponent = opponent_team(state)
        else:
            # All current rehearsal profiles use the same fictional pair, regardless
            # of side or first pick. Never infer a real team from its display name.
            if not self.synthetic or state.get("fixture_id") not in (DEFAULT_FIXTURE, *PROFILES):
                raise DomainError("SCOUTING_SCOPE", "This source is for comparison only in this workspace.")
            opponent = TEAM_IDS[1]
        cutoff = parse_utc(state["history_cutoff"])
        profiles: dict[tuple[str, str, str], dict] = {}
        for item in findings:
            if item["team_id"] != opponent or item["source_mode"] != self.source_mode:
                raise DomainError("SCOUTING_SCOPE", "Select this series' opponent and matching source.")
            if parse_utc(item["as_of"]) > cutoff:
                raise DomainError("SCOUTING_SCOPE", "Scouting after the workspace cutoff is for comparison only.")
            if attaching and item.get("attached_at") is not None:
                raise DomainError("SCOUTING_SCOPE", "The server records the attachment time.")
            if "\x00" in item["target_assumption"]:
                raise DomainError("INVALID_SCHEMA", "Invalid plan assumption.")
            parts = item["finding_id"].split(":")
            if len(parts) != 5 or parts[:2] != ["scout", "v2"]:
                raise DomainError("SCOUTING_SCOPE", "Select a finding from the current scouting profile.")
            patch, floor = parts[2:4]
            key = (item["as_of"], patch, floor)
            if key not in profiles:
                profiles[key] = self.build_profile(
                    opponent, item["as_of"], patch=None if patch == "all" else patch,
                    from_patch=None if floor == "auto" else floor,
                )
            profile = profiles[key]
            available = [*profile["decision_findings"], *profile.get("access_findings", {}).values()]
            candidate = next((f for f in available if f["finding_id"] == item["finding_id"]), None)
            fields = ("axis", "evidence_basis", "visibility", "summary", "denominator", "cutoff")
            if (candidate is None or profile["regime"]["crosses_regime_reset_boundary"]
                    or item["team_name"] != profile["team_name"]
                    or any(item[k] != candidate[k] for k in fields)):
                raise DomainError(
                    "SCOUTING_SCOPE", "The finding is not supported by the current evidence or patch era.", 422,
                    "Choose a current opponent finding. If the evidence changed after preparation, start a fresh rehearsal.",
                )

    def refresh_plan_findings(self, state: dict) -> int:
        """Withdraw superseded evidence before preparing a new, unapproved revision.

        Changes only this transaction's working copy. Prior plans, reviewed map
        receipts and their immutable contexts keep the original evidence.
        """
        current = state.get("attached_scouting_findings") or []
        kept = []
        for item in current:
            try:
                self.validate_plan_findings(state, [item], attaching=False)
            except DomainError as exc:
                if exc.code != "SCOUTING_SCOPE":
                    raise
            else:
                kept.append(item)
        if len(current) != len(kept):
            state["attached_scouting_findings"] = kept
            if state.get("assessment"):
                state["assessment"]["attached_scouting_findings"] = kept.copy()
        return len(current) - len(kept)

    def receipt_filter(self, column: str = "source_received_at", bind: str = "?") -> str:
        """Only observer archives without historical receipt data may use release alone."""
        if not self._source_received_available:
            return ""
        if self.source_mode == "LEAGUEPEDIA_ARCHIVE":
            return f" AND {column} <= {bind}"
        return f" AND ({column} IS NULL OR {column} <= {bind})"

    def list_teams(self, as_of: str | None = None) -> dict[str, Any]:
        as_of_dt: datetime | None = None
        cutoff_iso: str | None = None
        as_of_wire: str | None = None
        receipt_join_filter = self.receipt_filter("m.source_received_at")
        receipt_filter = self.receipt_filter()
        if as_of is not None and as_of.strip():
            try:
                as_of_dt = parse_utc(as_of)
                cutoff_iso = format_utc_sortable(as_of_dt - EMBARGO)
                as_of_wire = format_utc_sortable(as_of_dt)
            except (ValueError, OverflowError) as exc:
                raise DomainError("INVALID_SCHEMA", f"Invalid as_of timestamp: {exc}", 422) from exc

        with self._connection() as conn:
            if cutoff_iso is not None:
                team_rows = conn.execute(
                    f"""
                    SELECT
                        t.team_id,
                        t.name,
                        COUNT(m.game_id) AS map_count,
                        COUNT(DISTINCT m.series_id) AS series_count,
                        MIN(m.released_at) AS earliest_release,
                        MAX(m.released_at) AS latest_release
                    FROM teams t
                    INNER JOIN team_maps m ON m.team_id = t.team_id AND m.released_at < ?{receipt_join_filter}
                    GROUP BY t.team_id, t.name
                    ORDER BY map_count DESC, t.name ASC, t.team_id ASC
                    """,
                    (cutoff_iso, as_of_wire) if self._source_received_available else (cutoff_iso,),
                ).fetchall()
                patch_rows = conn.execute(
                    f"""
                    SELECT DISTINCT team_id, patch
                    FROM team_maps
                    WHERE patch IS NOT NULL AND released_at < ?{receipt_filter}
                    ORDER BY patch ASC
                    """,
                    (cutoff_iso, as_of_wire) if self._source_received_available else (cutoff_iso,),
                ).fetchall()
            else:
                required = self.source_mode == "LEAGUEPEDIA_ARCHIVE"
                team_rows = conn.execute(
                    f"""
                    SELECT
                        t.team_id,
                        t.name,
                        COUNT(m.game_id) AS map_count,
                        COUNT(DISTINCT m.series_id) AS series_count,
                        MIN(m.released_at) AS earliest_release,
                        MAX(m.released_at) AS latest_release
                    FROM teams t
                    LEFT JOIN team_maps m ON m.team_id = t.team_id
                    {"WHERE m.source_received_at IS NOT NULL" if required else ""}
                    GROUP BY t.team_id, t.name
                    ORDER BY map_count DESC, t.name ASC, t.team_id ASC
                    """
                ).fetchall()
                patch_rows = conn.execute(
                    "SELECT DISTINCT team_id, patch FROM team_maps WHERE patch IS NOT NULL"
                    + (" AND source_received_at IS NOT NULL" if required else "") + " ORDER BY patch ASC"
                ).fetchall()
            receipt_row = (
                conn.execute("SELECT MAX(source_received_at) AS latest_receipt FROM team_maps").fetchone()
                if self._source_received_available else None
            )

        patches_by_team: dict[str, list[str]] = defaultdict(list)
        all_patches: set[str] = set()
        for prow in patch_rows:
            patches_by_team[str(prow["team_id"])].append(str(prow["patch"]))
            all_patches.add(str(prow["patch"]))

        teams: list[dict[str, Any]] = []
        releases: list[datetime] = []
        for row in team_rows:
            earliest = format_utc_wire(parse_utc(row["earliest_release"])) if row["earliest_release"] else None
            latest = format_utc_wire(parse_utc(row["latest_release"])) if row["latest_release"] else None
            if row["earliest_release"]:
                releases.append(parse_utc(row["earliest_release"]))
            if row["latest_release"]:
                releases.append(parse_utc(row["latest_release"]))
            teams.append({
                "team_id": str(row["team_id"]),
                "name": str(row["name"]),
                "map_count": int(row["map_count"]),
                "series_count": int(row["series_count"]),
                "patches": sorted(patches_by_team.get(str(row["team_id"]), []), key=parse_patch_version),
                "earliest_release": earliest,
                "latest_release": latest,
            })

        if as_of_dt is not None:
            default_as_of = format_utc_wire(as_of_dt)
        elif self.synthetic:
            default_as_of = "2026-11-30T11:59:59Z"
        else:
            default_candidates = [max(releases) + timedelta(hours=25)] if releases else []
            if receipt_row and receipt_row["latest_receipt"]:
                default_candidates.append(parse_utc(receipt_row["latest_receipt"]) + timedelta(microseconds=1))
            default_as_of = format_utc_wire(max(default_candidates)) if default_candidates else "2026-11-30T11:59:59Z"

        return ScoutingTeamsResponse.model_validate({
            "schema_version": "1.0",
            "source_mode": self.source_mode,
            "synthetic": self.synthetic,
            "model_admission": "MODEL_NOT_ADMITTED",
            "embargo_hours": 24,
            "patches": sorted(all_patches, key=parse_patch_version),
            "earliest_release": format_utc_wire(min(releases)) if releases else None,
            "latest_release": format_utc_wire(max(releases)) if releases else None,
            "default_as_of": default_as_of,
            "teams": teams,
        }).model_dump(mode="json")

    def profile(
        self,
        team_id: str,
        as_of: str | None = None,
        patch: str | None = None,
        *,
        from_patch: str | None = None,
        active_reset_patch: str | None = None,
    ) -> dict[str, Any]:
        resolved_as_of = as_of if as_of is not None else self.list_teams()["default_as_of"]
        return self.build_profile(
            team_id,
            resolved_as_of,
            patch=patch,
            from_patch=from_patch,
            active_reset_patch=active_reset_patch,
        )

    def build_profile(
        self, team_id: str, as_of: str, patch: str | None = None, *,
        from_patch: str | None = None, active_reset_patch: str | None = None,
    ) -> dict[str, Any]:
        if not team_id or not team_id.strip():
            raise DomainError("INVALID_SCHEMA", "team_id is required.", 422)
        try:
            as_of_dt = parse_utc(as_of)
            cutoff_dt = as_of_dt - EMBARGO
        except (ValueError, OverflowError) as exc:
            raise DomainError("INVALID_SCHEMA", f"Invalid as_of timestamp: {exc}", 422) from exc
        cutoff_iso = format_utc_sortable(cutoff_dt)
        as_of_wire = format_utc_wire(as_of_dt)
        cutoff_wire = format_utc_wire(cutoff_dt)
        received_by = format_utc_sortable(as_of_dt)
        receipt_filter = self.receipt_filter()
        receipt_filter_named = self.receipt_filter(bind=":as_of")
        patch_filter = canonical_patch(patch) if patch is not None else None
        if from_patch is not None:
            from_patch = canonical_patch(from_patch)
        reset = active_reset_patch or self.active_reset_patch()
        if reset is not None:
            reset = canonical_patch(reset)
        reset_version = parse_patch_version(reset) if reset else None

        with self._connection() as conn:
            team_row = conn.execute(
                "SELECT team_id, name FROM teams WHERE team_id = ?", (team_id,)
            ).fetchone()
            if team_row is None:
                raise DomainError("NOT_FOUND", f"Unknown opponent team_id: {team_id}", 404)
            team_name = str(team_row["name"])

            params: list[Any] = [team_id, cutoff_iso]
            if self._source_received_available:
                params.append(received_by)
            # Count missing provenance before narrowing the cutoff-eligible cohort.
            team_maps = conn.execute(
                f"""
                SELECT * FROM team_maps
                WHERE team_id = ? AND released_at < ?{receipt_filter}
                ORDER BY released_at DESC, series_id DESC, session DESC, game_number DESC
                """,
                params,
            ).fetchall()
            missing_patch_maps = sum(r["patch"] is None for r in team_maps)
            if patch_filter:
                exact = parse_patch_version(patch_filter)
                team_maps = [r for r in team_maps if r["patch"] and parse_patch_version(r["patch"]) == exact]
            horizon = evaluate_patch_horizon((r["patch"] for r in team_maps), reset, from_patch)
            if horizon.effective_from_patch:
                floor = parse_patch_version(horizon.effective_from_patch)
                team_maps = [r for r in team_maps if r["patch"] and parse_patch_version(r["patch"]) >= floor]

            # A single numeric patch can have multiple stored spellings across teams.
            matched_patches = sorted({r["patch"] for r in team_maps if r["patch"]}, key=parse_patch_version)
            versions = {parse_patch_version(p) for p in matched_patches}
            peer_patches = [
                row["patch"] for row in conn.execute(
                    f"""
                    SELECT patch FROM team_maps WHERE patch IS NOT NULL AND released_at < :cutoff{receipt_filter_named}
                    UNION SELECT patch FROM role_picks WHERE patch IS NOT NULL AND released_at < :cutoff{receipt_filter_named}
                    UNION SELECT patch FROM draft_actions WHERE patch IS NOT NULL AND released_at < :cutoff{receipt_filter_named}
                    """,
                    {"cutoff": cutoff_iso, **({"as_of": received_by} if self._source_received_available else {})},
                ) if parse_patch_version(row["patch"]) in versions
            ]
            patch_clause = ""
            if patch_filter or horizon.effective_from_patch:
                patch_clause = (" AND patch IN (" + ",".join("?" for _ in peer_patches) + ")"
                                if peer_patches else " AND 0")
                params.extend(peer_patches)
            if peer_patches:
                placeholders = ",".join("?" for _ in peer_patches)
                peer_maps = conn.execute(
                    f"""
                    SELECT * FROM team_maps
                    WHERE team_id != ? AND released_at < ?{receipt_filter}
                        AND patch IN ({placeholders})
                    """,
                    (team_id, cutoff_iso, *((received_by,) if self._source_received_available else ()), *peer_patches),
                ).fetchall()
            else:
                peer_maps = []

            role_rows = conn.execute(
                f"""
                SELECT * FROM role_picks
                WHERE team_id = ? AND released_at < ?{receipt_filter}{patch_clause}
                """,
                params,
            ).fetchall()

            own_bans = conn.execute(
                f"""
                SELECT champion_name FROM draft_actions
                WHERE team_id = ? AND released_at < ? AND action_type = 'ban'{receipt_filter}{patch_clause}
                """,
                params,
            ).fetchall()

            against_bans = conn.execute(
                f"""
                SELECT champion_name FROM draft_actions
                WHERE opponent_id = ? AND released_at < ? AND action_type = 'ban'{receipt_filter}{patch_clause}
                """,
                params,
            ).fetchall()

            exercise_rows = []
            if self.source_mode == "LEAGUEPEDIA_ARCHIVE":
                exercise_rows = conn.execute(
                    f"""SELECT series_id, session, game_id, team_id, turn, action_type, champion_name, released_at
                        FROM draft_actions WHERE (team_id = ? OR opponent_id = ?) AND released_at < ?{receipt_filter}""",
                    (team_id, team_id, cutoff_iso, *((received_by,) if self._source_received_available else ())),
                ).fetchall()
            draft_action_rows = conn.execute(
                f"""
                SELECT series_id, session, game_id, action_type, champion_name
                FROM draft_actions
                WHERE team_id = ? AND released_at < ?{receipt_filter}
                """,
                (team_id, cutoff_iso, *((received_by,) if self._source_received_available else ())),
            ).fetchall()

        complete_draft_maps = [row for row in team_maps if bool(row["draft_complete"])]
        selected_maps = {
            (str(row["series_id"]), int(row["session"]), str(row["game_id"])): int(row["game_number"])
            for row in complete_draft_maps
        }
        actions_by_game: dict[int, dict[str, Counter[str]]] = defaultdict(
            lambda: {"pick": Counter(), "ban": Counter()}
        )
        series_picks: dict[str, dict[int, list[str]]] = defaultdict(lambda: defaultdict(list))
        for action in draft_action_rows:
            game_number = selected_maps.get((str(action["series_id"]), int(action["session"]), str(action["game_id"])))
            kind = str(action["action_type"])
            if game_number in range(1, 6) and kind in ("pick", "ban"):
                actions_by_game[game_number][kind][str(action["champion_name"])] += 1
                if kind == "pick":
                    series_picks[str(action["series_id"])][game_number].append(str(action["champion_name"]))

        maps_by_game = Counter(
            int(row["game_number"])
            for row in complete_draft_maps
            if 1 <= int(row["game_number"]) <= 5
        )
        series_ids_by_game = {
            game_number: {
                str(row["series_id"])
                for row in complete_draft_maps
                if int(row["game_number"]) == game_number
            }
            for game_number in range(1, 6)
        }
        series_adaptation = {
            "evidence_basis": "OBSERVED_DRAFT",
            "complete_draft_maps": sum(maps_by_game.values()),
            "complete_draft_series": len({series_id for values in series_ids_by_game.values() for series_id in values}),
            "games": [
                {
                    "game_number": game_number,
                    "maps": maps_by_game[game_number],
                    "series": len(series_ids_by_game[game_number]),
                    "pick_actions": sum(actions_by_game[game_number]["pick"].values()),
                    "ban_actions": sum(actions_by_game[game_number]["ban"].values()),
                    "top_picks": _top_champions(
                        actions_by_game[game_number]["pick"], maps_by_game[game_number],
                    ),
                    "top_bans": _top_champions(
                        actions_by_game[game_number]["ban"], maps_by_game[game_number],
                    ),
                }
                for game_number in range(1, 6)
            ],
        }

        for game in series_adaptation["games"]:
            for candidate in game["top_picks"]:
                candidate.update(n_total=game["maps"], unknown_count=game["maps"])
        adaptation_finding = None
        access_findings = {}
        if self.source_mode == "LEAGUEPEDIA_ARCHIVE":
            adaptation_finding = _series_adaptation_finding(
                team_id, team_name, cutoff_wire, series_picks, adaptation=series_adaptation,
            )
        if exercise_rows:
            for game in series_adaptation["games"]:
                game["opening_access"] = []
            access, openers = _draft_exercise(
                team_id, selected_maps, exercise_rows, series_adaptation["games"],
                adaptation=series_adaptation, later_champion=series_adaptation.pop("later_champion", None),
            )
            if openers:
                access_findings = _opening_ban_findings(
                    team_id, series_adaptation["games"][0], openers, team_maps, role_rows, cutoff_wire,
                )
            if adaptation_finding and access:
                adaptation_finding["summary"] += (
                    f" All Game 1 drafts at first team pick: {access['access_exclusions']['banned']} banned, "
                    f"{access['n_open']} open, {access['unknown_count']} unknown."
                )

        # Axis 1: Role pools + Blind Pick %
        by_role: dict[str, Counter[str]] = {r: Counter() for r in ROLES}
        resolved_picks = 0
        unresolved_picks = 0
        quarantined_picks = 0
        total_draft_picks = 0
        resolved_at_pick = 0
        flex_ambiguous = 0
        unknown_role = 0
        blind_picks = 0
        response_picks = 0
        unclassifiable_picks = 0

        for r in role_rows:
            if r["quarantined"]:
                quarantined_picks += 1
            if r["p1_role"] in by_role:
                by_role[r["p1_role"]][str(r["champion_name"])] += 1
                resolved_picks += 1
            else:
                unresolved_picks += 1
            if r["draft_role_status"] is not None:
                total_draft_picks += 1
                if r["draft_role_status"] == "RESOLVED":
                    resolved_at_pick += 1
                elif r["draft_role_status"] == "FLEX_AMBIGUOUS":
                    flex_ambiguous += 1
                else:
                    unknown_role += 1
                if r["blind_status"] == "BLIND":
                    blind_picks += 1
                elif r["blind_status"] == "RESPONSE":
                    response_picks += 1
                else:
                    unclassifiable_picks += 1

        role_entries = [
            {
                "role": role,
                "resolved_picks": int(sum(by_role[role].values())),
                "top_champions": _top_champions(by_role[role], sum(by_role[role].values()), limit=5),
            }
            for role in ROLES
        ]
        own_ban_counts = Counter(str(r["champion_name"]) for r in own_bans)
        against_ban_counts = Counter(str(r["champion_name"]) for r in against_bans)
        role_summary = {
            "evidence_basis": "OBSERVED_DRAFT" if self.source_mode == "LEAGUEPEDIA_ARCHIVE" else "OBSERVED_OBJECTIVE",
            "total_picks": len(role_rows),
            "resolved_picks": resolved_picks,
            "unresolved_picks": unresolved_picks,
            "quarantined_picks": quarantined_picks,
            "roles": role_entries,
            "top_team_bans": _top_champions(own_ban_counts, len(complete_draft_maps), limit=6),
            "top_bans_against": _top_champions(against_ban_counts, len(complete_draft_maps), limit=6),
        }

        blind_known = blind_picks + response_picks
        blind_summary = {
            "total_draft_picks": total_draft_picks,
            "resolved_at_pick": resolved_at_pick,
            "flex_ambiguous": flex_ambiguous,
            "unknown_role": unknown_role,
            "blind_picks": blind_picks,
            "response_picks": response_picks,
            "unclassifiable_picks": unclassifiable_picks,
            "blind_rate_among_resolved": round(float(blind_picks) / blind_known, 4) if blind_known else None,
            "blind_wilson_95": wilson_ci(blind_picks, blind_known),
            "censoring_bounds": (
                [round(float(blind_picks) / total_draft_picks, 4),
                 round(float(blind_picks + unclassifiable_picks) / total_draft_picks, 4)]
                if total_draft_picks else None
            ),
        }

        # Axis 2: 0-10 min First Dragon x Void Grubs
        objectives = {
            "evidence_basis": "OBSERVED_OBJECTIVE",
            "cutoff_seconds": 600,
            "team": _aggregate_objectives(team_maps),
            "matched_patch_peers": _aggregate_objectives(peer_maps),
        }

        # Axis 3: Early river-entry proximity (OBSERVER_SPATIAL_PROXY + TEAM_VISION_UNKNOWN)
        spatial = {
            "evidence_basis": "OBSERVER_SPATIAL_PROXY",
            "visibility": "TEAM_VISION_UNKNOWN",
            "caveat": SPATIAL_CAVEAT,
            "team": _aggregate_spatial(team_maps),
            "matched_patch_peers": _aggregate_spatial(peer_maps),
        }

        # Axis 4: Traceable episodes & exclusions
        episodes = [
            {
                "archival_status": (
                    "PRE_RESET_ARCHIVAL" if reset_version and row["patch"]
                    and parse_patch_version(row["patch"]) < reset_version else "ACTIVE_ERA"
                ),
                "episode_ref": str(row["episode_ref"]),
                "series_id": str(row["series_id"]),
                "session": int(row["session"]),
                "game_id": str(row["game_id"]),
                "game_number": int(row["game_number"]),
                "released_at": format_utc_wire(parse_utc(row["released_at"])),
                "patch": str(row["patch"]) if row["patch"] is not None else None,
                "side": str(row["side"]),
                "cutoff_seconds": 600,
                "first_dragon": str(row["first_dragon"]),
                "void_grub": str(row["void_grub_label"]),
                "spatial_observed_bins": int(row["spatial_observed_bins"]) if row["spatial_observed_bins"] is not None else None,
            }
            for row in team_maps[:MAX_EPISODES]
        ]

        eligible_maps = len(team_maps)
        eligible_series = len({str(row["series_id"]) for row in team_maps})
        sparse = eligible_maps < SPARSE_THRESHOLD
        warnings: list[str] = []
        if sparse:
            warnings.append("SPARSE_SUPPORT")
        if eligible_maps == 0:
            warnings.append("NO_ELIGIBLE_MAPS")

        exclusions = {
            "sparse_support": sparse,
            "warnings": warnings,
            "missing_patch_maps": missing_patch_maps,
            "incomplete_draft_maps": sum(1 for r in team_maps if not r["draft_complete"]),
            "invalid_outcome_maps": sum(1 for r in team_maps if not r["outcome_valid"]),
            "unresolved_role_picks": unresolved_picks,
            "quarantined_role_picks": quarantined_picks,
            "unknown_first_dragon_maps": sum(1 for r in team_maps if r["first_dragon"] == "UNKNOWN"),
            "unknown_void_grub_maps": sum(1 for r in team_maps if r["void_grub_label"] == "UNKNOWN"),
        }

        findings = _build_decision_findings(
            team_id, team_name, as_of_wire, cutoff_wire, eligible_maps,
            role_summary, blind_summary, objectives, spatial, source_mode=self.source_mode,
        )
        if adaptation_finding is not None:
            findings.append(adaptation_finding)

        # Specific observations share the verified v2 scope and revalidation path.
        for game in series_adaptation["games"]:
            for access in game.get("opening_access", []):
                name = access["champion_name"]
                row = next(r for r in game["top_picks"] if r["champion_name"] == name)
                n, number = game["maps"], game["game_number"]
                open_n = access["open_maps"]
                ratio = f"{access['picked_when_open']}/{open_n}" if open_n else "no known open maps"
                access_findings[f"{number}:{name}"] = {
                    "finding_id": f"game-{number}-{name}", "axis": "SERIES_ADAPTATION",
                    "title": f"Game {number} · {name} access",
                    "summary": (
                        f"Game {number} · {name} picked {row['count']}/{n} overall. "
                        f"Picked anywhere when open at first team pick · {ratio}. "
                        f"First team pick {access['first_team_pick']}. Unknown access {access['unknown']}. "
                        "Assumes shared Fearless exclusions."
                    ),
                    "evidence_basis": "OBSERVED_DRAFT", "visibility": "PUBLIC_DRAFT",
                    "denominator": n, "cutoff": cutoff_wire,
                    "suggested_assumption": f"Prepare an answer to {name} if available in Game {number}.",
                    "caveat": "Observed selections only. Check sample size, first-pick order and current roster.",
                }

        scoped_findings = [*findings, *access_findings.values()]
        if horizon.effective_from_patch or patch_filter:
            # Assessment merges by finding_id and retains the summary. Keep differently
            # scoped samples distinct and carry archival provenance into attached plans.
            scope = f"From {horizon.effective_from_patch}" if horizon.effective_from_patch else ""
            if patch_filter:
                scope = f"{scope}, exact {patch_filter}" if scope else f"Exact {patch_filter}"
            if horizon.crosses_regime_reset_boundary:
                scope += f", {horizon.pre_reset_maps} archival before {reset}"
            for finding in scoped_findings:
                finding["summary"] = f"{scope}. {finding['summary']}"

        # A calendar date is not an evidence identity. Include exact UTC, source,
        # regime, cohort membership and content. Never hash post-cutoff records.
        patch_scope = patch_filter or "all"
        floor_scope = horizon.effective_from_patch or "auto"
        evidence_scope = digest({
            "store": SCOUTING_STORE_VERSION, "source": self.source_mode, "opponent": team_id, "as_of": as_of_wire,
            "patch": patch_scope, "from": floor_scope, "reset": reset,
            "maps": [(r["episode_ref"], r["released_at"],
                      r["source_received_at"] if self._source_received_available else None, r["patch"]) for r in team_maps],
            "peers": sorted((r["episode_ref"], r["team_id"], r["released_at"],
                             r["source_received_at"] if self._source_received_available else None) for r in peer_maps),
        })
        for finding in scoped_findings:
            content = digest([evidence_scope, finding])
            finding["finding_id"] = f"scout:v2:{patch_scope}:{floor_scope}:{content[7:]}"

        limitations = [
            "MODEL_NOT_ADMITTED: Descriptive scouting evidence only; no win probability or causal lift is claimed.",
            f"Strict AS_KNOWN_THEN filter: only series with released_at + 24h < {as_of_wire} (released before {cutoff_wire}) enter this profile.",
        ]
        if self.source_mode == "LEAGUEPEDIA_ARCHIVE":
            limitations.extend([
                "LEAGUEPEDIA_ARCHIVE: Public draft counts are grouped by game number across separate series; this is not a within-series trajectory or current draft recommendation.",
                "Reconstructed from earlier maps (released ≥24h prior)",
                "Leaguepedia does not expose publication timestamps. The 24-hour maturity proxy starts at game end, and a row is also withheld until its first local receipt is at or before as_of.",
                "Pick roles are the ones Leaguepedia editors recorded. Objectives, gold-at-15, live state, player-level performance, and spatial/vision evidence are unavailable from this source and remain UNKNOWN.",
            ])
        else:
            limitations.extend([
                "P1 completed-map roles come from GRID telemetry heuristics; accuracy against independently adjudicated roles is NOT_MEASURED.",
                SPATIAL_CAVEAT,
            ])
        if self.synthetic:
            limitations.insert(0, "SYNTHETIC_FIXTURE: Fictional teams, picks, objectives, and coordinates for offline rehearsal.")

        return ScoutingProfileResponse.model_validate({
            "schema_version": "1.0",
            "source_mode": self.source_mode,
            "synthetic": self.synthetic,
            "model_admission": "MODEL_NOT_ADMITTED",
            "team_id": team_id,
            "team_name": team_name,
            "as_of": as_of_wire,
            "embargo_hours": 24,
            "effective_release_cutoff": cutoff_wire,
            "regime": {
                "active_reset_patch": reset,
                "effective_from_patch": horizon.effective_from_patch,
                "pre_reset_excluded_maps": horizon.pre_reset_excluded_count,
                "pre_reset_maps": horizon.pre_reset_maps,
                "active_era_maps": horizon.active_era_maps,
                "crosses_regime_reset_boundary": horizon.crosses_regime_reset_boundary,
                "warnings": list(horizon.regime_warnings),
            },
            "patch_filter": patch_filter,
            "matched_patches": matched_patches,
            "eligible_series_count": eligible_series,
            "eligible_team_maps": eligible_maps,
            "role_pools": role_summary,
            "series_adaptation": series_adaptation,
            "blind_picks": blind_summary,
            "objectives": objectives,
            "spatial": spatial,
            "episodes": episodes,
            "exclusions": exclusions,
            "decision_findings": findings, "access_findings": access_findings,
            "limitations": limitations,
        }).model_dump(mode="json")
