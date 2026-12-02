"""Explicitly download Riot's complete base-game champion summary and versioned squares."""
from __future__ import annotations

import argparse
import json
import sqlite3

from rift_oracle.adapters.riot_catalog import CatalogError, refresh_catalog


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--locale", default="en_US", help="Data Dragon locale (default en_US)")
    parser.add_argument("--patch", help="Data Dragon MAJOR.MINOR to cache for historical reference")
    args = parser.parse_args(argv)
    try:
        catalog = refresh_catalog(locale=args.locale, patch=args.patch)
    except (CatalogError, OSError, sqlite3.Error) as exc:
        code = str(exc) if isinstance(exc, CatalogError) else "LOCAL_CACHE_UNAVAILABLE"
        print(json.dumps({"status": "failed", "reason": code}))
        return 1
    print(json.dumps({"status": catalog.status, "version": catalog.version, "locale": catalog.locale,
                      "checked_at": catalog.checked_at, "champions": len(catalog.champions),
                      "validated_squares": len(catalog.champions)}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
