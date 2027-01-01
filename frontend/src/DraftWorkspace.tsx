import { useConfirmation } from "./ConfirmDialog";
import { SeriesDecision } from "./CoachEvidence";
import { gameCount, stageCount } from "./sampleSize";
import { lanes, RoleMark, roleOrder } from "./RoleMark";
import { byPresence, byWinRate, useLaneMeta } from "./RoleChampionPicker";
import { useEffect, useRef, useState } from "react";
import type { KeyboardEvent } from "react";
import type { CatalogView, ChampionView, KbChampion, PracticePreview } from "../../contracts/generated/http";
import type { WorkspaceSnapshot } from "./types";
import { useCatalogPortraits, ChampionCard, ChampionChip, ChampionPortrait, DraftSlot } from "./Champion";
import { ChampionKitCard } from "./ChampionKitCard";
import { DraftRangePanel } from "./DraftRangePanel";
import { PatchReference } from "./PatchReference";
import { Icon } from "./Icons";
import { api, ApiError } from "./api";
import { useCopilotDirective, useWorkspaceShell } from "./WorkspaceShellContext";
import { LineupAction, NextReserves, PoolBreakdown, starters } from "./NextReserves";
import { RoleReserves } from "./CoachEvidence";
import "./draft.css";

const PAGE_SIZE = 16;
type Availability = "All" | "Available" | "Unavailable";
type PoolFilter = "All roles" | "Starters" | typeof roleOrder[number];

interface DraftWorkspaceProps {
  state: WorkspaceSnapshot;
  disabled: boolean;
  busy: string | null;
  stale: boolean;
  canValidate?: boolean;
  canCommitDraft?: boolean;
  canLockDraft?: boolean;
  nameFor: (id: string) => string;
  championFor: (id: string) => string;
  onPick: (id: string) => void;
  onStale: (error: ApiError) => void;
  onFill: () => void;
  onScout: () => void;
  onUndo: () => void;
  onResetDraft: () => void;
  onPlaybook: () => void;
  onApplySimulation: (hash: string) => void;
  onLock: () => void;
  onContinue: () => void;
  onAssess: () => void;
}

function exclusion(reason: string, synthetic = true) {
  if (reason === "CURRENT_MAP_BAN") return "Banned on this map";
  if (reason === "ALREADY_PICKED") return "Already picked on this map";
  const previous = /^FEARLESS_MAP_(\d+)_PICK$/.exec(reason);
  if (previous)
    return synthetic
      ? `Picked on map ${previous[1]}. The fixture rules block this champion for both teams.`
      : `Picked on map ${previous[1]}. Manual global Fearless rules block this champion for both teams.`;
  return reason.replaceAll("_", " ");
}

function TeamRail({
  state,
  team,
  championFor,
  imageFor,
}: Pick<DraftWorkspaceProps, "state" | "championFor"> & {
  team: WorkspaceSnapshot["series"]["teams"][number];
  imageFor: (id: string) => string | undefined;
}) {
  const { draft } = state;
  const assignment = draft.selection;
  const color = assignment?.blue_team_id === team.team_id ? "Blue"
    : assignment?.red_team_id === team.team_id ? "Red" : null;
  const priority = assignment?.first_pick_team_id === team.team_id ? "First pick"
    : assignment?.second_pick_team_id === team.team_id ? "Second pick" : "Draft priority unknown";
  const actions = draft.actions
    .map((action, i) => ({ ...action, turn: i + 1 }))
    .filter((action) => action.acting_team_id === team.team_id);
  const picks = actions.filter((action) => action.kind === "PICK");
  const bans = actions.filter((action) => action.kind === "BAN");
  const current = draft.next_action?.acting_team_id === team.team_id ? draft.next_action.kind : null;
  return (
    <section
      className="dw-rail"
      data-color={color ?? undefined}
      aria-label={`${color ?? team.name} rail`}
    >
      <div className="dw-rail-head">
        <h3>{team.name}</h3>
        <span className="dw-rail-label">{color ? `${color} side` : "Map side unknown"} · {priority}</span>
        {current && (
          <span className="dw-turn-label">Current turn</span>
        )}
      </div>
      <div className="dw-picks">
        {Array.from({ length: 5 }, (_, slot) => {
          const pick = picks[slot];
          return (
            <DraftSlot
              key={slot}
              current={current === "PICK" && slot === picks.length}
              name={pick && championFor(pick.champion_id)}
              imagePath={pick ? imageFor(pick.champion_id) : undefined}
              fallbackLabel={state.synthetic ? "Fictional champion" : "Portrait unavailable"}
              label={`Pick ${slot + 1}${pick ? ` · turn ${pick.turn}` : ""}`}
            />
          );
        })}
      </div>
      <div className="dw-bans">
        <strong>Bans</strong>
        {bans.length === 0 && current !== "BAN" ? (
          <small>None confirmed</small>
        ) : (
          bans.map((ban, i) => (
            <DraftSlot
              key={ban.action_id}
              compact
              label={`Ban ${i + 1} · turn ${ban.turn}`}
              name={championFor(ban.champion_id)}
              imagePath={imageFor(ban.champion_id)}
              fallbackLabel={state.synthetic ? "Fictional champion" : "Portrait unavailable"}
            />
          ))
        )}
        {current === "BAN" && <DraftSlot current compact label={`Ban ${bans.length + 1}`} />}
      </div>
    </section>
  );
}

