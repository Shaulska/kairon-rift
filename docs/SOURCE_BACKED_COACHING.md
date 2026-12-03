# Local retrospective coaching scenario

## Selection registered before examining coaching options

Use the pinned Cloud9 five-map structural candidate (manifest series 2953533). Consider maps one and two in source sequence, independent of winner, champion, action success or plan quality. Require one complete valid segment, explicit game and participant evidence, consistent ordered draft events and a usable full baseline. Evaluate each capability separately. Report missing fields and withhold any unsupported outcome, pool or next-map recommendation. Exclude the invalid restart case. Final metadata may cross-check identity and a completed label, never supply a field for an earlier cutoff.

Use the existing loopback coach application. Present observed draft evidence, an in-game checkpoint and a review for each admitted map. Use immutable file-order prefixes, a separate retrospective observer view and explicit next-map abstention wherever official rules or the legal universe are unverified. Keep restricted runtime projections in process memory. Persist only opaque session, version, generation and cursor in local PostgreSQL. Keep the fictional workflow independent.

The intended cadence is four retained coach frames per map: first draft action, twentieth draft action, first observed in-game clock at or above 600 seconds and explicit map completion. Proposed local budgets are eight frames, 256 KiB of serialized projections and 256 MiB peak traced Python allocations. Profile the whole bounded file, retaining no raw snapshots. Measure reducer application, its nested size check and snapshots separately. No live-latency target.

## Run the coach journey

From the existing checkout, with the pinned external sample in its documented private sibling directory, run the following commands.

```bash
source .local/activate-toolchain
uv run python scripts/dev.py --build --source-coaching
```

Open the application on loopback, select **Source-backed review**, then **Open local retrospective**. Map 1 opens at its first observed draft action. Select **Completed draft** for the ordered picks and bans or **In game** for the observed clock and the sum of the five player money fields by team. Missing fields render as unknown. **Map review** discloses the winner after the explicit completion checks. Map 2 shows the preceding draft beside the current prefix, in action order. Unobserved turns stay empty of champion names. Seeking backward or resetting starts a new generation. The coach can return to the separate synthetic rehearsal, which owns plan activation, recommendations and execution records.

## Timed local playback

From the maintained checkout with its installed toolchain, run:

```sh
source .local/activate-toolchain
uv run python scripts/dev.py --build
```

Open the loopback application, select **Timed replay**, keep **Fictional archive · offline** and select **Open replay**. Play advances the file cursor. Pause holds the confirmed evidence for inspection. Speed selects 1× or 2×. New replay starts at line zero, paused at 1×. The fictional file has seven independently authored envelopes, including two picks in a single envelope. It requires no external service or GRID key. [Fictional archive](../fixtures/synthetic/timed_replay.jsonl)

To compare a historical draft at its current cutoff, start with `--source-coaching` and select the historical archive. The server authenticates the pinned sample, reconstructs each physical line and releases each of the eight reviewed projections only after reconstructing and matching its frame. The displayed evidence line can therefore trail the physical cursor. Evidence includes the archive digest and revision. The fictional revision identifies its authored Git blob. Historical pacing establishes only virtual file order. The source clock stays a game fact. Plan activation and gameplay recommendations belong to the separate coaching workspace.

At 1× the virtual clock requests one line per second for fiction and 32 for the historical file. Requests settle elapsed monotonic time at the previous speed, including fractional ticks. A suspended tab catches up by at most 64 sequential lines per request. Excess elapsed time is discarded. EOF appears when the reader confirms exhaustion. An invalid envelope stops playback at the last confirmed cursor. A new session supersedes the previous local reader. The server retains its single active session in memory until replacement or shutdown.

## Coverage and admission

The gate authenticates the pinned manifest, license, compressed feed, series index, game and roster tables and team lookup. The reader independently hashes the bytes it processes. The candidate uses one complete valid segment. No restart fragment is eligible. Metadata corroborates retrospective identity and completion and supplies no displayed prefix facts.

