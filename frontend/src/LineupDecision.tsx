import type { Readiness, WorkspaceSnapshot } from "../../contracts/generated/http";
import { Badge, words } from "./WorkspaceUi";
import "./design/v1.1/lineup.css";

export function LineupDecision({ fit, state }: {
  fit?: Readiness | null;
  state?: WorkspaceSnapshot;
}) {
  const current = fit ?? state?.readiness;
  if (!current) return <p>Lineup unverified. Refresh the workspace before approval.</p>;
  const choices = Object.entries(current.assignments);
  const alternatives = state?.assessment?.branches;
  return <section className="kr-lineup-decision" aria-label="Lineup readiness">
    <div>
      <strong>Starting five</strong>
      <Badge tone={!current.stale && current.status === "POOL_FITS" ? "positive" : "warning"}>
        {current.stale && "Reassess · "}{words(current.status)}
      </Badge>
      {state?.plan && <span>Plan v{state.plan.plan_version}</span>}
    </div>
    <p>{current.reason}</p>
    {(current.stale || current.status !== "POOL_FITS") && <p>{current.fallback}</p>}
    {choices.length > 0 && <p>{choices.map(([role, id]) => words(role) + " " + id).join(" · ")}</p>}
    {alternatives && <p>{alternatives.map(row =>
      (row.branch_id === "primary" ? "Primary" : "Reserve") + " " + row.pick_id + " · " +
      (row.readiness?.stale ? "Reassess" : words(row.readiness?.status))).join(" / ")}</p>}
    {current.lineup_confirmed_at && <small>Lineup confirmed <time dateTime={current.lineup_confirmed_at}>
      {current.lineup_confirmed_at}</time></small>}
  </section>;
}
