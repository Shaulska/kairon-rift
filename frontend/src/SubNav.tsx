// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { useSyncExternalStore, type ReactNode } from "react";
import type { WorkspaceSnapshot } from "./types";
import { MatchSeriesHeader } from "./MatchSeriesHeader";
import { CONTOUR_META, FREE_VIEWS, viewTitle, type Contour, type View } from "./WorkspaceShellContext";

// The shell can mount before the lazy Research chunk or stay mounted across a session change.
function watchResearch(onChange: () => void) {
  const main = document.getElementById("main-content");
  if (!main) return () => {};
  const observer = new MutationObserver(onChange);
  observer.observe(main, { childList: true });
  return () => observer.disconnect();
}

function ResearchShortcuts({ focus }: { focus: (id: string) => void }) {
  const ready = useSyncExternalStore(watchResearch, () => Boolean(document.getElementById("research-overview")));
  if (!ready) return null;
  return <>
    <button className="kr-subnav-tab" type="button" onClick={() => focus("shadow-draft")}>Shadow draft</button>
    <button className="kr-subnav-tab" type="button" onClick={() => focus("h06")}>H06 rehearsal</button>
    <button className="kr-subnav-tab" type="button" onClick={() => focus("offline-runs")}>Offline runs</button>
  </>;
}

export function SubNav({
  contour,
  view,
  state,
  choosingScenario,
  needsSignIn,
  guest,
  onNavigate,
  onSelectStep,
  seriesTools,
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
  seriesTools: ReactNode;
}) {
  if (needsSignIn) return null;

  function focusResearch(id: string) {
    const section = document.getElementById(id);
    if (!section) return;
    if (section instanceof HTMLDetailsElement) section.open = true;
    const target = section instanceof HTMLDetailsElement ? section.querySelector("summary") : section;
    target?.focus({ preventScroll: true });
    section.scrollIntoView({ block: "start" });
  }

  if (!guest && contour === "series") {
    if (!state || choosingScenario) return null;
    return (
      <MatchSeriesHeader
        state={state}
        view={view}
        onSelectStep={onSelectStep}
        tools={seriesTools}
      />
    );
  }

  return (
    <nav className={contour === "lab" && !guest ? "kr-subnav kr-lab-tabs" : "kr-subnav"} aria-label="Contour sections">
      {CONTOUR_META[contour].views.map(id => {
        return <button key={id} type="button"
          className={view === id ? "kr-subnav-tab is-active" : "kr-subnav-tab"}
          aria-current={view === id ? "page" : undefined}
          onClick={() => view === "research" && id === view && !guest ? focusResearch("research-overview") : onNavigate(id)}>
          {viewTitle(id)}
          {guest && !FREE_VIEWS.has(id) && <small className="kr-pro">Pro</small>}
        </button>;
      })}
      {!guest && contour === "lab" && <ResearchShortcuts focus={focusResearch} />}
    </nav>
  );
}
