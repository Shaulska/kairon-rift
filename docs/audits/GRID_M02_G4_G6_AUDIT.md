# WF-102 · M02_L2_cond calibration and subgroup audit

**G4 FAIL_OFFLINE · G6 PASS_OFFLINE · G8 OPEN · MODEL_NOT_ADMITTED**

Opened [WF-088](GRID_STAGE01_KR_GRID_02_HOLDOUT.md) diagnostic on 56 series and 138 maps.
PATCH_POOL_MINUS_FEARLESS, DISABLEMENTS_UNVERIFIED. No refit or temperature adjustment.
Use this to assess draft ranking reliability before H06. Coach benefit and causal impact remain NOT_MEASURED.
H06 and owner approval remain required.

Run `.local/stage01-research-venv/bin/python scripts/stage01_m02_g4_g6_audit.py`.
Verified checksums.json SHA-256 for kr-grid-02-frozen `a6b4c9fb9fce58254c808e3db107e717acf34ddef8551f4a1bb197de25b7f0ba`
and kr-grid-02-holdout `8a015121fd46975a5eef140532b0cf5cf332daccc8a52bde3d7419e8b5f084c2`, including all listed files.

WF-102 fixed bars apply only to walk-forward estimates before rounding.
G4 requires Top-1 ECE and both absolute gaps ≤ 0.05 for picks and bans separately.
pK is mean top-K mass, RK is recall. gapK = abs(pK − RK), identical to Other@K
absolute calibration error by complementation. ECE weights absolute Top-1 reliability
gaps by bin frequency (left inclusive, final bin includes 1). Brier sums squared
errors over all legal classes. Intervals use 2,000 whole-series percentile bootstrap
draws with replacement per slice, seed 20261206, weighted by steps.

G6 requires ΔLL (conditional minus popularity in nats) below zero at ≥50 steps
and no ΔLL above +0.05 at any size. Groups split by action, one dimension at a time.
Warmth uses acting team history at starter freeze. Game 3+ includes every later game.
Intervals are descriptive, with overlapping groups and no multiplicity adjustment.

## WALK_FORWARD_24H_EMBARGO · picks · n = 1380 · PASS_OFFLINE

| Metric | Estimate [95% CI] |
|---|---|
| ΔLL | -0.832174 [-0.879053, -0.784094] |
| Brier | 0.956741 [0.952402, 0.961012] |
| p1 | 0.093961 [0.090663, 0.097390] |
| R1 | 0.099275 [0.080848, 0.118752] |
| p5 | 0.320729 [0.312361, 0.328839] |
| R5 | 0.355072 [0.321230, 0.385816] |
| p10 | 0.496851 [0.486281, 0.506645] |
| R10 | 0.546377 [0.511665, 0.579717] |
| ECE | 0.011828 [0.005491, 0.030165] |
| gap5 / Other@5 error | 0.034344 [0.004568, 0.066610] |
| gap10 / Other@10 error | 0.049526 [0.016285, 0.084249] |

| Top-1 bin | Steps | Mean confidence | Accuracy |
|---|---:|---:|---:|
| 0.0–0.1 | 942 | 0.071308 | 0.083864 |
| 0.1–0.2 | 392 | 0.130615 | 0.130102 |
| 0.2–0.3 | 41 | 0.235148 | 0.170732 |
| 0.3–0.4 | 5 | 0.330483 | 0.000000 |
| 0.4–0.5 | 0 | — | — |
| 0.5–0.6 | 0 | — | — |
| 0.6–0.7 | 0 | — | — |
| 0.7–0.8 | 0 | — | — |
| 0.8–0.9 | 0 | — | — |
| 0.9–1.0 | 0 | — | — |

## WALK_FORWARD_24H_EMBARGO · bans · n = 1380 · FAIL_OFFLINE

| Metric | Estimate [95% CI] |
|---|---|
| ΔLL | -0.975559 [-1.070830, -0.882992] |
| Brier | 0.938395 [0.930645, 0.945341] |
| p1 | 0.137470 [0.127822, 0.146862] |
| R1 | 0.146377 [0.125895, 0.167770] |
| p5 | 0.396092 [0.379119, 0.412817] |
| R5 | 0.448551 [0.417967, 0.478001] |
| p10 | 0.570100 [0.550353, 0.589620] |
| R10 | 0.634058 [0.601514, 0.667180] |
| ECE | 0.015633 [0.006742, 0.037734] |
| gap5 / Other@5 error | 0.052458 [0.022763, 0.080305] |
| gap10 / Other@10 error | 0.063958 [0.031996, 0.095870] |

