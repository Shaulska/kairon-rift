import { useEffect, useRef, useState } from "react";
import type { H06CaseReview, H06Packet, H06Submission } from "../../contracts/generated/http";
import { api, ApiError } from "./api";
import { Button } from "./WorkspaceUi";

type Report = (error: unknown) => void;
type Answers = Record<string, string>;
const options = ["Option A", "Option B"] as const;
const title = (key: string) => key.charAt(0).toUpperCase() + key.slice(1).replaceAll("_", " ");

function readCase(packet: H06Packet, values: Answers): H06CaseReview {
  function number(key: string) {
    if (!values[key]?.trim() || !Number.isSafeInteger(Number(values[key]))) {
      throw new Error(`${packet.case_id} · ${key.replaceAll("_", " ")} needs a whole number.`);
    }
    return Number(values[key]);
  }
  function score(label: string) {
    const fields = (keys: string[]) => Object.fromEntries(keys.map(k => [k, number(label + " " + k)]));
    return {
      dimensions: fields(Object.keys(packet.rubric.dimensions)),
      guardrails: fields(packet.rubric.guardrail_counters),
    };
  }
  const a = score("Option A"), b = score("Option B");
  const preferred = values.preferred;
  if (preferred !== "Option A" && preferred !== "Option B" && preferred !== "TIE") {
    throw new Error(packet.case_id + " · Choose a paired outcome.");
  }
  if (!values.rationale?.trim()) throw new Error(packet.case_id + " · Add a rationale.");
  return {
    case_id: packet.case_id, case_cutoff: packet.admissible_cutoff, packet_sha256: packet.packet_sha256,
    "Option A": a, "Option B": b, preferred_option: preferred,
    paired_outcome: preferred === "TIE" ? "EQUIVALENT" : "MATERIAL_IMPROVEMENT",
    rationale: values.rationale.trim(),
    effort_metrics: {
      search_steps: number("search_steps"), latency_ms: number("latency_ms"),
      episode_location_verified: values.verified === "yes",
    },
  };
}

