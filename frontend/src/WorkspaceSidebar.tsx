// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { useEffect, type ReactNode, useRef, useState, type MouseEvent as ReactMouseEvent } from "react";
import { Icon } from "./Icons";
import { Brand, ThemeToggle } from "./Design";
import { KaironIcon } from "./components/icons";
import type { WorkspaceSnapshot } from "./types";
import { words } from "./WorkspaceUi";
import {
  CONTOUR_META,
  FREE_VIEWS,
  CONTOUR_ORDER,
  type Contour,
  type View,
  stageView,
  viewTitle,
} from "./WorkspaceShellContext";

export { type View, stageView, viewTitle };

function updateRailMagnification(event: ReactMouseEvent<HTMLElement>) {
  const railButtons = event.currentTarget.querySelectorAll<HTMLElement>(
    ".kr-rail-collapse, .kr-contour-btn, .kr-switch-series-btn",
  );
  for (const button of railButtons) {
    const box = button.getBoundingClientRect();
    const distance = Math.abs(event.clientY - (box.top + box.height / 2));
    const proximity = button.matches(":disabled") ? 0 : Math.max(0, 1 - distance / 88);
    button.style.setProperty("--kr-rail-proximity", proximity.toFixed(3));
  }
}

function resetRailMagnification(event: ReactMouseEvent<HTMLElement>) {
  event.currentTarget
    .querySelectorAll<HTMLElement>(".kr-rail-collapse, .kr-contour-btn, .kr-switch-series-btn")
    .forEach((button) => button.style.removeProperty("--kr-rail-proximity"));
}

