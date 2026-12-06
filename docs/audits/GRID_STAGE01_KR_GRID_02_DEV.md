# Stage 1 — `KR-GRID-02` `EXPLORATORY_DEV` Report (WF-086 / WF-087 Part B)

**Date:** 2026-12-06  
**Status:** Executed on all 745 pinned GRID starter archives (`EXPLORATORY_DEV` only; non-confirmatory)  
**Model admission:** `MODEL_NOT_ADMITTED` (no model promoted to serving; `G0–G8`, `PA24–PA27`, and `H06` remain OPEN / `NOT_MEASURED`)  
**Prospective holdout custody:** The 60 fresh Series State LoL series discovered in WF-085 remain **100% SEALED** (`0` requests issued against any fresh series during WF-086 or WF-087 Part B) for separately authorized `FRESH_HOLDOUT` confirmation once `RIFT_GRID_OPEN_ACCESS_KEY` is provisioned.

## 1. Scope, Custody, and Provenance

- **Protocol:** [STAGE01_KR_GRID_02_PROTOCOL](../STAGE01_KR_GRID_02_PROTOCOL.md) (`SHA-256: aaad0c418e71063acaf6905d132380586af74da0f0b18f22f785854cf6b26e7d`)
- **Runner:** [stage01_kr_grid_02.py](../../scripts/stage01_kr_grid_02.py) (`seed = 20261206`, `2,000`-draw whole-series clustered paired bootstrap; WF-087 Part B added `heapq` embargo queue and compact 9-dim `B2_compact_lr`/`B2_compact_cb`)
- **Pinned source corpus:** `af2355877299e99b27e247951415e6fb5a40fc82` (745 LoL `.jsonl.zst` archives, `370,955,023` compressed bytes; 723 admitted series across 1,670 non-regression admitted maps after excluding 22 structurally invalid series and the 3 regression series (10 admitted maps; 11 catalog rows))
- **Private artifact directory (outside Git):** `../stl-hackathon-2026-grid-starter/kairon-stage01-v016/kr-grid-02-exp/`
  - `checksums.json` manifest `SHA-256`: `027711d5008b2a472d65c60ffa4cacdf8940b765b265089e241fe91dfd256460`
  - `extracted_corpus.json` `SHA-256`: `0d8e6473c1145a5259427f5cfc411747242fef8d6c293446a62f564885c7c55d`
  - `kr_grid_02_dev_summary.json` `SHA-256`: `8f55fa858efcb1cc8149c4f41a4aca1a6c55230720a3864c30debad1c3223ded`
  - `ddragon-rosters/versions.json` `SHA-256`: `e7021a1814013094cb44827f8fbbe73710b464a86035a126a3d5ac36f9d61a86` (28/28 historical Riot Data Dragon patch rosters `15.1.1`–`16.17.1` cached locally with individual SHA-256 checksums)
- **Runtime and memory (macOS arm64, 4 workers):**
  - Initial 745-archive extraction pass: `109.5 s` (worker peak RSS `179.2 MiB`)
  - Full modeling run on cached corpus (`M01/M04` `29.0 s`, `M02` `109.2 s`, `M06/M07` `0.0 s`): `146.4 s` total, parent peak RSS `954.9 MiB`
- **Why `EXPLORATORY_DEV`:** Because the `kr-grid-01-v1` late split was previously opened in WF-077, all `late_dev` figures below are strictly exploratory development estimates and cannot be cited as confirmatory holdout evidence.

## 2. M01-v2 / M04 — Pre-Game & Draft Map-Outcome Suite (`B0 -> B1 -> B2`)

### 2.1. Denominators and Selected Hyperparameters

- **Valid completed non-regression maps:** `1,335 / 1,670` (`train`: `742` maps / `401` series; `tune`: `216` maps / `98` series; `cal`: `95` maps / `66` series; `late_dev`: `282` maps / `102` series)
- **Train champion vocabulary (`B2_lr` / `B2_cb`):** `142` champions observed in `train` (`B2_compact_*` excludes the `284`-dim sparse champion one-hots and uses only `B1` + the `5` dense draft/role/Fearless features = `9` dims)
- **Selected on `tune` / calibrated on `cal`:**
  - Prequential Elo `K = 24.0` (strict `+24 h` series-completion embargo; side-neutral; cold teams initialized at `1500.0`)
  - `B0_side`: intercept-free side indicator (`cal` scale `1.9550`)
  - `B1_lr`: L2 `5.0` (`cal` scale `0.4748`)
  - `B1_cb`: depth `4`, `l2_leaf_reg = 30.0` (`cal` scale `0.4192`)
  - `B2_compact_lr`: 9 dense features, L2 `5.0` (`cal` scale `0.4285`)
  - `B2_compact_cb`: 9 dense features, depth `3`, `l2_leaf_reg = 10.0` (`cal` scale `0.4105`)
  - `B2_lr`: L2 `150.0` (`cal` scale `1.3841`)
  - `B2_cb`: depth `3`, `l2_leaf_reg = 15.0` (`cal` scale `0.5482`)
