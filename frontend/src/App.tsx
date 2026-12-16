// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { lazy, Suspense, useCallback, useEffect, useRef, useState } from "react";
import type { AuthStatusResponse } from "../../contracts/generated/http";
import { readStorage, writeStorage } from "./storage";
import { api, ApiError, authApi, type CreateSeriesBody } from "./api";
import { Icon } from "./Icons";
import { LegalNotice } from "./Design";
import type { WorkspaceSnapshot } from "./types";
import { Button, EmptyPanel } from "./WorkspaceUi";
import { type View, WorkspaceSidebar, stageView, viewTitle } from "./WorkspaceSidebar";
import { WorkspaceTopbar } from "./WorkspaceTopbar";
import { WorkspaceContext } from "./WorkspaceContext";
import { SoloqScrimsPanel } from "./SoloqScrimsPanel";
import { DraftForgePanel } from "./DraftForgePanel";
import { PlaybookPanel } from "./PlaybookPanel";
import { StaffSignIn, Welcome, type SignIn } from "./ScenarioChooser";
import { WorkspaceViews } from "./WorkspaceViews";
import { WorkspaceHeading } from "./WorkspaceHeading";
import { ExportModal } from "./ExportModal";

const StrategicAgentPanel = lazy(() => import("./StrategicAgentPanel"));

type Notice = {
  title: string;
  message: string;
  hint?: string | null;
  offline: boolean;
  stale: boolean;
  refreshOnSync?: boolean;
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
    if (body?.schema_version !== "1.0" || typeof body.idempotency_key !== "string") return null;
    if (body.origin === "MANUAL" && body.manual_setup && typeof body.manual_setup === "object") {
      return body;
    }
    if (typeof body.fixture_id === "string") return body;
    return null;
  } catch {
    return null;
  }
}

