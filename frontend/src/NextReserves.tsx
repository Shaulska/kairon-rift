// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { RoleMark, roleOrder } from "./RoleMark";
import { Fragment, useState } from "react";
import type { AssessedBranch, WorkspaceSnapshot as Snapshot } from "../../contracts/generated/http";
import { useWorkspaceShell } from "./WorkspaceShellContext";
import { Button } from "./WorkspaceUi";
import "./reserves.css";

export function starters(s: Snapshot) {
  const ids = s.roster?.lineups.find(l => l.game_no === s.series.game_no)?.starter_ids;
  return s.roster?.players.filter(p => ids?.includes(p.player_id)) ?? [];
}

function history(s: Snapshot) {
  return new Set(s.series.completed_maps.filter(m => m.game_no < s.series.game_no)
    .flatMap(m => Object.values(m.picks).flat()));
}

function name(s: Snapshot, id: string) {
  return s.draft.pool.find(c => c.champion_id === id)?.name ?? id;
}

export function LineupAction({state:s}: {state: Snapshot}) {
  const {setRosterPopoverOpen} = useWorkspaceShell();
  const ready = starters(s).length === 5;
  if (s.draft.locked || s.stage !== "DRAFT" || (!s.roster && s.draft.actions.length)) return null;
  return <Button variant="secondary" onClick={() => {
    setRosterPopoverOpen(true);
    requestAnimationFrame(() => {
      const el = document.querySelector<HTMLElement>(".kr-roster-popover select:enabled, .kr-roster-popover button:enabled:last-child");
      el?.focus();
    });
  }}>{ready ? "Change starters" : "Set starting five"}</Button>;
}

export function PoolBreakdown({state:s}: {state: Snapshot}) {
  const prior = history(s);
  const picks = Object.values(s.draft.picks).flat();
  const bans = s.draft.bans;
  return <details className="kr-pool-check">
    <summary>{s.draft.pool.filter(c => c.available).length} open · {prior.size} prior picks · {picks.length} picks · {bans.length} bans</summary>
    <p>Patch pool {s.draft.pool.length} · Both teams lose picked champions for the series. Bans expire each game.</p>
    {s.series.completed_maps.filter(m => m.game_no < s.series.game_no).map(m =>
      <p key={m.map_id}>G{m.game_no} spent · {Object.values(m.picks).flat().map(id => name(s,id)).join(", ")}</p>)}
    {!!picks.length && <p>Spent now · {picks.map(id => name(s,id)).join(", ")}</p>}
    {!!bans.length && <p>Banned this map only · {bans.map(id => name(s,id)).join(", ")}</p>}
  </details>;
}

