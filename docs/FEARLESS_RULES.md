# Fearless Rules — Versioned Draft & Series Engine

**Kairon Rift — Competitive Strategy Intelligence** · v0.7 · 2026-12-03

**Status:** full rules specification with an implemented custom synthetic subset. The first slice checks its explicit draft order, transactional actions and prior-pick carryover; see [FIRST_SLICE_API](FIRST_SLICE_API.md) and [FIRST_SLICE_VERIFICATION](FIRST_SLICE_VERIFICATION.md). The real demonstration series has not been selected, and its tournament ruleset remains **UNVERIFIED** until the primary source, effective date and exceptions are checked. Branch forks, role feasibility and the remaining acceptance cases are not implied by the synthetic rules engine.

This document describes a parameterized mechanism. “Fearless” and BO3/BO5 are not complete regulations. No synthetic profile below is presented as a universal or currently applicable professional League of Legends rule.

Related documents: [PRODUCT_SPECIFICATION.md](PRODUCT_SPECIFICATION.md), [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md), [API_CONTRACTS.md](API_CONTRACTS.md), [DATA_ARCHITECTURE.md](DATA_ARCHITECTURE.md), [DATA_AUDIT.md](DATA_AUDIT.md), [LIVE_CORE.md](LIVE_CORE.md), [MATHEMATICAL_CORE.md](MATHEMATICAL_CORE.md), [STRATEGIC_AGENT.md](STRATEGIC_AGENT.md), [COMPETITIVE_INTEGRITY.md](COMPETITIVE_INTEGRITY.md), [HACKATHON_SCOPE.md](HACKATHON_SCOPE.md).

## 1. Role in the Integrated System

The rules engine determines actions permitted in a particular map and series, explains restrictions and carries confirmed history between maps. Mathematical Core compares only admitted candidates. Strategic Agent explains choices within the rules; it cannot make a prohibited champion available.

Fearless planning affects shared strategic context: used champions change subsequent pools; pool changes alter opponent scenarios, composition options and the next plan's timing/win conditions. The validator and Series Planner therefore use the same admitted DecisionContext as Live Core, the models and the Agent.

The engine does not guarantee an optimal draft. It guarantees checkable constraints for the selected ruleset within known data. The probabilistic strength of a legal option and its causal effectiveness are separate questions.

## 2. Rules as a Versioned Object

### 2.1. Ruleset Record

| Field / group | Meaning |
|---|---|
| ruleset_id | Immutable identifier of the particular rules version used in DecisionContext |
| label / semantic version | Readable name and definition version |
| provenance | OFFICIAL_SOURCE, CUSTOM_SIMULATION or SYNTHETIC_FIXTURE |
| verification_status | UNVERIFIED or VERIFIED against confirmed regulations |
| source references | Official document/URL, retrieval date, retained hash/version and relevant sections |
| effective scope | Tournament, stage, period, patch/series and known exceptions |
| verification record | Reviewer, date, questions and rationale |
| engine_schema_version | Compatibility of parameters and validator |
| executable validation status | NOT_RUN until tests execute; separate from source verification |

VERIFIED means the description has been checked against the specified regulations and scope. It does not mean software has been tested. A SYNTHETIC_FIXTURE has known self-defined conditions but does not become an officially verified tournament profile.

Once a ruleset is used in a published context, its contents cannot change under the same ID. A correction creates a new version and an explicit migration/correction record. Earlier predictions retain their original ruleset_id.

### 2.2. Current Registry

| Profile | Purpose | Source / effective date | Status |
|---|---|---|---|
| Official ruleset for the historical contest case | Historical draft/replay | Series not selected; source document and scope not fixed | UNVERIFIED, validation NOT_RUN |
| SYNTHETIC_GLOBAL_V1 | Check carryover of both teams' pick history | Self-defined conditions in §9, not LoL regulations | SYNTHETIC_FIXTURE, validation NOT_RUN |
| SYNTHETIC_OWN_TEAM_V1 | Check an alternative ownership parameter | Self-defined conditions in §9 | SYNTHETIC_FIXTURE, validation NOT_RUN |

