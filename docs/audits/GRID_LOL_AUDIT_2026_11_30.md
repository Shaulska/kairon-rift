# GRID LoL — First Bounded Source Audit

**Project:** Rift Oracle · **Run:** GRID-LOL-2026-11-30-01 · **Date:** 2026-11-30, Europe/Kyiv  
**Scope:** complete supplied LoL metadata inventory and three complete, purposively selected event feeds.  
**Result:** structural read completed within the configured bounds. Canonical gameplay, historical TEAM features and model training are **NOT_ADMITTED**.

This report records actual local measurements. It does not assert that all 745 event feeds were downloaded, that the three selected files form a representative sample, or that the coaching application already uses them. The application still runs its independently fictional first slice.

Related records: [source admission](../GRID_SOURCE_ADMISSION.md), [adapter implementation](../GRID_ADAPTER.md), [audit protocol](../DATA_AUDIT.md), [pinned acquisition manifest](../../data_sources/grid_starter_sample_v1.json), and [machine-readable aggregate summary](grid_lol_summary_2026_11_30.json).

## 1. Source, acquisition and checked scope

The source is the official [Cloud9/GRID starter at commit af2355877299e99b27e247951415e6fb5a40fc82](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/tree/af2355877299e99b27e247951415e6fb5a40fc82). The acquisition manifest contains 13 files totaling **7,560,009 bytes**: three source documents, the LoL series index, six cross-title metadata CSVs, and three compressed LoL feeds. Each acquired file was checked against its pinned Git blob SHA, SHA-256 and byte size. The manifest SHA-256 is `79fd9d0c062c530ac6561f1fbed12991b8c0c888ba0e436bea5a2e089802eb8b`.

Source payloads, exact source-document copies, acquisition timestamps and the full diagnostic report remain outside the project repository. The committed summary contains reviewed counts, structural field measurements and provenance references. No roster table, player record, event payload, normalized match database or decompressed stream is bundled.

The seven CSVs were read completely. Cross-title tables use exact `title == "lol"` filtering; the index is scoped by `lol/series.csv`. Event files were selected for implementation risks: a five-map Cloud9 series, the publisher-reported restart/invalid-fragment case, and an earlier-year feed for schema comparison. This selection is not random and cannot estimate population coverage or model performance.

| Selected source series | Selection purpose | Compressed bytes | Expanded bytes | Envelopes | Nested event objects |
|---|---|---:|---:|---:|---:|
| 2953533 | Cloud9 five-map series in the 2026 inventory | 995,915 | 44,655,652 | 4,300 | 4,789 |
| 2885343 | Explicit feed restart and invalid second fragment | 360,861 | 12,085,196 | 1,585 | 1,754 |
| 2754338 | Earliest inventory series; 2025 schema comparison | 561,603 | 20,848,365 | 2,413 | 2,700 |
| **Total selected feeds** | **3 of 745 indexed feeds** | **1,918,379** | **77,589,213** | **8,298** | **9,243** |

An envelope is one JSONL record. It can contain multiple events. Field occurrences in repeated states are not independent matches or independent research samples.

## 2. Full metadata inventory

| Table or measure | Measured LoL result | Interpretation |
|---|---:|---|
| Series index | 745 rows / 745 distinct series IDs | No duplicated series-ID row in this index |
| Game metadata | 1,741 rows / 1,741 distinct series-session-game keys | Includes invalid and unfinished records |
| Session-valid game rows | 1,697 true / 44 false | Invalid rows occur in 18 distinct series |
| Finished game rows | 1,739 true / 2 false | A metadata flag does not establish an admitted outcome chronology |
| Missing patch / winner / start timestamp | 2 / 2 / 2 rows | Counted independently for each column |
| Nonempty patch versions | 28 | No patch-specific champion or rules crosswalk is established |
| Team / player / character / tournament rows | 45 / 282 / 155 / 45 | Observed source lookup inventory only |
| Roster rows | 17,427 | Participation records, not necessarily ten clean active players per map |

