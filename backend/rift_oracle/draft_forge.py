# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""P12 preparation. Read one KB generation and keep coach priorities out of measured evidence."""
from collections import Counter
from itertools import combinations
from statistics import fmean

from . import domain, fixture
from .adapters.riot_catalog import read_catalog
from .draft_forge_models import DraftForgeEvaluateRequest, OpponentFrame, StructuralPassport
from .draft_forge_store import DraftForgeStore
from .kb_models import KbQuery
from .kb_service import TOTALS, KbService, bounds, profiles, record, scope, window
from .patch_regimes import parse_patch_version


def passport(ids, structural):
    rows = [structural[c] for c in ids if c in structural]
    gaps = []

    def gap(code, summary, hint):
        gaps.append(dict(code=code, severity="WARNING" if len(rows) == 5 or code == "MISSING_STRUCTURAL_DATA"
                         else "INFO", summary=summary, remediation_hint=hint))

    if len(rows) < len(ids):
        gap("MISSING_STRUCTURAL_DATA", "Metrics cover known profiles only.", "Check the local edition or review manually.")
    ad = fmean(r["damage_ad_pct"] for r in rows) if rows else None
    engage = max((r["engage_score"] for r in rows), default=None)
    peel = max((r["disengage_score"] for r in rows), default=None)
    label = "UNKNOWN"
    if rows:
        label = "HEAVY_AD" if ad >= 70 else "HEAVY_AP" if ad <= 30 else "BALANCED"
        if label != "BALANCED":
            gap("SINGLE_DAMAGE_PROFILE_" + label, "Damage leans " + label[-2:] + ".",
                "Compare an AP threat." if ad >= 70 else "Compare an AD threat.")
        if engage < .65:
            gap("NO_RELIABLE_ENGAGE", "No strong initiation profile.", "Test a frontline initiator.")
        if peel < .5:
            gap("LOW_DISENGAGE_PEEL", "Limited protection for carries.", "Try a support with peel.")
        if not any(r["waveclear_band"] == "HIGH" for r in rows):
            gap("LOW_WAVECLEAR_DEFENSE", "No high waveclear profile.", "Compare a wave-clearing mage.")

    def counts(field):
        return dict(Counter(row[field] for row in rows))

    return StructuralPassport(
        passport_basis="DDRAGON_DETERMINISTIC_STRUCTURAL", evaluated_slots=len(ids),
        ddragon_build=rows[0]["ddragon_build"] if rows else None, structural_coverage_count=len(rows),
        damage_ad_avg_pct=ad, damage_ap_avg_pct=100-ad if rows else None, damage_profile_label=label,
        engage_max=engage, engage_avg=fmean(r["engage_score"] for r in rows) if rows else None,
        disengage_max=peel, range_counts=counts("range_band"), waveclear_counts=counts("waveclear_band"),
        scaling_counts=counts("scaling_profile"), gaps=gaps)


def anchors(profile):
    return {name for name, present in (
        ("Engage", profile["engage_score"] >= .65), ("Waveclear", profile["waveclear_band"] == "HIGH"),
        ("AP threat", profile["damage_ap_pct"] > 50), ("AD threat", profile["damage_ad_pct"] > 50),
    ) if present}


def resilience(slot, allies, legal, structural, pick):
    cid = slot.champion_id
    profile = structural.get(cid)
    reasons, substitutes = [], []
    if profile:
        others = [structural[c] for c in allies if c != cid and c in structural]
        if others and len(others) == len(allies)-1:
            reasons = sorted(anchors(profile).difference(*(anchors(r) for r in others)))

        def distance(other):
            row = structural[other]
            return (len(set(reasons) - anchors(row)),
                    abs(profile["damage_ad_pct"]-row["damage_ad_pct"])/100
                    + sum(abs(profile[k]-row[k]) for k in ("engage_score","disengage_score"))
                    + sum(profile[k] != row[k] for k in ("range_band","waveclear_band","scaling_profile")), other)
        matches = sorted(legal.intersection(structural), key=distance)
        substitutes = [pick(c, slot.role) for c in matches[:3]]
    return dict(champion_id=cid, single_point_of_failure=bool(reasons), anchor_reasons=reasons,
                substitutes=substitutes)


