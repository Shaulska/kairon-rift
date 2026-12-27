# Kairon Rift · Riot product review

## Review scope

Use the [production application packet](RIOT_PRODUCTION_APPLICATION_PACKET.md) for proposed answers, the local recording and the owner rollout. The public competitive Free Tier supports manual squad preparation, ban rehearsal, Draft Forge, Meta and Matchups. Staff workspaces require a separate sign-in. The demo overlay locks Riot player sync off. No development or personal credential belongs on this host.

## Public pages

The [tour](https://kairon-rift.com/overview/), [privacy policy](https://kairon-rift.com/privacy/) and [terms of service](https://kairon-rift.com/terms/) are standalone Vite entries. They require neither a workspace session nor a player API call. The public practice example runs in memory and uses a fictional two-week record. The operator approved the contact listed in NOTICE. Review these notices if the audience, processor, location, retention practice, support contact or product changes. They are specific to this deployment and have not received an independent legal review.

After the owner deploys the reviewed release with `RIFT_PUBLIC_FREE_TIER=1`, check the HTTPS origin. The script checks the anonymous Clash and Meta landing, `/?signin=1`, invitation and recovery tabs, the tour and both notices with and without JavaScript. It rejects external requests, application API calls from the information pages, broken responses and anonymous access to individual practice. Set RIFT_BROWSER_EXECUTABLE if Playwright needs a system Chrome executable.

```bash
npm run build --prefix frontend
node scripts/check_riot_review.mjs https://kairon-rift.com
```

Check sign-in under a separate authorized test session. In Meta & Intel open Pro SoloQ & Scrims, launch the fictional practice example in a separate tab, switch champions and open the follow-up. Check that the original session still works and sign out. Do not share staff credentials in review notes.

## Site verification

Read the [Riot FAQ](https://developer.riotgames.com/docs/faqs) and [ownership verification procedure](https://developer.riotgames.com/how-to-verify-site.html). A production application and acceptance of any terms require the owner's separate decision.

1. Leave KAIRON_RIOT_SITE_VERIFICATION unset until the portal supplies a site proof for this hostname.
2. Set it only on the deployment host to the exact public challenge. Never use an API credential. The handler accepts one line of up to 256 ASCII letters, digits, period, underscore, hyphen or equals characters. It rejects values containing the usual Riot API key prefix. If Riot issues a different format, review the handler before use.
3. Recreate only the API container with the demo Compose overlay. Wait for readiness and reload nginx if its upstream address changed.
4. Confirm that https://kairon-rift.com/riot.txt returns only the challenge with a plain-text content type and no caching. Complete the portal check. Remove the value and repeat step 3. Confirm that the path returns HTTP 404. Do not save the challenge in source control or receipts.

## Own-team verification

The [adapter](../backend/rift_oracle/adapters/kb/riot_team_sync.py) follows the consenting player's own team only. A coach or analyst attests to explicit consent. This prototype cannot authenticate the player through Riot or independently verify the relationship. Keep production sync off pending Riot approval, ownership verification and revocation. The local [CLI](../scripts/verify_clash_riot_sync.py) uses the owner's own ID and prints aggregate counts. Never include credentials or identifiers in review evidence.

Use the [HTTP contract](FIRST_SLICE_API.md#own-team-riot-links) to check role access, cooldown and removal. Test two isolated teams with [fictional data](../tests/backend/test_wf160_riot_clash_sync.py). Confirm that unlink still works with imports disabled and that the private cache never enters stage aggregates, backups or restore. For emailed withdrawal requests, verify the requester and team privately, remove the appropriate link and confirm the team list without retaining a new copy of player data.

## Player data boundary

In HOSTED_TEAM, GET /v1/soloq/signals still checks authentication, workspace access and query syntax. Its unconfigured result never reads the shared practice store. Filtering by team cannot grant access. The stage matchup lookup skips practice references, including item and rune summaries. This is a hosted-wide restriction. No per-player authorization mechanism is claimed. Offline fixtures and team-private scrims retain their existing behavior.

Before enabling any real ranked pilot, get Riot's decision on the [League use case](https://developer.riotgames.com/docs/lol#game-policy). Confirm account ownership and explicit player sharing, enforce team grants on every read path, exclude unidentified aliases, limit data storage, process removal requests and revocations, and verify isolation with two teams. Check whether Riot Sign On is required. Document a retention schedule and deletion procedure for both the primary data and backups. Use a separate server-side import process. Keep opponent-level player data disabled unless explicitly authorized.
