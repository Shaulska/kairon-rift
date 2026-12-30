"""Bounded transport and validation for the base-game Data Dragon champion summary, kits and squares."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from html import unescape
from http.client import HTTPException, HTTPSConnection
import json
from math import isfinite
import re
import struct
from time import monotonic
from typing import Any
import zlib


HOST = "ddragon.leagueoflegends.com"
COMPONENT = r"(?:0|[1-9][0-9]{0,2})"
PATCH = re.compile(rf"{COMPONENT}\.{COMPONENT}")
BUILD = re.compile(rf"{PATCH.pattern}\.(?:0|[1-9][0-9]{{0,9}})")
LOCALE = re.compile(r"[a-z]{2}_[A-Z]{2}")
IDENTIFIER = re.compile(r"[A-Za-z][A-Za-z0-9]{0,63}")
FILENAME = re.compile(rf"{IDENTIFIER.pattern}\.png")
ABILITY_FILENAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}\.png")
KEY = re.compile(r"[1-9][0-9]{0,9}")
JSON_LIMIT = 2 * 1024 * 1024
FULL_JSON_LIMIT = 8 * 1024 * 1024
PNG_LIMIT = 256 * 1024
FETCH_TIMEOUT = 15


class CatalogError(ValueError):
    """Safe aggregate reason for a failed catalog operation."""


def official_get(path: str, limit: int) -> bytes:
    # Only the manifest, base-game champion and item documents and versioned square images can leave this process.
    summary = rf"/cdn/{BUILD.pattern}/data/{LOCALE.pattern}/(?:champion(?:Full)?|item)\.json"
    square = rf"/cdn/{BUILD.pattern}/img/champion/{FILENAME.pattern}"
    ability = rf"/cdn/{BUILD.pattern}/img/(?:passive|spell)/{ABILITY_FILENAME.pattern}"
    if path != "/api/versions.json" and not re.fullmatch(rf"(?:{summary}|{square}|{ability})", path):
        raise CatalogError("INVALID_OFFICIAL_PATH")
    timeout = 4 if path.endswith("/item.json") else FETCH_TIMEOUT
    connection = HTTPSConnection(HOST, timeout=timeout)
    deadline = monotonic() + timeout
    try:
        connection.request("GET", path, headers={"Accept-Encoding": "identity", "User-Agent": "RiftOracle-static-catalog/1.0"})
        response = connection.getresponse()
        # HTTPSConnection never follows redirects. Only a complete successful document is accepted.
        if response.status != 200 or response.getheader("Content-Encoding", "identity") != "identity":
            raise CatalogError("OFFICIAL_FILE_UNAVAILABLE")
        length = response.getheader("Content-Length")
        if length is not None and (not re.fullmatch("[0-9]{1,12}", length) or int(length) > limit):
            raise CatalogError("FILE_SIZE_LIMIT")
        data = bytearray()
        while len(data) <= limit:
            if monotonic() >= deadline:
                raise CatalogError("OFFICIAL_FILE_TIMEOUT")
            block = response.read1(min(65536, limit + 1 - len(data)))
            if not block:
                if length is not None and len(data) != int(length):
                    raise CatalogError("INCOMPLETE_OFFICIAL_FILE")
                return bytes(data)
            data.extend(block)
        raise CatalogError("FILE_SIZE_LIMIT")
    except (OSError, HTTPException) as exc:
        raise CatalogError("OFFICIAL_CONNECTION_FAILED") from exc
    finally:
        connection.close()


def parse_json(data: bytes, limit: int = JSON_LIMIT):
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise CatalogError("DUPLICATE_JSON_KEY")
        return result

    def reject_constant(_):
        raise CatalogError("INVALID_JSON_NUMBER")

    if len(data) > limit:
        raise CatalogError("FILE_SIZE_LIMIT")
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=unique, parse_constant=reject_constant)
    except CatalogError:
        raise
    except (ValueError, RecursionError) as exc:
        raise CatalogError("INVALID_JSON") from exc


def version_builds(data: bytes) -> list[str]:
    versions = parse_json(data)
    if not isinstance(versions, list) or not 1 <= len(versions) <= 8192:
        raise CatalogError("INVALID_VERSION_LIST")
    if not all(isinstance(v, str) and re.fullmatch(r"[a-zA-Z0-9._-]{1,48}", v) for v in versions):
        raise CatalogError("INVALID_VERSION_LIST")
    # The official index also includes named legacy aliases. Only numeric versioned builds are supported.
    return [v for v in versions if BUILD.fullmatch(v)]


def newest_build(data: bytes, patch: str | None) -> str:
    builds = [v for v in version_builds(data) if patch is None or v.rsplit(".", 1)[0] == patch]
    if not builds:
        raise CatalogError("NO_COMPATIBLE_BUILD")
    return max(builds, key=lambda v: tuple(map(int, v.split("."))))


@dataclass(frozen=True)
class SummaryRow:
    id: str
    key: str
    name: str
    filename: str


def champion_rows(data: bytes, build: str) -> list[SummaryRow]:
    summary = parse_json(data)
    if not isinstance(summary, dict) or summary.get("type") != "champion" or summary.get("version") != build:
        raise CatalogError("INVALID_SUMMARY_IDENTITY")
    rows = summary.get("data")
    if not isinstance(rows, dict) or not 1 <= len(rows) <= 512:
        raise CatalogError("INVALID_CHAMPION_COUNT")
    alternate_ids = alternate_champion_form_ids(rows, build)
    result = []
    for identifier, row in rows.items():
        if identifier in alternate_ids:
            continue
        if (not IDENTIFIER.fullmatch(identifier) or not isinstance(row, dict)
                or row.get("id") != identifier or row.get("version") != build):
            raise CatalogError("INVALID_CHAMPION_IDENTITY")
        key, name, image = row.get("key"), row.get("name"), row.get("image")
        if (not isinstance(key, str) or not KEY.fullmatch(key) or not isinstance(name, str)
                or not name.strip() or len(name) > 128 or not name.isprintable()):
            raise CatalogError("INVALID_CHAMPION_METADATA")
        if (not isinstance(image, dict) or image.get("group") != "champion"
                or not isinstance(image.get("full"), str) or not FILENAME.fullmatch(image["full"])):
            raise CatalogError("INVALID_PORTRAIT_NAME")
        result.append(SummaryRow(identifier, key, name, image["full"]))
    if len({r.key for r in result}) != len(result) or len({r.filename for r in result}) != len(result):
        raise CatalogError("DUPLICATE_CHAMPION_IDENTITY")
    return sorted(result, key=lambda r: r.id)


def alternate_champion_form_ids(rows: dict[str, object], build: str) -> set[str]:
    """Find noncanonical Riot IDs only when a unique canonical entry has the same displayed name."""
    canonical_names: dict[str, list[str]] = {}
    for identifier, row in rows.items():
        if ("_" not in identifier and isinstance(row, dict) and row.get("id") == identifier
                and row.get("version") == build and isinstance(row.get("name"), str)):
            canonical_names.setdefault(row["name"].casefold(), []).append(identifier)
    return {
        identifier
        for identifier, row in rows.items()
        if "_" in identifier
        and isinstance(row, dict)
        and row.get("id") == identifier
        and row.get("version") == build
        and isinstance(row.get("name"), str)
        and len(canonical_names.get(row["name"].casefold(), ())) == 1
    }


def _strip_ddragon_html(value: str) -> str:
    spaced = re.sub(r"<br\s*/?>", " ", unescape(value), flags=re.IGNORECASE)
    plain = re.sub(r"<[^>]+>", "", spaced)
    return " ".join(plain.split())


def _kit_text(value: Any) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 8192:
        raise CatalogError("INVALID_KIT_TEXT")
    return value.strip()


def _description(row: dict) -> str:
    return _kit_text(_strip_ddragon_html(_kit_text(row.get("description") or row.get("tooltip"))))


def _spell(slot: str, row: dict) -> dict[str, Any]:
    if not isinstance(row, dict) or type(row.get("maxrank")) is not int or row["maxrank"] < 1:
        raise CatalogError("INVALID_KIT_SPELL")
    return {
        "slot": slot, "id": _kit_text(row.get("id")), "name": _kit_text(row.get("name")),
        "description": _description(row), "maxrank": row["maxrank"],
        "cooldown_burn": _kit_text(row.get("cooldownBurn")),
        "cost_burn": _kit_text(row.get("costBurn")), "range_burn": _kit_text(row.get("rangeBurn")),
    }


AbilityRefs = dict[tuple[str, str], tuple[str, str]]


def champion_kits_from_full(data: bytes, build: str, *, icons: AbilityRefs | None = None) -> dict[str, dict[str, Any]]:
    """Keep image references separate from the immutable mechanical payload."""
    full = parse_json(data, FULL_JSON_LIMIT)
    if (not isinstance(full, dict) or full.get("type") not in ("champion", "championFull")
            or full.get("version") != build or not BUILD.fullmatch(build)):
        raise CatalogError("INVALID_FULL_IDENTITY")
    rows = full.get("data")
    if not isinstance(rows, dict) or not 1 <= len(rows) <= 512:
        raise CatalogError("INVALID_CHAMPION_COUNT")
    # Full documents normally carry the build only at the root, unlike champion.json.
    for identifier, row in rows.items():
        if (not isinstance(row, dict) or row.get("id") != identifier
                or row.setdefault("version", build) != build):
            raise CatalogError("INVALID_CHAMPION_IDENTITY")
    alternate_ids = alternate_champion_form_ids(rows, build)
    result = {}
    for identifier, row in sorted(rows.items()):
        if identifier in alternate_ids:
            continue
        if not IDENTIFIER.fullmatch(identifier) or not KEY.fullmatch(_kit_text(row.get("key"))):
            raise CatalogError("INVALID_CHAMPION_IDENTITY")
        passive, spells, stats = row.get("passive"), row.get("spells"), row.get("stats")
        tags, resource = row.get("tags"), row.get("partype")
        if (not isinstance(passive, dict) or not isinstance(spells, list) or len(spells) != 4
                or not isinstance(stats, dict) or not isinstance(tags, list) or not isinstance(resource, str)):
            raise CatalogError("INVALID_KIT")
        abilities = [_spell(slot, spell) for slot, spell in zip("QWER", spells, strict=True)]
        if icons is not None:
            for slot, source in zip("PQWER", [passive, *spells], strict=True):
                image = source.get("image")
                if image is None:
                    continue
                filename = image.get("full") if isinstance(image, dict) else None
                if not isinstance(filename, str) or not ABILITY_FILENAME.fullmatch(filename):
                    raise CatalogError("INVALID_ABILITY_FILENAME")
                icons[identifier, slot] = ("passive" if slot == "P" else "spell", filename)
        values = {field: stats.get(field.replace("_", "")) for field in (
            "hp", "hp_per_level", "mp", "mp_per_level", "movespeed", "armor", "armor_per_level",
            "spellblock", "spellblock_per_level", "attackrange", "attackdamage", "attackdamage_per_level",
            "attackspeed", "attackspeed_per_level",
        )}
        # Reject missing values, booleans, overflowing exponents and lossy integer conversions.
        if any(not ((type(v) is int and abs(v) < 2**53) or (type(v) is float and isfinite(v)))
               for v in values.values()):
            raise CatalogError("INVALID_KIT_STATS")
        attack_range = values["attackrange"]
        result[identifier] = {
            "champion_id": identifier, "key": row["key"], "name": _kit_text(row.get("name")),
            "title": _kit_text(row.get("title")), "tags": [_kit_text(t) for t in tags],
            "partype": resource, "stats": values, "spells": abilities,
            "passive": {"name": _kit_text(passive.get("name")), "description": _description(passive)},
            "profile": {
                "range_band": "MELEE" if attack_range < 300 else "MID_RANGE" if attack_range < 525 else "LONG_RANGE",
                "resource": " ".join(resource.split()) or "Unknown",
                "ultimate_cooldown": abilities[3]["cooldown_burn"],
                "basic_cooldowns": {s["slot"]: s["cooldown_burn"] for s in abilities[:3]},
            },
        }
    if len({kit["key"] for kit in result.values()}) != len(result):
        raise CatalogError("DUPLICATE_CHAMPION_IDENTITY")
    if icons and len(icons) != 5 * len(result):
        raise CatalogError("INCOMPLETE_ABILITY_MANIFEST")
    return result


def ability_digest(data: bytes) -> str:
    digest = portrait_digest(data)
    if struct.unpack_from(">II", data, 16) != (64, 64):
        raise CatalogError("INVALID_ABILITY_DIMENSIONS")
    return digest


def portrait_digest(data: bytes) -> str:
    """Accept a bounded, non-interlaced PNG square with intact chunks and encoded scanlines."""
    if len(data) > PNG_LIMIT or not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise CatalogError("INVALID_PORTRAIT_PNG")
    offset = 8
    row_bytes = height = 0
    color = depth = 0
    palette = False
    data_started = data_ended = False
    compressed = bytearray()
    while offset + 12 <= len(data):
        size, kind = struct.unpack_from(">I4s", data, offset)
        if not re.fullmatch(b"[A-Za-z][A-Za-z][A-Z][A-Za-z]", kind):
            break
        start = offset + 8
        end = start + size
        if end + 4 > len(data) or zlib.crc32(data[offset + 4:end]) != struct.unpack_from(">I", data, end)[0]:
            break
        payload = data[start:end]
        if offset == 8:
            if kind != b"IHDR" or size != 13:
                break
            width, height, depth, color, compression, filtering, interlace = struct.unpack(">IIBBBBB", payload)
            depths = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8), 4: (8, 16), 6: (8, 16)}
            if (width != height or not 1 <= height <= 512 or depth not in depths.get(color, ())
                    or compression or filtering or interlace):
                break
            row_bytes = 1 + (width * depth * {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color] + 7) // 8
        elif kind == b"PLTE":
            if (palette or data_started or color in (0, 4) or size % 3 or not 3 <= size <= 768
                    or (color == 3 and size // 3 > 2**depth)):
                break
            palette = True
        elif kind == b"IDAT":
            if data_ended or (color == 3 and not palette):
                break
            data_started = True
            compressed.extend(payload)
        elif kind == b"IEND":
            if size != 0 or end + 4 != len(data):
                break
            expected = row_bytes * height
            stream = zlib.decompressobj()
            try:
                pixels = stream.decompress(compressed, expected + 1)
            except zlib.error as exc:
                raise CatalogError("INVALID_PORTRAIT_PNG") from exc
            if (len(pixels) == expected and stream.eof and not stream.unused_data
                    and all(pixels[i] <= 4 for i in range(0, expected, row_bytes))):
                return sha256(data).hexdigest()
            break
        elif kind[0] < 97:  # Unknown critical chunk or a second IHDR.
            break
        elif data_started:
            data_ended = True
        offset = end + 4
    raise CatalogError("INVALID_PORTRAIT_PNG")
