import { useEffect, useLayoutEffect, useRef, useState, type FormEvent } from "react";
import type { WorkspaceExportRequest, WorkspaceExportResponse } from "../../contracts/generated/http";
import { api, ApiError, isWorkspaceError, requireCurrentContext } from "./api";
import type { WorkspaceSnapshot } from "./types";
import type { View } from "./WorkspaceSidebar";
import { createBriefFile, type DownloadFormat } from "./briefExport";
import { Button } from "./WorkspaceUi";
import "./export.css";

type ExportFormat = WorkspaceExportRequest["format"] | DownloadFormat;

function CardPreview({ file }: { file: Blob }) {
  const image = useRef<HTMLImageElement>(null);
  useLayoutEffect(() => {
    const url = URL.createObjectURL(file);
    image.current!.src = url;
    return () => URL.revokeObjectURL(url);
  }, [file]);
  return <img ref={image} className="brief-card-preview" alt="Team brief card" />;
}

function download(file: Blob, filename: string) {
  const url = URL.createObjectURL(file);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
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
  const [format, setFormat] = useState<ExportFormat>("MARKDOWN");
  const [monitor, setMonitor] = useState(true);
  const [cutoff, setCutoff] = useState("");
  const [correction, setCorrection] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [prepared, setPrepared] = useState<{ brief: WorkspaceExportResponse; card?: Blob } | null>(null);
  const result = prepared?.brief;
  const card = prepared?.card;
  const [printReady, setPrintReady] = useState(false);

  useEffect(() => {
    const element = dialog.current!;
    element.showModal();
    return () => {
      element.close();
    };
  }, []);

  function clearPreview() {
    pending.current?.abort();
    setBusy(false);
    setError("");
    setPrepared(null);
    setPrintReady(false);
  }

  const contextHash = state.context_ref.context_hash;
  useLayoutEffect(() => {
    setBusy(false);
    return () => pending.current?.abort();
  }, [contextHash]);

  async function prepare(fileFormat?: DownloadFormat) {
    if (busy || (fileFormat && result?.context_hash !== contextHash)) return;
    if (fileFormat) setError("");
    else clearPreview();
    const controller = new AbortController();
    pending.current = controller;
    const { signal } = controller;
    const requested = !fileFormat && format === "PRINT_HTML" ? "PRINT_HTML" : "MARKDOWN";
    setBusy(true);
    try {
      const brief = fileFormat && result?.format === "MARKDOWN" ? result : await api.exportBrief(state.workspace_id, {
        scope, format: requested, perspective_kind: "TEAM", include_monitor: monitor,
        as_of_seconds: monitor && cutoff ? Number(cutoff) : null,
        include_correction: monitor && correction,
      }, signal);
      if (signal.aborted) return;
      requireCurrentContext(contextHash, brief.context_hash);
      if (brief.format !== requested) throw new Error("Unexpected export format");
      if (!fileFormat) {
        const image = format === "PNG" || format === "JPEG"
          ? await createBriefFile(brief, format, null, signal) : undefined;
        if (!signal.aborted) setPrepared({ brief, card: image });
        return;
      }
      const file = fileFormat === format && card ? card : await createBriefFile(brief, fileFormat, null, signal);
      if (signal.aborted) return;
      download(file, brief.export_id + "." + (fileFormat === "JPEG" ? "jpg" : fileFormat.toLowerCase()));
    } catch (reason) {
      if (signal.aborted) return;
      setPrepared(null);
      if (isWorkspaceError(reason)) {
        onAuthError(reason);
        return;
      }
      setError(reason instanceof ApiError
        ? [reason.code, reason.message, reason.recoveryHint].filter(Boolean).join(" · ")
        : "Export unavailable. Retry preview.");
    } finally {
      if (!signal.aborted) setBusy(false);
    }
  }

  function preview(event: FormEvent) {
    event.preventDefault();
    void prepare();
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
            onChange={e => setFormat(e.target.value as ExportFormat)}>
            <option value="MARKDOWN">Markdown (.md)</option>
            <option value="PRINT_HTML">Print / PDF sheet</option>
            <option value="PNG">Image card (.png)</option>
            <option value="JPEG">Image card (.jpg)</option>
            <option value="DOC">Word document (.doc)</option>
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
        <div className="kr-actions">
          {result.format === "MARKDOWN" ?
            <Button variant={format === "MARKDOWN" ? "primary" : "secondary"} disabled={busy} onClick={() => download(
              new Blob([result.content], { type: "text/markdown;charset=utf-8" }), result.export_id + ".md",
            )}>Download Markdown</Button> :
            <Button variant="primary" disabled={busy || !printReady}
              onClick={() => frame.current?.contentWindow?.print()}>Print / Save as PDF</Button>}
          {(["PNG", "JPEG", "DOC"] as const).map(type =>
            <Button key={type} variant={type === format ? "primary" : "secondary"} disabled={busy}
              onClick={() => void prepare(type)}>Download {type}</Button>)}
        </div>
        {result.format === "PRINT_HTML" ?
          <iframe title="Print preview" ref={frame} sandbox="allow-same-origin allow-modals"
            srcDoc={result.content} onLoad={() => setPrintReady(true)} /> :
          card ? <>
            <details><summary>Read brief as text</summary><pre>{result.content}</pre></details>
            <CardPreview file={card} />
          </> : <pre>{result.content}</pre>}
      </section>)}
  </dialog>;
}
