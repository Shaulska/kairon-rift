# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Fictional mechanics, version boundaries and offline reference routes."""
from contextlib import closing
import json
import sqlite3

from fastapi.testclient import TestClient
import pytest

from rift_oracle.adapters import riot_static
from rift_oracle.adapters.riot_catalog import (
    CatalogError, read_catalog, read_catalog_patch_diff, read_champion_kit, read_portrait, refresh_catalog,
)
from rift_oracle.app import create_app
from tests.catalog.test_riot_catalog import PublicFiles, png


KIT = "/v1/catalog/champions/Wukong/kit"
DIFF = "/v1/catalog/patch-diff"
RULES = "/v1/catalog/tactical-ruleset"


class FullFiles(PublicFiles):
    def __init__(self):
        super().__init__()
        self.rows = {"MonkeyKing": ("62", "Wukong"), "Glass": ("102", "Glass")}
        self.edit = lambda full: None

    def __call__(self, path, limit):
        if not path.endswith("/championFull.json"):
            return super().__call__(path, limit)
        assert limit == riot_static.FULL_JSON_LIMIT
        version = path.split("/")[2]
        rows = {}
        for cid, (key, name) in self.rows.items():
            changed = cid == "MonkeyKing" and version == "90.10.1"
            rows[cid] = dict(
                id=cid, key=key, name=name, title="Test champion", tags=["Fighter"], partype=" Mana ",
                stats=dict(hp=610 if changed else 600, hpperlevel=99, mp=330, mpperlevel=65, movespeed=340,
                           armor=31, armorperlevel=4.7, spellblock=28, spellblockperlevel=2.05,
                           attackrange=175, attackdamage=66, attackdamageperlevel=0, attackspeed=0.69,
                           attackspeedperlevel=3),
                passive=dict(name="Stone", description="Gain <font>armor</font><br/> &amp; sustain."),
                spells=[dict(id=cid + slot, name="Spell " + slot, description="<b>Strike</b><br> twice.",
                             maxrank=3 if slot == "R" else 5,
                             cooldownBurn=("130/105/80" if changed else "150/120/90") if slot == "R" else "8",
                             costBurn="40" if changed and slot == "W" else "30",
                             rangeBurn="650" if changed and slot == "E" else "600") for slot in "QWER"],
            )
        rows["Alt_Glass"] = dict(id="Alt_Glass", name="Glass")
        full = dict(type="championFull" if version == "90.10.1" else "champion", version=version, data=rows)
        self.edit(full)
        return json.dumps(full).encode()


def test_two_editions_are_offline_and_precise(tmp_path, monkeypatch):
    cache = tmp_path / "catalog.sqlite3"
    refresh_catalog(cache, fetch=FullFiles(), require_kits=True)
    refresh_catalog(cache, fetch=FullFiles(), patch="90.9", require_kits=True)
    original = cache.read_bytes()
    monkeypatch.setattr(riot_static, "HTTPSConnection", lambda *a, **kw: pytest.fail("Attempted network"))
    client = TestClient(create_app("postgresql://unused", catalog_path=cache))
    response = client.get(KIT)
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    assert "set-cookie" not in response.headers
    current = response.json()
    assert current["status"] == "ready" and current["version"] == "90.10.1"
    kit = current["kit"]
    assert kit["champion_id"] == "MonkeyKing" and kit["key"] == "62"
    assert kit["passive"]["description"] == "Gain armor & sustain."
    assert kit["stats"]["hp"] == 610 and kit["stats"]["armor_per_level"] == 4.7
    assert [s["slot"] for s in kit["spells"]] == list("QWER")
    assert all(s["description"] == "Strike twice." for s in kit["spells"])
    assert kit["profile"] == dict(range_band="MELEE", resource="Mana", ultimate_cooldown="130/105/80",
                                  basic_cooldowns={"Q": "8", "W": "8", "E": "8"})
    assert read_champion_kit(cache, "mONkeyking").kit.champion_id == "MonkeyKing"
    assert read_champion_kit(cache, "Alt_Glass").kit is None
    old = client.get(KIT, params={"scope": "historical", "patch": "90.9"}).json()
    assert old["version"] == "90.9.10" and old["kit"]["stats"]["hp"] == 600
    assert client.get(KIT, params={"scope": "historical", "version": "90.9.1"}).json()["kit"] is None

    diff = client.get(DIFF).json()
    assert diff["status"] == "ready" and diff["cached_versions"] == ["90.9.10", "90.10.1"]
    assert [diff["from_version"], diff["to_version"]] == diff["cached_versions"]
    assert diff["champions"] == [dict(champion_id="MonkeyKing", name="Wukong", changes=[
        dict(field="hp", category="STAT", before=600, after=610),
        dict(field="W.cost_burn", category="SPELL_COST", before="30", after="40"),
        dict(field="E.range_burn", category="SPELL_RANGE", before="600", after="650"),
        dict(field="R.cooldown_burn", category="SPELL_COOLDOWN", before="150/120/90", after="130/105/80"),
    ])]
    assert client.get(DIFF, params={"champion_id": "wukong", "to_version": "90.10.1"}).json() == diff
    assert client.get(DIFF, params={"champion_id": "Glass"}).json() == {**diff, "champions": []}
    assert client.get(DIFF, params={"champion_id": "Gone"}).json()["status"] == "champion_unavailable"
    assert client.get(DIFF, params={"locale": "fr_FR"}).json()["cached_versions"] == []
    assert client.get(DIFF, params={"from_version": "90.9.1"}).json()["status"] == "insufficient_editions"
    assert cache.read_bytes() == original and list(tmp_path.iterdir()) == [cache]


