import { LineupDecision } from "./LineupDecision";
import { useEffect, useState } from "react";
import { api, ApiError } from "./api";
import { Icon } from "./Icons";
import { DraftSlot } from "./Champion";
import type { WorkspaceSnapshot } from "./types";
import { PlanRevisionComparison } from "./PlanAssessment";
import PlanMonitorPanel from "./PlanMonitorPanel";
import { time, words, Badge, Button, EmptyPanel } from "./WorkspaceUi";
import "./design/v1.1/review.css";

function Handoff({ state, canActivatePlan, canNextMap, disabled }: {
  state: WorkspaceSnapshot;
  canActivatePlan: boolean;
  canNextMap: boolean;
  disabled: boolean;
}) {
  const change = state.review_adaptation;
  const approved = change?.status === "ACTIVATED";
  const pending = change?.status === "PROPOSED";
  const active = state.active_series_plan;
  const pool = state.revision_comparison?.next_pool ?? state.review?.next_pool;
  const next = state.series.game_no + 1;
  const proposed = state.revision_comparison?.proposed_intent;
  const field = (name: string) => change?.plan_diff.find(item => item.field === name)?.after;
  const blocked = disabled || !canNextMap || (pending && !canActivatePlan);
  const status = approved ? "Approved for draft" : pending ? "Proposed only" : "No change submitted";

  return <section className="kr-liquid-z2 kr-handoff" aria-label="Next map brief" data-testid="next-map-brief">
    <header>
      <div>
        <p className="section-kicker">MAP {next} · COACH FINAL AUTHORITY</p>
        <h2>{change?.alternative_label ?? "Prepare the next draft"}</h2>
      </div>
      <div className="kr-brief-status" role="status" aria-atomic="true">
        <Badge tone={approved ? "positive" : pending ? "warning" : "neutral"} dot>{status}</Badge>
        {blocked && <Badge tone="warning">{disabled ? "Edits paused" : "Coach required"}</Badge>}
      </div>
    </header>
    <p className="kr-brief-evidence">
      {change && <span>Map {change.source_game_no} · {time(change.mark_game_clock_seconds * 1000)} · v{change.prior_plan_version} → v{change.proposed_plan_version}</span>}
      {pool ? <span>{pool.length} champions available</span> : <span>Next pool unconfirmed</span>}
      <span>{state.ruleset.label}</span>
    </p>
    <dl className="kr-brief-grid">
      <div>
        <dt>{pending ? "Proposed objective" : "Objective"}</dt>
        <dd>{field("objective_focus") ?? proposed?.objective ?? active?.series_intent ?? "Not set"}</dd>
      </div>
      <div>
        <dt>{pending ? "Proposed check" : "Check before committing"}</dt>
        <dd>{field("prerequisite_threshold") ?? proposed?.priority ?? "Verify conditions after the draft."}</dd>
      </div>
      <div>
        <dt>{pending ? "Proposed fallback" : "Fallback"}</dt>
        <dd>{field("fallback") ?? proposed?.fallback ?? active?.scenario_options.at(-1) ?? "Not set"}</dd>
      </div>
    </dl>
    <p className="kr-brief-next">
      {pending
        ? "This proposal won’t carry unless a coach approves it. The last approved plan stays in force."
        : approved
          ? "This change carries into the draft. After locking your picks, activate the new map plan separately."
          : "Keep the approved intent or propose a change from a recorded episode."}
    </p>
    {pending && active && <p className="kr-brief-current">Still approved · v{active.plan_version} · {active.series_intent}</p>}
    <div className="kr-brief-nav">
      <a className="button button-secondary" href="#review-adjustments">
        {pending ? "Review proposed change" : approved ? "Inspect approved change" : "Inspect episode marks"}
      </a>
      <a className="button button-ghost" href="#draft-handoff">Draft options <Icon name="arrow" size={16} /></a>
    </div>
  </section>;
}

