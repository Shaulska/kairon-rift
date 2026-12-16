# Kairon Rift — Visual Quality Assurance v1.1

**Active baseline:** Visual System v1.1 (`Zero-Black Sapphire` Dark + `Cold Glacial Ice` Light, `Z0–Z3` depth surfaces, `Kairon Rift Heading` + `Plus Jakarta Sans` + `IBM Plex Mono`, 46 custom SVG/React icons, pure-vector `kairon-rift-mark.svg`, squircle `12px` champion slots, and tactile stopwatch dial). **Historical lineage:** Tactical Clarity v0.4 and Visual First v0.1 (WF-045) remain archived design provenance references. This is a review procedure, not a product specification or proof of application quality; verify against the active v1.1 tokens (`frontend/src/design/v1.1/`).

**Naming amendment (WF-046):** Kairon Rift is the current working product name. Earlier design archives retain their historical Rift Oracle names, hashes, and tokens. Use the pure-vector `currentColor` mark beside live `KAIRON RIFT` text in `Kairon Rift Heading`; legacy outlined wordmarks are not active lockups. See [brand transition](BRAND_TRANSITION.md). This amendment does not change the review rubric or certify the name.

## 1. Review the real task, not the decoration

Use the applicable design tokens, component contracts, product/API requirements and acceptance cases. Identify the screen, user, supported viewport, task, mode, perspective, cutoff, ruleset and data fixture. In a draft, the coach should see the next turn, pick/ban rails, candidate availability/reason and confirmation; retain game context, readable labels and evidence. Never replace official portraits or meaningful dense data with generic SaaS tiles to satisfy a heuristic. Preserve coach authority, server validation, branch isolation, source rights, temporal integrity, and distinction between observations, proposals, unknowns and verified outcomes.

Review the running screen first where available; walk the task as a new coach, a returning coach under time pressure, a keyboard-only user and a user relying on enlarged text or assistive technology. Check that the screen remains recognizably a LoL coaching instrument with its logo covered, and that every surface, marker, color, icon and metric serves a task. Prefer purposeful information density and existing shared primitives to decorative containers. Do not redesign a healthy screen to make it look different.

## 2. Evidence-based review rubric

Score each dimension 0–4 only when there is evidence: 0 = blocked/incorrect, 1 = serious friction, 2 = partial, 3 = usable with specific residual gaps, 4 = demonstrated acceptance. Use NOT_VERIFIED rather than an invented score if the check cannot be run. Record the reason, test/screenshot or file:line, scope and remaining limitation for each score. Total /32 only if all eight are assessed with comparable evidence; distinguish subjective assessments from measured task timings. A critical finding blocks readiness regardless of the total.

| Dimension | What earns 4 for this scope |
|---|---|
| Task path | Core task and primary action are apparent; no interruption, buried action or unnecessary step; task completed in a real walkthrough. |
| Truth and authority | Labels and data are accurate; synthetic/unknown/partial/stale states are explicit; no invented metrics or misleading confirmation; coach control and authoritative validation preserved. |
| Platform fit | Native semantic controls, focus and browser navigation behave as specified; responsive and touch layout works at supported sizes. |
| States and input | Loading, empty, error/retry, offline/fallback, disabled reason, pending, stale/revision conflict and recovery exercised as applicable. |
| Accessibility | Relevant contrast pairs measured; keyboard/focus, names, logical order, zoom/reflow, touch targets and reduced motion verified; report actual assistive-technology coverage separately. |
| Product specificity and recognition | Logo-covered screen reads as LoL coaching; game state, side and current step recognizable without a paragraph; no decorative or duplicate signals. |
| Design-system fidelity | Token/component use, typography, spacing, logo, theme and approved exceptions verified against the active versions. |
| Evidence access | Constraints are visible before action; provenance, patch, ruleset, sample/coverage, cutoff, perspective and uncertainty are accessible when applicable; details never conceal blockers. |

Performance is separate: NOT_PROFILED until real workload timings are collected. Use the Visual First v0.1 proposed 5-second turn and 10-second blocked-reason tasks as usability targets, not measured results. Record real task time, errors, hesitations and cohort only when a user test occurred. Never infer WCAG conformance, usability, readiness or model quality from the score or the static scan.

