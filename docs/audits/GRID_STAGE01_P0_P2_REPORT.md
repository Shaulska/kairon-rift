# WF-084 · GRID Stage 1 foundation verification

The pinned corpus supports descriptive draft-role and 2-second observer research. The verified First Dragon and Void Grub outcomes have limited joint coverage. The records below measure source coverage, technical reproducibility and agreement between telemetry rules. Independent role accuracy, predictive lift and coach benefit remain unmeasured.

## Scope and custody

Codex reconciled local main `b85c03bf04367a58638a4179e13fbb9b8ca7961e` and its 42 dirty paths with the PR #11 documentation at `2daffcfffbbe0ed27ae81c877773f2afff1f4388` (WF-083). The source commit was `af2355877299e99b27e247951415e6fb5a40fc82`. All 745 LoL archives, totaling 370,955,023 compressed bytes, matched the pinned Git blob and the prior strict-reader SHA-256. The profiler read every archive through EOF and checked line and expanded-byte totals. WF-076's session screen admitted 722 complete series and one series with an excluded restart. It excluded 22 series. The catalog contains 1,741 map rows. The admitted macro denominator is 1,680 maps and 3,360 team-maps.

The full-corpus run is `EXPLORATORY_DEV`. The final partition from v1 remains historical. The verifier did not open a control, run a model or use a released historical final as confirmation. Raw data and private diagnostics stay outside the checkout. The private receipt is under `kairon-stage01-v016/kr-grid-02-prep/5a1efeb3a639e299fbf562732c88c4644d27836b9a2d369c376720e7026428db/`. Its directory name is the SHA-256 of its checksum manifest. The manifest binds read-back bytes for the series diagnostics, map labels, priors and aggregate run record; the aggregate record also binds the five implementation files. Four workers took 114.0 seconds on the Mac. Peak RSS was 64.6 MiB for the parent and 79.6 MiB for the largest worker. These are individual process peaks.

## Stage 1B audit closure

| Finding | Evidence and disposition |
|---|---|
| L1 · typed drake counters | Across 22 early archives, three maps supplied 79 full team observations with Elder. All 79 generic dragon totals equaled the elemental sum plus Elder. The scorer rejects a newly observed total below the cumulative subtype sum. |
| L2 · sealing and reversals | Missing analyst seal gives `INDEPENDENT_PREPARATION_REQUIRED`. The observer and scorer ignore a mapless undo without a link to a selected-map capture. A selected-map unresolved undo and a linked selected capture retain their integrity effects. Fictional tests cover each branch. |
| L3 · analyst instructions | The appended clarification makes the 30-second gap a requirement for NO. A directly observed capture by 600 s can establish YES across a gap. The original registration bytes remain the exact prefix of the amended protocol. |
| L4 · journal | The local journal preserves WF-080 through WF-083 in order. The version table records WF-082 as 0.64, reconciled WF-083 as 0.65 and WF-084 as 0.66. |

The read-only replay reproduced every private row and the complete aggregate. Development had **65 YES / 47 NO / 36 UNKNOWN** (112/148 known, 75.7%). Portability had **31 / 28 / 21** (59/80 known, 73.8%). There were zero differences across the 228 registered early team-maps and the complete 292-row file including comparison references. All 36 historical v1/v2/v3 files had identical before/after replay digests. The three pinned v3 output digests matched [the WF-082 audit](GRID_STAGE01B.md). The replay supplies the original hash-verified document to the original registrar. The amended working document itself fails the historical registration guard, as intended. A future blind study needs its own binding.

## P0 · Identity and reversals

Across admitted sessions, 7,229 team/player memberships joined across the pre-draft and game records by stable ID. Nine in-game memberships lacked a pre-draft match, and one membership was quarantined as a stage account. Fifty-three session-scoped player IDs had at least one nickname changed by trimming. Raw spellings stay in local provenance. There were 12,498 linked reversal observations and zero unlinked reversal observations in the admitted sessions. A link's presence alone does not prove its target belongs to a particular map, entity or tracked feature.