Official mode does not silently fall back to a synthetic or assumed profile. Custom-rule research may use a separate explicitly labeled mode; its result means “legal under the selected configuration,” not “permitted in the tournament.”

## 3. Rule Parameters

| Group | Parameterized behavior | What must be verified |
|---|---|---|
| Series completion | Format, wins required, administrative termination | Applicability to the stage and particular series |
| Draft order | Phase sequence, slot and acting team resolved through that map's draft order | The exact sequence and permitted changes independently of map side |
| Champion universe | Patch-specific roster, disabled champions, tournament exceptions | List source and exception applicability |
| Current-map uniqueness | Repeated-pick legality and current-ban effects | Current-draft restrictions |
| History pick restriction | NONE, OWN_TEAM or BOTH_TEAMS in the parameterized engine | Who loses access to champions selected earlier |
| History ban restriction | Independent policy for carrying over prior bans | Whether carryover exists and its confirmed rule |
| History eligibility | Which earlier attempts/maps count as used | Lock/start/completion semantics, remakes and cancellations |
| Reset / exception policy | Possible reset/exception by game number or stage | A specific documented rule rather than an assumption |
| Pregame selection | Right holder, timing, permitted choice dimensions, prior result, overrides and defaults | The applicable policy, team assignments, competition stage and source of confirmation |
| Roster / roles | Lineup, permitted assignments and unresolved flex choices | Roles before/after lock, substitutions and constraints |
| Timeout / override | Permitted result of timeout, cancellation or administrator decision | Separate evidence, not an automatic guess |

These values describe the proposed engine's expressiveness. They do not assert that all variants occur in current competitions. Rulesets do not execute arbitrary code: conditions use a constrained, verifiable schema.

Ban history and pick history are separate entities. Enabling Fearless must not automatically carry over a previous map's bans. Nor may the engine assume that only the selecting team loses access: the profile determines ownership.

### First Selection and map-side independence

Track three distinct concepts on every map or attempt. Identify a team by its stable identity. Map side is Blue or Red. Draft priority is First Pick or Second Pick. The right to choose is a separate ruleset decision. Under Riot's 2026 First Selection policy, the team holding the right chooses either its map side or its draft priority. The opponent chooses on the remaining dimension. Red side may therefore have first pick. Use the versioned tournament and stage policy for entitlement, timeouts and exceptions. For example, LEC v3.1 §6.8 grants the undefeated upper-bracket finalist both choices for game 1 of the split final and defines a separate rule for later games. [Riot 2026 announcement](https://lolesports.com/en-GB/news/season-start-2026-lol-esports) · [LEC Rulebook v3.1 §6.8](https://cdn.sanity.io/files/dsfx7636/news_live/c9b1ec234a036d08d794c71fd3ab6710c8f46a78.pdf#page=31)

Resolve each pick and ban slot to an acting team using the admitted ordered sequence or the explicitly selected synthetic or tournament profile. A side label is never a generic proxy for draft priority, and the first visible event may be a ban or part of a truncated sequence. A legacy profile may imply a fixed mapping only for its verified scope and with explicit provenance. Unknown, conflicting or unresolved assignments block dependent legality and statistics. In simulations, record the selection as a branch assumption, with the same ruleset and cutoff as the continuation.

Keep used-pick ownership keyed to the team that made the confirmed pick. Changing sides or draft priority between maps leaves that ownership intact. Re-evaluate any first-selection entitlement using the current ruleset and eligible confirmed result of the previous map.

## 4. Series and Draft State

### 4.1. Series State

Series state contains series_id, team scores, confirmed maps/attempts, current game_no, ruleset_id, patch_id and eligible-history state. It links to series_context_id/series_context_version rather than living in an inconsistent UI-only table.

