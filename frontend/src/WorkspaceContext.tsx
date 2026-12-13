import type { WorkspaceSnapshot } from "./types";
import { words, Badge } from "./WorkspaceUi";

export function WorkspaceContext({ state, contextOpen }: { state: WorkspaceSnapshot; contextOpen: boolean }) {
  return <>
    <section
      className="series-strip"
      aria-label="Current series context"
    >
      <div className="matchup">
        <div className="team-crest crest-a">
          {state.series.teams[0]?.name.slice(0, 1)}
        </div>
        <span className="team-name">
          {state.series.teams[0]?.name}
        </span>
        <div className="series-score">
          <strong>{state.series.teams[0]?.score}</strong>
          <span>:</span>
          <strong>{state.series.teams[1]?.score}</strong>
        </div>
        <span className="team-name">
          {state.series.teams[1]?.name}
        </span>
        <div className="team-crest crest-b">
          {state.series.teams[1]?.name.slice(0, 1)}
        </div>
      </div>
      <div className="series-meta">
        <span>
          Map <strong>{state.series.game_no}</strong> · {state.series.max_games ? `Best of ${state.series.max_games}` : "Format unavailable"} · first to {state.series.wins_required}
        </span>
        <span className="meta-divider" />
        <span>{words(state.context.mode)}</span>
        <span>{!state.series.reachable_games ? "Reachability unavailable" : state.series.reachable_games.length
          ? `Reachable maps · ${state.series.reachable_games.join(", ")}`
          : "No remaining maps"}</span>
        <Badge
          tone={state.stage === "COMPLETE" ? "positive" : "neutral"}
        >
          {state.stage === "COMPLETE"
            ? "Series complete"
            : "Custom Fearless"}
        </Badge>
      </div>
    </section>

    <section id="workspace-evidence" className="context-panel panel" hidden={!contextOpen}>
      <div className="panel-heading">
        <h2>Reproducible context</h2>
        <Badge tone="muted">
          {state.context.perspective.kind === "TEAM"
            ? "Team perspective"
            : "Observer perspective"}
        </Badge>
      </div>
      <dl className="context-grid">
        <div>
          <dt>Available as of</dt>
          <dd>{state.context.as_of}</dd>
        </div>
        <div>
          <dt>Model status</dt>
          <dd>{state.model_result.message}</dd>
        </div>
        <div>
          <dt>Ruleset</dt>
          <dd>{state.ruleset.label}</dd>
        </div>
        <div>
          <dt>Patch</dt>
          <dd>
            {state.context.patch_id ??
              "Not established · synthetic fixture"}
          </dd>
        </div>
        <div>
          <dt>Current map plan</dt>
          <dd>
            {state.context.plan_id
              ? `Version ${state.context.plan_version}`
              : "Awaiting map plan activation"}
          </dd>
        </div>
        <div>
          <dt>Active series intent</dt>
          <dd>{state.active_series_plan ? `v${state.active_series_plan.plan_version} · ${state.active_series_plan.series_intent}` : "Awaiting coach activation"}</dd>
        </div>
        <div>
          <dt>History cutoff</dt>
          <dd>{state.context.history_cutoff}</dd>
        </div>
        <div>
          <dt>Availability basis</dt>
          <dd>{words(state.context.availability_basis)}</dd>
        </div>
        <div>
          <dt>State revision</dt>
          <dd>{state.context.state_version}</dd>
        </div>
        <div>
          <dt>Branch</dt>
          <dd>{state.context.branch_id}</dd>
        </div>
        <div>
          <dt>Execution generation</dt>
          <dd>{state.context.generation_id}</dd>
        </div>
        <div>
          <dt>Snapshot</dt>
          <dd>{state.context.snapshot_hash}</dd>
        </div>
        <div>
          <dt>Visibility</dt>
          <dd>{state.context.visibility_scope}</dd>
        </div>
      </dl>
      <p className="microcopy">{state.notice}</p>
    </section>
  </>;
}
