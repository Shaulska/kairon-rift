import { useEffect, useRef, useState } from "react";
import type {
  ObservedDraftAction,
  ObservedTeam,
  RetrospectiveFrame,
  RetrospectiveView,
} from "../../contracts/generated/http";
import { readStorage, writeStorage } from "./storage";
import { DraftSlot } from "./Champion";
import { Brand, LegalNotice, ThemeToggle } from "./Design";
import "./observer.css";

const sessions = "/v1/retrospective/sessions";
const sessionKey = "rift-oracle.observer-session.v1";
const stages = ["Opening draft", "Completed draft", "In game", "Map review"];
const historicalArt = "Historical portrait unavailable";
const sideLabels = { blue: "Blue side", red: "Red side" };
const phaseLabels = { PREGAME: "Pregame", IN_GAME: "In game", FINISHED: "Finished", UNKNOWN: "Unknown" };

async function request(path: string, body?: object): Promise<RetrospectiveView> {
  const response = await fetch(path, {
    method: body ? "POST" : "GET",
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
    cache: "no-store",
  });
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    if (data?.error?.code === "STALE_CONTEXT") {
      throw new Error("The replay cutoff changed. Refresh this session to load the latest cutoff, then choose again.");
    }
    if (data?.error?.code === "SOURCE_CHANGED") {
      throw new Error("The admitted scenario changed. Start a new observer session to use the current source.");
    }
    throw new Error(data?.error?.message ?? "The local observer session is unavailable.");
  }
  return response.json();
}

