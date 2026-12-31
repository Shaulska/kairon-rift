import { Icon } from "./Icons";
import { useEffect, useState, type ReactNode } from "react";
import type { AuthStatusResponse, ResearchRun, ResearchRunsResponse } from "../../contracts/generated/http";
import { api, ApiError, kbApi } from "./api";
import { Button } from "./WorkspaceUi";
import { KaironIcon } from "./components/icons";
import { ResearchShadowSandbox } from "./ResearchShadowSandbox";
import { ResearchH06Bench } from "./ResearchH06Bench";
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

const gateMarks = {
  PASS_OFFLINE: <Icon name="check" size={14} />,
  FAIL_OFFLINE: <Icon name="close" size={14} />,
  OPEN: <Icon name="clock" size={14} />,
  NOT_REPORTED: "—",
};

function inFamily(run: ResearchRun, family: string) {
  return !family || run.model_id === family ||
    run.model_id.split("/").some(part => part.trim().split(/[-_]/)[0] === family);
}

function runKey(run: ResearchRun) {
  return JSON.stringify([run.protocol_id, run.model_id, run.run_id]);
}

const gateGlosses = [
  ["G0", "Explain offline use", "Check evidence permissions"],
  ["G1", "Count only eligible choices", "Define the target and data"],
  ["G2", "Separate samples by 24 hours", "Exclude future knowledge"],
  ["G3", "Test rankings on later drafts", "Compare against a baseline"],
  ["G4", "Compare predicted and observed frequencies", "Check probability reliability"],
  ["G5", "Match scores across implementations", "Check sample size and coverage"],
  ["G6", "Check performance across groups", "Test sensitivity to assumptions"],
  ["G7", "Keep decisions with the coach", "Check readiness to run"],
  ["G8", "Require coach trials and owner approval", "Review which conclusions the evidence supports"],
];

function GateMatrix({ runs }: { runs: ResearchRun[] }) {
  return <section className="lab-matrix kr-surface-z0" aria-label="G0–G8 gate matrix">
    <div className="research-row">
      <h3>G0–G8 gate matrix</h3>
      <span className="research-note">{gateMarks.PASS_OFFLINE} Pass · {gateMarks.FAIL_OFFLINE} Fail · {gateMarks.OPEN} Open · <span aria-hidden="true">{gateMarks.NOT_REPORTED}</span> Unreported</span>
    </div>
    <p className="research-note">WF-092 and WF-102 use the shadow checklist. Other rows use the general research protocol.
      Project policy locks G1–G6 remain separate. Each row stands alone.</p>
    <details>
      <summary>What each gate checks</summary>
      <table aria-label="Gate meanings">
        <thead><tr><th>Gate</th><th>Shadow checklist</th><th>General protocol</th></tr></thead>
        <tbody>{gateGlosses.map(([id, shadow, general]) => (
          <tr key={id}><th scope="row">{id}</th><td>{shadow}</td><td>{general}</td></tr>
        ))}</tbody>
      </table>
    </details>
    {runs.map(run => <div className="lab-gate-row" key={runKey(run)}>
      <div><strong>{run.model_id}</strong> · {run.run_id}
        <small>{run.protocol_id} · {run.checklist === "SHADOW" ? "Shadow checklist" : "General protocol"}</small>
      </div>
      <ul className="research-gates" aria-label={run.run_id}>
        {run.gate_results.map(g => <li key={g.gate_id} data-result={g.status} title={g.name}>
          {g.gate_id}<span aria-hidden="true">{gateMarks[g.status]}</span>
          <span className="sr-only"> {g.name} · {g.status === "NOT_REPORTED" ? "Unreported" : g.status.replaceAll("_", " ")}</span>
        </li>)}
      </ul>
    </div>)}
  </section>;
}

function RunCard({ run }: { run: ResearchRun }) {
  const gates = run.gate_results;
  const passed = gates.filter(g => g.status === "PASS_OFFLINE").length;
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
    <p>{run.protocol_id} · {run.checklist === "SHADOW" ? "SHADOW" : "GENERAL"} checklist · {run.coverage_summary}</p>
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
        <dt>Comparison</dt><dd>{run.baseline_comparison}</dd>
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

type Report = (error: unknown) => void;

function useRead<T>(read: (signal: AbortSignal) => Promise<T>, report: Report) {
  const [attempt, setAttempt] = useState(0);
  const [data, setData] = useState<T>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    setFailed(false);
    read(controller.signal)
      .then(value => {
        if (!controller.signal.aborted) {
          if (value) setData(value);
          else setFailed(true);
        }
      })
      .catch(error => {
        if (controller.signal.aborted) return;
        if (error instanceof ApiError && error.status === 401) report(error);
        else setFailed(true);
      });
    return () => controller.abort();
  }, [read, report, attempt]);
  return { data, failed, retry: () => setAttempt(value => value + 1) };
}

