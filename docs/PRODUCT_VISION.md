# Product Vision

**Kairon Rift — Competitive Strategy Intelligence** · v0.6 · 2026-12-07

**Status:** product design specification. This document describes the agreed product direction, including the `v0.6` / `ADR-013` Phase 0 blueprint-formation expansion (Draft Forge, Tier-1 Knowledge Base, Patch Regime Reset `27.01+`, Pro-Player SoloQ signal, and Personal/Team Playbook spaces). [Project state](PROJECT_STATE.md) records implemented and verified behavior.

Related documents: [PRODUCT_SPECIFICATION.md](PRODUCT_SPECIFICATION.md), [DRAFT_FORGE_AND_KNOWLEDGE_BASE.md](DRAFT_FORGE_AND_KNOWLEDGE_BASE.md), [STRATEGIC_FOUNDATION.md](STRATEGIC_FOUNDATION.md), [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md), [HACKATHON_SCOPE.md](HACKATHON_SCOPE.md), [IMPLEMENTATION_ROADMAP.md](IMPLEMENTATION_ROADMAP.md).

## 1. Mission

**Predict. Plan. Adapt. Learn.** Kairon Rift helps professional League of Legends coaches and analysts form, adapt and evaluate team strategies. Historical evidence, observations from the current map, earlier maps in the series, model knowledge and the coach's decisions share a continuous context. The product should answer: **what the team can do, under which conditions, when preparation must begin, until when the decision remains useful, and which alternative remains available**.

The coach makes the final decision. The system estimates, explains, proposes and monitors conditions; the coach chooses the intent, revises the plan and determines the team's actions. Kairon Rift is an independent research product, not an official Cloud9 or Riot product.

The broad concept remains intact: preparation, draft, execution in an authorized environment, review and adaptation between maps form one product. The competition determines the requirements for the demonstrated result and its evidence; the product's future capabilities are not limited to the featured blueprints.

## 2. Problem and user value

Players have limited attention while performing mechanical tasks. A coach has a broader perspective but must simultaneously compare opponent history, current rosters, draft restrictions, map state, relative resources and timing conditions. Initial assumptions change throughout a series: selected champions become unavailable according to the chosen ruleset, additional opponent options emerge, and the team's execution provides evidence about the feasibility of its plan.

A static report is insufficient when new observations do not feed back into the plan. Separate draft pages, win-probability charts and post-match notes leave the coach to reconstruct the assumptions behind a decision and identify what changed.

Kairon Rift should preserve that relationship. A meaningful condition change becomes an explainable update to an estimate, action window or proposed plan. The coach sees both the current conclusion and its relationship to the selected strategy: what remains valid, which conditions no longer hold and which decision now needs attention.

| User | Work the product should make easier | Verifiable output |
|---|---|---|
| Head coach | Select a map/series strategy and revise intent in time | Saved plan with conditions, alternatives and decision history |
| Opponent analyst | Test a tendency and its applicability to the upcoming match | Reproducible observation with sample, filters, sources and limitations |
| Draft coach/analyst | Compare current-map options with the series' future champion pool | Legal draft branches and explained consequences for later maps |
| Execution analyst | Compare expected and observed behavior without future knowledge | Review on the saved context and a proposed next plan revision |

These are user-value hypotheses. Research with coaches tests whether each mechanism supplies accurate and applicable evidence for choices they actually face.

## 3. One adaptive system

Kairon Rift combines four engineering responsibilities:

- **Rift Data Core** maintains provenance, quality, temporal availability and rights for observations and derivatives.
- **Live Core** reconstructs admissible state, manages time, consumes events and monitors plan conditions.
- **Mathematical Core** estimates scenario ranges, event probabilities and supported alternatives while retaining uncertainty.
- **Oracle Strategic Agent** relates results to the coach's objective, prioritizes actions and explains proposals through evidence and timing.

All components use the same admitted version of the decision context. Modularity supports verification and replacement of implementations; it does not imply independent views of the match or a mandatory network of microservices. The technical design is defined in [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md).

