// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import type { ReactNode } from "react";
import { KaironIcon } from "./components/icons";
import type { WorkspaceSnapshot } from "./types";
import { SERIES_STEP_META, viewTitle, type View } from "./WorkspaceShellContext";

import { Icon } from "./Icons";

export function SeriesTools({ state, onToggleRoster, rosterOpen, rosterPopover }: {
  state: WorkspaceSnapshot;
  onToggleRoster: () => void;
  rosterOpen: boolean;
  rosterPopover: ReactNode;
}) {
  const maxGames = state.series.max_games ?? Math.max(state.series.game_no, 2);
  const completedByGame = new Map(
    state.series.completed_maps.map((m) => [m.game_no, m]),
  );
  const nameFor = (id: string) =>
    state.series.teams.find((t) => t.team_id === id)?.name ?? id;

  const confirmed = state.roster?.lineups.some(l => l.game_no === state.series.game_no);
  const noRemainingMaps =
    Array.isArray(state.series.reachable_games) &&
    state.series.reachable_games.length === 0;

  return <>
      {state.series.practice_source_id
        ? <a className="kr-overline" href={`?workspace=${encodeURIComponent(state.series.practice_source_id)}`}>Practice copy · Return to original</a>
        : state.series.fixture_id === "practice-cloud9-g2" && <span className="kr-overline">Practice</span>}
    <div className="kr-map-pills" role="list" aria-label="Series maps">
      {Array.from({ length: maxGames }, (_, idx) => {
        const mapNo = idx + 1;
        const completed = completedByGame.get(mapNo);
        const current = mapNo === state.series.game_no;
        const statusText = completed
          ? `${completed.history_basis === "STAFF_ATTESTED" ? "Staff attested" : "Completed"} · ${nameFor(completed.winner_team_id)}`
          : current
            ? "Current"
            : "Upcoming";
        return (
          <span
            key={mapNo}
            role="listitem"
            aria-label={"Map " + mapNo + " · " + statusText}
            title={"Map " + mapNo + " · " + statusText}
            className={`kr-map-pill ${completed ? "is-done" : current ? "is-current" : "is-upcoming"}`}
          >
            <strong>G{mapNo}</strong>
            {completed ? <span><Icon name="check" size={14} /> {nameFor(completed.winner_team_id)}</span>
              : current ? <span>Current</span> : null}
          </span>
        );
      })}
      {noRemainingMaps && (
        <span className="kr-map-pill is-done">No remaining maps</span>
      )}
    </div>

    <div className="kr-map-strip-actions">
      {onToggleRoster && (
        <div className="kr-roster-anchor">
          <button
            type="button"
            className={`kr-bar-pill ${rosterOpen ? "is-active" : ""}`}
            aria-label="Roster / Sub"
            aria-description={state.synthetic ? undefined : confirmed ? "Starting five confirmed" : "No starters · Practice"}
            aria-expanded={Boolean(rosterOpen)}
            aria-haspopup="dialog"
            onClick={onToggleRoster}
          >
            <KaironIcon name="coach-override" size={14} />
            <span>{state.synthetic ? "Roster / Sub" : confirmed ? <>Starting five <span className="sr-only">&#10003;</span><Icon name="check" size={15} /></> : "No starters · Practice"}</span>
          </button>
          {rosterPopover}
        </div>
      )}
    </div>
  </>;
}

export function MatchSeriesHeader({ state, view, onSelectStep, tools }: {
  state: WorkspaceSnapshot;
  view: View;
  onSelectStep: (view: "draft" | "strategy" | "replay" | "review") => void;
  tools: ReactNode;
}) {
  const [teamA, teamB] = state.series.teams;
  const side = (id: string) => state.draft.selection?.blue_team_id === id ? "Blue"
    : state.draft.selection?.red_team_id === id ? "Red" : "Side pending";
  const practice = state.series.practice_source_id || state.series.fixture_id === "practice-cloud9-g2";
  const isStepComplete = (stepView: "draft" | "strategy" | "replay" | "review") => {
    if (stepView === "draft") return state.draft.locked;
    if (stepView === "strategy") return state.plan?.lifecycle === "ACTIVE";
    if (stepView === "replay") {
      return state.stage === "REVIEW" || state.stage === "COMPLETE";
    }
    if (stepView === "review") return state.stage === "COMPLETE";
    return false;
  };

  return (
    <div className="kr-series-header" role="region" aria-label="Series navigation">
      <div className="kr-map-strip">
        <div className="kr-map-strip-matchup matchup">
          <span className="team-name"><small className="kr-mobile-context">{teamA && side(teamA.team_id)} </small>{teamA?.name ?? "Team A"}</span>
          <div className="series-score" aria-label="Series score">
            <strong>{teamA?.score ?? 0}</strong>
            <span>–</span>
            <strong>{teamB?.score ?? 0}</strong>
          </div>
          <span className="team-name"><small className="kr-mobile-context">{teamB && side(teamB.team_id)} </small>{teamB?.name ?? "Team B"}</span>
        </div>

        <span className="kr-mobile-context">
          Map {state.series.game_no} · Match {state.context.patch_id ?? "unknown"}
          {state.synthetic && " · Synthetic"}
          {practice && " · Practice"}
        </span>
        {tools}
      </div>

      <nav className="kr-stepper" aria-label="Series steps">
        {SERIES_STEP_META.map((item) => {
          const active = view === item.view;
          const done = isStepComplete(item.view);
          const label = viewTitle(item.view, state);
          return (
            <button
              key={item.view}
              type="button"
              className={`kr-step-btn ${active ? "is-active" : ""} ${done ? "is-done" : ""}`}
              aria-label={`${item.step}. ${label}`}
              aria-current={active ? "page" : undefined}
              aria-description={done ? "Completed" : undefined}
              onClick={() => onSelectStep(item.view)}
            >
              <span className="kr-step-index" aria-hidden="true">{String(item.step).padStart(2, "0")}</span>
              <span>{label}</span>
              {done && !active && <Icon name="check" size={14} />}
            </button>
          );
        })}
      </nav>
    </div>
  );
}
