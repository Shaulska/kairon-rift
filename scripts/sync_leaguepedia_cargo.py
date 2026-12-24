#!/usr/bin/env python3
# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Rate-limited Leaguepedia Cargo API incremental sync CLI (Tier-1 major leagues only, CC BY-SA 3.0)."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "contracts/python")]

from rift_oracle.adapters.kb.leaguepedia_sync import (  # noqa: E402
    DEFAULT_CARGO_BASE_URL,
    LeaguepediaCargoClient,
    LeaguepediaRateLimitError,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="Output JSON path compatible with LeaguepediaAdapter.")
    parser.add_argument("--since", type=str, default=None, help="Incremental UTC ISO-8601 cursor (e.g. 2026-11-01T00:00:00Z).")
    parser.add_argument("--limit", type=int, default=200, help="Maximum admitted Tier-1 games to fetch (1..5000).")
    parser.add_argument("--page-size", type=int, default=100, help="Cargo API page size (1..500).")
    parser.add_argument(
        "--rate-limit-seconds",
        type=float,
        default=2.0,
        help="Delay between requests in seconds (default 2.0; minimum 1.0 for non-loopback hosts).",
    )
    parser.add_argument("--max-retries", type=int, default=3, help="Max retries on HTTP 429 (0..5).")
    parser.add_argument("--max-pages", type=int, default=50, help="Maximum Cargo API pages to fetch (1..500).")
    parser.add_argument("--timeout", type=float, default=15.0, help="Per-request timeout in seconds.")
    parser.add_argument(
        "--base-url",
        type=str,
        default=DEFAULT_CARGO_BASE_URL,
        help="Cargo API base URL (defaults to https://lol.fandom.com/api.php; loopback allowed for offline tests).",
    )
    args = parser.parse_args(argv)

    if args.out.is_symlink():
        print("Refusing to write to a symlink output path.", file=sys.stderr)
        return 2

    try:
        client = LeaguepediaCargoClient(
            base_url=args.base_url,
            rate_limit_seconds=args.rate_limit_seconds,
            timeout=args.timeout,
            max_retries=args.max_retries,
            max_pages=args.max_pages,
        )
        payload = client.sync(since_utc=args.since, limit=args.limit, page_size=args.page_size)
    except LeaguepediaRateLimitError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (ValueError, RuntimeError, OSError) as exc:
        print(f"Leaguepedia sync failed: {exc}", file=sys.stderr)
        return 1

    target = args.out.resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", encoding="utf-8", dir=target.parent, delete=False) as tmp:
        json.dump(payload, tmp, ensure_ascii=False, indent=2, sort_keys=True)
        tmp.write("\n")
        tmp_path = Path(tmp.name)
    os.chmod(tmp_path, 0o600)
    os.replace(tmp_path, target)

    print(
        json.dumps(
            {
                "status": "OK",
                "license_tag": payload["license_tag"],
                "admitted_count": payload["admitted_count"],
                "excluded_counts": payload["excluded_counts"],
                "pages_fetched": payload["pages_fetched"],
                "truncated_by_max_pages": payload["truncated_by_max_pages"],
                "since_utc": payload["since_utc"],
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