- **Orientation symmetry check (`max |P(A>B) + P(B>A) - 1|` across all four splits):**
  - `B0_side`: `2.22e-16` · `B1_lr`: `2.22e-16` · `B1_cb`: `2.22e-16` · `B2_compact_lr`: `2.22e-16` · `B2_compact_cb`: `2.22e-16` · `B2_lr`: `4.44e-16` · `B2_cb`: `2.22e-16` (all `<= 1e-12` gate passed)

### 2.2. Main `EXPLORATORY_DEV` Results (`late_dev`: 282 Maps, 102 Series)

| Model | Train Log Loss | Tune Log Loss | Cal Log Loss | `late_dev` Log Loss | `late_dev` Brier | `late_dev` AUC | `late_dev` ECE (10-bin) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `B0_side` | 0.6930 | 0.6915 | 0.6887 | 0.6882 | 0.2475 | 0.5000 | 0.0023 |
| `B1_lr` | 0.6560 | 0.6619 | 0.6627 | 0.6461 | 0.2269 | 0.6906 | 0.0843 |
| `B1_cb` | 0.6321 | 0.6582 | 0.6572 | 0.6430 | 0.2254 | 0.6867 | 0.0647 |
| `B2_compact_lr` | 0.6569 | 0.6638 | 0.6675 | 0.6503 | 0.2289 | 0.6899 | 0.0991 |
| `B2_compact_cb` | 0.6296 | 0.6571 | 0.6581 | **0.6416** | **0.2247** | **0.6979** | 0.0934 |
| `B2_lr` | 0.6426 | 0.6871 | 0.6781 | 0.6648 | 0.2360 | 0.6666 | 0.1039 |
| `B2_cb` | 0.6042 | 0.6571 | 0.6535 | 0.6424 | 0.2253 | 0.6837 | 0.0587 |

### 2.3. Paired 2,000-Draw Series-Clustered Bootstrap on `late_dev` (Negative Delta = Improvement)

| Comparison | Log Loss Delta (Mean) | Log Loss 95% CI | Brier Delta (Mean) | Brier 95% CI |
|---|---:|---|---:|---|
| `B1_lr - B0_side` | -0.0421 | `[-0.0631, -0.0222]` | -0.0206 | `[-0.0310, -0.0109]` |
| `B1_cb - B0_side` | -0.0452 | `[-0.0711, -0.0212]` | -0.0221 | `[-0.0346, -0.0104]` |
| `B2_compact_lr - B0_side` | -0.0379 | `[-0.0578, -0.0189]` | -0.0186 | `[-0.0284, -0.0093]` |
| `B2_compact_cb - B0_side` | **-0.0467** | `[-0.0699, -0.0243]` | **-0.0228** | `[-0.0342, -0.0119]` |
| `B2_lr - B0_side` | -0.0234 | `[-0.0386, -0.0084]` | -0.0115 | `[-0.0190, -0.0041]` |
| `B2_cb - B0_side` | -0.0459 | `[-0.0753, -0.0189]` | -0.0223 | `[-0.0364, -0.0092]` |
| `B2_compact_lr - B2_lr` | -0.0145 | `[-0.0277, -0.0018]` | -0.0071 | `[-0.0135, -0.0009]` |
| `B2_compact_lr - B1_lr` | +0.0041 | `[+0.0005, +0.0078]` | +0.0020 | `[+0.0003, +0.0037]` |
| `B2_compact_cb - B1_cb` | -0.0014 | `[-0.0073, +0.0044]` | -0.0007 | `[-0.0034, +0.0019]` |
| `B2_compact_cb - B1_lr` | -0.0046 | `[-0.0115, +0.0020]` | -0.0022 | `[-0.0056, +0.0010]` |
| `B2_lr - B1_lr` | +0.0187 | `[+0.0037, +0.0339]` | +0.0091 | `[+0.0018, +0.0165]` |
| `B2_cb - B1_cb` | -0.0006 | `[-0.0098, +0.0089]` | -0.0002 | `[-0.0045, +0.0043]` |
| `B2_cb - B1_lr` | -0.0038 | `[-0.0169, +0.0096]` | -0.0016 | `[-0.0080, +0.0048]` |

