# GRID Observed-State Reconstruction — E10/E05

**Local PR #3 verification.** The reducer processed the three pinned feeds in virtual file order. Its outputs are private source observations. Historical availability, TEAM visibility and general canonical gameplay remain unverified.

## Interface

- `backend/rift_oracle/adapters/grid/reconstruct.py`: `GridStateReducer`, `ReconstructionLimits`, `ReconstructionError`, `reconstruct_archive`.
- Maintained checks include the [fictional reducer regressions](../tests/adapters/test_grid_reconstruct.py), [independent prefix projection](../scripts/check_grid_prefixes.py) and [synthetic scaling benchmark](../scripts/benchmark_grid_reconstruction.py).
- Read only independently manifest-verified external GRID files with the existing `GridArchiveReader`. A supplied commit string alone does not authenticate bytes.
- `reconstruct_archive(reader, expected_series_id)` exhausts the reader and rejects an incomplete file. `GridStateReducer.apply(staged_envelope)` allows inspecting a prefix but does not certify EOF.
- `snapshot()` and `segments()` expose **private full source-state dictionaries**. Do not commit, publish, transmit to an AI provider or export them without independent source-rights and data review.

## Conservative semantics

| Area | Implemented | Not admitted or inferred |
|---|---|---|
| File identity | Match source commit/path, envelope series, explicit state series ID and increasing physical line numbers | Historical receipt or global identity resolution |
| Feed sessions | Explicit `grid-started-feed` creates local segment ordinals; restart isolates state, purchases and invalid fragments. A marker may carry the full flag without establishing a baseline | Which segment is authoritative or provider session identity |
| Full update | `includesFullState: true` replaces source `seriesState` | Restored history between observations |
| Partial update | Recursively merge objects and typed-ID-keyed `games`, `teams`, `players` and the observed team/player `objectives` collections at series and game scope. An empty partial keyed collection supplies no changed entities. A full update resets membership. | Missing value means zero, deletion or empty inventory |
| Explicit changes | A supplied nonentity array replaces the prior array. Partial inventory objects merge recursively, including replacement of supplied nested arrays. An explicit `null` is retained | Imputed purchases, missing roster, role or objective identity |
| Purchase reversal | `player-!purchased-item` references a prior same-segment purchase, marks its evidence ledger entry once | Deriving inventory from events or reversing unverified gameplay fields |
| Other reversal | Warning, no guessed inverse gameplay | Arbitrary corrections and remakes |
| Game phase | Observed negative clocks, started/finished flags, conflicting states, unknown or unresolved draft/pregame | Official phase, valid timestamp or official draft legality |
| Replay cutoff | Physical file order only, event array order preserved; no timestamp sorting; prefix snapshots immutable | AS_KNOWN_THEN, historical team visibility or latency |
| Outcome | Observed outcome fields remain only where actually encountered | A vetted historical result or model label |
| Diagnostics | Payload-free error codes; atomic per-envelope application; deterministic semantic hash excluding delivery-duplicate diagnostics | Verified source-to-canonical mapping, licensed downstream use |

### Identity, delivery and atomicity

One reducer owns one manifest-bound source file and series. Increasing physical line and event-array position define processing order. The integer source sequence can repeat or reset on restart. A decrease within a segment raises a warning. Source timestamps and import times do not determine membership.

