import { useEffect, useRef, useState, type FormEvent } from "react";
import type {
  AuthStatusResponse, BlueprintSlot, CatalogChampion, DraftForgeEvaluateRequest as Query,
  DraftForgeEvaluateResponse as Result, ForgeCandidate, ForgePair, LeagueCohort, OpponentFrame,
  PlaybookBlueprintView as Blueprint, RosterComfortOverrideView as Comfort, SortBy,
  StructuralPassport, WorkspaceSnapshot,
} from "../../contracts/generated/http";
import { ApiError, draftForgeApi, kbApi, playbookApi } from "./api";
import { ChampionPortrait } from "./Champion";
import { Button, words } from "./WorkspaceUi";
import { ForgeSignals } from "./SoloqScrimsPanel";
import { HandoffFields, handoffFields, handoffHint } from "./PlaybookHandoff";
import "./draft-forge.css";

type Role = BlueprintSlot["role"];
type Branch = "A" | "B";
type Write = (action: (signal: AbortSignal) => Promise<void>) => void;
const roles: Role[] = ["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT"];
const leagues: LeagueCohort[] = ["ALL_TIER1", "LCK", "LPL", "LEC", "LCP", "LCS"];
const tiers = ["SIGNATURE", "COMFORT", "PRACTICING", "AVOID"] as const;
const pct = (n: number | null) => n == null ? "—" : (100 * n).toFixed(1) + "%";
const numeric = (n: number | null) => n == null ? "—" : n.toFixed(2);
const counts = (data: Record<string, number>) =>
  Object.entries(data).map(([key, n]) => words(key) + " " + n).join(" · ") || "Unknown";

function Evidence({ row }: { row: ForgeCandidate | ForgePair }) {
  return <div className="forge-evidence">
    <b>{row.wins} / {row.games} wins</b> · {row.wilson_95
      ? <>Shrunk {pct(row.shrunk_win_rate)} · Wilson 95% CI {row.wilson_95.map(pct).join("–")}</>
      : "No measured rate"}
    {row.sparse_support && <span className="forge-warning">SPARSE_SUPPORT</span>}
    <div>Lane Δ 15m {row.lane_delta_15m_avg ?? "—"} · n = {row.lane_delta_15m_n}</div>
  </div>;
}

function PairList({ rows, vs = false }: { rows: ForgePair[]; vs?: boolean }) {
  return <>{rows.map(row => <div className="forge-pair" key={row.ally_id + "/" + row.champion_id}>
    <strong>{row.ally_id} {vs ? "vs" : "+"} {row.champion_id}</strong>
    {" · "}{words(row.ally_role)} / {row.other_role ? words(row.other_role) : "Open role"}
    <Evidence row={row} />
  </div>)}</>;
}

function Attribution({ note }: { note?: Comfort | null }) {
  return note && <div className="forge-note">
    <strong>{note.comfort_tier}</strong> · {note.scope} · {note.coach_weight_delta}
    <div>COACH_OVERRIDE · By {note.author_display_name}</div>
    <time>{note.updated_at_utc}</time>
  </div>;
}

function Passport({ value: p }: { value: StructuralPassport }) {
  return <>
    <p>{p.structural_coverage_count} / {p.evaluated_slots} profiles · Data Dragon {p.ddragon_build ?? "unavailable"}</p>
    <strong>{words(p.damage_profile_label)} · AD {pctSplit(p.damage_ad_avg_pct)} / AP {pctSplit(p.damage_ap_avg_pct)}</strong>
    {p.damage_ad_avg_pct != null && <div className="forge-split" aria-hidden="true">
      <div style={{ width: p.damage_ad_avg_pct + "%" }} />
    </div>}
    <p>Engage {numeric(p.engage_max)} max · {numeric(p.engage_avg)} avg · Peel {numeric(p.disengage_max)} max</p>
    <div>Range · {counts(p.range_counts)}<br />Waveclear · {counts(p.waveclear_counts)}
      <br />Scaling · {counts(p.scaling_counts)}</div>
    {p.gaps.map(gap => <div className="forge-gap" key={gap.code}>
      <strong>{gap.code}</strong><p>{gap.summary} {gap.remediation_hint}</p>
    </div>)}
  </>;
}
function pctSplit(value: number | null) {
  return value == null ? "—" : +value.toFixed(1) + "%";
}

