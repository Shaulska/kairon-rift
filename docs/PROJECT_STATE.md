# Project State

**Owner naming decision (2026-12-01):** Kairon Rift (formerly Rift Oracle). See [BRAND_TRANSITION](BRAND_TRANSITION.md). No implementation status or branch authority changes.

**Updated:** 2026-12-05 · **Application:** 0.1.0 · **Documentation baseline:** v0.7 · **Purpose:** compact handoff; read with [AGENTS](../AGENTS.md).

## Current stage

Private PR #9 merged at `6337b1f8a688a3b33d5f7b57994bb6c771521b04` after all ten PR #8 audit items passed their remediation checks. At WF-072 the owner selected the full 745-series GRID corpus and the first integrated local AutoML run on the Mac as the next development stage. WF-076 completes the owner-authorized environment preparation and corpus preflight. All 745 pinned archives were verified and read to EOF. The structural screen retained 722 series with valid ended sessions and one with a valid session and an excluded restart fragment. It excluded 22 series. The locked research stack passed a fictional fit/save/reload exercise. WF-077 completed the registered M01 comparison on 297 late maps from 107 series. M02 abstained on missing legal pools. Censoring prevented a directional early-dragon finding. WF-078 verified Elo parity after reload and the 09:34/09:37 observer cutoffs after server restart. Local Stage 1 technical acceptance passed. Model serving remains gated. [Stage 1 acceptance](audits/GRID_STAGE01_ACCEPTANCE.md) · [Stage 1 research results](audits/GRID_STAGE01_RESEARCH.md) [Delivery roadmap](IMPLEMENTATION_ROADMAP.md) · [WF-076](../AI_WORKFLOW_LOG.md#wf-076--stage-1-mac-environment-and-full-lol-corpus-preflight) · [PR #9](https://github.com/Shaulska/kairon-rift/pull/9)

