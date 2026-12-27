import type { ObservedDraftAction, ObservedTeam, RetrospectiveFrame } from "../../contracts/generated/http";
import { DraftSlot } from "./Champion";
import { time } from "./WorkspaceUi";

const historicalArt = "Historical portrait unavailable";
const sideLabels = { blue: "Blue side", red: "Red side" };

export function SourceClock({ seconds, label }: { seconds: number | null; label: string }) {
  return <dl className="observer-clock">
    <dt>{label}</dt>
    <dd className="kr-dial-outer">
      <div className="kr-dial-groove">
        <div className="kr-dial-core">
          {seconds === null ? "Unknown" : <>
            <strong>{seconds < 0 && "−"}{time(Math.abs(seconds) * 1000)}</strong>
            <small>{seconds} s</small>
          </>}
        </div>
      </div>
    </dd>
  </dl>;
}

function ObservedTeamRail({ team, actions, portraitLabel }: { team: ObservedTeam; actions: ObservedDraftAction[]; portraitLabel: string }) {
  return <article className="observed-team kr-surface-z0" data-team-side={team.side ?? "unknown"}>
    <header className="observed-team-heading">
      <div>
        <p className="observer-side">{team.side ? sideLabels[team.side] : "Side unobserved"}</p>
        <h3>{team.name ?? "Team name unobserved"}</h3>
      </div>
      <dl className="observer-money">
        <dt>Player money total</dt>
        <dd>{team.observed_money?.toLocaleString("en-US") ?? "Unknown"}</dd>
      </dl>
    </header>
    {(["pick", "ban"] as const).map(kind => {
      const group = actions.filter(action => action.side === team.side && action.kind === kind);
      const noun = kind === "pick" ? "Picks" : "Bans";
      return <section key={kind} className="observed-group" aria-label={noun}>
        <h4>{noun}</h4>
        {group.length === 0
          ? <p className="unobserved">No {noun.toLowerCase()} observed</p>
          : <ul className={'observed-slots observed-' + kind}>{group.map(action =>
            <li key={action.sequence} data-draft-action data-kind={kind} data-side={action.side}>
              <DraftSlot name={action.champion} label={`${kind === "pick" ? "Pick" : "Ban"} · Turn ${action.sequence}`}
                compact={kind === "ban"} fallbackLabel={portraitLabel} />
            </li>)}</ul>}
      </section>;
    })}
  </article>;
}

function ComparisonSlot({ action }: { action: ObservedDraftAction }) {
  return <div className="observer-compare-slot">
    <DraftSlot name={action.champion} label={`${action.kind === "pick" ? "Pick" : "Ban"} · ${sideLabels[action.side]}`}
      compact fallbackLabel={historicalArt} />
    <span>{action.team}</span>
  </div>;
}

function PreviousMap({ frame }: { frame: RetrospectiveFrame }) {
  if (frame.previous_map_draft.length === 0) return null;
  return <section className="observer-card kr-surface-z0">
    <h2>Previous map comparison</h2>
    <table className="observer-comparison">
      <caption>Draft comparison by observed action order</caption>
      <colgroup><col className="observer-turn-col" /><col /><col /></colgroup>
      <thead><tr><th scope="col">Turn</th><th scope="col">Map {frame.map_number - 1}</th>
        <th scope="col">Map {frame.map_number} through this cutoff</th></tr></thead>
      <tbody>{frame.previous_map_draft.map((previous, i) => {
        const current = frame.draft[i];
        return <tr key={previous.sequence}><th scope="row">{previous.sequence}</th>
          <td><ComparisonSlot action={previous} /></td>
          <td>{current ? <ComparisonSlot action={current} /> : "Not yet observed"}</td></tr>;
      })}</tbody>
    </table>
  </section>;
}

export default function ObservedFrame({ frame, fictional = false }: { frame: RetrospectiveFrame; fictional?: boolean }) {
  return <>
    {frame.winner !== null && <div className="observer-result" role="status">
      <span>Confirmed map winner</span><strong>{frame.winner}</strong>
    </div>}
    <section className="observer-draft" aria-labelledby="observed-draft-title">
      <h2 id="observed-draft-title">Observed draft</h2>
      <p>{fictional ? "Fictional picks in file order." : "Initials stand in for historical portraits. Official pool unavailable because event rules, roster and exceptions are unverified."}</p>
      <div className="observed-teams">
        {frame.teams.map((team, i) => <ObservedTeamRail team={team} actions={frame.draft} portraitLabel={fictional ? "Fictional champion" : historicalArt} key={team.side ?? i} />)}
      </div>
    </section>
    <PreviousMap frame={frame} />
  </>;
}
