# Kairon Rift · League of Legends Production API application

Owner review draft updated for WF-190, 29 December 2026. Use the application answers after verifying the merged public release. The production application, ownership challenge, RSO client, live integration and independent legal review are pending.

## Application fields

| Field | Answer |
|---|---|
| Product | Kairon Rift |
| Game | League of Legends |
| Operator | Kairon Rift project operator |
| Website | https://kairon-rift.com |
| Public tour | https://kairon-rift.com/overview/ |
| Privacy policy | https://kairon-rift.com/privacy/ |
| Terms of service | https://kairon-rift.com/terms/ |
| Team access | https://kairon-rift.com/?signin=1 |
| Support and deletion requests | support@kairon-rift.com |

### What does the product do and who uses it?

Kairon Rift helps Clash squads, Flex 5x5 groups, amateur and collegiate teams and professional coaching staffs prepare a five-player draft. A captain can enter champion pools, simulate target bans, identify shared backups, rehearse another composition and share a role-by-role brief. The free workspace includes a sample squad, patch and matchup references and a draft sandbox. Invited staffs can connect decisions across maps, coordinate tasks and review the next plan. The coach chooses every plan.

We request production access to reduce manual entry for consenting players on the same team. The public build keeps the import off. The local prototype requires a coach or analyst to confirm the player’s explicit permission. That attestation alone cannot verify ownership. We plan to verify the player through Riot Sign On and bind their permission to a specific team before any public activation. There is no public Riot ID search, opponent account lookup, alternate-account matching or live-game assistance in this workflow.

### How can a reviewer test it?

Open the website without signing in. Manual preparation remains available while production access is pending.

1. In **Clash**, choose **Load sample Clash 5-stack**. Check which roles share a fallback. Change a target ban in **Ban rehearsal**, then copy the brief or open the primary lineup in **Draft Forge**.
2. In **Intel → Meta**, filter the Tier-1 Pro stage sample by league, patch and role. Use **25 / 50 / All** to page through returned rows. Open **Cached Data Dragon build changes** to inspect the two cached editions when available. Check the tournament realm separately.
3. In **Intel → Matchups → 2v2 Duo**, choose Bot + Sup. Fill allied bottom and support, then opposing bottom and support. Open a row and check the denominator. For example, a row with 44 games can show five example match links in the details drawer. The record covers all 44 games. Switch to **1v1** and select both champions for a side-by-side Data Dragon kit comparison under **Abilities & Cooldowns Comparison**. Check the match patch and ability haste before using base cooldowns.
4. In **Forge → Draft Forge**, try a different pick in the manual sandbox. Choose **Kit** to open **Kit Inspector** and check base abilities and cooldowns by rank.

The tour includes a fictional practice example. The team sign-in page shows invitation and recovery flows. The accompanying local recording shows the proposed opt-in flow separately. The [privacy policy](../frontend/privacy/index.html) at `/privacy/` covers staff-only Ask Kairon, provider access, key handling and optional voice dictation.

### Which services are requested?

All requests below are read-only HTTPS GETs from our server. Regional routing applies to Account and Match. Platform routing applies to Mastery and Clash. The team never supplies an opponent identifier or arbitrary API URL.

| API | Path | Data use |
|---|---|---|
| Account-V1 | `/riot/account/v1/accounts/by-riot-id/{gameName}/{tagLine}` | Resolve the consenting player's canonical Riot ID and PUUID. |
| Champion-Mastery-V4 | `/lol/champion-mastery/v4/champion-masteries/by-puuid/{puuid}/top?count=10` | Show an established practice baseline, including level, points and last play. |
| Match-V5 | `/lol/match/v5/matches/by-puuid/{puuid}/ids?queue={queue}&startTime={start}&count=10` | Query the preceding 30 days separately for Solo/Duo 420, Ranked Flex 440 and Clash 700. |
| Match-V5 | `/lol/match/v5/matches/{matchId}` | Count the player's recent champion usage across roles. Discard all other participant rows immediately and retain no raw match payloads. |
| Clash-V1 | `/lol/clash/v1/players/by-puuid/{puuid}` | Identify the player's own active team and position. |
| Clash-V1 | `/lol/clash/v1/teams/{teamId}` | Follow only the player response. Keep team name, tier, position and member count. |
| Clash-V1 | `/lol/clash/v1/tournaments` | Show upcoming tournament themes and dates. |
| Data Dragon | `/api/versions.json`, versioned champion catalog and images | Resolve numeric champion keys and serve cached static assets. Public assets need no player API access. |

