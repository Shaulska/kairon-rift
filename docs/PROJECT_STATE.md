# Project State

**Updated:** 2026-11-30 · **Baseline:** v0.4 · **Purpose:** compact handoff; read with [AGENTS](../AGENTS.md).

## Current stage

Development preparation. The repository contains the English product and technical specifications, agent navigation, a JetBrains workflow, accepted design clarifications, and a first implementation backlog. It does not yet contain a runnable coaching application.

## Accepted direction

- One adaptive series workflow connects preparation, draft, map context, timing, coach decisions, review, and the next map.
- The coach activates plans; advice does not constitute execution.
- Start with an integrated synthetic two-map scenario. Audit a real source in parallel.
- English is the repository language. Keep the repository private until the owner authorizes its submission release.
- Use a modular backend and one web client. Preserve logical domain boundaries without requiring separate deployed services.
- Read [ENGINEERING_DECISIONS](ENGINEERING_DECISIONS.md) for stable branch identity, admitted calculation snapshots, draft mutations, and recommendation provenance.

## Repository access checkpoint

Private remote: [Shaulska/rift-oracle](https://github.com/Shaulska/rift-oracle), created and verified private on 2026-11-30. The development branch is main. All 34 baseline files were published and their remote blob hashes matched the prepared bytes. See WF-016 in [AI_WORKFLOW_LOG](../AI_WORKFLOW_LOG.md) for the verified baseline commit and evidence boundaries.

## Implementation evidence

| Area | Current status |
|---|---|
| Product and architecture specifications | Available; English baseline prepared |
| Documentation check command | Available: `python3 scripts/check_docs.py` |
| Application runtime and executable DTOs | NOT_IMPLEMENTED |
| Two-map executable fixture and acceptance run | NOT_IMPLEMENTED |
| Real GRID snapshot and field audit | NOT_RUN |
| Models and coach-benefit evaluation | NOT_RUN |
| JetBrains IDE/Air/agent development evidence | NOT_RECORDED; organizer codes pending according to the owner |
| Token savings | NOT_MEASURED |

## Next bounded task

**E01 — Executable contracts:** implement the shared schema source and valid/invalid fixtures for DecisionContext, CanonicalEvent, Ruleset, PlanRevision, TimingWindow, Recommendation, and ModelResult. Follow [API_CONTRACTS](API_CONTRACTS.md) and the accepted decisions. Do not mark this complete from prose or generated empty types.

Then establish the runtime scaffold and deterministic synthetic fixture. See [DEVELOPMENT_BACKLOG](DEVELOPMENT_BACKLOG.md) for dependencies and acceptance evidence. Real-source access can proceed independently.

## Unresolved external inputs

- Organizer license codes and the owner's actual JetBrains entitlement/OS configuration.
- Permissioned data snapshot, schema coverage, and demo-series selection.
- Official event ruleset verification for any claim of tournament-specific legality.
- Team capacity, compute budget, and calendar estimates.

Update this page when these facts change. Preserve detailed history in [AI_WORKFLOW_LOG](../AI_WORKFLOW_LOG.md); do not turn this page into a second journal.
