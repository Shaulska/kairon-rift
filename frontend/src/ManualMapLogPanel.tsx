// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { useObjectiveClocks } from "./useObjectiveClocks";
import { useRef, useState, type FormEvent } from "react";
import type { MapNote } from "../../contracts/generated/http";
import type { WorkspaceSnapshot } from "./types";
import { Badge, Button, time } from "./WorkspaceUi";

const NOTE_LIMIT = 400;

function parseClockToMs(raw: string): number | null {
  const cleaned = raw.trim();
  if (!cleaned) return null;
  const match = /^(\d{1,3}):([0-5]\d)$/.exec(cleaned);
  if (!match) return null;
  return (Number(match[1]) * 60 + Number(match[2])) * 1000;
}

function formatMsToClock(ms: number | null | undefined): string {
  if (ms == null) return "";
  const totalSec = Math.floor(ms / 1000);
  const mins = Math.floor(totalSec / 60);
  const secs = totalSec % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export function ManualMapLogPanel({
  state,
  disabled,
  canNote,
  canRecordResult,
  isCoach,
  onSaveNote,
  onRecordResult,
  onIssueBrief,
  onOpenBrief,
  onOpenDraft,
  onOpenPlan,
}: {
  state: WorkspaceSnapshot;
  disabled: boolean;
  canNote: boolean;
  canRecordResult: boolean;
  isCoach: boolean;
  onSaveNote: (fields: {
    note_id?: string;
    game_ms?: number | null;
    text: string;
    source: "MANUAL";
    carry_to_next: boolean;
  }) => Promise<void>;
  onRecordResult: (winnerTeamId: string) => Promise<void>;
  onIssueBrief: () => Promise<void>;
  onOpenBrief?: () => void;
  onOpenDraft: () => void;
  onOpenPlan: () => void;
}) {
  const clocks = useObjectiveClocks(state.context.patch_id);
  const [editingNoteId, setEditingNoteId] = useState<string | null>(null);
  const [clockText, setClockText] = useState("");
  const [noteText, setNoteText] = useState("");
  const noteInput = useRef<HTMLInputElement>(null);
  const [carryToNext, setCarryToNext] = useState(false);
  const [clockError, setClockError] = useState<string | null>(null);

  const staffTeamId = state.context.perspective.team_id ?? state.series.teams[0]?.team_id ?? "";
  const staffTeam = state.series.teams.find((t) => t.team_id === staffTeamId) ?? state.series.teams[0];
  const opponentTeam = state.series.teams.find((t) => t.team_id !== staffTeam?.team_id) ?? state.series.teams[1];

  const notes = state.map_notes ?? [];
  const tasks = (state.plan?.role_tasks ?? []).filter((t) => !t.revoked_at);
  const activeBrief = state.active_brief;
  const planActive = state.plan?.lifecycle === "ACTIVE";
  const resultReady =
    Boolean(state.draft.locked && state.plan) &&
    (state.stage === "REPLAY" || state.stage === "PLAN");

  function resetForm() {
    setEditingNoteId(null);
    setClockText("");
    setNoteText("");
    setCarryToNext(false);
    setClockError(null);
  }

  function startEdit(note: MapNote) {
    setEditingNoteId(note.note_id);
    setClockText(formatMsToClock(note.game_ms));
    setNoteText(note.text);
    setCarryToNext(Boolean(note.carry_to_next));
    setClockError(null);
  }

  async function submitNote(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canNote || disabled || !noteText.trim()) return;
    let gameMs: number | null = null;
    if (clockText.trim()) {
      const parsed = parseClockToMs(clockText);
      if (parsed === null) {
        setClockError("Use MM:SS format (for example, 08:30) or leave blank.");
        return;
      }
      gameMs = parsed;
    }
    setClockError(null);
    await onSaveNote({
      ...(editingNoteId ? { note_id: editingNoteId } : {}),
      game_ms: gameMs,
      text: noteText.trim(),
      source: "MANUAL",
      carry_to_next: carryToNext,
    });
    resetForm();
  }

  if (!state.draft.locked) {
    return <section className="panel evidence-stack">
      <h2>Finish draft to prepare this map.</h2>
      <Button onClick={onOpenDraft}>Open Draft</Button>
    </section>;
  }

  const pendingPlan = state.stage === "PLAN" && !planActive;
  const recordOnly = state.readiness?.status === "POOL_CONFLICT" || state.readiness?.stale;
  return (
    <div className="kr-plan-col" data-testid="manual-map-log-panel">
      {pendingPlan && <section className="panel evidence-stack">
        <h2>{recordOnly ? "Pool check required · Record the result only." : "Activate the plan to start the log."}</h2>
        <Button onClick={onOpenPlan}>Open Plan</Button>
      </section>}
      <div className="kr-inline-banner kr-inline-banner--accent" role="status">
        <div>
          <strong>Manual series · No automated replay telemetry</strong>{" "}
          <span className="kr-mono-meta kr-log-hint">Notes and the map result are recorded separately.</span>
        </div>
        <Badge tone="accent">Map {state.series.game_no} · {state.stage === "REPLAY" ? "Live log" : "Manual notes"}</Badge>
      </div>

      <div className="kr-manual-log-grid">
        <section className="panel" aria-label="Quick map log">
          <div className="panel-heading">
            <div>
              <p className="section-kicker">TIMESTAMPED MANUAL NOTES</p>
              <h2>Quick Map Log</h2>
            </div>
            <Badge tone="muted">{notes.length} saved</Badge>
          </div>

          <form className="kr-task-form" onSubmit={(e) => void submitNote(e)}>
            <div className="kr-form-row">
              <label className="planning-field">
                Game clock (MM:SS, optional)
                <input
                  aria-label="Map note clock"
                  type="text"
                  placeholder="08:30"
                  maxLength={6}
                  value={clockText}
                  disabled={disabled || !canNote}
                  onChange={(e) => {
                    setClockText(e.target.value);
                    setClockError(null);
                  }}
                />
              </label>
              <label className="kr-checkbox-row" style={{ alignSelf: "end", paddingBottom: "8px" }}>
                <input
                  type="checkbox"
                  checked={carryToNext}
                  disabled={disabled || !canNote}
                  onChange={(e) => setCarryToNext(e.target.checked)}
                />
                <span>Carry to next map</span>
              </label>
            </div>
            <div className="kr-presets kr-time-presets" role="group" aria-label="Clock presets">
              {clocks.presets.map(({ time: value, label }) =>
                <button type="button" key={value} disabled={disabled || !canNote}
                  aria-pressed={clockText === value} onClick={() => {
                    setClockText(value);
                    setClockError(null);
                  }}>{value} · {label}</button>)}
            </div>
            {clockError && <p role="alert">{clockError}</p>}
            <div className="kr-presets" role="group" aria-label="Note tags">
              {["Wave/Prio", "Vision", "Objective", "Fight"].map(tag => {
                const prefix = `[${tag}] `;
                const tagged = noteText.startsWith(prefix) ? noteText : prefix + noteText;
                return <button type="button" key={tag} disabled={disabled || !canNote || tagged.length > NOTE_LIMIT}
                  onClick={() => {
                    setNoteText(tagged);
                    noteInput.current?.focus();
                  }}>{tag}</button>;
              })}
            </div>
            <label className="planning-field">
              Map note
              <input
                ref={noteInput}
                aria-label="Map note text"
                type="text"
                required
                maxLength={NOTE_LIMIT}
                placeholder="Track enemy jungler level-3 invade timing"
                value={noteText}
                disabled={disabled || !canNote}
                onChange={(e) => setNoteText(e.target.value)}
              />
            </label>
            <div className="kr-brief-actions">
              <Button
                type="submit"
                variant="secondary"
                disabled={disabled || !canNote || !noteText.trim()}
              >
                {editingNoteId ? "Update note" : "Save note"}
              </Button>
              {editingNoteId && (
                <Button variant="ghost" onClick={resetForm}>
                  Cancel
                </Button>
              )}
            </div>
          </form>

          <div className="kr-peek-list" style={{ marginTop: "12px" }}>
            {notes.length === 0 ? (
              <p className="body-muted">{canNote && state.stage === "REPLAY" ? "Add the first timestamped note." : "No notes yet."}</p>
            ) : (
              notes.map((note) => (
                <article key={note.note_id} className="kr-note-item">
                  <div className="kr-peek-card-head">
                    <div className="kr-note-meta">
                      <span className="kr-note-time">{note.game_ms != null ? time(note.game_ms) : "No time"}</span>
                      <Badge tone="muted">{note.source}</Badge>
                      {note.carry_to_next && <Badge tone="positive">Carried → Next map</Badge>}
                    </div>
                    <div className="kr-brief-actions">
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
                              source: "MANUAL",
                              carry_to_next: e.target.checked,
                            })
                          }
                        />
                        <span>Carry</span>
                      </label>
                      {canNote && (
                        <Button
                          variant="ghost"
                          disabled={disabled}
                          onClick={() => startEdit(note)}
                        >
                          Edit
                        </Button>
                      )}
                    </div>
                  </div>
                  <p>{note.text}</p>
                </article>
              ))
            )}
          </div>
        </section>

        <div className="kr-plan-col">
          <section className="panel" aria-label="Record map result">
            <div className="panel-heading">
              <div>
                <p className="section-kicker">MAP {state.series.game_no} OUTCOME · COACH AUTHORITY</p>
                <h2>Record map result</h2>
              </div>
              <Badge tone="neutral">1-click</Badge>
            </div>
            <p className="body-muted">
              Confirm the winner for Map {state.series.game_no} to update the series score,
              lock Fearless picks, and open Step 4 (Review).
            </p>
            <div className="kr-result-buttons" style={{ marginTop: "12px" }}>
              <Button
                disabled={disabled || !canRecordResult || !resultReady || !staffTeam}
                title={!canRecordResult ? "Coach authority required" : undefined}
                icon="check"
                onClick={() => staffTeam && void onRecordResult(staffTeam.team_id)}
              >
                We Won
              </Button>
              <Button
                variant="secondary"
                disabled={disabled || !canRecordResult || !resultReady || !opponentTeam}
                title={!canRecordResult ? "Coach authority required" : undefined}
                onClick={() => opponentTeam && void onRecordResult(opponentTeam.team_id)}
              >
                We Lost
              </Button>
            </div>
            <p className="microcopy" style={{ marginTop: "8px" }}>
              We Won records <strong>{staffTeam?.name ?? "Your team"}</strong>; We Lost records{" "}
              <strong>{opponentTeam?.name ?? "Opponent"}</strong>.
            </p>
            {!canRecordResult && (
              <p className="role-authority-hint" style={{ marginTop: "8px" }}>
                Coach authority required
              </p>
            )}
          </section>

          <section className="panel" aria-label="Active role tasks and brief shortcut">
            <div className="panel-heading">
              <div>
                <p className="section-kicker">STEP 2 SHORTCUT</p>
                <h3>Role tasks &amp; Dual Brief</h3>
              </div>
              <Badge tone={activeBrief ? "positive" : "muted"}>
                {activeBrief ? `Brief v${activeBrief.brief_version} · ACTIVE` : "No brief"}
              </Badge>
            </div>
            <p className="body-muted">
              {tasks.length} active role task{tasks.length === 1 ? "" : "s"} on Map {state.series.game_no}.
            </p>
            <div className="kr-brief-actions" style={{ marginTop: "12px" }}>
              {activeBrief ? (
                <Button variant="secondary" disabled={disabled || !onOpenBrief} onClick={onOpenBrief}>
                  Open Brief Export
                </Button>
              ) : (
                <Button
                  variant="secondary"
                  disabled={disabled || !onOpenBrief || !isCoach || !planActive}
                  title={!isCoach ? "Coach authority required" : undefined}
                  onClick={() => void onIssueBrief()}
                >
                  Issue &amp; Export Brief
                </Button>
              )}
              <Button variant="ghost" onClick={onOpenPlan}>
                Edit tasks in Plan
              </Button>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
