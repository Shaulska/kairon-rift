import { useEffect, useRef, useState } from "react";
import type {
  CatalogView, ResearchComparison, ResearchDraftAction, ResearchPrefixRequest, ResearchRunsResponse,
} from "../../contracts/generated/http";
import { api, ApiError, kbApi } from "./api";
import { ChampionChip, ChampionPortrait } from "./Champion";
import { RoleChampionPicker, type ChampionOption } from "./RoleChampionPicker";
import { Button } from "./WorkspaceUi";

function pct(value: number | null) {
  return value == null ? "—" : (value * 100).toFixed(2) + "%";
}

function signed(n: number | null, scale = 1) {
  if (n == null) return "—";
  const value = Math.round(n * scale * 100) / 100;
  return value === 0 ? "=" : (value > 0 ? "+" : "−") + Math.abs(value);
}

function Results({ view }: { view: ResearchComparison }) {
  const unmatched = view.m02_status === "UNMATCHED_SOURCE";
  const unavailable = view.baseline_status === "UNAVAILABLE";
  return <section className="lab-results" aria-label="Comparison results">
    <div className="research-row" role="status">
      <strong>{view.status === "ACTIVE_TURN" ? `Turn ${view.turn} · ${view.acting_side} ${view.action_kind}` : view.status.replaceAll("_", " ")}</strong>
      <span>{view.legal_pool_size} legal</span>
      {view.acting_team_id && <code>{view.acting_team_id} · {view.phase}</code>}
      <span className="research-status">{view.synthetic ? "Synthetic" : "Historical"} · {view.source_mode}</span>
    </div>
    <p className="research-note">{view.basis.replaceAll("_", " ")} · {view.pool_basis} · {view.pool_basis_caveats.join(" · ")}</p>
    <p className="research-note">Patch {view.patch_id ?? "unknown"} · {view.eligible_maps ?? "Unknown"} eligible maps
      {" · "}{view.eligible_actions ?? "Unknown"} actions in pool · As of {view.as_of ?? "unknown"}
      {" · "}Latest receipt {view.latest_receipt ?? "unknown"}</p>
    {unmatched && <p role="status">M02 withheld · {view.limitations.find(note => note.includes("public-source bundle")) ??
      "A matched public-source bundle is required."} Global counts span patches. Leaguepedia · CC BY-SA 3.0.</p>}
    {unavailable && <p role="status">B0 unavailable. {view.status === "ACTIVE_TURN" ?
      "No matching global action counts at this cutoff." : "No eligible comparison for this draft state."}</p>}
    {view.candidates.length > 0 && <>
      <table className="lab-comparison" aria-label="Next action mass">
        <thead><tr><th>Rank · Champion</th>
          <th>M02<span>_L2_cond</span></th><th><span>M02_</span>B0<span>_pop (α=50)</span></th>
          <th>Δ<span> vs B0</span> (pp)</th><th><span>Rank </span>Shift</th>
        </tr></thead>
        <tbody>
          {view.candidates.map(c => <tr key={c.champion_id}>
            <th scope="row"><span className="lab-champion">{c.rank}
              <ChampionPortrait compact name={c.champion_name} imagePath={c.riot_catalog_image_url} fallbackLabel="No art" />
              {c.champion_name}</span></th>
            <td>{pct(c.m02_probability)}</td><td>{pct(c.b0_probability)}</td>
            <td>{signed(c.delta_vs_b0, 100)}</td><td>{signed(c.rank_shift)}</td>
          </tr>)}
          <tr><th scope="row">Other ({view.other_count} remaining)</th>
            <td>{pct(view.m02_other_mass)}</td><td>{pct(view.b0_other_mass)}</td><td /><td /></tr>
        </tbody>
        <tfoot><tr><th scope="row">Total</th>
          {[view.m02_probability_sum, view.b0_probability_sum].map((n, i) =>
            <td key={i}>{n == null ? "—" : (n * 100).toFixed(1) + "%"}</td>)}
          <td /><td /></tr></tfoot>
      </table>
      {!unavailable && !unmatched && <p className="research-note">Rows follow M02 rank. Positive shift means a higher rank than B0 (α=50).
        Differences use percentage points.</p>}
    </>}
    {view.status !== "ACTIVE_TURN" && <p>{view.status === "REGIME_WITHHELD" ? "The active patch reset blocks this model." :
      view.status === "PRIORITY_UNRESOLVED" ? "Confirm the acting side and draft priority before comparing." : "No eligible next action."}</p>}
    <details>
      <summary>Context SHA-256 &amp; limitations</summary>
      <code>{view.context_sha256}</code>
      <ul>{view.limitations.map(note => <li key={note}>{note}</li>)}</ul>
    </details>
  </section>;
}