```mermaid
flowchart TD
    K["History and admitted models"] --> C["Shared series and map context"]
    O["New observations"] --> C
    C --> E["Estimates and action windows"]
    E --> H["Proposal and coach decision"]
    H --> P["Plan revision and monitored conditions"]
    P --> C
    C --> R["Completed-map review"]
    R --> C
```

Feedback has a defined meaning. New events refine state; available history and earlier maps refine opponent hypotheses; the coach's selected plan changes the comparison objective and monitored conditions. A human plan edit does not change observed game facts. Accepting a recommendation does not establish execution, and a win following a recommendation does not establish its causal effectiveness.

Updating context and a within-series posterior is not automatic retraining of the historical model. An admitted model artifact remains fixed for its version. A newly trained artifact passes an independent research evaluation; version changes are visible and reproducible. See [MATHEMATICAL_CORE.md](MATHEMATICAL_CORE.md) and [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md).

A plan has three connected horizons: series intent, current-map win conditions and immediate action windows. Closing an individual window may require a local alternative while preserving series intent. If a new action changes that intent, the relationship and need for a revision become explicit to the coach.

## 4. Timing as the primary language of strategy

An action's usefulness depends on timing, resources and team readiness. Timing is therefore a required dimension from pre-match planning through review, rather than an optional Live Core chart.

Where possible, every material proposal should specify:

1. **Prerequisites:** what must be known and what must hold.
2. **Preparation and lead time:** what must happen beforehand and whether the team can prepare in time.
3. **Window opening:** the event, state or time range that makes the action relevant.
4. **Closure and cancellation:** when the opportunity disappears or its original grounds stop holding.
5. **Next check:** which observation or time requires reassessment.
6. **Alternative:** what to do if conditions fail or a new threat appears.

For example, an objective setup plan includes lane state, resources, the observed map, expected readiness of both teams and the time required to move or reset. Specific timings and required fields depend on patch, mode and available data. Missing position or ability information remains unknown; the system must not fill it in as fact.

Window state and coach decision are independent. An accepted action can lose relevance before execution. The system then updates the window and explains the change while retaining why the original recommendation was reasonable or only weakly supported at the time.

## 5. Complete user cycle

### Phase 0: Blueprint formation (Draft Forge & Playbook)

Before entering a specific match or series workspace, coaches and analysts form reusable draft blueprints from a structured Tier-1 professional knowledge base (`LCK`, `LPL`, `LEC`, `LCP`, `LCS`, or `ALL_TIER1`, explicitly excluding `CBLOL`, Tier-2, and academy leagues). In **Draft Forge**, a coach filters champions by league cohort, coach-selected patch horizon (`from_patch`), role, presence, and own-roster comfort, then builds a step-by-step `1 -> 2 -> 3 -> 4 -> 5` composition tree backed by regularized pairwise evidence, deterministic structural composition analysis, and optional opponent draft or range comparison.

Because competitive meta forms in High-Elo SoloQ practice before reaching scrims or stage play, Kairon Rift tracks verified SoloQ accounts of active Tier-1 pro players (`PRO_PLAYER_SOLOQ`) as a strictly separated early signal alongside optional private club scrim metadata and explicit coach comfort overrides (`COACH_OVERRIDE`). Coaches experiment privately in a `Personal Sandbox` and promote vetted blueprints into the shared `Team Playbook`, where any blueprint can be sent directly into a `Series Workspace` without auto-activating team strategy. See [DRAFT_FORGE_AND_KNOWLEDGE_BASE.md](DRAFT_FORGE_AND_KNOWLEDGE_BASE.md).

### Before the series and during draft

The coach specifies teams, rosters, competitive patch, format, rules, historical cutoff and analysis objective. They can bring a prepared plan or saved Playbook blueprint with a win condition, key and flexible picks, draft order and a fallback. Scouting evidence and draft comparison test where that plan holds, where the opponent can disrupt it and which substitutions preserve the intended win condition. The coach chooses which intent to activate.

Draft is considered in the context of the entire series. Compare the value of a choice now with the options it consumes or preserves on later maps. League-wide usage, team proficiency and the viability of a specific composition provide different evidence. Show the support and limits behind each material assessment.

### Meta and patches in preparation

