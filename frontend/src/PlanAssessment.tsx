import { LineupDecision } from "./LineupDecision";
import { useEffect, useRef, useId, useState, type FormEvent } from "react";
import { ChampionPortrait, DraftSlot, useCatalogPortraits } from "./Champion";
import type { WorkspaceSnapshot } from "./types";
import { lineupChanged, SubmittedLineup } from "./PlaybookHandoff";
import "./planning.css";

type Assessment = NonNullable<WorkspaceSnapshot["assessment"]>;
type Intent = Assessment["intent"];
type Props = {
  intentDraft?: Record<string,string>;
  setIntentDraft?: (fields: Record<string,string>) => void;
  state: WorkspaceSnapshot;
  championFor: (id: string) => string;
};
const intentFields = {
  objective: "Series objective",
  win_condition: "Win condition",
  priority: "Map priority",
  fallback: "Fallback plan",
  required_pick: "Required pick",
  flexible_pick: "Flexible pick",
  pick_order: "Pick order",
  window: "Action window",
} as const;

function intentValue(intent: Intent, field: keyof Intent, championFor: Props["championFor"]) {
  if (field === "required_pick" || field === "flexible_pick") return championFor(intent[field]);
  if (field === "pick_order") return intent.pick_order === "FIRST" ? "First team pick" : "Second team pick";
  if (field === "window") return intent.window === "RIVER_09" ? "09:00 river preparation" : "Manual reassessment";
  return intent[field];
}

function IntentEvidence({ intent, championFor }: { intent: Intent; championFor: Props["championFor"] }) {
  return <dl className="context-grid">
    {(Object.keys(intentFields) as (keyof Intent)[]).map(field => <div key={field}>
      <dt>{intentFields[field]}</dt><dd>{intentValue(intent, field, championFor)}</dd>
    </div>)}
  </dl>;
}

