# Stage 1 GRID research results

KR-GRID-01 v1 evaluated three preparation questions on the local pinned GRID corpus. Elo had the lowest observed final map loss. Its paired interval includes zero. Draft ranking lacked verified legal alternatives. Missing dragon observations leave the direction of the Cloud9 tendency unresolved. These results support historical evidence review. Model admission and coaching effectiveness remain open.

## Registration and final opening

The [preregistration](../STAGE01_GRID_PROTOCOL.md) was saved at 03:52:24 UTC on 5 December 2026, SHA-256 `a22eb0441909274154871f06ed7a80f3858d63b1429d3be3ca7a2a32d27d6860`. Calendar dates and the earlier WF-076 structural inventory informed the split. The three previously selected regression series were held outside the research sample. The early extraction was repeated to recognize elemental objective counters and reject clock resets, while the late partition remained sealed. After tuning and calibration the executable code, split, dependency lock, early projections and model bundle were bound by a freeze receipt, SHA-256 `0bfce83f983c861146ee9bb34ddf67461570c71e8d1129123936d756d2d1629d`. The exclusive opening receipt records 04:01:13 UTC. The final scoring command ran once. Subsequent verification recomputed the reported metrics from saved predictions and checked the selected episode against its source prefix.

| UTC period | Assigned series | Catalog maps | M01 series | M01 maps |
|---|---:|---:|---:|---:|
| Train through 2025-08-12 | 446 | 986 | 287 | 627 |
| Tune from 2025-08-13 | 109 | 315 | 84 | 243 |
| Calibrate from 2026-01-24 | 75 | 115 | 70 | 105 |
| Final from 2026-02-27 | 112 | 314 | 107 | 297 |

M01 excluded 26, 7, 10 and 17 catalog maps respectively through structural screening. Missing pre-draft identity or cutoff excluded another 316 training and 60 tuning maps. Boundary and disclosure checks excluded 17 training maps in six series and five tuning maps in two series. Every retained map had both scheduled team names corroborated in source evidence before the first observed draft action. Outcomes entered earlier-series histories only after the last observed source time plus 24 hours. Histories remained frozen throughout the late interval. The embargo is an observer-time convention. Historical receipt by a team is unverified.

## M01 pre-draft team strength

All four models predicted the same 297 maps in 107 series, 94.6% of the late period's 314 catalog maps. Team orientation was deterministic per series. Each map in a series received the same pre-series forecast. The observed win frequency for the oriented team was 0.4848. The primary comparison uses map-weighted loss and 2,000 bootstrap resamples of whole series.

| Model | Log loss | Brier | Mean prediction | Five-bin ECE | Paired loss difference from frequency, 95% interval |
|---|---:|---:|---:|---:|---|
| Historical frequency | 0.6932 | 0.2500 | 0.5015 | 0.0167 | Reference |
| Elo | 0.6621 | 0.2351 | 0.5263 | 0.0726 | −0.0311 [−0.0715, +0.0089] |
| Logistic regression | 0.7047 | 0.2557 | 0.6222 | 0.1373 | +0.0114 [−0.0240, +0.0467] |
| CatBoost CPU | 0.7042 | 0.2552 | 0.6228 | 0.1379 | +0.0109 [−0.0258, +0.0486] |

Optuna evaluated three logistic settings and four CatBoost settings. The selected logistic C was 0.1. CatBoost used depth 2 and 50 iterations. Both learned models used calibration-period sigmoid fits. Both overestimated the oriented team's late win frequency by approximately 14 percentage points on average.

| Late subgroup | Maps / series | Frequency loss | Elo loss | Logistic loss | CatBoost loss |
|---|---:|---:|---:|---:|---:|
| Either team had no admitted historical map | 23 / 7 | 0.6928 | 0.7838 | 0.6400 | 0.7162 |
| Both teams had history | 274 / 100 | 0.6933 | 0.6519 | 0.7101 | 0.7031 |
| Patch label absent from prior admitted history | 281 / 103 | 0.6932 | 0.6590 | 0.7009 | 0.7004 |
| Previously seen patch label | 16 / 4 | Below five-series threshold | | | |

Historical patch labels served only for evaluation. The private summary contains patch-level results, reliability bins, Brier and ECE for supported subgroups. Repeated teams across series limit the interpretation of the bootstrap. No causal benefit or serving promotion was assessed.

## M02 next pick or ban

| Partition | Raw picks / bans | Picks / bans in complete ordered streams | Series with complete ordered streams | Admitted turns |
|---|---:|---:|---:|---:|
| Train | 9,643 / 9,665 | 9,520 / 9,520 | 434 | 0 |
| Tune | 3,113 / 3,126 | 3,070 / 3,070 | 107 | 0 |
| Calibrate | 1,084 / 1,100 | 1,070 / 1,070 | 70 | 0 |
| Final | 3,032 / 3,073 | 2,990 / 2,990 | 107 | 0 |

