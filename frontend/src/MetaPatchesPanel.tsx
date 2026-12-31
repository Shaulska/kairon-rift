import { useCopilotDirective, useDisplayedSubject } from "./WorkspaceShellContext";
import { byWinRate } from "./RoleChampionPicker";
import { RoleMark } from "./RoleMark";
import { useEffect, useRef, useState } from "react";
import type { CopilotMetaContext, LeagueCohort, CatalogChampion, KbChampion, KbChampionsResponse, KbRelation, KbStructural, PatchRegimesResponse } from "../../contracts/generated/http";
import { fieldLabel } from "./ChampionKitCard";
import { ChampionPortrait } from "./Champion";
import { gameCount, stageCount } from "./sampleSize";
import { WinRate, WinRateNote } from "./WinRate";
import "./kb.css";
import { api, ApiError, kbApi } from "./api";
import { Button, toggleRowDetails } from "./WorkspaceUi";
import { Icon } from "./Icons";
import { PatchReference } from "./PatchReference";
import { SeriesPlanning } from "./SeriesPlanning";
import type { WorkspaceSnapshot } from "./types";

export function MetaPatchesPanel({ state, nameFor, championFor, onAuthError }: {
  onAuthError: (error: unknown) => void;
  state: WorkspaceSnapshot | null;
  nameFor: (id: string) => string;
  championFor: (id: string) => string;
}) {
  const [data, setData] = useState<PatchRegimesResponse | null>(null);
  const { data: catalog } = useKb(kbApi.catalog, onAuthError);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    api.patchRegimes(controller.signal)
      .then(result => { if (!controller.signal.aborted) setData(result); })
      .catch(error => {
        if (controller.signal.aborted) return;
        if (error instanceof ApiError && error.status === 401) onAuthError(error);
        else setFailed(true);
      });
    return () => controller.abort();
  }, [attempt, onAuthError]);

  const active = data?.active_regime;
  const latestPatch = data?.regimes[0];
  return <>
    <section className="panel kb-context-strip" aria-label="Patch regimes">
      <div className="kb-context">
        {state && <strong>
          {state.series.origin === "MANUAL" ? "Manual series" : "Current rehearsal"} · Map {state.series.game_no} ·{" "}
          {state.context.patch_id ? `Match ${state.context.patch_id}` : "Workspace patch unknown"}{" "}
          <span className="kb-tag">{state.ruleset.label}</span>
        </strong>}
        <h2>{active
          ? `Active era ${active.era_id} · From patch ${active.reset_patch} · Latest registered ${latestPatch?.reset_patch ?? "unknown"}`
          : "Patch regimes"}</h2>
        {failed ? <div role="alert">
          Patch history unavailable. Check the scouting horizon before using earlier maps.{" "}
          <Button onClick={() => { setFailed(false); setAttempt(n => n + 1); }}>Retry</Button>
        </div> : !data ? <p role="status">Loading patch history…</p>
          : !data.configured ? <p>Local patch registry unconfigured. No default floor is connected.</p>
          : !active && <p>No major reset recorded. All available patches remain in scope.</p>}
        {data?.model_regime_status.M02_L2_cond === "MODEL_NOT_ADMITTED_NEW_REGIME" &&
          <p className="body-muted">Earlier model withheld · MODEL_NOT_ADMITTED_NEW_REGIME</p>}
      </div>
      {(state || !!data?.regimes.length) && <details>
        <summary>{state ? "Rules & patch history" : "Patch history"}{data && ` (${data.regimes.length})`}</summary>
        {state && <div role="region" aria-label="Workspace rules">
          <p>Confirmed picks leave both teams’ pools for later maps. Bans apply only to the current map.</p>
          <p className="body-muted">{state.ruleset.ruleset_id} · {state.ruleset.provenance} · DISABLEMENTS_UNVERIFIED</p>
        </div>}
        {active && <p>Use <b>From patch</b> to include earlier games. Saved replays keep their original cutoff.</p>}
        {data && data.regimes.length > 0 && <>
          <p className="body-muted">M02 · {data.model_regime_status.M02_L2_cond}. Dates show when the registry first observed each patch.</p>
          <div className="kr-patch-history" role="region" aria-label="Registered patches" tabIndex={0}>
            <table>
              <thead><tr><th scope="col">Patch</th><th scope="col">Data Dragon</th>
                <th scope="col">Change</th><th scope="col">Seen (UTC)</th></tr></thead>
              <tbody>{data.regimes.map(item => <tr key={item.reset_patch}>
                <th scope="row">{item.reset_patch}</th>
                <td>{item.ddragon_build ?? "—"}</td>
                <td title={item.notes || undefined}>
                  {item.regime_class === "MINOR_BALANCE" ? "Balance" : item.regime_class}
                  {item.status !== "RECORDED" && <> · {item.status}</>}
                </td>
                <td><time dateTime={item.detected_at_utc} title={item.detected_at_utc}>{item.detected_at_utc.slice(0,10)}</time></td>
              </tr>)}</tbody>
            </table>
          </div>
        </>}
      </details>}
    </section>
    <KnowledgeBase onAuthError={onAuthError} catalog={catalog?.champions} />
    {state && <SeriesPlanning state={state} nameFor={nameFor} championFor={championFor} />}
    <CachedBuildChanges onAuthError={onAuthError} catalog={catalog?.champions} />
    <section className="panel evidence-stack" aria-label="Patch reference">
      <p className="body-muted">Separate reference · Applicability unknown</p>
      <h2>Check a second-cast timing</h2>
      <p>Compare the reviewed cooldown change with the setup window before relying on another cast.</p>
      <PatchReference />
      <p className="body-muted">27.01 is a future-regime example only. A registered season launch opens a new era unless an operator overrides it.</p>
    </section>
  </>;
}

