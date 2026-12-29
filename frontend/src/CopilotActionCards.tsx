// SPDX-License-Identifier: AGPL-3.0-only
import { Icon } from "./Icons";
import { useState, type ReactNode } from "react";
import type { CopilotChatResponse, CopilotForgeSlot, ProposedActions, TacticalBriefDraft } from "../../contracts/generated/http";
import { ChampionChip } from "./Champion";
import { RoleMark } from "./RoleMark";
import { KaironIcon } from "./components/icons";
import { CONTOUR_META, contourForView, viewTitle } from "./WorkspaceShellContext";
import type { CopilotProps } from "./KaironCopilotOrb";
import { exportCopilotTacticalBrief, tacticalMarkdown, tacticalSections, type DownloadFormat } from "./briefExport";

type Props = Pick<CopilotProps, "host" | "state"> & {
  answer: CopilotChatResponse;
  close: () => void;
};
type Proposal = ProposedActions[number];

function blocked({ state, host, answer }: Props, draft = false) {
  if (!state) return "Open a series first";
  if (host.blockedReason) return host.blockedReason;
  if (!(draft ? host.canMutateDraft : host.canMutatePlan)) return "Coach role required";
  if (state.context_ref.immutable_context_id !== answer.context_id) return "Series changed · Ask again";
  return "";
}

function planReason(props: Props) {
  const { state } = props;
  return blocked(props) || (state?.stage === "PLAN" ? "" : state?.stage !== "DRAFT"
    ? "Map plan closed" : !state.draft.actions.length && !state.draft.next_action ? "Draft order required" : "");
}

function BriefCard({ brief, ...props }: Props & { brief: TacticalBriefDraft }) {
  const { host, answer, close } = props;
  const [notice, setNotice] = useState("");
  const [saving, setSaving] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const reason = planReason(props);
  const objectives: [string, string, string] = [brief.early_game[0], brief.mid_game[0], brief.late_game[0]];
  async function save(format: DownloadFormat | "md") {
    setSaving(true);
    setNotice("");
    try {
      if (format === "md") {
        await navigator.clipboard.writeText(tacticalMarkdown(brief, answer.citations));
        setNotice("Markdown copied");
      } else {
        const theme = document.documentElement.dataset.theme === "light" ? "light" : "dark";
        await exportCopilotTacticalBrief(brief, answer.citations, format, theme, host.catalog);
      }
    } catch {
      setNotice(format === "md" ? "Clipboard blocked. Select the text to copy it." : "Export failed. Try another format.");
    } finally {
      setSaving(false);
    }
  }
  return (
    <section className="kc-brief-card" aria-label="Tactical brief">
      <h2>{brief.title}</h2>
      <p className="kc-directive">{brief.coach_directive}</p>
      {tacticalSections(brief).map(([heading, lines]) => (
        <div key={heading}>
          <h3>{heading}</h3>
          <ul>{lines.map((line, index) => <li key={index}>{line}</li>)}</ul>
        </div>
      ))}
      <footer>
        {brief.caveats.map((line, index) => <small key={index}>{line}</small>)}
        <small>Staff draft · Review before sharing</small>
        <div className="kc-actions">
          {props.state && <button type="button" className="kc-primary" disabled={loaded || !!reason} onClick={() => {
            host.loadPlanDraft({
              seriesIntent: brief.coach_directive, winCondition: brief.late_game[0],
              mapObjectives: objectives, fallbackPlan: brief.macro_and_micro[0],
            });
            setLoaded(true);
          }}>{loaded ? <><Icon name="check" size={14} /> Loaded in Plan</> : "Load into Plan"}</button>}
          <button type="button" disabled={saving} onClick={() => void save("md")}>Copy .md</button>
          {host.openDualBrief && <button type="button" onClick={() => { close(); host.openDualBrief?.(); }}>Dual Brief</button>}
        </div>
        {!loaded && reason && props.state && <small>{reason}</small>}
        {!reason && !props.state?.draft.actions.length && objectives.join(" · ").length > 400 && <small>Review the shortened map priority in Plan.</small>}
        <div className="kc-actions" role="group" aria-label="Export staff draft">
          <small>Export</small>
          {(["PNG", "JPEG", "DOC"] as const).map(format => <button key={format} type="button" disabled={saving}
            onClick={() => void save(format)}>{format}</button>)}
        </div>
        {notice && <small role="status">{notice}</small>}
      </footer>
    </section>
  );
}