export function NextReserves({state:s, branches}: {state: Snapshot; branches?: AssessedBranch[]}) {
  const {series,draft} = s;
  const next = series.game_no + 1;
  const five = starters(s).sort((a,b) => roleOrder.indexOf(a.role) - roleOrder.indexOf(b.role));
  const spent = history(s);
  for (const id of Object.values(draft.picks).flat()) spent.add(id);
  // Proposals use the server projection. A locked or completed board uses the actual ten picks.
  const paths = branches?.map(b => ({
    header: name(s,b.pick_id), ids: new Set(b.next_pool), actions: b.actions,
  })) ?? [{header: draft.locked ? "Locked draft" : "Current draft", ids: new Set(draft.pool.filter(c => !spent.has(c.champion_id)).map(c => c.champion_id)), actions: draft.actions}];
  if (s.synthetic || (!branches && !draft.complete) || !paths.length) return null;
  if (next > (series.max_games ?? series.wins_required * 2 - 1) ||
      series.teams.some(t => t.score >= series.wins_required) || !paths[0].ids.size)
    return <p>Final map · No next draft.</p>;
  const rows = five.map(p => ({p, lists: paths.map(path => p.champion_ids.filter(id => path.ids.has(id)))}));
  const changes = (row: typeof rows[number]) => row.lists.some(list => list.join(",") !== row.lists[0].join(","));
  rows.sort((a,b) => Number(changes(b)) - Number(changes(a)));
  const common = paths[0].actions.filter(a => a.kind === "PICK" && paths.every(path =>
    path.actions.some(b => b.kind === "PICK" && a.champion_id === b.champion_id && a.acting_team_id === b.acting_team_id)));
  const selected = s.assessment?.branches.find(b => b.branch_id === s.assessment?.selected_branch_id);
  const own = s.context.perspective.team_id;
  const active = !branches && draft.locked && selected && draft.picks[own ?? ""]?.includes(selected.pick_id) && rows.find(r =>
    r.p.champion_ids.includes(selected.pick_id) && s.readiness?.assignments[r.p.role] === selected.pick_id);
  const tight = rows.filter(r => r.lists.some(ids => ids.length <= 2));
  const firstShared = rows.findIndex(row => !changes(row));
  const returning = draft.bans.filter(id => five.some(p => p.champion_ids.includes(id)) && paths[0].ids.has(id));
  return <section className="kr-next-pool" aria-label="Next game reserves">
    <h3>G{next} if reached · {paths.map(path => path.ids.size).filter((n,i,a) => a.indexOf(n) === i).join(" / ")} open</h3>
    {active && selected && <p><b>{active.p.display_name || active.p.player_id} · {name(s,selected.pick_id)} locked</b>
      {" "}· {active.lists[0].length}/{active.p.champion_ids.length} left</p>}
    {!branches && !!returning.length && <p>Back after bans · {returning.map(id => name(s,id)).join(", ")}</p>}
    <table>
      <thead><tr>
        <th scope="col">Starter</th>
        {paths.map((path, i) => {
          const other = branches?.find(b => b.pick_id !== branches[i].pick_id)?.pick_id;
          const status = branches?.[i].readiness?.status;
          return <th scope="col" key={i}>
            <b>{branches ? "Pick " + path.header : "Available next game"}</b>
            {other && <small>{path.ids.has(other) ? "Keeps " : "Spends "}{name(s,other)}</small>}
            {branches && <small>{status === "POOL_CONFLICT" ? "Starter conflict" :
              status === "POOL_FITS" ? "Five covered" : "Fit unverified"}</small>}
          </th>;
        })}
      </tr></thead>
      <tbody>{five.length === 5 ? rows.map((row, index) => {
        const {p, lists} = row;
        const same = paths.length > 1 && !changes(row);
        return <Fragment key={p.player_id}>
          {same && firstShared === index && <tr className="kr-pool-shared">
            <th colSpan={paths.length + 1}>Same in both drafts</th>
          </tr>}
          <tr className={changes(row) ? "kr-different" : undefined}>
            <th scope="row"><span className="kr-starter">
              <RoleMark lane={p.role} /> {p.display_name || p.player_id}
            </span></th>
            {(same ? lists.slice(0,1) : lists).map((ids,i) =>
              <td key={i} colSpan={same ? paths.length : 1}>
                <b className={ids.length <= 2 ? "kr-pool-tight" : undefined}>{ids.length}/{p.champion_ids.length}</b>
                {" "}{ids.map(id => name(s,id)).join(", ") || "None left"}
                {same && <span className="sr-only"> · Same for both picks</span>}
              </td>)}
          </tr>
        </Fragment>;
      }) : <tr><td colSpan={paths.length+1}>Confirm starters to see individual pools. Role coverage unknown.</td></tr>}</tbody>
    </table>
    {five.length === 5 && !!tight.length && <p className="kr-pool-key">
      <span>Prepare a fallback · ≤2 picks left {tight.map(r => <RoleMark key={r.p.player_id} lane={r.p.role} size={18} />)}</span>
    </p>}
    <details><summary>{branches ? common.length + " shared picks · " : ""}Both teams spend picks. Bans reset.</summary>
      {series.teams.map(t => <p key={t.team_id}>{t.name} · {common.filter(a => a.acting_team_id === t.team_id).map(a => name(s,a.champion_id)).join(", ") || "None shared"}</p>)}
      {branches && paths.map(path => <p key={path.header}>With {path.header} · {path.actions.filter(a => a.kind === "PICK" &&
        !common.some(c => c.champion_id === a.champion_id && c.acting_team_id === a.acting_team_id))
        .map(a => (series.teams.find(t => t.team_id === a.acting_team_id)?.name ?? "") + " " + name(s,a.champion_id)).join(", ")}</p>)}
      <p>Listed pools can overlap. Each role is counted independently. Verify patch disablements before use.</p>
    </details>
  </section>;
}

