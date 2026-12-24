// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { useEffect, useRef, useState } from "react";
import type {
  AuthStatusResponse,
  DualBriefExportResponse,
} from "../../contracts/generated/http";
import { api, ApiError, isWorkspaceError } from "./api";
import { subscribeBriefEvents } from "./briefSync";
import type { WorkspaceSnapshot } from "./types";
import { Badge, Button } from "./WorkspaceUi";

type Audience = DualBriefExportResponse["audience"];
type BriefFmt = DualBriefExportResponse["format"];

function downloadMarkdown(brief: DualBriefExportResponse) {
  const url = URL.createObjectURL(
    new Blob([brief.content], { type: "text/markdown;charset=utf-8" }),
  );
  const link = document.createElement("a");
  link.href = url;
  link.download = `${brief.export_id}.md`;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function DualBriefModal({
  state,
  auth,
  close,
  onAuthError,
  onSwitchLegacy,
}: {
  state: WorkspaceSnapshot;
  auth: AuthStatusResponse | null;
  close: () => void;
  onAuthError: (error: unknown) => void;
  onSwitchLegacy?: () => void;
}) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const frameRef = useRef<HTMLIFrameElement>(null);
  const isViewer =
    Boolean(auth && auth.auth_mode !== "LOCAL_LOOPBACK" && auth.principal?.role === "VIEWER");
  const activeBrief = state.active_brief ?? null;
  const mapNo = activeBrief?.map_no ?? state.series.game_no;

  const [audience, setAudience] = useState<Audience>(isViewer ? "player" : "staff");
  const [format, setFormat] = useState<BriefFmt>("md");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [revokedAlert, setRevokedAlert] = useState<string | null>(null);
  const [exportData, setExportData] = useState<DualBriefExportResponse | null>(null);
  const [printReady, setPrintReady] = useState(false);
  const [copyStatus, setCopyStatus] = useState<string | null>(null);
  const initialBriefVersionRef = useRef<number | null>(activeBrief?.brief_version ?? null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (!dialog.open) dialog.showModal();
    return () => {
      if (dialog.open) dialog.close();
    };
  }, []);

  // Immediately clear preview if parent state reflects revocation or version supersession.
  useEffect(() => {
    const currentVersion = activeBrief?.brief_version ?? null;
    if (
      initialBriefVersionRef.current !== null &&
      currentVersion !== initialBriefVersionRef.current
    ) {
      setExportData(null);
      setPrintReady(false);
      setRevokedAlert(
        "Active brief changed or was revoked. Refresh workspace to load the latest approved brief.",
      );
    }
  }, [activeBrief?.brief_version]);

  // Cross-tab BroadcastChannel + storage fallback revocation subscription.
  useEffect(() => {
    return subscribeBriefEvents((event) => {
      if (event.workspaceId !== state.workspace_id || event.mapNo !== mapNo) return;
      if (
        event.type === "BRIEF_REVOKED" ||
        (event.type === "BRIEF_ISSUED" &&
          event.briefVersion !== initialBriefVersionRef.current)
      ) {
        setExportData(null);
        setPrintReady(false);
        setError(null);
        setRevokedAlert(
          "This brief was revoked or superseded in another tab. Refresh before sharing.",
        );
      }
    });
  }, [mapNo, state.workspace_id]);

  // Auto-fetch active brief whenever audience or format changes.
  useEffect(() => {
    if (revokedAlert || !activeBrief) return;
    const controller = new AbortController();
    setBusy(true);
    setError(null);
    setPrintReady(false);
    setCopyStatus(null);
    api
      .exportMapBrief(
        state.workspace_id,
        mapNo,
        { audience, format, briefVersion: activeBrief.brief_version },
        controller.signal,
      )
      .then((result) => {
        if (controller.signal.aborted) return;
        if (
          result.brief_version !== activeBrief.brief_version ||
          result.context_hash !== activeBrief.context_hash
        ) {
          setExportData(null);
          setRevokedAlert(
            "Active brief changed or was revoked. Refresh workspace to load the latest approved brief.",
          );
          return;
        }
        setExportData(result);
      })
      .catch((reason: unknown) => {
        if (controller.signal.aborted) return;
        if (reason instanceof ApiError && reason.code === "BRIEF_STALE_OR_REVOKED") {
          setExportData(null);
          setPrintReady(false);
          setRevokedAlert(
            [reason.message, reason.recoveryHint].filter(Boolean).join(" "),
          );
          return;
        }
        if (isWorkspaceError(reason)) {
          onAuthError(reason);
          return;
        }
        setExportData(null);
        setError(
          reason instanceof ApiError
            ? [reason.code, reason.message, reason.recoveryHint]
                .filter(Boolean)
                .join(" · ")
            : "Could not load brief export.",
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) setBusy(false);
      });
    return () => controller.abort();
  }, [
    activeBrief,
    audience,
    format,
    mapNo,
    onAuthError,
    revokedAlert,
    state.workspace_id,
  ]);

  async function copyChatSnippet() {
    if (!exportData) return;
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(exportData.content);
        setCopyStatus("Copied to clipboard");
      } else {
        setCopyStatus("Clipboard unavailable · copy manually");
      }
    } catch {
      setCopyStatus("Clipboard blocked · copy manually");
    }
  }

  return (
    <dialog
      ref={dialogRef}
      className="kr-z3-dialog kr-z3-dialog-wide"
      aria-labelledby="dual-brief-title"
      data-testid="dual-brief-modal"
      onCancel={(event) => {
        event.preventDefault();
        close();
      }}
    >
      <div className="panel-heading">
        <div>
          <p className="section-kicker">
            MAP {mapNo} · SERVER-RENDERED DUAL BRIEF
          </p>
          <h2 id="dual-brief-title">
            Dual Brief Export{" "}
            {activeBrief ? `(v${activeBrief.brief_version})` : ""}
          </h2>
        </div>
        <div className="kr-brief-actions">
          {onSwitchLegacy && !isViewer && (
            <Button variant="ghost" onClick={onSwitchLegacy}>
              Legacy Workspace Brief
            </Button>
          )}
          <Button variant="ghost" onClick={close}>
            Close
          </Button>
        </div>
      </div>

      <div className="kr-tab-bar" role="tablist" aria-label="Brief audience">
        <button
          type="button"
          role="tab"
          aria-selected={audience === "staff"}
          className={`kr-tab-btn ${audience === "staff" ? "is-active" : ""}`}
          disabled={isViewer}
          title={isViewer ? "Coach or Analyst role required" : undefined}
          onClick={() => setAudience("staff")}
        >
          Staff
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={audience === "player"}
          className={`kr-tab-btn ${audience === "player" ? "is-active" : ""}`}
          onClick={() => setAudience("player")}
        >
          Players
        </button>
        {isViewer && (
          <span className="role-authority-hint">
            Coach or Analyst role required for Staff brief
          </span>
        )}
      </div>

      <div className="kr-tab-bar" role="tablist" aria-label="Brief format">
        {(
          [
            ["md", "Markdown"],
            ["html", "Print HTML"],
            ["chat", "Chat snippet"],
          ] as const
        ).map(([fmtKey, label]) => (
          <button
            key={fmtKey}
            type="button"
            role="tab"
            aria-selected={format === fmtKey}
            className={`kr-tab-btn ${format === fmtKey ? "is-active" : ""}`}
            onClick={() => setFormat(fmtKey)}
          >
            {label}
          </button>
        ))}
      </div>

      {revokedAlert && (
        <div
          className="notice"
          role="alert"
          data-testid="brief-revoked-alert"
        >
          <div>
            <strong>Brief revoked or superseded</strong>
            <p>{revokedAlert}</p>
          </div>
        </div>
      )}

      {error && !revokedAlert && (
        <div className="notice" role="alert">
          <p>{error}</p>
        </div>
      )}

      {!activeBrief && !revokedAlert && (
        <p className="body-muted">
          No active brief is currently issued for Map {mapNo}. Issue a brief from Step 2 first.
        </p>
      )}

      {busy && !revokedAlert && (
        <p role="status" className="body-muted">
          Loading {audience} brief ({format})…
        </p>
      )}

      {exportData && !revokedAlert && (
        <section className="kr-brief-output" aria-label="Dual brief preview">
          <div className="kr-peek-card-head">
            <Badge tone={exportData.audience === "player" ? "positive" : "accent"}>
              {exportData.audience === "player"
                ? "Player-safe allowlist"
                : "Internal staff brief"}{" "}
              · v{exportData.brief_version}
            </Badge>
            <div className="kr-brief-actions">
              {exportData.format === "md" && (
                <Button
                  variant="secondary"
                  onClick={() => downloadMarkdown(exportData)}
                >
                  Download MD
                </Button>
              )}
              {exportData.format === "html" && (
                <Button
                  variant="secondary"
                  disabled={!printReady}
                  onClick={() => frameRef.current?.contentWindow?.print()}
                >
                  Print / Save as PDF
                </Button>
              )}
              {exportData.format === "chat" && (
                <>
                  <Button
                    variant="secondary"
                    onClick={() => void copyChatSnippet()}
                  >
                    Copy Chat
                  </Button>
                  {copyStatus && (
                    <span className="copy-feedback" role="status">
                      {copyStatus}
                    </span>
                  )}
                </>
              )}
            </div>
          </div>

          {exportData.format === "html" ? (
            <iframe
              ref={frameRef}
              title="Dual brief print preview"
              sandbox="allow-same-origin allow-modals"
              srcDoc={exportData.content}
              onLoad={() => setPrintReady(true)}
            />
          ) : (
            <pre
              data-testid={
                exportData.format === "chat"
                  ? "dual-brief-chat"
                  : "dual-brief-markdown"
              }
            >
              {exportData.content}
            </pre>
          )}
        </section>
      )}
    </dialog>
  );
}
