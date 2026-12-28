import { useEffect, useState } from "react";
import type { ResearchGate, ResearchRun, ResearchRunsResponse } from "../../contracts/generated/http";
import { api, ApiError } from "./api";
import { Button } from "./WorkspaceUi";
import "./research-lab.css";

const families = [
  ["M01", "Map Outcome Forecast", "Which side looks stronger before the map starts?"],
  ["M02", "Next Pick & Ban Ranker", "Which pick or ban is most likely next, based on pro drafts?"],
  ["M04", "Team Composition Scorer", "How well do the five picks work together?"],
  ["M08", "Live Win Probability", "How would each side’s chances change during the map?"],
] as const;

function coachRunTitle(modelId: string) {
  switch (modelId) {
    case "M01 / M04 / M02": return "Joint Map, Comp & Draft Study";
    case "M01-v2 / M04": return "Map & Composition Study";
    case "M06 / M07": return "Objective & Timing Study";
    default: return families.find(([id]) => id === modelId.split(/[-_]/)[0])?.[1] ?? "Offline study";
  }
}

// Keep the original finding in the audit. New findings fall back to the supplied text.
const reasons = new Map([
  ["WF-092 F3 · G4 calibration and G6 subgroup stability open.",
    "Reliability across groups is still unverified."],
  ["G4 failed on bans. G8 awaits H06 and owner sign-off.",
    "Ban predictions missed the reliability target and still need coach review."],
  ["No dynamic win model has passed G0–G8.", "No proposed live forecast has passed all nine checks."],
  ["Needs an unopened holdout.", "The forecast still needs a test on matches the researchers have never seen."],
  ["Prospective ranking passed. Calibration and subgroup evidence still required.",
    "The rankings passed, but prediction reliability across groups is still unknown."],
  ["Failed prospective confirmation.", "On new maps, the forecast did not beat a simple side-based prediction."],
  ["Development evidence only.", "The team has tested this approach only during development."],
  ["Exposed frame.", "Researchers had already seen these matches, so the test needs fresh data."],
  ["Insufficient coverage.", "Too few maps had a known outcome for this objective."],
  ["Paired interval includes zero.", "The test did not establish an improvement over a simpler forecast."],
]);

const gateMarks = { PASS_OFFLINE: "✓", FAIL_OFFLINE: "×", OPEN: "○", NOT_REPORTED: "–" };

function countGates(gates: ResearchGate[]) {
  const counts = { PASS_OFFLINE: 0, FAIL_OFFLINE: 0, OPEN: 0, NOT_REPORTED: 0 };
  for (const gate of gates) counts[gate.status]++;
  return counts;
}

function ModelSummary({ runs }: { runs: ResearchRun[] }) {
  return <section aria-label="Model admission" className="research-models-strip">
    {families.map(([id, label, question]) => {
      // The archive includes versions, variants and joint runs such as M01-v2 / M04.
      const records = runs.filter(run =>
        run.model_id.split("/").some(part => part.trim().split(/[-_]/)[0] === id),
      );
      const counts = countGates(records.flatMap(run => run.gate_results));
      return <section key={id} className="kr-surface-z0">
        <h3><code>{id}</code> {label}</h3>
        <p>{question}</p>
        <div className="research-row">
          <span className="research-status">Offline testing · Not live</span>
          <small>{records.length ? `${records.length} ${records.length === 1 ? "run" : "runs"}` : "Unverified"}</small>
        </div>
        {!!records.length && <div className="research-counts">
          <span data-result="PASS_OFFLINE">{counts.PASS_OFFLINE} pass</span>
          <span data-result="FAIL_OFFLINE">{counts.FAIL_OFFLINE} fail</span>
          <span data-result="OPEN">{counts.OPEN} open</span>
          <span>{counts.NOT_REPORTED} unreported</span>
        </div>}
      </section>;
    })}
  </section>;
}

