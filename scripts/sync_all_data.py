#!/usr/bin/env python3
"""Opt-in refresh of local coaching data sources; never runs from an HTTP request."""
from __future__ import annotations

import argparse
from datetime import UTC, datetime, timedelta
import csv
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "contracts/python"), str(ROOT)]

from rift_oracle.adapters.kb.ddragon_structural import Catalog
from rift_oracle.adapters.kb.leaguepedia import LeaguepediaAdapter
from rift_oracle.adapters.kb.leaguepedia_scouting import game_numbered_rows, scouting_payload
from rift_oracle.adapters.kb.leaguepedia_sync import (
    DEFAULT_CARGO_BASE_URL, LeaguepediaCargoClient, normalize_cargo_row,
)
from rift_oracle.adapters.kb.oracles_elixir import OraclesElixirAdapter
from rift_oracle.adapters.kb.riot_soloq import RiotSoloqAdapter
from rift_oracle.adapters.riot_catalog import CatalogError, read_catalog, refresh_catalog
from rift_oracle.adapters.riot_static import JSON_LIMIT, champion_rows, newest_build, official_get
from rift_oracle.kb_store import build_kb
from rift_oracle.patch_regimes import normalize_source_patch, parse_patch_version
from scripts.build_stage02_scouting_store import build_scouting_store

DEFAULT_DATA_DIR = ROOT.parent / "kairon-local-data"
DEFAULT_GRID_STARTER = ROOT.parent / "stl-hackathon-2026-grid-starter"
RECENT_OVERLAP = timedelta(days=14)


def _progress(message: str) -> None:
    print(f"[sync] {message}", file=sys.stderr, flush=True)