function ActionCard({ action, ...props }: Props & { action: Proposal }) {
  const { host, state } = props;
  const [done, setDone] = useState("");
  const [batchKey] = useState(() => crypto.randomUUID());
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const chip = (slot: Pick<CopilotForgeSlot, "champion_id" | "champion_name">) =>
    <ChampionChip name={slot.champion_name} size="sm"
      imagePath={host.catalog?.champions.find(c => c.id === slot.champion_id)?.image_url} />;
  const lineup = (side: string, slots: CopilotForgeSlot[]) => slots.length > 0 && (
    <div className="kc-lineup">
      <strong>{side}</strong>
      {slots.map(slot => <span key={slot.role}><RoleMark lane={slot.role} size={16} />{chip(slot)}</span>)}
    </div>
  );
  async function apply() {
    if (pending || (done && action.kind !== "navigate_ui")) return;
    setError("");
    setPending(true);
    try {
      switch (action.kind) {
        case "navigate_ui":
          host.navigateView(action.view, action);
          return setDone("Shown in workspace");
        case "propose_forge_lineup":
          host.handoffToDraftForge(action.ally_slots, action.enemy_slots, action.label, action.priority_bans);
          return setDone("Loaded");
        case "propose_draft_step":
          if (await host.applyDraftAction(action)) setDone("Applied");
          else setError("Step unconfirmed. Check the board and refresh.");
          return;
        case "propose_plan_draft":
          host.loadPlanDraft({ seriesIntent: action.series_intent, winCondition: action.win_condition,
            mapObjectives: action.map_objectives, fallbackPlan: action.fallback_plan });
          return setDone("Loaded in Plan");
        case "propose_role_tasks": {
          const tasks = action.tasks.map(task => ({ ...task, audience: task.audience ?? "PLAYER_VISIBLE" as const }));
          if (await host.saveRoleTasksBatch(tasks, batchKey)) setDone(`Added ${tasks.length}/${tasks.length}`);
          else setError("Save unconfirmed. Retry this batch or refresh to check the plan.");
        }
      }
    } finally {
      setPending(false);
    }
  }

  let reason = "";
  let label: string;
  let preview: ReactNode;
  switch (action.kind) {
    case "navigate_ui": {
      const shown = done || action === props.answer.proposed_actions?.find(a => a.kind === "navigate_ui" && a.auto_apply);
      const title = viewTitle(action.view, state);
      const filters = [action.matchup_mode, action.matchup_lane ?? action.role_filter, action.sort_by].map(value =>
        value?.toLowerCase().replaceAll("_", " ").replace(/^./, letter => letter.toUpperCase()));
      label = shown ? "Show again" : "Open " + title;
      preview = <>
        <div className="kc-inline"><KaironIcon name={CONTOUR_META[contourForView(action.view)].icon} size={18} />
          <strong>{[title, ...filters, action.champion_search, action.opponent_champion && "vs " + action.opponent_champion, action.patch_filter, action.opponent_filter].filter(Boolean).join(" · ")}</strong>
        </div>
        {shown ? <small role="status"><Icon name="check" size={14} /> Shown in workspace</small> : <small>{action.label}</small>}
      </>;
      break;
    }
    case "propose_forge_lineup":
      label = "Load into Draft Forge";
      preview = <><strong>{action.label}</strong>{lineup("Ally", action.ally_slots)}{lineup("Enemy", action.enemy_slots)}
        {!!action.priority_bans?.length && <div className="kc-lineup"><strong>Priority bans</strong>
          {action.priority_bans.map(ban => <span key={ban.champion_id}>{chip(ban)}</span>)}</div>}
      </>;
      if (state && state.context_ref.immutable_context_id !== props.answer.context_id) reason = "Series changed · Ask again";
      else if (state && [...action.ally_slots, ...action.enemy_slots, ...(action.priority_bans ?? [])].some(slot =>
        !state.draft.pool.some(c => c.champion_id === slot.champion_id && c.available))) {
        reason = "Lineup unavailable in the current series pool";
      }
      break;
    case "propose_draft_step":
      label = state && action.team_id !== state.context.perspective.team_id
        ? `Record opponent turn · ${action.team_name} ${action.action_type}`
        : action.action_type === "BAN" ? "Confirm Ban" : "Confirm Pick";
      reason = blocked(props, true);
      if (!reason && (state?.draft.next_action?.kind !== action.action_type ||
          state.draft.next_action.acting_team_id !== action.team_id ||
          !state.draft.pool.some(c => c.champion_id === action.champion_id && c.available))) reason = "Turn changed · Ask again";
      preview = <div className="kc-inline"><strong>{action.team_name}</strong>
        <span className="kc-kind">{action.action_type}</span>{chip(action)}</div>;
      break;
    case "propose_plan_draft":
      label = "Load into Plan";
      reason = planReason(props);
      preview = <><strong>{action.label}</strong><p>Objective · {action.series_intent}</p>
        <p>Win condition · {action.win_condition}</p>
        <ul>{action.map_objectives.map((line, i) => <li key={i}>{line}</li>)}</ul>
        <p>Fallback · {action.fallback_plan}</p>
        {!state?.draft.actions.length && action.map_objectives.join(" · ").length > 400 && <small>Review the shortened map priority in Plan.</small>}</>;
      break;
    case "propose_role_tasks":
      label = `Add ${action.tasks.length} Role Task${action.tasks.length === 1 ? "" : "s"}`;
      reason = blocked(props) || (state?.plan?.lifecycle !== "ACTIVE" ? "Activate the map plan first" :
        ["REVIEW", "COMPLETE"].includes(state.stage) ? "Map closed" : "");
      preview = <><strong>{action.label}</strong>
        {action.tasks.map((task, i) => <div className="kc-task" key={i}>
          <div className="kc-inline"><RoleMark lane={task.role} size={16} /><strong>{task.role} · {task.phase}</strong>
            <small>{task.audience === "STAFF_ONLY" ? "Staff only" : "Player visible"}</small></div>
          <p>{task.trigger}</p><small>Fallback · {task.fallback}</small>
        </div>)}
        {state?.active_brief && action.tasks.some(t => t.audience !== "STAFF_ONLY") &&
          <strong>Player-visible edits revoke the current brief.</strong>}</>;
      break;
  }
  return (
    <section className="kc-proposal-card" data-kind={action.kind}>
      {preview}
      <small>{action.rationale}</small>
      <button className="kc-primary" type="button" disabled={pending || !!reason || (!!done && action.kind !== "navigate_ui")} onClick={() => void apply()}>
        {pending ? "Applying…" : (action.kind === "navigate_ui" ? label : done ? <><Icon name="check" size={14} /> {done}</> : label)}
      </button>
      {action.kind === "propose_role_tasks" && state && state.plan?.lifecycle !== "ACTIVE" &&
        ["DRAFT", "PLAN"].includes(state.stage) &&
        <button type="button" onClick={() => host.navigateView("strategy")}>Open Plan to activate</button>}
      {!pending && !done && (error || reason) && <small role="status">{error || reason}</small>}
    </section>
  );
}

export function CopilotActionCards(props: Props) {
  const { answer } = props;
  return <>
    {answer.tactical_brief && <BriefCard {...props} brief={answer.tactical_brief} />}
    {answer.proposed_actions?.map((action, i) => <ActionCard key={i} action={action} {...props} />)}
  </>;
}