| Top-1 bin | Steps | Mean confidence | Accuracy |
|---|---:|---:|---:|
| 0.0–0.1 | 411 | 0.083631 | 0.094891 |
| 0.1–0.2 | 775 | 0.138962 | 0.154839 |
| 0.2–0.3 | 174 | 0.233363 | 0.218391 |
| 0.3–0.4 | 18 | 0.344901 | 0.277778 |
| 0.4–0.5 | 2 | 0.413651 | 0.000000 |
| 0.5–0.6 | 0 | — | — |
| 0.6–0.7 | 0 | — | — |
| 0.7–0.8 | 0 | — | — |
| 0.8–0.9 | 0 | — | — |
| 0.9–1.0 | 0 | — | — |

## STATIC_STARTER_STATE · picks · n = 1380 · Sensitivity only

| Metric | Estimate [95% CI] |
|---|---|
| ΔLL | -0.583288 [-0.662623, -0.502663] |
| Brier | 0.968847 [0.965491, 0.972393] |
| p1 | 0.076817 [0.070979, 0.081985] |
| R1 | 0.066667 [0.053247, 0.080330] |
| p5 | 0.274957 [0.257280, 0.290687] |
| R5 | 0.279710 [0.252815, 0.306345] |
| p10 | 0.432675 [0.408858, 0.454787] |
| R10 | 0.455797 [0.418655, 0.488889] |
| ECE | 0.010960 [0.003940, 0.024082] |
| gap5 / Other@5 error | 0.004753 [0.000396, 0.033215] |
| gap10 / Other@10 error | 0.023122 [0.001206, 0.058125] |

| Top-1 bin | Steps | Mean confidence | Accuracy |
|---|---:|---:|---:|
| 0.0–0.1 | 1111 | 0.062848 | 0.050405 |
| 0.1–0.2 | 257 | 0.130122 | 0.132296 |
| 0.2–0.3 | 12 | 0.228573 | 0.166667 |
| 0.3–0.4 | 0 | — | — |
| 0.4–0.5 | 0 | — | — |
| 0.5–0.6 | 0 | — | — |
| 0.6–0.7 | 0 | — | — |
| 0.7–0.8 | 0 | — | — |
| 0.8–0.9 | 0 | — | — |
| 0.9–1.0 | 0 | — | — |

## STATIC_STARTER_STATE · bans · n = 1380 · Sensitivity only

| Metric | Estimate [95% CI] |
|---|---|
| ΔLL | -0.540845 [-0.667360, -0.398307] |
| Brier | 0.956074 [0.950102, 0.961986] |
| p1 | 0.100171 [0.088846, 0.110952] |
| R1 | 0.139855 [0.117724, 0.161538] |
| p5 | 0.302451 [0.274560, 0.328759] |
| R5 | 0.359420 [0.312989, 0.401422] |
| p10 | 0.442634 [0.407014, 0.476226] |
| R10 | 0.494203 [0.436491, 0.545396] |
| ECE | 0.041807 [0.024874, 0.062505] |
| gap5 / Other@5 error | 0.056969 [0.026829, 0.086957] |
| gap10 / Other@10 error | 0.051569 [0.013074, 0.090048] |

| Top-1 bin | Steps | Mean confidence | Accuracy |
|---|---:|---:|---:|
| 0.0–0.1 | 782 | 0.067296 | 0.101023 |
| 0.1–0.2 | 537 | 0.132488 | 0.188082 |
| 0.2–0.3 | 57 | 0.228988 | 0.228070 |
| 0.3–0.4 | 4 | 0.353089 | 0.000000 |
| 0.4–0.5 | 0 | — | — |
| 0.5–0.6 | 0 | — | — |
| 0.6–0.7 | 0 | — | — |
| 0.7–0.8 | 0 | — | — |
| 0.8–0.9 | 0 | — | — |
| 0.9–1.0 | 0 | — | — |

## Walk-forward stability

