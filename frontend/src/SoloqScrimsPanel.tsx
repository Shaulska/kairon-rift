import { useEffect, useRef, useState, type FormEvent } from "react";
import type {
  AuthStatusResponse, CatalogChampion, DraftForgeEvaluateResponse, KbHorizon, PracticeSummary,
  ScrimImportRequest, ScrimPick,
} from "../../contracts/generated/http";
import { ApiError, kbApi, scrimsApi, soloqApi } from "./api";
import { ChampionPortrait } from "./Champion";
import "./soloq-scrims.css";

type Props = { auth: AuthStatusResponse; onAuthError: (error: unknown) => void };
const identity = (auth: AuthStatusResponse) => JSON.stringify([auth.auth_mode, auth.principal]);
const authFailure = (e: unknown) => e instanceof ApiError && (e.status === 401 || e.code === "FORBIDDEN_TEAM");
const message = (e: unknown) => e instanceof Error ? e.message : "Could not verify this request.";
const pct = (n: number) => (n * 100).toFixed(1) + "%";

function filters(values: Record<string, string | null>) {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(values)) if (value) params.set(key, value);
  return params.toString();
}

// Keep the read keyed to the exact filter and principal, even before effect cleanup.
function useEvidence<T>(props: Props, query: string, read: (signal: AbortSignal) => Promise<T>) {
  const [revision, setRevision] = useState(0);
  const [result, setResult] = useState<{ key: string; data?: T; error?: string }>();
  const key = JSON.stringify([identity(props.auth), query, revision]);
  const retry = () => setRevision(n => n + 1);
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    read(signal).then(data => {
      if (!signal.aborted) setResult({ key, data });
    }).catch(e => {
      if (signal.aborted) return;
      setResult({ key, error: message(e) });
      if (authFailure(e)) props.onAuthError(e);
    });
    return () => controller.abort();
  }, [key]);
  const current = result?.key === key ? result : undefined;
  const status = current?.error ? <div role="alert">{current.error} <button className="button button-secondary"
    onClick={retry}>Retry</button></div> : !current ? <span role="status">Checking evidence…</span> : null;
  return { data: current?.data, status, retry };
}

function Rate({ row }: { row: PracticeSummary }) {
  return <div className="signal-rate">
    <strong>{row.wins} {row.wins === 1 ? "win" : "wins"} / {row.games} {row.games === 1 ? "game" : "games"}</strong> · Shrunk {pct(row.shrunk_win_rate)} (m = {row.prior_weight_m})
    <div>Wilson 95% CI {row.wilson_95.map(pct).join(" – ")} {row.sparse_support && <b>· SPARSE_SUPPORT</b>}</div>
  </div>;
}

function Window({ horizon }: { horizon: KbHorizon }) {
  return <div>Patch {horizon.effective_from_patch ?? "All"} – {horizon.to_patch ?? "latest"}
    {" · "}{horizon.pre_reset_matches} archival · {horizon.active_era_matches} active
    {horizon.warnings.map(w => <strong key={w}> · {w}</strong>)}</div>;
}