def read_evidence(kb, query, reset, limits, allies, threats):
    floor, ceiling, low, high = limits
    if kb.path is None:
        boundary = parse_patch_version(reset) if reset else None
        crosses = bool(boundary and low < boundary <= high)
        warnings = ["CROSSES_REGIME_RESET_BOUNDARY"] if crosses else []
        if boundary and boundary <= high:
            warnings.append("NEW_REGIME_INSUFFICIENT_PRO_SAMPLE")
        meta = scope(query.league)
        meta["horizon"] = dict(effective_from_patch=floor, to_patch=ceiling, active_reset_patch=reset,
            crosses_regime_reset_boundary=crosses, pre_reset_matches=0, active_era_matches=0,
            pre_reset_excluded_matches=0, warnings=warnings)
        return meta, {}, {}, {}

    with kb.read() as (db, digest):
        meta, where, params = window(db, query, reset, limits, digest)
        meta.pop("role")
        structural = profiles(db, limits)
        summary = {r["champion_id"]: r for r in db.execute(f"""
            SELECT champion_id, {TOTALS}, sum(bans) bans, sum(blind_picks) blind, sum(response_picks) responses
            FROM kb_champion_summary WHERE {where} AND (role=? OR role IS NULL) GROUP BY champion_id
        """, [*params,query.role])}
        pairs = {}
        # Bound both queries to the few visible counterparts, independent of rail size.
        for kind, other, targets in (("synergy","b",allies), ("matchup","enemy",threats)):
            if not targets:
                continue
            marks = ",".join("?" for _ in targets)
            # Manual slots have fixed roles. For unresolved shadow picks, aggregate all
            # enemy roles with the same weighted lane denominator as the KB service.
            unknown = [c for c,r in targets.items() if r is None]
            role = f"role_{other}"
            if unknown:
                ids = ",".join("?" for _ in unknown)
                role = f"CASE WHEN champ_{other} NOT IN ({ids}) THEN {role} END"
            for r in db.execute(f"""
                SELECT champ_a,role_a,champ_{other} cid,{role} other_role,{TOTALS}
                FROM kb_pairwise_{kind} WHERE {where} AND champ_{other} IN ({marks})
                GROUP BY champ_a,role_a,champ_{other},other_role
            """, [*unknown,*params,*targets]):
                pairs[kind,r["champ_a"],r["role_a"],r["cid"],r["other_role"]] = r
        return meta, structural, summary, pairs


def workspace_context(state, draft_range, scouting, excluded, threats):
    entries = domain.pool(state)
    excluded.update(c["champion_id"] for c in entries if not c["available"])
    result = draft_range.evaluate_workspace(state, top_k=5)
    opponent = fixture.TEAM_IDS[1]
    picks, _ = domain.picks_and_bans(state)
    threats.update(dict.fromkeys(picks.get(opponent, [])))
    legal = {c["champion_id"] for c in entries if c["available"]} - excluded
    if result["acting_team_id"] == opponent and result["action_kind"] == "PICK":
        threats.update(dict.fromkeys(c["champion_id"] for c in result["candidates"] if c["champion_id"] in legal))
    observed = []
    # The connected workspaces have fictional identities. Never join these to archive teams by name.
    if scouting.synthetic and result["synthetic"]:
        profile = scouting.build_profile(opponent, state["history_cutoff"])
        for role in profile["role_pools"]["roles"]:
            cid = next((c["champion_name"] for c in role["top_champions"] if c["champion_name"] in legal), None)
            if cid and cid not in observed:
                observed.append(cid)
                threats.setdefault(cid, role["role"])
    return result, observed


