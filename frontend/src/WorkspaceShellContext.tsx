// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  useRef,
  type ReactNode,
} from "react";
import type { CopilotChampionRef, CopilotNavigateAction } from "../../contracts/generated/http";
import type { KaironIconName } from "./components/icons";
import { readStorage, writeStorage } from "./storage";
import type { WorkspaceSnapshot } from "./types";

export type Contour = "intel" | "draft_playbooks" | "series" | "lab";
export type View =
  | "meta"
  | "matchups"
  | "scouting"
  | "signals"
  | "clash"
  | "forge"
  | "playbook"
  | "draft"
  | "strategy"
  | "replay"
  | "review"
  | "research";
export type DensityMode = "coach" | "analyst";
export type PeekTab = "pool" | "evidence" | "scouting";

export type ForgeRole = "TOP" | "JUNGLE" | "MIDDLE" | "BOTTOM" | "SUPPORT";

export type CopilotSortBy = NonNullable<CopilotNavigateAction["sort_by"]>;

export interface CopilotViewDirective {
  nonce: number;
  view: View;
  role?: ForgeRole;
  sortBy?: CopilotSortBy;
  championSearch?: string;
  matchupMode?: CopilotNavigateAction["matchup_mode"];
  matchupLane?: CopilotNavigateAction["matchup_lane"];
  opponentChampion?: string;
  league?: CopilotNavigateAction["league_filter"];
  fromPatch?: string;
  toPatch?: string;
  allyPartnerChampion?: string;
  opponentPartnerChampion?: string;
  opponent?: string;
  patch?: string;
}

export interface ForgeHandoffSlot {
  role: ForgeRole;
  champion_id: string;
}

export interface ForgeHandoffPayload {
  nonce: number;
  sourceLabel: string;
  source?: "clash" | "playbook" | "copilot";
  priorityBans?: CopilotChampionRef[];
  league?: string;
  fromPatch?: string;
  toPatch?: string;
  allySlots: ForgeHandoffSlot[];
  enemySlots: ForgeHandoffSlot[];
}

export const RESERVED_WORKSPACES = new Set([
  "delayed-analysis",
  "timed-replay",
  "retrospective",
]);

const DENSITY_STORAGE_KEY = "kairon-rift.density.v1";
const RAIL_STORAGE_KEY = "kairon-rift.rail.v1";

export const CONTOUR_META: Record<
  Contour,
  { label: string; shortLabel: string; icon: KaironIconName; defaultView: View; views: View[] }
> = {
  intel: {
    label: "Intel",
    shortLabel: "Intel",
    icon: "contour-intel",
    defaultView: "meta",
    views: ["meta", "matchups", "scouting", "signals"],
  },
  draft_playbooks: {
    label: "Forge",
    shortLabel: "Forge",
    icon: "contour-draft",
    defaultView: "forge",
    views: ["forge", "clash", "playbook"],
  },
  series: {
    label: "Series",
    shortLabel: "Series",
    icon: "contour-series",
    defaultView: "draft",
    views: ["draft", "strategy", "replay", "review"],
  },
  lab: {
    label: "Lab",
    shortLabel: "Lab",
    icon: "contour-lab",
    defaultView: "research",
    views: ["research"],
  },
};

export const CONTOUR_ORDER: Contour[] = [
  "intel",
  "draft_playbooks",
  "series",
  "lab",
];

export const VIEW_TITLES: Record<View, string> = {
  meta: "Meta",
  matchups: "Matchups",
  scouting: "Scouting",
  signals: "Scrims",
  forge: "Draft Forge",
  clash: "Clash",
  playbook: "Playbook",
  draft: "Draft",
  strategy: "Plan",
  replay: "Replay",
  review: "Review",
  research: "Research",
};

export const SERIES_STEP_META = [
  { step: 1, view: "draft" },
  { step: 2, view: "strategy" },
  { step: 3, view: "replay" },
  { step: 4, view: "review" },
] as const;

