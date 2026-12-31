"""Patch-bound identities and transparent tag/stat proxies, independent of match outcomes."""
import json
from pathlib import Path
import re

from ..riot_static import alternate_champion_form_ids
from ...champion_names import champion_key
from ...patch_regimes import normalize_source_patch


def profile(row):
    tags = sorted(set(row["tags"]))
    stats = row["stats"]
    info = row["info"]
    attack, magic, defense = (int(info[k]) for k in ("attack", "magic", "defense"))
    reach = int(stats["attackrange"])
    if not tags or not all(0 <= n <= 10 for n in (attack, magic, defense)) or reach <= 0:
        raise ValueError("Invalid Data Dragon structural attributes")
    ad = round(100 * attack / (attack + magic)) if attack + magic else None
    engage = min(1., 0.05 * defense + 0.5 * ("Tank" in tags) + 0.25 * ("Fighter" in tags))
    peel = min(1., 0.05 * defense + 0.5 * ("Support" in tags) + 0.25 * ("Tank" in tags))
    band = "MELEE" if reach <= 250 else "SHORT" if reach < 500 else "MEDIUM" if reach < 600 else "LONG"
    clear = "HIGH" if "Mage" in tags else "LOW" if "Support" in tags else "MEDIUM"
    scaling = ("LATE" if "Marksman" in tags else "EARLY" if "Assassin" in tags else
               "MID" if "Mage" in tags else "BALANCED")
    return ad, 100-ad if ad is not None else None, engage, peel, band, clear, scaling, json.dumps(tags)


class Catalog:
    """One local champion.json or championFull.json edition per patch."""
    def __init__(self, paths: list[Path]):
        self.aliases = {}
        self.profiles = {}
        self.builds = {}
        for path in paths:
            edition = json.loads(path.read_text(encoding="utf-8-sig"))
            build = edition["version"]
            patch = normalize_source_patch(build)
            if patch in self.builds or not edition["data"]:
                raise ValueError("Expected one nonempty edition per patch")
            self.builds[patch] = build
            alternate_ids = alternate_champion_form_ids(edition["data"], build)
            for entry in edition["data"].values():
                cid = entry["id"]
                if cid in alternate_ids:
                    continue
                if not re.fullmatch("[A-Za-z0-9_]{1,64}", cid) or (patch, cid) in self.profiles:
                    raise ValueError("Invalid or duplicate Riot ID")
                self.profiles[patch, cid] = profile(entry)
                for name in (cid, entry["name"], str(entry["key"])):
                    key = patch, champion_key(name)
                    if not key[1] or self.aliases.setdefault(key, cid) != cid:
                        raise ValueError("Ambiguous champion alias")

    def resolve(self, patch: str, raw: str) -> str:
        return self.aliases[patch, champion_key(str(raw))]
