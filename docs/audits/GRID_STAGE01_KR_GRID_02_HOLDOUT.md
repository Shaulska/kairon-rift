# KR-GRID-02 · Single-Shot Prospective `FRESH_HOLDOUT` Aggregate Report (WF-088)

**Evaluation Regime:** Single-shot prospective `FRESH_HOLDOUT` (post-starter LoL Series State, `2026-10-14` – `2026-11-14` UTC)
**Custody Boundary:** `local_kairon_rift_prior_reads = 0`; `prior_external_opening_history = UNVERIFIED_EXTERNAL`
**Serving Admission:** **`MODEL_NOT_ADMITTED`** (`G0–G8`, `PA24–PA27`, causal victory claims, and `H06` coach benefit remain OPEN / `NOT_MEASURED`)
**Pre-Registration & Freeze Lock:** [STAGE01_KR_GRID_02_HOLDOUT_LOCK.md](../STAGE01_KR_GRID_02_HOLDOUT_LOCK.md) · [STAGE01_KR_GRID_02_PROTOCOL.md](../STAGE01_KR_GRID_02_PROTOCOL.md)

> **Aggregate-only report:** Zero raw GRID rows, zero private series or player IDs, and zero credentials appear in this document. All private raw payloads, frozen weights, and checksum manifests are stored strictly outside Git (`0o700`) under `../stl-hackathon-2026-grid-starter/kairon-stage01-v016/`.

---

## 1. Executive Verdict by Pre-Registered Confirmatory Gate

| Module | Prospective `FRESH_HOLDOUT` Verdict | Summary Evidence (`WALK_FORWARD_24H_EMBARGO`, `56` series / `138` maps) |
|---|---|---|
| **M02-v2** (`PATCH_POOL_MINUS_FEARLESS`, `DISABLEMENTS_UNVERIFIED`) | **PASSES PROSPECTIVE LOG-LOSS & LEGALITY GATES** (offline audit candidate only; `MODEL_NOT_ADMITTED`) | `M02_L2_cond` decisively beat `M02_B0_pop` on both **Picks** (`3.5749` vs `4.4071`, ΔLL `-0.8322`, 95% CI `[-0.8791, -0.7841]`, Recall@10 `54.6%`) and **Bans** (`3.3853` vs `4.3609`, ΔLL `-0.9756`, 95% CI `[-1.0708, -0.8830]`, Recall@10 `63.4%`), and also beat `M02_B0_pop` under `STATIC_STARTER_STATE` on 100% unseen patches (`-0.5833` Picks / `-0.5408` Bans). `0 / 2,760` out-of-set quarantined actions; max probability normalization error `<= 8.88e-16`. |
| **M01-v2 / M04** (Orientation-free map victory) | **FAILS PROSPECTIVE CONFIRMATORY GATES** (`MODEL_NOT_ADMITTED`) | Map coverage (`138 / 138 = 100.0%`) and exact orientation symmetry (`<= 2.22e-16`) passed, **but zero non-trivial models beat `B0_side` (`LL = 0.6880`, `Brier = 0.2474`, `ECE = 0.0034`)** in either regime (`B1_cb = 0.6924`, ΔLL `+0.0044` `[-0.0462, +0.0516]`; `B2_compact_cb = 0.6980`, ΔLL `+0.0100` `[-0.0427, +0.0600]`; `B1_lr = 0.7136`), and all `B1`/`B2` models failed the `ECE <= 0.08` bar (`0.0997`–`0.1338`). |
| **M06 / M07-v2** (First Dragon vs Void Grubs & spatial proxies) | **`FILE_DOWNLOAD_BLOCKED / NOT_EVALUATED_ON_FRESH_HOLDOUT`** | Part A confirmed GRID File Download API returns `HTTP 403 ACCESS_DENIED`. Event-stream 2-second coordinates and timeline objective witnesses are unavailable via Series State; archive downloads were prohibited in WF-088. |

---

## 2. Pre-Lock Hashes, Execution Provenance & Part A Read-Only Diagnostics