function Pending({ name, source }: { name: string; source: { failed: boolean; retry: () => void } }) {
  return source.failed ? <div className="research-row" role="alert">{name} unavailable.
    <Button variant="secondary" onClick={source.retry}>Retry</Button>
  </div> : <p role="status">Loading {name.toLowerCase()}…</p>;
}

function Digest({ value }: { value: string }) {
  const [feedback, setFeedback] = useState("");
  async function copy() {
    try {
      await navigator.clipboard.writeText(value);
      setFeedback("Copied");
    } catch {
      setFeedback("Copy manually · " + value);
    }
  }
  return <div className="research-row">
    <code>SHA-256 · {value.replace(/^sha256:/, "")}</code>
    <Button variant="ghost" icon="copy" onClick={copy}>Copy digest</Button>
    <small role="status">{feedback}</small>
  </div>;
}

function ReferenceStatus({ report, archive }: { report: Report; archive?: ResearchRunsResponse }) {
  const registry = archive?.registry_status;
  const kb = useRead(kbApi.status, report);
  const patches = useRead(api.patchRegimes, report);
  const ops = useRead(api.opsHealth, report);
  const cohort = kb.data;
  const bothOff = registry === "UNCONFIGURED" && ops.data?.mode === "UNCONFIGURED";
  const editions = cohort?.available_patches ?? [];
  const coverage = editions.length > 1
    ? `${editions.length} recorded patches (${editions[0]}–${editions.at(-1)})`
    : editions.length ? "1 recorded patch (" + editions[0] + ")" : "Patch coverage unknown";
  const stale = ops.data?.feeds?.some(feed => feed.status === "STALE");
  const sample = cohort?.synthetic ? "synthetic" : "historical";
  const recorded = cohort?.latest_match_utc ?? archive?.latest_match_utc;
  const built = cohort?.built_at_utc ?? archive?.built_at_utc;
  const received = archive?.latest_receipt_utc;
  const snapshot = ["Offline snapshot", recorded && "Latest recorded match " + recorded.slice(0, 10),
    built && "Built " + built.slice(0, 10), received && "Scouting receipt " + received.slice(0, 10),
    !recorded && !built && !received && "Freshness unknown"].filter(Boolean).join(" · ");
  const matches = cohort?.total_matches === 1 ? "match" : "matches";
  return <section className="lab-strip kr-surface-z0" aria-label="Data and operational status">
    <div className="research-row">
      <h2>Data &amp; feeds</h2>
      <p>{!cohort ? kb.failed ? "Match data unavailable" : "Checking match data…"
        : !cohort.configured ? "No match data connected"
        : `${cohort.total_matches.toLocaleString("en-US")} ${sample} ${matches} · ${coverage} · ${snapshot}`}
        {stale && " · Stale feed"}
        {ops.failed && " · Feed health unavailable"}
        {" · "}No live scrim feed</p>
    </div>
    <details>
      <summary>Source &amp; operational details</summary>
      <div className="lab-sources">
        <section>
          <h3>Knowledge base</h3>
          {!cohort ? <Pending name="Knowledge base" source={kb} /> : !cohort.configured ?
            <p>No edition connected. Coverage unknown.</p> : <>
            <div className="research-row">
              <strong>{cohort.total_matches.toLocaleString("en-US")} matches</strong>
              <span className="research-status">{cohort.synthetic ? "Synthetic" : "Historical"}</span>
            </div>
            <p>{Object.entries(cohort.league_counts).map(([league, n]) => league + " " + n).join(" · ") || "League counts unknown"}</p>
            <p>{snapshot}</p>
            {cohort.sqlite_sha256 ? <Digest key={cohort.sqlite_sha256} value={cohort.sqlite_sha256} /> : <small>Digest unavailable</small>}
          </>}
        </section>
        <section>
          <h3>Patch regime</h3>
          <p>KB patches · {cohort?.configured && cohort.available_patches.join(", ") || "Unknown"}</p>
          <p>KB reset · {cohort?.active_reset_patch ?? (cohort?.configured ? "None registered" : "Unknown")}</p>
          {!patches.data ? <Pending name="Patch regime" source={patches} /> : <>
            <p>Default floor · {patches.data.default_from_patch ?? (patches.data.configured ? "None registered" : "Unconfigured")}</p>
            <small>{patches.data.default_floor_policy?.replaceAll("_", " ") ?? "Policy unknown"}</small>
          </>}
        </section>
        <section>
          <h3>Operations &amp; feeds</h3>
          {!ops.data ? <Pending name="Operations" source={ops} /> : <>
            <p>{bothOff ? "Health & registry" : "Health"} · <code>{ops.data.mode}</code>
              {ops.data.status !== ops.data.mode && " · " + ops.data.status}</p>
            {ops.data.feeds?.map(feed => <p key={feed.source_name + feed.feed_kind}>{feed.source_name} · {feed.status} · {
              feed.freshness_age_seconds == null ? "Age unknown" : feed.freshness_age_seconds + "s old"}</p>)}
          </>}
          {!bothOff && <p>Registry · <code>{registry ?? "Unknown"}</code></p>}
          <code>{ops.data?.scrim_admission_status ?? "SCRIM_FEED_NOT_PROVISIONED"}</code>
        </section>
      </div>
    </details>
  </section>;
}

