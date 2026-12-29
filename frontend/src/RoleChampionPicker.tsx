// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { useEffect, useRef, useState } from "react";
import type { KbChampion, KbChampionsResponse, LeagueCohort } from "../../contracts/generated/http";
import { kbApi } from "./api";
import { ChampionPortrait } from "./Champion";
import { roleOrder } from "./RoleMark";
import { gameCount } from "./sampleSize";
import { WinRate } from "./WinRate";
import type { ForgeRole } from "./WorkspaceShellContext";
import "./role-champion-picker.css";

export type ChampionOption = { id: string; name: string; image_url?: string | null };
type LaneMeta = Partial<Record<ForgeRole, KbChampion[]>>;

export function byPresence(a: KbChampion, b: KbChampion) {
  return (b.presence_rate ?? -1) - (a.presence_rate ?? -1) || b.bans - a.bans || b.games - a.games;
}

export function byWinRate(a: KbChampion, b: KbChampion) {
  return (b.shrunk_win_rate ?? -1) - (a.shrunk_win_rate ?? -1) || b.games - a.games;
}

export function useLaneMeta(league: LeagueCohort, limit = 12, includeOverall = false) {
  const [reference, setReference] = useState<{
    league: LeagueCohort;
    lanes: LaneMeta;
    synthetic: boolean;
    overall?: KbChampionsResponse;
  }>();
  useEffect(() => {
    setReference(undefined);
    if (!limit) return;
    const controller = new AbortController();
    const { signal } = controller;
    async function load() {
      // An unconfigured KB still supports catalog-only preparation.
      const status = await kbApi.status(signal);
      if (!status.configured || signal.aborted) return;
      const roles: (ForgeRole | "ALL")[] = includeOverall ? [...roleOrder, "ALL"] : roleOrder;
      const results = await Promise.allSettled(roles.map(role =>
        kbApi.champions(signal, new URLSearchParams({ league, role, limit: String(limit) }).toString())));
      if (signal.aborted) return;
      const lanes: LaneMeta = {};
      let overall: KbChampionsResponse | undefined;
      results.forEach((result, index) => {
        if (result.status !== "fulfilled") return;
        const data = result.value;
        const role = roles[index];
        if (data.selected_cohort !== league || data.role !== role || data.synthetic !== status.synthetic ||
            !status.sqlite_sha256 || data.sqlite_sha256 !== status.sqlite_sha256) return;
        if (role === "ALL") {
          // Only the server can aggregate picks across roles without counting shared bans repeatedly.
          if (data.synthetic === false && data.total_matches > 0) overall = data;
          return;
        }
        // The endpoint ranks by games and includes structural-only rows on Day 1.
        lanes[role] = data.champions.filter(c => c.games > 0).sort(byPresence);
      });
      setReference({ league, lanes, synthetic: status.synthetic, overall });
    }
    void load().catch(() => { /* Reference data is optional. Keep catalog and manual entry available. */ });
    return () => controller.abort();
  }, [league, limit, includeOverall]);
  return limit && reference?.league === league ? reference : undefined;
}

export function resolveChampion(options: ChampionOption[], value: string) {
  const q = value.trim().toLowerCase();
  return options.find(c => c.id.toLowerCase() === q || c.name.toLowerCase() === q);
}

type PickerProps = {
  label: string;
  options: ChampionOption[];
  meta?: KbChampion[];
  heading: string;
  bans?: boolean;
  ids?: string[];
  priority?: string[];
  add?: (id: string) => void;
  name?: ForgeRole;
  initial?: string;
};

