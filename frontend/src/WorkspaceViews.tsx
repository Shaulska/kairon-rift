import type { AuthStatusResponse } from "../../contracts/generated/http";
import type { WorkspaceSnapshot } from "./types";
import { SoloqScrimsPanel } from "./SoloqScrimsPanel";
import { DraftForgePanel } from "./DraftForgePanel";
import { PlaybookPanel } from "./PlaybookPanel";
import { DraftWorkspace } from "./DraftWorkspace";
import { SeriesRosterPanel } from "./SeriesRosterPanel";
import { PlanAssessment, PlanRevisionComparison } from "./PlanAssessment";
import { SeriesPlanning } from "./SeriesPlanning";
import { ScoutingPanel } from "./ScoutingPanel";
import { CarriedAdaptationBanner } from "./PlanMonitorPanel";
import { Badge, Button } from "./WorkspaceUi";
import { type View, stageView } from "./WorkspaceSidebar";
import { StrategyPanel } from "./StrategyPanel";
import { ReplayPanel } from "./ReplayPanel";
import { ReviewPanel } from "./ReviewPanel";
import { ResearchLabPanel } from "./ResearchLabPanel";
import { MetaPatchesPanel } from "./MetaPatchesPanel";

export function WorkspaceViews({
  state, view, onProposal, setView, auth, busy, stale, command, completeDraft, report, choose,
}: {
  state: WorkspaceSnapshot;
  view: View;
  onProposal: (state: WorkspaceSnapshot) => void;
  setView: (view: View) => void;
  auth: AuthStatusResponse | null;
  busy: string | null;
  stale: boolean;
  command: (label: string, path: string, fields?: Record<string, unknown>, nextView?: View) => Promise<void>;
  completeDraft: () => Promise<void>;
  report: (error: unknown) => void;
  choose: () => void;
}) {
  const allowed = new Set(auth?.allowed_operations ?? []);
  const canCreate = !auth || allowed.has("workspace.create");
  const canValidate = !auth || allowed.has("draft.validate");
  const canAssess = !auth || allowed.has("workspace.assess");
  const canAttachScouting = !auth || allowed.has("workspace.attach_scouting");
  const canSelectBranch = !auth || allowed.has("workspace.select_branch");
  const canCommitDraft = !auth || allowed.has("draft.action");
  const canLockDraft = !auth || allowed.has("draft.lock");
  const canActivatePlan = !auth || allowed.has("plan.activate");
  const canControlReplay = !auth || allowed.has("replay.command");
  const canRespond = !auth || allowed.has("recommendation.response");
  const canConfirmReview = !auth || allowed.has("map.review");
  const canAdaptReview = !auth || allowed.has("workspace.review_adapt");
  const canNextMap = !auth || allowed.has("workspace.next-map");

  const disabled = Boolean(busy || stale);
  const nameFor = (id: string) =>
    state.series.teams.find((team) => team.team_id === id)?.name ?? id;
  const championFor = (id: string) =>
    state.draft.pool.find((champion) => champion.champion_id === id)?.name ??
    id;

  if (view === "signals" && auth) return <SoloqScrimsPanel auth={auth} onAuthError={report} />;
  if (view === "forge" && auth) return <DraftForgePanel auth={auth} state={state} disabled={disabled}
    onAuthError={report} onProposal={onProposal} />;
  if (view === "playbook" && auth) return <PlaybookPanel auth={auth} state={state} disabled={disabled}
    onAuthError={report} onReview={onProposal} />;
  if (view === "research") return <ResearchLabPanel onAuthError={report} />;
  if (view === "meta") return <MetaPatchesPanel onAuthError={report} state={state} nameFor={nameFor} championFor={championFor} />;
  return <>
    {(view === "draft" || (view === "review" && state.stage === "DRAFT")) && (
      <div hidden={view !== "draft"}>
        {state.carried_adaptation && (
          <CarriedAdaptationBanner adaptation={state.carried_adaptation} />
        )}
        <SeriesRosterPanel
          key={state.draft.draft_id + ":" + (state.roster?.lineups.at(-1)?.confirmed_at ?? "new")}
          state={state} disabled={disabled} canConfirm={canLockDraft}
          save={fields => void command("Confirming team lineup",
            `/v1/workspaces/${encodeURIComponent(state.workspace_id)}/lineup`,
            { game_no: state.series.game_no, ...fields })}
        />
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
          onFill={completeDraft}
          onAssess={() => setView("strategy")}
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
          onLock={() =>
            void command(
              "Locking draft",
              `/v1/drafts/${encodeURIComponent(state.draft.draft_id)}/lock`,
              { expected_draft_version: state.draft.draft_version },
              "strategy",
            )
          }
          onContinue={() =>
            setView(stageView(state.stage))
          }
        />
      </div>
    )}
    {view === "scouting" && (
      <ScoutingPanel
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
        onStrategy={() => setView("strategy")}
        onAuthError={report}
      />
    )}
    {view === "strategy" && (
      <>
        {(state.plan || state.draft.actions.length > 0) && !(state.assessment && state.stage === "DRAFT") && (
          <StrategyPanel
            state={state}
            disabled={disabled}
            canActivate={canActivatePlan}
            onActivate={() => {
              const recordOnly = state.readiness?.status === "POOL_CONFLICT" || Boolean(state.readiness?.stale);
              if (state.plan)
                void command(
                  recordOnly ? "Recording draft without approval" : "Activating coach plan",
                  `/v1/plans/${encodeURIComponent(state.plan.plan_id)}/activate`,
                  {
                    record_only: recordOnly,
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
          <section className="panel scouting-panel" aria-label="Attached scouting assumptions">
            <div className="scouting-card-head">
              <div>
                <p className="section-kicker">DATED SCOUTING EVIDENCE · ATTACHED TO PLAN</p>
                <h2>Attached opponent assumptions ({state.attached_scouting_findings?.length})</h2>
              </div>
              <Button variant="secondary" onClick={() => setView("scouting")}>
                Open opponent scouting
              </Button>
            </div>
            <ul className="scouting-attached-list">
              {state.attached_scouting_findings?.map((item) => (
                <li key={item.finding_id} className="scouting-attached-item">
                  <div className="scouting-card-head">
                    <strong>{item.decision_effect} · {item.target_assumption}</strong>
                    <div className="scouting-badges">
                      <Badge tone={item.decision_effect === "CONFIRMS" ? "positive" : "warning"}>
                        {item.decision_effect}
                      </Badge>
                      <Badge tone="muted">{item.evidence_basis}</Badge>
                      <Badge tone="muted">n={item.denominator}</Badge>
                    </div>
                  </div>
                  <p className="body-muted">
                    {item.team_name} · as of {item.as_of} · {item.summary}
                  </p>
                </li>
              ))}
            </ul>
          </section>
        )}
        <PlanAssessment
          key={state.draft.draft_id}
          state={state}
          disabled={disabled}
          canAssess={canAssess}
          canSelectBranch={canSelectBranch}
          championFor={championFor}
          nameFor={nameFor}
          submit={(fields) => void command("Saving plan assessment", `/v1/workspaces/${encodeURIComponent(state.workspace_id)}/assessment`, fields, fields.operation === "MANUAL_DRAFT" ? "draft" : undefined)}
        />
        {state.revision_comparison && <PlanRevisionComparison state={state} championFor={championFor} />}
        <SeriesPlanning state={state} championFor={championFor} nameFor={nameFor} />
      </>
    )}
    {view === "replay" && (
      <ReplayPanel
        state={state}
        stale={stale}
        disabled={disabled}
        canControlReplay={canControlReplay}
        canRespond={canRespond}
        canConfirmReview={canConfirmReview}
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
            "Saving coach response",
            `/v1/recommendations/${encodeURIComponent(recommendation.recommendation_id)}/responses`,
            { response, expected_response_id: recommendation.latest_response_id ?? null },
          )
        }
        onAuthError={report}
      />
    )}
    {view === "review" && (
      <ReviewPanel key={state.context.map_id}
        state={state}
        disabled={disabled}
        canAdaptReview={canAdaptReview}
        canActivatePlan={canActivatePlan}
        canNextMap={canNextMap}
        canCreate={canCreate}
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
        onCreate={choose}
        onAuthError={report}
      />
    )}
  </>;
}