const tools = [
  ["Timed Replay", "timed-replay", "Open fictional playback and inspect decisions at the cursor.", "replay-clip"],
  ["Source-backed review", "retrospective", "Review a past map against its source.", "replay-rofl"],
  ["Delayed series", "delayed-analysis", "Check state age and perspective.", "as-known-then"],
] as const;

function Observers({ local, checks }: { local: boolean; checks?: ResearchRunsResponse["local_preflight"] }) {
  const yes = (ready: boolean) => ready ? "Yes" : "No";
  return <section className="lab-observers">
    <h2>Observer &amp; Replay Tools</h2>
    {local && checks && <section className="kr-surface-z0 research-row" aria-label="Local GRID & Observer Preflight">
      <h3>Local GRID &amp; Observer Preflight</h3>
      <p>Archive admitted · {yes(checks.grid_archive_admitted)} · Scouting · {checks.scouting_mode}
        {" · "}Schema v2 · {yes(checks.scouting_schema_v2)} · Frozen M02 matched · {yes(checks.frozen_m02_matched)}
        {" · "}Open Access key present · {yes(checks.grid_open_access_key_present)}</p>
      <small>Use an admitted archive for review and timed playback. For Delayed series, check Loopfeed first.</small>
    </section>}
    <div className="lab-links">
      {tools.map(([name, route, description, icon]) => {
        const content = <><KaironIcon name={icon} size={24} /><div><strong>{name}</strong><p>{description}</p></div></>;
        return local || route === "timed-replay"
          ? <a key={route} className="kr-surface-z0" href={"?workspace=" + route} aria-label={name}>{content}</a>
          : <div key={route} className="kr-surface-z0">{content}</div>;
      })}
    </div>
    {!local && <p className="research-note">Public demo serves synthetic playback and Leaguepedia CC BY-SA 3.0 history. Raw GRID replay requires authorized local judge mode.</p>}
  </section>;
}

function Workbench({ id, title, boundary, children }: {
  id: string; title: string; boundary: ReactNode; children: ReactNode;
}) {
  const [started, setStarted] = useState(false);
  return <details id={id} className="lab-workbench kr-surface-z0"
    onToggle={e => { if (e.currentTarget.open) setStarted(true); }}
    onKeyDown={e => {
      if (e.key !== "Escape" || e.defaultPrevented) return;
      e.currentTarget.open = false;
      e.currentTarget.querySelector("summary")?.focus();
    }}>
    <summary>{title}<span>{boundary}</span></summary>
    {started && children}
  </details>;
}

const familyLabels = ["M01", "M02", "M04", "M06 / M07", "M08"];

