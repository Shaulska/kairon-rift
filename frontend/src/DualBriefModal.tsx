// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { useCallback, useLayoutEffect, useRef, useState } from "react";
import type {
  AuthStatusResponse,
  DualBriefExportResponse,
} from "../../contracts/generated/http";
import { api, ApiError, isWorkspaceError } from "./api";
import { parseBrief, createBriefFile, type DownloadFormat } from "./briefExport";
import { useCatalogLookup } from "./Champion";
import { subscribeBriefEvents } from "./briefSync";
import type { WorkspaceSnapshot } from "./types";
import { Badge, Button, useModalDialog } from "./WorkspaceUi";

type Audience = DualBriefExportResponse["audience"];
type BriefFmt = DualBriefExportResponse["format"];

const changedMessage = "Active brief changed or was revoked. Refresh workspace to load the latest approved brief.";

function downloadFile(file: Blob, filename: string) {
  const url = URL.createObjectURL(file);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function BriefPage({ data }: { data: DualBriefExportResponse }) {
  const { title, meta, sections, footer } = parseBrief(data);
  return <article className="kr-brief-page" data-testid="dual-brief-markdown">
    <h3>{title}</h3>
    <p>{meta.filter(row => row.label !== "Context Hash").map(row => row.value).join(" · ")}</p>
    {sections.map(({ heading, rows }, i) => <section key={i}>
      <h4>{heading}</h4>
      {rows.map(({ label, value, cues }, j) => <p key={j}>
        {label && <strong>{label} · </strong>}{value}
        {cues?.map(([key, cue]) => <span key={key}><strong>{key} </strong>{cue}</span>)}
      </p>)}
    </section>)}
    <footer>{footer.replace(" · " + data.context_hash, "")}</footer>
    {data.audience === "staff" && <details><summary>Technical verification</summary>
      <code>{data.context_hash}</code></details>}
  </article>;
}

export function DualBriefModal({
  state,
  auth,
  close,
  onAuthError,
}: {
  state: WorkspaceSnapshot;
  auth: AuthStatusResponse | null;
  close: () => void;
  onAuthError: (error: unknown) => void;
}) {
  // Resolve the async opener before useModalDialog captures focus for Escape and Close.
  useLayoutEffect(() => {
    const active = document.activeElement;
    if (active?.matches("#role-tasks .kr-brief-actions")) {
      const issue = active.querySelector<HTMLButtonElement>(".kr-issue-brief:enabled");
      (issue ?? active.querySelector<HTMLButtonElement>("button:enabled"))?.focus({ preventScroll: true });
    } else if (active?.matches("body, #main-content, #role-tasks")) {
      // Map Log replaces Issue with Open Brief Export after a successful write.
      document.querySelector<HTMLButtonElement>(
        ".kr-manual-log-grid section > .kr-brief-actions > button:enabled, #role-tasks .kr-brief-controls button:enabled",
      )?.focus({ preventScroll: true });
    }
  }, []);
  const dialog = useModalDialog(close);
  const frameRef = useRef<HTMLIFrameElement>(null);
  const isViewer =
    Boolean(auth && auth.auth_mode !== "LOCAL_LOOPBACK" && auth.principal?.role === "VIEWER");
  const activeBrief = state.active_brief ?? null;
  const mapNo = activeBrief?.map_no ?? state.series.game_no;

  const [selectedAudience, setAudience] = useState<Audience>(isViewer ? "player" : "staff");
  const audience = isViewer ? "player" : selectedAudience;
  const { catalog } = useCatalogLookup(!state.synthetic && !!activeBrief);
  const [format, setFormat] = useState<BriefFmt>("md");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [revokedAlert, setRevokedAlert] = useState<string | null>(null);
  const [preview, setExportData] = useState<DualBriefExportResponse | null>(null);
  const [printReady, setPrintReady] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [saving, setSaving] = useState<DownloadFormat | null>(null);
  const request = useRef<AbortController | null>(null);
  const initial = useRef(activeBrief).current;
  const matches = useCallback((data: DualBriefExportResponse, expected: BriefFmt) =>
    data.audience === audience && data.format === expected && data.map_no === mapNo &&
    data.brief_id === activeBrief?.brief_id && data.brief_version === activeBrief.brief_version &&
    data.context_hash === activeBrief.context_hash, [activeBrief, audience, mapNo]);
  const exportData = preview && matches(preview, format) && !revokedAlert ? preview : null;

  const invalidate = useCallback((reason: string) => {
    request.current?.abort();
    setExportData(null);
    setPrintReady(false);
    setError(null);
    setRevokedAlert(reason);
  }, []);

  // Invalidate the preview and any in-flight encoding synchronously.
  useLayoutEffect(() => {
    if (initial && (activeBrief?.status !== "ACTIVE" || activeBrief.brief_id !== initial.brief_id ||
        activeBrief.brief_version !== initial.brief_version || activeBrief.context_hash !== initial.context_hash)) {
      invalidate(changedMessage);
    }
  }, [activeBrief, initial, invalidate]);

  useLayoutEffect(() => subscribeBriefEvents(event => {
    if (event.workspaceId !== state.workspace_id || event.mapNo !== mapNo) return;
    if (event.type === "BRIEF_REVOKED" || event.briefVersion !== initial?.brief_version) {
      invalidate("This brief was revoked or superseded in another tab. Refresh before sharing.");
    }
  }), [initial, invalidate, mapNo, state.workspace_id]);

  // A preview, its print frame and derived files share one cancellation scope.
  useLayoutEffect(() => {
    if (revokedAlert || !activeBrief) return;
    const controller = new AbortController();
    request.current = controller;
    setExportData(null);
    setBusy(true);
    setError(null);
    setPrintReady(false);
    setSaving(null);
    setFeedback(null);
    api.exportMapBrief(state.workspace_id, mapNo, {
      audience, format, briefVersion: activeBrief.brief_version,
    }, controller.signal).then(result => {
      if (controller.signal.aborted) return;
      if (matches(result, format)) setExportData(result);
      else invalidate(changedMessage);
    }).catch((reason: unknown) => {
      if (controller.signal.aborted) return;
      if (reason instanceof ApiError && reason.code === "BRIEF_STALE_OR_REVOKED") {
        invalidate([reason.message, reason.recoveryHint].filter(Boolean).join(" "));
      } else if (isWorkspaceError(reason)) {
        onAuthError(reason);
      } else {
        setError(reason instanceof ApiError
          ? [reason.code, reason.message, reason.recoveryHint].filter(Boolean).join(" · ")
          : "Could not load brief export.");
      }
    }).finally(() => {
      if (!controller.signal.aborted) setBusy(false);
    });
    return () => controller.abort();
  }, [activeBrief, audience, format, mapNo, matches, onAuthError, revokedAlert, state.workspace_id]);

  async function save(format: DownloadFormat) {
    const signal = request.current?.signal;
    if (!signal || signal.aborted || !exportData || saving) return;
    setSaving(format);
    setError(null);
    setFeedback(null);
    const approvedMarkdown = () => api.exportMapBrief(state.workspace_id, mapNo, {
      audience, format: "md", briefVersion: exportData.brief_version,
    }, signal);
    try {
      const source = exportData.format === "md" ? exportData : await approvedMarkdown();
      if (signal.aborted) return;
      if (!matches(source, "md")) return invalidate(changedMessage);
      const file = await createBriefFile(source, format, catalog, signal);
      if (signal.aborted) return;
      // Recheck authority after asynchronous image decoding and encoding, even
      // when a revocation took place on a device outside this browser.
      const current = await approvedMarkdown();
      if (signal.aborted) return;
      if (!matches(current, "md") || current.content !== source.content) return invalidate(changedMessage);
      const ext = format === "JPEG" ? "jpg" : format.toLowerCase();
      downloadFile(file, exportData.export_id + "." + ext);
      setFeedback("Saved " + format);
    } catch (reason) {
      if (signal.aborted) return;
      if (reason instanceof ApiError && (reason.code === "BRIEF_STALE_OR_REVOKED" || reason.status === 403)) {
        invalidate(changedMessage);
      } else if (isWorkspaceError(reason)) {
        onAuthError(reason);
      } else {
        setError("Could not save " + format + ". Retry or choose another format.");
      }
    } finally {
      if (!signal.aborted) setSaving(null);
    }
  }

  async function copyChatSnippet() {
    const signal = request.current?.signal;
    if (!exportData || !signal || signal.aborted) return;
    try {
      if (!navigator.clipboard?.writeText) return setFeedback("Clipboard unavailable · copy manually");
      await navigator.clipboard.writeText(exportData.content);
      if (!signal.aborted) setFeedback("Copied to clipboard");
    } catch {
      if (!signal.aborted) setFeedback("Clipboard blocked · copy manually");
    }
  }

  return (
    <dialog
      {...dialog}
      className="kr-z3-dialog kr-z3-dialog-wide kr-dual-brief"
      aria-labelledby="dual-brief-title"
      data-testid="dual-brief-modal"
    >
      <div className="panel-heading">
        <div>
          <p className="section-kicker">
            MAP {mapNo} · {audience === "player" ? "PLAYER PREVIEW" : "STAFF ONLY"}
          </p>
          <h2 id="dual-brief-title">
            Dual Brief Export{" "}
            {activeBrief ? `(v${activeBrief.brief_version})` : ""}
          </h2>
        </div>
        <div className="kr-brief-actions">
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
            ["md", "Page preview"],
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
              · v{exportData.brief_version} · Server-rendered
            </Badge>
            <div className="kr-brief-actions">
              {exportData.format === "md" && (
                <Button
                  disabled={!!saving}
                  onClick={() => downloadFile(new Blob([exportData.content], { type: "text/markdown;charset=utf-8" }), exportData.export_id + ".md")}
                >
                  Download MD
                </Button>
              )}
              {exportData.format === "html" && (
                <Button
                  disabled={!printReady || !!saving}
                  onClick={() => frameRef.current?.contentWindow?.print()}
                >
                  Print / Save as PDF
                </Button>
              )}
              {exportData.format === "chat" && (
                <Button disabled={!!saving} onClick={() => void copyChatSnippet()}>Copy Chat</Button>
              )}
              {(["PNG", "JPEG", "DOC"] as const).map(type =>
                <Button key={type} variant="secondary" disabled={!!saving} onClick={() => void save(type)}>
                  Download {type}
                </Button>
              )}
            </div>
          </div>
          <span className="kr-brief-feedback" role="status">{saving ? "Preparing " + saving + "…" : feedback}</span>

          {exportData.format === "html" ? (
            <iframe
              ref={frameRef}
              title="Dual brief print preview"
              sandbox="allow-same-origin allow-modals"
              srcDoc={exportData.content}
              onLoad={() => setPrintReady(true)}
            />
          ) : exportData.format === "md" ? (
            <BriefPage data={exportData} />
          ) : (
            <pre data-testid="dual-brief-chat">{exportData.content}</pre>
          )}
        </section>
      )}
    </dialog>
  );
}
