// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { useLayoutEffect } from "react";
import { Icon } from "./Icons";
import { mapCount } from "./sampleSize";
import { RoleMark } from "./RoleMark";
import type { WorkspaceSnapshot } from "./types";
import { Badge, Button, time, useModalDialog, words } from "./WorkspaceUi";
import type { PeekTab, View } from "./WorkspaceShellContext";

const TABS: PeekTab[] = ["pool", "evidence", "scouting"];
const TAB_LABELS: Record<PeekTab, { label: string; title: string; targetView: View }> = {
  pool: { label: "Pool", title: "Pool & Notes", targetView: "draft" },
  evidence: { label: "Evidence", title: "Evidence & Provenance", targetView: "research" },
  scouting: { label: "Roster", title: "Scouting & Roster", targetView: "scouting" },
};

export function PeekDrawer({
  state,
  activeTab,
  onSelectTab,
  onClose,
  onOpenFullView,
}: {
  state: WorkspaceSnapshot;
  activeTab: PeekTab | null;
  onSelectTab: (tab: PeekTab) => void;
  onClose: () => void;
  onOpenFullView: (view: View) => void;
}) {
  const open = !!activeTab;
  const dialog = useModalDialog(onClose, open);
  useLayoutEffect(() => {
    if (!open) return;
    // Continue the Evidence toggle inside the modal so Space closes it again.
    const drawer = dialog.ref.current;
    const toggle = drawer?.querySelector<HTMLButtonElement>('[aria-controls="workspace-evidence"]');
    (toggle ?? drawer?.querySelector<HTMLButtonElement>('[aria-selected="true"]'))?.focus();
  }, [open, dialog.ref]);

  const openCount = state.draft.pool.filter((c) => c.available).length;
  const totalCount = state.draft.pool.length;
  const excludedCount = totalCount - openCount;
  const championName = (id: string) =>
    state.draft.pool.find((c) => c.champion_id === id)?.name ?? id;

  const carriedNotes = state.carried_notes ?? [];
  const mapNotes = state.map_notes ?? [];
  const seriesClosed = state.stage === "COMPLETE";
  const scoutingFindings = state.attached_scouting_findings ?? [];
  const roster = state.roster;
  const currentLineup =
    roster?.lineups.find((l) => l.game_no === state.series.game_no) ??
    roster?.lineups.at(-1);
  const currentTabMeta = activeTab ? TAB_LABELS[activeTab] : TAB_LABELS.evidence;

  const drawer = (
    <aside className="kr-peek-drawer kr-surface-z3" aria-label="Contextual peek drawer">
      <header className="kr-peek-head">
        <div>
          <p className="section-kicker">Series details</p>
          <strong className="kr-peek-title">{currentTabMeta.title}</strong>
        </div>
        <div className="kr-peek-head-actions">
          <button
            type="button"
            className="kr-bar-pill"
            onClick={() => {
              onOpenFullView(currentTabMeta.targetView);
              onClose();
            }}
          >
            Open full view ↗
          </button>
          {activeTab === "evidence" ? (
            <button type="button" className="kr-bar-pill kr-peek-close" onClick={onClose}
              aria-label="Evidence" aria-expanded="true" aria-controls="workspace-evidence"
              title="Close Evidence" aria-description="Close the evidence drawer">
              <Icon name="close" size={18} />
            </button>
          ) : <Button variant="ghost" onClick={onClose}>Close</Button>}
        </div>
      </header>

      <div className="kr-peek-tabs" role="tablist" aria-label="Peek drawer sections">
        {TABS.map((tab, index) => (
          <button
            key={tab}
            type="button"
            role="tab"
            aria-label={TAB_LABELS[tab].title}
            aria-selected={activeTab === tab}
            tabIndex={activeTab === tab ? 0 : -1}
            onKeyDown={event => {
              if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
              event.preventDefault();
              const step = event.key === "ArrowLeft" ? -1 : 1;
              const next = (index + step + TABS.length) % TABS.length;
              onSelectTab(TABS[next]);
              event.currentTarget.parentElement?.querySelectorAll("button")[next].focus();
            }}
            className={`kr-peek-tab ${activeTab === tab ? "is-active" : ""}`}
            onClick={() => onSelectTab(tab)}
          >
            {TAB_LABELS[tab].label}
          </button>
        ))}
      </div>

      <div className="kr-peek-body" tabIndex={0} role="region" aria-label={currentTabMeta.title}>
        <section
          className="kr-peek-section"
          hidden={activeTab !== "pool"}
          aria-label="Pool and notes summary"
        >
          <div className="kr-peek-stat-row">
            <div>
              <span>Open pool</span>
              <strong>
                {openCount} / {totalCount}
              </strong>
            </div>
            <div>
              <span>Excluded</span>
              <strong>{excludedCount}</strong>
            </div>
            <div>
              <span>Map</span>
              <strong>{state.series.game_no}</strong>
            </div>
          </div>

          <p>Earlier games · {state.draft.pool.filter(c => c.reasons.some(r => r.startsWith("FEARLESS_") &&
            !c.reasons.includes("ALREADY_PICKED"))).length} spent. This map · {Object.values(state.draft.picks).flat().length} picks,
            {" "}{state.draft.bans.length} temporary bans. Picks leave both pools. Bans expire.</p>
          <h3>Fearless exclusions by map</h3>
          {state.series.completed_maps.length === 0 ? (
            <p className="body-muted">No completed maps yet.</p>
          ) : (
            <div className="kr-peek-list">
              {state.series.completed_maps.map((completed) => {
                const picks = Object.values(completed.picks).flat();
                return (
                  <article key={completed.map_id} className="kr-peek-card">
                    <div className="kr-peek-card-head">
                      <strong>Map {completed.game_no}</strong>
                      <Badge tone="muted">{picks.length} locked out</Badge>
                    </div>
                    <p className="kr-mono-wrap">{picks.map(championName).join(", ")}</p>
                  </article>
                );
              })}
            </div>
          )}

          <h3>Carried notes from earlier maps ({carriedNotes.length})</h3>
          {carriedNotes.length === 0 ? (
            <p className="body-muted">No carried notes from prior maps.</p>
          ) : (
            <ul className="kr-notes-list">
              {carriedNotes.map((note) => (
                <li key={note.note_id} className="kr-peek-card">
                  <div className="kr-peek-card-head">
                    <Badge tone="accent">Map {note.map_no}</Badge>
                    <span className="kr-mono-meta">
                      {note.game_ms != null ? time(note.game_ms) : note.source}
                    </span>
                  </div>
                  <p>{note.text}</p>
                </li>
              ))}
            </ul>
          )}

          <h3>Current map notes ({mapNotes.length})</h3>
          {mapNotes.length === 0 ? (
            <p className="body-muted">No notes logged for Map {state.series.game_no} yet.</p>
          ) : (
            <ul className="kr-notes-list">
              {mapNotes.map((note) => (
                <li key={note.note_id} className="kr-peek-card">
                  <div className="kr-peek-card-head">
                    <Badge tone={!seriesClosed && note.carry_to_next ? "positive" : "muted"}>
                      {!seriesClosed && note.carry_to_next ? "Carries next" : note.source}
                    </Badge>
                    {note.game_ms != null && (
                      <span className="kr-mono-meta">{time(note.game_ms)}</span>
                    )}
                  </div>
                  <p>{note.text}</p>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section
          id="workspace-evidence"
          className="kr-peek-section"
          hidden={activeTab !== "evidence"}
          aria-label="Reproducible context and provenance"
        >
          <div className="kr-peek-card-head">
            <h2>Reproducible context</h2>
            <Badge tone="muted">
              {state.context.perspective.kind === "TEAM"
                ? "Team perspective"
                : "Observer perspective"}
            </Badge>
          </div>
          <dl className="kr-provenance-dl">
            <div>
              <dt>Workspace ID</dt>
              <dd>{state.workspace_id}</dd>
            </div>
            <div>
              <dt>State version</dt>
              <dd>{state.context.state_version}</dd>
            </div>
            <div>
              <dt>Series ID / Context</dt>
              <dd>{state.series.series_id} · Map {state.series.game_no}</dd>
            </div>
            <div>
              <dt>Immutable context ID</dt>
              <dd>{state.context_ref.immutable_context_id}</dd>
            </div>
            <div>
              <dt>Context hash</dt>
              <dd data-testid="evidence-context-hash">{state.context_ref.context_hash}</dd>
            </div>
            <div>
              <dt>Snapshot hash</dt>
              <dd>{state.context.snapshot_hash}</dd>
            </div>
            <div>
              <dt>Availability basis</dt>
              <dd>{words(state.context.availability_basis)}</dd>
            </div>
            <div>
              <dt>Visibility scope</dt>
              <dd>{state.context.visibility_scope}</dd>
            </div>
            <div>
              <dt>Pool basis</dt>
              <dd>{state.assessment?.pool_basis ?? "PATCH_POOL_MINUS_FEARLESS"}</dd>
            </div>
            <div>
              <dt>Available as of</dt>
              <dd>{state.context.as_of}</dd>
            </div>
            <div>
              <dt>History cutoff</dt>
              <dd>{state.context.history_cutoff}</dd>
            </div>
            <div>
              <dt>Ruleset</dt>
              <dd>{state.ruleset.label} ({state.ruleset.provenance})</dd>
            </div>
            <div>
              <dt>Patch</dt>
              <dd>{state.context.patch_id ?? "Not established"}</dd>
            </div>
            <div>
              <dt>Branch / Generation</dt>
              <dd>{state.context.branch_id} · {state.context.generation_id}</dd>
            </div>
            <div>
              <dt>Model gate</dt>
              <dd>
                MODEL_NOT_ADMITTED · {state.model_result.status} · {state.model_result.message}
              </dd>
            </div>
            <div>
              <dt>Active brief</dt>
              <dd>
                {state.active_brief
                  ? `${state.active_brief.brief_id} (v${state.active_brief.brief_version} · ${state.active_brief.status} · by ${state.active_brief.issued_by})`
                  : "No active brief issued"}
              </dd>
            </div>
          </dl>
          <p className="microcopy">{state.notice}</p>
        </section>

        <section
          className="kr-peek-section"
          hidden={activeTab !== "scouting"}
          aria-label="Scouting and roster summary"
        >
          <h3>Attached scouting assumptions ({scoutingFindings.length})</h3>
          {scoutingFindings.length === 0 ? (
            <p className="body-muted">No dated scouting findings attached to this series plan yet.</p>
          ) : (
            <ul className="kr-notes-list">
              {scoutingFindings.map((item) => (
                <li key={item.finding_id} className="kr-peek-card">
                  <div className="kr-peek-card-head">
                    <strong>{item.target_assumption}</strong>
                    <Badge tone={item.decision_effect === "CONFIRMS" ? "positive" : "warning"}>
                      {item.decision_effect}
                    </Badge>
                  </div>
                  <p className="body-muted">
                    {item.team_name} · {mapCount(item.denominator)} · {item.summary}
                  </p>
                </li>
              ))}
            </ul>
          )}

          <h3>Active starting five (Map {state.series.game_no})</h3>
          {!roster || !currentLineup ? (
            <p className="body-muted">No confirmed five-player roster registered for this series.</p>
          ) : (
            <ul className="kr-notes-list">
              {currentLineup.starter_ids.map((playerId) => {
                const player = roster.players.find((p) => p.player_id === playerId);
                if (!player) return null;
                const opts = roster.options_by_player[playerId] ?? [];
                return (
                  <li key={playerId} className="kr-peek-card kr-roster-peek-row">
                    <RoleMark lane={player.role} />
                    <div>
                      <strong>
                        {player.display_name ? `${player.display_name} (${player.player_id})` : player.player_id}
                      </strong>
                      <p className="kr-mono-meta">{opts.length} open picks in pool</p>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </section>
      </div>
    </aside>
  );

  return (
    <dialog {...dialog} className="kr-peek-dialog" aria-label="Series details"
      onKeyDown={event => {
        // Keep Tab in the window as well as out of the inert board.
        if (event.key !== "Tab") return;
        const first = event.currentTarget.querySelector("button");
        const last = event.currentTarget.querySelector<HTMLElement>(".kr-peek-body");
        if (event.target === (event.shiftKey ? first : last)) {
          event.preventDefault();
          (event.shiftKey ? last : first)?.focus();
        }
      }}>
      {drawer}
    </dialog>
  );
}
