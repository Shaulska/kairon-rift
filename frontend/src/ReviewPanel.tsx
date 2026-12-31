// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { RoleMark } from "./RoleMark";
import { StaffActionHistory } from "./RoleTasksAndBriefPanel";
import { LineupDecision } from "./LineupDecision";
import { useEffect, useState, type FormEvent } from "react";
import { api, ApiError } from "./api";
import { Icon } from "./Icons";
import { ChampionPortrait, DraftSlot, useCatalogPortraits } from "./Champion";
import type { WorkspaceSnapshot } from "./types";
import { PlanRevisionComparison } from "./PlanAssessment";
import PlanMonitorPanel from "./PlanMonitorPanel";
import { time, words, Badge, Button, EmptyPanel } from "./WorkspaceUi";
import "./design/v1.1/review.css";

function Handoff({
  state,
  canActivatePlan,
  canNextMap,
  disabled,
}: {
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
  const field = (name: string) =>
    change?.plan_diff.find((item) => item.field === name)?.after;
  const blocked = disabled || !canNextMap || (pending && !canActivatePlan);
  const status = approved
    ? "Approved for draft"
    : pending
      ? "Proposed only"
      : "No change submitted";

  return (
    <section
      className="kr-liquid-z2 kr-handoff"
      aria-label="Next map brief"
      data-testid="next-map-brief"
    >
      <header>
        <div>
          <p className="section-kicker">MAP {next} · COACH FINAL AUTHORITY</p>
          <h2>{change?.alternative_label ?? "Prepare the next draft"}</h2>
        </div>
        <div className="kr-brief-status" role="status" aria-atomic="true">
          <Badge
            tone={approved ? "positive" : pending ? "warning" : "neutral"}
            dot
          >
            {status}
          </Badge>
          {blocked && (
            <Badge tone="warning">
              {disabled ? "Edits paused" : "Coach required"}
            </Badge>
          )}
        </div>
      </header>
      <p className="kr-brief-evidence">
        {change && (
          <span>
            Map {change.source_game_no} ·{" "}
            {time(change.mark_game_clock_seconds * 1000)} · v
            {change.prior_plan_version} → v{change.proposed_plan_version}
          </span>
        )}
        {pool ? (
          <span>{pool.length} champions available</span>
        ) : (
          <span>Next pool unconfirmed</span>
        )}
        <span>{state.ruleset.label}</span>
      </p>
      <dl className="kr-brief-grid">
        <div>
          <dt>{pending ? "Proposed objective" : "Objective"}</dt>
          <dd>
            {field("objective_focus") ??
              proposed?.objective ??
              active?.series_intent ??
              "Not set"}
          </dd>
        </div>
        <div>
          <dt>{pending ? "Proposed check" : "Check before committing"}</dt>
          <dd>
            {field("prerequisite_threshold") ??
              proposed?.priority ??
              "Verify conditions after the draft."}
          </dd>
        </div>
        <div>
          <dt>{pending ? "Proposed fallback" : "Fallback"}</dt>
          <dd>
            {field("fallback") ??
              proposed?.fallback ??
              active?.scenario_options.at(-1) ??
              "Not set"}
          </dd>
        </div>
      </dl>
      <p className="kr-brief-next">
        {pending
          ? "This proposal won’t carry unless a coach approves it. The last approved plan stays in force."
          : approved
            ? "This change carries into the draft. After locking your picks, activate the new map plan separately."
            : "Keep the approved intent or propose a change from a recorded episode."}
      </p>
      {pending && active && (
        <p className="kr-brief-current">
          Still approved · v{active.plan_version} · {active.series_intent}
        </p>
      )}
      <div className="kr-brief-nav">
        <a className="button button-secondary" href="#review-adjustments">
          {pending
            ? "Review proposed change"
            : approved
              ? "Inspect approved change"
              : "Inspect episode marks"}
        </a>
        <a className="button button-ghost" href="#draft-handoff">
          Draft options
        </a>
      </div>
    </section>
  );
}

function SavedReviews({
  state,
  onDraft,
  nameFor,
  onAuthError,
}: {
  onAuthError?: (error: unknown) => void;
  state: WorkspaceSnapshot;
  onDraft: () => void;
  nameFor: (id: string) => string;
}) {
  const [map, setMap] = useState("");
  const portraits = useCatalogPortraits(true);
  const [saved, setSaved] = useState<WorkspaceSnapshot | null>(null);
  const [error, setError] = useState("");
  const [missing, setMissing] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const record = state.series.completed_maps.find(m => m.map_id === map);
  const attested = record?.history_basis === "STAFF_ATTESTED";
  const history = state.series.completed_maps.filter(m => record && m.game_no <= record.game_no);
  const names = new Map(state.draft.pool.map(c => [c.champion_id, c.name]));
  const notes = (saved?.map_notes?.length ? saved.map_notes : state.carried_notes ?? [])
    .filter(n => n.map_no === record?.game_no);
  useEffect(() => {
    if (!map || attested) return;
    const controller = new AbortController();
    api
      .review(state.workspace_id, map, controller.signal)
      .then((result) => {
        if (!controller.signal.aborted) setSaved(result);
      })
      .catch((reason: unknown) => {
        if (controller.signal.aborted) return;
        if (
          reason instanceof ApiError &&
          (reason.status === 401 ||
            (reason.status === 403 && reason.code === "FORBIDDEN_TEAM"))
        ) {
          onAuthError?.(reason);
          return;
        }
        if (reason instanceof ApiError && reason.status === 404 && reason.code === "NOT_FOUND") {
          setMissing(true);
        } else {
          setError("Could not load the saved review.");
        }
      });
    return () => controller.abort();
  }, [state.workspace_id, map, attested, onAuthError, attempt]);

  const responses = new Map<
    string,
    WorkspaceSnapshot["recommendations"][number]
  >();
  for (const row of saved?.recommendations ?? []) {
    const responseId = row.latest_response_id ?? row.recommendation_id;
    if (row.coach_response !== "PENDING" && !responses.has(responseId)) {
      responses.set(responseId, row);
    }
  }
  return (
    <section className="panel planning-panel" aria-label="Saved map reviews">
      <h2>Confirmed map reviews</h2>
      <StaffActionHistory state={state} />
      <label className="planning-field">
        Map to review
        <select
          value={map}
          onChange={(event) => {
            setMissing(false);
            setSaved(null);
            setError("");
            setMap(event.target.value);
          }}
        >
          <option value="">Choose a confirmed map</option>
          {state.series.completed_maps.map((item) => (
            <option key={item.map_id} value={item.map_id}>
              Map {item.game_no}{item.history_basis === "STAFF_ATTESTED" && " · Staff attested"}
            </option>
          ))}
        </select>
      </label>
      {error && <div role="alert">{error} <Button variant="secondary" onClick={() => {
        setError("");
        setAttempt(n => n + 1);
      }}>Retry</Button></div>}
      {record && (saved || missing || attested) && <div className="kr-map-facts">
        {attested && <p role="status">Staff attested · Winner and spent picks only. Bans, turn order and telemetry are unknown.</p>}
        {missing && <p role="status">Summary only · Original snapshot unavailable. Showing confirmed series records and any carried notes.</p>}
        <div className="kr-peek-card-head">
          <h3>Map {record.game_no} · Score after this map</h3>
          <Badge tone="positive">{nameFor(record.winner_team_id)} won</Badge>
        </div>
        <strong className="kr-map-score">
          {state.series.teams[0].name} {state.series.teams.map(team =>
            history.filter(m => m.winner_team_id === team.team_id).length).join(" – ")} {state.series.teams[1].name}
        </strong>
        <div className="kr-map-lineups">
          {state.series.teams.map(team => (
            <div key={team.team_id}>
              <strong>{team.name}</strong>
              <div className="kr-map-picks">
                {record.picks[team.team_id]?.map(id => {
                  const name = names.get(id) ?? id;
                  return <span key={id}>
                    <ChampionPortrait compact name={name} imagePath={state.synthetic ? undefined : portraits[id]}
                      fallbackLabel={state.synthetic ? "Fictional champion" : "Portrait unavailable"} />
                    {name}
                  </span>;
                })}
              </div>
            </div>
          ))}
        </div>
        {!!record.corrections?.length && <p>Result corrected · {record.corrections.length} changes. Check the original snapshot if available.</p>}
        {notes.map(note => <p className="kr-map-note" key={note.note_id}>
          <span className="kr-note-time">{note.game_ms != null ? time(note.game_ms) : "No time"}</span>
          <span>{note.text}</span>
        </p>)}
      </div>}
      {map && !attested && !saved && !missing && !error && <p role="status">Loading saved review…</p>}
      {saved?.review && (
        <>
          {saved.readiness?.lineup_confirmed_at
            ? <LineupDecision state={saved} />
            : <p>No starting five was confirmed for Map {saved.review.game_no}.</p>}
          <h3>
            Original result · {nameFor(saved.review.winner_team_id)} won map{" "}
            {saved.review.game_no}
          </h3>
          {saved.synthetic || saved.review.observed_executions != null ? (
            <p>
              Accepted options · {saved.review.accepted_options} · Observed
              execution · {saved.review.observed_executions ?? "Unknown"}
            </p>
          ) : <p>Manual result · No automatic execution data.</p>}
          <details>
            <summary>Saved snapshot and review cutoff</summary>
            <p>
              {saved.replay?.cursor_game_ms != null && <>{time(saved.replay.cursor_game_ms)} · </>}
              <time dateTime={saved.context.as_of}>{saved.context.as_of}</time>
            </p>
            <p>{saved.context_ref.immutable_context_id} · {saved.context_ref.context_hash}</p>
          </details>
          <details open={Boolean(responses.size || saved.replay?.revealed_events.length)}>
            <summary>Coach responses and original observations</summary>
            {responses.size === 0 && <p>No coach response recorded.</p>}
            {Array.from(responses.values()).map((row) => (
              <p key={row.recommendation_id}>
                {row.action_text} · Coach response · {words(row.coach_response)}
                {" · "}
                {row.context_ref.immutable_context_id}
              </p>
            ))}
            {saved.replay?.revealed_events.map((event) => (
              <p key={event.event_id}>
                {time(event.available_game_ms)} · {event.label}
              </p>
            ))}
          </details>
        </>
      )}
      <Button onClick={onDraft} variant="secondary">
        Return to current draft
      </Button>
    </section>
  );
}

export function ReviewPanel({
  state,
  disabled,
  canAdaptReview = true,
  canActivatePlan = true,
  canNextMap = true,
  canCreate = true,
  canNote = true,
  canRecordResult = true,
  nameFor,
  championFor,
  onDraft,
  onReplay,
  onAdaptReview,
  onActivatePlan,
  onNext,
  onNextManual,
  onCorrectResult,
  onSaveNote,
  onCreate,
  onAuthError,
}: {
  state: WorkspaceSnapshot;
  disabled: boolean;
  canAdaptReview?: boolean;
  canActivatePlan?: boolean;
  canNextMap?: boolean;
  canCreate?: boolean;
  canNote?: boolean;
  canRecordResult?: boolean;
  nameFor: (id: string) => string;
  championFor: (id: string) => string;
  onReplay: () => void;
  onAdaptReview: (
    markId: string,
    alternativeId: string,
    coachNote?: string,
  ) => void;
  onActivatePlan: () => void;
  onNext: (reserve?: string) => void;
  onNextManual?: (fields: {
    blue_team_id: string;
    first_pick_team_id: string;
  }) => void;
  onCorrectResult?: (
    mapNo: number,
    winnerTeamId: string,
    reason: string,
  ) => Promise<void>;
  onSaveNote?: (fields: {
    note_id?: string;
    game_ms?: number | null;
    text: string;
    source: "MANUAL" | "MONITOR";
    carry_to_next: boolean;
  }) => Promise<void>;
  onDraft: () => void;
  onCreate: () => void;
  onAuthError?: (error: unknown) => void;
}) {
  const comparison = state.revision_comparison;
  const proposedReserve = comparison?.proposed_intent.flexible_pick ?? "";
  const [reserve, setReserve] = useState(proposedReserve);
  useEffect(() => setReserve(proposedReserve), [proposedReserve]);
  const pending =
    state.review_adaptation?.status === "PROPOSED"
      ? state.review_adaptation
      : null;
  const [skipForContext, setSkipForContext] = useState<string | null>(null);
  const skipPending = skipForContext === state.context_ref.context_hash;

  // Audited result correction state
  const [editingResult, setEditingResult] = useState(false);
  const [correctionReason, setCorrectionReason] = useState("");
  const [reasonError, setReasonError] = useState<string | null>(null);

  // Post-map review note state (carry_to_next checked by default per C6)
  const [postNoteText, setPostNoteText] = useState("");
  const [postNoteCarry, setPostNoteCarry] = useState(true);

  // Manual next-map side/priority selectors
  const teamIds = state.series.teams.map((t) => t.team_id);
  const currentBlue = state.draft.selection?.blue_team_id ?? teamIds[0] ?? "";
  const defaultNextBlue =
    teamIds.find((id) => id !== currentBlue) ?? teamIds[0] ?? "";
  const [nextBlueTeam, setNextBlueTeam] = useState(defaultNextBlue);
  const [nextFirstPickTeam, setNextFirstPickTeam] = useState(defaultNextBlue);

  useEffect(() => {
    setNextBlueTeam(defaultNextBlue);
    setNextFirstPickTeam(defaultNextBlue);
    setEditingResult(false);
    setCorrectionReason("");
    setReasonError(null);
  }, [state.series.game_no, defaultNextBlue]);

  const review = state.review;
  const isManual = state.series.origin === "MANUAL";

  if (!review) {
    return state.series.completed_maps.length ? (
      <SavedReviews
        key={state.workspace_id}
        onAuthError={onAuthError}
        state={state}
        onDraft={onDraft}
        nameFor={nameFor}
      />
    ) : (
      <section className="panel">
        {isManual ? <h2>Record the map result to unlock review.</h2> :
          <EmptyPanel icon="review" title="The review follows the evidence">
            Complete the replay and confirm the disclosed map result. The series score and next-map pool change only after that confirmation.
          </EmptyPanel>}
        <div className="empty-action">
          <Button onClick={onReplay}>
            {isManual ? "Open Map Log" : "Open Replay"}
          </Button>
        </div>
        <StaffActionHistory state={state} />
      </section>
    );
  }

  const seriesClosed = state.stage === "COMPLETE";
  const mapNo = review.game_no;
  const otherTeam = state.series.teams.find(
    (t) => t.team_id !== review.winner_team_id,
  );
  const mapCorrections = (state.series.result_corrections ?? []).filter(
    (item) => item.map_no === mapNo,
  );
  const newlyLockedPicks = Object.values(state.draft.picks).flat();
  const cumulativeExcluded = new Set(
    state.series.completed_maps.flatMap((m) => Object.values(m.picks).flat()),
  ).size;
  const nextPoolCount =
    review.next_pool?.length ??
    Math.max(0, state.draft.pool.length - cumulativeExcluded);
  const mapNotes = state.map_notes ?? [];

  async function submitCorrection(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!onCorrectResult || !otherTeam || disabled || !canRecordResult) return;
    const cleaned = correctionReason.trim();
    if (!cleaned) {
      setReasonError("Audit reason is required to correct a map result.");
      return;
    }
    setReasonError(null);
    await onCorrectResult(mapNo, otherTeam.team_id, cleaned);
    setEditingResult(false);
    setCorrectionReason("");
  }

  async function submitPostNote(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!onSaveNote || disabled || !canNote || !postNoteText.trim()) return;
    await onSaveNote({
      text: postNoteText.trim(),
      source: "MANUAL",
      // A score correction can reopen this review. Keep previous flags intact.
      carry_to_next: !seriesClosed && postNoteCarry,
    });
    setPostNoteText("");
    setPostNoteCarry(true);
  }

  return (
    <>
      <section className="kr-review-3grid" aria-label="Review and carryover summary">
        <article className="kr-review-card" data-testid="review-result-card">
          <div className="kr-peek-card-head">
            <div>
              <p className="section-kicker">MAP {mapNo} RESULT</p>
              <h3>{nameFor(review.winner_team_id)} won</h3>
            </div>
            <Badge tone="positive">
              {state.series.teams[0]?.score ?? 0}–{state.series.teams[1]?.score ?? 0}
            </Badge>
          </div>
          <p className="kr-mono-meta">
            Stage: {state.stage} · Corrections recorded: {mapCorrections.length}
          </p>

          {mapCorrections.length > 0 && (
            <ul className="kr-notes-list" data-testid="result-corrections-list">
              {mapCorrections.map((corr) => (
                <li key={corr.correction_id} className="kr-note-item">
                  <span className="kr-mono-meta">
                    {nameFor(corr.previous_winner_team_id)} →{" "}
                    {nameFor(corr.new_winner_team_id)} · by {corr.recorded_by}
                  </span>
                  <p>{corr.reason}</p>
                </li>
              ))}
            </ul>
          )}

          {onCorrectResult && otherTeam && (
            <div>
              <Button
                variant="secondary"
                disabled={disabled || !canRecordResult}
                title={!canRecordResult ? "Coach authority required" : undefined}
                onClick={() => {
                  setEditingResult((open) => !open);
                  setReasonError(null);
                }}
              >
                {editingResult ? "Cancel edit" : "Edit result"}
              </Button>
              {!canRecordResult && (
                <p className="role-authority-hint" style={{ marginTop: "8px" }}>
                  Coach authority required
                </p>
              )}
            </div>
          )}

          {editingResult && otherTeam && (
            <form
              className="kr-correction-form"
              onSubmit={(e) => void submitCorrection(e)}
              noValidate
            >
              <p className="body-muted">
                Swapped winner:{" "}
                <strong>
                  {nameFor(review.winner_team_id)} → {otherTeam.name}
                </strong>
              </p>
              <label className="planning-field">
                Reason
                <input
                  aria-label="Correction reason"
                  type="text"
                  maxLength={240}
                  placeholder="Official match sheet confirmed inverted winner"
                  value={correctionReason}
                  disabled={disabled}
                  onChange={(e) => {
                    setCorrectionReason(e.target.value);
                    if (reasonError) setReasonError(null);
                  }}
                />
              </label>
              {reasonError && (
                <p role="alert" data-testid="correction-reason-error">
                  {reasonError}
                </p>
              )}
              <Button type="submit" disabled={disabled}>
                Save corrected result
              </Button>
            </form>
          )}
        </article>

        <article className="kr-review-card" data-testid="review-fearless-card">
          <div className="kr-peek-card-head">
            <div>
              <p className="section-kicker">FEARLESS POOL IMPACT</p>
              <h3>{newlyLockedPicks.length} newly locked out</h3>
            </div>
            <Badge tone="neutral">{cumulativeExcluded} total</Badge>
          </div>
          <p className="kr-mono-wrap">
            {newlyLockedPicks.map(championFor).join(", ") || "No picks recorded"}
          </p>
          <p className="body-muted">
            {seriesClosed
              ? "Series closed · no subsequent map."
              : `${nextPoolCount} open champions remaining for Map ${mapNo + 1} (${cumulativeExcluded} prior picks excluded, bans return).`}
          </p>
        </article>

        {!!state.plan?.role_tasks?.some(task => !task.revoked_at) && (
          <article className="kr-review-card" aria-label="Review role tasks">
            <h3>Did the plan hold?</h3>
            <p>Staff observations only · Saved as manual notes.{!seriesClosed && " Choose carryover in map notes."}</p>
            {state.plan.role_tasks.filter(t => !t.revoked_at).map(task => {
              const tag = task.role + " · " + task.phase + " [" + task.task_id + "] ";
              const existing = mapNotes.find(n => n.source === "MANUAL" && n.text.startsWith(tag));
              return <div className="kr-outcome" key={task.task_id}>
                <b><RoleMark lane={task.role} /> {task.phase}</b><p>{task.trigger} · Otherwise {task.fallback}</p>
                {existing && <p role="status">{existing.text.slice(tag.length)}</p>}
                {canNote && onSaveNote && ["Executed", "Condition absent", "Missed", "Unknown"].map(label =>
                  <Button key={label} variant="secondary" disabled={disabled || existing?.text === tag + label}
                    onClick={() => void onSaveNote({note_id: existing?.note_id, text: tag + label,
                      source: "MANUAL", carry_to_next: Boolean(existing?.carry_to_next)})}>{label}</Button>)}
              </div>;
            })}
          </article>
        )}
        <article className="kr-review-card" data-testid="review-notes-card">
          <div className="kr-peek-card-head">
            <div>
              <p className="section-kicker">{seriesClosed ? "FINAL REVIEW" : "NOTES & CARRYOVER"}</p>
              <h3>Map {mapNo} notes</h3>
            </div>
            <Badge tone="muted">{mapNotes.length}</Badge>
          </div>
          {mapNotes.length === 0 ? (
            <p className="body-muted">No notes saved on Map {mapNo} yet.</p>
          ) : (
            <ul className="kr-notes-list">
              {mapNotes.map((note) => (
                <li key={note.note_id} className="kr-note-item">
                  <div className="kr-peek-card-head">
                    <span className="kr-mono-meta">
                      {note.game_ms != null ? time(note.game_ms) : note.source}
                    </span>
                    {!seriesClosed && onSaveNote && (
                      <label className="kr-checkbox-row">
                        <input
                          type="checkbox"
                          checked={Boolean(note.carry_to_next)}
                          disabled={disabled || !canNote}
                          onChange={(e) =>
                            void onSaveNote({
                              note_id: note.note_id,
                              game_ms: note.game_ms ?? null,
                              text: note.text,
                              source: note.source,
                              carry_to_next: e.target.checked,
                            })
                          }
                        />
                        <span>Carry to next map</span>
                      </label>
                    )}
                  </div>
                  <p>{note.text}</p>
                </li>
              ))}
            </ul>
          )}

          {onSaveNote && canNote && (
            <form className="kr-task-form" onSubmit={(e) => void submitPostNote(e)}>
              <label className="planning-field">
                Post-map note
                <input
                  aria-label="Post-map note"
                  type="text"
                  maxLength={400}
                  placeholder={seriesClosed ? "What should the team remember?" : "Carry priority adjustment into next draft"}
                  value={postNoteText}
                  disabled={disabled}
                  onChange={(e) => setPostNoteText(e.target.value)}
                />
              </label>
              {seriesClosed ? (
                <p className="body-muted">Series closed. New notes stay with Map {mapNo} only.</p>
              ) : (
                <label className="kr-checkbox-row">
                  <input
                    type="checkbox"
                    checked={postNoteCarry}
                    disabled={disabled}
                    onChange={(e) => setPostNoteCarry(e.target.checked)}
                  />
                  <span>Carry to next map</span>
                </label>
              )}
              <Button
                type="submit"
                variant="secondary"
                disabled={disabled || !postNoteText.trim()}
              >
                Save review note
              </Button>
            </form>
          )}
        </article>
      </section>

      <section className="panel review-panel">
        <div className="panel-heading">
          <div>
            <div className="section-kicker">
              MAP {review.game_no} · CONFIRMED REVIEW
            </div>
            <h2>Map review</h2>
          </div>
          <Badge tone="positive" dot>
            {seriesClosed ? "Series complete" : "Map complete"}
          </Badge>
        </div>
        <div className="review-result">
          <span className="result-mark">
            <Icon name="check" size={25} />
          </span>
          <div>
            <span className="section-kicker">
              {isManual ? "CONFIRMED MAP WINNER" : "CONFIRMED FIXTURE WINNER"}
            </span>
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
        <StaffActionHistory state={state} />
        {state.stage === "REVIEW" && !isManual && (
          <Handoff
            state={state}
            disabled={disabled}
            canActivatePlan={canActivatePlan}
            canNextMap={canNextMap}
          />
        )}
        {state.revision_comparison && (
          <PlanRevisionComparison state={state} championFor={championFor} />
        )}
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
          <h3>
            {seriesClosed
              ? "Series takeaways"
              : "What changes next"}
          </h3>
          <ul className="lessons-list">
            {review.lessons.map((lesson, index) => (
              <li key={index}>
                <span>{lesson}</span>
              </li>
            ))}
          </ul>
        </div>
        <div className="history-pool">
          <div>
            <h3>Confirmed map picks</h3>
            <p>
              {seriesClosed
                ? "This map closed the series."
                : "Both teams’ picks leave the next pool. This map’s bans expire."}
            </p>
          </div>
          {state.series.teams.map((team) => (
            <div className="kr-confirmed-rail" key={team.team_id}>
              <h4>{team.name}</h4>
              <div className="history-champions">
                {(state.draft.picks[team.team_id] ?? []).map((id) => (
                  <DraftSlot
                    key={id}
                    name={championFor(id)}
                    label="Confirmed pick"
                    fallbackLabel={isManual ? "Manual pick" : "Fictional champion"}
                    compact
                  />
                ))}
              </div>
            </div>
          ))}
        </div>
        {!seriesClosed && !state.revision_comparison &&
          review.next_pool &&
          review.next_pool.length > 0 && (
            <details className="planning-details">
              <summary>
                Next-map pool for both teams ({review.next_pool.length})
              </summary>
              <p>{review.next_pool.map(championFor).join(", ")}</p>
            </details>
          )}
        {!isManual && (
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
        )}
        <div className="review-next" id="draft-handoff" tabIndex={-1}>
          <div>
            <strong>
              {seriesClosed
                ? isManual
                  ? "This series is complete."
                  : "The connected rehearsal is complete."
                : "The next map starts from this evidence."}
            </strong>
            <p>
              {seriesClosed
                ? "Your decisions and review remain saved in this workspace."
                : pending
                  ? "The proposed change is not approved. Prepare with the last approved intent, or return to the comparison."
                  : "Lock the new draft, then review and activate its proposed map plan."}
            </p>
          </div>
          {seriesClosed ? (
            <div className="role-action-group">
              <Button
                onClick={onCreate}
                disabled={disabled || !canCreate}
                title={!canCreate ? "Coach or Analyst role required" : undefined}
                variant="secondary"
              >
                {isManual ? "New / Switch series" : "New synthetic series"}
              </Button>
              {!canCreate && (
                <span className="role-authority-hint">
                  Coach or Analyst role required
                </span>
              )}
            </div>
          ) : isManual && onNextManual ? (
            <div className="role-action-group">
              <div className="kr-form-row">
                <label className="planning-field">
                  Map {state.series.game_no + 1} Blue side
                  <select
                    aria-label="Next map blue side"
                    value={nextBlueTeam}
                    disabled={disabled || !canNextMap}
                    onChange={(e) => setNextBlueTeam(e.target.value)}
                  >
                    {state.series.teams.map((team) => (
                      <option key={team.team_id} value={team.team_id}>
                        {team.name}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="planning-field">
                  Map {state.series.game_no + 1} First pick
                  <select
                    aria-label="Next map first pick"
                    value={nextFirstPickTeam}
                    disabled={disabled || !canNextMap}
                    onChange={(e) => setNextFirstPickTeam(e.target.value)}
                  >
                    {state.series.teams.map((team) => (
                      <option key={team.team_id} value={team.team_id}>
                        {team.name}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <Button
                onClick={() =>
                  onNextManual({
                    blue_team_id: nextBlueTeam,
                    first_pick_team_id: nextFirstPickTeam,
                  })
                }
                disabled={disabled || !canNextMap}
                title={!canNextMap ? "Coach authority required" : undefined}
              >
                Start Map {state.series.game_no + 1}<span className="sr-only"> &rarr;</span>
              </Button>
              {!canNextMap && (
                <span className="role-authority-hint">
                  Coach authority required
                </span>
              )}
            </div>
          ) : (
            <div className="role-action-group">
              {comparison && (
                <label className="planning-field">
                  Reserve for the next draft
                  <select
                    value={reserve}
                    onChange={(event) => setReserve(event.target.value)}
                    disabled={disabled || !canNextMap}
                  >
                    {comparison.next_pool
                      .filter((id) => id !== comparison.proposed_intent.required_pick)
                      .map((id) => (
                        <option key={id} value={id}>
                          {championFor(id)}
                        </option>
                      ))}
                  </select>
                  <small>
                    A reserve champion, not a player substitution. Preparing the
                    draft confirms this choice.
                  </small>
                </label>
              )}
              {pending && canNextMap && (
                <label className="kr-skip-change">
                  <input
                    type="checkbox"
                    checked={skipPending}
                    disabled={disabled}
                    onChange={(event) =>
                      setSkipForContext(
                        event.target.checked
                          ? state.context_ref.context_hash
                          : null,
                      )
                    }
                  />
                  Keep the last approved intent without this proposal
                </label>
              )}
              <Button
                onClick={() => onNext(comparison ? reserve : undefined)}
                disabled={
                  disabled || !canNextMap || Boolean(pending && !skipPending)
                }
                title={!canNextMap ? "Coach authority required" : undefined}
              >
                Prepare map {state.series.game_no + 1}
              </Button>
              {!canNextMap && (
                <span className="role-authority-hint">
                  Coach authority required
                </span>
              )}
            </div>
          )}
        </div>
      </section>
    </>
  );
}
