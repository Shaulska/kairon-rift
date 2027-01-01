// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { ChampionChip, ChampionPortrait, useCatalogLookup, useChampionDisplay } from "./Champion";
import { ScoutingPortrait } from "./ScoutingPortrait";
import { mapCount } from "./sampleSize";
import { RoleMark, roleOrder } from "./RoleMark";
import {useEffect, useState} from "react";
import type {AuthStatusResponse, ChampionPriority, ScoutingProfileResponse as Profile, WorkspaceSnapshot as Snapshot} from "../../contracts/generated/http";
import {api} from "./api";

function byName(state: Snapshot, name: string) {
  const key = (value: string) => value.replace(/[^a-z0-9]/gi, "").toLowerCase();
  return state.draft.pool.find(c => key(c.name) === key(name) || key(c.champion_id) === key(name));
}

export function RoleReserves({state}: { state: Snapshot }) {
  const { name, images } = useChampionDisplay(state);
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
    <p>Open picks from starter pools or the team’s five most common picks per role. Other picks may be playable.</p>
    <div className="kr-reserves">{state.series.teams.map(team => {
      const profile = profiles[team.team_id];
      const own = team.team_id === state.context.perspective.team_id;
      const lineup = own && starters && state.roster;
      return <article key={team.team_id}>
        <h3>{team.name}</h3>
        <small>{lineup ? "Confirmed five · Coach pools" : profile ?
          `${profile.source_mode === "SYNTHETIC_FIXTURE" ? "Fictional" : "Team history"} · ${profile.eligible_team_maps} maps · through ${profile.matched_patches.at(-1) ?? "unknown"}`
          : profile === undefined ? "Checking archive…" : "No matching team history"}</small>
        {roleOrder.map(role => {
          const player = lineup && lineup.players.find(p => starters.includes(p.player_id) && p.role === role);
          const names = player ? player.champion_ids : profile?.role_pools.roles.find(r => r.role === role)?.top_champions.map(c => c.champion_name) ?? [];
          const matches = names.map(n => byName(state, n));
          const open = matches.filter(c => c?.available);
          const unknown = matches.filter(c => !c).length;
          return <div className="kr-reserve-row" key={role}>
            <RoleMark lane={role} size={22} />
            <strong>{names.length && !unknown ? open.length + "/" + names.length : "—"}</strong>
            <span className="champ-row">{names.length ? matches.map((c, i) =>
              <ChampionChip key={names[i]} name={c ? name(c.champion_id) : names[i]}
                imagePath={c && images[c.champion_id]} strikethrough={!!c && !c.available} sublabel={!c && "?"} />
            ) : "No sample"}</span>
          </div>;
        })}
      </article>;
    })}</div>
    <small>As of {cutoff.slice(0, 10)} UTC · Earlier patches included · Strikethrough means unavailable · ? means no
      catalog match</small>
  </section>;
}

export function GuestDecision({ sample, signIn, intel, forge }: {
  sample: AuthStatusResponse["flyquest_jayce"]; signIn: () => void; intel: () => void; forge: () => void;
}) {
  const { images } = useCatalogLookup(true);
  return <section className="kr-opening kr-guest-decision" aria-label="Cloud9 vs FlyQuest · Game 2">
    <div>
      <div className="kr-overline">Fearless BO5 · Game 2 · Practice scenario</div>
      <h2>Cloud9 trails 0–1 vs FlyQuest</h2>
      <p><strong>If Rumble goes, spend Jayce now or save him for Game 3?</strong></p>
      <p>{sample ? <>FlyQuest picked Jayce in {sample.k_picked}/{sample.n_open} Game 2 drafts when open
        {" "}({sample.picked}/{sample.maps} overall, {sample.first_turn_k} first team picks).
        {" "}Leaguepedia historical sample · {sample.as_of.slice(0, 10)}</>
        : "Sample preview · Check FlyQuest’s Game 2 picks when Jayce was open. Historical counts unavailable."}</p>
      <small>MODEL_NOT_ADMITTED · Coach decides</small>
      <div className="kr-actions">
        <button type="button" className="button button-primary" onClick={signIn}>Judge / Team sign-in</button>
        <button type="button" className="button button-secondary" onClick={intel}>Explore Intel</button>
        <button type="button" className="button button-secondary" onClick={forge}>Open Draft Forge</button>
      </div>
    </div>
    <div className="kr-scorecard">
      <div className="kr-overline">FlyQuest picks first</div>
      <div className="kr-pair">{["Rumble", "Jayce"].map(name =>
        <div key={name}><ChampionPortrait name={name} imagePath={images[name]} fallbackLabel="No art" compact />{name}</div>)}
      </div>
    </div>
  </section>;
}