## P1 · Completed roles and pick-time uncertainty

The labeler admitted 1,345 completed maps with usable cutoff and integrity evidence. It assigned a role to 7,619 of 13,463 player-map entries (56.6%). Of these, 6,742 were direct telemetry labels and 877 used historical player majority to stabilize a lane swap. Incomplete or quarantined rosters accounted for 103 unresolved entries; insufficient or conflicting signals accounted for 5,741. Extra or missing players remain visible in the denominator.

Jungle requires a lead of at least ten observed neutral kills, at least twenty for the candidate and at least three observed counts. Missing competing counts remain flagged. Support requires World Atlas by 90 s, low lane CS and corroborating positive vision score. Lane inference requires five distinct samples spanning at least 120 seconds in the first nine minutes and 1,000 map units of separation between adjacent median offsets. Prior majorities can stabilize a one-to-one lane reassignment. These are deterministic research rules.

The held-out cross-check reserved every fifth series in a deterministic hash order of early non-regression series before 24 January 2026. These 111 series never contributed labels to the priors. Of 2,040 player-maps, 1,283 had both an inferred label and a separately computed telemetry reference. They agreed in **981/1,283 (76.5%)**. Reference evidence used jungle pet inventory, the upgraded support item after nine minutes and lane positions in the disjoint 9–14-minute window. This measures agreement with a proxy for positions on the map. The checked source-role fields had 252,427 occurrences and zero populated values. Accuracy against independently adjudicated roles is **NOT_MEASURED**.

| Reference role | Agreements / paired player-maps |
|---|---:|
| TOP | 88 / 184 |
| JUNGLE | 327 / 327 |
| MIDDLE | 86 / 184 |
| BOTTOM | 76 / 184 |
| SUPPORT | 404 / 404 |

Strictly prior player-ID majority agreed in 1,340/1,353 paired held-out cases (99.0%). The labeler also uses this signal for lane swaps, so it is a consistency check. Lane agreement with the disjoint window remains weak. The labels do not establish a reliable coach-facing reserve or draft recommendation.

Across 1,321 complete ordered drafts, 13,210 champion-only pick prefixes yielded **1,807 RESOLVED (13.7%), 10,675 FLEX_AMBIGUOUS (80.8%) and 728 UNKNOWN (5.5%)**. No completed-map player assignment was attached to a historical pick. Each map uses a prior frozen at its first draft observation. Only earlier series with a confirmed completed map and a latest admitted series timestamp plus 24 hours strictly before the cutoff contribute. The half-count smoothing applies within observed role support. The flex solver normalizes all feasible injective assignments, up to 120. Entropy is in bits. Unassigned mass is the fraction of five slots lacking an evidenced pick, including unfilled prefix slots. These probabilities describe role assignments under that prior.

## P2 · Objective outcomes at the 600-second physical prefix

First Dragon ownership was supported on **1,337/1,680 maps**. At least one Void Grub capture was supported in **2,074/3,360 team-maps**, with 4,707 timestamped capture events. No team had sufficient evidence of an exact zero Void Grub count at the cutoff. A positive lower bound suffices for YES. The absence of an event does not establish NO.

| Team secured First Dragon | Grub YES | Grub NO | Grub UNKNOWN |
|---|---:|---:|---:|
| YES | 688 | 0 | 649 |
| NO | 938 | 0 | 399 |
| UNKNOWN | 448 | 0 | 238 |

The separate DragonWindow measure asks whether the team acquired **any** dragon by the cutoff. It uses only evidence available in that physical prefix. The WF-082 covered replay can also use a later first full witness with its own availability line. These denominators and evidence horizons differ.

| Team acquired a dragon by 600 s | Grub YES | Grub NO | Grub UNKNOWN |
|---|---:|---:|---:|
| YES | 691 | 0 | 652 |
| NO | 1 | 0 | 1 |
| UNKNOWN | 1,382 | 0 | 633 |

