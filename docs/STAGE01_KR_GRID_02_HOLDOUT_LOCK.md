# KR-GRID-02 · Prospective `FRESH_HOLDOUT` Pre-Registration Lock & Model Freeze

**Status:** `LOCKED_BEFORE_FRESH_HOLDOUT_OPENING` (WF-088 Part C — zero fresh series touched prior to lock creation)
**Evaluation Regime:** Single-shot prospective `FRESH_HOLDOUT` (zero tuning, zero refitting, zero post-hoc exclusions)
**Serving Admission:** `MODEL_NOT_ADMITTED` (remains enforced pending owner review, independent G0–G8 audit, PA24–PA27, and H06)
**Parent Protocol:** [STAGE01_KR_GRID_02_PROTOCOL.md](STAGE01_KR_GRID_02_PROTOCOL.md)

## 1. Cryptographic Pre-Lock Manifest (Recorded Before Any Fresh Series Request)

| Artifact | Location | SHA-256 |
|---|---|---|
| Protocol specification | `docs/STAGE01_KR_GRID_02_PROTOCOL.md` | `aaad0c418e71063acaf6905d132380586af74da0f0b18f22f785854cf6b26e7d` |
| Frozen starter manifest (`checksums.json`) | `../stl-hackathon-2026-grid-starter/kairon-stage01-v016/kr-grid-02-frozen/checksums.json` | `a6b4c9fb9fce58254c808e3db107e717acf34ddef8551f4a1bb197de25b7f0ba` |
| `frozen_manifest.json` | `.../kr-grid-02-frozen/frozen_manifest.json` | `07d83fb32225aabe6afff90ca7e3ed7d5f0a064735576ad0a0b183d8df7faaf7` |
| `starter_prequential_state.json` | `.../kr-grid-02-frozen/starter_prequential_state.json` | `c2912ecb600e0a07bc5bd9c7f0198fb26be91fb964fe5a08b0b0fe5630b4b7e5` |
| `b1_cb.cbm` | `.../kr-grid-02-frozen/b1_cb.cbm` | `4308802542a554ef324c61edd16da3eb0d187104340ccdf333063946b704c050` |
| `b2_compact_cb.cbm` | `.../kr-grid-02-frozen/b2_compact_cb.cbm` | `ab1921e304a4a309603b0a0f5517258ecde7127e29c0db1ec00f50b1d8ef1d2f` |
| `b2_cb.cbm` | `.../kr-grid-02-frozen/b2_cb.cbm` | `9788292816bc02e07b1d8e9c390ec1340d08ee554723f87f32fc3a991c383c63` |
| `m02_cb_pick.cbm` | `.../kr-grid-02-frozen/m02_cb_pick.cbm` | `5ee4333f17b3ae09ec2aed2410c9f40061f2af055cbe0cf412ea6e3904895ca3` |
| `m02_cb_ban.cbm` | `.../kr-grid-02-frozen/m02_cb_ban.cbm` | `d33f3b0fe8ba3e88f1047bd30dcd0a2912947158b44a6f2731bc19ab52e69564` |

**Starter corpus provenance:** Pinned GRID Starter commit `af2355877299e99b27e247951415e6fb5a40fc82` (745 archives; 720 completed non-regression starter series ingested into `starter_prequential_state.json`; `train` champion vocabulary = `142`). Zero parameters, hyperparameters, or calibrators were fit on `late_dev` or on any fresh holdout series (`dev_scale_parity_max_diff = 0.0` against WF-087 `kr_grid_02_dev_summary.json`).

**Starter release & embargo boundary:**
- `max_starter_released_at`: `2026-10-13T00:56:55.554000+00:00`
- `embargo_floor_utc` (`max_starter_released_at + 24h`): `2026-10-14T00:56:55.554000+00:00`

## 2. Part A Read-Only Diagnostic Confirmation (`0` Fresh Series Touched)

Before locking, WF-088 Part A executed read-only endpoint diagnostics touching zero fresh series:
- `scripts/check_grid_fresh_entitlement.py --diagnose-key` (2 requests):
  - Pinned starter File Download list: `HTTP 403` (`ACCESS_DENIED`, `starter_ready_grid_events: null`).
  - Public Loopfeed series `"3"` Series State schema: `HTTP 200` (`SCHEMA_OK`, `games_present: true`, `game_count: 5`, `draft_actions_present: true`, `teams_won_side_present: true`, `players_character_present: true`).
