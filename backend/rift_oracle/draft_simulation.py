# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Construct hypothetical legal turns. No strength scores or win predictions."""
from __future__ import annotations

import sqlite3

from .champion_names import champion_key

from . import fixture
from .roster_rules import ROLES, _active

# Illustrative offline role examples only. A team observation or declared pool takes precedence.
EXAMPLES = {
    "TOP": "Rumble Renekton Ornn Gnar KSante Jayce Jax Aatrox Ambessa Gwen Camille Kennen Gragas Poppy Sion Aurora Malphite Fiora Mordekaiser Gangplank Shen Garen Zaahen Vladimir Darius Yone Kled Olaf Irelia Urgot Sett Quinn",
    "JUNGLE": "Vi Sejuani XinZhao JarvanIV Maokai Nocturne Viego LeeSin Lillia Skarner Nidalee Gragas Poppy Pantheon Wukong MonkeyKing Trundle Qiyana Khazix Reksai Kindred Elise Diana Graves Taliyah Nautilus Zac Udyr Ivern Zyra",
    "MIDDLE": "Azir Ahri Orianna Taliyah Sylas Annie Syndra Aurora Hwei Leblanc Akali Corki Tristana Smolder Yone Ryze Galio Viktor Jayce Zoe Veigar Lissandra Mel AurelionSol Cassiopeia TwistedFate Yasuo Kassadin Vex",
    "BOTTOM": "Varus Kalista Xayah Kaisa Ezreal Ashe Jhin Jinx Aphelios Caitlyn Lucian Senna Draven Corki Smolder Tristana MissFortune Zeri Yunara Sivir Samira Twitch Vayne Nilah Ziggs KogMaw",
    "SUPPORT": "Rell Nautilus Alistar Rakan Leona Braum Milio Lulu Karma Thresh Poppy TahmKench Blitzcrank Maokai Senna Bard Renata Janna Soraka Neeko Nami Yuumi Pantheon Pyke Seraphine Morgana Taric Sona",
}


def reserve_example(candidates: list[str], anchor: str, role: str | None = None) -> str:
    """Prefer an available illustrative same-role reserve, without asserting starter readiness."""
    by_name = {champion_key(cid): cid for cid in candidates}
    for lane, names in EXAMPLES.items():
        keys = [champion_key(name) for name in names.split()]
        if lane == role or (not role and champion_key(anchor) in keys):
            for key in keys:
                if key in by_name:
                    return by_name[key]
    return candidates[0]


def archive_pools(state: dict, scouting) -> dict:
    from .domain import DomainError

    if not fixture.is_manual(state) or getattr(scouting, "source_mode", None) != "LEAGUEPEDIA_ARCHIVE":
        return {}
    pools = {}
    for team in fixture.team_ids_for(state):
        try:
            profile = scouting.build_profile(team, state["history_cutoff"], patch=state["patch_id"])
        except (DomainError, sqlite3.Error, OSError, ValueError):
            # Missing team, patch or optional archive. Never borrow a different team's evidence.
            continue
        pools[team] = profile["role_pools"]
    return pools


def _assign(candidates, fixed, roles, roster, observed, examples):
    """Maximum weight matching over 32 role subsets. Every fixed pick must be included."""
    best = {0: (0, {})}
    for cid in sorted(candidates):
        options = {} if cid in fixed else best.copy()
        for index, role in enumerate(ROLES):
            if cid in roles and roles[cid] != role:
                continue
            count = observed.get(role, {}).get(cid, 0)
            example = examples[role].get(cid, 0)
            declared = cid in roster.get(role, ())
            # Prefer a full player match, then role coverage, then observed frequency.
            weight = (1_000_000 * declared + 100_000 * bool(count or example or declared)
                      + 5_000 * bool(count) + 40 * min(count, 100) + example)
            bit = 1 << index
            for mask, (score, selected) in best.items():
                if mask & bit:
                    continue
                total = score + weight
                if mask | bit not in options or total > options[mask | bit][0]:
                    options[mask | bit] = total, {**selected, role: cid}
        best = options
    return best.get(31, (0, {}))[1]


