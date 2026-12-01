# Project State

**Updated:** 2026-12-01 · **Application:** 0.1.0 · **Documentation baseline:** v0.6 · **Purpose:** compact handoff; read with [AGENTS](../AGENTS.md).

## Current stage

The first connected synthetic coaching workflow is implemented. A React/TypeScript client and FastAPI backend use real PostgreSQL to preserve draft transitions, immutable contexts, plan versions, replay generations, coach responses, review, and the next map. This is a local single-user rehearsal with fictional data; it does not establish production readiness or model quality.

The first GRID source milestone now provides pinned external acquisition, bounded immutable staging and a structural audit. Full metadata inventory covers 745 LoL series and 1,741 game rows; three complete selected feeds contain 8,298 envelopes and 9,243 events. The actual application is not yet connected to these feeds. Read [GRID_ADAPTER](GRID_ADAPTER.md) and the [measured report](audits/GRID_LOL_AUDIT_2026_11_30.md) before source integration.

## Accepted direction

- One adaptive series workflow connects preparation, draft, map context, timing, coach decisions, review, and the next map.
- The coach activates plans; advice does not constitute execution.
- Preserve the broad product vision while implementing bounded, verified capabilities.
- English is the repository language. Keep the repository private until the owner authorizes its submission release.
- Use a modular backend and one web client. Preserve logical domain boundaries without requiring separate deployed services.
- Core types are executable Pydantic schemas. Generated JSON Schema and TypeScript must stay aligned. Read [ENGINEERING_DECISIONS](ENGINEERING_DECISIONS.md) for the accepted implementation choices.

## Repository access checkpoint

Private remote: [Shaulska/rift-oracle](https://github.com/Shaulska/rift-oracle). The first synthetic implementation is in [`main`](https://github.com/Shaulska/rift-oracle/tree/main) after the owner-authorized merge of [PR #1](https://github.com/Shaulska/rift-oracle/pull/1). WF-017–WF-019 preserve its implementation, publication and merge evidence.

The source tooling is now also in main through the owner-authorized merge of [PR #2](https://github.com/Shaulska/rift-oracle/pull/2), commit [dfe6681cc46de63606464157546cadd8af4d4a3c](https://github.com/Shaulska/rift-oracle/commit/dfe6681cc46de63606464157546cadd8af4d4a3c). Readback confirmed a closed merged PR, private visibility and exact preservation of the verified 132-file tree. WF-020–WF-023 in [AI_WORKFLOW_LOG](../AI_WORKFLOW_LOG.md) record source work, publication and the completed merge. Continued source reconstruction is authorized and begins from this checkpoint.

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
| GRID acquisition and staging | Implemented; size and dual-hash verification, bounded strict parsing, explicit incomplete reports and synthetic failure tests |
| Models and coach-benefit evaluation | NOT_RUN; win forecast explicitly unavailable |
| JetBrains IDE/Air/agent development evidence | WF-026 records local Codex work through Air in PyCharm 2026.3.0.2 on macOS arm64. Human review is pending. |
| Token or time savings | NOT_MEASURED |

## Coverage boundaries

The current API supports a fixed synthetic source, two maps, one branch per workspace, checkpoint replay, and a custom global prior-pick restriction. It does not support arbitrary source ingestion, late corrections, branch forks, asynchronous inference, official event rulesets, role feasibility, shared authentication, or authorized live feeds. [FIRST_SLICE_API](FIRST_SLICE_API.md) lists implemented endpoints and omissions.

## PR #3 acceptance checkpoint (WF-037)

The manifest-bound gate reconstructed all 8,298 envelopes from the three selected archives. The reducer preserved four independent segments and linked 67 reversals to observed purchases. The second segment of the restart case remained invalid. WF-030 records remediation of Junie’s ten findings, all 8,298 prefix comparisons and the paired scaling measurements. Junie’s WF-032 re-review closed F1–F10. The WF-034 candidate checks the first full-state ordinal independently, documents partial inventory object merging and counts duplicate deliveries against the physical envelope budget. The owner accepted this candidate and authorized private publication and merge in WF-037. The additional Junie check is NOT_RUN under WF-036. Application integration, historical TEAM disclosure and training admission remain open. [Reconstruction evidence](GRID_RECONSTRUCTION.md)

## Next bounded task

**E10/E05.** Verify the authorized PR #3 merge, then select one retrospective scenario. Verify participant identity, inventory updates and deletion evidence, draft transitions and outcome disclosure at the intended coaching cutoff before proposing a source-backed application adapter.

**E04 dependency:** verify the selected tournament/date ruleset and patch-specific legal champion universe. The 155 characters observed in source metadata do not define every legal champion. Remaining E04–E09 cases stay visible in [DEVELOPMENT_BACKLOG](DEVELOPMENT_BACKLOG.md). Training remains gated by point-in-time feature and research admission.

## Unresolved external inputs

- Owner entitlement status remains unverified. WF-026 records the observed local IDE and OS.
- Historical receipt/availability and TEAM visibility are unverified; virtual retrospective replay needs its own explicit policy.
- The Cloud9 five-map feed is a structural candidate, not an admitted final demonstration; rules, identity, outcomes and reconstruction still need scenario-specific checks.
- Official event ruleset verification for any claim of tournament-specific legality.
- Team capacity, compute budget, and calendar estimates.

Update this page when these facts change. Preserve detailed history in [AI_WORKFLOW_LOG](../AI_WORKFLOW_LOG.md); do not turn this page into a second journal.