def _atomic_json(path: Path, payload: Any) -> None:
    _assert_external_output(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    _assert_external_output(path)
    os.chmod(path.parent, 0o700)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    temp = Path(temp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, sort_keys=True, indent=2)
            handle.write("\n")
        temp.chmod(0o600)
        os.replace(temp, path)
    except Exception:
        temp.unlink(missing_ok=True)
        raise


def _atomic_bytes(path: Path, data: bytes) -> None:
    _assert_external_output(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    _assert_external_output(path)
    os.chmod(path.parent, 0o700)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    temp = Path(temp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        temp.chmod(0o600)
        os.replace(temp, path)
    except Exception:
        temp.unlink(missing_ok=True)
        raise


def _assert_external_output(path: Path) -> Path:
    if path.is_symlink():
        raise ValueError(f"Refusing to write through symlink: {path.name}")
    resolved = path.resolve()
    if resolved == ROOT or resolved.is_relative_to(ROOT):
        raise ValueError("Generated data must remain outside the Git repository.")
    return resolved


def _outside_repository(path: Path) -> Path:
    resolved = path.resolve()
    if resolved == ROOT or resolved.is_relative_to(ROOT):
        raise ValueError("Local data directory must be outside the Git repository.")
    return resolved


def _load_cargo_cache(path: Path) -> tuple[list[dict[str, Any]], str | None]:
    if not path.is_file():
        return [], None
    payload = json.loads(path.read_text(encoding="utf-8"))
    records = payload.get("records") if isinstance(payload, dict) else None
    if not isinstance(records, list):
        raise ValueError("Local Leaguepedia cache has an invalid shape.")
    synced_at = payload.get("synced_at_utc") if isinstance(payload, dict) else None
    return [record for record in records if isinstance(record, dict)], str(synced_at) if synced_at else None


def _date(value: Any) -> datetime | None:
    if not value:
        return None
    raw = str(value).strip().replace(" ", "T", 1).replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _cargo_since(records: list[dict[str, Any]], initial_since: str | None = None) -> str | None:
    dates = [
        value for row in records
        if (value := _date(row.get("DateTime UTC") or row.get("DateTime_UTC"))) is not None
    ]
    if not dates:
        return initial_since
    return (max(dates) - RECENT_OVERLAP).isoformat().replace("+00:00", "Z")


def _cargo_content(record: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in record.items() if not key.startswith("_kairon_")}


def _merge_cargo_records(
    cached: list[dict[str, Any]], incoming: list[dict[str, Any]], received_at: str,
) -> tuple[list[dict[str, Any]], int, int]:
    merged = {str(row["GameId"]): row for row in cached if row.get("GameId")}
    new_records = 0
    corrections_detected = 0
    for row in incoming:
        game_id = str(row.get("GameId") or "")
        if not game_id:
            continue
        previous = merged.get(game_id)
        if previous is None:
            row["_kairon_retrieved_at_utc"] = received_at
            merged[game_id] = row
            new_records += 1
        elif _cargo_content(previous) != _cargo_content(row):
            corrections_detected += 1
        # An unchanged row keeps the exact content and receipt time first shown locally.
    records = sorted(
        merged.values(),
        key=lambda row: (
            _date(row.get("DateTime UTC") or row.get("DateTime_UTC")) or datetime.min.replace(tzinfo=UTC),
            str(row.get("GameId") or ""),
        ),
    )
    return records, new_records, corrections_detected


def _refresh_cargo(args: argparse.Namespace, data_dir: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    cache_path = data_dir / "leaguepedia" / "cargo_cache.json"
    cached, cached_sync_time = _load_cargo_cache(cache_path)
    fallback_received_at = _date(cached_sync_time) or datetime.now(UTC)
    fallback_received_wire = fallback_received_at.isoformat().replace("+00:00", "Z")
    for row in cached:
        if _date(row.get("_kairon_retrieved_at_utc")) is None:
            row["_kairon_retrieved_at_utc"] = fallback_received_wire
    result: dict[str, Any] = {"status": "FAILED", "cached_records": len(cached)}
    try:
        client = LeaguepediaCargoClient(
            base_url=args.leaguepedia_url,
            rate_limit_seconds=args.rate_limit_seconds,
            max_pages=args.max_pages,
        )
        initial_since = args.leaguepedia_since or datetime.now(UTC).replace(
            month=1, day=1, hour=0, minute=0, second=0, microsecond=0,
        ).isoformat().replace("+00:00", "Z")
        since_utc = _cargo_since(cached, initial_since)
        response = client.sync(
            limit=args.leaguepedia_limit,
            page_size=args.page_size,
            since_utc=since_utc,
        )
        if response["truncated_by_max_pages"]:
            raise RuntimeError("Leaguepedia result reached the configured page bound; retaining previous cache.")
        received_at = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        incoming = [normalize_cargo_row(item.get("title", item)) for item in response["cargoquery"]]
        records, new_records, corrections_detected = _merge_cargo_records(cached, incoming, received_at)
        if not records:
            raise RuntimeError("Leaguepedia returned no complete match records; retaining previous cache.")
        _atomic_json(cache_path, {
            "schema_version": "1.0",
            "source": "Leaguepedia Cargo API",
            "license": "CC BY-SA 3.0",
            "availability_basis": "First successful local sync receipt; provider publication time is not exposed",
            "synced_at_utc": received_at,
            "records": records,
        })
        result = {
            "status": "OK",
            "received_records": len(incoming),
            "new_records": new_records,
            "cached_records": len(records),
            "pages_fetched": response["pages_fetched"],
            "since_utc": since_utc,
            "received_at_utc": received_at,
            "corrections_detected": corrections_detected,
        }
        return records, result
    except Exception as exc:
        result["reason"] = str(exc)
        return cached, result


def _csv_files(directory: Path) -> list[Path]:
    if not directory.is_dir():
        return []
    _outside_repository(directory)
    return sorted(path for path in directory.rglob("*.csv") if path.is_file() and not path.is_symlink())


def _source_patches(cargo_rows: list[dict[str, Any]], csv_paths: list[Path], soloq_path: Path | None) -> set[str]:
    patches: set[str] = set()
    for row in cargo_rows:
        raw = str(row.get("Patch") or "").strip()
        if raw:
            patches.add(normalize_source_patch(raw))
    for path in csv_paths:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                raw = str(row.get("patch") or row.get("Patch") or "").strip()
                if raw:
                    patches.add(normalize_source_patch(raw))
    if soloq_path and soloq_path.is_file():
        payload = json.loads(soloq_path.read_text(encoding="utf-8-sig"))
        for match in payload.get("matches", []):
            version = str((match.get("info") or {}).get("gameVersion") or "")
            if version:
                patches.add(normalize_source_patch(".".join(version.split(".")[:2])))
    return patches


def _ddragon_patch(normalized: str) -> str:
    major, minor = parse_patch_version(normalized)
    if 25 <= major <= 34:
        major -= 10
    return f"{major}.{minor}"


def _refresh_editions(data_dir: Path, patches: set[str], locale: str) -> tuple[list[Path], dict[str, Any]]:
    editions_dir = data_dir / "riot" / "editions"
    paths: dict[str, Path] = {}
    status: dict[str, Any] = {"status": "OK", "patches": []}
    versions: bytes | None = None
    current_patch: str | None = None
    current_build: str | None = None
    try:
        versions = official_get("/api/versions.json", JSON_LIMIT)
        current_build = newest_build(versions, None)
        current_patch = normalize_source_patch(".".join(current_build.split(".")[:2]))
        patches.add(current_patch)
    except (CatalogError, OSError) as exc:
        status["status"] = "STALE_OR_OFFLINE"
        status["reason"] = str(exc)

    unavailable: list[str] = []
    for patch in sorted(patches):
        path = editions_dir / patch / locale / "champion.json"
        valid_cached = False
        if path.is_file() and not path.is_symlink():
            try:
                existing = json.loads(path.read_text(encoding="utf-8-sig"))
                existing_build = str(existing.get("version") or "")
                champion_rows(path.read_bytes(), existing_build)
                valid_cached = normalize_source_patch(existing_build) == patch
            except (OSError, ValueError, TypeError):
                valid_cached = False
        upstream_patch = _ddragon_patch(patch)
        build = None
        if versions is not None:
            try:
                build = newest_build(versions, upstream_patch)
            except CatalogError:
                pass
        if build and not valid_cached:
            try:
                data = official_get(f"/cdn/{build}/data/{locale}/champion.json", JSON_LIMIT)
                champion_rows(data, build)
                _atomic_bytes(path, data)
                valid_cached = True
            except (CatalogError, OSError, ValueError):
                valid_cached = False
        if not valid_cached:
            unavailable.append(patch)
        else:
            paths[patch] = path

    try:
        catalog_path = data_dir / "riot" / "catalog.sqlite3"
        _assert_external_output(catalog_path)
        current_view = read_catalog(catalog_path, locale=locale)
        if current_view.status == "ready" and current_build and current_view.version == current_build:
            status["current_catalog"] = "READY_CACHED"
            status["current_version"] = current_view.version
        else:
            refresh_result = refresh_catalog(catalog_path, locale=locale)
            status["current_catalog"] = refresh_result.status
            status["current_version"] = refresh_result.version
    except (CatalogError, OSError, ValueError) as exc:
        status["current_catalog"] = "STALE_OR_OFFLINE"
        status["current_catalog_reason"] = str(exc)

    if unavailable:
        status["status"] = "INCOMPLETE"
        status["unavailable_patches"] = unavailable
    status["patches"] = sorted(paths)
    return list(paths.values()), status


def _sync_soloq(args: argparse.Namespace, data_dir: Path) -> tuple[Path | None, Path | None, dict[str, Any]]:
    output = data_dir / "soloq" / "matches.json"
    roster_out = data_dir / "soloq" / "roster.json"
    _assert_external_output(output)
    _assert_external_output(roster_out)
    roster = args.soloq_roster or (Path(os.environ["RIFT_RIOT_SOLOQ_ROSTER"]) if os.environ.get("RIFT_RIOT_SOLOQ_ROSTER") else None)
    has_cache = output.is_file() and roster_out.is_file()
    result = {"status": "SKIPPED", "reason": "optional SoloQ sync not configured"}
    if roster is not None:
        try:
            roster = _outside_repository(roster)
        except ValueError:
            failure = {"status": "FAILED", "reason": "SoloQ roster must remain outside the repository"}
            if has_cache:
                failure["cache"] = "USING_PREVIOUS"
                return roster_out, output, failure
            return None, None, failure
    if roster is not None and roster.is_file() and os.environ.get("RIFT_RIOT_API_KEY", "").strip():
        command = [
            sys.executable, str(ROOT / "scripts" / "sync_soloq.py"),
            "--accounts", str(roster), "--out", str(output), "--roster-out", str(roster_out),
            "--count", str(args.soloq_count),
        ]
        try:
            completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=1800, check=False)
            if completed.returncode == 0:
                summary = json.loads(completed.stdout.strip().splitlines()[-1])
                result = {"status": "OK", "matches_fetched": summary.get("matches_fetched", 0), "accounts": summary.get("synced_accounts_count", 0)}
            else:
                result = {"status": "FAILED", "reason": f"SoloQ sync exited {completed.returncode}"}
        except (OSError, subprocess.TimeoutExpired, ValueError, IndexError):
            result = {"status": "FAILED", "reason": "SoloQ sync failed; retaining previous cache"}
    elif roster is not None and not roster.is_file():
        result = {"status": "SKIPPED", "reason": "roster file not found"}
    elif roster is not None:
        result = {"status": "SKIPPED", "reason": "RIFT_RIOT_API_KEY is not configured"}

    if result["status"] == "FAILED" and has_cache:
        result["cache"] = "USING_PREVIOUS"
    if not has_cache and result["status"] != "OK":
        return None, None, result
    return roster_out, output, result


def _grid_inputs(data_dir: Path, starter: Path) -> tuple[Path | None, Path | None, Path | None]:
    scouting_candidates = (
        data_dir / "scouting_stage02.sqlite",
        starter / "kairon-stage01-v016" / "scouting_stage02.sqlite",
    )
    m02_candidates = (
        data_dir / "kr-grid-02-frozen",
        starter / "kairon-stage01-v016" / "kr-grid-02-frozen",
        starter / "kr-grid-02-frozen",
    )
    scouting = next((path.resolve() for path in scouting_candidates if _is_grid_scouting_store(path)), None)
    m02 = next((path.resolve() for path in m02_candidates if (path / "frozen_manifest.json").is_file()), None)
    source = starter.resolve() if starter.is_dir() else None
    return scouting, m02, source


def _is_grid_scouting_store(path: Path) -> bool:
    if not path.is_file() or path.is_symlink():
        return False
    try:
        with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=1) as conn:
            rows = dict(conn.execute("SELECT key, value FROM meta WHERE key IN ('source_mode', 'source_commit')"))
        return rows.get("source_mode", "LOCAL_GRID_ARCHIVE") == "LOCAL_GRID_ARCHIVE" and bool(rows.get("source_commit"))
    except sqlite3.Error:
        return False


def _build_local_databases(
    args: argparse.Namespace,
    data_dir: Path,
    cargo_rows: list[dict[str, Any]],
    cargo_status: dict[str, Any],
    soloq_roster: Path | None,
    soloq_matches: Path | None,
    grid_scouting_path: Path | None,
) -> dict[str, Any]:
    csv_paths = _csv_files(args.oracle_dir or data_dir / "oracles_elixir")
    numbered_rows = game_numbered_rows(cargo_rows)
    cargo_adapter_path = data_dir / "leaguepedia" / "adapter.json"
    _atomic_json(cargo_adapter_path, {"cargoquery": [{"title": row} for row in numbered_rows]})

    tier1_path = data_dir / "tier1_kb.sqlite"
    _assert_external_output(tier1_path)
    available_sources: list[Any] = []
    if numbered_rows:
        available_sources.append(LeaguepediaAdapter(cargo_adapter_path))
    if csv_paths:
        available_sources.append(OraclesElixirAdapter(csv_paths))
    soloq_adapter = RiotSoloqAdapter(soloq_roster, soloq_matches) if soloq_roster and soloq_matches else None

    tier1_result = None
    patches = _source_patches(cargo_rows, csv_paths, soloq_matches)
    _progress(f"Refreshing Data Dragon editions for {len(patches)} observed patches and the current catalog")
    edition_paths, edition_status = _refresh_editions(data_dir, patches, args.locale)
    _progress(f"Data Dragon: {edition_status.get('status')}")
    if available_sources or soloq_adapter:
        if not patches:
            raise ValueError("No valid source patch versions were found; retaining previous Tier-1 KB.")
        catalog = Catalog(edition_paths)
        missing = sorted(patches - set(catalog.builds))
        if missing:
            raise ValueError(f"Data Dragon editions unavailable for source patches: {', '.join(missing)}")
        _progress("Building Tier-1 KB")
        tier1_result = build_kb(
            tier1_path,
            catalog,
            available_sources,
            soloq=soloq_adapter,
        )
        _progress("Tier-1 KB committed")

    if cargo_rows and grid_scouting_path is None:
        scouting_input = scouting_payload(numbered_rows, catalog=catalog)
        if not scouting_input["series"]:
            raise ValueError("Leaguepedia rows could not form any complete source-labelled scouting series.")
        scouting_payload_path = data_dir / "leaguepedia" / "scouting_payload.json"
        _atomic_json(scouting_payload_path, scouting_input)
        _assert_external_output(data_dir / "scouting_stage02.sqlite")
        _progress(f"Building Leaguepedia scouting store from {len(numbered_rows)} source rows")
        stage02_result = build_scouting_store(
            scouting_payload_path,
            data_dir / "scouting_stage02.sqlite",
            expected_commit=None,
        )
        _progress("Leaguepedia scouting store committed")
    else:
        stage02_result = None

    result: dict[str, Any] = {
        "tier1_kb": {"status": "OK" if tier1_result else "UNCHANGED", "build": tier1_result},
        "scouting_db": {
            "status": "GRID_ARCHIVE_PRESERVED" if grid_scouting_path else "OK" if stage02_result else "UNCHANGED",
            "path": str(grid_scouting_path) if grid_scouting_path else None,
            "build": stage02_result,
        },
        "data_dragon_editions": edition_status,
        "oracles_elixir_csvs": len(csv_paths),
        "leaguepedia_cache": cargo_status,
    }
    return result


def run_once(args: argparse.Namespace) -> dict[str, Any]:
    data_dir = _outside_repository(args.data_dir)
    data_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(data_dir, 0o700)
    _progress("Refreshing Leaguepedia Cargo archive")
    cargo_rows, cargo_status = _refresh_cargo(args, data_dir)
    _progress(f"Leaguepedia: {cargo_status.get('status')} ({len(cargo_rows)} cached rows)")
    _progress("Checking optional Riot SoloQ source")
    soloq_roster, soloq_matches, soloq_status = _sync_soloq(args, data_dir)
    _progress(f"SoloQ: {soloq_status.get('status')}")
    starter = args.grid_starter or DEFAULT_GRID_STARTER
    scouting_db, m02_dir, source_root = _grid_inputs(data_dir, starter)
    build_result: dict[str, Any]
    try:
        _progress("Building local Data Dragon, scouting, and Tier-1 stores")
        build_result = _build_local_databases(
            args, data_dir, cargo_rows, cargo_status, soloq_roster, soloq_matches, scouting_db,
        )
    except Exception as exc:
        build_result = {"status": "FAILED", "reason": str(exc), "previous_databases_retained": True}
    _progress(f"Local build: {build_result.get('status', 'OK')}")
    summary = {
        "data_dir": str(data_dir),
        "leaguepedia": cargo_status,
        "soloq": soloq_status,
        "local_grid": {
            "scouting_db": str(scouting_db) if scouting_db else None,
            "m02_frozen_dir": str(m02_dir) if m02_dir else None,
            "source_root": str(source_root) if source_root else None,
        },
        "build": build_result,
    }
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return summary


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR, help="Private local output root outside the repository.")
    parser.add_argument("--once", action="store_true", help="Run exactly once (default; suitable for cron or launchd).")
    parser.add_argument("--leaguepedia-url", default=DEFAULT_CARGO_BASE_URL)
    parser.add_argument("--leaguepedia-limit", type=int, default=5000)
    parser.add_argument("--leaguepedia-since", help="Optional initial UTC lower bound; otherwise a first sync starts on January 1 of the current UTC year.")
    parser.add_argument("--page-size", type=int, default=50)
    parser.add_argument("--max-pages", type=int, default=100)
    parser.add_argument("--rate-limit-seconds", type=float, default=2.0)
    parser.add_argument("--locale", default="en_US")
    parser.add_argument("--oracle-dir", type=Path, help="Local Oracle's Elixir CSV drop folder; never downloaded automatically.")
    parser.add_argument("--soloq-roster", type=Path, help="Optional local Riot account manifest (RIFT_RIOT_API_KEY is read from the environment).")
    parser.add_argument("--soloq-count", type=int, default=20)
    parser.add_argument("--grid-starter", type=Path, default=DEFAULT_GRID_STARTER)
    args = parser.parse_args(argv)
    if not 1 <= args.leaguepedia_limit <= 5000 or not 1 <= args.page_size <= 500 or not 1 <= args.max_pages <= 500:
        parser.error("Leaguepedia bounds are invalid")
    if args.rate_limit_seconds < 1.0 or not 1 <= args.soloq_count <= 100:
        parser.error("Rate limit must be at least 1.0 seconds and SoloQ count must be between 1 and 100")
    if args.leaguepedia_since and _date(args.leaguepedia_since) is None:
        parser.error("--leaguepedia-since must be an ISO-8601 timestamp")
    for path, label in ((args.oracle_dir, "--oracle-dir"), (args.soloq_roster, "--soloq-roster"), (args.grid_starter, "--grid-starter")):
        if path is not None:
            try:
                _outside_repository(path)
            except ValueError as exc:
                parser.error(f"{label}: {exc}")
    return args


def main(argv: list[str] | None = None) -> int:
    os.umask(0o077)
    args = parse_args(argv)
    summary = run_once(args)
    failed = (
        summary["build"].get("status") == "FAILED"
        or summary["leaguepedia"].get("status") == "FAILED"
        or summary["leaguepedia"].get("corrections_detected", 0) > 0
        or summary["soloq"].get("status") == "FAILED"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())