The order screen required 20 sequential source turns with matched actor and target identities. In the late period 42 pick and 83 ban records fell outside these complete streams. Across all periods the screen found zero turns with a recognized explicit pool field in the inspected draft records. The project has no verified historical event-by-event champion universe and disablement mapping for these observations. A complete sequence describes the choices that occurred. Conditional choice additionally requires every alternative available immediately before the turn. The official First Stand explanation establishes carryover for that tournament, and Riot documents patch-version differences for its static catalog. Neither supplies a per-turn historical eligibility manifest for this study. [First Stand format](https://lolesports.com/en-GB/news/fst-2025-primer) · [Riot Data Dragon](https://developer.riotgames.com/docs/lol#data-dragon)

There were zero admitted series and turns for training or scoring either ranking model. Pick/ban log loss, Recall@5/10, MRR, residual probability mass and paired intervals are undefined. Professional role-based Blind Pick % remains unavailable. The order and pool exclusions overlap.

## M06/M07 Cloud9 dragons by 10:00

Of 58 late Cloud9 map opportunities, 20 had affirmative evidence and 38 were censored. Twenty-two had a clock or counter conflict and sixteen lacked decisive timed evidence. Among 74 earlier opposing-team opportunities, 28 were affirmative and 46 were censored. Thirteen had a conflict and 33 lacked decisive evidence. Zero negatives met the registered confirmation rule in either cohort.

Matching by map number and side retained 20/20 affirmative late observations in 15 series and 26/26 affirmative earlier observations in 17 series, across seven supported strata. The standardized observed difference was zero. Only 660 of 2,000 series-bootstrap draws retained comparison support in every observed stratum. Each supported draw had only affirmative observations and yielded zero. This conditional interval cannot resolve the frequency of dragon taking across all eligible maps.

A supplementary censoring sensitivity calculation was fixed in the evaluation code before the final opening. Allowing each censored outcome to take either value gives a late frequency range of 34.5%–100% and an earlier range of 37.8%–100%. The corresponding side/map-standardized difference can range from −65.5 to +62.0 percentage points. The ranges describe incomplete identification from missing outcomes. A coach can review a confirmed dragon by 09:37 in the local observer episode. Changing a river-vision plan based on a claim of unusually frequent early dragons would require more complete comparison evidence and observations of vision itself.

## Reproduction and artifacts

Use the locked Python 3.12 research group on the authorized Mac. The local run directory is `../stl-hackathon-2026-grid-starter/kairon-stage01-v016/kr-grid-01-v1/`. It contains the registration, checksummed development bundle, opening receipt, individual predictions, aggregate `final-summary.json`, and `objective-episode.json` with the exact source archive, session, game, cursor and clock. The selected archive digest, map, team and positive evidence at that cursor were checked independently. Private data and model artifacts remain in that directory.

The run used these commands from the repository root.

```bash
.venv/bin/python -c 'from scripts.stage01_grid_extract import register; register()'
.venv/bin/python scripts/stage01_grid_extract.py
.local/stage01-research-venv/bin/python scripts/stage01_grid_research.py fit
.local/stage01-research-venv/bin/python scripts/stage01_grid_research.py final
```

Registration, fit and final outputs use exclusive creation. Inspect the retained results for this run. Repeating the study on the same late series is a reproduction of an opened test. The first development projection took 122.58 s. The final development extractor took 132.16 s using two workers. Fit and freeze took 1.87 s and final extraction and evaluation took 29.68 s. macOS time reported maximum resident sizes of 178,388,992 and 167,411,712 bytes for the latter two commands. Aggregate concurrent worker RSS was not measured. The experiment directory used 896 KiB at readback including versioned projections, models and frozen source copies.

## 2026-12-05 methodological addendum · WF-081

The registered v1 zero required an explicit cumulative zero from a valid source state at 600–660 s with timely, coherent observation. The implementation accepted an explicit generic `slayDragon` counter of zero in that interval without requiring a full snapshot or demonstrating continuity through the window. It treated every game-clock decrease through the end of a game as a conflict, including decreases wholly after the relevant cutoff. This deviated from the prefix-relevant registered clock rule. The supplied v1 final and the results above remain the historical record. The early negative class was empty. The [v2 registration](../STAGE01_REMEDIATION_PROTOCOL.md) defines a direct authoritative witness, observation gaps, timing and independent evaluation.

M01 used development history frozen for the late interval of approximately 7.5 months. Population changes, unseen patches and recurring teams limit transfer. Resampling whole series preserves within-series dependence; repeated teams also create between-series dependence. The free-intercept calibration and arbitrary deterministic team orientation can give unequal probabilities after swapping team labels. The approximately 14-point late mean calibration error and the paired Elo interval do not identify a superior model class. M01 remains descriptive pre-series strength context. Serving and H06 remain gated.

A future preregistration must either enforce orientation symmetry (`p(A,B) = 1 − p(B,A)`) or use intercept-free calibration with antisymmetric inputs. Compare each method with Elo on a separate untouched chronological sample. Update histories sequentially only after the last observation plus 24 hours. Account for dependence between repeated teams and within series in paired intervals. Retain calibration, coverage, and explicit empty-stratum results. V1 received no further model selection.