All pre-lock hashes below were computed and verified at `2026-12-06T05:23:25Z` strictly before `kr-grid-02-holdout/` existed or any fresh series request was issued (`2026-12-06T05:23:45Z`):

| Artifact | SHA-256 | Timing / Custody |
|---|---|---|
| `docs/STAGE01_KR_GRID_02_PROTOCOL.md` | `aaad0c418e71063acaf6905d132380586af74da0f0b18f22f785854cf6b26e7d` | Registered WF-086; unchanged |
| `../stl-hackathon-2026-grid-starter/kairon-stage01-v016/kr-grid-02-frozen/checksums.json` | `a6b4c9fb9fce58254c808e3db107e717acf34ddef8551f4a1bb197de25b7f0ba` | Frozen WF-088 Part C (`0` fresh series touched; `dev_scale_parity_max_diff = 0.0`) |
| `docs/STAGE01_KR_GRID_02_HOLDOUT_LOCK.md` | `8cab4a98281798a6f91483c1d03dd543e19f83f9d32cc6052c5ad8b994fe2e27` | Locked WF-088 Part C (`2026-12-06T05:23:25Z`, before Part D) |
| `../stl-hackathon-2026-grid-starter/kairon-stage01-v016/kr-grid-02-holdout/checksums.json` | `8a015121fd46975a5eef140532b0cf5cf332daccc8a52bde3d7419e8b5f084c2` | Written WF-088 Part D single-shot pass (`53.6 s`, peak RSS `318.9 MiB`) |

**Part A Read-Only Diagnostic (`0` fresh series touched):**
- `scripts/check_grid_fresh_entitlement.py --diagnose-key` (`2` requests):
  - Request 1 (pinned starter File Download list): `HTTP 403` (`ACCESS_DENIED`, `starter_ready_grid_events: null`).
  - Request 2 (public Loopfeed series `"3"` Series State schema): `HTTP 200` (`SCHEMA_OK`, `games_present: true`, `game_count: 5`, `draft_actions_present: true`, `teams_won_side_present: true`, `players_character_present: true`).
- Read-only Loopfeed `"3"` & starter Central Data field verification (`2` clean GraphQL requests after GRID rejected multi-`__type` introspection with `BadFaithIntrospection`): confirmed `valid`, `started`, `finished`, `updatedAt`, `startedAt`, `format`, `games.titleVersion.name`, `games.draftActions`, and `games.teams { id name side won players { id character { id name } } }`.

---

## 3. Deterministic Eligibility Funnel (`0` Manual Exclusions, `0` Starter Overlap)

| Stage | Count | Deterministic Detail |
|---|---|---|
| Central Data query window (UTC) | `2026-10-14T00:56:55.554Z` → `2026-12-06T05:23:45.719Z` | `titleId: "3"` LoL, `orderBy: StartTimeScheduled`, `2` pages (`HTTP 200` × 2) |
| Total Central Data edges seen | `61` | `1` skipped (`LOOPFEED_SERIES_ID` / starter guard); `0` skipped before embargo floor |
| Unique post-starter candidates probed | `60` | `starter_overlap_count = 0`; `capped_at_max_probes = false` |
| Series State HTTP responses | `60 / 60` (`HTTP 200`) | `0` fetch errors, `0` rate-limit errors |
| Readable Series State payloads | `59 / 60` | `1` excluded: `SERIES_STATE_NULL` |
| Eligible finished series | **`56 / 59`** | `3` excluded: `SERIES_NOT_FINISHED`; all `56` anchored on `series_state.updatedAt` |
| Eligible scheduled span (UTC) | `2026-10-14T09:00:00Z` → `2026-11-14T19:00:00Z` | Strictly `> max_starter_released_at + 24h` (`2026-10-14T00:56:55.554Z`) |
| Total games in eligible finished series | `138` | `0` map exclusions |
| Valid completed maps (`outcome_valid`) | **`138 / 138` (100.0%)** | Unique `blue`/`red` sides and unique boolean winner on every map |
| Complete 20-step drafts (`draft_complete`) | **`138 / 138` (100.0%)** | Contiguous turns `1..20`, 5 picks + 5 bans per side, 20 distinct champions |
| Observed holdout patches | `3` (`16.18`, `16.20`, `16.22`) | **All 3 patches are strictly unseen in the 745 starter corpus** (starter max patch `16.17`) |