function Soloq(props: Props) {
  const [league, setLeague] = useState("ALL_TIER1");
  const [role, setRole] = useState("ALL");
  const [from, setFrom] = useState("");
  const [team, setTeam] = useState("");
  const [aliases, setAliases] = useState(false);
  const [catalog, setCatalog] = useState<CatalogChampion[]>([]);
  const query = filters({ league, role, from_patch: from, team_id: team.trim(), include_unverified_aliases: String(aliases) });
  const { data, status } = useEvidence(props, query, signal => soloqApi.signals(query, signal));
  useEffect(() => {
    const controller = new AbortController();
    kbApi.catalog(controller.signal).then(res => {
      if (!controller.signal.aborted) setCatalog(res.champions);
    }).catch(e => { if (!controller.signal.aborted && authFailure(e)) props.onAuthError(e); });
    return () => controller.abort();
  }, []);
  function champion(id: string) {
    const art = catalog.find(c => c.id === id);
    return <div className="signal-row"><ChampionPortrait compact imagePath={art?.image_url}
      name={art?.name ?? id} fallbackLabel="No local portrait" /><strong>{art?.name ?? id}</strong></div>;
  }
  return <>
    <section className="panel">
      <h2>Pro SoloQ early signal</h2>
      <div className="signal-fields">
        <label>League<select value={league} onChange={e => setLeague(e.target.value)}>
          {["ALL_TIER1","LCK","LPL","LEC","LCP","LCS"].map(l => <option key={l}>{l}</option>)}</select></label>
        <label>Role<select value={role} onChange={e => setRole(e.target.value)}>
          {["ALL","TOP","JUNGLE","MIDDLE","BOTTOM","SUPPORT"].map(r => <option key={r}>{r}</option>)}</select></label>
        <label>From patch<input value={from} placeholder={data?.horizon.active_reset_patch ?? "Active reset"}
          onChange={e => setFrom(e.target.value)} /></label>
        <label>Team ID<input type="search" value={team} onChange={e => setTeam(e.target.value)} /></label>
        <label className="signal-check"><input type="checkbox" checked={aliases}
          onChange={e => setAliases(e.target.checked)} />Include unverified aliases</label>
      </div>
      {aliases && <strong role="status">INCLUDES_UNVERIFIED_ALIASES · Confirm identity before relying on practice volume.</strong>}
      {status}
      {data && <div className="signal-source">
        <strong>{data.synthetic && "Synthetic fixture · "}{data.configured ? data.total_soloq_games + " SoloQ games" : "KB not configured"}
          {" · "}Never mixed into PRO_STAGE</strong>
        <Window horizon={data.horizon} />
        <div>{data.source_cohort} · {data.evidence_basis} · {data.cohort_exclusion_policy} · {data.excluded_scope}</div>
        <div>{data.riot_product_registration_status}</div>
        <details><summary>Account coverage and cutoff</summary>
          {data.tracked_verified_accounts} verified · {data.tracked_unverified_accounts} aliases · Excluded games
          {" "}{data.excluded_unverified_alias_games} unverified / {data.excluded_retired_games} retired
          <div>Through {data.as_of_reference_utc ?? "unknown"} · Snapshot {data.sqlite_sha256 ?? "unavailable"}</div>
        </details>
      </div>}
    </section>
    {data && <div className="signal-columns">
      <section className="panel">
        <h2>Pocket-pick spike alerts</h2>
        <p>Review practice before preparing a response. Threshold · 5 games or 4 in the last 7 days.</p>
        {!data.pocket_pick_alerts.length && <p>No qualifying player in this window.</p>}
        {data.pocket_pick_alerts.map(a => <article key={JSON.stringify([a.pro_player_id,a.champion_id,a.role])}>
          {champion(a.champion_id)}
          <h3>{a.player_name} · {a.team_id} · {a.league} · {a.role}</h3>
          <strong>{a.games} games · {a.last_7d_games} in 7 days</strong>
          <div>First seen on patch · {a.first_seen_on_patch}</div>
          <div>{a.link_status} · {a.verification_source} {a.verified_at_utc}</div>
        </article>)}
      </section>
      <section className="panel">
        <h2>Champion practice</h2>
        {!data.champions.length && <p>No tracked games for these filters.</p>}
        {data.champions.map(c => <article key={c.champion_id}>
          {champion(c.champion_id)}
          <div>{c.distinct_pros} distinct {c.distinct_pros === 1 ? "player" : "players"} · {c.last_7d_games} games in 7 days</div>
          <Rate row={c} />
          <div>{c.verified_games} verified · {c.unverified_alias_games} unverified alias games</div>
          <div>Top items · {c.top_items.join(", ") || "Unknown"} / Top runes · {c.top_runes.join(", ") || "Unknown"}</div>
        </article>)}
      </section>
    </div>}
  </>;
}

function picks(rows: ScrimPick[]) {
  return rows.map(p => [p.champion_id,p.role].filter(Boolean).join(" ")).join(" · ") || "Unknown";
}