| Capability | Evidence and denominator | Decision |
|---|---|---|
| Series and ordered maps | One Cloud9 team lookup match in each of two selected maps. Two unique map IDs join to one segment. Both map-start dates agree in UTC with metadata, patch labels agree, and both observed series formats normalize to best of five. | Admit these two maps for retrospective review. Patch and event metadata stay outside early frames. |
| Roster and side | Ten distinct players per map, checked at all eight cutoffs (80/80 player slots). Teams and players remain continuous across maps. Fourteen of 16 team slots disclose a side at the selected cutoffs. | Use the event actor or the observed team record. At each opening one opponent name/side is unknown. |
| Draft | 40/40 selected actions bind an ordered map slot, actor team, draftable character and action type. Each completed map draft has five picks and five bans per side. | Display ordered observations. Swaps, role assumptions and optimal choices are outside admission. |
| Clock and economy | Eight of eight retained frames have signed source clock values. All 16 team slots supply five observed integer money fields at these cutoffs. | Display source seconds and observed player money totals. The in-game cutoff also requires a started, unfinished map at or above 600 seconds. |
| Completion | Two of two selected maps have an explicit end targeting the map, full valid state, a finished game and one winner consistent with metadata. | Disclose only at map review. Earlier winner flags and final metadata cannot reveal an earlier result. |
| Inventory | 2,311/2,311 supplied observations for these maps were objects. No top-level null property or key omission relative to the previous supplied object was observed. | General deletion and item possession semantics remain unknown. Inventory stays outside the coach projection. |
| Official pool and plans | Zero of two maps have an admitted combination of dated event rules, patch universe, disablements and exceptions. | Abstain from official legality, Fearless carryover and plan ranking. The UI compares observed draft choices only. |
| Historical perspective | Zero historical receipt mappings and no verified TEAM disclosure. | Retrospective observer in VIRTUAL_FILE_ORDER. No AS_KNOWN_THEN, live or training admission. |

Riot's March 2025 announcement describes that season's Fearless rules. Data Dragon provides versioned static champion data. Neither source establishes the applicable 2026 event exceptions and legal pool for this pair. [LoL Esports announcement](https://lolesports.com/en-PH/news/fearless-draft-takes-over-2025) · [Riot Data Dragon documentation](https://developer.riotgames.com/docs/lol#data-dragon)

## Local transport and storage

`POST /v1/retrospective/sessions` accepts the existing versioned creation request. `GET /v1/retrospective/sessions/{id}` restores the cursor. `POST` to the same session accepts the expected version, current context hash, idempotency key, command and zero-based checkpoint index. Responses contain one cutoff and its disclosed prior-map draft. File digest, source revision, file line, session, generation and version identify the evidence. The known eight-slot schedule contains no future draft actions or winners. The comparison uses only the already completed preceding map. The observer has no plan-activation or recommendation command.

The process builds read-only projections in memory after authenticated local admission. PostgreSQL stores opaque session/command identifiers, hashes, version, generation and cursor. It stores no source rows, names, winners or snapshot JSON. Requests run on the existing loopback API. Successful and failed observer responses carry `Cache-Control: no-store`. A stale cutoff requires refreshing the session. Changed admission requires starting a new session. Browser session storage holds only the opaque session ID. If the source is unavailable or inconsistent the observer stays unavailable, and the synthetic workspace remains usable.

```bash
uv run python scripts/check_grid_coaching.py --prefixes
uv run python scripts/check_grid_coaching.py --profile
uv run python scripts/check_all.py
node scripts/check_browser.mjs --source-coaching
```

The browser check captures only the fictional workspace. Source-backed assertions inspect local UI structure and emit a fixed result label. Prefix checks replay from the start to each selected file line and compare every disclosed frame. Fictional fixtures independently specify expected disclosure and failure behavior. Results on one selected archive do not establish general source semantics or coach benefit.

## Executed verification on 2026-12-01

Two complete offline `--prefixes` runs produced identical aggregate report bytes (SHA-256 `7ead296a69563d33f2f47df48c0a82171ecdec568b5776ce32034a15f4beccc3`). All eight fresh truncated replays matched their retained prefixes. Terminal full-state draft order, team and character identities corroborated 40/40 actions. Both terminal winners and rosters agreed with their earlier review evidence. Winner names, roster rows and draft contents stay local.

| Profile of the selected archive | Instrumented observation |
|---|---:|
| Physical envelopes applied | 4,300 |
| Reducer apply, inclusive | 95.6082 s |
| State-size checks within apply | 71.8032 s |
| Remaining apply time by subtraction | 23.8050 s |
| Nine reducer snapshots, eight coach cutoffs plus terminal verification | 0.2244 s |
| Peak traced Python allocations during replay | 25,174,000 bytes |
| Peak process RSS including loading and instrumentation | 93,503,488 bytes |
| Retained serialized coach projections | 18,619 bytes |

The pinned macOS arm64 run enabled cProfile and tracemalloc together. State-size time is part of apply. Timing excludes API requests and cannot establish live latency. The workload met the proposed retention and traced-memory budgets. Larger inputs and different cadences need their own measurement.

The pinned project runner passed all seven checks with 226 Python tests and 32 subtests against the real PostgreSQL workflow. Chromium 151.0.7922.34 passed all nine checks with the source-enabled application and nine with the default application. Eight synthetic checks are common to both runs. The existing Starlette/httpx test-client deprecation warning persists. Human coach effectiveness and workflow savings remain NOT_MEASURED.
