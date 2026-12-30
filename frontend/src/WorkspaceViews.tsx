// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { mapCount } from "./sampleSize";
import { lazy, Suspense, useState } from "react";
import type { AuthStatusResponse, CoachPlanEdits, RoleTask } from "../../contracts/generated/http";
import type { WorkspaceSnapshot } from "./types";
import { DraftWorkspace } from "./DraftWorkspace";
import { SeriesRosterPanel } from "./SeriesRosterPanel";
import { PlanAssessment, PlanRevisionComparison } from "./PlanAssessment";
import { SeriesPlanning } from "./SeriesPlanning";
import { RoleTasksAndBriefPanel } from "./RoleTasksAndBriefPanel";
import { Badge, Button } from "./WorkspaceUi";
import { useWorkspaceShell, type PeekTab, type View, stageView } from "./WorkspaceShellContext";
import { StrategyPanel } from "./StrategyPanel";

const archiveLabels = {
  LOCAL_GRID_ARCHIVE: "Local GRID archive",
  LEAGUEPEDIA_ARCHIVE: "Leaguepedia",
  SYNTHETIC_FIXTURE: "Synthetic fixture",
};

function EvidenceTime({ value }: { value: string }) {
  const stamp = new Date(value);
  if (Number.isNaN(stamp.getTime())) return <>{value}</>;
  return <time dateTime={value} title={value}>{stamp.toISOString().slice(0, 16).replace("T", " ")} UTC</time>;
}

const CarriedAdaptationBanner = lazy(() =>
  import("./PlanMonitorPanel").then((m) => ({ default: m.CarriedAdaptationBanner })),
);
const ManualMapLogPanel = lazy(() =>
  import("./ManualMapLogPanel").then((m) => ({ default: m.ManualMapLogPanel })),
);
const ReplayPanel = lazy(() =>
  import("./ReplayPanel").then((m) => ({ default: m.ReplayPanel })),
);
const ReviewPanel = lazy(() =>
  import("./ReviewPanel").then((m) => ({ default: m.ReviewPanel })),
);

const SoloqScrimsPanel = lazy(() =>
  import("./SoloqScrimsPanel").then((m) => ({ default: m.SoloqScrimsPanel })),
);
const PlaybookPanel = lazy(() =>
  import("./PlaybookPanel").then((m) => ({ default: m.PlaybookPanel })),
);
const ScoutingPanel = lazy(() =>
  import("./ScoutingPanel").then((m) => ({ default: m.ScoutingPanel })),
);
const ResearchLabPanel = lazy(() =>
  import("./ResearchLabPanel").then((m) => ({ default: m.ResearchLabPanel })),
);
const MetaPatchesPanel = lazy(() =>
  import("./MetaPatchesPanel").then((m) => ({ default: m.MetaPatchesPanel })),
);
const MatchupsPanel = lazy(() =>
  import("./MatchupsPanel").then((m) => ({ default: m.MatchupsPanel })),
);

const LAZY_FALLBACK = (
  <div className="operation-status" role="status">
    Loading view…
  </div>
);