def test_missing_and_legacy_caches_are_never_migrated_by_get(tmp_path):
    cache = tmp_path / "catalog.sqlite3"
    client = TestClient(create_app("postgresql://unused", catalog_path=cache))
    assert client.get(KIT).json()["status"] == "kit_unavailable"
    assert client.get(DIFF).json()["status"] == "insufficient_editions"
    assert not cache.exists()
    refresh_catalog(cache, fetch=PublicFiles())
    with closing(sqlite3.connect(cache)) as db:
        db.execute("DROP TABLE champion_kits")
    original = cache.read_bytes()
    assert client.get(KIT.replace("Wukong", "Glass")).json()["status"] == "kit_unavailable"
    assert client.get(DIFF).json()["cached_versions"] == []
    assert read_catalog(cache).status == "ready"
    assert read_portrait(cache, "90.10.1", "en_US", "Glass.png") == png()
    assert cache.read_bytes() == original


def test_tactical_reference_records_regime_changes_without_realm_claims(tmp_path):
    client = TestClient(create_app("postgresql://unused", catalog_path=tmp_path / "absent"))
    result = client.get(RULES).json()
    assert result["provenance"] == "curated_competitive_reference" and result["patch"] is None
    assert result["verification_note"] == "Verify exact spawn timers against the live tournament realm patch."
    labeled = client.get(RULES, params={"patch": "27.01"}).json()
    assert labeled["patch"] == "27.01"
    assert next(w["timing"] for w in labeled["windows"] if w["event"] == "VOIDGRUBS") == "08:00"
    assert [p["phase"] for p in result["phases"]] == ["EARLY_GAME", "MID_GAME", "LATE_GAME", "OBJECTIVE_SETUP"]
    assert result["phases"][-1]["timing"] == "-01:00"
    windows = {w["event"]: w["timing"] for w in result["windows"]}
    assert set(windows) == {"MINION_WAVES", "LEVEL_2", "LEVEL_3_CRASH", "FIRST_SCUTTLE", "RECALL", "HOMEGUARD",
                            "FIRST_DRAGON", "VOIDGRUBS", "TURRET_PLATES", "RIFT_HERALD", "BARON_NASHOR",
                            "DRAGON_SOUL", "ELDER_DRAGON"}
    assert "00:30" in windows["MINION_WAVES"] and "01:05" in windows["MINION_WAVES"]
    assert "25:00" in windows["BARON_NASHOR"] and "20:00" in windows["BARON_NASHOR"]
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("path,params", [
    (KIT, {"locale": "en/us"}), (KIT, {"patch": "90.10"}), (KIT, {"scope": "historical", "version": "bad"}),
    (KIT, {"scope": "historical", "patch": "90.9", "version": "90.10.1"}),
    (DIFF, {"from_version": "../"}), (DIFF, {"to_version": "90.10"}), (DIFF, {"locale": "en"}),
    (DIFF, {"from_version": "90.10.1", "to_version": "90.9.2"}), (RULES, {"patch": "latest"}),
])
def test_selectors_fail_closed(tmp_path, path, params):
    response = TestClient(create_app("postgresql://unused", catalog_path=tmp_path / "missing")).get(path, params=params)
    assert response.status_code == 422 and response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("edit", [
    lambda f: f.update(version="1.1.1"), lambda f: f.update(type="item"),
    lambda f: f["data"].pop("MonkeyKing"), lambda f: f["data"]["MonkeyKing"].update(key="55"),
    lambda f: f["data"]["MonkeyKing"]["spells"].pop(), lambda f: f["data"]["Glass"]["stats"].pop("hp"),
    lambda f: f["data"]["Glass"]["stats"].update(hp=True),
])
def test_malformed_optional_kits_fail_the_whole_edition(tmp_path, edit):
    cache, files = tmp_path / "catalog.sqlite3", FullFiles()
    refresh_catalog(cache, fetch=files)
    files.versions = ["90.11.1"]
    files.edit = edit
    with pytest.raises(CatalogError):
        refresh_catalog(cache, fetch=files)
    assert read_champion_kit(cache, "Wukong").catalog_status == "stale"
    assert read_catalog_patch_diff(cache).cached_versions == ["90.10.1"]
    assert read_portrait(cache, "90.11.1", "en_US", "Glass.png") is None