| Action | Group | Steps | ΔLL [95% CI] | R5 | R10 | ECE | gap5 | G6 |
|---|---|---:|---|---:|---:|---:|---:|---|
| ban | 16.18 | 130 | -0.742779 [-0.912395, -0.485183] | 0.461538 | 0.638462 | 0.052922 | 0.076170 | PASS_OFFLINE |
| ban | 16.20 | 1070 | -1.037648 [-1.144554, -0.941153] | 0.454206 | 0.638318 | 0.009335 | 0.045343 | PASS_OFFLINE |
| ban | 16.22 | 180 | -0.774591 [-1.025322, -0.574034] | 0.405556 | 0.605556 | 0.030339 | 0.077631 | PASS_OFFLINE |
| ban | BAN_1 | 828 | -1.044886 [-1.144442, -0.940874] | 0.503623 | 0.666667 | 0.043290 | 0.103328 | PASS_OFFLINE |
| ban | BAN_2 | 552 | -0.871568 [-1.002067, -0.742724] | 0.365942 | 0.585145 | 0.028152 | 0.023846 | PASS_OFFLINE |
| ban | Game 1 | 560 | -1.030263 [-1.117517, -0.939675] | 0.426786 | 0.583929 | 0.014775 | 0.059991 | PASS_OFFLINE |
| ban | Game 2 | 360 | -0.989489 [-1.118562, -0.857319] | 0.433333 | 0.661111 | 0.024535 | 0.035152 | PASS_OFFLINE |
| ban | Game 3+ | 460 | -0.898059 [-1.035816, -0.763971] | 0.486957 | 0.673913 | 0.028082 | 0.056833 | PASS_OFFLINE |
| ban | blue | 690 | -1.044506 [-1.151879, -0.940980] | 0.484058 | 0.673913 | 0.050340 | 0.090232 | PASS_OFFLINE |
| ban | cold | 705 | -0.947262 [-1.085692, -0.822230] | 0.446809 | 0.628369 | 0.027425 | 0.065579 | PASS_OFFLINE |
| ban | red | 690 | -0.906611 [-1.039820, -0.774981] | 0.413043 | 0.594203 | 0.030128 | 0.014685 | PASS_OFFLINE |
| ban | starter-warm | 675 | -1.005113 [-1.126420, -0.886030] | 0.450370 | 0.640000 | 0.010542 | 0.038754 | PASS_OFFLINE |
| pick | 16.18 | 130 | -0.688367 [-0.818058, -0.581669] | 0.246154 | 0.469231 | 0.027107 | 0.075932 | PASS_OFFLINE |
| pick | 16.20 | 1070 | -0.859283 [-0.916397, -0.803521] | 0.351402 | 0.542056 | 0.013964 | 0.027561 | PASS_OFFLINE |
| pick | 16.22 | 180 | -0.774881 [-0.886173, -0.639432] | 0.455556 | 0.627778 | 0.050207 | 0.154307 | PASS_OFFLINE |
| pick | Game 1 | 560 | -0.922127 [-0.986489, -0.855293] | 0.333929 | 0.523214 | 0.025676 | 0.042994 | PASS_OFFLINE |
| pick | Game 2 | 360 | -0.922356 [-1.017717, -0.839655] | 0.369444 | 0.552778 | 0.016221 | 0.050349 | PASS_OFFLINE |
| pick | Game 3+ | 460 | -0.652087 [-0.731224, -0.568841] | 0.369565 | 0.569565 | 0.013256 | 0.011286 | PASS_OFFLINE |
| pick | PICK_B1 | 138 | -1.018969 [-1.137984, -0.905240] | 0.340580 | 0.521739 | 0.016010 | 0.016417 | PASS_OFFLINE |
| pick | PICK_B2_B3 | 276 | -0.735817 [-0.822039, -0.647659] | 0.300725 | 0.518116 | 0.003190 | 0.035881 | PASS_OFFLINE |
| pick | PICK_B4_B5 | 276 | -0.880650 [-0.996522, -0.759739] | 0.347826 | 0.579710 | 0.030408 | 0.052410 | PASS_OFFLINE |
| pick | PICK_R1_R2 | 276 | -0.835057 [-0.928888, -0.741520] | 0.369565 | 0.536232 | 0.045539 | 0.101236 | PASS_OFFLINE |
| pick | PICK_R3 | 138 | -0.672167 [-0.803845, -0.542414] | 0.289855 | 0.492754 | 0.029575 | 0.014012 | PASS_OFFLINE |
| pick | PICK_R4 | 138 | -0.837994 [-0.961043, -0.709583] | 0.413043 | 0.579710 | 0.028774 | 0.073621 | PASS_OFFLINE |
| pick | PICK_R5 | 138 | -0.889556 [-1.101470, -0.673398] | 0.471014 | 0.601449 | 0.030268 | 0.069971 | PASS_OFFLINE |
| pick | blue | 690 | -0.797280 [-0.867131, -0.727903] | 0.371014 | 0.544928 | 0.015087 | 0.056509 | PASS_OFFLINE |
| pick | cold | 705 | -0.852282 [-0.910949, -0.790822] | 0.391489 | 0.587234 | 0.022426 | 0.081025 | PASS_OFFLINE |
| pick | red | 690 | -0.867067 [-0.930298, -0.797345] | 0.339130 | 0.547826 | 0.017087 | 0.012178 | PASS_OFFLINE |
| pick | starter-warm | 675 | -0.811172 [-0.882403, -0.744190] | 0.317037 | 0.503704 | 0.004596 | 0.014413 | PASS_OFFLINE |
