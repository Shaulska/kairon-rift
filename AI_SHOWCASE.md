# Kairon Rift — AI-Powered Development Workflow Story

**Cloud9 x JetBrains: Sky's The Limit Hackathon 2026 · Criterion 1 & Best AI-Powered Workflow Story**

In Game 2 of a Fearless BO5, a coach needs to know whether to spend Jayce now or save him for Game 3. An assistant that recommends an already-spent champion, computes an empty denominator, or exposes a staff plan to a read-only viewer makes the decision worse. Building Kairon Rift inside **JetBrains PyCharm** with **JetBrains Air** and **Junie** turned AI-assisted engineering into a repeatable **audit → root-cause fix → regression gate** discipline.

[Judge Walkthrough](README.md#two-minute-judge-walkthrough) · [Complete User Guide](docs/USER_GUIDE.md) · [Methodology](docs/METHODOLOGY.md) · [Dated Workflow Log](AI_WORKFLOW_LOG.md)

---

## 1. How We Structured the JetBrains + AI Workflow

Rather than running one unconstrained coding chat, we enforced strict role separation anchored by repository specifications (`AGENTS.md`, `docs/API_CONTRACTS.md`, `docs/PROJECT_STATE.md`):

```text
Owner (Architecture, Scope & Approval Gates)
   │
   ├─► PyCharm + JetBrains Air (Primary Implementation & Verification)
   │     Scoped task briefs -> shared Pydantic/TS contract updates ->
   │     backend + frontend changes -> PostgreSQL, Playwright & doc gates
   │
   └─► Junie (Independent Milestone & Live-Prototype Audits)
         Read-only adversarial audits of security, math, live LLM & UX ->
         written findings -> separate remediation waves + regression tests
```

### Concrete JetBrains Artifacts in This Repository

| Tool / Artifact | Role in Kairon Rift | Verifiable Location |
|---|---|---|
| **PyCharm** | Primary IDE workspace (`2026.3.0.2`, build `263.7307.351`, macOS arm64; Pro entitlement recorded honestly as unverified) | [docs/JETBRAINS_WORKFLOW.md](docs/JETBRAINS_WORKFLOW.md) |
| **Shared Run Configurations** | Non-personal IDE launchers for local server startup and full contract/test/doc checks | [.idea/runConfigurations/Kairon_Rift_Dev.xml](.idea/runConfigurations/Kairon_Rift_Dev.xml), [.idea/runConfigurations/Kairon_Rift_Checks.xml](.idea/runConfigurations/Kairon_Rift_Checks.xml) |
| **JetBrains Air** | In-IDE agent orchestration for scoped implementation waves, diff inspection, and regression verification | [AI_WORKFLOW_LOG.md](AI_WORKFLOW_LOG.md) (`WF-026` onward) |
| **Junie** | Eight independent milestone and live-prototype reviews (`WF-028`, `WF-032`, `WF-092`, `WF-098`, `WF-103`, `WF-109`, `WF-118`, `WF-202`) plus co-authored fixes in Git history | `git log --grep='Junie'` and [AI_WORKFLOW_LOG.md](AI_WORKFLOW_LOG.md) |

---

## 2. Three Concrete Audit-to-Fix Case Studies

Each case below started with a real defect surfaced during an independent audit, moved to a root-cause fix at the owning layer, and closed with permanent automated regression coverage.

### Case 1 (24 December 2026 · `WF-118 → WF-119`) — Could a `VIEWER` export staff-only material?
- **Audit finding (Junie `WF-118`):** Hiding staff export buttons in the client left a legacy server export route accepting read-only `VIEWER` sessions, creating a tenant-role isolation gap.
- **Root-cause fix (`WF-119`):** Enforced explicit role and export-grant checks directly on the server export path in [backend/rift_oracle/app.py](backend/rift_oracle/app.py) and [backend/rift_oracle/hosted.py](backend/rift_oracle/hosted.py), alongside task revocation cleanup across all eight audit findings.
- **Regression proof:** [tests/backend/test_wf170_hosted_security.py](tests/backend/test_wf170_hosted_security.py), [tests/backend/test_wf203b_blind_pick_math_live_and_viewer_security.py](tests/backend/test_wf203b_blind_pick_math_live_and_viewer_security.py), and [AI_WORKFLOW_LOG.md (`WF-119`)](AI_WORKFLOW_LOG.md#wf-119--full-remediation-of-stage-8-independent-audit-wf-118-f1f8).

### Case 2 (31 December 2026 · `WF-200 → WF-201A / WF-201B`) — Could spent champions or future matches leak into draft advice?
- **Audit finding (`WF-200`):** A structured Codex audit (not credited as an independent Junie review) caught two severe coaching risks: historical role priors could vary with archive load order without a strict point-in-time cutoff, and an already-spent Fearless champion could still appear in an AI recommendation.
- **Root-cause fix (`WF-201A` & `WF-201B`):** Bound historical role priors strictly to release and receipt timestamps in [backend/rift_oracle/scouting.py](backend/rift_oracle/scouting.py) and [backend/rift_oracle/kb_service.py](backend/rift_oracle/kb_service.py), filtered agent suggestions against active Fearless availability in [backend/rift_oracle/copilot_service.py](backend/rift_oracle/copilot_service.py), and added staff-attested mid-series starts with optimistic revision reopening.
- **Regression proof:** [tests/backend/test_wf201a_agent_safety_and_temporal_math.py](tests/backend/test_wf201a_agent_safety_and_temporal_math.py), [tests/backend/test_wf201b_multiteam_lab_and_math_hardening.py](tests/backend/test_wf201b_multiteam_lab_and_math_hardening.py), and [AI_WORKFLOW_LOG.md (`WF-201A` / `WF-201B`)](AI_WORKFLOW_LOG.md#wf-201a--active-series-advice-and-point-in-time-evidence--2026-12-31).

### Case 3 (31 December 2026 · `WF-202 → WF-203A / WF-203B`) — Why did live Gemini answers fail verification and why was Blind Pick % empty?
- **Audit finding (Junie `WF-202`):** A full Cloud9 Head Coach live audit recorded `24` verifier-rejected Gemini responses and `1` provider failure out of `25` coaching queries because brittle surface regex matching rejected accurate rephrasings. The same audit caught an empty `Blind Pick %` denominator across all five tested teams because a December batch receipt timestamp was compared against each historical match date, plus outdated 2025 objective timers (`6:00` Grubs / `14:00` Herald).
- **Root-cause fix (`WF-203A` & `WF-203B`):**
  - Replaced fragile prose regexes with **fact-cited structured segments** (`facts[]` + `segments[{text, fact_ids}]`), surgical segment filtering, question-relevant deterministic fallback, atomic Demo AI quota refunds, and Cloudflare-safe HTTP `424` error envelopes in [backend/rift_oracle/copilot_service.py](backend/rift_oracle/copilot_service.py).
  - Anchored all objective clocks to the single Season 2026 ruleset (`02:55` Scuttle, `05:00` Drake, `08:00` Voidgrubs, `15:00` Herald, `20:00` Baron) in [backend/rift_oracle/tactical_ruleset.py](backend/rift_oracle/tactical_ruleset.py).
  - Separated release-based role reconstruction from `AS_KNOWN_THEN` display eligibility in Store v2.1 ([backend/rift_oracle/scouting.py](backend/rift_oracle/scouting.py)), restoring **9,712 classified picks (`48.97%` Blind Pick % overall; FlyQuest `85/148 = 57.4%`)**.
- **Regression proof:** [tests/backend/test_wf203a_agent_grounding_and_resilience.py](tests/backend/test_wf203a_agent_grounding_and_resilience.py), [tests/backend/test_wf203b_blind_pick_math_live_and_viewer_security.py](tests/backend/test_wf203b_blind_pick_math_live_and_viewer_security.py), and [AI_WORKFLOW_LOG.md (`WF-203A` / `WF-203B`)](AI_WORKFLOW_LOG.md#wf-203b--cloud9-decision-evidence-and-viewer-access--2026-12-31).

---

## 3. Governance & Honesty Boundaries

- **What automated tests establish:** contract integrity (`10` generated JSON schemas + TypeScript consumers), `875+` backend PostgreSQL and domain unit tests, Playwright end-to-end suites, zero `PLAYER_SAFE` leaks across 7 export formats + A4 PDF, and zero external requests on public pages.
- **What remains explicitly unmeasured:** developer time savings, token savings, and causal match win-rate lift are **`NOT_MEASURED`**. Live provider recovery for `WF-203A` was verified with deterministic provider doubles during CI and requires separate live-key checks. The paired [H06 coach evaluation](docs/H06_EVALUATION_PROTOCOL.md) remains **`human_coach_validation: NOT_RUN`**.