function Pager({
  page,
  total,
  setPage,
}: {
  page: number;
  total: number;
  setPage: (page: number) => void;
}) {
  if (!total) return null;
  const pages = Math.ceil(total / PAGE_SIZE);
  return (
    <div className="dw-pager">
      <span aria-live="polite">
        {page * PAGE_SIZE + 1}–{Math.min((page + 1) * PAGE_SIZE, total)} of{" "}
        {total}
      </span>
      <button
        type="button"
        className="dw-control"
        onClick={() => setPage(page - 1)}
        disabled={!page}
        aria-label="Previous page"
      >
        Previous
      </button>
      <span className="dw-page-no">
        {page + 1} / {pages}
      </span>
      <button
        type="button"
        className="dw-control"
        onClick={() => setPage(page + 1)}
        disabled={page + 1 >= pages}
        aria-label="Next page"
      >
        Next
      </button>
    </div>
  );
}

function onGridKey(event: KeyboardEvent<HTMLDivElement>) {
  if (event.altKey || event.metaKey || event.ctrlKey) return;
  const grid = event.currentTarget;
  const buttons = Array.from(
    grid.querySelectorAll<HTMLButtonElement>("button"),
  );
  const index = buttons.indexOf(event.target as HTMLButtonElement);
  if (index < 0) return;
  const columns = getComputedStyle(grid).gridTemplateColumns.split(" ").length;
  const moves: Record<string, number> = {
    ArrowLeft: index - 1,
    ArrowRight: index + 1,
    ArrowUp: index - columns,
    ArrowDown: index + columns,
    Home: 0,
    End: buttons.length - 1,
  };
  if (!(event.key in moves)) return;
  event.preventDefault();
  buttons[Math.max(0, Math.min(moves[event.key], buttons.length - 1))]?.focus();
}

const phases = [
  { label: "Bans 1", first: 1, last: 6 },
  { label: "Picks 1", first: 7, last: 12 },
  { label: "Bans 2", first: 13, last: 16 },
  { label: "Picks 2", first: 17, last: 20 },
];

function DraftPhases({ completed, hasTurn }: { completed: number; hasTurn: boolean }) {
  return <ol className="dw-phases" aria-label="Draft phases">
    {phases.map(({ label, first, last }) => {
      const active = hasTurn && completed >= first - 1 && completed < last;
      const range = `Turns ${first}–${last}`;
      return <li key={label} title={range} aria-current={active ? "step" : undefined}
        className={active ? "is-active" : completed >= last ? "is-done" : undefined}>
        {label}<span className="sr-only"> · {range}</span>
      </li>;
    })}
  </ol>;
}

function roleCaption(row?: KbChampion) {
  if (!row) return { meta: "No data", detail: "No observations in this sample. Win rate and presence unknown." };
  const winRate = row.shrunk_win_rate == null ? "—" : (row.shrunk_win_rate * 100).toFixed(1) + "%";
  const presence = row.presence_rate == null ? "—" :
    row.presence_rate > 0 && row.presence_rate < 0.01 ? "<1%" : Math.round(row.presence_rate * 100) + "%";
  return {
    meta: winRate + " · " + presence,
    detail: `Smoothed win rate ${winRate} · Presence ${presence} · ${gameCount(row.games)}${row.sparse_support ? " · Low sample" : ""}`,
  };
}

