import { useEffect, useState } from "react";
import type { DelayedSeriesView } from "../../contracts/generated/http";
import { Brand, LegalNotice, ThemeToggle } from "./Design";
import "./observer.css";

const sourceStatus: Record<DelayedSeriesView["status"], string> = {
  disabled: "Start the local server with a GRID series ID to enable this view.",
  key_missing: "The local server needs a GRID Open Access key.",
  waiting: "Waiting for the first confirmed GRID snapshot.",
  ready: "Receiving confirmed snapshots.",
  stale: "Showing the last confirmed snapshot. Current state is unavailable.",
  unavailable: "GRID state is unavailable. No snapshot has been confirmed.",
};

const failureText: Record<NonNullable<DelayedSeriesView["failure"]>, string> = {
  ACCESS_DENIED: "GRID denied access. Check the key and series entitlement, then restart the server.",
  RATE_LIMITED: "GRID asked the server to slow down. The server will retry.",
  TRANSPORT_UNAVAILABLE: "The server could not reach GRID. It will retry.",
  STATE_UNAVAILABLE: "GRID has no readable state for this series yet.",
  INVALID_RESPONSE: "GRID returned a snapshot that could not be verified.",
};

export default function DelayedSeries() {
  const [view, setView] = useState<DelayedSeriesView | null>(null);
  const [disconnected, setDisconnected] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    let timer: number;

    async function refresh() {
      try {
        const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(8000)]);
        const response = await fetch("/v1/delayed-analysis/series", { cache: "no-store", signal });
        if (!response.ok) throw new Error("Observer request failed.");
        const next: DelayedSeriesView = await response.json();
        if (!controller.signal.aborted) {
          setView(next);
          setDisconnected(false);
        }
      } catch {
        if (!controller.signal.aborted) setDisconnected(true);
      } finally {
        if (!controller.signal.aborted) timer = window.setTimeout(refresh, 5000);
      }
    }

    void refresh();
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, []);

  const snapshot = view?.snapshot;
  const status = disconnected
    ? "The local observer is unavailable. Any displayed snapshot is the last one received."
    : view ? sourceStatus[view.status] : "Connecting to the local observer.";
  const phase = snapshot?.finished ? "Complete" : snapshot?.started ? "In progress" : "Waiting to start";
  const sourceMode = view?.mode === "LOOPFEED" ? "GRID Loopfeed test series" : "GRID Series State";

  return <div className="review-observer">
    <a className="observer-skip" href="#series-main">Skip to series</a>
    <header className="review-masthead"><div>
      <Brand />
      <nav aria-label="Workspaces"><a href="?workspace=retrospective">Local historical review</a><a href="?workspace=timed-replay">Try fictional timed replay</a><ThemeToggle /></nav>
    </div></header>
    <main id="series-main" className="review-content">
      <header className="observer-title">
        <p className="observer-mode"><span>Read-only observer</span> {sourceMode}</p>
        <h1>Delayed series analysis</h1>
      </header>
      <section className="observer-card observer-start" aria-label="Connection status">
        <p role="status">{status}</p>
        {!disconnected && view?.failure && <p>{failureText[view.failure]}</p>}
        {view?.declared_source_delay_seconds && <p>Provider delay · {view.declared_source_delay_seconds / 60} minutes</p>}
        {view?.last_successful_fetch_age_seconds != null && <p>
          Last successful fetch · {disconnected ? "Age unavailable" : `${view.last_successful_fetch_age_seconds} s ago`}
        </p>}
      </section>
      {snapshot && <section className="observer-card" aria-labelledby="series-phase">
        <h2 id="series-phase">{phase}</h2>
        <p>Games observed · {snapshot.games_observed}</p>
        {snapshot.teams.length ? <div className="observed-teams">
          {snapshot.teams.map(team => <article className="observed-team" key={team.team_id}>
            <h3>{team.name || "Team name unavailable"}</h3>
            <dl>
              <dt>Series score</dt><dd>{team.score ?? "Unknown"}</dd>
              <dt>Series kills</dt><dd>{team.kills ?? "Unknown"}</dd>
            </dl>
          </article>)}
        </div> : <p>Team state unavailable</p>}
      </section>}
      {view?.series_id && <details className="observer-card observer-evidence">
        <summary>Evidence and disclosure</summary>
        <dl>
          <div><dt>GRID series ID</dt><dd>{view.series_id}</dd></div>
          <div><dt>Snapshot revision</dt><dd>{view.revision}</dd></div>
          <div><dt>Local receipt time</dt><dd>{view.last_successful_fetch_at ?? "Unknown"}</dd></div>
          <div><dt>Coverage</dt><dd>Series snapshots, observer perspective</dd></div>
        </dl>
      </details>}
      <LegalNotice />
    </main>
  </div>;
}
