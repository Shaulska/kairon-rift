import { useCallback, useEffect, useRef, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import type { AuthStatusResponse } from "../../contracts/generated/http";
import { readStorage, writeStorage } from "./storage";
import { api, ApiError, authApi, type CreateSeriesBody } from "./api";
import { Icon } from "./Icons";
import { Brand, ThemeToggle, LegalNotice } from "./Design";
import { DraftSlot } from "./Champion";
import type { IconName } from "./Icons";
import type { WorkspaceSnapshot } from "./types";
import { DraftWorkspace } from "./DraftWorkspace";
import { PlanAssessment, PlanRevisionComparison } from "./PlanAssessment";
import { SeriesPlanning } from "./SeriesPlanning";
import { ScoutingPanel } from "./ScoutingPanel";
import PlanMonitorPanel, { CarriedAdaptationBanner } from "./PlanMonitorPanel";
import StrategicAgentPanel from "./StrategicAgentPanel";

type View = "draft" | "scouting" | "strategy" | "replay" | "review";
type Notice = {
  title: string;
  message: string;
  hint?: string | null;
  offline: boolean;
  stale: boolean;
  forbidden?: boolean;
};
const STORAGE_KEY = "rift-oracle.workspace.v1";
const PENDING_CREATE_KEY = "rift-oracle.pending-create.v1";
const RESERVED_WORKSPACES = new Set(["delayed-analysis", "timed-replay", "retrospective"]);
const SYNC_INTERVAL_MS = 3000;

function readWorkspaceIdFromUrl(): string | null {
  try {
    const raw = new URLSearchParams(window.location.search).get("workspace")?.trim() ?? "";
    if (!raw || RESERVED_WORKSPACES.has(raw)) return null;
    return raw;
  } catch {
    return null;
  }
}

function writeWorkspaceIdToUrl(workspaceId: string | null): void {
  try {
    const url = new URL(window.location.href);
    const current = url.searchParams.get("workspace");
    if (workspaceId) {
      if (current === workspaceId) return;
      url.searchParams.set("workspace", workspaceId);
    } else {
      if (!current || RESERVED_WORKSPACES.has(current)) return;
      url.searchParams.delete("workspace");
    }
    window.history.replaceState(null, "", url.pathname + url.search + url.hash);
  } catch {
    // Ignore history restrictions in sandboxed browsing contexts.
  }
}

function restoreCreation(): CreateSeriesBody | null {
  try {
    const body = JSON.parse(readStorage("sessionStorage", PENDING_CREATE_KEY) || "null");
    return body?.schema_version === "1.0" && typeof body.fixture_id === "string" && typeof body.idempotency_key === "string"
      ? body : null;
  } catch {
    return null;
  }
}

const navigation: {
  id: View;
  label: string;
  icon: IconName;
  caption: string;
}[] = [
  {
    id: "draft",
    label: "Draft workspace",
    icon: "draft",
    caption: "Build the composition",
  },
  {
    id: "scouting",
    label: "Opponent scouting",
    icon: "shield",
    caption: "Dated opponent profile",
  },
  {
    id: "strategy",
    label: "Strategy plan",
    icon: "plan",
    caption: "Set the intent",
  },
  {
    id: "replay",
    label: "Map replay",
    icon: "replay",
    caption: "Follow the conditions",
  },
  {
    id: "review",
    label: "Series review",
    icon: "review",
    caption: "Carry knowledge forward",
  },
];

function time(ms: number | null | undefined): string {
  if (ms == null) return "Not started";
  const seconds = Math.floor(ms / 1000);
  const fraction = ms % 1000;
  return `${Math.floor(seconds / 60)
    .toString()
    .padStart(2, "0")}:${(seconds % 60).toString().padStart(2, "0")}${fraction ? "." + String(fraction).padStart(3, "0") : ""}`;
}

function words(value: string | null | undefined): string {
  if (value == null) return "Not established";
  return value
    .toLowerCase()
    .replaceAll("_", " ")
    .replace(/^\w/, (character) => character.toUpperCase());
}

function stageView(stage: WorkspaceSnapshot["stage"]): View {
  return stage === "PLAN"
    ? "strategy"
    : stage === "REPLAY"
      ? "replay"
      : stage === "REVIEW" || stage === "COMPLETE"
        ? "review"
        : "draft";
}

function Badge({
  children,
  tone = "neutral",
  dot = false,
}: {
  children: ReactNode;
  tone?: "neutral" | "positive" | "warning" | "muted";
  dot?: boolean;
}) {
  return (
    <span className={`badge badge-${tone}`}>
      {dot && <span className="status-dot" />}
      {children}
    </span>
  );
}

function Button({
  children,
  onClick,
  disabled,
  variant = "primary",
  icon,
  className = "",
  title,
  type = "button",
}: {
  children: ReactNode;
  onClick?: () => void;
  disabled?: boolean;
  variant?: "primary" | "secondary" | "ghost";
  icon?: IconName;
  className?: string;
  title?: string;
  type?: "button" | "submit";
}) {
  return (
    <button
      type={type}
      className={`button button-${variant} ${className}`}
      onClick={onClick}
      disabled={disabled}
      title={title}
    >
      {children}
      {icon && <Icon name={icon} size={16} />}
    </button>
  );
}

function EmptyPanel({
  icon,
  title,
  children,
}: {
  icon: IconName;
  title: string;
  children: ReactNode;
}) {
  return (
    <div className="empty-panel">
      <span className="empty-icon">
        <Icon name={icon} size={25} />
      </span>
      <h3>{title}</h3>
      <p>{children}</p>
    </div>
  );
}

function StaffSignIn({
  busy,
  error,
  requestedWorkspace,
  onSignIn,
}: {
  busy: boolean;
  error: string | null;
  requestedWorkspace: string | null;
  onSignIn: (token: string) => Promise<void>;
}) {
  const [token, setToken] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleaned = token.trim();
    if (!cleaned || busy) return;
    setToken("");
    await onSignIn(cleaned);
  }

  return (
    <section className="panel auth-panel" aria-label="Staff sign-in">
      <div className="section-kicker">SHARED STAFF WORKSPACE</div>
      <h2>Sign in to Kairon Rift</h2>
      <p className="body-muted">
        Authorized private or club deployment. Sessions use an HttpOnly server
        cookie; staff tokens are never stored in browser storage.
      </p>
      {requestedWorkspace && (
        <p className="microcopy">
          After signing in, you will open shared workspace{" "}
          <code>{requestedWorkspace}</code> if authorized for your team.
        </p>
      )}
      {error && (
        <div className="notice" role="alert">
          <Icon name="info" size={20} />
          <div>
            <strong>Sign-in failed</strong>
            <p>{error}</p>
          </div>
        </div>
      )}
      <form className="auth-form" onSubmit={(event) => void submit(event)}>
        <label className="planning-field">
          Staff access token
          <input
            name="staff_token"
            type="password"
            autoComplete="off"
            spellCheck={false}
            required
            placeholder="Paste your team staff token"
            value={token}
            onChange={(event) => setToken(event.target.value)}
            disabled={busy}
          />
        </label>
        <div className="recommendation-actions">
          <Button type="submit" disabled={busy || !token.trim()} icon="lock">
            {busy ? "Verifying…" : "Sign in"}
          </Button>
        </div>
      </form>
    </section>
  );
}