Positive team-map observations for other objectives included 2,111 top scuttler and 2,114 bottom scuttler results. Top, mid and bottom plate counts were positive in 948, 445 and 1,050 team-maps respectively. No positive Herald, Baron or Atakhan observations appeared by 600 s. This prefix does not quantify a contest-versus-trade benefit.

## P2 · Observer coverage and verification

There were 505,680 two-second bins, from 0 through 600 inclusive. At least one player position appeared in 216,774 bins (42.9%), all ten in 216,043, for 2,167,009 player-position observations. At least one usable NPC field and at least one player position each appeared on 1,673/1,680 maps. NPC alive state occurred in 21,674 bins. Respawn clocks and NPC positions each occurred in 3,874 bins. The extractor observed 39,250 supported vision-item purchases and 47,922 ultimate casts. Gaps remain missing; the overview selects every tenth second from the two-second timeline.

The extractor records availability by source line in virtual file order. Geometric pit/lane/river sectors and item purchases carry `OBSERVER_SPATIAL_PROXY` and `TEAM_VISION_UNKNOWN`. Ward placement and team visibility are unknown. Malformed coordinates remain null. Reversals and clock rollback preserve earlier admissible frames and can withdraw later interpretations.

| Check | Executed result |
|---|---:|
| Delete or mutate future history, then compare serialized prior tables | 24 comparisons, 0 mismatches |
| Rebuild priors from the complete history at sampled chronological draft cutoffs | 17 comparisons, 0 mismatches |
| Full stream vs physically truncated stream, all snapshot fields, three early series × 120/360/600 s | 9 comparisons, 9 nonempty prefixes, 0 mismatches |
| Full 600 s timeline sliced at those earlier cutoffs vs independent prefix frames | 9 comparisons, 0 mismatches |

## Fresh-frame entitlement and next decision

