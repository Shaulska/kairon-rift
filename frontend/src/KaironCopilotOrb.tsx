import { useEffect, useLayoutEffect, useRef, useState } from "react";
import type { AuthStatusResponse, CopilotForgeContext, CatalogView, CoachPlanEdits, CopilotForgeLineupAction, CopilotDraftUndoAction, CopilotNavigateAction, CopilotDraftStepAction, CopilotProposedRoleTask, CopilotStatusResponse } from "../../contracts/generated/http";
import { ApiError, copilotApi } from "./api";
import { readStorage, writeStorage } from "./storage";
import { BRAND_PATH } from "./Design";
import type { WorkspaceSnapshot } from "./types";
import type { Receipt, View } from "./WorkspaceShellContext";
import { KaironCopilotDrawer } from "./KaironCopilotDrawer";
import "./kairon-copilot.css";

export interface CopilotHostActions {
  canMutateDraft: boolean;
  canMutatePlan: boolean;
  canSaveTasks: boolean;
  dirtyPlan: boolean;
  blockedReason: string;
  catalog: CatalogView | null;
  navigateView: (view: View, filters?: Partial<CopilotNavigateAction>, signal?: AbortSignal) => Promise<Receipt>;
  handoffToDraftForge: (action: CopilotForgeLineupAction) => Promise<Receipt>;
  undoDraft: (action: CopilotDraftUndoAction) => Promise<boolean>;
  applyDraftAction: (action: CopilotDraftStepAction) => Promise<boolean>;
  loadPlanDraft: (draft: {
    seriesIntent: string; winCondition: string; mapObjectives: CoachPlanEdits["map_objectives"]; fallbackPlan: string;
  } | { objectivesOnly: CoachPlanEdits["map_objectives"] }) => Promise<Receipt>;
  refreshWorkspace: () => Promise<void>;
  saveRoleTasksBatch: (tasks: CopilotProposedRoleTask[], idempotencyKey: string) => Promise<boolean>;
  openDualBrief?: () => void;
}

export type CopilotProps = {
  host: CopilotHostActions;
  switchingSeries: boolean;
  returnToDraft: () => void;
  forgeAsk: CopilotForgeContext | null;
  consumeForgeAsk: () => void;
  auth: AuthStatusResponse;
  state: WorkspaceSnapshot | null;
  view: View;
  onError: (error: unknown) => void;
};

function Mark() {
  return (
    <svg aria-hidden="true" viewBox="-500 -500 1000 1000" fill="currentColor" width="28" height="28">
      <g className="kc-mark-outer">
        <path d={BRAND_PATH} />
        <path d={BRAND_PATH} transform="rotate(180)" />
      </g>
      <g className="kc-mark-inner">
        <rect className="kc-core" x="-80.249" y="-80.249" width="160.499" height="160.499" rx="15.250" transform="rotate(45)" />
      </g>
    </svg>
  );
}

// Tablets share the scrollport with controls. Narrow screens reserve a separate dock.
function useControlClearance(open: boolean) {
  const ref = useRef<HTMLButtonElement>(null);
  useLayoutEffect(() => {
    if (open) return;
    const orb = ref.current!;
    let frame = 0;
    function place() {
      frame = 0;
      let bottom = 20;
      let right = 20;
      if (innerWidth > 768 && innerWidth < 1024) {
        const size = orb.offsetWidth;
        // Forge's empty slot button covers the entire card, and its pool scrolls independently.
        const controls = document.querySelectorAll<HTMLElement>(
          ".main-content :is(button, a, summary, input, select, textarea, [role=button], [tabindex='0'], .forge-slot-card:has(.forge-slot-empty-row))",
        );
        const pool = document.querySelector(".main-content .forge-pool-section")?.getBoundingClientRect();
        const rects = [];
        for (const el of controls) {
          const r = el.getBoundingClientRect();
          if (r.right < innerWidth - 240 || r.top >= innerHeight || r.bottom <= 0) continue;
          if (el.tagName !== "SUMMARY" && el.closest("details:not([open])")) continue;
          if (pool && (r.bottom <= pool.top || r.top >= pool.bottom) && el.closest(".forge-pool-section")) continue;
          rects.push(r);
        }
        rects.sort((a, b) => b.bottom - a.bottom);
        // On dense rows a small horizontal shift keeps the button near the lower edge.
        let best = Infinity;
        for (const offset of [20, 60, 100, 140, 170]) {
          const x = innerWidth - offset;
          let y = innerHeight - 20;
          for (const r of rects) {
            if (r.left < x + 6 && r.right > x - size - 6 && r.top < y + 6 && r.bottom > y - size - 6) {
              y = r.top - 6;
            }
          }
          const cost = innerHeight - y + offset;
          if (y > size && cost < best) {
            best = cost;
            bottom = innerHeight - y;
            right = offset;
          }
        }
      }
      orb.style.bottom = bottom === 20 ? "" : bottom + "px";
      orb.style.right = right === 20 ? "" : right + "px";
      orb.style.setProperty("--kc-shift", (20 - right) + "px");
    }
    function schedule() {
      if (!frame) frame = requestAnimationFrame(place);
    }
    function onScroll() {
      if (innerWidth > 768 && innerWidth < 1024) schedule();
    }
    const observer = new ResizeObserver(schedule);
    observer.observe(document.querySelector(".main-content")!);
    window.addEventListener("scroll", onScroll, true);
    window.addEventListener("resize", schedule);
    place();
    return () => {
      observer.disconnect();
      window.removeEventListener("scroll", onScroll, true);
      window.removeEventListener("resize", schedule);
      cancelAnimationFrame(frame);
    };
  }, [open]);
  return ref;
}