function RunCard({ run }: { run: ResearchRun }) {
  const gates = run.gate_results;
  const passed = countGates(gates).PASS_OFFLINE;
  return <article className="kr-surface-z0 evidence-stack">
    <header className="research-row">
      <h3>{coachRunTitle(run.model_id)}</h3>
      <code>{run.model_id} · {run.run_id}</code>
    </header>
    <div className="research-row">
      <span className="research-status">Not approved for matches</span>
      <span className="research-pill" data-result={run.serving_admission}>{run.serving_admission}</span>
      <span className="research-pill">{passed}/{gates.length} checks passed</span>
    </div>
    {run.rejection_reason && <p>{reasons.get(run.rejection_reason) ?? run.rejection_reason}</p>}
    <details>
      <summary>Technical audit &amp; G0–G8 gates ({passed}/{gates.length} passed)</summary>
      <ul className="research-gates" aria-label="Offline gate results">
        {gates.map(gate => <li key={gate.gate_id} data-result={gate.status}
          title={`${gate.gate_id} ${gate.name}: ${gate.status}`}>
          {gate.gate_id}<span aria-hidden="true">{gateMarks[gate.status]}</span>
          <span className="sr-only"> {gate.name} · {gate.status.replaceAll("_", " ")}</span>
        </li>)}
      </ul>
      <table aria-label={`Gate results for ${run.run_id}`}>
        <thead><tr><th>Gate</th><th>Check</th><th>Result</th></tr></thead>
        <tbody>{gates.map(gate => (
          <tr key={gate.gate_id}>
            <th scope="row">{gate.gate_id}</th><td>{gate.name}</td>
            <td><span className="research-pill" data-result={gate.status}>{gate.status.replaceAll("_", " ")}</span></td>
          </tr>
        ))}</tbody>
      </table>
      <p>{run.split_description}</p>
      <dl className="research-facts">
        <dt>Protocol</dt><dd>{run.protocol_id} · {run.lifecycle_status}</dd>
        {run.rejection_reason && <><dt>Finding</dt><dd>{run.rejection_reason}</dd></>}
        <dt>Dataset</dt><dd>{run.dataset_scope}</dd>
        <dt>Features</dt><dd>{run.feature_summary}</dd>
        <dt>Baseline</dt><dd>{run.baseline_comparison}</dd>
        <dt>Calibration</dt><dd>{run.calibration_summary}</dd>
        <dt>Coverage</dt><dd>{run.coverage_summary}</dd>
      </dl>
      {run.limitations.length > 0 && <>
        <h4>Limitations</h4>
        <ul>{run.limitations.map(text => <li key={text}>{text}</li>)}</ul>
      </>}
      <small>Source · {run.source_audit_doc}</small>
    </details>
  </article>;
}

function Registry({ data }: { data: ResearchRunsResponse }) {
  if (data.registry_status === "UNCONFIGURED") {
    return <section className="research-row research-registry kr-surface-z0" aria-label="Local registry">
      <h2>Local registry</h2>
      <span className="research-pill">{data.registry_status}</span>
      <p>No promotion history connected.</p>
    </section>;
  }
  return <section className="research-registry evidence-stack" aria-label="Local registry">
    <h2>Local registry</h2>
    <p>Registry snapshot only. Promotion records do not change serving in this workspace.</p>
    {!data.registry_models.length && <p>No registered models.</p>}
    {data.registry_models.map(model => (
      <details className="kr-surface-z0" key={model.model_id + ":" + model.version}>
        <summary>{model.model_id} · {model.version} · {model.status}</summary>
        <p>{model.target_domain} · {model.patch_domain} · cutoff {model.as_of_cutoff_utc}</p>
        <p>Dataset {model.dataset_version} · Features {model.feature_version}</p>
        <small>{model.weights_sha256}</small>
        {model.gate_results?.map(g => <p key={g.gate_id}>{g.gate_id} {g.name} · {g.passed ? "Pass" : "Fail"} · {g.detail}</p>)}
      </details>
    ))}
    <h3>Promotion history</h3>
    {!data.promotion_decisions.length && <p>No decisions available.</p>}
    {data.promotion_decisions.map(item => (
      <details className="kr-surface-z0" key={item.decision_id}>
        <summary>{item.model_id} · {item.candidate_version} · {item.decision}</summary>
        <p>{item.decided_at_utc} · {item.resulting_status} · {item.serving_admission}</p>
        <p>{item.reason}</p>
        {item.gate_results?.map(g => <p key={g.gate_id}>{g.gate_id} {g.name} · {g.passed ? "Pass" : "Fail"} · {g.detail}</p>)}
        <p>Failed gates · {item.failed_gates?.join(", ") || "None recorded"}</p>
        <small>{item.decision_id} · {item.fallback_mode}</small>
      </details>
    ))}
  </section>;
}

