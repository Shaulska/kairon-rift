// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { useEffect, useRef, useState } from "react";
import type { AuthStatusResponse, HostedSessionView } from "../../contracts/generated/http";
import { ApiError, authApi } from "./api";
import { Icon } from "./Icons";
import { ThemeToggle } from "./Design";
import { KaironIcon } from "./components/icons";
import type { WorkspaceSnapshot } from "./types";
import { Badge } from "./WorkspaceUi";
import {
  CONTOUR_META,
  type Contour,
  type DensityMode,
  type PeekTab,
  type View,
} from "./WorkspaceShellContext";

export function WorkspaceTopbar({
  auth,
  authBusy,
  onTeamSignIn,
  busy,
  state,
  contour,
  view,
  density,
  peekTab,
  agentOpen,
  stale,
  needsSignIn,
  canRefresh,
  refresh,
  handleSignOut,
  onSwitchTeam,
  onSessionRevoked,
  onExport,
  onOpenPalette,
  onTogglePeek,
  onOpenAgent,
  onChangeDensity,
  syncUrl,
}: {
  auth: AuthStatusResponse | null;
  authBusy: boolean;
  onTeamSignIn?: () => void;
  busy: string | null;
  state: WorkspaceSnapshot | null;
  contour: Contour;
  view: View;
  density: DensityMode;
  peekTab: PeekTab | null;
  agentOpen: boolean;
  stale: boolean;
  needsSignIn: boolean;
  canRefresh: boolean;
  refresh: () => void;
  handleSignOut: () => void;
  onSwitchTeam: (team: string | null) => void;
  onSessionRevoked?: () => void;
  onExport?: () => void;
  onOpenPalette: () => void;
  onTogglePeek: (tab: PeekTab) => void;
  onOpenAgent?: () => void;
  onChangeDensity: (next: DensityMode) => void;
  syncUrl: (workspaceId: string) => void;
}) {
  const [copyFeedback, setCopyFeedback] = useState<string | null>(null);
  const copyTimerRef = useRef<number | null>(null);
  const profile = useRef<HTMLDetailsElement>(null);
  useEffect(() => {
    function closeOutside(event: Event) {
      const menu = profile.current;
      if (menu?.open && event.target instanceof Node && !menu.contains(event.target)) menu.open = false;
    }
    document.addEventListener("pointerdown", closeOutside);
    document.addEventListener("focusin", closeOutside);
    return () => {
      document.removeEventListener("pointerdown", closeOutside);
      document.removeEventListener("focusin", closeOutside);
    };
  }, []);
  const [sessionsOpen, setSessionsOpen] = useState(false);
  const [sessionsLoading, setSessionsLoading] = useState(false);
  const [sessionsBusy, setSessionsBusy] = useState(false);
  const [sessionsError, setSessionsError] = useState<string | null>(null);
  const [sessions, setSessions] = useState<HostedSessionView[]>([]);

  useEffect(() => {
    return () => {
      if (copyTimerRef.current !== null) window.clearTimeout(copyTimerRef.current);
    };
  }, []);

  useEffect(() => {
    if (!sessionsOpen || auth?.auth_mode !== "HOSTED_TEAM" || !auth.authenticated) return;
    const controller = new AbortController();
    setSessionsLoading(true);
    setSessionsError(null);
    authApi
      .listSessions(controller.signal)
      .then((res) => {
        if (!controller.signal.aborted) setSessions(res.sessions);
      })
      .catch((err) => {
        if (!controller.signal.aborted) {
          setSessionsError(err instanceof ApiError ? err.message : "Could not load active sessions.");
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setSessionsLoading(false);
      });
    return () => controller.abort();
  }, [sessionsOpen, auth?.auth_mode, auth?.authenticated]);

  async function endHostedSession(sessionId: string | null, isCurrent: boolean) {
    setSessionsBusy(true);
    setSessionsError(null);
    try {
      await authApi.endSession(
        sessionId === null ? { all_sessions: true } : { session_id: sessionId, all_sessions: false },
      );
      if (sessionId === null || isCurrent) {
        setSessionsOpen(false);
        setSessions([]);
        onSessionRevoked?.();
      } else {
        setSessions((prev) => prev.filter((item) => item.session_id !== sessionId));
      }
    } catch (err) {
      setSessionsError(err instanceof ApiError ? err.message : "Could not terminate session.");
    } finally {
      setSessionsBusy(false);
    }
  }

  async function copyWorkspaceLink() {
    if (!state) return;
    const shareUrl = `${window.location.origin}${window.location.pathname}?workspace=${encodeURIComponent(state.workspace_id)}`;
    syncUrl(state.workspace_id);
    let label = "Link copied";
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(shareUrl);
      } else {
        label = "URL ready in address bar";
      }
    } catch {
      label = "URL ready in address bar";
    }
    setCopyFeedback(label);
    if (copyTimerRef.current !== null) window.clearTimeout(copyTimerRef.current);
    copyTimerRef.current = window.setTimeout(() => setCopyFeedback(null), 2600);
  }

  const displayName = auth?.principal?.display_name ?? "";
  const [firstName, secondName] = displayName.trim().split(/\s+/);
  const compactName = secondName && firstName.length <= 7 ? firstName + " " + Array.from(secondName)[0] + "."
    : firstName.length <= 10 ? firstName : "Account";
  const isSharedMode = Boolean(auth && auth.auth_mode !== "LOCAL_LOOPBACK");
  const [phone, setPhone] = useState(() => window.matchMedia("(max-width: 600px)").matches);
  useEffect(() => {
    const query = window.matchMedia("(max-width: 600px)");
    const change = () => setPhone(query.matches);
    query.addEventListener("change", change);
    return () => query.removeEventListener("change", change);
  }, []);
  const isManual = state?.series.origin === "MANUAL";
  const poolTotal = state?.draft.pool.length ?? 0;
  const poolOpen = state?.draft.pool.filter((c) => c.available).length ?? 0;
  const poolExcluded = poolTotal - poolOpen;
  const showAgentEntry = Boolean(
    state &&
      !needsSignIn &&
      onOpenAgent &&
      view !== "research" &&
      view !== "meta" &&
      view !== "matchups" &&
      view !== "playbook" &&
      view !== "clash" &&
      view !== "forge" &&
      view !== "signals",
  );
  const matchupLabel =
    state && state.series.teams.length >= 2
      ? `${state.series.teams[0].name} vs ${state.series.teams[1].name}`
      : null;

  return (
    <header className="topbar kr-global-bar kr-liquid-z2">
      <div className="kr-bar-left">
        <div className="breadcrumb">
          <span className={matchupLabel && !needsSignIn ? "kr-hide-narrow-desktop" : undefined}>
            {needsSignIn ? "Staff sign-in" : CONTOUR_META[contour].label}
          </span>
          {matchupLabel && !needsSignIn && (
            <>
              <span className="kr-hide-narrow-desktop" aria-hidden="true">
                <Icon name="chevron" size={12} />
              </span>
              <span className="kr-bar-matchup">{matchupLabel}</span>
            </>
          )}
        </div>
        {!needsSignIn &&
          (state ? (
            isManual ? (
              <Badge tone="accent">
                Manual BO{state.series.max_games ?? 3} · Patch {state.context.patch_id ?? "custom"}
              </Badge>
            ) : (
              <Badge tone="warning" dot>
                Synthetic fixture
              </Badge>
            )
          ) : (
            onTeamSignIn ? <Badge tone="accent">Free Tier</Badge> : <Badge tone="muted">No active series</Badge>
          ))}
      </div>

      <div className="topbar-tools kr-bar-right">
        {!needsSignIn && state && (
          <>
            <button
              type="button"
              className={`kr-bar-pill ${peekTab === "pool" ? "is-active" : ""}`}
              aria-expanded={peekTab === "pool"}
              onClick={() => onTogglePeek("pool")}
              title="Open Fearless pool and carried notes drawer"
            >
              <KaironIcon name="fearless-lock" size={14} />
              <span>
                {poolExcluded > 0 ? `${poolExcluded} excluded` : `${poolOpen}/${poolTotal} open`}
              </span>
            </button>

            <div className="kr-density-toggle" role="group" aria-label="Density mode">
              <button
                type="button"
                aria-pressed={density === "coach"}
                onClick={() => onChangeDensity("coach")}
              >
                Coach
              </button>
              <button
                type="button"
                aria-pressed={density === "analyst"}
                onClick={() => onChangeDensity("analyst")}
              >
                Analyst
              </button>
            </div>

            {showAgentEntry && (
              <button
                type="button"
                className={`kr-bar-pill ${agentOpen ? "is-active" : ""}`}
                disabled={stale}
                aria-expanded={agentOpen}
                aria-controls="strategic-agent-panel"
                onClick={onOpenAgent}
              >
                <Icon name="plan" size={14} />
                <span>Ask Kairon</span>
              </button>
            )}

            <button
              type="button"
              className={`kr-bar-pill ${peekTab === "evidence" ? "is-active" : ""}`}
              aria-label="Evidence"
              title="Evidence"
              aria-controls="workspace-evidence"
              aria-expanded={peekTab === "evidence"}
              onClick={() => onTogglePeek("evidence")}
            >
              <Icon name="info" size={18} />
            </button>

            <details open={!phone} className="kr-secondary-tools" onKeyDown={e => {
              if (e.key === "Escape") {
                if (phone) e.currentTarget.open = false;
                e.currentTarget.querySelector("summary")?.focus();
              }
            }} onBlur={e => {
              if (phone && !e.currentTarget.contains(e.relatedTarget as Node | null)) e.currentTarget.open = false;
            }}>
              <summary className="kr-bar-pill">Share</summary>
              <div onClick={e => { const details = e.currentTarget.closest("details"); if (phone && details) details.open = false; }}>
            <button
              className="kr-bar-pill export-trigger"
              type="button"
              onClick={onExport}
              disabled={!onExport}
              aria-label="Export brief"
              title="Export brief"
            >
              <Icon name="external" size={17} />
              <span className="kr-hide-compact">Export brief</span>
            </button>

            <button
              type="button"
              className="kr-bar-pill copy-link-button"
              onClick={() => void copyWorkspaceLink()}
              aria-label="Copy workspace link"
              title="Copy workspace link"
            >
              <Icon name="copy" size={17} />
              <span className="kr-hide-compact">Copy link</span>
            </button>
              </div>
            </details>
            {copyFeedback && (
              <span className="copy-feedback" role="status" aria-live="polite">
                {copyFeedback}
              </span>
            )}
          </>
        )}

        {!needsSignIn && (
          <button
            type="button"
            className="kr-bar-pill kr-kbd-trigger kr-search-trigger"
            onClick={onOpenPalette}
            aria-label="Command palette"
            title="Search views & commands (⌘K / Ctrl+K)"
          >
            <Icon name="search" size={15} />
            <span className="kr-search-label">Search…</span>
            <kbd className="kr-search-kbd">⌘K</kbd>
          </button>
        )}

        {isSharedMode && auth?.authenticated && auth.principal && (
          <>
            <details ref={profile} className="kr-profile" onKeyDown={event => {
              if (event.key === "Escape" && event.currentTarget.open) {
                event.stopPropagation();
                event.currentTarget.open = false;
                event.currentTarget.querySelector("summary")?.focus();
              }
            }}>
              <summary className="kr-bar-pill" data-testid="staff-identity" title={displayName}>
                <span aria-hidden="true" className="kr-account-name">{displayName.length <= 22 ? displayName : compactName}</span>
                <span aria-hidden="true" className="kr-account-short">{compactName}</span>
                <span aria-hidden="true">▾</span>
                <span className="sr-only">{displayName} · {auth.principal.role ?? "ADMIN"} · {auth.principal.team_id ?? "Personal only"}</span>
              </summary>
              <div className="kr-profile-menu">
            <span className="staff-pill">
              <strong>{auth.principal.display_name}</strong>
              <span>{auth.principal.role ?? "ADMIN"}</span>
              <span>{auth.principal.team_id ?? "Personal only"}</span>
            </span>
            {Boolean(auth.memberships?.length) && (
              <select
                aria-label="Active team"
                className="brief-control account-team kr-bar-select"
                value={auth.principal.team_id ?? ""}
                disabled={authBusy || Boolean(busy)}
                onChange={(event) => onSwitchTeam(event.target.value || null)}
              >
                {auth.auth_mode !== "HOSTED_TEAM" && <option value="">Personal only</option>}
                {auth.memberships?.map((m) => (
                  <option key={m.team_id} value={m.team_id}>
                    {m.team_id} · {m.role}
                  </option>
                ))}
              </select>
            )}
            {auth.auth_mode === "HOSTED_TEAM" && (
              <div className="sessions-anchor">
                <button
                  type="button"
                  className={`kr-bar-pill ${sessionsOpen ? "is-active" : ""}`}
                  aria-expanded={sessionsOpen}
                  aria-haspopup="dialog"
                  onClick={() => setSessionsOpen((open) => !open)}
                  disabled={authBusy || Boolean(busy)}
                >
                  <Icon name="lock" size={14} />
                  <span>Sessions</span>
                </button>
                {sessionsOpen && (
                  <div className="sessions-popover" role="dialog" aria-label="Active sessions">
                    <div className="sessions-popover-head">
                      <strong>Active sessions</strong>
                      <button
                        type="button"
                        className="kr-bar-btn"
                        onClick={() => setSessionsOpen(false)}
                        aria-label="Close active sessions"
                      >
                        Close
                      </button>
                    </div>
                    {sessionsError && <p role="alert">{sessionsError}</p>}
                    {sessionsLoading ? (
                      <p className="microcopy">Loading active sessions…</p>
                    ) : sessions.length === 0 ? (
                      <p className="microcopy">No active sessions found.</p>
                    ) : (
                      <ul className="sessions-list">
                        {sessions.map((item) => (
                          <li key={item.session_id} className="session-row">
                            <div className="session-row-meta">
                              <strong>
                                {item.team_id} · {item.role ?? "ADMIN"}
                                {item.current ? " (Current)" : ""}
                              </strong>
                              <span className="kr-mono-meta">
                                {item.session_id} · expires {item.expires_at.slice(0, 16).replace("T", " ")}Z
                              </span>
                            </div>
                            <button
                              type="button"
                              className="kr-bar-btn"
                              disabled={sessionsBusy}
                              onClick={() => void endHostedSession(item.session_id, item.current)}
                            >
                              Sign out session
                            </button>
                          </li>
                        ))}
                      </ul>
                    )}
                    <div className="sessions-popover-foot">
                      <button
                        type="button"
                        className="staff-signout kr-bar-btn"
                        disabled={sessionsBusy}
                        onClick={() => void endHostedSession(null, true)}
                      >
                        Sign out all sessions
                      </button>
                    </div>
                  </div>
                )}
              </div>
            )}
            <button
              type="button"
              className="staff-signout kr-bar-btn"
              onClick={() => void handleSignOut()}
              disabled={authBusy || Boolean(busy)}
            >
              Sign out
            </button>
              </div>
            </details>
          </>
        )}

        <ThemeToggle />

        {onTeamSignIn ? <button type="button" className="button button-primary kr-team-signin" onClick={onTeamSignIn}>
          Team sign-in
        </button> : <button
          type="button"
          className="icon-button kr-bar-icon"
          onClick={refresh}
          disabled={Boolean(busy) || needsSignIn || !canRefresh}
          aria-label="Refresh workspace"
          title="Refresh confirmed server state"
        >
          <Icon name="refresh" className={busy === "Refreshing workspace" ? "spin" : ""} size={16} />
        </button>}
      </div>
    </header>
  );
}