type AuthError = (error: unknown) => void;

function useKb<T>(load: (signal: AbortSignal, filters: string, id: string) => Promise<T>,
                  onAuthError: AuthError, filters = "", id = "") {
  const [data, setData] = useState<T>();
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    load(controller.signal, filters, id)
      .then(value => { if (!controller.signal.aborted) setData(value); })
      .catch(error => {
        if (controller.signal.aborted) return;
        if (error instanceof ApiError && error.status === 401) onAuthError(error);
        else setFailed(true);
      });
    return () => controller.abort();
  }, [load, onAuthError, filters, id, attempt]);
  const pending = failed ? <div role="alert">Could not load local evidence.{" "}
    <Button variant="secondary" onClick={() => { setFailed(false); setAttempt(n => n + 1); }}>Retry</Button>
  </div> : <p role="status">Loading local evidence…</p>;
  return { data, pending };
}

type EvidenceProps = { onAuthError: AuthError; catalog?: CatalogChampion[] };

const loadBuildChanges = (signal: AbortSignal) => api.catalogPatchDiff({}, signal);

function CachedBuildChanges({ onAuthError, catalog }: EvidenceProps) {
  const { data, pending } = useKb(loadBuildChanges, onAuthError);
  return <section className="panel evidence-stack kb-build-diff" aria-labelledby="kb-build-title">
    <h2 id="kb-build-title">Cached Data Dragon build changes</h2>
    {!data ? pending : data.status === "ready" ?
      <details>
        <summary>Kit build {data.from_version} → {data.to_version} · {data.champions.length} {data.champions.length === 1 ? "champion" : "champions"} changed</summary>
        <p className="body-muted">Data Dragon static build diff · {data.locale} · Verify tournament realm applicability separately.</p>
        {data.champions.map(champion => (
          <div className="kb-line" key={champion.champion_id}>
            <ChampionPortrait compact name={champion.name} fallbackLabel="No local portrait"
              imagePath={catalog?.find(item => item.id === champion.champion_id)?.image_url} />
            <strong>{champion.name}</strong>
            <div>{champion.changes.map(change => (
              <div key={change.field}>{fieldLabel(change.field)} · {change.before} → <strong>{change.after}</strong>
                {change.category === "SPELL_COOLDOWN" && " s"}</div>
            ))}</div>
          </div>
        ))}
      </details> : data.cached_versions.length === 1
      ? <p>Only one cached build ({data.cached_versions[0]}) is stored locally. Comparison requires two cached editions.</p>
      : <p>Build comparison unavailable. Two cached editions are required.</p>}
  </section>;
}

