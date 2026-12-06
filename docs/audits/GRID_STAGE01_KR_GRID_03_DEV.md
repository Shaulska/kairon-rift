# KR-GRID-03 · M01/M04 Post-Mortem & `M01-v3` (`EXPLORATORY_DEV` + `OPENED_DIAGNOSTIC`) Aggregate Report (WF-089)

**Evaluation Regimes:**
- **`EXPLORATORY_DEV` (non-confirmatory):** 745 pinned GRID Starter LoL archives (`train / tune / cal / late_dev`).
- **`OPENED_DIAGNOSTIC` (non-confirmatory, `ALREADY_OPENED`):** 56 already-opened WF-088 LoL Series State series (`2026-10-14` – `2026-11-14` UTC, `138` valid maps), scored by frozen starter-trained models with **ZERO refitting, retuning, or recalibration** on the 56 series. **NEVER relabeled as `FRESH_HOLDOUT`.**

**Serving Admission:** **`MODEL_NOT_ADMITTED`** (`G0–G8`, `PA24–PA27`, causal victory claims, and `H06` coach benefit remain OPEN / `NOT_MEASURED`).
**Registered Protocol:** [STAGE01_KR_GRID_03_PROTOCOL.md](../STAGE01_KR_GRID_03_PROTOCOL.md) (`SHA-256: b29ab2d9e083030a87ba72c6f66d3e6a2bc2be6012ecc700b83add82616436c1`).
**Predecessor Holdout Report:** [GRID_STAGE01_KR_GRID_02_HOLDOUT.md](GRID_STAGE01_KR_GRID_02_HOLDOUT.md) (WF-088).

> **Aggregate-only report:** Zero raw GRID rows, zero private series or player IDs, and zero credentials appear in this document. Private model artifacts, summary JSONs, and checksums are stored strictly outside Git (`0o700`) under `../stl-hackathon-2026-grid-starter/kairon-stage01-v016/kr-grid-03-dev/` (`checksums.json` `SHA-256: c82eed5785e81e0efaed9795014a80c4407e8c77940d84d73ac2e4ef21214a63`).

---

## 1. Executive Summary

1. **Part A — Root Causes of WF-088 `M01-v2 / M04` Failure (`OPENED_DIAGNOSTIC`, `0` network calls):**
   - **Primary driver (`exp_diff` corpus-count bias):** Raw `log1p(n_A) - log1p(n_B)` dominated frozen `B1_lr` logits (`mean |cal_logit| = 0.4125` under `WALK_FORWARD_24H_EMBARGO` and `0.5363` under `STATIC_STARTER_STATE` — `3.5×–4.5×` larger than `elo_diff`), with **inverted `Warm` univariate AUC (`0.4169` walk-forward; `0.2993` static)**. Simply zeroing out `exp_diff` on frozen `B1_lr` without refitting cut walk-forward Log Loss from `0.7136 → 0.6815`, slashed ECE from `0.1338 → 0.0309`, and flipped `Warm` AUC from `0.4595 → 0.5231`.
   - **Secondary driver (disconnected regional components & 1-year rating staleness):** The 44 starter teams form **three completely disconnected components** (`21`, `13`, `10` teams) whose last starter dates end `2026-10-13`, `2026-06-07`, and `2025-09-28`. Across WF-088 starter-warm teams (`135` team-maps), median staleness was **`382.2` days** (`IQR 130.1–403.3d`; warm players **`391.8` days**). On the `35` starter-warm maps, `23 / 35 (65.7%)` were cross-component international matchups (`elo AUC = 0.3968`), and `27 / 35 (77.1%)` involved `> 180`-day stale ratings (`elo AUC = 0.3519` vs `0.6667` on the `8` fresh `<= 180d` maps).
   - **Higher player continuity than team continuity:** Filtering out inactive bench entries (`champion_name = None` on `13/2,670` starter and `2/276` WF-088 team-maps) establishes exact **5-player roster parity on 100.0%** of both datasets. Active player-maps seen in starter are **`710 / 1,380 (51.4%)`** (`88 / 138 = 63.8%` maps with `>= 5/10` players seen; `11.9%` of cold-team player-maps still have starter-seen players), vs only `35 / 138 (25.4%)` maps with `2/2` teams seen.

