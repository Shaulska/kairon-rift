import { useEffect, useState } from "react";
import type { PatchLookup } from "../../contracts/generated/http";
import { api } from "./api";

export function PatchReference() {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<PatchLookup | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!attempt) return;
    const controller = new AbortController();
    setResult(null);
    setError("");
    api.publicPatchEvidence(controller.signal)
      .then(data => { if (!controller.signal.aborted) setResult(data); })
      .catch(() => { if (!controller.signal.aborted) setError("Could not load patch evidence."); });
    return () => controller.abort();
  }, [attempt]);

  const fact = result?.evidence;
  const example = result?.fictional_plan_case;
  return <details className="dw-details" onToggle={event => {
    if (event.currentTarget.open) setAttempt(current => current || 1);
  }}>
    <summary>Patch 26.23 · Syndra E</summary>
    {error && <><p role="alert">{error}</p>
      <button type="button" className="dw-control" onClick={() => setAttempt(current => current + 1)}>Retry patch evidence</button></>}
    {attempt > 0 && !error && !result && <p role="status">Loading local patch evidence…</p>}
    {result?.status === "PENDING" && <p>Patch evidence pending · {result.reason?.replaceAll("_", " ").toLowerCase()}</p>}
    {fact && <>
      <p><strong>Rank-one base cooldown · {fact.before.cooldown_seconds_by_rank[0]} s → {fact.after.cooldown_seconds_by_rank[0]} s</strong></p>
      <p>Summoner’s Rift · Builds {fact.before.build} → {fact.after.build}. Tournament and stage applicability unknown.</p>
      {example && <><p><strong>Fictional timing check</strong> · {example.premise}</p>
        <p>Second cast at {example.elapsed_seconds} s · {example.second_cast_ready_before ? "Ready" : "Unavailable"} before,
          {" "}{example.second_cast_ready_after ? "ready" : "unavailable"} after. {example.unaffected_alternative}</p></>}
      <p>Evidence available {fact.available_at} · Riot revision {fact.notes.revision}.</p>
      <p><a href={fact.notes.url} target="_blank" rel="noreferrer">Riot patch notes</a>
        {" · "}<a href={fact.before.url} target="_blank" rel="noreferrer">Previous build</a>
        {" · "}<a href={fact.after.url} target="_blank" rel="noreferrer">Updated build</a></p>
    </>}
  </details>;
}