## 3. Verification and findings

- Snapshot the same commit, scenario, data, state, viewport and theme before and after. Use fictional or permitted sanitized data in screenshots and evidence; never sync restricted GRID records. Check 1440x900 reference, 1280, 1024, 768 and 360 px reading mode; check larger desktop where relevant, 200% zoom and reduced motion. Preserve supported horizontal data-table scrolling with an explicit cue; don't hide actions. Verify actual light/default and dark companion, keyboard order, touch and image-failure fallback. Use existing browser checks (`scripts/check_browser.mjs`) and targeted Playwright regressions; no new browser framework required. Record unexecuted checks as NOT_RUN.
- A critical finding includes an unreachable/unlabeled primary control, hidden decision restriction, false success, misleading data or recommendation, inaccessible focus/meaning, blocked core task, unsafe destructive action or broken coach authority. Rank findings by correctness, security/data integrity, accessibility/task impact, then polish. Give concrete reproduction, file:line or screenshot, consequence and smallest sound fix. Preserve all material findings; group duplicates by root cause. Keep the existing project severity conventions and milestone audit allocation.
- Fix at the source: shared token/component first, then screen, then verify the affected paths. Major brand/navigation/task-flow changes require owner review. Keep approved colors, type families, meaningful team/status labels, champion grid, evidence panels and analytical density where justified. Do not globally suppress accessibility or truthfulness findings. Record narrow rule exceptions with reason, scope, owner/decision and revisit trigger in the existing evidence/backlog, not a parallel brand chart.

## 4. Advisory static detector pilot

Upstream: [unslop-anything v3.4.0](https://github.com/erkamyaman/unslop-anything/tree/53e59eb98dae077d73ee8247857a7fc1f7f7e95a), MIT. The project-specific rubric adapts its task-first review, code hints, evidence, specificity and before/after method. `scripts/check_visual_qa.py` prepares only the pinned public detector, its CommonJS metadata and MIT license in ignored `.local/tools/`; verify SHA-256 and size before execution. No global skill, installer, hooks, package dependency, research pipeline, CI gate, style replacement or automatic edit. Review downloaded code before first use. Network-free scanning is a required execution boundary, not a guarantee provided by the prepared wrapper. As identified in WF-047, verify restricted filesystem access, a sanitized environment, blocked network access during the scan, a bounded runtime, and no access to restricted GRID data. If that boundary cannot be enforced, record NOT_RUN and use the manual rubric. The wrapper is not in the WF-048 candidate. These commands are conditional on safe local reconciliation and owner-authorized preparation:

```bash
python3 scripts/check_visual_qa.py --prepare
python3 scripts/check_visual_qa.py > .local/visual-qa-baseline.json
```

The second command runs the detector on `frontend/src` and `frontend/index.html` with `--platform web --json`. Exit 0 = no findings reported; 2 = findings (advisory, not a failed product build); 1 = error/incomplete. Preserve stderr, actual exit, scanned/skipped/unreadable file inventory and any existing ignore configuration. Triage every hit against its real code and rendered state; separately count confirmed defects, benign findings, and documented exceptions. A static hint is not a verified UX defect. A clean scan is not accessibility, behavioral, security, or model certification. Do not use `--fail-on critical` as a readiness gate: this version has no critical detector rules. No baseline scan is claimed in WF-045 or WF-048. Check skipped/unreadable inputs and actual coverage; a partial scan is not a clean full review.

At the first completed Draft Workspace milestone, capture comparable baseline and after evidence, resolve real findings, rerun scan and relevant existing checks, and attach sanitized results to the existing major-milestone audit. If the static rules are noisy or low-value, keep the manual rubric without making the tool mandatory. Only consider an advisory or blocking CI integration later with a separately approved, justified policy. Continue mandatory `AI_WORKFLOW_LOG.md` entries: actual commands/results, revision, confirmed vs rejected findings, checks not run, limitations and measured or NOT_MEASURED effects. Explicitly request Caveman for independent audit; do not start an additional Junie session for routine polish.
