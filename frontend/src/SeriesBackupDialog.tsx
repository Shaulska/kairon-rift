// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { useEffect, useRef, useState } from "react";
import type { SeriesHistory } from "../../contracts/generated/http";
import type { WorkspaceSnapshot } from "./types";
import { api } from "./api";
import { Icon } from "./Icons";
import { Button, words } from "./WorkspaceUi";
import "./series-backup.css";

export type SeriesAction = "clear" | "history" | "restore";
const link = (workspaceId: string) => "?workspace=" + encodeURIComponent(workspaceId);
const date = (iso: string) => new Date(iso).toLocaleString();

function Position({ state }: { state: WorkspaceSnapshot }) {
  const { series, context, draft } = state;
  return (
    <div className="kr-backup-position">
      <strong>{series.label}</strong>
      <span>Game {series.game_no} · {series.teams.map(t => t.score).join("–")} · {words(state.stage)}
        {context.patch_id && <> · Patch {context.patch_id}</>}</span>
      <small>{series.completed_maps.length} completed {series.completed_maps.length === 1 ? "map" : "maps"} · {draft.actions.length} draft {draft.actions.length === 1 ? "action" : "actions"}</small>
    </div>
  );
}

function History({ current, close }: { current?: string; close: () => void }) {
  const [page, setPage] = useState(0);
  const [data, setData] = useState<SeriesHistory>();
  const [failed, setFailed] = useState(false);
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setData(undefined);
    setFailed(false);
    api.seriesBackups(page * 20, controller.signal).then(
      result => { if (!controller.signal.aborted) setData(result); },
      () => { if (!controller.signal.aborted) setFailed(true); },
    );
    return () => controller.abort();
  }, [page, retry]);

  return <>
    <p>Open a backup to review the saved position and restore it. New and restored series remain editable.</p>
    <div className="kr-backup-list" aria-label="Saved series" role="region">
      {failed ? <p role="alert">Could not load series. <Button variant="secondary" onClick={() => setRetry(n => n + 1)}>Try again</Button></p>
        : !data ? <p role="status">Loading series…</p>
        : !data.entries.length ? <p>No backups yet. Clearing a series automatically saves one here.</p>
        : data.entries.map(item => (
          <a key={item.workspace_id} href={link(item.workspace_id)}
            aria-current={item.workspace_id === current ? "page" : undefined}>
            <div><strong>{item.label}</strong>
              <small>Game {item.game_no} · {item.score} · {words(item.stage)}{item.patch_id && " · " + item.patch_id}</small>
              <small>{date(item.saved_at)} · {item.workspace_id.slice(-6)}</small>
            </div>
            <span>{item.status === "BACKUP" ? "Backup" : item.status === "RESTORED" ? "Restored" : "New series"}
              {item.workspace_id === current && <small>Current</small>}</span>
          </a>
        ))}
    </div>
    <div className="kr-backup-actions">
      {page > 0 && <Button variant="ghost" onClick={() => setPage(page - 1)}>Previous</Button>}
      {data?.has_more && <Button variant="ghost" onClick={() => setPage(page + 1)}>Next</Button>}
      <Button variant="secondary" onClick={close}>Close</Button>
    </div>
  </>;
}

export function SeriesBackupDialog({ mode, state, changed, busy, close, confirm }: {
  mode: SeriesAction; state: WorkspaceSnapshot | null; changed: boolean; busy: boolean;
  close: () => void; confirm: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  const restoring = mode === "restore";
  const history = mode === "history";
  return (
    <dialog className="kr-backup-dialog" ref={ref} aria-labelledby="series-dialog-title"
      onCancel={event => { event.preventDefault(); if (!busy) close(); }}>
      <div className="kr-backup-body">
        <span className="kr-overline"><Icon name="shield" size={16} /> Team workspace</span>
        <h2 id="series-dialog-title">{history ? "Series backups" : restoring ? "Restore this series?" : "Clear this series?"}</h2>
        {history ? <History current={state?.workspace_id} close={close} /> : state && <>
          <Position state={state} />
          {restoring ? (
            <p>The original link will become editable again for your team. The newer series and its progress will stay separate.</p>
          ) : <>
            <p>Start Game 1 at <strong>0–0</strong> with the same teams, patch, opening sides, rules and champion pool. All previous Fearless restrictions reset.</p>
            <p>The current link will become a read-only backup. Saved lineups, notes, drafts and plans stay there. Published briefs stay published.</p>
            <small>Unsaved edits in this browser are excluded. Restore saved work from Series backups.</small>
          </>}
          {changed && <p role="alert">The series changed. Close this window and check the latest position first.</p>}
          <div className="kr-backup-actions">
            <Button variant="secondary" disabled={busy} onClick={close}>Cancel</Button>
            <Button icon="shield" disabled={busy || changed} onClick={confirm}>
              {busy ? "Saving…" : restoring ? "Restore & open" : "Back up & clear"}
            </Button>
          </div>
        </>}
      </div>
    </dialog>
  );
}

export function SavedSeries({ state, manage, disabled }: {
  state: WorkspaceSnapshot; manage?: (action: SeriesAction) => void; disabled: boolean;
}) {
  const backup = state.series.backup!;
  return (
    <section className="kr-backup-saved kr-backup-body">
      <span className="kr-overline"><Icon name="shield" size={16} /> Read-only backup</span>
      <h2>Saved {date(backup.saved_at)}</h2>
      <Position state={state} />
      <p>{manage ? "Restore this series to resume work at the saved position." : "A coach can restore this series."}</p>
      <div className="kr-backup-actions">
        <a className="button button-secondary" href={link(backup.successor_id)}>Open newer series</a>
        {manage && <Button disabled={disabled} icon="rewind" onClick={() => manage("restore")}>Restore series</Button>}
      </div>
    </section>
  );
}