function PreparationCatalog({ pool, synthetic, onInspect }: {
  pool: Map<string, ChampionView>;
  synthetic: boolean;
  onInspect: (champion: ChampionView) => void;
}) {
  const [catalog, setCatalog] = useState<CatalogView | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let current = true;
    const timer = window.setTimeout(() => controller.abort(), 10000);
    setLoading(true);
    setFailed(false);
    async function read() {
      try {
        const response = await fetch("/v1/catalog/champions", {
          credentials: "same-origin",
          signal: controller.signal,
          cache: "no-store",
          redirect: "error",
        });
        if (!response.ok) throw new Error("Unavailable catalog");
        const data: CatalogView = await response.json();
        if (data.scope !== "current" || !Array.isArray(data.champions))
          throw new Error("Unexpected catalog");
        if (current) {
          setCatalog(data);
          setPage(0);
        }
      } catch {
        if (current) setFailed(true);
      } finally {
        window.clearTimeout(timer);
        if (current) setLoading(false);
      }
    }
    void read();
    return () => {
      current = false;
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [attempt]);

  const needle = query.trim().toLowerCase();
  const matches =
    catalog?.champions.filter((champion) =>
      `${champion.id} ${champion.key} ${champion.name}`
        .toLowerCase()
        .includes(needle),
    ) ?? [];
  const hasCatalog = catalog?.status === "ready" || catalog?.status === "stale";
  return (
    <section className="dw-panel dw-catalog" aria-label="Preparation catalog">
      <div className="dw-panel-heading">
        <div>
          <h2>Preparation catalog</h2>
          <p>
            {synthetic ? "Official Riot portraits · read-only reference. Draft choices come from the fictional pool."
              : "Official Riot champion index · click any champion to inspect it in the draft pool."}
          </p>
        </div>
        <button
          className="dw-control"
          type="button"
          disabled={loading}
          onClick={() => setAttempt((value) => value + 1)}
        >
          <Icon name="refresh" size={14} />
          {failed ? "Retry catalog" : "Reload local catalog"}
        </button>
      </div>
      {loading && <p role="status">Reading local catalog…</p>}
      <PatchReference />
      {failed && (
        <p className="dw-message" role="alert">
          The local catalog could not be read.
          {hasCatalog && " Showing the last loaded copy."}
        </p>
      )}
      {catalog && (
        <p className="dw-catalog-status">
          <strong>
            {catalog.status === "stale"
              ? "Stale cache"
              : hasCatalog
                ? "Cached"
                : "Catalog unavailable"}
          </strong>
          {catalog.version && <span>Build {catalog.version}</span>}
          <span>{catalog.locale}</span>
          <span>
            Last checked{" "}
            {catalog.checked_at
              ? new Date(catalog.checked_at).toLocaleString()
              : "unknown"}
          </span>
        </p>
      )}
      {catalog && (
        <details className="dw-details">
          <summary>Asset cache details</summary>
          <p>
            Run <code>uv run python scripts/refresh_riot_catalog.py</code> in
            the project, then reload the local catalog.
          </p>
        </details>
      )}
      {hasCatalog && (
        <>
          <input
            className="dw-search"
            type="search"
            aria-label="Search preparation catalog"
            placeholder="Search name or Riot ID"
            value={query}
            onChange={(event) => {
              setQuery(event.target.value);
              setPage(0);
            }}
          />
          <div
            className="dw-grid dw-catalog-grid"
            role="list"
            aria-label="Catalog champions"
          >
            {matches
              .slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE)
              .map((champion) => {
                const match = !synthetic && pool.get(champion.id);
                return <div role="listitem" key={`${attempt}:${champion.id}`}>
                  <ChampionCard
                    name={champion.name}
                    imagePath={champion.image_url}
                    fallbackLabel="Portrait unavailable"
                    showDetail
                    detail={match ? (match.available ? "Available" : "Unavailable") : synthetic ? "Reference only" : "Outside this draft pool"}
                    restricted={match ? !match.available : undefined}
                    onPreview={match ? () => onInspect(match) : undefined}
                  />
                </div>;
              })}
          </div>
          {!matches.length && (
            <p className="dw-empty">No catalog champions match this search.</p>
          )}
          <Pager page={page} total={matches.length} setPage={setPage} />
        </>
      )}
    </section>
  );
}

