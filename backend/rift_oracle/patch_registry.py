"""Update the hosted patch registry from the public League Data Dragon version index."""
from __future__ import annotations

import argparse
from datetime import UTC, datetime
import json
from pathlib import Path
import sqlite3
import time

from .adapters.riot_static import JSON_LIMIT, CatalogError, official_get, version_builds
from .ops_runner import OpsRunner


def published_builds(raw: bytes, year: int) -> list[str]:
    """Select one published build per patch for the supported calendar mapping."""
    patches: dict[tuple[int, int], str] = {}
    for build in version_builds(raw):
        major, minor, revision = map(int, build.split("."))
        if not 15 <= major <= 24 or 2010 + major > year:
            continue
        if not 1 <= minor <= 99:
            raise CatalogError("INVALID_PATCH_NUMBER")
        previous = patches.get((major, minor))
        if previous is None or revision > int(previous.rsplit(".", 1)[1]):
            patches[major, minor] = build
    if not patches:
        raise CatalogError("NO_SUPPORTED_SEASON")
    for major in {m for m, _ in patches}:
        minors = {n for m, n in patches if m == major}
        if minors != set(range(1, max(minors) + 1)):
            raise CatalogError("INCOMPLETE_SEASON")
    return [patches[key] for key in sorted(patches)]


def sync_registry(state_dir: Path) -> dict[str, object]:
    raw = official_get("/api/versions.json", JSON_LIMIT)
    now = datetime.now(UTC)
    builds = published_builds(raw, now.year)
    writer = OpsRunner(state_dir, mode="CONFIGURED").patch_analyzer
    writer.register_dragon_history(builds, observed_at_utc=now.isoformat())
    records = writer.list_regimes()
    active = next((r for r in records if r.status == "ACTIVE"), None)
    return {
        "checked_at": now.isoformat(), "patches": len(records),
        "latest_build": builds[-1], "latest_patch": records[0].reset_patch,
        "default_from_patch": active.reset_patch if active else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-dir", type=Path, required=True, help="Dedicated private registry directory")
    parser.add_argument("--watch", action="store_true", help="Refresh daily and retry failures after one hour")
    args = parser.parse_args()
    while True:
        try:
            result = sync_registry(args.state_dir)
            print(json.dumps(result), flush=True)
            success = True
        except (ValueError, OSError, sqlite3.Error) as exc:
            print(json.dumps({"status": "refresh failed", "error": type(exc).__name__}), flush=True)
            success = False
        if not args.watch:
            return 0 if success else 1
        time.sleep(86400 if success else 3600)


if __name__ == "__main__":
    raise SystemExit(main())
