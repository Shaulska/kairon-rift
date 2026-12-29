"""Explicitly download Riot's complete base-game champion summary, kits and versioned squares."""
from __future__ import annotations

import argparse
import json
import sqlite3

from rift_oracle.adapters.riot_catalog import DEFAULT_CACHE, CatalogError, refresh_catalog, validated_kit_count


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--locale", default="en_US", help="Data Dragon locale (default en_US)")
    parser.add_argument("--patch", help="Data Dragon MAJOR.MINOR to cache for historical reference")
    parser.add_argument("--require-kits", action="store_true", help="Fail if the full champion file is unavailable")
    parser.add_argument("--skip-icons", action="store_true", help="Skip ability images and retain cached icons")
    args = parser.parse_args(argv)
    try:
        catalog = refresh_catalog(DEFAULT_CACHE, locale=args.locale, patch=args.patch,
                                  require_kits=args.require_kits, include_icons=False if args.skip_icons else None)
        kits = validated_kit_count(DEFAULT_CACHE, catalog)
        with sqlite3.connect(DEFAULT_CACHE) as db:
            slots, = db.execute("""SELECT count(*) FROM ability_refs JOIN ability_icons USING(version, kind, filename)
                                  WHERE version=? AND locale=?""", (catalog.version, catalog.locale)).fetchone()
    except (CatalogError, OSError, sqlite3.Error) as exc:
        code = str(exc) if isinstance(exc, CatalogError) else "LOCAL_CACHE_UNAVAILABLE"
        print(json.dumps({"status": "failed", "reason": code}))
        return 1
    print(json.dumps({"status": catalog.status, "version": catalog.version, "locale": catalog.locale,
                      "checked_at": catalog.checked_at, "champions": len(catalog.champions),
                      "validated_squares": len(catalog.champions), "validated_kits": kits,
                      "cached_ability_slots": slots}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