2. **Part B — `KR-GRID-03` (`M01-v3`) Remediation Results (`EXPLORATORY_DEV` + `OPENED_DIAGNOSTIC`):**
   - **Selected hyperparameters (`tune` ONLY via `G3_hybrid_lr`):** `half_life_days = 120.0`, `init_rd = 350.0`, `tau = 0.5`, `rd_scale = 2.0`, `wr_prior = 6.0`; selective `RD` threshold tuned on `cal` ONLY = `460.0` (`94.7%` `cal` coverage). Exact orientation symmetry held across all splits, models, and gated predictions (`<= 2.22e-16`).
   - **`EXPLORATORY_DEV` (`late_dev`, `102` series / `282` maps):** Every `M01-v3` model decisively beat `B0_side` (`0.6882`) on Log Loss and Brier with 95% series-bootstrap upper CI `< -0.0076`. `G2_player_cb` (`LL = 0.6454`, `AUC = 0.6744`, `ECE = 0.0650`) and `G2_player_lr` (`LL = 0.6460`, `AUC = 0.6726`, `ECE = 0.0632`) led the ladder, closely tracking `KR-GRID-02` `B1_cb` (`+0.0024` to `+0.0030` within bootstrap noise).
   - **`OPENED_DIAGNOSTIC` (`56` WF-088 series / `138` maps, `WALK_FORWARD_24H_EMBARGO`, ZERO refitting/tuning on WF-088):** Every `M01-v3` model beat `B0_side` (`0.6880`) and `KR-GRID-02` `B1_cb` (`0.6924`) on point-estimate Log Loss and Brier. Regularized logistic models (`G1–G4_lr`) completely eliminated the WF-088 calibration blow-up and `Warm` AUC inversion: **`G4_hybrid_draft_lr`** achieved `LL = 0.6759` (`-0.0121` vs `B0_side`, `-0.0165` vs `KR02_B1_cb`, `-0.0220` vs `KR02_B2_compact_cb`), `Brier = 0.2416`, `AUC = 0.5843`, **`ECE = 0.0428`** (vs `0.1338` in WF-088), **`Warm LL = 0.6785` / `Warm AUC = 0.5501`**, and **`G1_team_lr`** achieved `LL = 0.6765`, **`ECE = 0.0227`**. By contrast, CatBoost (`G1–G4_cb`) still drifted above `ECE = 0.08` (`0.0807–0.1415`), and across only `56` series all 95% paired bootstrap CIs vs `B0_side` still cross `0.0` (`G4_hybrid_draft_lr`: `[-0.0345, +0.0090]`).
   - **`OPENED_DIAGNOSTIC` (`STATIC_STARTER_STATE`, `0` holdout updates):** Time decay + `g(RD)` prevented catastrophic overconfidence (`G4_hybrid_draft_lr` `LL = 0.6886`, `ECE = 0.0513` vs WF-088 `B1_lr` `LL = 0.7652`, `ECE = 0.1499`; `GATED_100PCT` abstained on `76.8%` of maps with `ECE = 0.0300`), though without walk-forward bridge matches across disconnected 1-year-stale leagues no model beat `B0_side` (`0.6880`).

3. **Part C — Read-Only Post-`2026-11-14` Metadata Check (`0` Series State Requests):**
   - Central Data (`titleId: "3"`, `2026-11-14T19:00:00Z` → `2026-12-06T05:53:12Z`, `1` page `HTTP 200`, `0` Series State calls) returned `6` total edges, all `6` excluded as previously accounted for (`1` exact boundary, `4` already-probed WF-088 ineligible candidates, `1` Loopfeed `"3"`), leaving **`0` brand-new unopened post-`2026-11-14` LoL series**. A fresh blind `KR-GRID-03` confirmatory holdout therefore awaits upcoming post-`2026-12-06` tournaments.

---

## 2. Part A — Quantitative Post-Mortem of WF-088 `M01-v2` Failure (`OPENED_DIAGNOSTIC`)

### 2.1. Identity Overlap & Active 5-Player Roster Continuity (`Starter 745` vs `WF-088 56 Opened`)

