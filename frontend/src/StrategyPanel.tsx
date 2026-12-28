import { useEffect, useRef } from "react";
import type { CoachPlanEdits } from "../../contracts/generated/http";
import { scoutingSamples } from "./sampleSize";
import { NextReserves } from "./NextReserves";
import { LineupDecision } from "./LineupDecision";
import { Icon } from "./Icons";
import type { WorkspaceSnapshot } from "./types";
import { Badge, Button, EmptyPanel } from "./WorkspaceUi";

export function StrategyPanel({
  state,
  disabled,
  canActivate = true,
  edits, onEdit, loadId,
  onActivate,
  onDraft,
  onReplay,
}: {
  state: WorkspaceSnapshot;
  disabled: boolean;
  canActivate?: boolean;
  edits: CoachPlanEdits | null;
  onEdit: (edits: CoachPlanEdits | null) => void;
  loadId: number;
  onActivate: () => void;
  onDraft: () => void;
  onReplay: () => void;
}) {
  const plan = state.plan;
  const first = useRef<HTMLInputElement>(null);
  const editing = !!edits && (state.stage === "PLAN" || state.stage === "DRAFT");
  useEffect(() => {
    if (editing) {
      first.current?.focus({ preventScroll: true });
      first.current?.scrollIntoView({ block: "center" });
    }
  }, [editing, loadId]);
  const invalid = edits && [edits.series_intent, edits.win_condition, ...edits.map_objectives, edits.fallback_plan]
    .some(line => !line.trim());
  const editor = editing && <section className="panel planning-panel" aria-label="Edit map plan">
    <h2>Review map plan</h2>
    <p className="kr-intent-notice">Unsaved · Activate after draft lock to save a new revision. Check timing manually.</p>
    <fieldset className="plan-fields" disabled={disabled || !canActivate}>
      <legend className="sr-only">Map plan</legend>
      <label className="planning-field">Series intent
        <input ref={first} name="series_intent" required maxLength={280} value={edits.series_intent}
          onChange={e => onEdit({ ...edits, series_intent: e.target.value })} />
      </label>
      <label className="planning-field">Win condition
        <input name="win_condition" required maxLength={220} value={edits.win_condition}
          onChange={e => onEdit({ ...edits, win_condition: e.target.value })} />
      </label>
      {edits.map_objectives.map((line, i) => <label key={i} className="planning-field">Map objective {i + 1}
        <input name="map_objectives" required maxLength={160} value={line}
          onChange={e => {
            const objectives = structuredClone(edits.map_objectives);
            objectives[i] = e.target.value;
            onEdit({ ...edits, map_objectives: objectives });
          }} />
      </label>)}
      <label className="planning-field">Fallback
        <input name="fallback_plan" required maxLength={220} value={edits.fallback_plan}
          onChange={e => onEdit({ ...edits, fallback_plan: e.target.value })} />
      </label>
    </fieldset>
    {invalid && <p role="status">Complete every field before activation.</p>}
    <Button variant="secondary" disabled={disabled} onClick={() => onEdit(null)}>Discard edits</Button>
  </section>;
  if (!plan && editing) return <>{editor}<Button onClick={onDraft}>Complete the draft</Button></>;
  if (!plan)
    return (
      <section className="panel">
        <EmptyPanel icon="plan" title="Your plan starts with the draft">
          Lock a legal composition to create the first proposed plan.
          {state.series.origin === "MANUAL" ? " Activate it to open the manual log." : " Review and activate it before starting replay."}
        </EmptyPanel>
        <div className="empty-action">
          <Button onClick={onDraft} variant="secondary" icon="arrow">
            Open Draft
          </Button>
        </div>
      </section>
    );
  const recordOnly = state.draft.locked && (state.readiness?.status === "POOL_CONFLICT" || state.readiness?.stale);
  const practice = state.readiness?.status !== "POOL_FITS";
  const active = plan.lifecycle === "ACTIVE";
  const activationBlocked = state.draft.locked && !canActivate;
  const planFallback = plan.scenario_options.join(" ");
  const currentFallback = state.stage === "REPLAY" ? state.timing_window?.fallback ?? plan.scenario_options.at(-1) : null;
  const manual = state.series.origin === "MANUAL";
  return (
    <>{editor}<section tabIndex={-1} className="panel strategy-panel">
      <header className="strategy-heading">
        <div>
          <div className="strategy-status">
            <span className="section-kicker">MAP {state.series.game_no} · PLAN V{plan.plan_version}</span>
            <Badge tone={active ? "positive" : "warning"} dot>
              {active ? "Coach activated" : "Proposed revision"}
            </Badge>
          </div>
          <h2>{editing && !recordOnly ? "Activate your reviewed edits" : plan.title}</h2>
        </div>
        {recordOnly ? (
          state.replay ? <Button onClick={onReplay}>Open recorded map</Button> :
            <Button onClick={onActivate} disabled={disabled || activationBlocked}>Record only</Button>
        ) : active ? (
          <Button onClick={onReplay} icon="arrow">
            {manual ? "Open Map Log" : "Open Replay"}
          </Button>
        ) : (
          <Button
            onClick={state.draft.locked ? onActivate : onDraft}
            disabled={disabled || activationBlocked || Boolean(editing && invalid)}
            title={activationBlocked ? "Coach authority required" : undefined}
            icon={state.draft.locked ? "check" : "arrow"}
          >
            {state.draft.locked ? "Activate plan" : "Complete the draft"}
          </Button>
        )}
      </header>
      {recordOnly ? <p>Record the match result without approving this draft. Team actions are unavailable.</p> :
        !active && <p className="strategy-notice">
          {state.draft.locked ? <>
            <span>Proposed plan awaits activation.</span>{" "}
            {practice && <strong>Practice only · no confirmed starting five. </strong>}
          </> : "Lock the draft before activating this revision. "}
          {state.active_series_plan && <>Series intent v{state.active_series_plan.plan_version} stays active until you activate this revision.</>}
        </p>}
      {activationBlocked && !active && <span className="role-authority-hint">Coach authority required</span>}
      <LineupDecision state={state} />
      <section className="strategy-core">
        {editing && <strong>Original proposal · Before edits</strong>}
        <div className="strategy-intent">
          <h3 className="section-kicker">Series intent</h3>
          <p>{plan.series_intent}</p>
        </div>
        {state.stage === "REPLAY" && <div className="strategy-current">
          <h3>Current team decision · {disabled ? "Paused" : state.timing_window?.status ?? "Manual check"}</h3>
          <p>{disabled ? "Refresh before acting." : state.timing_window?.status_reason ?? "No automatic action is scheduled."}</p>
          {currentFallback && <p>Fallback · {currentFallback}</p>}
        </div>}
        <h3>Map objectives</h3>
        <ol className="objective-list">
          {plan.map_objectives.map((objective, index) => (
            <li key={index}>
              <span>{String(index + 1).padStart(2, "0")}</span>
              <p>{objective}</p>
            </li>
          ))}
        </ol>
        {(state.assessment?.selected_branch_id || plan.author_kind === "HUMAN") && <>
          {planFallback && planFallback !== currentFallback &&
            <><h3>Fallback</h3><p>{planFallback}</p></>}
          <details className="planning-details"><summary>Selected draft, conditions and sources</summary>
            <ul>{[...plan.constraints, ...plan.assumptions].map(line => <li key={line}>{line.includes("(as of ") ? scoutingSamples(line) : line}</li>)}</ul>
            <p>Sources · {plan.evidence_ids.join(", ")}</p>
          </details>
        </>}
      </section>
      <NextReserves state={state} />
      <details className="planning-details">
        <summary>Plan history &amp; authority rules</summary>
        <h3>{plan.parent_version === null ? "Proposed opening" : "Plan revision"}</h3>
        <p className="revision-line">{plan.parent_version === null ? "Initial version" : `Previous v${plan.parent_version} → ${plan.lifecycle.toLowerCase()} v${plan.plan_version}`}</p>
        <div className="reason-block">
          <Icon name="branch" size={20} />
          <p>{plan.change_reason}</p>
        </div>
        <h3>Activation &amp; authority</h3>
        <p className="body-muted">
          {manual ? "Staff record observations and results manually. " :
            "Replay observations can open or close an action window. "}
          A proposed change of intent always needs your activation.
        </p>
      </details>
    </section></>
  );
}
