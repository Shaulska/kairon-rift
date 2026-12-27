// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import type { ReactNode } from "react";
import type { WorkspaceSnapshot } from "./types";
import { MatchSeriesHeader } from "./MatchSeriesHeader";
import { CONTOUR_META, FREE_VIEWS, viewTitle, type Contour, type View } from "./WorkspaceShellContext";

export function SubNav({
  localArchives,
  contour,
  view,
  state,
  choosingScenario,
  needsSignIn,
  guest,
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
  guest: boolean;
  onNavigate: (next: View) => void;
  onSelectStep: (next: "draft" | "strategy" | "replay" | "review") => void;
  onToggleRoster?: () => void;
  rosterOpen?: boolean;
  rosterPopover?: ReactNode;
}) {
  if (needsSignIn) return null;

  if (!guest && contour === "series") {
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

  return (
    <nav className="kr-subnav" aria-label="Contour sections">
      {CONTOUR_META[contour].views.map(id => {
        const disabled = !guest && !state && id === "scouting";
        return <button key={id} type="button"
          className={view === id ? "kr-subnav-tab is-active" : "kr-subnav-tab"}
          aria-current={view === id ? "page" : undefined}
          disabled={disabled}
          title={disabled ? "Open or create a series to attach opponent scouting" : undefined}
          onClick={() => onNavigate(id)}>
          {viewTitle(id)}
          {guest && !FREE_VIEWS.has(id) && <small className="kr-pro">Pro</small>}
        </button>;
      })}
      {!guest && contour === "lab" && <>
      <a className="kr-subnav-tab" href="?workspace=timed-replay">
        Timed replay
      </a>
      {localArchives ? <><a className="kr-subnav-tab" href="?workspace=retrospective">
        Source-backed review
      </a>
      <a className="kr-subnav-tab" href="?workspace=delayed-analysis">
        Delayed series
      </a></> : <span className="body-muted">Local archives only · Try Timed replay</span>}
      </>}
    </nav>
  );
}