For each previous map, retain:

- map_id, game_no and attempt status;
- stable teams, both map-side and draft-priority assignments, pregame selection provenance and confirmed outcome when available;
- known pick/ban actions and their eligibility;
- disclosure/confirmation time;
- correction/revision references;
- the carryover rule applied to the next pool.

A complete archived series is not loaded into the current validator as already known history. Each cutoff admits only the completed/confirmed portions permitted by the ruleset and availability contract.

### 4.2. Draft State

Draft state contains branch identity, parent/prefix reference, phase index, action sequence, lock status, current picks/bans, team/side ownership, possible role assignments and legal pools. Actual historical actions, manual simulation and model proposals have distinct provenance.

Before roles are resolved, the validator retains feasible assignments. A model may rank likely roles but cannot make a flex pick illegal based only on an assumed role. A hard role-count/composition rule applies at the boundary specified by the ruleset.

### 4.3. Shared Correlation Context

Actions and results bind to DecisionContext fields defined in API_CONTRACTS: workspace_id, branch_id, nullable replay_session_id, series_id, series_context_id/version, state_id/version, generation_id, map_id/game_no, ruleset_id, patch_id, as_of/history_cutoff, perspective, plan_id/version, opponent_belief_version, feature/model/dataset versions, policy_id/version and the remaining shared fields.

branch_id is a durable scenario identity; generation_id identifies an execution epoch. Rewind/reset within a branch changes generation, not branch identity. A fork allocates a new branch_id with a parent prefix. Plan activation is owned by its branch.

A new coach plan does not change official pick history. A new draft changes legal options and may trigger a PROPOSED plan revision; human activation remains a separate operation.

## 5. Computing the Legal Pool

For team t on map g, let:

- U(g) be the verified champion universe for the selected patch/tournament scope.
- C(g) be champions already selected on the current map that affect uniqueness under the ruleset.
- B(g,t) be current bans applying to team t.
- H_pick(g,t) be restrictions from eligible pick history.
- H_ban(g,t) be separately defined restrictions from eligible ban history.
- D(g,t) be other verified restrictions, including disabled-champion/exception policy.

For a configuration with the corresponding exclusion constraints:

**CandidatePickPool(g,t) = U(g) ∖ (C(g) ∪ B(g,t) ∪ H_pick(g,t) ∪ H_ban(g,t) ∪ D(g,t)).**

This is an availability set, not a complete action verdict. Also check current phase, acting team, roster/role constraints, lock status, data completeness and expected context version.

Compute BanTargetPool separately. Whether an already unavailable champion may be banned, or a redundant ban is legal, depends on the specific policy; it cannot be inferred automatically from CandidatePickPool. The synthetic fixtures below forbid redundant bans under their chosen test conditions.

### 5.1. Historical Restrictions

| Pick carryover parameter | H_pick(g,t) |
|---|---|
| NONE | Empty pick-history set; other constraints still apply |
| OWN_TEAM | Eligible champions selected by team t in previous counted maps |
| BOTH_TEAMS | Eligible champions selected by either team in previous counted maps |

The eligible-history filter accounts for attempt/remake semantics, disclosure boundaries and applicable exceptions. A pool reset, when specified by a verified ruleset, is a separate checkable rule. Game 5 alone does not trigger a reset.

### 5.2. Explaining a Restriction

Every unavailable option returns a structured reason:

- champion_id and the action being checked;
- reason code and human-readable explanation;
- responsible rule/version;
- origin map/attempt/action for a historical restriction;
- team that played the champion and restriction scope;
- evidence and availability boundary.

A champion can have multiple restriction reasons. The UI shows the primary reason and allows the others to be expanded; the underlying list is retained. A historical restriction is not displayed as an ordinary current ban.

An unknown champion universe, unverified ruleset or ambiguous history must not become an empty legal pool. The result states that the pool cannot be reliably determined and separates verified information from unknown information.

