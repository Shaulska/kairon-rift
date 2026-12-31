# How Kairon Rift supports a Game 2 decision

If FlyQuest bans Rumble, should Cloud9 use Jayce now? Compare legal lineups and the Game 3 reserve. A ban expires after this map. In global Fearless, a pick spends Jayce for both teams. The [practice opener](COACH_REHEARSAL.md) is fictional. The historical sample below is a separate observation.

## Three layers and one decision record

| Layer | What it contributes |
|---|---|
| Workspace | Stores the versioned series, roster, draft, branch, plan, review and next map. A coach confirms turns and explicitly activates a plan. Player exports use an audience allowlist. |
| Deterministic Compiler (free) | Checks eligibility, assigned roles, patch, evidence cutoffs and pool costs. Free Clash, Intel and Forge work without an AI key. |
| Fact-Cited Grounded Agent (paid staff layer) | Voice or text selects a question. The server verifies references to the current evidence, withholds unsupported claims and can fall back to deterministic answers. Server Demo AI and official BYOK are the supported paths. A proposal leaves authority with the coach. |

[PA24–PA27](PRODUCT_SPECIFICATION.md#11-end-to-end-acceptance-scenarios) separate what was observed, what was proposed, what the coach chose and what happened. [H06](RESEARCH_PROTOCOL.md#12-h06--decision-effectiveness-for-coaches) tests whether staff make better decisions in paired cases. `human_coach_validation: NOT_RUN`. Neither a faster response nor a retrospective association establishes a victory effect.

## What the denominators mean

The 31 December 2026 local verification reused a public Leaguepedia Cargo cache. It covered **2,135 drafts and 21,350 picks**. FlyQuest contributed **70 maps across 25 series**. In the 25 Game 2 drafts, Jayce was already spent in 3, banned in 8 and taken by the opponent in 1. Access was unknown in 0. That leaves **13 open at FlyQuest's first selection**. FlyQuest selected him at some point in 7 of those 13 drafts, 7 of 25 overall and 0 times as its first team pick.

[Scouting](../backend/rift_oracle/scouting.py) shows raw picks, known access, unknowns and 95% Wilson intervals for the when-open comparison. Game 1 versus Game 3+ describes different samples. The paired check needs at least five eligible series. It reports how many champions were tested and Game 1 access beside a later-use finding. Picks following a ban describe observed drafts. They do not establish a deliberate response. Team ban shares use complete draft maps as their denominator.

### Time and role uncertainty

- **Reconstruction.** Store v2.1 labels a historical pick from the draft prefix using role observations released at least 24 hours before that map. A later receipt cannot enrich an earlier batch. Rebuild older stores from approved inputs.
- **Display.** For a dated `AS_KNOWN_THEN` query, require release strictly before the cutoff minus 24 hours and the map's own receipt by the cutoff. Missing Leaguepedia receipts fail closed. A reconstructed label says nothing about what staff knew on the original match day. Historical Forge withholds unfiltered summary rates and pairs whenever a matched row crosses the cutoff minus 24 hours (or, when a public source omits `released_at_utc`, when `game_date_utc` falls within 26 hours of the cutoff — bounding 2 hours max match duration plus the 24-hour embargo — or lacks any valid timestamp).
- **Classification.** A resolved opposing match in the same role makes a pick a response. Otherwise an unresolved own role, unknown opponent or opposing flex that could fill that role prevents a blind label. Every earlier opponent must be ruled out for a blind pick.
- **Result.** Before the rebuild, 0 picks were classified and Blind Pick % was undefined. Afterward, 4,756 blind + 4,956 responses = 9,712 classified. Blind Pick % is **48.97% of classified picks**. The remaining 11,638 are unclassifiable. For FlyQuest the corresponding count is **85 / 148**, with 63 responses and 202 unclassified out of 350 picks.

## Pool and timing checks

[Clash](../backend/rift_oracle/clash_prep.py) matches role slots to distinct playable champions after planned bans. Hall's marriage theorem requires each subset of slots to have at least as many eligible champions as slots. Maximum bipartite matching checks this across 5, 10 and 15 slots for Fearless BO3. Five shared champions can cover one map. Readiness requires full three-map coverage and the role depth checks. Enemy picks can reduce coverage further.

The [2026 ruleset](../backend/rift_oracle/tactical_ruleset.py) anchors Scuttle at 02:55, first Drake at 05:00, Voidgrubs at 08:00, Herald at 15:00 and Baron at 20:00. The next elemental Drake follows a kill by five minutes. 10:00 is the earliest rehearsal case. An alive Drake or stale timer supplies no new preparation deadline. Invalidated replay evidence stays unavailable until a full state restores it.

## Model admission

The Leaguepedia [B0_pop reference](../backend/rift_oracle/draft_range.py) distributes prior mass α=50 uniformly across eligible choices. For count c among N eligible observations and K choices the descriptive share is (c + 50/K) / (N + 50). It measures past popularity. It cannot establish an optimal pick or forecast victory.

The [registry](../backend/rift_oracle/ops_runner.py) requires G0 source rights, G1 target validity, G2 temporal integrity, G3 scoring against baseline, G4 calibration, G5 support, G6 subgroup checks, G7 latency and G8 independent review. Registered limits govern promotion. The [M02 diagnostic](audits/GRID_M02_G4_G6_AUDIT.md) covered 56 series and 138 maps. **M02 G4 = FAIL on bans / DEFER**. G8 is open. Predictive outputs remain withheld under `MODEL_NOT_ADMITTED` and `M08_MODEL_NOT_ADMITTED`.

## Data rights and deployment boundary

The following project declaration applies to this submission under GRID LICENSE.md §§1–4. This local review did not inspect the production server.

> GRID data comes only from Cloud9's approved `stl-hackathon-2026-grid-starter` repository and is used solely for this project under its licence. The public hosted site (`https://kairon-rift.com`) contains no raw GRID data, row-level GRID databases, or GRID-trained model weights; it serves public Leaguepedia Cargo (`CC BY-SA 3.0`), Riot Data Dragon static catalogs, built-in synthetic rehearsals, and coach-authored manual BO3/BO5 series.

The [historical offline evaluation](audits/GRID_STAGE01_KR_GRID_02_HOLDOUT.md) has a separate source and custody record. Its aggregate diagnostics do not authorize hosted data or model serving. Data Dragon supplies identities and artwork. Historical eligibility requires patch and event evidence. See [source admission](GRID_SOURCE_ADMISSION.md), [data policy](DATA_POLICY.md) and [notices](../NOTICE).
