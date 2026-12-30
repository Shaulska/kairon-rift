import { useState, type FormEvent } from "react";
import { LineupDecision } from "./LineupDecision";
import { Icon } from "./Icons";
import type { WorkspaceSnapshot } from "./types";
import PlanMonitorPanel from "./PlanMonitorPanel";
import { time, words, Badge, Button, EmptyPanel } from "./WorkspaceUi";

export function ReplayPanel({
  state,
  stale,
  disabled,
  canControlReplay = true,
  canRespond = true,
  canConfirmReview = true,
  canNote = true,
  onPrev,
  onStep,
  onReset,
  onSeek,
  onReview,
  onPlan,
  onResponse,
  onSaveNote,
  onAuthError,
}: {
  state: WorkspaceSnapshot;
  stale: boolean;
  disabled: boolean;
  canControlReplay?: boolean;
  canRespond?: boolean;
  canConfirmReview?: boolean;
  canNote?: boolean;
  onPrev: () => void;
  onStep: () => void;
  onReset: () => void;
  onSeek: (cursor: number) => void;
  onReview: () => void;
  onPlan: () => void;
  onResponse: (recommendation: WorkspaceSnapshot["recommendations"][number], response: string) => void;
  onSaveNote?: (fields: {
    note_id?: string;
    game_ms?: number | null;
    text: string;
    source: "MONITOR";
    carry_to_next: boolean;
  }) => Promise<void>;
  onAuthError?: (error: unknown) => void;
}) {
  const [noteText, setNoteText] = useState("");
  const [noteCarry, setNoteCarry] = useState(false);
  const replay = state.replay;
  if (!replay)
    return (
      <section className="panel">
        <EmptyPanel icon="replay" title="Set the intent before the map">
          Activate the proposed plan to start this controlled replay. Events
          will become available at their recorded disclosure times.
        </EmptyPanel>
        <div className="empty-action">
          <Button onClick={onPlan} variant="secondary">
            Review Plan
          </Button>
        </div>
      </section>
    );
  const active = state.stage === "REPLAY";
  const seriesClosed = state.stage === "COMPLETE";
  const window = state.timing_window;
  const windowTone = window?.status === "OPEN" ? "positive" :
    window?.status === "CLOSED" || window?.status === "INVALIDATED" ? "warning" : "muted";
  // The timing window can repeat both lines of the lineup decision verbatim.
  const lineupExplainsWindow = active && state.readiness && state.draft.complete &&
    (state.readiness.stale || state.readiness.status !== "POOL_FITS") &&
    window?.status_reason === state.readiness.reason + " " + state.readiness.fallback;
  const preview = replay.outcome_preview;
  const relevant = stale ? [] : state.recommendations.filter(
    (recommendation) => recommendation.lifecycle === "ACTIVE",
  );
  const prior = state.recommendations.filter(
    (recommendation) => recommendation.lifecycle !== "ACTIVE",
  );
  return (
    <>
      <section className="panel replay-panel">
        <div className="panel-heading">
          <div>
            <div className="section-kicker">AS KNOWN THEN</div>
            <h2>Replay timeline</h2>
          </div>
          <Badge tone={active && !stale ? "positive" : "muted"} dot>
            {stale ? "Saved replay" : active ? "Controlled replay" : "Review snapshot"}
          </Badge>
        </div>
        <div className="replay-clock">
          <div className="kr-dial-outer">
            <div className="kr-dial-groove">
              <div className="kr-dial-core">
                <span className="clock-label">MAP TIME</span>
                <strong className={replay.cursor_game_ms % 1000 ? "clock-precise" : undefined}>
                  {time(replay.cursor_game_ms)}
                </strong>
              </div>
            </div>
          </div>
          {active && !stale && !disabled && (
            <Badge tone={windowTone}>{window ? words(window.status) : "No window"}</Badge>
          )}
        </div>
        {stale && <section className="clock-decision" role="status">
          <strong>Decision paused</strong>
          <p>Refresh the workspace to verify the current plan, timing and coach responses.</p>
        </section>}
        {active && !stale && <section className="clock-decision" aria-label="Current plan decision">
          <h3>{window?.goal ?? state.plan?.series_intent ?? "Manual review"}</h3>
          {!window && state.plan?.assumptions[0] && <p>Check · {state.plan.assumptions[0]}</p>}
          {disabled && <strong>Decision paused</strong>}
          {lineupExplainsWindow ? <LineupDecision state={state} /> :
            <p>{window?.status_reason ?? "No scheduled window. Reassess manually."}</p>}
          {window?.status === "OPEN" && !disabled && <p>Start {time(window.earliest_game_ms)}–{time(window.latest_start_game_ms)} · Ready by {time(window.latest_game_ms)} ({window.preparation_lead_time / 1000}s preparation)</p>}
          {window?.status !== "OPEN" && <p><strong>Fallback</strong> · {window?.fallback ?? state.plan?.scenario_options.at(-1)}</p>}
          {relevant.map(recommendation => <div key={recommendation.recommendation_id}>
            {recommendation.coach_response !== "PENDING" && <p>Coach response · {words(recommendation.coach_response)} · {
              recommendation.execution_status === "COACH_OBSERVED" ? "Execution observed by coach" : "Execution unknown"}</p>}
            {recommendation.kind === "ACTION_OPTION" && recommendation.coach_response === "ACCEPTED" &&
              recommendation.execution_status === "UNKNOWN" && canRespond && window?.status === "OPEN" &&
              <Button variant="secondary" disabled={disabled} onClick={() => {
                const action = recommendation.record.candidate_actions[0];
                if (globalThis.confirm(`Did you observe “${action.label}” at ${time(replay.cursor_game_ms)}? This records your observation in the rehearsal.`))
                  onResponse(recommendation, "OBSERVED");
              }}>Record observed execution</Button>}
            {recommendation.coach_response === "PENDING" && (
              <div className="recommendation-actions">
                {recommendation.kind === "ACTION_OPTION" && window?.status === "OPEN" && canRespond && !disabled ? (
                  <>
                    <Button
                      onClick={() =>
                        onResponse(recommendation, "ACCEPTED")
                      }
                      disabled={disabled || !active || !canRespond}
                      title={!canRespond ? "Coach authority required" : undefined}
                      icon="check"
                    >
                      Accept option
                    </Button>
                    <Button
                      onClick={() =>
                        onResponse(recommendation, "DEFERRED")
                      }
                      disabled={disabled || !active || !canRespond}
                      title={!canRespond ? "Coach authority required" : undefined}
                      variant="secondary"
                    >
                      Defer
                    </Button>
                    <Button
                      onClick={() =>
                        onResponse(recommendation, "REJECTED")
                      }
                      disabled={disabled || !active || !canRespond}
                      title={!canRespond ? "Coach authority required" : undefined}
                      variant="ghost"
                    >
                      Reject
                    </Button>
                  </>
                ) : recommendation.kind === "CHECK" ? (
                  <Button
                    onClick={() =>
                      onResponse(
                        recommendation,
                        "ACKNOWLEDGED",
                      )
                    }
                    disabled={disabled || !active || !canRespond}
                    title={!canRespond ? "Coach authority required" : undefined}
                    variant="secondary"
                    icon="check"
                  >
                    Acknowledge check
                  </Button>
                ) : null}
                {!canRespond && (
                  <span className="role-authority-hint">Coach authority required</span>
                )}
              </div>
            )}
          </div>)}
        </section>}
        {!stale && !lineupExplainsWindow && <LineupDecision state={state} />}
        <div className="replay-timeline">
          <div className="timeline-track">
            <div
              style={{
                width: `${replay.max_game_ms > 0 ? (replay.cursor_game_ms / replay.max_game_ms) * 100 : 0}%`,
              }}
            />
          </div>
          <div className="checkpoint-buttons">
            {replay.checkpoints.map((checkpoint) => (
              <button
                key={checkpoint.game_ms}
                onClick={() => onSeek(checkpoint.game_ms)}
                className={`${checkpoint.game_ms <= replay.cursor_game_ms ? "is-revealed" : ""} ${checkpoint.game_ms === replay.cursor_game_ms ? "is-current" : ""}`}
                disabled={disabled || !active || !canControlReplay}
                title={!canControlReplay ? "Coach authority required" : checkpoint.label}
                aria-label={`Seek to ${time(checkpoint.game_ms)}`}
                aria-current={checkpoint.game_ms === replay.cursor_game_ms ? "time" : undefined}
              >
                <span />
                <small>{time(checkpoint.game_ms)}</small>
              </button>
            ))}
          </div>
        </div>
        <div className="replay-controls">
          <Button
            variant="ghost"
            onClick={onReset}
            disabled={disabled || !active || !canControlReplay || replay.cursor_game_ms === 0}
            title={!canControlReplay ? "Coach authority required" : undefined}
            icon="rewind"
          >
            Rewind
          </Button>
          <Button
            variant="secondary"
            onClick={onPrev}
            disabled={disabled || !active || !canControlReplay || replay.cursor_game_ms === 0}
            title={!canControlReplay ? "Coach authority required" : "Previous checkpoint (←)"}
          >
            ← Prev
          </Button>
          <Button
            onClick={onStep}
            disabled={
              disabled ||
              !active ||
              !canControlReplay ||
              Boolean(replay.at_end) ||
              replay.cursor_game_ms >= replay.max_game_ms
            }
            title={!canControlReplay ? "Coach authority required" : "Next checkpoint (→)"}
            icon="play"
          >
            Next checkpoint
          </Button>
          {(replay.at_end || replay.cursor_game_ms >= replay.max_game_ms) && (
            <Badge tone="muted">End of replay</Badge>
          )}
          {!canControlReplay && active && (
            <span className="role-authority-hint">Coach authority required</span>
          )}
        </div>
        {!stale && <div className="observations">
          <h3>Known conditions</h3>
          <div className="fact-grid">
            {[
              {
                key: "mid_priority" as const,
                label: "Mid priority",
                icon: "arrow" as const,
              },
              {
                key: "river_vision" as const,
                label: "River vision",
                icon: "eye" as const,
              },
              {
                key: "objective_spawned" as const,
                label: "Objective present",
                icon: "clock" as const,
              },
            ].map(({ key, label, icon }) => {
              const fact = replay.facts[key];
              return (
                <div className="fact-card" key={key}>
                  <Icon name={icon} size={18} />
                  <span>{label}</span>
                  <Badge tone={fact.value === null ? "muted" : fact.value ? "positive" : "warning"}>
                    {fact.value === null ? "Unknown" : fact.value ? "Confirmed" : "Missing"}
                  </Badge>
                  {fact.value === null && (
                    <small>
                      {fact.missing_reason
                        ? words(fact.missing_reason)
                        : "Not observed"}
                    </small>
                  )}
                </div>
              );
            })}
          </div>
        </div>}
      </section>

      {!stale && onSaveNote && (
        <details className="panel kr-roster-disclosure" aria-label="Replay map notes">
          <summary>
            Map notes at {time(replay.cursor_game_ms)} ({(state.map_notes ?? []).length})
          </summary>
          <form
            className="kr-task-form"
            onSubmit={(event: FormEvent<HTMLFormElement>) => {
              event.preventDefault();
              if (!noteText.trim() || !canNote || disabled) return;
              void onSaveNote({
                game_ms: replay.cursor_game_ms,
                text: noteText.trim(),
                source: "MONITOR",
                carry_to_next: !seriesClosed && noteCarry,
              });
              setNoteText("");
              setNoteCarry(false);
            }}
          >
            <label className="planning-field">
              Note at {time(replay.cursor_game_ms)}
              <input
                type="text"
                maxLength={400}
                placeholder="Record a checkpoint observation for review"
                value={noteText}
                disabled={disabled || !canNote}
                onChange={(e) => setNoteText(e.target.value)}
              />
            </label>
            {seriesClosed ? (
              <p className="body-muted">Series closed. New notes stay with Map {state.series.game_no} only.</p>
            ) : (
              <label className="kr-checkbox-row">
                <input
                  type="checkbox"
                  checked={noteCarry}
                  disabled={disabled || !canNote}
                  onChange={(e) => setNoteCarry(e.target.checked)}
                />
                <span>Carry to next map</span>
              </label>
            )}
            <div>
              <Button
                type="submit"
                variant="secondary"
                disabled={disabled || !canNote || !noteText.trim()}
              >
                Save map note
              </Button>
            </div>
          </form>
          {(state.map_notes ?? []).length > 0 && (
            <ul className="kr-notes-list" style={{ marginTop: "12px" }}>
              {(state.map_notes ?? []).map((note) => (
                <li key={note.note_id} className="kr-note-item">
                  <span className="kr-mono-meta">
                    {note.game_ms != null ? time(note.game_ms) : "Map note"} ·{" "}
                    {!seriesClosed && note.carry_to_next ? "Carries next" : note.source}
                  </span>
                  <p>{note.text}</p>
                </li>
              ))}
            </ul>
          )}
        </details>
      )}

      {!stale && <PlanMonitorPanel key={state.workspace_id + ":" + state.context.map_id} state={state} mode="replay" disabled={disabled} onAuthError={onAuthError} />}

      <section className="panel recommendations-panel">
        <div className="panel-heading">
          <div>
            <div className="section-kicker">CONNECTED TO YOUR PLAN</div>
            <h2>Decision window</h2>
          </div>
          {!stale && <span className="subtle-count">{relevant.filter(r => r.kind === "ACTION_OPTION").length} available options</span>}
        </div>
        {stale && <p>Current advice and Q&A are paused until the workspace refreshes.</p>}
        {!stale && relevant.length === 0 && (
          <div className="advice-empty">
            <Icon name="shield" size={24} />
            <div>
              <h3>No actionable option right now</h3>
              <p>
                Required conditions are unknown, unmet, or outside the current
                window. Your active plan remains available.
              </p>
            </div>
          </div>
        )}
        {relevant.map((recommendation) => (
          <article
            className="recommendation"
            key={`${recommendation.recommendation_id}:${recommendation.revision}`}
          >
            <div className="recommendation-top">
              <Badge
                tone={
                  recommendation.kind === "ACTION_OPTION"
                    ? "positive"
                    : "neutral"
                }
              >
                {words(recommendation.kind)}
              </Badge>

            </div>
            <h3>{recommendation.action_text}</h3>
            <p>{recommendation.goal}</p>
            <div className="recommendation-basis">
              <Icon
                name={recommendation.kind === "ACTION_OPTION" ? "plan" : "info"}
                size={14}
              />
              {recommendation.kind === "ACTION_OPTION"
                ? `${words(recommendation.action_basis)} · current prerequisites checked`
                : "Information check · no action admitted"}
            </div>
            <div className="decision-ledger">
              <div>
                <span>Coach response</span>
                <strong>{words(recommendation.coach_response)}</strong>
              </div>
              <div>
                <span>Observed execution</span>
                <strong>{words(recommendation.execution_status)}</strong>
              </div>
            </div>
            <p className="microcopy">
              {recommendation.kind === "ACTION_OPTION"
                ? "Accepting records your intent. Execution requires separate evidence."
                : "Acknowledging records that you have seen the check. Missing conditions remain unknown."}
            </p>
          </article>
        ))}
        {prior.length > 0 && (
          <details className="past-options">
            <summary>
              Earlier options <span>{prior.length}</span>
              <Icon name="chevron" size={14} />
            </summary>
            <div>
              {prior.map((recommendation) => (
                <div
                  className="past-option"
                  key={`${recommendation.recommendation_id}:${recommendation.revision}`}
                >
                  <div>
                    <Badge tone="warning">
                      {words(recommendation.lifecycle)}
                    </Badge>
                    <strong>History · {time(recommendation.created_cursor_game_ms)} · {words(recommendation.kind)}</strong>
                  </div>
                  <p>
                    {recommendation.withdrawal_reason
                      ? words(recommendation.withdrawal_reason)
                      : recommendation.reason_codes.map(words).join(" · ")}
                  </p>
                  <span>
                    Coach: {words(recommendation.coach_response)} · execution:{" "}
                    {words(recommendation.execution_status)}
                  </span>
                </div>
              ))}
            </div>
          </details>
        )}
      </section>

      {preview && active && !stale && (
        <section className="result-ready">
          <div className="result-ready-icon">
            <Icon name="check" size={24} />
          </div>
          <div>
            <div className="section-kicker">MAP COMPLETION DISCLOSED</div>
            <h3>{state.series.teams.find(team => team.team_id === preview.winner_team_id)?.name} wins map {preview.game_no}</h3>
            <p>
              {state.series.teams.map(team => team.name).join(" / ")} · Current score {state.series.teams.map(team => preview.current_scores[team.team_id]).join("–")}
              {" · "}After confirmation {state.series.teams.map(team => preview.projected_scores[team.team_id]).join("–")}.
              {" "}Event {preview.event_id} disclosed at {time(preview.available_game_ms)}. Confirm to record the score and Fearless picks.
            </p>
          </div>
          <div className="role-action-group">
            <Button
              onClick={onReview}
              disabled={disabled || !canConfirmReview}
              title={!canConfirmReview ? "Coach authority required" : undefined}
            >
              Confirm result & review
            </Button>
            {!canConfirmReview && (
              <span className="role-authority-hint">Coach authority required</span>
            )}
          </div>
        </section>
      )}

      <section className="panel event-panel">
        <div className="panel-heading">
          <h2>Observation trail</h2>
          <Badge tone="muted">{replay.revealed_events.length} disclosed</Badge>
        </div>
        {replay.revealed_events.length === 0 ? (
          <p className="empty-events">
            No observations have been disclosed at this cursor.
          </p>
        ) : (
          <ol className="event-list">
            {replay.revealed_events.map((event) => (
              <li key={event.event_id}>
                <time>{time(event.game_ms)}</time>
                <span className="event-dot" />
                <div>
                  <p>{event.label}</p>
                  {event.available_game_ms !== event.game_ms && (
                    <small>Available at {time(event.available_game_ms)}</small>
                  )}
                </div>
              </li>
            ))}
          </ol>
        )}
      </section>
    </>
  );
}