The sample interleaves recent results across queues and caps details at 20 unique matches. It is not an exhaustive history. Five games or three with mastery level seven qualify as signature. Two games or recent play with top-five mastery qualify as comfort. Other observations are practicing. Captains should check role fit. Manual picks take priority. These labels describe activity and do not predict wins, replace ranking or certify tournament eligibility.

### Rate limits, storage and removal

We estimate 7 to 28 upstream requests per fresh player sync, including up to 20 match details and one optional team lookup. Five first-time syncs require at most 140 requests. A pilot of ten teams each refreshing five players once per day would use at most 1,400 requests per day, about 0.016 per second averaged over 24 hours. Bursts before tournaments matter more than the average. These are planning estimates. We request the initial standard allocation and will verify method, regional and application budgets before rollout.

Only authenticated coaches and analysts can initiate imports. Guest status and cached team reads make no Riot requests. The server serializes writes per team, applies a ten-minute refresh cooldown per linked player, limits heavy requests and stops on 429 with Retry-After. There is no automatic refresh. Before production, enforce the approved shared upstream budget across workers, including the full backoff after a 429.

A separate PostgreSQL cache stores team-bound consent, identity and player summaries. Links expire after 30 days. Reads immediately hide expired links. A separate background sweep deletes expired rows every minute while the server runs. **Unlink & Delete Riot Data** immediately deletes a player's link and cached data. A staff member can also delete all links for the team. Players may contact support for withdrawal. The cache stays outside stage statistics, workspace recovery and the prescribed backup. Exported briefs remain with recipients.

### RSO follow-up application

After our League production application is approved, we request an RSO client for account ownership and team-specific player authorization. We plan to redirect each player to Riot, use the approved OpenID flow and Account-V1 `/riot/account/v1/accounts/me` to bind their PUUID to the selected team, and allow withdrawal. We will not collect Riot passwords. The proposed production callback is `https://kairon-rift.com/auth/riot/callback`. It is not deployed. Confirm the callback, requested scopes and revocation process with Riot before implementation. No RSO access is claimed in this application.

## Owner compliance review