function KnowledgeBase({ onAuthError, catalog }: EvidenceProps) {
  const { data, pending } = useKb(kbApi.status, onAuthError);
  const [league, setLeague] = useState("ALL_TIER1");
  const [role, setRole] = useState("ALL");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [search, setSearch] = useState("");
  const [expanded, setExpanded] = useState("");
  const [byRate, setByRate] = useState(false);
  const [page, setPage] = useState(0);
  const [size, setSize] = useState(25);
  const filtersRef = useRef<HTMLDivElement>(null);
  const [sample, setSample] = useState<KbChampionsResponse>();
  useDisplayedSubject({ sample: sample && {
    from: sample.horizon.effective_from_patch, to: sample.horizon.to_patch,
    matches: sample.total_matches, synthetic: sample.synthetic,
  }, view: "meta", filter: role, search, sort: byRate ? "WIN_RATE" : "PRESENCE",
    subject: { meta_context: {
      role: role as CopilotMetaContext["role"],
      league: league as LeagueCohort, search,
      from_patch: from || null, to_patch: to || null, sort_by: byRate ? "WIN_RATE" : "PRESENCE",
    } } });
  useCopilotDirective("meta", directive => {
    filtersRef.current?.scrollIntoView({ block: "start" });
    setPage(0);
    setRole(directive.role ?? "ALL");
    setLeague(directive.league ?? "ALL_TIER1");
    setSearch(directive.championSearch ?? "");
    const start = directive.fromPatch ?? directive.patch;
    setFrom(start === data?.active_reset_patch ? "" : start ?? "");
    setTo(directive.toPatch ?? directive.patch ?? "");
    setByRate(directive.sortBy === "WIN_RATE");
    setExpanded("");
  }, !!data);
  const filters = new URLSearchParams({ league, role });
  if (from) filters.set("from_patch", from);
  if (to) filters.set("to_patch", to);
  const patches = data?.available_patches ?? [];
  const start = from || data?.active_reset_patch;
  const number = (patch: string) => {
    const [major, minor] = patch.split(".").map(Number);
    return major * 100 + minor;
  };
  const invalid = start && to && number(start) > number(to);
  return <section className="panel evidence-stack kb" aria-label="Tier-1 Pro Knowledge Base">
    <h2>Tier-1 Pro Knowledge Base</h2>
    {!data ? pending : !data.configured ? <p>Local Tier-1 Knowledge Base not configured</p> : <>
      {data.synthetic && <strong className="kb-tag">Synthetic fixture · Fictional matches and profiles</strong>}
      <p>Compare picks and pairings for preparation or review. Descriptive records only. No live stage use.</p>
      <div className="kb-line">
        <strong className="kb-tag">Major leagues (academy excluded)</strong>
        <strong>{data.admitted_leagues.join(" · ")}</strong>
      </div>
      <div ref={filtersRef} className="kb-filters" onChange={e => {
        setPage(0);
        // Reordering the same rows keeps the coach's open pair comparison.
        if (e.target instanceof HTMLSelectElement && e.target.name === "sort") return;
        setExpanded("");
      }}>
        <label className="evidence-select">League cohort<select value={league} onChange={e => setLeague(e.target.value)}>
          {["ALL_TIER1", ...data.admitted_leagues].map(l => <option key={l} value={l}>{l === "ALL_TIER1" ? "All Tier 1" : l}</option>)}
        </select></label>
        <label className="evidence-select">From patch<select value={from} onChange={e => setFrom(e.target.value)}>
          <option value="">{data.active_reset_patch ? data.active_reset_patch + " · reset" : "Earliest"}</option>
          {patches.filter(p => p !== data.active_reset_patch).map(p => <option key={p}>{p}</option>)}
        </select></label>
        <label className="evidence-select">To patch<select value={to} onChange={e => setTo(e.target.value)}>
          <option value="">Latest</option>
          {patches.map(p => <option key={p}>{p}</option>)}
        </select></label>
        <label className="evidence-select">Sort by
          <select name="sort" value={byRate ? "WIN_RATE" : "PRESENCE"} onChange={e => setByRate(e.target.value === "WIN_RATE")}>
            <option value="PRESENCE">Presence</option>
            <option value="WIN_RATE">Smoothed win rate</option>
          </select>
        </label>
      </div>
      <div className="kb-lookup" onChange={() => { setPage(0); setExpanded(""); }}>
        <label className="evidence-select">Role<select value={role} onChange={e => setRole(e.target.value)}>
          {["ALL", "TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT"].map(r => <option key={r}>{r}</option>)}
        </select></label>
        <label className="kb-search">Find champion
          <input type="search" value={search} onChange={e => setSearch(e.target.value)} />
        </label>
      </div>
      {invalid ? <p role="alert">Choose an end patch on or after the start patch.</p> :
        <KbResults onSample={setSample} generation={data.sqlite_sha256} reset={data.active_reset_patch} catalog={catalog}
          key={filters.toString()} filters={filters.toString()} onAuthError={onAuthError}
          page={page} setPage={setPage} size={size} setSize={setSize}
          byRate={byRate} search={search} expanded={expanded} setExpanded={setExpanded} />}
    </>}
  </section>;
}