| Metric | Starter (`745` archives) | WF-088 Opened (`56` series) | Overlap / Continuity |
|---|---:|---:|---|
| Valid completed maps | `1,335` | `138` | `0` series overlap |
| Active team-maps with exact `5` players (after filtering no-champion bench entries) | `2,670 / 2,670` (`100.0%`; `13` raw `6p` filtered) | `276 / 276` (`100.0%`; `2` raw `6p` filtered) | Exact 5-player schema parity |
| Unique teams | `44` | `33` | `14 / 33` (`42.4%`) teams seen in starter |
| Unique active players | `281` | `166` | `72 / 166` (`43.4%`) players seen in starter |
| Team overlap per map (`2/2`, `1/2`, `0/2` seen in starter) | — | `138` maps | **`2/2`: `35` (`25.4%`)**, **`1/2`: `65` (`47.1%`)**, **`0/2`: `38` (`27.5%`)** |
| Active player-maps seen in starter | — | `1,380` player-maps | **`710 / 1,380` (`51.4%`)** (including `84 / 705 = 11.9%` on starter-cold teams) |
| Map 10-player lineup overlap (`>=5/10`, `10/10`, `0/10` players seen) | — | `138` maps | `>=5/10`: **`88` (`63.8%`)**, `10/10`: `18` (`13.0%`), `0/10`: `17` (`12.3%`) |
| Same-`team_id` roster continuity vs last starter map (`135` team-maps) | — | `135` team-maps | Mean `87.1%`, median `100.0%`; exact `5/5`: `86`, `>=3/5`: `130`, `0/5`: `5` |

### 2.2. `exp_diff` & Feature Contributions / Zero-Out Ablations on Frozen WF-088 Models (`OPENED_DIAGNOSTIC`)

**Frozen `B1_lr` per-feature calibrated logit contribution (`scale * w_j * x_j`) and univariate AUC:**

| Regime | Subgroup (`n`) | `side` `mean\|z\|` | `elo_diff` `mean\|z\|` (AUC) | `wr_diff` `mean\|z\|` (AUC) | **`exp_diff` `mean\|z\|` (AUC)** |
|---|---|---:|---:|---:|---:|
| `WALK_FORWARD_24H_EMBARGO` | Overall (`138`) | `0.0658` | `0.1180` (`0.5511`) | `0.0303` (`0.5695`) | **`0.4125` (`0.5110`)** |
| `WALK_FORWARD_24H_EMBARGO` | Warm (`85`) | `0.0658` | `0.1434` (`0.4983`) | `0.0342` (`0.5397`) | **`0.3564` (`0.4169` — inverted)** |
| `WALK_FORWARD_24H_EMBARGO` | Cold (`53`) | `0.0658` | `0.0773` (`0.6271`) | `0.0239` (`0.6343`) | `0.5024` (`0.6771`) |
| `STATIC_STARTER_STATE` | Overall (`138`) | `0.0658` | `0.1205` (`0.5245`) | `0.0326` (`0.5313`) | **`0.5363` (`0.5089`)** |
| `STATIC_STARTER_STATE` | Warm (`35`) | `0.0658` | `0.0929` (`0.3776` — inverted) | `0.0306` (`0.5068`) | **`0.0736` (`0.2993` — inverted)** |
| `STATIC_STARTER_STATE` | Cold (`103`) | `0.0658` | `0.1298` (`0.5419`) | `0.0332` (`0.5456`) | **`0.6935` (`0.5515`)** |

**Zero-out inference ablation on frozen WF-088 `B1_lr` and `B1_cb` (identical frozen weights & `cal_scale`, no refit):**

