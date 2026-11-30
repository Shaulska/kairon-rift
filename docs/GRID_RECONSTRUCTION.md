# GRID Observed-State Reconstruction — E10/E05

**Status:** First conservative implementation, awaiting real-feed semantic validation and full project CI. This module produces **private observed source evidence** in virtual file order, not historically team-visible or canonically admitted gameplay.

## Interface

- `backend/rift_oracle/adapters/grid/reconstruct.py`: `GridStateReducer`, `ReconstructionLimits`, `ReconstructionError`, `reconstruct_archive`.
- `tests/adapters/test_grid_reconstruct.py`: independently fictional tests only.
- Read only independently manifest-verified external GRID files with the existing `GridArchiveReader`. A supplied commit string alone does not authenticate bytes.
- `reconstruct_archive(reader, expected_series_id)` exhausts the reader and rejects an incomplete file. `GridStateReducer.apply(staged_envelope)` allows inspecting a prefix but does not certify EOF.
- `snapshot()` and `segments()` expose **private full source-state dictionaries**. Do not commit, publish, transmit to an AI provider or export them without independent source-rights and data review.

## Conservative semantics

| Area | Implemented | Not admitted or inferred |
|---|---|---|
| File identity | Match supplied source commit/path, expected series and monotone physical line numbers | Historical receipt or global identity resolution |
| Feed sessions | Explicit `grid-started-feed` creates local segment ordinals; restart isolates state, purchases and invalid fragments | Which segment is authoritative or provider session identity |
| Full update | `includesFullState: true` replaces source `seriesState` | Restored history between observations |
| Partial update | Recursively merge objects and typed-ID-keyed `games`, `teams`, `players`; preserve omissions | Missing value means zero, deletion or empty inventory |
| Explicit changes | Nonentity arrays including inventory replace as given; explicit `null` is retained | Imputed purchases, missing roster, role or objective identity |
| Purchase reversal | `player-!purchased-item` references a prior same-segment purchase, marks its evidence ledger entry once | Deriving inventory from events or reversing unverified gameplay fields |
| Other reversal | Warning, no guessed inverse gameplay | Arbitrary corrections and remakes |
| Game phase | Observed negative clocks, started/finished flags, conflicting states, unknown or unresolved draft/pregame | Official phase, valid timestamp or official draft legality |
| Replay cutoff | Physical file order only, event array order preserved; no timestamp sorting; prefix snapshots immutable | AS_KNOWN_THEN, historical team visibility or latency |
| Outcome | Observed outcome fields remain only where actually encountered | A vetted historical result or model label |
| Diagnostics | Payload-free error codes; atomic per-envelope application; deterministic semantic hash excluding delivery-duplicate diagnostics | Verified source-to-canonical mapping, licensed downstream use |

Source sequence decreases are flagged, not treated as proof of missing events; unknown clock and visibility remain explicitly unresolved. Segments are independent; the reducer does not select or reconcile winners. A full state snapshot does not reconstruct earlier hidden events. Keyed-array merge semantics remain an assumption to validate against real GRID source documentation and multiple schema years.

## Verification and outstanding gates

Isolated execution: **22 fictional pytest tests passed** under Python 3.13.5 and pytest 9.0.2 using a local copy of the existing immutable staged-envelope interface. The pinned project Python 3.12.14 environment, complete `scripts/check_all.py`, PostgreSQL, browser, packaging and live GRID replay **were not run** in this isolated execution environment. Those checks are required before merging or making broader claims.

Before linking to the coaching app: validate the semantic mapping against a hash-verified external GRID file; establish participant/game/feed identity, full-vs-partial array meaning, reversal semantics, and phase chronology; test prefix and restart behavior on reviewed private real data; verify tournament rules/patch, historical availability and TEAM perspective; keep final-state metadata out of earlier decision contexts. Preserve the controls in [GRID_ADAPTER](GRID_ADAPTER.md), [GRID_SOURCE_ADMISSION](GRID_SOURCE_ADMISSION.md), [DATA_AUDIT](DATA_AUDIT.md), [LIVE_CORE](LIVE_CORE.md), and the [first measured audit](audits/GRID_LOL_AUDIT_2026_11_30.md).

**Acceptance boundary:** No AU or LC real-source admission checklist is declared fully passed by these fictional tests. The coaching application still uses its independent synthetic workflow.
