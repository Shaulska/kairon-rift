import { useConfirmation } from "./ConfirmDialog";
import { useObjectiveClocks } from "./useObjectiveClocks";
import { RoleMark } from "./RoleMark";
import { BranchCheck, LineupAction, NextReserves } from "./NextReserves";
import { LineupDecision } from "./LineupDecision";
import { useEffect, useRef, useId, useState, type FormEvent } from "react";
import { Badge } from "./WorkspaceUi";
import { ChampionChip, ChampionDetails, ChampionPortrait, DraftSlot, useChampionDisplay } from "./Champion";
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

const strategyFields = ["objective", "win_condition", "priority", "fallback"] as const;
const strategies = (grubs?: string) => [
  {
    name: "Preserve Game 3 pool",
    objective: "Keep a resilient lane response open for the next map",
    win_condition: "Protect flex pool while contesting priority objectives",
    priority: "Trade early vision rather than forcing unfavorable skirmishes",
    fallback: "Concede neutral setup and accelerate cross-map waves",
  },
  {
    name: grubs ? `${Number(grubs.slice(0, 2))}m Grubs & Mid-Jgl` : "Early Grubs & Mid-Jgl",
    objective: `Control early topside tempo and ${grubs ? grubs + " " : ""}Void Grubs`,
    win_condition: "Push mid wave first to unlock jungle river entry",
    priority: "Fight 3v3 around Grubs only with mid priority",
    fallback: "Trade Voidgrubs for bot lane plates and dragon control",
  },
  {
    name: "Bot Dragon Stack",
    objective: "Build early Dragon stack through bot-lane priority",
    win_condition: "Crash bot waves on spawn timers for river vision",
    priority: "Secure first two Dragons with support roam timing",
    fallback: "Cross-map Herald or top tower plates if bot loses push",
  },
  {
    name: "Front-to-Back Scaling",
    objective: "Reach two-item teamfight spikes without early deficits",
    win_condition: "Protect carry farm and control neutral choke vision",
    priority: "Avoid low-odds pre-14m skirmishes; fight on item spikes",
    fallback: "Give outer objectives cleanly to preserve wave states",
  },
  {
    name: "1-3-1 Side Split",
    objective: "Stretch the map with side-lane pressure and Teleport",
    win_condition: "Hold mid wave safely while side lanes force responses",
    priority: "Pull two enemies to side lane before starting Baron",
    fallback: "Collapse mid immediately if enemy engages 4v5",
  },
];

function intentValue(intent: Intent, field: keyof Intent, display: ReturnType<typeof useChampionDisplay>) {
  if (field === "required_pick" || field === "flexible_pick") return display.chip(intent[field]);
  if (field === "pick_order") return intent.pick_order === "FIRST" ? "First team pick" : "Second team pick";
  if (field === "window") return intent.window === "RIVER_09" ? "09:00 river preparation" : "Manual reassessment";
  return display.text(intent[field]);
}

function IntentEvidence({ intent, display }: { intent: Intent; display: ReturnType<typeof useChampionDisplay> }) {
  return <dl className="context-grid">
    {(Object.keys(intentFields) as (keyof Intent)[]).map(field => <div key={field}>
      <dt>{intentFields[field]}</dt><dd>{intentValue(intent, field, display)}</dd>
    </div>)}
  </dl>;
}

