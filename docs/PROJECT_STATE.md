# Project State

**Updated:** 2026-11-30 · **Application:** 0.1.0 · **Documentation baseline:** v0.5 · **Purpose:** compact handoff; read with [AGENTS](../AGENTS.md).

## Current stage

The first connected synthetic coaching workflow is implemented. A React/TypeScript client and FastAPI backend use real PostgreSQL to preserve draft transitions, immutable contexts, plan versions, replay generations, coach responses, review, and the next map. This is a local single-user rehearsal with fictional data; it does not establish production readiness or model quality.

## Accepted direction

- One adaptive series workflow connects preparation, draft, map context, timing, coach decisions, review, and the next map.
- The coach activates plans; advice does not constitute execution.
- Preserve the broad product vision while implementing bounded, verified capabilities.
- English is the repository language. Keep the repository private until the owner authorizes its submission release.
- Use a modular backend and one web client. Preserve logical domain boundaries without requiring separate deployed services.
- Core types are executable Pydantic schemas. Generated JSON Schema and TypeScript must stay aligned. Read [ENGINEERING_DECISIONS](ENGINEERING_DECISIONS.md) for the accepted implementation choices.

## Repository access checkpoint

Private remote: [Shaulska/rift-oracle](https://github.com/Shaulska/rift-oracle). The implementation is available on [`main`](https://github.com/Shaulska/rift-oracle/tree/main). [PR #1](https://github.com/Shaulska/rift-oracle/pull/1) was merged after the owner's explicit authorization, producing commit [e8b9e187e86fe7b8db42ef8496c6b568cf386d82](https://github.com/Shaulska/rift-oracle/commit/e8b9e187e86fe7b8db42ef8496c6b568cf386d82). The merged tree exactly matched the verified 116-file implementation tree. WF-017 records implementation/checks, WF-018 preserves the earlier publication and approval checkpoint, and WF-019 records the completed merge in [AI_WORKFLOW_LOG](../AI_WORKFLOW_LOG.md).

## Implementation evidence

| Area | Current status |
|---|---|
| E01 shared contracts | Implemented; valid/invalid fixtures, recursive validation, deterministic JSON Schema and TypeScript generation |
| E02 local runtime | Implemented; pinned dependencies, loopback actor, PostgreSQL transactions, restart persistence, start/check commands |
| E03 two-map fixture | Implemented; source checksum, explicit custom ruleset, fictional participants, separate event and availability times |
| E04–E09 connected loop | Implemented for the bounded first slice; full acceptance catalogs remain partly open |
| Contract and backend checks | Executed against real PostgreSQL; exact results in [FIRST_SLICE_VERIFICATION](FIRST_SLICE_VERIFICATION.md) |
| Client and browser behavior | Implemented; exact build and scenario results in the verification report |
| Real GRID snapshot and field audit | NOT_RUN |
| Models and coach-benefit evaluation | NOT_RUN; win forecast explicitly unavailable |
| JetBrains IDE/Air/agent development evidence | NOT_RECORDED; organizer codes pending according to the owner |
| Token or time savings | NOT_MEASURED |

## Coverage boundaries

The current API supports a fixed synthetic source, two maps, one branch per workspace, checkpoint replay, and a custom global prior-pick restriction. It does not support arbitrary source ingestion, late corrections, branch forks, asynchronous inference, official event rulesets, role feasibility, shared authentication, or authorized live feeds. [FIRST_SLICE_API](FIRST_SLICE_API.md) lists implemented endpoints and omissions.

## Next bounded task

**E10 — First real-source audit and adapter contract:** obtain a permissioned source snapshot, retain its manifest/checksum, measure actual field coverage and missingness, and establish event time, availability time, perspective, identity, and permitted processing. Follow [DATA_AUDIT](DATA_AUDIT.md). Do not infer coverage from the starter README or silently map an absent field to zero.

Use the findings to specify and implement the first source adapter. Extend reducer/correction and ruleset coverage against actual needs before training or claiming model-supported advice. Remaining E04–E09 cases stay visible in [DEVELOPMENT_BACKLOG](DEVELOPMENT_BACKLOG.md).

## Unresolved external inputs

- Organizer license codes and the owner's actual JetBrains entitlement/OS configuration.
- Permissioned data snapshot, schema coverage, and demo-series selection.
- Official event ruleset verification for any claim of tournament-specific legality.
- Team capacity, compute budget, and calendar estimates.

Update this page when these facts change. Preserve detailed history in [AI_WORKFLOW_LOG](../AI_WORKFLOW_LOG.md); do not turn this page into a second journal.