export function RoleChampionPicker({
  label, options, meta = [], heading, bans = false, ids = [], priority = [], add, name, initial = "",
}: PickerProps) {
  const [value, setValue] = useState(initial);
  const [open, setOpen] = useState(false);
  const [placement, setPlacement] = useState({ above: false, maxHeight: 340 });
  const [byRate, setByRate] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const container = useRef<HTMLDivElement>(null);
  const q = value.trim().toLowerCase();
  const preview = name && resolveChampion(options, value);
  const available = options.filter(c => !ids.includes(c.id));
  if (name) {
    for (const { champion_id: id } of meta) {
      if (!options.some(c => c.id === id)) available.push({ id, name: id });
    }
  }
  const ranked = byRate ? [...meta].sort(byWinRate) : meta;
  const suggested = [...new Set([...priority, ...ranked.map(c => c.champion_id)])];
  const exact = q && resolveChampion(available, value);
  const matches = q ? available.filter(c =>
    c.name.toLowerCase().includes(q) || c.id.toLowerCase().includes(q))
    .sort((a, b) => Number(b === exact) - Number(a === exact)).slice(0, 10) :
    suggested.flatMap(id => available.find(c => c.id === id) ?? []).slice(0, 8);
  const expanded = open && (!!matches.length || (!!q && !name));

  function placeMenu() {
    const field = container.current;
    if (!field) return;
    const box = field.getBoundingClientRect();
    // The phone shell ends above the Copilot dock. The main column can extend past it.
    const main = field.closest(".main-content")?.getBoundingClientRect();
    const shell = field.closest(".app-shell")?.getBoundingClientRect();
    const scale = box.height / field.offsetHeight;
    const above = (box.top - Math.max(0, main?.top ?? 0, shell?.top ?? 0)) / scale;
    const bottom = Math.min(innerHeight, main?.bottom ?? innerHeight, shell?.bottom ?? innerHeight);
    const below = (bottom - box.bottom) / scale;
    const flip = below < 348 && above > below;
    setPlacement({ above: flip, maxHeight: Math.min(340, Math.max(96, (flip ? above : below) - 8)) });
  }
  function show() {
    placeMenu();
    setOpen(true);
  }
  function choose(id: string) {
    add?.(id);
    setValue(name ? id : "");
    input.current?.focus({ preventScroll: true });
    setOpen(false);
  }
  useEffect(() => {
    if (!open) return;
    function outside(event: PointerEvent) {
      if (!container.current?.contains(event.target as Node)) setOpen(false);
    }
    document.addEventListener("pointerdown", outside);
    window.addEventListener("resize", placeMenu);
    return () => {
      document.removeEventListener("pointerdown", outside);
      window.removeEventListener("resize", placeMenu);
    };
  }, [open]);

  return <div className="role-picker" ref={container}
    onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false); }}
    onKeyDown={event => {
      if (event.target instanceof HTMLButtonElement && event.target.matches(".role-picker-option")) {
        if (event.key === "ArrowUp" || event.key === "ArrowDown") {
          event.preventDefault();
          const adjacent = event.key === "ArrowUp" ? event.target.previousElementSibling : event.target.nextElementSibling;
          if (adjacent instanceof HTMLButtonElement) adjacent.focus();
          else if (event.key === "ArrowUp") input.current?.focus();
        }
      }
      if (event.key === "Escape") {
        event.preventDefault();
        if (!name) setValue("");
        input.current?.focus();
        setOpen(false);
      }
    }}>
    <div className="role-picker-field">
      {name && (preview ? <ChampionPortrait name={preview.name} imagePath={preview.image_url} compact fallbackLabel="No art" />
        : <span className="champ-slot-vacancy" aria-hidden="true" />)}
      <input ref={input} type={name ? "text" : "search"} aria-label={label} name={name} maxLength={160}
        placeholder={name ? "Name or ID" : "Find champion"} autoComplete="off" disabled={!name && !options.length}
        value={value} onFocus={show} onClick={show} onChange={event => { setValue(event.target.value); show(); }}
        onKeyDown={event => {
          if (event.key === "ArrowDown") {
            event.preventDefault();
            if (expanded) container.current?.querySelector<HTMLButtonElement>(".role-picker-option")?.focus();
            else show();
          }
          if (event.key === "Enter" && expanded && matches.length && !event.nativeEvent.isComposing) {
            event.preventDefault();
            choose(matches[0].id);
          }
        }} />
      {name && value && <button type="button" className="role-picker-clear" aria-label={"Clear " + label}
        onClick={() => choose("")}>×</button>}
    </div>
    {expanded && <div className={"role-options " + (name ? "book-options" : "clash-options")} data-above={placement.above}
      style={{ maxHeight: placement.maxHeight }}
      role="group" aria-label={label + " results"} onMouseDown={event => event.preventDefault()}>
      {!q && <strong>{heading}</strong>}
      {!q && !bans ?
        <div className="role-picker-sort" role="group" aria-label="Sort suggestions">
          <button type="button" aria-pressed={!byRate} onClick={() => setByRate(false)}>Presence</button>
          <button type="button" aria-pressed={byRate} onClick={() => setByRate(true)}>Win rate</button>
        </div> : null}
      {matches.some(c => meta.some(row => row.champion_id === c.id)) &&
        <small>Smoothed win rate · Pro stage · Non-predictive</small>}
      {matches.map(c => {
        const row = meta.find(r => r.champion_id === c.id);
        return <button type="button" className="role-picker-option" key={c.id} onClick={() => choose(c.id)}>
          <ChampionPortrait name={c.name} imagePath={c.image_url} fallbackLabel="No art" compact />
          <span>{c.name}
            {row && <small>
              <span className="role-picker-record"><WinRate value={row.shrunk_win_rate} /> · {gameCount(row.games)}</span>
              {row.sparse_support && <> <span className="role-sparse">Low sample</span></>}
            </small>}
          </span>
        </button>;
      })}
      {!matches.length && <small role="status">No other matches</small>}
    </div>}
  </div>;
}
