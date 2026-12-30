import { useEffect, useRef, useState, type RefObject } from "react";
import { Icon } from "./Icons";
import type { WorkspaceSnapshot } from "./types";
import { type View, viewTitle } from "./WorkspaceSidebar";

export function WorkspaceHeading({
  state, needsSignIn, view, syncUrl, agentInputRef, openAgent, contextOpen, setContextOpen,
}: {
  state: WorkspaceSnapshot | null;
  needsSignIn: boolean;
  view: View;
  syncUrl: (id: string) => void;
  agentInputRef: RefObject<HTMLInputElement | null>;
  openAgent?: () => void;
  contextOpen: boolean;
  setContextOpen: (open: boolean) => void;
}) {
  const [copyFeedback, setCopyFeedback] = useState<string | null>(null);
  const copyTimerRef = useRef<number | null>(null);
  useEffect(() => {
    return () => {
      if (copyTimerRef.current !== null) window.clearTimeout(copyTimerRef.current);
    };
  }, []);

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

  return (
    <div className="page-heading">
      <div>
        <h1>
          {needsSignIn
            ? "Staff sign-in"
            : state
              ? viewTitle(view, state)
              : "Series preparation"}
        </h1>
      </div>
      {state && !needsSignIn && (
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
          {openAgent && view !== "research" && view !== "meta" && (
            <button
              type="button"
              className="context-button"
              onClick={() => {
                openAgent();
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
              Evidence Inspector
            </button>
          )}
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
  );
}
