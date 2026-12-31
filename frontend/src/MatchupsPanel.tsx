// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { roleDock } from "./dockMagnification";
import { Icon } from "./Icons";
import { Fragment, useEffect, useState } from "react";
import type {
  CatalogChampion,
  CatalogView,
  KbChampion,
  KbMatchupEntry,
  KbMatchupsResponse,
  LeagueCohort,
} from "../../contracts/generated/http";
import { ApiError, kbApi } from "./api";
import { KitComparison } from "./ChampionKitCard";
import { byPresence, byWinRate } from "./RoleChampionPicker";
import { ChampionPortrait, useCatalogLookup } from "./Champion";
import { gameCount, stageCount } from "./sampleSize";
import { WinRate, WinRateNote } from "./WinRate";
import { RoleMark, lanes, roleOrder } from "./RoleMark";
import { type ForgeHandoffSlot, type ForgeRole, useCopilotDirective, useDisplayedSubject, useWorkspaceShell } from "./WorkspaceShellContext";
import { Button, toggleRowDetails, words } from "./WorkspaceUi";
import "./matchups.css";

type MatchupMode = KbMatchupsResponse["mode"];
type MatchupLane = KbMatchupsResponse["lane"];

const LEAGUES: LeagueCohort[] = ["ALL_TIER1", "LCK", "LPL", "LEC", "LCP", "LCS"];

const LANES_1V1 = roleOrder.map(id => ({ id, label: lanes[id].name }));
const LANES_2V2: Array<{ id: MatchupLane; label: string }> = [
  { id: "BOT_2V2", label: "Bot + Sup (2v2)" },
  { id: "MID_JGL_2V2", label: "Mid + Jgl (2v2)" },
];

function pct(value: number | null | undefined): string {
  return value == null ? "—" : `${(value * 100).toFixed(1)}%`;
}

function GoldDelta({ value, games }: { value: number | null; games: number }) {
  if (value === null || games === 0) return <>—</>;
  const gold = Number(value.toFixed(0));
  return <>
    <span className="matchups-gold" data-sign={Math.sign(gold)}>{gold > 0 ? "+" : ""}{gold}g</span>{" "}
    <span className="matchups-gold-sample">{gameCount(games)}</span>
  </>;
}

function rolesForLane(lane: MatchupLane): ForgeRole[] {
  if (lane === "BOT_2V2") return ["BOTTOM", "SUPPORT"];
  if (lane === "MID_JGL_2V2") return ["MIDDLE", "JUNGLE"];
  return [lane];
}

type Slot = "champion" | "allyPartner" | "opponent" | "opponentPartner";
type Filters = Record<Slot, string> & {
  mode: MatchupMode;
  lane: MatchupLane;
  league: LeagueCohort;
  fromPatch: string;
  toPatch: string;
};
const emptySlots = { champion: "", opponent: "", allyPartner: "", opponentPartner: "" };
const solo: Slot[] = ["champion", "opponent"];
const duo: Slot[] = ["champion", "allyPartner", "opponent", "opponentPartner"];
const slotParams = {
  champion: "champion_id", opponent: "opponent_id",
  allyPartner: "ally_partner_id", opponentPartner: "opponent_partner_id",
};
const keyFor = (name: string) => name.normalize("NFKD").toLowerCase().replace(/[^a-z0-9]/g, "");

function validPatches(from: string, to: string) {
  const valid = (patch: string) => !patch || /^[1-9]\d?\.(?:0?[1-9]|[1-9]\d)$/.test(patch);
  const order = (patch: string) => Number(patch.split(".")[0]) * 100 + Number(patch.split(".")[1]);
  return valid(from) && valid(to) && (!from || !to || order(from) <= order(to));
}

