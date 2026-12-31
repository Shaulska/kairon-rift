import { useEffect, useState } from "react";
import type { ControlTimedReplay, StartTimedReplay, TimedReplayView } from "../../contracts/generated/http";
import { Icon } from "./Icons";
import { replayApi } from "./api";
import ObservedFrame, { SourceClock } from "./ObservedFrame";

const statusText = { PAUSED: "Paused", PLAYING: "Playing", EOF: "End of file", ERROR: "Playback stopped" };

export default function TimedReplay({local}: {local:boolean}) {
  const [source, setSource] = useState<StartTimedReplay["source"]>("SYNTHETIC");
  const [view, setView] = useState<TimedReplayView | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!view || view.status !== "PLAYING" || busy || error) return;
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      try {
        const next = await replayApi.read(view.session_id, controller.signal);
        if (!controller.signal.aborted) setView(next);
      } catch (e) {
        if (!controller.signal.aborted) setError(e instanceof Error ? e.message : "Replay refresh failed.");
      }
    }, 200);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [view, busy, error]);

  async function change(command?: ControlTimedReplay["command"]) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      const next = command && view
        ? await replayApi.control(view.session_id, command)
        : await replayApi.start(source);
      setView(next);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to open the replay.");
    } finally {
      setBusy(false);
    }
  }

  const terminal = view?.status === "EOF" || view?.status === "ERROR";
  const frame = view?.frame;
  return <>
    <header className="observer-title">
      <p className="observer-mode"><span>REPLAY</span> {view?.source ?? "Local archive"}</p>
      <h1>Timed Replay</h1>
    </header>
    <section className="observer-card kr-surface-z0 observer-checkpoint" aria-label="Archive playback">
      <div className="observer-cursor">
        <div className="observer-cutoff-field">
          <label htmlFor="archive-source">Replay source</label>
          <select id="archive-source" value={source} disabled={busy}
            onChange={e => setSource(e.target.value as StartTimedReplay["source"])}>
            <option value="SYNTHETIC">Fictional archive · offline</option>
            {local && <option value="HISTORICAL">Historical GRID · local archive</option>}
          </select>
        </div>
        <button className={view ? undefined : "observer-primary"} disabled={busy} onClick={() => change()}>{view ? "New replay" : "Open replay"}</button>
      </div>
      {error && <p role="alert">{error} {view && "Showing the last confirmed cursor."}</p>}
      {view && <>
        <div className="observer-current">
          <div><p className="observer-overline" data-replay-cursor={view.cursor}>File cursor {view.cursor}</p>
            <h2 className="observer-status" data-status={view.status} aria-live="polite">{view.objective_review && view.status === "EOF" ? "End of episode" : statusText[view.status]}</h2></div>
          <div className="observer-cursor observer-transport">
            <button className="observer-primary" disabled={busy || terminal}
              onClick={() => change(view.status === "PLAYING" ? "pause" : "play")}>
              <Icon name={view.status === "PLAYING" ? "pause" : "play"} size={16} />
              {view.status === "PLAYING" ? "Pause" : "Play"}
            </button>
            <label htmlFor="archive-speed">Speed</label>
            <select id="archive-speed" value={view.speed} disabled={busy || terminal}
              onChange={e => change(e.target.value === "2" ? "speed_2" : "speed_1")}>
              <option value={1}>1×</option><option value={2}>2×</option>
            </select>
          </div>
          <SourceClock label="Source game clock" seconds={frame?.clock_seconds ?? null} />
        </div>
        {view.error && <p role="alert">Stopped after file line {view.cursor} ({view.error}). Start a new replay to retry.</p>}
        <details className="observer-cutoff">
          <summary>{view.perspective === "FICTIONAL_OBSERVER" ? "Fictional observer" : "Retrospective observer"} · Replay file order</summary>
          {view.perspective} · {view.availability}
        </details>
        {view.objective_review && <div className="observer-cursor" aria-label="Objective review cutoffs">
          <button disabled={busy} onClick={() => change("earlier_cutoff")}>Earlier cutoff</button>
          <button disabled={busy} onClick={() => change("later_cutoff")}>Later cutoff</button>
        </div>}
        {view.source === "HISTORICAL" && <p className="observer-disclosure">
          {view.objective_review ? "Two observer cutoffs. " : "Eight admitted observer cutoffs. "}
          Historical receipt and team visibility are unverified.</p>}
        {frame?.dragon_observation && <p role="status" className="observer-objective" data-observation={frame.dragon_observation}>
          {frame.dragon_observation === "CONFIRMED"
            ? "Cloud9 dragon capture confirmed at this cutoff."
            : "Cloud9 dragon capture unconfirmed at this cutoff."}
        </p>}
        {!!view.replay_warnings?.length && <p role="status">{view.replay_warnings.join(" · ")}</p>}
        <p>{view.replay_warnings?.includes("DOWNSTREAM_STATE_INVALIDATED")
          ? "Replay evidence unavailable until the next full snapshot."
          : frame ? `Map ${frame.map_number} · ${frame.checkpoint} · Evidence at file line ${frame.file_line}`
          : view.objective_review ? "Choose a cutoff or play the archive prefix." : "Waiting for the first observed draft."}</p>
      </>}
    </section>
    {frame && <ObservedFrame frame={frame} fictional={view?.source === "SYNTHETIC"} />}
    {view && <details className="observer-card kr-surface-z0 observer-evidence">
      <summary>Archive evidence</summary>
      <dl><div><dt>Source revision</dt><dd>{view.source_revision}</dd></div>
        <div><dt>Archive SHA-256</dt><dd>{view.source_file_sha256}</dd></div></dl>
    </details>}
  </>;
}