function Scrims(props: Props) {
  const { auth } = props;
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [format, setFormat] = useState<ScrimImportRequest["source_format"]>("GRID_SCRIM");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const pending = useRef<AbortController | null>(null);
  const query = filters({ from_patch: from, to_patch: to });
  const { data, status, retry } = useEvidence(props, query, signal => scrimsApi.list(auth, query, signal));
  const blocked = data?.team_required ? "Select a team" :
    !auth.allowed_operations.includes("workspace.assess") ? "Coach/Analyst authority required" : "";
  useEffect(() => () => pending.current?.abort(), []);

  async function write(action: (signal: AbortSignal) => Promise<string>) {
    if (!data || blocked || pending.current) return;
    const controller = new AbortController();
    pending.current = controller;
    setBusy(true);
    setNotice("");
    try {
      const text = await action(controller.signal);
      if (!controller.signal.aborted) {
        setNotice(text);
        retry();
      }
    } catch (e) {
      if (controller.signal.aborted) return;
      if (authFailure(e)) props.onAuthError(e);
      setNotice(message(e));
    } finally {
      pending.current = null;
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    void write(async signal => {
      const body: ScrimImportRequest = { source_format: format, ally_side: values.get("side") === "RED" ? "RED" : "BLUE",
        opponent_label: String(values.get("opponent")), note: String(values.get("note")) };
      const file = values.get("header");
      const json = String(values.get("json")).trim();
      if (file instanceof File && file.name) {
        if (json) throw new Error("Choose a header file or paste JSON, one at a time.");
        const bytes = new Uint8Array(await file.slice(0, 65536).arrayBuffer());
        if (signal.aborted) return "";
        let binary = "";
        for (const byte of bytes) binary += String.fromCharCode(byte);
        body.rofl_header_base64 = btoa(binary);
      } else {
        try { body.payload = JSON.parse(json); }
        catch { throw new Error("Paste a valid metadata object or select a replay header."); }
      }
      const row = await scrimsApi.import(auth, body, signal);
      if (!signal.aborted) form.reset();
      return "Imported patch " + row.patch_id + " · Check the patch window if hidden.";
    });
  }

  return <>
    <div className="signal-fields">
      <label>From patch<input placeholder={data?.horizon.active_reset_patch ?? "Active reset"} value={from}
        onChange={e => setFrom(e.target.value)} /></label>
      <label>To patch<input value={to} onChange={e => setTo(e.target.value)} /></label>
    </div>
    {status}
    {notice && <strong role="status">{notice}</strong>}
    {data && <div className="signal-source">
      <strong>{data.source_cohort} · {data.visibility} · {data.team_required ? "Select a team" : "Isolated to " + data.owner_team_id}</strong>
      <div>Never pooled into Tier-1 KB · Live scrim feed: {data.live_scrim_telemetry_status}</div>
      <Window horizon={data.horizon} />
    </div>}
    <div className="signal-columns">
      <section className="panel">
        <h2>Import Scrim Metadata</h2>
        {blocked && <strong>{blocked}</strong>}
        <form onSubmit={submit}>
          <fieldset disabled={busy || !data || !!blocked}>
            <div className="signal-fields">
              <label>Source format<select value={format} onChange={e => setFormat(e.target.value as typeof format)}>
                <option>GRID_SCRIM</option><option>LCU_JSON</option><option>ROFL_HEADER</option></select></label>
              <label>Ally side<select name="side"><option>BLUE</option><option>RED</option></select></label>
            </div>
            <label>Opponent label<input name="opponent" maxLength={160} /></label>
            <label>Note<textarea name="note" maxLength={2000} /></label>
            {format === "ROFL_HEADER" && <label>Replay header · first 64 KiB only<input type="file" name="header" accept=".rofl" /></label>}
            <label>Metadata JSON<textarea name="json" rows={4} spellCheck={false} maxLength={65536} /></label>
            <button className="button button-primary">Import metadata</button>
          </fieldset>
        </form>
      </section>
      {data && <div className="signal-stack">
        <section className="panel">
          <h2>Ally champion summary</h2>
          {!data.champion_summary.length && <p>No ally picks in this window.</p>}
          {data.champion_summary.map(row => <article key={row.champion_id}>
            <h3>{row.champion_id}</h3><Rate row={row} />
          </article>)}
        </section>
        <section className="panel">
          <h2>Scrim history · {data.scrims.length}</h2>
          {data.scrims.map(row => <article key={row.scrim_id}>
            <h3>{row.opponent_label || "Opponent unknown"} · {row.patch_id} · {row.ally_side} · {row.outcome}</h3>
            <div>Allies · {picks(row.ally_picks)}</div><div>Opponents · {picks(row.enemy_picks)}</div>
            <div>{row.played_at_utc ?? "Time unknown"} · {row.source_format} · By {row.author_display_name}</div>
            {row.note && <p>{row.note}</p>}
            <details><summary>File SHA-256</summary>{row.file_sha256}</details>
            {!blocked && <button className="button button-secondary" disabled={busy} onClick={() => void write(async signal => {
              await scrimsApi.remove(auth, row.scrim_id, signal);
              return "Scrim removed.";
            })}>Remove</button>}
          </article>)}
        </section>
      </div>}
    </div>
  </>;
}

export function SoloqScrimsPanel(props: Props) {
  const [privateView, setPrivate] = useState(false);
  return <section className="signals" aria-label="Practice evidence">
    <div className="signal-row">
      <button className="button button-secondary" aria-pressed={!privateView} onClick={() => setPrivate(false)}>Pro SoloQ</button>
      <button className="button button-secondary" aria-pressed={privateView} onClick={() => setPrivate(true)}>Private Club Scrims</button>
    </div>
    {privateView ? <Scrims key={identity(props.auth)} {...props} /> : <Soloq key={identity(props.auth)} {...props} />}
  </section>;
}

export function ForgeSignals(props: Props & { result: DraftForgeEvaluateResponse }) {
  const { result, auth } = props;
  const horizon = { from_patch: result.horizon.effective_from_patch, to_patch: result.horizon.to_patch };
  const query = filters({ ...horizon, league: result.selected_cohort, limit: "3" });
  const locked = result.locked.map(p => p.champion_id);
  const practice = useEvidence(props, JSON.stringify([query, result.sqlite_sha256, locked]), async signal => {
    const cohort = await soloqApi.signals(query, signal);
    // Keep every locked pick on the same seven-day clock, even outside the leaders.
    const rows = locked.length && cohort.total_soloq_games ? await Promise.all(locked.map(async id => {
      const leader = cohort.champions.find(c => c.champion_id === id);
      if (leader) return leader;
      const detail = await soloqApi.signals(filters({ ...horizon, league: result.selected_cohort,
        champion_id: id, as_of_utc: cohort.as_of_reference_utc }), signal);
      if (detail.sqlite_sha256 !== cohort.sqlite_sha256) throw new Error("Snapshot changed. Refresh Draft Forge.");
      return detail.champions[0] ?? { champion_id: id, games: 0, last_7d_games: 0 };
    })) : cohort.champions;
    return { ...cohort, champions: rows };
  });
  const club = useEvidence(props, filters(horizon), signal => scrimsApi.list(auth, filters(horizon), signal));
  const solo = practice.data, team = club.data;
  return <>
    <section className="panel signal-strip">
      <h3>Pro SoloQ early signal</h3>
      <div>PRO_STAGE = {result.total_matches} · SoloQ is a separate early signal</div>
      {practice.status}
      {solo && (solo.sqlite_sha256 !== result.sqlite_sha256 ? "Snapshot changed. Refresh Draft Forge." :
        <div>PRO_PLAYER_SOLOQ · {solo.configured ? solo.total_soloq_games + " verified games" : "KB not configured"}
          <Window horizon={solo.horizon} />
          {solo.champions.map(c => <div key={c.champion_id}>{c.champion_id} · {c.games} games · {c.last_7d_games} in 7 days</div>)}
        </div>)}
    </section>
    <section className="panel signal-strip">
      <h3>Private club scrims</h3>
      {club.status}
      {team && <div>PRIVATE_CLUB_SCRIM · TEAM_PRIVATE · {team.team_required ? "Select a team" :
        team.owner_team_id + " · " + team.scrims.length + " scrims"}
        {!team.team_required && <Window horizon={team.horizon} />}
        {!team.team_required && result.locked.map(p => <div key={p.champion_id}>{p.champion_id} · {
          team.champion_summary.find(c => c.champion_id === p.champion_id)?.games ?? 0} ally games</div>)}
      </div>}
    </section>
  </>;
}
