"""Local Oracle's Elixir CSV. Retain only columns needed for admission and aggregation."""
from collections import Counter, defaultdict
import csv
from pathlib import Path

from ...patch_regimes import normalize_source_patch
from .models import (INVALID, INVALID_INPUT, ROLES, SIDES, Quarantine, exclusion,
                     normalize, ordered_actions)

PROVIDER = "ORACLES_ELIXIR"
POSITIONS = dict(zip(("top", "jng", "mid", "bot", "sup"), ROLES))
FIELDS = {"gameid","league","patch","date","side","position","champion","teamname","result",
          "datacompleteness","golddiffat15","game","firstpick","first_pick_side"} | {
    f"{k}{i}" for k in ("pick","ban","pickrole") for i in range(1,6)
}


def unique(rows, key, default=None):
    values = {r[key] for r in rows if r.get(key)}
    if len(values) > 1:
        raise ValueError
    return next(iter(values), default)


def parse_game(catalog, identity, rows):
    for r in rows:
        reason = exclusion(r.get("league", "").upper())
        if reason:
            return Quarantine(PROVIDER, reason)
    league = unique(rows, "league").upper()
    raw_patch, = {r["patch"] for r in rows}
    patch = normalize_source_patch(raw_patch)
    date, = {r["date"] for r in rows}
    players = {}
    sides = {side: [] for side in SIDES}
    for r in rows:
        if r.get("datacompleteness", "complete").lower() != "complete":
            raise ValueError
        side = r["side"].upper()
        sides[side].append(r)
        if r["position"].lower() == "team":
            continue
        cid = catalog.resolve(patch, r["champion"])
        if (side, cid) in players or r["result"] not in {"0","1"}:
            raise ValueError
        gold = r.get("golddiffat15")
        players[side, cid] = POSITIONS[r["position"].lower()], float(gold) if gold else None
    results = [unique(sides[s], "result") for s in SIDES]
    if sorted(results) != ["0","1"]:
        raise ValueError
    teams = tuple(unique(sides[s], "teamname") for s in SIDES)

    bindings = set()
    if explicit := unique(rows, "first_pick_side"):
        bindings.add(explicit.upper())
    for side in SIDES:
        flag = unique(sides[side], "firstpick")
        if flag is not None:
            bindings.add({"1": side, "0": "RED" if side == "BLUE" else "BLUE"}[flag])
    if len(bindings) > 1:
        raise ValueError
    first = next(iter(bindings), None)

    def slot(side, kind, i):
        name = unique(sides[side], f"{kind}{i}")
        role = unique(sides[side], f"pickrole{i}")
        return catalog.resolve(patch, name) if name else None, role

    return normalize(catalog, PROVIDER, "NON_COMMERCIAL_RESEARCH_ONLY", identity, league, raw_patch, date,
                     teams, SIDES[results.index("1")], unique(rows, "game"), ordered_actions(players, slot, first))


class OraclesElixirAdapter:
    def __init__(self, paths: list[Path]):
        self.paths = paths

    def records(self, catalog):
        for path in sorted(self.paths):
            # A count pass also handles interleaved games without retaining a season of CSV rows.
            with path.open(encoding="utf-8-sig", newline="") as handle:
                remaining = Counter((row.get("gameid") or "").strip() for row in csv.DictReader(handle))
                handle.seek(0)
                groups = defaultdict(list)
                for row in csv.DictReader(handle):
                    identity = (row.get("gameid") or "").strip()
                    group = groups[identity]
                    if len(group) < 13:
                        group.append({k: (v or "").strip() for k, v in row.items() if k in FIELDS})
                    remaining[identity] -= 1
                    if remaining[identity]:
                        continue
                    del groups[identity]
                    try:
                        if len(group) > 12:
                            raise ValueError
                        yield parse_game(catalog, identity, group)
                    except INVALID_INPUT:
                        yield Quarantine(PROVIDER, INVALID)
                if any(remaining.values()):
                    raise ValueError("CSV changed during ingestion")