def evaluate_forge(body: DraftForgeEvaluateRequest, actor, comfort: DraftForgeStore, kb: KbService,
                   reset, catalog_path, draft_range, scouting):
    query = KbQuery(league=body.league, role=body.next_role or "ALL",
                    from_patch=body.from_patch, to_patch=body.to_patch)
    limits = bounds(query, reset)
    frame = body.opponent_frame or OpponentFrame()
    workspace_id = frame.workspace_id or body.pool_workspace_id
    state = comfort.store.read_state(workspace_id, principal=actor) if workspace_id else None
    allies = {s.champion_id: s.role for s in body.ally_slots}
    threats = {s.champion_id: s.role for s in frame.slots}
    excluded = set(body.unavailable_champions) | set(threats)
    shadow, scouting_picks = None, []
    if frame.workspace_id:
        shadow, scouting_picks = workspace_context(state, draft_range, scouting, excluded, threats)
        if excluded.intersection(allies):
            raise domain.DomainError("INVALID_SCHEMA", "Remove picks unavailable in the bound workspace.")
        for cid in allies:
            threats.pop(cid, None)
    meta, structural, summary, pairs = read_evidence(kb, query, reset, limits, allies, threats)
    workspace_pool = {c["champion_id"]: c["name"] for c in domain.pool(state)} if state else {}
    names = workspace_pool
    universe = set(structural) | set(summary)
    pool_basis = "KB_EDITION"
    if frame.workspace_id and not set(allies).issubset(workspace_pool):
        raise domain.DomainError("INVALID_SCHEMA", "Remove picks outside the bound series pool or unbind the opponent.")
    if frame.workspace_id or (not universe and state):
        pool_basis = "WORKSPACE_POOL"
        universe = set(workspace_pool)
    if not universe:
        pool_basis = "LOCAL_CATALOG"
        names = {c.id: c.name for c in read_catalog(catalog_path).champions}
        if not names:
            names = {c["champion_id"]: c["name"] for c in fixture.FIXTURE["champions"]}
            pool_basis = "SYNTHETIC_FIXTURE"
        universe = set(names)
    legal = universe.difference(excluded, allies)
    annotations = {}
    for item in comfort.list(actor, body.override_scope):
        # Personal wins when both scopes apply. Never mix a coach weight into a KB row.
        annotations.setdefault((item.player_slot,item.champion_id), item)

    def pick(cid, role):
        return dict(role=role, champion_id=cid, structural_profile=structural.get(cid),
                    coach_override=annotations.get((role,cid)))

    def pair(kind, cid, role, other, other_role):
        row = pairs.get((kind,cid,role,other,other_role))
        return dict(**record(other,row), ally_id=cid, ally_role=role, other_role=other_role)

    current = passport(allies, structural)
    gaps = {g.code for g in current.gaps}
    candidates = []
    search = body.search.strip().casefold()
    role = body.next_role
    for cid in (sorted(legal) if role else []):
        if search and search not in (cid+" "+names.get(cid,"")).casefold():
            continue
        row = summary.get(cid)
        stats = record(cid,row)
        bans, blind, responses = (row["bans"],row["blind"],row["responses"]) if row else (0,0,0)
        total = meta["total_matches"]
        future = passport([*allies,cid], structural)
        fit = len(gaps - {g.code for g in future.gaps}) if cid in structural else -1
        candidates.append(dict(**stats, bans=bans, blind_picks=blind, response_picks=responses,
            presence_rate=(stats["games"]+bans)/total if total else None,
            blind_rate=blind/(blind+responses) if blind+responses else None,
            structural_profile=structural.get(cid), structural_fit=fit,
            synergies=[pair("synergy",cid,role,c,r) for c,r in allies.items()],
            matchups=[pair("matchup",cid,role,c,r) for c,r in threats.items() if c != cid],
            objective_score_basis="Descriptive role presence, shrunk pair rates and structural gaps closed. Non-predictive.",
            coach_override=annotations.get((role,cid))))

    def rank(candidate):
        def mean_rate(key):
            rates = [r["shrunk_win_rate"] for r in candidate[key] if r["games"]]
            return fmean(rates) if rates else -1
        override = candidate["coach_override"]
        priority = ({"SIGNATURE":2, "COMFORT":1, "PRACTICING":-1, "AVOID":-2}[override.comfort_tier]
                    + override.coach_weight_delta if override else 0)
        presence = candidate["presence_rate"] or 0
        blind = candidate["blind_rate"]
        fit = candidate["structural_fit"]
        synergy, matchup = mean_rate("synergies"), mean_rate("matchups")
        primary = {"PRESENCE":presence, "BLIND_PICK":blind if blind is not None else -1,
                   "SYNERGY":synergy, "STRUCTURAL_FIT":fit, "COACH_COMFORT":priority}
        return primary[body.sort_by], synergy, matchup, fit, presence, candidate["games"]

    candidates.sort(key=rank, reverse=True)
    new_era = reset and limits[3] >= parse_patch_version(reset)
    return dict(**meta, pool_basis=pool_basis, kb_configured=kb.path is not None, universe=sorted(universe),
        unavailable_champions=sorted(excluded), candidates=candidates[:body.limit],
        locked=[pick(c,r) for c,r in allies.items()], workspace_range=shadow, scouting_picks=scouting_picks,
        synergies=[pair("synergy",a,allies[a],b,allies[b]) for a,b in combinations(allies,2)],
        matchups=[pair("matchup",a,r,b,s) for a,r in allies.items() for b,s in threats.items()],
        structural_passport=current, m04_composition_model=dict(model_id="M04_factorized_comp",
            admission_status="MODEL_NOT_ADMITTED_NEW_REGIME" if new_era else "MODEL_NOT_ADMITTED",
            estimate=None, reason="G0–G8 admission required before serving composition win probabilities."),
        fearless_resilience=[resilience(s,allies,legal,structural,pick) for s in body.ally_slots])