const VALID_VIEWS = new Set<string>(Object.keys(VIEW_TITLES));
const VALID_CONTOURS = new Set<string>(CONTOUR_ORDER);

export const FREE_VIEWS = new Set<View>(["clash", "forge", "meta", "matchups"]);

export function viewTitle(view: View, state?: WorkspaceSnapshot | null): string {
  if (view === "replay" && state?.series.origin === "MANUAL") return "Map Log";
  return VIEW_TITLES[view];
}

export function contourForView(view: View): Contour {
  if (view === "meta" || view === "matchups" || view === "scouting" || view === "signals") return "intel";
  if (view === "forge" || view === "clash" || view === "playbook") return "draft_playbooks";
  if (view === "research") return "lab";
  return "series";
}

export function stageView(stage: WorkspaceSnapshot["stage"]): View {
  return stage === "PLAN"
    ? "strategy"
    : stage === "REPLAY"
      ? "replay"
      : stage === "REVIEW" || stage === "COMPLETE"
        ? "review"
        : "draft";
}

export function readWorkspaceIdFromUrl(): string | null {
  try {
    const raw = new URLSearchParams(window.location.search).get("workspace")?.trim() ?? "";
    if (!raw || RESERVED_WORKSPACES.has(raw)) return null;
    return raw;
  } catch {
    return null;
  }
}

function clearMatchupParams(params: URLSearchParams) {
  for (const key of ["lane", "league", "champion", "allyPartner", "opponentPartner", "fromPatch", "toPatch"]) {
    params.delete(key);
  }
  if (["1v1", "2v2"].includes(params.get("mode") ?? "")) params.delete("mode");
}

function readInitialUrlState(): {
  view: View;
  hasExplicitView: boolean;
  density: DensityMode;
  patch: string;
  opponent: string;
  mapParam: string;
} {
  let params: URLSearchParams | null = null;
  try {
    params = new URLSearchParams(window.location.search);
  } catch {
    params = null;
  }

  const rawView = params?.get("view")?.trim() ?? "";
  const rawContour = params?.get("contour")?.trim() ?? "";
  let view: View = "draft";
  let hasExplicitView = false;
  if (VALID_VIEWS.has(rawView)) {
    view = rawView as View;
    hasExplicitView = true;
  } else if (VALID_CONTOURS.has(rawContour)) {
    view = CONTOUR_META[rawContour as Contour].defaultView;
    hasExplicitView = true;
  }

  const rawMode = params?.get("mode")?.trim().toLowerCase();
  const storedDensity = readStorage("localStorage", DENSITY_STORAGE_KEY);
  const density: DensityMode =
    rawMode === "analyst" || rawMode === "coach"
      ? rawMode
      : storedDensity === "analyst"
        ? "analyst"
        : "coach";

  return {
    view,
    hasExplicitView,
    density,
    patch: params?.get("patch")?.trim() ?? "",
    opponent: view === "matchups" ? "" : params?.get("opponent")?.trim() ?? "",
    mapParam: params?.get("map")?.trim() ?? "",
  };
}

function readInitialRailCollapsed(): boolean {
  const stored = readStorage("localStorage", RAIL_STORAGE_KEY);
  if (stored === "collapsed") return true;
  if (stored === "expanded") return false;
  return false;
}

