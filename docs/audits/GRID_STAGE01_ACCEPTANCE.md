# Stage 1 GRID integration and local acceptance

WF-078 completes the local scorer and replay checks for the approved Stage 1 v0.16 task. The owner can compare the two historical cutoffs in the running application. The experimental map-strength score is recoverable for the same frozen context. G0–G8 admission and H06 coaching effectiveness remain open.

## Corpus, evaluation and resources

Verified and read **745 of 745** LoL archives to EOF, including 742 downloads and three verified reuses. The pinned corpus contains 370,955,023 compressed bytes and 1,741 catalog map rows. Structural processing streamed 1,614,668 envelopes. There were 722 complete series, one series with an excluded restart fragment, and 22 excluded series. Six lacked a recognized start and 16 had only an invalid session. Series 2885343 had a valid first session and a separate invalid restart. See the acquisition and screening evidence. [WF-076](../../AI_WORKFLOW_LOG.md#wf-076--stage-1-mac-environment-and-full-lol-corpus-preflight)

| Task | Eligible population and result |
|---|---|
| M01 map outcome | 627 maps in 287 training series, 243 in 84 tuning series, 105 in 70 calibration series, 297 in 107 final series. Final log loss / Brier were 0.6932 / 0.2500 for historical frequency, 0.6621 / 0.2351 for Elo, 0.7047 / 0.2557 for logistic regression and 0.7042 / 0.2552 for CatBoost CPU. Elo minus frequency log-loss difference was −0.0311 with a 95% series bootstrap interval of [−0.0715, +0.0089]. |
| M02 next draft choice | The late period held 2,990 picks and 2,990 bans in complete ordered drafts across 107 series. No turn passed the historical legal-pool check. Ranking scores and the role-dependent blind-pick rate are unavailable. |
| M06/M07 early dragon | Cloud9 had 20 affirmative observations and 38 censored outcomes in 58 late opportunities. Earlier opponents had 28 affirmative observations and 46 censored outcomes in 74 opportunities. Matched observed results used 15 late and 17 earlier series. The side/map-adjusted difference remains between −65.5 and +62.0 percentage points under the censoring sensitivity analysis. |

The registered whole-series split was 446 train, 109 tune, 75 calibration and 112 final. Three previously audited series were reserved. The final partition was opened after the protocol, executable evaluation, development projections and model bundle were frozen. Integration checked one already evaluated context and its existing prediction against the frozen study. No tuning or repeated holdout scoring was needed. Full denominators, calibration and subgroups are in the [research report](GRID_STAGE01_RESEARCH.md).

The Mac ran arm64 macOS 26.2, CPython 3.12.14 and uv 0.13.9 with 8 GiB RAM. Research package versions were scikit-learn 1.9.1, SciPy 1.18.1, CatBoost 1.2.10 and Optuna 5.1.0. Acquisition took 46.76 s with 109,592,576 bytes maximum resident size. The four-worker corpus pass took 111.47 s with reported maximum resident size 84,721,664 bytes. The final evaluation took 29.68 s with reported maximum resident size 167,411,712 bytes. These are macOS process-level measurements. Aggregate worker RSS was not measured. At WF-078 readback the external source tree occupied 377,008 KiB including 908 KiB for the study and integration artifacts. The optional environment occupied 502,512 KiB.

## Reproduction and local artifacts

From the project root, after the locked environment and WF-077 local study receipts are present:

```sh
source .local/activate-toolchain
uv run --frozen python scripts/check_stage01_integration.py prepare
uv run --frozen python scripts/dev.py --build --stage01
```

With the application running, use a second process for the verification.

```sh
source .local/activate-toolchain
uv run --frozen python scripts/check_stage01_integration.py verify --port 8000
```

The same `Stage01Scorer` resolves the frozen `DecisionContext` in the offline batch and on the loopback map-strength endpoint. The private artifact binds the dataset, pre-draft features, registered split, Elo version and observer scope. The repeated calculation matched the original WF-077 batch and the integration batch with an absolute error of **0** against the fixed **1e-12** tolerance. The model selection for this parity check is Elo, the best observed map log-loss baseline in this study. This choice concerns technical verification only. The API returned `NO_RECOMMENDATION` with `MODEL_NOT_ADMITTED`. Unsupported context, missing weights, corrupt weights and revocation returned distinct reasons without a numerical estimate. The default app runs with its base environment.

In **Timed replay**, select **Historical GRID · local archive**, open replay and choose **Earlier cutoff** or **Later cutoff**. Both application runs agreed with independent source-prefix reconstructions. The two runs used different replay sessions and produced identical frame hashes at each cutoff. Rewinding restored the original earlier card. The local clock is game time and cursor order is virtual file order. Historical receipt, observation freshness relative to team receipt, and team visibility are unverified.

| Cutoff | File cursor | Disclosed observation |
|---|---:|---|
| 09:34 | 257 | Cloud9 dragon capture unconfirmed. No map winner disclosed. |
| 09:37 | 258 | Accepted source event and resulting counter confirm the Cloud9 dragon. No map winner disclosed. |

The private study directory is `../stl-hackathon-2026-grid-starter/kairon-stage01-v016/kr-grid-01-v1/`. Open `m01-integration.json` for the exact frozen context and `m01-parity.json` for the batch comparison. `objective-replay-index.json` links both cutoffs to the source archive, series, session, map and game clock. Full predictions, weights and source-derived records remain local. The [adapter guide](../GRID_ADAPTER.md#full-lol-corpus-preflight) has the corpus commands.

## Verification and decision boundary

Regressions cover interruption after a durable archive checkpoint with reuse on restart, corrupt and truncated input, suppression of future winner and pick data, final-role and holdout isolation, unsupported model contexts and revocation. Chromium exercised the new cutoff buttons with the keyboard, both themes, widths 1440, 1280, 1024, 768 and 360 px, and the earlier card at 200% zoom. The historical browser run blocked all non-loopback requests. Restricted match frames were excluded from screenshots. The two WF-043 baseline archive hashes were verified. Formal screen-reader and independent milestone assessments remain pending.

PA10 and PA15 apply directly to the prefix and abstention checks. PA24–PA27 and H06 define the next coaching evidence boundary. For a later map, the coach can keep standard river coverage or prepare an earlier contest. At 09:34 the capture is unconfirmed in the observed prefix. By 09:37 the capture is confirmed. The episode lacks verified team visibility and an observation of earlier river control, while the cohort has substantial censoring. Keep the capture in review evidence and leave the decision to revise the plan with the coach. [Acceptance scenarios](../PRODUCT_SPECIFICATION.md#11-end-to-end-acceptance-scenarios) · [H06](../RESEARCH_PROTOCOL.md#12-h06--decision-effectiveness-for-coaches)
