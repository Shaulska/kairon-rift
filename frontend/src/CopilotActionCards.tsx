// SPDX-License-Identifier: AGPL-3.0-only
import { Icon } from "./Icons";
import { useLayoutEffect, useRef, useState, type ReactNode } from "react";
import type { CustomBriefDraft, MapObjectives, CopilotChatResponse, CopilotForgeSlot, ProposedActions, TacticalBriefDraft } from "../../contracts/generated/http";
import { ChampionChip } from "./Champion";
import { RoleMark } from "./RoleMark";
import { KaironIcon } from "./components/icons";
import { CONTOUR_META, contourForView, viewTitle, type Receipt } from "./WorkspaceShellContext";
import type { CopilotProps } from "./KaironCopilotOrb";
import { ApiError, type copilotApi } from "./api";
import { subscribeBriefEvents } from "./briefSync";
import {
  briefLine, briefLeaves, customFile, exportCopilotTacticalBrief, tacticalMarkdown, tacticalSections,
  type CustomBlock, type CustomFormat, type DownloadFormat,
} from "./briefExport";

type Props = Pick<CopilotProps, "host" | "state"> & {
  answer: CopilotChatResponse;
  discard: () => void;
  revision?: number | null;
  projection: ReturnType<typeof copilotApi>["projection"];
  receipt?: Receipt;
  stale: boolean;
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
  if (props.stale) return "View changed · Ask again";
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
        await exportCopilotTacticalBrief(brief, answer.citations, format, host.catalog);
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
            const receipt = host.loadPlanDraft({
              seriesIntent: brief.coach_directive, winCondition: brief.late_game[0],
              mapObjectives: objectives, fallbackPlan: brief.macro_and_micro[0],
            });
            setLoaded(receipt.applied);
            setNotice(receipt.reason ?? "");
          }}>{loaded ? <><Icon name="check" size={14} /> Loaded in Plan</> : "Load into Plan"}</button>}
          <button type="button" disabled={saving} onClick={() => void save("md")}>Copy .md</button>
          {host.openDualBrief && <button type="button" onClick={() => { close(); host.openDualBrief?.(); }}>Dual Brief</button>}
        </div>
        {!loaded && reason && props.state && <small>{reason}</small>}
        {!reason && !props.state?.draft.actions.length && objectives.join(" · ").length > 400 && <small>Map priority exceeds 400 characters. Shorten it before loading.</small>}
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

function BlockView({ block }: { block: CustomBlock }) {
  if (block.kind === "group") return <section><h3>{block.label}</h3>
    {block.blocks.map((child, i) => <BlockView block={child} key={i} />)}</section>;
  if (block.kind === "paragraph") return <div className="kc-lines">
    {block.lines.map((line, i) => <p key={i}>{briefLine(line)}</p>)}</div>;
  if (block.kind === "table") return <>
    <small className={block.columns.length === 2 ? "kc-narrow-only" : undefined}>Scroll sideways for all columns</small>
    <div className="kc-table" role="region" aria-label="Phase comparison" tabIndex={0}>
      <table>
        <thead><tr><th scope="col">Decision</th>{block.columns.map((column, i) =>
          <th scope="col" key={i}>{column}</th>)}</tr></thead>
        <tbody>{block.rows.map((row, i) => <tr key={i}>
          <th scope="row">{block.row_labels[i]}</th>
          {row.map((cell, j) => <td key={j}>{"unavailable_reason" in cell ?
            <small>{briefLine(cell)}</small> : briefLine(cell)}</td>)}
        </tr>)}</tbody>
      </table>
    </div>
  </>;
  const List = block.kind === "checklist" && block.ordered ? "ol" : "ul";
  return <List>{block.items.map((line, i) => <li key={i}>
    {block.kind === "checklist" && !block.ordered ?
      <label><input type="checkbox" /> {briefLine(line)}</label> : briefLine(line)}
  </li>)}</List>;
}

