import type { CatalogView } from "../../contracts/generated/http";
import { currentClashPool } from "./api";
import type { WorkspaceSnapshot } from "./types";
import { useWorkspaceShell, viewTitle, type Subject, type View } from "./WorkspaceShellContext";
import { championContext } from "./speechContext";

type Props = {
  subject: Subject;
  view: View;
  state: WorkspaceSnapshot | null;
  catalog: CatalogView | null;
  sharing: string;
  switchingSeries: boolean;
  returnToDraft: () => void;
};

export function AgentContext({ subject, view, state, catalog, sharing, switchingSeries, returnToDraft }: Props) {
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
  const turn = state?.draft.next_action;
  const actor = state?.series.teams.find(team => team.team_id === turn?.acting_team_id);
  const current = turn && actor ? actor.name + " to " + turn.kind.toLowerCase() : state?.stage;
  const scope = forge
    ? `Forge · Branch ${forge.branch ?? "unassigned"} (${forge.ally_slots?.length ?? 0}/5 picks) · Hypothetical`
    : view === "forge" ? "Forge · Select a branch"
    : state ? [state.series.teams.map(t => t.name).join(" vs "), "Map " + state.series.game_no,
      current, "rev " + state.context.state_version].join(" · ") : "No active series";
  const source = [!forge && viewTitle(view, state), range, build && "Kit build " + build].filter(Boolean).join(" · ");
  const matchup = pair && [
    [pair.champion_id, pair.ally_partner_id], [pair.opponent_id, pair.opponent_partner_id],
  ].map(team => team.map(id => id && name(id)).filter(Boolean).join(" + ")).filter(Boolean).join(" vs ");
  const selection = championContext(subject, state, view);
  const summary = [
    forge && forge.ally_slots?.map(slot => slot.champion_name).join(" · "),
    forge?.enemy_slots?.length && "vs " + forge.enemy_slots.map(slot => slot.champion_name).join(" · "),
    matchup, !pair && !forge && [...selection.entities ?? [], ...selection.blue_picks ?? [], ...selection.red_picks ?? []]
      .map(name).join(" · "),
    !!selection.bans?.length && "Bans · " + selection.bans.map(name).join(", "),
    forge?.selected_role && "Next " + forge.selected_role,
    pair?.lane === "BOT_2V2" ? "Bot 2v2" : pair?.lane === "MID_JGL_2V2" ? "Mid + Jungle 2v2" : pair?.lane,
    meta?.role, meta?.search,
    pool && pool.roles.filter(r => r.champions.length).length + " roles",
  ].filter(Boolean).join(" · ");
  return <div className="kc-context">
    <div>Answering about</div>
    <strong>{scope}</strong>
    {state && switchingSeries && <div>Series switcher open · using active series{" "}
      <button type="button" className="kc-return" onClick={returnToDraft}>Return to Draft</button>
    </div>}
    {source && <div>{source}</div>}
    <div>{summary || (!state && !stage && !kit ? "Select a series for draft advice." : "")} <span>{sharing}</span></div>
    <details>
      <summary>Inspect attached context</summary>
      {!forge && series && <p>{series} · History cutoff {state?.context.history_cutoff}</p>}
      {stage && sample && <p>{sample.synthetic ? "Fictional" : "Historical"} · {sample.matches} matches · {range}</p>}
      {forge && <>
        <p>Revision {forge.branch_revision} · {forge.evaluation_id ?? "Evaluation pending"}</p>
        <p>Priority bans · {forge.priority_bans?.join(", ") || "None"}</p>
        <p>Local exclusions · {display?.exclusions?.join(", ") || "None"} (board only)</p>
      </>}
      {!forge && state && <p>Series draft · {state.draft.actions.map(a =>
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