- Clean read-only field verification on public Loopfeed `"3"` (`HTTP 200`) and one pinned starter Central Data record (`HTTP 200`): confirmed `seriesState { id valid started finished updatedAt startedAt format teams { id name score won } games { id sequenceNumber started finished startedAt titleVersion { name } draftActions { sequenceNumber type drafter { id } draftable { id name } } teams { id name side won players { id character { id name } } } } }` and Central Data `allSeries` / `series { id startTimeScheduled updatedAt }`.

## 3. Frozen Model Roster & Pre-Declared Endpoints

### 3.1. M01-v2 / M04 — Orientation-Free Map Victory
- **Frozen models (all trained on starter `train`, tuned on starter `tune`, calibrated via intercept-free `SymmetricCalibrator` on starter `cal`):**
  - `B0_side` (1-dim side baseline; `cal` scale `1.9550`)
  - `B1_lr` (4-dim team Elo/WR/experience; `elo_k=24.0`, `l2=5.0`, `cal` scale `0.4748`)
  - `B1_cb` (4-dim antisymmetric CatBoost; `depth=4, l2_leaf_reg=30.0`, `cal` scale `0.4192`)
  - `B2_compact_lr` (9-dim `B1` + 5 dense draft/role/Fearless features; `l2=5.0`, `cal` scale `0.4285`)
  - `B2_compact_cb` (9-dim antisymmetric CatBoost; `depth=3, l2_leaf_reg=10.0`, `cal` scale `0.4105`)
  - `B2_cb` (293-dim `B2_compact` + 284 train-vocab pick/ban one-hots; `depth=3, l2_leaf_reg=15.0`, `cal` scale `0.5482`)
- **Primary comparisons:** `B2_compact_cb`, `B1_cb`, and `B1_lr` vs `B0_side`.
- **Secondary comparisons:** `B2_compact_lr` and `B2_cb` vs `B0_side`; `B2_compact_cb` vs `B1_cb` and `B1_lr`; `B2_compact_lr` vs `B1_lr`; `B2_cb` vs `B1_cb`.
- **Metrics:** Binary Log Loss (primary), Brier Score (secondary), ROC AUC, 10-bin ECE, exact orientation symmetry max error (`|P(A>B) + P(B>A) - 1.0| <= 1e-12`), paired 2,000-draw whole-series clustered bootstrap 95% CIs (`seed = 20261206`), and `warm_team`/`cold_team` + `seen_patch`/`unseen_patch` subgroup breakdowns (plus `draft_complete_only` check if any valid map lacks a complete 20-step draft).

### 3.2. M02-v2 — Opponent Draft Range (`PATCH_POOL_MINUS_FEARLESS`)
- **Legal pool provenance:** `pool_basis = "PATCH_POOL_MINUS_FEARLESS"`, `pool_basis_caveats = ["DISABLEMENTS_UNVERIFIED"]`. Official historical champion rosters `P(patch)` are fetched read-only from `https://ddragon.leagueoflegends.com` matched to each map's exact `titleVersion.name` patch and cached with SHA-256 digests under `kr-grid-02-holdout/ddragon-rosters/` (zero GRID selections or private IDs sent to third parties). Zero silent pool expansion: any observed action outside `C_i` is quarantined and reported explicitly.
- **Frozen models (separate Picks and Bans fits; trained on `train`, tuned on `tune`, `M02_CB_rank` temperature calibrated on `cal`):**
  - `M02_B0_pop` (`alpha = 50.0` for both Picks and Bans)
  - `M02_L2_cond` (`l2 = 0.1` conditional multinomial logit over `C_i`)
  - `M02_CB_rank` (CatBoost `QuerySoftMax` ranker; `cal` temperatures `4.0189` Picks / `2.8462` Bans)
- **Primary comparison (Picks & Bans separately):** `M02_L2_cond` vs `M02_B0_pop`.
- **Secondary comparison (Picks & Bans separately):** `M02_CB_rank` vs `M02_B0_pop` and `M02_CB_rank` vs `M02_L2_cond`.
- **Metrics:** Multiclass Log Loss over `C_i` (primary), Recall@5, Recall@10, MRR, mean `Other@5` and `Other@10` residual mass, max probability normalization error (`<= 1e-12`), quarantined out-of-set action count, paired 2,000-draw whole-series clustered bootstrap 95% CIs (`seed = 20261206`), and P11 Blind Pick % coverage (`RESOLVED` / `BLIND` / `RESPONSE` / `FLEX_AMBIGUOUS` / `UNKNOWN`).

