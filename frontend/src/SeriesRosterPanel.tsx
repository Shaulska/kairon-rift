import { RoleMark, roleOrder as roles } from "./RoleMark";
import { useState } from "react";
import type { RosterPlayer, WorkspaceSnapshot } from "../../contracts/generated/http";
import { MANUAL_SIX_PLAYER_PRESET } from "./ScenarioChooser";
import { Badge, Button } from "./WorkspaceUi";
import "./series-roster.css";

type Role = RosterPlayer["role"];
type Row = { role: Role; alias: string; pool: string; display?: string };
type Save = (body: Record<string, unknown>) => void;

function Register({ state, disabled, save }: { state: WorkspaceSnapshot; disabled: boolean; save: Save }) {
  const [rows, setRows] = useState<Row[]>(() => roles.map(role => ({ role, alias: "", pool: "" })));
  const catalog = new Map(state.draft.pool.flatMap(c =>
    [c.champion_id, c.name].map(name => [name.toLowerCase(), c.champion_id] as const)));
  const parsePool = (value: string) => value.split(",").flatMap(part => {
    const text = part.trim().toLowerCase();
    const whole = catalog.get(text);
    return whole ? [whole] : text.split(/\s+/).filter(Boolean).map(id => catalog.get(id) ?? id);
  });
  const players = rows.map(row => ({
    role: row.role,
    player_id: row.alias.trim(),
    display_name: row.display,
    champion_ids: parsePool(row.pool),
  }));
  const known = new Set(state.draft.pool.map(c => c.champion_id));
  const duplicate = new Set(players.map(p => p.player_id.toLowerCase()).filter(Boolean)).size <
    players.filter(p => p.player_id).length;
  const invalid = players.some(p => p.champion_ids.some(id => !known.has(id)) ||
    new Set(p.champion_ids).size !== p.champion_ids.length);
  const incomplete = players.some(p => !p.player_id || !p.champion_ids.length);
  const update = (index: number, changes: Partial<Row>) =>
    setRows(rows.map((row, i) => i === index ? { ...row, ...changes, display: changes.alias === undefined ? row.display : undefined } : row));
  function example() {
    if (!state.synthetic) {
      setRows(MANUAL_SIX_PLAYER_PRESET.map(p => ({role:p.role, alias:p.player_id, display:p.display_name, pool:p.champions})));
      return;
    }
    const pools = ["C07, C13", "C10, C16, C26", "C11, C21, C31", "C18, C28, C38", "C19, C29, C39"];
    setRows([...roles.map((role, i) => ({ role, alias: role + "_1", pool: pools[i] })),
      { role: "TOP", alias: "TOP_2", pool: "C07, C08, C23" }]);
  }
  return <form onSubmit={event => {
    event.preventDefault();
    if (!disabled && !duplicate && !invalid && !incomplete)
      save({ players, starter_ids: players.slice(0, 5).map(p => p.player_id) });
  }}>
    <p>Use fictional aliases, not personal details. Add one champion pool per player using comma-separated names or IDs
      ({state.draft.pool[0].champion_id}–{state.draft.pool.at(-1)?.champion_id}).
      The first five start. Registration freezes all players and pools for this series.</p>
    <fieldset disabled={disabled}>
      <legend>Starters and registered substitutes</legend>
      {rows.map((row, i) => {
        const title = i < 5 ? row.role : "Reserve " + (i - 4);
        return <div className="kr-roster-row" key={i}>
          {i < 5 ? <strong><RoleMark lane={row.role} /></strong> :
            <label>{title}<select value={row.role} onChange={e => update(i, { role: e.target.value as Role })}>
              {roles.map(role => <option key={role}>{role}</option>)}
            </select></label>}
          <label>Player alias<input aria-label={title + " player alias"} required autoComplete="off"
            maxLength={32} pattern={"[A-Za-z0-9][A-Za-z0-9_\\-]*"}
            title="Use letters, digits, hyphens or underscores. Start with a letter or digit."
            value={row.alias} onChange={e => update(i, { alias: e.target.value })} /></label>
          <label>Champion pool<input aria-label={title + " champion pool"} required autoComplete="off"
            maxLength={400} placeholder={state.synthetic ? "C07, C13" : "Rumble, Jayce"} value={row.pool} onChange={e => update(i, { pool: e.target.value })} /></label>
          {i >= 5 && <Button variant="ghost" onClick={() => setRows(rows.filter((_, j) => j !== i))}>
            Remove {title.toLowerCase()}
          </Button>}
        </div>;
      })}
      {duplicate && <p role="alert">Use a different alias for each player.</p>}
      {invalid && <p role="alert">Use each champion ID at most once per player, from this series only.</p>}
      <div className="kr-roster-actions">
        {rows.length < 15 && <Button variant="secondary"
          onClick={() => setRows([...rows, { role: "TOP", alias: "", pool: "" }])}>Add substitute</Button>}
        {!rows.some(row => row.alias || row.pool) &&
          <Button variant="secondary" onClick={example}>Load fictional six</Button>}
        <Button type="submit" disabled={duplicate || invalid || incomplete}>Register roster and confirm five</Button>
      </div>
    </fieldset>
  </form>;
}

