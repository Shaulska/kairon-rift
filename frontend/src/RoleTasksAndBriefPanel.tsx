// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { useObjectiveClocks } from "./useObjectiveClocks";
import { Icon } from "./Icons";
import { useEffect, useRef, useState, type FormEvent } from "react";
import type { MapNote, RoleTask } from "../../contracts/generated/http";
import { RoleMark, roleOrder as ROLES } from "./RoleMark";
import type { WorkspaceSnapshot } from "./types";
import { Badge, Button } from "./WorkspaceUi";

type Role = RoleTask["role"];

export function StaffActionHistory({ state }: { state: WorkspaceSnapshot }) {
  const entries = state.staff_action_history;
  if (!entries?.length) return null;
  const ids = new Set(entries.map(entry => entry.action_id));
  return <details className="kr-staff-history" key={state.workspace_id}>
    <summary>Staff action &amp; correction history ({entries.length})</summary>
    <ol>
      {entries.map(entry => {
        const parent = entry.parent_action_id;
        const link = entry.decision_state === "CORRECTED" ? "Corrects" :
          entry.decision_state === "REVOKED" ? "Revokes" : "Recommendation";
        return <li key={entry.action_id} tabIndex={-1} id={"staff-action-" + entry.action_id}>
          <strong>Map {entry.map_no} · {entry.decision_state}</strong>
          <span>{entry.summary}</span>
          <small>{entry.actor_id} · rev {entry.source_revision} · <time dateTime={entry.recorded_at}>
            {entry.recorded_at.slice(0, 19).replace("T", " ")} UTC
          </time></small>
          {parent && (ids.has(parent)
            ? <a href={"#staff-action-" + parent}>{link} {parent}</a>
            : <small>{link} {parent}</small>)}
          <details><summary>Receipt and context</summary>
            <code>{entry.kind} · {entry.action_id}</code>
            <code>{entry.context_hash}</code>
          </details>
        </li>;
      })}
    </ol>
  </details>;
}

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
    source_note_id?: string;
    role: Role;
    phase: string;
    trigger: string;
    fallback: string;
    audience: "STAFF_ONLY" | "PLAYER_VISIBLE";
    revoke?: boolean;
    wasPlayerVisible?: boolean;
  }) => Promise<boolean>;
  onIssueBrief: () => Promise<void>;
  onRevokeBrief: () => Promise<void>;
  onOpenBriefModal?: () => void;
}) {
  const clocks = useObjectiveClocks(state.context.patch_id);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editingWasPlayerVisible, setEditingWasPlayerVisible] = useState(false);
  const [role, setRole] = useState<Role | "">("");
  const initialNote = state.carried_notes?.find(note => note.note_id === initialNoteId);
  const [source, setSource] = useState<MapNote | undefined>(initialNote);
  const [phase, setPhase] = useState("");
  const [trigger, setTrigger] = useState("");
  const [action, setAction] = useState("");
  const instruction = action.trim() ? trigger.trim() + " → " + action.trim() : trigger.trim();
  const roleSelect = useRef<HTMLSelectElement>(null);
  const briefActions = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!initialNoteId) return;
    roleSelect.current?.focus();
    clearNote();
  }, [initialNoteId, clearNote]);
  const [fallback, setFallback] = useState("");
  const [shareWithPlayers, setShareWithPlayers] = useState(false);

  const plan = state.plan;
  const tasks = plan?.role_tasks ?? [];
  const currentTasks = tasks.filter(task => !task.revoked_at);
  const playerCount = currentTasks.filter(task => task.audience === "PLAYER_VISIBLE").length;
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
    setRole("");
    setSource(undefined);
    setAction("");
    setPhase("");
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
    const [when, ...rest] = task.trigger.split(" → ");
    setTrigger(when);
    setAction(rest.join(" → "));
    setSource(state.carried_notes?.find(note => note.note_id === task.source_note_id));
    setFallback(task.fallback);
    setShareWithPlayers(task.audience === "PLAYER_VISIBLE");
  }

  async function submitTask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!formAllowed || !role || instruction.length > 240 || (source && !action.trim()) || !trigger.trim() || !fallback.trim() || !phase.trim()) return;
    const audience: "STAFF_ONLY" | "PLAYER_VISIBLE" =
      isCoach && shareWithPlayers ? "PLAYER_VISIBLE" : "STAFF_ONLY";
    const saved = await onSaveTask({
      ...(editingId ? { task_id: editingId } : {}),
      role,
      phase: phase.trim(),
      trigger: instruction,
      source_note_id: source?.note_id,
      fallback: fallback.trim(),
      audience,
      wasPlayerVisible: editingWasPlayerVisible,
    });
    if (saved) resetForm();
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

      <StaffActionHistory state={state} />
      <div className="kr-brief-controls" data-testid="dual-brief-controls">
        <div className="kr-peek-card-head">
          <strong>
            {playerCount} player {playerCount === 1 ? "task" : "tasks"} · {currentTasks.length - playerCount} staff-only
          </strong>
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
            <Badge tone="muted">Not issued yet</Badge>
          )}
        </div>

        <div className="kr-brief-actions" ref={briefActions} tabIndex={-1}>
          {activeBrief && (
            <Button disabled={disabled || !onOpenBriefModal} onClick={onOpenBriefModal}
              title="Preview & Export Dual Brief">
              Open Brief Export
            </Button>
          )}
          <Button
            className="kr-issue-brief"
            variant={activeBrief ? "secondary" : "primary"}
            disabled={disabled || !onOpenBriefModal || !isCoach || !planActive}
            title={
              !isCoach
                ? "Coach authority required"
                : !planActive
                  ? "Activate the current map plan before issuing a brief"
                  : "Issue Brief"
            }
            onClick={() => {
              // The issue button is disabled during the write. Keep its group as the opener.
              briefActions.current?.focus({ preventScroll: true });
              void onIssueBrief();
            }}
          >
            Issue &amp; Export Brief
          </Button>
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
        <p className="microcopy">
          Players will see {playerCount} of {currentTasks.length} saved tasks.
          Only coach-approved tasks are shared. Staff notes, scouting and context hashes stay private.
        </p>
        {!isCoach && (
          <p className="role-authority-hint">
            Coach authority required to issue or revoke briefs.
          </p>
        )}
      </div>

      {!plan ? (
        <p className="body-muted">
          Lock the Map {state.series.game_no} draft to create a plan before adding role tasks
          or issuing briefs.
        </p>
      ) : (
        <>
          {tasks.length > 0 && (
            <div className="kr-peek-list" data-testid="role-tasks-list">
              {tasks.map((task) => {
                const revoked = Boolean(task.revoked_at);
                const playerVisible = task.audience === "PLAYER_VISIBLE";
                const lockedForAnalyst = !isCoach && playerVisible;
                return (
                  <article
                    key={task.task_id}
                    data-audience={task.audience}
                    className={`kr-task-card ${revoked ? "is-revoked" : ""}`}
                    data-testid={`role-task-${task.task_id}`}
                  >
                    <div className="kr-task-head">
                      <span className="kr-roster-role-label">
                        <RoleMark lane={task.role} /> <strong className="kr-phase">{task.phase}</strong>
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
                        <Icon name={revoked ? "close" : playerVisible ? "eye" : "lock"} size={14} />
                        {revoked
                          ? "Revoked"
                          : playerVisible
                            ? "Player visible"
                            : "Staff only"}
                      </Badge>
                    </div>
                    {state.carried_notes?.filter(n => n.note_id === task.source_note_id).map(n =>
                      <small key={n.note_id}>Staff source · {notePhase(n)} · {n.text}</small>)}
                    <dl className="kr-task-facts">
                      <div>
                        <dt>{task.trigger.includes(" → ") ? "When → Action" : "Trigger"}</dt>
                        <dd>{task.trigger}</dd>
                      </div>
                      <div>
                        <dt>Fallback</dt>
                        <dd>{task.fallback}</dd>
                      </div>
                    </dl>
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
                  disabled={!formAllowed || Boolean(trigger || fallback || action)}
                  onClick={() => {
                    setSource(note);
                    setRole("");
                    setPhase("");
                    roleSelect.current?.focus();
                    setShareWithPlayers(false);
                  }}>Use Map {note.map_no} note · {note.text.slice(0,60)}{note.text.length > 60 && "…"}</button>
              ))}
              {source && <p>Staff source · {notePhase(source)} · {source.text}</p>}
              <div className="kr-form-row">
                <label className="planning-field">
                  Role
                  <select
                    required ref={roleSelect}
                    aria-label="Task role"
                    value={role}
                    disabled={!formAllowed}
                    onChange={(e) => setRole(e.target.value as Role)}
                  >
                    <option value="" disabled>Choose a role</option>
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
                    aria-label="Task phase" placeholder="First dragon setup"
                    type="text"
                    required
                    maxLength={80}
                    value={phase}
                    disabled={!formAllowed}
                    onChange={(e) => setPhase(e.target.value)}
                  />
                </label>
              </div>
              <div className="kr-presets" role="group" aria-label="Phase presets">
                {["Lv1–3", ...clocks.presets.map(p => p.label), "Mid-game"].map(value =>
                  <button type="button" key={value} disabled={!formAllowed}
                    aria-pressed={phase === value} onClick={() => setPhase(value)}>{value}</button>)}
              </div>
              <label className="planning-field">
                When
                <input
                  aria-label="Task trigger"
                  type="text"
                  required
                  maxLength={240}
                  placeholder="Mid and bot can move"
                  value={trigger}
                  disabled={!formAllowed}
                  onChange={(e) => setTrigger(e.target.value)}
                />
              </label>
              <label className="planning-field">
                Action
                <input aria-label="Task action" type="text" maxLength={240} required={Boolean(source)}
                  placeholder="Move to river together" value={action} disabled={!formAllowed}
                  onChange={e => setAction(e.target.value)}/>
                <small>{instruction.length}/240 · {instruction || "Condition → action"}</small>
              </label>
              <label className="planning-field">
                If the condition fails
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
                  disabled={!formAllowed || !role || !phase.trim() || !trigger.trim() || !fallback.trim() ||
                    instruction.length > 240 || Boolean(source && !action.trim())}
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
    </section>
  );
}
