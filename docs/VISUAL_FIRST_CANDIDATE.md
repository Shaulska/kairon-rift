# Kairon Rift · Visual First candidate

WF-048 combines the uncommitted WF-039 observer with the working draft and static preparation catalog on `feat/source-backed-coaching`. The branch starts at `b38e56faf18d193a0f2696c3493c4bf90180dcad`. The owner reviews this candidate and the later independent milestone audit separately.

## Run the coach workspace

```sh
source .local/activate-toolchain
uv run python scripts/dev.py --build
```

Open the printed loopback address. Create a synthetic series, select a champion, inspect the turn and restriction, and confirm the server-validated action. Confirmation carries the expected draft version, workspace state and context. A preview leaves the confirmed rails unchanged. The fixture supplies team identities but no in-game side assignments. Blue and red identify board rails. Undo, redo and draft reset have no server operations. An explicit fixture-fill command, draft lock, coach plan activation, replay reset and next-map transition retain their existing behavior.

**Preparation catalog** opens the local read-only roster beside the fictional workflow. The fixture's numeric-looking labels remain fictional identities. A current Riot champion cannot be confirmed as a fixture pick. **Source-backed review** opens the retrospective when the server starts with `--source-coaching`. Its current frame exposes observed labels and side/turn evidence without an admitted art patch or Riot identity. Both the observed rails and prior-map comparison use labeled historical placeholders. [Observer evidence and disclosure](SOURCE_BACKED_COACHING.md)

## Static catalog and cache

```sh
uv run python scripts/refresh_riot_catalog.py
uv run python scripts/refresh_riot_catalog.py --patch 14.24 --locale en_US
```

The first command selects the newest numerically versioned base-game build in the official index. The second is a historical **example** using a Data Dragon major/minor selector. A historical view can pin an exact cached build. A missing compatible build returns unavailable and an absent historical selector returns unknown. Neither path falls back to current art. The refresh command checks the complete edition independently of any source session.

The ignored local SQLite cache keys editions and PNGs by version and locale. Refresh validates JSON identity, unique numeric keys, path components and bounded square PNGs. Up to four workers download from the fixed official HTTPS host. A complete edition publishes atomically, and a failed refresh retains the last verified edition with its status and check time. The current selector becomes stale after 24 hours. A new build leaves previous immutable editions addressable. The browser only reads local endpoints. No runtime image collections, restricted records or database files accompany the handoff. [Riot Data Dragon](https://developer.riotgames.com/docs/lol#data-dragon) · [Riot general policies](https://developer.riotgames.com/policies/general)

On 2026-12-01 the separate official refresh selected `16.23.1/en_US` at `15:12:40.654124Z`. All 173 PNGs passed validation and offline HTTP readback, totaling 4,866,217 bytes. Mocked tests exercise extended numeric build suffixes, declared Riot ID/key mappings, missing/ambiguous source aliases, cache failures, invalid paths and changed versions. Event rules, historical roster, game roles, inventory, item/spell/rune evidence and tournament disablements remain outside this catalog. Registration/audit and event permissions are unverified.

## Identity and typography

Both supplied ZIP hashes and the ten brief-specified members matched. The local reference is under ignored `.local/wf043/{base,product}`. The original archives remain in the owner's design folder. The exact runtime token files live in [the v0.4 token directory](../frontend/src/design/v0.4). The unchanged mark and favicons live in [the v0.4 brand directory](../frontend/public/brand/v0.4). The display name uses Poppins Bold 700 until the owner supplies the new outlined KAIRON RIFT lockups. The retired outlined name remains in the historical source archive. [Brand transition](BRAND_TRANSITION.md)

The build serves the Latin faces locally. Chromium reported glyphs from `Poppins-Bold`, `SpaceGroteskLight-SemiBold`, `Inter-Regular` and `IBMPlexMono-Medium` for the heading, team metric, interface and revision respectively. The pinned packages retain fallback stacks from the shared tokens and include SIL OFL notices in the distribution. [Notices and font licenses](../THIRD_PARTY_NOTICES.md)

The proposed functional heading color is #006A92 on light surfaces and white on dark surfaces. Its calculated contrast is 6.04:1 on white and 5.66:1 on the canvas. Cyan #00AEEF remains the brand signal (2.53:1 on white). The functional title treatment and rounded vector await owner visual review. Accessibility assurance is limited to the exercised controls and conditions. The five-second turn and ten-second blocked-reason targets await a coach study.

## Verification

```sh
source .local/activate-toolchain
uv run python scripts/check_all.py
node scripts/check_browser.mjs --wf043-evidence --verify-cached-catalog
node scripts/check_browser.mjs --wf043-evidence --source-coaching
uv run python scripts/check_grid_coaching.py --prefixes
```

The optional cached-catalog switch requires an explicitly populated cache. Project tests and both browser paths make no new Riot downloads. The default-browser walkthrough adds a real cached-image decode check. The source-enabled walkthrough uses aggregate local assertions for observed sides, action counts, visibility at cutoff, comparison, outcome disclosure, rewind, reset and restoration. Browser captures contain only synthetic data, including a deliberately missing fictional portrait. Both themes run at widths 1440, 1280, 1024, 768, 390 and 360 px. At 1440 × 900 the current turn, candidate, reason and confirmation fit in the first viewport. Keyboard input, focus, high contrast/forced colors, reduced motion, empty results, delayed validation, stale conflicts, refresh and retry are covered.

The source prefix report reproduced eight of eight prefixes with SHA-256 `7ead296a69563d33f2f47df48c0a82171ecdec568b5776ce32034a15f4beccc3`, identical to WF-039. The reducer, source admission and database storage semantics of WF-039 were preserved. The earlier instrumented performance profile, all-envelope reconstruction benchmark, independent audit, assistive-technology study and measured coach benefit were not repeated. The separate prepared static QA detector was not run. The completed application checks and artifact inventory are recorded in the WF-048 handoff. [Workflow journal](../AI_WORKFLOW_LOG.md)
