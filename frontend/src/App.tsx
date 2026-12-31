// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { lazy, Suspense, useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import type {
  AuthStatusResponse,
  CopilotForgeContext,
  ManualSeriesSetup,
  RoleTask,
  RosterPlayer,
} from "../../contracts/generated/http";
import { readStorage, writeStorage } from "./storage";
import {
  api,
  ApiError,
  authApi,
  copilotStorage,
  demoApi,
  type CreateSeriesBody,
  type DemoUnlockPayload,
} from "./api";
import { useCatalogLookup } from "./Champion";
import type { CoachPlanEdits } from "../../contracts/generated/http";
import type { CopilotHostActions } from "./KaironCopilotOrb";
import { emitBriefEvent } from "./briefSync";
import { Icon } from "./Icons";
import { LegalNotice } from "./Design";
import { ErrorBoundary } from "./ErrorBoundary";
import type { WorkspaceSnapshot } from "./types";
import { Button, EmptyPanel, words } from "./WorkspaceUi";
import { SeriesBackupDialog, SavedSeries, type SeriesAction } from "./SeriesBackupDialog";
import { WorkspaceSidebar } from "./WorkspaceSidebar";
import { poolLabel, WorkspaceTopbar } from "./WorkspaceTopbar";
import { SeriesTools } from "./MatchSeriesHeader";
import { SubNav } from "./SubNav";
import { PeekDrawer } from "./PeekDrawer";
import { CommandPalette } from "./CommandPalette";
import { RosterSubPopover } from "./RosterSubPopover";
import { LockConfirmModal } from "./LockConfirmModal";
import { GuestDecision } from "./CoachEvidence";
import { Confirmation, useConfirmationHost } from "./ConfirmDialog";
import { DualBriefModal } from "./DualBriefModal";
import { DemoAccessGate, StaffSignIn, Welcome, type SignIn } from "./ScenarioChooser";
import { WorkspaceViews } from "./WorkspaceViews";
import { ExportModal } from "./ExportModal";
import {
  type View,
  type Receipt,
  WorkspaceShellProvider,
  FREE_VIEWS,
  readWorkspaceIdFromUrl,
  stageView,
  useWorkspaceShell,
  viewTitle,
  writeWorkspaceIdToUrl,
} from "./WorkspaceShellContext";

const KaironCopilotOrb = lazy(() => import("./KaironCopilotOrb"));
const ClashPrepPanel = lazy(() => import("./ClashPrepPanel"));
const StrategicAgentPanel = lazy(() => import("./StrategicAgentPanel"));
const DraftForgePanel = lazy(() =>
  import("./DraftForgePanel").then((m) => ({ default: m.DraftForgePanel })),
);
const PlaybookPanel = lazy(() =>
  import("./PlaybookPanel").then((m) => ({ default: m.PlaybookPanel })),
);
const MetaPatchesPanel = lazy(() =>
  import("./MetaPatchesPanel").then((m) => ({ default: m.MetaPatchesPanel })),
);
const SoloqScrimsPanel = lazy(() =>
  import("./SoloqScrimsPanel").then((m) => ({ default: m.SoloqScrimsPanel })),
);
const ResearchLabPanel = lazy(() =>
  import("./ResearchLabPanel").then((m) => ({ default: m.ResearchLabPanel })),
);
const MatchupsPanel = lazy(() =>
  import("./MatchupsPanel").then((m) => ({ default: m.MatchupsPanel })),
);

const LAZY_FALLBACK = (
  <div className="operation-status" role="status">
    Loading view…
  </div>
);

type Notice = {
  title: string;
  message: string;
  hint?: string | null;
  offline: boolean;
  stale: boolean;
  refreshOnSync?: boolean;
  forbidden?: boolean;
};

type ExportMode = null | "legacy" | "dual";

const STORAGE_KEY = "rift-oracle.workspace.v1";
const PENDING_CREATE_KEY = "rift-oracle.pending-create.v1";
const ROLE_NAMES_KEY = "kairon-rift.role-names.v1";
const SYNC_INTERVAL_MS = 10000;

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

function isEditableTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  const tag = target.tagName;
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return true;
  if (target.isContentEditable) return true;
  return Boolean(target.closest('[contenteditable="true"]'));
}

function focusAgentQuestion(input: HTMLInputElement) {
  input.focus({ preventScroll: true });
  input.scrollIntoView({ block: "center" });
}