| Regime | Model | Ablation Variant | Overall LL | Overall AUC | Overall ECE | Warm LL / AUC | Cold LL / AUC |
|---|---|---|---:|---:|---:|---:|---:|
| `WALK_FORWARD_24H_EMBARGO` | `B1_lr` | Full (`side+elo+wr+exp`) | `0.7136` | `0.5475` | `0.1338` | `0.7588` / `0.4595` | `0.6412` / `0.6714` |
| `WALK_FORWARD_24H_EMBARGO` | `B1_lr` | **Drop `exp_diff`** | **`0.6815`** | **`0.5652`** | **`0.0309`** | **`0.6916` / `0.5231`** | `0.6653` / `0.6286` |
| `WALK_FORWARD_24H_EMBARGO` | `B1_lr` | Drop `elo_diff` | `0.7059` | `0.5318` | `0.0997` | `0.7390` / `0.4406` | `0.6527` / `0.6771` |
| `WALK_FORWARD_24H_EMBARGO` | `B1_cb` | Full (`side+elo+wr+exp`) | `0.6924` | `0.5560` | `0.0997` | `0.7297` / `0.4820` | `0.6326` / `0.6729` |
| `WALK_FORWARD_24H_EMBARGO` | `B1_cb` | **Drop `exp_diff`** | **`0.6826`** | **`0.5654`** | **`0.0460`** | **`0.6999` / `0.5118`** | `0.6550` / `0.6514` |
| `STATIC_STARTER_STATE` | `B1_lr` | Full (`side+elo+wr+exp`) | `0.7652` | `0.5184` | `0.1499` | `0.7157` / `0.3435` | `0.7821` / `0.5491` |
| `STATIC_STARTER_STATE` | `B1_lr` | **Drop `exp_diff`** | **`0.6878`** | **`0.5237`** | **`0.0345`** | `0.6967` / `0.4184` | `0.6848` / `0.5400` |
| `STATIC_STARTER_STATE` | `B1_cb` | Full (`side+elo+wr+exp`) | `0.7078` | `0.5332` | `0.1009` | `0.7167` / `0.4218` | `0.7048` / `0.5487` |
| `STATIC_STARTER_STATE` | `B1_cb` | **Drop `exp_diff`** | **`0.6921`** | `0.5268` | **`0.0638`** | `0.7095` / `0.3810` | `0.6861` / `0.5445` |

### 2.3. Time-Gap Staleness & Disconnected Graph Components

- **Starter team graph (`44` teams):** Splits into **`3` disconnected components** with zero cross-component edges in the starter corpus:
  - Component 1 (`21` teams): Elo `1289.8–1668.9` (`std 89.6`), last seen `2025-08-23` – `2026-10-13`.
  - Component 2 (`13` teams): Elo `1339.7–1697.0` (`std 104.3`), last seen `2025-05-03` – `2026-06-07`.
  - Component 3 (`10` teams): Elo `1311.9–1710.6` (`std 121.4`), last seen `2025-08-30` – `2025-09-28` (`> 1` year stale by WF-088).
- **WF-088 staleness:**
  - Warm teams (`135` team-maps): median **`382.2` days** since last starter match (`p25 = 130.1d`, `p75 = 403.3d`, `max = 413.6d`).
  - Warm players (`710` player-maps): median **`391.8` days** since last starter match (`p25 = 131.0d`, `p75 = 411.3d`, `max = 585.9d`).
- **Starter-warm (`n = 35`) Elo breakdown:**
  - Direct starter H2H: `8 / 35`; shared starter opponent: `12 / 35`; same starter component: `12 / 35` (`elo AUC = 0.3429`); cross-component: `23 / 35` (`elo AUC = 0.3968`).
  - **Fresh (`<= 180d`, `n = 8`): `elo AUC = 0.6667`** vs **Stale (`> 180d`, `n = 27`): `elo AUC = 0.3519`**.

---

## 3. Part B — `KR-GRID-03` (`M01-v3`) Model Results

### 3.1. Selected Hyperparameters (`train` Fit / `tune` Selection / `cal` Calibration & RD Gate ONLY)

- **State parameters (`tune` `G3_hybrid_lr` LL = `0.653408`):** `half_life_days = 120.0`, `init_rd = 350.0`, `tau = 0.5`, `rd_scale = 2.0`, `wr_prior = 6.0`.
- **Calibrated scales & selective RD threshold (`cal` ONLY, `n = 95` maps):** `rd_threshold = 460.0` (`94.7%` `cal` coverage) across all non-trivial models; `cal_scale`: `B0_side = 1.9550`, `G1_team_lr = 0.7420`, `G1_team_cb = 0.7832`, `G2_player_lr = 0.8107`, `G2_player_cb = 0.7534`, `G3_hybrid_lr = 0.7897`, `G3_hybrid_cb = 0.8092`, `G4_hybrid_draft_lr = 0.6002`, `G4_hybrid_draft_cb = 0.7281`.
- **Runtime & resources:** `31.82 s`, peak RSS `264.0 MiB`.