**Official Riot Data Dragon Historical Rosters Cached (`kr-grid-02-holdout/ddragon-rosters/`, zero GRID data sent to Riot):**
- `16.18` → `16.18.1` (`173` champions, `SHA-256: 43eb475fb9d2730a33f4d1ed30d0369edeaa6715e2039280e1d07ae29588dfda`) — `130` pick steps / `130` ban steps (`13` maps)
- `16.20` → `16.20.1` (`173` champions, `SHA-256: 84fd12721ea0cec502d2a747aea94d8e57d4da337422d1d3ca33a7890909787f`) — `1,070` pick steps / `1,070` ban steps (`107` maps)
- `16.22` → `16.22.1` (`173` champions, `SHA-256: ab0bebb32fdc048a35ed6182d127ae43adcc4734b6360a84ee0b6f508773e0cf`) — `180` pick steps / `180` ban steps (`18` maps)

---

## 4. M01-v2 / M04 — Orientation-Free Map Victory Results (`FAILS CONFIRMATORY GATE`)

### 4.1. Primary Regime — `WALK_FORWARD_24H_EMBARGO` (`56` series, `138` maps; up to `54` prior holdout series ingested across `126` maps; `85` warm-team / `53` cold-team; `99` seen-patch / `39` unseen-patch)

| Model | Log Loss | Brier | ROC AUC | 10-bin ECE | Max Sym Err | Warm (`n=85`) LL / AUC | Cold (`n=53`) LL / AUC | Seen Patch (`n=99`) LL | Unseen Patch (`n=39`) LL |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`B0_side`** | **`0.6880`** | **`0.2474`** | `0.5000` | **`0.0034`** | `2.22e-16` | `0.6854` / `0.5000` | `0.6923` / `0.5000` | `0.6909` | `0.6806` |
| `B1_cb` (Primary) | `0.6924` | `0.2498` | `0.5560` | `0.0997` | `1.11e-16` | `0.7297` / `0.4820` | `0.6326` / `0.6729` | `0.6934` | `0.6899` |
| `B2_compact_cb` (Primary) | `0.6980` | `0.2524` | `0.5573` | `0.1125` | `2.22e-16` | `0.7388` / `0.4831` | `0.6325` / `0.6843` | `0.7038` | `0.6832` |
| `B2_cb` (Secondary) | `0.6983` | `0.2526` | `0.5335` | `0.1165` | `2.22e-16` | `0.7292` / `0.4977` | `0.6489` / `0.5643` | `0.7014` | `0.6906` |
| `B2_compact_lr` (Secondary) | `0.7040` | `0.2556` | `0.5407` | `0.1311` | `2.22e-16` | `0.7441` / `0.4595` | `0.6397` / `0.6529` | `0.7037` | `0.7048` |
| `B1_lr` (Primary) | `0.7136` | `0.2598` | `0.5475` | `0.1338` | `2.22e-16` | `0.7588` / `0.4595` | `0.6412` / `0.6714` | `0.7164` | `0.7065` |

**Paired 2,000-Draw Whole-Series Clustered Bootstrap (`WALK_FORWARD_24H_EMBARGO`, `56` series; negative Δ = improvement):**