function Archive({ data }: { data: ResearchRunsResponse }) {
  const [params, setParams] = useState(() => new URLSearchParams(location.search));
  const family = familyLabels.find(id => id === params.get("researchFamily")) ?? "";
  const models = [...new Set(data.runs.map(run => run.model_id))];
  const model = models.find(id => id === params.get("researchModel")) ?? "";
  const runs = data.runs.filter(run => inFamily(run, family) && (!model || model === run.model_id));
  function select(key: string, value: string) {
    const url = new URL(location.href);
    if (value) url.searchParams.set(key, value);
    else url.searchParams.delete(key);
    setParams(url.searchParams);
    try { history.replaceState(history.state, "", url); } catch { /* Filters remain usable without history. */ }
  }
  return <>
    <section aria-label="Immutable offline GRID evaluations" className="evidence-stack">
    <h2>Immutable Offline GRID Stage 1 / 1A / 1B Evaluation Archive (Non-Reconstructive Aggregates)</h2>
    <p>M02 · G4 FAIL on bans · G8 OPEN. Recorded evaluations are separate from registry promotions.</p>
    <div className="research-row research-filter">
      <h2>Offline test runs</h2>
      <span className="research-note" role="status">Showing {runs.length} of {data.runs.length} runs</span>
      <label className="research-select-wrap">Family
        <select className="brief-control" value={family} onChange={e => select("researchFamily", e.target.value)}>
          <option value="">All families</option>
          {familyLabels.map(id => <option key={id}>{id}</option>)}
        </select>
      </label>
      <label className="research-select-wrap">Model
        <select className="brief-control" value={model} onChange={e => select("researchModel", e.target.value)}>
          <option value="">All models</option>
          {models.map(id => <option key={id}>{id}</option>)}
        </select>
      </label>
    </div>
    <p className="research-note">Families include joint studies. Model matches the exact identifier.</p>
    {family && <p>{families.find(([id]) => id === family)?.[2] ?? "When is the objective window still feasible?"}</p>}
    {runs.length ? <GateMatrix runs={runs} /> : <p>No matching runs. Clear a filter to see more.</p>}
    <div className="research-grid">{runs.map(run => <RunCard run={run} key={runKey(run)} />)}</div>
    </section>
    <Registry data={data} />
  </>;
}

export function ResearchLabPanel({ onAuthError, workspaceId, localArchives, auth }: {
  onAuthError: Report; workspaceId?: string; localArchives?: boolean; auth?: AuthStatusResponse;
}) {
  if (!auth?.authenticated || !auth.allowed_operations.includes("workspace.read")) return <p>Staff read access required.</p>;
  return <Research report={onAuthError} workspaceId={workspaceId} local={Boolean(localArchives)} />;
}

function Research({ report, workspaceId, local }: { report: Report; workspaceId?: string; local: boolean }) {
  const archive = useRead(api.researchRuns, report);
  const [initiallyFiltered] = useState(() => {
    const query = new URLSearchParams(location.search);
    return query.has("researchFamily") || query.has("researchModel");
  });
  return <div className="research-lab">
    <section id="research-overview" className="research-boundary" tabIndex={-1}>
      <h2>Use draft evidence and your confirmed plan</h2>
      <p>Live win forecasts remain unavailable. Ban estimates missed the reliability target and coach trials have yet to run.</p>
      <details>
        <summary>Model admission and audit codes</summary>
        <strong className="research-row">
          <span className="research-pill" data-result="MODEL_NOT_ADMITTED">MODEL_NOT_ADMITTED</span>
          <span className="research-divider"> · </span>
          <span className="research-pill" data-result="M08_MODEL_NOT_ADMITTED">M08_MODEL_NOT_ADMITTED</span>
        </strong>
        <p>Offline draft test · M02_L2_cond vs M02_B0_pop · G4 failed on bans · G8 open</p>
      </details>
    </section>
    <ReferenceStatus report={report} archive={archive.data} />
    <Observers local={local} checks={archive.data?.local_preflight} />
    <Workbench id="shadow-draft" title="Shadow Draft Sandbox"
      boundary="Compare the next pick or ban in similar drafts with overall champion popularity. Frequencies do not measure coaching quality.">
      <ResearchShadowSandbox key={(workspaceId ?? "prefix") + (archive.data?.public_matchup?.patch_id ?? "")} workspaceId={workspaceId} data={archive.data} report={report} />
    </Workbench>
    <Workbench id="h06" title="Blind Plan Comparison Bench · H06 Rehearsal"
      boundary={<>Compare Option A and Option B at the same cutoff without knowing who proposed each plan.
        <small>AI_SIMULATED_H06_DRY_RUN · human_coach_validation = NOT_RUN</small></>}>
      <p className="research-note">This rehearsal cannot close G8 or approve a model for matches.</p>
      <ResearchH06Bench report={report} />
    </Workbench>
    {!archive.data && <Pending source={archive} name="Research records" />}
    <details id="offline-runs" open={initiallyFiltered}>
      <summary>Technical ML validation &amp; G0–G8 gate audit
        {archive.data && ` (${archive.data.runs.length} offline runs · for engineers & judges)`}</summary>
      {archive.data && <div className="lab-archive"><Archive data={archive.data} /></div>}
    </details>
  </div>;
}