The coach can inspect the supported draft range on a patch by role and composition archetype, then narrow it to their roster, opponent, side and series rules. Show the important picks, flexible slots, counters and execution conditions. If a patch changes a key mechanic, identify the draft branch, plan assumption or action window it affects.

When Riot releases a **major structural regime reset** (such as Season 2027 Patch `27.01` altering map, items, and champions), the system automatically opens a new regime era, marks pre-reset priors and models archival (`PRE_RESET_ARCHIVAL` / `MODEL_NOT_ADMITTED_NEW_REGIME`), and excludes pre-reset data from active defaults while leaving historical series and replays intact. Coaches retain explicit control over `from_patch` with a visible warning whenever a custom query crosses a reset boundary.

On patch release, distinguish the verified change from predictions about how drafts may shift. As eligible professional games accumulate, show observed changes with their sample and uncertainty. The plan assessment, draft and monitored map conditions use the same match patch and evidence cutoff. See [Meta and Patches](PRODUCT_SPECIFICATION.md#p11-meta-and-patches).

The patch comparison answers which choice should be reconsidered based on a verified mechanic, confirmed competitive evidence or a labeled early hypothesis. Coaches can inspect pick order and exposed matchups with their evidence cutoff and use conditional BO3 and BO5 paths to reserve options for later games. Later-map observations remain scoped to comparable games that were actually played.

### During a map

In replay, scrims or another authorized environment, new observations update state, forecasts, windows and plan applicability. Material deviations are tied to specific conditions: the opponent took another route, an objective setup prerequisite failed, or the team gained or lost a resource. Significance thresholds and notification policy require testing with a coach.

Estimates and conditions update automatically. A change in strategic intent becomes a proposed revision. The coach sees its reason, differences and consequences and activates the appropriate version. A recommendation whose grounds have disappeared does not remain active merely because it was previously accepted.

### Between maps

After a map's completion is confirmed, the system records its outcome, updates the available pool under the ruleset and prepares a review. Information available at the time, forecast, proposed action, human decision, observed execution and outcome are considered separately.

Earlier maps become evidence for the next decision within the available inter-game cutoff. A new observation refines a hypothesis with small-sample uncertainty; one map does not turn an uncertain tendency into a fact. The system proposes new series/map plan revisions, retains previous versions and identifies the evidence that caused the changes.

### After the series

Coach and analyst examine which conditions were useful, which explanations were misleading and where data was missing. The review adds to the research backlog and available observations. Global models are updated separately under the protocol, rather than trained directly on a coach's rating of a single recommendation.

## 6. Modes and availability

The three user phases—preparation, observation/adaptation and review—use these modes:

| Mode | Purpose |
|---|---|
| PRE_MATCH | Preparation using history before the selected cutoff |
| DRAFT_SIMULATION | Manual or historical simulation and branch comparison |
| REPLAY | Reproducible analysis of an authorized historical stream |
| SCRIM | Training analysis with verified rights and permissions |
| DELAYED_ANALYSIS | Analysis of explicitly delayed state |
| AUTHORIZED_LIVE | Current-stream analysis within verified conditions |
| BETWEEN_GAMES | Transfer confirmed map experience to the next-map context |
| POST_MATCH | Final review of a map or series |

Full live/scrim capabilities belong to the vision. Their actual availability depends on source, rights, visibility and usage conditions. The competition demonstration uses explicitly labeled draft and replay, a choice of a demonstrable route. Shared mode rules are in [COMPETITIVE_INTEGRITY.md](COMPETITIVE_INTEGRITY.md).

## 7. Optimization objective and knowledge limits

For a multi-map match, the primary competitive objective is series victory subject to plan feasibility; an individual map is evaluated in that context. In a single-map format those objectives coincide. Kills, kill differential, combined kills by both teams, resource trades and objectives are different features or prediction targets. They must not be conflated or mechanically substituted for victory. A higher expected total kill count does not by itself justify a better strategy.

The system aims to broaden coverage of relevant observable and authorized signals. It does not promise knowledge of player intentions, unobserved cooldowns, hidden positions or future decisions. Gaps, delays and perspective limits are part of state and output.

Historical correlations can support hypotheses and model comparisons. They do not establish intervention effects. Event probability, estimation confidence and an action's causal effectiveness are displayed separately. Insufficient support can lead to a descriptive result or no recommendation.

Kairon Rift is designed as a standalone coaching platform for finding and comparing paths to victory under available information and constraints. Each feature, model and proposed action is evaluated against that objective; a design specification does not establish implementation or test results.

## 8. Product experience and positioning

The coaching staff opens a shared series in a web browser. An analyst prepares evidence before the match. On a permitted scrim the coach sees which condition of the active plan changed, the last usable start and the available fallback. At map end, timestamped evidence opens directly in review. A coach can retain the plan or activate a revision. Windows, macOS and Linux staff devices use the same workspace. A private deployment may run inside the club for sensitive scrim material.

The main interface is a coach workspace with compact cards, a timeline and accessible evidence. The competition interface and repository documentation use English; owner discussions and separate working translations may use Russian. Full tablet usability matters for reviewing plans and making decisions. Agent chat can be an additional capability; core actions must be available directly in the interface.

Series context, map, mode, data time, perspective and active-plan version remain visible. The coach should understand what changed, why it needs attention and how much decision time remains without reconstructing relationships across disconnected screens.

[Games of Legends](https://gol.gg/esports/home/) presents professional-match statistics and analytical/meta tools; the page was reviewed on 2026-11-30. Kairon Rift emphasizes scenario ranges, sequential decisions and verifiable adaptation. This is positioning, not evidence of uniqueness, competitors' prevalence or the habits of most coaches.

## 9. How value is evaluated

| Property to evaluate | Example evidence | Current state |
|---|---|---|
| Decision quality | Trace a material choice, confirmation or revision to accurate, relevant and feasible evidence about the map or series | Not evaluated |
| Series continuity | Post-map changes trace back to evidence and a new plan revision | Specification requirement |
| Timeliness | Window accounts for preparation, freshness and cancellation when prerequisites change | Specification requirement |
| Draft correctness | Invalid action rejected under a verified ruleset | Requirement; target accepted-invalid-action count is 0 |
| Reproducibility | Source and context reproduce the metric used | Specification requirement |
| Predictive quality | Baseline, temporal holdout, calibration and coverage for the specified task | KR-GRID-01 v1 evaluated M01 on 297 maps from 107 series. The Elo comparison interval includes zero. Model admission remains open. [Research report](audits/GRID_STAGE01_RESEARCH.md) |
| Routine review effort | Time and manual searches needed to locate a comparable episode, collect its evidence and prepare a next-map proposal | Secondary measure. No measurement yet |
| Decision contribution versus usual preparation | Paired eligible decisions at the same cutoff, scored for improvement, regressions, evidence errors and justified abstention | H06 comparison pending |

Improving a model metric does not automatically improve the coach's decision or competitive outcome. Evidence is collected at the appropriate level: technical correctness, statistical validity, user usefulness and only then stronger claims.

Use [Research Protocol H06](RESEARCH_PROTOCOL.md#12-h06--decision-effectiveness-for-coaches) for the comparison and [Product Specification PA24–PA27](PRODUCT_SPECIFICATION.md#11-end-to-end-acceptance-scenarios) for mechanism acceptance. The timing criterion concerns an available action's window and preparation requirements.

## 10. Horizons and open decisions

The competition stage should demonstrate coherent adaptation through one fictional two-map scenario. For the eventual demonstration, connect the coach's prepared idea, two legal branches and one controlled patch impact to an activated plan, an action window and the next map. The full meta view and ongoing ingestion follow the bounded scenario. [HACKATHON_SCOPE.md](HACKATHON_SCOPE.md) defines demonstration readiness. [IMPLEMENTATION_ROADMAP.md](IMPLEMENTATION_ROADMAP.md) defines the implementation sequence.

Further development expands sources, event coverage, scenario depth and authorized live workflows in the same architecture. The long-term goal is reproducible research infrastructure in which new signals and methods strengthen the shared cycle without losing decision provenance.

Open decisions include the concrete demonstration series, data coverage, first supported ruleset, user access for evaluation, model rollout sequence, live/scrim conditions and permission to publish derivatives. These decisions refine implementation of the agreed vision rather than replace it with a smaller product.