export function WorkspaceSidebar({
  more, rosterOpen, closeRoster,
  state,
  contour,
  view,
  collapsed,
  busy,
  offline,
  isSharedMode,
  needsSignIn,
  guest,
  canCreate,
  manageSeries,
  clearDisabled,
  showRoleNames,
  onRoleNamesChange,
  onToggleCollapse,
  navigateContour,
  navigateView,
  choose,
}: {
  more: ReactNode;
  rosterOpen: boolean;
  closeRoster: () => void;
  state: WorkspaceSnapshot | null;
  contour: Contour;
  view: View;
  collapsed: boolean;
  busy: boolean;
  offline: boolean;
  isSharedMode: boolean;
  needsSignIn: boolean;
  guest: boolean;
  canCreate: boolean;
  manageSeries?: (mode: "clear" | "history") => void;
  clearDisabled: boolean;
  showRoleNames: boolean;
  onRoleNamesChange: (visible: boolean) => void;
  onToggleCollapse: () => void;
  navigateContour: (contour: Contour) => void;
  navigateView: (view: View) => void;
  choose: () => void;
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const menuToggle = useRef<HTMLButtonElement>(null);

  const compact = Boolean(more);
  const tools = useRef<HTMLDetailsElement>(null);
  useEffect(() => {
    const menu = tools.current;
    if (!menu) return;
    if (rosterOpen) menu.open = true;
    function dismiss(event: Event) {
      if (!menu?.open || !(event.target instanceof Node) || menu.contains(event.target)) return;
      menu.open = false;
      if (event.type === "pointerdown" && event.target instanceof Element &&
          !event.target.closest("button, a, input, textarea, select, label, summary, [tabindex], [contenteditable]")) {
        event.preventDefault();
        menu.querySelector("summary")?.focus({ preventScroll: true });
      }
    }
    document.addEventListener("pointerdown", dismiss);
    document.addEventListener("focusin", dismiss);
    return () => {
      document.removeEventListener("pointerdown", dismiss);
      document.removeEventListener("focusin", dismiss);
    };
  }, [compact, rosterOpen]);

  function go(action: () => void) {
    const wasOpen = menuOpen;
    action();
    setMenuOpen(false);
    if (wasOpen) {
      const main = document.getElementById("main-content");
      if (main && !main.contains(document.activeElement)) main.focus();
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
    <aside
      className={`sidebar kr-rail ${collapsed ? "is-collapsed" : ""}`}
      onMouseMove={updateRailMagnification}
      onMouseLeave={resetRailMagnification}
      onKeyDown={event => {
        if (event.key !== "Escape" || !menuOpen) return;
        event.preventDefault();
        event.stopPropagation();
        setMenuOpen(false);
        menuToggle.current?.focus();
      }}
    >
      <div className="kr-rail-head">
        <a
          href="#main-content"
          className="brand"
          onClick={(event) => {
            event.preventDefault();
            go(() => guest ? navigateView("clash") : navigateContour("series"));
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
          <Icon name="chevron" size={15} className={collapsed ? undefined : "kr-chevron-left"} />
        </button>
      </div>

      <ThemeToggle />
      {more && (
        <details ref={tools} className="kr-secondary-tools"
          onToggle={event => {
            if (event.currentTarget.open) setMenuOpen(false);
            else if (rosterOpen) closeRoster();
          }}
          onKeyDown={event => {
            if (event.key !== "Escape" || !event.currentTarget.open) return;
            event.preventDefault();
            event.stopPropagation();
            if (rosterOpen) {
              closeRoster();
              event.currentTarget.querySelector<HTMLButtonElement>(".kr-roster-anchor button")?.focus();
            } else {
              event.currentTarget.open = false;
              event.currentTarget.querySelector("summary")?.focus();
            }
          }}>
          <summary className="kr-bar-pill">More</summary>
          <div className="kr-mobile-tools">{more}</div>
        </details>
      )}

      <button
        type="button"
        className="menu-toggle"
        ref={menuToggle}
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
          <ul className="kr-contour-group">
            {CONTOUR_ORDER.map((id) => {
              const meta = CONTOUR_META[id];
              const active = contour === id;
              return (
                <li key={id}>
                  <button
                    type="button"
                    className={`nav-item kr-contour-btn ${active ? "is-active" : ""}`}
                    aria-current={active ? "page" : undefined}
                    aria-label={meta.label}
                    title={collapsed ? meta.label : undefined}
                    onClick={() => go(() => navigateContour(id))}
                  >
                    <KaironIcon name={meta.icon} size={20} duotone={active} />
                    <span className={collapsed ? "sr-only" : "kr-nav-label"}>{meta.label}</span>
                    {guest && !collapsed && !FREE_VIEWS.has(meta.defaultView) && <small className="kr-pro">Pro</small>}
                  </button>
                </li>
              );
            })}
          </ul>
        )}

        {menuOpen && !needsSignIn && (
          <div className="kr-mobile-sublinks" aria-label="Quick section jump">
            {CONTOUR_META[contour].views
              .map((id) => (
                <button
                  key={id}
                  type="button"
                  className={`nav-item kr-mobile-subitem ${view === id ? "is-active" : ""}`}
                  aria-current={view === id ? "page" : undefined}
                  onClick={() => go(() => navigateView(id))}
                >
                  <span>{viewTitle(id, state)}</span>
                  {guest && !FREE_VIEWS.has(id) && <small className="kr-pro">Pro</small>}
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
        {manageSeries && <>
          <button type="button" className="nav-item kr-switch-series-btn kr-series-action"
            title="Series backups" aria-label="Series backups" disabled={busy}
            onClick={() => manageSeries("history")}>
            <Icon name="shield" size={18} />
            <span className={collapsed ? "sr-only" : "kr-nav-label"}>Series backups</span>
          </button>
          {state && <button type="button" className="nav-item kr-switch-series-btn kr-series-action"
            title="Back up this series and restart at Game 1" aria-label="Clear series"
            disabled={busy || offline || clearDisabled} onClick={() => go(() => manageSeries("clear"))}>
            <Icon name="rewind" size={18} />
            <span className={collapsed ? "sr-only" : "kr-nav-label"}>Clear series</span>
          </button>}
        </>}
        {!needsSignIn && (!collapsed || menuOpen) && (
          <label className="kr-role-preference">
            <input type="checkbox" checked={showRoleNames}
              onChange={event => onRoleNamesChange(event.target.checked)} />
            Show role names
          </label>
        )}
      </nav>

      {!guest && !collapsed && (
        <div className="sidebar-series">
          <span className="sidebar-section-label">ACTIVE SERIES</span>
          <div className="series-sidebar-icon">
            <KaironIcon name={isManual ? "contour-series" : "fearless-lock"} size={18} />
            <span>
              {seriesHeading}
              <small>{seriesSubline}</small>
              {state && !needsSignIn && contour === "series" && stageView(state.stage) !== view &&
                <small>Viewing {viewTitle(view, state)}</small>}
            </span>
          </div>
        </div>
      )}

      <div className="sidebar-bottom">
        <div className="local-status" title={guest ? "Free Competitive Mode" : isSharedMode ? "Shared staff workspace" : "Local development"}>
          <span className={`status-dot ${offline ? "dot-warning" : ""}`} />
          <span className={collapsed ? "sr-only" : undefined}>
            {guest ? "Free Competitive Mode" : isSharedMode ? "Shared staff workspace" : "Local development"}
          </span>
        </div>
      </div>
    </aside>
  );
}
