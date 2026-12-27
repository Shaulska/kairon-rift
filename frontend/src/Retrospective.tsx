import { useEffect, useRef, useState } from "react";
import type {
  RetrospectiveView,
} from "../../contracts/generated/http";
import { readStorage, writeStorage } from "./storage";
import ObservedFrame, { SourceClock } from "./ObservedFrame";
import TimedReplay from "./TimedReplay";
import { Brand, LegalNotice, ThemeToggle } from "./Design";
import "./observer.css";

const sessions = "/v1/retrospective/sessions";
const sessionKey = "rift-oracle.observer-session.v1";
const stages = ["Opening draft", "Completed draft", "In game", "Map review"];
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
  return <details className="observer-card kr-surface-z0 observer-evidence">
    <summary>Evidence and disclosure</summary>
    <dl>{entries.map(([term, value]) =>
      <div key={term}><dt>{term}</dt><dd>{value}</dd></div>)}</dl>
  </details>;
}

function StaticReview() {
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
  return <>
      <header className="observer-title">
        <p className="observer-mode"><span>Read-only observer</span> Local GRID sample</p>
        <h1>Draft &amp; map review</h1>
      </header>
      {error && <div role="alert" className="observer-error">
        <p>{error}</p><a href="?workspace=timed-replay">Try fictional timed replay</a>
        {view && <>
          <p>Showing the last confirmed cutoff.</p>
          <button disabled={busy} onClick={() => {
            setBusy(true); setError(""); setRefresh(value => value + 1);
          }}>Refresh session</button>
          <button disabled={busy} onClick={() => change()}>Start new observer session</button>
        </>}
      </div>}
      {!frame || !view ? <section className="observer-card kr-surface-z0 observer-start">
        <h2>Two-map retrospective</h2>
        <p>Follow the draft, check each side’s economy in game and review the result at map completion.</p>
        <button className="observer-primary" disabled={busy} onClick={() => change()}>
          {busy ? "Opening retrospective…" : "Open local retrospective"}
        </button>
      </section> : <>
        <section className="observer-card kr-surface-z0 observer-checkpoint" aria-labelledby="checkpoint-title" aria-busy={busy}>
          <div className="observer-current">
            <div><p className="observer-overline">Map {frame.map_number} · Checkpoint {view.cursor + 1} of {view.checkpoint_count}</p>
              <h2 id="checkpoint-title" aria-live="polite">{frame.checkpoint}</h2></div>
            <SourceClock label="Source clock" seconds={frame.clock_seconds} />
          </div>
          <div>
            <ol className="observer-stages" aria-label={`Map ${frame.map_number} stages`}>
              {stages.map((stage, index) => <li key={stage}
                aria-current={index === view.cursor % stages.length ? "step" : undefined}>{stage}</li>)}
            </ol>
            <progress className="observer-progress" aria-label="Replay checkpoint" value={view.cursor + 1} max={view.checkpoint_count} />
          </div>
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
        <ObservedFrame frame={frame} />
        <Evidence view={view} />
      </>}
  </>;
}

export default function Retrospective({ timed = false, local }: { timed?: boolean; local:boolean }) {
  return <div className="review-observer">
    <a className="observer-skip" href="#observer-main">Skip to review</a>
    <header className="review-masthead kr-liquid-z2"><div>
      <Brand />
      <nav aria-label="Workspaces">
        <a href="./" aria-label="Match Series">← Match Series</a>
        <a href="?view=research">Lab &amp; Verification</a>
        {local && <a href="?workspace=delayed-analysis">Delayed series</a>}
        {timed ? local && <a href="?workspace=retrospective">Checkpoint review</a> : <a href="?workspace=timed-replay">Timed replay</a>}
        <ThemeToggle />
      </nav>
    </div></header>
    <main id="observer-main" className="review-content">
      {timed ? <TimedReplay local={local} /> : <StaticReview />}
      <LegalNotice />
    </main>
  </div>;
}