// CSS zoom can reduce the available board width without changing a media query.
function useAgentFrame(orb: React.RefObject<HTMLButtonElement | null>, open: boolean) {
  const [frame, measure] = useState({ width: innerWidth, rail: 64, scale: 1 });
  useLayoutEffect(() => {
    if (!open) return;
    const shell = orb.current!.parentElement!;
    const rail = shell.querySelector<HTMLElement>(".kr-rail")!;
    const update = () => measure({
      width: Math.min(innerWidth, shell.clientWidth), rail: rail.offsetWidth,
      scale: shell.getBoundingClientRect().width / (shell.offsetWidth || 1) || 1,
    });
    update();
    const observer = new ResizeObserver(update);
    observer.observe(shell);
    observer.observe(rail);
    return () => observer.disconnect();
  }, [orb, open]);
  return frame;
}

function AgentSplitter({ frame, storageKey }: { frame: ReturnType<typeof useAgentFrame>; storageKey: string }) {
  const bar = useRef<HTMLDivElement>(null);
  const [preferred, resize] = useState(() => {
    const stored = Number(readStorage("sessionStorage", storageKey));
    return Number.isFinite(stored) && stored > 0 ? stored : undefined;
  });
  useEffect(() => {
    if (preferred != null) writeStorage("sessionStorage", storageKey, String(preferred));
  }, [preferred, storageKey]);
  const max = Math.max(320, Math.min(520, frame.width - frame.rail - 448));
  const clamp = (n: number) => Math.max(320, Math.min(max, Math.round(n)));
  const width = clamp(preferred ?? (frame.width >= 1440 ? 392 : 360));
  useLayoutEffect(() => {
    const shell = bar.current!.parentElement!;
    shell.style.setProperty("--kr-agent-width", width + "px");
    return () => { shell.style.removeProperty("--kr-agent-width"); };
  }, [width]);
  return <div ref={bar} className="kc-splitter" role="separator" tabIndex={0} aria-label="Resize Kairon Agent"
    aria-controls="kc-drawer" aria-orientation="vertical" aria-valuemin={320} aria-valuemax={max}
    aria-valuenow={width} aria-valuetext={width + " pixels"}
    onKeyDown={e => {
      if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
      e.preventDefault();
      resize(clamp(width + (e.key === "ArrowLeft" ? 16 : -16)));
    }}
    onPointerDown={e => { if (e.button === 0) e.currentTarget.setPointerCapture(e.pointerId); }}
    onPointerMove={e => {
      if (e.currentTarget.hasPointerCapture(e.pointerId)) resize(clamp(frame.width - e.clientX / frame.scale));
    }} />;
}

export default function KaironCopilotOrb(props: CopilotProps & { open: boolean; setOpen: (open: boolean) => void }) {
  const { auth, onError, open, setOpen } = props;
  const [activity, setActivity] = useState("idle");
  const [status, setStatus] = useState<CopilotStatusResponse | null>(null);
  const orb = useControlClearance(open);
  const frame = useAgentFrame(orb, open);
  const sheet = frame.width < 1024;
  const opener = useRef<HTMLElement | null>(null);
  useLayoutEffect(() => {
    if (open) {
      const active = document.activeElement;
      opener.current = active instanceof HTMLElement && active !== document.body && !active.closest("dialog")
        ? active : orb.current;
    } else if (opener.current) {
      const target = opener.current.isConnected ? opener.current : orb.current;
      opener.current = null;
      target?.focus({ preventScroll: true });
    }
  }, [open, orb]);
  useEffect(() => { if (props.forgeAsk) setOpen(true); }, [props.forgeAsk, setOpen]);
  useEffect(() => {
    const controller = new AbortController();
    copilotApi(auth).status(controller.signal).then(setStatus).catch(error => {
      if (!controller.signal.aborted && error instanceof ApiError && error.status === 401) onError(error);
    });
    return () => controller.abort();
  }, [auth, open, onError]);

  function close() {
    setOpen(false);
  }

  return (
    <>
      <button type="button" ref={orb} className="kc-orb" data-activity={activity}
        aria-label="Kairon Agent · Voice & Workspace Copilot" aria-expanded={open} aria-controls="kc-drawer"
        onClick={() => open ? close() : setOpen(true)}>
        <Mark />
        <span className="kc-tip" aria-hidden="true">Kairon Agent</span>
      </button>
      {open && !sheet && <AgentSplitter frame={frame}
        storageKey={"kairon.agent.width." + JSON.stringify([auth.auth_mode, auth.principal?.actor_id, auth.principal?.team_id])} />}
      <KaironCopilotDrawer {...props}
        open={open} sheet={sheet} scale={frame.scale} close={close} status={status} setStatus={setStatus}
        setActivity={setActivity} />
    </>
  );
}
