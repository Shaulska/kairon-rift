// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { useEffect, useState } from "react";
import { ChampionPortrait, useCatalogLookup } from "./Champion";
import type {
  CatalogChampion, CatalogPatchDiffResponse, ChampionKitResponse, ChampionKitView, ChampionSpellView,
} from "../../contracts/generated/http";
import { api } from "./api";
import "./champion-kit.css";

const statNames: Record<string, string> = {
  hp: "HP", mp: "Mana", movespeed: "Move speed", armor: "Armor", spellblock: "MR",
  attackrange: "Attack range", attackdamage: "Attack damage", attackspeed: "Attack speed",
};

export function fieldLabel(field: string) {
  const [stat, spell] = field.split(".");
  if (spell) return stat + " " + spell.replace("_burn", "");
  const base = stat.replace("_per_level", "");
  return (statNames[base] ?? base.replaceAll("_", " ")) + (base === stat ? "" : " per level");
}

function formatSpellReach(rangeBurn = "") {
  const valid = rangeBurn.split("/").every(value =>
    /^\d+(?:\.\d+)?$/.test(value.trim()) && Number(value) > 25 && Number(value) < 25000);
  return valid ? "Range " + rangeBurn : "Reach unverified";
}

type KitEdition = { build: string | null; locale: string };

// Callers key the inspection by champion and catalog edition, including a change of pair.
function useKit(id?: string, edition?: KitEdition) {
  const [result, setResult] = useState<ChampionKitResponse | null>();
  const [diff, setDiff] = useState<CatalogPatchDiffResponse | null>();
  const [attempt, setAttempt] = useState(0);
  const [diffAttempt, setDiffAttempt] = useState(0);
  useEffect(() => {
    if (!id) return;
    const controller = new AbortController();
    const { signal } = controller;
    api.championKit(id, signal).then(value => {
      if (!signal.aborted) setResult(value);
    }).catch(() => { if (!signal.aborted) setResult(null); });
    return () => controller.abort();
  }, [id, attempt]);

  const mismatch = result && ((edition && (result.version !== edition.build || result.locale !== edition.locale))
    || (result.kit && result.kit.champion_id !== id));
  const kit = !mismatch && result?.version ? result.kit : null;
  useEffect(() => {
    if (!kit || !result?.version) return;
    const controller = new AbortController();
    const { signal } = controller;
    api.catalogPatchDiff({
      champion_id: kit.champion_id, to_version: result.version, locale: result.locale,
    }, signal).then(value => {
      if (!signal.aborted) setDiff(value);
    }).catch(() => { if (!signal.aborted) setDiff(null); });
    return () => controller.abort();
  }, [kit, result, diffAttempt]);

  // The champion-scoped endpoint omits unchanged champions and rejects missing predecessors.
  const comparable = diff?.status === "ready" && diff.to_version === result?.version &&
    diff.locale === result?.locale && diff.from_version && diff.from_version !== diff.to_version &&
    diff.champions.every(c => c.champion_id === id);
  const changes = comparable ? diff.champions[0]?.changes ?? [] : undefined;
  const retryKit = () => { setResult(undefined); setAttempt(n => n + 1); };
  const retryDiff = () => { setDiff(undefined); setDiffAttempt(n => n + 1); };
  return { kit, result, mismatch, diff, changes, retryKit, retryDiff };
}

type Inspection = ReturnType<typeof useKit>;

function PatchChanges({ diff, changes, retryDiff }: Inspection) {
  return <div className="kit-diff" data-changed={Boolean(changes?.length)} role="status">
    {diff === undefined ? "Checking previous build…" : !diff || !changes ? <>
      Comparison unavailable
      {diff === null && <button type="button" className="button button-secondary" onClick={retryDiff}>Retry</button>}
    </> : <>
      <strong>{changes.length ? "Patch changes" : "No tracked changes"}</strong> · Kit build {diff.from_version} → {diff.to_version}
      {changes.map(c => <div key={c.field}>
        {fieldLabel(c.field)} · {c.before} → <strong>{c.after}{c.category === "SPELL_COOLDOWN" && " s"}</strong>
      </div>)}
    </>}
  </div>;
}

function AbilitySlot({ slot, imageUrl }: { slot: string; imageUrl?: string | null }) {
  const [failed, setFailed] = useState<string>();
  const local = imageUrl && imageUrl !== failed &&
    /^\/v1\/catalog\/images\/spells\/\d+\.\d+\.\d+\/[A-Za-z0-9][A-Za-z0-9_-]{0,95}\.png$/.test(imageUrl);
  return <span className="kit-symbol">
    <span className="kit-slot">{slot}</span>
    {local && <img className="kit-icon" src={imageUrl} alt="" width={32} height={32}
      loading="lazy" onError={() => setFailed(imageUrl)} />}
  </span>;
}

function Spell({ spell, changed }: { spell: ChampionSpellView; changed: boolean }) {
  return <div className="kit-spell">
    <strong>{spell.name}</strong>
    {changed && <span className="kit-changed">Changed</span>}
    <span className="kit-vector"><span className="sr-only">Cooldown </span>{spell.cooldown_burn} s · {formatSpellReach(spell.range_burn)}</span>
  </div>;
}