function IntentForm({ state, disabled, submit, intentDraft = {}, setIntentDraft }: Props & { disabled: boolean; submit: (fields: Record<string, unknown>) => void }) {
  const clocks = useObjectiveClocks(state.context.patch_id);
  const rehearsal = state.series.fixture_id === "practice-cloud9-g2" && state.series.game_no === 2;
  const { chip } = useChampionDisplay(state);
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
      <div className="kr-presets" role="group" aria-label="Quick strategy presets">
        <strong>Quick strategy presets</strong>
        {strategies(clocks.VOIDGRUBS).map(strategy => <button type="button" key={strategy.name}
          aria-pressed={strategyFields.every(key => previous[key] === strategy[key])}
          onClick={event => {
            const form = event.currentTarget.form!;
            for (const key of strategyFields) {
              const input = form.elements.namedItem(key) as HTMLInputElement;
              input.value = strategy[key];
            }
            remember(form);
          }}>{strategy.name}</button>)}
      </div>
      {Object.keys(intentDraft).length > 0 && <p className="kr-intent-notice" role="status">Unsaved plan · Kept while switching views on this map. Compare to save.</p>}
      {!state.synthetic && !rehearsal && <button type="button" className="dw-control" onClick={event => {
        const form = event.currentTarget.form!;
        for (const key of strategyFields) {
          const input = form.elements.namedItem(key) as HTMLInputElement;
          if (!input.value.trim()) input.value = key === "objective" ? "Keep a second option for the next draft" : example[key];
        }
        remember(form);
      }}>Fill blank fields with a river setup example</button>}
      {strategyFields.map(key => <label className="planning-field" key={key}>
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
    <div className="kr-path-actions">
      <button type="submit" className="button button-primary" disabled={disabled}>Compare legal branches</button>
      {previous.required_pick !== previous.flexible_pick &&
        [previous.required_pick, previous.flexible_pick].every(id => available.some(c => c.champion_id === id)) &&
        <small className="champ-row">Check {chip(previous.required_pick)} vs {chip(previous.flexible_pick)} · No turns committed</small>}
    </div>
  </form>;
}

export function PlanAssessment({
  state,
  intentDraft, setIntentDraft,
  disabled,
  canAssess: canAssessRole = true,
  canSelectBranch = true,
  submit,
  nameFor,
}: Props & {
  disabled: boolean;
  canAssess?: boolean;
  canSelectBranch?: boolean;
  submit: (fields: Record<string, unknown>) => void;
  nameFor: (id: string) => string;
}) {
  const confirm = useConfirmation();
  const assessment = state.assessment;
  const display = useChampionDisplay(state, !!assessment || state.series.fixture_id === "practice-cloud9-g2");
  const { images: portraits, name: championFor, text, chip, chips } = display;
  const [reset, setReset] = useState(0);
  const intentEditor = useRef<HTMLDetailsElement>(null);
  function editTargets() {
    const details = intentEditor.current;
    if (!details) return;
    details.open = true;
    details.querySelector<HTMLSelectElement>('[name="required_pick"]')?.focus({preventScroll:true});
    details.scrollIntoView({block:"start"});
  }
  const comparisonStart = useRef<HTMLHeadingElement>(null);
  const comparing = !!assessment && !assessment.manual_draft && !state.draft.actions.length;
  useEffect(() => {
    if (comparing && comparisonStart.current) {
      comparisonStart.current.focus({preventScroll: true});
      comparisonStart.current.scrollIntoView({block: "start"});
    }
  }, [comparing]);
  useEffect(() => {
    if (comparing && intentDraft?.shortlist) editTargets();
  }, [comparing, intentDraft?.shortlist]);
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
    <div className="kr-compare-heading">
      <h2 className="kr-compare-start" id="kr-coach-intent" tabIndex={-1}>Assess a series plan</h2>
      <span className="section-kicker">Map {state.series.game_no} · Before the draft</span>
    </div>
    {state.series.fixture_id === "practice-cloud9-g2" && !state.roster && <div className="kr-path-actions">
      <LineupAction state={state} /><span>Fictional TOP · Kira starts. Bram covers {chip("Rumble")} and {chip("Jayce")}.</span>
    </div>}
    <p className="body-muted">Compare a required pick and a substitute for {nameFor(state.context.perspective.team_id ?? state.series.teams[0].team_id)} before locking the draft.</p>
    {!canAssessRole && <p className="role-authority-hint">Coach or Analyst role required to submit plan assessments.</p>}
    <IntentForm {...{ state, intentDraft, setIntentDraft, disabled: assessDisabled, submit, championFor }} />
  </section>;

  const { tendency, patch, playbook_review: review } = assessment;
  const flexible = assessment.intent.flexible_pick;
  const stale = review && lineupChanged(state, review);
  const outdated = assessment.assessment_stale || assessment.branches.some(b => b.readiness?.stale);
  const fit = (id: string) => id === "primary" ? review?.roster_fit : review?.reserve_fit;
  const comparison = <section className="panel planning-panel kr-comparison" aria-label="Legal draft branches">
    <div className="kr-compare-heading">
      <div>
        <p className="section-kicker">Map {assessment.game_no} · {state.synthetic ? "Fictional assessment" : "Hypothetical choices"}</p>
        <h2 className="kr-compare-start" id="kr-coach-intent" ref={comparisonStart} tabIndex={-1}>Compare draft branches</h2>
        <p className="assessment-objective">{text(assessment.intent.objective)}</p>
      </div>
      {canAssess && <div className="kr-path-actions">
        {!state.synthetic && <>
          <LineupAction state={state} />
          {outdated && !review && <button type="button" className="button button-primary" disabled={assessDisabled}
            onClick={() => submit({operation:"ASSESS", intent:assessment.intent})}>Reassess with current five</button>}
          <button type="button" className="dw-control" onClick={editTargets}>Edit targets</button>
        </>}
        <button type="button" className="button button-secondary" disabled={assessDisabled}
          title={!canAssessRole ? "Coach or Analyst role required" : undefined}
          onClick={() => submit({ operation: "MANUAL_DRAFT" })}>Return to manual draft</button>
      </div>}
    </div>
    {canAssess && !state.synthetic && Object.keys(intentDraft ?? {}).length > 0 &&
      <p role="status">Unsaved edits · Compare again or
        {" "}<button type="button" className="dw-control" onClick={() => { setIntentDraft?.({}); setReset(n => n+1); }}>Discard edits</button></p>}
    {review && <SubmittedLineup {...{ state, assessment, review, championFor }} />}
    {state.synthetic && <p className="body-muted">{assessment.author_kind === "HUMAN" ? "Submitted for coach review" : "Proposed from the confirmed map"}</p>}
    {canAssess && !state.synthetic && <>
      {outdated ? <p role="status">{review ? "Lineup changed · Resend the blueprint from Playbook to preserve assigned roles." :
        "Previous simulation · Refresh both paths before lock."}</p> :
        <NextReserves state={state} branches={assessment.branches}/>}
      <BranchCheck state={state} />
    </>}
    {canAssess && <p className="kr-lock-note">Choosing a branch locks all 20 picks and bans. Activate the plan separately.</p>}
    {!state.roster && !state.synthetic && <p className="kr-warning">Practice · No confirmed five. Verify role coverage before using either option.</p>}
    <div className="plan-columns">{assessment.branches.map(branch =>
      <article key={branch.branch_id} className="plan-branch" aria-label={text(branch.label)}>
        <div className="kr-pick-heading">
          <DraftSlot imagePath={portraits[branch.pick_id]} name={championFor(branch.pick_id)}
            label={branch.branch_id === assessment.selected_branch_id ? "Chosen draft" : "Hypothetical draft"}
            fallbackLabel={state.synthetic ? "Fictional champion" : "Portrait unavailable"} compact />
          <h3>{text(branch.label)}</h3>
        </div>
        {branch.next_pool.length > 0 && <strong className="kr-pool-impact">
          {branch.next_pool.includes(flexible) ? "Keeps " : "Spends "}
          {state.synthetic ? <ChampionChip name={flexible} fallbackLabel="Fictional champion" /> : chip(flexible)}
          {branch.next_pool.includes(flexible) ? ` if Game ${assessment.game_no + 1} is reached.` : " on this map."}</strong>}
        {(state.synthetic || state.roster) && <LineupDecision state={state} fit={branch.readiness ?? null} />}
        {review && <p>Role pools at submission · {stale ? "STALE" : fit(branch.branch_id) ?? "UNVERIFIED"}</p>}
        {review && !stale && fit(branch.branch_id) === "MISMATCH" &&
          <p>Outside the confirmed players’ pools. Revise the lineup or record the draft manually.</p>}
        {assessment.intent.window === "RIVER_09" && branch.pick_id === patch.champion_id && <p>{patch.change}</p>}
        {canAssess && (
          <>
            <button
              type="button"
              className="button button-primary"
              disabled={selectDisabled || Boolean(Object.keys(intentDraft ?? {}).length) || outdated || Boolean(stale) || !branch.readiness || branch.readiness.stale ||
                branch.readiness.status === "POOL_CONFLICT" || fit(branch.branch_id) === "MISMATCH"}
              title={!canSelectBranch ? "Coach authority required" : undefined}
              onClick={async () => {
                const ban = branch.actions.find(a => a.kind === "BAN" && a.champion_id === assessment.intent.required_pick);
                const players = state.roster?.players.filter(p => state.roster?.lineups.some(l =>
                  l.game_no === assessment.game_no && l.starter_ids.includes(p.player_id)));
                const message = [
                  "Game " + assessment.game_no + " · Lock " + championFor(branch.pick_id) + " and all 20 turns?",
                  ban && nameFor(ban.acting_team_id) + " bans " + championFor(ban.champion_id),
                  players?.map(p => p.display_name || p.player_id).join(" · ") || "Practice only · Starters unverified",
                  "Draft corrections will close. Activate the plan separately."
                ].filter(Boolean).join("\n");
                if (state.synthetic || await confirm(message, "Lock branch")) {
                  submit({ operation: "SELECT", branch_id: branch.branch_id });
                }
              }}
            >
              {state.synthetic ? "Lock all 20 actions" : "Lock " + championFor(branch.pick_id) + " · 20 actions"}
            </button>
            {!canSelectBranch && <p className="role-authority-hint">Coach authority required</p>}
          </>
        )}
        {!state.synthetic && branch.next_pool.length > 0 && <details className="kr-spent"><summary>Inspect all ten simulated picks</summary>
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
          {branch.assignments && <ChampionDetails summary="Role coverage and sources">
            {() => state.series.teams.map(team => <div className="kr-branch-roles" key={team.team_id}>
              <b>{team.name}</b>
              {branch.assignments?.[team.team_id]?.map(slot => <p key={slot.role}>
                <span className="kr-role-pair">
                  {slot.basis === "UNVERIFIED" ? "Open role · rules-only placeholder" : <RoleMark lane={slot.role} />}
                  {chip(slot.champion_id, "sm")}
                </span>
                <Badge tone={slot.fixed ? "accent" : "muted"}>{slot.fixed ? "Plan pick" : "Simulated"}</Badge>
                {slot.outside_pool ? <Badge tone="warning">Outside starter pool</Badge>
                  : slot.basis === "STARTER" && <small>Starter pool</small>}
                {slot.basis === "EXAMPLE" && <small>Role example</small>}
                {slot.count > 0 && <small>Patch history {slot.count}/{slot.total}</small>}
              </p>)}
            </div>)}
          </ChampionDetails>}
        </details>}
        <ChampionDetails className="planning-details" summary="Draft order and next pool">{() => <>
          <p>{state.series.teams.reduce((label,team) => label.replaceAll(team.team_id,team.name), text(branch.assumption))}</p>
          <ol>{branch.actions.map((action, index) => <li key={index}>{nameFor(action.acting_team_id)} · {action.kind.toLowerCase()} · {chip(action.champion_id)}</li>)}</ol>
          {branch.next_pool.length > 0
            ? <><h4>Available to both teams if another map is reached ({branch.next_pool.length})</h4><p>{chips(branch.next_pool)}</p></>
            : <p>This is the final reachable map.</p>}
          <p>Evidence · {branch.evidence_ids.join(", ")}</p>
        </>}</ChampionDetails>
      </article>)}</div>
    <div className="assessment-evidence">
      <div><h3>Opponent opening bans</h3>
        <p>{state.attached_scouting_findings?.length && !state.synthetic
          ? "See the attached scouting observations. Both opening responses below are hypothetical."
          : state.series.teams.reduce((label,team) => label.replaceAll(team.team_id,team.name), text(tendency.finding))}</p>
      </div>
    </div>
    <p className="body-muted">Both responses are hypothetical. Pool coverage does not establish competitive strength.</p>
    <details className="planning-details"><summary>Scouting sample, filters and patch source</summary>
      <dl className="context-grid">
        <div><dt>Eligible sample</dt><dd>{tendency.filters.join(" · ")}</dd></div>
        <div><dt>Scouting source / cutoff</dt><dd>{tendency.source_id} · {tendency.cutoff}</dd></div>
        <div><dt>Rules / patch / side</dt><dd>{assessment.ruleset_id} · {assessment.patch_id} · {assessment.side}</dd></div>
        <div><dt>Fictional patch evidence</dt><dd>{patch.change} {patch.from_patch} → {patch.to_patch}</dd></div>
        <div><dt>Patch source / available at</dt><dd>{patch.source_id} · {patch.available_at}</dd></div>
      </dl>
      <p>{assessment.limitations.join(" ")}</p>
      <ul>{tendency.games.map(game => <li key={game.game_id}>{game.game_id} · {game.available_at} · Opening bans {game.opening_bans.length ? chips(game.opening_bans) : "None"}</li>)}</ul>
    </details>
    <details className="planning-details" ref={intentEditor}><summary>{canAssess ? "Edit submitted intent" : "Submitted coach intent"}</summary>
      {canAssess && review && <p>Submitting the basic intent below replaces the full playbook with a two-pick comparison. To retain all roles, revise and resend the blueprint from Playbook.</p>}
      {canAssess ? <IntentForm key={JSON.stringify(assessment.intent) + reset} {...{ state, intentDraft, setIntentDraft, disabled: assessDisabled, submit, championFor }} /> : <IntentEvidence intent={assessment.intent} display={display} />}
    </details>
  </section>;
  return canAssess ? comparison : <details className="panel planning-details"><summary>Submitted assessment for map {assessment.game_no}</summary>{comparison}</details>;
}

export function PlanRevisionComparison({ state }: Props) {
  const comparison = state.revision_comparison;
  const display = useChampionDisplay(state, !!comparison);
  const { chip, chips, text } = display;
  if (!comparison) return null;
  const prior = comparison.previous_intent, proposed = comparison.proposed_intent;
  const activated = state.series.game_no === comparison.game_no && state.plan?.lifecycle === "ACTIVE";
  const revisionLabel = activated ? "Activated revision" : "Proposed revision";
  const missingChanges = (["objective", "win_condition", "priority", "fallback", "window"] as const)
    .filter(field => prior[field] !== proposed[field] && !comparison.changes.some(change => change.field === field));
  return <section className="strategy-section planning-panel" aria-label="Plan revision comparison">
    <p className="section-kicker">Map {comparison.game_no} · {revisionLabel} · Based on activated plan v{comparison.prior_plan_version}</p>
    <h2>Between-map plan changes</h2>
    <p>Confirmed draft · {chip(comparison.previous_pick)} · {comparison.previous_branch_id === "primary" ? "Required pick" : "Substitute"}</p>
    <p>Confirmed evidence · {chip(comparison.previous_pick)} was picked and leaves both pools under Fearless.
      {" "}{comparison.spent_evidence_ids?.join(" · ")}</p>
    <div className="plan-columns">
      <div className="plan-branch"><h3>Previously activated intent</h3><p>{text(prior.objective)}</p><p>{text(prior.win_condition)}</p></div>
      <div className="plan-branch"><h3>{revisionLabel}</h3><p>{text(proposed.objective)}</p><p>{text(proposed.win_condition)}</p></div>
    </div>
    {missingChanges.map(field => <div key={field} className="change-row">
      <h3>{intentFields[field]}</h3>
      <dl className="plan-columns">
        <div><dt>Before</dt><dd>{intentValue(prior, field, display)}</dd></div>
        <div><dt>{revisionLabel}</dt><dd>{intentValue(proposed, field, display)}</dd></div>
      </dl>
    </div>)}
    {comparison.changes.map(change => <div key={change.field} className="change-row">
      <h3>{intentFields[change.field as keyof Intent] ?? change.field}</h3>
      <dl className="plan-columns">
        <div><dt>Before</dt><dd>{change.field === "required_pick" || change.field === "flexible_pick" ? chip(change.before) : text(change.before)}</dd></div>
        <div><dt>{revisionLabel}</dt><dd>{change.field === "required_pick" || change.field === "flexible_pick" ? chip(change.after) : text(change.after)}</dd></div>
      </dl>
      <p>{text(change.reason)}</p>
      {change.field === "flexible_pick" && change.basis !== "COACH_EDIT"
        ? <small>Available candidate · Verify role and roster fit before using this reserve.</small>
        : change.basis === "CONFIRMED_HISTORY"
        ? <small>Confirmed evidence · {change.evidence_ids.join(", ")}</small>
        : <small>Source · Coach edit</small>}
    </div>)}
    <details className="planning-details"><summary>Both intents and updated pool ({comparison.next_pool.length})</summary>
      <div className="plan-columns">
        <div><h3>Previously activated</h3><IntentEvidence intent={prior} display={display} /></div>
        <div><h3>{revisionLabel}</h3><IntentEvidence intent={proposed} display={display} /></div>
      </div>
      <h4>Eligible for both teams</h4><p>{chips(comparison.next_pool)}</p>
    </details>
  </section>;
}
