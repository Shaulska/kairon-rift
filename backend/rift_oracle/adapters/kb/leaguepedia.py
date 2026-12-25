"""Offline Leaguepedia Cargo join with explicit side, pick order and role columns."""
import json
from pathlib import Path

from ...patch_regimes import normalize_source_patch
from ...domain import DomainError
from .models import (INVALID, INVALID_INPUT, SIDES, Quarantine, exclusion, normalize, ordered_actions)

PROVIDER = "LEAGUEPEDIA"


def parse(catalog, row):
    league = row["League"].strip().upper()
    if reason := exclusion(league):
        return Quarantine(PROVIDER, reason)
    if not str(row.get("Patch") or "").strip():
        return Quarantine(PROVIDER, "MISSING_PATCH")
    patch = normalize_source_patch(row["Patch"])
    players = {}
    for i, side in enumerate(SIDES, 1):
        for j in range(1, 6):
            cid = catalog.resolve(patch, row[f"Team{i}Pick{j}"])
            players[side, cid] = row[f"Team{i}Role{j}"].upper(), None

    def slot(side, kind, j):
        value = row.get(f"Team{SIDES.index(side)+1}{kind.title()}{j}")
        return catalog.resolve(patch, value) if value else None, None

    winner = {"1":"BLUE", "2":"RED", "BLUE":"BLUE", "RED":"RED"}[str(row["Winner"]).upper()]
    return normalize(catalog, PROVIDER, "CC_BY_SA_3_0", row["GameId"], league, row["Patch"],
                     row.get("DateTime_UTC") or row["DateTime UTC"], (row["Team1"], row["Team2"]),
                     winner, row.get("GameNumber"), ordered_actions(players, slot, (row.get("FirstPickSide") or "").upper() or None))


class LeaguepediaAdapter:
    def __init__(self, path: Path):
        self.path = path

    def records(self, catalog):
        data = json.loads(self.path.read_text())
        for item in data if isinstance(data, list) else data["cargoquery"]:
            try:
                yield parse(catalog, item.get("title", item))
            except DomainError:
                yield Quarantine(PROVIDER, "INVALID_PATCH")
            except KeyError as exc:
                reason = "CHAMPION_NOT_IN_PATCH" if exc.args and isinstance(exc.args[0], tuple) else INVALID
                yield Quarantine(PROVIDER, reason)
            except ValueError:
                yield Quarantine(PROVIDER, "INVALID_DRAFT_OR_MATCH")
            except INVALID_INPUT:
                yield Quarantine(PROVIDER, INVALID)