export function BranchCheck({state:s}: {state: Snapshot}) {
  const [choice, setChoice] = useState("");
  const five = starters(s);
  const own = s.context.perspective.team_id;
  const opponent = s.series.teams.find(t => t.team_id !== own);
  if (!s.assessment || s.synthetic || s.draft.actions.length) return null;
  const {required_pick:a, flexible_pick:b} = s.assessment.intent;
  const covers = (ids: string[]) => [a,b].filter(id => ids.includes(id));
  const subs = s.roster?.players.filter(p => !five.includes(p) && covers(p.champion_ids).length &&
    five.some(active => active.role === p.role && covers(active.champion_ids).length < covers(p.champion_ids).length));
  const roles = new Set(s.roster?.players.filter(p => covers(p.champion_ids).length).map(p => p.role));
  const eligible = five.filter(p => roles.has(p.role));
  const options = s.draft.pool.filter(c => c.available && ![a,b].includes(c.champion_id) &&
    eligible.some(p => p.champion_ids.includes(c.champion_id)));
  const candidate = options.find(c => c.champion_id === choice);
  const later = s.series.game_no < (s.series.max_games ?? s.series.wins_required * 2 - 1);
  const canDeny = !!opponent && opponent.team_id === s.draft.selection?.first_pick_team_id;
  return <div className="kr-branch-check">
    {subs?.map(p => {
      const starter = five.find(q => q.role === p.role)!;
      return <p key={p.player_id}><b><RoleMark lane={p.role} /> {starter.display_name || starter.player_id}</b> covers {covers(starter.champion_ids).map(id => name(s,id)).join(", ") || "neither target"} ({covers(starter.champion_ids).length}/2).
        {" "}Bench · {p.display_name || p.player_id} covers {covers(p.champion_ids).map(id => name(s,id)).join(" and ")} ({covers(p.champion_ids).length}/2). Reassess after substitution.</p>;
    })}
    {canDeny && <details><summary>Stress test · {opponent.name} bans {name(s,a)} and takes {name(s,b)} first</summary>
      <p>Both targets are gone. Partial simulation only · Assume other opening bans miss these options.</p>
      {!five.length ? <p>Confirm starters to test alternatives.</p> : !options.length ?
        <p>No other open pick in the corresponding starter pools. Review roles or substitutes.</p> :
        <><label className="planning-field">Try another response
          <select value={candidate?.champion_id ?? ""} onChange={e => setChoice(e.target.value)}>
            <option value="">Choose from {options.map(c => c.name).join(", ")}</option>
            {options.map(c => <option key={c.champion_id} value={c.champion_id}>{c.name}</option>)}
          </select></label>
          {candidate && eligible.filter(p => p.champion_ids.includes(candidate.champion_id)).map(p =>
            <p role="status" key={p.player_id}><RoleMark lane={p.role} /> {p.display_name || p.player_id} takes {candidate.name}.
              {later && <> If another game is reached, {name(s,a)} returns to the pool. Both {name(s,b)} and {candidate.name} are spent.
              {" "}Before the other eight picks · {p.champion_ids.filter(id => id !== b && id !== candidate.champion_id &&
                s.draft.pool.some(c => c.champion_id === id && c.available)).map(id => name(s,id)).join(", ") || "No reserve"}.</>}</p>)}</>}
      <small>Preview only · No draft actions or plan changes saved.</small>
    </details>}
  </div>;
}
