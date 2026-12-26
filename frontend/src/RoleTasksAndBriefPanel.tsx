// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { useEffect, useRef, useState, type FormEvent } from "react";
import type { MapNote, RoleTask } from "../../contracts/generated/http";
import { KaironIcon, type KaironIconName } from "./components/icons";
import type { WorkspaceSnapshot } from "./types";
import { Badge, Button } from "./WorkspaceUi";

type Role = RoleTask["role"];
const ROLES: Role[] = ["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT"];

const ROLE_ICON: Record<Role, KaironIconName> = {
  TOP: "role-top",
  JUNGLE: "role-jungle",
  MIDDLE: "role-mid",
  BOTTOM: "role-bot",
  SUPPORT: "role-support",
};

function notePhase(note: MapNote) {
  if (note.game_ms == null) return `Map ${note.map_no} review`;
  const time = [Math.floor(note.game_ms / 60000), Math.floor(note.game_ms / 1000) % 60]
    .map(value => String(value).padStart(2, "0")).join(":");
  return `Map ${note.map_no} review · ${time}`;
}

export function RoleTasksAndBriefPanel({
  initialNoteId,
  clearNote,
  state,
  disabled,
  canEditTasks,
  isCoach,
  onSaveTask,
  onIssueBrief,
  onRevokeBrief,
  onOpenBriefModal,
}: {
  initialNoteId: string | null;
  clearNote: () => void;
  state: WorkspaceSnapshot;
  disabled: boolean;
  canEditTasks: boolean;
  isCoach: boolean;
  onSaveTask: (fields: {
    task_id?: string;
    role: Role;
    phase: string;
    trigger: string;
    fallback: string;
    audience: "STAFF_ONLY" | "PLAYER_VISIBLE";
    revoke?: boolean;
    wasPlayerVisible?: boolean;
  }) => Promise<void>;
  onIssueBrief: () => Promise<void>;
  onRevokeBrief: () => Promise<void>;
  onOpenBriefModal: () => void;
}) {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editingWasPlayerVisible, setEditingWasPlayerVisible] = useState(false);
  const [role, setRole] = useState<Role>("TOP");
  const initialNote = state.carried_notes?.find(note => note.note_id === initialNoteId);
  const [phase, setPhase] = useState(() => initialNote ? notePhase(initialNote) : "05:00-06:00 · First Grubs");
  const [trigger, setTrigger] = useState(() => initialNote?.text.slice(0, 240) ?? "");
  const [truncated, setTruncated] = useState(() => (initialNote?.text.length ?? 0) > 240);
  const roleSelect = useRef<HTMLSelectElement>(null);
  useEffect(() => {
    if (!initialNoteId) return;
    roleSelect.current?.focus();
    clearNote();
  }, [initialNoteId, clearNote]);
  const [fallback, setFallback] = useState("");
  const [shareWithPlayers, setShareWithPlayers] = useState(false);

  const plan = state.plan;
  const tasks = plan?.role_tasks ?? [];
  const stageEditable =
    Boolean(plan) && state.stage !== "REVIEW" && state.stage !== "COMPLETE";
  const formAllowed = canEditTasks && stageEditable && !disabled;

  const activeBrief = state.active_brief;
  const latestMapBrief = [...(state.briefs ?? [])]
    .reverse()
    .find((b) => b.map_no === state.series.game_no);
  const planActive = plan?.lifecycle === "ACTIVE";

  function resetForm() {
    setEditingId(null);
    setEditingWasPlayerVisible(false);
    setRole("TOP");
    setPhase("05:00-06:00 · First Grubs");
    setTruncated(false);
    setTrigger("");
    setFallback("");
    setShareWithPlayers(false);
  }

  function startEdit(task: RoleTask) {
    setEditingId(task.task_id);
    setEditingWasPlayerVisible(
      task.audience === "PLAYER_VISIBLE" && !task.revoked_at,
    );
    setRole(task.role);
    setPhase(task.phase);
    setTrigger(task.trigger);
    setFallback(task.fallback);
    setShareWithPlayers(task.audience === "PLAYER_VISIBLE");
  }

  async function submitTask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!formAllowed || !trigger.trim() || !fallback.trim() || !phase.trim()) return;
    const audience: "STAFF_ONLY" | "PLAYER_VISIBLE" =
      isCoach && shareWithPlayers ? "PLAYER_VISIBLE" : "STAFF_ONLY";
    await onSaveTask({
      ...(editingId ? { task_id: editingId } : {}),
      role,
      phase: phase.trim(),
      trigger: trigger.trim(),
      fallback: fallback.trim(),
      audience,
      wasPlayerVisible: editingWasPlayerVisible,
    });
    resetForm();
  }

  return (
    <section id="role-tasks" tabIndex={-1} className="panel" aria-label="Role tasks and dual brief">
      <div className="panel-heading">
        <div>
          <p className="section-kicker">MAP {state.series.game_no} · EXECUTION TASKS</p>
          <h2>Role tasks &amp; Dual Brief</h2>
        </div>
        <Badge tone="muted">
          {tasks.length} {tasks.length === 1 ? "task" : "tasks"}
        </Badge>
      </div>

      {!plan ? (
        <p className="body-muted">
          Lock the Map {state.series.game_no} draft to create a plan before adding role tasks
          or issuing briefs.
        </p>
      ) : (
        <>
          {tasks.length === 0 ? (
            <p className="body-muted">
              No role tasks authored yet. Add concise triggers and fallbacks for staff or players.
            </p>
          ) : (
            <div className="kr-peek-list" data-testid="role-tasks-list">
              {tasks.map((task) => {
                const revoked = Boolean(task.revoked_at);
                const playerVisible = task.audience === "PLAYER_VISIBLE";
                const lockedForAnalyst = !isCoach && playerVisible;
                return (
                  <article
                    key={task.task_id}
                    className={`kr-task-card ${revoked ? "is-revoked" : ""}`}
                    data-testid={`role-task-${task.task_id}`}
                  >
                    <div className="kr-task-head">
                      <span className="kr-roster-role-label">
                        <KaironIcon name={ROLE_ICON[task.role]} size={15} />
                        <strong>{task.role}</strong> · {task.phase}
                      </span>
                      <Badge
                        tone={
                          revoked
                            ? "warning"
                            : playerVisible
                              ? "positive"
                              : "muted"
                        }
                      >
                        {revoked
                          ? "Revoked"
                          : playerVisible
                            ? "Player visible"
                            : "Staff only"}
                      </Badge>
                    </div>
                    <p>
                      <strong>Trigger:</strong> {task.trigger}
                    </p>
                    <p className="body-muted">
                      <strong>Fallback:</strong> {task.fallback}
                    </p>
                    {canEditTasks && stageEditable && (
                      <div className="kr-brief-actions">
                        <Button
                          variant="ghost"
                          disabled={disabled || lockedForAnalyst}
                          title={lockedForAnalyst ? "Coach authority required" : undefined}
                          onClick={() => startEdit(task)}
                        >
                          Edit
                        </Button>
                        {!revoked && (
                          <Button
                            variant="ghost"
                            disabled={disabled || !isCoach}
                            title={!isCoach ? "Coach authority required" : undefined}
                            onClick={() =>
                              void onSaveTask({
                                task_id: task.task_id,
                                role: task.role,
                                phase: task.phase,
                                trigger: task.trigger,
                                fallback: task.fallback,
                                audience:
                                  task.audience === "PLAYER_VISIBLE"
                                    ? "PLAYER_VISIBLE"
                                    : "STAFF_ONLY",
                                revoke: true,
                                wasPlayerVisible: playerVisible,
                              })
                            }
                          >
                            Revoke
                          </Button>
                        )}
                        {lockedForAnalyst && (
                          <span className="role-authority-hint">
                            Coach authority required
                          </span>
                        )}
                      </div>
                    )}
                  </article>
                );
              })}
            </div>
          )}

          {canEditTasks && stageEditable && (
            <form className="kr-task-form" onSubmit={(e) => void submitTask(e)}>
              <h3>{editingId ? "Edit role task" : "Add role task"}</h3>
              {!editingId && state.carried_notes?.map(note => (
                <button key={note.note_id} type="button" className="button button-secondary"
                  disabled={!formAllowed || Boolean(trigger || fallback)}
                  onClick={() => {
                    setPhase(notePhase(note));
                    setTrigger(note.text.slice(0, 240));
                    setTruncated(note.text.length > 240);
                    roleSelect.current?.focus();
                    setShareWithPlayers(false);
                  }}>Use Map {note.map_no} note · {note.text.slice(0,60)}{note.text.length > 60 && "…"}</button>
              ))}
              <div className="kr-form-row">
                <label className="planning-field">
                  Role
                  <select
                    ref={roleSelect}
                    aria-label="Task role"
                    value={role}
                    disabled={!formAllowed}
                    onChange={(e) => setRole(e.target.value as Role)}
                  >
                    {ROLES.map((r) => (
                      <option key={r} value={r}>
                        {r}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="planning-field">
                  Phase
                  <input
                    aria-label="Task phase"
                    type="text"
                    required
                    maxLength={80}
                    value={phase}
                    disabled={!formAllowed}
                    onChange={(e) => setPhase(e.target.value)}
                  />
                </label>
              </div>
              {truncated && <p role="status">Only the first 240 characters were copied. Check the trigger before saving.</p>}
              <label className="planning-field">
                Trigger
                <input
                  aria-label="Task trigger"
                  type="text"
                  required
                  maxLength={240}
                  placeholder="Crash wave three before stepping to river"
                  value={trigger}
                  disabled={!formAllowed}
                  onChange={(e) => setTrigger(e.target.value)}
                />
              </label>
              <label className="planning-field">
                Fallback
                <input
                  aria-label="Task fallback"
                  type="text"
                  required
                  maxLength={240}
                  placeholder="Concede river and soak plates"
                  value={fallback}
                  disabled={!formAllowed}
                  onChange={(e) => setFallback(e.target.value)}
                />
              </label>
              <label
                className="kr-checkbox-row"
                title={!isCoach ? "Coach authority required" : undefined}
              >
                <input
                  type="checkbox"
                  checked={isCoach ? shareWithPlayers : false}
                  disabled={!formAllowed || !isCoach}
                  onChange={(e) => setShareWithPlayers(e.target.checked)}
                />
                <span>Share with players</span>
                {!isCoach && (
                  <span className="role-authority-hint">Coach authority required</span>
                )}
              </label>
              <div className="kr-brief-actions">
                <Button
                  type="submit"
                  variant="secondary"
                  disabled={!formAllowed || !trigger.trim() || !fallback.trim()}
                >
                  {editingId ? "Update role task" : "Save role task"}
                </Button>
                {editingId && (
                  <Button variant="ghost" onClick={resetForm}>
                    Cancel edit
                  </Button>
                )}
              </div>
            </form>
          )}
        </>
      )}

      <div className="kr-brief-controls" data-testid="dual-brief-controls">
        <div className="kr-peek-card-head">
          <h3>Dual Brief (Staff &amp; Players)</h3>
          {activeBrief ? (
            <Badge tone="positive" dot>
              Brief v{activeBrief.brief_version} · ACTIVE
            </Badge>
          ) : latestMapBrief?.status === "REVOKED" ? (
            <Badge tone="warning">
              Brief v{latestMapBrief.brief_version} · REVOKED (
              {latestMapBrief.revoked_reason ?? "REVOKED"})
            </Badge>
          ) : (
            <Badge tone="muted">No brief issued</Badge>
          )}
        </div>

        <p className="microcopy">
          Player briefs include only Coach-approved player-visible tasks and omit staff notes,
          scouting details, and raw context hashes.
        </p>

        <div className="kr-brief-actions">
          <Button
            disabled={disabled || !isCoach || !planActive}
            title={
              !isCoach
                ? "Coach authority required"
                : !planActive
                  ? "Activate the current map plan before issuing a brief"
                  : undefined
            }
            onClick={() => void onIssueBrief()}
          >
            Issue &amp; Export Brief
          </Button>
          {activeBrief && (
            <Button variant="secondary" disabled={disabled} onClick={onOpenBriefModal}>
              Open Brief Export
            </Button>
          )}
          {activeBrief && isCoach && (
            <Button
              variant="ghost"
              disabled={disabled}
              onClick={() => void onRevokeBrief()}
            >
              Revoke brief
            </Button>
          )}
        </div>
        {!isCoach && (
          <p className="role-authority-hint">
            Coach authority required to issue or revoke briefs.
          </p>
        )}
      </div>
    </section>
  );
}