export default function App() {
  const [auth, setAuth] = useState<AuthStatusResponse | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [authBusy, setAuthBusy] = useState(false);
  const [authError, setAuthError] = useState<string | null>(null);
  const [state, setState] = useState<WorkspaceSnapshot | null>(null);
  const [view, setView] = useState<View>("draft");
  const [busy, setBusy] = useState<string | null>(null);
  const [notice, renderNotice] = useState<Notice | null>(null);
  const [lastVerified, setLastVerified] = useState<string | null>(null);
  const [contextOpen, setContextOpen] = useState(false);
  const [agentOpen, setAgentOpen] = useState(true);
  const [exportOpen, setExportOpen] = useState(false);
  const [choosingScenario, setChoosingScenario] = useState(false);
  const [pendingCreate, setPendingCreate] = useState(restoreCreation);
  const requestSequence = useRef(0);
  const commandInFlight = useRef(false);
  const stateRef = useRef<WorkspaceSnapshot | null>(null);
  const noticeRef = useRef<Notice | null>(null);
  const busyRef = useRef<string | null>(null);
  const agentInputRef = useRef<HTMLInputElement | null>(null);
  const stale = Boolean(notice?.stale);

  useEffect(() => {
    if (stale) setExportOpen(false);
  }, [stale]);

  // A conflict must invalidate in-flight reads immediately, before React runs effects.
  const setNotice = useCallback((next: Notice | null) => {
    noticeRef.current = next;
    renderNotice(next);
  }, []);

  useEffect(() => {
    busyRef.current = busy;
  }, [busy]);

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
      requestSequence.current += 1;
      setBusy(null);
      setExportOpen(false);
      stateRef.current = null;
      setState(null);
      setAuth((prev) =>
        prev
          ? { ...prev, authenticated: false, principal: null, user_id: null, email: null, memberships: [], allowed_operations: [] }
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
      requestSequence.current += 1;
      setBusy(null);
      setExportOpen(false);
      stateRef.current = null;
      setState(null);
    }
    const previous = noticeRef.current;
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
      // A failed refresh cannot revalidate the snapshot that caused a conflict.
      stale: failure.status === 0 || failure.status === 409 || Boolean(previous?.stale),
      // Keep a rejected command paused for explicit review. A read mismatch can
      // recover on the next verified staff snapshot, including a handoff to a new map.
      refreshOnSync: failure.code === "SNAPSHOT_MISMATCH" && (!previous?.stale || previous.refreshOnSync),
      forbidden: isForbiddenTeam || isForbiddenRole,
    });
  }, [setNotice]);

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
          auth.auth_mode !== "LOCAL_LOOPBACK" &&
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
  }, [auth?.authenticated, auth?.auth_mode, auth?.principal?.actor_id, accept, report, setNotice]);

  const syncLatest = useCallback(
    async (options?: { force?: boolean; silent?: boolean }) => {
      const id =
        stateRef.current?.workspace_id ??
        readWorkspaceIdFromUrl() ??
        readStorage("localStorage", STORAGE_KEY);
      if (!id || !auth?.authenticated || commandInFlight.current) return;
      const sequence = requestSequence.current;
      const requestedState = stateRef.current;
      const requestedNotice = noticeRef.current;
      const superseded = () => sequence !== requestSequence.current ||
        stateRef.current !== requestedState || noticeRef.current !== requestedNotice;
      const force = Boolean(options?.force);
      const silent = Boolean(options?.silent);
      try {
        const incoming = await api.load(id);
        if (superseded() || incoming.workspace_id !== id) return;
        const current = requestedState;
        if (current && incoming.context.state_version < current.context.state_version) return;
        if (requestedNotice?.refreshOnSync && incoming.context_ref.context_hash === current?.context_ref.context_hash) return;
        const recKey = (snap: WorkspaceSnapshot) =>
          snap.recommendations
            .map((r) => `${r.recommendation_id}:${r.lifecycle}:${r.coach_response}:${r.latest_response_id ?? ""}`)
            .join("|");
        if (
          force ||
          !current ||
          incoming.context.state_version > current.context.state_version ||
          incoming.context_ref.context_hash !== current.context_ref.context_hash ||
          recKey(incoming) !== recKey(current)
        ) {
          accept(incoming);
        } else {
          markVerifiedNow();
        }
        if (force || requestedNotice?.offline || requestedNotice?.refreshOnSync) {
          setNotice(null);
        }
      } catch (error) {
        if (superseded()) return;
        if (error instanceof ApiError && (error.status === 401 || error.status === 403)) {
          report(error);
        } else if (!silent) {
          report(error);
        }
      }
    },
    [auth?.authenticated, accept, markVerifiedNow, report, setNotice],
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
    if (auth.auth_mode !== "LOCAL_LOOPBACK") {
      timer = window.setInterval(() => {
        if (
          document.visibilityState === "visible" &&
          (!noticeRef.current?.stale || noticeRef.current.refreshOnSync) &&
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
  }, [auth?.authenticated, auth?.auth_mode, state?.workspace_id, syncLatest, setNotice]);

  async function handleSignIn(token: SignIn) {
    setAuthBusy(true);
    setAuthError(null);
    setNotice(null);
    try {
      const status = typeof token === "string" ? await authApi.signIn(token) : await authApi.email(token.action, token.body);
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

  async function changeSession(team?: string | null) {
    requestSequence.current += 1;
    setExportOpen(false);
    setAuthBusy(true);
    try {
      const status = team === undefined ? await authApi.signOut() : await authApi.switchTeam(team);
      if (team !== undefined) writeWorkspaceIdToUrl(null);
      setView("draft");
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

  async function create(fixtureId: string) {
    if (commandInFlight.current) return;
    commandInFlight.current = true;
    const body: CreateSeriesBody =
      pendingCreate && "fixture_id" in pendingCreate
        ? pendingCreate
        : { schema_version: "1.0", fixture_id: fixtureId, idempotency_key: crypto.randomUUID() };
    setPendingCreate(body);
    writeStorage("sessionStorage", PENDING_CREATE_KEY, JSON.stringify(body));
    const sequence = ++requestSequence.current;
    setBusy("Creating synthetic series");
    try {
      const snapshot = await api.create(body);
      if (sequence === requestSequence.current) {
        accept(snapshot);
        setNotice(null);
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

  async function retryPendingCreate(body: CreateSeriesBody) {
    if ("fixture_id" in body) {
      await create(body.fixture_id);
      return;
    }
    if (commandInFlight.current) return;
    commandInFlight.current = true;
    const sequence = ++requestSequence.current;
    setBusy("Creating manual series");
    try {
      const snapshot = await api.create(body);
      if (sequence === requestSequence.current) {
        accept(snapshot);
        setNotice(null);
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
    const sequence = ++requestSequence.current;
    setBusy("Refreshing workspace");
    try {
      await syncLatest({ force: true });
    } finally {
      if (sequence === requestSequence.current) setBusy(null);
    }
  }

  // Commands supersede an in-flight refresh via requestSequence. A known
  // conflict or offline notice still blocks actions until refresh succeeds.
  const actionBusy = busy === "Refreshing workspace" ? null : busy;

  async function command(
    label: string,
    path: string,
    fields: Record<string, unknown> = {},
    nextView?: View,
  ) {
    const current = stateRef.current;
    if (!current || actionBusy || commandInFlight.current || notice?.stale) return;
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
    if (!current || actionBusy || commandInFlight.current || notice?.stale) return;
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
  const isSharedMode = Boolean(auth && auth.auth_mode !== "LOCAL_LOOPBACK");
  const needsSignIn = isSharedMode && !auth?.authenticated;
  const canCreate = !auth || allowed.has("workspace.create");
  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">
        Skip to workspace
      </a>
      <WorkspaceSidebar state={state} view={view} busy={Boolean(busy)} offline={Boolean(notice?.offline)}
        needsSignIn={needsSignIn} isSharedMode={isSharedMode} canCreate={canCreate}
        navigate={next => { setView(next); setChoosingScenario(false); }}
        choose={() => setChoosingScenario(true)} />
      <div className="main-shell">
        <WorkspaceTopbar auth={auth} authBusy={authBusy} busy={busy} state={state}
          needsSignIn={needsSignIn} refresh={refresh} handleSignOut={() => void changeSession()} onSwitchTeam={team => void changeSession(team)}
          canRefresh={Boolean(state || readWorkspaceIdFromUrl() || readStorage("localStorage", STORAGE_KEY))}
          onExport={stale ? undefined : () => setExportOpen(true)} />
        {state && !needsSignIn && !stale && exportOpen && (
          <ExportModal onAuthError={report} key={state.workspace_id} state={state} view={view} close={() => setExportOpen(false)} />
        )}
        <main id="main-content" tabIndex={-1} className="main-content">
          {(view === "playbook" || view === "forge" || view === "signals") && !needsSignIn && !choosingScenario
            ? <div className="page-heading"><h1>{viewTitle(view)}</h1></div>
            : <WorkspaceHeading state={choosingScenario ? null : state} needsSignIn={needsSignIn} view={view}
            syncUrl={writeWorkspaceIdToUrl} agentInputRef={agentInputRef} openAgent={stale ? undefined : () => setAgentOpen(true)}
            contextOpen={contextOpen} setContextOpen={setContextOpen} />}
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
            <StaffSignIn auth={auth}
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
              <p>
                The creation request for{" "}
                {"fixture_id" in pendingCreate
                  ? pendingCreate.fixture_id
                  : `${pendingCreate.manual_setup.home_team_name} vs ${pendingCreate.manual_setup.away_team_name}`}
                {" "}has no confirmed reply.
              </p>
              <Button onClick={() => void retryPendingCreate(pendingCreate)}>Retry series creation</Button>
              <Button variant="ghost" onClick={() => {
                writeStorage("sessionStorage", PENDING_CREATE_KEY, "");
                setPendingCreate(null);
                if (!state || !noticeRef.current?.stale) setNotice(null);
                setChoosingScenario(true);
              }}>Start a different series</Button>
            </section>
          ) : !state && view === "signals" && !choosingScenario && auth?.authenticated ? (
            <SoloqScrimsPanel auth={auth} onAuthError={report} />
          ) : !state && view === "forge" && !choosingScenario && auth?.authenticated ? (
            <DraftForgePanel auth={auth} state={null} onAuthError={report} />
          ) : !state && view === "playbook" && !choosingScenario && auth?.authenticated ? (
            <PlaybookPanel auth={auth} state={null} onAuthError={report} onReview={() => setChoosingScenario(true)} />
          ) : !state || choosingScenario ? (
            <Welcome
              busy={Boolean(busy)}
              canCreate={canCreate}
              onCreate={create}
              onReturn={state ? () => setChoosingScenario(false) : undefined}
            />
          ) : (
            <>
              <WorkspaceContext state={state} contextOpen={contextOpen} />
              <div className="workspace-layout">
                <div className="workspace-primary">
                  <WorkspaceViews onProposal={snapshot => {
                    requestSequence.current += 1;
                    accept(snapshot);
                    setView("strategy");
                  }} state={state} view={view} setView={setView} auth={auth} busy={actionBusy}
                    stale={stale} command={command} completeDraft={completeDraft}
                    report={report} choose={() => setChoosingScenario(true)} />
                  {!stale && view !== "research" && view !== "meta" && view !== "playbook" && view !== "forge" && view !== "signals" && (
                    <Suspense fallback={null}><StrategicAgentPanel
                      state={state}
                      activeView={view}
                      expanded={agentOpen}
                      onToggleExpanded={() => setAgentOpen((open) => !open)}
                      inputRef={agentInputRef}
                      onWorkspaceError={report}
                    /></Suspense>
                  )}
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
