import { useEffect, useState } from "react";
import type { ResearchGate, ResearchRun, ResearchRunsResponse } from "../../contracts/generated/http";
import { api, ApiError } from "./api";
import { Button } from "./WorkspaceUi";
import "./research-lab.css";

const families = [
  ["M01", "Map strength"], ["M02", "Draft range"],
  ["M04", "Composition"], ["M08", "Live win probability"],
] as const;

const gateMarks = { PASS_OFFLINE: "✓", FAIL_OFFLINE: "×", OPEN: "○", NOT_REPORTED: "–" };

function countGates(gates: ResearchGate[]) {
  const counts = { PASS_OFFLINE: 0, FAIL_OFFLINE: 0, OPEN: 0, NOT_REPORTED: 0 };
  for (const gate of gates) counts[gate.status]++;
  return counts;
}

function ModelSummary({ runs }: { runs: ResearchRun[] }) {
  return <section aria-label="Model admission" className="research-models-strip">
    {families.map(([id, label]) => {
      // The archive includes versions, variants and joint runs such as M01-v2 / M04.
      const records = runs.filter(run =>
        run.model_id.split("/").some(part => part.trim().split(/[-_]/)[0] === id),
      );
      const counts = countGates(records.flatMap(run => run.gate_results));
      return <section key={id} className="kr-surface-z0">
        <h3><span>{id}</span> {label}</h3>
        <p>{records.length ? `${records.length} ${records.length === 1 ? "run" : "runs"}` : "Unverified"} · Not admitted</p>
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
      <h3>{run.model_id}</h3>
      <span className="research-pill">{run.protocol_id}</span>
      <code>{run.run_id}</code>
    </header>
    <div className="research-row">
      <span className="research-pill" data-result={run.lifecycle_status}>{run.lifecycle_status}</span>
      <span className="research-pill" data-result={run.serving_admission}>{run.serving_admission}</span>
    </div>
    {run.rejection_reason && <strong>{run.rejection_reason}</strong>}
    <ul className="research-gates" aria-label="Offline gate results">
      {gates.map(gate => <li key={gate.gate_id} data-result={gate.status}
        title={`${gate.gate_id} ${gate.name}: ${gate.status}`}>
        {gate.gate_id}<span aria-hidden="true">{gateMarks[gate.status]}</span>
        <span className="sr-only"> {gate.name} · {gate.status.replaceAll("_", " ")}</span>
      </li>)}
    </ul>
    <details>
      <summary>G0–G8 gate results ({passed}/{gates.length} passed)</summary>
      <table aria-label={`Gate results for ${run.run_id}`}>
        <thead><tr><th>Gate</th><th>Check</th><th>Result</th></tr></thead>
        <tbody>{gates.map(gate => (
          <tr key={gate.gate_id}>
            <th scope="row">{gate.gate_id}</th><td>{gate.name}</td>
            <td><span className="research-pill" data-result={gate.status}>{gate.status.replaceAll("_", " ")}</span></td>
          </tr>
        ))}</tbody>
      </table>
    </details>
    <p>{run.split_description}</p>
    <dl className="research-facts">
      <dt>Dataset</dt><dd>{run.dataset_scope}</dd>
      <dt>Features</dt><dd>{run.feature_summary}</dd>
      <dt>Baseline</dt><dd>{run.baseline_comparison}</dd>
      <dt>Calibration</dt><dd>{run.calibration_summary}</dd>
      <dt>Coverage</dt><dd>{run.coverage_summary}</dd>
    </dl>
    {run.limitations.map(text => <p key={text} className="body-muted">{text}</p>)}
    <small>Source · {run.source_audit_doc}</small>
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
        <h2>Model admission</h2>
        <strong className="research-row">
          <span className="research-pill" data-result="MODEL_NOT_ADMITTED">MODEL_NOT_ADMITTED</span>
          <span className="research-divider"> · </span>
          <span className="research-pill" data-result="M08_MODEL_NOT_ADMITTED">M08_MODEL_NOT_ADMITTED</span>
        </strong>
      </div>
      <p>Use the plan and disclosed evidence. Draft ranges remain in shadow review. Map strength and live win probabilities are unavailable.</p>
    </section>
    {failed ? <div className="panel" role="alert">
      Research records unavailable. <Button onClick={() => setAttempt(value => value + 1)}>Retry</Button>
    </div> : !data ? <p role="status">Loading research records…</p> : <>
      <ModelSummary runs={data.runs} />
      <p className="research-note">Offline gate totals include joint runs in each listed family. Passing a check does not authorize serving.</p>
      <Registry data={data} />
      <div className="research-row research-filter">
        <h2>Offline archive</h2>
        <div role="group" aria-label="Filter runs by model" className="research-row">
          {["", ...models].map(id => <button key={id} type="button" aria-pressed={model === id}
            onClick={() => selectModel(id)}>{id || "All models"}</button>)}
        </div>
        <label className="evidence-select">Model <select className="brief-control" value={model} onChange={e => selectModel(e.target.value)}>
          <option value="">All models</option>
          {models.map(id => <option key={id}>{id}</option>)}
        </select></label>
      </div>
      {!runs.length && <p>No runs available.</p>}
      <div className="research-grid">{runs.map(run => <RunCard run={run} key={run.run_id} />)}</div>
    </>}
  </div>;
}
