// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { useEffect, useState } from "react";
import type { CatalogPatchDiffResponse, ChampionKitResponse } from "../../contracts/generated/http";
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
