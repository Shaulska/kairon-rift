import { useEffect, useRef, useState, type FormEvent } from "react";
import type { WorkspaceExportRequest, WorkspaceExportResponse } from "../../contracts/generated/http";
import { api, ApiError, isWorkspaceError, requireCurrentContext } from "./api";
import type { WorkspaceSnapshot } from "./types";
import type { View } from "./WorkspaceSidebar";
import { Button } from "./WorkspaceUi";
import "./export.css";

function download(brief: WorkspaceExportResponse) {
  const url = URL.createObjectURL(new Blob([brief.content], { type: "text/markdown;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = brief.export_id + ".md";
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function ExportModal({ state, view, close, onAuthError }: {
  onAuthError: (error: unknown) => void;
  state: WorkspaceSnapshot;
  view: View;
  close: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const frame = useRef<HTMLIFrameElement>(null);
  const pending = useRef<AbortController | null>(null);
  const [scope, setScope] = useState<WorkspaceExportRequest["scope"]>(
    view === "strategy" ? "PLAN" : view === "review" ? "DECISION_REVIEW" : "FULL_BRIEF",
  );
  const [format, setFormat] = useState<WorkspaceExportRequest["format"]>("MARKDOWN");
  const [monitor, setMonitor] = useState(true);
  const [cutoff, setCutoff] = useState("");
  const [correction, setCorrection] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<WorkspaceExportResponse | null>(null);
  const [printReady, setPrintReady] = useState(false);

  useEffect(() => {
    const element = dialog.current!;
    element.showModal();
    return () => {
      pending.current?.abort();
      element.close();
    };
  }, []);

  function clearPreview() {
    pending.current?.abort();
    setBusy(false);
    setError("");
    setResult(null);
    setPrintReady(false);
  }

  async function preview(event: FormEvent) {
    event.preventDefault();
    clearPreview();
    const controller = new AbortController();
    pending.current = controller;
    setBusy(true);
    try {
      const brief = await api.exportBrief(state.workspace_id, {
        scope, format, perspective_kind: "TEAM", include_monitor: monitor,
        as_of_seconds: monitor && cutoff ? Number(cutoff) : null,
        include_correction: monitor && correction,
      }, controller.signal);
      if (controller.signal.aborted) return;
      requireCurrentContext(state.context_ref.context_hash, brief.context_hash);
      setResult(brief);
    } catch (reason) {
      if (!controller.signal.aborted && isWorkspaceError(reason)) {
        onAuthError(reason);
        return;
      }
      if (!controller.signal.aborted) setError(reason instanceof ApiError
        ? [reason.code, reason.message, reason.recoveryHint].filter(Boolean).join(" · ")
        : "Export unavailable. Retry preview.");
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  return <dialog className="brief-dialog" aria-labelledby="brief-title" ref={dialog} onCancel={close}>
    <div className="panel-heading">
      <h2 id="brief-title">Export brief</h2>
      <Button variant="ghost" onClick={close}>Close</Button>
    </div>
    <form onSubmit={preview} onChange={clearPreview}>
      <div className="brief-options">
        <label>Scope
          <select className="brief-control" value={scope}
            onChange={e => setScope(e.target.value as WorkspaceExportRequest["scope"])}>
            <option value="PLAN">Plan brief</option>
            <option value="DECISION_REVIEW">Decision &amp; review</option>
            <option value="FULL_BRIEF">Full series brief</option>
          </select>
        </label>
        <label>Format
          <select className="brief-control" value={format}
            onChange={e => setFormat(e.target.value as WorkspaceExportRequest["format"])}>
            <option value="MARKDOWN">Markdown (.md)</option>
            <option value="PRINT_HTML">Print / PDF sheet</option>
          </select>
        </label>
        <label>Perspective
          <select className="brief-control" defaultValue="TEAM" aria-describedby="brief-policy">
            <option>TEAM</option>
            <option disabled>OBSERVER</option>
          </select>
        </label>
      </div>
      <p id="brief-policy">Team visibility only. Observer telemetry stays redacted. Check coach notes before sharing.</p>
      <label><input type="checkbox" checked={monitor} onChange={e => setMonitor(e.target.checked)} /> Include monitor</label>
      {monitor && cutoff && <p>Inspection only. Current advice and later responses are omitted.</p>}
      {monitor && <div className="brief-options">
        <label>Monitor cutoff (seconds)
          <input className="brief-control" type="number" min="0" step="1" placeholder="Current cursor"
            value={cutoff} onChange={e => setCutoff(e.target.value)} />
        </label>
        <label><input type="checkbox" checked={correction} onChange={e => setCorrection(e.target.checked)} /> Late correction addendum</label>
      </div>}
      <Button type="submit" disabled={busy}>{busy ? "Preparing…" : "Preview brief"}</Button>
    </form>
    {error && <p role="alert" className="notice">{error}</p>}
    {result && (result.context_hash !== state.context_ref.context_hash
      ? <p role="alert">Workspace changed. Refresh the workspace and preview again.</p>
      : <section className="brief-preview" aria-label="Server preview">
        {result.format === "MARKDOWN" ? <>
          <Button variant="secondary" onClick={() => download(result)}>Download Markdown</Button>
          <pre>{result.content}</pre>
        </> : <>
          <Button variant="secondary" disabled={!printReady}
            onClick={() => frame.current?.contentWindow?.print()}>Print / Save as PDF</Button>
          <iframe title="Print preview" ref={frame} sandbox="allow-same-origin allow-modals"
            srcDoc={result.content} onLoad={() => setPrintReady(true)} />
        </>}
      </section>)}
  </dialog>;
}