function AppShell() {
  const {
    contour,
    view,
    hasExplicitInitialView,
    density,
    railCollapsed,
    peekTab,
    paletteOpen,
    rosterPopoverOpen,
    navigateView,
    navigateContour,
    applyCopilotDirective,
    clearForgeHandoff,
    handoffToDraftForge,
    setDensity,
    toggleRail,
    openPeek,
    togglePeek,
    closePeek,
    setPaletteOpen,
    setRosterPopoverOpen,
    syncSeriesContextToUrl,
    resetNavigationForSessionChange,
  } = useWorkspaceShell();

  const [auth, setAuth] = useState<AuthStatusResponse | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [authBusy, setAuthBusy] = useState(false);
  const [authError, setAuthError] = useState<string | null>(null);
  const [authEpoch, setAuthEpoch] = useState(0);
  const [demoGateRequired, setDemoGateRequired] = useState(false);
  const [demoGateBusy, setDemoGateBusy] = useState(false);
  const [demoGateError, setDemoGateError] = useState<string | null>(null);
  const [state, setState] = useState<WorkspaceSnapshot | null>(null);
  // Staff drafts live in memory for one map only. Do not write them to browser storage.
  const [mapEdits, setMapEdits] = useState<CoachPlanEdits | null>(null);
  const [intentLoad, setIntentLoad] = useState(0);
  const [intentDraft, setIntentDraft] = useState<Record<string,string>>({});
  const [priorPlan, setPriorPlan] = useState<{ map: typeof mapEdits; intent: typeof intentDraft } | null>(null);
  useEffect(() => setPriorPlan(null), [authEpoch, state?.context_ref.immutable_context_id]);
  const dirtyPlan = mapEdits !== null || (state?.stage === "DRAFT" && Object.keys(intentDraft).length > 0);
  const { confirm, dialog } = useConfirmationHost(
    JSON.stringify([authEpoch, view, state?.workspace_id, state?.context_ref.immutable_context_id]),
  );
  function canLeaveSeries() {
    return !dirtyPlan || confirm("Discard unsaved plan edits and leave this series?", "Discard edits");
  }
  useEffect(() => {
    if (!dirtyPlan) return;
    function warn(event: BeforeUnloadEvent) {
      event.preventDefault();
      event.returnValue = true;
    }
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirtyPlan]);
  useEffect(() => { setMapEdits(null); }, [authEpoch, state?.draft.draft_id]);
  useEffect(() => {
    if (state?.stage !== "PLAN" && (state?.stage !== "DRAFT" || !state.draft.actions.length)) setMapEdits(null);
  }, [state?.stage, state?.draft.actions.length]);
  useEffect(() => { setIntentDraft({}); }, [authEpoch, state?.draft.draft_id, state?.assessment?.game_no]);
  useEffect(() => {
    window.scrollTo(0, 0);
    document.querySelector(".app-shell")?.scrollTo(0, 0);
    document.querySelector(".main-content")?.scrollTo(0, 0);
  }, [view, state?.draft.draft_id]);
  const [busy, setBusy] = useState<string | null>(null);
  const [notice, renderNotice] = useState<Notice | null>(null);
  const [lastVerified, setLastVerified] = useState<Date | null>(null);
  const [showRoleNames, setShowRoleNames] = useState(() => readStorage("localStorage", ROLE_NAMES_KEY) === "on");
  const [agentOpen, setAgentOpen] = useState(true);
  const [exportMode, setExportMode] = useState<ExportMode>(null);
  const [lockModalOpen, setLockModalOpen] = useState(false);
  const [seriesDialog, setSeriesDialog] = useState<{
    mode: SeriesAction; source: WorkspaceSnapshot | null; owner: string;
  } | null>(null);
  const [seriesResult, setSeriesResult] = useState<{ id: string; restored: boolean } | null>(null);
  const [compact, setCompact] = useState(() => window.matchMedia("(max-width: 768px)").matches);
  useEffect(() => {
    const media = window.matchMedia("(max-width: 768px)");
    const resize = () => setCompact(media.matches);
    media.addEventListener("change", resize);
    return () => media.removeEventListener("change", resize);
  }, []);
  const [choosingScenario, setChoosingScenario] = useState(false);
  const [pendingCreate, setPendingCreate] = useState(restoreCreation);
  const [forgeMountedFor, setForgeMountedFor] = useState<string | null>(null);
  const [forgeResetNonce, setForgeResetNonce] = useState(0);

  const requestSequence = useRef(0);
  const commandInFlight = useRef(false);
  const stateRef = useRef<WorkspaceSnapshot | null>(null);
  const noticeRef = useRef<Notice | null>(null);
  const recoveryNotice = useRef<HTMLDivElement>(null);
  const busyRef = useRef<string | null>(null);
  const agentInputRef = useRef<HTMLInputElement | null>(null);
  const waitingForAgent = useRef(false);
  const registerAgentInput = useCallback((input: HTMLInputElement | null) => {
    agentInputRef.current = input;
    if (input && waitingForAgent.current) {
      waitingForAgent.current = false;
      focusAgentQuestion(input);
    }
  }, []);
  useEffect(() => {
    waitingForAgent.current = false;
  }, [view, state?.workspace_id, choosingScenario]);
  const initialViewAppliedRef = useRef(false);
  const authLoadedRef = useRef(false);
  const stale = Boolean(notice?.stale);

  useEffect(() => {
    if (stale) {
      setExportMode(null);
      setLockModalOpen(false);
      if (compact) {
        recoveryNotice.current?.scrollIntoView({ block: "nearest" });
        recoveryNotice.current?.querySelector("button")?.focus({ preventScroll: true });
      }
    }
  }, [stale, compact]);

  // A conflict must invalidate in-flight reads immediately, before React runs effects.
  const setNotice = useCallback((next: Notice | null) => {
    noticeRef.current = next;
    renderNotice(next);
  }, []);

  useEffect(() => {
    busyRef.current = busy;
  }, [busy]);

  const markVerifiedNow = useCallback(() => {
    setLastVerified(new Date());
  }, []);

  const accept = useCallback(
    (snapshot: WorkspaceSnapshot) => {
      stateRef.current = snapshot;
      setState(snapshot);
      writeStorage("localStorage", STORAGE_KEY, snapshot.workspace_id);
      writeWorkspaceIdToUrl(snapshot.workspace_id);
      syncSeriesContextToUrl(snapshot);
      markVerifiedNow();
    },
    [markVerifiedNow, syncSeriesContextToUrl],
  );

  const report = useCallback(
    (error: unknown) => {
      const failure =
        error instanceof ApiError
          ? error
          : new ApiError(
              "Something interrupted this operation. Refresh to retrieve the confirmed state.",
              "UNEXPECTED_ERROR",
              0,
            );
      if (failure.status === 401) writeStorage("sessionStorage", copilotStorage, "");
      if (failure.status === 401 && failure.code === "DEMO_AUTH_REQUIRED") {
        requestSequence.current += 1;
        setBusy(null);
        setExportMode(null);
        setLockModalOpen(false);
        setForgeMountedFor(null);
        stateRef.current = null;
        setState(null);
        resetNavigationForSessionChange(false);
        setAuth(null);
        setAuthError(null);
        setNotice(null);
        setDemoGateRequired(true);
        setDemoGateError(authLoadedRef.current ? failure.message : null);
        return;
      }
      if (failure.status === 401) {
        requestSequence.current += 1;
        setBusy(null);
        setExportMode(null);
        setLockModalOpen(false);
        stateRef.current = null;
        setState(null);
        resetNavigationForSessionChange(false);
        setAuth((prev) =>
          prev
            ? {
                ...prev,
                authenticated: false,
                principal: null,
                user_id: null,
                email: null,
                memberships: [],
                allowed_operations: [],
              }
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
      const isForbiddenTeam =
        failure.status === 403 && failure.code === "FORBIDDEN_TEAM";
      const isForbiddenRole =
        failure.status === 403 && failure.code === "FORBIDDEN_ROLE";
      const isDemoReadOnly =
        failure.status === 403 && failure.code === "DEMO_READ_ONLY";
      const isRateLimited =
        failure.status === 429 && failure.code === "RATE_LIMITED";
      if (isForbiddenTeam) {
        requestSequence.current += 1;
        setBusy(null);
        setExportMode(null);
        setLockModalOpen(false);
        stateRef.current = null;
        setState(null);
        resetNavigationForSessionChange(false);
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
                : isDemoReadOnly
                  ? "Read-only showcase mode"
                  : isRateLimited
                    ? "Rate limit reached"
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
        stale:
          failure.status === 0 ||
          failure.status === 409 ||
          Boolean(previous?.stale),
        refreshOnSync:
          failure.code === "SNAPSHOT_MISMATCH" &&
          (!previous?.stale || previous.refreshOnSync),
        forbidden: isForbiddenTeam || isForbiddenRole,
      });
    },
    [resetNavigationForSessionChange, setNotice],
  );

  useEffect(() => {
    const controller = new AbortController();
    setAuthLoading(true);
    setAuthError(null);
    authApi
      .me(controller.signal)
      .then((status) => {
        if (!controller.signal.aborted) {
          authLoadedRef.current = true;
          setDemoGateRequired(false);
          setDemoGateError(null);
          setAuth(status);
        }
      })
      .catch((error) => {
        if (!controller.signal.aborted) report(error);
      })
      .finally(() => {
        if (!controller.signal.aborted) setAuthLoading(false);
      });
    return () => controller.abort();
  }, [report, authEpoch]);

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
        if (!initialViewAppliedRef.current && hasExplicitInitialView) {
          initialViewAppliedRef.current = true;
        } else {
          initialViewAppliedRef.current = true;
          navigateView(stageView(snapshot.stage), { syncSeriesUrl: false });
        }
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
  }, [
    auth?.authenticated,
    auth?.auth_mode,
    auth?.principal?.actor_id,
    accept,
    hasExplicitInitialView,
    navigateView,
    report,
    setNotice,
  ]);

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
      const superseded = () =>
        sequence !== requestSequence.current ||
        stateRef.current !== requestedState ||
        noticeRef.current !== requestedNotice;
      const force = Boolean(options?.force);
      const silent = Boolean(options?.silent);
      try {
        const incoming = await api.load(id);
        if (superseded() || incoming.workspace_id !== id) return;
        const current = requestedState;
        if (current && incoming.context.state_version < current.context.state_version)
          return;
        if (
          requestedNotice?.refreshOnSync &&
          incoming.context_ref.context_hash === current?.context_ref.context_hash
        )
          return;
        const recKey = (snap: WorkspaceSnapshot) =>
          snap.recommendations
            .map(
              (r) =>
                `${r.recommendation_id}:${r.lifecycle}:${r.coach_response}:${r.latest_response_id ?? ""}:${r.execution_status}`,
            )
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
        return true;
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
        message:
          "Browser connection went offline. Saved state may be stale until reconnected.",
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

  const allowed = new Set(auth?.allowed_operations ?? []);
  const isSharedMode = Boolean(auth && auth.auth_mode !== "LOCAL_LOOPBACK");
  const [signInRequested, setSignInRequested] = useState(() => new URLSearchParams(location.search).get("signin") === "1");
  const freeAccess = Boolean(auth?.public_free_tier_enabled && !auth.authenticated);
  const guest = freeAccess && !signInRequested && !demoGateRequired;
  const needsSignIn = isSharedMode && !auth?.authenticated && !guest;

  function requestSignIn(show: boolean) {
    const url = new URL(location.href);
    if (show) url.searchParams.set("signin", "1");
    else url.searchParams.delete("signin");
    history.replaceState(null, "", url);
    setAuthError(null);
    setSignInRequested(show);
  }

  const wasGuest = useRef(false);
  useLayoutEffect(() => {
    if (guest && !wasGuest.current) {
      setChoosingScenario(false);
      const requested = new URLSearchParams(location.search).get("view");
      if (requested !== view && !FREE_VIEWS.has(view)) navigateView("clash");
    }
    wasGuest.current = guest;
  }, [guest, view, navigateView]);
  const gateBlocked = demoGateRequired || needsSignIn;
  const canCreate = !auth || allowed.has("workspace.create");
  const archived = Boolean(state?.series.backup && !state.series.backup.restored_at);
  const canManageSeries = Boolean(!gateBlocked && auth?.authenticated && canCreate && allowed.has("draft.lock"));
  const canControlReplay = !auth || allowed.has("replay.command");
  const canManageLineup = !auth || allowed.has("workspace.map_lineup");
  const canActivatePlan = !auth || allowed.has("plan.activate");
  const isViewerRole = Boolean(
    auth && auth.auth_mode !== "LOCAL_LOOPBACK" && auth.principal?.role === "VIEWER",
  );
  const sessionKey = `${auth?.principal?.actor_id ?? "local"}:${auth?.principal?.team_id ?? "personal"}`;

  useEffect(() => {
    setSeriesDialog(null);
    setSeriesResult(null);
  }, [sessionKey, gateBlocked]);

  // Keep-Alive tracker for DraftForgePanel (resets cleanly on team/account change).
  useEffect(() => {
    if ((!auth?.authenticated && !guest) || gateBlocked) {
      setForgeMountedFor(null);
      return;
    }
    if (view === "forge" && !choosingScenario && forgeMountedFor !== sessionKey) {
      setForgeMountedFor(sessionKey);
    }
  }, [auth?.authenticated, choosingScenario, forgeMountedFor, gateBlocked, guest, sessionKey, view]);

  async function handleDemoUnlock(payload: DemoUnlockPayload) {
    setDemoGateBusy(true);
    setDemoGateError(null);
    try {
      await demoApi.unlock(payload);
      setDemoGateRequired(false);
      setDemoGateError(null);
      setNotice(null);
      setAuthEpoch((epoch) => epoch + 1);
    } catch (error) {
      setDemoGateError(
        error instanceof ApiError
          ? error.message
          : "Could not verify demo access credentials.",
      );
    } finally {
      setDemoGateBusy(false);
    }
  }

  async function handleSignIn(token: SignIn) {
    setAuthBusy(true);
    setAuthError(null);
    setNotice(null);
    try {
      const status =
        typeof token === "string"
          ? await authApi.signIn(token)
          : token.action === "accept"
            ? await authApi.acceptInvite(token.body)
            : token.action === "reset"
              ? await authApi.resetPassword(token.body)
              : await authApi.email(token.action, token.body);
      if (freeAccess) {
        requestSignIn(false);
        resetNavigationForSessionChange(false);
      }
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

  async function handleHostedSessionRevoked() {
    writeStorage("sessionStorage", copilotStorage, "");
    requestSequence.current += 1;
    setExportMode(null);
    setLockModalOpen(false);
    resetNavigationForSessionChange(false);
    setForgeMountedFor(null);
    stateRef.current = null;
    setState(null);
    setNotice(null);
    setChoosingScenario(false);
    setPendingCreate(null);
    writeStorage("sessionStorage", PENDING_CREATE_KEY, "");
    writeStorage("localStorage", STORAGE_KEY, "");
    try {
      const status = await authApi.me();
      setAuth(status);
    } catch (error) {
      report(error);
    }
  }

  async function changeSession(team?: string | null) {
    if (!await canLeaveSeries()) return;
    requestSequence.current += 1;
    setExportMode(null);
    setLockModalOpen(false);
    setAuthBusy(true);
    try {
      const status =
        team === undefined
          ? await authApi.signOut()
          : await authApi.switchTeam(team);
      writeStorage("sessionStorage", copilotStorage, "");
      if (team === undefined && status.public_free_tier_enabled) requestSignIn(false);
      resetNavigationForSessionChange(team !== undefined || Boolean(status.public_free_tier_enabled));
      setForgeMountedFor(null);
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
    if (!await canLeaveSeries()) return;
    if (commandInFlight.current) return;
    commandInFlight.current = true;
    const body: CreateSeriesBody =
      pendingCreate && "fixture_id" in pendingCreate
        ? pendingCreate
        : {
            schema_version: "1.0",
            fixture_id: fixtureId,
            idempotency_key: crypto.randomUUID(),
          };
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
        navigateView(view === "scouting" ? "scouting" : "draft", { syncSeriesUrl: false });
        setChoosingScenario(false);
      }
    } catch (error) {
      if (sequence === requestSequence.current) report(error);
    } finally {
      commandInFlight.current = false;
      if (sequence === requestSequence.current) setBusy(null);
    }
  }

  async function openSavedSeries(id: string, revision: number) {
    if (commandInFlight.current || !await canLeaveSeries()) return;
    commandInFlight.current = true;
    const sequence = ++requestSequence.current;
    setBusy("Opening saved series");
    try {
      const snapshot = await api.load(id);
      if (sequence !== requestSequence.current) return;
      if (snapshot.workspace_id !== id || (snapshot.series.backup && !snapshot.series.backup.restored_at) || snapshot.context.state_version !== revision) {
        throw new Error("Series changed");
      }
      accept(snapshot);
      setNotice(null);
      setChoosingScenario(false);
      closePeek();
      navigateView(stageView(snapshot.stage), { syncSeriesUrl: true });
    } finally {
      commandInFlight.current = false;
      if (sequence === requestSequence.current) setBusy(null);
    }
  }

  async function createManual(manualSetup: ManualSeriesSetup, practice = false) {
    if (!await canLeaveSeries()) return;
    if (commandInFlight.current) return;
    commandInFlight.current = true;
    const body: CreateSeriesBody = {
      schema_version: "1.0",
      idempotency_key: crypto.randomUUID(),
      origin: "MANUAL",
      manual_setup: manualSetup,
      ...(practice ? { fixture_id: "practice-cloud9-g2" as const } : {}),
    };
    setPendingCreate(body);
    writeStorage("sessionStorage", PENDING_CREATE_KEY, JSON.stringify(body));
    const sequence = ++requestSequence.current;
    setBusy("Creating manual series");
    try {
      const snapshot = await api.create(body);
      if (sequence === requestSequence.current) {
        accept(snapshot);
        setNotice(null);
        writeStorage("sessionStorage", PENDING_CREATE_KEY, "");
        setPendingCreate(null);
        navigateView(view === "scouting" ? "scouting" : "draft", { syncSeriesUrl: false });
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
    if (body.origin !== "MANUAL") {
      await create(body.fixture_id);
      return;
    }
    if (!await canLeaveSeries()) return;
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
        navigateView(view === "scouting" ? "scouting" : "draft", { syncSeriesUrl: false });
        setChoosingScenario(false);
      }
    } catch (error) {
      if (sequence === requestSequence.current) report(error);
    } finally {
      commandInFlight.current = false;
      if (sequence === requestSequence.current) setBusy(null);
    }
  }

  const refresh = useCallback(async () => {
    const sequence = ++requestSequence.current;
    setBusy("Refreshing workspace");
    try {
      return await syncLatest({ force: true });
    } finally {
      if (sequence === requestSequence.current) setBusy(null);
    }
  }, [syncLatest]);

  const actionBusy = busy === "Refreshing workspace" ? null : busy;

  const command = useCallback(
    async (
      label: string,
      path: string,
      fields: Record<string, unknown> = {},
      nextView?: View,
      method: "POST" | "PATCH" = "POST",
    ): Promise<WorkspaceSnapshot | null> => {
      const current = stateRef.current;
      if (!current || actionBusy || commandInFlight.current || noticeRef.current?.stale) {
        return null;
      }
      commandInFlight.current = true;
      const sequence = ++requestSequence.current;
      setBusy(label);
      setNotice(null);
      try {
        const snapshot = await api.command(current, path, fields, method);
        if (sequence === requestSequence.current) {
          accept(snapshot);
          if (nextView) navigateView(nextView, { syncSeriesUrl: false });
          return snapshot;
        }
        return null;
      } catch (error) {
        if (sequence === requestSequence.current) report(error);
        return null;
      } finally {
        commandInFlight.current = false;
        if (sequence === requestSequence.current) setBusy(null);
      }
    },
    [accept, actionBusy, navigateView, report, setNotice],
  );

  const handleLockDraft = useCallback(async () => {
    const current = stateRef.current;
    if (!current) return;
    const updated = await command(
      "Locking draft",
      `/v1/drafts/${encodeURIComponent(current.draft.draft_id)}/lock`,
      { expected_draft_version: current.draft.draft_version },
      "strategy",
    );
    // The lock dialog previews the original revision. Pending edits need their own review.
    if (updated && !mapEdits) setLockModalOpen(true);
  }, [command, mapEdits]);

  const handleConfirmActivateFromModal = useCallback(
    async (recordOnly: boolean) => {
      const current = stateRef.current;
      if (!current?.plan) return;
      const updated = await command(
        recordOnly ? "Recording draft without approval" : "Activating coach plan",
        `/v1/plans/${encodeURIComponent(current.plan.plan_id)}/activate`,
        {
          record_only: recordOnly,
          expected_plan_version: current.plan.plan_version,
          selected_revision: current.plan.plan_version,
          originating_context_hash:
            current.plan.originating_context_ref.context_hash,
        },
        "replay",
      );
      if (updated) setLockModalOpen(false);
    },
    [command],
  );

  const handlePatchMapLineup = useCallback(
    async (
      mapNo: number,
      fields: {
        starter_ids?: string[];
        substitutions?: Record<string, string>;
        players?: RosterPlayer[];
      },
    ) => {
      const current = stateRef.current;
      if (!current) return;
      await command(
        "Updating map lineup",
        `/v1/workspaces/${encodeURIComponent(current.workspace_id)}/maps/${mapNo}/lineup`,
        fields as Record<string, unknown>,
        undefined,
        "PATCH",
      );
    },
    [command],
  );

  const handleSaveMapNote = useCallback(
    async (fields: {
      note_id?: string;
      game_ms?: number | null;
      text: string;
      source: "MANUAL" | "MONITOR";
      carry_to_next: boolean;
    }) => {
      const current = stateRef.current;
      if (!current) return;
      await command(
        "Saving map note",
        `/v1/workspaces/${encodeURIComponent(current.workspace_id)}/maps/${current.series.game_no}/notes`,
        fields as Record<string, unknown>,
      );
    },
    [command],
  );

  const handleSaveRoleTask = useCallback(
    async (fields: {
      task_id?: string;
      source_note_id?: string;
      role: RoleTask["role"];
      phase: string;
      trigger: string;
      fallback: string;
      audience: "STAFF_ONLY" | "PLAYER_VISIBLE";
      revoke?: boolean;
      wasPlayerVisible?: boolean;
    }) => {
      const current = stateRef.current;
      if (!current) return false;
      const prevActiveBrief = current.active_brief ?? null;
      const { wasPlayerVisible, ...payload } = fields;
      const updated = await command(
        "Saving role task",
        `/v1/workspaces/${encodeURIComponent(current.workspace_id)}/maps/${current.series.game_no}/tasks`,
        payload as Record<string, unknown>,
      );
      if (
        updated &&
        (wasPlayerVisible ||
          fields.audience === "PLAYER_VISIBLE" ||
          fields.revoke ||
          (prevActiveBrief && !updated.active_brief))
      ) {
        emitBriefEvent({
          type: "BRIEF_REVOKED",
          workspaceId: current.workspace_id,
          mapNo: current.series.game_no,
          briefVersion: prevActiveBrief?.brief_version ?? null,
        });
      }
      return Boolean(updated);
    },
    [command],
  );

  const [copilotOpen, setCopilotOpen] = useState(false);
  const [compactDock, setCompactDock] = useState(false);
  const collapsed = !compact && (railCollapsed || compactDock);
  useLayoutEffect(() => {
    if (!copilotOpen) return;
    const narrow = matchMedia("(min-width: 1024px) and (max-width: 1180px)");
    const update = () => setCompactDock(narrow.matches);
    update();
    narrow.addEventListener("change", update);
    return () => {
      narrow.removeEventListener("change", update);
      setCompactDock(false);
    };
  }, [copilotOpen]);
  useEffect(() => setCopilotOpen(false), [sessionKey, authEpoch]);
  const [forgeAsk, setForgeAsk] = useState<CopilotForgeContext | null>(null);
  useEffect(() => setForgeAsk(null), [sessionKey, authEpoch, state?.workspace_id]);
  const staffCopilot = !gateBlocked && auth && (auth.auth_mode === "LOCAL_LOOPBACK" ||
    (auth.authenticated && allowed.has("workspace.read")));
  const { catalog } = useCatalogLookup(Boolean(staffCopilot));
  useEffect(() => {
    // In an existing comparison the editable intent is inside a closed disclosure.
    if (!intentLoad) return;
    const editor = document.querySelector<HTMLInputElement>('.kr-comparison input[name="objective"]');
    const details = editor?.closest("details");
    if (details) {
      details.open = true;
      details.scrollIntoView({ block: "nearest" });
    }
  }, [intentLoad]);

  const commandScope = useRef("");
  useLayoutEffect(() => {
    commandScope.current = JSON.stringify([sessionKey, authEpoch, view, state?.context_ref, dirtyPlan, choosingScenario]);
  });
  const staging = useRef(false);
  const copilotHost: CopilotHostActions = {
    async refreshWorkspace() {
      if (!await refresh()) throw new Error("Could not refresh this series.");
    },
    catalog,
    blockedReason: stale ? "Refresh the series first" : archived ? "Restore the series first" :
      actionBusy ? "Wait for the current operation" : "",
    canMutateDraft: !stale && !archived && allowed.has("draft.lock") && allowed.has("draft.action"),
    canMutatePlan: !stale && !archived && allowed.has("plan.activate"),
    canSaveTasks: allowed.has("workspace.role_task"),
    dirtyPlan,
    async navigateView(target, filters, signal) {
      const deny = (reason: string) => ({ applied: false, reason });
      if (signal?.aborted) return deny("Navigation cancelled.");
      if (pendingCreate || gateBlocked || archived || stale || actionBusy)
        return deny("Resolve the current series operation first.");
      if (filters?.observer_target) {
        if (auth?.auth_mode !== "LOCAL_LOOPBACK" && filters.observer_target !== "timed-replay")
          return deny("This archive is available only in local workspaces.");
        if (dirtyPlan) return { applied: false, blockedByPlan: true, reason: "Save or discard plan edits before leaving." };
        window.location.assign("/?workspace=" + encodeURIComponent(filters.observer_target));
        return deny("Playback requires a separate archive check.");
      }
      if (filters?.series_target) {
        if (dirtyPlan) return { applied: false, blockedByPlan: true, reason: "Resolve unsaved edits before switching series." };
        if (choosingScenario && !await confirm("Leave series setup and open the saved series?", "Open saved series"))
          return deny("Series switch cancelled.");
        const scope = commandScope.current;
        try {
          const incoming = await api.load(filters.series_target, signal);
          if (signal?.aborted || scope !== commandScope.current || commandInFlight.current || noticeRef.current?.stale ||
              incoming.workspace_id !== filters.series_target || incoming.context.state_version !== filters.series_revision ||
              incoming.series.backup && !incoming.series.backup.restored_at)
            return deny("Series changed. Select the saved series again.");
          accept(incoming);
        } catch { return deny("Cannot open this saved series. Check access and try again."); }
      } else if (!state && ["scouting", "draft", "strategy", "review", "replay"].includes(target)) {
        return deny("Choose a series first.");
      }
      setChoosingScenario(false);
      return applyCopilotDirective({
        kit: filters?.kit_champion_id ?? undefined, compareFrom: filters?.kit_compare_from ?? undefined,
        compareTo: filters?.kit_compare_to ?? undefined,
        view: target, patch: filters?.patch_filter ?? undefined, opponent: filters?.opponent_filter ?? undefined,
        role: filters?.role_filter ?? undefined, sortBy: filters?.sort_by ?? undefined,
        championSearch: filters?.champion_search ?? undefined,
        matchupMode: filters?.matchup_mode, matchupLane: filters?.matchup_lane,
        opponentChampion: filters?.opponent_champion ?? undefined,
        allyPartnerChampion: filters?.ally_partner_champion ?? undefined,
        opponentPartnerChampion: filters?.opponent_partner_champion ?? undefined,
        league: filters?.league_filter, fromPatch: filters?.from_patch ?? undefined, toPatch: filters?.to_patch ?? undefined,
      }, signal);
    },
    handoffToDraftForge(action) {
      return new Promise<Receipt>(resolve => {
        if (staging.current || stale || actionBusy || archived || pendingCreate) {
          resolve({ applied: false, reason: "Resolve the current series operation first." });
          return;
        }
        setChoosingScenario(false);
        staging.current = true;
        const timeout = window.setTimeout(() => {
          staging.current = false;
          clearForgeHandoff();
          resolve({ applied: false, reason: "Forge unavailable. Open it and retry." });
        }, 4500);
        handoffToDraftForge({ allySlots: action.ally_slots, enemySlots: action.enemy_slots,
          priorityBans: action.priority_bans, source: "copilot", sourceLabel: "Copilot · " + action.label,
          rehearsal: action, acknowledge: result => {
            staging.current = false;
            window.clearTimeout(timeout);
            resolve(result);
          } });
      });
    },
    async undoDraft(action) {
      const current = stateRef.current;
      if (!current || !copilotHost.canMutateDraft || current.stage !== "DRAFT" ||
          current.context_ref.immutable_context_id !== state?.context_ref.immutable_context_id ||
          current.draft.draft_version !== action.draft_version || current.draft.actions.length !== action.turn) return false;
      return Boolean(await command("Correcting official turn",
        "/v1/drafts/" + encodeURIComponent(current.draft.draft_id) + "/undo",
        { expected_draft_version: action.draft_version }, "draft"));
    },
    async applyDraftAction(action) {
      const current = stateRef.current;
      const next = current?.draft.next_action;
      if (!current || !next || !copilotHost.canMutateDraft || current.context_ref.immutable_context_id !==
          state?.context_ref.immutable_context_id || next.kind !== action.action_type ||
          next.acting_team_id !== action.team_id) return false;
      return Boolean(await command("Applying copilot draft suggestion",
        `/v1/drafts/${encodeURIComponent(current.draft.draft_id)}/actions`, {
          expected_draft_version: current.draft.draft_version,
          action: { ...next, champion_id: action.champion_id },
        }, "draft"));
    },
    async loadPlanDraft(draft) {
      if (!copilotHost.canMutatePlan || !state || !["DRAFT", "PLAN"].includes(state.stage) ||
          stateRef.current?.context_ref.immutable_context_id !== state.context_ref.immutable_context_id)
        return { applied: false, reason: "Plan changed. Ask again." };
      const map = state.stage === "PLAN" || state.draft.actions.length > 0;
      const objectives = "objectivesOnly" in draft ? draft.objectivesOnly : draft.mapObjectives;
      if (!objectives.length || objectives.length > 5 || objectives.some(line => !line.trim()))
        return { applied: false, reason: "Select one to five objectives." };
      const priority = objectives.join(" · ");
      if (!map && priority.length > 400)
        return { applied: false, reason: "Map priority exceeds 400 characters. Shorten the objectives first." };
      const existing = map ? mapEdits : intentDraft;
      const proposed = "objectivesOnly" in draft ? ["Replace objectives only", ...objectives] :
        ["Proposed draft", draft.seriesIntent, draft.winCondition, ...objectives, draft.fallbackPlan];
      if (dirtyPlan && existing && !await confirm([
        "Replace unsaved edits with this draft?", "Current edits", ...Object.values(existing).flat(),
        ...proposed, "Discard in Plan restores your edits.",
      ].join("\n"), "Replace edits")) return { applied: false, reason: "Kept your edits." };
      setPriorPlan({ map: mapEdits, intent: intentDraft });
      if ("objectivesOnly" in draft) {
        if (map) {
          const plan = state.plan;
          setMapEdits({
            series_intent: mapEdits?.series_intent ?? plan?.series_intent ?? "",
            win_condition: mapEdits?.win_condition ?? (plan?.author_kind === "HUMAN" ? plan.map_objectives[0] : "") ?? "",
            fallback_plan: mapEdits?.fallback_plan ?? plan?.scenario_options.at(-1) ?? "",
            map_objectives: objectives,
          });
        } else setIntentDraft(previous => ({ ...previous, priority }));
      } else if (map) {
        setMapEdits({ series_intent: draft.seriesIntent, win_condition: draft.winCondition,
          map_objectives: objectives, fallback_plan: draft.fallbackPlan });
      } else {
        setIntentDraft(previous => ({ ...previous, objective: draft.seriesIntent, win_condition: draft.winCondition,
          priority, fallback: draft.fallbackPlan }));
      }
      setIntentLoad(n => n + 1);
      navigateView("strategy", { syncSeriesUrl: true });
      return { applied: true, actualView: "strategy" };
    },
    async saveRoleTasksBatch(tasks, idempotencyKey) {
      const current = stateRef.current;
      if (!copilotHost.canMutatePlan || !allowed.has("workspace.role_task") || !state ||
          current?.workspace_id !== state.workspace_id || current.context.map_id !== state.context.map_id ||
          current.plan?.lifecycle !== "ACTIVE" || current.plan.plan_id !== state.plan?.plan_id ||
          current.plan.plan_version !== state.plan.plan_version) return false;
      if (current.context_ref.immutable_context_id !== state.context_ref.immutable_context_id) return false;
      const updated = await command("Saving role tasks",
        `/v1/workspaces/${encodeURIComponent(current.workspace_id)}/maps/${current.series.game_no}/tasks/batch`,
        { tasks, idempotency_key: idempotencyKey });
      if (updated && current.active_brief && !updated.active_brief) {
        emitBriefEvent({ type: "BRIEF_REVOKED", workspaceId: current.workspace_id,
          mapNo: current.series.game_no, briefVersion: current.active_brief.brief_version });
      }
      return Boolean(updated);
    },
    openDualBrief: !stale && (state?.active_brief || state?.plan?.lifecycle === "ACTIVE")
      ? () => setExportMode("dual") : undefined,
  };

  const handleRecordResult = useCallback(
    async (winnerTeamId: string) => {
      const current = stateRef.current;
      if (!current) return;
      const prevActiveBrief = current.active_brief ?? null;
      const updated = await command(
        "Recording map result",
        `/v1/workspaces/${encodeURIComponent(current.workspace_id)}/maps/${current.series.game_no}/result`,
        { winner_team_id: winnerTeamId },
        "review",
      );
      if (updated && prevActiveBrief && !updated.active_brief) {
        emitBriefEvent({
          type: "BRIEF_REVOKED",
          workspaceId: current.workspace_id,
          mapNo: prevActiveBrief.map_no,
          briefVersion: prevActiveBrief.brief_version,
        });
      }
    },
    [command],
  );

  const handleCorrectResult = useCallback(
    async (mapNo: number, winnerTeamId: string, reason: string) => {
      const current = stateRef.current;
      if (!current) return;
      const prevActiveBrief = current.active_brief ?? null;
      const updated = await command(
        "Correcting map result",
        `/v1/workspaces/${encodeURIComponent(current.workspace_id)}/maps/${mapNo}/result`,
        { winner_team_id: winnerTeamId, reason },
      );
      if (updated && prevActiveBrief && !updated.active_brief) {
        emitBriefEvent({
          type: "BRIEF_REVOKED",
          workspaceId: current.workspace_id,
          mapNo: prevActiveBrief.map_no,
          briefVersion: prevActiveBrief.brief_version,
        });
      }
    },
    [command],
  );

  const handleIssueBrief = useCallback(async () => {
    const current = stateRef.current;
    if (!current) return;
    const mapNo = current.series.game_no;
    const updated = await command(
      "Issuing dual brief",
      `/v1/workspaces/${encodeURIComponent(current.workspace_id)}/maps/${mapNo}/brief/issue`,
      {},
    );
    if (updated?.active_brief) {
      emitBriefEvent({
        type: "BRIEF_ISSUED",
        workspaceId: current.workspace_id,
        mapNo,
        briefVersion: updated.active_brief.brief_version,
      });
      setExportMode("dual");
    }
  }, [command]);

  const handleRevokeBrief = useCallback(async () => {
    const current = stateRef.current;
    if (!current) return;
    const mapNo = current.series.game_no;
    const prevVersion = current.active_brief?.brief_version ?? null;
    const updated = await command(
      "Revoking brief",
      `/v1/workspaces/${encodeURIComponent(current.workspace_id)}/maps/${mapNo}/brief/revoke`,
      { reason: "COACH_REVOKED" },
    );
    if (updated) {
      emitBriefEvent({
        type: "BRIEF_REVOKED",
        workspaceId: current.workspace_id,
        mapNo,
        briefVersion: prevVersion,
      });
    }
  }, [command]);

  async function completeDraft() {
    let current = stateRef.current;
    if (!current?.synthetic || actionBusy || commandInFlight.current || notice?.stale) return;
    commandInFlight.current = true;
    const sequence = ++requestSequence.current;
    setBusy("Completing legal fixture draft");
    setNotice(null);
    try {

      for (let action = 0; action < 20 && !current.draft.complete; action += 1) {
        const next = current.draft.next_action;
        const available = current.draft.pool.filter((champion) => champion.available);
        const choice = available[0];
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

  // Global keyboard shortcuts (strictly suppressed when focus is inside editable controls).
  useEffect(() => {
    if (gateBlocked || archived) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (document.querySelector("dialog[open]") || isEditableTarget(event.target)) return;

      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen(!paletteOpen);
        return;
      }

      if (event.target instanceof Element && event.target.closest("#kc-drawer")) return;
      if (event.key === "Escape") {
        if (paletteOpen) {
          event.preventDefault();
          setPaletteOpen(false);
          return;
        }
        if (lockModalOpen) {
          event.preventDefault();
          setLockModalOpen(false);
          return;
        }
        if (rosterPopoverOpen) {
          event.preventDefault();
          setRosterPopoverOpen(false);
          return;
        }
        if (exportMode !== null) {
          event.preventDefault();
          setExportMode(null);
          return;
        }
        if (peekTab) {
          event.preventDefault();
          closePeek();
          return;
        }
        return;
      }

      if (event.metaKey || event.ctrlKey || event.altKey) return;

      if (event.key === "[") {
        event.preventDefault();
        toggleRail();
        return;
      }

      const overlayOpen =
        paletteOpen || lockModalOpen || rosterPopoverOpen || exportMode !== null;
      if (overlayOpen) return;

      if (
        contour === "series" &&
        state &&
        !choosingScenario &&
        (event.key === "1" || event.key === "2" || event.key === "3" || event.key === "4")
      ) {
        const map: Record<string, View> = {
          "1": "draft",
          "2": "strategy",
          "3": "replay",
          "4": "review",
        };
        event.preventDefault();
        navigateView(map[event.key], { syncSeriesUrl: true });
        return;
      }

      if (
        view === "replay" &&
        state?.replay &&
        canControlReplay &&
        !actionBusy &&
        !stale
      ) {
        if (event.key === "ArrowLeft" && state.replay.cursor_game_ms > 0) {
          event.preventDefault();
          void command(
            "Previous checkpoint",
            `/v1/replay/sessions/${encodeURIComponent(state.replay.session_id)}/commands`,
            { command: "prev" },
          );
        } else if (
          event.key === "ArrowRight" &&
          !state.replay.at_end &&
          state.replay.cursor_game_ms < state.replay.max_game_ms
        ) {
          event.preventDefault();
          void command(
            "Advancing replay",
            `/v1/replay/sessions/${encodeURIComponent(state.replay.session_id)}/commands`,
            { command: "step" },
          );
        }
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [
    actionBusy,
    canControlReplay,
    choosingScenario,
    closePeek,
    command,
    contour,
    exportMode,
    lockModalOpen,
    navigateView,
    gateBlocked,
    archived,
    paletteOpen,
    peekTab,
    rosterPopoverOpen,
    setPaletteOpen,
    setRosterPopoverOpen,
    stale,
    state,
    toggleRail,
    view,
  ]);

  const showWelcomeHeading =
    !gateBlocked && !guest &&
    (choosingScenario ||
      (!state &&
        view !== "signals" &&
        view !== "scouting" &&
        view !== "clash" &&
        view !== "forge" &&
        view !== "playbook" &&
        view !== "meta" &&
        view !== "matchups" &&
        view !== "research"));
  const pageHeadingText = demoGateRequired
    ? "Demo access gate"
    : needsSignIn
      ? "Staff sign-in"
      : showWelcomeHeading
        ? "Series preparation"
        : viewTitle(view, state);

  const showKeepAliveForge = Boolean(
    forgeMountedFor === sessionKey && (auth?.authenticated || guest) && !gateBlocked,
  );
  const forgeVisible = showKeepAliveForge && view === "forge" && !choosingScenario;

  const handleProposal = useCallback(
    (snapshot: WorkspaceSnapshot) => {
      requestSequence.current += 1;
      accept(snapshot);
      setForgeResetNonce((n) => n + 1);
      navigateView("strategy", { syncSeriesUrl: false });
    },
    [accept, navigateView],
  );

  const openTopbarExport = useCallback(() => {
    if (!stateRef.current) return;
    setExportMode(stateRef.current.active_brief || isViewerRole ? "dual" : "legacy");
  }, [isViewerRole]);

  const manageSeries = canManageSeries ? (mode: SeriesAction) => {
    setSeriesDialog({ mode, source: state, owner: sessionKey });
  } : undefined;
  const confirmSeries = async () => {
    const source = seriesDialog?.source;
    if (!source || !manageSeries || actionBusy || stale || source.workspace_id !== stateRef.current?.workspace_id) return;
    if (!await canLeaveSeries()) return;
    const restore = seriesDialog.mode === "restore";
    const next = await command(
      restore ? "Restoring series" : "Saving backup and clearing series",
      `/v1/workspaces/${encodeURIComponent(source.workspace_id)}/${restore ? "restore" : "clear"}`,
      { expected_state_version: source.context.state_version, context_ref: source.context_ref },
    );
    setSeriesDialog(null);
    if (!next) return;
    setSeriesResult({ id: next.workspace_id, restored: restore });
    setChoosingScenario(false);
    setForgeResetNonce(n => n + 1);
    setRosterPopoverOpen(false);
    setLockModalOpen(false);
    setExportMode(null);
    closePeek();
    navigateView(stageView(next.stage), { syncSeriesUrl: true });
  };
  const seriesModal = manageSeries && seriesDialog?.owner === sessionKey && (
    <SeriesBackupDialog mode={seriesDialog.mode} state={seriesDialog.source}
      changed={stale || state?.workspace_id !== seriesDialog.source?.workspace_id ||
        state?.context_ref.context_hash !== seriesDialog.source?.context_ref.context_hash ||
        state?.context.state_version !== seriesDialog.source?.context.state_version}
      busy={Boolean(actionBusy)} close={() => setSeriesDialog(null)} confirm={() => void confirmSeries()} />
  );

  if (archived && state && !gateBlocked) {
    return (
      <main className="kr-backup-page">
        <header>
          <h1>Kairon Rift</h1>
          <div className="kr-backup-actions">
            {manageSeries && <Button variant="secondary" onClick={() => manageSeries("history")}>Series backups</Button>}
            <Button variant="secondary" disabled={Boolean(busy)} onClick={() => void refresh()}>Refresh</Button>
            {isSharedMode && <Button variant="ghost" disabled={authBusy} onClick={() => void changeSession()}>Sign out</Button>}
          </div>
        </header>
        {notice && <p role="alert">{notice.message} {notice.hint}</p>}
        <SavedSeries state={state} manage={manageSeries} disabled={Boolean(actionBusy || stale)} />
        {dialog}
      {seriesModal}
        <LegalNotice />
      </main>
    );
  }

  const championFor = (id: string) =>
    state?.draft.pool.find((c) => c.champion_id === id)?.name ?? id;

  const topbar = (
    <WorkspaceTopbar
      onTeamSignIn={guest ? () => requestSignIn(true) : undefined}
      auth={auth}
      authBusy={authBusy}
      busy={busy}
      state={state}
      contour={contour}
      view={view}
      density={density}
      peekTab={peekTab}
      agentOpen={agentOpen}
      stale={stale}
      needsSignIn={gateBlocked}
      refresh={() => void refresh()}
      handleSignOut={() => void changeSession()}
      onSwitchTeam={(team) => void changeSession(team)}
      onSessionRevoked={() => void handleHostedSessionRevoked()}
      canRefresh={Boolean(
        state || readWorkspaceIdFromUrl() || readStorage("localStorage", STORAGE_KEY),
      )}
      onExport={stale || busy === "Refreshing workspace" ? undefined : openTopbarExport}
      onOpenPalette={() => setPaletteOpen(true)}
      onTogglePeek={togglePeek}
      onOpenAgent={choosingScenario || pendingCreate ? undefined : () => {
        // The topbar is an entry point. Only explicit Hide or Toggle actions close Q&A.
        if (agentInputRef.current) {
          focusAgentQuestion(agentInputRef.current);
        } else {
          waitingForAgent.current = true;
          setAgentOpen(true);
        }
      }}
      onChangeDensity={setDensity}
      syncUrl={writeWorkspaceIdToUrl}
    />
  );
  const seriesTools = state && !gateBlocked && !guest && contour === "series" && !choosingScenario && (
    <SeriesTools
      state={state}
      onToggleRoster={() => setRosterPopoverOpen(!rosterPopoverOpen)}
      rosterOpen={rosterPopoverOpen}
      rosterPopover={
        rosterPopoverOpen && state && !gateBlocked ? (
          <RosterSubPopover
            state={state}
            disabled={Boolean(actionBusy || stale)}
            canManageLineup={canManageLineup}
            onClose={() => setRosterPopoverOpen(false)}
            onPatchLineup={handlePatchMapLineup}
          />
        ) : null
      }
    />
  );

  return (
    <Confirmation.Provider value={confirm}>
    <div
      className="app-shell"
      data-agent={staffCopilot && copilotOpen ? "open" : "closed"}
      data-density={density}
      data-role-names={showRoleNames ? "on" : "off"}
      data-rail={collapsed ? "collapsed" : "expanded"}
    >
      <a className="skip-link" href="#main-content">
        Skip to workspace
      </a>

      {dialog}
      {seriesModal}
      <WorkspaceSidebar
        more={compact && <>{topbar}{seriesTools}</>}
        rosterOpen={rosterPopoverOpen}
        closeRoster={() => setRosterPopoverOpen(false)}
        guest={guest}
        showRoleNames={showRoleNames}
        onRoleNamesChange={(visible) => {
          setShowRoleNames(visible);
          writeStorage("localStorage", ROLE_NAMES_KEY, visible ? "on" : "off");
        }}
        state={state}
        contour={contour}
        view={view}
        collapsed={collapsed}
        busy={Boolean(busy)}
        offline={Boolean(notice?.offline || (!auth && !authLoading))}
        needsSignIn={gateBlocked}
        deploymentStatus={guest ? "Free Competitive Mode"
          : !auth ? authLoading ? "Connecting…" : "Connection unavailable"
          : isSharedMode ? "Shared staff workspace" : "Local development"}
        canCreate={canCreate}
        manageSeries={manageSeries}
        clearDisabled={Boolean(stale || choosingScenario)}
        onToggleCollapse={() => {
          if (compactDock) setCompactDock(false);
          if (railCollapsed || !compactDock) toggleRail();
        }}
        navigateContour={(nextContour) => {
          navigateContour(nextContour, Boolean(state));
          setChoosingScenario(false);
        }}
        navigateView={(nextView) => {
          navigateView(nextView, { syncSeriesUrl: contour === "series" });
          setChoosingScenario(false);
        }}
        choose={() => {
          navigateView("draft", { syncSeriesUrl: false });
          setChoosingScenario(true);
        }}
      />

      <div className="main-shell">
        {!compact && topbar}
        <SubNav
          guest={guest}
          localArchives={auth?.auth_mode === "LOCAL_LOOPBACK"}
          contour={contour}
          view={view}
          state={state}
          choosingScenario={choosingScenario}
          needsSignIn={gateBlocked}
          onNavigate={(next) => {
            navigateView(next, { syncSeriesUrl: false });
            setChoosingScenario(false);
          }}
          onSelectStep={(stepView) => {
            navigateView(stepView, { syncSeriesUrl: true });
            setChoosingScenario(false);
          }}
          seriesTools={!compact && seriesTools}
        />

        {state && !gateBlocked && !stale && exportMode === "legacy" && (
          <ExportModal
            onAuthError={report}
            key={state.workspace_id}
            state={state}
            view={view}
            close={() => setExportMode(null)}
          />
        )}

        {state && !gateBlocked && !stale && exportMode === "dual" && (
          <DualBriefModal
            state={state}
            auth={auth}
            close={() => setExportMode(null)}
            onAuthError={report}
          />
        )}

        {state && !gateBlocked && lockModalOpen && (
          <LockConfirmModal
            open={lockModalOpen}
            state={state}
            disabled={Boolean(actionBusy || stale)}
            canActivatePlan={canActivatePlan}
            championFor={championFor}
            onConfirmActivate={(recordOnly) =>
              void handleConfirmActivateFromModal(recordOnly)
            }
            onReviewFirst={() => setLockModalOpen(false)}
          />
        )}

        {state && !gateBlocked && (
          <PeekDrawer
            state={state}
            activeTab={peekTab}
            onSelectTab={openPeek}
            onClose={closePeek}
            onOpenFullView={(target) => {
              navigateView(target, { syncSeriesUrl: false });
              setChoosingScenario(false);
            }}
          />
        )}

        {!gateBlocked && (
          <CommandPalette
            guest={guest}
            localArchives={auth?.auth_mode === "LOCAL_LOOPBACK"}
            open={paletteOpen}
            state={state}
            density={density}
            canCreate={canCreate}
            stale={stale || busy === "Refreshing workspace"}
            onClose={() => setPaletteOpen(false)}
            onNavigateView={(next) => {
              navigateView(next, { syncSeriesUrl: false });
              setChoosingScenario(false);
            }}
            onChooseSeries={() => {
              navigateView("draft", { syncSeriesUrl: false });
              setChoosingScenario(true);
            }}
            onOpenBrief={openTopbarExport}
            onOpenRoster={() => setRosterPopoverOpen(true)}
            onOpenPeek={openPeek}
            onToggleCopilot={staffCopilot ? () => setCopilotOpen(open => !open) : undefined}
            onToggleAgent={() => setAgentOpen((open) => !open)}
            onToggleDensity={() => setDensity(density === "coach" ? "analyst" : "coach")}
            onRefresh={() => void refresh()}
          />
        )}

        <main id="main-content" tabIndex={-1} className="main-content">
          <div className="kr-workspace-head">
            {compact && state && !gateBlocked && <div className="kr-mobile-status">
              {density === "analyst" && <span>Analyst view · </span>}
              {state.synthetic && contour !== "series" && <strong>Synthetic fixture · </strong>}
              {poolLabel(state, true)}
              {contour === "series" && stageView(state.stage) !== view && ` · Map ${state.series.game_no} · ${words(state.stage)}`}
            </div>}
            <div className={seriesTools ? "sr-only" : "kr-view-heading"}>
              <h1>{pageHeadingText}</h1>
            </div>

            {seriesResult && seriesResult.id === state?.workspace_id && manageSeries && (
              <div className="kr-backup-result" role="status">
                <Icon name="shield" size={18}/>
                <strong>{seriesResult.restored ? "Series restored" : "Series cleared · Backup saved"}</strong>
                {!seriesResult.restored && state?.series.reset_from &&
                  <a href={"?workspace=" + encodeURIComponent(state.series.reset_from)}>Open backup</a>}
                <button type="button" aria-label="Dismiss series update" onClick={() => setSeriesResult(null)}>
                  <Icon name="close" size={16} />
                </button>
              </div>
            )}
            {notice && !gateBlocked && (
              <div
                ref={recoveryNotice}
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
                      Saved view from {lastVerified?.toLocaleString() ?? "the previous session"}.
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
                  (state ||
                    readWorkspaceIdFromUrl() ||
                    readStorage("localStorage", STORAGE_KEY)) && (
                    <Button
                      onClick={() => void refresh()}
                      variant="secondary"
                      disabled={Boolean(busy)}
                      icon="refresh"
                    >
                      Refresh
                    </Button>
                  )
                )}
              </div>
            )}

            {priorPlan && view === "strategy" && <div className="kr-inline-banner">
              Unsaved Copilot draft
              <Button variant="secondary" onClick={() => {
                setMapEdits(priorPlan.map);
                setIntentDraft(priorPlan.intent);
                setIntentLoad(n => n + 1);
                setPriorPlan(null);
              }}>Discard draft and restore edits</Button>
            </div>}
            {busy && (
              <div className="operation-status" role="status" aria-live="polite">
                <span className="loading-dot" />
                {busy}…
              </div>
            )}

            {showKeepAliveForge && auth && (
              <div className="kr-keepalive-host" hidden={!forgeVisible}>
                <ErrorBoundary key={`forge:${sessionKey}:${forgeResetNonce}`} label="Draft Forge">
                  <Suspense fallback={LAZY_FALLBACK}>
                    <DraftForgePanel
                      key={`${sessionKey}:${forgeResetNonce}`}
                      auth={auth}
                      state={state}
                      disabled={Boolean(actionBusy || stale)}
                      hidden={!forgeVisible}
                      onAsk={staffCopilot ? setForgeAsk : undefined}
                      onAuthError={report}
                      onProposal={handleProposal}
                    />
                  </Suspense>
                </ErrorBoundary>
              </div>
            )}
          </div>

          {authLoading && !auth && !demoGateRequired ? (
            <div className="operation-status" role="status" aria-live="polite">
              <span className="loading-dot" />
              Checking staff session…
            </div>
          ) : demoGateRequired ? (
            <DemoAccessGate
              busy={demoGateBusy}
              error={demoGateError}
              onUnlock={handleDemoUnlock}
            />
          ) : needsSignIn ? (
            <>
              {freeAccess && <Button variant="secondary" disabled={authBusy} onClick={() => requestSignIn(false)}>
                Back to Free Tier
              </Button>}
              <StaffSignIn
                auth={auth}
                busy={authBusy}
                error={authError}
                requestedWorkspace={readWorkspaceIdFromUrl()}
                onSignIn={handleSignIn}
              />
            </>
          ) : guest && !FREE_VIEWS.has(view) ? (
            <section className="panel kr-pro-preview" aria-label="Pro Team Workspaces">
              <h2>Pro Team Workspaces</h2>
              <p>Sign in to use {viewTitle(view)} with your team. Prepare Fearless BO3 and BO5 series
                with private scrims, opponent scouting and shared playbooks.</p>
              <p>Follow the active plan in Plan Monitor and issue separate staff and player briefs.</p>
              <Button onClick={() => requestSignIn(true)}>Team sign-in</Button>
            </section>
          ) : notice?.forbidden && !state && readWorkspaceIdFromUrl() ? (
            <section className="panel" aria-label="Workspace access restricted">
              <EmptyPanel icon="lock" title="Team isolation active">
                This shared workspace belongs to another team. No draft, scouting,
                or plan state is displayed outside the authorized team.
              </EmptyPanel>
            </section>
          ) : !guest && pendingCreate && !busy ? (
            <section className="panel" aria-label="Pending series creation">
              <h2>Recover series creation</h2>
              <p>
                The creation request for{" "}
                {"fixture_id" in pendingCreate
                  ? pendingCreate.fixture_id
                  : `${pendingCreate.manual_setup.home_team_name} vs ${pendingCreate.manual_setup.away_team_name}`}{" "}
                has no confirmed reply.
              </p>
              <Button onClick={() => void retryPendingCreate(pendingCreate)}>
                Retry series creation
              </Button>
              <Button
                variant="ghost"
                onClick={() => {
                  writeStorage("sessionStorage", PENDING_CREATE_KEY, "");
                  setPendingCreate(null);
                  if (!state || !noticeRef.current?.stale) setNotice(null);
                  setChoosingScenario(true);
                }}
              >
                Start a different series
              </Button>
            </section>
          ) : view === "clash" && !choosingScenario && (guest || auth?.authenticated) ? (
            <ErrorBoundary key={`clash:${sessionKey}`} label={viewTitle(view)}>
              {guest && <GuestDecision sample={auth?.flyquest_jayce} signIn={() => requestSignIn(true)}
                intel={() => navigateView("meta")} forge={() => navigateView("forge")} />}
              <Suspense fallback={LAZY_FALLBACK}>
                <ClashPrepPanel key={sessionKey} auth={auth} onAuthError={report} />
              </Suspense>
            </ErrorBoundary>
          ) : view === "forge" && !choosingScenario ? null
            : !state && view === "signals" && !choosingScenario && auth?.authenticated ? (
            <ErrorBoundary key={`signals:${sessionKey}`} label={viewTitle(view)}>
              <Suspense fallback={LAZY_FALLBACK}>
                <SoloqScrimsPanel auth={auth} onAuthError={report} />
              </Suspense>
            </ErrorBoundary>
          ) : !state && view === "meta" && !choosingScenario && (guest || auth?.authenticated) ? (
            <ErrorBoundary key={`meta:${sessionKey}`} label={viewTitle(view)}>
              <Suspense fallback={LAZY_FALLBACK}>
                <MetaPatchesPanel
                  state={null}
                  onAuthError={report}
                  nameFor={(id) => id}
                  championFor={(id) => id}
                />
              </Suspense>
            </ErrorBoundary>
          ) : !state && view === "matchups" && !choosingScenario && (guest || auth?.authenticated) ? (
            <ErrorBoundary key={`matchups:${sessionKey}`} label={viewTitle(view)}>
              <Suspense fallback={LAZY_FALLBACK}>
                <MatchupsPanel onAuthError={report} />
              </Suspense>
            </ErrorBoundary>
          ) : view === "research" && !choosingScenario && auth?.authenticated ? (
            <ErrorBoundary key={`research:${sessionKey}`} label={viewTitle(view)}>
              <Suspense fallback={LAZY_FALLBACK}>
                <ResearchLabPanel onAuthError={report} auth={auth}
                  workspaceId={stale || archived ? undefined : state?.workspace_id}
                  localArchives={auth.auth_mode === "LOCAL_LOOPBACK"} />
              </Suspense>
            </ErrorBoundary>
          ) : !state && view === "scouting" && !choosingScenario && auth?.authenticated ? (
            <section className="panel evidence-stack kr-scout-start" aria-label="Scouting series">
              <h2>Scout your next opponent</h2>
              <p>Choose a series to see opponent drafts released by its history cutoff.</p>
              {busy ? <p role="status">{busy}…</p> : canCreate ?
                <Button onClick={() => setChoosingScenario(true)}>Choose series</Button> :
                <p>Open an authorized workspace link from your team.</p>}
            </section>
          ) : !state && view === "playbook" && !choosingScenario && auth?.authenticated ? (
            <ErrorBoundary key={`playbook:${sessionKey}`} label={viewTitle(view)}>
              <Suspense fallback={LAZY_FALLBACK}>
                <PlaybookPanel
                  auth={auth}
                  state={null}
                  onAuthError={report}
                  onReview={() => setChoosingScenario(true)}
                />
              </Suspense>
            </ErrorBoundary>
          ) : !state || choosingScenario ? (
            <Welcome
              busy={Boolean(busy)}
              canCreate={canCreate}
              onCreate={create}
              hosted={auth?.auth_mode === "HOSTED_TEAM"}
              key={sessionKey}
              canPractice={canManageSeries}
              canReadSeries={!!auth?.authenticated && !guest && allowed.has("workspace.read")}
              onOpenWorkspace={openSavedSeries}
              onCreateManual={createManual}
              onReturn={state || view === "scouting" ? () => setChoosingScenario(false) : undefined}
            />
          ) : (
            <>
              <div className="workspace-layout">
                <div className="workspace-primary">
                  <ErrorBoundary key={`ws:${sessionKey}:${state.workspace_id}`} resetKey={view} label={pageHeadingText}>
                    <WorkspaceViews
                      mapEdits={mapEdits} setMapEdits={setMapEdits}
                      intentLoad={intentLoad} intentDraft={intentDraft} setIntentDraft={setIntentDraft}
                      onProposal={handleProposal}
                      state={state}
                      view={view}
                      setView={(next) => navigateView(next, { syncSeriesUrl: false })}
                      auth={auth}
                      busy={actionBusy}
                      stale={stale}
                      command={command}
                      completeDraft={completeDraft}
                      onLockDraft={handleLockDraft}
                      onSaveRoleTask={handleSaveRoleTask}
                      onSaveMapNote={handleSaveMapNote}
                      onRecordResult={handleRecordResult}
                      onCorrectResult={handleCorrectResult}
                      onIssueBrief={handleIssueBrief}
                      onRevokeBrief={handleRevokeBrief}
                      onOpenBriefModal={busy === "Refreshing workspace" ? undefined : () => setExportMode("dual")}
                      onOpenPeek={openPeek}
                      report={report}
                      choose={() => {
                        navigateView("draft", { syncSeriesUrl: false });
                        setChoosingScenario(true);
                      }}
                    />
                  </ErrorBoundary>
                  {!stale &&
                    view !== "research" &&
                    view !== "meta" &&
                    view !== "matchups" &&
                    view !== "playbook" &&
                    view !== "clash" &&
                    view !== "forge" &&
                    view !== "signals" && (
                      <ErrorBoundary key={`agent:${view}:${sessionKey}`} label="Evidence Inspector">
                        <Suspense fallback={null}>
                          <StrategicAgentPanel
                            state={state}
                            activeView={view}
                            expanded={agentOpen}
                            onToggleExpanded={() => setAgentOpen((open) => !open)}
                            inputRef={registerAgentInput}
                            onWorkspaceError={report}
                          />
                        </Suspense>
                      </ErrorBoundary>
                    )}
                </div>
              </div>
              <footer className="workspace-footer">
                {compact && <Button icon="refresh" variant="secondary" disabled={Boolean(busy)}
                  onClick={() => void refresh()}>Refresh workspace</Button>}
                {notice?.stale || notice?.offline ? <strong>Saved view · refresh required</strong>
                  : lastVerified && <details>
                    <summary>Synced {lastVerified.toLocaleTimeString()}</summary>
                    <time dateTime={lastVerified.toISOString()}>{lastVerified.toISOString()}</time>
                  </details>}
              </footer>
            </>
          )}
          <LegalNotice />
        </main>
      </div>
      {staffCopilot && auth && (
        <Suspense fallback={null}>
          <KaironCopilotOrb key={`${sessionKey}:${authEpoch}`} host={copilotHost} auth={auth} view={choosingScenario ? "draft" : view}
            open={copilotOpen} setOpen={setCopilotOpen}
            forgeAsk={forgeAsk} consumeForgeAsk={() => setForgeAsk(null)}
            state={state} onError={report} switchingSeries={choosingScenario}
            returnToDraft={() => {
              navigateView("draft", { syncSeriesUrl: true });
              setChoosingScenario(false);
              if (compact) setCopilotOpen(false);
            }} />
        </Suspense>
      )}
    </div>
    </Confirmation.Provider>
  );
}

export default function App() {
  return (
    <WorkspaceShellProvider>
      <AppShell />
    </WorkspaceShellProvider>
  );
}
