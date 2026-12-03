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
import sqlite3
from time import monotonic
from typing import Literal

from ..http_models import CatalogChampion, CatalogView
from .riot_static import (
    BUILD, FILENAME, JSON_LIMIT, LOCALE, PATCH, PNG_LIMIT, CatalogError, SummaryRow,
    champion_rows, newest_build, official_get, portrait_digest,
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


def refresh_catalog(cache: Path = DEFAULT_CACHE, *, locale: str = "en_US", patch: str | None = None,
                    fetch: Callable[[str, int], bytes] = official_get, now: datetime | None = None) -> CatalogView:
    """Explicit refresh only. Fetch the complete public edition and publish in one transaction."""
    validate_selection(locale, patch)
    scope: Scope = "historical" if patch else "current"
    selector = patch or "current"
    cache.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(cache, timeout=3)) as db:
        db.executescript(SCHEMA)
        # Hold a reserved writer lock across selection so an older concurrent run cannot finish last.
        db.execute("BEGIN IMMEDIATE")
        db.execute("SAVEPOINT publication")
        checked = (now or datetime.now(UTC)).isoformat()
        try:
            build = newest_build(fetch("/api/versions.json", JSON_LIMIT), patch)
            rows = champion_rows(fetch(f"/cdn/{build}/data/{locale}/champion.json", JSON_LIMIT), build)
            deadline = monotonic() + 180

            def download(row: SummaryRow):
                if monotonic() >= deadline:
                    raise CatalogError("REFRESH_TIMEOUT")
                data = fetch(f"/cdn/{build}/img/champion/{row.filename}", PNG_LIMIT)
                return (build, locale, row.filename, portrait_digest(data), data)

            pool = ThreadPoolExecutor(max_workers=4)
            try:
                portraits = list(pool.map(download, rows))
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