function filtersFromUrl(): Filters {
  const url = new URLSearchParams(location.search);
  const mode = url.get("mode") === "2v2" ? "2v2" : "1v1";
  const lanes = mode === "2v2" ? LANES_2V2 : LANES_1V1;
  const lane = lanes.find(l => l.id === url.get("lane"))?.id ?? lanes[0].id;
  const league = LEAGUES.find(l => l === url.get("league")) ?? "ALL_TIER1";
  const fromPatch = url.get("fromPatch") ?? "";
  const toPatch = url.get("toPatch") ?? "";
  const slots = { ...emptySlots };
  for (const key of mode === "2v2" ? duo : solo) {
    const value = url.get(key)?.trim();
    if (value && /^[\p{L}\d .'’&_-]{1,64}$/u.test(value)) slots[key] = value;
  }
  return { mode, lane, league, ...slots, ...(validPatches(fromPatch, toPatch)
    ? { fromPatch, toPatch } : { fromPatch: "", toPatch: "" }) };
}

function syncFilters(next: Filters, push: boolean) {
  const url = new URL(location.href);
  for (const [key, value] of Object.entries(next)) {
    if (value) url.searchParams.set(key, value);
    else url.searchParams.delete(key);
  }
  if (url.href !== location.href) {
    if (push) history.pushState(null, "", url);
    else history.replaceState(null, "", url);
  }
}

function useRolePool(filters: Filters, role: ForgeRole, edition: KbMatchupsResponse | null, retry: number) {
  const { league, fromPatch, toPatch } = filters;
  const hash = edition?.sqlite_sha256;
  const synthetic = edition?.synthetic;
  const key = JSON.stringify([league, role, fromPatch, toPatch, hash, synthetic, retry]);
  const [result, setResult] = useState<{ key: string; rows: KbChampion[] | null }>();
  useEffect(() => {
    if (!hash) return;
    const controller = new AbortController();
    const { signal } = controller;
    const params = new URLSearchParams({ league, role, limit: "250" });
    if (fromPatch) params.set("from_patch", fromPatch);
    if (toPatch) params.set("to_patch", toPatch);
    kbApi.champions(signal, params.toString()).then(data => {
      if (signal.aborted) return;
      const current = data.sqlite_sha256 === hash && data.synthetic === synthetic
        && data.role === role && data.selected_cohort === league;
      setResult({ key, rows: current ? data.champions : null });
    }).catch(() => { if (!signal.aborted) setResult({ key, rows: null }); });
    return () => controller.abort();
  }, [key, league, role, hash, synthetic, fromPatch, toPatch]);
  return !hash ? null : result?.key === key ? result.rows : undefined;
}

type KitSlot = { key: Slot; label: string; role: string; champion: CatalogChampion };

function DuoKits({ slots, edition }: { slots: KitSlot[]; edition: CatalogView }) {
  const pair = (a: Slot, b: Slot) => slots.filter(s => s.key === a || s.key === b);
  const primary = pair("champion", "opponent");
  const [selected, setSelected] = useState(() =>
    (primary.length === 2 ? primary : slots.slice(0, 2)).map(s => s.key));
  const presets = [primary, pair("allyPartner", "opponentPartner"), pair("champion", "allyPartner")];
  function toggle(key: Slot) {
    if (selected.includes(key)) {
      if (selected.length > 1) setSelected(selected.filter(k => k !== key));
    } else setSelected([...selected.slice(-1), key]);
  }
  return <>
    <div className="mu-toolbar mu-kit-selector" role="group" aria-label="Inspect Duo kits">
      <strong>Inspect up to two</strong>
      {presets.map(([a, b], i) => a && b && (
        <button key={i} type="button" className="matchups-lane-chip"
          aria-pressed={selected.includes(a.key) && selected.includes(b.key)}
          onClick={() => setSelected([a.key, b.key])}>
          {i === 2 ? "Our Duo" : a.role + " vs " + b.role}
        </button>
      ))}
      {slots.map(({ key, label, champion }) => (
        <button key={key} type="button" className="matchups-lane-chip"
          aria-pressed={selected.includes(key)} aria-disabled={selected.length === 1 && selected[0] === key}
          onClick={() => toggle(key)}>{label} · {champion.name}</button>
      ))}
    </div>
    <KitComparison champions={slots.filter(s => selected.includes(s.key)).map(s => s.champion)}
      build={edition.version} locale={edition.locale} />
  </>;
}

export function MatchupsPanel({ onAuthError }: { onAuthError: (error: unknown) => void }) {
  const { handoffToDraftForge } = useWorkspaceShell();
  const { catalog: edition } = useCatalogLookup(true);
  const catalog = edition?.champions ?? [];
  const [applied, setApplied] = useState(filtersFromUrl);
  const { lane, mode, league, fromPatch, toPatch } = applied;
  const keys = mode === "2v2" ? duo : solo;
  const [target, setTarget] = useState<Slot>(() => keys.find(k => !applied[k]) ?? "champion");
  const [bounds, setBounds] = useState({ fromPatch, toPatch });
  const [expandedKey, setExpandedKey] = useState<string | null>(null);
  const [reloadNonce, setReloadNonce] = useState(0);
  const [search, setSearch] = useState("");
  const [byRate, setByRate] = useState(false);
  const [showRare, setShowRare] = useState(false);
  const [response, setResponse] = useState<{ filters: Filters; data?: KbMatchupsResponse; error?: string }>();
  const current = response?.filters === applied ? response : undefined;
  const data = current?.data;
  const loading = !current;
  const error = current?.error;
  const roleFor = (slot: Slot) => rolesForLane(lane)[slot.endsWith("Partner") ? 1 : 0];
  const activeRole = roleFor(target);
  const rows = useRolePool(applied, activeRole, response?.data ?? null, reloadNonce);
  const selected = keys.map(k => applied[k]).filter(Boolean);
  const findChampion = (value: string) => catalog.find(c => [c.id, c.name].some(n => keyFor(n) === keyFor(value)));
  const unrecognized = catalog.length ? selected.filter(value => !findChampion(value)) : [];
  const ranked = (rows ?? []).filter(c => c.games > 0).sort(byRate ? byWinRate : byPresence);
  const total = ranked.reduce((n, c) => n + c.games, 0);
  const stats = new Map(ranked.map(row => [row.champion_id, row]));
  const names = new Map(catalog.map(c => [c.id, c]));
  const pool = [...new Set([...stats.keys(), ...names.keys()])];
  const rare = new Set(pool.filter(id => {
    const games = stats.get(id)?.games ?? 0;
    return !games || (total >= 30 && games < 3 && games / total < 0.005);
  }));
  const q = keyFor(search);
  const pendingPool = rows === undefined || (loading && rows === null);
  const visible = pendingPool && !q ? [] : pool.filter(id => q ? [id, names.get(id)?.name ?? ""].some(n => keyFor(n).includes(q))
    : !total || showRare || !rare.has(id));

  function apply(next: Filters, focus?: Slot, push = true) {
    setApplied(next);
    setBounds({ fromPatch: next.fromPatch, toPatch: next.toPatch });
    setTarget(focus ?? (next.mode === "1v1" ? solo : duo).find(k => !next[k]) ?? "champion");
    setExpandedKey(null);
    setSearch("");
    syncFilters(next, push);
  }

  useEffect(() => {
    syncFilters(applied, false);
    function restore() {
      if (new URLSearchParams(location.search).get("view") === "matchups") apply(filtersFromUrl(), undefined, false);
    }
    window.addEventListener("popstate", restore);
    return () => window.removeEventListener("popstate", restore);
  }, []);

  useDisplayedSubject({ view: "matchups",
    sample: data && { from: data.horizon.effective_from_patch, to: data.horizon.to_patch,
      synthetic: data.synthetic, matches: data.total_matches },
    subject: { matchup_context: {
    mode, lane, league, from_patch: fromPatch || null, to_patch: toPatch || null,
    champion_id: applied.champion || null, opponent_id: applied.opponent || null,
    ally_partner_id: applied.allyPartner || null, opponent_partner_id: applied.opponentPartner || null,
  } }, filter: JSON.stringify(duo.map(slot => findChampion(applied[slot])?.name)) });
  useCopilotDirective("matchups", d => {
    const nextMode = d.matchupMode ?? "1v1";
    const lane = d.matchupLane ?? d.role;
    const pair = lane === "BOT_2V2" || lane === "MID_JGL_2V2";
    const id = (name?: string) => name && findChampion(name)?.id || "";
    apply({
      mode: nextMode, league: d.league ?? league,
      lane: nextMode === "2v2" ? (pair ? lane : "BOT_2V2") : (!pair && lane || "TOP"),
      champion: id(d.championSearch), opponent: id(d.opponentChampion),
      allyPartner: id(d.allyPartnerChampion), opponentPartner: id(d.opponentPartnerChampion),
      fromPatch: d.fromPatch ?? d.patch ?? "", toPatch: d.toPatch ?? d.patch ?? "",
    });
  }, Boolean(edition));

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    const params = new URLSearchParams({ mode, lane, league, limit: "40" });
    for (const slot of keys) if (applied[slot]) params.set(slotParams[slot], applied[slot]);
    if (fromPatch) params.set("from_patch", fromPatch);
    if (toPatch) params.set("to_patch", toPatch);
    kbApi.matchups(signal, params.toString()).then(data => {
      if (!signal.aborted) setResponse({ filters: applied, data });
    }).catch(err => {
      if (signal.aborted) return;
      if (err instanceof ApiError && (err.status === 401 || err.code === "FORBIDDEN_TEAM")) onAuthError(err);
      setResponse({ filters: applied, error: err instanceof Error ? err.message : "Could not load KB matchups." });
    });
    return () => controller.abort();
  }, [applied, onAuthError, reloadNonce]);

  function switchMode(next: MatchupMode) {
    if (mode !== next) apply({ ...applied, ...emptySlots, mode: next, lane: next === "2v2" ? "BOT_2V2" : "TOP" });
  }

  function setPatches() {
    if (validPatches(bounds.fromPatch, bounds.toPatch) && (bounds.fromPatch !== fromPatch || bounds.toPatch !== toPatch))
      apply({ ...applied, ...bounds }, target);
  }

  function choose(id: string) {
    const next = { ...applied, [target]: id };
    const i = keys.indexOf(target);
    const ordered = [...keys.slice(i + 1), ...keys.slice(0, i)];
    apply(next, ordered.find(k => !next[k]) ?? target);
  }

  const roleLabels = { TOP: "Top", JUNGLE: "Jgl", MIDDLE: "Mid", BOTTOM: "Bot", SUPPORT: "Sup" };
  function slotLabel(key: Slot) {
    if (mode === "1v1") return key === "champion" ? "Champion" : "Opponent";
    return (keys.indexOf(key) < 2 ? "Ally " : "Enemy ") + roleLabels[roleFor(key)];
  }
  const kitSlots = keys.flatMap(key => {
    const champion = findChampion(applied[key]);
    return champion ? [{ key, label: slotLabel(key), champion, role: roleLabels[roleFor(key)] }] : [];
  });

  function champArt(id: string) {
    const found = catalog.find((c) => c.id === id);
    return { name: found?.name ?? id, imageUrl: found?.image_url };
  }

  function handleTestInForge(entry: KbMatchupEntry) {
    const laneRoles = rolesForLane(data?.lane ?? lane);
    const allySlots: ForgeHandoffSlot[] = entry.ally_champions.slice(0, laneRoles.length).map((cid, idx) => ({
      role: laneRoles[idx],
      champion_id: cid,
    }));
    const enemySlots: ForgeHandoffSlot[] = entry.enemy_champions.slice(0, laneRoles.length).map((cid, idx) => ({
      role: laneRoles[idx],
      champion_id: cid,
    }));
    handoffToDraftForge({
      sourceLabel: `${entry.ally_champions.map(cid => champArt(cid).name).join(" + ")} vs ${entry.enemy_champions.map(cid => champArt(cid).name).join(" + ")} (${data?.lane ?? lane})`,
      league,
      fromPatch: applied.fromPatch || data?.horizon.effective_from_patch || "",
      toPatch: applied.toPatch || data?.horizon.to_patch || "",
      allySlots,
      enemySlots,
    });
  }

  const laneOptions = mode === "1v1" ? LANES_1V1 : LANES_2V2;

  return (
    <section className="matchups-panel" aria-label="Matchups 1v1 and 2v2 explorer">
      <section className="panel matchups-controls-card">
        <div className="matchups-header">
          <div className="matchups-mode-toggle" role="group" aria-label="Matchup mode">
            <button
              type="button"
              className={`matchups-seg-btn ${mode === "1v1" ? "is-active" : ""}`}
              aria-pressed={mode === "1v1"}
              onClick={() => switchMode("1v1")}
            >
              1v1 Lane
            </button>
            <button
              type="button"
              className={`matchups-seg-btn ${mode === "2v2" ? "is-active" : ""}`}
              aria-pressed={mode === "2v2"}
              onClick={() => switchMode("2v2")}
            >
              2v2 Duo
            </button>
          </div>

          <div className="matchups-lane-chips kr-role-dock" {...roleDock} role="group" aria-label="Lane selector">
          {laneOptions.map((opt) => {
            const active = lane === opt.id;
            return (
              <button
                key={opt.id}
                type="button"
                className={`matchups-lane-chip ${active ? "is-active" : ""}`}
                title={opt.label}
                aria-label={opt.label}
                aria-pressed={active}
                onClick={() => !active && apply({ ...applied, ...(mode === "2v2" ? emptySlots : {}), lane: opt.id })}
              >
                {rolesForLane(opt.id).map(role => <RoleMark key={role} lane={role} />)}
              </button>
            );
          })}
          </div>
        </div>

        <form className="matchups-filter-form" onSubmit={e => { e.preventDefault(); setPatches(); }}>
          <label>League cohort
            <select value={league} onChange={e => apply({ ...applied, league: e.target.value as LeagueCohort }, target)}>
              {LEAGUES.map(l => <option key={l} value={l}>{l === "ALL_TIER1" ? "All Tier 1" : l}</option>)}
            </select>
          </label>
          <label>From patch
            <input placeholder={data?.horizon.active_reset_patch ?? "All"} value={bounds.fromPatch} onBlur={setPatches}
              onChange={e => setBounds({ ...bounds, fromPatch: e.target.value.trim() })} />
          </label>
          <label>To patch
            <input placeholder="Latest" value={bounds.toPatch} onBlur={setPatches}
              onChange={e => setBounds({ ...bounds, toPatch: e.target.value.trim() })} />
          </label>
          <Button type="submit" variant="secondary">Set range</Button>
          <Button type="button" variant="ghost" onClick={() => apply({ ...applied, ...emptySlots, fromPatch: "", toPatch: "" })}>
            Reset
          </Button>
        </form>
        {!validPatches(bounds.fromPatch, bounds.toPatch) &&
          <span role="alert">Use patch numbers like 26.01 with the earlier patch first.</span>}

        <div className="mu-targets" data-mode={mode}>
          {keys.map(key => {
            const id = applied[key];
            const champion = findChampion(id);
            const label = slotLabel(key);
            return <div className="mu-target" key={key} data-active={target === key}>
              <button type="button" aria-pressed={target === key} aria-label={label}
                onClick={() => { setTarget(key); setSearch(""); }}>
                {id ? <ChampionPortrait compact fallbackLabel="No local portrait" name={champion?.name ?? id} imagePath={champion?.image_url} />
                  : <span className="champ-slot-vacancy" aria-hidden="true" />}
                <span>{label}<strong>{champion?.name ?? (id || (target === key ? "Choose below" : "Open"))}</strong></span>
              </button>
              {id && <button className="mu-clear" type="button" aria-label={"Clear " + label}
                onClick={() => apply({ ...applied, [key]: "" }, key)}><Icon name="close" size={14} /></button>}
            </div>;
          })}
          <div className="mu-actions">
            <Button variant="secondary" disabled={!selected.length} onClick={() => apply({
              ...applied, champion: applied.opponent, allyPartner: applied.opponentPartner,
              opponent: applied.champion, opponentPartner: applied.allyPartner,
            })}>⇄ Swap</Button>
            <Button variant="ghost" disabled={!selected.length} onClick={() => apply({ ...applied, ...emptySlots })}>
              Clear all
            </Button>
          </div>
        </div>
        <div className="mu-toolbar">
          {mode === "2v2" && <div className="matchups-lane-chips kr-role-dock" {...roleDock}
            role="group" aria-label="Champion role">
            {rolesForLane(lane).map(role => (
            <button type="button" className="matchups-lane-chip" key={role} aria-pressed={activeRole === role}
              onClick={() => {
                const offset = keys.indexOf(target) < 2 ? 0 : 2;
                setTarget(keys[offset + rolesForLane(lane).indexOf(role)]);
                setSearch("");
              }}><RoleMark lane={role} />{lanes[role].name}</button>
            ))}
          </div>}
          <input type="search" aria-label="Search all champions" value={search}
            placeholder={"Search " + (catalog.length || "all") + " champions"} onChange={e => setSearch(e.target.value)} />
          {["By presence", "By win rate"].map((label, index) => (
            <button key={label} type="button" className="matchups-lane-chip" disabled={!total}
              aria-pressed={byRate === Boolean(index)} onClick={() => setByRate(Boolean(index))}>{label}</button>
          ))}
          {!!total && !!rare.size && <button type="button" className="matchups-lane-chip"
            aria-pressed={showRare} onClick={() => setShowRare(!showRare)}>
            {showRare ? "Hide" : "Show"} rare flex (+{rare.size})
          </button>}
        </div>
        <div role="status" className="matchups-muted">
          {slotLabel(target)} · {lanes[activeRole].name} · {rows === undefined || loading ? "Checking role sample…"
            : !total ? "Catalog only · no role sample available" : (byRate ? "Smoothed stage win rate" : "Stage presence")}
          {rows === null && !!data?.configured && <Button variant="ghost" onClick={() => setReloadNonce(n => n + 1)}>Retry pool</Button>}
        </div>
        <div className="mu-pool" role="group" aria-label="Champion pool" key={activeRole + byRate + search}>
          {visible.map(id => {
            const champion = names.get(id);
            const row = stats.get(id);
            const name = champion?.name ?? id;
            return <button type="button" key={id} aria-label={"Choose " + name}
              disabled={selected.some(value => (findChampion(value)?.id ?? value) === id)}
              onClick={() => choose(id)} title={row ? name + " · " + gameCount(row.games) : name}>
              <ChampionPortrait compact fallbackLabel="No local portrait" name={name} imagePath={champion?.image_url} />
              <strong>{name}</strong>
              <span>{pendingPool ? "…" : !row ? "No data" : byRate ? <WinRate value={row.shrunk_win_rate} /> : pct(row.presence_rate)}</span>
            </button>;
          })}
          {!visible.length && !pendingPool && !loading && <span>{q ? "No matching champion." : "No champions available."}</span>}
        </div>

        {data && (
          <div className="matchups-provenance" role="status">
            <div className="matchups-badge-row">
              <strong>Tier 1 · {stageCount(data.total_matches)}</strong>
              <span>Stage sample {data.horizon.effective_from_patch ?? "All"} – {data.horizon.to_patch ?? "latest"}</span>
              {data.synthetic && <span className="matchups-badge matchups-badge-warn">Synthetic fixture</span>}
              {!data.configured && <span className="matchups-badge matchups-badge-warn">KB not configured</span>}
              {data.horizon.warnings.map(w => <span key={w}>{words(w)}</span>)}
            </div>
            <details>
              <summary>Source and calculation</summary>
              <p><WinRateNote weight={data.matchups[0]?.prior_weight_m} /></p>
              <p>Lane gold is the average difference at 15 minutes across games with a recorded value.
                SoloQ items and runes are separate from stage results.</p>
              <p>Observed and smoothed win rates use orange from 48% to 52%, shading to red at 45% or less and green at 55% or more.
                Check the sample and interval for uncertainty.</p>
              <p>{data.horizon.active_era_matches} active-era · {data.horizon.pre_reset_matches} pre-reset
                {data.horizon.warnings.length > 0 && " · " + data.horizon.warnings.join(" · ")}</p>
              <p className="matchups-mono-line">{data.source_cohort} · {data.cohort_exclusion_policy} · {data.evidence_basis}</p>
            </details>
          </div>
        )}
      </section>

      {edition && kitSlots.length > 0 && (mode === "1v1"
        ? <KitComparison champions={kitSlots.map(s => s.champion)} build={edition.version} locale={edition.locale} />
        : <DuoKits key={kitSlots.map(s => s.key + ":" + s.champion.id).join("/")} slots={kitSlots} edition={edition} />)}
      {error && (
        <div className="notice" role="alert">
          <div>
            <strong>Matchups query failed</strong>
            <p>{error}</p>
          </div>
          <Button variant="secondary" onClick={() => setReloadNonce((n) => n + 1)}>
            Retry
          </Button>
        </div>
      )}

      {loading && (
        <div className="operation-status" role="status" aria-live="polite">
          <span className="loading-dot" />
          Loading Tier-1 pro matchups…
        </div>
      )}

      {!loading && data && !data.configured && (
        <section className="panel">
          <h3>Local Tier-1 Knowledge Base not configured</h3>
          <p className="matchups-muted">
            Start the backend with <code>--kb-db</code> or <code>RIFT_KB_DB_PATH</code> built via{" "}
            <code>scripts/build_tier1_kb.py</code> to explore 1v1 and 2v2 pro matchups.
          </p>
        </section>
      )}

      {!loading && data && data.configured && (
        <section className="kr-surface-z0 matchups-table-card" aria-label="Matchup table">
          {data.matchups.length === 0 ? (
            <div className="matchups-empty">
              <strong>No matchups recorded for these filters.</strong>
              {unrecognized.length > 0 && <p role="status">Check spelling · {unrecognized.join(", ")} could not be matched to the current catalog.</p>}
              <p className="matchups-muted">
                Check both names or use a catalog ID (for example, K'Sante or KSante). Clear a filter or widen From patch (active reset floor:{" "}
                {data.horizon.active_reset_patch ?? "none"}) to inspect archival Tier-1 matches.
              </p>
            </div>
          ) : (
            <div className="matchups-table-scroll">
              <table className="matchups-table" role="table" aria-label="Matchup results">
                <caption>All results are for the champion or duo on the left. The percentage under wins is the observed win rate.</caption>
                <thead role="rowgroup">
                  <tr role="row">
                    <th role="columnheader" scope="col">Matchup {rolesForLane(data.lane).map(role => <RoleMark lane={role} key={role} />)}</th>
                    <th role="columnheader" scope="col">Wins / games</th>
                    <th role="columnheader" scope="col">Smoothed win rate</th>
                    <th role="columnheader" scope="col">95% range</th>
                    <th role="columnheader" scope="col">Gold gap at 15 min</th>
                    <th role="columnheader" scope="col">Actions</th>
                  </tr>
                </thead>
                <tbody role="rowgroup">
                  {data.matchups.map((entry) => {
                    const rowKey = `${entry.ally_champions.join("+")}::${entry.enemy_champions.join("+")}`;
                    const expanded = expandedKey === rowKey;
                    return (
                      <Fragment key={rowKey}>
                        <tr role="row" className={expanded ? "is-expanded" : ""} onClick={toggleRowDetails}>
                          <td role="cell">
                            <div className="matchups-pair-cell">
                              {[entry.ally_champions, entry.enemy_champions].map((side, index) => (
                                <Fragment key={index}>
                                  {index === 1 && <span className="matchups-vs-tag">vs</span>}
                                  <div className="matchups-side-group">
                                    {side.map(cid => {
                                      const art = champArt(cid);
                                      return (
                                        <span key={cid} className="matchups-champ-chip">
                                          <ChampionPortrait compact name={art.name} imagePath={art.imageUrl}
                                            fallbackLabel="No local portrait" />
                                          <strong>{art.name}</strong>
                                        </span>
                                      );
                                    })}
                                  </div>
                                </Fragment>
                              ))}
                            </div>
                          </td>
                          <td role="cell" className="matchups-stat">
                            <span className="matchups-stat-label" aria-hidden="true">Wins / games</span>
                            <strong className="matchups-fraction">{entry.wins} / {entry.games}</strong>
                            <small className="matchups-sub">
                              <WinRate value={entry.games > 0 ? entry.wins / entry.games : null} />
                            </small>
                            {entry.sparse_support && <span className="matchups-badge matchups-badge-warn">Low sample</span>}
                          </td>
                          <td role="cell" className="matchups-stat">
                            <span className="matchups-stat-label" aria-hidden="true">Smoothed win rate</span>
                            <WinRate value={entry.shrunk_win_rate} pill />
                          </td>
                          <td role="cell" className="matchups-stat">
                            <span className="matchups-stat-label" aria-hidden="true">95% range</span>
                            {entry.wilson_95 ? `${pct(entry.wilson_95[0])} – ${pct(entry.wilson_95[1])}` : "—"}
                          </td>
                          <td role="cell" className="matchups-stat">
                            <span className="matchups-stat-label" aria-hidden="true">Gold gap at 15 min</span>
                            <GoldDelta value={entry.lane_delta_15m_avg} games={entry.lane_delta_15m_n} />
                          </td>
                          <td role="cell">
                            <div className="matchups-row-actions">
                              <button
                                type="button"
                                className="button button-secondary matchups-detail-btn"
                                data-row-toggle aria-controls={`matches-${rowKey}`}
                                aria-expanded={expanded}
                                onClick={() => setExpandedKey(expanded ? null : rowKey)}
                              >
                                {expanded ? "Hide matches" : `Matches (${entry.sample_matches.length})`}
                              </button>
                              <button
                                type="button"
                                className="button button-secondary matchups-forge-btn"
                                onClick={() => handleTestInForge(entry)}
                              >
                                Test in Draft Forge
                              </button>
                            </div>
                          </td>
                        </tr>
                        {expanded && (
                          <tr role="row" className="matchups-detail-row" id={`matches-${rowKey}`}>
                            <td role="cell" colSpan={6}>
                              <div className="matchups-detail-grid">
                                <div className="matchups-samples-box">
                                  <h4>
                                    Sample Tier-1 Pro Matches ({entry.sample_matches.length}) ·{" "}
                                    <span className="matchups-badge matchups-badge-stage">PRO_STAGE</span>
                                  </h4>
                                  {entry.sample_matches.length === 0 ? (
                                    <p className="matchups-muted">No sample matches recorded.</p>
                                  ) : (
                                    <ul className="matchups-sample-list">
                                      {entry.sample_matches.map((m) => (
                                        <li key={m.match_id + "-" + m.ally_side} className="matchups-sample-item">
                                          <div className="matchups-sample-head">
                                            <strong>
                                              {m.blue_team ?? "Blue"} vs {m.red_team ?? "Red"}
                                            </strong>
                                            <span
                                              className={`matchups-badge ${m.win ? "matchups-badge-ok" : "matchups-badge-warn"}`}
                                            >
                                              {entry.ally_champions.map(cid => champArt(cid).name).join(" + ")} · {m.ally_side === "BLUE" ? m.blue_team ?? "Blue" : m.red_team ?? "Red"} · {m.win ? "MAP WIN" : "MAP LOSS"}
                                            </span>
                                            <span className="matchups-mono">
                                              {m.league} · Patch {m.patch_id} · {m.game_date_utc.slice(0, 10)}
                                              {m.lane_delta_15m != null
                                                ? ` · @15m ${m.lane_delta_15m > 0 ? "+" : ""}${m.lane_delta_15m.toFixed(0)}g`
                                                : " · No gold data at 15 min"}
                                            </span>
                                          </div>
                                          <div className="matchups-comps">
                                            <div>
                                              <span className="matchups-comp-label">Ally 5:</span>{" "}
                                              {m.ally_comp.map(cid => champArt(cid).name).join(" · ") || "Unknown"}
                                            </div>
                                            <div>
                                              <span className="matchups-comp-label">Enemy 5:</span>{" "}
                                              {m.enemy_comp.map(cid => champArt(cid).name).join(" · ") || "Unknown"}
                                            </div>
                                          </div>
                                        </li>
                                      ))}
                                    </ul>
                                  )}
                                </div>

                                <div className="matchups-side-cards">
                                  <div className="matchups-honesty-card">
                                    <h4>Telemetry &amp; Field Availability</h4>
                                    <dl className="matchups-avail-dl">
                                      <div>
                                        <dt>5v5 Scoreboard Drafts</dt>
                                        <dd>{data.detail_availability.scoreboard_comp}</dd>
                                      </div>
                                      <div>
                                        <dt>Lane gold difference at 15 min</dt>
                                        <dd>{data.detail_availability.lane_delta_15m}</dd>
                                      </div>
                                      <div>
                                        <dt>Lane gold difference at 7 min</dt>
                                        <dd>{data.detail_availability.lane_delta_7m}</dd>
                                      </div>
                                      <div>
                                        <dt>Pro Stage Builds / Skill Order</dt>
                                        <dd>{data.detail_availability.pro_stage_builds_runes}</dd>
                                      </div>
                                    </dl>
                                  </div>

                                  <div className="matchups-soloq-card" aria-label="Separate Pro SoloQ item and rune reference">
                                    <div className="matchups-soloq-head">
                                      <h4>Pro SoloQ Item &amp; Rune Reference</h4>
                                      <span className="matchups-badge matchups-badge-soloq">PRO_PLAYER_SOLOQ</span>
                                    </div>
                                    <p className="matchups-muted">
                                      Separate cohort (SOLOQ_EARLY_SIGNAL). Never blended into PRO_STAGE win rates.
                                    </p>
                                    {(entry.soloq_reference ?? []).length === 0 ? (
                                      <p className="matchups-muted">
                                        No verified Pro SoloQ item/rune rows for these champions in this patch horizon.
                                      </p>
                                    ) : (
                                      <ul className="matchups-soloq-list">
                                        {(entry.soloq_reference ?? []).map((ref) => (
                                          <li key={ref.champion_id} className="matchups-soloq-item">
                                            <strong>
                                              {champArt(ref.champion_id).name} ({ref.games} SoloQ games)
                                            </strong>
                                            <div className="matchups-mono">
                                              Top items: {ref.top_items.join(", ") || "None"} · Top runes:{" "}
                                              {ref.top_runes.join(", ") || "None"}
                                            </div>
                                          </li>
                                        ))}
                                      </ul>
                                    )}
                                  </div>
                                </div>
                              </div>
                            </td>
                          </tr>
                        )}
                      </Fragment>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}
    </section>
  );
}