| Evidence | Scope and disposition |
|---|---|
| Envelope ID and raw fingerprint | A typed envelope ID is unique within a file. The fingerprint covers original record bytes excluding the line separator. An identical envelope counts as a transport duplicate in the segment current at delivery. Changed bytes under the same ID reject the envelope with `ENVELOPE_ID_CONFLICT`. An identical envelope containing a start after an explicit end also falls under the ambiguity rule below. |
| Event ID and content fingerprint | One file-wide register maps each typed event ID to its first accepted segment ordinal and SHA-256 over canonical JSON for that event. An exact copy in the same segment increments delivery diagnostics. Changed content under any previously accepted ID rejects with `EVENT_ID_CONFLICT`, including a start. |
| Late delivery | In a new envelope, an exact copy of a prior segment’s event rejects the **whole envelope** with `PRIOR_SEGMENT_EVENT`. This covers gameplay, starts and ends. A fresh start ID opens a new local segment. An interruption warning belongs to the new segment. |
| Start after end | Repeating the same start after an explicit end rejects with `AMBIGUOUS_FEED_START`. This supersedes the WF-026 convention. The input cannot distinguish a genuine restart with identical evidence from redelivery. A previously unseen ID is assigned by file order. Unseen delayed events have no provable original session without a provider discriminator. |
| Entity IDs | Games, teams, players and confirmed objectives use exact string or integer IDs under the same parent. A canonical decimal spelling observed as both types among supplied or previous siblings adds `STATE_ENTITY_ID_REPRESENTATION_CHANGED`. Each type retains its own state. Duplicate or unkeyed siblings reject the whole envelope. A full update can replace an earlier typed entity. |
| Full-state evidence | `has_observed_full_state` and the one-based `first_full_state_event_ordinal` track accepted state-bearing full observations per segment. The ordinal is null before the first. Both enter the semantic hash. An absent series ID in a full object adds `FULL_STATE_SERIES_ID_ABSENT`; a supplied mismatch rejects. No ID is filled in. Stateless markers and partial observations leave baseline status unchanged. |
| Purchase references | A missing or malformed target rejects with `INVALID_PURCHASE_REVERSAL_TARGET`. A well-formed ID that identifies no purchase in the current segment rejects with `PURCHASE_TARGET_NOT_IN_SEGMENT`. A second distinct undo against the same reversed purchase rejects the envelope with `PURCHASE_ALREADY_REVERSED`. The already committed prefix remains available. |

Only a fully validated envelope publishes its new event identities, touched purchase rows, state, counters, line and segment transitions. Rejection leaves the physical input count and last line unchanged. A corrected delivery can retry the same line while capacity remains. Every accepted physical delivery consumes one file-wide `max_envelopes` slot, including an exact transport duplicate. Once the budget is exhausted, fresh deliveries and duplicates at the next line both raise `ENVELOPE_LIMIT`. A transport duplicate advances delivery accounting only and keeps the accepted event count, observed state and purchase ledger intact. Transport/event duplicate counts are excluded from the semantic hash. A frozen segment retains its own diagnostics. EOF status refers to the file.

## Admission boundary

The selected feeds exercise the observed-state mapping across two schema years. Canonical participant identity, official phases, inventory semantics across other feeds, historical availability and TEAM perspective still require scenario-specific evidence. Keep final-state metadata out of earlier decision contexts. A separate [two-map coach projection](SOURCE_BACKED_COACHING.md) validates its own draft, roster and completion evidence. [Source admission](GRID_SOURCE_ADMISSION.md) · [Data audit](DATA_AUDIT.md) · [Live Core](LIVE_CORE.md)

## Manifest-bound private replay verification (WF-025)

The official [Cloud9 starter](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter) supplies proprietary GRID files separately from Kairon Rift. The repository's pinned selection is in `data_sources/grid_starter_sample_v1.json`. `scripts/check_grid_reconstruction.py` verifies the selected archives locally.

```bash
uv sync --frozen
uv run python scripts/fetch_grid_sample.py
uv run python scripts/check_grid_reconstruction.py --series-id 2953533
uv run python scripts/check_grid_reconstruction.py --series-id 2885343
uv run python scripts/check_grid_reconstruction.py --series-id 2754338
# Or acquire and check all three selected source files:
uv run python scripts/check_grid_reconstruction.py --acquire
```

The command checks the pinned repository, commit, selection, external source folder, license bytes, exact file sizes and SHA-256 digests *before* parsing. It independently compares the reader's compressed-stream SHA-256 against the manifest again after reading; a source swap between preflight and parse is rejected. By default it reads only already-acquired files and performs no network calls. `--acquire` reuses the existing guarded, official-only acquisition routine; acquisition downloads the complete 13-file selected manifest, never into this repository.

The command prints a small aggregate JSON record (segment counts, booleans, phase and reversal counters, source lineage digests, code-only warnings). It deliberately does not print raw source event IDs, names, coordinates, inventories, rosters, complete series state or original records. The emitted summary still requires license/rights review before publication. The command does not link to the application or imply that an observed winner was historically visible to a coach.