export function writeWorkspaceIdToUrl(workspaceId: string | null): void {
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

export function clearShellUrlParams(clearWorkspace = false): void {
  try {
    const url = new URL(window.location.href);
    const currentWorkspace = url.searchParams.get("workspace");
    if (clearWorkspace && currentWorkspace && !RESERVED_WORKSPACES.has(currentWorkspace)) {
      url.searchParams.delete("workspace");
    }
    url.searchParams.delete("contour");
    url.searchParams.delete("view");
    url.searchParams.delete("patch");
    url.searchParams.delete("opponent");
    url.searchParams.delete("map");
    clearMatchupParams(url.searchParams);
    window.history.replaceState(null, "", url.pathname + url.search + url.hash);
  } catch {
    // Ignore history restrictions in sandboxed browsing contexts.
  }
}

export interface WorkspaceShellContextValue {
  contour: Contour;
  view: View;
  hasExplicitInitialView: boolean;
  density: DensityMode;
  railCollapsed: boolean;
  peekTab: PeekTab | null;
  paletteOpen: boolean;
  rosterPopoverOpen: boolean;
  patchFilter: string;
  opponentFilter: string;
  copilotDirective: CopilotViewDirective | null;
  applyCopilotDirective: (directive: Omit<CopilotViewDirective, "nonce">) => void;
  clearCopilotDirective: () => void;
  forgeHandoff: ForgeHandoffPayload | null;
  navigateView: (next: View, options?: { syncSeriesUrl?: boolean }) => void;
  navigateContour: (next: Contour, hasWorkspace: boolean) => void;
  handoffToDraftForge: (payload: Omit<ForgeHandoffPayload, "nonce">) => void;
  clearForgeHandoff: () => void;
  setDensity: (next: DensityMode) => void;
  toggleRail: () => void;
  setRailCollapsed: (collapsed: boolean) => void;
  openPeek: (tab: PeekTab) => void;
  togglePeek: (tab: PeekTab) => void;
  closePeek: () => void;
  setPaletteOpen: (open: boolean) => void;
  setRosterPopoverOpen: (open: boolean) => void;
  setPatchFilter: (patch: string) => void;
  setOpponentFilter: (opponent: string) => void;
  syncSeriesContextToUrl: (state: WorkspaceSnapshot | null) => void;
  resetNavigationForSessionChange: (clearWorkspace?: boolean) => void;
}

const WorkspaceShellContext = createContext<WorkspaceShellContextValue | null>(null);

export function WorkspaceShellProvider({ children }: { children: ReactNode }) {
  const initial = useMemo(() => readInitialUrlState(), []);
  const [view, setViewState] = useState<View>(initial.view);
  const [explicitSeriesUrl, setExplicitSeriesUrl] = useState(
    initial.hasExplicitView && contourForView(initial.view) === "series",
  );
  const [density, setDensityState] = useState<DensityMode>(initial.density);
  const [railCollapsed, setRailCollapsedState] = useState<boolean>(readInitialRailCollapsed);
  const [peekTab, setPeekTab] = useState<PeekTab | null>(null);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [rosterPopoverOpen, setRosterPopoverOpen] = useState(false);
  const [patchFilter, setPatchFilterState] = useState(initial.patch);
  const [opponentFilter, setOpponentFilterState] = useState(initial.opponent);
  const [copilotDirective, setDirective] = useState<CopilotViewDirective | null>(null);
  const nonce = useRef(0);
  const clearCopilotDirective = useCallback(() => setDirective(null), []);
  const [forgeHandoff, setForgeHandoff] = useState<ForgeHandoffPayload | null>(null);

  const contour = contourForView(view);

  const replaceUrl = useCallback((mutate: (params: URLSearchParams) => void) => {
    try {
      const url = new URL(window.location.href);
      const before = url.search;
      mutate(url.searchParams);
      if (url.search !== before) {
        window.history.replaceState(null, "", url.pathname + url.search + url.hash);
      }
    } catch {
      // Ignore history restrictions in sandboxed browsing contexts.
    }
  }, []);

  const syncShellParams = useCallback(
    (
      nextView: View,
      nextDensity: DensityMode,
      nextPatch: string,
      nextOpponent: string,
      keepSeriesViewParam: boolean,
    ) => {
      const nextContour = contourForView(nextView);
      replaceUrl((params) => {
        const previous = params.get("view");
        if (previous === "matchups" && nextView !== "matchups") clearMatchupParams(params);
        if (nextContour !== "series") {
          params.set("contour", nextContour);
          params.set("view", nextView);
        } else if (keepSeriesViewParam) {
          params.delete("contour");
          params.set("view", nextView);
        } else {
          params.delete("contour");
          params.delete("view");
        }
        if (nextView === "matchups") {
          if (previous !== "matchups") params.delete("opponent");
          return;
        }
        if (nextDensity === "analyst") {
          params.set("mode", "analyst");
        } else {
          params.delete("mode");
        }
        if (nextPatch) {
          params.set("patch", nextPatch);
        } else {
          params.delete("patch");
        }
        if (nextOpponent) {
          params.set("opponent", nextOpponent);
        } else {
          params.delete("opponent");
        }
      });
    },
    [replaceUrl],
  );

  useEffect(() => {
    function restoreMatchups() {
      const next = readInitialUrlState();
      if (next.view === "matchups" || view === "matchups") {
        setDirective(null);
        setViewState(next.view);
      }
    }
    window.addEventListener("popstate", restoreMatchups);
    return () => window.removeEventListener("popstate", restoreMatchups);
  }, [view]);

  const navigateView = useCallback(
    (next: View, options?: { syncSeriesUrl?: boolean }) => {
      const nextContour = contourForView(next);
      const keepSeriesParam = Boolean(options?.syncSeriesUrl && nextContour === "series");
      setDirective(null);
      setViewState(next);
      setExplicitSeriesUrl(keepSeriesParam);
      syncShellParams(next, density, patchFilter, opponentFilter, keepSeriesParam);
    },
    [density, opponentFilter, patchFilter, syncShellParams],
  );

  const applyCopilotDirective = useCallback((directive: Omit<CopilotViewDirective, "nonce">) => {
    const { view: next, patch = patchFilter, opponent = opponentFilter } = directive;
    const series = contourForView(next) === "series";
    setViewState(next);
    setExplicitSeriesUrl(series);
    setPatchFilterState(patch);
    setOpponentFilterState(opponent);
    syncShellParams(next, density, patch, opponent, series);
    setDirective({ ...directive, nonce: ++nonce.current });
  }, [density, opponentFilter, patchFilter, syncShellParams]);

  const navigateContour = useCallback(
    (next: Contour, _hasWorkspace: boolean) => {
      navigateView(CONTOUR_META[next].defaultView, { syncSeriesUrl: false });
    },
    [navigateView],
  );

  const handoffToDraftForge = useCallback(
    (payload: Omit<ForgeHandoffPayload, "nonce">) => {
      setForgeHandoff((prev) => ({ ...payload, nonce: (prev?.nonce ?? 0) + 1 }));
      navigateView("forge", { syncSeriesUrl: false });
    },
    [navigateView],
  );

  const clearForgeHandoff = useCallback(() => {
    setForgeHandoff(null);
  }, []);

  const setDensity = useCallback(
    (next: DensityMode) => {
      setDensityState(next);
      writeStorage("localStorage", DENSITY_STORAGE_KEY, next);
      syncShellParams(view, next, patchFilter, opponentFilter, explicitSeriesUrl);
    },
    [explicitSeriesUrl, opponentFilter, patchFilter, syncShellParams, view],
  );

  const setRailCollapsed = useCallback((collapsed: boolean) => {
    setRailCollapsedState(collapsed);
    writeStorage("localStorage", RAIL_STORAGE_KEY, collapsed ? "collapsed" : "expanded");
  }, []);

  const toggleRail = useCallback(() => {
    setRailCollapsedState((prev) => {
      const next = !prev;
      writeStorage("localStorage", RAIL_STORAGE_KEY, next ? "collapsed" : "expanded");
      return next;
    });
  }, []);

  const openPeek = useCallback((tab: PeekTab) => setPeekTab(tab), []);
  const togglePeek = useCallback(
    (tab: PeekTab) => setPeekTab((prev) => (prev === tab ? null : tab)),
    [],
  );
  const closePeek = useCallback(() => setPeekTab(null), []);

  const setPatchFilter = useCallback(
    (patch: string) => {
      const cleaned = patch.trim();
      setPatchFilterState(cleaned);
      syncShellParams(view, density, cleaned, opponentFilter, explicitSeriesUrl);
    },
    [density, explicitSeriesUrl, opponentFilter, syncShellParams, view],
  );

  const setOpponentFilter = useCallback(
    (opponent: string) => {
      const cleaned = opponent.trim();
      setOpponentFilterState(cleaned);
      syncShellParams(view, density, patchFilter, cleaned, explicitSeriesUrl);
    },
    [density, explicitSeriesUrl, patchFilter, syncShellParams, view],
  );

  const syncSeriesContextToUrl = useCallback(
    (state: WorkspaceSnapshot | null) => {
      replaceUrl((params) => {
        if (!state) {
          params.delete("map");
          return;
        }
        if (state.series.game_no > 1) {
          params.set("map", String(state.series.game_no));
        } else {
          params.delete("map");
        }
      });
    },
    [replaceUrl],
  );

  const resetNavigationForSessionChange = useCallback(
    (clearWorkspace = false) => {
      setDirective(null);
      setViewState("draft");
      setExplicitSeriesUrl(false);
      setPeekTab(null);
      setPaletteOpen(false);
      setRosterPopoverOpen(false);
      setPatchFilterState("");
      setOpponentFilterState("");
      setForgeHandoff(null);
      clearShellUrlParams(clearWorkspace);
    },
    [],
  );

  // Sync URL mode when density came from localStorage? Keep URL clean unless changed or explicitly in URL.
  useEffect(() => {
    if (initial.density === "analyst") {
      writeStorage("localStorage", DENSITY_STORAGE_KEY, "analyst");
    }
  }, [initial.density]);

  const value = useMemo<WorkspaceShellContextValue>(
    () => ({
      contour,
      view,
      hasExplicitInitialView: initial.hasExplicitView,
      density,
      railCollapsed,
      peekTab,
      paletteOpen,
      rosterPopoverOpen,
      patchFilter,
      opponentFilter,
      copilotDirective,
      applyCopilotDirective,
      clearCopilotDirective,
      forgeHandoff,
      navigateView,
      navigateContour,
      handoffToDraftForge,
      clearForgeHandoff,
      setDensity,
      toggleRail,
      setRailCollapsed,
      openPeek,
      togglePeek,
      closePeek,
      setPaletteOpen,
      setRosterPopoverOpen,
      setPatchFilter,
      setOpponentFilter,
      syncSeriesContextToUrl,
      resetNavigationForSessionChange,
    }),
    [
      contour,
      view,
      initial.hasExplicitView,
      density,
      railCollapsed,
      peekTab,
      paletteOpen,
      rosterPopoverOpen,
      patchFilter,
      opponentFilter,
      copilotDirective,
      applyCopilotDirective,
      clearCopilotDirective,
      forgeHandoff,
      navigateView,
      navigateContour,
      handoffToDraftForge,
      clearForgeHandoff,
      setDensity,
      toggleRail,
      setRailCollapsed,
      openPeek,
      togglePeek,
      closePeek,
      setPatchFilter,
      setOpponentFilter,
      syncSeriesContextToUrl,
      resetNavigationForSessionChange,
    ],
  );

  return (
    <WorkspaceShellContext.Provider value={value}>
      {children}
    </WorkspaceShellContext.Provider>
  );
}

export function useWorkspaceShell(): WorkspaceShellContextValue {
  const ctx = useContext(WorkspaceShellContext);
  if (!ctx) {
    throw new Error("useWorkspaceShell must be used inside WorkspaceShellProvider.");
  }
  return ctx;
}

// Consume once, even when Forge stays mounted or a lazy panel waits for its index.
export function useCopilotDirective(view: View, apply: (directive: CopilotViewDirective) => void, ready = true) {
  const { copilotDirective, clearCopilotDirective } = useWorkspaceShell();
  const last = useRef(0);
  useEffect(() => {
    if (!ready || copilotDirective?.view !== view || last.current >= copilotDirective.nonce) return;
    last.current = copilotDirective.nonce;
    apply(copilotDirective);
    clearCopilotDirective();
  }, [apply, clearCopilotDirective, copilotDirective, ready, view]);
}