export function SeriesRosterPanel({ state, disabled, canConfirm, save }: {
  state: WorkspaceSnapshot; disabled: boolean; canConfirm: boolean; save: Save;
}) {
  const { roster, series, draft } = state;
  const game = series.game_no;
  const editable = canConfirm && state.stage === "DRAFT" && !draft.actions.length && !draft.locked;
  const current = roster?.lineups.find(l => l.game_no === game);
  const previous = roster?.lineups.find(l => l.game_no === game - 1);
  const base = current ?? previous ?? roster?.lineups.at(-1);
  const [selection, setSelection] = useState<string[]>(() => roles.map(role =>
    roster?.players.find(p => p.role === role && base?.starter_ids.includes(p.player_id))?.player_id ?? ""));
  const practiceStart = game === 2 && series.fixture_id === "practice-cloud9-g2";
  const imported = series.completed_maps.every(map => map.history_basis === "STAFF_ATTESTED");
  if (!roster && (!editable || draft.actions.length || (!imported && !practiceStart))) return null;
  const confirmed = current?.starter_ids;
  const changed = !confirmed || !selection.every(id => confirmed.includes(id));
  const priorPicks = new Set(series.completed_maps.filter(m => m.game_no < game)
    .flatMap(m => Object.values(m.picks).flat())).size;
  const status = !roster ? "Starters unconfirmed" : !current ? "No five confirmed" :
    roster.status === "POOL_FITS" ? "Five have available picks" : "Pool conflict";
  return <details className="kr-series-roster panel" open={Boolean(roster && !current && editable)}>
    <summary>
      <span>Team lineup<span className="kr-lineup-map"> · Map {game}</span></span>{" "}
      <Badge tone={!roster ? "neutral" : roster.status === "POOL_FITS" ? "positive" : "warning"}>{status}</Badge>
    </summary>
    {!roster ? <Register state={state} disabled={disabled} save={save} /> : <>
      <p>{priorPicks} Fearless exclusions. A player change cannot restore spent picks.
        This checks declared pools, not event permission or predicted performance.</p>
      {state.assessment?.branches.some(row => row.readiness?.stale) &&
        <p role="status">Lineup changed. Reassess both branches before locking the draft.</p>}
      {current && <p>Confirmed: {current.starter_ids.join(" · ")}. Options include your locked picks.</p>}
      {roster.status === "POOL_CONFLICT" &&
        <p role="status">No distinct five fits the current draft and registered pools. A legal pick can still be outside a player's pool.</p>}
      <div className="kr-roster-roles">
        {roles.map((role, i) => {
          const players = roster.players.filter(p => p.role === role);
          const alias = selection[i];
          const available = roster.options_by_player[alias] ?? [];
          const former = players.find(p => previous?.starter_ids.includes(p.player_id))?.player_id;
          return <div key={role}>
            {editable ? <label><RoleMark lane={role} /><select aria-label={role} disabled={disabled} value={alias}
              onChange={e => setSelection(selection.map((id, j) => i === j ? e.target.value : id))}>
              {players.map(p => <option key={p.player_id} value={p.player_id}>
                {p.player_id} · {roster.options_by_player[p.player_id].length} left
              </option>)}
            </select></label> : <strong><RoleMark lane={role} /> {current ? alias : "Not confirmed"}</strong>}
            {former && alias !== former && (editable || current) && <p>{former} → {alias}</p>}
            {(editable || current) && <p>{available.join(", ") || "No remaining pick"}</p>}
          </div>;
        })}
      </div>
      {editable && changed && <>
        <p>Check the five above. Only your confirmation changes this map's lineup.</p>
        <Button disabled={disabled || selection.some(id => !roster.options_by_player[id]?.length)}
          onClick={() => save({ starter_ids: selection })}>Confirm five for map {game}</Button>
      </>}
      {!editable && !current && <p>No lineup was confirmed before this draft. Past maps cannot be edited.</p>}
    </>}
  </details>;
}