## Local replay evidence (WF-026, 2026-11-30)

The first run failed with `FULL_STATE_WITHOUT_PAYLOAD`. A local count over the verified archives found four feed starts and four feed ends marked full with no state payload. All other full events supplied a series state. A stateless start creates an empty segment and a stateless end preserves the last observation. A full gameplay update without a payload still fails atomically.

| Manifest series | Envelopes | Events per segment | Game IDs at segment end | Purchases / reversals per segment | Last valid flags |
|---|---:|---|---|---|---|
| 2953533 | 4,300 | 4,789 | 5 | 1,323 / 33 | true |
| 2885343 | 1,585 | 1,748 + 6 | 2 + 1 | 479 / 15 and 0 / 0 | true, false |
| 2754338 | 2,413 | 2,700 | 3 | 777 / 19 | true |

Across 9,243 events, 182 carried full state objects and 9,053 carried partial state objects. Each of those 9,235 objects identified the envelope's series. All 9,486 game-object occurrences carried a game ID. At EOF ten game keys had an observed finished phase. The invalid fragment contained one unresolved draft/pregame key. These counts describe the three selected files and use segment-scoped identities. [Earlier structural audit](audits/GRID_LOL_AUDIT_2026_11_30.md)

Fictional regressions cover typed IDs, omitted and explicit values, state replacement, malformed partial subtrees, timestamp disorder, redelivery, restarts and rejection without partial commits. Purchase reversals mark a specific ledger entry and preserve the inventory supplied in source observations. [Reducer tests](../tests/adapters/test_grid_reconstruct.py) · [Manifest gate tests](../tests/adapters/test_grid_reconstruction_gate.py)

An independent local check compared all 1,585 envelope cutoffs of the restart feed with a projection built directly from observations in event-array order. It tracked typed game, team and player identities, game flags and clocks, team winner flags, player money and inventory, and the purchase-to-reversal ledger. Each full state reset the projection and each partial state supplied only its observed fields. All cutoffs matched across 37 full updates, 1,713 partial updates and 15 reversals. The first segment's semantic hash remained stable through the six-envelope suffix. The comparison used physical file order and made no use of final metadata.

Running the gate with `--acquire` and again offline produced byte-identical aggregate JSON, including the four segment semantic hashes. Both processes exited zero and reported complete reads. The SHA-256 of the aggregate JSON including its final newline was `a3c0fccd432304e91ed8d610ab7dbb18cc80807e5f17a5d97ef57d633c1f22f4`.

## Maintained verification (WF-030)

Run locally from the checkout with the pinned toolchain and verified external sample already present.

```bash
source .local/activate-toolchain
uv run python -m pytest tests/adapters -q
uv run python scripts/check_grid_reconstruction.py
uv run python scripts/check_grid_prefixes.py
uv run python scripts/benchmark_grid_reconstruction.py
```

Two fresh offline reconstruction reports were byte-identical, including their final newline, with SHA-256 `62874facb953231f7d1e65c1018c1e80ee2c8ae91b50e64d417eccb933e7dd8d`. The new report includes baseline status, the first full event ordinal and duplicate-envelope counts. Baseline evidence changes each segment hash. At WF-030 the reducer reported the first full state at accepted event 2 for each of the four segments. The WF-030 projection checked the presence of a baseline only. The envelope, event, phase and purchase counts retain their WF-026 scope.

### Independent prefix projection

The checker flattens supplied observations to separately maintained cells for series validity, typed game/team/player presence, game started/finished and clock, team winner, player money and the entire supplied inventory value. As of WF-034 (2026-12-01), it counts events in observed array order from each segment start, retains the one-based ordinal of the first state-bearing full event, and compares that ordinal and baseline presence at each cutoff. It also tracks feed boundaries and purchase-to-reversal links. It compares this projection with a public reducer snapshot **after every envelope**. It also fingerprints the entire closed snapshot across the restart suffix. The checker shares the authenticated reader and uses no reducer transition helpers or final metadata. Warning sets, the event chain, draft-event counts and derived game phases are reducer-only evidence. A frozen snapshot digest detects later mutation of those fields but does not independently establish their values. The checker emits aggregate counts and stable status codes.