| Comparison | Tier | Δ Log Loss (95% CI) | Δ Brier (95% CI) |
|---|---|---:|---:|
| `B1_cb - B0_side` | Primary | `+0.0044` (`[-0.0462, +0.0516]`) | `+0.0024` (`[-0.0220, +0.0250]`) |
| `B2_compact_cb - B0_side` | Primary | `+0.0100` (`[-0.0427, +0.0600]`) | `+0.0050` (`[-0.0205, +0.0292]`) |
| `B1_lr - B0_side` | Primary | `+0.0256` (`[-0.0463, +0.0912]`) | `+0.0124` (`[-0.0205, +0.0427]`) |
| `B2_compact_lr - B0_side` | Secondary | `+0.0160` (`[-0.0481, +0.0749]`) | `+0.0082` (`[-0.0216, +0.0357]`) |
| `B2_cb - B0_side` | Secondary | `+0.0103` (`[-0.0399, +0.0573]`) | `+0.0052` (`[-0.0189, +0.0277]`) |
| `B2_compact_cb - B1_cb` | Secondary | `+0.0056` (`[-0.0010, +0.0134]`) | `+0.0025` (`[-0.0005, +0.0062]`) |
| `B2_compact_cb - B1_lr` | Secondary | `-0.0157` (`[-0.0410, +0.0089]`) | `-0.0074` (`[-0.0186, +0.0031]`) |
| `B2_compact_lr - B1_lr` | Secondary | `-0.0097` (`[-0.0179, -0.0013]`) | `-0.0042` (`[-0.0077, -0.0006]`) |
| `B2_cb - B1_cb` | Secondary | `+0.0059` (`[-0.0050, +0.0175]`) | `+0.0028` (`[-0.0025, +0.0084]`) |

### 4.2. Sensitivity Regime — `STATIC_STARTER_STATE` (`0` holdout state updates; `35` warm-team / `103` cold-team; `0` seen-patch / `138` unseen-patch)

