# Stage 1B · Repeat-audit candidate

**Decision pending independent review.** The audited WF-081 candidate received NO_GO for fresh-frame acquisition under v2. On the same 114 early maps the v3 direct-evidence rule resolves 171 of 228 team outcomes (75.0%). Both early cohorts pass their registered gate. The existing 60-series frame remains exposed. Independent agreement, coaching decision quality, H06 and victory benefit are NOT_MEASURED. Stage 2 remains on hold.

## Direct evidence and coverage

The [v3 registration and analyst procedure](../STAGE01B_PROTOCOL.md) selected option A before this rerun. The cutoff stays at 600 s. The first authoritative full snapshot supplies its own availability line and clock. An attributed post-cutoff capture or counter rise can block only the affected team. The other team requires its own complete objective collection. One full record cannot establish a negative after an intervening relevant rollback, reversal or counter conflict. A later favorable snapshot cannot replace a missed first witness.

| Frame | Version | YES | NO | UNKNOWN | Known / all team-maps |
|---|---|---:|---:|---:|---|
| Development | v1 | 54 | 0 | 94 | 54/148 (36.5%) |
| Development | v2 | 65 | 0 | 83 | 65/148 (43.9%) |
| Development | v3 | 65 | 47 | 36 | 112/148 (75.7%) |
| Portability | v1 | — | — | — | No matching v1 study |
| Portability | v2 | 31 | 1 | 48 | 32/80 (40.0%) |
| Portability | v3 | 31 | 28 | 21 | 59/80 (73.8%) |
| Combined | v2 | 96 | 1 | 131 | 97/228 (42.5%) |
| Combined | v3 | 96 | 75 | 57 | 171/228 (75.0%) |

The dev unknowns comprise 35 post-cutoff captures before the witness and one observation gap. Portability has 18 such captures, one gap and two team outcomes from an invalid session. There were zero raw dual-positive maps in either cohort. Twice scanning the early archives reproduced every private output row and aggregate. The gate requires at least 70% coverage and five outcomes of each known class in each cohort. The historical v2 counts fail it on both cohorts. Blind progression has a separate accuracy and uncertainty requirement. [V2 denominators and definitions](GRID_STAGE01_REMEDIATION.md)

## D−1 comparison

At the February 28, 2026 UTC cutoff the target has seven known outcomes in ten team-maps across four series (5 YES, 2 NO, 3 UNKNOWN). The strictly earlier matched reference has 20/27 across eleven series (15 YES, 5 NO, 7 UNKNOWN). Both fall short of the registered volume for a directional profile.

| Side / map | Target known / total (series) | Reference known / total (series) | Targets without a prior known reference |
|---|---|---|---:|
| Blue / 2 | 3/4 (4) | 7/10 (10) | 1 |
| Blue / 3 | 2/2 (2) | 4/6 (6) | 0 |
| Red / 1 | 2/4 (4) | 9/11 (11) | 1 |

The v2 run retained 358/2,000 bootstrap draws. V3 retained 463/2,000 (23.15%). The full-sample difference and its interval remain undefined. The censoring bounds narrowed from [−50.0, +62.6] to [−33.5, +42.6] percentage points. Direction remains NOT_ESTABLISHED. A coach has no supported basis here to change dragon priority or the active plan.

## Verification and evidence identity

The input was local main at `b85c03bf04367a58638a4179e13fbb9b8ca7961e` plus the 36 WF-081 paths. All 25 entries of its code manifest matched before editing (manifest SHA-256 `e087640d81b49a8dc58ea8a70870d324c1c32688bf1de9bd71dad37a2150f44e`). The local pre-edit copy at `.local/wf082/wf081-input/` preserves the full WF-081 delta. All nine v1 freeze entries, the v1 freeze and opening, and the six pinned v2 artifacts matched again after execution. The v1 checkout extractor retains the frozen implementation and a disabled command entry point. V2 orientation now lives in its draft module. The private v1 frozen source and both historical study directories were read only.

| V3 artifact | SHA-256 |
|---|---|
| Protocol | `2ccbd914252dabc03cc65fde78191b8ad7d0f0a41d4f139d89c18a734feb119b` |
| Registration | `b87ad24a48bd54bb3d9e24a312d44465c7e7b5e94aa68a60f4246b1c026d1322` |
| Exact inherited selection | `300da42a9e7118d86c98aaeef41d82c559c1b505e305d6b12afa7bf130375ebb` |
| Private early rows | `43c0f468cd5727ba6990122915470e2cdfd5e498b855d4e25da84d24fee6d400` |
| Early aggregates | `bb552bf404f4eff96ca5f8c9a171f37c3655f9f3bf3c17c562f17374ca2871b4` |
| Feasibility and bound implementation | `4e4c1b3596f8cdccd4e5c0f2112b254fb4d1c5d8dd5e64dce6c7161db255435d` |
| Private negative replay mark | `7fcfbfc4204feb3f7475fecea26b5a1e4ba269e08da0963c0e007dd93c0b4710` |
| 15-file v3 code/test delta manifest at `.local/wf082/stage01b-code-sha256.json` | `78b9e860c51ab3cb905fd05fa0c728a8b45fcd217bc79247fd101378bf73dabc` |