### 2.4. `late_dev` Subgroup Diagnostics

| Subgroup (`n_maps`) | `B0_side` LL / AUC | `B1_lr` LL / AUC | `B1_cb` LL / AUC | `B2_compact_lr` LL / AUC | `B2_compact_cb` LL / AUC | `B2_lr` LL / AUC | `B2_cb` LL / AUC |
|---|---:|---:|---:|---:|---:|---:|---:|
| Warm-team (`275`) | 0.6897 / 0.5000 | 0.6455 / 0.6933 | 0.6424 / 0.6890 | 0.6495 / 0.6929 | 0.6411 / 0.7007 | 0.6636 / 0.6745 | 0.6412 / 0.6871 |
| Cold-team (`7`) | 0.6298 / 0.5000 | 0.6702 / 0.5000 | 0.6654 / 0.5000 | 0.6795 / 0.3333 | 0.6593 / 0.8333 | 0.7114 / 0.5000 | 0.6880 / 0.5000 |
| Seen patch (`212`) | 0.6914 / 0.5000 | 0.6527 / 0.6688 | 0.6498 / 0.6702 | 0.6560 / 0.6690 | 0.6476 / 0.6803 | 0.6695 / 0.6514 | 0.6535 / 0.6567 |
| Unseen patch (`70`) | 0.6787 / 0.5000 | 0.6264 / 0.7262 | 0.6225 / 0.7143 | 0.6330 / 0.7228 | 0.6231 / 0.7228 | 0.6505 / 0.6922 | 0.6088 / 0.7364 |

**Diagnostic reading (`EXPLORATORY_DEV`):**
- Prequential team strength and Fearless context (`B1_lr`, `B1_cb`) deliver a clear, consistent reduction in log loss and Brier score over side-only `B0_side` (`-0.0421` to `-0.0452` log loss, 95% CIs entirely below `0`).
- Adding high-dimensional one-hot bag-of-champions indicators (`B2_lr`) degrades linear generalization relative to `B1_lr` (`+0.0187` log loss, `[+0.0037, +0.0339]`). Dropping the `284`-dim sparse champion one-hots (`B2_compact_lr`) recovers most of that loss (`-0.0145` vs `B2_lr`, `[-0.0277, -0.0018]`), though linear `B2_compact_lr` still trails `B1_lr` slightly (`+0.0041`, `[+0.0005, +0.0078]`).
- Nonlinear `B2_compact_cb` (9 dense features) attains the best point estimates on `late_dev` Log Loss (`0.6416`, `-0.0467` vs `B0_side`), Brier (`0.2247`), and AUC (`0.6979`, warm-team `0.7007`), though its delta over `B1_cb` (`-0.0014`, `[-0.0073, +0.0044]`) and `B1_lr` (`-0.0046`, `[-0.0115, +0.0020]`) remains within bootstrap noise on `282` maps, and its 10-bin ECE (`0.0934`) is slightly higher than `B1_cb` (`0.0647`) and `B2_cb` (`0.0587`).

## 3. M02-v2 — Opponent Draft Range (`PATCH_POOL_MINUS_FEARLESS`)

### 3.1. Legal Pool Provenance and Eligibility

- **Pool provenance:** `pool_basis = "PATCH_POOL_MINUS_FEARLESS"`, `pool_basis_caveats = ["DISABLEMENTS_UNVERIFIED"]`
- **Historical Data Dragon rosters:** `28 / 28` distinct corpus patches (`15.1`–`16.17`) mapped to exact official Riot Data Dragon builds (`15.1.1`–`16.17.1`) and cached locally with SHA-256 verification. Zero maps substituted with latest patch.
- **Map eligibility:** `1,311` complete 20-turn ordered drafts admitted (`359` maps excluded for `incomplete_or_invalid_draft`; `0` excluded for missing/unmapped patch).
- **Step counts (each for Picks and Bans):** `13,110` total steps (`train`: `7,320` steps / `400` series; `tune`: `2,120` steps / `98` series; `cal`: `940` steps / `66` series; `late_dev`: `2,730` steps / `102` series).
- **Out-of-set quarantine invariant:** `0` quarantined out-of-set pick actions and `0` quarantined out-of-set ban actions across all `26,220` draft turns; `C_i` was never expanded post hoc.
- **Probability mask invariant:** Maximum `|sum_{c in C_i} p(c) - 1|` across all models, kinds, and splits is `4.44e-16` (`<= 1e-12` gate passed; illegal actions receive exact probability `0.0`).