### 3.2. `EXPLORATORY_DEV` — Starter `late_dev` (`102` Series, `282` Maps; `275` Warm / `7` Cold)

| Model | Log Loss | Brier | ROC AUC | 10-bin ECE | Max Sym Err | Warm (`275`) LL / AUC | ΔLL vs `B0_side` (95% CI) | ΔLL vs `KR02_B1_cb` (95% CI) | `GATED_100PCT` LL / ECE (`97.5%` cov) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `B0_side` | `0.6882` | `0.2475` | `0.5000` | `0.0023` | `2.22e-16` | `0.6897` / `0.5000` | — | — | `0.6882` / `0.0023` |
| `G1_team_lr` | `0.6478` | `0.2276` | `0.6618` | `0.0859` | `2.22e-16` | `0.6477` / `0.6634` | `-0.0404` (`[-0.0701, -0.0112]`) | `+0.0048` (`[-0.0131, +0.0241]`) | `0.6473` / `0.0854` |
| `G1_team_cb` | `0.6470` | `0.2274` | `0.6641` | `0.0823` | `2.22e-16` | `0.6470` / `0.6662` | `-0.0412` (`[-0.0757, -0.0076]`) | `+0.0040` (`[-0.0153, +0.0236]`) | `0.6466` / `0.0820` |
| **`G2_player_lr`** | **`0.6460`** | **`0.2267`** | **`0.6726`** | **`0.0632`** | `2.22e-16` | `0.6456` / `0.6759` | **`-0.0422` (`[-0.0724, -0.0127]`)** | `+0.0030` (`[-0.0172, +0.0242]`) | **`0.6452` / `0.0625`** |
| **`G2_player_cb`** | **`0.6454`** | **`0.2265`** | **`0.6744`** | **`0.0650`** | `2.22e-16` | `0.6440` / `0.6780` | **`-0.0428` (`[-0.0745, -0.0135]`)** | `+0.0024` (`[-0.0166, +0.0233]`) | **`0.6436` / `0.0637`** |
| `G3_hybrid_lr` | `0.6497` | `0.2284` | `0.6590` | `0.0794` | `2.22e-16` | `0.6496` / `0.6618` | `-0.0385` (`[-0.0675, -0.0111]`) | `+0.0067` (`[-0.0131, +0.0272]`) | `0.6492` / `0.0789` |
| `G3_hybrid_cb` | `0.6463` | `0.2270` | `0.6651` | `0.0688` | `2.22e-16` | `0.6456` / `0.6677` | `-0.0419` (`[-0.0778, -0.0087]`) | `+0.0033` (`[-0.0153, +0.0225]`) | `0.6452` / `0.0679` |
| `G4_hybrid_draft_lr` | `0.6543` | `0.2308` | `0.6589` | `0.0692` | `2.22e-16` | `0.6539` / `0.6622` | `-0.0339` (`[-0.0585, -0.0096]`) | `+0.0113` (`[-0.0064, +0.0293]`) | `0.6533` / `0.0685` |
| `G4_hybrid_draft_cb` | `0.6461` | `0.2270` | `0.6703` | `0.0491` | `2.22e-16` | `0.6453` / `0.6731` | `-0.0421` (`[-0.0720, -0.0138]`) | `+0.0031` (`[-0.0149, +0.0226]`) | `0.6449` / `0.0492` |

### 3.3. `OPENED_DIAGNOSTIC` (Non-Confirmatory) — WF-088 `56` Series / `138` Maps (`WALK_FORWARD_24H_EMBARGO`)

> Strictly **frozen starter models** (ZERO refitting, retuning, or recalibration on the 56 WF-088 series). Reference WF-088 `KR-GRID-02` `B1_cb = 0.6924` (`ECE = 0.0997`, `Warm AUC = 0.4820`), `B2_compact_cb = 0.6980` (`ECE = 0.1125`), `B1_lr = 0.7136` (`ECE = 0.1338`, `Warm AUC = 0.4595`).