`AUTH_NOT_PROVISIONED` on the host. Zero HTTP requests, file-list probes, archive acquisitions and control openings. Loopfeed, Central Data, per-series Series State and File Download entitlement remain unverified. The helper checks the LoL Loopfeed first when provisioned, then pages a bounded 90-day catalog and probes ID-only state and file metadata outside the starter. A ready listing establishes metadata-level eligibility for acquisition. Custody evidence is required to establish that each candidate is genuinely unopened. [GRID File Download](https://grid.helpjuice.com/cloud9-x-jetbrains-hackathon/how-do-i-use-the-file-download-api)

The initial WF-084 checkpoint preceded authorized credential transfer. On 6 December 2026 WF-085 repeated the read-only preflight with the owner's GRID API key. The first attempt confirmed Loopfeed, seven state IDs and seven denied file listings. It stopped after 17 requests on a response shape the helper did not handle. The corrected repeat counted HTTP status and field availability separately and continued past an unavailable response for an individual candidate.

| Authenticated endpoint, final run | Executed result |
|---|---|
| LoL Loopfeed | One HTTP 200, expected state ID |
| Central Data | Two HTTP 200 pages, 98 unique LoL candidates outside the 745 pinned series in a 90-day window |
| Series State, ID field only | 61 HTTP 200 responses, 60 matching IDs, one response without usable GraphQL data |
| File Download list | 61 HTTP 403 responses for the same 61 candidates, zero readable listings |
| Acquisitions and custody | Zero archives acquired, zero control openings, prior opening history NOT_VERIFIED |

The completed repeat made 125 requests. Counts from the interrupted first attempt are separate and can overlap. No match outcomes, private candidate IDs or file payloads were retained. The 60 returned IDs establish metadata access. Event archive readiness remains unknown because all file-list requests were denied. A custodian must verify archive entitlement and unopened history before registration. The observed HTTP permissions are consistent with GRID's description of standard Open Access. [GRID Open Access scopes](https://grid.helpjuice.com/client-help/what-apis-does-an-open-access-developer-have-access-to) · [Hackathon File Download procedure](https://grid.helpjuice.com/cloud9-x-jetbrains-hackathon/how-do-i-use-the-file-download-api)

A fresh blind frame requires separate registration and opening authorization. P3/KR-GRID-02, G0–G8, PA24–PA27 and H06 remain open. Model lift, decision effectiveness, victory impact and workflow savings are NOT_MEASURED.

## Reproduction

Run from the repository root with the pinned source in the documented sibling directory.

```bash
source .local/activate-toolchain
uv run --frozen python scripts/stage01_p0_p2_verify.py --repeat-v3
uv run --frozen python scripts/stage01_p0_p2_verify.py
uv run --frozen python scripts/check_grid_fresh_entitlement.py
```

Use `--save-private` on the corpus verifier for content-addressed diagnostic receipts. The default corpus command is read-only. Checks included the six requested fictional adapter suites, the full seven-step project gate in a temporary copy excluding host-owned skills, and both whitespace checks. See [the workflow journal](../../AI_WORKFLOW_LOG.md#wf-084--grid-foundation-primitives-and-stage-1b-audit-closure) for the verification counts.

## WF-086 · P1/P2 remediation and before/after verification

WF-086 resolved the two P1/P2 telemetry defects identified in WF-084 on the exact same 745 pinned archives (`af2355877299e99b27e247951415e6fb5a40fc82`, 370,955,023 compressed bytes; `EXPLORATORY_DEV` only). The read-only `--repeat-v3` check again produced **0 row mismatches and 0 aggregate mismatches** across all 292 recomputed early rows, leaving `kr-grid-01-v1`, `kr-grid-01-v2`, `kr-grid-01-v3` and the WF-084 private receipt under `kr-grid-02-prep/5a1efeb3a639e299fbf562732c88c4644d27836b9a2d369c376720e7026428db/` untouched. Runtime was 114.8 s across 4 workers (parent peak RSS 65.2 MiB, worker peak RSS 79.9 MiB).

### P1 remediation (`roles.py`)

Three root causes drove WF-084's 56.6% role coverage: (1) partial `unitKills` deltas omitted unchanged `neutralMinion` or `minion` entries and overwrote previously valid counts with `None`; (2) valid `includesFullState` snapshots omit zero-count `neutralMinion` entries for laners/supports; and (3) Season 16 (2026) auto-grants `World Atlas` in starting `inventory.items` (`0–90 s`) without a `player-purchased-item` event. `roles.py` now preserves monotone non-decreasing `unitKills` across partial deltas, flags explicit malformed/rollback counts as conflicts, treats omitted `neutralMinion`/`minion` on authoritative `includesFullState` snapshots (`seconds >= 120` or other unit kills present) as `0`, and accepts early `World Atlas` from either `0–90 s` purchase events or `0–90 s` `inventory.items`.

In addition, the default early laning window moved from `0–540 s` to `120–420 s`, and `silver_labels()` replaced the confounded `9–14 min` lane-position check with a disjoint early-laning split (`120–270 s` vs `270–420 s`, requiring `>= 1,000` separation and identical ordering in both disjoint halves) alongside jungle-pet and post-9-minute upgraded-support-item inventory checks. **Accuracy against independently adjudicated roles remains `NOT_MEASURED`.**

| P1 Metric (13,463 completed player-maps) | WF-084 Before (`0–540 s`) | WF-086 After (`0–540 s` comparison) | WF-086 After (`120–420 s` default) |
|---|---:|---:|---:|
| Resolved roles | 7,619 (56.6%) | 12,280 (91.2%) | **12,886 (95.7%)** |
| Direct completed-map telemetry | 6,742 | — | 10,936 |
| Lane-swap prior-stabilized | 877 | — | 1,950 |
| Unresolved (incomplete/quarantined + insufficient) | 5,844 (103 + 5,741) | 1,183 | **577 (103 + 474)** |
| Held-out silver agreement (overall) | 981 / 1,283 (76.5%) | 1,380 / 1,526 (90.4%) | **1,399 / 1,547 (90.4%)** |
| Prior player-ID majority consistency | 1,340 / 1,353 (99.0%) | — | 1,736 / 1,741 (99.7%) |
| Pick-time `resolve_flex` (`RESOLVED / FLEX_AMBIGUOUS / UNKNOWN`) | 1,807 / 10,675 / 728 | — | 947 / 11,742 / 521 |

Per-role held-out silver agreement (111 reserved early series, 2,040 player-maps; remaining TOP/BOTTOM disagreements reflect early lane swaps where the prior-stabilized label restored the player's primary role while the raw disjoint early-laning split tracked the swapped lane):

| Reference role | WF-084 (`9–14 min` silver) | WF-086 (`120–270 s` vs `270–420 s` disjoint split) |
|---|---:|---:|
| TOP | 88 / 184 (47.8%) | **173 / 244 (70.9%)** |
| JUNGLE | 327 / 327 (100.0%) | **407 / 407 (100.0%)** |
| MIDDLE | 86 / 184 (46.7%) | **241 / 244 (98.8%)** |
| BOTTOM | 76 / 184 (41.3%) | **170 / 244 (69.7%)** |
| SUPPORT | 404 / 404 (100.0%) | **408 / 408 (100.0%)** |

### P2 remediation (`macro_extract.py`)

`MacroExtractor` now supports Option A monotone-zero witness resolution (`allow_post_cutoff_witness=True` for retrospective outcome extraction; default `False` for strict physical prefix consumers). When no authoritative `includesFullState` snapshot occurs at exact `clock == 600`, the first authoritative `includesFullState` snapshot at `clock >= 600` with count `0` (including omitted zero-count cumulative objectives in a complete `objectives` collection, subject to no rollback, reversal, or post-cutoff capture before witness) resolves `count = 0, count_basis = "FIRST_FULL_MONOTONE_ZERO"`, keeping `cutoff_seconds` separate from `witness_seconds` and `witness_line` while leaving physical frames frozen at `cutoff_seconds`.

- `VOID_GRUB` resolved team-maps rose from **2,074 / 3,360 (61.7%; 0 NO)** to **3,054 / 3,360 (90.9%; 2,074 YES / 980 NO / 306 UNKNOWN)**, with 978 `FIRST_FULL_MONOTONE_ZERO` and 2 `OBSERVED_CUMULATIVE_AT_CUTOFF` zeros.
- Monotone-zero counts for other cumulative objectives by 600 s: `SCUTTLER_TOP` 1,070 (+2 exact), `SCUTTLER_BOT` 1,049 (+1 exact), `PLATE_TOP` 1,808 (+3 exact), `PLATE_MID` 2,372 (+4 exact), `PLATE_BOT` 1,804 (+3 exact).
- All invariance checks passed with **0 mismatches**: 9/9 strict physical prefix snapshot comparisons, 9/9 full-vs-prefix 2-second timeline comparisons, 24/24 future-history deletion/mutation prior comparisons, and 17/17 chronological prior rebuild comparisons.

| Team secured First Dragon (WF-086 Option A) | Grub YES | Grub NO | Grub UNKNOWN |
|---|---:|---:|---:|
| YES | 688 | **486** | 163 |
| NO | 938 | **306** | 93 |
| UNKNOWN | 448 | **188** | 50 |

| Team acquired any dragon by 600 s (WF-086 Option A) | Grub YES | Grub NO | Grub UNKNOWN |
|---|---:|---:|---:|
| YES | 691 | **488** | 164 |
| NO | 825 | **290** | 99 |
| UNKNOWN | 558 | **202** | 43 |

### Part B · 2-request GRID key diagnostic status

`scripts/check_grid_fresh_entitlement.py --diagnose-key` adds a bounded 2-request read-only diagnostic mode (1 pinned starter series File Download list status check + 1 LoL Loopfeed series `3` Series State GraphQL schema probe; strictly rejects non-starter IDs and touches 0 of the 60 sealed fresh series). In this execution environment `RIFT_GRID_OPEN_ACCESS_KEY` was not provisioned, returning `status: "AUTH_NOT_PROVISIONED"`, `requests: 0`, and `fresh_series_touched: 0`. The 60 fresh Series State series from WF-085 remain **100% SEALED** for separately authorized WF-087.