const refreshMessage = "Brief or access changed. Refresh and approve a new preview.";

function CustomCard({ brief, ...props }: Props & { brief: CustomBriefDraft }) {
  const { projection, discard, state, host, stale, answer } = props;
  const id = answer.projection_id;
  const revision = props.revision != null ? "Branch revision " + props.revision :
    state ? "Map revision " + state.context.state_version : "Rehearsal";
  const [digest, setDigest] = useState("");
  const [pending, setPending] = useState(false);
  const [invalid, setInvalid] = useState("");
  const [notice, setNotice] = useState("");
  const [selected, setSelected] = useState<string[]>([]);
  const controller = useRef<AbortController | null>(null);
  const player = brief.audience === "PLAYER_SAFE";
  const roles = brief.role_ids.join(" + ") || "All roles";
  const blocks = brief.sections.flatMap(section => section.blocks);
  const leaves = blocks.flatMap(briefLeaves);
  const items = leaves.flatMap(leaf => leaf.kind === "table" ? leaf.rows.flat() :
    leaf.kind === "paragraph" ? leaf.lines : leaf.items);
  const objectives = Array.from(new Set(items.filter(node => "kind" in node &&
    (node.kind === "conditional_option" || node.kind === "coach_instruction")).map(briefLine)
    .filter(text => text.length <= 160)));
  const reason = planReason(props);
  const needsIssue = player && state?.plan?.lifecycle === "ACTIVE" && !state.active_brief;
  useLayoutEffect(() => {
    const stop = () => { controller.current?.abort(); setInvalid(refreshMessage); };
    const unsubscribe = subscribeBriefEvents(event => {
      if (event.workspaceId === state?.workspace_id && event.mapNo === state.series.game_no) stop();
    });
    const expiry = window.setTimeout(stop, 900000);
    return () => { controller.current?.abort(); unsubscribe(); window.clearTimeout(expiry); };
  }, [state?.workspace_id, state?.series.game_no]);
  useLayoutEffect(() => {
    if (stale) {
      controller.current?.abort();
      setPending(false);
      setSelected([]);
      setDigest("");
    }
  }, [stale]);

  async function deliver(format?: CustomFormat) {
    if (!id || pending || stale || invalid) return;
    const active = new AbortController();
    controller.current = active;
    const { signal } = active;
    setPending(true);
    setNotice("");
    const approved = async (operation: "issue" | "check") => {
      const result = await projection({ projection_id: id, operation }, signal);
      signal.throwIfAborted();
      if (!result.draft || !result.digest || (digest && result.digest !== digest) ||
          JSON.stringify(result.draft) !== JSON.stringify(brief)) throw new Error(refreshMessage);
      return { draft: result.draft, digest: result.digest };
    };
    try {
      if (!format) {
        setDigest((await approved("issue")).digest);
        return;
      }
      if (!digest) return;
      const encode = async () => {
        try {
          const source = await approved("check");
          const file = await customFile(source.draft, format, signal);
          await approved("check");
          signal.throwIfAborted();
          return file;
        } catch (error) {
          if (!signal.aborted) setInvalid(refreshMessage);
          throw error;
        }
      };
      if (format === "Copy" || format === "Chat") {
        // Defer clipboard content itself until the post-encoding check passes.
        await navigator.clipboard.write([new ClipboardItem({ "text/plain": encode() })]);
        setNotice(format === "Chat" ? "Chat snippet copied" : "Markdown copied");
      } else {
        const file = await encode();
        signal.throwIfAborted();
        const link = document.createElement("a");
        const extension = format === "Markdown" ? "md" : format === "JPEG" ? "jpg" : format.toLowerCase();
        link.download = (player ? "match-cues" : "staff-draft") + "." + extension;
        link.href = URL.createObjectURL(file);
        link.click();
        window.setTimeout(() => URL.revokeObjectURL(link.href), 1000);
        setNotice(format === "HTML" ? "Open the HTML file to print on A4." : "Download requested");
      }
    } catch (error) {
      if (!signal.aborted) {
        if (error instanceof DOMException && error.name === "NotAllowedError") setNotice("Clipboard blocked. Download Markdown instead.");
        else setInvalid(error instanceof ApiError && error.status === 403 ? error.message + " " + refreshMessage : refreshMessage);
      }
    } finally {
      if (!signal.aborted) setPending(false);
    }
  }

  async function remove() {
    controller.current?.abort();
    setInvalid("Discarding preview…");
    try {
      if (id) await projection({ projection_id: id, operation: digest ? "revoke" : "discard" });
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 409)) {
        setInvalid("Could not confirm revocation. Reconnect and retry Discard.");
        return;
      }
    }
    discard();
  }

  function load() {
    if (!selected.length || selected.length > 5 || reason) return;
    const receipt = host.loadPlanDraft({ objectivesOnly: selected as MapObjectives });
    if (receipt.applied) props.close();
    setNotice(receipt.reason ?? "");
  }

  if (stale || invalid || !id) return <div className="kc-brief-card">
    <strong role="status">{invalid || refreshMessage}</strong><button type="button" onClick={() => void remove()}>Discard</button>
  </div>;
  return <section className="kc-brief-card kc-custom" aria-label="Custom brief">
    <header>
      <strong className="kc-audience">{player ? "PLAYER-SAFE PREVIEW · " + roles : "STAFF DRAFT · REVIEW BEFORE SHARING"}</strong>
      <h2>{brief.title}</h2>
      <small>{revision} · Current · {leaves.length} {leaves.length === 1 ? "block" : "blocks"} · {items.length} {leaves.every(b => b.kind === "table") ? "cells" : brief.format_hint === "card" ? "lines" : "items"}</small>
    </header>
    <div className="kc-brief-body">
      {brief.sections.map((section, i) => <section key={i}>
        {section.heading && brief.format_hint !== "card" && <h3>{section.heading}</h3>}
        {section.blocks.map((block, j) => <BlockView key={j} block={block} />)}
      </section>)}
    </div>
    <footer>
      {brief.caveats.map((text, i) => <small key={i}>{text}</small>)}
      {player && <small>Based on reviewed role cues and tactical reference.</small>}
      {!player && state && objectives.length > 0 && <details>
        <summary>Choose Plan objectives</summary>
        {objectives.map(text => <label key={text} className="kc-objective">
          <input type="checkbox" checked={selected.includes(text)} disabled={!!reason || selected.length === 5 && !selected.includes(text)}
            onChange={e => setSelected(e.target.checked ? [...selected, text] : selected.filter(item => item !== text))} />
          {text}
        </label>)}
        {reason && <small>{reason}</small>}
        <button type="button" disabled={!!reason || !selected.length} onClick={load}>Load selected into Plan ({selected.length})</button>
      </details>}
      {needsIssue && <small>Issue the active map brief first, then request a new preview.</small>}
      <div className="kc-actions">
        {!digest && <button type="button" className="kc-primary" disabled={pending || needsIssue}
          onClick={() => void deliver()}>{player ? "Approve player export" : "Approve staff export"}</button>}
        <button type="button" onClick={() => void remove()}>{digest ? "Revoke and discard" : "Discard"}</button>
      </div>
      {digest && <div className="kc-actions" role="group" aria-label="Approved exports">
        {(["Markdown", "Copy", "Chat", "HTML", "PNG", "JPEG", "DOC"] as const).map(format =>
          <button type="button" key={format} disabled={pending} onClick={() => void deliver(format)}>
            {format === "HTML" ? "HTML / Print" : format === "Copy" ? "Copy .md" : format === "Chat" ? "Copy chat" : format}
          </button>)}
      </div>}
      {(pending || notice) && <small role="status">{pending ? "Checking export access…" : notice}</small>}
    </footer>
  </section>;
}