| Model | Log Loss | Brier | ROC AUC | 10-bin ECE | Max Sym Err | Warm (`85`) LL / AUC | Cold (`53`) LL / AUC | `HIGH_SUPPORT` (`64.5%`, `n=89`) LL vs `B0` (`0.6902`) | `GATED_100PCT` LL / ECE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `B0_side` | `0.6880` | `0.2474` | `0.5000` | `0.0034` | `2.22e-16` | `0.6854` / `0.5000` | `0.6923` / `0.5000` | `0.6902` | `0.6880` / `0.0034` |
| **`G4_hybrid_draft_lr`** | **`0.6759`** | **`0.2416`** | **`0.5843`** | **`0.0428`** | `2.22e-16` | **`0.6785` / `0.5501`** | `0.6718` / `0.6700` | **`0.6750`** (`-0.0152`) | **`0.6782` / `0.0312`** |
| **`G1_team_lr`** | **`0.6765`** | **`0.2418`** | `0.5828` | **`0.0227`** | `2.22e-16` | `0.6838` / `0.5343` | `0.6648` / `0.7186` | `0.6797` (`-0.0105`) | `0.6812` / `0.0253` |
| **`G3_hybrid_lr`** | **`0.6767`** | **`0.2419`** | `0.5746` | **`0.0393`** | `2.22e-16` | `0.6832` / `0.5349` | `0.6663` / `0.7207` | `0.6792` (`-0.0110`) | `0.6809` / `0.0326` |
| **`G2_player_lr`** | **`0.6775`** | **`0.2423`** | `0.5816` | **`0.0352`** | `2.22e-16` | `0.6876` / `0.5327` | `0.6615` / `0.7136` | `0.6826` (`-0.0076`) | `0.6831` / `0.0400` |
| `G2_player_cb` | `0.6781` | `0.2426` | `0.5854` | `0.1415` | `2.22e-16` | `0.6946` / `0.5270` | `0.6517` / `0.7064` | `0.6856` (`-0.0046`) | `0.6851` / `0.0852` |
| `G1_team_cb` | `0.6790` | `0.2430` | `0.5722` | `0.0816` | `2.22e-16` | `0.6917` / `0.5236` | `0.6587` / `0.7114` | `0.6853` (`-0.0049`) | `0.6849` / `0.0698` |
| `G3_hybrid_cb` | `0.6804` | `0.2435` | `0.5839` | `0.0807` | `2.22e-16` | `0.6974` / `0.5338` | `0.6532` / `0.7236` | `0.6880` (`-0.0022`) | `0.6866` / `0.0723` |
| `G4_hybrid_draft_cb` | `0.6846` | `0.2458` | `0.5652` | `0.0868` | `2.22e-16` | `0.7031` / `0.5039` | `0.6549` / `0.6986` | `0.6959` (`+0.0057`) | `0.6917` / `0.0815` |

**Paired 2,000-draw whole-series clustered bootstrap (`OPENED_DIAGNOSTIC`, `WALK_FORWARD_24H_EMBARGO`, `56` series):**