Game-number row counts are **746 / 570 / 316 / 79 / 30** for map numbers 1 through 5. The extra map-1 row relative to the series count is consistent with the repeated-session inventory; game number alone is not an identity. The number of Game 5 rows is conditioned on series reaching that map and is not a random sample of team performance.

The publisher describes metadata as derived from final feed states. Therefore these tables support retrospective discovery and checks, but they are excluded from early draft or map feature contexts until an independently justified availability mapping exists. A final patch, roster, role or winner must not silently become a fact known at the beginning of a series.

### Cloud9 discovery cohort

The implemented discovery rule matches the case-insensitive token prefix `^Cloud9(?:\s|$)` in a LoL team name or supported alias representation, then joins that source team ID to game team fields. Sponsor suffixes are allowed; unrelated strings such as `Cloud90` are excluded. Semicolon-separated aliases and decoded JSON alias arrays are supported.

This rule finds **one source team record, 53 distinct series and 142 game rows**, with no invalid-session rows in that cohort. The cohort has **53 / 45 / 28 / 10 / 6** rows at map numbers 1–5 and 23 nonempty patch versions. It is a retrospective name-matched candidate cohort, not an independently verified historical organization/roster crosswalk. The current audit did not download all 53 Cloud9 feeds.

### Roster incidents

Of 1,741 game keys, 1,724 have ten roster rows and 17 have eleven. Across all rows, 17,415 are labeled active and 12 inactive. Five game keys still have eleven active rows. No duplicate `(series_id, session, game_id, player_id)` key or game without roster rows was found.

The adapter must preserve these observations for review. It must not silently drop the eleventh record, select an arbitrary five-player lineup, or infer that role assignments were known at draft time. The 155 observed characters likewise do not define the complete legal champion universe for any patch.

## 3. Events, full states and field denominators

All three selected files were exhausted successfully. Their 9,243 event array elements were objects. `includesFullState` is true for **190 / 9,243 event objects** and false for the remaining 9,053. Eight events lack a `seriesState` object; the profiler retains them in event denominators.

The following table counts key presence in objects at `events[].seriesState.games[].teams[].players[]`. The denominator is every observed player object at that path, including repeated partial updates. It is not unique players, elapsed time or usable decision windows.

| Field | 2953533: n / 49,690 | 2885343: n / 17,620 | 2754338: n / 27,550 | Observed caveat |
|---|---:|---:|---:|---|
| `money` | 49,690 | 17,620 | 27,550 | Integer presence alone does not settle spendable-versus-earned gold semantics |
| `position` | 48,690 | 17,200 | 26,950 | Ten present values in 2885343 are null; no continuous trajectory or visibility claim |
| `inventory` | 4,517 | 1,162 | 2,261 | Omission in a partial state does not mean empty inventory |
| `currentHealth` | 2,916 | 554 | 1,263 | Missing partial observations are not zero health |
| `experiencePoints` | 2,720 | 490 | 1,120 | Integer observations; timing/cadence and feature meaning still need mapping |
| `visionScore` | 2,720 | 490 | 1,120 | A scalar score is not a ward-location history or TEAM visibility mask |
| `unitKills` | 2,720 | 490 | 1,120 | Array; not an admitted scalar creep-score field |
| `roles` | 2,720 | 490 | 0 | Array present in the two 2026 samples, absent at this path in the 2025 sample |

The corresponding `level` and `creepScore` keys were not observed at this player-object path. Level-increase events exist, but reconstruction of absolute level and the exact CS definition remains a separate transformation task. Absence at a checked path does not prove that equivalent information cannot be derived elsewhere under a validated mapping.

Pick and ban event families are present: **100 `team-picked-character` and 101 `team-banned-character` events** across the sample. The restart case contributes a short invalid fragment, so these counts cannot be treated as a verified legal draft history. Locks, swaps, role disclosure, prior-map pick eligibility and tournament rules were not admitted.

