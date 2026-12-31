# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Evaluate five independent role pools against one immutable reference edition."""
from collections import defaultdict
from pathlib import Path

from . import fixture
from .adapters.riot_catalog import read_catalog
from .clash_models import ClashPoolEvaluateRequest, ClashPoolEvaluateResponse
from .draft_forge import CANONICAL_ROLES, passport, read_evidence
from .kb_models import KbQuery
from .kb_service import KbService, bounds, profiles, summary, window


def _evidence(body, kb, reset, catalog_path):
    query = KbQuery(league=body.league, from_patch=body.from_patch, to_patch=body.to_patch)
    limits = bounds(query, reset)
    if kb.path is None:
        meta, _, _, _ = read_evidence(kb, query, reset, limits, {}, {})
        ids = {c.id for c in read_catalog(catalog_path).champions}
        if ids:
            return meta, {}, {}, ids, "LOCAL_CATALOG"
        return meta, {}, {}, {c["champion_id"] for c in fixture.FIXTURE["champions"]}, "SYNTHETIC_FIXTURE"

    with kb.read() as (db, digest):
        meta, where, params = window(db, query, reset, limits, digest)
        meta.pop("role")
        structural = profiles(db, limits)
        # Bans have no lane. Count them once in each role-specific presence denominator.
        rows = {(cid, role): (games, wins, bans) for cid, role, games, wins, bans in db.execute(f"""
            SELECT champion_id, role, sum(games), sum(wins), sum(bans)
            FROM kb_champion_summary WHERE {where} GROUP BY champion_id, role
        """, params)}
        return meta, structural, rows, set(structural) | {c for c, _ in rows}, "KB_EDITION"


def _reference(cid, role, rows, total):
    games, wins, _ = rows.get((cid, role), (0, 0, 0))
    bans = rows.get((cid, None), (0, 0, 0))[2]
    record = summary(cid, games, wins)
    low, high = record["wilson_95"] or (None, None)
    return dict(champion_id=cid, games=games, shrunk_win_rate=record["shrunk_win_rate"],
                ci_low=low, ci_high=high, presence_rate=(games + bans) / total if total else None)


def _primary(ready, planned):
    """Give each lane its first available choice. Reassign a flex only to fill an empty slot."""
    owners = {}

    def assign(role, seen):
        options = [cid for cid in ready[role] if cid not in planned and cid not in seen]
        for cid in sorted(options, key=owners.__contains__):
            seen.add(cid)
            if cid not in owners or assign(owners[cid], seen):
                owners[cid] = role
                return True
        return False

    for role in ready:
        assign(role, set())
    return {role: cid for cid, role in owners.items()}


def _deficient_roles(ready, bans):
    """Return a smallest Hall witness for the maximum joint shortfall."""
    roles = list(ready)
    witness, deficit = [], 0
    for mask in range(1, 1 << len(roles)):
        subset = [role for i, role in enumerate(roles) if mask & (1 << i)]
        available = {cid for role in subset for cid in ready[role]} - bans
        shortage = len(subset) - len(available)
        if shortage > deficit or (shortage == deficit and len(subset) < len(witness)):
            witness, deficit = subset, shortage
    return witness


