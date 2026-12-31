import type { CopilotSpeechContext, WorkspaceSnapshot } from "../../contracts/generated/http";
import type { Subject, View } from "./WorkspaceShellContext";

// Offline public names. The server also checks the dated Leaguepedia directory independently.
const publicTeams = new Set([
  "FlyQuest", "Cloud9", "Gen.G", "T1", "Fnatic", "G2 Esports", "Team Liquid", "Hanwha Life Esports",
  "Dplus KIA", "KT Rolster", "Bilibili Gaming", "Top Esports", "JD Gaming", "Karmine Corp",
]);

// Only displayed public IDs. A rehearsal has allies and enemies but no verified map sides.
export function championContext(subject: Subject, state: WorkspaceSnapshot | null, view: View): CopilotSpeechContext {
  const { forge_context: forge, matchup_context: pair, kit_context: kit } = subject;
  const series = ["draft", "strategy", "replay", "review"].includes(view) ? state : null;
  const draft = series?.draft;
  const actions = draft?.actions ?? [];
  const picks = (team?: string | null) => actions.filter(a => team && a.kind === "PICK" && a.acting_team_id === team)
    .map(a => a.champion_id).slice(0, 5) as CopilotSpeechContext["blue_picks"];
  const selected = pair ? [pair.champion_id, pair.ally_partner_id, pair.opponent_id, pair.opponent_partner_id] : [];
  const unassigned = actions.filter(a => a.kind === "PICK" && a.acting_team_id !== draft?.selection?.blue_team_id
    && a.acting_team_id !== draft?.selection?.red_team_id);
  const entities = [kit?.champion_id, forge?.candidate_id, ...unassigned.map(a => a.champion_id),
    ...[...forge?.ally_slots ?? [], ...forge?.enemy_slots ?? []].map(s => s.champion_id)];
  const patch = series?.context.patch_id;
  return {
    active_view: view, build: kit?.to_version,
    patch: patch && /^\d{1,3}\.\d{1,3}$/.test(patch) ? patch : null,
    blue_picks: picks(draft?.selection?.blue_team_id), red_picks: picks(draft?.selection?.red_team_id),
    bans: (forge?.priority_bans ?? actions.filter(a => a.kind === "BAN").map(a => a.champion_id))
      .slice(0, 10) as CopilotSpeechContext["bans"],
    selected_pair: selected.filter(Boolean) as CopilotSpeechContext["selected_pair"],
    entities: [...new Set(entities.filter(Boolean))].slice(0, 12) as CopilotSpeechContext["entities"],
  };
}

export function speechContext(subject: Subject, state: WorkspaceSnapshot | null, view: View,
  build?: string | null, language: CopilotSpeechContext["language_hint"] = "auto",
  directory: readonly string[] = []): CopilotSpeechContext {
  const context = championContext(subject, state, view);
  const teams = view === "forge" ? [] : state?.series?.teams.map(team => team.name)
    .filter(name => name.length <= 64 && (publicTeams.has(name) || directory.includes(name))) ?? [];
  const entities = [...new Set([...teams, ...context.entities ?? []])].slice(0, 12);
  return { ...context, build: context.build ?? build, language_hint: language,
    entities: entities as CopilotSpeechContext["entities"] };
}

export function subjectIds(subject: Subject, state: WorkspaceSnapshot | null, view: View) {
  const context = championContext(subject, state, view);
  return [...new Set([...context.entities ?? [], ...context.selected_pair ?? [],
    ...context.blue_picks ?? [], ...context.red_picks ?? [], ...context.bans ?? []])];
}
