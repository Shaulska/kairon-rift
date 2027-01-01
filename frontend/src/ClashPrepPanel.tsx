// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { useEffect, useState } from "react";
import type {
  AuthStatusResponse, RiotClashLinkView, CatalogView, ClashChampionEntry as Pick, ClashPoolEvaluateResponse as Result,
  ClashPoolEvaluateRequest as Request, ClashRolePoolInput, ClashProReference,
} from "../../contracts/generated/http";
import { ApiError, requestData } from "./api";
import { ChampionPortrait, useCatalogPortraits } from "./Champion";
import { Icon } from "./Icons";
import { lanes, RoleMark, roleOrder } from "./RoleMark";
import { byPresence, RoleChampionPicker, useLaneMeta } from "./RoleChampionPicker";
import { RiotClashSync } from "./RiotClashSync";
import { gameCount } from "./sampleSize";
import { readStorage, writeStorage } from "./storage";
import { WinRate, WinRateNote } from "./WinRate";
import { useDisplayedSubject, useWorkspaceShell, type ForgeRole } from "./WorkspaceShellContext";
import { Button, words } from "./WorkspaceUi";
import "./clash-prep.css";

const storageKey = "kairon-rift.clash-prep.v1";
const formats = {
  CLASH_3_STANDARD: "Clash Bracket · 3 Games · Standard",
  AMATEUR_BO3_STANDARD: "Amateur BO3 · Standard",
  AMATEUR_BO3_FEARLESS: "Amateur BO3 · Fearless",
};
const tiers = ["SIGNATURE", "COMFORT", "PRACTICING"] as const;
const cohorts = ["ALL_TIER1", "LCK", "LPL", "LEC", "LCP", "LCS"] as const;
const example = [
  ["Rowan", "Ornn", "Gnar", "Poppy"],
  ["Mika", "Vi", "Sejuani", "Poppy"],
  ["Cleo", "Ahri", "Orianna", "Syndra"],
  ["Kai", "Jinx", "Ashe", "Jhin"],
  ["Sol", "Rakan", "Nautilus", "Lulu"],
];
type Pool = { role: ForgeRole; player_label: string; champions: Pick[] };
type Squad = {
  team_name: string;
  format: Result["format"];
  league: typeof cohorts[number];
  roster: Pool[];
  planned_bans: string[];
  enemy_target_bans: string[];
  sample: boolean;
};

function squad(sample = false): Squad {
  return {
    sample, team_name: sample ? "Glacier Five" : "My 5-Stack", format: "CLASH_3_STANDARD",
    league: "ALL_TIER1", planned_bans: [], enemy_target_bans: [],
    roster: roleOrder.map((role, i) => ({
      role, player_label: sample ? example[i][0] : "",
      champions: sample ? example[i].slice(1).map((champion_id, index) => ({
        champion_id, tier: index === 0 ? "SIGNATURE" : role === "BOTTOM" && index === 2 ? "PRACTICING" : "COMFORT",
      })) : [],
    })),
  };
}

function restore(): Squad {
  const idsValid = (ids: string[], limit: number) => Array.isArray(ids) && ids.length <= limit &&
    ids.every(id => typeof id === "string" && /^[A-Za-z0-9][A-Za-z0-9._:-]{0,159}$/.test(id)) &&
    new Set(ids).size === ids.length;
  try {
    const data: Squad = JSON.parse(readStorage("localStorage", storageKey) ?? "null");
    if (data && typeof data.sample === "boolean" && typeof data.format === "string" && Object.hasOwn(formats, data.format) && cohorts.includes(data.league) &&
        typeof data.team_name === "string" && data.team_name.length <= 80 &&
        idsValid(data.planned_bans, 10) && idsValid(data.enemy_target_bans, 5) &&
        data.roster.length === 5 && data.roster.every((row, i) =>
          row.role === roleOrder[i] && typeof row.player_label === "string" && row.player_label.length <= 64 &&
          idsValid(row.champions.map(c => c.champion_id), 12) && row.champions.every(c => c.tier && tiers.includes(c.tier)))) {
      return data;
    }
  } catch { /* A partial browser save cannot supply a valid roster. */ }
  return squad();
}

const percent = (n: number | null) => n === null ? "—" : (100 * n).toFixed(1) + "%";
function Reference({ row }: { row: ClashProReference }) {
  return <details className="clash-reference">
    <summary><WinRate value={row.shrunk_win_rate} /> · {gameCount(row.games)}</summary>
    <p>95% range {percent(row.ci_low)} – {percent(row.ci_high)} · Presence {percent(row.presence_rate)}</p>
  </details>;
}