def evaluate_clash_pool(body: ClashPoolEvaluateRequest, kb: KbService, reset: str | None,
                        catalog_path: Path) -> ClashPoolEvaluateResponse:
    meta, structural, rows, known, basis = _evidence(body, kb, reset, catalog_path)
    horizon = meta.pop("horizon")
    depth = 5 if body.format == "AMATEUR_BO3_FEARLESS" else 3
    roster = {pool.role: pool for pool in body.roster}
    listed = defaultdict(list)
    ready = {}
    roles, briefs, checklist = [], [], []
    for role in CANONICAL_ROLES:
        pool = roster.get(role)
        champions = pool.champions if pool else []
        for entry in champions:
            listed[entry.champion_id].append(role)
        ready[role] = [c.champion_id for tier in ("SIGNATURE", "COMFORT") for c in champions if c.tier == tier]
    planned = set(body.planned_bans)
    joint = planned.union(body.enemy_target_bans)
    primary = _primary(ready, planned)
    post_ban = _primary(ready, joint)
    maps_required = 3 if body.format == "AMATEUR_BO3_FEARLESS" else 1
    maps_covered = int(len(post_ban) == 5)
    for size in range(2, maps_required + 1):
        # Rematch every role on every map. A greedy Game 1 can consume a later flex.
        slots = {(game, role): picks for game in range(size) for role, picks in ready.items()}
        if len(_primary(slots, joint)) != len(slots):
            break
        maps_covered = size
    deficient = _deficient_roles(ready, joint)
    if deficient:
        checklist.append(f"After bans only {len(post_ban)}/5 distinct picks fit. "
                         f"Add independent options for {', '.join(deficient)}.")
    for role, picks in ready.items():
        pool = roster.get(role)
        champions = pool.champions if pool else []
        targets = body.enemy_target_bans or picks[:2]
        # The existing per-role drill isolates enemy targets. The joint assignment above includes both lists.
        survivors = [cid for cid in picks if cid not in targets]
        status = "CRITICAL_GAP" if len(picks) <= 1 else "BAN_VULNERABLE" if len(picks) < depth else "READY"
        refs = [_reference(c.champion_id, role, rows, meta["total_matches"])
                for c in champions if kb.path and c.champion_id in known]
        roles.append(dict(role=role, ready_count=len(picks), practicing_count=len(champions)-len(picks),
                          required_depth=depth, status=status, target_bans=targets,
                          target_ban_survivors=survivors, pro_reference=refs))
        alert = f"{len(survivors)} of {len(picks)} ready picks survive target bans."
        if not survivors:
            alert += " Agree a fallback before bans."
        if len(picks) < depth:
            alert += f" Depth target {depth}."
            checklist.append(f"{role} · Rehearse {depth - len(picks)} more to reach {depth} ready picks.")
        briefs.append(dict(role=role, player_label=pool.player_label if pool else "",
                           priority_picks=[primary[role]] if role in primary else [],
                           backup_picks=[c for c in picks if c != primary.get(role) and c not in body.planned_bans],
                           ban_risk_note=alert))
    collisions = []
    for cid, lanes in listed.items():
        if len(lanes) < 2:
            continue
        risks = [role for role in lanes if cid in ready[role] and len(ready[role]) <= depth]
        collisions.append(dict(champion_id=cid, roles=lanes, at_risk_roles=risks))
        if risks:
            checklist.append(f"Agree who gets {cid} and cover {' / '.join(risks)} if denied.")
    if body.planned_bans:
        checklist.append("Confirm planned bans · " + ", ".join(body.planned_bans))
    if len(primary) < 5:
        checklist.append("Fill all five roles with distinct ready picks outside your planned bans.")
    report = passport(list(primary.values()), structural)
    checklist.extend(gap.remediation_hint for gap in report.gaps)
    checklist.append("Confirm availability and roles with the squad before locking.")
    return ClashPoolEvaluateResponse(
        schema_version="1.0", team_name=body.team_name, format=body.format, pool_basis=basis,
        reference_scope=meta, horizon=horizon, unresolved_champions=sorted(set(listed) - known),
        roles=roles, flex_collisions=collisions, structural_passport=report,
        max_distinct_fill=len(post_ban), deficient_roles=deficient,
        maps_covered=maps_covered,
        squad_status="READY" if maps_covered == maps_required and all(len(p) >= depth for p in ready.values()) else "GAP",
        post_ban_comp=[dict(role=r, champion_id=post_ban[r]) for r in ready if r in post_ban],
        primary_comp=[dict(role=r, champion_id=primary[r]) for r in ready if r in primary],
        player_briefs=briefs, draft_checklist=checklist, data_basis="DDRAGON_STRUCTURAL_AND_TIER1_REFERENCE",
        predictive_model_status="MODEL_NOT_ADMITTED", estimate=None,
    )
