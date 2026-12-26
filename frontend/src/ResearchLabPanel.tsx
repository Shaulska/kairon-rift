import { useEffect, useState } from "react";
import type { ResearchRun, ResearchRunsResponse } from "../../contracts/generated/http";
import { api, ApiError } from "./api";
import { Button } from "./WorkspaceUi";
import "./research-lab.css";

function RunCard({ run }: { run: ResearchRun }) {
  return <article className="panel evidence-stack">
    <p className="section-kicker">{run.protocol_id} · {run.run_id}</p>
    <h3>{run.model_id}</h3>
    <p className="research-status">{run.lifecycle_status} · {run.serving_admission}</p>
    <strong>{run.rejection_reason}</strong>
    <p>{run.split_description}</p>
    <dl className="research-facts">
      <dt>Dataset</dt><dd>{run.dataset_scope}</dd>
      <dt>Features</dt><dd>{run.feature_summary}</dd>
      <dt>Baseline</dt><dd>{run.baseline_comparison}</dd>
      <dt>Calibration</dt><dd>{run.calibration_summary}</dd>
      <dt>Coverage</dt><dd>{run.coverage_summary}</dd>
    </dl>
    {run.limitations.map(text => <p key={text} className="body-muted">{text}</p>)}
    <details>
      <summary>G0–G8 gate results</summary>
      <table aria-label={`Gate results for ${run.run_id}`}>
        <thead><tr><th>Gate</th><th>Check</th><th>Result</th></tr></thead>
        <tbody>{run.gate_results.map(gate => (
          <tr key={gate.gate_id}>
            <th scope="row">{gate.gate_id}</th><td>{gate.name}</td><td>{gate.status.replaceAll("_", " ")}</td>
          </tr>
        ))}</tbody>
      </table>
    </details>
    <small>Source · {run.source_audit_doc}</small>
  </article>;
}

function Registry({ data }: { data: ResearchRunsResponse }) {
  if (data.registry_status === "UNCONFIGURED") {
    return <p className="body-muted">Local registry · UNCONFIGURED · No promotion history connected.</p>;
  }
  return <section className="panel evidence-stack" aria-label="Local registry">
    <h2>Local registry</h2>
    <p>Registry snapshot only. Promotion records do not change serving in this workspace.</p>
    {!data.registry_models.length && <p>No registered models.</p>}
    {data.registry_models.map(model => (
      <details key={model.model_id + ":" + model.version}>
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
      <details key={item.decision_id}>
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
  const [model, setModel] = useState("");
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

  const runs = data?.runs.filter(run => !model || run.model_id === model) ?? [];
  return <div className="research-lab">
    <section className="panel evidence-stack research-boundary">
      <p className="section-kicker">Workspace serving · Descriptive only</p>
      <h2>Use the plan and disclosed evidence</h2>
      <p>Draft ranges remain in shadow review. Map strength and live win probabilities are unavailable.</p>
      <strong>MODEL_NOT_ADMITTED · M08_MODEL_NOT_ADMITTED</strong>
    </section>
    {failed ? <div className="panel" role="alert">
      Research records unavailable. <Button onClick={() => setAttempt(value => value + 1)}>Retry</Button>
    </div> : !data ? <p role="status">Loading research records…</p> : <>
      <Registry data={data} />
      <div className="panel-heading">
        <h2>Offline archive</h2>
        <label className="evidence-select">Model <select className="brief-control" value={model} onChange={event => setModel(event.target.value)}>
          <option value="">All models</option>
          {[...new Set(data.runs.map(run => run.model_id))].map(id => <option key={id}>{id}</option>)}
        </select></label>
      </div>
      {!runs.length && <p>No runs available.</p>}
      <div className="research-grid">{runs.map(run => <RunCard run={run} key={run.run_id} />)}</div>
    </>}
  </div>;
}