function tendency(team: string, game: number, row: ChampionPriority) {
  if (!row.n_open || row.k_picked == null) {
    return `${team} picked ${row.champion_name} in ${row.count} of ${row.n_total} Game ${game} drafts overall`;
  }
  const order = row.first_turn_k === 0 && row.k_picked > 0 ? "never as first team pick"
    : `${row.first_turn_k ?? "Unknown"} first team picks`;
  return `${team} picked ${row.champion_name} in ${row.k_picked} of ${row.n_open} Game ${game} drafts when open · ${order}`;
}

export function useSeriesScout(state: Snapshot | null) {
  const own = state?.context.perspective.team_id;
  const opponent = own ? state?.series.teams.find(t => t.team_id !== own) : undefined;
  const id = opponent?.team_id;
  const cutoff = state?.context.history_cutoff;
  const [profile, setProfile] = useState<Profile | null>(null);
  useEffect(() => {
    if (!id || !cutoff) return;
    const controller = new AbortController();
    api.scoutingTeams(cutoff, controller.signal).then(index => {
      if (index.source_mode !== "LEAGUEPEDIA_ARCHIVE" || !index.teams.some(team => team.team_id === id)) return null;
      return api.scoutingProfile(id, cutoff, undefined, controller.signal);
    }).then(data => { if (!controller.signal.aborted) setProfile(data); })
      .catch(() => { if (!controller.signal.aborted) setProfile(null); });
    return () => controller.abort();
  }, [cutoff, id]);
  if (!profile || !cutoff || profile.source_mode !== "LEAGUEPEDIA_ARCHIVE" || profile.team_id !== id ||
      profile.team_name !== opponent?.name || Date.parse(profile.as_of) !== Date.parse(cutoff)) return null;
  const first = profile.series_adaptation.games.find(g => g.game_number === 1);
  const leader = first?.top_picks.slice().sort((a, b) => (b.k_picked ?? 0) - (a.k_picked ?? 0))[0];
  const opener = leader?.k_picked && leader.n_open ? leader : null;
  const comparison = opener && profile.access_findings?.["1:ban:" + opener.champion_name];
  return { profile, opener, comparison };
}

export function SeriesDecision({ state, onCompare }: { state: Snapshot; onCompare: () => void }) {
  const { game_no: number, max_games: last } = state.series;
  const scout = useSeriesScout(last && number < last ? state : null);
  if (!scout || !last || !state.context.patch_id || !scout.profile.matched_patches.includes(state.context.patch_id)) return null;
  const { profile, opener, comparison } = scout;
  const game = profile.series_adaptation.games.find(g => g.game_number === number);
  const row = game?.top_picks.find(p => (p.n_open ?? 0) >= 5 && (p.k_picked ?? 0) >= 3 &&
    byName(state, p.champion_name)?.available);
  const next = state.draft.next_action;
  const showOpening = opener && comparison && (number === 2 || (number === 1 && byName(state, opener.champion_name)?.available));
  if (!row && !showOpening) return null;
  return <section className="kr-series-decision" aria-label="Series decision">
    <div>
      {row && (number !== 1 || !showOpening) && <>
        <strong>{tendency(profile.team_name, number, row)}</strong>
        <p>Picking {row.champion_name} removes this champion from both teams’ Game {number + 1}{number + 1 < last && "–" + last} pools.
          {" "}{row.count}/{game?.maps} overall · {row.unknown_count ?? 0} unknown</p>
      </>}
      {showOpening && opener && comparison && <details key={comparison.finding_id} open={number === 1}>
        <summary>How to win · Game 1 · {number === 1
          ? `Ban ${opener.champion_name} or leave it open?` : `${opener.champion_name} ban comparison`}</summary>
        <strong>{tendency(profile.team_name, 1, opener)}</strong>
        <p><b>Ban</b> · {opener.champion_name} can return in Game 2. {comparison.summary}</p>
        <p><b>Leave open</b> · If either team picks {opener.champion_name}, both lose it for the rest of the series.</p>
        {number === 1 && next?.kind === "BAN" && next.acting_team_id === state.context.perspective.team_id &&
          <p>{comparison.suggested_assumption}</p>}
        <details>
          <summary>Evidence · {profile.team_name} Game 2 results</summary>
          <p>{comparison.caveat}</p>
          <p>Game 1 · {opener.count}/{opener.n_total} overall · {opener.unknown_count} unknown at first team pick.
            {" "}Reported top roles only. Self-bans and picks before the ban are excluded from the top comparison.</p>
          <p>Eligible patches · {profile.matched_patches.join(", ")} · As of {profile.as_of}</p>
        </details>
      </details>}
      <small>Leaguepedia · Historical drafts · {state.context.history_cutoff.slice(0, 10)} UTC</small>
    </div>
    <button type="button" className="button button-secondary" onClick={onCompare}>Compare branches</button>
  </section>;
}