## 6. Action Processing and Concurrency

### 6.1. Validate

Input: admitted context/reference, draft branch, expected state/context version, action kind, acting team/side, champion/role where required and idempotency key. API_CONTRACTS defines the canonical wire format.

Check, in order:

1. Whether the mode is permitted and context belongs to the current session.
2. Ruleset/patch applicability and sufficiency of known history.
3. Correct map, branch, phase and acting team.
4. Champion legality for this action kind.
5. Compatibility with confirmed roster/role constraints.
6. Whether the expected version still matches before commit.

Validation is read-only. Commit repeats the checks server-side in a transaction; a successful UI preview does not replace server validation.

### 6.2. Commit

The accepted v1 command is `POST /v1/drafts/{id}/actions`. It carries branch/context, expected_draft_version, expected_state_version, action and idempotency_key. The transaction verifies draft ownership, the expected versions and current rules; then appends one action and returns the new draft/state versions, context and legal-pool reference. Detailed request/response and conflict semantics are defined in [API_CONTRACTS.md](API_CONTRACTS.md).

An accepted action enters the ledger and produces a state_version and a new admitted DecisionContext. Dependent jobs become superseded, legal pools are recomputed, and the models and Agent receive a consistent new version.

Repeating a command with the same idempotency key and contents returns the original result. Reusing the key with different contents is a conflict. Two concurrent commands expecting the same version cannot both silently apply to one step; the losing request receives a conflict and the current permitted reference.

Validation failures create no fictitious draft actions and consume no step. The engine returns reason categories such as wrong phase, champion already selected, current ban, history restriction, ruleset unverified, unknown prerequisite or version conflict; final reason vocabulary follows API_CONTRACTS.

### 6.3. Undo, Redo and Branching

In manual simulation, undo/redo work on the branch log and immutable prefixes, producing a new displayed state version/execution generation inside the same branch. They do not erase published-advice history. A fork has its own branch_id, parent and divergence point; scenario comparison never mixes picks from separate branches.

An observed historical draft cannot be edited by a coach's undo command. A source-action correction follows the correction path with evidence. The user may create an alternative simulation without changing the factual record.

`POST /v1/workspaces/{id}/branches` creates a fork from an explicitly identified immutable prefix. `POST /v1/drafts/{id}/lock` fixes the draft at the ruleset boundary using expected versions and idempotency. Subsequent role swaps, if permitted, have their own semantics and need not mean a new champion selection. Unknown exceptions cannot become an unrestricted administrator override. Undo/redo command serialization remains part of the executable draft schema work; no endpoint is considered implemented by this document.

## 7. Between-Map Transition

Update between maps only after confirmed result/status and history eligibility. The sequence is:

1. Record the map/attempt and its outcome or unresolved status.
2. Determine eligible picks/bans and remake effects under the ruleset.
3. Atomically update score, historical restrictions and next-game CandidatePickPools.
4. Issue a series_context_version and evidence for the change.
5. Update opponent context within the frozen model bundle.
6. Recompute legal future-map options and timing/win conditions.
7. Create a proposed plan revision that the coach may activate.

A win or loss changes whether the series continues and which paths remain available. Comparing Games 3–5 uses a conditional state tree; simply multiplying independent win rates does not account for score and subsequent pool depletion. Methodology is specified in MATHEMATICAL_CORE.

If the series is complete under the verified rule, no new official map is created. A research what-if may exist separately with an explicit synthetic/counterfactual label and does not change the actual outcome.

### 7.1. Remakes and Outcome Corrections

Whether picks from an abandoned attempt count as used comes from the verified ruleset or a confirmed administrator ruling. Engine parameters allow different conditions to be represented; convenience does not determine their value.

A correction may restore a previously blocked champion or alter the score. It creates a new reconstruction version; earlier recommendations and then-current pools remain available in review with their original context. A coach's earlier decision is not rewritten retroactively.