function ActionCard({ action, ...props }: Props & { action: Proposal }) {
  const { host, state } = props;
  const [done, setDone] = useState("");
  const [batchKey] = useState(() => crypto.randomUUID());
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [dismissed, setDismissed] = useState(false);
  const [audience, setAudience] = useState<"STAFF_ONLY" | "PLAYER_VISIBLE">("STAFF_ONLY");
  if (dismissed) return null;
  const auto = action === props.answer.proposed_actions?.find(a => a.kind === "navigate_ui" && a.auto_apply)
    ? props.receipt : undefined;
  function acknowledge(receipt: Receipt, message: string) {
    if (receipt.applied && (action.kind !== "navigate_ui" || receipt.actualView === action.view)) setDone(message);
    else setError(receipt.reason ?? "Destination not confirmed. Check the current view.");
  }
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
          return acknowledge(await host.navigateView(action.view, action), "Shown in workspace");
        case "propose_forge_lineup":
          return acknowledge(await host.handoffToDraftForge(action), "Rehearsal updated");
        case "propose_draft_undo":
          if (await host.undoDraft(action)) setDone("Turn corrected");
          else setError("Correction unconfirmed. Refresh to check the draft.");
          return;
        case "propose_draft_step":
          if (await host.applyDraftAction(action)) setDone("Applied");
          else setError("Step unconfirmed. Check the board and refresh.");
          return;
        case "propose_plan_draft":
          return acknowledge(host.loadPlanDraft({ seriesIntent: action.series_intent, winCondition: action.win_condition,
            mapObjectives: action.map_objectives, fallbackPlan: action.fallback_plan }), "Loaded in Plan");
        case "propose_role_tasks": {
          const tasks = action.tasks.map(task => ({ ...task, audience }));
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
      const shown = done || (auto?.applied && auto.actualView === action.view);
      const title = action.observer_target === "timed-replay" ? "Timed Replay" :
        action.kit_champion_id ? "Kit Inspector" : viewTitle(action.view, state);
      const lane = action.matchup_lane === "BOT_2V2" ? "Bot 2v2" :
        action.matchup_lane === "MID_JGL_2V2" ? "Mid + Jungle 2v2" : action.matchup_lane ?? action.role_filter;
      const filters = [lane, action.sort_by, action.league_filter === "ALL_TIER1" ? "All Tier-1" : action.league_filter]
        .map(value => value?.includes("_") ? value.toLowerCase().replaceAll("_", " ") : value);
      const ally = [action.champion_search, action.ally_partner_champion].filter(Boolean).join(" + ");
      const enemy = [action.opponent_champion, action.opponent_partner_champion].filter(Boolean).join(" + ");
      const matchup = [ally, enemy].filter(Boolean).join(" vs ");
      label = shown ? "Show again" : "Open " + title;
      preview = <>
        <div className="kc-inline"><KaironIcon name={CONTOUR_META[contourForView(action.view)].icon} size={18} />
          <strong>{[title, ...filters, matchup, action.kit_champion_id, action.patch_filter, !enemy && action.opponent_filter].filter(Boolean).join(" · ")}</strong>
        </div>
        {shown ? <small role="status"><Icon name="check" size={14} /> Shown in workspace</small> : <small>{auto?.reason ?? action.label}</small>}
      </>;
      break;
    }
    case "propose_forge_lineup":
      label = action.operation === "undo" ? "Undo rehearsal edit" : action.operation === "copy_to_branch" ?
        "Copy branch" : action.copy_after_stage ? "Stage and copy to compare" : "Load into Draft Forge";
      preview = <><strong>{action.label}</strong>
        {action.copy_after_stage && <small>Copy the staged lineup to Branch {action.target_branch === "A" ? "B" : "A"}.</small>}
        {lineup("Ally", action.ally_slots)}{lineup("Enemy", action.enemy_slots)}
        {!!action.priority_bans?.length && <div className="kc-lineup"><strong>Priority bans</strong>
          {action.priority_bans.map(ban => <span key={ban.champion_id}>{chip(ban)}</span>)}</div>}
      </>;
      if (state && state.context_ref.immutable_context_id !== props.answer.context_id) reason = "Series changed · Ask again";
      else if (state && [...action.ally_slots, ...action.enemy_slots, ...(action.priority_bans ?? [])].some(slot =>
        !state.draft.pool.some(c => c.champion_id === slot.champion_id && c.available))) {
        reason = "Lineup unavailable in the current series pool";
      }
      break;
    case "propose_draft_undo":
      label = "Confirm official Undo";
      reason = blocked(props, true);
      if (!reason && state?.draft.draft_version !== action.draft_version) reason = "Turn changed · Ask again";
      preview = <><strong>Series Draft · Turn {action.turn + 1} → Turn {action.turn}</strong>
        <p>Reverse {action.champion_name} {action.action_type.toLowerCase()}.</p></>;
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
        {!state?.draft.actions.length && action.map_objectives.join(" · ").length > 400 && <small>Map priority exceeds 400 characters. Shorten it before loading.</small>}</>;
      break;
    case "propose_role_tasks":
      label = `Add ${action.tasks.length} Role Task${action.tasks.length === 1 ? "" : "s"}`;
      reason = blocked(props) || (state?.plan?.lifecycle !== "ACTIVE" ? "Activate the map plan first" :
        ["REVIEW", "COMPLETE"].includes(state.stage) ? "Map closed" : "");
      preview = <><strong>{action.label}</strong>
        <label>Audience for this batch
          <select value={audience} disabled={pending || !!done} onChange={e => setAudience(e.target.value as typeof audience)}>
            <option value="STAFF_ONLY">Staff only</option>
            <option value="PLAYER_VISIBLE">Player visible</option>
          </select>
        </label>
        {action.tasks.map((task, i) => <div className="kc-task" key={i}>
          <div className="kc-inline"><RoleMark lane={task.role} size={16} /><strong>{task.role} · {task.phase}</strong>
            <small>{audience === "STAFF_ONLY" ? "Staff only" : "Player visible"}</small></div>
          <p>{task.trigger}</p><small>Fallback · {task.fallback}</small>
        </div>)}
        {state?.active_brief && audience === "PLAYER_VISIBLE" &&
          <strong>Player-visible edits revoke the current brief.</strong>}</>;
      break;
  }
  if (props.stale && action.kind !== "navigate_ui") reason = "View changed · Ask again";
  return (
    <section className="kc-proposal-card" data-kind={action.kind}>
      {preview}
      <small>{action.kind === "navigate_ui" ? action.rationale.replaceAll("BOT_2V2", "Bot 2v2")
        .replaceAll("MID_JGL_2V2", "Mid + Jungle 2v2").replaceAll("ALL_TIER1", "All Tier-1") : action.rationale}</small>
      <button className="kc-primary" type="button" disabled={pending || !!reason || (!!done && action.kind !== "navigate_ui")} onClick={() => void apply()}>
        {pending ? "Applying…" : (action.kind === "navigate_ui" ? label : done ? <><Icon name="check" size={14} /> {done}</> : label)}
      </button>
      {!done && !pending && action.kind !== "navigate_ui" &&
        <button type="button" onClick={() => setDismissed(true)}>Dismiss</button>}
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
    {answer.brief_draft?.template === "custom" && <CustomCard {...props} brief={answer.brief_draft} />}
    {answer.brief_draft?.template === "default_tactical" && <BriefCard {...props} brief={answer.brief_draft.body} />}
    {answer.tactical_brief && <BriefCard {...props} brief={answer.tactical_brief} />}
    {answer.proposed_actions?.map((action, i) => <ActionCard key={i} action={action} {...props} />)}
  </>;
}
