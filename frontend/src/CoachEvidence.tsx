// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import {useEffect, useState} from "react";
import type {ScoutingProfileResponse as Profile, WorkspaceSnapshot as Snapshot} from "../../contracts/generated/http";
import {api} from "./api";

function byName(state: Snapshot, name: string) {
  const key = (value: string) => value.replace(/[^a-z0-9]/gi, "").toLowerCase();
  return state.draft.pool.find(c => key(c.name) === key(name) || key(c.champion_id) === key(name));
}

export function RoleReserves({state}: { state: Snapshot }) {
  const [profiles, setProfiles] = useState<Record<string, Profile | null>>({});
  const cutoff = state.context.history_cutoff;
  const [home, away] = state.series.teams;
  useEffect(() => {
    const controller = new AbortController();
    setProfiles({});
    const ids = [home.team_id, away.team_id];
    api.scoutingTeams(cutoff, controller.signal)
      .then(index => {
        if (controller.signal.aborted) return;
        for (const id of ids) {
          if (index.synthetic !== state.synthetic || !index.teams.some(t => t.team_id === id)) {
            setProfiles(prev => ({...prev, [id]: null}));
            continue;
          }
          api.scoutingProfile(id, cutoff, undefined, controller.signal)
            .catch(() => null)
            .then(profile => {
              if (!controller.signal.aborted) setProfiles(prev => ({...prev, [id]: profile}));
            });
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setProfiles(Object.fromEntries(ids.map(id => [id, null])));
      });
    return () => controller.abort();
  }, [cutoff, home.team_id, away.team_id, state.synthetic]);
  const starters = state.roster?.lineups.find(l => l.game_no === state.series.game_no)?.starter_ids;
  return <section className="dw-panel" aria-label="Open role pools">
    <h2>Role reserves</h2>
    <p>Available now from each confirmed starter’s list or the five most frequent recorded team picks per role.
      A short list can signal limited coverage. Unlisted champions may still be playable.</p>
    <div className="kr-reserves">{state.series.teams.map(team => {
      const profile = profiles[team.team_id];
      const own = team.team_id === state.context.perspective.team_id;
      const lineup = own && starters && state.roster;
      return <article key={team.team_id}>
        <h3>{team.name}</h3>
        <small>{lineup ? "Confirmed five · Coach pools" : profile ?
          `${profile.source_mode === "SYNTHETIC_FIXTURE" ? "Fictional" : "Team history"} · ${profile.eligible_team_maps} maps · through ${profile.matched_patches.at(-1) ?? "unknown"}`
          : profile === undefined ? "Checking archive…" : "No matching team history"}</small>
        {["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT"].map(role => {
          const player = lineup && lineup.players.find(p => starters.includes(p.player_id) && p.role === role);
          const names = player ? player.champion_ids : profile?.role_pools.roles.find(r => r.role === role)?.top_champions.map(c => c.champion_name) ?? [];
          const matches = names.map(n => byName(state, n));
          const open = matches.filter(c => c?.available);
          const unknown = matches.filter(c => !c).length;
          return <div className="kr-reserve-row" key={role}>
            <b>{role}</b>
            <strong>{names.length && !unknown ? open.length + "/" + names.length : "—"}</strong>
            <span>{names.length ? matches.map((c, i) => <span key={names[i]}>
              {i > 0 && " · "}{!c ? names[i] + " ?" : c.available ? c.name : <s>{c.name}</s>}
            </span>) : "No sample"}</span>
          </div>;
        })}
      </article>;
    })}</div>
    <small>As of {cutoff.slice(0, 10)} UTC · Earlier patches included · Strikethrough means unavailable · ? means no
      catalog match</small>
  </section>;
}

export function CoachEvidence({state, profile, onCompare, canAttach}: {
  canAttach: boolean;
  state: Snapshot; profile: Profile; onCompare?: (champion: string) => void;
}) {
  const [revealed, setRevealed] = useState(false);
  const game = profile.series_adaptation.games.find(g => g.game_number === state.series.game_no);
  const top = game?.top_picks[0];
  const leaders = game?.top_picks.filter(p => p.count === top?.count) ?? [];
  const patch = state.context.patch_id;
  const recall = game?.recall;
  const dragon = profile.objectives.team.first_dragon;
  const peers = profile.objectives.matched_patch_peers.first_dragon;
  const samePatch = patch && profile.matched_patches.includes(patch);
  return <section className="kr-evidence" aria-label="Game preparation">
    <div className="kr-overline">{profile.team_name} ·
      Game {state.series.game_no} · {profile.source_mode === "SYNTHETIC_FIXTURE" ? "Practice" : "Observed drafts"}</div>
    {!samePatch && <p className="kr-warning">No matching patch
      for {patch ?? "this series"}. {profile.matched_patches.length ? "Latest in sample · " + profile.matched_patches.at(-1) : "No patch history."}</p>}
    {top && game ? <>
      <h3>{leaders.length > 1 ? "Compare the joint leaders" : "Prepare an answer to " + top.champion_name}</h3>
      <p>Selections across Game {game.game_number} drafts and when open at the first team pick.
        {game.maps < 10 && " Small sample. Check the individual games."}</p>
      {leaders.map(row => {
        const pick = byName(state, row.champion_name);
        const access = game.opening_access?.find(a => a.champion_name === row.champion_name);
        return <div className="kr-leader" key={row.champion_name}>
          <div><strong>{pick?.name ?? row.champion_name}</strong> · {row.count}/{game.maps} overall
            {access && <b> · {access.open_maps ? access.picked_when_open + "/" + access.open_maps : "—"} when open</b>}</div>
          {pick?.available ? onCompare && <button type="button" className="button button-secondary"
            onClick={() => onCompare(pick.champion_id)}>Test {pick.name} in plan</button>
            : <small>{pick ? "Unavailable on this map" : "Outside this pool"}</small>}
        </div>;
      })}
      <div className="kr-actions">
        {canAttach && !!profile.decision_findings.length && <button type="button" className="button button-secondary"
                                                       onClick={() => document.getElementById("link-finding")?.focus()}>Review
          findings to attach</button>}
      </div>
      {!!game.opening_access?.length && <details>
        <summary>Availability at first team pick</summary>
        <p>Assumes both teams lose earlier picks. Counts selections anywhere on maps where the champion was open at the
          first team pick.
          Missing drafts and conflicting rules are unknown. Event disablements are unverified.</p>
        {game.opening_access.map(a => <div className="kr-access" key={a.champion_name}>
          <strong>{a.champion_name} · {game.top_picks.find(p => p.champion_name === a.champion_name)?.count ?? "—"}/{game.maps} overall</strong><b>{a.open_maps ? a.picked_when_open + "/" + a.open_maps : "—"} when
          open</b>
          <span>Spent {a.prior_pick} · Banned {a.banned} · Taken {a.taken} · Unknown {a.unknown}</span>
        </div>)}
      </details>}
      {recall && <details>
        <summary>Test against the most recent Game {game.game_number}</summary>
        <p>Retrospective exercise · Top five by frequency from {recall.earlier_maps} earlier released maps in other
          series.
          The full profile above includes the held-out map. This is a memory check, not a live forecast.</p>
        <strong>{recall.frequent_picks.join(" · ")}</strong>
        <button className="dw-control" type="button"
                onClick={() => setRevealed(!revealed)}>{revealed ? "Hide picks" : "Reveal actual picks"}</button>
        {revealed && <p
          role="status">Released {recall.released_at.slice(0, 10)} · {recall.actual_picks.join(" · ")} · {recall.actual_picks.filter(p => recall.frequent_picks.includes(p)).length}/{recall.actual_picks.length} in
          the earlier top five</p>}
      </details>}
    </> : <p>No complete draft for this game number in the selected sample.</p>}
    {dragon.known_rate != null && peers.known_rate != null && <p>
      First dragon · {(dragon.known_rate * 100).toFixed(1)}% (n={dragon.known_denominator})
      vs {(peers.known_rate * 100).toFixed(1)}% matched-patch peers (n={peers.known_denominator}).
      Check lane priority before committing to river.</p>}
  </section>;
}