function IntentForm({ state, disabled, submit, intentDraft = {}, setIntentDraft }: Props & { disabled: boolean; submit: (fields: Record<string, unknown>) => void }) {
  const rehearsal = state.series.fixture_id === "practice-cloud9-g2" && state.series.game_no === 2;
  const example = {
    objective: "Keep a top lane response for Game 3",
    win_condition: "Reach river with mid and bot priority",
    priority: "Contest first dragon only with support",
    fallback: "Trade top vision if bot cannot move",
    required_pick: "Rumble", flexible_pick: "Jayce", pick_order: "FIRST", window: "MANUAL",
  };
  const {shortlist, ...edits} = intentDraft;
  const base = {...(state.assessment?.intent ?? state.revision_comparison?.proposed_intent ?? (rehearsal ? example : {})), ...edits} as Record<string,string>;
  const previous = shortlist ? {...base, required_pick:shortlist,
    flexible_pick:base.flexible_pick === shortlist ? base.required_pick : base.flexible_pick} : base;
  function remember(form: HTMLFormElement) {
    const values = Object.fromEntries(new FormData(form)) as Record<string,string>;
    setIntentDraft?.(values);
    return values;
  }
  const available = state.draft.pool.filter(champion => champion.available);
  const [pickError, setPickError] = useState(false);
  const errorId = useId();
  function assess(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const intent = Object.fromEntries(new FormData(event.currentTarget));
    if (intent.required_pick === intent.flexible_pick) {
      setPickError(true);
      const reserve = event.currentTarget.elements.namedItem("flexible_pick") as HTMLSelectElement;
      reserve.focus();
      return;
    }
    submit({ operation: "ASSESS", intent });
  }
  return <form onSubmit={assess} onChange={event => {
    remember(event.currentTarget);
    if (pickError) {
      const fields = new FormData(event.currentTarget);
      setPickError(fields.get("required_pick") === fields.get("flexible_pick"));
    }
  }}>
    <fieldset className="plan-fields" disabled={disabled}>
      <legend className="sr-only">Coach intent</legend>
      {Object.keys(intentDraft).length > 0 && <p className="kr-intent-notice" role="status">Unsaved plan · Kept while switching views on this map. Compare to save.</p>}
      {!state.synthetic && !rehearsal && <button type="button" className="dw-control" onClick={event => {
        const form = event.currentTarget.form!;
        for (const key of ["objective","win_condition","priority","fallback"] as const) {
          const input = form.elements.namedItem(key) as HTMLInputElement;
          if (!input.value.trim()) input.value = key === "objective" ? "Keep a second option for the next draft" : example[key];
        }
        remember(form);
      }}>Fill blank fields with a river setup example</button>}
      {(["objective", "win_condition", "priority", "fallback"] as const).map(key => <label className="planning-field" key={key}>
        {intentFields[key]}
        <input name={key} type="text" required maxLength={400} defaultValue={previous?.[key] ?? ""} />
      </label>)}
      {(["required_pick", "flexible_pick"] as const).map(key => <label className="planning-field" key={key}>
        {intentFields[key]}
        <select name={key} required aria-invalid={key === "flexible_pick" && pickError || undefined}
          aria-describedby={key === "flexible_pick" && pickError ? errorId : undefined} defaultValue={available.some(champion => champion.champion_id === previous?.[key]) ? previous?.[key] : ""}>
          <option value="" disabled>Choose a champion</option>
          {available.map(champion => <option key={champion.champion_id} value={champion.champion_id}>{champion.name}</option>)}
        </select>
        {key === "flexible_pick" && pickError && <span role="alert" id={errorId}>Choose a different flexible pick. This champion is already the required pick.</span>}
      </label>)}
      <label className="planning-field">Pick order
        <select name="pick_order" defaultValue={previous?.pick_order ?? "FIRST"}>
          <option value="FIRST">First team pick</option><option value="SECOND">Second team pick</option>
        </select>
      </label>
      <label className="planning-field">Action window
        <select name="window" defaultValue={previous?.window ?? "MANUAL"}>
          <option value="MANUAL">Manual reassessment</option><option value="RIVER_09">09:00 river preparation</option>
        </select>
      </label>
    </fieldset>
    <button type="submit" className="button button-primary" disabled={disabled}>Compare legal branches</button>
  </form>;
}

