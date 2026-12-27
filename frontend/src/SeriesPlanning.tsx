import { ChampionDetails, useChampionDisplay } from "./Champion";
import type { WorkspaceSnapshot } from "./types";

const score = (pair: number[]) => pair.join("–");
const reservation = {
  RESERVED: "Reserved after this draft",
  PICKED_NOW: "Used in this draft",
  UNAVAILABLE: "Unavailable from earlier picks",
  UNUSED_AT_END: "Unused when the series ends",
} as const;

export function SeriesPlanning({ state, nameFor }: {
  state: WorkspaceSnapshot; championFor: (id: string) => string; nameFor: (id: string) => string;
}) {
  const projection = state.series_projection;
  const meta = state.later_map_meta;
  const { chip, chips, text } = useChampionDisplay(state, !!projection || !!meta);
  if (!projection && !meta) return null;
  return <>
    {projection && <section className="panel planning-panel" aria-label="Hypothetical series paths">
      <p className="section-kicker">Hypothetical · Best of {projection.max_games} · First to {projection.wins_required}</p>
      <h2>Reserve a later-map fallback</h2>
      <p>From map {projection.start_game_no} at {score(projection.confirmed_score)}, compare when each route uses {chip(projection.fallback_pick_id)}.</p>
      <p className="body-muted">Compare reserve availability if each game is reached. Results are illustrative. Role feasibility is unknown.</p>
      <div className="plan-columns">{projection.branches.map(branch =>
        <article className="plan-branch" key={branch.branch_id}>
          <h3>{text(state.assessment?.branches.find(item => item.branch_id === branch.branch_id)?.label ?? branch.branch_id)}</h3>
          <p>{state.series.teams.reduce((label, team) => label.replaceAll(team.team_id, team.name), text(branch.assumption))}</p>
          <ol className="series-path">{branch.games.map(game =>
            <li key={game.game_no}>
              <div className="path-heading"><strong>Map {game.game_no}</strong><span>{reservation[game.fallback_status]}</span></div>
              <p>{chip(projection.fallback_pick_id)}</p>
              <details className="planning-details"><summary>Reach conditions, picks and pools</summary>
                <p>Illustration only · If {nameFor(game.assumed_winner_team_id)} wins · {score(game.score_before)} → {score(game.score_after)}</p>
                <p>Reachable starting scores · {game.reachable_scores.map(score).join(" or ")}</p>
                {game.selection?.basis === "SYNTHETIC_FIRST_SELECTION" && <p>
                  Assumed first pick · {game.selection.first_pick_team_id ? nameFor(game.selection.first_pick_team_id) : "Unknown"}
                  {" · Red side · "}{game.selection.red_team_id ? nameFor(game.selection.red_team_id) : "Unknown"}
                </p>}
                {projection.team_ids.map(team => <div key={team} className="path-team">
                  <h4>{nameFor(team)}</h4>
                  <p>Assumed picks · {chips(game.picks_by_team[team])}</p>
                  <ChampionDetails summary={"Available before draft (" + game.available_by_team[team].length + ")"}>
                    {() => chips(game.available_by_team[team])}
                  </ChampionDetails>
                </div>)}
              </details>
            </li>)}</ol>
        </article>)}</div>
    </section>}
    {meta && <section className="panel planning-panel" aria-label="Fictional observed cohorts">
      <p className="section-kicker">Observed in fictional sample</p>
      <h2>Later-map pick history</h2>
      <p>{chip(meta.champion_id)} · {meta.patch_id} · {meta.ruleset_id} · Best of {meta.max_games}</p>
      <p className="body-muted">Scores list {state.series.teams.map(team => team.name).join(" / ")} before the draft. Eligible games reached the map and have recorded availability and picks.</p>
      {meta.cohorts.length ? <div className="cohort-list">
        <div aria-hidden="true" className="cohort-row cohort-legend"><span>Map · score</span><span>Reached</span><span>Eligible</span><span>Available</span><span>Picked</span></div>
        {meta.cohorts.map(row => <div className="cohort-row" key={row.game_no + ":" + score(row.score_before)}>
          <strong>Map {row.game_no} · {score(row.score_before)}</strong>
          {([["Reached", row.reached_games], ["Eligible", row.eligible_games], ["Available", row.available_games], ["Picked", row.picked_games]] as const).map(([label, value]) =>
            <span key={label}><small>{label} </small>{value}</span>)}
        </div>)}
      </div> : <p>No reached games match this cohort at the cutoff.</p>}
      <details className="planning-details"><summary>Cohort source and contributing games</summary>
        <p>Source · {meta.source_id} · Available by {meta.cutoff}</p>
        <ul>{meta.cohorts.map(row => <li key={row.game_no + ":" + score(row.score_before)}>Map {row.game_no} · {score(row.score_before)} · {row.game_ids.join(", ") || "No eligible game IDs"}</li>)}</ul>
      </details>
    </section>}
  </>;
}