export function ResearchLabPanel({ onAuthError }: { onAuthError: (error: unknown) => void }) {
  const [attempt, setAttempt] = useState(0);
  const [data, setData] = useState<ResearchRunsResponse | null>(null);
  const [failed, setFailed] = useState(false);
  const [filter, setFilter] = useState(() => new URLSearchParams(location.search).get("researchModel") ?? "");

  function selectModel(value: string) {
    setFilter(value);
    const url = new URL(location.href);
    if (value) url.searchParams.set("researchModel", value);
    else url.searchParams.delete("researchModel");
    try {
      history.replaceState(history.state, "", url);
    } catch {
      // Keep the local filter usable when the browser restricts history.
    }
  }

  useEffect(() => {
    const controller = new AbortController();
    setFailed(false);
    api.researchRuns(controller.signal)
      .then(value => { if (!controller.signal.aborted) setData(value); })
      .catch(error => {
        if (controller.signal.aborted) return;
        if (error instanceof ApiError && error.status === 401) onAuthError(error);
        else setFailed(true);
      });
    return () => controller.abort();
  }, [attempt, onAuthError]);

  const models = [...new Set(data?.runs.map(run => run.model_id))];
  const model = models.includes(filter) ? filter : "";
  const runs = data?.runs.filter(run => !model || run.model_id === model) ?? [];
  return <div className="research-lab">
    <section className="research-boundary">
      <div className="research-row">
        <h2>No predictions in live matches</h2>
        <strong className="research-row">
          <span className="research-pill" data-result="MODEL_NOT_ADMITTED">MODEL_NOT_ADMITTED</span>
          <span className="research-divider"> · </span>
          <span className="research-pill" data-result="M08_MODEL_NOT_ADMITTED">M08_MODEL_NOT_ADMITTED</span>
        </strong>
      </div>
      <p>No model has passed all nine offline checks (G0–G8). Use draft evidence and your confirmed plan. Live win odds are unavailable.</p>
    </section>
    {failed ? <div className="panel" role="alert">
      Research records unavailable. <Button onClick={() => setAttempt(value => value + 1)}>Retry</Button>
    </div> : !data ? <p role="status">Loading research records…</p> : <>
      <ModelSummary runs={data.runs} />
      <p className="research-note">Counts include joint studies in each family. Match use requires all nine checks, coach testing and owner approval.</p>
      <div className="research-row research-filter">
        <h2>Offline test runs</h2>
        <span className="research-note" role="status">Showing {runs.length} of {data.runs.length} runs</span>
        <label className="evidence-select research-select-wrap">Model
          <select className="brief-control" value={model} onChange={e => selectModel(e.target.value)}>
            <option value="">All models</option>
            {models.map(id => <option key={id} value={id}>{coachRunTitle(id)} ({id})</option>)}
          </select>
        </label>
      </div>
      {!runs.length && <p>No runs available.</p>}
      <div className="research-grid">{runs.map(run => <RunCard run={run} key={run.run_id} />)}</div>
      <Registry data={data} />
    </>}
  </div>;
}
