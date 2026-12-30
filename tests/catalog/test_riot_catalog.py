"""Local API and refresh checks use invented catalog identities and an in-memory Riot transport."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
import json
import sqlite3
import struct
import zlib

from fastapi.testclient import TestClient
import pytest

from rift_oracle.app import create_app
from rift_oracle.adapters.riot_static import champion_rows


NOW = datetime(2026, 1, 3, tzinfo=UTC)
BASE = "/v1/catalog/champions"


def png():
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\0\0\0\0")) + chunk(b"IEND", b""))


def test_ddragon_alternate_forms_with_unique_canonical_names_are_not_draft_champions():
    build = "16.15.1"
    rows = {
        identifier: {
            "id": identifier,
            "version": build,
            "key": key,
            "name": name,
            "image": {"full": f"{identifier}.png", "group": "champion"},
        }
        for identifier, key, name in (
            ("Ahri", "103", "Ahri"),
            ("Jade_Ahri", "60103", "Ahri"),
            ("Copper", "101", "Copper Star"),
        )
    }
    data = json.dumps({"type": "champion", "version": build, "data": rows}).encode()

    assert [row.id for row in champion_rows(data, build)] == ["Ahri", "Copper"]


class PublicFiles:
    def __init__(self, versions=("90.10.1", "90.9.10", "90.9.2", "90.9.1")):
        self.versions = list(versions)
        self.rows = {"Copper": ("101", "Copper Star"), "Glass": ("102", "Glass")}
        self.paths = []
        self.transform = lambda payload: payload
        self.image = png()

    def __call__(self, path, limit):
        self.paths.append(path)
        if path == "/api/versions.json":
            return json.dumps(self.versions).encode()
        if path.endswith(("/championFull.json", "/item.json")):
            raise KeyError(path)  # This legacy transport has only summaries and squares.
        if path.endswith(".png"):
            return self.image
        head, cdn, version, data, locale, summary = path.split("/")
        assert (head, cdn, data, summary) == ("", "cdn", "data", "champion.json")
        rows = {identifier: {"id": identifier, "version": version, "key": key, "name": name,
                             "image": {"full": identifier + ".png", "group": "champion"}}
                for identifier, (key, name) in self.rows.items()}
        payload = {"type": "champion", "version": version, "data": rows}
        return json.dumps(self.transform(payload)).encode()


def test_offline_app_exposes_missing_catalog_without_creating_cache(tmp_path):
    cache = tmp_path / "catalog.sqlite3"
    client = TestClient(create_app("postgresql://unused", catalog_path=cache))
    missing = client.get(BASE)
    assert missing.status_code == 200
    assert missing.json() == {"scope": "current", "status": "unavailable", "version": None,
                              "locale": "en_US", "checked_at": None, "champions": []}
    assert client.get(BASE, params={"scope": "historical"}).json()["status"] == "unknown_patch"
    assert not cache.exists()


def test_public_patch_reference_respects_cutoff_and_competition_scope_without_catalog(tmp_path):
    client = TestClient(create_app("postgresql://unused", catalog_path=tmp_path / "missing"))
    url = "/v1/catalog/patch-evidence"
    params = {"scope": "PUBLIC_PATCH", "official_label": "26.23", "source_build": "16.23.1",
              "mode": "SUMMONERS_RIFT", "cutoff": "2026-12-04T00:16:55Z"}
    result = client.get(url, params=params)
    assert result.status_code == 200 and result.headers["cache-control"] == "no-store"
    assert result.json()["evidence"]["after"]["cooldown_seconds_by_rank"][0] == 17
    for changes in ({"scope": "TOURNAMENT_STAGE"}, {"cutoff": "2026-11-30T12:00:00Z"}):
        response = client.get(url, params=params | changes)
        assert response.status_code == 200
        assert response.json()["status"] == "PENDING" and response.json()["evidence"] is None


def test_refresh_and_offline_routes_keep_current_and_historical_builds_separate(tmp_path):
    from rift_oracle.adapters.riot_catalog import refresh_catalog
    cache = tmp_path / "catalog.sqlite3"
    files = PublicFiles()
    refresh_catalog(cache, fetch=files)
    refresh_catalog(cache, patch="90.9", fetch=files)
    client = TestClient(create_app("postgresql://unused", catalog_path=cache))
    current = client.get(BASE).json()
    historical = client.get(BASE, params={"scope": "historical", "patch": "90.9"}).json()
    assert current["version"] == "90.10.1"
    assert historical["version"] == "90.9.10"
    assert current["checked_at"] and current["status"] == "ready"
    assert [row["key"] for row in current["champions"]] == ["101", "102"]
    copper = historical["champions"][0]
    assert copper == {"id": "Copper", "key": "101", "name": "Copper Star",
                      "image_url": "/v1/catalog/images/90.9.10/en_US/Copper.png"}
    image = client.get(copper["image_url"])
    assert image.content == png() and image.headers["Content-Type"] == "image/png"
    assert image.headers["Cache-Control"] == "private, max-age=31536000, immutable"
    assert client.get(BASE, params={"scope": "historical", "patch": "89.9"}).json()["version"] is None
    assert client.get(BASE, params={"locale": "fr_FR"}).json()["status"] == "unavailable"
    assert sorted(files.paths) == sorted(["/api/versions.json"] * 2 + [
        f"/cdn/{build}/{part}" for build in ["90.9.10", "90.10.1"]
        for part in ["data/en_US/champion.json", "data/en_US/championFull.json", "data/en_US/item.json",
                     "img/champion/Copper.png", "img/champion/Glass.png"]])

    files.versions = ["90.11.1", "90.10.1"]
    files.rows = {"Tide": ("777", "Ocean")}
    refresh_catalog(cache, fetch=files)
    assert client.get(BASE).json()["champions"][0]["id"] == "Tide"
    assert client.get(BASE, params={"scope": "historical", "version": "90.9.10"}).json() == historical
    assert client.get(copper["image_url"]).content == png()


def test_seven_digit_historical_build_wins_and_serves_its_pinned_square(tmp_path):
    from rift_oracle.adapters.riot_catalog import refresh_catalog
    cache = tmp_path / "catalog.sqlite3"
    files = PublicFiles(["90.9.998771", "90.9.4002103", "90.9.12", "90.9.4002099", "90.10.1"])
    selected = refresh_catalog(cache, patch="90.9", fetch=files)
    assert selected.version == "90.9.4002103"
    client = TestClient(create_app("postgresql://unused", catalog_path=cache))
    pinned = client.get(BASE, params={"scope": "historical", "version": "90.9.4002103"})
    assert pinned.status_code == 200
    url = pinned.json()["champions"][0]["image_url"]
    assert url == "/v1/catalog/images/90.9.4002103/en_US/Copper.png"
    assert client.get(url).content == png()
    assert client.get(BASE, params={"scope": "historical", "version": "90.9.12345678901"}).status_code == 422


def test_failed_or_expired_refresh_keeps_verified_roster_and_timestamp(tmp_path):
    from rift_oracle.adapters.riot_catalog import CatalogError, read_catalog, refresh_catalog
    cache = tmp_path / "catalog.sqlite3"
    files = PublicFiles()
    refresh_catalog(cache, fetch=files, now=NOW)
    assert read_catalog(cache, now=NOW).status == "ready"
    assert read_catalog(cache, now=NOW + timedelta(days=2)).status == "stale"
    files.image = png()[:-8]
    files.versions = ["91.1.1"]
    with pytest.raises(CatalogError):
        refresh_catalog(cache, fetch=files, now=NOW + timedelta(seconds=1))
    previous = read_catalog(cache, now=NOW + timedelta(seconds=2))
    assert (previous.status, previous.version, len(previous.champions)) == ("stale", "90.10.1", 2)
    assert datetime.fromisoformat(previous.checked_at) == NOW + timedelta(seconds=1)
    assert read_catalog(cache, scope="historical", version="91.1.1").version is None


@pytest.mark.parametrize("invalid", [
    lambda p: {**p, "version": "1.0.0"}, lambda p: {**p, "type": "item"},
    lambda p: {**p, "data": {}},
    lambda p: tweak(p, "key", "102"), lambda p: tweak(p, "key", 101),
    lambda p: tweak(p, "id", "Glass"), lambda p: tweak(p, "version", "1.0.0"),
    lambda p: tweak(p, "image", {"full": "../Copper.png", "group": "champion"}),
    lambda p: tweak(p, "image", {"full": "Copper.png", "group": "item"}),
    lambda p: tweak(p, "image", {"full": "https://invalid.example/i.png", "group": "champion"}),
])
def test_invalid_summary_never_installs_even_partial_catalog(tmp_path, invalid):
    from rift_oracle.adapters.riot_catalog import CatalogError, read_catalog, refresh_catalog
    cache = tmp_path / "catalog.sqlite3"
    files = PublicFiles()
    files.transform = invalid
    with pytest.raises(CatalogError):
        refresh_catalog(cache, fetch=files)
    assert read_catalog(cache).status == "unavailable"
    assert not any(path.endswith(".png") for path in files.paths)


def tweak(payload, key, value):
    payload["data"]["Copper"][key] = value
    return payload


@pytest.mark.parametrize("params", [
    {"patch": "90.10"}, {"scope": "historical", "patch": "../../secret"}, {"locale": "foo/bar"},
    {"scope": "historical", "version": "127.0.0.1"}, {"scope": "historical", "patch": "1.0", "version": "2.3.4"},
])
def test_offline_endpoint_rejects_invalid_selectors(tmp_path, params):
    client = TestClient(create_app("postgresql://unused", catalog_path=tmp_path / "catalog.sqlite3"))
    assert client.get(BASE, params=params).status_code == 422


@pytest.mark.parametrize("image", [b"", b"<svg/>", png()[:-1], png() + b"extra", png()[:42] + b"X" + png()[43:]])
def test_corrupt_png_rejected_before_publication(tmp_path, image):
    from rift_oracle.adapters.riot_catalog import CatalogError, read_catalog, refresh_catalog
    files = PublicFiles()
    files.image = image
    cache = tmp_path / "catalog.sqlite3"
    with pytest.raises(CatalogError):
        refresh_catalog(cache, fetch=files)
    assert read_catalog(cache).champions == []


def test_exact_stable_identity_and_explicit_source_mapping_only(tmp_path):
    from rift_oracle.adapters.riot_catalog import read_catalog, refresh_catalog, resolve_champion
    cache = tmp_path / "catalog.sqlite3"
    refresh_catalog(cache, fetch=PublicFiles())
    catalog = read_catalog(cache)
    for namespace, identity in [("riot-id", "Copper"), ("riot-key", "101")]:
        match = resolve_champion(catalog, namespace, identity)
        assert match.status == "resolved" and match.champion.key == "101"
    aliases = {"A": ("Copper",), "B": ("Copper", "Glass")}
    assert resolve_champion(catalog, "source", "A", aliases).champion.id == "Copper"
    ambiguous = resolve_champion(catalog, "source", "B", aliases)
    assert (ambiguous.status, ambiguous.champion) == ("ambiguous", None)
    for namespace, value in [("source", "Glass"), ("riot-id", "Copper Star"), ("riot-key", "0101")]:
        assert resolve_champion(catalog, namespace, value, aliases).status == "unresolved"


def test_missing_or_tampered_local_image_returns_404_and_refresh_repairs_it(tmp_path):
    from rift_oracle.adapters.riot_catalog import refresh_catalog
    cache = tmp_path / "catalog.sqlite3"
    refresh_catalog(cache, fetch=PublicFiles())
    client = TestClient(create_app("postgresql://unused", catalog_path=cache))
    url = client.get(BASE).json()["champions"][0]["image_url"]
    with sqlite3.connect(cache) as db:
        db.execute("UPDATE portraits SET png=? WHERE filename='Copper.png'", (b"damaged",))
    assert client.get(url).status_code == 404
    assert client.get(url.replace("Copper.png", "Absent.png")).status_code == 404
    assert client.get(url.replace("Copper.png", "invalid%3F.png")).status_code == 404
    refresh_catalog(cache, fetch=PublicFiles())
    assert client.get(url).content == png()


def test_structurally_intact_palette_png_requires_a_palette():
    import rift_oracle.adapters.riot_static as static
    # An indexed image requires PLTE even if all byte counts, checksums and scanlines match.
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    payload = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 3, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(b"\0\0")) + chunk(b"IEND", b""))
    with pytest.raises(static.CatalogError):
        static.portrait_digest(payload)


@pytest.mark.parametrize("bad_path", [
    "https://invalid.example/cdp", "//invalid.example/override", "/api/versions.json?match=private",
    "/cdn/90.9.1/img/champion/../hidden.png", "/cdn/lolpatch_90.1/img/champion/Copper.png",
    "/cdn/90.9.1/data/en_US/mode/classic/champion.json",
])
def test_transport_rejects_non_catalog_paths_before_opening_a_connection(monkeypatch, bad_path):
    from rift_oracle.adapters import riot_static as static
    monkeypatch.setattr(static, "HTTPSConnection", lambda *a, **kw: pytest.fail("Attempted network"))
    with pytest.raises(static.CatalogError, match="INVALID_OFFICIAL_PATH"):
        static.official_get(bad_path, 2048)


def test_refresh_cannot_replace_a_pinned_editions_identity(tmp_path):
    from rift_oracle.adapters.riot_catalog import CatalogError, read_catalog, refresh_catalog
    files, cache = PublicFiles(), tmp_path / "catalog.sqlite3"
    refresh_catalog(cache, fetch=files)
    pinned = read_catalog(cache, scope="historical", version="90.10.1")
    files.rows["Copper"] = ("309", "A changed identity")
    with pytest.raises(CatalogError, match="PUBLISHED_EDITION_CHANGED"):
        refresh_catalog(cache, fetch=files)
    assert read_catalog(cache, scope="historical", version="90.10.1") == pinned
    assert read_catalog(cache).status == "stale"


def test_failed_historical_check_leaves_current_reference_ready(tmp_path):
    from rift_oracle.adapters.riot_catalog import CatalogError, read_catalog, refresh_catalog
    files, cache = PublicFiles(), tmp_path / "catalog.sqlite3"
    original = refresh_catalog(cache, fetch=files)
    with pytest.raises(CatalogError, match="NO_COMPATIBLE_BUILD"):
        refresh_catalog(cache, patch="91.1", fetch=files)
    assert read_catalog(cache) == original
    missing = read_catalog(cache, scope="historical", patch="91.1")
    assert missing.status == "unavailable" and missing.checked_at and missing.version is None


def test_offline_api_never_opens_network_and_does_not_reveal_unpublished_refresh(tmp_path, monkeypatch):
    from threading import Event, Thread
    from rift_oracle.adapters import riot_static
    from rift_oracle.adapters.riot_catalog import refresh_catalog
    monkeypatch.setattr(riot_static, "HTTPSConnection", lambda *a, **kw: pytest.fail("Attempted network"))
    cache = tmp_path / "catalog.sqlite3"
    files = PublicFiles()
    refresh_catalog(cache, fetch=files)
    files.versions = ["99.3.2"]
    started, release = Event(), Event()
    def paused(path, limit):
        if path.endswith(".png"):
            started.set()
            assert release.wait(5)
        return files(path, limit)
    worker = Thread(target=refresh_catalog, kwargs={"cache": cache, "fetch": paused})
    worker.start()
    try:
        assert started.wait(3)
        client = TestClient(create_app("postgresql://unused", catalog_path=cache))
        view = client.get(BASE).json()
        assert view["version"] == "90.10.1"
        assert client.get(view["champions"][0]["image_url"]).content == png()
    finally:
        release.set()
        worker.join(5)
    assert not worker.is_alive()
    assert client.get(BASE).json()["version"] == "99.3.2"


def test_malformed_json_with_oversized_integer_is_a_failed_refresh(tmp_path):
    from rift_oracle.adapters.riot_catalog import CatalogError, read_catalog, refresh_catalog
    cache = tmp_path / "catalog.sqlite3"
    refresh_catalog(cache, fetch=PublicFiles())
    def malformed(path, limit):
        return b'[' + b'9' * 10000 + b']'
    with pytest.raises(CatalogError, match="INVALID_JSON"):
        refresh_catalog(cache, fetch=malformed)
    assert read_catalog(cache).status == "stale"


def test_metadata_cache_policy_covers_route_errors_and_framework_failure(tmp_path, monkeypatch):
    from importlib import import_module
    routes = import_module("rift_oracle.catalog_routes")
    client = TestClient(create_app("postgresql://unused", catalog_path=tmp_path / "absent"), raise_server_exceptions=False)
    for path, status in ((BASE, 200), (BASE + "?scope=invalid", 422), (BASE + "?locale=invalid", 422),
                         (BASE + "/missing", 404)):
        response = client.get(path)
        assert response.status_code == status
        assert response.headers.get("cache-control") == "no-store"

    def unavailable(*args, **kwargs):
        raise RuntimeError("Fictional cache failure")

    monkeypatch.setattr(routes, "read_catalog", unavailable)
    response = client.get(BASE)
    assert response.status_code == 500 and response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "Fictional cache failure" not in response.text
    assert response.headers.get("cache-control") == "no-store"


def test_full_transport_errors_and_size_limits(tmp_path):
    from rift_oracle.adapters.riot_catalog import CatalogError, refresh_catalog
    from rift_oracle.adapters.riot_static import FULL_JSON_LIMIT, JSON_LIMIT, parse_json

    data = b"{}" + b" " * JSON_LIMIT
    with pytest.raises(CatalogError, match="FILE_SIZE_LIMIT"):
        parse_json(data)
    assert parse_json(data, FULL_JSON_LIMIT) == {}
    with pytest.raises(CatalogError, match="FILE_SIZE_LIMIT"):
        parse_json(b" " * (FULL_JSON_LIMIT + 1), FULL_JSON_LIMIT)

    cache, files = tmp_path / "catalog.sqlite3", PublicFiles()
    def fetch(path, limit):
        if path.endswith("championFull.json"):
            if error == "INVALID_JSON":
                return b"{"
            raise CatalogError(error)
        return files(path, limit)

    error = "OFFICIAL_FILE_UNAVAILABLE"
    assert refresh_catalog(cache, fetch=fetch).status == "ready"
    with pytest.raises(CatalogError, match=error):
        refresh_catalog(cache, fetch=fetch, require_kits=True)
    for error in ("INVALID_JSON", "FILE_SIZE_LIMIT", "OFFICIAL_FILE_TIMEOUT"):
        with pytest.raises(CatalogError, match=error):
            refresh_catalog(cache, fetch=fetch)