export default function App() {
  const [auth, setAuth] = useState<AuthStatusResponse | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [authBusy, setAuthBusy] = useState(false);
  const [authError, setAuthError] = useState<string | null>(null);
  const [state, setState] = useState<WorkspaceSnapshot | null>(null);
  const [view, setView] = useState<View>("draft");
  const [busy, setBusy] = useState<string | null>(null);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [lastVerified, setLastVerified] = useState<string | null>(null);
  const [copyFeedback, setCopyFeedback] = useState<string | null>(null);
  const [contextOpen, setContextOpen] = useState(false);
  const [agentOpen, setAgentOpen] = useState(true);
  const [menuOpen, setMenuOpen] = useState(false);
  const [choosingScenario, setChoosingScenario] = useState(false);
  const [pendingCreate, setPendingCreate] = useState(restoreCreation);
  const requestSequence = useRef(0);
  const commandInFlight = useRef(false);
  const stateRef = useRef<WorkspaceSnapshot | null>(null);
  const noticeRef = useRef<Notice | null>(null);
  const busyRef = useRef<string | null>(null);
  const copyTimerRef = useRef<number | null>(null);
  const agentInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    noticeRef.current = notice;
  }, [notice]);

  useEffect(() => {
    busyRef.current = busy;
  }, [busy]);

  useEffect(() => {
    return () => {
      if (copyTimerRef.current !== null) window.clearTimeout(copyTimerRef.current);
    };
  }, []);

  const markVerifiedNow = useCallback(() => {
    setLastVerified(
      new Date().toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      }),
    );
  }, []);

  const accept = useCallback(
    (snapshot: WorkspaceSnapshot) => {
      stateRef.current = snapshot;
      setState(snapshot);
      writeStorage("localStorage", STORAGE_KEY, snapshot.workspace_id);
      writeWorkspaceIdToUrl(snapshot.workspace_id);
      markVerifiedNow();
    },
    [markVerifiedNow],
  );

  const report = useCallback((error: unknown) => {
    const failure =
      error instanceof ApiError
        ? error
        : new ApiError(
            "Something interrupted this operation. Refresh to retrieve the confirmed state.",
            "UNEXPECTED_ERROR",
            0,
          );
    if (failure.status === 401) {
      stateRef.current = null;
      setState(null);
      setAuth((prev) =>
        prev
          ? { ...prev, authenticated: false, principal: null, allowed_operations: [] }
          : {
              schema_version: "1.0",
              auth_mode: "SHARED_STAFF",
              authenticated: false,
              principal: null,
              allowed_operations: [],
            },
      );
      setAuthError(failure.message);
      setNotice(null);
      return;
    }
    const isForbiddenTeam = failure.status === 403 && failure.code === "FORBIDDEN_TEAM";
    const isForbiddenRole = failure.status === 403 && failure.code === "FORBIDDEN_ROLE";
    if (isForbiddenTeam) {
      stateRef.current = null;
      setState(null);
    }
    setNotice({
      title:
        failure.status === 409
          ? "This workspace changed"
          : isForbiddenTeam
            ? "Team access denied"
            : isForbiddenRole
              ? "Coach authority required"
              : failure.status === 0
                ? "Connection needs attention"
                : "Action could not be completed",
      message: failure.message,
      hint:
        failure.recoveryHint ??
        (failure.status === 409
          ? "Refresh the workspace, review the current state, then try again."
          : null),
      offline: failure.status === 0,
      stale: failure.status === 0 || failure.status === 409,
      forbidden: isForbiddenTeam || isForbiddenRole,
    });
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setAuthLoading(true);
    setAuthError(null);
    authApi
      .me(controller.signal)
      .then((status) => {
        if (!controller.signal.aborted) setAuth(status);
      })
      .catch((error) => {
        if (!controller.signal.aborted) report(error);
      })
      .finally(() => {
        if (!controller.signal.aborted) setAuthLoading(false);
      });
    return () => controller.abort();
  }, [report]);

  useEffect(() => {
    if (!auth?.authenticated) return;
    const urlWorkspaceId = readWorkspaceIdFromUrl();
    const saved = urlWorkspaceId ?? readStorage("localStorage", STORAGE_KEY);
    if (!saved) return;
    if (stateRef.current?.workspace_id === saved) return;
    const sequence = ++requestSequence.current;
    setBusy("Restoring workspace");
    setNotice(null);
    api
      .load(saved)
      .then((snapshot) => {
        if (sequence !== requestSequence.current) return;
        accept(snapshot);
        setView(stageView(snapshot.stage));
      })
      .catch((error) => {
        if (sequence !== requestSequence.current) return;
        if (
          !urlWorkspaceId &&
          auth.auth_mode === "SHARED_STAFF" &&
          error instanceof ApiError &&
          (error.status === 403 || error.status === 404)
        ) {
          writeStorage("localStorage", STORAGE_KEY, "");
          return;
        }
        report(error);
      })
      .finally(() => {
        if (sequence === requestSequence.current) setBusy(null);
      });
    return () => {
      requestSequence.current += 1;
    };
  }, [auth?.authenticated, auth?.auth_mode, auth?.principal?.actor_id, accept, report]);

  const syncLatest = useCallback(
    async (options?: { force?: boolean; silent?: boolean }) => {
      const id =
        stateRef.current?.workspace_id ??
        readWorkspaceIdFromUrl() ??
        readStorage("localStorage", STORAGE_KEY);
      if (!id || !auth?.authenticated || commandInFlight.current) return;
      const force = Boolean(options?.force);
      const silent = Boolean(options?.silent);
      try {
        const incoming = await api.load(id);
        const current = stateRef.current;
        const recKey = (snap: WorkspaceSnapshot) =>
          snap.recommendations
            .map((r) => `${r.recommendation_id}:${r.lifecycle}:${r.coach_response}:${r.latest_response_id ?? ""}`)
            .join("|");
        if (
          force ||
          !current ||
          incoming.workspace_id !== current.workspace_id ||
          incoming.context.state_version > current.context.state_version ||
          incoming.context_ref.context_hash !== current.context_ref.context_hash ||
          recKey(incoming) !== recKey(current)
        ) {
          accept(incoming);
        } else {
          markVerifiedNow();
        }
        if (force || noticeRef.current?.offline) {
          setNotice(null);
        }
      } catch (error) {
        if (error instanceof ApiError && (error.status === 401 || error.status === 403)) {
          report(error);
        } else if (!silent) {
          report(error);
        }
      }
    },
    [auth?.authenticated, accept, markVerifiedNow, report],
  );

  useEffect(() => {
    if (!auth?.authenticated || !state?.workspace_id) return;

    const handleOnline = () => {
      void syncLatest({ force: true, silent: false });
    };
    const handleOffline = () => {
      setNotice({
        title: "Connection needs attention",
        message: "Browser connection went offline. Saved state may be stale until reconnected.",
        hint: "Reconnect to the network or click Refresh to restore confirmed state.",
        offline: true,
        stale: true,
      });
    };
    const handleVisibility = () => {
      if (
        document.visibilityState === "visible" &&
        !noticeRef.current?.stale &&
        !busyRef.current &&
        !commandInFlight.current
      ) {
        void syncLatest({ force: false, silent: true });
      }
    };

    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);
    document.addEventListener("visibilitychange", handleVisibility);

    let timer: number | null = null;
    if (auth.auth_mode === "SHARED_STAFF") {
      timer = window.setInterval(() => {
        if (
          document.visibilityState === "visible" &&
          !noticeRef.current?.stale &&
          !busyRef.current &&
          !commandInFlight.current
        ) {
          void syncLatest({ force: false, silent: true });
        }
      }, SYNC_INTERVAL_MS);
    }

    return () => {
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
      document.removeEventListener("visibilitychange", handleVisibility);
      if (timer !== null) window.clearInterval(timer);
    };
  }, [auth?.authenticated, auth?.auth_mode, state?.workspace_id, syncLatest]);

  async function handleSignIn(token: string) {
    setAuthBusy(true);
    setAuthError(null);
    setNotice(null);
    try {
      const status = await authApi.signIn(token);
      setAuth(status);
    } catch (error) {
      setAuthError(
        error instanceof ApiError
          ? error.message
          : "Could not verify staff credentials.",
      );
    } finally {
      setAuthBusy(false);
    }
  }

  async function handleSignOut() {
    setAuthBusy(true);
    try {
      const status = await authApi.signOut();
      stateRef.current = null;
      setState(null);
      setNotice(null);
      setChoosingScenario(false);
      setPendingCreate(null);
      writeStorage("sessionStorage", PENDING_CREATE_KEY, "");
      writeStorage("localStorage", STORAGE_KEY, "");
      setAuth(status);
    } catch (error) {
      report(error);
    } finally {
      setAuthBusy(false);
    }
  }

  async function copyWorkspaceLink() {
    if (!state) return;
    const shareUrl = `${window.location.origin}${window.location.pathname}?workspace=${encodeURIComponent(state.workspace_id)}`;
    writeWorkspaceIdToUrl(state.workspace_id);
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

  async function create(fixtureId: string) {
    if (commandInFlight.current) return;
    commandInFlight.current = true;
    const body = pendingCreate ?? { schema_version: "1.0", fixture_id: fixtureId, idempotency_key: crypto.randomUUID() };
    setPendingCreate(body);
    writeStorage("sessionStorage", PENDING_CREATE_KEY, JSON.stringify(body));
    const sequence = ++requestSequence.current;
    setBusy("Creating synthetic series");
    setNotice(null);
    try {
      const snapshot = await api.create(body);
      if (sequence === requestSequence.current) {
        accept(snapshot);
        writeStorage("sessionStorage", PENDING_CREATE_KEY, "");
        setPendingCreate(null);
        setView("draft");
        setChoosingScenario(false);
      }
    } catch (error) {
      if (sequence === requestSequence.current) report(error);
    } finally {
      commandInFlight.current = false;
      if (sequence === requestSequence.current) setBusy(null);
    }
  }

  async function refresh() {
    const id =
      stateRef.current?.workspace_id ??
      readWorkspaceIdFromUrl() ??
      readStorage("localStorage", STORAGE_KEY);
    if (!id) return;
    const sequence = ++requestSequence.current;
    setBusy("Refreshing workspace");
    try {
      const snapshot = await api.load(id);
      if (sequence === requestSequence.current) {
        accept(snapshot);
        setNotice(null);
      }
    } catch (error) {
      if (sequence === requestSequence.current) report(error);
    } finally {
      if (sequence === requestSequence.current) setBusy(null);
    }
  }

  async function command(
    label: string,
    path: string,
    fields: Record<string, unknown> = {},
    nextView?: View,
  ) {
    const current = stateRef.current;
    if (!current || busy || commandInFlight.current || notice?.stale) return;
    commandInFlight.current = true;
    const sequence = ++requestSequence.current;
    setBusy(label);
    setNotice(null);
    try {
      const snapshot = await api.command(current, path, fields);
      if (sequence === requestSequence.current) {
        accept(snapshot);
        if (nextView) setView(nextView);
      }
    } catch (error) {
      if (sequence === requestSequence.current) report(error);
    } finally {
      commandInFlight.current = false;
      if (sequence === requestSequence.current) setBusy(null);
    }
  }

  async function completeDraft() {
    let current = stateRef.current;
    if (!current || busy || commandInFlight.current || notice?.stale) return;
    commandInFlight.current = true;
    const sequence = ++requestSequence.current;
    setBusy("Completing legal fixture draft");
    setNotice(null);
    try {
      for (
        let action = 0;
        action < 20 && !current.draft.complete;
        action += 1
      ) {
        const next = current.draft.next_action;
        const choice = current.draft.pool.find(
          (champion) => champion.available,
        );
        if (!next || !choice)
          throw new ApiError(
            "No legal fixture action is available. Refresh and inspect the draft restrictions.",
            "NO_FEASIBLE_ACTION",
            422,
          );
        current = await api.command(
          current,
          `/v1/drafts/${encodeURIComponent(current.draft.draft_id)}/actions`,
          {
            expected_draft_version: current.draft.draft_version,
            action: { ...next, champion_id: choice.champion_id },
          },
        );
        if (sequence !== requestSequence.current) return;
        accept(current);
      }
    } catch (error) {
      if (sequence === requestSequence.current) report(error);
    } finally {
      commandInFlight.current = false;
      if (sequence === requestSequence.current) setBusy(null);
    }
  }

  const allowed = new Set(auth?.allowed_operations ?? []);
  const isSharedMode = auth?.auth_mode === "SHARED_STAFF";
  const needsSignIn = isSharedMode && !auth?.authenticated;
  const canCreate = !auth || allowed.has("workspace.create");
  const canValidate = !auth || allowed.has("draft.validate");
  const canAssess = !auth || allowed.has("workspace.assess");
  const canAttachScouting = !auth || allowed.has("workspace.attach_scouting");
  const canSelectBranch = !auth || allowed.has("workspace.select_branch");
  const canCommitDraft = !auth || allowed.has("draft.action");
  const canLockDraft = !auth || allowed.has("draft.lock");
  const canActivatePlan = !auth || allowed.has("plan.activate");
  const canControlReplay = !auth || allowed.has("replay.command");
  const canRespond = !auth || allowed.has("recommendation.response");
  const canConfirmReview = !auth || allowed.has("map.review");
  const canAdaptReview = !auth || allowed.has("workspace.review_adapt");
  const canNextMap = !auth || allowed.has("workspace.next-map");

  const disabled = Boolean(busy || notice?.stale);
  const nameFor = (id: string) =>
    state?.series.teams.find((team) => team.team_id === id)?.name ?? id;
  const championFor = (id: string) =>
    state?.draft.pool.find((champion) => champion.champion_id === id)?.name ??
    id;

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">
        Skip to workspace
      </a>
      <aside className="sidebar">
        <a
          href="#main-content"
          className="brand"
          onClick={() => setView("draft")}
          aria-label="Kairon Rift draft workspace"
        >
          <Brand />
        </a>
        <button className="menu-toggle" aria-expanded={menuOpen} aria-controls="workspace-sections" onClick={() => setMenuOpen(!menuOpen)}>
          <Icon name="grid" size={16} /> Workspace
        </button>
        <div className="sidebar-section-label">Coach workspace</div>
        <nav id="workspace-sections" className={menuOpen ? "is-open" : ""} aria-label="Workspace sections">
          {state && !needsSignIn && navigation.map((item) => (
            <button
              key={item.id}
              className={`nav-item ${view === item.id ? "is-active" : ""}`}
              aria-current={view === item.id ? "page" : undefined}
              aria-label={item.label}
              onClick={() => { setView(item.id); setMenuOpen(false); setChoosingScenario(false); }}
            >
              <Icon name={item.icon} size={19} />
              <span>{item.label}</span>
              {view === item.id && <span className="nav-indicator" />}
            </button>
          ))}
          <a className="nav-item" href="?workspace=timed-replay"><Icon name="eye" size={19} /><span>Timed replay</span></a>
          <a className="nav-item" href="?workspace=retrospective"><Icon name="eye" size={19} /><span>Source-backed review</span></a>
          {state && !needsSignIn && canCreate && (
            <button className="nav-item" disabled={Boolean(busy)} onClick={() => { setChoosingScenario(true); setMenuOpen(false); }}>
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
              className={`status-dot ${notice?.offline ? "dot-warning" : ""}`}
            />
            {isSharedMode ? "Shared staff workspace" : "Local development"}
          </div>
        </div>
      </aside>

      <div className="main-shell">
        <header className="topbar">
          <div className="breadcrumb">
            Workspace <Icon name="chevron" size={13} />
            <span>{needsSignIn ? "Staff sign-in" : state ? "Synthetic series" : "Getting started"}</span>
          </div>
          <div className="topbar-tools">
            {isSharedMode && auth?.authenticated && auth.principal && (
              <>
                <span className="staff-pill" data-testid="staff-identity">
                  <strong>{auth.principal.display_name}</strong>
                  <span>{auth.principal.role}</span>
                  {auth.principal.team_id && <span>{auth.principal.team_id}</span>}
                </span>
                <button
                  type="button"
                  className="staff-signout"
                  onClick={() => void handleSignOut()}
                  disabled={authBusy || Boolean(busy)}
                >
                  Sign out
                </button>
              </>
            )}
            <ThemeToggle />
            <Badge tone="warning" dot>
              Synthetic fixture
            </Badge>
            <span className="topbar-divider" />
            <button
              className="icon-button"
              onClick={refresh}
              disabled={
                Boolean(busy) ||
                needsSignIn ||
                (!state && !readWorkspaceIdFromUrl() && !readStorage("localStorage", STORAGE_KEY))
              }
              aria-label="Refresh workspace"
              title="Refresh confirmed server state"
            >
              <Icon
                name="refresh"
                className={busy === "Refreshing workspace" ? "spin" : ""}
              />
            </button>
          </div>
        </header>

        <main id="main-content" className="main-content">
          <div className="page-heading">
            <div>
              <h1>
                {needsSignIn
                  ? "Staff sign-in"
                  : state && !choosingScenario
                    ? navigation.find((item) => item.id === view)?.label
                    : "Series preparation"}
              </h1>
            </div>
            {state && !choosingScenario && !needsSignIn && (
              <div className="page-heading-actions">
                <button
                  type="button"
                  className="context-button copy-link-button"
                  onClick={() => void copyWorkspaceLink()}
                >
                  <Icon name="branch" size={16} />
                  Copy workspace link
                </button>
                {copyFeedback && (
                  <span className="copy-feedback" role="status" aria-live="polite">
                    {copyFeedback}
                  </span>
                )}
                <button
                  type="button"
                  className="context-button"
                  onClick={() => {
                    setAgentOpen(true);
                    window.requestAnimationFrame(() => {
                      document.getElementById("strategic-agent-panel")?.scrollIntoView({
                        behavior: "smooth",
                        block: "nearest",
                      });
                      agentInputRef.current?.focus();
                    });
                  }}
                >
                  <Icon name="plan" size={16} />
                  Ask Kairon
                </button>
                <button
                  className={`context-button ${contextOpen ? "is-open" : ""}`}
                  onClick={() => setContextOpen(!contextOpen)}
                  aria-controls="workspace-evidence"
                  aria-expanded={contextOpen}
                >
                  <Icon name="info" size={16} />
                  Evidence <Icon name="chevron" size={14} />
                </button>
              </div>
            )}
          </div>

          {notice && !needsSignIn && (
            <div
              className={`notice ${notice.offline ? "notice-offline" : ""}`}
              role="alert"
            >
              <Icon name="info" size={20} />
              <div>
                <strong>{notice.title}</strong>
                <p>{notice.message}</p>
                {notice.hint && <p>{notice.hint}</p>}
                {state && !pendingCreate && notice.stale && (
                  <p>
                    Saved view from {lastVerified ?? "the previous session"}.
                    Coaching actions are paused until the current server state
                    is refreshed.
                  </p>
                )}
              </div>
              {notice.forbidden && !state ? (
                <Button
                  onClick={() => {
                    writeWorkspaceIdToUrl(null);
                    writeStorage("localStorage", STORAGE_KEY, "");
                    setNotice(null);
                  }}
                  variant="secondary"
                  disabled={Boolean(busy)}
                >
                  Open your team workspace
                </Button>
              ) : (
                !pendingCreate &&
                (state || readWorkspaceIdFromUrl() || readStorage("localStorage", STORAGE_KEY)) && (
                  <Button onClick={refresh} variant="secondary" disabled={Boolean(busy)} icon="refresh">
                    Refresh
                  </Button>
                )
              )}
            </div>
          )}
          {busy && (
            <div className="operation-status" role="status" aria-live="polite">
              <span className="loading-dot" />
              {busy}…
            </div>
          )}

          {authLoading && !auth ? (
            <div className="operation-status" role="status" aria-live="polite">
              <span className="loading-dot" />
              Checking staff session…
            </div>
          ) : needsSignIn ? (
            <StaffSignIn
              busy={authBusy}
              error={authError}
              requestedWorkspace={readWorkspaceIdFromUrl()}
              onSignIn={handleSignIn}
            />
          ) : notice?.forbidden && !state && readWorkspaceIdFromUrl() ? (
            <section className="panel" aria-label="Workspace access restricted">
              <EmptyPanel icon="lock" title="Team isolation active">
                This shared workspace belongs to another team. No draft, scouting,
                or plan state is displayed outside the authorized team.
              </EmptyPanel>
            </section>
          ) : pendingCreate && !busy ? (
            <section className="panel" aria-label="Pending series creation">
              <h2>Recover series creation</h2>
              <p>The creation request for {pendingCreate.fixture_id} has no confirmed reply.</p>
              <Button onClick={() => void create(pendingCreate.fixture_id)}>Retry series creation</Button>
              <Button variant="ghost" onClick={() => {
                writeStorage("sessionStorage", PENDING_CREATE_KEY, "");
                setPendingCreate(null);
                setNotice(null);
                setChoosingScenario(true);
              }}>Start a different series</Button>
            </section>
          ) : !state || choosingScenario ? (
            <Welcome
              busy={Boolean(busy)}
              canCreate={canCreate}
              onCreate={create}
              onReturn={state ? () => setChoosingScenario(false) : undefined}
            />
          ) : (
            <>
              <section
                className="series-strip"
                aria-label="Current series context"
              >
                <div className="matchup">
                  <div className="team-crest crest-a">
                    {state.series.teams[0]?.name.slice(0, 1)}
                  </div>
                  <span className="team-name">
                    {state.series.teams[0]?.name}
                  </span>
                  <div className="series-score">
                    <strong>{state.series.teams[0]?.score}</strong>
                    <span>:</span>
                    <strong>{state.series.teams[1]?.score}</strong>
                  </div>
                  <span className="team-name">
                    {state.series.teams[1]?.name}
                  </span>
                  <div className="team-crest crest-b">
                    {state.series.teams[1]?.name.slice(0, 1)}
                  </div>
                </div>
                <div className="series-meta">
                  <span>
                    Map <strong>{state.series.game_no}</strong> · {state.series.max_games ? `Best of ${state.series.max_games}` : "Format unavailable"} · first to {state.series.wins_required}
                  </span>
                  <span className="meta-divider" />
                  <span>{words(state.context.mode)}</span>
                  <span>{!state.series.reachable_games ? "Reachability unavailable" : state.series.reachable_games.length
                    ? `Reachable maps · ${state.series.reachable_games.join(", ")}`
                    : "No remaining maps"}</span>
                  <Badge
                    tone={state.stage === "COMPLETE" ? "positive" : "neutral"}
                  >
                    {state.stage === "COMPLETE"
                      ? "Series complete"
                      : "Custom Fearless"}
                  </Badge>
                </div>
              </section>

              <section id="workspace-evidence" className="context-panel panel" hidden={!contextOpen}>
                <div className="panel-heading">
                  <h2>Reproducible context</h2>
                  <Badge tone="muted">
                    {state.context.perspective.kind === "TEAM"
                      ? "Team perspective"
                      : "Observer perspective"}
                  </Badge>
                </div>
                <dl className="context-grid">
                  <div>
                    <dt>Available as of</dt>
                    <dd>{state.context.as_of}</dd>
                  </div>
                  <div>
                    <dt>Model status</dt>
                    <dd>{state.model_result.message}</dd>
                  </div>
                  <div>
                    <dt>Ruleset</dt>
                    <dd>{state.ruleset.label}</dd>
                  </div>
                  <div>
                    <dt>Patch</dt>
                    <dd>
                      {state.context.patch_id ??
                        "Not established · synthetic fixture"}
                    </dd>
                  </div>
                  <div>
                    <dt>Current map plan</dt>
                    <dd>
                      {state.context.plan_id
                        ? `Version ${state.context.plan_version}`
                        : "Awaiting map plan activation"}
                    </dd>
                  </div>
                  <div>
                    <dt>Active series intent</dt>
                    <dd>{state.active_series_plan ? `v${state.active_series_plan.plan_version} · ${state.active_series_plan.series_intent}` : "Awaiting coach activation"}</dd>
                  </div>
                  <div>
                    <dt>History cutoff</dt>
                    <dd>{state.context.history_cutoff}</dd>
                  </div>
                  <div>
                    <dt>Availability basis</dt>
                    <dd>{words(state.context.availability_basis)}</dd>
                  </div>
                  <div>
                    <dt>State revision</dt>
                    <dd>{state.context.state_version}</dd>
                  </div>
                  <div>
                    <dt>Branch</dt>
                    <dd>{state.context.branch_id}</dd>
                  </div>
                  <div>
                    <dt>Execution generation</dt>
                    <dd>{state.context.generation_id}</dd>
                  </div>
                  <div>
                    <dt>Snapshot</dt>
                    <dd>{state.context.snapshot_hash}</dd>
                  </div>
                  <div>
                    <dt>Visibility</dt>
                    <dd>{state.context.visibility_scope}</dd>
                  </div>
                </dl>
                <p className="microcopy">{state.notice}</p>
              </section>

              <div className="workspace-layout">
                <div className="workspace-primary">
                  {(view === "draft" || (view === "review" && state.stage === "DRAFT")) && (
                    <div hidden={view !== "draft"}>
                      {state.carried_adaptation && (
                        <CarriedAdaptationBanner adaptation={state.carried_adaptation} />
                      )}
                      <DraftWorkspace
                      key={state.draft.draft_id}
                      state={state}
                      stale={Boolean(notice?.stale)}
                      onStale={report}
                      busy={busy}
                      disabled={disabled}
                      canValidate={canValidate}
                      canCommitDraft={canCommitDraft}
                      canLockDraft={canLockDraft}
                      nameFor={nameFor}
                      championFor={championFor}
                      onFill={completeDraft}
                      onAssess={() => setView("strategy")}
                      onPick={(championId) => {
                        const next = state.draft.next_action;
                        if (next)
                          void command(
                            `Committing ${next.kind.toLowerCase()}`,
                            `/v1/drafts/${encodeURIComponent(state.draft.draft_id)}/actions`,
                            {
                              expected_draft_version: state.draft.draft_version,
                              action: { ...next, champion_id: championId },
                            },
                          );
                      }}
                      onLock={() =>
                        void command(
                          "Locking draft",
                          `/v1/drafts/${encodeURIComponent(state.draft.draft_id)}/lock`,
                          { expected_draft_version: state.draft.draft_version },
                          "strategy",
                        )
                      }
                      onContinue={() =>
                        setView(stageView(state.stage))
                      }
                    /></div>
                  )}
                  {view === "scouting" && (
                    <ScoutingPanel
                      state={state}
                      disabled={disabled}
                      canAttachScouting={canAttachScouting}
                      onAttach={(finding) =>
                        void command(
                          "Attaching scouting finding",
                          `/v1/workspaces/${encodeURIComponent(state.workspace_id)}/assessment`,
                          { operation: "ATTACH_SCOUTING", scouting_finding: finding },
                        )
                      }
                      onStrategy={() => setView("strategy")}
                      onAuthError={report}
                    />
                  )}
                  {view === "strategy" && (
                    <>
                    {(state.plan || state.draft.actions.length > 0) && !(state.assessment && state.stage === "DRAFT") && (
                    <StrategyPanel
                      state={state}
                      disabled={disabled}
                      canActivate={canActivatePlan}
                      onActivate={() => {
                        if (state.plan)
                          void command(
                            "Activating coach plan",
                            `/v1/plans/${encodeURIComponent(state.plan.plan_id)}/activate`,
                            {
                              expected_plan_version: state.plan.plan_version,
                              selected_revision: state.plan.plan_version,
                              originating_context_hash:
                                state.plan.originating_context_ref.context_hash,
                            },
                            "replay",
                          );
                      }}
                      onDraft={() => setView("draft")}
                      onReplay={() => setView("replay")}
                    />
                    )}
                    {(state.attached_scouting_findings?.length ?? 0) > 0 && (
                      <section className="panel scouting-panel" aria-label="Attached scouting assumptions">
                        <div className="scouting-card-head">
                          <div>
                            <p className="section-kicker">DATED SCOUTING EVIDENCE · ATTACHED TO PLAN</p>
                            <h2>Attached opponent assumptions ({state.attached_scouting_findings?.length})</h2>
                          </div>
                          <Button variant="secondary" onClick={() => setView("scouting")}>
                            Open opponent scouting
                          </Button>
                        </div>
                        <ul className="scouting-attached-list">
                          {state.attached_scouting_findings?.map((item) => (
                            <li key={item.finding_id} className="scouting-attached-item">
                              <div className="scouting-card-head">
                                <strong>{item.decision_effect} · {item.target_assumption}</strong>
                                <div className="scouting-badges">
                                  <Badge tone={item.decision_effect === "CONFIRMS" ? "positive" : "warning"}>
                                    {item.decision_effect}
                                  </Badge>
                                  <Badge tone="muted">{item.evidence_basis}</Badge>
                                  <Badge tone="muted">n={item.denominator}</Badge>
                                </div>
                              </div>
                              <p className="body-muted">
                                {item.team_name} · as of {item.as_of} · {item.summary}
                              </p>
                            </li>
                          ))}
                        </ul>
                      </section>
                    )}
                    <PlanAssessment
                      key={state.draft.draft_id}
                      state={state}
                      disabled={disabled}
                      canAssess={canAssess}
                      canSelectBranch={canSelectBranch}
                      championFor={championFor}
                      nameFor={nameFor}
                      submit={(fields) => void command("Saving plan assessment", `/v1/workspaces/${encodeURIComponent(state.workspace_id)}/assessment`, fields, fields.operation === "MANUAL_DRAFT" ? "draft" : undefined)}
                    />
                    {state.revision_comparison && <PlanRevisionComparison state={state} championFor={championFor} />}
                    <SeriesPlanning state={state} championFor={championFor} nameFor={nameFor} />
                    </>
                  )}
                  {view === "replay" && (
                    <ReplayPanel
                      state={state}
                      disabled={disabled}
                      canControlReplay={canControlReplay}
                      canRespond={canRespond}
                      canConfirmReview={canConfirmReview}
                      onStep={() => {
                        if (state.replay)
                          void command(
                            "Advancing replay",
                            `/v1/replay/sessions/${encodeURIComponent(state.replay.session_id)}/commands`,
                            { command: "step" },
                          );
                      }}
                      onReset={() => {
                        if (state.replay)
                          void command(
                            "Rewinding replay",
                            `/v1/replay/sessions/${encodeURIComponent(state.replay.session_id)}/commands`,
                            { command: "reset" },
                          );
                      }}
                      onSeek={(cursor) => {
                        if (state.replay)
                          void command(
                            "Seeking replay",
                            `/v1/replay/sessions/${encodeURIComponent(state.replay.session_id)}/commands`,
                            { command: "seek", cursor_game_ms: cursor },
                          );
                      }}
                      onReview={() =>
                        void command(
                          "Confirming map result",
                          `/v1/maps/${encodeURIComponent(state.context.map_id ?? "")}/review`,
                          {},
                          "review",
                        )
                      }
                      onPlan={() => setView("strategy")}
                      onResponse={(recommendation, response) =>
                        void command(
                          "Saving coach response",
                          `/v1/recommendations/${encodeURIComponent(recommendation.recommendation_id)}/responses`,
                          { response, expected_response_id: recommendation.latest_response_id ?? null },
                        )
                      }
                      onAuthError={report}
                    />
                  )}
                  {view === "review" && (
                    <ReviewPanel key={state.context.map_id}
                      state={state}
                      disabled={disabled}
                      canAdaptReview={canAdaptReview}
                      canActivatePlan={canActivatePlan}
                      canNextMap={canNextMap}
                      canCreate={canCreate}
                      nameFor={nameFor}
                      championFor={championFor}
                      onReplay={() => setView("replay")}
                      onDraft={() => setView("draft")}
                      onAdaptReview={(markId, alternativeId, coachNote) =>
                        void command(
                          "Proposing next-map adaptation",
                          `/v1/workspaces/${encodeURIComponent(state.workspace_id)}/review/adapt`,
                          {
                            mark_id: markId,
                            alternative_id: alternativeId,
                            ...(coachNote ? { coach_note: coachNote } : {}),
                          },
                        )
                      }
                      onActivatePlan={() => {
                        if (state.plan)
                          void command(
                            "Activating adapted plan revision",
                            `/v1/plans/${encodeURIComponent(state.plan.plan_id)}/activate`,
                            {
                              expected_plan_version: state.plan.plan_version,
                              selected_revision: state.plan.plan_version,
                              originating_context_hash:
                                state.plan.originating_context_ref.context_hash,
                            },
                          );
                      }}
                      onNext={(reserve) =>
                        void command(
                          "Preparing next map",
                          `/v1/workspaces/${encodeURIComponent(state.workspace_id)}/next-map`,
                          reserve ? { reserve_pick: reserve } : {},
                          "draft",
                        )
                      }
                      onCreate={() => setChoosingScenario(true)}
                      onAuthError={report}
                    />
                  )}
                  <StrategicAgentPanel
                    state={state}
                    activeView={view}
                    expanded={agentOpen}
                    onToggleExpanded={() => setAgentOpen((open) => !open)}
                    inputRef={agentInputRef}
                    onAuthError={report}
                  />
                </div>


              </div>
              <footer className="workspace-footer">
                <span>
                  <span
                    className={`status-dot ${notice?.offline ? "dot-warning" : ""}`}
                  />
                  {notice?.stale
                    ? "Saved view · refresh required"
                    : `Server state verified${lastVerified ? ` at ${lastVerified}` : ""}`}
                </span>

              </footer>
            </>
          )}
        </main>
        <LegalNotice />
      </div>
    </div>
  );
}

function Welcome({
  busy,
  canCreate = true,
  onCreate,
  onReturn,
}: {
  busy: boolean;
  canCreate?: boolean;
  onCreate: (fixtureId: string) => void;
  onReturn?: () => void;
}) {
  const [fixtureId, setFixtureId] = useState("connected-two-map-v1");
  return (
    <>
      <section className="welcome-panel panel">
        <div className="welcome-copy">
          <div className="section-kicker">SYNTHETIC REHEARSAL</div>
          <h2>Aurora vs Ember</h2>
          <p>Choose a fictional series, compare draft plans and review each confirmed result.</p>
          <label className="planning-field">Rehearsal scenario
            <select value={fixtureId} onChange={event => setFixtureId(event.target.value)} disabled={busy || !canCreate}>
              <option value="connected-two-map-v1">Original two-map rehearsal</option>
              <optgroup label="First Selection · Best of 3">
                <option value="rehearsal-first-selection-bo3">First Selection · Red picks first</option>
                <option value="rehearsal-first-selection-unresolved">First Selection · Draft priority unknown</option>
                <option value="rehearsal-first-selection-unknown-side">First Selection · Map sides unknown</option>
              </optgroup>
              {([["bo3", 3, "abc"], ["bo5", 5, "abcdef"]] as const).map(([format, maps, variants]) =>
                <optgroup key={format} label={`Best of ${maps}`}>
                  {[...variants].map(id => <option key={id} value={`rehearsal-${format}-${id}`}>Best of {maps} · Scenario {id.toUpperCase()}</option>)}
                </optgroup>)}
            </select>
          </label>
          <div className="recommendation-actions">
            <Button
              onClick={() => onCreate(fixtureId)}
              disabled={busy || !canCreate}
              title={!canCreate ? "Coach or Analyst role required" : undefined}
              icon="arrow"
            >
              Create synthetic series
            </Button>
            {onReturn && <Button onClick={onReturn} disabled={busy} variant="ghost">Return to workspace</Button>}
          </div>
          {!canCreate && (
            <p className="role-authority-hint">
              Read-only viewer role · open a shared workspace link from your team.
            </p>
          )}
        </div>
        <div className="prepare-maps" aria-label="Rehearsal maps">
          <div><span>Map 1</span><strong>Opening draft</strong><small>Compare two legal compositions or draft turn by turn</small></div>
          <div><span>Later maps</span><strong>Carryover draft</strong><small>Confirmed picks leave both teams’ pools</small></div>
        </div>
      </section>
      <section className="panel prepare-observer">
        <Icon name="eye" size={24} />
        <div><h2>Local retrospective</h2><p>Inspect an admitted map at its recorded cutoff. Available with the source-enabled server.</p></div>
        <a className="button button-secondary" href="?workspace=retrospective">Open observer <Icon name="arrow" size={16} /></a>
      </section>
    </>
  );
}

function StrategyPanel({
  state,
  disabled,
  canActivate = true,
  onActivate,
  onDraft,
  onReplay,
}: {
  state: WorkspaceSnapshot;
  disabled: boolean;
  canActivate?: boolean;
  onActivate: () => void;
  onDraft: () => void;
  onReplay: () => void;
}) {
  const plan = state.plan;
  if (!plan)
    return (
      <section className="panel">
        <EmptyPanel icon="plan" title="Your plan starts with the draft">
          Lock a legal composition to create the first proposed plan. You will
          review and activate it before the replay begins.
        </EmptyPanel>
        <div className="empty-action">
          <Button onClick={onDraft} variant="secondary" icon="arrow">
            Open draft workspace
          </Button>
        </div>
      </section>
    );
  const active = plan.lifecycle === "ACTIVE";
  const activationBlocked = state.draft.locked && !canActivate;
  return (
    <section className="panel strategy-panel">
      <div className="panel-heading">
        <div>
          <div className="section-kicker">
            MAP {state.series.game_no} · PLAN V{plan.plan_version}
          </div>
          <h2>{plan.title}</h2>
        </div>
        <Badge tone={active ? "positive" : "warning"} dot>
          {active ? "Coach activated" : "Proposed revision"}
        </Badge>
      </div>
      <div className="strategy-intent">
        <span className="section-kicker">SERIES INTENT</span>
        <p>{plan.series_intent}</p>
      </div>
      <div className="strategy-section">
        <h3>Map objectives</h3>
        <ol className="objective-list">
          {plan.map_objectives.map((objective, index) => (
            <li key={index}>
              <span>{String(index + 1).padStart(2, "0")}</span>
              <p>{objective}</p>
            </li>
          ))}
        </ol>
      </div>
      <div className="strategy-section">
        {state.assessment?.selected_branch_id && <>
          <h3>Fallback</h3><p>{plan.scenario_options.join(" ")}</p>
          <details className="planning-details"><summary>Selected draft, conditions and sources</summary>
            <ul>{[...plan.constraints, ...plan.assumptions].map(line => <li key={line}>{line}</li>)}</ul>
            <p>Sources · {plan.evidence_ids.join(", ")}</p>
          </details>
        </>}
        <h3>{plan.parent_version === null ? "Proposed opening" : "Plan revision"}</h3>
        <p className="revision-line">{plan.parent_version === null ? "Initial version" : `Previous v${plan.parent_version} → ${plan.lifecycle.toLowerCase()} v${plan.plan_version}`}</p>
        <div className="reason-block">
          <Icon name="branch" size={20} />
          <p>{plan.change_reason}</p>
        </div>
      </div>
      <div className="strategy-section">
        <h3>Activation & authority</h3>
        <p className="body-muted">
          {state.active_series_plan && !active && <>Series intent v{state.active_series_plan.plan_version} stays active until you activate this revision. </>}
          The plan sets strategic intent. Replay observations can open or close
          an action window. A proposed change of intent always needs your
          activation.
        </p>
      </div>
      <div className="plan-activation">
        <div>
          <Icon name={active ? "check" : "shield"} size={22} />
          <p>
            <strong>
              {active
                ? "This plan is active for the current map."
                : "Proposed plan awaits activation."}
            </strong>
            <span>
              {active
                ? "Follow the replay to see how its conditions change."
                : state.draft.locked
                  ? canActivate
                    ? "Activate this revision to start the map replay."
                    : "Coach authority required to activate strategic plans."
                  : "Complete and lock the current draft before activating this revision."}
            </span>
          </p>
        </div>
        {active ? (
          <Button onClick={onReplay} icon="arrow">
            Open map replay
          </Button>
        ) : (
          <div className="role-action-group">
            <Button
              onClick={state.draft.locked ? onActivate : onDraft}
              disabled={disabled || activationBlocked}
              title={activationBlocked ? "Coach authority required" : undefined}
              icon={state.draft.locked ? "check" : "arrow"}
            >
              {state.draft.locked ? "Activate plan" : "Complete the draft"}
            </Button>
            {activationBlocked && (
              <span className="role-authority-hint">Coach authority required</span>
            )}
          </div>
        )}
      </div>
    </section>
  );
}

function ReplayPanel({
  state,
  disabled,
  canControlReplay = true,
  canRespond = true,
  canConfirmReview = true,
  onStep,
  onReset,
  onSeek,
  onReview,
  onPlan,
  onResponse,
  onAuthError,
}: {
  state: WorkspaceSnapshot;
  disabled: boolean;
  canControlReplay?: boolean;
  canRespond?: boolean;
  canConfirmReview?: boolean;
  onStep: () => void;
  onReset: () => void;
  onSeek: (cursor: number) => void;
  onReview: () => void;
  onPlan: () => void;
  onResponse: (recommendation: WorkspaceSnapshot["recommendations"][number], response: string) => void;
  onAuthError?: (error: unknown) => void;
}) {
  const replay = state.replay;
  if (!replay)
    return (
      <section className="panel">
        <EmptyPanel icon="replay" title="Set the intent before the map">
          Activate the proposed plan to start this controlled replay. Events
          will become available at their recorded disclosure times.
        </EmptyPanel>
        <div className="empty-action">
          <Button onClick={onPlan} variant="secondary" icon="arrow">
            Review strategy plan
          </Button>
        </div>
      </section>
    );
  const active = state.stage === "REPLAY";
  const window = state.timing_window;
  const preview = replay.outcome_preview;
  const relevant = state.recommendations.filter(
    (recommendation) => recommendation.lifecycle === "ACTIVE",
  );
  const prior = state.recommendations.filter(
    (recommendation) => recommendation.lifecycle !== "ACTIVE",
  );
  return (
    <>
      <section className="panel replay-panel">
        <div className="panel-heading">
          <div>
            <div className="section-kicker">AS KNOWN THEN</div>
            <h2>Replay timeline</h2>
          </div>
          <Badge tone={active ? "positive" : "muted"} dot>
            {active ? "Controlled replay" : "Review snapshot"}
          </Badge>
        </div>
        <div className="replay-clock">
          <span className="clock-label">MAP TIME</span>
          <strong>{time(replay.cursor_game_ms)}</strong>
        </div>
        {active && <section className="clock-decision" aria-label="Current plan decision">
          <h3>{window?.goal ?? state.plan?.map_objectives.at(-1)}</h3>
          <strong>{window ? words(window.status) : "No scheduled window"}</strong>
          <p>{window?.status_reason ?? "Reassess manually. No automatic option is scheduled."}</p>
          {window && <p>Start {time(window.earliest_game_ms)}–{time(window.latest_start_game_ms)} · Ready by {time(window.latest_game_ms)} ({window.preparation_lead_time / 1000}s preparation)</p>}
          {window?.status !== "OPEN" && <p><strong>Fallback</strong> · {window?.fallback ?? state.plan?.scenario_options[0]}</p>}
          {relevant.map(recommendation => <div key={recommendation.recommendation_id}>
            {recommendation.coach_response !== "PENDING" && <p>Coach response · {words(recommendation.coach_response)} · Execution unknown</p>}
            {recommendation.coach_response === "PENDING" && (
              <div className="recommendation-actions">
                {recommendation.kind === "ACTION_OPTION" ? (
                  <>
                    <Button
                      onClick={() =>
                        onResponse(recommendation, "ACCEPTED")
                      }
                      disabled={disabled || !active || !canRespond}
                      title={!canRespond ? "Coach authority required" : undefined}
                      icon="check"
                    >
                      Accept option
                    </Button>
                    <Button
                      onClick={() =>
                        onResponse(recommendation, "DEFERRED")
                      }
                      disabled={disabled || !active || !canRespond}
                      title={!canRespond ? "Coach authority required" : undefined}
                      variant="secondary"
                    >
                      Defer
                    </Button>
                    <Button
                      onClick={() =>
                        onResponse(recommendation, "REJECTED")
                      }
                      disabled={disabled || !active || !canRespond}
                      title={!canRespond ? "Coach authority required" : undefined}
                      variant="ghost"
                    >
                      Reject
                    </Button>
                  </>
                ) : (
                  <Button
                    onClick={() =>
                      onResponse(
                        recommendation,
                        "ACKNOWLEDGED",
                      )
                    }
                    disabled={disabled || !active || !canRespond}
                    title={!canRespond ? "Coach authority required" : undefined}
                    variant="secondary"
                    icon="check"
                  >
                    Acknowledge check
                  </Button>
                )}
                {!canRespond && (
                  <span className="role-authority-hint">Coach authority required</span>
                )}
              </div>
            )}
          </div>)}
        </section>}
        <div className="replay-timeline">
          <div className="timeline-track">
            <div
              style={{
                width: `${replay.max_game_ms > 0 ? (replay.cursor_game_ms / replay.max_game_ms) * 100 : 0}%`,
              }}
            />
          </div>
          <div className="checkpoint-buttons">
            {replay.checkpoints.map((checkpoint) => (
              <button
                key={checkpoint.game_ms}
                onClick={() => onSeek(checkpoint.game_ms)}
                className={`${checkpoint.game_ms <= replay.cursor_game_ms ? "is-revealed" : ""} ${checkpoint.game_ms === replay.cursor_game_ms ? "is-current" : ""}`}
                disabled={disabled || !active || !canControlReplay}
                title={!canControlReplay ? "Coach authority required" : checkpoint.label}
                aria-label={`Seek to ${time(checkpoint.game_ms)}`}
              >
                <span />
                <small>{time(checkpoint.game_ms)}</small>
              </button>
            ))}
          </div>
        </div>
        <div className="replay-controls">
          <Button
            variant="ghost"
            onClick={onReset}
            disabled={disabled || !active || !canControlReplay || replay.cursor_game_ms === 0}
            title={!canControlReplay ? "Coach authority required" : undefined}
            icon="rewind"
          >
            Rewind
          </Button>
          <Button
            onClick={onStep}
            disabled={
              disabled || !active || !canControlReplay || replay.cursor_game_ms >= replay.max_game_ms
            }
            title={!canControlReplay ? "Coach authority required" : undefined}
            icon="play"
          >
            Next checkpoint
          </Button>
          {!canControlReplay && active && (
            <span className="role-authority-hint">Coach authority required</span>
          )}
        </div>
        <div className="observations">
          <h3>Known conditions</h3>
          <div className="fact-grid">
            {[
              {
                key: "mid_priority" as const,
                label: "Mid priority",
                icon: "arrow" as const,
              },
              {
                key: "river_vision" as const,
                label: "River vision",
                icon: "eye" as const,
              },
              {
                key: "objective_spawned" as const,
                label: "Objective present",
                icon: "clock" as const,
              },
            ].map(({ key, label, icon }) => {
              const fact = replay.facts[key];
              return (
                <div
                  className={`fact-card ${fact.value === true ? "is-positive" : fact.value === false ? "is-negative" : ""}`}
                  key={key}
                >
                  <Icon name={icon} size={18} />
                  <span>{label}</span>
                  <strong>
                    {fact.value === null
                      ? "Unknown"
                      : fact.value
                        ? "Confirmed"
                        : "Not satisfied"}
                  </strong>
                  {fact.value === null && (
                    <small>
                      {fact.missing_reason
                        ? words(fact.missing_reason)
                        : "Not observed"}
                    </small>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </section>

      <PlanMonitorPanel state={state} mode="replay" disabled={disabled} onAuthError={onAuthError} />

      <section className="panel recommendations-panel">
        <div className="panel-heading">
          <div>
            <div className="section-kicker">CONNECTED TO YOUR PLAN</div>
            <h2>Decision window</h2>
          </div>
          <span className="subtle-count">{relevant.length} active</span>
        </div>
        {relevant.length === 0 && (
          <div className="advice-empty">
            <Icon name="shield" size={24} />
            <div>
              <h3>No actionable option right now</h3>
              <p>
                Required conditions are unknown, unmet, or outside the current
                window. Your active plan remains available.
              </p>
            </div>
          </div>
        )}
        {relevant.map((recommendation) => (
          <article
            className="recommendation"
            key={`${recommendation.recommendation_id}:${recommendation.revision}`}
          >
            <div className="recommendation-top">
              <Badge
                tone={
                  recommendation.kind === "ACTION_OPTION"
                    ? "positive"
                    : "neutral"
                }
              >
                {words(recommendation.kind)}
              </Badge>

            </div>
            <h3>{recommendation.action_text}</h3>
            <p>{recommendation.goal}</p>
            <div className="recommendation-basis">
              <Icon
                name={recommendation.kind === "ACTION_OPTION" ? "plan" : "info"}
                size={14}
              />
              {recommendation.kind === "ACTION_OPTION"
                ? `${words(recommendation.action_basis)} · current prerequisites checked`
                : "Information check · no action admitted"}
            </div>
            <div className="decision-ledger">
              <div>
                <span>Coach response</span>
                <strong>{words(recommendation.coach_response)}</strong>
              </div>
              <div>
                <span>Observed execution</span>
                <strong>{words(recommendation.execution_status)}</strong>
              </div>
            </div>
            <p className="microcopy">
              {recommendation.kind === "ACTION_OPTION"
                ? "Accepting records your intent. Execution requires separate evidence."
                : "Acknowledging records that you have seen the check. Missing conditions remain unknown."}
            </p>
          </article>
        ))}
        {prior.length > 0 && (
          <details className="past-options">
            <summary>
              Earlier options <span>{prior.length}</span>
              <Icon name="chevron" size={14} />
            </summary>
            <div>
              {prior.map((recommendation) => (
                <div
                  className="past-option"
                  key={`${recommendation.recommendation_id}:${recommendation.revision}`}
                >
                  <div>
                    <Badge tone="warning">
                      {words(recommendation.lifecycle)}
                    </Badge>
                    <strong>{recommendation.action_text}</strong>
                  </div>
                  <p>
                    {recommendation.withdrawal_reason
                      ? words(recommendation.withdrawal_reason)
                      : recommendation.reason_codes.map(words).join(" · ")}
                  </p>
                  <span>
                    Coach: {words(recommendation.coach_response)} · execution:{" "}
                    {words(recommendation.execution_status)}
                  </span>
                </div>
              ))}
            </div>
          </details>
        )}
      </section>

      {preview && active && (
        <section className="result-ready">
          <div className="result-ready-icon">
            <Icon name="check" size={24} />
          </div>
          <div>
            <div className="section-kicker">MAP COMPLETION DISCLOSED</div>
            <h3>{state.series.teams.find(team => team.team_id === preview.winner_team_id)?.name} wins map {preview.game_no}</h3>
            <p>
              {state.series.teams.map(team => team.name).join(" / ")} · Current score {state.series.teams.map(team => preview.current_scores[team.team_id]).join("–")}
              {" · "}After confirmation {state.series.teams.map(team => preview.projected_scores[team.team_id]).join("–")}.
              {" "}Event {preview.event_id} disclosed at {time(preview.available_game_ms)}. Confirm to record the score and Fearless picks.
            </p>
          </div>
          <div className="role-action-group">
            <Button
              onClick={onReview}
              disabled={disabled || !canConfirmReview}
              title={!canConfirmReview ? "Coach authority required" : undefined}
              icon="arrow"
            >
              Confirm result & review
            </Button>
            {!canConfirmReview && (
              <span className="role-authority-hint">Coach authority required</span>
            )}
          </div>
        </section>
      )}

      <section className="panel event-panel">
        <div className="panel-heading">
          <h2>Observation trail</h2>
          <Badge tone="muted">{replay.revealed_events.length} disclosed</Badge>
        </div>
        {replay.revealed_events.length === 0 ? (
          <p className="empty-events">
            No observations have been disclosed at this cursor.
          </p>
        ) : (
          <ol className="event-list">
            {replay.revealed_events.map((event) => (
              <li key={event.event_id}>
                <time>{time(event.game_ms)}</time>
                <span className="event-dot" />
                <div>
                  <p>{event.label}</p>
                  {event.available_game_ms !== event.game_ms && (
                    <small>Available at {time(event.available_game_ms)}</small>
                  )}
                </div>
              </li>
            ))}
          </ol>
        )}
      </section>
    </>
  );
}

function SavedReviews({ state, onDraft, nameFor }: {
  state: WorkspaceSnapshot; onDraft: () => void; nameFor: (id: string) => string;
}) {
  const [map, setMap] = useState("");
  const [saved, setSaved] = useState<WorkspaceSnapshot | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    if (!map) return;
    let current = true;
    api.review(state.workspace_id, map).then(result => {
      if (current) setSaved(result);
    }).catch(() => {
      if (current) setError("Could not load the saved review. Select the map again to retry.");
    });
    return () => { current = false; };
  }, [state.workspace_id, map]);
  const responses = new Map<string, WorkspaceSnapshot["recommendations"][number]>();
  for (const row of saved?.recommendations ?? []) {
    const responseId = row.latest_response_id ?? row.recommendation_id;
    if (row.coach_response !== "PENDING" && !responses.has(responseId)) responses.set(responseId, row);
  }
  return <section className="panel planning-panel" aria-label="Saved map reviews">
    <h2>Confirmed map reviews</h2>
    <label className="planning-field">Map to review
      <select value={map} onChange={event => { setSaved(null); setError(""); setMap(event.target.value); }}>
        <option value="">Choose a confirmed map</option>
        {state.series.completed_maps.map(item => <option key={item.map_id} value={item.map_id}>Map {item.game_no}</option>)}
      </select>
    </label>
    {error && <p role="alert">{error}</p>}
    {map && !saved && !error && <p role="status">Loading saved review…</p>}
    {saved?.review && <>
      <h3>{nameFor(saved.review.winner_team_id)} won map {saved.review.game_no}</h3>
      <p>Accepted options · {saved.review.accepted_options} · Observed execution · {saved.review.observed_executions ?? "Unknown"}</p>
      <p>Original review cutoff · {time(saved.replay?.cursor_game_ms)} · {saved.context.as_of}</p>
      <p>Saved snapshot · {saved.context_ref.immutable_context_id} · {saved.context_ref.context_hash}</p>
      <details open><summary>Coach responses and original observations</summary>
        {responses.size === 0 && <p>No coach response recorded.</p>}
        {Array.from(responses.values()).map(row =>
          <p key={row.recommendation_id}>{row.action_text} · Coach response · {words(row.coach_response)}
            {" · "}{row.context_ref.immutable_context_id}</p>)}
        {saved.replay?.revealed_events.map(event => <p key={event.event_id}>{time(event.available_game_ms)} · {event.label}</p>)}
      </details>
    </>}
    <Button onClick={onDraft} variant="secondary">Return to current draft</Button>
  </section>;
}

function ReviewPanel({
  state,
  disabled,
  canAdaptReview = true,
  canActivatePlan = true,
  canNextMap = true,
  canCreate = true,
  nameFor,
  championFor,
  onDraft,
  onReplay,
  onAdaptReview,
  onActivatePlan,
  onNext,
  onCreate,
  onAuthError,
}: {
  state: WorkspaceSnapshot;
  disabled: boolean;
  canAdaptReview?: boolean;
  canActivatePlan?: boolean;
  canNextMap?: boolean;
  canCreate?: boolean;
  nameFor: (id: string) => string;
  championFor: (id: string) => string;
  onReplay: () => void;
  onAdaptReview: (markId: string, alternativeId: string, coachNote?: string) => void;
  onActivatePlan: () => void;
  onNext: (reserve?: string) => void;
  onDraft: () => void;
  onCreate: () => void;
  onAuthError?: (error: unknown) => void;
}) {
  const comparison = state.revision_comparison;
  const [reserve, setReserve] = useState(comparison?.proposed_intent.flexible_pick ?? "");
  const review = state.review;
  if (!review)
    return state.series.completed_maps.length ? <SavedReviews state={state} onDraft={onDraft} nameFor={nameFor} /> : (
      <section className="panel">
        <EmptyPanel icon="review" title="The review follows the evidence">
          Complete the replay and confirm the disclosed map result. The series
          score and next-map pool change only after that confirmation.
        </EmptyPanel>
        <div className="empty-action">
          <Button onClick={onReplay} variant="secondary" icon="arrow">
            Open map replay
          </Button>
        </div>
      </section>
    );
  const picks = Object.values(state.draft.picks).flat();
  return (
    <>
      <section className="panel review-panel">
        <div className="panel-heading">
          <div>
            <div className="section-kicker">
              MAP {review.game_no} · CONFIRMED REVIEW
            </div>
            <h2>Map review</h2>
          </div>
          <Badge tone="positive" dot>
            {state.stage === "COMPLETE" ? "Series complete" : "Map complete"}
          </Badge>
        </div>
        <div className="review-result">
          <span className="result-mark">
            <Icon name="check" size={25} />
          </span>
          <div>
            <span className="section-kicker">CONFIRMED FIXTURE WINNER</span>
            <h3>{nameFor(review.winner_team_id)}</h3>
          </div>
          <div className="review-score">
            {state.series.teams[0]?.score}
            <span>:</span>
            {state.series.teams[1]?.score}
          </div>
        </div>
        <p className="review-summary">{review.summary}</p>
        {state.revision_comparison && <PlanRevisionComparison state={state} championFor={championFor} />}
        <div className="review-metrics">
          <div>
            <span>Accepted options</span>
            <strong>{review.accepted_options}</strong>
            <small>Coach intent recorded</small>
          </div>
          <div>
            <span>Observed executions</span>
            <strong
              className={
                review.observed_executions === null ? "metric-text" : undefined
              }
            >
              {review.observed_executions ?? "Unknown"}
            </strong>
            <small>Separate execution evidence</small>
          </div>
          <div>
            <span>Model conclusion</span>
            <strong className="metric-text">Unavailable</strong>
            <small>No causal benefit inferred</small>
          </div>
        </div>
        <div className="strategy-section">
          <h3>What changes next</h3>
          <ul className="lessons-list">
            {review.lessons.map((lesson, index) => (
              <li key={index}>
                <Icon name="arrow" size={16} />
                <span>{lesson}</span>
              </li>
            ))}
          </ul>
        </div>
        <div className="history-pool">
          <div>
            <h3>Confirmed map picks</h3>
            <p>
              {state.stage === "COMPLETE"
                ? "This map closed the series."
                : "Both teams’ picks leave the next pool. This map’s bans expire."}
            </p>
          </div>
          <div className="history-champions">
            {picks.map((id) => (
              <DraftSlot key={id} name={championFor(id)} label="Confirmed pick" fallbackLabel="Fictional champion" compact />
            ))}
          </div>
        </div>
        {!state.revision_comparison && review.next_pool && review.next_pool.length > 0 && (
          <details className="planning-details"><summary>Next-map pool for both teams ({review.next_pool.length})</summary>
            <p>{review.next_pool.map(championFor).join(", ")}</p>
          </details>
        )}
        <PlanMonitorPanel
          state={state}
          mode="review"
          disabled={disabled}
          canAdaptReview={canAdaptReview}
          canActivatePlan={canActivatePlan}
          onAdaptReview={onAdaptReview}
          onActivatePlan={onActivatePlan}
          onAuthError={onAuthError}
        />
        <div className="review-next">
          <div>
            <strong>
              {state.stage === "COMPLETE"
                ? "The connected rehearsal is complete."
                : "The next map starts from this evidence."}
            </strong>
            <p>
              {state.stage === "COMPLETE"
                ? "Your decisions and review remain saved in this workspace."
                : "A revised plan will be proposed. You will activate it after the next draft."}
            </p>
          </div>
          {state.stage === "COMPLETE" ? (
            <div className="role-action-group">
              <Button
                onClick={onCreate}
                disabled={disabled || !canCreate}
                title={!canCreate ? "Coach or Analyst role required" : undefined}
                variant="secondary"
                icon="arrow"
              >
                New synthetic series
              </Button>
              {!canCreate && (
                <span className="role-authority-hint">Coach or Analyst role required</span>
              )}
            </div>
          ) : (
            <div className="role-action-group">
              {comparison && <label className="planning-field">Reserve for the next draft
                <select value={reserve} onChange={event => setReserve(event.target.value)} disabled={disabled || !canNextMap}>
                  {comparison.next_pool.filter(id => id !== comparison.proposed_intent.required_pick).map(id =>
                    <option key={id} value={id}>{championFor(id)}</option>)}
                </select><small>Preparing the map confirms this reserve in the proposed plan.</small>
              </label>}
              <Button
                onClick={() => onNext(comparison ? reserve : undefined)}
                disabled={disabled || !canNextMap}
                title={!canNextMap ? "Coach authority required" : undefined}
                icon="arrow"
              >
                Prepare map {state.series.game_no + 1}
              </Button>
              {!canNextMap && (
                <span className="role-authority-hint">Coach authority required</span>
              )}
            </div>
          )}
        </div>
      </section>
    </>
  );
}