| Envelopes checked | Full / partial objects | Supplied inventories | Reversals | Frozen-segment comparisons |
|---:|---:|---:|---:|---:|
| 4,300 | 90 / 4,697 | 4,517 | 33 | 0 |
| 1,585 | 37 / 1,713 | 1,162 | 15 | 6 |
| 2,413 | 55 / 2,643 | 2,261 | 19 | 0 |

The provider documents partial updates by stable entity ID and preservation of omitted fields. It lists inventory as a player field. Across 7,940 supplied inventories, each an object in these files, the latest supplied value agreed with the reconstructed inventory at envelope cutoffs. A fictional patch omitting an earlier inventory property distinguishes whole-object replacement from recursive overlay. The reducer retains omitted object fields. The source meaning of deleting an inventory property is unknown. Agreement on these inputs cannot establish general gameplay inventory semantics. The checker rejects unsupported shapes and ID reuse. Fictional tests exercise those reducer behaviors separately. The projection checks selected fields at envelope boundaries. It cannot certify other fields, intermediate states inside an envelope, source gaps, canonical identities or historical visibility. [Pinned starter README](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/af2355877299e99b27e247951415e6fb5a40fc82/README.md#data-caveats) · [Fictional oracle and negative controls](../tests/adapters/test_grid_prefixes.py)

### Scaling and limits

Each timed run applied prebuilt one-event fictional envelopes to a fresh reducer, with ten players, fixed roster shape, one partial patch per four events and one purchase/reversal pair per eight. Input generation, a 32-envelope warm-up, the final snapshot and a separate 2,000-envelope profiler pass were outside each apply measurement. Both versions used default limits, identical corpus hashes and the same Apple M1, macOS 26.2 arm64, CPython 3.12.14 and uv 0.13.9. The starting implementation was the uncommitted WF-026 reducer (file SHA-256 `a611a20300df68651a629dabb19bcf797bce42b3421c2ca783375b0acbf2a9f7`).

| Envelopes | WF-026 apply, seconds | WF-030 apply, seconds |
|---:|---:|---:|
| 2,000 | 2.731415 | 0.037958 |
| 4,000 | 11.073942 | 0.062977 |
| 8,000 | 43.195025 | 0.141876 |

The separate profile recorded 10,844,829 recursive deepcopy calls (10.961385 inclusive seconds) before the fix and zero after. State-size encodings fell from 2,000 to 501 (0.006670 seconds after). Both runs performed 4,001 event, chain and snapshot digests (0.020583 seconds after). After the fix, state traversal took 0.013593 seconds and the final snapshot 0.001176 seconds under profiling. Inclusive times overlap.

The default limits are 100,000 accepted physical envelopes per file (including duplicates as of WF-034), 100,000 accepted events per segment, 128 segments, 16 MiB of serialized state and depth 32. File identity storage grows with unique accepted IDs within those bounds. An envelope stages only its own writes and copies touched state container paths. Keyed updates index affected siblings. Every state-bearing event checks the entire resulting UTF-8 size, including transient state later replaced in the same envelope. Snapshots copy state and purchase history and hash the result. The measurements apply to this fixed-state workload. The [structural regression](../tests/adapters/test_grid_scaling.py) fails if ordinary envelope application scans or copies committed identity or purchase registers.

## Stage 1A early checkpoint audit

WF-081 compared the objective ID, type and cumulative count for each team before authoritative full replacement, using independent source observations. The corrected reducer matched 2,746/2,746 comparable checkpoints, compared with 1,947/2,746 for v1. Of 5,594 candidates, 2,848 were unavailable. On 550 comparable checkpoints, the full source also disclosed additional fields. Distinct conflicting purchase reversals rejected 11/30 series and limited the general reducer to 56/74 map prefixes through 600 seconds. [Denominators, skips, reversal evidence and reproduction](audits/GRID_STAGE01_REMEDIATION.md#reconstruction-and-running-application)