function ComfortEditor({ auth, canWrite, records, universe, write, refresh }: {
  auth: AuthStatusResponse; canWrite: boolean; records: Comfort[]; universe: string[]; write: Write; refresh: () => void;
}) {
  const [scope, setScope] = useState<"PERSONAL" | "TEAM">("PERSONAL");
  const [slot, setSlot] = useState<Role>("TOP");
  const [id, setId] = useState("");
  const blocked = scope === "TEAM" && !canWrite;
  const selected = records.find(r => r.scope === scope && r.champion_id === id && r.player_slot === slot);
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    write(async signal => {
      await draftForgeApi(auth).save({ scope, player_slot: slot, champion_id: id,
        player_label: String(values.get("player")), note: String(values.get("note")),
        comfort_tier: values.get("tier") as Comfort["comfort_tier"],
        coach_weight_delta: Number(values.get("weight")) }, signal);
      if (!signal.aborted) refresh();
    });
  }
  return <section className="panel">
    <h3>Roster comfort</h3>
    <p>COACH_OVERRIDE · Personal takes priority. Only roster sorting uses weights.</p>
    <form onSubmit={submit}>
      <div className="forge-fields">
        <label>Scope<select value={scope} onChange={e => setScope(e.target.value as typeof scope)}>
          <option>PERSONAL</option><option>TEAM</option></select></label>
        <label>Player slot<select value={slot} onChange={e => setSlot(e.target.value as Role)}>
          {roles.map(r => <option key={r}>{r}</option>)}</select></label>
      </div>
      <label>Champion ID<input list="forge-ids" required pattern="[A-Za-z0-9][A-Za-z0-9._:\-]*"
        maxLength={160} value={id} onChange={e => setId(e.target.value)} /></label>
      <datalist id="forge-ids">{universe.map(c => <option key={c} value={c} />)}</datalist>
      {blocked && <p>Coach/Analyst authority required</p>}
      <fieldset disabled={blocked} key={selected?.updated_at_utc ?? scope + slot + id}>
        <label>Player label<input name="player" maxLength={120} defaultValue={selected?.player_label} /></label>
        <div className="forge-fields">
          <label>Comfort tier<select name="tier" defaultValue={selected?.comfort_tier ?? "COMFORT"}>
            {tiers.map(t => <option key={t}>{t}</option>)}</select></label>
          <label>Weight Δ<input name="weight" type="number" required min="-1" max="1" step="any"
            defaultValue={selected?.coach_weight_delta ?? 0} /></label>
        </div>
        <label>Coach note<textarea name="note" maxLength={400} defaultValue={selected?.note} /></label>
        <Button type="submit">Save comfort</Button>
      </fieldset>
    </form>
    {records.filter(r => r.scope === scope).map(r => <div className="forge-pair" key={r.override_id}>
      <b>{r.champion_id} · {r.player_slot} {r.player_label}</b>
      <Attribution note={r} /><p>{r.note}</p>
      <div className="forge-row">
        <Button variant="secondary" disabled={blocked} onClick={() => {
          setSlot(r.player_slot); setId(r.champion_id);
        }}>Edit {r.champion_id}</Button>
        <Button variant="ghost" disabled={blocked} onClick={() => write(async signal => {
          await draftForgeApi(auth).remove(r.override_id, signal);
          if (!signal.aborted) refresh();
        })}>Remove override {r.champion_id}</Button>
      </div>
    </div>)}
  </section>;
}

type Props = {
  auth: AuthStatusResponse;
  state: WorkspaceSnapshot | null;
  disabled?: boolean;
  hidden?: boolean;
  onAuthError: (error: unknown) => void;
  onProposal?: (state: WorkspaceSnapshot) => void;
};