def continuation(state, *, pools=None, reserved=None, excluded=(), roles=None):
    """Allocate both teams before using spare champions for bans. Emit in server draft order."""
    from . import domain

    order = domain.require_draft_order(state)
    staff = fixture.staff_team(state)
    opponent = fixture.opponent_team(state)
    teams = (staff, opponent)
    prefix = state["draft"]["actions"]
    turns = {i: a["champion_id"] for i, a in enumerate(prefix)}
    turns.update(reserved or {})
    available = [c["champion_id"] for c in domain.pool(state) if c["available"]]
    names = {champion_key(k): row["champion_id"] for row in fixture.champions_for(state)
             for k in (row["name"], row["champion_id"])}
    examples = {r: {names[champion_key(c)]: 40 - i for i, c in enumerate(line.split())
                    if champion_key(c) in names} for r, line in EXAMPLES.items()}
    blocked = set(excluded) | set(turns.values())
    remaining = [cid for cid in available if cid not in blocked]
    if len(remaining) < len(order) - len(turns):
        raise domain.DomainError("ILLEGAL_ACTION", "Not enough available champions for a full practice draft.")
    registered = state.get("roster")
    starters = _active(registered, state["game_no"]) if registered else []
    declared = {player["role"]: player["champion_ids"] for player in starters}
    history = pools or {}
    assignments = {}
    for team in teams:
        observations = {row["role"]: {names[champion_key(c["champion_name"])]: c["count"]
                                      for c in row["top_champions"] if champion_key(c["champion_name"]) in names}
                        for row in history.get(team, {}).get("roles", [])}
        totals = {row["role"]: row["resolved_picks"] for row in history.get(team, {}).get("roles", [])}
        roster = declared if team == staff else {}
        indices = [i for i, step in enumerate(order) if step.kind == "PICK" and step.team_id == team]
        fixed = [turns[i] for i in indices if i in turns]
        selected = _assign([*fixed, *remaining], fixed, roles or {}, roster, observations, examples)
        if not selected:
            raise domain.DomainError("ILLEGAL_ACTION", "Check the reserved roles and picks for this practice draft.")
        slots = []
        for role in ROLES:
            cid = selected[role]
            count = observations.get(role, {}).get(cid, 0)
            if cid in roster.get(role, ()):
                basis = "STARTER"
            elif count:
                basis = "ARCHIVE"
            elif cid in examples[role]:
                basis = "EXAMPLE"
            else:
                basis = "UNVERIFIED"
            slots.append(dict(role=role, champion_id=cid, basis=basis, fixed=cid in fixed, count=count,
                              total=totals.get(role, 0), outside_pool=bool(roster and basis != "STARTER")))
        assignments[team] = slots
        additions = [s for s in slots if not s["fixed"]]
        additions.sort(key=lambda s: (-s["count"], ROLES.index(s["role"]), s["champion_id"]))
        for i, slot in zip((i for i in indices if i not in turns), additions, strict=True):
            turns[i] = slot["champion_id"]
            remaining.remove(turns[i])

    for i, step in enumerate(order):
        if step.kind != "BAN" or i < len(prefix):
            continue
        # When a counterfactual forced ban replaces an ordinary one, skip the
        # displaced target too. Otherwise every later ban would shift by one.
        if i in turns and len(remaining) <= len(order) - len(turns):
            continue
        prior = history.get(step.team_id, {})
        targets = [names.get(champion_key(c["champion_name"])) for c in prior.get("top_team_bans", [])]
        # Rotate fallback bans by the team's ban number instead of exhausting one lane.
        number = sum(s.kind == "BAN" and s.team_id == step.team_id for s in order[:i])
        lanes = ROLES[number:] + ROLES[:number]
        targets.extend(cid for role in lanes for cid in examples[role])
        choice = next((cid for cid in targets if cid in remaining), remaining[0])
        remaining.remove(choice)
        turns.setdefault(i, choice)
    return turns, assignments