function percent(value: number) {
  return (100 * value).toFixed(1) + "%";
}

function RecordDetails({ row }: { row: KbRelation | KbChampion }) {
  return <>
    {row.sparse_support && <span className="kb-sparse">Low sample</span>}
    {row.lane_delta_15m_avg !== null && row.lane_delta_15m_n > 0 &&
      <span>Gold gap at 15 min · {row.lane_delta_15m_avg.toFixed(1)}g across {gameCount(row.lane_delta_15m_n)}</span>}
  </>;
}

function RecordLine({ row }: { row: KbRelation | KbChampion }) {
  return <div className="kb-line kb-record">
    <b>Wins / games · {row.wins} / {row.games}</b>
    {row.shrunk_win_rate !== null && row.wilson_95 ?
      <>
        <span className="kr-rate-pair">Smoothed win rate <WinRate value={row.shrunk_win_rate} pill /></span>
        <span>95% range · {row.wilson_95.map(percent).join("–")}</span>
      </>
      : <span>No measured rate</span>}
    <RecordDetails row={row} />
  </div>;
}

function Structure({ profile: p }: { profile: KbStructural }) {
  return <p className="kb-structure">
    <strong>{p.tags.join(" · ")}</strong> · {p.range_band} range · {p.waveclear_band} waveclear · {p.scaling_profile} scaling
    <br />AD/AP proxy {p.damage_ad_pct == null ? "Unknown" : p.damage_ad_pct + "/" + p.damage_ap_pct} · Engage {p.engage_score.toFixed(2)} · Peel {p.disengage_score.toFixed(2)} · Data Dragon {p.ddragon_build}
  </p>;
}

type ResultsProps = { filters: string; onAuthError: AuthError };

function Pairings({ id, filters, onAuthError, source, art }: ResultsProps & {
  id: string; source: KbChampionsResponse; art: ReadonlyMap<string, CatalogChampion>;
}) {
  const { data, pending } = useKb(kbApi.relations, onAuthError, filters + "&limit=6", id);
  if (!data) return pending;
  if (data.sqlite_sha256 !== source.sqlite_sha256 || data.horizon.active_reset_patch !== source.horizon.active_reset_patch)
    return <p role="alert">The store or patch regime changed. Reopen Meta to refresh.</p>;
  const selected = art.get(id);
  return <div className="kb-pairs">
    <p className="kb-pair-scope">
      <span>Wins for <ChampionPortrait name={selected?.name ?? id} imagePath={selected?.image_url}
        compact fallbackLabel="No local portrait" /></span>
      Up to six pairs per group, ordered by games played.
    </p>
    {(["synergies", "matchups"] as const).map(kind => <section className="kb-pair-column" key={kind}>
      <h3>{kind === "synergies" ? "Synergies" : "Matchups"}<span className="sr-only"> · {selected?.name ?? id}</span></h3>
      {!data[kind].length && <p>No observed pairs.</p>}
      {data[kind].map(r => {
        const champion = art.get(r.champion_id);
        const name = champion?.name ?? r.champion_id;
        return <div className="kb-pair" key={r.champion_id + r.role}>
          <div className="kb-pair-identity">
            <ChampionPortrait name={name} imagePath={champion?.image_url} compact fallbackLabel="No local portrait" />
            {r.role && <RoleMark lane={r.role} />}
            <span className="kb-pair-fallback" aria-hidden="true">{name}</span>
          </div>
          <div className="kb-pair-stats">
            <div className="kb-pair-summary">
              <span>Wins / games <b>{r.wins} / {r.games}</b></span>
              {r.shrunk_win_rate !== null ?
                <span className="kr-rate-pair">Smoothed <WinRate value={r.shrunk_win_rate} /></span> : <span>No measured rate</span>}
            </div>
            {r.wilson_95 && <span className="kb-pair-interval">95% range <span>{r.wilson_95.map(percent).join(" – ")}</span></span>}
            <RecordDetails row={r} />
          </div>
        </div>;
      })}
    </section>)}
  </div>;
}