function BlueprintActions({ auth, state, onProposal, write, canWrite, query, result }: Props & {
  write: Write; canWrite: boolean; query: Query; result?: Result;
}) {
  const [saved, setSaved] = useState<{ key: string; record: Blueprint }>();
  const [message, setMessage] = useState("");
  const frame = { ...query.opponent_frame, preparation_exclusions: query.unavailable_champions ?? [] };
  const hint = handoffHint(state, query.ally_slots ?? [], frame);
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!result) return;
    const action = (event.nativeEvent as SubmitEvent).submitter?.getAttribute("value") ?? "save";
    const form = new FormData(event.currentTarget);
    const options = handoffFields(form);
    form.delete("pick_order");
    form.delete("reserve_pick");
    const data = Object.fromEntries(form);
    const fields = { ...data, ally_slots: query.ally_slots, league_cohort: query.league,
      from_patch: result.horizon.effective_from_patch, opponent_frame: frame,
      patch_id: result.horizon.to_patch ?? result.locked.find(c => c.structural_profile)?.structural_profile?.patch_id
        ?? state?.context.patch_id ?? result.horizon.effective_from_patch ?? "unversioned",
      structural_passport: result.structural_passport, scope: "PERSONAL" };
    const key = JSON.stringify(fields);
    setMessage("");
    write(async signal => {
      const api = playbookApi(auth);
      let record = saved?.key === key ? saved.record : undefined;
      if (!record || (action === "save" && record.scope !== "PERSONAL")) {
        const personal = await api.save("", fields, signal);
        if (signal.aborted || "workspace" in personal) return;
        record = personal;
        setSaved({ key, record });
      }
      if (action === "publish" && record.scope === "PERSONAL") {
        const team = await api.save("/" + record.blueprint_id + "/publish", { expected_version: record.version }, signal);
        if (signal.aborted || "workspace" in team) return;
        record = team;
        setSaved({ key, record });
      }
      if (action === "send" && state && onProposal) {
        const sent = await api.save("/" + record.blueprint_id + "/send-to-workspace", {
          ...options, expected_version: record.version, workspace_id: state.workspace_id,
          expected_state_version: state.context.state_version, context_ref: state.context_ref,
        }, signal);
        if (!signal.aborted && "workspace" in sent) onProposal(sent.workspace);
        return;
      }
      setMessage((record.scope === "TEAM" ? "Team Playbook" : "Personal Sandbox") + " · " + record.status + " · " + record.title);
    });
  }
  return <form className="panel" onSubmit={submit}>
    <h3>Save blueprint</h3>
    <label>Title<input name="title" maxLength={160} required /></label>
    <label>Win condition<textarea name="win_condition" required maxLength={400} /></label>
    <label>Fallback plan<textarea name="fallback_plan" required maxLength={400} /></label>
    <button className="button button-secondary" value="save" disabled={!result}>Save to Personal Sandbox</button>
    <button className="button button-secondary" value="publish" disabled={!result || !canWrite}>Publish to Team Playbook</button>
    {!canWrite && <p>Coach/Analyst authority required for team actions.</p>}
    <p>{hint || "Send shares the full preparation with your team for review. Two picks compare alternatives. Three or more stay together. No automatic lock or activation."}</p>
    {state && !hint && <HandoffFields state={state} slots={query.ally_slots ?? []} frame={frame} />}
    <button className="button button-primary" value="send"
      disabled={!state || !canWrite || !result || Boolean(hint)}>Send to Series Workspace</button>
    {message && <p role="status">{message}</p>}
  </form>;
}