## 4. Time, visibility and knowledge limits

`occurredAt` is present and parses as UTC RFC3339 with three fractional-second digits in **8,298 / 8,298 envelopes**. This confirms observed timestamp syntax and precision. It does not establish source-clock synchronization, historical receipt time, or measured network latency.

The game clock path `events[].seriesState.games[].clock.currentSeconds` is present as an integer in **9,486 / 9,486 observed game-state objects**. There are **121 negative observations**, with a minimum of **-8**. Clock-control and pause/resume event families also occur. Preserve signed source values and distinguish game phases before any canonical conversion; clamping to zero would change evidence.

The configured receipt, ingest, availability and visibility key checks find no recognized paths in any selected file. This is a bounded key search, not proof that every possible equivalent encoding is absent. Historical availability and TEAM perspective remain **UNVERIFIED**. The current importer records the actual time it reads an archive; that timestamp must never be relabeled as when a historical coach received an observation.

A later replay may use an explicitly labeled virtual disclosure policy. Such a replay must retain its assumptions and cannot claim to reproduce the team's historical information set. This milestone does not authorize live coaching or private scrim access.

## 5. Feed sessions, reversals and semantic hazards

| Finding | Measured scope | Required consequence |
|---|---|---|
| Restart with invalid second fragment | 2885343 has two explicit start/end segments. The first has 1,579 envelopes and a final valid flag; the second has six envelopes and a final invalid flag. One sequence decrease occurs. | Keep segment identity separate. Do not merge the second fragment into the valid series history merely because the series ID matches. |
| Sequence jumps | 700 / 263 / 366 jumps in 2953533 / 2885343 / 2754338 | These are discontinuities between observed integer values, not verified missing gameplay events. Do not invent events or missingness rates from them. |
| Purchase reversals | 33 / 15 / 19, totaling 67 explicit `revertedEventId` references | All 67 reference a prior purchase in the same observed segment. Reference resolution is checked; applying rollback and reconstructing inventory are not implemented. |
| Declared IDs | No repeated envelope or event ID observed within any selected file | This does not prove global identity uniqueness or deduplication semantics across every feed. |
| Observed game IDs | Eleven IDs across the selected files; ten last-observed finished game keys have one winner flag, while one restart-fragment game is unstarted and unfinished | Do not report eleven valid completed matches. Final observed flags are not a full outcome/correction audit. |
| Objective event families | Tower completion/destruction families coexist; generic and typed dragon families coexist in the 2026 samples | Reconcile semantic identity before summing objectives; multiple event families can describe one action. |
| Schema variation | Role-field and event-family differences across the selected years | Version the source mapping and handle unsupported fields explicitly. |

No reconstruction, canonical deduplication, rollback or outcome repair is performed by the structural profiler. Its audit-local segment ordinals are observations, not verified provider session identifiers.

## 6. Capability decisions

| Capability | Current readiness | Evidence and remaining gate |
|---|---|---|
| Source discovery and structural reporting | READY_FOR_DESCRIPTIVE within this scope | Pinned metadata, exact file hashes, complete selected reads and explicit denominators |
| Cloud9 historical candidate discovery | READY_FOR_DESCRIPTIVE as a retrospective name-matched cohort | 53 series / 142 game rows; historical identity and full cohort feed audit remain open |
| Pick/ban tendency analysis | BLOCKED for product use | Event families exist; admissible action order, identity, denominators, cutoff and reconstruction still need verification |
| Fearless legality and candidate comparison | BLOCKED | Tournament/date rules, patch-specific legal champions, role feasibility and prior-map admission are unverified |
| Retrospective macro/review integration | BLOCKED pending reconstruction | Positions, economy, inventory and objective families exist; state, cadence, semantic deduplication and visibility require mapping |
| Real-time timing advice and TEAM replay | BLOCKED | Historical receipt/availability and TEAM visibility are unverified; no authorized live source is integrated |
| Inter-map adaptation | BLOCKED for the real source | Valid completed-map history and disclosure need an admitted transition before changing the next plan |
| Event or victory forecasts | NOT_ADMITTED | No point-in-time feature dataset, preregistered experiment, trained model or calibration result |
| Final public demonstration | NOT_ASSESSED | A candidate feed exists; scenario/rules verification and artifact-specific source-term review remain necessary |