function briefText(result: Result, team: Squad, name: (id: string) => string, linked: boolean) {
  const names = (ids: string[]) => ids.map(name).join(", ") || "—";
  const clean = (value: string) => value.replace(/[\r\n*_~`@]/g, " ").trim();
  return [
    "**" + clean(team.team_name) + " · " + formats[team.format] + "**" + (team.sample ? " · INTERACTIVE_SAMPLE" : ""),
    ...result.player_briefs.map((b, i) => "**" + lanes[b.role].name + " · " + (clean(team.roster[i].player_label) || "Open") +
      "** · Priority " + names(b.priority_picks) + " · Backup " + names(b.backup_picks) + "\nBan alert · " + b.ban_risk_note +
      " Remaining " + names(result.roles[i].target_ban_survivors)),
    "**Draft checklist**",
    "Target bans · " + (team.enemy_target_bans.length ? names(team.enemy_target_bans) : "Top two ready picks per role, tested separately"),
    ...result.draft_checklist.map(item => "- " + item),
    (linked ? "Includes an own-team Riot sample" : "Manual preparation") + " · Non-predictive" +
      (result.reference_scope.synthetic ? " · Fictional stage evidence" : ""),
  ].join("\n");
}

export default function ClashPrepPanel({ auth, onAuthError }: {
  auth: AuthStatusResponse | null; onAuthError: (error: unknown) => void;
}) {
  const { handoffToDraftForge } = useWorkspaceShell();
  const [team, setTeam] = useState(restore);
  const reference = useLaneMeta(team.league);
  const [draftId, setDraftId] = useState(0);
  const [catalog, setCatalog] = useState<CatalogView | null>();
  const images = useCatalogPortraits(true, setCatalog);
  const [answer, setAnswer] = useState<{ key: string; data?: Result; error?: string }>();
  const [retry, setRetry] = useState(0);
  const [copy, setCopy] = useState("");
  const [saved, setSaved] = useState(false);
  // Team data is a transient overlay. Never serialize it into the shared browser draft.
  const [links, setLinks] = useState<RiotClashLinkView[]>([]);
  const [excluded, setExcluded] = useState<string[]>([]);
  const roster = team.roster.map(pool => {
    const link = team.sample ? undefined : links.find(l => l.role === pool.role);
    const manual = pool.champions;
    const imported = link?.summary.champions.filter(p => !manual.some(m => m.champion_id === p.champion_id) &&
      !excluded.includes(link.link_id + p.champion_id)) ?? [];
    const champions = [...manual, ...imported].slice(0, 12);
    return { ...pool, champions, link, manual, omitted: manual.length + imported.length - champions.length };
  });
  const options = catalog?.champions ?? [];
  const readyIds = roster.flatMap(pool => pool.champions
    .filter(c => c.tier === "SIGNATURE" || c.tier === "COMFORT").map(c => c.champion_id));
  const banPriority = Object.values(reference?.lanes ?? {}).flat().sort(byPresence).map(c => c.champion_id);
  // Only the picks and constraints enter the stateless evaluator.
  const request: Request = {
    format: team.format, league: team.league,
    roster: roster.map(({ role, champions }) => ({
      role, champions: champions.map(({ champion_id, tier }) => ({ champion_id, tier })) as ClashRolePoolInput["champions"],
    })) as Request["roster"],
    planned_bans: team.planned_bans as Request["planned_bans"],
    enemy_target_bans: team.enemy_target_bans as Request["enemy_target_bans"],
  };
  const key = JSON.stringify(request);
  const current = answer?.key === key ? answer : undefined;
  const result = current?.data;
  useDisplayedSubject({ view: "clash", subject: {}, evaluation: result ? key : "pending" });
  const started = roster.filter(row => row.champions.length).length;
  const populated = started > 0;
  const name = (id: string) => catalog?.champions.find(c => c.id === id)?.name ?? id;
  const brief = result ? briefText(result, team, name, roster.some(r => r.champions.length > r.manual.length)) : "";
  useEffect(() => {
    const serialized = JSON.stringify(team);
    writeStorage("localStorage", storageKey, serialized);
    setSaved(readStorage("localStorage", storageKey) === serialized);
    setCopy("");
  }, [team]);
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    const timer = setTimeout(async () => {
      try {
        const data: Result = await requestData("/v1/clash/pool-evaluate", JSON.parse(key), signal);
        if (!signal.aborted) setAnswer({ key, data });
      } catch (error) {
        if (signal.aborted) return;
        if (error instanceof ApiError && error.status === 401) onAuthError(error);
        setAnswer({ key, error: error instanceof Error ? error.message : "Could not check squad." });
      }
    }, 320);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [key, retry, onAuthError]);

  function startOver(sample = false) {
    setExcluded([]);
    setTeam(squad(sample));
    setDraftId(n => n + 1);
  }
  const edit = (patch: Partial<Squad>) => setTeam({ ...team, ...patch });
  function change(role: ForgeRole, patch: Partial<Pool>) {
    edit({ roster: team.roster.map(row => row.role === role ? { ...row, ...patch } : row) });
  }
  function portrait(id: string) {
    return <ChampionPortrait name={name(id)} imagePath={images[id]} fallbackLabel="No portrait" compact />;
  }
  const report = result?.structural_passport;
  const scope = result?.reference_scope;
  const complete = result?.primary_comp.length === 5;
  return <section key={draftId} className="clash-prep" aria-label="Clash squad preparation">
    <div className="clash-toolbar">
      <label>Squad name<input value={team.team_name} maxLength={80} onChange={e => edit({ team_name: e.target.value })} /></label>
      <label>Format<select aria-label="Format" value={team.format} onChange={e => edit({ format: e.target.value as Squad["format"] })}>
        {Object.entries(formats).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select></label>
      <label>Pro reference<select value={team.league} onChange={e => edit({ league: e.target.value as Squad["league"] })}>
        {cohorts.map(c => <option key={c} value={c}>{c === "ALL_TIER1" ? "All Tier-1" : c}</option>)}
      </select></label>
      <Button variant={populated ? "secondary" : "primary"} onClick={() => startOver(true)}>Load sample Clash 5-stack</Button>
      <Button variant="ghost" onClick={() => startOver()}>Reset</Button>
    </div>
    <p>Manual preparation works without Riot Sign On (RSO).</p>
    <RiotClashSync auth={auth} sample={team.sample} links={links} setLinks={setLinks} onAuthError={onAuthError} />
    <div className="clash-row">
      <h2>Role pools</h2>
      {team.sample && <strong className="clash-tag">INTERACTIVE_SAMPLE</strong>}
      <span>{saved ? "Manual picks saved in this browser" : "Storage unavailable · Keep this tab open"} · Manual labels stay local</span>
      {result && populated && <a href="#clash-readout">Review comp &amp; brief</a>}
    </div>
    <p role="status">{!populated
      ? team.format === "AMATEUR_BO3_FEARLESS" ? "Add 5 ready picks per role for BO3 Fearless." : "Add 3 ready picks per role to evaluate."
      : <>{started < roster.length && `Squad incomplete · ${started}/${roster.length} roles started. `}
        Signature and comfort picks count as ready. Practicing picks stay out of the draft.</>}</p>
    {catalog === undefined ? <p role="status">Loading champion catalog…</p> : !catalog?.champions.length ?
      <p role="status">Local portraits and champion search are unavailable. You can still test the sample.</p> : null}
    {current?.error && <div role="alert">{current.error} <Button variant="secondary" onClick={() => {
      setAnswer(undefined); setRetry(n => n + 1);
    }}>Retry evaluation</Button></div>}
    <div className="clash-row">
      <strong className="clash-tag">Pro reference · Composition forecast unavailable</strong>
      {scope && <span>{scope.synthetic ? "Fictional stage fixture · " : ""}
        {result?.pool_basis === "KB_EDITION" ? gameCount(scope.total_matches) + " in scope" : "No stage source configured"}</span>}
    </div>
    <div className="clash-pools">
      {roster.map(({ role, player_label, champions, link, manual, omitted }) => {
        const row = result?.roles.find(r => r.role === role);
        const lane = lanes[role].name;
        const meta = reference?.lanes[role]?.filter(c => options.some(option => option.id === c.champion_id));
        const add = (id: string) => change(role, { champions: [...manual, { champion_id: id, tier: "COMFORT" }] });
        return <section className="clash-lane kr-surface-z0" key={role} aria-label={lane + " pool"}>
          <h3><RoleMark lane={role} size={22} /> <span>{lane}</span>
            {row && champions.length > 0 && <span className="clash-count">{row.ready_count}/{row.required_depth} ready</span>}
          </h3>
          <span className="clash-risk" data-risk={champions.length ? row?.status : "EMPTY"}>
            {!champions.length ? "Not started" : row ? words(row.status) : current?.error ? "Unchecked" : "Checking…"}
          </span>
          {link && <strong>{link.riot_id_display}</strong>}
          <input aria-label={lane + " player"} placeholder={link ? "Manual label for brief" : "Player name"} value={player_label} maxLength={64}
            onChange={e => change(role, { player_label: e.target.value })} />
          {!champions.length && (meta?.length ?
            <div className="clash-empty clash-starters" aria-label={lane + " pro meta"}>
              {meta.slice(0, 4).map(({ champion_id: id }) =>
                <button type="button" key={id} aria-label={"Add " + name(id) + " to " + lane} onClick={() => add(id)}>
                  {portrait(id)} {"+\u00A0" + name(id)}
                </button>)}
            </div> :
            <div className="clash-empty"><span className="champ-slot-vacancy" /> Add a first pick</div>)}
          {champions.map(({ champion_id: id, tier }) => {
            const synced = link?.summary.champions.find(p => p.champion_id === id);
            const imported = synced && !manual.some(p => p.champion_id === id);
            const ref = row?.pro_reference.find(c => c.champion_id === id);
            return <div className="clash-pick" key={id}>
              {portrait(id)}
              <div><strong>{name(id)}</strong>
                {imported ? <p>{words(tier ?? "PRACTICING")}</p> : <select value={tier} aria-label={lane + " " + name(id) + " tier"}
                  onChange={e => change(role, { champions: manual.map(c => c.champion_id === id ?
                    { ...c, tier: e.target.value as Pick["tier"] } : c) })}>
                  {tiers.map(t => <option key={t} value={t}>{words(t)}</option>)}
                </select>}
              </div>
              <button className="clash-remove" type="button" aria-label={"Remove " + name(id) + " from " + lane}
                onClick={() => {
                  if (synced && link) setExcluded([...excluded, link.link_id + id]);
                  if (!imported) change(role, { champions: manual.filter(c => c.champion_id !== id) });
                }}>
                <Icon name="close" size={14} />
              </button>
              {link && <small>{!imported && "Manual"}{synced && <>
                {!imported && " · "}Riot 30d + Mastery · {gameCount(synced.recent_games)} · Level {synced.mastery_level ?? "unknown"}
              </>}</small>}
              {ref && <Reference row={ref} />}
            </div>;
          })}
          {omitted > 0 && <small>{omitted} more Riot picks outside the 12-pick limit.</small>}
          {link && excluded.some(k => k.startsWith(link.link_id)) && <Button variant="ghost"
            onClick={() => setExcluded(excluded.filter(k => !k.startsWith(link.link_id)))}>Restore hidden Riot picks</Button>}
          {champions.length >= 12 ? <small>12 selected · Remove one to add another.</small> :
            <RoleChampionPicker label={"Add " + lane + " champion"} heading={lane + " pro meta"}
              options={options} ids={champions.map(c => c.champion_id)} meta={meta} add={add} />}
          {row && champions.length > 0 && <p className="clash-survivors">
            <strong>{row.target_ban_survivors.length} left</strong> after target bans
            <br />{row.target_ban_survivors.map(name).join(", ") || "No ready fallback"}
          </p>}
        </section>;
      })}
    </div>
    <details className="clash-bans">
      <summary>Ban rehearsal · {team.enemy_target_bans.length ? team.enemy_target_bans.map(name).join(", ") : "Test the top two ready picks in each role separately"}</summary>
      {(["enemy_target_bans", "planned_bans"] as const).map(field => {
        const planned = field === "planned_bans";
        const label = planned ? "Our planned bans" : "Enemy target bans";
        const limit = planned ? 10 : 5;
        return <div key={field} className="clash-row"><strong>{label}</strong>
          {team[field].length >= limit ? <small>{limit} selected · Remove one to add another.</small> :
            <RoleChampionPicker label={label} heading={planned ? "High presence across roles" : "Ready picks first"}
              bans options={options} ids={team[field]} priority={planned ? banPriority : [...readyIds, ...banPriority]}
              add={id => edit({ [field]: [...team[field], id] })} />}
          {team[field].map(id => <Button key={id} variant="secondary" icon="close"
            onClick={() => edit({ [field]: team[field].filter(c => c !== id) })}>{name(id)}</Button>)}
        </div>;
      })}
      <p>Primary picks exclude our bans. Joint coverage excludes both teams’ selected bans.</p>
    </details>
    {result && populated && report && <section className="clash-readout kr-surface-z0" id="clash-readout" tabIndex={-1} aria-label="Squad readiness">
      <div>
        <h2>Primary comp · {report.evaluated_slots}/5</h2>
        {result.format === "AMATEUR_BO3_FEARLESS" && <p>Fearless coverage · {result.maps_covered}/3 maps
          after bans. Enemy picks can further reduce availability across maps.</p>}
        <p>Squad · {words(result.squad_status)} · {result.max_distinct_fill}/5 distinct picks after both teams’ bans.
          {!!result.deficient_roles.length && <> Add a ready alternative for {result.deficient_roles.map(r => lanes[r].name).join(" / ")}.</>}
        </p>
        <div className="clash-row">
          {result.primary_comp.map(slot => <span className="clash-primary" key={slot.role}>
            {portrait(slot.champion_id)} {name(slot.champion_id)}
          </span>)}
        </div>
        {!complete && <p>Fill each role with a distinct ready pick outside your planned bans to open Forge.</p>}
        {result.flex_collisions.map(c => <p key={c.champion_id}>
          <strong className="clash-collision">{c.at_risk_roles.length ? "Flex collision" : "Flex option"} · {portrait(c.champion_id)} {name(c.champion_id)}</strong>
          {" · "}{c.roles.map(r => lanes[r].name).join(" / ")}
          {c.at_risk_roles.map(role => {
            const covers = roster.find(pool => pool.role === role)?.champions.filter(pick =>
              (pick.tier === "SIGNATURE" || pick.tier === "COMFORT") && pick.champion_id !== c.champion_id &&
              !team.planned_bans.includes(pick.champion_id) && !team.enemy_target_bans.includes(pick.champion_id) &&
              !result.primary_comp.some(slot => slot.role !== role && slot.champion_id === pick.champion_id));
            return <span className="clash-cover" key={role}>
              {lanes[role].name} falls below depth if {name(c.champion_id)} is banned.{" "}
              {covers?.length ? "Ready cover · " + covers.map(pick => name(pick.champion_id)).join(", ")
                : "No free ready cover. Add a comfort pick or revise the other roles."}
            </span>;
          })}
        </p>)}
        {!!result.unresolved_champions.length && <p>Unverified IDs · {result.unresolved_champions.join(", ")}</p>}
        <details><summary>5-role brief &amp; draft checklist</summary><pre>{brief}</pre></details>
      </div>
      <div>
        <h2>Structural passport</h2>
        <p>{report.structural_coverage_count} profiles · Data Dragon {report.ddragon_build ?? "unavailable"}</p>
        {report.damage_ad_avg_pct === null ? <p>AD / AP split unknown</p> : <>
          <strong>AD {report.damage_ad_avg_pct.toFixed(0)}% · AP {report.damage_ap_avg_pct?.toFixed(0)}%</strong>
          <div className="clash-split" aria-hidden="true"><span style={{ width: report.damage_ad_avg_pct + "%" }} /></div>
          <small>Engage and Peel use the highest 0–1 score on the team. Defense and class tags only. Check actual abilities.</small>
          <p>Engage {report.engage_max?.toFixed(2)} · Peel {report.disengage_max?.toFixed(2)} · High waveclear {report.waveclear_counts.HIGH ?? 0}</p>
        </>}
        {report.gaps.map(g => <p key={g.code}><strong>{g.summary}</strong> {g.remediation_hint}</p>)}
      </div>
      <div className="clash-actions">
        <Button disabled={!complete} onClick={() => handoffToDraftForge({
          source: "clash", sourceLabel: team.team_name + " · " + formats[team.format],
          league: team.league, fromPatch: "", toPatch: "", allySlots: result.primary_comp, enemySlots: [],
        })}>Open primary comp in Draft Forge</Button>
        <Button variant="secondary" icon="copy" onClick={async () => {
          try { await navigator.clipboard.writeText(brief); setCopy("5-role brief copied"); }
          catch { setCopy("Clipboard unavailable. Select the text in the brief above."); }
        }}>Copy 5-Role Clash Brief</Button>
        <Button variant="ghost" onClick={() => window.print()}>Print Brief</Button>
        <span role="status">{copy}</span>
      </div>
      <pre className="clash-print">{brief}</pre>
    </section>}
    <details>
      <summary>Evidence &amp; coverage</summary>
      <p>M04 not admitted · No validated composition forecast. Pro stage results describe the sample and cannot predict this squad’s win probability.</p>
      <p>Tier-1 only · LCK, LPL, LEC, LCP and LCS. No SoloQ or amateur records. Presence counts lane picks plus bans across the selected games. Suggestions compare up to 12 active champions per role. Ban suggestions use the highest lane presence for each champion.</p>
      <p><WinRateNote weight={10} /></p>
      {result && <p>{result.pool_basis} · {result.horizon.effective_from_patch ?? "All patches"} – {result.horizon.to_patch ?? "latest"}
        {" · "}{result.horizon.warnings.join(" ")} {scope?.license_tags.join(", ")} · {result.predictive_model_status}</p>}
      <p>Portrait catalog {catalog?.version ?? "unavailable"} · {catalog?.status ?? "unknown"}. Check tournament availability separately.</p>
    </details>
  </section>;
}