export function WorkspaceViews({
  intentLoad, intentDraft, setIntentDraft, mapEdits, setMapEdits,
  state,
  view,
  onProposal,
  setView,
  auth,
  busy,
  stale,
  command,
  completeDraft,
  onLockDraft,
  onSaveRoleTask,
  onSaveMapNote,
  onRecordResult,
  onCorrectResult,
  onIssueBrief,
  onRevokeBrief,
  onOpenBriefModal,
  onOpenPeek,
  report,
  choose,
}: {
  intentLoad: number;
  mapEdits: CoachPlanEdits | null;
  setMapEdits: (edits: CoachPlanEdits | null) => void;
  intentDraft: Record<string,string>;
  setIntentDraft: (fields: Record<string,string>) => void;
  state: WorkspaceSnapshot;
  view: View;
  onProposal: (state: WorkspaceSnapshot) => void;
  setView: (view: View) => void;
  auth: AuthStatusResponse | null;
  busy: string | null;
  stale: boolean;
  command: (
    label: string,
    path: string,
    fields?: Record<string, unknown>,
    nextView?: View,
  ) => Promise<WorkspaceSnapshot | null>;
  completeDraft: () => Promise<void>;
  onLockDraft: () => Promise<void>;
  onSaveRoleTask: (fields: {
    task_id?: string;
    source_note_id?: string;
    role: RoleTask["role"];
    phase: string;
    trigger: string;
    fallback: string;
    audience: "STAFF_ONLY" | "PLAYER_VISIBLE";
    revoke?: boolean;
    wasPlayerVisible?: boolean;
  }) => Promise<boolean>;
  onSaveMapNote: (fields: {
    note_id?: string;
    game_ms?: number | null;
    text: string;
    source: "MANUAL" | "MONITOR";
    carry_to_next: boolean;
  }) => Promise<void>;
  onRecordResult: (winnerTeamId: string) => Promise<void>;
  onCorrectResult: (
    mapNo: number,
    winnerTeamId: string,
    reason: string,
  ) => Promise<void>;
  onIssueBrief: () => Promise<void>;
  onRevokeBrief: () => Promise<void>;
  onOpenBriefModal?: () => void;
  onOpenPeek: (tab: PeekTab) => void;
  report: (error: unknown) => void;
  choose: () => void;
}) {
  const [taskNoteId, setTaskNoteId] = useState<string | null>(null);
  const {density} = useWorkspaceShell();
  const [tasksClosedFor, setTasksClosedFor] = useState("");
  const collapsibleTasks = !state.synthetic && density === "coach" && state.stage === "DRAFT";
  function openAssessment() {
    setView("strategy");
    requestAnimationFrame(() => {
      const focus = document.getElementById("kr-coach-intent");
      focus?.focus({preventScroll:true});
      focus?.scrollIntoView({block:"start"});
    });
  }
  const allowed = new Set(auth?.allowed_operations ?? []);
  const canCreate = !auth || allowed.has("workspace.create");
  const canValidate = !auth || allowed.has("draft.validate");
  const canAssess = !auth || allowed.has("workspace.assess");
  const canAttachScouting = !auth || allowed.has("workspace.attach_scouting");
  const canSelectBranch = !auth || allowed.has("workspace.select_branch");
  const canCommitDraft = !auth || allowed.has("draft.action");
  const canLockDraft = !auth || allowed.has("draft.lock");
  const canActivatePlan = !auth || allowed.has("plan.activate");
  const analystRole = auth?.principal?.role === "ANALYST" ||
    (auth?.auth_mode === "LOCAL_LOOPBACK" && (!canActivatePlan || !canLockDraft));
  const canControlReplay = !auth || allowed.has("replay.command");
  const canRespond = !auth || allowed.has("recommendation.response");
  const canConfirmReview = !auth || allowed.has("map.review");
  const canAdaptReview = !auth || allowed.has("workspace.review_adapt");
  const canNextMap = !auth || allowed.has("workspace.next-map");
  const canEditTasks = !auth || allowed.has("workspace.role_task");
  const canNote = !auth || allowed.has("workspace.map_note");
  const canRecordResult = !auth || allowed.has("map.result");
  const isCoach = !auth || allowed.has("brief.issue");

  const disabled = Boolean(busy || stale);
  const nameFor = (id: string) =>
    state.series.teams.find((team) => team.team_id === id)?.name ?? id;
  const championFor = (id: string) =>
    state.draft.pool.find((champion) => champion.champion_id === id)?.name ??
    id;

  if (view === "signals" && auth) {
    return (
      <Suspense fallback={LAZY_FALLBACK}>
        <SoloqScrimsPanel auth={auth} onAuthError={report} />
      </Suspense>
    );
  }
  if (view === "forge") return null;
  if (view === "playbook" && auth) {
    return (
      <Suspense fallback={LAZY_FALLBACK}>
        <PlaybookPanel
          auth={auth}
          state={state}
          disabled={disabled}
          onAuthError={report}
          onReview={onProposal}
        />
      </Suspense>
    );
  }
  if (view === "research") {
    return (
      <Suspense fallback={LAZY_FALLBACK}>
        <ResearchLabPanel onAuthError={report} />
      </Suspense>
    );
  }
  if (view === "meta") {
    return (
      <Suspense fallback={LAZY_FALLBACK}>
        <MetaPatchesPanel
          onAuthError={report}
          state={state}
          nameFor={nameFor}
          championFor={championFor}
        />
      </Suspense>
    );
  }
  if (view === "matchups") {
    return (
      <Suspense fallback={LAZY_FALLBACK}>
        <MatchupsPanel onAuthError={report} />
      </Suspense>
    );
  }

  const carriedNotes = state.carried_notes ?? [];
  const showManualLog =
    state.replay === null &&
    state.series.origin === "MANUAL";

  const editingDraft = state.stage === "DRAFT" && !state.draft.actions.length;
  const showStrategy = (!editingDraft && mapEdits !== null) ||
    ((state.plan !== null || state.draft.actions.length > 0) && !(state.assessment && state.stage === "DRAFT"));
  const assessmentPanel = (
    <PlanAssessment
      intentDraft={intentDraft} setIntentDraft={setIntentDraft}
      key={`${state.draft.draft_id}:${intentLoad}`}
      state={state}
      disabled={disabled}
      canAssess={canAssess}
      canSelectBranch={canSelectBranch}
      championFor={championFor}
      nameFor={nameFor}
      submit={(fields) =>
        void command(
          "Saving plan assessment",
          `/v1/workspaces/${encodeURIComponent(state.workspace_id)}/assessment`,
          fields,
          fields.operation === "MANUAL_DRAFT" ? "draft" : undefined,
        ).then(updated => {
          if (updated && fields.operation === "SELECT") {
            requestAnimationFrame(() => {
              const panel = document.querySelector<HTMLElement>(".strategy-panel");
              panel?.focus({preventScroll:true});
              panel?.scrollIntoView({block:"start"});
            });
          }
          if (updated && fields.operation === "ASSESS") {
            setIntentDraft({});
            requestAnimationFrame(() => {
              const start = document.getElementById("kr-coach-intent");
              start?.focus({preventScroll:true});
              start?.scrollIntoView({block:"start"});
            });
          }
        })
      }
    />
  );

  return (
    <>
      {(view === "draft" || (view === "review" && state.stage === "DRAFT")) && (
        <div hidden={view !== "draft"} className="kr-plan-col">
          {state.assessment?.assessment_stale && (
            <div
              className="kr-inline-banner kr-inline-banner--warning"
              role="status"
              data-testid="assessment-stale-banner"
            >
              <strong>Assessment outdated · Reassess</strong>
              <Button variant="secondary" onClick={openAssessment}>
                Open Plan
              </Button>
            </div>
          )}

          {state.carried_adaptation && (
            <Suspense fallback={null}>
              <CarriedAdaptationBanner adaptation={state.carried_adaptation} />
            </Suspense>
          )}

          <div className="kr-inline-banner kr-draft-context">
            {carriedNotes.length > 0 && (
              <section
                className="kr-carried"
                aria-label="Carried notes from previous map"
                data-testid="carried-notes-banner"
              >
                <div className="kr-carried-content">
                  <strong>
                    Carried notes from previous map ({carriedNotes.length})
                  </strong>
                  <div className="kr-carried-chips">
                    {carriedNotes.map((note) => (
                      <span key={note.note_id} className="kr-carried-chip">
                        Map {note.map_no} · {note.text}
                        {canEditTasks && state.plan && state.stage !== "REVIEW" && state.stage !== "COMPLETE" &&
                          <button type="button" className="kr-create-task" disabled={disabled}
                            onClick={() => { setTasksClosedFor(""); setTaskNoteId(note.note_id); setView("strategy"); }}>
                            Create task
                          </button>}
                      </span>
                    ))}
                  </div>
                </div>
                <Button
                  variant="secondary"
                  onClick={() => onOpenPeek("pool")}
                >
                  Inspect all notes
                </Button>
              </section>
            )}

            <SeriesRosterPanel
              key={
                state.draft.draft_id +
                ":" +
                (state.roster?.lineups.at(-1)?.confirmed_at ?? "new")
              }
              state={state}
              disabled={disabled}
              canConfirm={canLockDraft}
              save={(fields) =>
                void command(
                  "Confirming team lineup",
                  `/v1/workspaces/${encodeURIComponent(state.workspace_id)}/lineup`,
                  { game_no: state.series.game_no, ...fields },
                )
              }
            />
          </div>
          <DraftWorkspace
            key={state.draft.draft_id}
            state={state}
            stale={stale}
            onStale={report}
            busy={busy}
            disabled={disabled}
            canValidate={canValidate}
            canCommitDraft={canCommitDraft}
            canLockDraft={canLockDraft}
            nameFor={nameFor}
            championFor={championFor}
            onApplySimulation={(preview_hash) => void command("Opening a practice copy",
              `/v1/drafts/${encodeURIComponent(state.draft.draft_id)}/apply-practice`,
              { preview_hash, expected_draft_version: state.draft.draft_version })}
            onUndo={() => void command("Correcting the last turn",
              `/v1/drafts/${encodeURIComponent(state.draft.draft_id)}/undo`,
              { expected_draft_version: state.draft.draft_version })}
            onResetDraft={() => void command("Resetting map draft",
              `/v1/drafts/${encodeURIComponent(state.draft.draft_id)}/reset`,
              { expected_draft_version: state.draft.draft_version })}
            onScout={() => setView("scouting")}
            onPlaybook={() => setView("playbook")}
            onFill={completeDraft}
            onAssess={openAssessment}
            onPick={(championId) => {
              const next = state.draft.next_action;
              if (next)
                void command(
                  `Committing ${next.kind.toLowerCase()}`,
                  `/v1/drafts/${encodeURIComponent(state.draft.draft_id)}/actions`,
                  {
                    expected_draft_version: state.draft.draft_version,
                    action: { ...next, champion_id: championId },
                  },
                );
            }}
            onLock={() => void onLockDraft()}
            onContinue={() => setView(stageView(state.stage))}
          />
        </div>
      )}

      {view === "scouting" && (
        <Suspense fallback={LAZY_FALLBACK}>
          <ScoutingPanel
            auth={auth}
            state={state}
            disabled={disabled}
            canAttachScouting={canAttachScouting}
            onAttach={(finding) =>
              void command(
                "Attaching scouting finding",
                `/v1/workspaces/${encodeURIComponent(state.workspace_id)}/assessment`,
                { operation: "ATTACH_SCOUTING", scouting_finding: finding },
              )
            }
            onCompare={canAssess && state.stage === "DRAFT" && !state.draft.actions.length && !state.assessment?.playbook_review
              ? champion => {
                setIntentDraft({...intentDraft, shortlist:champion});
                if (state.assessment && !state.assessment.manual_draft) setView("strategy");
                else openAssessment();
              } : undefined}
            onStrategy={() => setView("strategy")}
            onAuthError={report}
          />
        </Suspense>
      )}

      {view === "strategy" && (
        <div className="kr-plan-grid">
          {(analystRole || density === "analyst") && (
            <p className="kr-plan-access kr-inline-banner">
              {analystRole
                ? "Analyst view · Coach role required to lock drafts, activate plans, or issue briefs."
                : "Analyst view · This changes the level of detail. Your role and permissions stay the same."}
            </p>
          )}
          <div className="kr-plan-col">
            <button type="button" className="dw-control kr-task-shortcut" aria-controls="role-tasks" onClick={() => {
              const target = document.getElementById("role-tasks");
              const parent = target?.closest("details");
              if (parent) parent.open = true;
              target?.focus({preventScroll:true});
              target?.scrollIntoView({block:"start"});
            }}>Jump to role tasks · {state.plan?.role_tasks?.length ?? 0} saved ↓</button>
            {editingDraft && assessmentPanel}
            {showStrategy && (
                <StrategyPanel
                  edits={mapEdits}
                  loadId={intentLoad}
                  onEdit={setMapEdits}
                  state={state}
                  disabled={disabled}
                  canActivate={canActivatePlan}
                  onActivate={() => {
                    const recordOnly =
                      state.readiness?.status === "POOL_CONFLICT" ||
                      Boolean(state.readiness?.stale);
                    if (state.plan)
                      void command(
                        recordOnly
                          ? "Recording draft without approval"
                          : "Activating coach plan",
                        `/v1/plans/${encodeURIComponent(state.plan.plan_id)}/activate`,
                        {
                          record_only: recordOnly,
                          ...(!recordOnly && mapEdits ? { edits: mapEdits } : {}),
                          expected_plan_version: state.plan.plan_version,
                          selected_revision: state.plan.plan_version,
                          originating_context_hash:
                            state.plan.originating_context_ref.context_hash,
                        },
                        "replay",
                      );
                  }}
                  onDraft={() => setView("draft")}
                  onReplay={() => setView("replay")}
                />
              )}
            {(state.attached_scouting_findings?.length ?? 0) > 0 && (
              <section
                className="panel scouting-panel"
                aria-label="Attached scouting assumptions"
              >
                <div className="scouting-card-head">
                  <div>
                    <p className="section-kicker">
                      DATED SCOUTING EVIDENCE · ATTACHED TO PLAN
                    </p>
                    <h2>
                      Attached opponent assumptions (
                      {state.attached_scouting_findings?.length})
                    </h2>
                  </div>
                  <Button
                    variant="secondary"
                    onClick={() => setView("scouting")}
                  >
                    Open Scouting
                  </Button>
                </div>
                <ul className="scouting-attached-list">
                  {state.attached_scouting_findings?.map((item) => (
                    <li
                      key={item.finding_id}
                      className="scouting-attached-item"
                    >
                      <div className="scouting-card-head">
                        <strong>
                          {(density === "analyst" || state.synthetic) && <>{item.decision_effect} · </>}{item.target_assumption}
                        </strong>
                        <div className="scouting-badges">
                          <Badge
                            tone={
                              item.decision_effect === "CONFIRMS"
                                ? "positive"
                                : "warning"
                            }
                          >
                            {item.decision_effect}
                          </Badge>
                          <Badge tone="muted">{density === "coach" && !state.synthetic
                            ? item.evidence_basis.replaceAll("_", " ").toLowerCase()
                            : item.evidence_basis}</Badge>
                          <Badge tone="muted">{mapCount(item.denominator)}</Badge>
                        </div>
                      </div>
                      <p>{item.team_name} · {item.summary}</p>
                      <p className="body-muted">
                        {archiveLabels[item.source_mode]} · Released before <EvidenceTime value={item.cutoff} /> · As of <EvidenceTime value={item.as_of} />
                      </p>
                      {density === "analyst" && <details>
                        <summary>Exact source timestamps</summary>
                        <p>{item.source_mode} · Cutoff {item.cutoff} · As of {item.as_of}</p>
                      </details>}
                    </li>
                  ))}
                </ul>
              </section>
            )}
            {!editingDraft && assessmentPanel}
            {state.revision_comparison && (
              <PlanRevisionComparison state={state} championFor={championFor} />
            )}
            <SeriesPlanning
              state={state}
              championFor={championFor}
              nameFor={nameFor}
            />
          </div>

          <div className="kr-plan-col kr-plan-side">
            <details className="kr-task-editor" open={!collapsibleTasks || tasksClosedFor !== state.draft.draft_id}
              onToggle={e => {
                if (collapsibleTasks) setTasksClosedFor(e.currentTarget.open ? "" : state.draft.draft_id);
              }}>
              <summary hidden={!collapsibleTasks}>
                {tasksClosedFor === state.draft.draft_id ? "Open role tasks and player brief" : "Hide task editor"}
              </summary>
              <RoleTasksAndBriefPanel
                state={state}
                initialNoteId={taskNoteId}
                clearNote={() => setTaskNoteId(null)}
                disabled={disabled}
                canEditTasks={canEditTasks}
                isCoach={isCoach}
                onSaveTask={onSaveRoleTask}
                onIssueBrief={onIssueBrief}
                onRevokeBrief={onRevokeBrief}
                onOpenBriefModal={onOpenBriefModal}
              />
            </details>
          </div>
        </div>
      )}

      {view === "replay" && (
        <Suspense fallback={LAZY_FALLBACK}>
          {showManualLog ? (
            <ManualMapLogPanel
              state={state}
              disabled={disabled}
              canNote={canNote}
              canRecordResult={canRecordResult}
              isCoach={isCoach}
              onSaveNote={onSaveMapNote}
              onRecordResult={onRecordResult}
              onIssueBrief={onIssueBrief}
              onOpenBrief={onOpenBriefModal}
              onOpenDraft={() => setView("draft")}
              onOpenPlan={() => setView("strategy")}
            />
          ) : (
            <ReplayPanel
              state={state}
              stale={stale}
              disabled={disabled}
              canControlReplay={canControlReplay}
              canRespond={canRespond}
              canConfirmReview={canConfirmReview}
              canNote={canNote}
              onPrev={() => {
                if (state.replay)
                  void command(
                    "Previous checkpoint",
                    `/v1/replay/sessions/${encodeURIComponent(state.replay.session_id)}/commands`,
                    { command: "prev" },
                  );
              }}
              onStep={() => {
                if (state.replay)
                  void command(
                    "Advancing replay",
                    `/v1/replay/sessions/${encodeURIComponent(state.replay.session_id)}/commands`,
                    { command: "step" },
                  );
              }}
              onReset={() => {
                if (state.replay)
                  void command(
                    "Rewinding replay",
                    `/v1/replay/sessions/${encodeURIComponent(state.replay.session_id)}/commands`,
                    { command: "reset" },
                  );
              }}
              onSeek={(cursor) => {
                if (state.replay)
                  void command(
                    "Seeking replay",
                    `/v1/replay/sessions/${encodeURIComponent(state.replay.session_id)}/commands`,
                    { command: "seek", cursor_game_ms: cursor },
                  );
              }}
              onReview={() =>
                void command(
                  "Confirming map result",
                  `/v1/maps/${encodeURIComponent(state.context.map_id ?? "")}/review`,
                  {},
                  "review",
                )
              }
              onPlan={() => setView("strategy")}
              onResponse={(recommendation, response) =>
                void command(
                  response === "OBSERVED" ? "Recording coach observation" : "Saving coach response",
                  `/v1/recommendations/${encodeURIComponent(recommendation.recommendation_id)}/responses`,
                  {
                    ...(response === "OBSERVED" ? {
                      observed_action_id: recommendation.record.candidate_actions[0].action_id,
                      game_ms: state.replay?.cursor_game_ms,
                      source: "COACH_REPLAY_OBSERVATION",
                    } : { response }),
                    expected_response_id:
                      recommendation.latest_response_id ?? null,
                  },
                )
              }
              onSaveNote={onSaveMapNote}
              onAuthError={report}
            />
          )}
        </Suspense>
      )}

      {view === "review" && (
        <Suspense fallback={LAZY_FALLBACK}>
          <ReviewPanel
            key={state.context.map_id}
            state={state}
            disabled={disabled}
            canAdaptReview={canAdaptReview}
            canActivatePlan={canActivatePlan}
            canNextMap={canNextMap}
            canCreate={canCreate}
            canNote={canNote}
            canRecordResult={canRecordResult}
            nameFor={nameFor}
            championFor={championFor}
            onReplay={() => setView("replay")}
            onDraft={() => setView("draft")}
            onAdaptReview={(markId, alternativeId, coachNote) =>
              void command(
                "Proposing next-map adaptation",
                `/v1/workspaces/${encodeURIComponent(state.workspace_id)}/review/adapt`,
                {
                  mark_id: markId,
                  alternative_id: alternativeId,
                  ...(coachNote ? { coach_note: coachNote } : {}),
                },
              )
            }
            onActivatePlan={() => {
              if (state.plan)
                void command(
                  "Activating adapted plan revision",
                  `/v1/plans/${encodeURIComponent(state.plan.plan_id)}/activate`,
                  {
                    expected_plan_version: state.plan.plan_version,
                    selected_revision: state.plan.plan_version,
                    originating_context_hash:
                      state.plan.originating_context_ref.context_hash,
                  },
                );
            }}
            onNext={(reserve) =>
              void command(
                "Preparing next map",
                `/v1/workspaces/${encodeURIComponent(state.workspace_id)}/next-map`,
                reserve ? { reserve_pick: reserve } : {},
                "draft",
              )
            }
            onNextManual={(fields) =>
              void command(
                "Starting next map",
                `/v1/workspaces/${encodeURIComponent(state.workspace_id)}/next-map`,
                fields,
                "draft",
              )
            }
            onCorrectResult={onCorrectResult}
            onSaveNote={onSaveMapNote}
            onCreate={choose}
            onAuthError={report}
          />
        </Suspense>
      )}
    </>
  );
}