| Model | ΔLL vs `B0_side` (95% CI) | ΔBrier vs `B0_side` (95% CI) | ΔLL vs `KR02_B1_cb` (95% CI) | `GATED_100PCT` ΔLL vs `B0_side` (95% CI) |
|---|---:|---:|---:|---:|
| `G4_hybrid_draft_lr` | `-0.0121` (`[-0.0345, +0.0090]`) | `-0.0058` (`[-0.0167, +0.0046]`) | `-0.0165` (`[-0.0512, +0.0213]`) | `-0.0098` (`[-0.0303, +0.0094]`) |
| `G1_team_lr` | `-0.0115` (`[-0.0352, +0.0114]`) | `-0.0057` (`[-0.0173, +0.0055]`) | `-0.0159` (`[-0.0476, +0.0192]`) | `-0.0068` (`[-0.0298, +0.0153]`) |
| `G3_hybrid_lr` | `-0.0113` (`[-0.0363, +0.0136]`) | `-0.0055` (`[-0.0177, +0.0066]`) | `-0.0157` (`[-0.0488, +0.0199]`) | `-0.0071` (`[-0.0317, +0.0168]`) |
| `G2_player_lr` | `-0.0105` (`[-0.0376, +0.0160]`) | `-0.0052` (`[-0.0184, +0.0076]`) | `-0.0149` (`[-0.0461, +0.0187]`) | `-0.0049` (`[-0.0306, +0.0208]`) |
| `G2_player_cb` | `-0.0099` (`[-0.0375, +0.0161]`) | `-0.0049` (`[-0.0183, +0.0079]`) | `-0.0143` (`[-0.0481, +0.0209]`) | `-0.0029` (`[-0.0290, +0.0222]`) |
| `G1_team_cb` | `-0.0090` (`[-0.0393, +0.0197]`) | `-0.0045` (`[-0.0192, +0.0095]`) | `-0.0134` (`[-0.0450, +0.0208]`) | `-0.0032` (`[-0.0318, +0.0253]`) |
| `G3_hybrid_cb` | `-0.0076` (`[-0.0382, +0.0226]`) | `-0.0039` (`[-0.0188, +0.0108]`) | `-0.0120` (`[-0.0437, +0.0222]`) | `-0.0014` (`[-0.0304, +0.0275]`) |
| `G4_hybrid_draft_cb` | `-0.0034` (`[-0.0359, +0.0299]`) | `-0.0016` (`[-0.0173, +0.0146]`) | `-0.0078` (`[-0.0404, +0.0258]`) | `+0.0037` (`[-0.0263, +0.0345]`) |

### 3.4. `OPENED_DIAGNOSTIC` — Sensitivity Regime `STATIC_STARTER_STATE` (`0` Holdout Updates; `35` Warm / `103` Cold)

| Model | Log Loss | Brier | ROC AUC | 10-bin ECE | Warm (`35`) LL / AUC | Cold (`103`) LL / AUC | ΔLL vs `B0_side` (95% CI) | ΔLL vs `KR02_B1_cb` (`0.7078`) | `GATED_100PCT` LL / ECE (`23.2%` cov) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `B0_side` | `0.6880` | `0.2474` | `0.5000` | `0.0034` | `0.6787` / `0.5000` | `0.6912` / `0.5000` | — | — | `0.6880` / `0.0034` |
| `G4_hybrid_draft_lr` | `0.6886` | `0.2477` | `0.5407` | `0.0513` | `0.7061` / `0.3810` | `0.6826` / `0.5902` | `+0.0006` (`[-0.0164, +0.0162]`) | `-0.0192` | `0.6913` / `0.0300` |
| `G1_team_lr` | `0.6918` | `0.2493` | `0.5194` | `0.0682` | `0.7082` / `0.3980` | `0.6863` / `0.5665` | `+0.0038` (`[-0.0134, +0.0204]`) | `-0.0160` | `0.6917` / `0.0452` |
| `G3_hybrid_lr` | `0.6921` | `0.2494` | `0.5221` | `0.0666` | `0.7108` / `0.3401` | `0.6858` / `0.5830` | `+0.0041` (`[-0.0127, +0.0201]`) | `-0.0157` | `0.6924` / `0.0453` |
| `G2_player_lr` | `0.6922` | `0.2494` | `0.5180` | `0.0323` | `0.7158` / `0.3401` | `0.6842` / `0.5727` | `+0.0042` (`[-0.0156, +0.0236]`) | `-0.0156` | `0.6928` / `0.0463` |
| `G1_team_cb` | `0.6940` | `0.2503` | `0.5056` | `0.0684` | `0.7139` / `0.3333` | `0.6872` / `0.5633` | `+0.0060` (`[-0.0155, +0.0268]`) | `-0.0138` | `0.6944` / `0.0548` |
| `G4_hybrid_draft_cb` | `0.6967` | `0.2517` | `0.5134` | `0.0726` | `0.7329` / `0.2653` | `0.6845` / `0.5867` | `+0.0087` (`[-0.0140, +0.0312]`) | `-0.0111` | `0.6974` / `0.0603` |
| `G3_hybrid_cb` | `0.6980` | `0.2523` | `0.5070` | `0.0636` | `0.7273` / `0.3469` | `0.6880` / `0.5610` | `+0.0100` (`[-0.0113, +0.0326]`) | `-0.0098` | `0.6950` / `0.0547` |
| `G2_player_cb` | `0.6987` | `0.2526` | `0.4966` | `0.0678` | `0.7316` / `0.3265` | `0.6875` / `0.5511` | `+0.0107` (`[-0.0108, +0.0348]`) | `-0.0091` | `0.6941` / `0.0537` |