- [ ] Verify the public free tier without an account. Any future B2B offering adds draft rehearsal, team coordination and series review. Seek approval before charging. No betting, reselling raw data or alternate rankings.
- [ ] Confirm pre-game, between-game and post-game use only. No Spectator API, live prompts, client control, hidden identities or opponent account scraping. Historical stage references stay separate from team practice.
- [ ] Verify individual consent, team authorization, revocation, tenant isolation, expiry and immediate deletion. Require approved ownership verification before public sync. Test with the operator’s own account only during local preparation.
- [ ] Review the privacy and terms pages, export handling, support process, data and asset rights. Verify the visible non-endorsement notice on every public page, including without JavaScript on the three information pages.
- [ ] Review [General Policies](https://developer.riotgames.com/policies/general), [League policy and RSO](https://developer.riotgames.com/docs/lol), [API reference](https://developer.riotgames.com/apis), [production and RSO FAQ](https://developer.riotgames.com/docs/faqs) and [site verification](https://developer.riotgames.com/how-to-verify-site.html) before submitting. Update the registration when features change.

## 60-second local recording

Use a private machine, a fresh browser profile and a disposable local database. Build the UI and prepare the [local catalog](../scripts/refresh_riot_catalog.py) before supplying a credential. Never put a Development or Personal Key on the VPS. Keep the terminal, credentials, network inspector, browser profile, unrelated tabs and other players outside the recording.

1. Build with `npm run build --prefix frontend`. If necessary run `.venv/bin/python scripts/refresh_riot_catalog.py`. Use an isolated shell without shared staff, account or hosted settings. Unset RIFT_DATABASE_URL so the rehearsal uses the temporary database.
2. Provide the owner's 24-hour Development Key **only** as `RIFT_RIOT_API_KEY` in that local shell via a private environment injection or a hidden prompt with tracing disabled. Never paste it into a command, file, browser, chat or video. In zsh, `read -rs 'RIFT_RIOT_API_KEY?Local development credential: '` followed by `export RIFT_RIOT_API_KEY` reads it without echo.
3. Off camera, substitute only your own Riot ID and platform. The preflight prints aggregate counts and writes no link. If rate limited, wait for the indicated interval before trying again. Allow the development budget to recover before recording.

```bash
.venv/bin/python scripts/verify_clash_riot_sync.py --riot-id 'Name#TAG' --platform euw1 --consent-confirmed
RIFT_RIOT_SYNC_ENABLED=true .venv/bin/python scripts/dev.py --mode local --host 127.0.0.1 --port 8143 --data-dir "$(mktemp -d)/pg"
```

4. Open `http://127.0.0.1:8143/?view=clash`. Confirm the local coach session. Record only the browser. Mask the owner’s identifier and any identifying team details in the final video. If the provider is unavailable, postpone the live take.

| Time | Action and narration |
|---|---|
| 00–08 s | Show the free preparation workflow. “We need a second pick if our starter is banned. We can build the squad by hand.” |
| 08–17 s | Add a manual champion. Open **Link Own-Team Riot ID**. “This is a local prototype. Public imports are off.” |
| 17–26 s | Select your role and platform, enter your own ID and show the disabled button. Confirm explicit consent and press **Sync Own-Team Pool**. |
| 26–42 s | Show the sample limit, queue scope, expiry and optional Clash date. “We check recent competitive games and mastery. Stage evidence stays separate.” |
| 42–51 s | Show a manual pick alongside the observed tiers. Rehearse a ban. “The captain checks the fallback with the player and chooses the plan.” |
| 51–60 s | Press **Unlink & Delete Riot Data**. Show the remaining manual pick. “Removing the link clears the team cache. Account verification through RSO is planned.” |

Stop the local server, unset `RIFT_RIOT_API_KEY`, and dispose of the isolated rehearsal database. Inspect the recording before sharing it privately with Riot. Do not claim an active team or matches when the account has none.

## Owner post-merge rollout

1. After review and merge of WF-159 and WF-160, verify the release SHA, clean working tree and rollback image on the authorized host at `/srv/kairon-rift`. Take a restricted [backup](DEPLOY.md) excluding the link cache. Update main by fast-forward only to the reviewed release. Stop on divergence.
2. Check that `RIFT_PUBLIC_FREE_TIER=1` is intended, that the KB is eligible for public use, and that no Riot credential is provisioned. The overlay pins sync off. Leave `KAIRON_RIOT_SITE_VERIFICATION` unset. Build, migrate and recreate services in the maintenance window.

```bash
cd /srv/kairon-rift
demo_compose() { docker compose -f docker-compose.yml -f docker-compose.demo.yml "$@"; }
demo_compose build api
demo_compose run --rm api python -m rift_oracle.hosted_ops migrate
demo_compose up -d
demo_compose exec -T nginx nginx -s reload
curl -fsS https://kairon-rift.com/ready
curl -fsS https://kairon-rift.com/v1/clash/riot-sync/status
demo_compose run --rm api python -m rift_oracle.hosted_ops verify-audit
```

3. Require `RIOT_KEY_PENDING_PRODUCTION`, working manual preparation and no guest link access. Run `node scripts/check_riot_review.mjs https://kairon-rift.com` from a trusted test machine with frontend dependencies and Chromium. Verify signed-in team isolation separately. On failure keep sync off, restore the reviewed image and recheck readiness.
4. Review the answers and recording. The owner submits the League production form and accepts any terms. Use the exact temporary challenge supplied by Riot with the [existing handler](RIOT_PRODUCT_REVIEW.md#site-verification). Recreate the API and reload nginx. Verify the exact plain-text body at `https://kairon-rift.com/riot.txt`, complete domain verification, remove the variable, recreate and reload again. Require HTTP 404 afterwards.
5. Apply separately for RSO after production approval. Keep the overlay off until Riot approves the use, ownership and revocation are implemented and verified, quotas and retention are reviewed, and the owner authorizes a separate production release. Only the approved Production Key may enter the server secret environment.