function SavedReviews({ state, onDraft, nameFor, onAuthError }: {
  onAuthError?: (error: unknown) => void;
  state: WorkspaceSnapshot; onDraft: () => void; nameFor: (id: string) => string;
}) {
  const [map, setMap] = useState("");
  const [saved, setSaved] = useState<WorkspaceSnapshot | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    if (!map) return;
    const controller = new AbortController();
    api.review(state.workspace_id, map, controller.signal).then(result => {
      if (!controller.signal.aborted) setSaved(result);
    }).catch((reason: unknown) => {
      if (controller.signal.aborted) return;
      if (reason instanceof ApiError &&
          (reason.status === 401 || (reason.status === 403 && reason.code === "FORBIDDEN_TEAM"))) {
        onAuthError?.(reason);
        return;
      }
      setError("Could not load the saved review. Select the map again to retry.");
    });
    return () => controller.abort();
  }, [state.workspace_id, map, onAuthError]);
  const responses = new Map<string, WorkspaceSnapshot["recommendations"][number]>();
  for (const row of saved?.recommendations ?? []) {
    const responseId = row.latest_response_id ?? row.recommendation_id;
    if (row.coach_response !== "PENDING" && !responses.has(responseId)) responses.set(responseId, row);
  }
  return <section className="panel planning-panel" aria-label="Saved map reviews">
    <h2>Confirmed map reviews</h2>
    <label className="planning-field">Map to review
      <select value={map} onChange={event => { setSaved(null); setError(""); setMap(event.target.value); }}>
        <option value="">Choose a confirmed map</option>
        {state.series.completed_maps.map(item => <option key={item.map_id} value={item.map_id}>Map {item.game_no}</option>)}
      </select>
    </label>
    {error && <p role="alert">{error}</p>}
    {map && !saved && !error && <p role="status">Loading saved review…</p>}
    {saved?.review && <>
      <LineupDecision state={saved} />
      <h3>{nameFor(saved.review.winner_team_id)} won map {saved.review.game_no}</h3>
      <p>Accepted options · {saved.review.accepted_options} · Observed execution · {saved.review.observed_executions ?? "Unknown"}</p>
      <p>Original review cutoff · {time(saved.replay?.cursor_game_ms)} · {saved.context.as_of}</p>
      <p>Saved snapshot · {saved.context_ref.immutable_context_id} · {saved.context_ref.context_hash}</p>
      <details open><summary>Coach responses and original observations</summary>
        {responses.size === 0 && <p>No coach response recorded.</p>}
        {Array.from(responses.values()).map(row =>
          <p key={row.recommendation_id}>{row.action_text} · Coach response · {words(row.coach_response)}
            {" · "}{row.context_ref.immutable_context_id}</p>)}
        {saved.replay?.revealed_events.map(event => <p key={event.event_id}>{time(event.available_game_ms)} · {event.label}</p>)}
      </details>
    </>}
    <Button onClick={onDraft} variant="secondary">Return to current draft</Button>
  </section>;
}

