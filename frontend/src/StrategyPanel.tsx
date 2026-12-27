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
  onActivate,
  onDraft,
  onReplay,
}: {
  state: WorkspaceSnapshot;
  disabled: boolean;
  canActivate?: boolean;
  onActivate: () => void;
  onDraft: () => void;
  onReplay: () => void;
}) {
  const plan = state.plan;
  if (!plan)
    return (
      <section className="panel">
        <EmptyPanel icon="plan" title="Your plan starts with the draft">
          Lock a legal composition to create the first proposed plan.
          {state.series.origin === "MANUAL" ? " Activate it to open the manual log." : " Review and activate it before starting replay."}
        </EmptyPanel>
        <div className="empty-action">
          <Button onClick={onDraft} variant="secondary" icon="arrow">
            Open draft workspace
          </Button>
        </div>
      </section>
    );
  const recordOnly = state.draft.locked && (state.readiness?.status === "POOL_CONFLICT" || state.readiness?.stale);
  const practice = state.readiness?.status !== "POOL_FITS";
  const active = plan.lifecycle === "ACTIVE";
  const activationBlocked = state.draft.locked && !canActivate;
  return (
    <section tabIndex={-1} className="panel strategy-panel">
      <div className="panel-heading">
        <div>
          <div className="section-kicker">
            MAP {state.series.game_no} · PLAN V{plan.plan_version}
          </div>
          <h2>{plan.title}</h2>
        </div>
        <Badge tone={active ? "positive" : "warning"} dot>
          {active ? "Coach activated" : "Proposed revision"}
        </Badge>
      </div>
      <LineupDecision state={state} />
      <NextReserves state={state} />
      {state.stage === "REPLAY" && <section className="strategy-section">
        <h3>Current team decision · {disabled ? "Paused" : state.timing_window?.status ?? "Manual check"}</h3>
        <p>{disabled ? "Refresh before acting." : state.timing_window?.status_reason ?? "No automatic action is scheduled."}</p>
        <p>Fallback · {state.timing_window?.fallback ?? plan.scenario_options.at(-1)}</p>
      </section>}
      <div className="strategy-intent">
        <span className="section-kicker">SERIES INTENT</span>
        <p>{plan.series_intent}</p>
      </div>
      <div className="strategy-section">
        <h3>Map objectives</h3>
        <ol className="objective-list">
          {plan.map_objectives.map((objective, index) => (
            <li key={index}>
              <span>{String(index + 1).padStart(2, "0")}</span>
              <p>{objective}</p>
            </li>
          ))}
        </ol>
      </div>
      <div className="strategy-section">
        {state.assessment?.selected_branch_id && <>
          <h3>Fallback</h3><p>{plan.scenario_options.join(" ")}</p>
          <details className="planning-details"><summary>Selected draft, conditions and sources</summary>
            <ul>{[...plan.constraints, ...plan.assumptions].map(line => <li key={line}>{line.includes("(as of ") ? scoutingSamples(line) : line}</li>)}</ul>
            <p>Sources · {plan.evidence_ids.join(", ")}</p>
          </details>
        </>}
        <h3>{plan.parent_version === null ? "Proposed opening" : "Plan revision"}</h3>
        <p className="revision-line">{plan.parent_version === null ? "Initial version" : `Previous v${plan.parent_version} → ${plan.lifecycle.toLowerCase()} v${plan.plan_version}`}</p>
        <div className="reason-block">
          <Icon name="branch" size={20} />
          <p>{plan.change_reason}</p>
        </div>
      </div>
      {recordOnly ? <div className="plan-activation">
        <p>Record the match result without approving this draft. Team actions are unavailable.</p>
        {state.replay ? <Button onClick={onReplay}>Open recorded map</Button> :
          <Button onClick={onActivate} disabled={disabled || activationBlocked}>Record only</Button>}
      </div> : <>
      <div className="strategy-section">
        <h3>Activation & authority</h3>
        <p className="body-muted">
          {state.active_series_plan && !active && <>Series intent v{state.active_series_plan.plan_version} stays active until you activate this revision. </>}
          {state.series.origin === "MANUAL" ? "Staff record observations manually. " :
            "Replay observations can open or close an action window. "}
          A proposed change of intent always needs your activation.
        </p>
      </div>
      <div className="plan-activation">
        <div>
          <Icon name={active ? "check" : "shield"} size={22} />
          <p>
            <strong>
              {active
                ? "The coach approved this strategic intent."
                : "Proposed plan awaits activation."}
            </strong>
            <span>
              {active
                ? state.series.origin === "MANUAL" ? "Log observations and record the result manually." : "Follow the replay to see how its conditions change."
                : state.draft.locked
                  ? canActivate
                    ? state.series.origin === "MANUAL" ? "Activate this revision to open the manual map log. Record the result there." : "Activate this revision to start the map replay."
                    : "Coach authority required to activate strategic plans."
                  : "Complete and lock the current draft before activating this revision."}
            </span>
          </p>
        </div>
        {active ? (
          <Button onClick={onReplay} icon="arrow">
            {state.series.origin === "MANUAL" ? "Open map log & result" : "Open map replay"}
          </Button>
        ) : (
          <div className="role-action-group">
            <Button
              onClick={state.draft.locked ? onActivate : onDraft}
              disabled={disabled || activationBlocked}
              title={activationBlocked ? "Coach authority required" : undefined}
              icon={state.draft.locked ? "check" : "arrow"}
            >
              {state.draft.locked ? "Activate plan" : "Complete the draft"}
            </Button>
            {state.draft.locked && practice && (
              <span className="role-authority-hint">Practice only · no confirmed starting five</span>
            )}
            {activationBlocked && (
              <span className="role-authority-hint">Coach authority required</span>
            )}
          </div>
        )}
      </div>
      </>}
    </section>
  );
}
