#!/usr/bin/env python3
# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Targeted opponent/roster SoloQ sync CLI reusing RiotMatchV5Client (env-only RIFT_RIOT_API_KEY)."""
from __future__ import annotations

import argparse
from datetime import UTC, datetime
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "contracts/python")]

from rift_oracle.adapters.kb.models import exclusion  # noqa: E402
from rift_oracle.adapters.kb.riot_soloq import RiotMatchV5Client, RiotRateLimitError  # noqa: E402
from rift_oracle.kb_models import LEAGUES  # noqa: E402

_REGION_TO_ROUTING = {
    "KR": "asia",
    "JP": "asia",
    "EUW": "europe",
    "EUNE": "europe",
    "TR": "europe",
    "RU": "europe",
    "NA": "americas",
    "BR": "americas",
    "LA1": "americas",
    "LA2": "americas",
    "OC": "sea",
    "PH": "sea",
    "SG": "sea",
    "TH": "sea",
    "TW": "sea",
    "VN": "sea",
}


def _routing_for_account(account: dict[str, Any], default_routing: str) -> str:
    explicit = str(account.get("regional_routing") or "").strip().lower()
    if explicit in ("americas", "asia", "europe", "sea"):
        return explicit
    region = str(account.get("region") or "").strip().upper()
    return _REGION_TO_ROUTING.get(region, default_routing)


def _matches_team(account: dict[str, Any], target_team: str | None) -> bool:
    if not target_team:
        return True
    needle = target_team.strip().casefold()
    candidates = [
        str(account.get("team_id") or "").strip().casefold(),
        str(account.get("team_name") or "").strip().casefold(),
    ]
    return needle in candidates


def _resolve_riot_id(account: dict[str, Any]) -> tuple[str, str] | None:
    game_name = str(account.get("game_name") or "").strip()
    tag_line = str(account.get("tag_line") or "").strip()
    if game_name and tag_line:
        return game_name, tag_line
    riot_id = str(account.get("riot_id") or "").strip()
    if "#" in riot_id:
        name, tag = riot_id.split("#", 1)
        if name.strip() and tag.strip():
            return name.strip(), tag.strip()
    return None


def _write_json_atomic(path: Path, payload: Any) -> None:
    target = path.resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", encoding="utf-8", dir=target.parent, delete=False) as tmp:
        json.dump(payload, tmp, ensure_ascii=False, indent=2, sort_keys=True)
        tmp.write("\n")
        tmp_path = Path(tmp.name)
    os.chmod(tmp_path, 0o600)
    os.replace(tmp_path, target)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--accounts", type=Path, required=True, help="Path to local Tier-1 player account manifest JSON.")
    parser.add_argument("--team", type=str, default=None, help="Case-insensitive team_id or team_name filter.")
    parser.add_argument("--count", type=int, default=20, help="Match IDs per targeted player (1..100, queue=420).")
    parser.add_argument("--out", type=Path, required=True, help="Output SoloQ matches JSON path for RiotSoloqAdapter.")
    parser.add_argument("--roster-out", type=Path, default=None, help="Optional output path for resolved roster JSON.")
    parser.add_argument(
        "--regional-routing",
        choices=("americas", "asia", "europe", "sea"),
        default="asia",
        help="Default Riot Match-V5 regional routing.",
    )
    parser.add_argument(
        "--base-url",
        type=str,
        default=None,
        help="Optional loopback base URL override for deterministic offline tests.",
    )
    args = parser.parse_args(argv)

    if not 1 <= args.count <= 100:
        print("--count must be between 1 and 100.", file=sys.stderr)
        return 2
    if args.out.is_symlink() or (args.roster_out and args.roster_out.is_symlink()):
        print("Refusing to write to a symlink output path.", file=sys.stderr)
        return 2

    api_key = os.environ.get("RIFT_RIOT_API_KEY", "").strip()
    if not api_key:
        print("RIFT_RIOT_API_KEY environment variable is required.", file=sys.stderr)
        return 2

    try:
        raw_manifest = json.loads(args.accounts.read_text(encoding="utf-8-sig"))
        accounts_list = raw_manifest["accounts"] if isinstance(raw_manifest, dict) else raw_manifest
        if not isinstance(accounts_list, list):
            raise ValueError("Accounts manifest must be a JSON list or an object containing an 'accounts' list.")
    except (OSError, ValueError, KeyError) as exc:
        print(f"Failed to read accounts manifest: {exc}", file=sys.stderr)
        return 1

    targeted: list[dict[str, Any]] = []
    skipped_non_tier1 = 0
    for item in accounts_list:
        if not isinstance(item, dict):
            continue
        league = str(item.get("league") or "").strip().upper()
        if exclusion(league):
            skipped_non_tier1 += 1
            continue
        if not _matches_team(item, args.team):
            continue
        targeted.append(dict(item))

    clients: dict[str, RiotMatchV5Client] = {}

    def client_for(routing: str) -> RiotMatchV5Client:
        if routing not in clients:
            clients[routing] = RiotMatchV5Client(
                api_key=api_key,
                regional_routing=routing,
                base_url=args.base_url,
            )
        return clients[routing]

    resolved_accounts: list[dict[str, Any]] = []
    fetched_matches: dict[str, dict[str, Any]] = {}

    try:
        for account in targeted:
            routing = _routing_for_account(account, args.regional_routing)
            client = client_for(routing)
            puuid = str(account.get("provider_puuid") or "").strip()
            if not puuid:
                riot_id = _resolve_riot_id(account)
                if riot_id is None:
                    raise ValueError(
                        f"Account {account.get('pro_player_id', 'unknown')} has neither provider_puuid nor game_name/tag_line."
                    )
                puuid = client.resolve_account_puuid(riot_id[0], riot_id[1], regional_routing=routing)
                account["provider_puuid"] = puuid
            resolved_accounts.append(account)
            match_ids = client.list_match_ids(puuid, queue=420, count=args.count)
            for mid in match_ids:
                if mid in fetched_matches:
                    continue
                fetched_matches[mid] = client.fetch_match(mid)
    except RiotRateLimitError as exc:
        print(f"Riot API rate limited (Retry-After={exc.retry_after}s). Retry later.", file=sys.stderr)
        return 2
    except (ValueError, RuntimeError) as exc:
        print(f"SoloQ sync failed: {exc}", file=sys.stderr)
        return 1

    output_payload = {
        "source_cohort": "PRO_PLAYER_SOLOQ",
        "evidence_basis": "SOLOQ_EARLY_SIGNAL",
        "riot_product_registration_status": "NOT_VERIFIED_PRODUCTION_KEY_REQUIRED",
        "cohort_exclusion_policy": "TIER1_MAJOR_ONLY",
        "admitted_leagues": list(LEAGUES),
        "synced_at_utc": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "target_team": args.team,
        "synced_accounts_count": len(resolved_accounts),
        "matches": [fetched_matches[mid] for mid in sorted(fetched_matches)],
    }
    _write_json_atomic(args.out, output_payload)
    if args.roster_out is not None:
        _write_json_atomic(args.roster_out, {"accounts": resolved_accounts})

    print(
        json.dumps(
            {
                "status": "OK",
                "source_cohort": "PRO_PLAYER_SOLOQ",
                "riot_product_registration_status": "NOT_VERIFIED_PRODUCTION_KEY_REQUIRED",
                "target_team": args.team,
                "synced_accounts_count": len(resolved_accounts),
                "skipped_non_tier1": skipped_non_tier1,
                "matches_fetched": len(fetched_matches),
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