### 7.2. Series completion and reachable games

For the supported best-of-three and best-of-five profiles, the configured win targets are two and three. A confirmed result that reaches the target closes the series. Derive the next game only from eligible confirmed results and the selected ruleset. A pending result keeps dependent transitions pending. The table uses standard completed win/loss sequences for the fictional acceptance profiles.

| Format | Conditional later game | Required score before that game |
|---|---|---|
| Best-of-three | Game 3 | 1–1 |
| Best-of-five | Game 3 | 2–0, 1–1 or 0–2 |
| Best-of-five | Game 4 | 2–1 or 1–2 |
| Best-of-five | Game 5 | 2–2 |

The first eligible confirm operation jointly advances the score, history and next availability or marks the series complete. Repeating that operation returns the existing result without adding another game. A terminal best-of-three score can be 2–0 or 2–1, and a terminal best-of-five score can be 3–0, 3–1 or 3–2, with either team winning. Apply the selected ruleset's existing treatment of remakes, corrections and history eligibility.

## 8. Integration with Models, Agent and UI

### 8.1. Legality and Ranking Are Separate

The rules engine returns legal options and reasons. Mathematical Core ranks options using team, opponent, patch, series, data and uncertainty. A low predicted strength does not make an action illegal; legality does not imply a high win probability.

Before display and before application, advice rechecks current context and legality. A candidate computed before a new ban or series_context_version is not automatically carried forward.

### 8.2. Whole-Series Strategy

Candidate comparison may consider the current map, future pools, team preparation on champions, anticipated opponent responses and uncertainty about those responses. Model preferences in opponent beliefs are not hard rules.

Compare each candidate continuation against an isolated snapshot of confirmed history plus its own simulated picks and outcomes. Recalculate both teams' pools at every reachable step under the same versioned rules. Show the score path, which picks the branch consumes or reserves, and one supported fallback if the plan's required role or composition becomes unavailable. Keep alternatives bounded to the coach's question and show the assumptions used. An unconfirmed role or side remains unresolved when it affects feasibility.

A recommendation states a condition: “under these assumptions, this option preserves these alternatives for the next map.” It does not guarantee opponent behavior or claim proven causal uplift from a ban.