export function ResearchShadowSandbox({ workspaceId, data, report }: {
  workspaceId?: string; data?: ResearchRunsResponse; report: (error: unknown) => void;
}) {
  const matchup = data?.public_matchup;
  const [workspace, setWorkspace] = useState(Boolean(workspaceId));
  const [catalog, setCatalog] = useState<CatalogView>();
  const [catalogFailed, setCatalogFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [patch, setPatch] = useState(matchup?.patch_id ?? "fixture-1");
  const [blue, setBlue] = useState(matchup?.blue_team_id ?? "team-aurora");
  const [red, setRed] = useState(matchup?.red_team_id ?? "team-ember");
  const [first, setFirst] = useState<ResearchDraftAction["side"] | "">(matchup ? "BLUE" : "");
  const [fearless, setFearless] = useState(true);
  const [prior, setPrior] = useState<string[]>([]);
  const [actions, setActions] = useState<ResearchDraftAction[]>([]);
  const [topK, setTopK] = useState(5);
  const [result, setResult] = useState<ResearchComparison>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const pending = useRef<AbortController | null>(null);
  const fictional = patch === "fixture-1" || patch === "fixture-2";
  useEffect(() => () => pending.current?.abort(), []);
  useEffect(() => {
    if (workspace || fictional) { setCatalogFailed(false); return; }
    const controller = new AbortController();
    setCatalog(undefined);
    setCatalogFailed(false);
    kbApi.catalog(controller.signal).then(value => {
      if (controller.signal.aborted) return;
      setCatalog(value);
      setCatalogFailed(!value?.champions.length);
    }).catch(e => {
      if (controller.signal.aborted) return;
      if (e instanceof ApiError && e.status === 401) report(e);
      else setCatalogFailed(true);
    });
    return () => controller.abort();
  }, [workspace, fictional, report, attempt]);

  function resetResult() {
    pending.current?.abort();
    setBusy(false);
    setResult(undefined);
    setError("");
  }

  const roster: ChampionOption[] = fictional
    ? Object.entries(data?.fixture_roster ?? {}).map(([id, name]) => ({ id, name }))
    : catalog?.champions ?? [];
  const used = [...prior, ...actions.map(a => a.champion_id)];
  const step = data?.draft_order[actions.length];
  const nextSide = step?.priority === "FIRST" ? first : first === "BLUE" ? "RED" : "BLUE";
  const canCompare = workspace ? Boolean(workspaceId) :
    Boolean(data && first && patch && blue && red && blue !== red && roster.length && !catalogFailed);

  async function compare() {
    if (!canCompare || busy) return;
    let body: Parameters<typeof api.compareDraft>[0];
    if (workspace && workspaceId) {
      body = { mode: "WORKSPACE", workspace_id: workspaceId, top_k: topK };
    } else {
      if (!first || !data || actions.length > data.draft_order.length) return;
      body = {
        mode: "PREFIX", patch_id: patch, ruleset: fearless ? "FEARLESS" : "STANDARD", top_k: topK,
        blue_team_id: blue, red_team_id: red, first_pick_side: first, prior_map_champions: prior,
        actions: actions as ResearchPrefixRequest["actions"],
      };
    }
    resetResult();
    const controller = new AbortController();
    pending.current = controller;
    setBusy(true);
    try {
      const view = await api.compareDraft(body, controller.signal);
      if (!controller.signal.aborted) setResult(view);
    } catch (e) {
      if (controller.signal.aborted) return;
      if (e instanceof ApiError && e.status === 401) report(e);
      else setError(e instanceof ApiError ? e.message : "Comparison unavailable.");
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  function chip(id: string, label: string) {
    const c = roster.find(item => item.id === id);
    return <ChampionChip key={id} imagePath={c?.image_url} name={c?.name ?? id} sublabel={label} />;
  }
  function picker(label: string, add: (id: string) => void) {
    return <div><strong>{label}</strong>
      <RoleChampionPicker label={label} options={roster} bans ids={used} heading="Available champions"
        priority={roster.map(c => c.id)} add={id => { resetResult(); add(id); }} />
    </div>;
  }

  return <div className="lab-body">
    <p>Ranks historical next-action frequency over the legal pool. Does not measure win probability or optimal coaching choice.</p>
    <div className="research-row">
      <label>Draft source
        <select value={workspace ? "series" : fictional ? "fixture" : "prefix"} onChange={e => {
          resetResult();
          const mode = e.target.value;
          setWorkspace(mode === "series");
          if (mode === "series") return;
          setPrior([]); setActions([]); setFirst("BLUE");
          const real = mode === "prefix" && matchup;
          setPatch(real ? real.patch_id : "fixture-1");
          setBlue(real ? real.blue_team_id : "team-aurora");
          setRed(real ? real.red_team_id : "team-ember");
        }}>
          {workspaceId && <option value="series">Active series snapshot</option>}
          {(matchup || !fictional) && <option value="prefix">{matchup ? "Leaguepedia · hypothetical prefix" : "Hypothetical prefix"}</option>}
          <option value="fixture">Synthetic tutorial · fixture-1</option>
        </select>
      </label>
      <label>Top K
        <select value={topK} onChange={e => { resetResult(); setTopK(Number(e.target.value)); }}>
          {Array.from({ length: 10 }, (_, i) => <option key={i}>{i + 1}</option>)}
        </select>
      </label>
      {!workspaceId && <span className="research-note">Open or refresh a series to compare its snapshot.</span>}
    </div>
    {!workspace && (!data ? <p>Draft order unavailable until research records load.</p> : <>
      {matchup && !fictional && blue === matchup.blue_team_id && red === matchup.red_team_id &&
        <strong>{matchup.blue_team_name} vs {matchup.red_team_name} · Hypothetical draft</strong>}
      <div className="lab-fields">
        <label>Patch or fixture
          <input value={patch} maxLength={32} disabled={Boolean(used.length)} list="lab-patches"
            onChange={e => { resetResult(); setPatch(e.target.value); }} />
          <datalist id="lab-patches"><option value="fixture-1" /><option value="fixture-2" /></datalist>
        </label>
        <label>First pick
          <select value={first} disabled={Boolean(actions.length)} onChange={e => {
            resetResult(); setFirst(e.target.value === "RED" ? "RED" : e.target.value === "BLUE" ? "BLUE" : "");
          }}>
            <option value="">Choose side</option><option>BLUE</option><option>RED</option>
          </select>
        </label>
        <label>Ruleset
          <select value={fearless ? "FEARLESS" : "STANDARD"} disabled={Boolean(prior.length)}
            onChange={e => { resetResult(); setFearless(e.target.value === "FEARLESS"); }}>
            <option>FEARLESS</option><option>STANDARD</option>
          </select>
        </label>
        <label>Blue team ID<input value={blue} onChange={e => { resetResult(); setBlue(e.target.value); }} /></label>
        <label>Red team ID<input value={red} onChange={e => { resetResult(); setRed(e.target.value); }} /></label>
      </div>
      <p className="research-note">{fictional ? "Fictional roster. Enter a numeric patch for the local champion catalog." :
        catalogFailed ? "Local champion catalog unavailable." : catalog ? `Catalog ${catalog.version} · ${catalog.status}. Historical availability unverified.` : "Loading catalog…"}
        {catalogFailed && !fictional && <Button variant="ghost" onClick={() => setAttempt(n => n + 1)}>Retry</Button>}</p>
      {blue === red && <p role="alert">Use different team IDs.</p>}
      <div className="lab-pickers">
        {fearless && picker("Fearless exclusions", id => setPrior([...prior, id]))}
        {first && step && nextSide && picker(`Turn ${actions.length + 1} · ${nextSide} ${step.kind}`,
          id => setActions([...actions, { side: nextSide, kind: step.kind, champion_id: id }]))}
      </div>
      {prior.length > 0 && <div className="research-row">
        {prior.map(id => chip(id, "Excluded"))}
        <Button variant="ghost" onClick={() => { resetResult(); setPrior(prior.slice(0, -1)); }}>Undo exclusion</Button>
      </div>}
      {actions.length > 0 && <div className="research-row">
        {actions.map((a, i) => chip(a.champion_id, `${i + 1} · ${a.side} ${a.kind}`))}
        <Button variant="ghost" onClick={() => { resetResult(); setActions(actions.slice(0, -1)); }}>Undo action</Button>
      </div>}
      {used.length > 0 && <div><Button variant="secondary" onClick={() => { resetResult(); setPrior([]); setActions([]); }}>
        Clear prefix
      </Button></div>}
    </>)}
    <div><Button disabled={!canCompare || busy} onClick={compare}>{busy ? "Comparing…" : matchup && !fictional && !workspace ? "Show descriptive B0" : "Compare M02 vs B0_pop"}</Button></div>
    {error && <p role="alert">{error}</p>}
    {result && <Results view={result} />}
  </div>;
}
