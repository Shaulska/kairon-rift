import { useEffect, useRef, useState } from "react";
import type { KeyboardEvent } from "react";
import type { CatalogView, ChampionView } from "../../contracts/generated/http";
import type { WorkspaceSnapshot } from "./types";
import { ChampionCard, ChampionPortrait, DraftSlot } from "./Champion";
import { DraftRangePanel } from "./DraftRangePanel";
import { PatchReference } from "./PatchReference";
import { Icon } from "./Icons";
import { api, ApiError } from "./api";
import "./draft.css";

const PAGE_SIZE = 16;
type Availability = "All" | "Available" | "Unavailable";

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
  return (
    <section
      className="dw-rail"
      data-color={color ?? undefined}
      aria-label={`${color ?? team.name} rail`}
    >
      <div className="dw-rail-head">
        <h3>{team.name}</h3>
        <span className="dw-rail-label">{color ? `${color} side` : "Map side unknown"} · {priority}</span>
        {draft.next_action?.acting_team_id === team.team_id && (
          <span className="dw-turn-label">Current turn</span>
        )}
      </div>
      <div className="dw-picks">
        {Array.from({ length: 5 }, (_, slot) => {
          const pick = picks[slot];
          return (
            <DraftSlot
              key={slot}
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
        {bans.length === 0 ? (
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

function PreparationCatalog() {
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
            Official Riot portraits · read-only reference. Draft choices come
            from the fictional pool.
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
          <summary>Refresh official assets</summary>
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
              .map((champion) => (
                <div role="listitem" key={`${attempt}:${champion.id}`}>
                  <ChampionCard
                    name={champion.name}
                    imagePath={champion.image_url}
                    fallbackLabel="Portrait unavailable"
                    detail={`Riot ID ${champion.key}`}
                  />
                </div>
              ))}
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
  onLock,
  onContinue,
  onAssess,
  onStale,
}: DraftWorkspaceProps) {
  const [mode, setMode] = useState<"pool" | "catalog">("pool");
  const [catalogImages, setCatalogImages] = useState<Record<string, string>>({});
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
  const inspector = useRef<HTMLHeadingElement>(null);
  const search = useRef<HTMLInputElement>(null);
  const { draft } = state;
  const next = draft.next_action;
  const unresolved = draft.selection?.missing_reason === "DRAFT_PRIORITY_UNRESOLVED";
  const needsBranch = Boolean(state.assessment && !state.assessment.manual_draft && !state.assessment.selected_branch_id && state.stage === "DRAFT");
  const needle = query.trim().toLowerCase();
  const matches = draft.pool.filter(
    (champion) =>
      (availability === "All" ||
        champion.available === (availability === "Available")) &&
      `${champion.name} ${champion.champion_id}`.toLowerCase().includes(needle),
  );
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
  useEffect(() => {
    if (state.synthetic) return;
    let cancelled = false;
    const controller = new AbortController();
    fetch("/v1/catalog/champions", {
      credentials: "same-origin",
      signal: controller.signal,
      cache: "force-cache",
      redirect: "error",
    })
      .then((res) => (res.ok ? (res.json() as Promise<CatalogView>) : null))
      .then((data) => {
        if (cancelled || !data || !Array.isArray(data.champions)) return;
        const nextMap: Record<string, string> = {};
        for (const item of data.champions) {
          if (item.image_url) nextMap[item.id] = item.image_url;
        }
        setCatalogImages(nextMap);
      })
      .catch(() => {
        // Graceful offline/missing-portrait fallback uses clean monogram cards.
      });
    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [state.synthetic]);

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
    if (needsBranch) return "A plan assessment is ready. Choose its draft in Strategy plan.";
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
    inspector.current?.focus({ preventScroll: true });
    inspector.current?.scrollIntoView({ block: "nearest" });
  }

  return (
    <div className="dw">
      <section className="dw-panel dw-board" aria-label="Confirmed draft">
        <div className="dw-panel-heading">
          <div>
            <p className="dw-eyebrow">
              Map {state.series.game_no} ·{" "}
              {next
                ? `Turn ${draft.actions.length + 1} / 20`
                : unresolved ? "First Selection" : "Confirmed draft"}
            </p>
            <h2 aria-live="polite">{turn}</h2>
          </div>
          {state.stage === "DRAFT" && !draft.actions.length && !unresolved && <button type="button" className="dw-control" onClick={onAssess}>
            {needsBranch ? "Review assessed branches" : "Assess a series plan"}
          </button>}
          <span className="dw-revision">
            Draft revision {draft.draft_version}
          </span>
        </div>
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
      </div>

      {mode === "catalog" ? (
        <PreparationCatalog />
      ) : (
        <div className="dw-work">
          <section className="dw-panel dw-pool" aria-label="Champion pool">
            <div className="dw-panel-heading">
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
            </div>
            <div className="dw-tools">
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
                        setPageIndex(0);
                        setPreview(null);
                      }}
                    >
                      {filter}
                    </button>
                  ),
                )}
              </div>
            </div>
            <div
              className="dw-grid"
              role="group"
              aria-label="Draft champions"
              onKeyDown={onGridKey}
            >
              {matches
                .slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE)
                .map((champion) => (
                  <ChampionCard
                    key={champion.champion_id}
                    name={champion.name}
                    imagePath={imageFor(champion.champion_id)}
                    fallbackLabel={state.synthetic ? "Fictional" : "Portrait unavailable"}
                    detail={champion.available ? "Available" : "Unavailable"}
                    restricted={!champion.available}
                    selected={champion.champion_id === selection?.champion_id}
                    onPreview={() => choose(champion)}
                  />
                ))}
            </div>
            {!matches.length && (
              <p className="dw-empty">No champions match these filters.</p>
            )}
            <Pager
              page={page}
              total={matches.length}
              setPage={(value) => {
                setPageIndex(value);
                setPreview(null);
              }}
            />
          </section>

          <section
            className="dw-panel dw-inspector"
            aria-label="Candidate preview"
          >
            <div>
              <p className="dw-eyebrow">Candidate preview</p>
              <h2 ref={inspector} tabIndex={-1}>
                {selection?.name ?? (next ? "Choose a champion" : turn)}
              </h2>
            </div>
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
                Continue <Icon name="arrow" size={16} />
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
                onClick={onFill}
                disabled={disabled || !canCommitDraft || !next}
                title={!canCommitDraft ? "Coach authority required" : undefined}
              >
                Fill legal fixture draft
              </button>
            )}
            <details className="dw-details">
              <summary>Draft rules and history</summary>
              <p>
                Both teams lose access to earlier confirmed picks. Previous bans
                expire between maps.
              </p>
              <p>
                Undo, redo and reset are unavailable. This server records
                confirmed draft actions in order.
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
          </section>
        </div>
      )}

      {mode === "pool" && (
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