In WF-083 the owner approved updating the Stage 1 methodology and aligning downstream Stages 2–8 in [roadmap v0.17](IMPLEMENTATION_ROADMAP.md#stage-1-methodology-expansion-and-downstream-stage-adjustments-v017) and [ADR-012](ENGINEERING_DECISIONS.md#adr-012), while keeping every stage's product goal and function unchanged. The four planned foundation primitives cover GRID hygiene (`P0`), point-in-time GRID-only role inference with `5!` flex resolution (`P1`), 2-second spatial and `nonPlayerCharacters` extraction tagged `OBSERVER_SPATIAL_PROXY` (`P2`), and `KR-GRID-02` evaluation with prequential M01/M04 (`B0 → B1 → B2`) and two-tier `pool_basis` for M02 (`P3`). Implementation of `P0–P3`, fresh-frame acquisition, model admission and `H06` remain open. (WF-080–WF-082 remain reserved for the separate local Stage 1 independent audit and Stage 1A/1B remediation track.)

The first connected synthetic coaching workflow is implemented. A React/TypeScript client and FastAPI backend use real PostgreSQL to preserve draft transitions, immutable contexts, plan versions, replay generations, coach responses, review, and the next map. This is a local single-user rehearsal with fictional data; it does not establish production readiness or model quality.

The first GRID source milestone now provides pinned external acquisition, bounded immutable staging and a structural audit. Full metadata inventory covers 745 LoL series and 1,741 game rows; three complete selected feeds contain 8,298 envelopes and 9,243 events. The local coaching branch connects one two-map observer scenario to the application. Coaches can compare drafts, seek to in-game evidence and reveal a reviewed winner at an admitted completion cutoff. [Scenario and coverage](SOURCE_BACKED_COACHING.md)

## Accepted direction

On 5 December the owner accepted browser delivery for Windows, macOS and Linux, private team hosting where appropriate, and a shared server for state and inference. The Mac remains the first corpus and AutoML research host. Live Core tracks the coach's active plan through replay and permitted scrims, then carries time-addressable evidence into between-map review. The first full-corpus run also supplies cutoff, visibility and source-reference coverage for this monitor. Cross-browser shared access, a real scrim feed, `KR-GRID-02` modeling and professional coach outcomes still require execution. [Engineering decision](ENGINEERING_DECISIONS.md#adr-011) · [Telemetry and methodology](ENGINEERING_DECISIONS.md#adr-012) · [Monitor](LIVE_CORE.md#coach-monitor-in-replay-and-training)

- One adaptive series workflow connects preparation, draft, map context, timing, coach decisions, review, and the next map.
- The coach activates plans; advice does not constitute execution.
- Preserve the broad product vision while implementing bounded, verified capabilities.
- English is the repository language. Keep the repository private until the owner authorizes its submission release.
- Use a modular backend and one web client. Preserve logical domain boundaries without requiring separate deployed services.
- Core types are executable Pydantic schemas. Generated JSON Schema and TypeScript must stay aligned. Read [ENGINEERING_DECISIONS](ENGINEERING_DECISIONS.md) for the accepted implementation choices.

## Repository access checkpoint

WF-079 records owner authorization and the prepublication checks for Stage 1. The private workflow receipt binds the published merge to the verified source tree. [WF-079](../AI_WORKFLOW_LOG.md#wf-079--stage-1-private-publication-checkpoint)

Private remote: [Shaulska/kairon-rift](https://github.com/Shaulska/kairon-rift). The first synthetic implementation is in [`main`](https://github.com/Shaulska/kairon-rift/tree/main) after the owner-authorized merge of [PR #1](https://github.com/Shaulska/kairon-rift/pull/1). WF-017–WF-019 preserve its implementation, publication and merge evidence.

The source tooling is now also in main through the owner-authorized merge of [PR #2](https://github.com/Shaulska/kairon-rift/pull/2), commit [dfe6681cc46de63606464157546cadd8af4d4a3c](https://github.com/Shaulska/kairon-rift/commit/dfe6681cc46de63606464157546cadd8af4d4a3c). Readback confirmed a closed merged PR, private visibility and exact preservation of the verified 132-file tree. WF-020–WF-023 in [AI_WORKFLOW_LOG](../AI_WORKFLOW_LOG.md) record source work, publication and the completed merge. WF-038 verified the private PR #3 merge at `b38e56faf18d193a0f2696c3493c4bf90180dcad`. The local coaching candidate starts from that commit. PR #4 belongs to an earlier recovery branch. [Merged PR #3](https://github.com/Shaulska/kairon-rift/pull/3)

## Implementation evidence

| Area | Current status |
|---|---|
| E01 shared contracts | Implemented; valid/invalid fixtures, recursive validation, deterministic JSON Schema and TypeScript generation |
| E02 local runtime | Implemented; pinned dependencies, loopback actor, PostgreSQL transactions, restart persistence, start/check commands |
| E03 two-map fixture | Implemented; source checksum, explicit custom ruleset, fictional participants, separate event and availability times |
| E04–E09 connected loop | Implemented for the bounded first slice; full acceptance catalogs remain partly open |
| Contract and backend checks | Executed against real PostgreSQL; exact results in [FIRST_SLICE_VERIFICATION](FIRST_SLICE_VERIFICATION.md) |
| Client and browser behavior | Implemented; exact build and scenario results in the verification report |
| E10 real GRID snapshot and field audit | Bounded milestone complete: pinned 13-file sample, full LoL metadata inventory, three complete feed profiles; gameplay admission remains open |
| GRID acquisition and staging | Full LoL corpus verified locally; 745 archives, 370,955,023 compressed bytes, 1,614,668 envelopes and 1,741 catalog map rows. All 745 checkpoints reused after digest verification on repeat. |
| Models and coach-benefit evaluation | WF-077 ran the local retrospective M01 comparison. Model promotion and H06 coach-benefit evaluation remain pending. |
| JetBrains IDE/Air/agent development evidence | WF-026 records local Codex work through Air in PyCharm 2026.3.0.2 on macOS arm64. Human review is pending. |
| Token or time savings | NOT_MEASURED |

## Coverage boundaries

The synthetic workspace supports the original two-map fixture and BO3/BO5 rehearsals. Each workspace has a single confirmed history and two inspectable hypothetical draft paths. Prior confirmed picks leave both teams’ pools. Role feasibility, persistent branch forks, official event rules, late corrections and arbitrary source ingestion remain open. [FIRST_SLICE_API](FIRST_SLICE_API.md) lists implemented endpoints and omissions.

## PR #3 acceptance checkpoint (WF-037)

The manifest-bound gate reconstructed all 8,298 envelopes from the three selected archives. The reducer preserved four independent segments and linked 67 reversals to observed purchases. The second segment of the restart case remained invalid. WF-030 records remediation of Junie’s ten findings, all 8,298 prefix comparisons and the paired scaling measurements. Junie’s WF-032 re-review closed F1–F10. The WF-034 candidate checks the first full-state ordinal independently, documents partial inventory object merging and counts duplicate deliveries against the physical envelope budget. The owner accepted this candidate and authorized private publication and merge in WF-037. The additional Junie check is NOT_RUN under WF-036. WF-038 verified the published candidate tree on main. A separate local observer workflow now covers the admitted scenario. Historical TEAM disclosure and training admission remain open. [Reconstruction evidence](GRID_RECONSTRUCTION.md)

## Milestone correction and next task

The owner accepted the working interface on 2026-12-02 and deferred cosmetic polish to the final stage. Junie's independent audit of the 82-path WF-052 candidate returned `CHANGES_REQUIRED`. WF-053 corrected both Medium findings on `feat/source-backed-coaching`. An outdated coach decision now returns 409 and preserves the ledger. Observer and catalog metadata errors now carry the same no-store policy as their successful responses.

The owner accepted WF-053 for private publication. PR #6 opened at `dd777b611742955a873852ea649039fa762aeb96`. At WF-055 intake the Mac checkout still had HEAD `b38e56faf18d193a0f2696c3493c4bf90180dcad` and 85 working-copy changes. Its complete tree matched the PR tree `eaa118b465ad7cb5d56168b1f8face915c46becb`. The project gate, both browser modes and all eight historical prefixes passed on this baseline. [Workflow journal](../AI_WORKFLOW_LOG.md)

The WF-054 delayed observer passed the Mac project gate, fictional recovery checks, both browser modes and eight historical cutoffs. An initial authenticated Loopfeed run rejected the response. A subsequent five-sample preflight passed, then the real application reported three confirmed receipts with a stable projection at revision 1. Both duplicates refreshed the local receipt. The original invalid response remains unexplained. The owner deferred the T1–G2 check. [Observer runtime](LIVE_CORE.md#141-local-grid-series-state-observer)

WF-061 implements the WF-056 timed archive replay. The normal local application runs the fictional observer offline. Source-enabled startup adds the admitted historical archive. Both use a physical file cursor and show the evidence cutoff beside the source game clock. WF-062 connects that baseline to coach-authored preparations in the separate synthetic series workspace. [Replay operation](SOURCE_BACKED_COACHING.md#timed-local-playback) · [Delivery roadmap](IMPLEMENTATION_ROADMAP.md)

WF-057 adds four delivery gates: measured coaching usefulness for series plan, map plan, action window and review, scheduled intake of authorized GRID data and official Riot patch changes, versioned mathematical-core evaluation and rollback, and an unattended run plus a tested operator guide. These gates are planned. WF-061 records subsequent replay implementation. [Evaluation and operational roadmap](IMPLEMENTATION_ROADMAP.md)

WF-058 clarifies the coaching value criterion. For the series plan, map plan, action window and review, evaluate how accurate, relevant and actionable evidence helps the coach confirm or change a consequential choice. The H06 comparison and contest evidence now use decision quality, with timing retained for window feasibility and runtime verification. The evaluation is pending. [Research protocol](RESEARCH_PROTOCOL.md)

WF-059 connects the decision standard to PA24–PA27, AG19, DM09, E13 and H06. The documentation was reconciled in WF-060. The product acceptance cases remain unexecuted and coach decision effectiveness remains unmeasured. [Workflow journal](../AI_WORKFLOW_LOG.md)

**E04 dependency:** verify the selected tournament/date ruleset and patch-specific legal champion universe. The 155 characters observed in source metadata do not define every legal champion. Remaining E04–E09 cases stay visible in [DEVELOPMENT_BACKLOG](DEVELOPMENT_BACKLOG.md). Training remains gated by point-in-time feature and research admission.

### Meta and Patches status

The Riot Data Dragon champion catalog and cached portraits are verified. WF-062 extends the synthetic workspace to best-of-three and best-of-five with custom prior-pick carryover. WF-061 verified timed replay. P11 specifies planned patch comparisons, draft order and blind/flex evidence, and later-map Fearless cohorts. WF-062 covers two legal alternatives, one fictional patch dependency and a conditional later-map cohort. Professional source admission, scheduled patch processing, SoloQ and positional replay expansion are planned. Official rules and patch applicability and coach effectiveness remain subject to their existing verification. [P11](PRODUCT_SPECIFICATION.md#p11-meta-and-patches) · [Roadmap](IMPLEMENTATION_ROADMAP.md)

### Coach-authored BO3 and BO5 rehearsal · WF-062

The coach can enter a plan, inspect two legal drafts and compare their conditional pools. The example includes an opponent opening ban in two of three eligible fictional games and a pick whose preparation time shifts from 09:00 to 09:30. Confirming a disclosed result commits the score and Fearless history together. Between maps the prior series intent remains active until the coach activates the next locked draft’s revision. The UI and PostgreSQL tests cover the v0.11 stage 3 and 4 cases. [API and rehearsal](FIRST_SLICE_API.md#coach-authored-series-planning) · [Executed checks and limits](../AI_WORKFLOW_LOG.md#wf-062--coach-authored-series-planning-in-bo3-and-bo5)

The owner accepted the local v0.11 stage 3 and 4 rehearsal on 2026-12-03 after WF-063 verified that the scouting view shows the eligible games, numerator, denominator and cutoff. [Owner decision · WF-064](../AI_WORKFLOW_LOG.md#wf-064--owner-acceptance-of-the-local-series-rehearsal)

The owner subsequently authorized commit, push and merge into private `main`. Commit `3e5aa5f6fe33a1ebb2e01b78c505ddd1e86f0322` publishes the accepted application and evidence through WF-064. All seven project gates, both Chromium modes and eight historical prefix comparisons passed on this version. [Publication checkpoint · WF-065](../AI_WORKFLOW_LOG.md#wf-065--private-publication-of-the-accepted-series-rehearsal) · [PR #6 and merge record](https://github.com/Shaulska/kairon-rift/pull/6)

### First Selection and patch evidence · WF-067–WF-068

WF-067 ties the fictional C07 assessment and window to the same validated timing. WF-068 implements synthetic First Selection with stable team identity, independent map side and draft priority, and a pending state when priority is unknown. FR22–FR24 and the synthetic PA35 cases exercise the real draft commands and the color-swapped cohort calculation. [Rehearsal](FIRST_SLICE_API.md#first-selection-rehearsal)

The preparation catalog shows one verified public mechanic. Syndra's rank-one E base cooldown changed from 15 to 17 seconds across Data Dragon builds 16.22.1 and 16.23.1. The lookup retains the notes revision, evidence cutoff and unknown tournament assignment. [Reviewed patch crosswalk](PATCH_CROSSWALK.md)

The pinned professional segment contains 29 valid completed maps across two metadata patch labels. Only two maps on one patch have admitted draft order, and the selected feeds supply no admitted role at pick time. Estimating a future professional Blind Pick % requires ordered drafts and contemporaneous role evidence on both patches. The full-corpus stage will measure how far draft-order and role coverage extend. Professional role-based metrics require their own admission. H06 and independent milestone review remain open. The owner resumed documentation synchronization on 5 December under WF-074. The earlier engineering-file receipt retains its own outstanding items. [Cohort coverage and reproduction](DRAFT_COHORT_COMPARISON.md)

The owner authorized private publication and merge. Commit `2ae9202b080e1927af6fc56a102f8b44b6745fcd` contains the 45-path implementation and verification checkpoint. GitHub retains the integration record in [PR #8](https://github.com/Shaulska/kairon-rift/pull/8).

### PR #8 audit corrections · WF-069

The WF-069 implementation closes audit items 01–10. A coach can start the synthetic river preparation through 09:50.000, retain a decision as the replay advances, and inspect the disclosed winner and score before confirming Fearless history. Draft comparison supports a return to manual bans, an explicit reserve for the next proposal and a read-only map review from the following draft. Workspace creation can recover after losing the committed response.

The full project gate and Chromium in default and local archive modes passed. At WF-069 the local demonstration was ready for owner walkthrough. The owner authorized private publication and merge. The published implementation is `744d9d31b8982070f701dcfaf24b57ad87a682d8`. [PR #9](https://github.com/Shaulska/kairon-rift/pull/9) carries the integration record. [Per-finding results, commands and screenshot locations](../AI_WORKFLOW_LOG.md#wf-069--pr-8-audit-corrections-and-demonstration-recheck)

## Unresolved external inputs

- Owner entitlement status remains unverified. WF-026 records the observed local IDE and OS.
- Historical receipt/availability and TEAM visibility are unverified; the local observer uses VIRTUAL_FILE_ORDER.
- The first two maps of the Cloud9 candidate passed the bounded descriptive gate. Final demonstration rights, tournament legality and coach benefit require separate evidence.
- Official event ruleset verification for any claim of tournament-specific legality.
- Team capacity, compute budget, and calendar estimates.

Update this page when these facts change. Preserve detailed history in [AI_WORKFLOW_LOG](../AI_WORKFLOW_LOG.md); do not turn this page into a second journal.