function ObservedTeamRail({ team, actions }: { team: ObservedTeam; actions: ObservedDraftAction[] }) {
  return <article className="observed-team" data-team-side={team.side ?? "unknown"}>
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
                compact={kind === "ban"} fallbackLabel={historicalArt} />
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
  return <section className="observer-card">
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

function Evidence({ view }: { view: RetrospectiveView }) {
  const { frame } = view;
  const moneyTeams = frame.teams.filter(team => team.observed_money !== null).length;
  const entries = [
    ["Source", "Local GRID sample"],
    ["Sample", `Two maps · ${view.checkpoint_count} retained checkpoints`],
    ["Draft coverage", `${frame.draft.length} observed actions through this map cutoff`],
    ["Economy coverage", `${moneyTeams} of ${frame.teams.length} teams have five observed player money values`],
    ["Perspective", view.perspective],
    ["Availability", view.availability],
    ["Historical receipt", "Unverified"],
    ["Team visibility", view.team_visibility],
    ["Event patch", "Unknown at this cutoff"],
    ["Historical portraits", "No admitted patch or Riot champion identity at this cutoff"],
    ["Official pool", view.official_pool],
    ["Session version", view.version],
    ["Source revision", view.source_revision],
    ["Archive SHA-256", view.source_file_sha256],
    ["Context hash", view.context_hash],
  ] as const;
  return <details className="observer-card observer-evidence">
    <summary>Evidence and disclosure</summary>
    <dl>{entries.map(([term, value]) =>
      <div key={term}><dt>{term}</dt><dd>{value}</dd></div>)}</dl>
  </details>;
}

export default function Retrospective() {
  const [view, setView] = useState<RetrospectiveView | null>(null);
  const [error, setError] = useState("");
  const sessionId = useRef<string | null>(null);
  const [busy, setBusy] = useState(() => !!readStorage("sessionStorage", sessionKey));
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    let active = true;
    const saved = sessionId.current ?? readStorage("sessionStorage", sessionKey);
    if (saved) {
      sessionId.current = saved;
      setBusy(true);
      request(sessions + "/" + encodeURIComponent(saved))
        .then(state => { if (active) setView(state); })
        .catch(e => { if (active) setError(e.message); })
        .finally(() => { if (active) setBusy(false); });
    }
    return () => { active = false; };
  }, [refresh]);

  async function change(cursor?: number, reset = false) {
    if (busy) return;
    setBusy(true);
    setError("");
    const base = { schema_version: "1.0", idempotency_key: crypto.randomUUID() };
    try {
      const next = view && cursor !== undefined
        ? await request(sessions + "/" + encodeURIComponent(view.session_id), {
            ...base, expected_version: view.version, context_hash: view.context_hash,
            command: reset ? "reset" : "seek", cursor,
          })
        : await request(sessions, base);
      sessionId.current = next.session_id;
      writeStorage("sessionStorage", sessionKey, next.session_id);
      setView(next);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Observer request failed.");
    } finally {
      setBusy(false);
    }
  }

  const frame = view?.frame;
  const blocked = busy || !!error;
  return <div className="review-observer">
    <a className="observer-skip" href="#observer-main">Skip to review</a>
    <header className="review-masthead"><div>
      <Brand />
      <nav aria-label="Workspaces"><a href="./">Synthetic workspace</a><ThemeToggle /></nav>
    </div></header>
    <main id="observer-main" className="review-content">
      <header className="observer-title">
        <p className="observer-mode"><span>Read-only observer</span> Local GRID sample</p>
        <h1>Draft &amp; map review</h1>
      </header>
      {error && <div role="alert" className="observer-error">
        <p>{error}</p>
        {view && <>
          <p>Showing the last confirmed cutoff.</p>
          <button disabled={busy} onClick={() => {
            setBusy(true); setError(""); setRefresh(value => value + 1);
          }}>Refresh session</button>
          <button disabled={busy} onClick={() => change()}>Start new observer session</button>
        </>}
      </div>}
      {!frame || !view ? <section className="observer-card observer-start">
        <h2>Two-map retrospective</h2>
        <p>Follow the draft, check each side’s economy in game and review the result at map completion.</p>
        <button className="observer-primary" disabled={busy} onClick={() => change()}>
          {busy ? "Opening retrospective…" : "Open local retrospective"}
        </button>
      </section> : <>
        <section className="observer-card observer-checkpoint" aria-labelledby="checkpoint-title" aria-busy={busy}>
          <div className="observer-current">
            <div><p className="observer-overline">Map {frame.map_number} · Checkpoint {view.cursor + 1} of {view.checkpoint_count}</p>
              <h2 id="checkpoint-title" aria-live="polite">{frame.checkpoint}</h2></div>
            <dl className="observer-clock"><dt>Source clock</dt>
              <dd>{frame.clock_seconds === null ? "Unknown" : `${frame.clock_seconds} s`}</dd></dl>
          </div>
          <progress className="observer-progress" aria-label="Replay checkpoint" value={view.cursor + 1} max={view.checkpoint_count} />
          <div className="observer-cursor">
            <div className="observer-cutoff-field">
              <label htmlFor="observer-cutoff-select">Replay cutoff</label>
              <select id="observer-cutoff-select" disabled={blocked} value={view.cursor} onChange={e => change(Number(e.target.value))}>
                {Array.from({ length: view.checkpoint_count }, (_, i) =>
                  <option key={i} value={i}>Map {1 + Math.floor(i / stages.length)} · {stages[i % stages.length]}</option>)}
              </select>
            </div>
            <button className="observer-primary" disabled={blocked || view.cursor + 1 === view.checkpoint_count}
              onClick={() => change(view.cursor + 1)}>Next checkpoint</button>
            <button disabled={blocked} onClick={() => change(0, true)}>Reset replay</button>
          </div>
          <p className="observer-cutoff" data-generation={view.generation}>
            Virtual file order · File line {frame.file_line} · Generation {view.generation} · {phaseLabels[frame.phase]}
          </p>
          <p className="observer-disclosure">Historical receipt and team visibility are unverified.</p>
        </section>
        {frame.winner !== null && <div className="observer-result" role="status">
          <span>Confirmed map winner</span><strong>{frame.winner}</strong>
        </div>}
        <section className="observer-draft" aria-labelledby="observed-draft-title">
          <h2 id="observed-draft-title">Observed draft</h2>
          <p>Initials stand in for historical portraits. Official pool unavailable because event rules, roster and exceptions are unverified.</p>
          <div className="observed-teams">
            {frame.teams.map((team, i) => <ObservedTeamRail team={team} actions={frame.draft} key={team.side ?? i} />)}
          </div>
        </section>
        <PreviousMap frame={frame} />
        <Evidence view={view} />
      </>}
      <LegalNotice />
    </main>
  </div>;
}