function download(submission: H06Submission) {
  const file = new Blob([JSON.stringify(submission, null, 2)], { type: "application/json" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(file);
  link.download = "h06-blind-review.json";
  document.body.append(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

function Review({ packets, report }: { packets: H06Packet[]; report: Report }) {
  const [index, setIndex] = useState(0);
  const [role, setRole] = useState<H06Submission["reviewer_role"] | "">("");
  const [answers, setAnswers] = useState<Record<string, Answers>>({});
  const [message, setMessage] = useState("");
  const [receipt, setReceipt] = useState("");
  const [pending, setPending] = useState(false);
  const switcher = useRef<HTMLDivElement>(null);
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);
  const packet = packets[index];
  const { rubric, case_id: id } = packet;
  const values = answers[id] ?? {};

  function change(key: string, value: string) {
    setReceipt("");
    setMessage("");
    setAnswers(old => ({ ...old, [id]: { ...old[id], [key]: value } }));
  }
  function counter(key: string, label: string) {
    return <input aria-label={label} type="number" min="0" step="1" inputMode="numeric"
      value={values[key] ?? ""} onChange={e => change(key, e.target.value)} />;
  }

  async function validate() {
    if (pending) return;
    setMessage("");
    setReceipt("");
    if (!role) { setMessage("Choose your reviewer role."); return; }
    const controller = new AbortController();
    request.current = controller;
    setPending(true);
    try {
      const cases = packets.map(p => readCase(p, answers[p.case_id] ?? {}));
      const response = await api.validateBlindReview({
        reviewer_role: role, protocol_version: packet.protocol_version, cases,
      }, controller.signal);
      if (controller.signal.aborted) return;
      if (!response?.valid || response.evaluated_cases !== 4 || !response.normalized_submission) {
        throw new Error("Validation incomplete. No file downloaded.");
      }
      download(response.normalized_submission);
      setReceipt(response.submission_sha256);
    } catch (e) {
      if (controller.signal.aborted) return;
      if (e instanceof ApiError && e.status === 401) { report(e); return; }
      const text = e instanceof Error ? e.message : "Validation unavailable. Try again.";
      const field = /^cases\.(\d+)\./.exec(text);
      const affected = field ? Number(field[1]) : packets.findIndex(p => text.startsWith(p.case_id));
      if (packets[affected]) setIndex(affected);
      setMessage(field && packets[affected] ? text.replace(field[0], packets[affected].case_id + " · ") : text);
    } finally {
      if (!controller.signal.aborted) setPending(false);
    }
  }

  return <form className="lab-body lab-review" autoComplete="off" noValidate onSubmit={e => { e.preventDefault(); void validate(); }}>
    <fieldset disabled={pending}>
      <div className="research-row">
        <div ref={switcher} className="lab-cases" role="group" aria-label="Rehearsal cases">
          {packets.map((p, i) => <button key={p.case_id} type="button" aria-pressed={i === index}
            onClick={() => { setIndex(i); setMessage(""); }}>{p.case_id}</button>)}
        </div>
        <label>Reviewer role
          <select value={role} onChange={e => {
            setRole(e.target.value as typeof role); setReceipt(""); setMessage("");
          }}>
            <option value="">Choose role</option><option value="COACH">Coach</option>
            <option value="ANALYST">Analyst</option><option value="DOMAIN_REVIEWER">Domain reviewer</option>
          </select>
        </label>
      </div>
      <section className="lab-prompt" aria-live="polite">
        <h3>{packet.title}</h3>
        <code>Matched cutoff · {packet.admissible_cutoff}</code>
        <p>{packet.scenario_context}</p>
        <strong>{packet.decision_question}</strong>
      </section>
      <div className="lab-options">
        {[packet.option_a, packet.option_b].map((card, i) => <section key={i}>
          <h3>{options[i]}</h3>
          <strong>{card.choice}</strong><p>{card.evidence}</p><p className="research-note">{card.limitation}</p>
        </section>)}
      </div>
      <section>
        <h3>Decision quality</h3>
        <details><summary>Scoring guide · 0–2</summary>
          {Object.entries(rubric.scale).map(([n, meaning]) => <p key={n}>{n} · {meaning}</p>)}
          {Object.entries(rubric.dimensions).map(([key, meaning]) => <p key={key}><strong>{title(key)}</strong> · {meaning}</p>)}
        </details>
        <table aria-label="Blind scores">
          <thead><tr><th>Dimension</th><th>Option A</th><th>Option B</th></tr></thead>
          <tbody>
            {Object.keys(rubric.dimensions).map(key => <tr key={key}>
              <th scope="row">{title(key)}</th>
              {options.map(option => {
                const field = option + " " + key;
                return <td key={option}><select aria-label={option + " " + title(key)} value={values[field] ?? ""}
                  onChange={e => change(field, e.target.value)}>
                  <option value="">–</option><option>0</option><option>1</option><option>2</option>
                </select></td>;
              })}
            </tr>)}
          </tbody>
          <tbody>
            <tr><th>Guardrail count</th><th>Option A</th><th>Option B</th></tr>
            {rubric.guardrail_counters.map(key => <tr key={key}>
              <th scope="row">{title(key)}</th>
              {options.map(option => <td key={option}>{counter(option + " " + key, option + " " + title(key))}</td>)}
            </tr>)}
          </tbody>
        </table>
      </section>
      <div className="lab-fields">
        <label>Paired outcome
          <select value={values.preferred ?? ""} onChange={e => change("preferred", e.target.value)}>
            <option value="">Choose outcome</option><option value="TIE">Equivalent</option>
            {options.map(option => <option key={option} value={option}>{option} materially better</option>)}
          </select>
        </label>
        <label>Search steps{counter("search_steps", "Search steps")}</label>
        <label>Latency (ms){counter("latency_ms", "Latency (ms)")}</label>
      </div>
      <label className="lab-verified">
        <input type="checkbox" checked={values.verified === "yes"} onChange={e => change("verified", e.target.checked ? "yes" : "no")} />
        Episode location verified
      </label>
      <label>Rationale for {id}<textarea maxLength={2000} rows={3} value={values.rationale ?? ""}
        onChange={e => change("rationale", e.target.value)} /></label>
      <div className="research-row">
        {index < packets.length - 1 && <Button variant="secondary" onClick={() => {
          setIndex(index + 1);
          setMessage("");
          switcher.current?.querySelectorAll("button")[index + 1]?.focus({ preventScroll: true });
          switcher.current?.scrollIntoView({ block: "start" });
        }}>
          Next case
        </Button>}
        <Button type="submit">{pending ? "Validating…" : "Validate & Download Blind Review JSON"}</Button>
      </div>
    </fieldset>
    <p className="research-note">Complete all four cases. Scores stay in memory until you leave Research. Only a validated review downloads.</p>
    {message && <p role="alert">{message}</p>}
    {receipt && <p role="status">Four cases validated · <code>{receipt}</code></p>}
  </form>;
}

export function ResearchH06Bench({ report }: { report: Report }) {
  const [packets, setPackets] = useState<H06Packet[]>();
  const [attempt, setAttempt] = useState(0);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    setFailed(false);
    api.h06Packets(controller.signal).then(data => {
      if (controller.signal.aborted) return;
      if (data?.packets?.length === 4) setPackets(data.packets);
      else setFailed(true);
    }).catch(error => {
      if (controller.signal.aborted) return;
      if (error instanceof ApiError && error.status === 401) report(error);
      else setFailed(true);
    });
    return () => controller.abort();
  }, [attempt, report]);
  if (failed) return <p role="alert">Rehearsal packets unavailable. <Button onClick={() => setAttempt(n => n + 1)}>Retry</Button></p>;
  return packets ? <Review packets={packets} report={report} /> : <p role="status">Loading rehearsal packets…</p>;
}