---

## 4. Part C — Read-Only Post-`2026-11-14` Blind Holdout Availability Check

| Field | Observed Value |
|---|---|
| Endpoint queried | GRID Central Data GraphQL (`titleId: "3"` LoL) ONLY |
| Series State requests issued | **`0`** (strictly zero post-`2026-11-14` states opened) |
| Key provisioning | `macos_keychain` (loaded directly into process env; never echoed/logged) |
| Window queried (UTC) | `2026-11-14T19:00:00Z` (exclusive) → `2026-12-06T05:53:12Z` (`1` page, `HTTP 200`) |
| Excluded IDs | `745` starter + `60` WF-088 candidates + Loopfeed `"3"` |
| Total Central Data edges seen | `6` (`1` exact boundary, `4` already-probed WF-088 ineligible candidates, `1` Loopfeed `"3"`) |
| **Brand-new unopened post-`2026-11-14` LoL series** | **`0`** (`min = null`, `max = null`) |

---

## 5. Honest Go / No-Go Recommendation for Future Sealed `KR-GRID-03` Holdout

- **Current Verdict: `HOLD_FREEZE_PENDING_NEW_TOURNAMENTS` (`MODEL_NOT_ADMITTED`).**
- **What WF-089 proved (on `EXPLORATORY_DEV` + `OPENED_DIAGNOSTIC`):**
  1. Removing `exp_diff`, adding continuous-time OU-decayed Glicko-2 (`half_life = 120d`, `rd_scale = 2.0`) at both team and 5-player roster level, and replacing sparse one-hots with cold-unbiased compact draft features **completely resolved the WF-088 miscalibration and `Warm` AUC inversion** for the linear `SymmetricLogistic` family (`G1–G4_lr`: `ECE = 0.0227–0.0428`, `LL = 0.6759–0.6775`, `Warm AUC = 0.5327–0.5501`, symmetry `<= 2.22e-16`).
  2. Under distribution shift, **regularized `SymmetricLogistic` (`G2_player_lr`, `G3_hybrid_lr`, `G4_hybrid_draft_lr`) strictly outperformed `SymmetricCatBoost` (`G1–G4_cb`) on both Log Loss and calibration** (`ECE 0.02–0.04` vs `0.08–0.14`). Any future `KR-GRID-03` lock should designate **`G2_player_lr` / `G3_hybrid_lr` / `G4_hybrid_draft_lr`** as primary candidates and relegate CatBoost to secondary exploratory comparison.
- **What remains unconfirmed (why NOT admitted and why a new frame is required):**
  1. **Zero brand-new unopened series currently exist** post-`2026-11-14T19:00:00Z` (Part C = `0`), so no confirmatory `FRESH_HOLDOUT` can be executed today.
  2. **Non-confirmatory status & power:** The `56` WF-088 series are `ALREADY_OPENED`, and even after remediation their `56`-series clustered 95% CIs vs `B0_side` cross `0.0` (`[-0.0345, +0.0090]`). A future sealed `KR-GRID-03` holdout should target **`>= 80–100` fresh finished series** (ideally within active regional/international tournament play where `+24 h` walk-forward updates connect teams and rosters).
  3. **Disconnected-league `STATIC` limit:** When zero cross-league bridge matches exist and prior ratings are `> 1` year old (`STATIC_STARTER_STATE`), decay + `RD` gating appropriately shrinks predictions toward `B0_side` (`76.8%` abstention, `ECE = 0.0300`), confirming that `M01-v3` should abstain rather than extrapolate across disconnected stale leagues.
  4. **Governance:** `MODEL_NOT_ADMITTED`, `G0–G8`, `PA24–PA27`, `H06`, and publication remain OPEN.