export function ReviewPanel({
  state,
  disabled,
  canAdaptReview = true,
  canActivatePlan = true,
  canNextMap = true,
  canCreate = true,
  nameFor,
  championFor,
  onDraft,
  onReplay,
  onAdaptReview,
  onActivatePlan,
  onNext,
  onCreate,
  onAuthError,
}: {
  state: WorkspaceSnapshot;
  disabled: boolean;
  canAdaptReview?: boolean;
  canActivatePlan?: boolean;
  canNextMap?: boolean;
  canCreate?: boolean;
  nameFor: (id: string) => string;
  championFor: (id: string) => string;
  onReplay: () => void;
  onAdaptReview: (markId: string, alternativeId: string, coachNote?: string) => void;
  onActivatePlan: () => void;
  onNext: (reserve?: string) => void;
  onDraft: () => void;
  onCreate: () => void;
  onAuthError?: (error: unknown) => void;
}) {
  const comparison = state.revision_comparison;
  const proposedReserve = comparison?.proposed_intent.flexible_pick ?? "";
  const [reserve, setReserve] = useState(proposedReserve);
  useEffect(() => setReserve(proposedReserve), [proposedReserve]);
  const pending = state.review_adaptation?.status === "PROPOSED" ? state.review_adaptation : null;
  // Consent to skip must not survive an updated proposal or a new workspace revision.
  const [skipForContext, setSkipForContext] = useState<string | null>(null);
  const skipPending = skipForContext === state.context_ref.context_hash;
  const review = state.review;
  if (!review)
    return state.series.completed_maps.length ? <SavedReviews onAuthError={onAuthError} state={state} onDraft={onDraft} nameFor={nameFor} /> : (
      <section className="panel">
        <EmptyPanel icon="review" title="The review follows the evidence">
          Complete the replay and confirm the disclosed map result. The series
          score and next-map pool change only after that confirmation.
        </EmptyPanel>
        <div className="empty-action">
          <Button onClick={onReplay} variant="secondary" icon="arrow">
            Open map replay
          </Button>
        </div>
      </section>
    );
  return (
    <>
      <section className="panel review-panel">
        <div className="panel-heading">
          <div>
            <div className="section-kicker">
              MAP {review.game_no} · CONFIRMED REVIEW
            </div>
            <h2>Map review</h2>
          </div>
          <Badge tone="positive" dot>
            {state.stage === "COMPLETE" ? "Series complete" : "Map complete"}
          </Badge>
        </div>
        <div className="review-result">
          <span className="result-mark">
            <Icon name="check" size={25} />
          </span>
          <div>
            <span className="section-kicker">CONFIRMED FIXTURE WINNER</span>
            <h3>{nameFor(review.winner_team_id)}</h3>
          </div>
          <div className="review-score">
            {state.series.teams[0]?.score}
            <span>:</span>
            {state.series.teams[1]?.score}
          </div>
        </div>
        <LineupDecision state={state} />
        <p className="review-summary">{review.summary}</p>
        {state.stage === "REVIEW" && <Handoff
          state={state}
          disabled={disabled}
          canActivatePlan={canActivatePlan}
          canNextMap={canNextMap}
        />}
        {state.revision_comparison && <PlanRevisionComparison state={state} championFor={championFor} />}
        <div className="review-metrics">
          <div>
            <span>Accepted options</span>
            <strong>{review.accepted_options}</strong>
            <small>Coach intent recorded</small>
          </div>
          <div>
            <span>Observed executions</span>
            <strong
              className={
                review.observed_executions === null ? "metric-text" : undefined
              }
            >
              {review.observed_executions ?? "Unknown"}
            </strong>
            <small>Separate execution evidence</small>
          </div>
          <div>
            <span>Model conclusion</span>
            <strong className="metric-text">Unavailable</strong>
            <small>No causal benefit inferred</small>
          </div>
        </div>
        <div className="strategy-section">
          <h3>{state.stage === "COMPLETE" ? "Series takeaways" : "What changes next"}</h3>
          <ul className="lessons-list">
            {review.lessons.map((lesson, index) => (
              <li key={index}>
                <Icon name="arrow" size={16} />
                <span>{lesson}</span>
              </li>
            ))}
          </ul>
        </div>
        <div className="history-pool">
          <div>
            <h3>Confirmed map picks</h3>
            <p>
              {state.stage === "COMPLETE"
                ? "This map closed the series."
                : "Both teams’ picks leave the next pool. This map’s bans expire."}
            </p>
          </div>
          {state.series.teams.map(team => (
            <div className="kr-confirmed-rail" key={team.team_id}>
              <h4>{team.name}</h4>
              <div className="history-champions">
                {(state.draft.picks[team.team_id] ?? []).map(id => (
                  <DraftSlot key={id} name={championFor(id)} label="Confirmed pick" fallbackLabel="Fictional champion" compact />
                ))}
              </div>
            </div>
          ))}
        </div>
        {!state.revision_comparison && review.next_pool && review.next_pool.length > 0 && (
          <details className="planning-details"><summary>Next-map pool for both teams ({review.next_pool.length})</summary>
            <p>{review.next_pool.map(championFor).join(", ")}</p>
          </details>
        )}
        <PlanMonitorPanel
          key={state.workspace_id + ":" + state.context.map_id}
          state={state}
          mode="review"
          disabled={disabled}
          canAdaptReview={canAdaptReview}
          canActivatePlan={canActivatePlan}
          onAdaptReview={onAdaptReview}
          onActivatePlan={onActivatePlan}
          onAuthError={onAuthError}
        />
        <div className="review-next" id="draft-handoff" tabIndex={-1}>
          <div>
            <strong>
              {state.stage === "COMPLETE"
                ? "The connected rehearsal is complete."
                : "The next map starts from this evidence."}
            </strong>
            <p>
              {state.stage === "COMPLETE"
                ? "Your decisions and review remain saved in this workspace."
                : pending
                  ? "The proposed change is not approved. Prepare with the last approved intent, or return to the comparison."
                  : "Lock the new draft, then review and activate its proposed map plan."}
            </p>
          </div>
          {state.stage === "COMPLETE" ? (
            <div className="role-action-group">
              <Button
                onClick={onCreate}
                disabled={disabled || !canCreate}
                title={!canCreate ? "Coach or Analyst role required" : undefined}
                variant="secondary"
                icon="arrow"
              >
                New synthetic series
              </Button>
              {!canCreate && (
                <span className="role-authority-hint">Coach or Analyst role required</span>
              )}
            </div>
          ) : (
            <div className="role-action-group">
              {comparison && <label className="planning-field">Reserve for the next draft
                <select value={reserve} onChange={event => setReserve(event.target.value)} disabled={disabled || !canNextMap}>
                  {comparison.next_pool.filter(id => id !== comparison.proposed_intent.required_pick).map(id =>
                    <option key={id} value={id}>{championFor(id)}</option>)}
                </select><small>A reserve champion, not a player substitution. Preparing the draft confirms this choice.</small>
              </label>}
              {pending && canNextMap && (
                <label className="kr-skip-change">
                  <input type="checkbox" checked={skipPending} disabled={disabled}
                    onChange={event => setSkipForContext(event.target.checked ? state.context_ref.context_hash : null)} />
                  Keep the last approved intent without this proposal
                </label>
              )}
              <Button
                onClick={() => onNext(comparison ? reserve : undefined)}
                disabled={disabled || !canNextMap || Boolean(pending && !skipPending)}
                title={!canNextMap ? "Coach authority required" : undefined}
                icon="arrow"
              >
                Prepare map {state.series.game_no + 1}
              </Button>
              {!canNextMap && (
                <span className="role-authority-hint">Coach authority required</span>
              )}
            </div>
          )}
        </div>
      </section>
    </>
  );
}
