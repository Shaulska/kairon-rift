# Product Specification

**Kairon Rift — Competitive Strategy Intelligence** · v0.10 · 2026-12-07

**Status:** product design specification. P01–P10 retain their existing identifiers. Version **v0.10** (`WF-100`, [ADR-013](ENGINEERING_DECISIONS.md#adr-013)) expands `P11` with `Patch Regime Reset` (`27.01+`) and coach-selectable `from_patch` horizons, adds **P12 Draft Forge & Playbook** (Tier-1 Pro Knowledge Base, `PRO_PLAYER_SOLOQ` early signal, `Personal Sandbox` / `Team Playbook`), and registers `PA40–PA44` (planned / NOT YET IMPLEMENTED). Implementation status and evidence are tracked in [PROJECT_STATE.md](PROJECT_STATE.md) and the [implementation roadmap](IMPLEMENTATION_ROADMAP.md).

Related documents: [PRODUCT_VISION.md](PRODUCT_VISION.md), [DRAFT_FORGE_AND_KNOWLEDGE_BASE.md](DRAFT_FORGE_AND_KNOWLEDGE_BASE.md), [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md), [API_CONTRACTS.md](API_CONTRACTS.md), [STRATEGIC_AGENT.md](STRATEGIC_AGENT.md), [LIVE_CORE.md](LIVE_CORE.md), [MATHEMATICAL_CORE.md](MATHEMATICAL_CORE.md), [FEARLESS_RULES.md](FEARLESS_RULES.md), [HACKATHON_SCOPE.md](HACKATHON_SCOPE.md).

## 1. Product contract

The coach can submit their own series or map plan, inspect its evidence and test it against admissible alternatives. The active plan connects draft choices to changing conditions during the map. Confirmed observations can inform a proposed revision for the next map. Each assessment uses the shared admitted context and retains the provenance of patch, rules and scenario evidence.

Timing accompanies every proposal whose feasibility depends on time: prerequisites, preparation, opportunity opening/closure, validity and next check. An action proposal connects an observation to an available choice; event probability alone is not an action justification. A separate information card can be OBSERVATION, and a request to confirm a prerequisite can be CHECK.

State, forecasts, conditions and proposal validity update automatically. Strategic intent changes through a controlled revision activated by the coach. Accepting advice neither changes facts nor marks an action executed.

A coach-facing finding identifies the map or series choice it helps the coach make, confirm or revise. Foreground options need a material, supported consequence and known applicability. The evidence view retains permitted observations for inspection. The product preserves the coach's authority to choose and activate the strategy.

## 2. Users and action permissions

| Product role | Main actions | Responsibility boundary |
|---|---|---|
| Coach / plan editor | Activates plans, accepts/rejects recommendations, defines constraints and alternatives | Final decision on team intent |
| Analyst / analysis editor | Checks evidence, prepares options, adds annotations, proposes revisions | Observation, hypothesis and personal note remain distinguishable |
| Viewer | Reads the available plan, outputs and history | Cannot change the shared active version |
| Public demo visitor | Follows an authorized demonstration scenario | Published materials and isolated simulations only |

These are proposed interface roles; server policy defines actual access. Plan-editing permission does not allow fact-source changes, another perspective or an unavailable mode. One user may combine roles.

Public demonstration access does not modify saved team plans. If visitors may edit a draft, their actions belong to a separate temporary branch. Mode and branch isolation are visible.

## 3. Shared context and working objects

### 3.1. Context on every screen

A persistent context bar shows team/opponent, map number, series score, selected ruleset, patch, mode, perspective, available-data time and active-plan version. Data availability/freshness is displayed separately from model-estimate quality.

[API_CONTRACTS.md](API_CONTRACTS.md) defines the technical contract. The product uses these field groups without incompatible local names:

| Group | DecisionContext fields | User or behavioral significance |
|---|---|---|
| Series and rules | series_id, series_context_id, series_context_version, map_id, game_no, ruleset_id, patch_id, mode | Output concerns a particular map, pool and ruleset |
| State and generation | state_id, state_version, generation_id, snapshot_hash | Old asynchronous responses cannot replace results after seek or branch change |
| Temporal availability | as_of, cursor_game_ms, history_cutoff, availability_basis | Information known at evaluation time is identifiable |
| Perspective | perspective, visibility_scope | Observations are limited to the chosen side or explicit observer view |
| Plan and knowledge | plan_id, plan_version, opponent_belief_version, feature_set_version, model_bundle_version, dataset_version | Explains why the same game minute can produce different outputs |
| Policy and schema | policy_id, policy_version, schema_version | Rights and format are checked together with content |

Every card need not display every field. A compact bar shows mode, time, plan and quality; an expandable panel exposes reproducible context. Request and result share the complete version or a hash resolving to an immutable context. Matching only map_id and minute is insufficient.

### 3.2. Workspace objects

- **Series workspace:** teams, ruleset, rosters, map history, available pool, initial cutoff and admitted knowledge versions.
- **Draft branch:** action sequence and hypothetical continuations, distinct from confirmed historical draft.
- **Strategy plan:** series or map objective, win conditions, coach constraints, timing windows, alternatives and evidence. Authorship identifies whether the coach submitted the plan or the system proposed it.
- **Plan revision:** immutable intent version with author, time, parent version, reason and changes.
- **Recommendation:** concrete proposal associated with context, evidence, plan and applicability time.
- **Decision record:** proposal, coach response and separately observed execution.
- **Evidence record:** verifiable basis with provenance, sample, availability and publication restrictions.

Manual notes may refine intent and hypotheses. They do not replace the event log or automatically verified statistical results. Unknown roster, patch or role requires explicit uncertainty; a team name is not a stable identifier.

### 3.3. Three horizons of one plan

| Horizon | Main content | Relationship |
|---|---|---|
| Series | Coach's intended approach, opponent ranges, patch, available champions, later-map strategies | Constrains the current map and updates after confirmed completion |
| Map | Draft, win conditions, relative priorities, main plan and alternatives | Translates series intent into execution conditions |
| Action window | What to prepare/check now, lead time, opening/closure and fallback | References the active map plan and series intent |

A temporarily closed window need not change long-term strategy. If a proposed action conflicts with active intent, the system explains the conflict and proposes a revision. The horizons share lineage; three unrelated text fields do not satisfy this requirement.

## 4. End-to-end user journeys

### J01. Series preparation

1. The coach opens Match Preparation Center and chooses the team; Cloud9 is the competition-case default. They specify opponent, format, patch, ruleset and historical cutoff.
2. The workspace shows match, roster and field availability. Missing data is listed before dependent conclusions appear.
3. In Opponent Intelligence, the analyst identifies a tendency, opens its sample and checks the denominator: which matches or eligible opportunities are counted.
4. The coach enters a prepared idea or starts a new plan. They assess the proposed picks, key dependencies, possible opponent replies, team proficiency and relevant patch changes. Draft Workspace preserves context and evidence.
5. The coach compares legal branches and their later-map pools, then activates the original plan or an agreed revision with execution conditions and a fallback.

**Completion:** a reproducible active plan exists with evidence, open assumptions and the next check. Merely opening a dashboard does not complete preparation.

### J02. Changing a draft decision

1. The user adds a manual pick/ban in an isolated branch. The server validates it against rules and series-pool versions.
2. Legal alternatives, uncertain roles, supported composition estimates and consequences for later maps update. Where applicable, show the patch evidence affecting the picks or the current plan.
3. The coach compares branches on the same starting context. Differences in history, models or rules are not presented as the isolated effect of one pick.
4. If the action violates active-plan conditions, the system identifies the changed prerequisite and proposes a revision. The coach activates it or retains the original intent with an explicit limitation.

**Completion:** the chosen branch and intent are saved; previously considered options remain comparable and confirmed historical draft is not overwritten.

### J03. Adaptation during a map

Illustrative scenario, not a claim about a real game: the plan requires objective preparation with sufficient resources, control of relevant space and preparation time. A replay observation invalidates one prerequisite.

1. Live Core updates state and the monitored condition. The old window closes or becomes unknown for the corresponding reason.
2. Mathematical Core updates admissible estimates on the same context. The Agent checks whether action remains possible given lead time.
3. The card explains what changed, which plan component is affected, which actions remain feasible and when another check is needed.
4. The coach may accept, defer or reject the proposal. A strategic-intent change separately requires activation of the proposed plan revision.
5. Later events establish observed execution. If the window expires beforehand, the proposal ceases to be active regardless of the earlier coach response.

**Completion:** a connected context → proposal → decision → observation record is preserved, and the user need not manually connect a state graph with plan text.

### J04. Moving to the next map

1. The source confirms completion and outcome. Before confirmation, score and series pool are not updated as final facts.
2. Review shows original forecasts and decisions as-known-then. Match outcome is separate from decision-quality assessment.
3. Pick history is applied to the next map under the ruleset. Observations add evidence and refine opponent beliefs with small-sample uncertainty; the global model retains its version.
4. A proposed revision explains changes in pool, opponent hypotheses, execution conditions and series plan.
5. The coach reviews the diff, retains an alternative and activates next-map intent. Draft Workspace uses the updated pool and context.

**Completion:** the previous map influences the next plan, that influence is explainable and future maps are excluded. This is the central product-continuity criterion.

### J05. Reviewing corrected history

A late event correction may change reconstruction. The user chooses between the original as-known-then view and corrected reconstruction. Previously published forecasts remain immutable. The interface explains the corrected observation and how replay would differ; the recomputed result does not replace the coach's historical decision.

### J06. Working with insufficient data

If data is insufficient for a forecast, the interface shows available description, reasons for the missing estimate and manual planning. An unknown critical action prerequisite prevents activation of the recommendation. The coach can add a note or assumption, which remains a human hypothesis. Server policy determines mode availability; changing tabs cannot expand permissions.

## 5. Functional modules P01–P12

| ID | Module | Input → output | Verifiable product criterion |
|---|---|---|---|
| P01 | Match Preparation | Teams, patch, series, cutoff → coherent workspace | Plan saved/reopened with original context, usable on tablet |
| P02 | Opponent Intelligence | Admissible history → tendencies, form, style and uncertainty | Filters, valid sample, sources, unknowns and self-scouting |
| P03 | Draft Workspace | Rules/actions → legal branches and comparisons | Undo/redo, lock, server validation, roles retained as hypotheses |
| P04 | Fearless Series Planner | Score, pick history, ruleset → pool and series options | Game 3/4/5 in eligible formats; explained restrictions |
| P05 | Strategy Plan | Context/estimates → intent, conditions, windows and alternatives | Evidence connected to plan; coach controls revisions |
| P06 | Macro Intelligence | Available events → patterns and verifiable decision context | Verified pattern connected to draft/execution; explicit coverage |
| P07 | Strategy Monitor | Replay/authorized stream → state, windows and proposals | Replay pause/seek/reset; no future data or foreign context |
| P08 | Strategic Decision Review | Plan, forecasts, observations → review and next-map revision | Outcome never overwrites forecast; review updates next-map context |
| P09 | Research Lab | Dataset/model versions → reports and admission status | Baseline, holdout, calibration, coverage and provenance available |
| P10 | Export | Admissible plan/report → Markdown/PDF/print | Export preserves meaning, versions and permitted data |
| P11 | Meta and Patches | Versioned patch changes, `PatchRegime` resets (`27.01+`) and eligible drafts → patch comparisons, blind/flex evidence and late-map options | Reproducible cohorts, regime-reset isolation, coach-selectable `from_patch`, and an explained link from a verified change to a coach decision |
| P12 | Draft Forge and Playbook | Tier-1 Pro KB (`LCK/LPL/LEC/LCP/LCS`), `PRO_PLAYER_SOLOQ` early signal, structural attributes, roster comfort (`COACH_OVERRIDE`), optional opponent draft/range → `1 -> 5` draft tree and saved blueprint | Regularized shrinkage with visible `n`/CI, Day-1 `n = 0` structural passport, `Personal Sandbox` / `Team Playbook` isolation, and non-activating handoff to Series Workspace |

### P01. Match Preparation

A workspace uses explicit team, opponent, series and ruleset identifiers. Its cutoff determines admissible historical information; prior maps in the current series are explained separately. Rosters and patch retain provenance and confirmation status. Changing a computation-relevant parameter creates a new context and marks dependent results for refresh.

P01 acceptance: save/reopen reproduces active plan and versions; changing opponent does not retain old recommendations as current; disputed or unknown parameters are never silently supplied. Tablet users can select a workspace, inspect main conditions and act on the plan.

### P02. Opponent Intelligence

Where fields exist, filters include patch/period, roster, side, map number, role and ruleset. A metric shows observation count, denominator definition, eligible opportunities, coverage and exclusions. Games where a champion was available differ from all games played by the team; tendency cards explain this distinction.

Self-scouting uses symmetric definitions. A new map in the current series may update evidence/beliefs, while the interface distinguishes long-term history from brief within-series observations. Users can inspect sources and cutoff, not only the concluding sentence.

P02 acceptance: identical filters/snapshot reproduce the metric; missing events do not become zero activity without adequate coverage; conclusions about the current lineup do not silently include incompatible rosters without an explicit pooling rule.

### P03. Draft Workspace

Draft state identifies phase, actual action order, stable acting team, map side, draft priority and rules version. Display Blue/Red separately from First/Second Pick. If an assignment remains unknown, show it as pending. Champion availability follows the selected carryover rules, and a flex pick retains admissible assignments until resolved.

Undo/redo changes simulation branches, not historical events. Lock fixes a selected branch for the plan and prevents silent changes to its inputs. Continuing a locked branch requires an explicit new alternative. Comparisons include support quality; absent probability models are not replaced with arbitrary numbers.

P03 acceptance: duplicates, wrong turn and unavailable champions are rejected server-side with an adjacent reason; branches do not contaminate each other; branch changes cannot admit stale recalculation responses.

### P04. Fearless Series Planner

The planner retains confirmed score/history, current map and hypothetical future decisions. Later-map scenarios are conditional on reaching that map and on preceding actions/outcomes. The coach sees pool constraints, key dependencies and uncertainty; unvalidated series estimates are not presented as reliable probabilities.

Support a best-of-three through game 3 and a best-of-five through game 5 for the configured rules. While comparing draft alternatives, show reachable score paths, remaining champion pools for both teams, and a supported fallback if a later composition loses a required pick. Label unplayed continuations as hypothetical and show which outcome would make each relevant. The actual next draft uses only confirmed eligible history. It becomes available after the score and pool are updated together, or the workspace goes to review when the series ends.

Ruleset changes require explicit recomputation and explanation of changed constraints. [FEARLESS_RULES.md](FEARLESS_RULES.md) defines semantics. Exploring an alternative ruleset does not change the ruleset of a confirmed series.

P04 acceptance. The pool after every completed map matches reference cases and a block reason traces to the originating map and rule. Reproduce a full best-of-three, a full best-of-five and early endings. Confirm that two hypothetical branches keep separate pools and that future outcomes never inform current advice.

### P05. Strategy Plan

A plan includes objective, win conditions, execution constraints, evidence, timing windows, if-condition-holds/if-it-fails alternatives and reassessment grounds. Intent may be human-authored or system-proposed; authorship and status remain explicit.

In a submitted plan, capture the win condition, required and flexible picks, intended draft order, execution assumptions and fallback. Evaluate it against the actual series patch, rules, side, roster and opponent evidence as of the given cutoff.

| Assessment | Coach-facing result |
|---|---|
| Legality and availability | Separate hard constraints, such as a banned or unavailable champion, from a small evidence sample. Identify the decisive pick or ban and legal substitutions. |
| Composition and team fit | Explain role and matchup fit, champion efficacy in context, synergies, counters, lane priority, initiation, power timings and evidenced team proficiency. Mark unverified assumptions by dimension. |
| Opponent response and series options | Compare plausible responses and the feasible alternatives they leave. For each viable branch, show the consequences for the current plan and the remaining pool under the selected series rules. |
| Impact and evidence | Name the choice, material trade-off, patch, rules and evidence. Make the original idea, alternatives and proposed changes inspectable side by side. |

The coach may retain the original plan, activate a revised version or define when a fallback applies. Only the activated intent supplies monitored map conditions and action windows. If a patch or new evidence affects a premise, reassess feasibility and show the reason in the proposed change.

The system proposes strategic-intent changes through PlanRevision. Its diff shows changed conditions, priorities and alternatives with reasons. Coach activation records the starting context. If context changes while the coach reviews the proposal, applicability is rechecked and the updated alternative requires meaningful confirmation.

P05 acceptance. A coach can retain the submitted plan, activate a supported revision or record a conditional fallback. Show at least one verifiable conclusion and an alternative scenario when evidence exists. Preserve previous plan versions and enforce a single active revision per scope and branch. Label synthetic examples.

### P06. Macro Intelligence

A pattern describes event, conditions, observed behavior, eligible-opportunity count, coverage, alternative explanations and connection to a decision. Depending on audit, it may concern objective setups, movement sequences, exchange tempo or another available property. Warding tendencies and jungle pathing may be promised only after confirming the necessary data.

Temporal/spatial uncertainty is retained. Absence of an observed ward event does not establish absence of a ward. Plan comparisons use the same perspective as the original conclusion.

P06 acceptance: at least one pattern is reproducible from an admissible source and connected to a draft/plan alternative; UI shows coverage adequacy; new observations refine applicability without rewriting the original sample.

### P07. Strategy Monitor

The first staff workflow pairs a replay with a permitted training match. The coach sees the changed prerequisite, its effect on the plan and the remaining choice. Each mark opens the episode at its evidence cutoff, identifies the source and perspective, and carries into P08 on confirmed map completion. A coach note, a system observation and confirmed execution have distinct authorship and evidence. A missing or stale field has its own visible reason.

The Monitor combines state, active plan, upcoming windows and proposals. Replay supports play/pause/step/seek/reset, explicit REPLAY labeling and game cursor. Playback speed does not change timestamp meaning. Seek creates a new generation; previous-generation state, cards and requests cannot mix with the current generation.

Delayed streams show observation time and available delay estimates. Unknown freshness is never displayed as current information. Losing a critical source makes dependent windows unknown or invalidated; the previous result remains accessible only as clearly labeled history.

P07 acceptance: the same admissible prefix reproduces state; future events do not alter earlier outputs; stale asynchronous responses are rejected; changed prerequisites explainably update recommendations and timing.

### P08. Strategic Decision Review

Review links six separate records: what was known, expected, proposed, decided, observed and ultimately occurred. Acceptance cannot fill missing execution. A bad outcome alone does not establish a bad decision.

After a map, a change summary prepares the next context: confirmed results, pool, new evidence, refined hypotheses and proposed revision. Every material change has provenance. One match is not an automatic model reward and does not trigger uncontrolled learning.

P08 acceptance: original forecasts survive outcome disclosure and data corrections; next-map transitions use only available history; plan changes include diff, evidence and human activation.

### P09. Research Lab

Research Lab exposes questions and artifact states: proposed method, completed experiment with evidence, admitted model version or rejected admission with a reason. It stores dataset, split, features, baseline, calibration, coverage and limitations.

A chart/report is not evidence of improvement. Only an artifact that passes the relevant procedure in [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md) reaches the product. Numerical thresholds require task-specific justification; this document does not invent them.

P09 acceptance: results trace to reproducible configuration/sources; the UI-serving version is distinct from a research candidate; model replacement creates a new context without rewriting earlier recommendation archives.

### P10. Export

Authorized plan, decision and report views can be exported as Markdown, PDF or print according to the implemented format. Include mode, cutoff, plan version, provenance and material limitations. Hidden fields or raw payloads must not leak through technical metadata.

P10 acceptance: export policy is enforced server-side; prohibited content is rejected with an explainable reason; missing/hidden values never become zeros; temporal conditions/statuses remain readable outside the interactive interface. Implementing one format does not imply all three exist.

### P11. Meta and Patches

Provide a coach-facing view of the supported professional draft range on a selected patch. Show archetypes, core and flexible picks, matchups, substitutions, counters, execution requirements and pool consequences. Allow comparison by role, league and applicable rules, and filtering to the coach's roster, opponent, side and series pool. Include viable alternatives when the evidence supports their use even if they are infrequently picked. Show gaps in coverage and the sample behind observed tendencies.

| Patch assessment | What the coach can verify |
|---|---|
| Official change | Sources and versions identify the changed champion, item, rune or map and objective mechanic. Show the competitive patch for the series separately from the newest release. Unknown or contradictory patch information leaves dependent conclusions pending. |
| Impact on decision | Trace the changed mechanic to a role, matchup, synergy, pick priority, power timing or window. Prioritize lost prerequisites or alternatives and material changes to the choice. Show an applicable workaround when supported. |
| Evidence maturity | On release, label the official fact and any source-linked hypothesis separately. As eligible pro games arrive, show observed trends with filters, denominators, cutoff and uncertainty. Where feasible, compare similar leagues, sides, rosters and rules. A trend is observational evidence. Numerical forecasts require admission for the relevant patch and domain. |

For later-map meta, group observed picks and availability by applicable patch, ruleset, format and game number. Show the count of eligible reached games and use only those games for the stated later-map comparison. Show score context when relevant. Connect the observed cohort to the scenario under consideration, while retaining the distinction between observed maps and hypothetical continuations.

Use the same evidence in draft comparison, plan assessment and monitored windows. Recheck the affected eligibility or explanation when a supported patch change is admitted. Preserve the earlier assessment and its cutoff in historical replay. The first two-map slice tests one controlled patch change. The broader workspace and scheduled ingestion follow the [implementation roadmap](IMPLEMENTATION_ROADMAP.md).

#### Patch changes and applicability

Keep the official patch label, structured data build, game mode and applicable competitive patch separate. Record the correction or hotfix revision and when it was available. Use Riot's official Patch Notes and versioned Data Dragon snapshots as primary inputs. Compare known fields with typed values and units. A change found in CommunityDragon stays a candidate until its meaning, applicable mode, version and provenance are validated. Preserve source conflicts and unknowns for review. A newly published patch or hotfix never silently changes a saved series context.

For each affected coach plan, show the confirmed mechanic, the premise it changes, the condition for applicability, the affected branch and a feasible alternative when available. For example, in 26.23 Syndra's rank-one E base cooldown increased from 15 to 17 seconds. In an explicitly fictional case with no haste or other cooldown modifier, a second use after 16 seconds is feasible under the old base cooldown and unavailable under the new one. An alternative whose timing is independent of E stays eligible. This verifies a plan dependency. [Official 26.23 notes](https://www.leagueoflegends.com/en-au/news/game-updates/league-of-legends-patch-26-23-notes/)

#### Professional meta comparison

Start with two approved patch cohorts for one league or comparable competition segment and one role. Compare pick, ban and combined presence counts, and pick order by map side, first/second draft priority and draft phase. Publish each numerator, denominator, date range, filter and coverage limit. Overall draft presence uses maps with complete applicable draft records. A champion-eligibility view uses only maps or decision opportunities in which the champion was eligible under the selected rules; label that denominator separately. Outcome and timing comparisons are optional and need coverage and support at the same conditioning level. Sparse slices retain uncertainty and limited claims. Per-patch associations do not establish the effect of an individual balance change.

Resolve blind-pick status at the selection cutoff. If the relevant opponent role is confidently revealed, record a revealed matchup. If the matchup is still unrevealed, record a blind pick. If an opponent flex or the chosen champion's own role is unresolved and changes the classification, record ambiguous or unknown. Show those counts separately. Post-match roles may label a retrospective view but never rewrite the known information during draft. Use observed draft order and explain missing or incompatible actions.

Compute Blind Pick % as blind picks divided by classifiable blind plus revealed-matchup picks within the stated cohort. Report ambiguous and unknown picks and classification coverage over all eligible picks separately. Reconstruct the admitted pick prefix strictly before the action. Color and first/second draft priority can both filter the cohort and never stand in for opponent role visibility or ordering evidence. A later pick, including a pick by the second-picking team, may be blind when the match-up remains unrevealed. Where order or role evidence could change the answer, keep the case unresolved. Derive any Red-first frequency from the reported cohort of maps with known order. [First Selection rules](FEARLESS_RULES.md#first-selection-and-map-side-independence)

#### Evidence maturity and later-map planning

On release show verified mechanics and source-linked hypotheses. Replace or qualify hypotheses as observed professional evidence accumulates. Measure adoption from the patch's verified competitive start for the cohort. SoloQ can be added later with approval as a separately labeled early signal and sample. Compare professional and SoloQ findings by source without pooling them by default. A timeline or statistical change may inform an analysis without establishing causation or replacing the coach's plan.

In the Series Planner compare the choices' effect on both teams' available picks, archetypes and fallback plans through every supported reachable map in BO3 or BO5. Show the score path and the confirmed information cutoff. The actual next draft starts after confirmed score and pool updates. Historical later-map aggregates use games actually reached under the selected format and rules. Position telemetry and minimap review are a later replay capability with a separate access and coverage gate.

P11 acceptance. A known patch change invalidates or shifts one concrete plan dependency and preserves an unaffected alternative. The workspace and draft report the same patch context. A newly released patch with sparse data shows a verified change and a hypothesis. When a `MAJOR_REGIME_RESET` patch (such as Season 2027 Patch `27.01`) is admitted, pre-reset statistics and models are flagged `PRE_RESET_ARCHIVAL` / `MODEL_NOT_ADMITTED_NEW_REGIME` and excluded from active defaults while leaving historical series and replays intact; a coach-selected `from_patch` crossing a reset emits `CROSSES_REGIME_RESET_BOUNDARY`. An eligible pro sample can add an observation with its denominator and cutoff. Unknown patch or insufficient model support leaves the relevant forecast unavailable.

### P12. Draft Forge and Playbook

Provide a Phase 0 preparation workbench where coaches and analysts build, evaluate, and save reusable draft blueprints before entering a live series workspace. See [DRAFT_FORGE_AND_KNOWLEDGE_BASE.md](DRAFT_FORGE_AND_KNOWLEDGE_BASE.md) and [ADR-013](ENGINEERING_DECISIONS.md#adr-013).

- **Tier-1 League Scope (`TIER1_MAJOR_ONLY`):** Allow filtering strictly across `LCK`, `LPL`, `LEC`, `LCP`, `LCS`, or `ALL_TIER1`, while explicitly excluding `CBLOL`, Tier-2, and academy leagues with transparent provenance.
- **Step-by-Step Composition Tree (`1 -> 2 -> 3 -> 4 -> 5`):** Combine four explicitly separated layers: (1) regularized Tier-1 pairwise synergy/matchup evidence with Empirical Bayes shrinkage, raw `n`, Wilson 95% CI, and `SPARSE_SUPPORT`, (2) a deterministic Structural Composition Passport (AD/AP damage profile, engage/disengage, range, waveclear, early/mid/late curve, lane priority — valid even at `n = 0` on Day 1 of Patch `27.01`), (3) factorized `M04` ML scoring strictly behind `G0–G8`, and (4) explicit coach roster comfort overrides (`COACH_OVERRIDE`) plus separated `PRO_PLAYER_SOLOQ` (`SOLOQ_EARLY_SIGNAL` for verified Tier-1 pro accounts) and team-private `.rofl` scrim metadata.
- **Opponent Context & Series Handoff:** Allow evaluating a blueprint against a configured opponent draft or Stage 3 `M02_L2_cond` draft range. Store blueprints in `Personal Sandbox` (`PERSONAL`) or shared `Team Playbook` (`TEAM`) via explicit `Publish` / `Fork` actions, and allow sending a blueprint into `Series Workspace` (`PlanAssessment` / `DraftWorkspace`) as a `PROPOSED` plan without ever auto-activating strategic intent.

P12 acceptance. `PA40–PA44` verify sparse-sample shrinkage, `n = 0` Day-1 structural evaluation, `27.01` regime-reset isolation, `TIER1_MAJOR_ONLY` quarantine, `PRO_PLAYER_SOLOQ` signal separation, and `PERSONAL` / `TEAM` Playbook isolation.

## 6. Decision and revision semantics

### 6.1. Recommendation

| Lifecycle | User meaning |
|---|---|
| PROPOSED | Created and awaiting required checks/activation |
| ACTIVE | Applicable to current context and available for decision |
| SUPERSEDED | Replaced by another proposal with replacement linkage retained |
| EXPIRED | Validity period or applicability window ended |
| REVOKED | Basis withdrawn, such as critical correction or policy prohibition |

Coach response is separate: PENDING, ACKNOWLEDGED, ACCEPTED, DEFERRED, REJECTED. ACKNOWLEDGED means seen; ACCEPTED means acceptance of intent/proposal. Observed execution has separate evidence/time. DEFERRED does not extend validity. A renewed opportunity creates a newly evaluated context and proposal instead of erasing the historical transition.

### 6.2. Plan

Plan revision lifecycle: PROPOSED → ACTIVE → SUPERSEDED → ARCHIVED; a rejected PROPOSED revision is archived with a reason. One branch permits only one ACTIVE revision per plan_id. Automatic event-estimate changes do not require acceptance of every number. Changes in intent—priorities, execution approach or material alternatives—are proposed as revisions and activated by the coach.

Concurrent edits preserve both starting versions. A write based on an outdated plan_version cannot overwrite the active version. The user sees the conflict, compares changes and creates a reconciled revision. [API_CONTRACTS.md](API_CONTRACTS.md) defines transport semantics.

### 6.3. Timing window

States: NOT_STARTED, OPEN, CLOSED, INVALIDATED, UNKNOWN. OPEN requires known, satisfied conditions; an unknown critical prerequisite is not true. CLOSED means closure under a defined time/condition, INVALIDATED means lost basis, and UNKNOWN means applicability cannot be established from available state.

The UI shows preparation, opening condition, closing deadline/condition, next check and fallback. If lead time no longer permits preparation, an upcoming scheduled event is not automatically a feasible opportunity.

## 7. Decision and evidence UX

### 7.1. Decision card

Compact layer: decision at stake, the supported option and its practical consequence, connection to the plan and any material timing condition. Then show the main prerequisite, risk, alternative and coach actions. Wording must remain useful without a numerical probability.

Expanded layer: evidence, sample, cutoff, visibility, context versions, model/admission status and related prior decisions. Sources are opened within permissions; lack of raw-source access is explained without exposing content.

Evidence class: OBSERVED, MODEL_ESTIMATE, CAUSAL_EVIDENCE. The label describes the basis of a particular claim. An observed win, high model probability or coach agreement does not elevate it to causal evidence.

Recommendation.kind distinguishes OBSERVATION, CHECK, ACTION_OPTION and PLAN_REVISION. Observation may help without an admitted forecast; CHECK asks to verify a necessary fact; ACTION_OPTION needs independent admission; PLAN_REVISION proposes an intent change. Card type is visible before acceptance and separate from lifecycle.

### 7.2. Probability, uncertainty and unavailable output

ModelResult.status is OK, DESCRIPTIVE_ONLY or NO_RECOMMENDATION. OK means successful completion of the defined contract, not universal causal validity. DESCRIPTIVE_ONLY supplies admissible observations without unsupported advisory conclusions. NO_RECOMMENDATION explains unmet grounds.

Probability is shown only for a defined event/horizon with an admitted model. Confidence/uncertainty is separate. Comparing options is described as a forecast difference under assumptions; subtracting two predictions does not establish causal improvement.

Without model admission, draft, history and manual planning remain available alongside descriptive data. Unavailable forecasts must not be replaced with false precision, nor uncertainty hidden through color.

### 7.3. Changes, notifications and attention

Foreground changes affect action: a critical prerequisite, window closure, revoked recommendation, plan conflict or availability of the next map. Repeated updates are aggregated; a change in the last probability digit alone does not require a notification.

A notification opens the affected decision, condition and diff. Keep permitted but immaterial information in the evidence view. The coach can defer attention to a noncritical proposal. Priority, debounce and audio policies remain design choices for user testing; no numerical thresholds are claimed here.

## 8. Navigation and tablet experience

The delivery target is one authenticated browser workspace on Windows, macOS and Linux. Coaches and analysts open the same series by URL with their own permissions. An analyst can prepare an alternative while the authorized coach retains control of activation. The server checks each write and returns the committed version. After a disconnect the browser shows its last confirmed revision as stale and reloads the authoritative state before further writes. Shared use and these browser combinations are acceptance targets.

Navigation includes Prepare, Scout, Draft, Series, Replay, Review and Research. Provide Meta and Patches from preparation and draft with the same patch, rules, roster and cutoff. Strategy Plan is available from each relevant screen. The main overview links threats, recommended actions and timing windows to evidence. Keep the series plan and current map visibly connected.

Competition UI is English. Desktop may show parallel panels; tablet reveals them sequentially without losing context. Critical actions cannot depend on hover, drag-only interactions or keyboard shortcuts. A minimum 44px interaction target is a chosen design requirement, not a completed standards audit.

Color is supplemented by text/icons. Support keyboard navigation, visible focus and clear loading/error/empty/unknown states. Picks and pool remain touch-operable. Activate revision and accept proposal are distinct actions, never one ambiguous button.

During a temporary disconnect, show the age of saved state; the last card must not look current. Reconnection restores confirmed versions; local edits require conflict checks. Offline editing is not promised before implementation.

## 9. Modes and transitions

| Mode | Main behavior | Availability condition |
|---|---|---|
| PRE_MATCH | Planning from admissible history | Starting parameters and policy available |
| DRAFT_SIMULATION | Manual/historical draft branches | Verifiable ruleset selected |
| REPLAY | Controlled cursor and honest reconstruction | Authorized events and defined availability basis |
| SCRIM | Training observation/adaptation | Source, permission and perspective confirmed |
| DELAYED_ANALYSIS | Analysis of available delayed state | Delay/unknown status clearly labeled |
| AUTHORIZED_LIVE | Adaptation from current authorized stream | Policy and usage conditions satisfied |
| BETWEEN_GAMES | Update knowledge and next-map plan | Completion and available results confirmed |
| POST_MATCH | Review without changing original records | Review object and authorized history selected |

A navigation item does not grant mode access. The server checks access when creating context and requesting results. Architecture retains all modes; demonstration selects by actual readiness and rights.

## 10. API and nonfunctional requirements

Original v0.1 operations remain contract purposes: teams/series/scouting retrieval; draft validation/evaluation; series comparison; plan creation/versioning; replay state by cursor; research runs; recommendation evaluation. Proposed routes include GET /v1/teams, GET /v1/series, GET /v1/scouting, POST /v1/drafts/validate, POST /v1/drafts/evaluate, POST /v1/series/compare, POST /v1/plans, GET /v1/research/runs, POST /v1/recommendations/evaluate. Plan activation and coach response have separate commands: POST /v1/plans/{id}/activate and POST /v1/recommendations/{id}/responses.

Replay uses POST /v1/replay/sessions, /v1/replay/sessions/{id}/commands and /v1/replay/sessions/{id}/state reads. Legacy GET /v1/replay/{map_id}/state?at_ms is a compatibility facade requiring session_id and context validation; reads never perform a hidden seek. These are proposed interfaces, not a running API; [API_CONTRACTS.md](API_CONTRACTS.md) defines final schemas/errors.

Invalid drafts are rejected server-side; HTTP 422 is proposed for semantically invalid requests. Unavailable results include reason_code. Transport failure, insufficient evidence and lack of permission must not become the same generic no-data message.

| Property | Design requirement | Evidence |
|---|---|---|
| Reproducibility | Identical admitted inputs/versions produce identical canonical state | Snapshot hash comparison excluding random IDs/runtime metadata |
| Asynchrony | Old results cannot apply to new state | Seek, plan, perspective, ruleset and policy-change scenarios |
| Speed | Proposed draft recalculation p95 < 2 seconds on a declared interactive workload | Measure with recorded browser, server, concurrency, network and cache state. Full-corpus training time is a separate measurement |
| Long computations | Bounded compute budget and cancellation of obsolete work | Visible status; heavy tasks do not block editing/ingest |
| Reliability | Consistent recovery and explicit errors | Restart/reconnect/duplicate/correction checks |
| Operation without LLM | Template-based evidence explanations available | External-model failure preserves plans and evidence |
| Access | Authorization, mode boundaries, export policy, secret management | Server-side negative cases; UI is not the sole protection |
| Observability | Health endpoint, limited diagnostic logs, refusal reasons | Diagnosis without publishing restricted raw data |

Unsupported scale or SLA claims are excluded. Target workloads and numerical quality settings follow environment selection and audit.

## 11. End-to-end acceptance scenarios

| ID | Given / action | Expected behavior |
|---|---|---|
| PA01 | Saved plan; reopen workspace | Restore active version, branch, cutoff and evidence |
| PA02 | Change opponent or patch | New context; old recommendation no longer current |
| PA03 | Ruleset prohibits action | Server rejects and explains rule/source |
| PA04 | Flex pick roles unresolved | Preserve uncertainty without false rejection |
| PA05 | Recommendation accepted; execution unobserved | Save coach response; execution remains unknown |
| PA06 | Accepted proposal loses its window | Update lifecycle and retain acceptance history |
| PA07 | System proposes new strategy | Active intent changes only after coach activation |
| PA08 | Two editors modify one version | Visible conflict; no silent overwrite |
| PA09 | Seek occurs during inference | Old generation_id response never reaches current card |
| PA10 | Remove future replay portion | Earlier result stays identical for the same prefix/versions |
| PA11 | Critical observation missing/stale | Preserve unknown; block/revoke dependent advice |
| PA12 | Map completion confirmed | Update score, pool, available evidence; propose next-map plan |
| PA13 | Beliefs change after a map | Visible diff; no automatic global retraining |
| PA14 | Late correction arrives | Preserve historical forecast; separate reconstruction |
| PA15 | Numerical model fails admission | Descriptive mode and reasons, no fictitious win rate |
| PA16 | Change perspective or policy | Recheck data/cache/output; reject old response |
| PA17 | Public visitor edits demo draft | Only isolated visitor branch changes |
| PA18 | Open plan on tablet | Context, evidence, alternatives and meaningful activation available |
| PA19 | Export requests prohibited data | Server rejects or produces an explicitly permitted policy view |
| PA20 | External LLM unavailable | Main workflow continues with deterministic explanations |
| PA24 | Given point-in-time data, one opponent tendency has a material draft consequence and another does not | Show the supported priority or trade-off, eligible denominator, cutoff and legal alternatives with their later-map pool consequences. Keep the immaterial observation in evidence. |
| PA25 | An observed constraint changes which win condition, priority or fallback is feasible | Name the affected map-plan choice and show why the alternative is viable. Preserve the active intent until the coach confirms a revision. |
| PA26 | A playable window opens, then its condition fails or safe lead time ends | Surface the supported option while executable, then withdraw it and explain the failed condition. Keep expired and unsupported options out of current advice. |
| PA27 | A confirmed map event has a specific implication for the next draft or plan | Show the evidence-linked diff, preserve the previous record and carry only activated intent changes into the next map. |
| PA28 | A coach submits a two-map plan. A likely response threatens a key pick and two legal branches remain. | Identify the threatened premise, compare team and composition fit, legal substitutions and the later-map pool, and preserve the submitted plan and its alternatives. Apply the selected branch to the map and timing checks only after coach activation. |
| PA29 | One verified change in a patch pair shifts a known plan timing while another branch remains eligible. The new patch initially has no eligible professional games. | Show the official change, impacted condition, affected and unaffected branches and an explicitly labeled hypothesis. Keep historical patch context intact. As an eligible sample arrives, show the observed trend with its denominator and cutoff. Withhold a forecast outside model admission. |
| PA30 | A coach compares draft branches in a best-of-three and a best-of-five. A branch reserves a champion for a conditional late-map fallback. | Show when the late map can be reached, the effect of both branches on each team's pool, and the fallback. Advance only on a confirmed result, recheck the plan and pool, and route terminal series to review. Preserve hypothetical branch isolation and require the coach to activate an intent revision. |
| PA31 | Compare two patches for a league and role, with sparse outcomes and some ineligible picks | Show reproducible counts, distinct population and eligible-opportunity denominators, coverage and uncertainty. Suppress unsupported forecasts and causal wording. |
| PA32 | An opponent has an unresolved flex at the pick cutoff and the role is confirmed post-match | Show the as-of case as ambiguous or unknown where relevant. Preserve the historical assessment and label the later-known matchup separately. |
| PA33 | Patch Notes and a structured source disagree, a hotfix arrives, or tournament patch is unknown | Keep the dependency unresolved until the official scope and version are verified. Recheck affected plans only, preserve as-known-then evidence, and retain explicit coach control. |
| PA34 | A BO5 reaches games 4 and 5 only for some completed series, and planning also contains hypothetical paths | Use only eligible observed games in each later-map cohort. Show the format, stage, scoreboard context where material, and denominator. Keep simulated branches out of observed frequencies. |
| PA35 | Red has first pick in a First Selection draft, and a paired fixture swaps map colors while retaining the same ordered acting teams and role evidence | Accept the configured first-pick actor. The as-of blind/revealed classification stays the same when only colors change. Independent side and draft-priority filters show the correct counts. Exclude incomplete or ambiguous cases from the classifiable denominator and show coverage. |
| PA36 | A Windows/Edge coach, macOS/Safari analyst and Linux/Firefox analyst open the same authorized series | All see the same confirmed plan. A stale edit is rejected and a reconnect restores the correct version. An unauthorized team cannot read or alter that workspace. Record actual browser and OS versions. |
| PA37 | A replay and an admitted scrim session exercise the same plan prerequisite | Compare equivalent disclosed inputs at the same game clock. The mark records freshness, timestamp, perspective, plan and fallback. A missing ward observation gives an unknown condition. Observer-only information stays out of the team view, its derived advice and its exports. |
| PA38 | The coach opens a completed-map review, inspects a mark and selects an alternative | Show original evidence, any later correction and the resulting next-map diff. An explicitly activated revision appears for the other authorized staff members. |
| PA39 | A long research job is active while a coach confirms a draft action | The committed draft remains usable. Measure browser response and server calculation separately, bind the response to its context and discard superseded work. |
| PA40 | A coach builds a 1 -> 5 blueprint in Draft Forge on sparse current-patch data (`n = 1` on a champion pair) | The tree stays operable through all 5 slots using regularized Empirical Bayes shrinkage plus the deterministic Structural Composition Passport (`n = 0`-valid); UI displays exact `n`, Wilson 95% CI, and `SPARSE_SUPPORT` rather than `100% WR`. Sending to Series Workspace creates a `PROPOSED` plan without auto-activating. |
| PA41 | A `MAJOR_REGIME_RESET` patch (`27.01`) is published via Data Dragon / Patch Notes while historical `16.22–16.23` data and saved workspaces exist | `OpsRunner` opens `era_id = "2027-S1"` (`from_patch = "27.01"` default), marks pre-`27.01` priors and models `PRE_RESET_ARCHIVAL` / `MODEL_NOT_ADMITTED_NEW_REGIME`, preserves all pre-`27.01` workspaces and replays intact, and emits `CROSSES_REGIME_RESET_BOUNDARY` if a coach manually widens `from_patch` across `27.01`. |
| PA42 | A coach switches the Tier-1 league filter (`LCK` vs `ALL_TIER1`) while raw source data contains `CBLOL`, `LCK CL`, and `ERL` matches | Ingestion rejects or quarantines non-Tier-1 and academy leagues per `TIER1_MAJOR_ONLY`; serving returns only the selected Tier-1 cohort with explicit exclusion provenance. |
| PA43 | A Tier-1 pro player plays 12 SoloQ games on a newly buffed champion on Patch `27.01` before any official stage match occurs | The signal appears strictly under `PRO_PLAYER_SOLOQ` (`SOLOQ_EARLY_SIGNAL`) with account verification status (`VERIFIED_PRO_ACCOUNT`), never altering `PRO_STAGE` counts (`0` stage games remain `0`). |
| PA44 | An analyst drafts an experimental blueprint in `Personal Sandbox`, publishes it to `Team Playbook`, and a coach activates it in a shared series | An unpublished `PERSONAL` blueprint is invisible to other staff (`403`/`404` isolated); publishing creates a `PROPOSED` team blueprint with author attribution; only `COACH` can approve or activate it in the shared workspace; `LOCAL_LOOPBACK` continues working without sign-in. |

These cases establish behavior on the tested input. Compare decision quality using the matched cases and independent rubric in [Research Protocol H06](RESEARCH_PROTOCOL.md#12-h06--decision-effectiveness-for-coaches). Record the outcome of each evaluation after execution.

## 12. Open product decisions

Before the relevant implementation, determine the historical series/dataset, ruleset and verification method, concrete editor roles, notification priorities, public-evidence scope, user-testing sequence, implemented export formats and latency measurement environment. Research parameters and admission thresholds follow [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md).

[IMPLEMENTATION_ROADMAP.md](IMPLEMENTATION_ROADMAP.md) defines work order. [HACKATHON_SCOPE.md](HACKATHON_SCOPE.md) defines competition readiness. These documents identify evidence collected for demonstration while preserving reciprocal adaptation and broad scope.

## v0.3 — Decision methodology requirements

[DECISION_METHODOLOGY.md](DECISION_METHODOLOGY.md) connects product journeys with map/series objectives. The interface distinguishes observation, event forecast, alternative comparison and causal conclusion. Compared alternatives show their common information basis, preparation, alternatives, restrictions and validity period. Waiting or requesting another observation can be useful output.

Additional scenarios are **NOT_RUN**:

| ID | Scenario | Expected behavior |
|---|---|---|
| PA21 | Same kill score with different resources, positions and windows | Proposals reflect active-plan conditions and available information |
| PA22 | Missing data prevented advice | Preserve reason and decision opportunity; coverage reports retain abstentions |
| PA23 | Same players change roles | Recompute role-dependent estimates; unchanged roster is not treated as unchanged role assignment |