export function CoachEvidence({state, profile, onCompare, canAttach, renderFinding}: {
  renderFinding: (finding: Profile["decision_findings"][number]) => React.ReactNode;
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
      <h3>{tendency(profile.team_name, game.game_number, top)}</h3>
      <p>Selections across Game {game.game_number} drafts and when open at the first team pick.
        {game.maps < 10 && " Small sample. Check the individual games."}</p>
      {leaders.map(row => {
        const pick = byName(state, row.champion_name);
        const finding = profile.access_findings?.[game.game_number + ":" + row.champion_name];
        const access = game.opening_access?.find(a => a.champion_name === row.champion_name);
        return <div key={row.champion_name}><div className="kr-leader">
          <div className="scout-leader"><ScoutingPortrait champion={row.champion_name} />
            <span>{row.count}/{game.maps} overall
            {access && <b> · {access.open_maps ? access.picked_when_open + "/" + access.open_maps : "—"} when open</b>}</span></div>
          {pick?.available ? onCompare && <button type="button" className="button button-secondary"
            onClick={() => onCompare(pick.champion_id)}>Test {pick.name} in plan</button>
            : <small>{pick ? "Unavailable on this map" : "Outside this pool"}</small>}
        </div>
          {canAttach && finding && <details><summary>Attach {row.champion_name} observation</summary>
            {renderFinding(finding)}</details>}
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
        <div className="kr-access-list">
          {game.opening_access.map(a => {
            const total = game.top_picks.find(p => p.champion_name === a.champion_name)?.count;
            const second = a.b1_open == null ? null : a.open_maps - a.b1_open;
            return <details className="kr-access" key={a.champion_name}>
              <summary>
                <ScoutingPortrait champion={a.champion_name} inSummary />
                <span>{total ?? "—"}/{game.maps} overall</span>
                <b>{a.open_maps ? a.picked_when_open + "/" + a.open_maps : "—"} when open</b>
                <span>{a.first_team_pick ?? "—"} first team pick{a.first_team_pick === 1 ? "" : "s"}</span>
                {a.unknown > 0 && <span className="kr-warning">{a.unknown} unknown</span>}
              </summary>
              <p>First overall · {a.b1_first ?? "—"}. Picked anywhere when open · with first pick {a.b1_open && a.b1_picked != null ? a.b1_picked + "/" + a.b1_open : "—"},
                {" "}picking second {second && a.b1_picked != null ? (a.picked_when_open - a.b1_picked) + "/" + second : "—"}.</p>
              <p>Spent {a.prior_pick} · Banned {a.banned} · Taken {a.taken} · Unknown {a.unknown}</p>
            </details>;
          })}
        </div>
      </details>}
      {recall && <details>
        <summary>Test against the most recent Game {game.game_number}</summary>
        <p>Retrospective exercise · Top five by frequency from {recall.earlier_maps} earlier released maps in other
          series.
          The full profile above includes the held-out map. This is a memory check, not a live forecast.</p>
        <span className="scout-lineup">{recall.frequent_picks.map(name =>
          <ScoutingPortrait key={name} champion={name} />)}</span>
        <button className="dw-control" type="button"
                onClick={() => setRevealed(!revealed)}>{revealed ? "Hide picks" : "Reveal actual picks"}</button>
        {revealed && <p
          role="status">Released {recall.released_at.slice(0, 10)} · <span className="scout-lineup">{recall.actual_picks.map(name =>
            <ScoutingPortrait key={name} champion={name} />)}</span> · {recall.actual_picks.filter(p => recall.frequent_picks.includes(p)).length}/{recall.actual_picks.length} in
          the earlier top five</p>}
        {revealed && Object.entries(recall.missed_access ?? {}).map(([champion, reason]) =>
          <p key={champion} className="scout-leader"><ScoutingPortrait champion={champion} />{reason}</p>)}
      </details>}
    </> : <p>No complete draft for this game number in the selected sample.</p>}
    {dragon.known_rate != null && peers.known_rate != null && <p>
      First dragon · {(dragon.known_rate * 100).toFixed(1)}% across {mapCount(dragon.known_denominator)}.
      Other teams on the same patches took it in {(peers.known_rate * 100).toFixed(1)}% of {mapCount(peers.known_denominator)}.
      Check lane priority before committing to river.</p>}
  </section>;
}
