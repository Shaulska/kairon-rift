// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { useEffect, useState } from "react";
import { ChampionPortrait } from "./Champion";
import type { CatalogChampion, CatalogPatchDiffResponse, ChampionKitResponse } from "../../contracts/generated/http";
import { api } from "./api";
import "./champion-kit.css";

const statNames: Record<string, string> = {
  hp: "HP", mp: "Resource pool", movespeed: "Move speed", armor: "Armor", spellblock: "MR",
  attackrange: "Attack range", attackdamage: "Attack damage", attackspeed: "Attack speed",
};

function fieldLabel(field: string) {
  const [stat, spell] = field.split(".");
  if (spell) return stat + " " + spell.replace("_burn", "");
  const base = stat.replace("_per_level", "");
  return (statNames[base] ?? base) + (base === stat ? "" : " per level");
}

function KitContents({ championId }: { championId: string }) {
  const [result, setResult] = useState<ChampionKitResponse | null>(null);
  const [diff, setDiff] = useState<CatalogPatchDiffResponse | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    async function load() {
      const response = await api.championKit(championId, signal);
      if (signal.aborted) return;
      setResult(response);
      if (!response.kit || !response.version) return;
      // Pin the comparison to this exact build even if another edition arrives during the request.
      const changes = await api.catalogPatchDiff({
        champion_id: response.kit.champion_id, to_version: response.version, locale: response.locale,
      }, signal);
      if (!signal.aborted) setDiff(changes);
    }
    load().catch(() => { if (!signal.aborted) setFailed(true); });
    return () => controller.abort();
  }, [championId]);

  if (!result) return <div role="status">{failed ? "Could not read the kit. Reopen to retry." : "Loading abilities…"}</div>;
  if (!result.kit) return <div role="status">Ability kit unavailable in current local cache.</div>;

  const { name, profile, stats, passive, spells } = result.kit;
  const changes = diff?.champions[0]?.changes;
  return (
    <div className="champion-kit">
      <div className="kit-source">
        <strong>{name}</strong> · Data Dragon {result.version} · {result.locale}
        {result.catalog_status === "stale" && " · Stale cache"}
        <div>Base values by rank. Verify the match patch.</div>
      </div>
      <div className="kit-stats">
        <strong>{{ MELEE: "Melee", MID_RANGE: "Mid range", LONG_RANGE: "Long range" }[profile.range_band]}</strong>
        <span>Range {stats.attackrange}</span><span>MS {stats.movespeed}</span><span>HP {stats.hp}</span>
        <span>Armor {stats.armor}</span><span>MR {stats.spellblock}</span><span>Resource · {profile.resource}</span>
      </div>
      {changes && changes.length > 0 && diff?.status === "ready" ? (
        <div className="kit-diff">
          <strong>Patch diff</strong> · {diff.from_version} to {diff.to_version}
          {changes.map(c => {
            const unit = c.category === "SPELL_COOLDOWN" ? "s" : "";
            return <div key={c.field}>{fieldLabel(c.field)} · {c.before}{unit} → <strong>{c.after}{unit}</strong></div>;
          })}
        </div>
      ) : diff?.status === "ready" ? (
        <div>No tracked changes since {diff.from_version}.</div>
      ) : <div role="status">{diff || failed ? "Patch comparison unavailable." : "Checking previous build…"}</div>}
      <div><strong>Passive · {passive.name}</strong> — {passive.description}</div>
      <table aria-label={name + " abilities"}>
        <tbody>
          {spells.map(spell => (
            <tr key={spell.slot}>
              <th scope="row">{spell.slot}</th>
              <td>
                <div className="kit-spell">
                  <strong>{spell.name}</strong>
                  <span>Cooldown {spell.cooldown_burn}s</span>
                  <span>Cost {spell.cost_burn}</span>
                  <span>Range {spell.range_burn}</span>
                </div>
                {spell.description}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ChampionKitCard({ championId, name, draft }: {
  championId: string;
  name?: string;
  draft?: boolean;
}) {
  const [open, setOpen] = useState(false);
  return (
    <details className={draft ? "dw-details kit-disclosure" : "kit-disclosure"}
      onToggle={event => setOpen(event.currentTarget.open)}>
      <summary>{draft ? "Kit & cooldowns" : "Abilities & cooldowns"}{name && " · " + name}</summary>
      {open && <KitContents key={championId} championId={championId} />}
    </details>
  );
}

type KitEdition = { build: string | null; locale: string };

function PatchChanges({ id, build, locale }: KitEdition & { id: string }) {
  const [open, setOpen] = useState(false);
  const [diff, setDiff] = useState<CatalogPatchDiffResponse | null>();
  useEffect(() => {
    if (!open || !build || diff) return;
    const controller = new AbortController();
    const { signal } = controller;
    api.catalogPatchDiff({ champion_id: id, to_version: build, locale }, signal).then(value => {
      if (!signal.aborted) setDiff(value.to_version === build && value.locale === locale ? value : null);
    }).catch(() => { if (!signal.aborted) setDiff(null); });
    return () => controller.abort();
  }, [open, id, build, locale, diff]);
  const changes = diff?.champions.find(c => c.champion_id === id)?.changes;
  return <details className="kit-disclosure" onToggle={e => setOpen(e.currentTarget.open)}>
    <summary>Patch diff</summary>
    {open && (diff === undefined ? "Checking previous build…" : diff?.status !== "ready"
      ? "Patch comparison unavailable." : <>
        <strong>{diff.from_version} → {diff.to_version}</strong>
        {changes?.length ? changes.map(c => <div key={c.field}>
          {fieldLabel(c.field)} · {c.before} → {c.after}
        </div>) : <div>No tracked changes.</div>}
      </>)}
  </details>;
}

const kitRows = ["Champion", "Base profile", "Passive", "Q", "W", "E", "R · Ultimate", "Patch history"];

function KitColumn({ champion, build, locale }: KitEdition & { champion: CatalogChampion }) {
  const [result, setResult] = useState<ChampionKitResponse | null>();
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    api.championKit(champion.id, signal).then(value => {
      if (!signal.aborted) setResult(value);
    }).catch(() => { if (!signal.aborted) setResult(null); });
    return () => controller.abort();
  }, [champion.id, attempt]);
  const mismatch = result && (result.version !== build || result.locale !== locale ||
    (result.kit && result.kit.champion_id !== champion.id));
  const kit = !mismatch && build ? result?.kit : null;
  const stats = kit?.stats;
  return <div className="kit-column" role="group" aria-label={champion.name}>
    <div className="kit-heading">
      <ChampionPortrait compact fallbackLabel="No local portrait" name={champion.name} imagePath={champion.image_url} />
      <div><strong>{champion.name}</strong>
        {kit && <div>{build} · {locale} · {result?.catalog_status}</div>}
      </div>
    </div>
    {result === undefined ? <div role="status" className="kit-skeleton">Loading abilities…</div>
      : !kit || !stats ? <div role="status">
        {mismatch ? "Catalog build or locale changed. Refresh to compare." :
          result ? "Kit unavailable in this local edition." : "Could not load this kit."}
        <button className="button button-secondary" type="button" onClick={() => {
          setResult(undefined); setAttempt(n => n + 1);
        }}>Retry</button>
      </div> : <>
        <div className="kit-profile">
          <strong>Attack range {stats.attackrange} · {stats.attackrange <= 300 ? "Melee"
            : stats.attackrange >= 525 ? "Long" : "Mid"}</strong>
          <span>Move speed {stats.movespeed}</span>
          <span>HP {stats.hp} · Armor {stats.armor} · MR {stats.spellblock}</span>
        </div>
        <div><strong>{kit.passive.name}</strong>{kit.passive.description}</div>
        {kit.spells.map(spell => (
          <div key={spell.slot} data-spell={spell.slot}>
            <strong>{spell.name}</strong>
            <div className="kit-vector">Cooldown {spell.cooldown_burn}s · Range {spell.range_burn}</div>
            {spell.description}
          </div>
        ))}
        <PatchChanges id={champion.id} build={build} locale={locale} />
      </>}
  </div>;
}

export function KitComparison({ champions, build, locale }: KitEdition & { champions: CatalogChampion[] }) {
  const sides = [...new Map(champions.map(c => [c.id, c])).values()].slice(0, 2);
  return <section className="kit-compare kr-surface-z0" aria-label="Champion kit comparison">
    <h3>{sides.length > 1 ? "Abilities & Cooldowns Comparison" : "Abilities & Cooldowns"}</h3>
    <p>Data Dragon · Base seconds by rank. Check the match patch and ability haste.</p>
    <div className="kit-matrix" data-sides={sides.length}>
      <div className="kit-labels">{kitRows.map(row => <strong key={row}>{row}</strong>)}</div>
      {sides.map(champion => <KitColumn key={[champion.id, build, locale].join("/")}
        champion={champion} build={build} locale={locale} />)}
    </div>
  </section>;
}
