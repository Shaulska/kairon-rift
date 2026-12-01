# Initial Development Backlog

**Baseline:** v0.6 · 2026-11-30 · **Status:** first synthetic slice and bounded source audit implemented; remaining scope tracked below.

The owner approved the readiness recommendations. This backlog translates them into bounded tasks. Assign owners and dates from actual team capacity. W01–W14 in [IMPLEMENTATION_ROADMAP](IMPLEMENTATION_ROADMAP.md) remain the broader dependency plan.

## Execution checkpoint

E01, E02 and E03 have working artifacts. E04–E09 have an integrated, verified subset: custom two-map draft legality, atomic commands, explicit plan activation, point-in-time replay, generation-aware advice, timing prerequisites, review, and next-map carryover. This does not close each task's full acceptance catalog. [FIRST_SLICE_API](FIRST_SLICE_API.md) defines the implemented boundary; [FIRST_SLICE_VERIFICATION](FIRST_SLICE_VERIFICATION.md) records executed checks.

Remaining E04–E09 work includes official ruleset and role-feasibility coverage, arbitrary event ingestion and late corrections, branch forks, asynchronous work, richer plan comparison, additional user/permission states, and real coaching scenarios. E10 now has a completed bounded source milestone: verified external acquisition, full metadata inventory, three complete structural profiles and a strict staging adapter. [GRID_ADAPTER](GRID_ADAPTER.md) and the [audit report](audits/GRID_LOL_AUDIT_2026_11_30.md) define the exact scope. This does not close every semantic admission check in DATA_AUDIT. E11 research remains open. WF-026 records the first local E12 Air/Codex session. Human review is pending.

PR #3 reached local review after replaying three pinned feeds, including the restart fragment and 67 same-segment purchase reversals. The coaching workflow still consumes synthetic data. [Reconstruction evidence](GRID_RECONSTRUCTION.md)

Junie's WF-032 re-review found the WF-030 corrections ready for owner review. WF-034 addresses the three Low findings. WF-037 records owner acceptance and authorization for private publication. The additional Junie check is NOT_RUN under WF-036. After verifying the merge, check participant identity, draft chronology, disclosure cutoffs and inventory updates for one retrospective coaching scenario. E04 still requires the applicable tournament rules and patch-specific legal champion universe.

### E05/E10 follow-up — snapshot cost before larger-scale integration

Profile one bounded retrospective replay with growing state and purchase history at the intended snapshot cadence. Junie’s single fictional WF-032 run with a snapshot after every envelope took 10.8679 seconds for 4,000 purchases. Separate apply, state-size validation and snapshot time, and measure peak memory and retained snapshot bytes across input sizes and cadences. Before larger-scale integration, agree on explicit limits for snapshot frequency, latency and memory, then check the chosen workload against them. Any snapshot architecture change belongs to that milestone.

## Task definitions and full acceptance scope

| ID | Work and dependencies | Concrete output | Acceptance evidence |
|---|---|---|---|
| E01 | Shared contracts; start here | Schema source, generator decision, valid/invalid examples for core DTOs, aligned Python/TypeScript consumers | Required identity and missing-value semantics validate; incompatible examples fail for the intended reason; schemas regenerate reproducibly |
| E02 | Runtime scaffold; after E01 decisions | Backend, client, configuration, pinned dependencies, local actor, transactional store, start/check commands | A clean checkout starts the scaffold; state survives the documented restart; no secret is required in source control |
| E03 | Deterministic two-map fixture; E01 | Synthetic source manifest, explicit custom ruleset, event/availability times, fixed IDs and expected checkpoints | Fixture and expected outputs distinguish facts from unknowns; no real team or patch claim is inferred |
| E04 | Draft rule engine; E01/E02/E03 | Legal pools, action order, transactional commit, branch and lock behavior | Supported [Fearless acceptance cases](FEARLESS_RULES.md) plus concurrency and idempotency checks; old-map bans carry forward only if the ruleset says so |
| E05 | Event reducer and replay; E01/E03 | Canonical order/corrections, as-of queries, checkpoints, session/generation handling | Relevant [Live Core checks](LIVE_CORE.md): prefix invariance, late correction, seek/reset, cross-branch isolation, replay with unknown availability |
| E06 | Plans and decision ledger; E01/E02/E05 | Plan revisions, diff, active-plan ownership, coach response and execution records | Proposed revision stays inactive until coach action; acceptance never fills execution automatically; conflicts preserve both users' intent |
| E07 | Timing and initial action templates; E05/E06 | Typed prerequisites, opening/expiry, preparation time, fallback, explicit provenance | UNKNOWN suppresses unsupported advice; changed condition closes or revokes the correct card; no fabricated probability |
| E08 | Coach interface; E01, integrate E04–E07 | Series/draft/replay/plan views and tablet states | Selected J01–J06 journey uses real contract results; loading, unknown, stale, conflict, and permission failure remain distinct |
| E09 | Complete the two-map loop; E04–E08 | Confirmed outcome, review snapshot, updated context/pool, proposed next plan, next draft | A scripted run verifies expected checkpoints, an abstention, a withdrawn recommendation, and human activation before the next plan takes effect |
| E10 | Audit first real source; can start alongside E01 | Permissioned snapshot, manifest/checksums, field mapping, coverage denominators, explicit perspective/availability | [DATA_AUDIT](DATA_AUDIT.md) contains actual measurements and unavailable fields; no source name alone is treated as an audit |
| E11 | First baseline experiment; after E10 and point-in-time features | Prespecified target/horizon, split, baseline, evaluation and coverage report | [RESEARCH_PROTOCOL](RESEARCH_PROTOCOL.md) evidence supports acceptance or rejection; no recommendation promotion follows merely from training completion |
| E12 | First JetBrains evidence unit; after owner setup | Real task, tool/build/agent context, reviewed diff, check output, human decision | [AI_WORKFLOW_LOG](../AI_WORKFLOW_LOG.md) links actual evidence; no invented time/token saving or claim based only on a configuration file |

## Task handoff template

Use this shape for an issue or agent assignment. Fill it in English.

```text
Task ID and outcome:
Owned paths:
Relevant contracts and versions:
Inputs and dependencies:
Expected behavior and failure cases:
Acceptance IDs or fixture checkpoints:
Commands to execute (only if implemented):
Evidence to retain:
Explicit exclusions:
```

Read the relevant acceptance catalog before implementing its behavior. Keep fixture IDs and test names stable, and add a case when a new behavior is introduced. Record successful checks only after execution.

## Definition of done

A task is complete when its artifact exists, its relevant check has run successfully or a documented rejection is the intended outcome, the diff has been reviewed, and the state/log reflect the evidence. A stub response, a specification, or a screenshot alone does not establish the behavior of an integrated component.

Research and real-source work continue in parallel with the connected workflow. Precise model promotion thresholds are set before their corresponding evaluation after the necessary pilot/audit information is available.