| Model | Log Loss | Brier | ROC AUC | 10-bin ECE | Warm (`n=35`) LL / AUC | Cold (`n=103`) LL / AUC | ΔLL vs `B0_side` (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`B0_side`** | **`0.6880`** | **`0.2474`** | `0.5000` | **`0.0034`** | `0.6787` / `0.5000` | `0.6912` / `0.5000` | — |
| `B1_cb` | `0.7078` | `0.2570` | `0.5332` | `0.1009` | `0.7167` / `0.4218` | `0.7048` / `0.5487` | `+0.0198` (`[-0.0356, +0.0719]`) |
| `B2_compact_cb` | `0.7083` | `0.2572` | `0.5354` | `0.1005` | `0.7154` / `0.4456` | `0.7059` / `0.5655` | `+0.0203` (`[-0.0363, +0.0748]`) |
| `B2_cb` | `0.7110` | `0.2585` | `0.5083` | `0.1431` | `0.7051` / `0.5272` | `0.7130` / `0.5053` | `+0.0230` (`[-0.0299, +0.0745]`) |
| `B2_compact_lr` | `0.7476` | `0.2736` | `0.5174` | `0.1449` | `0.7134` / `0.3707` | `0.7592` / `0.5485` | `+0.0596` (`[-0.0264, +0.1474]`) |
| `B1_lr` | `0.7652` | `0.2799` | `0.5184` | `0.1499` | `0.7157` / `0.3435` | `0.7821` / `0.5491` | `+0.0772` (`[-0.0203, +0.1756]`) |

### 4.3. Honest Diagnostic Reading for M01-v2 / M04 Failure
1. **Severe cross-period roster & team-population shift:** Under `STATIC_STARTER_STATE`, **`103 / 138` (`74.6%`)** holdout maps involved at least one team completely absent from the 745 starter archives, and **100%** of holdout maps occurred on post-starter patches (`16.18`, `16.20`, `16.22`). Even on the `35` starter-warm maps, `B1_lr` (`AUC = 0.3435`) and `B1_cb` (`AUC = 0.4218`) inverted relative to starter Elo.
2. **Global un-tiered Elo & experience-difference miscalibration:** Under `WALK_FORWARD_24H_EMBARGO`, `B1`/`B2` improved substantially relative to `STATIC_STARTER_STATE` (`B1_lr` dropped from `0.7652` to `0.7136`; `B1_cb` from `0.7078` to `0.6924`), and `B1_cb` / `B2_compact_cb` achieved `LL = 0.6326 / 0.6325` (`AUC = 0.6729 / 0.6843`) on the `53` cold-team maps — yet degraded sharply on the `85` warm-team maps (`LL = 0.7297 / 0.7388`, `AUC = 0.4820 / 0.4831`). Un-decayed global Elo across heterogeneous tournaments plus `log1p(n_A) - log1p(n_B)` experience mismatch produced overconfident predictions (`ECE = 0.0997`–`0.1338`, failing `<= 0.08`).
3. **Zero post-hoc tuning applied:** Per single-shot pre-registration discipline, no model was retuned, recalibrated, or re-evaluated on `FRESH_HOLDOUT`. Any future M01/M04 remediation (e.g., player-level / roster-aware ratings, regional tiering / Elo decay, removing raw corpus-count `exp_diff`, and calibration drift monitoring) requires a fresh pre-registered protocol (`KR-GRID-03`) and a brand-new sealed holdout frame.

---

## 5. M02-v2 — Opponent Draft Range Results (`PATCH_POOL_MINUS_FEARLESS`, `PASSES PROSPECTIVE GATES`)

- **Pool provenance:** `pool_basis = "PATCH_POOL_MINUS_FEARLESS"`, `pool_basis_caveats = ["DISABLEMENTS_UNVERIFIED"]`.
- **Legality & normalization invariants:** `0` excluded maps, **`0` quarantined out-of-set actions** across all `1,380` pick steps and `1,380` ban steps (`2,760` total turns across 3 unseen patches), zero silent `C_i` expansions, max normalization error `<= 8.88e-16`.

### 5.1. Primary Regime — `WALK_FORWARD_24H_EMBARGO` (`56` series, `1,380` Pick steps + `1,380` Ban steps)

| Action | Model | Log Loss | Recall@5 | Recall@10 | MRR | `Other@5` | `Other@10` | Max Norm Err | ΔLL vs `M02_B0_pop` (95% CI) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Picks** | `M02_B0_pop` | `4.4071` | `12.2%` | `23.2%` | `0.0929` | `0.8350` | `0.6986` | `4.44e-16` | — |
| **Picks** | **`M02_L2_cond` (Primary)** | **`3.5749`** | **`35.5%`** | **`54.6%`** | **`0.2353`** | `0.6793` | `0.5031` | `4.44e-16` | **`-0.8322` (`[-0.8791, -0.7841]`)** |
| **Picks** | `M02_CB_rank` (Secondary) | `4.1980` | `30.9%` | `47.8%` | `0.1998` | `0.7155` | `0.6189` | `4.44e-16` | `-0.2090` (`[-0.2556, -0.1605]`) |
| **Bans** | `M02_B0_pop` | `4.3609` | `12.7%` | `23.6%` | `0.0944` | `0.7739` | `0.6166` | `2.22e-16` | — |
| **Bans** | **`M02_L2_cond` (Primary)** | **`3.3853`** | **`44.9%`** | **`63.4%`** | **`0.2971`** | `0.6039` | `0.4299` | `3.33e-16` | **`-0.9756` (`[-1.0708, -0.8830]`)** |
| **Bans** | `M02_CB_rank` (Secondary) | `4.3261` | `33.6%` | `41.7%` | `0.2467` | `0.7403` | `0.6851` | `8.88e-16` | `-0.0347` (`[-0.0907, +0.0186]`) |

*(Secondary comparison `M02_CB_rank - M02_L2_cond`: `+0.6232` `[+0.5803, +0.6640]` on Picks; `+0.9408` `[+0.8556, +1.0204]` on Bans — confirming `M02_L2_cond` strongly dominates `M02_CB_rank` out-of-sample.)*

### 5.2. Sensitivity Regime — `STATIC_STARTER_STATE` (`0` holdout updates; 100% unseen patches)

| Action | Model | Log Loss | Recall@5 | Recall@10 | MRR | `Other@5` | `Other@10` | ΔLL vs `M02_B0_pop` (95% CI) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **Picks** | `M02_B0_pop` | `4.4622` | `11.2%` | `22.5%` | `0.0858` | `0.8327` | `0.6950` | — |
| **Picks** | **`M02_L2_cond`** | **`3.8789`** | **`28.0%`** | **`45.6%`** | **`0.1837`** | `0.7250` | `0.5673` | **`-0.5833` (`[-0.6626, -0.5027]`)** |
| **Picks** | `M02_CB_rank` | `4.3950` | `25.3%` | `39.9%` | `0.1659` | `0.7290` | `0.6334` | `-0.0673` (`[-0.1227, -0.0119]`) |
| **Bans** | `M02_B0_pop` | `4.4593` | `12.7%` | `22.8%` | `0.0924` | `0.7703` | `0.6116` | — |
| **Bans** | **`M02_L2_cond`** | **`3.9185`** | **`35.9%`** | **`49.4%`** | **`0.2545`** | `0.6975` | `0.5574` | **`-0.5408` (`[-0.6674, -0.3983]`)** |
| **Bans** | `M02_CB_rank` | `4.4465` | `29.5%` | `38.2%` | `0.2159` | `0.7806` | `0.7226` | `-0.0128` (`[-0.0883, +0.0641]`) |

### 5.3. P11 Point-in-Time Blind Pick % Coverage (Starter-Frozen P1 Role Priors, `1,380` Picks)

| Breakdown | Total Picks | `RESOLVED` | `BLIND` | `RESPONSE` | `FLEX_AMBIGUOUS` | `UNKNOWN` |
|---|---:|---:|---:|---:|---:|---:|
| **Overall** | `1,380` | `402` (`29.1%`) | `301` (`21.8%`) | `101` (`7.3%`) | `973` (`70.5%`) | `5` (`0.4%`) |
| Blue side | `690` | `190` (`27.5%`) | `137` | `53` | `497` (`72.0%`) | `3` |
| Red side | `690` | `212` (`30.7%`) | `164` | `48` | `476` (`69.0%`) | `2` |

*(Resolution dropped modestly from `35.9%` on the starter corpus to `29.1%` on holdout because Series State carries no event-stream P1 role telemetry, keeping P1 role priors frozen at `2026-10-13`; abstention remained high-integrity with `70.5%` explicitly held as `FLEX_AMBIGUOUS` and `0.4%` as `UNKNOWN`.)*

---

## 6. M06 / M07-v2, Governance Boundaries & Next Decisions

- **M06 / M07-v2:** `FILE_DOWNLOAD_BLOCKED / NOT_EVALUATED_ON_FRESH_HOLDOUT` (File Download API confirmed `HTTP 403 ACCESS_DENIED`).
- **Governance & admission boundaries:**
  - `MODEL_NOT_ADMITTED` remains enforced across code, shared contracts, and UI.
  - **`M02_L2_cond`** (`PATCH_POOL_MINUS_FEARLESS`, `DISABLEMENTS_UNVERIFIED`) is the sole KR-GRID-02 model that satisfied its prospective `FRESH_HOLDOUT` log-loss and legality gates (reproducing its `late_dev` performance almost identically: Picks `3.5749` vs `late_dev` `3.5713`, Bans `3.3853` vs `late_dev` `3.3768`) and is eligible for owner review and independent G0–G8 audit as an offline shadow draft-range candidate.
  - **`M01-v2 / M04`** failed prospective confirmation and must NOT be promoted or presented as a calibrated win-probability predictor; any future win-model work requires a new pre-registered design (`KR-GRID-03`: roster/player-aware or league-tiered decayed strength, removing raw corpus-count `exp_diff`, plus calibration monitoring) evaluated on a brand-new sealed holdout frame.
  - `G0–G8`, `PA24–PA27`, causal victory claims, `H06` coach-decision effectiveness, and GitHub/Drive publication remain **OPEN / `NOT_MEASURED`**.