### 3.2. Picks (`late_dev`: 2,730 Steps, 102 Series)

Hyperparameters: `M02_B0_pop` `alpha = 50.0`; `M02_L2_cond` `l2 = 0.1`; `M02_CB_rank` `depth = 4`, `l2_leaf_reg = 15.0`, `cal`-fitted temperature `cb_temp = 4.0189`.

| Model | Tune Log Loss | `late_dev` Log Loss | `late_dev` Recall@5 | `late_dev` Recall@10 | `late_dev` MRR | `late_dev` OTHER@5 | `late_dev` OTHER@10 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `M02_B0_pop` | 4.0977 | 4.3002 | 14.6% | 27.9% | 0.1223 | 0.8248 | 0.6828 |
| `M02_L2_cond` | **3.4362** | **3.5713** | **36.4%** | **55.6%** | **0.2407** | **0.6505** | **0.4652** |
| `M02_CB_rank` | 3.9605 | 4.1724 | 31.9% | 48.8% | 0.2120 | 0.6717 | 0.5716 |

Paired 2,000-draw series-clustered bootstrap on `late_dev` pick log loss:
- `M02_L2_cond - M02_B0_pop`: **`-0.7290`** (`95% CI: [-0.7649, -0.6914]`)
- `M02_CB_rank - M02_B0_pop`: **`-0.1279`** (`95% CI: [-0.1637, -0.0940]`)
- `M02_CB_rank - M02_L2_cond`: `+0.6011` (`95% CI: [+0.5720, +0.6324]`)

### 3.3. Bans (`late_dev`: 2,730 Steps, 102 Series)

Hyperparameters: `M02_B0_pop` `alpha = 50.0`; `M02_L2_cond` `l2 = 0.1`; `M02_CB_rank` `depth = 4`, `l2_leaf_reg = 15.0`, `cal`-fitted temperature `cb_temp = 2.8462`.

| Model | Tune Log Loss | `late_dev` Log Loss | `late_dev` Recall@5 | `late_dev` Recall@10 | `late_dev` MRR | `late_dev` OTHER@5 | `late_dev` OTHER@10 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `M02_B0_pop` | 4.1283 | 4.2626 | 16.5% | 28.5% | 0.1412 | 0.7621 | 0.6007 |
| `M02_L2_cond` | **3.3766** | **3.3768** | **45.7%** | **65.3%** | **0.3074** | **0.5408** | **0.3651** |
| `M02_CB_rank` | 4.2269 | 4.2338 | 36.6% | 46.2% | 0.2533 | 0.7134 | 0.6501 |

Paired 2,000-draw series-clustered bootstrap on `late_dev` ban log loss:
- `M02_L2_cond - M02_B0_pop`: **`-0.8858`** (`95% CI: [-0.9453, -0.8286]`)
- `M02_CB_rank - M02_B0_pop`: `-0.0288` (`95% CI: [-0.0776, +0.0181]`)
- `M02_CB_rank - M02_L2_cond`: `+0.8570` (`95% CI: [+0.8137, +0.9030]`)

**Diagnostic reading (`EXPLORATORY_DEV`):**
- Direct conditional multinomial logit (`M02_L2_cond`, optimizing exact normalized cross-entropy over `C_i`) strongly outperforms both smoothed popularity (`M02_B0_pop`) and `QuerySoftMax` ranker (`M02_CB_rank`) on both Picks (`-0.7290` nats, Recall@10 `55.6%` vs `27.9%`) and Bans (`-0.8858` nats, Recall@10 `65.3%` vs `28.5%`).
- Residual `OTHER@10` mass remains transparent (`0.4652` for Picks, `0.3651` for Bans) and is never renormalized to 1 across Top-K display items.

### 3.4. P11 Point-in-Time Role-Conditioned Blind Pick % (`13,110` Complete-Draft Picks)

