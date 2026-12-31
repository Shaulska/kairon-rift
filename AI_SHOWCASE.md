# What changed after the AI reviews?

In Game 2, a coach wants to know whether to spend Jayce now. An assistant that cites an unavailable pick, counts the wrong maps or exposes the staff plan to players can make that decision worse. Three reviews changed how Kairon Rift handles those risks.

[Judge walkthrough](README.md#two-minute-judge-walkthrough) · [Methodology](docs/METHODOLOGY.md) · [Dated workflow log](AI_WORKFLOW_LOG.md)

## How we divided the work

The owner used **JetBrains Air in PyCharm** to direct Codex on reconstruction and verification. The [session record](docs/JETBRAINS_WORKFLOW.md) identifies the IDE build. The owner sets the decision, evidence and access boundaries. Codex traces the failure, changes the owning layer and runs regression checks. A fresh task starts from a revision and a brief. The owner decides what to merge or publish.

**Junie** provided independent milestone reviews. The workflow log records PR #3 [WF-028](AI_WORKFLOW_LOG.md#wf-028--independent-junie-review-of-the-local-pr-3-diff) and [WF-032](AI_WORKFLOW_LOG.md#wf-032--independent-junie-re-review-of-the-corrected-pr-3-diff), Stages 2–3 [WF-092](AI_WORKFLOW_LOG.md#wf-092--independent-junie-milestone-audit-of-stage-2-and-stage-3), Stages 4–7 [WF-098](AI_WORKFLOW_LOG.md#wf-098--independent-junie-milestone-audit-of-stages-47), Phase A (WF-103), Phase B (WF-109) and Stage 8 (WF-118). The private WF-202 prototype audit is summarized in [WF-203B](AI_WORKFLOW_LOG.md#wf-203b--cloud9-decision-evidence-and-viewer-access--2026-12-31). WF-200 was a Codex review. It has no independent-review credit.

## 24 December 2026 · WF-118 → WF-119

**Could a viewer export staff material?** Junie found that a legacy export path still accepted viewers. Restricting the visible controls left the server path exposed. The [access fix](https://github.com/Shaulska/kairon-rift/commit/14a495e9ecea37daf66ae770bca13e3fcdb2b97d) enforced the role check at export. [Regression tests](https://github.com/Shaulska/kairon-rift/commit/53613c88ee3a6b19497dd2a6e83e1735d2cc7955) exercise the forbidden response. The [WF-119 record](AI_WORKFLOW_LOG.md#wf-119--full-remediation-of-stage-8-independent-audit-wf-118-f1f8) covers all eight findings, including task revocation.

## 31 December 2026 · WF-200 → WF-201A/B

**Which picks were actually available?** A historical profile could change with archive load order, and a spent champion could enter advice. The role priors lacked a reliable point-in-time boundary. [WF-201A](https://github.com/Shaulska/kairon-rift/commit/057e6ac0378d54dc75a6111b17d466e5d3de5312) bound the samples to release and receipt times and checked suggestions against current availability. [WF-201B](https://github.com/Shaulska/kairon-rift/commit/2b0bc52be0ed2f3440106d4846919162f1373b2f) carried prior picks into staff-attested starts and tested reopening specific versions. See [the temporal tests and limits](AI_WORKFLOW_LOG.md#wf-201a--active-series-advice-and-point-in-time-evidence--2026-12-31) and [saved-series checks](AI_WORKFLOW_LOG.md#wf-201b--saved-series-mid-series-fearless-starts-and-evidence-checks--2026-12-31).

## 31 December 2026 · WF-202 → WF-203A/B

**What evidence can the coach trust?** Junie's live review recorded 24 rejected model responses and one provider failure in 25 requests. [WF-203A](https://github.com/Shaulska/kairon-rift/commit/e35d5f4f868266d573a56b0e398043df13428112) linked short answers to verified facts and preserved deterministic recovery. [Its tests used provider doubles](AI_WORKFLOW_LOG.md#wf-203a--cited-coaching-answers-objective-clocks-and-provider-resilience--2026-12-31). Live recovery still requires a separate check.

The same audit found an empty blind-pick denominator. A December batch receipt was being compared with each historical match date. WF-203B separates release-based reconstruction from permission to display a map. [Regression cases](tests/backend/test_wf203b_blind_pick_math_live_and_viewer_security.py) cover batch imports, future maps and ambiguous roles. The local rebuild classified 9,712 of 21,350 picks. See [WF-203B](AI_WORKFLOW_LOG.md#wf-203b--cloud9-decision-evidence-and-viewer-access--2026-12-31) for full checks and boundaries.

The tests establish software behavior. Token savings, time savings and match impact are `NOT_MEASURED`. The paired [H06 evaluation](docs/H06_EVALUATION_PROTOCOL.md) remains `human_coach_validation: NOT_RUN`.
