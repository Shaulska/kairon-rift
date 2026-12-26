import { RoleMark, roleOrder } from "./RoleMark";
import type { Readiness, WorkspaceSnapshot } from "../../contracts/generated/http";
import { Badge, words } from "./WorkspaceUi";
import "./design/v1.1/lineup.css";

export function LineupDecision({ fit, state }: {
  fit?: Readiness | null;
  state?: WorkspaceSnapshot;
}) {
  const current = fit ?? state?.readiness;
  if (!current) return <p>Lineup unverified. Refresh the workspace before approval.</p>;
  const waiting = current.lineup_confirmed_at && !current.stale && current.status === "UNVERIFIED" &&
    state && !state.draft.complete && !fit;
  const choices = roleOrder.filter(role => current.assignments[role]);
  const fits = !current.stale && current.status === "POOL_FITS";
  const alternatives = state?.assessment?.branches;
  return <section className="kr-lineup-decision" aria-label="Lineup readiness">
    <div>
      <strong>{current.lineup_confirmed_at ? "Starting five confirmed" : "Starting five"}</strong>
      <Badge tone={fits ? "positive" : "warning"}>
        {current.stale && "Reassess · "}{waiting ? "Fit pending · five picks needed" : words(current.status)}
      </Badge>
      {state?.plan && <span>Plan v{state.plan.plan_version}</span>}
    </div>
    {!fits && <p>{current.reason}</p>}
    {!waiting && (current.stale || current.status !== "POOL_FITS") && <p>{current.fallback}</p>}
    {choices.length > 0 && <p className="kr-lineup-picks">{choices.map(role =>
      <span className="kr-role-pair" key={role}><RoleMark lane={role} /> {current.assignments[role]}</span>)}</p>}
    {(fits || alternatives || current.lineup_confirmed_at) && <details>
      <summary>Lineup details</summary>
      {fits && <p>{current.reason}</p>}
      {alternatives && <p>{alternatives.map(row =>
        (row.branch_id === "primary" ? "Primary" : "Reserve") + " " + row.pick_id + " · " +
        (row.readiness?.stale ? "Reassess" : words(row.readiness?.status))).join(" / ")}</p>}
      {current.lineup_confirmed_at && <small>Lineup confirmed <time dateTime={current.lineup_confirmed_at}>
        {new Date(current.lineup_confirmed_at).toLocaleString(undefined, {dateStyle:"medium",timeStyle:"short"})}</time></small>}
    </details>}
  </section>;
}
