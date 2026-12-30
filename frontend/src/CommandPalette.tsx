// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { useEffect, useMemo, useRef, useState } from "react";
import { useModalDialog } from "./WorkspaceUi";
import type { KeyboardEvent } from "react";
import { KaironIcon, type KaironIconName } from "./components/icons";
import type { WorkspaceSnapshot } from "./types";
import { CONTOUR_META, FREE_VIEWS, VIEW_ALIASES, viewTitle, type DensityMode, type PeekTab, type View } from "./WorkspaceShellContext";

export interface PaletteItem {
  id: string;
  group: "Contours & Views" | "Archives" | "Quick Actions";
  label: string;
  keywords: string;
  hint?: string;
  icon: KaironIconName;
  disabled?: boolean;
  run: () => void;
}

export function CommandPalette({
  localArchives,
  guest,
  open,
  state,
  density,
  canCreate,
  stale,
  onClose,
  onNavigateView,
  onChooseSeries,
  onOpenBrief,
  onOpenRoster,
  onOpenPeek,
  onToggleAgent,
  onToggleCopilot,
  onToggleDensity,
  onRefresh,
}: {
  localArchives: boolean;
  guest: boolean;
  open: boolean;
  state: WorkspaceSnapshot | null;
  density: DensityMode;
  canCreate: boolean;
  stale: boolean;
  onClose: () => void;
  onNavigateView: (view: View) => void;
  onChooseSeries: () => void;
  onOpenBrief: () => void;
  onOpenRoster: () => void;
  onOpenPeek: (tab: PeekTab) => void;
  onToggleAgent: () => void;
  onToggleCopilot?: () => void;
  onToggleDensity: () => void;
  onRefresh: () => void;
}) {
  const dialog = useModalDialog(onClose, open);
  const inputRef = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState("");
  const [activeIndex, setActiveIndex] = useState(0);

  useEffect(() => {
    if (!open) return;
    setQuery("");
    setActiveIndex(0);
    const frame = requestAnimationFrame(() => inputRef.current?.focus());
    return () => cancelAnimationFrame(frame);
  }, [open]);

  const items = useMemo<PaletteItem[]>(() => {
    const list: PaletteItem[] = [
      {
        id: "view-meta",
        group: "Contours & Views",
        label: viewTitle("meta", state),
        keywords: "meta intel patches regimes tier1 kb",
        hint: CONTOUR_META.intel.label,
        icon: "contour-intel",
        run: () => onNavigateView("meta"),
      },
      {
        id: "view-matchups",
        group: "Contours & Views",
        label: viewTitle("matchups", state),
        keywords: "meta intel matchups 1v1 2v2 lane duo bot mid jungle",
        hint: CONTOUR_META.intel.label,
        icon: "matchup-versus",
        run: () => onNavigateView("matchups"),
      },
      {
        id: "view-scouting",
        group: "Contours & Views",
        label: viewTitle("scouting", state),
        keywords: "meta intel opponent scouting profile",
        hint: CONTOUR_META.intel.label,
        icon: "scouting",
        disabled: !state,
        run: () => onNavigateView("scouting"),
      },
      {
        id: "view-signals",
        group: "Contours & Views",
        label: viewTitle("signals", state),
        keywords: "meta intel soloq practice " + VIEW_ALIASES.signals,
        hint: CONTOUR_META.intel.label,
        icon: "soloq-spike",
        run: () => onNavigateView("signals"),
      },
      {
        id: "view-forge",
        group: "Contours & Views",
        label: viewTitle("forge", state),
        keywords: "draft playbooks forge composition tree",
        hint: CONTOUR_META.draft_playbooks.label,
        icon: "contour-draft",
        run: () => onNavigateView("forge"),
      },
      {
        id: "view-clash",
        group: "Contours & Views",
        label: viewTitle("clash", state),
        keywords: "squad team pool bans flex preparation 5-stack",
        hint: CONTOUR_META.draft_playbooks.label,
        icon: "contour-draft",
        run: () => onNavigateView("clash"),
      },
      {
        id: "view-playbook",
        group: "Contours & Views",
        label: viewTitle("playbook", state),
        keywords: "draft playbooks blueprint sandbox team",
        hint: CONTOUR_META.draft_playbooks.label,
        icon: "playbook-team",
        run: () => onNavigateView("playbook"),
      },
      {
        id: "view-draft",
        group: "Contours & Views",
        label: viewTitle("draft", state),
        keywords: "match series step 1 draft workspace fearless",
        hint: `${CONTOUR_META.series.label} · 1`,
        icon: "contour-series",
        run: () => onNavigateView("draft"),
      },
      {
        id: "view-strategy",
        group: "Contours & Views",
        label: viewTitle("strategy", state),
        keywords: "match series step 2 strategy active plan role tasks brief",
        hint: `${CONTOUR_META.series.label} · 2`,
        icon: "plan-edit",
        disabled: !state,
        run: () => onNavigateView("strategy"),
      },
      {
        id: "view-replay",
        group: "Contours & Views",
        label: viewTitle("replay", state),
        keywords: "match series step 3 monitor quick " + VIEW_ALIASES.replay,
        hint: `${CONTOUR_META.series.label} · 3`,
        icon: "replay-clip",
        disabled: !state,
        run: () => onNavigateView("replay"),
      },
      {
        id: "view-review",
        group: "Contours & Views",
        label: viewTitle("review", state),
        keywords: "match series step 4 review carry next map",
        hint: `${CONTOUR_META.series.label} · 4`,
        icon: "coach-decision",
        disabled: !state,
        run: () => onNavigateView("review"),
      },
      {
        id: "view-research",
        group: "Contours & Views",
        label: viewTitle("research", state),
        keywords: "verification models gates g0 g8 " + VIEW_ALIASES.research,
        hint: CONTOUR_META.lab.label,
        icon: "contour-lab",
        run: () => onNavigateView("research"),
      },
      {
        id: "archive-timed-replay",
        group: "Archives",
        label: "Timed Replay",
        keywords: "lab archive timed replay observer",
        hint: "Archive",
        icon: "replay-rofl",
        run: () => window.location.assign("?workspace=timed-replay"),
      },
      {
        id: "archive-retrospective",
        group: "Archives",
        label: "Source-backed review",
        keywords: "lab archive retrospective observer",
        hint: "Archive",
        icon: "as-known-then",
        run: () => window.location.assign("?workspace=retrospective"),
      },
      {
        id: "archive-delayed",
        group: "Archives",
        label: "Delayed series",
        keywords: "lab archive delayed series observer",
        hint: "Archive",
        icon: "prep-deadline",
        run: () => window.location.assign("?workspace=delayed-analysis"),
      },
      {
        id: "action-new-series",
        group: "Quick Actions",
        label: "New / Switch Series",
        keywords: "create manual synthetic bo3 bo5 switch series",
        icon: "contour-series",
        disabled: !canCreate,
        run: onChooseSeries,
      },
      {
        id: "action-brief",
        group: "Quick Actions",
        label: "Open Dual Brief",
        keywords: "export staff player brief pdf markdown chat",
        icon: "playbook-team",
        disabled: !state || stale,
        run: onOpenBrief,
      },
      {
        id: "action-roster",
        group: "Quick Actions",
        label: "Open Roster / Sub",
        keywords: "lineup substitute player roster",
        icon: "coach-override",
        disabled: !state,
        run: () => {
          onNavigateView("draft");
          onOpenRoster();
        },
      },
      {
        id: "action-evidence",
        group: "Quick Actions",
        label: "Open Evidence & Provenance",
        keywords: "reproducible context hash provenance drawer",
        icon: "as-known-then",
        disabled: !state,
        run: () => onOpenPeek("evidence"),
      },
      {
        id: "action-agent",
        group: "Quick Actions",
        label: "Evidence Inspector",
        keywords: "strategic agent qa series evidence",
        icon: "structural-passport",
        disabled: !state || stale,
        run: onToggleAgent,
      },
      {
        id: "action-copilot",
        group: "Quick Actions",
        label: "Kairon Agent",
        keywords: "voice workspace copilot",
        icon: "coach-decision",
        disabled: !onToggleCopilot,
        run: () => onToggleCopilot?.(),
      },
      {
        id: "action-density",
        group: "Quick Actions",
        label: `Switch Coach / Analyst Density (current: ${density})`,
        keywords: "density coach analyst compact",
        icon: "matchup-versus",
        run: onToggleDensity,
      },
      {
        id: "action-refresh",
        group: "Quick Actions",
        label: "Refresh workspace",
        keywords: "reload sync server state",
        icon: "rotation",
        disabled: !state,
        run: onRefresh,
      },
    ];
    const available = onToggleCopilot ? list : list.filter(item => item.id !== "action-copilot");
    if (guest) return available.filter(item => item.group !== "Archives").map(item =>
      item.group === "Contours & Views" && !FREE_VIEWS.has(item.id.slice(5) as View)
        ? { ...item, hint: "Pro", disabled: false } : item);
    return localArchives ? available : available.filter(item => !["archive-retrospective", "archive-delayed"].includes(item.id));
  }, [
    localArchives,
    guest,
    canCreate,
    density,
    onChooseSeries,
    onNavigateView,
    onOpenBrief,
    onOpenPeek,
    onOpenRoster,
    onRefresh,
    onToggleAgent,
    onToggleDensity,
    onToggleCopilot,
    stale,
    state,
  ]);

  const filtered = useMemo(() => {
    const tokens = query.trim().toLowerCase().split(/\s+/).filter(Boolean);
    const enabled = items.filter((item) => !item.disabled);
    if (!tokens.length) return enabled;
    return enabled.filter((item) => {
      const haystack = `${item.label} ${item.group} ${item.keywords} ${item.hint ?? ""}`.toLowerCase();
      return tokens.every((tok) => haystack.includes(tok));
    });
  }, [items, query]);

  const clampedIndex = Math.min(activeIndex, Math.max(0, filtered.length - 1));

  function execute(item: PaletteItem | undefined) {
    if (!item || item.disabled) return;
    onClose();
    item.run();
  }

  function handleKeyDown(event: KeyboardEvent<HTMLDialogElement>) {
    if (event.target instanceof HTMLElement && event.target.closest(".kr-palette-search button")) return;
    if (event.key === "ArrowDown") {
      event.preventDefault();
      if (filtered.length > 0) setActiveIndex((prev) => (prev + 1) % filtered.length);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      if (filtered.length > 0) setActiveIndex((prev) => (prev - 1 + filtered.length) % filtered.length);
    } else if (event.key === "Enter") {
      event.preventDefault();
      execute(filtered[clampedIndex]);
    } else if (event.key === "Escape") {
      event.preventDefault();
      onClose();
    }
  }

  return (
    <dialog
      {...dialog}
      className="kr-command-palette kr-surface-z3"
      aria-label="Command palette"
      onKeyDown={handleKeyDown}
    >
      <div className="kr-palette-search">
        <input
          ref={inputRef}
          type="search"
          aria-label="Filter views and actions"
          placeholder="Jump to contour, view, or coach action…"
          value={query}
          onChange={(event) => {
            setQuery(event.target.value);
            setActiveIndex(0);
          }}
        />
        <button type="button" aria-label="Close command palette" onClick={onClose}>Esc</button>
      </div>
      <div className="kr-palette-list" role="listbox" aria-label="Matching commands">
        {filtered.length === 0 ? (
          <p className="kr-palette-empty">No matching views or actions.</p>
        ) : (
          filtered.map((item, idx) => (
            <button
              key={item.id}
              type="button"
              role="option"
              aria-selected={idx === clampedIndex}
              className={`kr-palette-item ${idx === clampedIndex ? "is-selected" : ""}`}
              onMouseEnter={() => setActiveIndex(idx)}
              onClick={() => execute(item)}
            >
              <KaironIcon name={item.icon} size={17} />
              <span className="kr-palette-label">{item.label}</span>
              <span className="kr-palette-meta">{item.hint ?? item.group}</span>
            </button>
          ))
        )}
      </div>
    </dialog>
  );
}
