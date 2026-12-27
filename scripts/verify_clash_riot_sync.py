# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Owner-run loopback rehearsal preflight. No storage, credentials or player IDs in output."""
import argparse
import json
from pathlib import Path

from rift_oracle.adapters.kb.riot_soloq import RiotRateLimitError
from rift_oracle.adapters.kb.riot_team_sync import REGIONS, RiotTeamSyncClient
from rift_oracle.adapters.riot_catalog import DEFAULT_CACHE
from rift_oracle.clash_sync_models import RiotClashLinkSyncRequest


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--riot-id", required=True, metavar="Name#TAG")
    parser.add_argument("--platform", choices=REGIONS, required=True)
    parser.add_argument("--consent-confirmed", action="store_true", required=True)
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CACHE)
    args = parser.parse_args()
    try:
        name, tag = args.riot_id.split("#")
        body = RiotClashLinkSyncRequest(role="TOP", platform=args.platform, game_name=name, tag_line=tag,
                                        consent_confirmed=args.consent_confirmed, consent_scope="OWN_TEAM_PREP")
        client = RiotTeamSyncClient(timeout=60)
        account = client.resolve_account(body.game_name, body.tag_line, body.platform)
        summary = client.pool_summary(account["puuid"], body.platform, args.catalog)
    except RiotRateLimitError as exc:
        parser.exit(1, f"Rate limited. Retry after {exc.retry_after} seconds.\n")
    except Exception:
        parser.exit(1, "Unable to verify. Check server environment, catalog, platform and Riot ID.\n")
    print(json.dumps(dict(source=summary.source, queues=summary.queues_included, window_days=summary.window_days,
                          matches=summary.matches_sampled, champions=len(summary.champions),
                          unresolved=summary.unresolved_champions, active_team=summary.active_clash_team is not None,
                          upcoming_phases=len(summary.tournaments), status=summary.predictive_model_status), indent=2))


if __name__ == "__main__":
    main()