Using strictly `+24 h` embargoed P1 role priors and `5!` exact flex resolution (`resolve_flex`) at the exact pick turn:

| Slice | Total Picks | `RESOLVED` | `FLEX_AMBIGUOUS` | `UNKNOWN` | `BLIND` (of `RESOLVED`) | `RESPONSE` (of `RESOLVED`) |
|---|---:|---:|---:|---:|---:|---:|
| **Overall** | 13,110 | 4,705 (35.9%) | 8,099 (61.8%) | 306 (2.3%) | 3,142 (66.8%) | 1,563 (33.2%) |
| Blue side | 6,555 | 2,356 (35.9%) | 4,064 (62.0%) | 135 (2.1%) | 1,659 (70.4%) | 697 (29.6%) |
| Red side | 6,555 | 2,349 (35.8%) | 4,035 (61.6%) | 171 (2.6%) | 1,483 (63.1%) | 866 (36.9%) |
| `PICK_B1` | 1,311 | 276 (21.1%) | 1,023 (78.0%) | 12 (0.9%) | 276 (100.0%) | 0 (0.0%) |
| `PICK_R1_R2` | 2,622 | 785 (29.9%) | 1,811 (69.1%) | 26 (1.0%) | 696 (88.7%) | 89 (11.3%) |
| `PICK_B2_B3` | 2,622 | 898 (34.2%) | 1,691 (64.5%) | 33 (1.3%) | 633 (70.5%) | 265 (29.5%) |
| `PICK_R3` | 1,311 | 440 (33.6%) | 842 (64.2%) | 29 (2.2%) | 257 (58.4%) | 183 (41.6%) |
| `PICK_R4` | 1,311 | 515 (39.3%) | 760 (58.0%) | 36 (2.7%) | 393 (76.3%) | 122 (23.7%) |
| `PICK_B4_B5` | 2,622 | 1,141 (43.5%) | 1,390 (53.0%) | 91 (3.5%) | 721 (63.2%) | 420 (36.8%) |
| `PICK_R5` | 1,311 | 650 (49.6%) | 582 (44.4%) | 79 (6.0%) | 166 (25.5%) | 484 (74.5%) |

Notice that `PICK_B1` is `100.0%` `BLIND` among resolved picks and `PICK_R5` drops to `25.5%` `BLIND` / `74.5%` `RESPONSE`, while `61.8%` of picks remain honestly flagged `FLEX_AMBIGUOUS` at pick time rather than coerced into a guessed role.

## 4. M06 / M07-v2 — First Dragon vs Void Grubs Trade-Off & Spatial Proxies

- **Outcome provenance:** `evidence_basis = "OBSERVED_OBJECTIVE"`, `cutoff_seconds = 600`, Option A monotone-zero witness enabled (`allow_post_cutoff_witness = True`, `witness_seconds` kept strictly separate from `cutoff_seconds`).
- **Void Grubs `count_basis` across `3,360` admitted team-maps:** `2,072` `OBSERVED_LOWER_BOUND`, `4` `OBSERVED_CUMULATIVE_AT_CUTOFF`, `978` `FIRST_FULL_MONOTONE_ZERO`, `306` `UNKNOWN`.
- **Spatial provenance:** `evidence_basis = "OBSERVER_SPATIAL_PROXY"`, `visibility = "TEAM_VISION_UNKNOWN"`. No ward placement or team-vision claims are made.

### 4.1. Cohort Objective Rates and Censoring Sensitivity Bounds

| Cohort (`team_maps`) | Metric | `YES` | `NO` | `UNKNOWN` | Known Rate (95% Wilson CI) | Censoring Sensitivity Bounds `[all UNK=NO, all UNK=YES]` |
|---|---|---:|---:|---:|---|---|
| **All admitted (`3,360`)** | First Dragon | 1,337 | 1,337 | 686 | 50.0% `[48.1%, 51.9%]` | `[39.8%, 60.2%]` |
| **All admitted (`3,360`)** | Void Grubs | 2,074 | 980 | 306 | 67.9% `[66.2%, 69.5%]` | `[61.7%, 70.8%]` |
| **Cloud9 (`137`, 23 patches)** | First Dragon | 68 | 56 | 13 | 54.8% `[46.1%, 63.3%]` | `[49.6%, 59.1%]` |
| **Cloud9 (`137`, 23 patches)** | Void Grubs | 81 | 48 | 8 | 62.8% `[54.2%, 70.7%]` | `[59.1%, 65.0%]` |
| **Matched-patch non-Cloud9 (`2,905`)** | First Dragon | 1,153 | 1,165 | 587 | 49.7% `[47.7%, 51.8%]` | `[39.7%, 59.9%]` |
| **Matched-patch non-Cloud9 (`2,905`)** | Void Grubs | 1,804 | 854 | 247 | 67.9% `[66.1%, 69.6%]` | `[62.1%, 70.6%]` |