The actual `open dragon` and `generate-extractor` commands refused with INDEPENDENT_FRAME_REQUIRED. Both `open draft` and `open comparison` refused with EARLY_FEASIBILITY_FAILED. There are zero opening receipts in v2 and v3. Draft reuses the pinned draft aggregate with zero checked legal turns.

| HTTP mode | Earlier → evidence → rewind | Frame sequence SHA-256, identical after PostgreSQL/server restart |
|---|---|---|
| Historical positive | 574 s UNCONFIRMED → 577 s CONFIRMED → 574 s UNCONFIRMED | `fee6d036215b05498a58774c4715628bf1e6a8631c9d2d1d619701b1ea1e0dc4` |
| V3 first full zero | 600 s unknown → 840 s absence confirmed → 600 s unknown | `ccd497ec90e1bf45b3edffbbeca83678a2b708f6d559cd5e9db2c1237217e43a` |

The positive episode's capture occurs at 09:37. Its original rewind cursor is 09:34. Requiring unknown at 10:00 for that episode would erase an observed capture. The negative episode tests the literal 10:00 rewind. Both episodes returned absolute reload error 0.0, NO_RECOMMENDATION with MODEL_NOT_ADMITTED, and MODEL_CONTEXT_UNSUPPORTED for a changed context. A normal server startup reached its health endpoint and exited with none of scipy, sklearn, catboost or optuna imported.

The focused regression command passed all 137 tests. On an isolated copy of the candidate without the host-owned skills directory, `uv run python scripts/check_all.py` passed all seven gates, including 454 Python tests, 37 subtests and the client build. Pytest reported one Starlette/httpx deprecation warning. The working and staged whitespace checks also passed in the actual checkout. On the registered negative replay archive the blind observer stopped at the 600 s prefix, stopped at the first full witness in witness mode and reached EOF with amendments enabled. This check compared cursors and source fields only.

## Reproduction on the authorized Mac

Use the pinned local toolchain. The registration and feasibility commands are immutable/idempotent and require write access to the private v3 directory. The focused suite uses fictional records. Keep the host-owned root skills directory outside the verification copy.

```bash
source .local/activate-toolchain
study=../stl-hackathon-2026-grid-starter/kairon-stage01-v016/kr-grid-01-v3
python scripts/stage01b_register.py
python scripts/stage01_dragon_remediation.py --save
python scripts/stage01_confirmation.py freeze "$study/dragon-aggregates-v3.json" docs/audits/GRID_STAGE01_DRAFT_AGGREGATES.json
python scripts/check_stage01_integration.py prepare
python scripts/check_stage01_integration.py prepare-window
python -m pytest -q tests/adapters/test_stage01* tests/adapters/test_dragon* tests/adapters/test_grid_reconstruct.py
uv run python scripts/check_all.py
git diff --check
git diff --cached --check
```

Run each refused command separately. For HTTP run `scripts/dev.py --stage01 --port 8211 --data-dir /tmp/kairon-stage01b-pg` with the project Python, then `scripts/check_stage01_integration.py verify --port 8211`. Stop gracefully, restart with the same data directory and verify again. Repeat with `--stage01-window` and `verify-window`. Compare the three-cursor sequence from each pair of runs.

**Blind workflow after a separately registered fresh frame and owner authorization.** The private observer accepts `--through 600` and `--through witness --amendments`. It shows source validity, game-started state, game multiplicity, objective collections, event order, reversals, rollback origin and conflicting deliveries. Exact duplicates contribute once. Complete the analyst file manually and run `seal analyst PATH`. The custodian runs `generate-extractor`, then `seal extractor "$study/extractor-answers.json"`, then `compare`. Preparation and seals bind the opening and private files. Independently prepared identical labels are admissible. A renamed copy alone cannot pass the extractor seal.

**Next independent review.** Activate the installed Caveman skill explicitly and record its status. Compare the WF-081 input, protocol registration, immutable receipts and all 114 map denominators. Check the first-full rule, both cohort gates, observer parity, sealing refusals and both repeated HTTP sequences. Report discrepancies with severity, reproduction and a GO/NO_GO decision for fresh-frame acquisition. An owner decision follows review.