export function DraftForgePanel(props: Props) {
  const { state, auth, onAuthError, disabled, hidden = false } = props;
  const [branch, setBranch] = useState<Branch>("A");
  const [trees, setTrees] = useState<{ A: BlueprintSlot[]; B?: BlueprintSlot[] }>({ A: [] });
  const [target, setTarget] = useState<Role>("TOP");
  const [mode, setMode] = useState<NonNullable<OpponentFrame["mode"]>>("NONE");
  const [enemy, setEnemy] = useState<BlueprintSlot[]>([]);
  const [bans, setBans] = useState<string[]>([]);
  const [imported, setImported] = useState(false);
  const [league, setLeague] = useState<LeagueCohort>("ALL_TIER1");
  const [sort, setSort] = useState<SortBy>("PRESENCE");
  const [patch, setPatch] = useState({ from: "", to: "" });
  const [search, setSearch] = useState("");
  const [catalog, setCatalog] = useState<CatalogChampion[]>([]);
  const [records, setRecords] = useState<Comfort[]>([]);
  const [snapshot, setSnapshot] = useState<{ key: string; data: Result }>();
  const [comparison, setComparison] = useState<{ key: string; data: Result }>();
  const [error, setError] = useState("");
  const searchBox = useRef<HTMLInputElement>(null);
  const [refresh, setRefresh] = useState(0);
  const [writing, setWriting] = useState(false);
  const pending = useRef<AbortController | null>(null);
  const api = draftForgeApi(auth);
  const canWrite = auth.allowed_operations.includes("workspace.assess") &&
    Boolean(auth.auth_mode === "LOCAL_LOOPBACK" || auth.principal?.team_id);
  const slots = trees[branch] ?? [];
  const other = branch === "A" ? "B" : "A";
  const open = roles.filter(role => !slots.some(s => s.role === role));
  const next = open.includes(target) ? target : open[0] ?? null;
  const fearless = state?.draft.pool.filter(c => c.reasons.some(r => r.startsWith("FEARLESS_"))).map(c => c.champion_id) ?? [];
  const unavailable = [...new Set([...bans, ...(imported ? fearless : [])])];
  const frame: OpponentFrame = mode === "MANUAL_DRAFT" ? { mode, slots: enemy as OpponentFrame["slots"] }
    : mode === "WORKSPACE_SCOUTING" ? { mode, workspace_id: state?.workspace_id } : { mode };
  const context = { league, from_patch: patch.from || null, to_patch: patch.to || null,
    pool_workspace_id: state?.workspace_id, opponent_frame: frame, unavailable_champions: unavailable };
  const match = catalog.find(c => c.name.toLowerCase() === search.trim().toLowerCase());
  const query: Query = { ...context, ally_slots: slots as Query["ally_slots"], next_role: next,
    sort_by: sort, search: match?.id ?? search, limit: 100 };
  const key = JSON.stringify([query, refresh, state?.context_ref]);
  const comparisonKey = JSON.stringify([context, trees[other], state?.context_ref]);
  const result = snapshot?.key === key ? snapshot.data : undefined;
  const previous = comparison?.key === comparisonKey && comparison.data.sqlite_sha256 === result?.sqlite_sha256
    && comparison.data.horizon.active_reset_patch === result?.horizon.active_reset_patch ? comparison.data : undefined;
  const universe = snapshot?.data.universe ?? [];
  const reload = () => setRefresh(n => n + 1);

  function failure(reason: unknown) {
    if (reason instanceof ApiError && (reason.status === 401 || reason.code === "FORBIDDEN_TEAM")) {
      setSnapshot(undefined);
      setRecords([]);
      onAuthError(reason);
    } else setError(reason instanceof Error ? reason.message : "Could not verify this change.");
  }
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    kbApi.catalog(signal).then(data => {
      if (!signal.aborted) setCatalog(data.champions);
    }).catch(reason => {
      if (!signal.aborted && reason instanceof ApiError && (reason.status === 401 || reason.code === "FORBIDDEN_TEAM"))
        failure(reason);
    });
    return () => { controller.abort(); pending.current?.abort(); };
  }, [auth]);
  useEffect(() => {
    const controller = new AbortController();
    api.list(controller.signal).then(data => {
      if (!controller.signal.aborted) setRecords(data.overrides);
    }).catch(reason => { if (!controller.signal.aborted) failure(reason); });
    return () => controller.abort();
  }, [auth, refresh]);
  useEffect(() => {
    const controller = new AbortController();
    setError("");
    api.evaluate(query, controller.signal).then(data => {
      if (!controller.signal.aborted) setSnapshot({ key, data });
    }).catch(reason => {
      if (!controller.signal.aborted) {
        setSnapshot(undefined);
        failure(reason);
      }
    });
    return () => controller.abort();
  }, [auth, key]);

  const write: Write = async action => {
    if (pending.current || disabled) return;
    const controller = new AbortController();
    pending.current = controller;
    setWriting(true);
    setError("");
    try { await action(controller.signal); }
    catch (reason) { if (!controller.signal.aborted) failure(reason); }
    finally { pending.current = null; if (!controller.signal.aborted) setWriting(false); }
  };
  function change(picks: BlueprintSlot[]) {
    setTrees({ ...trees, [branch]: picks });
    setSearch("");
    if (picks.length > slots.length && picks.length < 5) searchBox.current?.focus({ preventScroll: true });
  }
  function switchBranch() {
    if (result) setComparison({ key: JSON.stringify([context, slots, state?.context_ref]), data: result });
    if (!trees[other]) setTrees({ ...trees, [other]: slots });
    setBranch(other);
    setSearch("");
  }
  function portrait(id: string) {
    const art = catalog.find(c => c.id === id);
    const name = art?.name ?? state?.draft.pool.find(c => c.champion_id === id)?.name ?? id;
    return <div className="forge-row">
      <ChampionPortrait name={name} imagePath={art?.image_url} compact fallbackLabel="No local portrait" />
      <b>{name}{name !== id && " · " + id}</b>
    </div>;
  }
  if (hidden) return null;
  const free = universe.filter(id => !unavailable.includes(id) && !slots.some(s => s.champion_id === id)
    && !frame.slots?.some(s => s.champion_id === id));
  const range = result?.workspace_range;
  return <section className="forge" aria-label="Draft Forge workbench">
    <div className="forge-strip" role="status">
      <strong>Preparation · Branch {branch} · {slots.length} / 5</strong>
      <span>{next ? "Next pick · " + words(next) : "Composition complete"}</span>
      <span>{writing ? "Saving…" : result ? result.pool_basis + " · " + result.total_matches + " stage matches" :
        error ? "Evaluation unavailable" : "Checking evidence…"}</span>
    </div>
    {error && <div role="alert" className="forge-gap">{error} <Button variant="secondary" onClick={reload}>Retry</Button></div>}
    <fieldset className="forge-grid" disabled={disabled || writing}>
      <section className="panel">
        <h2>Champion universe</h2>
        <div className="forge-fields">
          <label>League cohort<select value={league} onChange={e => setLeague(e.target.value as LeagueCohort)}>
            {leagues.map(l => <option key={l}>{l}</option>)}</select></label>
          <label>Target role<select disabled={!next} value={next ?? ""} onChange={e => setTarget(e.target.value as Role)}>
            {!next && <option value="">Full</option>}
            {open.map(r => <option key={r}>{r}</option>)}</select></label>
        </div>
        <form onSubmit={e => {
          e.preventDefault();
          const values = new FormData(e.currentTarget);
          setPatch({ from: String(values.get("from")).trim(), to: String(values.get("to")).trim() });
        }}>
          <div className="forge-fields">
            <label>From patch<input name="from" defaultValue={patch.from} placeholder={result?.horizon.active_reset_patch ?? "All"} /></label>
            <label>To patch<input name="to" defaultValue={patch.to} placeholder="Latest" /></label>
          </div>
          <Button type="submit" variant="secondary">Apply horizon</Button>
        </form>
        <label>Sort by<select value={sort} onChange={e => setSort(e.target.value as SortBy)}>
          <option value="PRESENCE">Presence</option><option value="BLIND_PICK">Blind Pick</option>
          <option value="SYNERGY">Synergy</option><option value="STRUCTURAL_FIT">Structural Fit</option>
          <option value="COACH_COMFORT">Roster Comfort</option>
        </select></label>
        <label>Find champion<input ref={searchBox} disabled={!next} type="search" maxLength={160} value={search} onChange={e => setSearch(e.target.value)} /></label>
        <details>
          <summary>Availability · {result?.unavailable_champions.length ?? 0} excluded</summary>
          {state && <Button variant="secondary" onClick={() => setImported(!imported)}>
            {imported ? "Remove Series Fearless Pool" : "Import Series Fearless Pool"}</Button>}
          {imported && <p>Prior maps · {fearless.join(", ") || "No earlier picks"}</p>}
          <label>Manual ban<select value="" onChange={e => setBans([...bans, e.target.value])}>
            <option value="" disabled>Exclude champion</option>{free.map(id => <option key={id}>{id}</option>)}
          </select></label>
          {bans.map(id => <Button key={id} variant="ghost" onClick={() => setBans(bans.filter(c => c !== id))}>Unban {id}</Button>)}
          {result && <p>Excluded IDs · {result.unavailable_champions.join(", ") || "None"}</p>}
        </details>
        {next && result && !result.candidates.length && <p>No matches. Clear search or check exclusions.</p>}
        {!next && <><p>Remove a pick to test another champion.</p><h3>All ten ally pairs</h3>
          {result && <PairList rows={result.synergies} />}</>}
        <div className="forge-list">
          {result?.candidates.map(c => <article key={c.champion_id}>
            {portrait(c.champion_id)}
            <div>{c.structural_profile?.tags.join(" · ") ?? "No profile"} · Presence {pct(c.presence_rate)} · Blind {pct(c.blind_rate)}</div>
            <Evidence row={c} />
            <Attribution note={c.coach_override} />
            <details><summary>Fit &amp; pairs · {c.structural_fit < 0 ? "Unknown" : c.structural_fit + " gaps closed"}</summary>
              <p>{c.objective_score_basis}</p>
              <PairList rows={c.synergies} /><PairList rows={c.matchups} vs />
            </details>
            <Button onClick={() => next && change([...slots, { role: next, champion_id: c.champion_id }])}>
              Add to {words(next)} · {c.champion_id}</Button>
          </article>)}
        </div>
      </section>
      <div className="forge-column">
        <section className="panel">
          <h2>Composition tree</h2>
          <div className="forge-row">
            {(["A", "B"] as const).map(b => <button type="button" key={b} aria-pressed={branch === b}
              className={"button button-" + (branch === b ? "primary" : "secondary")}
              onClick={() => branch !== b && switchBranch()}>Branch {b}</button>)}
          </div>
          {!trees.B && <p>Open Branch B to copy this sequence.</p>}
          <div className="forge-row">
            <Button variant="secondary" disabled={!slots.length} onClick={() => change(slots.slice(0,-1))}>Undo last pick</Button>
            <Button variant="ghost" disabled={!slots.length} onClick={() => change([])}>Clear</Button>
          </div>
          {roles.map(role => {
            const index = slots.findIndex(s => s.role === role);
            const id = slots[index]?.champion_id;
            const locked = result?.locked.find(c => c.role === role);
            const profile = locked?.structural_profile;
            const pairs = result?.synergies.filter(p => p.ally_id === id || p.champion_id === id) ?? [];
            return <article key={role} className={role === next ? "forge-target" : ""}>
              <div className="forge-row"><strong>{role}</strong>
                {id ? <>#{index + 1} {portrait(id)}</> : <Button variant="secondary"
                  onClick={() => setTarget(role)}>{next === role ? "Target" : "Select"} {words(role)}</Button>}
              </div>
              {id && <>
                {profile && <div>AD {profile.damage_ad_pct}% · AP {profile.damage_ap_pct}% · {words(profile.range_band)}
                  {" · "}Engage {numeric(profile.engage_score)}</div>}
                <Attribution note={locked?.coach_override} />
                {pairs.length > 0 && <details><summary>Synergies · {pairs.map(p =>
                  (p.ally_id === id ? p.champion_id : p.ally_id) + " " + p.wins + "/" + p.games).join(" · ")}</summary>
                  <PairList rows={pairs} /></details>}
                <Button variant="ghost" onClick={() => { change(slots.filter(s => s.role !== role)); setTarget(role); }}>
                  Remove {id}</Button>
              </>}
            </article>;
          })}
          {previous && <details><summary>Compare with Branch {other}</summary>
            <p>{previous.locked.map(p => p.champion_id).join(" · ")}</p>
            <Passport value={previous.structural_passport} /><PairList rows={previous.synergies} />
          </details>}
        </section>
        <section className="panel">
          <h3>Opponent frame</h3>
          <label>Opponent<select value={mode} onChange={e => setMode(e.target.value as typeof mode)}>
            <option value="NONE">General Meta (No Opponent)</option>
            <option value="MANUAL_DRAFT">Manual Enemy Picks</option>
            <option value="WORKSPACE_SCOUTING" disabled={!state}>Bound Series Opponent</option>
          </select></label>
          {mode === "MANUAL_DRAFT" && roles.map(role => <label key={role}>Enemy {words(role)}
            <select value={enemy.find(s => s.role === role)?.champion_id ?? ""} onChange={e => {
              const rest = enemy.filter(s => s.role !== role);
              setEnemy(e.target.value ? [...rest, { role, champion_id: e.target.value }] : rest);
            }}>
              <option value="">Open</option>
              {[...new Set([...free, ...enemy.filter(s => s.role === role).map(s => s.champion_id)])]
                .map(id => <option key={id}>{id}</option>)}
            </select></label>)}
          {range && <>
            <p>{range.model_id} · {range.serving_admission} · {range.status}</p>
            <p>{range.source_mode} · {range.acting_team_name} {range.action_kind} · {range.candidates.map(c => c.champion_id).join(", ") || "No range"}</p>
            <p>Opponent role leaders · {result?.scouting_picks.join(", ") || "None available"}</p>
            <p>As of {range.as_of} · Only opponent pick turns enter the matrix as possible threats.</p>
          </>}
        </section>
      </div>
      <div className="forge-column forge-right">
        {result && <>
          <section className="panel">
            <h2>Structural passport</h2>
            <div className="forge-source">
              {result.synthetic && <b>Synthetic fixture · </b>}{!result.kb_configured && <b>KB not configured · </b>}
              {result.selected_cohort} · {result.horizon.effective_from_patch ?? "All"} – {result.horizon.to_patch ?? "latest"}
              <div>{result.cohort_exclusion_policy} · {result.excluded_scope} · {result.evidence_basis}</div>
              <div>{result.horizon.pre_reset_matches} pre-reset · {result.horizon.active_era_matches} active-era</div>
              {result.horizon.warnings.map(w => <strong className="forge-warning" key={w}>{w}</strong>)}
              <p>M04 · {result.m04_composition_model.admission_status}</p>
              <details><summary>Evidence &amp; limits</summary>
                <p>{result.m04_composition_model.reason}</p>
                <p>Role-specific descriptive rates · prior m = 10. Ties use observed shrunk pair averages,
                  gaps closed, presence and games. Structural metrics use tag and stat proxies.
                  Check role fit and event eligibility separately. Local portraits are cosmetic.</p>
                <p>{result.admitted_leagues.join(" · ")} · {result.license_tags.join(" · ")}</p>
                <p>{result.sqlite_sha256}</p>
              </details>
            </div>
            <Passport value={result.structural_passport} />
          </section>
          <section className="panel">
            <h3>Matchup &amp; threat matrix</h3>
            {!result.matchups.length && <p>Add an ally and opponent to compare.</p>}
            <div className="forge-matrix"><PairList rows={result.matchups} vs /></div>
          </section>
          <ForgeSignals auth={auth} result={result} onAuthError={onAuthError} />
        </>}
        <ComfortEditor auth={auth} canWrite={canWrite} records={records} universe={universe} write={write} refresh={reload} />
        <section className="panel">
          <h3>Fearless series resilience</h3>
          <p>Maps 2–5 · Similar profiles. Recheck the pool after each map.</p>
          {result?.fearless_resilience.map(r => <article key={r.champion_id}>
            <strong>{r.champion_id} {r.single_point_of_failure && "· Sole anchor · " + r.anchor_reasons.join(", ")}</strong>
            <div className="forge-row">{r.substitutes.length ? r.substitutes.map(s =>
              <span className="forge-note" key={s.champion_id}>{s.champion_id}<Attribution note={s.coach_override} /></span>)
              : "No comparable profile"}</div>
          </article>)}
        </section>
        <BlueprintActions {...props} query={query} result={result} canWrite={canWrite} write={write} />
      </div>
    </fieldset>
  </section>;
}