const resultLimit = 250;

function KbResults({ onSample, page, setPage, size, setSize, filters, onAuthError, generation, reset, catalog, search, byRate, expanded, setExpanded }: ResultsProps & {
  page: number; setPage: (page: number) => void;
  size: number; setSize: (size: number) => void;
  byRate: boolean;
  onSample: (result?: KbChampionsResponse) => void;
  generation: string | null; reset: string | null; catalog?: CatalogChampion[];
  search: string; expanded: string; setExpanded: (id: string) => void;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  const { data, pending } = useKb(kbApi.champions, onAuthError, filters + "&limit=" + resultLimit);
  useEffect(() => {
    if (!data || data.sqlite_sha256 !== generation || data.horizon.active_reset_patch !== reset) return;
    onSample(data);
    return () => onSample();
  }, [data, generation, reset, onSample]);
  if (!data) return pending;
  const h = data.horizon;
  if (data.sqlite_sha256 !== generation || h.active_reset_patch !== reset)
    return <p role="alert">Evidence changed. Reopen Meta to refresh the patch list.</p>;
  const art = new Map<string, CatalogChampion>(catalog?.map(c => [c.id, c]));
  const quarantine = Object.entries(data.quarantine_summary);
  const query = search.trim().toLowerCase();
  const matches = (id: string) => (id + " " + (art.get(id)?.name ?? "")).toLowerCase().includes(query);
  const visible = data.champions.filter(row => matches(row.champion_id));
  const returned = new Set(data.champions.map(row => row.champion_id));
  const catalogOnly = query && catalog?.filter(c => !returned.has(c.id) && matches(c.id));
  if (byRate) visible.sort(byWinRate);
  else visible.sort((a, b) => (b.presence_rate ?? -1) - (a.presence_rate ?? -1));
  const count = visible.length;
  const step = size || count || 1;
  const start = Math.max(0, Math.min(page, Math.ceil(count / step) - 1)) * step;
  const end = Math.min(count, start + step);

  function changePage(next: number) {
    setPage(next);
    heading.current?.focus({ preventScroll: true });
    heading.current?.scrollIntoView({ block: "start" });
  }

  return <>
    <p role="status"><strong>Stage sample · {stageCount(data.total_matches)}</strong>
      <span> · {h.effective_from_patch ?? "Earliest"} – {h.to_patch ?? "Latest"}</span>
      {Object.entries(data.league_counts).map(([league, n]) => <span key={league}> · {league} {n}</span>)}
      {h.pre_reset_excluded_matches > 0 && <> · {h.pre_reset_excluded_matches} archival excluded</>}
    </p>
    {h.warnings.length > 0 && <div className="kb-warning">
      <strong><Icon name="info" size={16} /> Patch coverage</strong>
      {h.crosses_regime_reset_boundary && <p>Across reset {h.active_reset_patch} · {h.pre_reset_matches} pre-reset · {h.active_era_matches} active-era. Compare eras separately before relying on pooled rates.</p>}
      {h.warnings.includes("NEW_REGIME_INSUFFICIENT_PRO_SAMPLE") &&
        <p>No stage games match these filters since the reset.</p>}
      {h.pre_reset_matches > 0 && !h.crosses_regime_reset_boundary &&
        <p>Archival only · {h.pre_reset_matches} matches before reset {h.active_reset_patch}.</p>}
      <span className="kb-code">{h.warnings.join(" · ")}</span>
    </div>}
    <div className="kb-sources">
      <details>
        <summary>Source and calculation · Store quarantine · {quarantine.reduce((n, [, value]) => n + value, 0)} records</summary>
        {quarantine.map(([reason, n]) => <p key={reason}>{reason} · {n}</p>)}
        <p>{data.selected_cohort} · {data.cohort_exclusion_policy} · {data.excluded_scope}</p>
        <p>{data.evidence_basis} · <WinRateNote weight={data.champions[0]?.prior_weight_m} /></p>
        <p>We flag samples of fewer than five games.
          Blind counts use known draft prefixes only. Bans cover all roles. Presence counts observed picks and bans and can understate pressure when bans are missing. Missing lane gold is unknown.</p>
        <p>Structural scores are tag and stat heuristics. Portraits use the local cosmetic catalog.
          This independent snapshot has no saved replay cutoff.</p>
        <p className="kb-code">SQLite SHA-256 · {data.sqlite_sha256}</p>
      </details>
      <p className="kb-code">Match licenses · {data.license_tags.join(" · ") || "No matches in scope"}
        {data.license_tags.includes("CC_BY_SA_3_0") && " · Leaguepedia contributors (adapted)"}</p>
    </div>
    {!data.total_matches && <p><strong>Structural profiles only</strong> · Data Dragon proxies across roles. No role or win-rate inference.</p>}
    <div className="kb-pages">
      <h3 ref={heading} tabIndex={-1}>Champion records</h3>
      <span role="status">Showing {count ? start + 1 : 0}–{end} of {count} returned
        {data.champions.length >= resultLimit && ` · Limited to ${resultLimit} records before search`}</span>
      <div role="group" aria-label="Records per page">
        {[25, 50, 0].map(value => <button type="button" key={value} aria-pressed={size === value}
          onClick={() => { setSize(value); changePage(0); }}>{value || "All"}</button>)}
      </div>
      <button type="button" disabled={!start} onClick={() => changePage(start / step - 1)}>Previous</button>
      <button type="button" disabled={end >= count} onClick={() => changePage(start / step + 1)}>Next</button>
    </div>
    {catalogOnly && catalogOnly.length > 0 && <p>In the catalog without a returned stage record · {catalogOnly.map(c => c.name).join(", ")}</p>}
    {!count && <p>No records match these filters.</p>}
    {visible.slice(start, end).map(row => {
      const id = row.champion_id;
      const champion = art.get(id);
      const label = champion?.name ?? id;
      const knownOrder = row.blind_picks + row.response_picks;
      const open = expanded === id;
      return <article className="kb-entry" key={id} onClick={toggleRowDetails}>
        <div className="kb-line">
          <ChampionPortrait name={label} imagePath={champion?.image_url} compact fallbackLabel="No local portrait" />
          <h3>{label}</h3>
          {row.presence_rate !== null && <span>Picks {row.games} · Bans {row.bans} · {percent(row.presence_rate)} presence
            {knownOrder > 0 && ` · ${row.blind_picks} blind / ${knownOrder} known`}</span>}
          {row.games > 0 && <button className="button button-secondary" data-row-toggle aria-expanded={open} aria-controls={`pairs-${id}`}
            onClick={() => setExpanded(open ? "" : id)}>{open ? "Hide" : "Show"} pairs · {label}</button>}
        </div>
        <RecordLine row={row} />
        {(!data.total_matches || open) && <div data-row-details id={`pairs-${id}`}>
          {row.structural_profile && <Structure profile={row.structural_profile} />}
          {open && <Pairings id={id} art={art} source={data} filters={filters} onAuthError={onAuthError} />}
        </div>}
      </article>;
    })}
  </>;
}