function FullText({ kits, activeId }: { kits: ChampionKitView[]; activeId?: string }) {
  if (!kits.length) return null;
  return <details className="kit-full-text">
    <summary>Show full ability text</summary>
    {kits.map(kit => <section key={kit.champion_id} data-current={!activeId || activeId === kit.champion_id}>
      <h4>{kit.name} · Data Dragon · {kit.profile.resource}</h4>
      <p><strong>P · {kit.passive.name}</strong> — {kit.passive.description}</p>
      {kit.spells.map(spell => <p key={spell.slot}>
        <strong>{spell.slot} · {spell.name}</strong> — {spell.description}
        <span>Cost {spell.cost_burn} · Range (raw): {spell.range_burn}</span>
      </p>)}
    </section>)}
  </details>;
}

const caveat = "Data Dragon · Base seconds by rank. Check the match patch and ability haste.";
const kitRows = ["Champion", "Patch changes", "Base profile", "Passive", "Q", "W", "E", "R · Ultimate"];

function KitColumn({ inspection, champion, imagePath, current }: {
  inspection: Inspection; champion?: CatalogChampion; imagePath?: string; current?: boolean;
}) {
  const { kit, result, mismatch, changes, retryKit } = inspection;
  const name = champion?.name ?? kit?.name;
  const stats = kit?.stats;
  const spellInfo = (spell: ChampionSpellView) =>
    <Spell spell={spell} changed={!!changes?.some(c => c.field.startsWith(spell.slot + "."))} />;
  return <div className={champion ? "kit-column" : "champion-kit"} role="group" aria-label={name} data-current={current}>
    {name && <div className="kit-heading">
      <ChampionPortrait compact fallbackLabel="No local portrait" name={name} imagePath={champion?.image_url ?? imagePath} />
      <div><strong>{name}</strong>
        {kit && <div>Kit build {result?.version} · {result?.locale} · {result?.catalog_status}</div>}
      </div>
    </div>}
    {result === undefined ? <div role="status" className="kit-skeleton">Loading abilities…</div>
      : !kit || !stats ? <div role="status">
        {mismatch ? "Catalog build or locale changed. Refresh to compare." :
          result ? "Kit unavailable in this local edition." : "Could not load this kit."}
        <button className="button button-secondary" type="button" onClick={retryKit}>Retry</button>
      </div> : <>
        <PatchChanges {...inspection} />
        <div className="kit-profile">
          <strong>{{ MELEE: "Melee", MID_RANGE: "Mid range", LONG_RANGE: "Long range" }[kit.profile.range_band]}</strong>
          {" · "}Attack range {stats.attackrange} · MS {stats.movespeed} · HP {stats.hp} · Armor {stats.armor} · MR {stats.spellblock}
        </div>
        <div className="kit-ability"><AbilitySlot slot="P" imageUrl={kit.passive.image_url} /><strong>{kit.passive.name}</strong></div>
        {champion ? kit.spells.map(spell => (
          <div className="kit-ability" key={spell.slot} data-spell={spell.slot}>
            <AbilitySlot slot={spell.slot} imageUrl={spell.image_url} />
            {spellInfo(spell)}
          </div>
        )) : <table aria-label={name + " abilities"}>
          <tbody>{kit.spells.map(spell => (
            <tr key={spell.slot} data-spell={spell.slot}>
              <th scope="row"><AbilitySlot slot={spell.slot} imageUrl={spell.image_url} /></th>
              <td>{spellInfo(spell)}</td>
            </tr>
          ))}</tbody>
        </table>}
        {!champion && <FullText kits={[kit]} />}
      </>}
  </div>;
}

function KitContents({ championId }: { championId: string }) {
  const inspection = useKit(championId);
  const { images } = useCatalogLookup(true);
  return <>
    <p>{caveat}</p>
    <KitColumn inspection={inspection} imagePath={images[championId]} />
  </>;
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

type ComparisonProps = KitEdition & { champions: CatalogChampion[] };

export function KitComparison({ champions, build, locale }: ComparisonProps) {
  const sides = [...new Map(champions.map(c => [c.id, c])).values()].slice(0, 2);
  return <KitPair key={[build, locale, ...sides.map(c => c.id)].join("/")}
    champions={sides} build={build} locale={locale} />;
}

function KitPair({ champions, ...edition }: ComparisonProps) {
  const first = useKit(champions[0]?.id, edition);
  const second = useKit(champions[1]?.id, edition);
  const [active, setActive] = useState(0);
  const sides = [first, second];
  return <section className="kit-compare kr-surface-z0" aria-label="Champion kit comparison">
    <h3>{champions.length > 1 ? "Abilities & Cooldowns Comparison" : "Abilities & Cooldowns"}</h3>
    <p>{caveat}</p>
    {champions.length > 1 && <div className="kit-switch" role="group" aria-label="Show champion">
      {champions.map((c, i) => <button key={c.id} type="button" aria-pressed={i === active}
        onClick={() => setActive(i)}>{c.name}</button>)}
    </div>}
    <div className="kit-matrix" data-sides={champions.length}>
      <div className="kit-labels">{kitRows.map(row => <strong key={row}>{row}</strong>)}</div>
      {champions.map((champion, i) => <KitColumn key={champion.id} champion={champion} inspection={sides[i]} current={active === i} />)}
    </div>
    <FullText activeId={champions[active]?.id} kits={sides.flatMap(side => side.kit ?? [])} />
  </section>;
}
