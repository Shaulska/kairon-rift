import type { CatalogView } from "../../contracts/generated/http";
import { currentClashPool } from "./api";
import type { WorkspaceSnapshot } from "./types";
import { useWorkspaceShell, viewTitle, type Subject, type View } from "./WorkspaceShellContext";

export function subjectIds(subject: Subject, state: WorkspaceSnapshot | null, view: View) {
  const { forge_context: forge, matchup_context: pair, kit_context: kit } = subject;
  if (kit) return [kit.champion_id];
  if (forge) return [...forge.ally_slots ?? [], ...forge.enemy_slots ?? []].map(s => s.champion_id);
  if (pair) return [pair.champion_id, pair.ally_partner_id, pair.opponent_id, pair.opponent_partner_id]
    .filter((id): id is string => !!id);
  if (!["draft", "strategy", "replay", "review"].includes(view)) return [];
  return state?.draft.actions.filter(a => a.kind === "PICK").map(a => a.champion_id) ?? [];
}

type Props = {
  subject: Subject;
  view: View;
  state: WorkspaceSnapshot | null;
  catalog: CatalogView | null;
  sharing: string;
};

export function AgentContext({ subject, view, state, catalog, sharing }: Props) {
  const { display } = useWorkspaceShell();
  const { forge_context: forge, matchup_context: pair, kit_context: kit, meta_context: meta } = subject;
  const stage = forge ?? pair ?? meta;
  const sample = display?.view === view ? display.sample : undefined;
  const pool = view === "clash" ? currentClashPool() : undefined;
  const name = (id: string) => catalog?.champions.find(c => c.id === id)?.name ?? id;
  const side = state?.draft.selection?.blue_team_id;
  const series = state && [
    "Game " + state.series.game_no, state.series.teams.map(t => t.name).join(" vs "),
    !side ? "Side pending" : side === state.context.perspective.team_id ? "Blue" : "Red",
    "Match " + (state.context.patch_id ?? "unknown"),
  ].join(" · ");
  const range = stage && "Stage sample " + (stage.from_patch || sample?.from || "earliest") +
    "–" + (stage.to_patch || sample?.to || "latest");
  const build = kit?.to_version ?? catalog?.version;
  const source = [
    viewTitle(view, state),
    forge && `Branch ${forge.branch} (${forge.ally_slots?.length ?? 0}/5)`,
    !stage && !kit && series, range, build && "Kit build " + build,
  ].filter(Boolean).join(" · ");
  const matchup = pair && [
    [pair.champion_id, pair.ally_partner_id], [pair.opponent_id, pair.opponent_partner_id],
  ].map(team => team.map(id => id && name(id)).filter(Boolean).join(" + ")).filter(Boolean).join(" vs ");
  const summary = [
    forge && forge.ally_slots?.map(slot => slot.champion_name).join(" · "),
    forge?.enemy_slots?.length && "vs " + forge.enemy_slots.map(slot => slot.champion_name).join(" · "),
    matchup, !pair && !forge && subjectIds(subject, state, view).map(name).join(" · "),
    forge?.selected_role && "Next " + forge.selected_role,
    pair?.lane === "BOT_2V2" ? "Bot 2v2" : pair?.lane === "MID_JGL_2V2" ? "Mid + Jungle 2v2" : pair?.lane,
    meta?.role, meta?.search,
    pool && pool.roles.filter(r => r.champions.length).length + " roles",
  ].filter(Boolean).join(" · ");
  return <div className="kc-context">
    <strong>{source}</strong>
    <div>{summary || (state ? "No picks" : "No selection")} <span>{sharing}</span></div>
    <details>
      <summary>Inspect attached context</summary>
      {series && <p>{series} · History cutoff {state?.context.history_cutoff}</p>}
      {stage && sample && <p>{sample.synthetic ? "Fictional" : "Historical"} · {sample.matches} matches · {range}</p>}
      {forge && <>
        <p>Revision {forge.branch_revision} · {forge.evaluation_id ?? "Evaluation pending"}</p>
        <p>Priority bans · {forge.priority_bans?.join(", ") || "None"}</p>
        <p>Local exclusions · {display?.exclusions?.join(", ") || "None"} (board only)</p>
      </>}
      {state && <p>Series draft · {state.draft.actions.map(a =>
        [a.acting_team_id, a.kind, a.champion_id].join(" ")).join(" · ") || "No actions"}</p>}
      {stage && <p>{stage.league === "ALL_TIER1" ? "All Tier-1" : stage.league} · {
        [forge?.pool_role, forge?.sort_by, meta?.sort_by, pair?.mode].filter(Boolean).join(" · ").replaceAll("_", " ")}</p>}
      {kit && <p>{kit.locale} · {kit.from_version && kit.from_version + " → "}{build}</p>}
      {build && <p>Cached kit reference only. Check the build against the match patch.</p>}
      <p>0 scrims attached · Player history off for this attachment · MODEL_NOT_ADMITTED</p>
      <p>Send includes the question, up to five turns and the selection below.
        {state && " The server resolves the saved series revision."}
        {sharing === "Offline only" ? " Chat stays on this server." :
          " The selected provider may receive relevant evidence. Player previews use an isolated selection."}</p>
      <pre>{JSON.stringify({ workspace_id: state?.workspace_id, context_id: state?.context_ref.immutable_context_id,
        active_view: view, ...subject, clash_context: pool }, null, 2)}</pre>
    </details>
  </div>;
}
