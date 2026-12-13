import { useState } from "react";
import { Icon } from "./Icons";
import { Brand } from "./Design";
import type { IconName } from "./Icons";
import type { WorkspaceSnapshot } from "./types";
import { words } from "./WorkspaceUi";

export type View = "draft" | "scouting" | "strategy" | "replay" | "review" | "research" | "meta" | "playbook" | "forge" | "signals";

const screens: Record<View, [string, IconName]> = {
  signals: ["Pro SoloQ & Scrims", "eye"],
  forge: ["Draft Forge", "draft"],
  playbook: ["Playbook", "plan"],
  scouting: ["Opponent scouting", "shield"],
  meta: ["Meta & patches", "grid"],
  draft: ["Draft workspace", "draft"],
  strategy: ["Strategy plan", "plan"],
  replay: ["Map replay", "replay"],
  review: ["Series review", "review"],
  research: ["Research lab", "spark"],
};

export const viewTitle = (view: View) => screens[view][0];

export function stageView(stage: WorkspaceSnapshot["stage"]): View {
  return stage === "PLAN"
    ? "strategy"
    : stage === "REPLAY"
      ? "replay"
      : stage === "REVIEW" || stage === "COMPLETE"
        ? "review"
        : "draft";
}

export function WorkspaceSidebar({
  state, view, busy, offline, isSharedMode, needsSignIn, canCreate, navigate, choose,
}: {
  state: WorkspaceSnapshot | null;
  view: View;
  busy: boolean;
  offline: boolean;
  isSharedMode: boolean;
  needsSignIn: boolean;
  canCreate: boolean;
  navigate: (view: View) => void;
  choose: () => void;
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  function go(action: () => void) {
    action();
    setMenuOpen(false);
    if (menuOpen) requestAnimationFrame(() => {
      const main = document.getElementById("main-content");
      if (main && !main.contains(document.activeElement)) main.focus();
    });
  }
  function group(title: string, views: View[]) {
    if (!state) views = views.filter(id => id === "playbook" || id === "forge" || id === "signals");
    if (!views.length || needsSignIn) return null;
    return <>
      <div className="sidebar-section-label">{title}</div>
      {views.map(id => (
        <button key={id} className={`nav-item ${view === id ? "is-active" : ""}`}
          aria-current={view === id ? "page" : undefined} aria-label={viewTitle(id)}
          onClick={() => go(() => navigate(id))}>
          <Icon name={screens[id][1]} size={19} />
          <span>{viewTitle(id)}</span>
          {view === id && <span className="nav-indicator" />}
        </button>
      ))}
    </>;
  }
  return (
    <aside className="sidebar">
      <a
        href="#main-content"
        className="brand"
        onClick={() => go(() => navigate("draft"))}
        aria-label="Kairon Rift draft workspace"
      >
        <Brand />
      </a>
      <button className="menu-toggle" aria-expanded={menuOpen} aria-controls="workspace-sections" onClick={() => setMenuOpen(!menuOpen)}>
        <Icon name="grid" size={16} /> Workspace
      </button>
      <nav id="workspace-sections" className={menuOpen ? "is-open" : ""} aria-label="Workspace sections">
        {group("Prepare & Scout", ["scouting", "meta", "forge", "playbook", "signals"])}
        {group("Active Series", ["draft", "strategy", "replay", "review"])}
        {group("Verification & Archives", ["research"])}
        <a className="nav-item" href="?workspace=timed-replay"><Icon name="eye" size={19} /><span>Timed replay</span></a>
        <a className="nav-item" href="?workspace=retrospective"><Icon name="eye" size={19} /><span>Source-backed review</span></a>
        {(state || view === "playbook" || view === "forge" || view === "signals") && !needsSignIn && canCreate && (
          <button className="nav-item" disabled={Boolean(busy)} onClick={() => { go(choose); }}>
            <Icon name="branch" size={19} />Choose rehearsal
          </button>
        )}
      </nav>
      <div className="sidebar-series">
        <span className="sidebar-section-label">YOUR SERIES</span>
        <div className="series-sidebar-icon">
          <Icon name="branch" />
          <span>
            {needsSignIn ? "Sign in required" : state ? "Synthetic rehearsal" : "No active series"}
            <small>
              {needsSignIn
                ? "Authorized team access"
                : state
                  ? `Map ${state.series.game_no} · ${words(state.stage)}`
                  : "Create a workspace to begin"}
            </small>
          </span>
        </div>
      </div>
      <div className="sidebar-bottom">
        <div className="local-status">
          <span
            className={`status-dot ${offline ? "dot-warning" : ""}`}
          />
          {isSharedMode ? "Shared staff workspace" : "Local development"}
        </div>
      </div>
    </aside>
  );
}