### 4.2. Joint First Dragon × Void Grubs Trade-Off Tables

**All admitted corpus (`3,360` team-maps):**

| First Dragon \ Void Grubs | `Grub YES` | `Grub NO` | `Grub UNKNOWN` |
|---|---:|---:|---:|
| `Dragon YES` | 688 | 486 | 163 |
| `Dragon NO` | 938 | 306 | 93 |
| `Dragon UNKNOWN` | 448 | 188 | 50 |

**Cloud9 cohort (`137` team-maps) vs matched-patch non-Cloud9 (`2,905` team-maps):**

| First Dragon \ Void Grubs | Cloud9 `YES / NO / UNK` | Matched non-Cloud9 `YES / NO / UNK` |
|---|---|---|
| `Dragon YES` | `28 / 34 / 6` (45.2% Grubs when known) | `599 / 413 / 141` (59.2% Grubs when known) |
| `Dragon NO` | `43 / 12 / 1` (78.2% Grubs when known) | `816 / 272 / 77` (75.0% Grubs when known) |
| `Dragon UNKNOWN` | `10 / 2 / 1` | `389 / 169 / 29` |

### 4.3. Observer Spatial Proximity Proxy (`OBSERVER_SPATIAL_PROXY`, `TEAM_VISION_UNKNOWN`)

| Cohort | First `>=2` Bot River/Pit Median (Observed) | First `>=2` Top River/Pit Median (Observed) | Mean Bot Players `300–360 s` | Mean Top Players `300–360 s` |
|---|---:|---:|---:|---:|
| All admitted (`3,360`) | 260.0 s (`3,285`) | 344.0 s (`3,128`) | 1.009 | 0.673 |
| Cloud9 (`137`) | 260.0 s (`134`) | 361.0 s (`124`) | 1.208 | 0.626 |
| Matched-patch non-Cloud9 (`2,905`) | 260.0 s (`2,855`) | 344.0 s (`2,718`) | 1.009 | 0.671 |

**Evidence boundary:** Cloud9's higher descriptive First Dragon known rate (`54.8%` vs `49.7%`), lower Void Grubs known rate (`62.8%` vs `67.9%`), stronger bot-river presence at `300–360 s` (`1.208` vs `1.009`), and later top-river 2-player arrival (`361.0 s` vs `344.0 s`) are strictly descriptive `EXPLORATORY_DEV` patterns with overlapping censoring bounds (`[49.6%, 59.1%]` vs `[39.7%, 59.9%]` for First Dragon). They do not establish a causal strategy effect or future opponent commitment.

## 5. Reproduction Commands

```bash
# Synthetic unit & invariant checks (default uv env + locked research venv)
source .local/activate-toolchain
uv run --frozen python -m pytest tests/adapters/test_kr_grid_02.py -q
PYTHONPATH=backend:contracts/python:. .local/stage01-research-venv/bin/python -m pytest tests/adapters/test_kr_grid_02.py -q

# Full 745-archive KR-GRID-02 EXPLORATORY_DEV run (caches extracted_corpus.json and ddragon-rosters/ outside Git)
PYTHONPATH=backend:contracts/python:. .local/stage01-research-venv/bin/python scripts/stage01_kr_grid_02.py --workers 4
```

## 6. Remaining Open Gates

- **Prospective confirmation (WF-087):** Separate owner authorization is required before opening the 60 sealed fresh Series State LoL series (`FRESH_HOLDOUT`) with frozen model artifacts and protocol hashes.
- **Model admission & coaching impact:** `G0–G8`, `PA24–PA27`, and `H06` remain OPEN / `NOT_MEASURED`. `MODEL_NOT_ADMITTED` remains enforced in serving code.
- **Official ruleset & disablements:** `M02-v2` operates on `PATCH_POOL_MINUS_FEARLESS` (`DISABLEMENTS_UNVERIFIED`); tournament-specific disablements remain unverified without official league rulesets.