Use the supported patch and cohort information from [Meta and Patches](PRODUCT_SPECIFICATION.md#p11-meta-and-patches) to rank admissible options. Early patch hypotheses are labeled and cannot change rule legality. Reached-game statistics from historical series are conditional on their original format and rules. Hypothetical continuations use their own simulated history and do not contribute to those statistics.

### 8.3. Interface

Draft Workspace shows:

- active series, map, patch/ruleset and its verification status;
- current phase and acting team, its map side and draft priority, picks/bans and flex/unknown roles;
- available champions with filters and explainable restrictions;
- a separate historical-restriction list with map-level provenance;
- simulation branch, parent plan and context version;
- pending changes, conflicts and conditions for returning to verified state.

Series Planner shows availability for both teams and hypothetical later maps. Hypothetical future branches are labeled as scenarios. Actual future picks must not be copied from the archive.

## 9. Synthetic Contract Fixtures

Every number, champion and sequence in this section is **SYNTHETIC**. This is a simplified world for checking the algorithm, not a valid complete tournament LoL draft. No test has been executed.

### 9.1. Shared Conditions

- Champion universe: C01–C10, self-defined abstract IDs unrelated to actual champions.
- Teams: BLUE_TEAM and RED_TEAM; one abstract role per team.
- Four actions per map: BLUE ban → RED ban → BLUE pick → RED pick.
- Current picks are unique across both teams; current bans affect both teams.
- A redundant ban of a champion unavailable in the current phase is forbidden.
- Ban history does not carry over.
- Pick history includes only maps marked VALID_COMPLETED.
- No history reset.
- Synthetic series: best-of-three, two wins required; outcome is supplied explicitly.

SYNTHETIC_GLOBAL_V1 adds a BOTH_TEAMS historical pick restriction.

SYNTHETIC_OWN_TEAM_V1 uses OWN_TEAM; all other conditions are identical.

These are chosen test conditions. Similarity to any real format is not evidence of compliance with a particular tournament.

The fixed Blue-first example exercises its legacy synthetic profile only. A separate synthetic regression uses the same team identities and completed history with first pick assigned to the Red-side team. Include a case in which only map colors are swapped while the actor and action prefix stay the same, and a case with missing draft-order evidence.

### 9.2. Base History

| Map | BLUE pick | RED pick | Current bans | Status |
|---|---|---|---|---|
| Game 1 | C01 | C02 | C09, C10 | VALID_COMPLETED; scenario supplies the outcome |
| Game 2 | C03 | C04 | C07, C08 | VALID_COMPLETED; used only after disclosure |

Before Game 2, GLOBAL makes C01/C02 unavailable to both teams. C09/C10 are available because the test's historical-ban policy is NONE.

Before Game 3, GLOBAL makes C01–C04 unavailable. C05–C10 remain candidates before current bans and picks. If the series ended after Game 2, this is a hypothetical branch, not permission to create an actual third map.

Under OWN_TEAM before Game 2, BLUE_TEAM cannot select C01, but historical restriction alone does not prohibit C02. RED_TEAM cannot select C02. Current phase and all other constraints still apply.

### 9.3. Expected Checks

| ID | Scenario | Expected behavior | Status |
|---|---|---|---|
| FR01 | GLOBAL, Game 2, either team attempts to pick C01 | Reject with origin Game 1 and BOTH_TEAMS rule | NOT_RUN |
| FR02 | OWN_TEAM, Game 2, RED attempts C01 in its pick phase | Historical restriction does not block it; check other constraints | NOT_RUN |
| FR03 | Game 2, attempt to use C09 from a prior ban | Earlier ban alone does not block it | NOT_RUN |
| FR04 | Current ban C05 followed by pick C05 | Reject due to current ban | NOT_RUN |
| FR05 | Current BLUE pick C06 followed by RED pick C06 | Reject due to current-map uniqueness | NOT_RUN |
| FR06 | RED acts in a BLUE phase | Reject; phase index does not advance | NOT_RUN |
| FR07 | One commit is delivered twice | One action and one logical-result version | NOT_RUN |
| FR08 | Two competing commits with one expected version | One commit; one conflict | NOT_RUN |
| FR09 | Undo a simulated pick | New state version/generation within the branch; historical draft unchanged | NOT_RUN |
| FR10 | Old-context model response after a new ban | Not published as current | NOT_RUN |
| FR11 | Full archive contains Game 2, cursor precedes action disclosure | Unrevealed picks do not affect earlier pools; already revealed current actions are handled normally | NOT_RUN |
| FR12 | Game 2 outcome ends the series | No new official Game 3 is created | NOT_RUN |
| FR13 | Unverified official ruleset | No tournament-legality claim; explicit refusal or limited custom scope | NOT_RUN |
| FR14 | Unknown champion universe | Unknown/blocked verdict, not a false empty pool | NOT_RUN |
| FR15 | Flex role before the specified resolution boundary | Model role guess does not establish illegality | NOT_RUN |
| FR16 | New ruleset version | Separate context and recomputation; prior ledger preserved | NOT_RUN |
| FR17 | Between-map commit partially fails | No mixture of new score and old pool | NOT_RUN |
| FR18 | Coach accepts a recommendation | No actual pick or execution observation is created without a separate action | NOT_RUN |
| FR19 | Reach game 3 in best-of-three and games 4–5 in best-of-five | Derive reachability from the confirmed score and check per-team carryover at each step | NOT_RUN |
| FR20 | Either team reaches the configured win target, including a sweep | Close the series, create no further actual draft and make repeated confirmation idempotent | NOT_RUN |
| FR21 | Alternative draft or result changes the late-game pool | Keep hypothetical picks and results in their own branch and invalidate stale continuations after a confirmed transition | NOT_RUN |
| FR22 | A confirmed Red-side team has first pick in a First Selection profile | Validate the phase against the assigned actor and reject the Blue team acting in its place | PASS, synthetic WF-068 |
| FR23 | A team changes map side and draft priority after a confirmed map | Keep prior pick restrictions attached to the same stable team or both teams under the selected rules and resolve the new draft order independently | PASS, synthetic global Fearless WF-068 |
| FR24 | Draft priority is unresolved, or an explicit legacy profile applies | Report a missing assignment when evidence is insufficient. Use a fixed mapping only inside the applicable verified or explicitly synthetic profile | PASS, synthetic WF-068 |

The [First Selection scenarios](FIRST_SLICE_API.md#first-selection-rehearsal) and [regression tests](../tests/backend/test_first_selection.py) reproduce these three results. Official tournament verification remains open.

### 9.4. Remake Fixture

A separate synthetic scenario has Game 1 attempt A with picks C01/C02 and ABANDONED status, followed by attempt B with C03/C04 and VALID_COMPLETED status.

With the explicitly specified synthetic EXCLUDE_ABANDONED parameter, history contains C03/C04. A different deliberately constructed test policy that retains restrictions from both attempts defines its expected set through its own conditions. Until a policy is selected, the verdict must be unresolved rather than silently choosing either interpretation.

The test checks that attempt identity, game_no and source revisions are not conflated. A late correction preserves the original AS_KNOWN_THEN view and creates a separate corrected reconstruction.

## 10. Acceptance and Data Dependencies

Full acceptance of the rules engine requires executed fixtures and invariants plus permitted historical replay with a verified ruleset. Synthetic mechanics can be implemented and checked before historical acceptance; their passing result cannot establish tournament compliance. Historical discrepancies are not fixed by manually removing actions to make a test pass. Classify them as a data issue, unsuitable ruleset, unknown exception or implementation error.

Data Audit must verify draft-order completeness and previous maps, pick ownership, sides, patch universe, corrections and availability dates. If only final champions remain, some pool behavior can be studied, but verified phase order cannot be claimed without further evidence.

Game/series simulations retain seed and budget for stochastic search. Legality remains deterministic for identical source facts and rules. Model confidence does not affect a rule verdict.

Key invariants:

- A prohibited action never enters the committed draft.
- Every action has exactly one branch/context.
- A series does not mix ruleset versions without an explicit migration/correction.
- The same eligible prefix and rules yield the same legal pool.
- Future maps and late corrections do not change an earlier AS_KNOWN_THEN view without an explicit view change.
- A new relevant context invalidates dependent recommendations.
- Human plan activation and an actual pick remain distinct events.

## 11. Open Decisions

Before an official demonstrator, select a series and verify its tournament document, version/date, game count and completion condition, draft order, pick and ban carryover, exceptions/resets, remakes, side selection, champion disablements and administrator authority.

The v0.4 API design fixes workspace/branch/generation identity and the initial action, branch and lock commands. Before implementation, finish parameter serialization, reason-code vocabulary, typed request/response schemas and executable idempotency/conflict vectors in accordance with API_CONTRACTS. No league policy is selected automatically from a league name or year.

### Changes in v0.2

Introduced a versioned ruleset registry, parameterized carryover and exceptions, legal-pool semantics, branch/commit concurrency, between-map integration with shared context, human plan activation, synthetic profiles and FR01–FR18. Tournament rules remain UNVERIFIED and tests remain NOT_RUN.

### Changes in v0.4

Published the English specification; fixed stable branch identity separately from execution generation, named the initial mutation commands and distinguished synthetic mechanical checks from verified historical acceptance. Implementation and validation remain NOT_RUN.