def test_pinned_kits_and_opt_out(tmp_path):
    cache, files = tmp_path / "catalog.sqlite3", FullFiles()
    refresh_catalog(cache, fetch=files, include_kits=False)
    assert read_champion_kit(cache, "Wukong").status == "kit_unavailable"
    refresh_catalog(cache, fetch=files, require_kits=True)
    files.edit = lambda full: full["data"]["Glass"]["stats"].update(hp=777)
    with pytest.raises(CatalogError, match="PUBLISHED_EDITION_CHANGED"):
        refresh_catalog(cache, fetch=files)
    assert read_champion_kit(cache, "Glass").kit.stats.hp == 600
    with pytest.raises(CatalogError, match="OFFICIAL_FILE_UNAVAILABLE"):
        refresh_catalog(cache, fetch=PublicFiles(), require_kits=True)


@pytest.mark.parametrize("distance, band", [(299, "MELEE"), (300, "MID_RANGE"), (524, "MID_RANGE"), (525, "LONG_RANGE")])
def test_range_band_and_tooltip_fallback(distance, band):
    files = FullFiles()
    def edit(full):
        row = full["data"]["Glass"]
        row["stats"]["attackrange"] = distance
        row["spells"][0].update(description="", tooltip="&lt;b&gt;Move&lt;/b&gt;<br /> faster.")
    files.edit = edit
    raw = files("/cdn/90.10.1/data/en_US/championFull.json", riot_static.FULL_JSON_LIMIT)
    kit = riot_static.champion_kits_from_full(raw, "90.10.1")["Glass"]
    assert kit["profile"]["range_band"] == band
    assert kit["spells"][0]["description"] == "Move faster."


def test_cli_reports_validated_payloads_for_selected_edition(tmp_path, monkeypatch, capsys):
    from functools import partial
    from scripts import refresh_riot_catalog as cli

    cache = tmp_path / "catalog.sqlite3"
    monkeypatch.setattr(cli, "DEFAULT_CACHE", cache)
    monkeypatch.setattr(cli, "refresh_catalog", partial(refresh_catalog, fetch=PublicFiles()))
    assert cli.main([]) == 0
    assert json.loads(capsys.readouterr().out)["validated_kits"] == 0
    assert cli.main(["--require-kits"]) == 1
    assert json.loads(capsys.readouterr().out)["reason"] == "OFFICIAL_FILE_UNAVAILABLE"
    monkeypatch.setattr(cli, "refresh_catalog", partial(refresh_catalog, fetch=FullFiles()))
    assert cli.main(["--require-kits", "--patch", "90.9"]) == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["version"] == "90.9.10" and summary["validated_kits"] == summary["validated_squares"] == 2
    diff = read_catalog_patch_diff(cache)
    assert diff.cached_versions == ["90.9.10"] and diff.status == "insufficient_editions"


def test_explicit_target_uses_its_own_predecessor_and_ignores_newer_builds(tmp_path):
    cache, files = tmp_path / "catalog.sqlite3", FullFiles()
    for build in ("90.9.10", "90.10.1", "90.10.2"):
        files.versions = [build]
        refresh_catalog(cache, fetch=files)
    latest = read_catalog_patch_diff(cache)
    assert (latest.from_version, latest.to_version) == ("90.10.1", "90.10.2")
    pinned = read_catalog_patch_diff(cache, to_version="90.10.1")
    assert pinned.from_version == "90.9.10" and pinned.champions[0].changes[0].after == 610
    assert read_catalog_patch_diff(cache, from_version="90.9.10").champions == []
