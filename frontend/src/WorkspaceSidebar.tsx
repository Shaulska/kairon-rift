// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { useState } from "react";
import { Icon } from "./Icons";
import { Brand } from "./Design";
import { KaironIcon } from "./components/icons";
import type { WorkspaceSnapshot } from "./types";
import { words } from "./WorkspaceUi";
import {
  CONTOUR_META,
  CONTOUR_ORDER,
  type Contour,
  type View,
  stageView,
  viewTitle,
} from "./WorkspaceShellContext";

export { type View, stageView, viewTitle };

export function WorkspaceSidebar({
  state,
  contour,
  view,
  collapsed,
  busy,
  offline,
  isSharedMode,
  needsSignIn,
  canCreate,
  onToggleCollapse,
  navigateContour,
  navigateView,
  choose,
}: {
  state: WorkspaceSnapshot | null;
  contour: Contour;
  view: View;
  collapsed: boolean;
  busy: boolean;
  offline: boolean;
  isSharedMode: boolean;
  needsSignIn: boolean;
  canCreate: boolean;
  onToggleCollapse: () => void;
  navigateContour: (contour: Contour) => void;
  navigateView: (view: View) => void;
  choose: () => void;
}) {
  const [menuOpen, setMenuOpen] = useState(false);

  function go(action: () => void) {
    const wasOpen = menuOpen;
    action();
    setMenuOpen(false);
    if (wasOpen) {
      requestAnimationFrame(() => {
        const main = document.getElementById("main-content");
        if (main && !main.contains(document.activeElement)) main.focus();
      });
    }
  }

  const isManual = state?.series.origin === "MANUAL";
  const seriesHeading = needsSignIn
    ? "Sign in required"
    : state
      ? isManual
        ? `Manual BO${state.series.max_games ?? 3}`
        : "Synthetic rehearsal"
      : "No active series";
  const seriesSubline = needsSignIn
    ? "Authorized team access"
    : state
      ? `Map ${state.series.game_no} · ${words(state.stage)}`
      : "Create a series to begin";

  return (
    <aside className={`sidebar kr-rail ${collapsed ? "is-collapsed" : ""}`}>
      <div className="kr-rail-head">
        <a
          href="#main-content"
          className="brand"
          onClick={(event) => {
            event.preventDefault();
            go(() => navigateContour("series"));
          }}
          aria-label="Kairon Rift workspace"
        >
          <Brand compact={collapsed} />
        </a>
        <button
          type="button"
          className="kr-rail-collapse"
          onClick={onToggleCollapse}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          aria-expanded={!collapsed}
          title={collapsed ? "Expand sidebar ([)" : "Collapse sidebar ([)"}
        >
          <Icon name="chevron" size={15} className={collapsed ? "kr-chevron-right" : "kr-chevron-left"} />
        </button>
      </div>

      <button
        type="button"
        className="menu-toggle"
        aria-expanded={menuOpen}
        aria-controls="workspace-sections"
        onClick={() => setMenuOpen((open) => !open)}
      >
        <Icon name="grid" size={16} /> Workspace
      </button>

      <nav
        id="workspace-sections"
        className={menuOpen ? "is-open" : ""}
        aria-label="Primary contours"
      >
        {!needsSignIn && (
          <div className="kr-contour-group" role="list">
            {CONTOUR_ORDER.map((id) => {
              const meta = CONTOUR_META[id];
              const active = contour === id;
              return (
                <button
                  key={id}
                  type="button"
                  role="listitem"
                  className={`nav-item kr-contour-btn ${active ? "is-active" : ""}`}
                  aria-current={active ? "page" : undefined}
                  aria-label={meta.label}
                  title={collapsed ? meta.label : undefined}
                  onClick={() => go(() => navigateContour(id))}
                >
                  <KaironIcon name={meta.icon} size={19} duotone={active} />
                  <span className={collapsed ? "sr-only" : "kr-nav-label"}>{meta.label}</span>
                </button>
              );
            })}
          </div>
        )}

        {menuOpen && !needsSignIn && (
          <div className="kr-mobile-sublinks" aria-label="Quick section jump">
            {CONTOUR_META[contour].views
              .filter((id) => state || id !== "scouting")
              .map((id) => (
                <button
                  key={id}
                  type="button"
                  className={`nav-item kr-mobile-subitem ${view === id ? "is-active" : ""}`}
                  aria-current={view === id ? "page" : undefined}
                  onClick={() => go(() => navigateView(id))}
                >
                  <span>{viewTitle(id)}</span>
                </button>
              ))}
          </div>
        )}

        {!needsSignIn && canCreate && (
          <button
            type="button"
            className="nav-item kr-switch-series-btn"
            disabled={busy}
            aria-label="New / Switch series"
            title={collapsed ? "New / Switch series" : undefined}
            onClick={() => go(choose)}
          >
            <Icon name="branch" size={18} />
            <span className={collapsed ? "sr-only" : "kr-nav-label"}>New / Switch series</span>
          </button>
        )}
      </nav>

      {!collapsed && (
        <div className="sidebar-series">
          <span className="sidebar-section-label">ACTIVE SERIES</span>
          <div className="series-sidebar-icon">
            <KaironIcon name={isManual ? "contour-series" : "fearless-lock"} size={18} />
            <span>
              {seriesHeading}
              <small>{seriesSubline}</small>
            </span>
          </div>
        </div>
      )}

      <div className="sidebar-bottom">
        <div className="local-status" title={isSharedMode ? "Shared staff workspace" : "Local development"}>
          <span className={`status-dot ${offline ? "dot-warning" : ""}`} />
          <span className={collapsed ? "sr-only" : undefined}>
            {isSharedMode ? "Shared staff workspace" : "Local development"}
          </span>
        </div>
      </div>
    </aside>
  );
}
