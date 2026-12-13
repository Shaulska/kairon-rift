import { PatchReference } from "./PatchReference";
import { SeriesPlanning } from "./SeriesPlanning";
import type { WorkspaceSnapshot } from "./types";

export function MetaPatchesPanel({ state, nameFor, championFor }: {
  state: WorkspaceSnapshot;
  nameFor: (id: string) => string;
  championFor: (id: string) => string;
}) {
  return <>
    <section className="panel evidence-stack" aria-label="Workspace rules">
      <p className="section-kicker">Current rehearsal · Map {state.series.game_no}</p>
      <h2>{state.context.patch_id ? `Patch ${state.context.patch_id}` : "Workspace patch unknown"}</h2>
      <h3>{state.ruleset.label}</h3>
      <p>Confirmed picks leave both teams’ pools for later maps. Bans apply only to the current map.</p>
      <p className="body-muted">{state.ruleset.ruleset_id} · {state.ruleset.provenance} · DISABLEMENTS_UNVERIFIED</p>
    </section>
    <SeriesPlanning state={state} nameFor={nameFor} championFor={championFor} />
    <section className="panel evidence-stack" aria-label="Patch reference">
      <p className="section-kicker">Separate reference · Applicability unknown</p>
      <h2>Check a second-cast timing</h2>
      <p>Compare the reviewed cooldown change with the setup window before relying on another cast.</p>
      <PatchReference />
      <p className="body-muted">Patch 27.01 · Upcoming regime reset, not yet active. Current pools and history stay unchanged.</p>
    </section>
  </>;
}
