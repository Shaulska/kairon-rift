"""Atomic local publication and offline reads for Riot's public, base-game champion catalog."""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
from time import monotonic
from typing import Literal

from ..http_models import (
    CatalogChampion, CatalogPatchDiffResponse, CatalogView, ChampionKitResponse, ChampionKitView,
    ChampionPatchDiffItem, MechanicalChangeItem,
)
from .riot_static import (
    ABILITY_FILENAME, AbilityRefs, ability_digest,
    BUILD, FILENAME, FULL_JSON_LIMIT, JSON_LIMIT, LOCALE, PATCH, PNG_LIMIT, CatalogError, SummaryRow,
    champion_kits_from_full, champion_rows, newest_build, official_get, parse_json, portrait_digest, _strip_ddragon_html,
)


DEFAULT_CACHE = Path(__file__).resolve().parents[3] / ".local" / "data-dragon" / "catalog.sqlite3"
Scope = Literal["current", "historical"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS editions (
    version TEXT, locale TEXT, manifest TEXT NOT NULL, checked_at TEXT NOT NULL,
    PRIMARY KEY (version, locale)
);
CREATE TABLE IF NOT EXISTS portraits (
    version TEXT, locale TEXT, filename TEXT, digest TEXT NOT NULL, png BLOB NOT NULL,
    PRIMARY KEY (version, locale, filename)
);
CREATE TABLE IF NOT EXISTS catalog_items (
    build TEXT, locale TEXT, item_id TEXT, name TEXT, completed INTEGER, tricky INTEGER,
    PRIMARY KEY (build, locale, item_id)
);
CREATE TABLE IF NOT EXISTS champion_kits (
    version TEXT NOT NULL, locale TEXT NOT NULL, champion_id TEXT NOT NULL, payload TEXT NOT NULL,
    PRIMARY KEY (version, locale, champion_id)
);
CREATE TABLE IF NOT EXISTS ability_icons (
    version TEXT NOT NULL, kind TEXT NOT NULL, filename TEXT NOT NULL,
    digest TEXT NOT NULL, png BLOB NOT NULL,
    PRIMARY KEY (version, kind, filename)
);
CREATE TABLE IF NOT EXISTS ability_refs (
    version TEXT NOT NULL, locale TEXT NOT NULL, champion_id TEXT NOT NULL,
    slot TEXT NOT NULL, kind TEXT NOT NULL, filename TEXT NOT NULL,
    PRIMARY KEY (version, locale, champion_id, slot)
);
CREATE INDEX IF NOT EXISTS ability_lookup ON ability_refs(version, filename, kind);
CREATE TABLE IF NOT EXISTS selections (
    selector TEXT, locale TEXT, version TEXT, checked_at TEXT NOT NULL, failed INTEGER NOT NULL,
    PRIMARY KEY (selector, locale)
);
"""


def validate_selection(locale: str, patch: str | None, version: str | None = None) -> None:
    if (not LOCALE.fullmatch(locale) or (patch is not None and not PATCH.fullmatch(patch))
            or (version is not None and not BUILD.fullmatch(version))
            or (patch is not None and version is not None and version.rsplit(".", 1)[0] != patch)):
        raise CatalogError("INVALID_CATALOG_SELECTOR")


def _select(db, selector, locale, version, checked_at, failed):
    db.execute("""
        INSERT INTO selections VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(selector, locale) DO UPDATE SET
            version=COALESCE(excluded.version, selections.version),
            checked_at=excluded.checked_at, failed=excluded.failed
    """, (selector, locale, version, checked_at, failed))


def _fetch_kits(fetch, build: str, locale: str, rows: list[SummaryRow], required: bool,
                icons: AbilityRefs | None) -> dict[str, str]:
    try:
        data = fetch(f"/cdn/{build}/data/{locale}/championFull.json", FULL_JSON_LIMIT)
    except (CatalogError, KeyError) as exc:
        if isinstance(exc, CatalogError) and str(exc) != "OFFICIAL_FILE_UNAVAILABLE":
            raise
        if required:
            raise CatalogError("OFFICIAL_FILE_UNAVAILABLE") from exc
        return {}
    kits = champion_kits_from_full(data, build, icons=icons)
    if {cid: (kit["key"], kit["name"]) for cid, kit in kits.items()} != {r.id: (r.key, r.name) for r in rows}:
        raise CatalogError("KIT_ROSTER_MISMATCH")
    return {cid: json.dumps(kit, sort_keys=True, separators=(",", ":")) for cid, kit in kits.items()}


def _publish_icons(db, build, locale, refs, images):
    pinned = {(cid, slot): (kind, name) for cid, slot, kind, name in db.execute(
        "SELECT champion_id, slot, kind, filename FROM ability_refs WHERE version=? AND locale=?", (build, locale))}
    if pinned and pinned != refs:
        raise CatalogError("PUBLISHED_EDITION_CHANGED")
    # The public URL has no kind or locale. One build and basename must always resolve to one digest.
    digests = {}
    for name, digest in db.execute("SELECT filename, digest FROM ability_icons WHERE version=?", (build,)):
        if digests.setdefault(name, digest) != digest:
            raise CatalogError("ABILITY_FILENAME_COLLISION")
    for _, _, name, digest, _ in images:
        if digests.setdefault(name, digest) != digest:
            raise CatalogError("ABILITY_FILENAME_COLLISION")
    db.executemany("INSERT OR IGNORE INTO ability_icons VALUES (?, ?, ?, ?, ?)", images)
    db.executemany("INSERT OR IGNORE INTO ability_refs VALUES (?, ?, ?, ?, ?, ?)",
                   ((build, locale, cid, slot, kind, name) for (cid, slot), (kind, name) in refs.items()))


# Spelling hints only. A fallback name never establishes availability on a patch.
_STT_ITEMS = (
    "Spear of Shojin", "Zhonya's Hourglass", "Liandry's Torment", "Sterak's Gage", "Jak'Sho, The Protean",
    "Guinsoo's Rageblade", "Rabadon's Deathcap", "Morellonomicon", "Sundered Sky", "Luden's Companion",
    "Rylai's Crystal Scepter", "Maw of Malmortius", "Navori Flickerblade", "Manamune", "Randuin's Omen",
    "Kaenic Rookern", "Hollow Radiance", "Sunfire Aegis", "Heartsteel", "Nashor's Tooth", "Lich Bane",
    "Shadowflame", "Stormsurge", "Cryptbloom", "Hextech Rocketbelt", "Shurelya's Battlesong",
    "Mikael's Blessing", "Youmuu's Ghostblade", "Serylda's Grudge", "Chempunk Chainsword", "Kraken Slayer",
    "Black Cleaver", "Stridebreaker", "Trinity Force", "Malignance",
)
_TRICKY = re.compile(r"['’]|aa|ii|uu|zh|kh|qi|[xz][aeiou]|shoj|liand|guin|rabad|kaen|rook|malign|crypt|"
                     r"navori|morello|mura|mana|sunder|seryld|youmuu|shurely|sterak|rylai|malmort", re.I)


def _refresh_items(db, fetch, build, locale):
    try:
        doc = parse_json(fetch(f"/cdn/{build}/data/{locale}/item.json", JSON_LIMIT))
    except (CatalogError, OSError, KeyError):
        return  # Optional glossary. Retain any previously published rows.
    if (not isinstance(doc, dict) or doc.get("type") != "item" or doc.get("version") != build
            or not isinstance(doc.get("data"), dict)):
        return
    rows = []
    for item_id, item in doc["data"].items():
        if not isinstance(item, dict) or not re.fullmatch(r"[0-9]{1,8}", item_id):
            continue
        gold, maps, raw = item.get("gold"), item.get("maps"), item.get("name")
        if (not isinstance(maps, dict) or maps.get("11") is not True or item.get("inStore", True) is not True
                or item.get("requiredAlly") or item.get("requiredChampion") or item.get("hideFromAll")
                or not isinstance(gold, dict) or gold.get("purchasable") is not True
                or type(gold.get("total")) is not int or not isinstance(raw, str) or len(raw) > 256):
            continue
        name = _strip_ddragon_html(raw)
        if not name or len(name) > 80 or not name.isprintable():
            continue
        # Exclude components even when they have their own recipe. Some finished
        # items have automatic upgrades, and support items can cost under 2200.
        recipe = item.get("from")
        completed = (isinstance(recipe, list) and bool(recipe) and gold["total"] >= 2200 and not item.get("into")
                     or item_id in {"3003", "3004", "3222", "2065", "4005", "6620"})
        tricky = name in _STT_ITEMS or bool(_TRICKY.search(name))
        rows.append((build, locale, item_id, name, completed, tricky))
    if rows:
        db.execute("DELETE FROM catalog_items WHERE build=? AND locale=?", (build, locale))
        db.executemany("INSERT INTO catalog_items VALUES (?, ?, ?, ?, ?, ?)", rows)


def read_stt_item_hints(cache: Path, build: str | None) -> tuple[str, ...]:
    """Read one cached English edition without migrating or refreshing the cache."""
    if build and cache.is_file():
        try:
            with closing(_readonly(cache)) as db:
                rows = db.execute("""
                    SELECT DISTINCT name FROM catalog_items
                    WHERE build=? AND locale='en_US' AND completed=1 AND tricky=1
                    ORDER BY name LIMIT 35
                """, (build,))
                return tuple(row[0] for row in rows) or _STT_ITEMS
        except sqlite3.Error:
            pass  # Older read-only editions predate the optional glossary.
    return _STT_ITEMS


def refresh_catalog(cache: Path = DEFAULT_CACHE, *, locale: str = "en_US", patch: str | None = None,
                    include_kits: bool = True, require_kits: bool = False, include_icons: bool | None = None,
                    fetch: Callable[[str, int], bytes] = official_get, now: datetime | None = None) -> CatalogView:
    """Explicit refresh only. Fetch the complete public edition and publish in one transaction."""
    validate_selection(locale, patch)
    if require_kits and not include_kits:
        raise CatalogError("INVALID_KIT_OPTIONS")
    scope: Scope = "historical" if patch else "current"
    selector = patch or "current"
    cache.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(cache, timeout=3)) as db:
        db.executescript("BEGIN IMMEDIATE;\n" + SCHEMA + "\nCOMMIT;")
        # Hold a reserved writer lock across selection so an older concurrent run cannot finish last.
        db.execute("BEGIN IMMEDIATE")
        db.execute("SAVEPOINT publication")
        checked = (now or datetime.now(UTC)).isoformat()
        try:
            build = newest_build(fetch("/api/versions.json", JSON_LIMIT), patch)
            rows = champion_rows(fetch(f"/cdn/{build}/data/{locale}/champion.json", JSON_LIMIT), build)
            refs: AbilityRefs = {}
            kits = _fetch_kits(fetch, build, locale, rows, require_kits,
                               None if include_icons is False else refs) if include_kits else {}
            # Auto mode also accepts legacy documents with no image metadata at all.
            if include_icons and kits and not refs:
                raise CatalogError("INCOMPLETE_ABILITY_MANIFEST")
            deadline = monotonic() + 180

            def download(row: SummaryRow):
                if monotonic() >= deadline:
                    raise CatalogError("REFRESH_TIMEOUT")
                data = fetch(f"/cdn/{build}/img/champion/{row.filename}", PNG_LIMIT)
                return (build, locale, row.filename, portrait_digest(data), data)

            def download_icon(asset):
                kind, filename = asset
                if monotonic() >= deadline:
                    raise CatalogError("REFRESH_TIMEOUT")
                data = fetch(f"/cdn/{build}/img/{kind}/{filename}", PNG_LIMIT)
                return (build, kind, filename, ability_digest(data), data)

            pool = ThreadPoolExecutor(max_workers=8)
            try:
                portraits = list(pool.map(download, rows))
                icons = list(pool.map(download_icon, sorted(set(refs.values()))))
            finally:
                pool.shutdown(wait=True, cancel_futures=True)
            manifest = json.dumps([{**asdict(row), "digest": image[3]} for row, image in zip(rows, portraits)],
                                  ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            previous = db.execute("SELECT manifest FROM editions WHERE version=? AND locale=?",
                                  (build, locale)).fetchone()
            if previous and previous[0] != manifest:
                raise CatalogError("PUBLISHED_EDITION_CHANGED")
            db.execute("INSERT OR IGNORE INTO editions VALUES (?, ?, ?, ?)", (build, locale, manifest, checked))
            db.executemany("INSERT OR REPLACE INTO portraits VALUES (?, ?, ?, ?, ?)", portraits)
            if kits:
                pinned = dict(db.execute(
                    "SELECT champion_id, payload FROM champion_kits WHERE version=? AND locale=?", (build, locale)))
                if pinned and pinned != kits:
                    raise CatalogError("PUBLISHED_EDITION_CHANGED")
                db.executemany("INSERT OR IGNORE INTO champion_kits VALUES (?, ?, ?, ?)",
                               ((build, locale, cid, payload) for cid, payload in kits.items()))
            if refs:
                _publish_icons(db, build, locale, refs, icons)
            _refresh_items(db, fetch, build, locale)
            _select(db, build.rsplit(".", 1)[0], locale, build, checked, False)
            if scope == "current":
                _select(db, "current", locale, build, checked, False)
            db.commit()
        except (CatalogError, OSError) as exc:
            # Roll back any partial edition; retain the last good selection and record the check.
            db.execute("ROLLBACK TO publication")
            with db:
                _select(db, selector, locale, None, checked, True)
            if isinstance(exc, CatalogError):
                raise
            raise CatalogError("OFFICIAL_CONNECTION_FAILED") from exc
    return read_catalog(cache, scope=scope, patch=patch, locale=locale, now=now)


def _readonly(cache: Path):
    return sqlite3.connect(cache.resolve().as_uri() + "?mode=ro", uri=True, timeout=3)


def read_catalog(cache: Path = DEFAULT_CACHE, *, scope: Scope = "current", patch: str | None = None,
                 version: str | None = None, locale: str = "en_US", now: datetime | None = None) -> CatalogView:
    validate_selection(locale, patch, version)
    if scope == "current" and (patch or version):
        raise CatalogError("INVALID_CATALOG_SELECTOR")
    unknown = scope == "historical" and patch is None and version is None
    missing = CatalogView(scope=scope, status="unknown_patch" if unknown else "unavailable",
                          version=None, locale=locale, checked_at=None, champions=[])
    if unknown or not cache.is_file():
        return missing
    try:
        with closing(_readonly(cache)) as db:
            if version:
                row = db.execute("""
                    SELECT version, checked_at, 0, manifest FROM editions WHERE version=? AND locale=?
                """, (version, locale)).fetchone()
            else:
                row = db.execute("""
                    SELECT s.version, s.checked_at, s.failed, e.manifest FROM selections s
                    LEFT JOIN editions e ON e.version=s.version AND e.locale=s.locale
                    WHERE s.selector=? AND s.locale=?
                """, (patch or "current", locale)).fetchone()
        if row is None:
            return missing
        build, checked, failed, manifest = row
        if not manifest:
            return missing.model_copy(update={"checked_at": checked})
        if not BUILD.fullmatch(build):
            return missing
        champions = []
        for champion in json.loads(manifest):
            filename = champion["filename"]
            if not FILENAME.fullmatch(filename):
                return missing
            champions.append(CatalogChampion(id=champion["id"], key=champion["key"], name=champion["name"],
                                             image_url=f"/v1/catalog/images/{build}/{locale}/{filename}"))
        age = (now or datetime.now(UTC)) - datetime.fromisoformat(checked)
        status = "stale" if failed or (scope == "current" and age >= timedelta(days=1)) else "ready"
        return CatalogView(scope=scope, status=status, version=build, locale=locale, checked_at=checked,
                           champions=champions)
    except (sqlite3.Error, OSError, KeyError, TypeError, ValueError):
        return missing


def read_portrait(cache: Path, version: str, locale: str, filename: str) -> bytes | None:
    if not (BUILD.fullmatch(version) and LOCALE.fullmatch(locale) and FILENAME.fullmatch(filename)):
        return None
    try:
        with closing(_readonly(cache)) as db:
            row = db.execute("""
                SELECT digest, png FROM portraits WHERE version=? AND locale=? AND filename=? AND length(png)<=?
            """, (version, locale, filename, PNG_LIMIT)).fetchone()
        if row and sha256(row[1]).hexdigest() == row[0]:
            return row[1]
    except (sqlite3.Error, OSError, TypeError):
        pass
    return None


def read_ability_icon(cache: Path, version: str, filename: str) -> bytes | None:
    if not BUILD.fullmatch(version) or not ABILITY_FILENAME.fullmatch(filename):
        return None
    try:
        with closing(_readonly(cache)) as db:
            rows = db.execute("""
                SELECT digest, png FROM ability_icons i
                WHERE version=? AND filename=? AND kind IN ('passive', 'spell') AND length(png)<=?
                  AND EXISTS (SELECT 1 FROM ability_refs r WHERE r.version=i.version
                              AND r.filename=i.filename AND r.kind=i.kind)
            """, (version, filename, PNG_LIMIT)).fetchall()
        if rows and all(png == rows[0][1] and ability_digest(png) == digest for digest, png in rows):
            return rows[0][1]
    except (sqlite3.Error, OSError, TypeError, CatalogError):
        pass
    return None


def _ability_urls(db, version, locale, champion_id):
    try:
        return {slot: f"/v1/catalog/images/spells/{version}/{filename}"
                for slot, filename in db.execute("""
                    SELECT slot, filename FROM ability_refs JOIN ability_icons USING(version, kind, filename)
                    WHERE version=? AND locale=? AND champion_id=?
                """, (version, locale, champion_id)) if ABILITY_FILENAME.fullmatch(filename)}
    except sqlite3.OperationalError:
        return {}  # A pre-icon cache is still a valid mechanical reference.


@dataclass(frozen=True)
class ChampionMatch:
    status: Literal["resolved", "unresolved", "ambiguous"]
    champion: CatalogChampion | None


def resolve_champion(catalog: CatalogView, namespace: Literal["riot-id", "riot-key", "source"], identity: str,
                     aliases: Mapping[str, Sequence[str]] | None = None) -> ChampionMatch:
    """Resolve a declared identity namespace. Only reviewed source-to-Riot ID mappings may supply aliases."""
    if namespace == "source":
        targets = set((aliases or {}).get(identity, ()))
        if len(targets) != 1:
            return ChampionMatch("ambiguous" if targets else "unresolved", None)
        identity, = targets
        namespace = "riot-id"
    for row in catalog.champions:
        if (namespace == "riot-id" and row.id == identity) or (namespace == "riot-key" and row.key == identity):
            return ChampionMatch("resolved", row)
    return ChampionMatch("unresolved", None)


def _champion(catalog: CatalogView, identity: str) -> CatalogChampion | None:
    direct = resolve_champion(catalog, "riot-id", identity)
    if direct.champion:
        return direct.champion
    folded = identity.casefold()
    matches = [c for c in catalog.champions if folded in (c.id.casefold(), c.name.casefold())]
    return matches[0] if len(matches) == 1 else None


def _kits(db, version: str, locale: str, champion_id: str | None) -> dict[str, ChampionKitView]:
    sql = "SELECT champion_id, payload FROM champion_kits WHERE version=? AND locale=?"
    params = (version, locale)
    if champion_id is not None:
        sql += " AND champion_id=?"
        params += (champion_id,)
    result = {}
    for cid, payload in db.execute(sql, params):
        kit = ChampionKitView.model_validate_json(payload)
        if cid != kit.champion_id:
            raise CatalogError("INVALID_KIT_IDENTITY")
        result[cid] = kit
    return result


def validated_kit_count(cache: Path, catalog: CatalogView) -> int:
    """Verify stored payloads for the refresh report, including any retained immutable edition."""
    if not catalog.version:
        return 0
    try:
        with closing(_readonly(cache)) as db:
            kits = _kits(db, catalog.version, catalog.locale, None)
    except (ValueError, TypeError) as exc:
        raise CatalogError("INVALID_CACHED_KIT") from exc
    if kits and {k: v.key for k, v in kits.items()} != {c.id: c.key for c in catalog.champions}:
        raise CatalogError("KIT_ROSTER_MISMATCH")
    return len(kits)


def read_champion_kit(cache: Path, champion_id: str, *, scope: Scope = "current", locale: str = "en_US",
                      patch: str | None = None, version: str | None = None) -> ChampionKitResponse:
    catalog = read_catalog(cache, scope=scope, patch=patch, version=version, locale=locale)
    champion = _champion(catalog, champion_id)
    kit = None
    if champion and catalog.version:
        try:
            with closing(_readonly(cache)) as db:
                candidate = _kits(db, catalog.version, locale, champion.id).get(champion.id)
                if candidate and (candidate.key, candidate.name) == (champion.key, champion.name):
                    urls = _ability_urls(db, catalog.version, locale, champion.id)
                    kit = candidate.model_copy(update={
                        "passive": candidate.passive.model_copy(update={"image_url": urls.get("P")}),
                        "spells": [spell.model_copy(update={"image_url": urls.get(spell.slot)})
                                   for spell in candidate.spells],
                    })
        except (sqlite3.Error, OSError, TypeError, ValueError):
            # Older caches only contain the summary and portraits. Never migrate on a read.
            pass
    return ChampionKitResponse(status="ready" if kit else "kit_unavailable", version=catalog.version,
                               locale=locale, catalog_status=catalog.status, checked_at=catalog.checked_at, kit=kit)


def _changes(old: ChampionKitView, new: ChampionKitView) -> list[MechanicalChangeItem]:
    changes = []
    for field, before in old.stats.model_dump().items():
        after = getattr(new.stats, field)
        if before != after:
            changes.append(MechanicalChangeItem(category="STAT", field=field, before=before, after=after))
    for left, right in zip(old.spells, new.spells, strict=True):
        for field, category in (("cooldown_burn", "SPELL_COOLDOWN"), ("cost_burn", "SPELL_COST"),
                                ("range_burn", "SPELL_RANGE")):
            before, after = getattr(left, field), getattr(right, field)
            if before != after:
                changes.append(MechanicalChangeItem(category=category, field=f"{right.slot}.{field}",
                                                    before=before, after=after))
    return changes


def _build_key(version: str) -> tuple[int, ...]:
    return tuple(map(int, version.split(".")))


def read_catalog_patch_diff(cache: Path, *, from_version: str | None = None, to_version: str | None = None,
                            locale: str = "en_US", champion_id: str | None = None) -> CatalogPatchDiffResponse:
    validate_selection(locale, None, from_version)
    validate_selection(locale, None, to_version)
    if from_version and to_version and _build_key(from_version) >= _build_key(to_version):
        raise CatalogError("INVALID_CATALOG_SELECTOR")
    result = CatalogPatchDiffResponse(status="insufficient_editions", locale=locale, cached_versions=[],
                                      from_version=from_version, to_version=to_version, champions=[])
    if not cache.is_file():
        return result
    try:
        with closing(_readonly(cache)) as db:
            db.execute("BEGIN")
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='champion_kits'").fetchone():
                return result
            versions = db.execute("SELECT DISTINCT version FROM champion_kits WHERE locale=?", (locale,))
            builds = sorted((v for v, in versions if BUILD.fullmatch(v)), key=_build_key)
            result.cached_versions = builds
            if len(builds) < 2:
                return result
            end = to_version or builds[-1]
            if end not in builds or end == builds[0]:
                return result
            start = from_version or builds[builds.index(end) - 1]
            if start not in builds or start == end:
                return result
            result.from_version, result.to_version = start, end
            if champion_id is not None:
                catalog = read_catalog(cache, scope="historical", version=end, locale=locale)
                champion = _champion(catalog, champion_id)
                if not champion:
                    result.status = "champion_unavailable"
                    return result
                champion_id = champion.id
            old = _kits(db, start, locale, champion_id)
            new = _kits(db, end, locale, champion_id)
    except (sqlite3.Error, OSError, TypeError, ValueError):
        result.status = "unavailable"
        return result
    shared = [cid for cid in sorted(old.keys() & new.keys()) if old[cid].key == new[cid].key]
    if champion_id and not shared:
        result.status = "champion_unavailable"
        return result
    result.status = "ready"
    result.champions = [
        ChampionPatchDiffItem(champion_id=cid, name=new[cid].name, changes=changes)
        for cid in shared if (changes := _changes(old[cid], new[cid]))
    ]
    return result