export function PlanAssessment({
  state,
  intentDraft, setIntentDraft,
  disabled,
  canAssess: canAssessRole = true,
  canSelectBranch = true,
  submit,
  championFor,
  nameFor,
}: Props & {
  disabled: boolean;
  canAssess?: boolean;
  canSelectBranch?: boolean;
  submit: (fields: Record<string, unknown>) => void;
  nameFor: (id: string) => string;
}) {
  const assessment = state.assessment;
  const portraits = useCatalogPortraits(!state.synthetic && !!assessment);
  const comparisonStart = useRef<HTMLHeadingElement>(null);
  const comparing = !!assessment && !assessment.manual_draft && !state.draft.actions.length;
  useEffect(() => {
    if (comparing && comparisonStart.current) {
      comparisonStart.current.focus({preventScroll: true});
      comparisonStart.current.scrollIntoView({block: "nearest"});
    }
  }, [comparing]);
  const canAssess = state.stage === "DRAFT" && !state.draft.actions.length;
  const assessDisabled = disabled || !canAssessRole;
  const selectDisabled = disabled || !canSelectBranch;
  if (!canAssess && !assessment) return null;
  if (!assessment && state.draft.selection?.missing_reason === "DRAFT_PRIORITY_UNRESOLVED") return (
    <section className="panel planning-panel" aria-label="Coach plan">
      <h2>Draft priority unknown</h2>
      <p>Comparing legal branches requires a confirmed draft order. Choose a rehearsal with an assigned first pick to compare plans.</p>
    </section>
  );
  if (!assessment || (assessment.manual_draft && canAssess)) return <section className="panel planning-panel" aria-label="Coach plan">
    <p className="section-kicker">Map {state.series.game_no} · Before the draft</p>
    <h2>Assess a series plan</h2>
    <p>Enter your intent for {nameFor(state.context.perspective.team_id ?? state.series.teams[0].team_id)}. Compare the required pick with a substitute before committing the draft.</p>
    {!canAssessRole && <p className="role-authority-hint">Coach or Analyst role required to submit plan assessments.</p>}
    <IntentForm {...{ state, intentDraft, setIntentDraft, disabled: assessDisabled, submit, championFor }} />
  </section>;

  const { tendency, patch, playbook_review: review } = assessment;
  const stale = review && lineupChanged(state, review);
  const fit = (id: string) => id === "primary" ? review?.roster_fit : review?.reserve_fit;
  const comparison = <section className="panel planning-panel" aria-label="Legal draft branches">
    <p className="section-kicker">Map {assessment.game_no} · {state.synthetic ? "Fictional assessment" : "Hypothetical choices"}</p>
    <h2 ref={comparisonStart} tabIndex={-1}>Compare draft branches</h2>
    <p className="assessment-objective">{assessment.intent.objective}</p>
    {review && <SubmittedLineup {...{ state, assessment, review, championFor }} />}
    {state.synthetic && <p className="body-muted">{assessment.author_kind === "HUMAN" ? "Submitted for coach review" : "Proposed from the confirmed map"}</p>}
    {canAssess && <div>
      <p>Choosing a branch locks all 20 picks and bans. Activate the plan separately after reviewing it.</p>
      <button type="button" className="button button-secondary" disabled={assessDisabled}
        title={!canAssessRole ? "Coach or Analyst role required" : undefined}
        onClick={() => submit({ operation: "MANUAL_DRAFT" })}>Return to manual draft</button>
    </div>}
    {!state.roster && !state.synthetic && <p className="kr-warning">Practice · No confirmed five. Verify role coverage before using either option.</p>}
    <div className="plan-columns">{assessment.branches.map(branch =>
      <article key={branch.branch_id} className="plan-branch" aria-label={branch.label}>
        <p className="section-kicker">{branch.branch_id === assessment.selected_branch_id ? "Chosen draft" : "Hypothetical draft"}</p>
        <h3>{branch.label}</h3>
        {(state.synthetic || state.roster) && <LineupDecision fit={branch.readiness} />}
        {review && <p>Role pools at submission · {stale ? "STALE" : fit(branch.branch_id) ?? "UNVERIFIED"}</p>}
        {review && !stale && fit(branch.branch_id) === "MISMATCH" &&
          <p>Outside the confirmed players’ pools. Revise the lineup or record the draft manually.</p>}
        <DraftSlot imagePath={portraits[branch.pick_id]} name={championFor(branch.pick_id)} label="Plan dependency" compact />
        {branch.next_pool.length > 0 && <strong>{branch.next_pool.includes(assessment.intent.flexible_pick)
          ? `Keeps ${assessment.intent.flexible_pick} available if another map is reached.`
          : `Spends ${assessment.intent.flexible_pick} on this map.`}</strong>}
        {!state.synthetic && branch.next_pool.length > 0 && <div className="kr-spent">
          <small>Out for both teams if Game {assessment.game_no + 1} is reached</small>
          {state.series.teams.map(team => {
            const spent = branch.actions.filter(a => a.kind === "PICK" && a.acting_team_id === team.team_id);
            return <div key={team.team_id}>
              <b>{team.name}</b>
              <span>{spent.map(a => {
                const name = championFor(a.champion_id);
                const differs = assessment.branches.some(other => other.next_pool.includes(a.champion_id));
                return <span key={a.champion_id} className={differs ? "kr-only" : ""} title={name}>
                  <ChampionPortrait name={name} imagePath={portraits[a.champion_id]} fallbackLabel="Unavailable portrait" compact />
                  <span className="sr-only">{name}</span>
                </span>;
              })}</span>
            </div>;
          })}
          <small>Outlined picks stay open on the other path. Other picks are hypothetical.</small>
          {branch.assignments && <details>
            <summary>Role coverage and sources</summary>
            {state.series.teams.map(team => <div className="kr-branch-roles" key={team.team_id}>
              <b>{team.name}</b>
              {branch.assignments?.[team.team_id]?.map(slot => <p key={slot.role}>
                {slot.basis === "UNVERIFIED" ? "Open role · rules-only placeholder" : slot.role}
                {" · "}{championFor(slot.champion_id)} · {slot.fixed ? "Plan pick" : "Simulated"}
                {slot.outside_pool ? " · Outside starter pool" : slot.basis === "STARTER" ? " · Starter pool" : ""}
                {slot.basis === "EXAMPLE" && " · Role example"}
                {slot.count > 0 && " · Patch history " + slot.count + "/" + slot.total}
              </p>)}
            </div>)}
          </details>}
        </div>}
        {assessment.intent.window === "RIVER_09" && branch.pick_id === patch.champion_id && <p>{patch.change}</p>}
        <p>{state.series.teams.reduce((text,team) => text.replaceAll(team.team_id,team.name),branch.assumption)}</p>
        <details className="planning-details"><summary>Draft order and next pool</summary>
          <ol>{branch.actions.map((action, index) => <li key={index}>{nameFor(action.acting_team_id)} · {action.kind.toLowerCase()} · {championFor(action.champion_id)}</li>)}</ol>
          {branch.next_pool.length > 0
            ? <><h4>Available to both teams if another map is reached ({branch.next_pool.length})</h4><p>{branch.next_pool.map(championFor).join(", ")}</p></>
            : <p>This is the final reachable map.</p>}
          <p>Evidence · {branch.evidence_ids.join(", ")}</p>
        </details>
        {canAssess && (
          <>
            <button
              type="button"
              className="button button-secondary"
              disabled={selectDisabled || Boolean(stale) || !branch.readiness || branch.readiness.stale ||
                branch.readiness.status === "POOL_CONFLICT" || fit(branch.branch_id) === "MISMATCH"}
              title={!canSelectBranch ? "Coach authority required" : undefined}
              onClick={() => {
                if (state.synthetic || window.confirm("Lock all 20 turns? This closes draft corrections. Plan activation remains separate.")) {
                  submit({ operation: "SELECT", branch_id: branch.branch_id });
                }
              }}
            >
              Lock all 20 actions
            </button>
            {!canSelectBranch && <p className="role-authority-hint">Coach authority required</p>}
          </>
        )}
      </article>)}</div>
    <div className="assessment-evidence">
      <div><h3>Opponent opening bans</h3>
        <p>{state.attached_scouting_findings?.length && !state.synthetic
          ? "See the linked observations above. Both opening responses below are hypothetical."
          : state.series.teams.reduce((text,team) => text.replaceAll(team.team_id,team.name),tendency.finding)}</p>
      </div>
    </div>
    <p className="body-muted">Both branches assume an opponent response. Role fit and competitive strength are unknown.</p>
    <details className="planning-details"><summary>Scouting sample, filters and patch source</summary>
      <dl className="context-grid">
        <div><dt>Eligible sample</dt><dd>{tendency.filters.join(" · ")}</dd></div>
        <div><dt>Scouting source / cutoff</dt><dd>{tendency.source_id} · {tendency.cutoff}</dd></div>
        <div><dt>Rules / patch / side</dt><dd>{assessment.ruleset_id} · {assessment.patch_id} · {assessment.side}</dd></div>
        <div><dt>Fictional patch evidence</dt><dd>{patch.change} {patch.from_patch} → {patch.to_patch}</dd></div>
        <div><dt>Patch source / available at</dt><dd>{patch.source_id} · {patch.available_at}</dd></div>
      </dl>
      <p>{assessment.limitations.join(" ")}</p>
      <ul>{tendency.games.map(game => <li key={game.game_id}>{game.game_id} · {game.available_at} · Opening bans {game.opening_bans.map(championFor).join(", ") || "None"}</li>)}</ul>
    </details>
    <details className="planning-details"><summary>{canAssess ? "Edit submitted intent" : "Submitted coach intent"}</summary>
      {canAssess && review && <p>Submitting the basic intent below replaces the full playbook with a two-pick comparison. To retain all roles, revise and resend the blueprint from Playbook.</p>}
      {canAssess ? <IntentForm {...{ state, disabled: assessDisabled, submit, championFor }} /> : <IntentEvidence intent={assessment.intent} championFor={championFor} />}
    </details>
  </section>;
  return canAssess ? comparison : <details className="panel planning-details"><summary>Submitted assessment for map {assessment.game_no}</summary>{comparison}</details>;
}

