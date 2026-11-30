# Engineering Decisions

**Rift Oracle** · v0.4 · 2026-11-30

These decisions resolve the owner-approved readiness recommendations. They define the initial implementation direction. Acceptance of a design does not mean that its code, tests, or performance exist.

## ADR-001 — Repository baseline and context loading

**Status:** accepted design.

Maintain the development baseline in this English repository. Keep AGENTS.md as a short map and PROJECT_STATE.md as the current handoff. Detailed behavior stays in the owning specification. Agent-specific entry files point to AGENTS.md instead of duplicating the full policy. Earlier planning copies remain historical reference material; reconcile substantive changes into the repository before implementation.

The repository stays private during preparation. The competition's public-source and license requirements are release gates, not authorization to change visibility now. No project-wide license choice is implied by the license notices attached to a third-party skill.

**Consequences:** agents can retrieve only relevant sections, version changes are reviewable, and a small handoff does not replace the underlying contracts. Actual context or cost savings require measurements.

## ADR-002 — Initial implementation profile

**Status:** accepted starting profile; dependencies and runtime are not installed by this decision.

Use a modular Python backend with FastAPI and a React/TypeScript web client. Use PostgreSQL for authoritative transactional workspace, draft, plan, and job metadata. Use Parquet and DuckDB for local analytical datasets. Keep logical domains separate within a shared backend deployment initially. Pin concrete supported versions and package managers with the first runtime change, after checking the available environment.

Start with an explicit local single-user actor and a loopback-only development configuration. A network-exposed or shared deployment requires real identity, authorization, tenant/workspace isolation, and secret configuration. Persist accepted plan and draft transitions atomically. Process-local caches cannot be the sole source of committed state. Define job recovery behavior before adding asynchronous inference.

Maintain a versioned, machine-readable shared schema source in the implementation. Choose and record its exact generator/toolchain in E01 before creating Python and TypeScript consumers; do not maintain independent handwritten contracts that can drift.

**Consequences:** one operational starting point supports transactions and a tablet web client. The architecture does not require microservices or a cloud provider to prove the first workflow. Runtime versions and performance remain unverified.

## ADR-003 — Stable branches and execution epochs

**Status:** accepted design; [API_CONTRACTS](API_CONTRACTS.md) owns the detailed envelope.

DecisionContext includes workspace_id, stable branch_id, and nullable replay_session_id alongside execution generation and content versions. A branch represents a scenario lineage. A replay session represents one execution context; generation_id changes on seek/reset and other documented epoch changes. A branch is not recreated for every cursor movement.

Active-plan ownership is per workspace and branch. Writes and asynchronous work retain the appropriate branch and context identity. Cache reuse and concurrency rules must explicitly account for those boundaries. Keep logical content fingerprints distinct from execution identity; identical canonical content can have the same content hash in different sessions without making their permissions or jobs interchangeable.

**Required evidence:** cross-branch isolation, seek/reset rejection of old responses, independent active plans, and deterministic hash vectors. These checks are planned, not passed.

## ADR-004 — Observed state and admitted calculations

**Status:** accepted design.

Separate the latest observed ingest head from the frozen context admitted for a calculation. A result must match its request and preserve the original state version, as-of time, visibility, and evidence. Never label an older calculation as a new state.

Typed dependencies determine whether a new event changes a decision's basis. Invalidate or cancel work on relevant changes; coalesce pending triggers and bound the queue. Until a dependency is classified, use conservative invalidation or abstention. At publication, verify permissions, freshness, prerequisites, and continuing applicability. Strict context matching is not replaced with a blanket permission to serve stale advice.

Under continuously decision-changing events, explicit abstention can be correct. Progress means bounded, observable job handling and a clear user state; it does not promise that every long calculation will produce a recommendation.

**Required evidence:** continuous ingest with both relevant and irrelevant changes, a slow job, cancellation, result expiry, and bounded pending work. No runtime measurements exist yet.

## ADR-005 — State-changing commands and jobs

**Status:** accepted design.

Validation is read-only. A pick/ban commit must atomically verify expected versions, apply the legal action, append its history, and return the resulting context. Define repeat-delivery behavior, idempotency scope, request-content mismatch, and conflict responses in the API. Preserve the existing rule that the idempotency key scope excludes the request hash; compare the hash to detect conflicting reuse.

Branch and draft-lock commands have explicit preconditions. Job status and cancellation are explicit API operations. Cancellation is cooperative and idempotent; a cancel request does not prove a job stopped before a completed result was committed. Status transitions and result publication must agree.

**Required evidence:** concurrent picks, repeated request, same key with different content, cancellation/completion race, and branch ownership. See the endpoint contracts for exact paths and payloads.

## ADR-006 — Recommendation provenance and model-free operation

**Status:** accepted design.

Use `Recommendation.candidate_actions[i].action_basis` with explicit provenance: PLAN_DERIVED, DETERMINISTIC_RULE, or MODEL_DERIVED. A plan-derived action may describe a condition of an active coach plan. A deterministic rule can establish legal or directly observable conditions. These paths still require current evidence, known prerequisites, timing, permission, and a valid active context.

They do not establish strategic optimality, causal benefit, or a numeric win-rate lift. Model-derived ranking or prediction must pass the corresponding validation and support gate. An external language model can explain admitted structured results; it cannot manufacture missing evidence or raise their status.

**Required evidence:** the same candidate with missing prerequisites, an inactive plan, changed context, and different provenance; unsupported probabilities must be rejected.

## ADR-007 — JetBrains and concise agent communication

**Status:** selected workflow; real product use still needs evidence.

Follow [JETBRAINS_WORKFLOW](JETBRAINS_WORKFLOW.md). Use PyCharm as the proposed primary Python workspace, checking entitlement to its required web features after the organizer codes arrive. Use Air and a supported coding agent for bounded tasks and review when available. Tool installation, authentication, and actual IDE work must be recorded separately.

Caveman is used as a concise-response skill. Its rules explicitly preserve code and persisted artifacts. Repository text remains complete, grammatical English. The skill-only setup does not imply proxy compression, model routing, or a measured reduction in project cost. Keep upstream license notices and source revision in [THIRD_PARTY_NOTICES](../THIRD_PARTY_NOTICES.md).

## Change process

Revise a decision when implementation evidence warrants it. Record the reason, affected contracts, compatibility/migration effect, and targeted check. Update PROJECT_STATE and the relevant backlog item; do not mark a proposed test as executed merely because its description changed.