The next implementation task is source-specific session/game identity and phase mapping, partial-state reduction and explicit correction handling. Preserve the coach's authority and the victory objective as this data enters the shared series context. Kills remain one possible signal; this audit does not establish strategic advice from kill counts.

## 7. Verification and reproducibility record

The acquisition CLI verifies the pinned 13-file sample and records its manifest hash. The reader checks complete Zstandard frames, exact resource limits, strict JSON parsing and immutable staged content. Synthetic tests cover damaged/truncated files, duplicate keys, non-finite numbers, resource boundaries, partial reads, segment/reversal profiling, metadata joins and output location handling. These tests use independently fictional inputs.

The audit report itself records a caller-provided commit; independent parsed-byte SHA-256 and byte counts were compared with the committed manifest for all seven metadata files and all three feeds. All ten comparisons matched. Source documentation files were separately checked by acquisition. No file name or commit label alone was accepted as origin verification.

Two complete real-file runs with the same finalized code, manifest-bound bytes and limits produced **byte-identical reports**. Their deterministic `audit_content_hash` is `sha256:225a8cba73f3da5d4fbad665d1d8f36409a7f15800b011d7b15b46942833245d`. AU12 passes for this structural inventory/report scope. This does not establish canonical-state or model reproducibility.

| Executed check | Result and boundary |
|---|---|
| Fresh acquisition through the implemented CLI | PASS: 13 downloaded files / 7,560,009 bytes; all sizes and both digests verified; temporary verification copy removed |
| Cached acquisition verification | PASS: all 13 existing files reused only after verification |
| Parsed bytes versus committed manifest | PASS: seven CSVs and three compressed feeds match their declared SHA-256 and byte size |
| Complete real audit repeated | PASS: two complete selected-scope reports, byte-identical |
| `uv run python -m pytest tests -q` | PASS: 133 tests and 32 subtests, including 104 adapter tests; one upstream Starlette/httpx deprecation warning |
| `uv run python scripts/check_all.py` | PASS: ten generated schemas, TypeScript drift checks, the full Python suite, client type/build checks, documentation and working/staged whitespace |
| Wheel packaging | PASS: wheel built and all four GRID implementation modules confirmed present |
| Browser scenario | Not rerun for this source-tooling change; UI and HTTP behavior are unchanged, with prior evidence in FIRST_SLICE_VERIFICATION |
| Model / coach / JetBrains evaluation | NOT_RUN / NOT_RUN / NOT_RECORDED |

The accompanying aggregate summary retains the report file hash, environment versions and verification counts. Staged-file review confirmed that all 28 changed files are original project artifacts or approved references/summaries, with no raw data, metadata CSVs or row-level extracts. The full report stays external, because provider-defined keys and taxonomy values are not automatically safe for prompts or publication. The committed summary uses selected aggregate fields and no source records.

The primary agent reviewed integration, source binding and publication scope; a separate agent reviewed audit boundaries, alias handling and output safety. Review identified and corrected token-prefix matching, semicolon alias handling, the overly broad report-sanitization claim, JSON-versus-CSV boolean classification and the external-hardlink overwrite risk. The reader's complete-frame check addresses an observed truncated-stream acceptance behavior in the pinned decompressor. A progress-message arithmetic error was corrected: the per-file envelope counts sum to **8,298**, not the earlier 7,898.

This record establishes a bounded source-processing foundation. Remaining AU gameplay, correction, visibility, feature and research gates keep their separate status in [DATA_AUDIT](../DATA_AUDIT.md). No JetBrains work session, coach study, token/time saving, model quality or win-rate benefit is inferred from these checks.