export function PlanRevisionComparison({ state, championFor }: Props) {
  const comparison = state.revision_comparison;
  if (!comparison) return null;
  const prior = comparison.previous_intent, proposed = comparison.proposed_intent;
  const activated = state.series.game_no === comparison.game_no && state.plan?.lifecycle === "ACTIVE";
  const revisionLabel = activated ? "Activated revision" : "Proposed revision";
  const missingChanges = (["objective", "win_condition", "priority", "fallback", "window"] as const)
    .filter(field => prior[field] !== proposed[field] && !comparison.changes.some(change => change.field === field));
  return <section className="strategy-section planning-panel" aria-label="Plan revision comparison">
    <p className="section-kicker">Map {comparison.game_no} · {revisionLabel} · Based on activated plan v{comparison.prior_plan_version}</p>
    <h2>Between-map plan changes</h2>
    <p>Confirmed draft · {championFor(comparison.previous_pick)} · {comparison.previous_branch_id === "primary" ? "Required pick" : "Substitute"}</p>
    <p>Confirmed evidence · {comparison.previous_pick} was picked and leaves both pools under Fearless.
      {" "}{comparison.spent_evidence_ids?.join(" · ")}</p>
    <div className="plan-columns">
      <div className="plan-branch"><h3>Previously activated intent</h3><p>{prior.objective}</p><p>{prior.win_condition}</p></div>
      <div className="plan-branch"><h3>{revisionLabel}</h3><p>{proposed.objective}</p><p>{proposed.win_condition}</p></div>
    </div>
    {missingChanges.map(field => <div key={field} className="change-row">
      <h3>{intentFields[field]}</h3>
      <dl className="plan-columns">
        <div><dt>Before</dt><dd>{intentValue(prior, field, championFor)}</dd></div>
        <div><dt>{revisionLabel}</dt><dd>{intentValue(proposed, field, championFor)}</dd></div>
      </dl>
    </div>)}
    {comparison.changes.map(change => <div key={change.field} className="change-row">
      <h3>{intentFields[change.field as keyof Intent] ?? change.field}</h3>
      <dl className="plan-columns">
        <div><dt>Before</dt><dd>{change.before}</dd></div>
        <div><dt>{revisionLabel}</dt><dd>{change.after}</dd></div>
      </dl>
      <p>{change.reason}</p>
      {change.field === "flexible_pick" && change.basis !== "COACH_EDIT"
        ? <small>Available candidate · Verify role and roster fit before using this reserve.</small>
        : change.basis === "CONFIRMED_HISTORY"
        ? <small>Confirmed evidence · {change.evidence_ids.join(", ")}</small>
        : <small>Source · Coach edit</small>}
    </div>)}
    <details className="planning-details"><summary>Both intents and updated pool ({comparison.next_pool.length})</summary>
      <div className="plan-columns">
        <div><h3>Previously activated</h3><IntentEvidence intent={prior} championFor={championFor} /></div>
        <div><h3>{revisionLabel}</h3><IntentEvidence intent={proposed} championFor={championFor} /></div>
      </div>
      <h4>Eligible for both teams</h4><p>{comparison.next_pool.map(championFor).join(", ")}</p>
    </details>
  </section>;
}