### 3.3. M06 / M07-v2 — First Dragon vs Void Grubs & Spatial Proxies
- **Pre-declared status:** `FILE_DOWNLOAD_BLOCKED / NOT_EVALUATED_ON_FRESH_HOLDOUT`. Part A confirmed GRID File Download API returns `HTTP 403 ACCESS_DENIED`, and Series State GraphQL does not carry event-stream 2-second coordinates or Void Grubs / First Dragon timeline witnesses. No archive downloads are permitted in WF-088.

## 4. Deterministic Candidate Query, Eligibility Rules, and State Regimes

### 4.1. Central Data Query & Overlap Guard
- **Endpoint:** `https://api-op.grid.gg/central-data/graphql` (`allSeries`, `titleId: "3"` League of Legends, `orderBy: StartTimeScheduled`).
- **Time window:** `startTimeScheduled` in `[window_start, window_end]` where `window_start = max(now_utc - 90 days, embargo_floor_utc)` (`2026-10-14T00:56:55.554000+00:00`) and `window_end = now_utc` recorded at run start.
- **Deterministic pagination cap (matching `scripts/check_grid_fresh_entitlement.py`):** `PAGE_SIZE = 50`, `MAX_PAGES = 10`, `MAX_SERIES_PROBES = 120`.
- **Strict exclusion guard:** Every candidate series ID is verified numeric (`[0-9]{1,18}`), strictly outside all 745 starter schedule IDs and Loopfeed `"3"`, and strictly `scheduled_start > embargo_floor_utc`. Any overlap aborts with a hard error. Candidates are ordered deterministically by `(scheduled_start, series_id)`. Zero manual exclusions.

### 4.2. Deterministic Eligibility Rules (Series State)
- **Series eligibility:** `seriesState` non-null, `id` matches candidate, `valid != false`, `started == true`, `finished == true`, non-empty `games` list, and valid UTC release timestamp (`released_at = max(seriesState.updatedAt or central.updatedAt, max(game.startedAt))`).
- **Map outcome eligibility (`outcome_valid`):** `game.started == true`, `game.finished == true`, exactly 2 teams with non-empty IDs, unique `side` in `{"blue", "red"}`, boolean `won`, and exactly one winner.
- **Draft eligibility (`draft_complete`):** `outcome_valid == true`, `len(draftActions) == 20`, integer `sequenceNumber` contiguous `1..20`, valid `pick`/`ban` types (5 picks and 5 bans per side), valid `drafter.id` matching one of the two teams, non-empty `draftable.name`, and 20 distinct champion names in the map. Fearless carryover (`fearless_prior_picks`) is the union of `blue_picks` and `red_picks` from earlier `draft_complete` games of the same series.
- **M02 patch eligibility:** `draft_complete == true` AND `titleVersion.name` resolves to an official historical Riot Data Dragon champion roster (never substituted with latest patch).

### 4.3. Pre-Declared State Regimes
1. **Primary — `WALK_FORWARD_24H_EMBARGO`:** Initializes from `starter_prequential_state.json` (720 non-regression starter series). Registers eligible fresh holdout series chronologically and ingests an earlier holdout series ONLY once `series.released_at + 24h < next_map.as_of` (updating Elo, team win-rates, champion win-rates, draft action counters, and seen patches; P1 role priors remain starter-frozen because Series State lacks event-stream lane/CS/vision telemetry).
2. **Sensitivity — `STATIC_STARTER_STATE`:** Initializes from the identical `starter_prequential_state.json` with zero state updates during holdout.

## 5. Custody Boundary & Admission Statement

- **Local custody:** Zero prior local reads of fresh holdout outcomes or drafts by Kairon Rift before this lock (`local_kairon_rift_prior_reads = 0`). External provider/public viewing history is outside local custody (`prior_external_opening_history = UNVERIFIED_EXTERNAL`).
- **Single-shot rule:** `scripts/stage01_kr_grid_02_holdout.py --evaluate-holdout` verifies this lock document's SHA-256, `STAGE01_KR_GRID_02_PROTOCOL.md` SHA-256, and every file in `kr-grid-02-frozen/checksums.json` before making any request, executes once, and refuses overwrite by default.
- **Admission:** Regardless of holdout metrics, `MODEL_NOT_ADMITTED` remains enforced in code, contracts, and UI. Promotion requires separate owner review, independent G0–G8 audit, PA24–PA27 verification, and H06 coach-decision evaluation.