export function DraftWorkspace({
  state,
  disabled,
  busy,
  stale,
  canValidate = true,
  canCommitDraft = true,
  canLockDraft = true,
  nameFor,
  championFor,
  onPick,
  onFill,
  onUndo,
  onResetDraft,
  onPlaybook,
  onApplySimulation,
  onScout,
  onLock,
  onContinue,
  onAssess,
  onStale,
}: DraftWorkspaceProps) {
  const confirm = useConfirmation();
  const [mode, setMode] = useState<"pool" | "catalog" | "roles">("pool");
  const catalogImages = useCatalogPortraits(!state.synthetic);
  // The picker suggests twelve names. Here every observed role in the pool must be searchable.
  const reference = useLaneMeta("ALL_TIER1", state.synthetic ? 0 : 250, !state.synthetic);
  const [includeRare, setIncludeRare] = useState(false);
  const [byRate, setByRate] = useState(false);
  const [poolFilter, setPoolFilter] = useState<PoolFilter>("All roles");
  const [query, setQuery] = useState("");
  const [availability, setAvailability] = useState<Availability>("All");
  const [pageIndex, setPageIndex] = useState(0);
  const [preview, setPreview] = useState<{
    id: string;
    contextId: string;
  } | null>(null);
  const [validation, setValidation] = useState<{
    candidate: NonNullable<typeof preview>;
    snapshot: WorkspaceSnapshot;
    error: string | null;
  } | null>(null);
  const grid = useRef<HTMLDivElement>(null);
  const inspector = useRef<HTMLHeadingElement>(null);
  const search = useRef<HTMLInputElement>(null);
  const turnJump = useRef<HTMLButtonElement>(null);

  function jumpToPool() {
    setMode("pool");
    requestAnimationFrame(() => {
      search.current?.focus({ preventScroll: true });
      search.current?.scrollIntoView({ block: "center" });
    });
  }
  const { density } = useWorkspaceShell();
  const { draft } = state;
  useEffect(() => {
    setQuery("");
    setPageIndex(0);
    setPreview(null);
  }, [draft.draft_version]);
  useCopilotDirective("draft", directive => {
    setMode("pool");
    setPreview(null);
    setIncludeRare(false);
    setPoolFilter(directive.role ?? "All roles");
    setByRate(directive.sortBy === "WIN_RATE");
    setQuery(directive.championSearch ?? "");
    setAvailability("All");
    setPageIndex(0);
  });
  const [simulation, setSimulation] = useState<{version: number; draft: PracticePreview} | null>(null);
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [previewError, setPreviewError] = useState("");
  const simulationDialog = useRef<HTMLDialogElement>(null);
  async function simulate() {
    setLoadingPreview(true);
    setPreviewError("");
    try {
      const result = await api.simulateDraft(state);
      setSimulation({version: state.context.state_version, draft: result});
      simulationDialog.current?.showModal();
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) onStale(error);
      setPreviewError("Could not simulate the remaining turns. Refresh this draft and try again.");
    } finally {
      setLoadingPreview(false);
    }
  }
  const next = draft.next_action;
  const unresolved = draft.selection?.missing_reason === "DRAFT_PRIORITY_UNRESOLVED";
  const needsBranch = Boolean(state.assessment && !state.assessment.manual_draft && !state.assessment.selected_branch_id && state.stage === "DRAFT");
  const needle = query.trim().toLowerCase();
  const byId = new Map(draft.pool.map(c => [c.champion_id, c]));
  const pools = new Map<PoolFilter, ChampionView[]>([["All roles", draft.pool]]);
  for (const role of roleOrder) {
    const ranked = reference?.lanes[role]?.flatMap(c => byId.get(c.champion_id) ?? []);
    if (ranked?.length) pools.set(role, ranked);
  }
  const hasLanes = pools.size > 1;
  const five = starters(state);
  if (five.length === 5) {
    const ids = new Set(five.flatMap(player => player.champion_ids));
    const declared = draft.pool.filter(c => ids.has(c.champion_id));
    if (declared.length) pools.set("Starters", declared);
  }
  const activeFilter = pools.has(poolFilter) ? poolFilter : "All roles";
  const overall = reference?.overall?.champions.some(c => c.games > 0 && byId.has(c.champion_id))
    ? reference.overall : undefined;
  const lane = activeFilter === "All roles" ? overall?.champions :
    activeFilter === "Starters" ? undefined : reference?.lanes[activeFilter];
  const rows = new Map(lane?.map(row => [row.champion_id, row]));
  const totalGames = lane?.reduce((sum, row) => sum + row.games, 0) ?? 0;
  const showMeta = !!lane && !state.synthetic && !reference?.synthetic;
  // A lane is historical evidence, never a restriction on who can be searched or inspected.
  const inspectAll = !!needle || availability === "Unavailable";
  const pool = inspectAll && lane ? draft.pool : pools.get(activeFilter) ?? draft.pool;
  const filtered = pool.filter(champion =>
    (availability === "All" || champion.available === (availability === "Available")) &&
    `${champion.name} ${champion.champion_id}`.toLowerCase().includes(needle));
  const rare = new Set<string>();
  if (showMeta && !inspectAll) {
    for (const { champion_id } of filtered) {
      const games = rows.get(champion_id)?.games;
      if (!games || (totalGames >= 30 && games < 3 && games / totalGames < 0.005)) rare.add(champion_id);
    }
  }
  const matches = includeRare ? filtered : filtered.filter(c => !rare.has(c.champion_id));
  if (lane) {
    const compare = byRate ? byWinRate : byPresence;
    matches.sort((a, b) => {
      const left = rows.get(a.champion_id);
      const right = rows.get(b.champion_id);
      const rank = left && right ? compare(left, right) : Number(!!right) - Number(!!left);
      return rank || a.champion_id.localeCompare(b.champion_id, "en");
    });
  }
  const paged = activeFilter === "All roles" && !overall;
  const page = Math.min(
    pageIndex,
    Math.max(0, Math.ceil(matches.length / PAGE_SIZE) - 1),
  );
  const selection =
    preview?.contextId === state.context_ref.immutable_context_id
      ? draft.pool.find((champion) => champion.champion_id === preview.id)
      : undefined;
  const turn = next
    ? `${nameFor(next.acting_team_id)} to ${next.kind.toLowerCase()}`
    : draft.locked
      ? "Draft locked"
      : draft.complete
        ? "Ready to lock"
        : unresolved ? "Draft priority unknown" : "Waiting for a turn";
  const imageFor = (id: string) => (state.synthetic ? undefined : catalogImages[id]);

  const reason =
    selection && !selection.available
      ? selection.reasons.map((item) => exclusion(item, state.synthetic)).join(" · ") ||
        "Restricted by the current ruleset."
      : null;

  useEffect(() => {
    if (!preview || !selection?.available || !next || disabled || needsBranch || !canValidate) return;
    const controller = new AbortController();
    const current = { candidate: preview, snapshot: state };
    api
      .validateDraft(state, selection.champion_id, controller.signal)
      .then(() => {
        if (!controller.signal.aborted)
          setValidation({ ...current, error: null });
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        if (error instanceof ApiError && error.status === 409) onStale(error);
        setValidation({
          ...current,
          error:
            error instanceof Error
              ? error.message
              : "Validation failed. Retry this candidate.",
        });
      });
    return () => controller.abort();
  }, [state, preview, selection, next, disabled, needsBranch, canValidate, onStale]);

  const checked =
    validation?.candidate === preview && validation?.snapshot === state
      ? validation
      : null;
  const validated = checked !== null && checked.error === null;

  function previewMessage() {
    if (stale)
      return "Workspace changed or connection interrupted. Refresh before confirming.";
    if (busy) return `${busy}…`;
    if (reason) return reason;
    if (needsBranch) return "A plan assessment is ready. Choose its draft in Plan.";
    if (draft.locked) return "The confirmed composition is locked.";
    if (draft.complete)
      return canLockDraft
        ? "All 20 actions are confirmed. Lock the draft to create a proposed plan."
        : "All 20 actions are confirmed. Coach authority required to lock the draft.";
    if (unresolved) return "This scenario has no confirmed first pick. Draft actions are paused.";
    if (!next) return "The server has not provided the next action.";
    if (!selection)
      return "Choose a card to inspect availability before confirming.";
    if (!canValidate)
      return "Read-only viewer role. Coach authority required to commit draft actions.";
    if (checked?.error) return checked.error;
    if (!validated) return "Checking candidate with the server…";
    if (!canCommitDraft)
      return `Server verified this ${next.kind.toLowerCase()} for ${nameFor(next.acting_team_id)}. Coach authority required to commit.`;
    return `Server verified this ${next.kind.toLowerCase()} for ${nameFor(next.acting_team_id)}.`;
  }

  function choose(champion: ChampionView) {
    setPreview({
      id: champion.champion_id,
      contextId: state.context_ref.immutable_context_id,
    });
  }

  useEffect(() => {
    if (!preview) return;
    inspector.current?.focus({ preventScroll: true });
    inspector.current?.scrollIntoView({ block: "nearest" });
  }, [preview]);

  return (
    <div className="dw">
      <section className="dw-panel dw-board" data-empty={draft.actions.length === 0} aria-label="Confirmed draft">
        <div className="dw-panel-heading dw-turn">
          <div>
            <p className="dw-eyebrow">
              Map {state.series.game_no} ·{" "}
              {next
                ? `Turn ${draft.actions.length + 1} / 20`
                : unresolved ? "First Selection" : "Confirmed draft"}
            </p>
            <h2 aria-live="polite">{turn}</h2>
          </div>
          {next && <button type="button" className="dw-control dw-turn-jump" ref={turnJump}
            onClick={jumpToPool}>Jump to pool</button>}
          <DraftPhases completed={draft.actions.length} hasTurn={!!next} />
          {(state.series.fixture_id === "practice-cloud9-g2" ||
            state.series.completed_maps.some(m => m.history_basis === "STAFF_ATTESTED")) && !state.roster && <LineupAction state={state} />}
          {state.stage === "DRAFT" && !draft.actions.length && !unresolved && <button type="button" className="dw-control" onClick={onAssess}>
            {needsBranch ? "Review assessed branches" : "Assess a series plan"}
          </button>}
          {!state.synthetic && state.stage === "DRAFT" && !draft.locked && draft.actions.length > 0 && (
            <div className="dw-turn-actions">
              <button type="button" className="dw-control" disabled={disabled || !canLockDraft}
                onClick={async () => {
                  if (await confirm(`Undo ${draft.actions.at(-1)?.champion_id}? The original turn stays in the history.`, "Undo turn")) onUndo();
                }}>Undo last turn</button>
              {canCommitDraft && <button type="button" className="dw-control" disabled={disabled}
                onClick={async () => {
                  if (await confirm(`Reset all ${draft.actions.length} turns on Map ${state.series.game_no}? Earlier completed maps stay locked.`, "Reset map draft")) onResetDraft();
                }}>Reset map draft</button>}
            </div>
          )}
          {!state.synthetic && <PoolBreakdown state={state}/>}
        </div>
        {state.stage === "DRAFT" && !stale && !state.synthetic && !draft.actions.length && !unresolved &&
          <SeriesDecision state={state} onCompare={onAssess} />}
        <div className="dw-rails">
          {state.series.teams.map(team => (
            <TeamRail
              key={team.team_id}
              {...{ state, team, championFor, imageFor }}
            />
          ))}
        </div>
        {draft.selection?.selection_right_team_id && <p className="dw-board-foot">
          Selection right · {nameFor(draft.selection.selection_right_team_id)}
        </p>}
      </section>

      <div role="group" aria-label="Champion source" className="dw-modes">
        <button
          type="button"
          aria-pressed={mode === "pool"}
          onClick={() => setMode("pool")}
        >
          Draft pool
        </button>
        <button
          type="button"
          aria-pressed={mode === "catalog"}
          onClick={() => {
            setMode("catalog");
            setPreview(null);
          }}
        >
          Preparation catalog
        </button>
        <button type="button" aria-pressed={mode === "roles"} onClick={() => setMode("roles")}>Role reserves</button>
        <button type="button" onClick={onScout}>Scout opponent ↗</button>
        <button type="button" onClick={onPlaybook}>Plan multi-map in Playbook ↗</button>
        <details className="dw-revision">
          <summary>Version details</summary>
          Draft revision {draft.draft_version} · State {state.context.state_version}
        </details>
      </div>

      {draft.complete && <div style={{gridColumn:"1 / -1"}}><NextReserves state={state}/></div>}
      {mode === "roles" ? <RoleReserves key={state.workspace_id} state={state}/> : mode === "catalog" ? (
        <PreparationCatalog pool={byId} synthetic={state.synthetic} onInspect={champion => {
          setMode("pool");
          setPoolFilter("All roles");
          setAvailability("All");
          setQuery(champion.champion_id);
          setPageIndex(0);
          choose(champion);
        }} />
      ) : (
        <div className="dw-work">
          <section className="dw-panel dw-pool" aria-label="Champion pool">
            <div className="dw-tools">
              <div>
                <h2>Champion pool</h2>
                <p>
                  {state.synthetic
                    ? "Fictional champions"
                    : `Patch ${state.context.patch_id ?? "official"} champions`}{" "}
                  ·{" "}
                  {draft.pool.filter((champion) => champion.available).length}{" "}
                  available
                </p>
              </div>
              {next && <button type="button" className="dw-control dw-turn-jump" onClick={() => {
                turnJump.current?.focus({ preventScroll: true });
                turnJump.current?.scrollIntoView({ block: "center" });
              }}>Back to turn</button>}
              <input
                className="dw-search"
                ref={search}
                type="search"
                aria-label="Search draft champions"
                placeholder="Search name or ID"
                value={query}
                onChange={(e) => {
                  setQuery(e.target.value);
                  setPageIndex(0);
                  setPreview(null);
                }}
              />
              <div
                className="dw-filters"
                role="group"
                aria-label="Availability"
              >
                {(["All", "Available", "Unavailable"] as const).map(
                  (filter) => (
                    <button
                      type="button"
                      key={filter}
                      aria-pressed={filter === availability}
                      onClick={() => {
                        setAvailability(filter);
                        setIncludeRare(false);
                        setPageIndex(0);
                        setPreview(null);
                      }}
                    >
                      {filter === "Unavailable" && <Icon name="lock" size={14} />}
                      {filter}
                    </button>
                  ),
                )}
              </div>
            </div>
            <div className="dw-pool-controls">
              {pools.size > 1 && (
                <div className="dw-filters dw-roles kr-role-dock" role="group" aria-label="Pool role filter"
                  aria-description="Use arrow keys to move and Enter to filter." onKeyDown={onGridKey}>
                  {Array.from(pools.keys(), filter => (
                    <button key={filter} type="button" aria-pressed={activeFilter === filter}
                      tabIndex={activeFilter === filter ? 0 : -1}
                      onClick={() => {
                        setPoolFilter(filter);
                        setIncludeRare(false);
                        setByRate(false);
                        setPageIndex(0);
                        setPreview(null);
                      }}>
                      {filter === "All roles" || filter === "Starters" ? filter :
                        <RoleMark lane={lanes[filter].name} size={17} />}
                    </button>
                  ))}
                  {activeFilter === "Starters" && <small>Confirmed five · declared pools</small>}
                  {hasLanes && !lane && activeFilter === "All roles" && <small>
                    {reference?.synthetic ? "Synthetic" : "Tier 1"} · Role presence
                  </small>}
                </div>
              )}
              {lane && <div className="dw-filters dw-ranking" role="group" aria-label="Role ranking">
                <button type="button" aria-pressed={!byRate} onClick={() => setByRate(false)}>By presence</button>
                <button type="button" aria-pressed={byRate} onClick={() => setByRate(true)}>By win rate</button>
                {rare.size > 0 && <button type="button" aria-pressed={includeRare}
                  onClick={() => { setIncludeRare(!includeRare); setPreview(null); }}>
                  {includeRare ? "Hide" : "Show"} rare {activeFilter === "All roles" ? "/ unplayed" : "flex"} (+{rare.size})
                </button>}
              </div>}
              {lane && <small className="dw-ranking-source">
                {reference?.synthetic ? "Synthetic" : "Tier 1 history"}
                {overall && <> · {stageCount(overall.total_matches)} · {
                  overall.horizon.effective_from_patch || overall.horizon.to_patch
                    ? `Patches ${overall.horizon.effective_from_patch ?? "earliest"} – ${overall.horizon.to_patch ?? "latest in sample"}`
                    : "No patch cutoff"
                }</>}
                {activeFilter !== "All roles" && activeFilter !== "Starters" && <> · {lanes[activeFilter].name}</>}
                {showMeta && " · Smoothed WR · Presence"}
                {" · "}<span aria-live="polite">{matches.length} champions</span>
              </small>}
            </div>
            {selection && <button type="button" className="dw-control dw-jump"
              onClick={() => inspector.current?.focus()}>Jump to preview</button>}
            <div
              ref={grid}
              className="dw-grid"
              role="group"
              aria-label="Draft champions"
              onKeyDown={onGridKey}
            >
              {(paged ? matches.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE) : matches)
                .map((champion) => {
                  const row = rows.get(champion.champion_id);
                  const caption = showMeta ? roleCaption(row) : null;
                  const status = champion.available ? "Available" : "Unavailable";
                  return <ChampionCard
                    key={champion.champion_id}
                    name={champion.name}
                    imagePath={imageFor(champion.champion_id)}
                    fallbackLabel={state.synthetic ? "Fictional" : "Portrait unavailable"}
                    detail={status}
                    description={caption?.detail}
                    meta={caption?.meta}
                    restricted={!champion.available}
                    selected={champion.champion_id === selection?.champion_id}
                    onPreview={() => choose(champion)}
                  />;
                })}
            </div>
            {!matches.length && (
              <p className="dw-empty">No champions match these filters.</p>
            )}
            {paged && <Pager
              page={page}
              total={matches.length}
              setPage={(value) => {
                setPageIndex(value);
                setPreview(null);
              }}
            />}
          </section>

          <section
            className="dw-panel dw-inspector"
            aria-label="Candidate preview"
          >
            <div>
              <p className="dw-eyebrow kr-current-actor">{next ? turn : "Candidate preview"}</p>
              <h2 ref={inspector} tabIndex={-1}>
                {selection?.name ?? (next ? "Choose a champion" : turn)}
              </h2>
            </div>
            {selection && <button type="button" className="dw-control dw-jump"
              onClick={() => (grid.current?.querySelector<HTMLButtonElement>('button[aria-pressed="true"]') ?? search.current)?.focus()}>
              Back to pool
            </button>}
            {selection && (
              <div className="dw-candidate">
                <ChampionPortrait
                  name={selection.name}
                  imagePath={imageFor(selection.champion_id)}
                  fallbackLabel={state.synthetic ? "Fictional" : "Portrait unavailable"}
                />
                <div>
                  <strong>
                    {selection.available ? "Available" : "Unavailable"}
                  </strong>
                  <small>
                    {selection.champion_id} ·{" "}
                    {state.synthetic
                      ? "Fictional pool"
                      : `Patch ${state.context.patch_id ?? "manual"} pool`}
                  </small>
                </div>
              </div>
            )}
            <div
              className="dw-message"
              data-blocked={Boolean(reason || stale)}
              aria-live="polite"
            >
              {previewMessage()}
            </div>
            {checked?.error && !stale && (
              <button
                className="dw-control"
                type="button"
                disabled={disabled}
                onClick={() => {
                  if (preview) setPreview({ ...preview });
                }}
              >
                Retry validation
              </button>
            )}
            {draft.locked ? (
              <button className="dw-primary" type="button" onClick={onContinue}>
                Continue
              </button>
            ) : needsBranch ? (
              <button type="button" className="dw-primary" onClick={onAssess}>Choose a draft branch</button>
            ) : draft.complete ? (
              <button
                className="dw-primary"
                type="button"
                onClick={onLock}
                disabled={disabled || !canLockDraft}
                title={!canLockDraft ? "Coach authority required" : undefined}
              >
                Lock draft <Icon name="lock" size={16} />
              </button>
            ) : (
              <button
                className="dw-primary"
                type="button"
                disabled={
                  disabled || !canCommitDraft || !selection?.available || !next || !validated
                }
                title={!canCommitDraft ? "Coach authority required" : undefined}
                onClick={() => {
                  if (canCommitDraft && validated && selection?.available && next) {
                    setValidation(null);
                    onPick(selection.champion_id);
                  }
                }}
              >
                Confirm {next?.kind.toLowerCase() ?? "action"}{" "}
                <Icon name="check" size={16} />
              </button>
            )}
            {(!canCommitDraft || !canLockDraft) && !draft.locked && (
              <p className="role-authority-hint">Coach authority required to commit or lock draft actions.</p>
            )}
            {selection && (
              <button
                className="dw-link"
                type="button"
                onClick={() => search.current?.focus()}
              >
                Back to pool
              </button>
            )}
            {!draft.locked && !draft.complete && !needsBranch && (
              <button
                className="dw-control"
                type="button"
                onClick={state.synthetic ? onFill : simulate}
                disabled={disabled || !canCommitDraft || !next || loadingPreview || (!state.synthetic && !canLockDraft)}
                title={!canCommitDraft ? "Coach authority required" : undefined}
              >
                {state.synthetic ? "Fill legal fixture draft" : loadingPreview ? "Simulating…" : "Preview practice draft"}
              </button>
            )}
            {previewError && <p role="alert">{previewError}</p>}
            <dialog ref={simulationDialog} className="kr-simulation" aria-label="Practice draft preview">
              {simulation && <>
                <div className="kr-overline">Practice · Unsaved copy</div>
                <h2>Review both lineups</h2>
                <p>Practice only · Patch {state.context.patch_id}. Fixed picks stay in place. Counts show team picks / role observations on this patch. Examples and bans are illustrative.</p>
                {state.series.teams.map(team => <section key={team.team_id}>
                  <h3>{team.name}</h3>
                  {simulation.draft.assignments[team.team_id].map(slot => <div className="kr-sim-slot" key={slot.role}>
                    <small>{slot.basis === "UNVERIFIED" ? "OPEN" : <RoleMark lane={slot.role} />}</small>
                    <ChampionChip size="sm" name={championFor(slot.champion_id)} imagePath={imageFor(slot.champion_id)} />
                    <span>{slot.fixed && "Fixed · "}{slot.outside_pool && "Outside starter pool · "}
                      {slot.basis === "STARTER" ? "Starter pool" : slot.basis === "EXAMPLE" ? "Role example"
                        : slot.basis === "UNVERIFIED" ? "Role unverified" : "Team history"}
                      {slot.count > 0 && " · " + slot.count + "/" + slot.total}</span>
                  </div>)}
                  <p className="champ-row">Bans
                    {simulation.draft.actions.filter(a => a.acting_team_id === team.team_id && a.kind === "BAN").map(a =>
                      <ChampionChip key={a.champion_id} size="xs" strikethrough
                        name={championFor(a.champion_id)} imagePath={imageFor(a.champion_id)} />)}
                  </p>
                </section>)}
                <p>Your original stays unchanged. The copy keeps scores, lineups and staff notes. Plans, linked findings and briefs stay in the original.</p>
                {simulation.version !== state.context.state_version && <p role="alert">Draft changed. Close and preview again.</p>}
                <div className="kr-actions">
                  <button type="button" className="dw-control" onClick={() => simulationDialog.current?.close()}>Discard preview</button>
                  <button type="button" className="dw-primary" disabled={disabled || !canLockDraft || simulation.version !== state.context.state_version}
                    onClick={() => { simulationDialog.current?.close(); onApplySimulation(simulation.draft.preview_hash); }}>
                    Open practice copy · {20 - draft.actions.length} new turns
                  </button>
                </div>
              </>}
            </dialog>
            <details className="dw-details">
              <summary>Draft rules and history</summary>
              <p>
                Both teams lose access to earlier confirmed picks. Previous bans
                expire between maps.
              </p>
              <p>
                {state.synthetic ? "Rehearsal turns are recorded in order." : "A coach can undo the last turn until lock. Previous revisions remain in the audit history."}
              </p>
              <dl>
                <dt>Ruleset</dt>
                <dd>{state.ruleset.ruleset_id}</dd>
                {draft.selection && <>
                  <dt>Assignment source</dt>
                  <dd>{draft.selection.source_id}</dd>
                </>}
                <dt>Branch</dt>
                <dd>{state.context.branch_id}</dd>
                <dt>Patch</dt>
                <dd>{state.context.patch_id ?? "Unknown"}</dd>
              </dl>
            </details>
            {!state.synthetic && selection && (
              <ChampionKitCard key={selection.champion_id} championId={selection.champion_id} draft />
            )}
          </section>
        </div>
      )}

      {!stale && mode === "pool" && (density === "analyst" || state.synthetic) && (
        <DraftRangePanel
          state={state}
          busy={Boolean(busy)}
          selectedChampionId={selection?.champion_id ?? null}
          onPreviewCandidate={(championId) => {
            const match = draft.pool.find(
              (champion) => champion.champion_id === championId,
            );
            if (match) choose(match);
          }}
          onAuthError={onStale}
        />
      )}
    </div>
  );
}
