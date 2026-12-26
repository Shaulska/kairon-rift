// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import type { ReactNode } from "react";
import type { WorkspaceSnapshot } from "./types";
import { MatchSeriesHeader } from "./MatchSeriesHeader";
import { type Contour, type View } from "./WorkspaceShellContext";

export function SubNav({
  localArchives,
  contour,
  view,
  state,
  choosingScenario,
  needsSignIn,
  onNavigate,
  onSelectStep,
  onToggleRoster,
  rosterOpen,
  rosterPopover,
}: {
  localArchives: boolean;
  contour: Contour;
  view: View;
  state: WorkspaceSnapshot | null;
  choosingScenario: boolean;
  needsSignIn: boolean;
  onNavigate: (next: View) => void;
  onSelectStep: (next: "draft" | "strategy" | "replay" | "review") => void;
  onToggleRoster?: () => void;
  rosterOpen?: boolean;
  rosterPopover?: ReactNode;
}) {
  if (needsSignIn) return null;

  if (contour === "series") {
    if (!state || choosingScenario) return null;
    return (
      <MatchSeriesHeader
        state={state}
        view={view}
        onSelectStep={onSelectStep}
        onToggleRoster={onToggleRoster}
        rosterOpen={rosterOpen}
        rosterPopover={rosterPopover}
      />
    );
  }

  if (contour === "intel") {
    return (
      <nav className="kr-subnav" aria-label="Contour sections">
        <button
          type="button"
          className={`kr-subnav-tab ${view === "meta" ? "is-active" : ""}`}
          aria-current={view === "meta" ? "page" : undefined}
          onClick={() => onNavigate("meta")}
        >
          Meta &amp; patches
        </button>
        <button
          type="button"
          className={`kr-subnav-tab ${view === "matchups" ? "is-active" : ""}`}
          aria-current={view === "matchups" ? "page" : undefined}
          onClick={() => onNavigate("matchups")}
        >
          Matchups 1v1 &amp; 2v2
        </button>
        <button
          type="button"
          className={`kr-subnav-tab ${view === "scouting" ? "is-active" : ""}`}
          aria-current={view === "scouting" ? "page" : undefined}
          disabled={!state}
          title={!state ? "Open or create a series to attach opponent scouting" : undefined}
          onClick={() => onNavigate("scouting")}
        >
          Opponent scouting
        </button>
        <button
          type="button"
          className={`kr-subnav-tab ${view === "signals" ? "is-active" : ""}`}
          aria-current={view === "signals" ? "page" : undefined}
          onClick={() => onNavigate("signals")}
        >
          Pro SoloQ &amp; Scrims
        </button>
      </nav>
    );
  }

  if (contour === "draft_playbooks") {
    return (
      <nav className="kr-subnav" aria-label="Contour sections">
        <button
          type="button"
          className={`kr-subnav-tab ${view === "forge" ? "is-active" : ""}`}
          aria-current={view === "forge" ? "page" : undefined}
          onClick={() => onNavigate("forge")}
        >
          Draft Forge
        </button>
        <button
          type="button"
          className={`kr-subnav-tab ${view === "playbook" ? "is-active" : ""}`}
          aria-current={view === "playbook" ? "page" : undefined}
          onClick={() => onNavigate("playbook")}
        >
          Playbook
        </button>
      </nav>
    );
  }

  return (
    <nav className="kr-subnav" aria-label="Contour sections">
      <button
        type="button"
        className={`kr-subnav-tab ${view === "research" ? "is-active" : ""}`}
        aria-current={view === "research" ? "page" : undefined}
        onClick={() => onNavigate("research")}
      >
        Research lab
      </button>
      <a className="kr-subnav-tab" href="?workspace=timed-replay">
        Timed replay
      </a>
      {localArchives ? <><a className="kr-subnav-tab" href="?workspace=retrospective">
        Source-backed review
      </a>
      <a className="kr-subnav-tab" href="?workspace=delayed-analysis">
        Delayed series
      </a></> : <span className="body-muted">Local archives only · Try Timed replay</span>}
    </nav>
  );
}
