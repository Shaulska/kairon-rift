import { useCallback, useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { api, ApiError } from "./api";
import { Icon, OracleMark } from "./Icons";
import type { IconName } from "./Icons";
import type { WorkspaceSnapshot } from "./types";

type View = "draft" | "strategy" | "replay" | "review";
type Notice = {
  title: string;
  message: string;
  hint?: string | null;
  offline: boolean;
  stale: boolean;
};
const STORAGE_KEY = "rift-oracle.workspace.v1";
const navigation: {
  id: View;
  label: string;
  icon: IconName;
  caption: string;
}[] = [
  {
    id: "draft",
    label: "Draft workspace",
    icon: "draft",
    caption: "Build the composition",
  },
  {
    id: "strategy",
    label: "Strategy plan",
    icon: "plan",
    caption: "Set the intent",
  },
  {
    id: "replay",
    label: "Map replay",
    icon: "replay",
    caption: "Follow the conditions",
  },
  {
    id: "review",
    label: "Series review",
    icon: "review",
    caption: "Carry knowledge forward",
  },
];

function time(ms: number | null | undefined): string {
  if (ms == null) return "Not started";
  const seconds = Math.floor(ms / 1000);
  return `${Math.floor(seconds / 60)
    .toString()
    .padStart(2, "0")}:${(seconds % 60).toString().padStart(2, "0")}`;
}

function words(value: string | null | undefined): string {
  if (value == null) return "Not established";
  return value
    .toLowerCase()
    .replaceAll("_", " ")
    .replace(/^\w/, (character) => character.toUpperCase());
}

function stageView(stage: WorkspaceSnapshot["stage"]): View {
  return stage === "PLAN"
    ? "strategy"
    : stage === "REPLAY"
      ? "replay"
      : stage === "REVIEW" || stage === "COMPLETE"
        ? "review"
        : "draft";
}

function Badge({
  children,
  tone = "neutral",
  dot = false,
}: {
  children: ReactNode;
  tone?: "neutral" | "positive" | "warning" | "muted";
  dot?: boolean;
}) {
  return (
    <span className={`badge badge-${tone}`}>
      {dot && <span className="status-dot" />}
      {children}
    </span>
  );
}

function Button({
  children,
  onClick,
  disabled,
  variant = "primary",
  icon,
  className = "",
  title,
}: {
  children: ReactNode;
  onClick: () => void;
  disabled?: boolean;
  variant?: "primary" | "secondary" | "ghost";
  icon?: IconName;
  className?: string;
  title?: string;
}) {
  return (
    <button
      className={`button button-${variant} ${className}`}
      onClick={onClick}
      disabled={disabled}
      title={title}
    >
      {children}
      {icon && <Icon name={icon} size={16} />}
    </button>
  );
}

function EmptyPanel({
  icon,
  title,
  children,
}: {
  icon: IconName;
  title: string;
  children: ReactNode;
}) {
  return (
    <div className="empty-panel">
      <span className="empty-icon">
        <Icon name={icon} size={25} />
      </span>
      <h3>{title}</h3>
      <p>{children}</p>
    </div>
  );
}

export default function App() {
  const [state, setState] = useState<WorkspaceSnapshot | null>(null);
  const [view, setView] = useState<View>("draft");
  const [busy, setBusy] = useState<string | null>(null);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [lastVerified, setLastVerified] = useState<string | null>(null);
  const [contextOpen, setContextOpen] = useState(false);
  const requestSequence = useRef(0);
  const stateRef = useRef<WorkspaceSnapshot | null>(null);

  const accept = useCallback((snapshot: WorkspaceSnapshot) => {
    stateRef.current = snapshot;
    setState(snapshot);
    localStorage.setItem(STORAGE_KEY, snapshot.workspace_id);
    setLastVerified(
      new Date().toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      }),
    );
  }, []);

  const report = useCallback((error: unknown) => {
    const failure =
      error instanceof ApiError
        ? error
        : new ApiError(
            "Something interrupted this operation. Refresh to retrieve the confirmed state.",
            "UNEXPECTED_ERROR",
            0,
          );
    setNotice({
      title:
        failure.status === 409
          ? "This workspace changed"
          : failure.status === 0
            ? "Connection needs attention"
            : "Action could not be completed",
      message: failure.message,
      hint:
        failure.recoveryHint ??
        (failure.status === 409
          ? "Refresh the workspace, review the current state, then try again."
          : null),
      offline: failure.status === 0,
      stale: failure.status === 0 || failure.status === 409,
    });
  }, []);

  useEffect(() => {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (!saved) return;
    const sequence = ++requestSequence.current;
    setBusy("Restoring workspace");
    api
      .load(saved)
      .then((snapshot) => {
        if (sequence !== requestSequence.current) return;
        accept(snapshot);
        setView(stageView(snapshot.stage));
      })
      .catch((error) => {
        if (sequence === requestSequence.current) report(error);
      })
      .finally(() => {
        if (sequence === requestSequence.current) setBusy(null);
      });
    return () => {
      requestSequence.current += 1;
    };
  }, [accept, report]);

  async function create() {
    const sequence = ++requestSequence.current;
    setBusy("Creating synthetic series");
    setNotice(null);
    try {
      const snapshot = await api.create();
      if (sequence === requestSequence.current) {
        accept(snapshot);
        setView("draft");
      }
    } catch (error) {
      if (sequence === requestSequence.current) report(error);
    } finally {
      if (sequence === requestSequence.current) setBusy(null);
    }
  }

  async function refresh() {
    const id =
      stateRef.current?.workspace_id ?? localStorage.getItem(STORAGE_KEY);
    if (!id) return;
    const sequence = ++requestSequence.current;
    setBusy("Refreshing workspace");
    try {
      const snapshot = await api.load(id);
      if (sequence === requestSequence.current) {
        accept(snapshot);
        setNotice(null);
      }
    } catch (error) {
      if (sequence === requestSequence.current) report(error);
    } finally {
      if (sequence === requestSequence.current) setBusy(null);
    }
  }

  async function command(
    label: string,
    path: string,
    fields: Record<string, unknown> = {},
    nextView?: View,
  ) {
    const current = stateRef.current;
    if (!current || busy || notice?.stale) return;
    const sequence = ++requestSequence.current;
    setBusy(label);
    setNotice(null);
    try {
      const snapshot = await api.command(current, path, fields);
      if (sequence === requestSequence.current) {
        accept(snapshot);
        if (nextView) setView(nextView);
      }
    } catch (error) {
      if (sequence === requestSequence.current) report(error);
    } finally {
      if (sequence === requestSequence.current) setBusy(null);
    }
  }

  async function completeDraft() {
    let current = stateRef.current;
    if (!current || busy || notice?.stale) return;
    const sequence = ++requestSequence.current;
    setBusy("Completing legal fixture draft");
    setNotice(null);
    try {
      for (
        let action = 0;
        action < 20 && !current.draft.complete;
        action += 1
      ) {
        const next = current.draft.next_action;
        const choice = current.draft.pool.find(
          (champion) => champion.available,
        );
        if (!next || !choice)
          throw new ApiError(
            "No legal fixture action is available. Refresh and inspect the draft restrictions.",
            "NO_FEASIBLE_ACTION",
            422,
          );
        current = await api.command(
          current,
          `/v1/drafts/${encodeURIComponent(current.draft.draft_id)}/actions`,
          {
            expected_draft_version: current.draft.draft_version,
            action: { ...next, champion_id: choice.champion_id },
          },
        );
        if (sequence !== requestSequence.current) return;
        accept(current);
      }
    } catch (error) {
      if (sequence === requestSequence.current) report(error);
    } finally {
      if (sequence === requestSequence.current) setBusy(null);
    }
  }

  const disabled = Boolean(busy || notice?.stale);
  const nameFor = (id: string) =>
    state?.series.teams.find((team) => team.team_id === id)?.name ?? id;
  const championFor = (id: string) =>
    state?.draft.pool.find((champion) => champion.champion_id === id)?.name ??
    id;

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">
        Skip to workspace
      </a>
      <aside className="sidebar">
        <a
          href="#main-content"
          className="brand"
          onClick={() => setView("draft")}
          aria-label="Rift Oracle draft workspace"
        >
          <OracleMark />
          <span>
            RIFT <strong>ORACLE</strong>
            <small>COMPETITIVE INTELLIGENCE</small>
          </span>
        </a>
        <div className="sidebar-section-label">COACH WORKSPACE</div>
        <nav aria-label="Workspace sections">
          {navigation.map((item) => (
            <button
              key={item.id}
              className={`nav-item ${view === item.id ? "is-active" : ""}`}
              aria-current={view === item.id ? "page" : undefined}
              aria-label={item.label}
              onClick={() => setView(item.id)}
            >
              <Icon name={item.icon} size={19} />
              <span>{item.label}</span>
              {view === item.id && <span className="nav-indicator" />}
            </button>
          ))}
        </nav>
        <div className="sidebar-series">
          <span className="sidebar-section-label">YOUR SERIES</span>
          <div className="series-sidebar-icon">
            <Icon name="branch" />
            <span>
              {state ? "Synthetic rehearsal" : "No active series"}
              <small>
                {state
                  ? `Map ${state.series.game_no} · ${words(state.stage)}`
                  : "Create a workspace to begin"}
              </small>
            </span>
          </div>
        </div>
        <div className="sidebar-bottom">
          <div className="local-status">
            <span
              className={`status-dot ${notice?.offline ? "dot-warning" : ""}`}
            />
            Local development
          </div>
          <p>Coach decisions stay in your hands.</p>
          <div className="coach-profile">
            <span className="avatar">LC</span>
            <span>
              Local coach<small>Single-user workspace</small>
            </span>
            <Icon name="shield" size={16} />
          </div>
        </div>
      </aside>

      <div className="main-shell">
        <header className="topbar">
          <div className="breadcrumb">
            Workspace <Icon name="chevron" size={13} />
            <span>{state ? "Synthetic series" : "Getting started"}</span>
          </div>
          <div className="topbar-tools">
            <Badge tone="warning" dot>
              Synthetic fixture
            </Badge>
            <span className="topbar-divider" />
            <button
              className="icon-button"
              onClick={refresh}
              disabled={
                Boolean(busy) || (!state && !localStorage.getItem(STORAGE_KEY))
              }
              aria-label="Refresh workspace"
              title="Refresh confirmed server state"
            >
              <Icon
                name="refresh"
                className={busy === "Refreshing workspace" ? "spin" : ""}
              />
            </button>
          </div>
        </header>

        <main id="main-content" className="main-content">
          <div className="page-heading">
            <div>
              <div className="eyebrow">ONE SERIES. ONE CONNECTED PLAN.</div>
              <h1>
                {state
                  ? navigation.find((item) => item.id === view)?.label
                  : "See the whole series."}
              </h1>
              <p>
                {state
                  ? navigation.find((item) => item.id === view)?.caption
                  : "Prepare with intent. Adapt to the map. Learn before the next draft."}
              </p>
            </div>
            {state && (
              <button
                className={`context-button ${contextOpen ? "is-open" : ""}`}
                onClick={() => setContextOpen(!contextOpen)}
                aria-expanded={contextOpen}
              >
                <Icon name="info" size={16} />
                Context <Icon name="chevron" size={14} />
              </button>
            )}
          </div>

          {notice && (
            <div
              className={`notice ${notice.offline ? "notice-offline" : ""}`}
              role="alert"
            >
              <Icon name="info" size={20} />
              <div>
                <strong>{notice.title}</strong>
                <p>{notice.message}</p>
                {notice.hint && <p>{notice.hint}</p>}
                {state && notice.stale && (
                  <p>
                    Saved view from {lastVerified ?? "the previous session"}.
                    Coaching actions are paused until the current server state
                    is refreshed.
                  </p>
                )}
              </div>
              <Button
                onClick={refresh}
                variant="secondary"
                disabled={Boolean(busy)}
                icon="refresh"
              >
                Refresh
              </Button>
            </div>
          )}
          {busy && (
            <div className="operation-status" role="status" aria-live="polite">
              <span className="loading-dot" />
              {busy}…
            </div>
          )}

          {!state ? (
            <Welcome busy={Boolean(busy)} onCreate={create} />
          ) : (
            <>
              <section
                className="series-strip"
                aria-label="Current series context"
              >
                <div className="matchup">
                  <div className="team-crest crest-a">
                    {state.series.teams[0]?.name.slice(0, 1)}
                  </div>
                  <span className="team-name">
                    {state.series.teams[0]?.name}
                  </span>
                  <div className="series-score">
                    <strong>{state.series.teams[0]?.score}</strong>
                    <span>:</span>
                    <strong>{state.series.teams[1]?.score}</strong>
                  </div>
                  <span className="team-name">
                    {state.series.teams[1]?.name}
                  </span>
                  <div className="team-crest crest-b">
                    {state.series.teams[1]?.name.slice(0, 1)}
                  </div>
                </div>
                <div className="series-meta">
                  <span>
                    MAP <strong>{state.series.game_no}</strong>
                  </span>
                  <span className="meta-divider" />
                  <span>{words(state.context.mode)}</span>
                  <Badge
                    tone={state.stage === "COMPLETE" ? "positive" : "neutral"}
                  >
                    {state.stage === "COMPLETE"
                      ? "Series complete"
                      : "Custom Fearless"}
                  </Badge>
                </div>
              </section>

              {contextOpen && (
                <section className="context-panel panel">
                  <div className="panel-heading">
                    <h2>Reproducible context</h2>
                    <Badge tone="muted">
                      {state.context.perspective.kind === "TEAM"
                        ? "Team perspective"
                        : "Observer perspective"}
                    </Badge>
                  </div>
                  <dl className="context-grid">
                    <div>
                      <dt>Available as of</dt>
                      <dd>{state.context.as_of}</dd>
                    </div>
                    <div>
                      <dt>Ruleset</dt>
                      <dd>{state.ruleset.label}</dd>
                    </div>
                    <div>
                      <dt>Patch</dt>
                      <dd>
                        {state.context.patch_id ??
                          "Not established · synthetic fixture"}
                      </dd>
                    </div>
                    <div>
                      <dt>Plan</dt>
                      <dd>
                        {state.context.plan_id
                          ? `Version ${state.context.plan_version}`
                          : "No active plan"}
                      </dd>
                    </div>
                    <div>
                      <dt>Branch</dt>
                      <dd>{state.context.branch_id}</dd>
                    </div>
                    <div>
                      <dt>Execution generation</dt>
                      <dd>{state.context.generation_id}</dd>
                    </div>
                    <div>
                      <dt>Snapshot</dt>
                      <dd>{state.context.snapshot_hash}</dd>
                    </div>
                    <div>
                      <dt>Visibility</dt>
                      <dd>{state.context.visibility_scope}</dd>
                    </div>
                  </dl>
                  <p className="microcopy">{state.notice}</p>
                </section>
              )}

              <div className="workflow-track" aria-label="Workflow progress">
                {navigation.map((item, index) => {
                  const active = stageView(state.stage) === item.id;
                  return (
                    <button
                      key={item.id}
                      onClick={() => setView(item.id)}
                      className={`${view === item.id ? "is-selected" : ""} ${active ? "is-current" : ""}`}
                    >
                      <span>{String(index + 1).padStart(2, "0")}</span>
                      {item.id === "draft"
                        ? "Draft"
                        : item.id === "strategy"
                          ? "Plan"
                          : item.id === "replay"
                            ? "Adapt"
                            : "Review"}
                      {active && <span className="track-current">Current</span>}
                    </button>
                  );
                })}
              </div>

              <div className="workspace-layout">
                <div className="workspace-primary">
                  {view === "draft" && (
                    <DraftPanel
                      state={state}
                      disabled={disabled}
                      nameFor={nameFor}
                      championFor={championFor}
                      onFill={completeDraft}
                      onPick={(championId) => {
                        const next = state.draft.next_action;
                        if (next)
                          void command(
                            `Committing ${next.kind.toLowerCase()}`,
                            `/v1/drafts/${encodeURIComponent(state.draft.draft_id)}/actions`,
                            {
                              expected_draft_version: state.draft.draft_version,
                              action: { ...next, champion_id: championId },
                            },
                          );
                      }}
                      onLock={() =>
                        void command(
                          "Locking draft",
                          `/v1/drafts/${encodeURIComponent(state.draft.draft_id)}/lock`,
                          { expected_draft_version: state.draft.draft_version },
                          "strategy",
                        )
                      }
                      onContinue={() =>
                        setView(state.stage === "PLAN" ? "strategy" : "replay")
                      }
                    />
                  )}
                  {view === "strategy" && (
                    <StrategyPanel
                      state={state}
                      disabled={disabled}
                      onActivate={() => {
                        if (state.plan)
                          void command(
                            "Activating coach plan",
                            `/v1/plans/${encodeURIComponent(state.plan.plan_id)}/activate`,
                            {
                              expected_plan_version: state.plan.plan_version,
                              selected_revision: state.plan.plan_version,
                              originating_context_hash:
                                state.plan.originating_context_ref.context_hash,
                            },
                            "replay",
                          );
                      }}
                      onDraft={() => setView("draft")}
                      onReplay={() => setView("replay")}
                    />
                  )}
                  {view === "replay" && (
                    <ReplayPanel
                      state={state}
                      disabled={disabled}
                      onStep={() => {
                        if (state.replay)
                          void command(
                            "Advancing replay",
                            `/v1/replay/sessions/${encodeURIComponent(state.replay.session_id)}/commands`,
                            { command: "step" },
                          );
                      }}
                      onReset={() => {
                        if (state.replay)
                          void command(
                            "Rewinding replay",
                            `/v1/replay/sessions/${encodeURIComponent(state.replay.session_id)}/commands`,
                            { command: "reset" },
                          );
                      }}
                      onSeek={(cursor) => {
                        if (state.replay)
                          void command(
                            "Seeking replay",
                            `/v1/replay/sessions/${encodeURIComponent(state.replay.session_id)}/commands`,
                            { command: "seek", cursor_game_ms: cursor },
                          );
                      }}
                      onReview={() =>
                        void command(
                          "Confirming map result",
                          `/v1/maps/${encodeURIComponent(state.context.map_id ?? "")}/review`,
                          {},
                          "review",
                        )
                      }
                      onPlan={() => setView("strategy")}
                      onResponse={(id, response) =>
                        void command(
                          "Saving coach response",
                          `/v1/recommendations/${encodeURIComponent(id)}/responses`,
                          { response },
                        )
                      }
                    />
                  )}
                  {view === "review" && (
                    <ReviewPanel
                      state={state}
                      disabled={disabled}
                      nameFor={nameFor}
                      championFor={championFor}
                      onReplay={() => setView("replay")}
                      onNext={() =>
                        void command(
                          "Preparing next map",
                          `/v1/workspaces/${encodeURIComponent(state.workspace_id)}/next-map`,
                          {},
                          "draft",
                        )
                      }
                      onCreate={create}
                    />
                  )}
                </div>

                <aside
                  className="workspace-secondary"
                  aria-label="Connected strategy context"
                >
                  <PlanSummary
                    state={state}
                    onOpen={() => setView("strategy")}
                  />
                  <section className="panel forecast-panel">
                    <div className="section-kicker">
                      <Icon name="spark" size={15} />
                      MODEL STATUS
                    </div>
                    <h3>Win forecast unavailable</h3>
                    <div className="forecast-empty">
                      —<span>No validated estimate</span>
                    </div>
                    <p>{state.model_result.message}</p>
                    <div className="subtle-divider" />
                    <div className="small-info">
                      <Icon name="info" size={15} />
                      <span>
                        Draft legality and coach-approved plans remain
                        available.
                      </span>
                    </div>
                  </section>
                  <section className="scope-note">
                    <Icon name="shield" size={17} />
                    <p>
                      This rehearsal uses fictional teams, champions and events.
                      Advice is grounded in the active plan; no measured
                      win-rate benefit is claimed.
                    </p>
                  </section>
                </aside>
              </div>
              <footer className="workspace-footer">
                <span>
                  <span
                    className={`status-dot ${notice?.offline ? "dot-warning" : ""}`}
                  />
                  {notice?.stale
                    ? "Saved view · refresh required"
                    : `Server state verified${lastVerified ? ` at ${lastVerified}` : ""}`}
                </span>
                <span>
                  RIFT ORACLE{" "}
                  <span className="footer-version">DEVELOPMENT 0.1</span>
                </span>
              </footer>
            </>
          )}
        </main>
      </div>
    </div>
  );
}

function Welcome({ busy, onCreate }: { busy: boolean; onCreate: () => void }) {
  return (
    <>
      <section className="welcome-panel panel">
        <div className="welcome-copy">
          <Badge tone="positive">Connected workflow · first slice</Badge>
          <h2>
            Every decision starts
            <br />
            with the same picture.
          </h2>
          <p>
            Work through a fictional two-map series. Build a legal draft,
            activate your plan, respond to changing conditions, and bring the
            lessons into the next map.
          </p>
          <Button onClick={onCreate} disabled={busy} icon="arrow">
            Create synthetic series
          </Button>
          <span className="welcome-footnote">
            Local, persisted workspace · no account or API key required
          </span>
        </div>
        <div className="welcome-visual" aria-hidden="true">
          <div className="orbit orbit-outer" />
          <div className="orbit orbit-inner" />
          <div className="oracle-center">
            <OracleMark size={64} />
          </div>
          <div className="orbit-label label-top">
            <Icon name="draft" />
            Draft
          </div>
          <div className="orbit-label label-right">
            <Icon name="plan" />
            Intent
          </div>
          <div className="orbit-label label-bottom">
            <Icon name="replay" />
            Context
          </div>
          <div className="orbit-label label-left">
            <Icon name="review" />
            Learning
          </div>
        </div>
      </section>
      <div className="welcome-features">
        {[
          {
            icon: "draft" as const,
            title: "A legal draft",
            text: "Pick and ban in order. See exactly why a champion becomes unavailable.",
          },
          {
            icon: "clock" as const,
            title: "Advice with a window",
            text: "Known conditions open an option. Changed conditions withdraw it.",
          },
          {
            icon: "branch" as const,
            title: "A connected next map",
            text: "Confirmed picks and review findings shape the next draft and proposed plan.",
          },
        ].map((feature, index) => (
          <section className="welcome-feature" key={feature.title}>
            <span className="feature-index">0{index + 1}</span>
            <Icon name={feature.icon} size={23} />
            <h3>{feature.title}</h3>
            <p>{feature.text}</p>
          </section>
        ))}
      </div>
      <p className="welcome-scope">
        <Icon name="info" size={16} />
        Synthetic development fixture. Real esports data and validated
        prediction models are not connected.
      </p>
    </>
  );
}

function DraftPanel({
  state,
  disabled,
  nameFor,
  championFor,
  onPick,
  onFill,
  onLock,
  onContinue,
}: {
  state: WorkspaceSnapshot;
  disabled: boolean;
  nameFor: (id: string) => string;
  championFor: (id: string) => string;
  onPick: (id: string) => void;
  onFill: () => void;
  onLock: () => void;
  onContinue: () => void;
}) {
  const [filter, setFilter] = useState("");
  const [showUnavailable, setShowUnavailable] = useState(true);
  const [selected, setSelected] = useState<string | null>(null);
  const next = state.draft.next_action;
  const pool = state.draft.pool.filter(
    (champion) =>
      (showUnavailable || champion.available) &&
      `${champion.name} ${champion.champion_id}`
        .toLowerCase()
        .includes(filter.toLowerCase()),
  );
  const selection = state.draft.pool.find(
    (champion) => champion.champion_id === selected && champion.available,
  );
  return (
    <>
      <section className="panel draft-panel">
        <div className="panel-heading">
          <div>
            <div className="section-kicker">COMPOSITION</div>
            <h2>
              {state.draft.locked
                ? "Draft locked"
                : state.draft.complete
                  ? "Ready for your plan"
                  : "Build the next advantage"}
            </h2>
          </div>
          <Badge tone={state.draft.locked ? "positive" : "neutral"}>
            {state.draft.locked ? (
              <>
                <Icon name="lock" size={12} />
                Locked
              </>
            ) : (
              `${state.draft.actions.length} / 20 actions`
            )}
          </Badge>
        </div>
        <div className="draft-progress">
          <span
            style={{ width: `${(state.draft.actions.length / 20) * 100}%` }}
          />
        </div>
        <div className="team-drafts">
          {state.series.teams.map((team, index) => (
            <div
              className={`team-draft team-draft-${index === 0 ? "a" : "b"}`}
              key={team.team_id}
            >
              <div className="team-draft-heading">
                <span className={`team-crest crest-${index === 0 ? "a" : "b"}`}>
                  {team.name.slice(0, 1)}
                </span>
                <div>
                  <h3>{team.name}</h3>
                  <span>{index === 0 ? "Your team" : "Opponent"}</span>
                </div>
                {next?.acting_team_id === team.team_id && (
                  <Badge tone="positive">On the clock</Badge>
                )}
              </div>
              <div className="pick-slots">
                {Array.from({ length: 5 }, (_, slot) => {
                  const id = state.draft.picks[team.team_id]?.[slot];
                  return (
                    <div
                      className={`pick-slot ${id ? "is-filled" : ""}`}
                      key={slot}
                    >
                      {id ? (
                        <>
                          <div className="champion-emblem">{id.slice(1)}</div>
                          <span>{championFor(id)}</span>
                          <small>{id}</small>
                        </>
                      ) : (
                        <>
                          <span className="empty-pick">
                            {String(slot + 1).padStart(2, "0")}
                          </span>
                          <span>Open pick</span>
                        </>
                      )}
                    </div>
                  );
                })}
              </div>
              <div className="ban-row">
                <span>BANS</span>
                <div>
                  {state.draft.actions
                    .filter(
                      (action) =>
                        action.kind === "BAN" &&
                        action.acting_team_id === team.team_id,
                    )
                    .map((action) => (
                      <span
                        className="ban-token"
                        key={action.action_id}
                        title={championFor(action.champion_id)}
                      >
                        {action.champion_id}
                        <span>×</span>
                      </span>
                    ))}
                  {!state.draft.actions.some(
                    (action) =>
                      action.kind === "BAN" &&
                      action.acting_team_id === team.team_id,
                  ) && <span className="muted">None yet</span>}
                </div>
              </div>
            </div>
          ))}
        </div>
        <div className="draft-action-bar">
          <div>
            <Icon name={state.draft.locked ? "check" : "clock"} size={18} />
            <span>
              {state.draft.locked ? (
                "The composition is committed."
              ) : state.draft.complete ? (
                "All picks and bans are valid. Lock to create the plan."
              ) : (
                <>
                  <strong>
                    {next ? nameFor(next.acting_team_id) : "Waiting"}
                  </strong>{" "}
                  ·{" "}
                  {next
                    ? `${words(next.kind)} a champion`
                    : "No action available"}
                </>
              )}
            </span>
          </div>
          {state.draft.locked ? (
            <Button onClick={onContinue} variant="secondary" icon="arrow">
              Continue
            </Button>
          ) : state.draft.complete ? (
            <Button onClick={onLock} disabled={disabled} icon="lock">
              Lock draft
            </Button>
          ) : (
            <Button
              onClick={onFill}
              disabled={disabled}
              variant="secondary"
              icon="arrow"
            >
              Fill legal fixture draft
            </Button>
          )}
        </div>
      </section>

      <section className="panel pool-panel">
        <div className="panel-heading">
          <div>
            <div className="section-kicker">FEARLESS AVAILABILITY</div>
            <h2>
              Champion pool{" "}
              <span className="heading-count">
                {
                  state.draft.pool.filter((champion) => champion.available)
                    .length
                }
              </span>
            </h2>
          </div>
          <label className="search-box">
            <span className="sr-only">Filter champions</span>
            <Icon name="grid" size={16} />
            <input
              value={filter}
              onChange={(event) => setFilter(event.target.value)}
              placeholder="Find a champion…"
            />
          </label>
        </div>
        <div className="pool-toolbar">
          <p>Fictional catalog · previous confirmed picks carry forward</p>
          <label className="checkbox-label">
            <input
              type="checkbox"
              checked={showUnavailable}
              onChange={(event) => setShowUnavailable(event.target.checked)}
            />
            Show unavailable
          </label>
        </div>
        <div className="champion-grid">
          {pool.map((champion) => (
            <button
              key={champion.champion_id}
              className={`champion-tile ${selected === champion.champion_id && champion.available ? "is-selected" : ""} ${!champion.available ? "is-unavailable" : ""}`}
              disabled={
                disabled ||
                state.draft.locked ||
                state.draft.complete ||
                !champion.available
              }
              onClick={() => setSelected(champion.champion_id)}
              title={
                champion.available
                  ? `Select ${champion.name}`
                  : champion.reasons.map(words).join(" · ")
              }
              aria-pressed={
                selected === champion.champion_id && champion.available
              }
            >
              <span className="champion-tile-art">
                <span>{champion.champion_id.slice(1)}</span>
                {!champion.available && <Icon name="lock" size={14} />}
                {selected === champion.champion_id && champion.available && (
                  <span className="selected-check">
                    <Icon name="check" size={12} />
                  </span>
                )}
              </span>
              <strong>{champion.name}</strong>
              <small>
                {champion.available
                  ? champion.champion_id
                  : champion.reasons.map(words).join(" · ")}
              </small>
            </button>
          ))}
        </div>
        {pool.length === 0 && (
          <p className="empty-search">No champions match this filter.</p>
        )}
        {!state.draft.locked && !state.draft.complete && (
          <div className="selection-bar">
            <span>
              {selection ? (
                <>
                  <strong>{selection.name}</strong> selected
                </>
              ) : (
                "Select an available champion to make the next move."
              )}
            </span>
            <Button
              onClick={() => {
                if (selection) {
                  onPick(selection.champion_id);
                  setSelected(null);
                }
              }}
              disabled={disabled || !selection || !next}
              icon="check"
            >
              Confirm {next?.kind.toLowerCase() ?? "action"}
            </Button>
          </div>
        )}
        <div className="pool-legend">
          <span>
            <i className="legend-square" />
            Available
          </span>
          <span>
            <i className="legend-square legend-used" />
            Restricted by draft or series history
          </span>
        </div>
      </section>
    </>
  );
}

function StrategyPanel({
  state,
  disabled,
  onActivate,
  onDraft,
  onReplay,
}: {
  state: WorkspaceSnapshot;
  disabled: boolean;
  onActivate: () => void;
  onDraft: () => void;
  onReplay: () => void;
}) {
  const plan = state.plan;
  if (!plan)
    return (
      <section className="panel">
        <EmptyPanel icon="plan" title="Your plan starts with the draft">
          Lock a legal composition to create the first proposed plan. You will
          review and activate it before the replay begins.
        </EmptyPanel>
        <div className="empty-action">
          <Button onClick={onDraft} variant="secondary" icon="arrow">
            Open draft workspace
          </Button>
        </div>
      </section>
    );
  const active = plan.lifecycle === "ACTIVE";
  return (
    <section className="panel strategy-panel">
      <div className="panel-heading">
        <div>
          <div className="section-kicker">
            MAP {state.series.game_no} · PLAN V{plan.plan_version}
          </div>
          <h2>{plan.title}</h2>
        </div>
        <Badge tone={active ? "positive" : "warning"} dot>
          {active ? "Coach activated" : "Proposed revision"}
        </Badge>
      </div>
      <div className="strategy-intent">
        <span className="section-kicker">SERIES INTENT</span>
        <p>{plan.series_intent}</p>
      </div>
      <div className="strategy-section">
        <h3>Map objectives</h3>
        <ol className="objective-list">
          {plan.map_objectives.map((objective, index) => (
            <li key={index}>
              <span>{String(index + 1).padStart(2, "0")}</span>
              <p>{objective}</p>
            </li>
          ))}
        </ol>
      </div>
      <div className="strategy-section">
        <h3>Why this plan</h3>
        <div className="reason-block">
          <Icon name="branch" size={20} />
          <p>{plan.change_reason}</p>
        </div>
      </div>
      <div className="strategy-section">
        <h3>Activation & authority</h3>
        <p className="body-muted">
          The plan sets strategic intent. Replay observations can open or close
          an action window. A proposed change of intent always needs your
          activation.
        </p>
      </div>
      <div className="plan-activation">
        <div>
          <Icon name={active ? "check" : "shield"} size={22} />
          <p>
            <strong>
              {active
                ? "This plan is active for the current map."
                : "The final decision is yours."}
            </strong>
            <span>
              {active
                ? "Follow the replay to see how its conditions change."
                : state.draft.locked
                  ? "Activate this revision to start the map replay."
                  : "Complete and lock the current draft before activating this revision."}
            </span>
          </p>
        </div>
        {active ? (
          <Button onClick={onReplay} icon="arrow">
            Open map replay
          </Button>
        ) : (
          <Button
            onClick={state.draft.locked ? onActivate : onDraft}
            disabled={disabled}
            icon={state.draft.locked ? "check" : "arrow"}
          >
            {state.draft.locked ? "Activate plan" : "Complete the draft"}
          </Button>
        )}
      </div>
    </section>
  );
}

function ReplayPanel({
  state,
  disabled,
  onStep,
  onReset,
  onSeek,
  onReview,
  onPlan,
  onResponse,
}: {
  state: WorkspaceSnapshot;
  disabled: boolean;
  onStep: () => void;
  onReset: () => void;
  onSeek: (cursor: number) => void;
  onReview: () => void;
  onPlan: () => void;
  onResponse: (id: string, response: string) => void;
}) {
  const replay = state.replay;
  if (!replay)
    return (
      <section className="panel">
        <EmptyPanel icon="replay" title="Set the intent before the map">
          Activate the proposed plan to start this controlled replay. Events
          will become available at their recorded disclosure times.
        </EmptyPanel>
        <div className="empty-action">
          <Button onClick={onPlan} variant="secondary" icon="arrow">
            Review strategy plan
          </Button>
        </div>
      </section>
    );
  const active = state.stage === "REPLAY";
  const relevant = state.recommendations.filter(
    (recommendation) => recommendation.lifecycle === "ACTIVE",
  );
  const prior = state.recommendations.filter(
    (recommendation) => recommendation.lifecycle !== "ACTIVE",
  );
  return (
    <>
      <section className="panel replay-panel">
        <div className="panel-heading">
          <div>
            <div className="section-kicker">AS KNOWN THEN</div>
            <h2>The map is changing.</h2>
          </div>
          <Badge tone={active ? "positive" : "muted"} dot>
            {active ? "Controlled replay" : "Review snapshot"}
          </Badge>
        </div>
        <div className="replay-clock">
          <span className="clock-label">MAP TIME</span>
          <strong>{time(replay.cursor_game_ms)}</strong>
          <span className="clock-caption">
            Only disclosed observations inform the current state.
          </span>
        </div>
        <div className="replay-timeline">
          <div className="timeline-track">
            <div
              style={{
                width: `${replay.max_game_ms > 0 ? (replay.cursor_game_ms / replay.max_game_ms) * 100 : 0}%`,
              }}
            />
          </div>
          <div className="checkpoint-buttons">
            {replay.checkpoints.map((checkpoint) => (
              <button
                key={checkpoint.game_ms}
                onClick={() => onSeek(checkpoint.game_ms)}
                className={`${checkpoint.game_ms <= replay.cursor_game_ms ? "is-revealed" : ""} ${checkpoint.game_ms === replay.cursor_game_ms ? "is-current" : ""}`}
                disabled={disabled || !active}
                title={checkpoint.label}
                aria-label={`Seek to ${time(checkpoint.game_ms)}`}
              >
                <span />
                <small>{time(checkpoint.game_ms)}</small>
              </button>
            ))}
          </div>
        </div>
        <div className="replay-controls">
          <Button
            variant="ghost"
            onClick={onReset}
            disabled={disabled || !active || replay.cursor_game_ms === 0}
            icon="rewind"
          >
            Rewind
          </Button>
          <Button
            onClick={onStep}
            disabled={
              disabled || !active || replay.cursor_game_ms >= replay.max_game_ms
            }
            icon="play"
          >
            Next checkpoint
          </Button>
        </div>
        <div className="observations">
          <h3>Known conditions</h3>
          <div className="fact-grid">
            {[
              {
                key: "mid_priority" as const,
                label: "Mid priority",
                icon: "arrow" as const,
              },
              {
                key: "river_vision" as const,
                label: "River vision",
                icon: "eye" as const,
              },
              {
                key: "objective_spawned" as const,
                label: "Objective present",
                icon: "clock" as const,
              },
            ].map(({ key, label, icon }) => {
              const fact = replay.facts[key];
              return (
                <div
                  className={`fact-card ${fact.value === true ? "is-positive" : fact.value === false ? "is-negative" : ""}`}
                  key={key}
                >
                  <Icon name={icon} size={18} />
                  <span>{label}</span>
                  <strong>
                    {fact.value === null
                      ? "Unknown"
                      : fact.value
                        ? "Confirmed"
                        : "Not satisfied"}
                  </strong>
                  {fact.value === null && (
                    <small>
                      {fact.missing_reason
                        ? words(fact.missing_reason)
                        : "Not observed"}
                    </small>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </section>

      <section className="panel recommendations-panel">
        <div className="panel-heading">
          <div>
            <div className="section-kicker">CONNECTED TO YOUR PLAN</div>
            <h2>Decision window</h2>
          </div>
          <span className="subtle-count">{relevant.length} active</span>
        </div>
        {state.timing_window && (
          <div className="timing-details">
            <div>
              <Icon name="clock" size={16} />
              <span>Plan window</span>
              <Badge
                tone={
                  state.timing_window.status === "OPEN"
                    ? "positive"
                    : state.timing_window.status === "INVALIDATED"
                      ? "warning"
                      : "muted"
                }
              >
                {words(state.timing_window.status)}
              </Badge>
            </div>
            <p>{state.timing_window.goal}</p>
            <dl>
              <div>
                <dt>Preparation time</dt>
                <dd>{state.timing_window.preparation_lead_time / 1000}s</dd>
              </div>
              <div>
                <dt>Window</dt>
                <dd>
                  {time(state.timing_window.earliest_game_ms)}–
                  {time(state.timing_window.latest_game_ms)}
                </dd>
              </div>
            </dl>
            <p>
              <strong>Fallback:</strong> {state.timing_window.fallback}
            </p>
          </div>
        )}
        {relevant.length === 0 && (
          <div className="advice-empty">
            <Icon name="shield" size={24} />
            <div>
              <h3>No actionable option right now</h3>
              <p>
                Required conditions are unknown, unmet, or outside the current
                window. Your active plan remains available.
              </p>
            </div>
          </div>
        )}
        {relevant.map((recommendation) => (
          <article
            className="recommendation"
            key={`${recommendation.recommendation_id}:${recommendation.revision}`}
          >
            <div className="recommendation-top">
              <Badge
                tone={
                  recommendation.kind === "ACTION_OPTION"
                    ? "positive"
                    : "neutral"
                }
              >
                {words(recommendation.kind)}
              </Badge>
              <span>
                <Icon name="clock" size={13} />
                {recommendation.earliest_game_ms === null ||
                recommendation.latest_game_ms === null
                  ? "Timing not established"
                  : `${time(recommendation.earliest_game_ms)} – ${time(recommendation.latest_game_ms)}`}
              </span>
            </div>
            <h3>{recommendation.action_text}</h3>
            <p>{recommendation.goal}</p>
            <div className="recommendation-basis">
              <Icon
                name={recommendation.kind === "ACTION_OPTION" ? "plan" : "info"}
                size={14}
              />
              {recommendation.kind === "ACTION_OPTION"
                ? `${words(recommendation.action_basis)} · current prerequisites checked`
                : "Information check · no action admitted"}
            </div>
            <div className="decision-ledger">
              <div>
                <span>Coach response</span>
                <strong>{words(recommendation.coach_response)}</strong>
              </div>
              <div>
                <span>Observed execution</span>
                <strong>{words(recommendation.execution_status)}</strong>
              </div>
            </div>
            {recommendation.coach_response === "PENDING" && (
              <div className="recommendation-actions">
                {recommendation.kind === "ACTION_OPTION" ? (
                  <>
                    <Button
                      onClick={() =>
                        onResponse(recommendation.recommendation_id, "ACCEPTED")
                      }
                      disabled={disabled || !active}
                      icon="check"
                    >
                      Accept option
                    </Button>
                    <Button
                      onClick={() =>
                        onResponse(recommendation.recommendation_id, "DEFERRED")
                      }
                      disabled={disabled || !active}
                      variant="secondary"
                    >
                      Defer
                    </Button>
                    <Button
                      onClick={() =>
                        onResponse(recommendation.recommendation_id, "REJECTED")
                      }
                      disabled={disabled || !active}
                      variant="ghost"
                    >
                      Reject
                    </Button>
                  </>
                ) : (
                  <Button
                    onClick={() =>
                      onResponse(
                        recommendation.recommendation_id,
                        "ACKNOWLEDGED",
                      )
                    }
                    disabled={disabled || !active}
                    variant="secondary"
                    icon="check"
                  >
                    Acknowledge check
                  </Button>
                )}
              </div>
            )}
            <p className="microcopy">
              {recommendation.kind === "ACTION_OPTION"
                ? "Accepting records your intent. Execution requires separate evidence."
                : "Acknowledging records that you have seen the check. Missing conditions remain unknown."}
            </p>
          </article>
        ))}
        {prior.length > 0 && (
          <details className="past-options">
            <summary>
              Earlier options <span>{prior.length}</span>
              <Icon name="chevron" size={14} />
            </summary>
            <div>
              {prior.map((recommendation) => (
                <div
                  className="past-option"
                  key={`${recommendation.recommendation_id}:${recommendation.revision}`}
                >
                  <div>
                    <Badge tone="warning">
                      {words(recommendation.lifecycle)}
                    </Badge>
                    <strong>{recommendation.action_text}</strong>
                  </div>
                  <p>
                    {recommendation.withdrawal_reason
                      ? words(recommendation.withdrawal_reason)
                      : recommendation.reason_codes.map(words).join(" · ")}
                  </p>
                  <span>
                    Coach: {words(recommendation.coach_response)} · execution:{" "}
                    {words(recommendation.execution_status)}
                  </span>
                </div>
              ))}
            </div>
          </details>
        )}
      </section>

      {replay.outcome_available && active && (
        <section className="result-ready">
          <div className="result-ready-icon">
            <Icon name="check" size={24} />
          </div>
          <div>
            <div className="section-kicker">MAP COMPLETION DISCLOSED</div>
            <h3>Ready to close the loop.</h3>
            <p>
              Confirm the fixture result to update the series score and review
              this map's decisions.
            </p>
          </div>
          <Button onClick={onReview} disabled={disabled} icon="arrow">
            Confirm result & review
          </Button>
        </section>
      )}

      <section className="panel event-panel">
        <div className="panel-heading">
          <h2>Observation trail</h2>
          <Badge tone="muted">{replay.revealed_events.length} disclosed</Badge>
        </div>
        {replay.revealed_events.length === 0 ? (
          <p className="empty-events">
            No observations have been disclosed at this cursor.
          </p>
        ) : (
          <ol className="event-list">
            {replay.revealed_events.map((event) => (
              <li key={event.event_id}>
                <time>{time(event.game_ms)}</time>
                <span className="event-dot" />
                <div>
                  <p>{event.label}</p>
                  {event.available_game_ms !== event.game_ms && (
                    <small>Available at {time(event.available_game_ms)}</small>
                  )}
                </div>
              </li>
            ))}
          </ol>
        )}
      </section>
    </>
  );
}

function ReviewPanel({
  state,
  disabled,
  nameFor,
  championFor,
  onReplay,
  onNext,
  onCreate,
}: {
  state: WorkspaceSnapshot;
  disabled: boolean;
  nameFor: (id: string) => string;
  championFor: (id: string) => string;
  onReplay: () => void;
  onNext: () => void;
  onCreate: () => void;
}) {
  const review = state.review;
  if (!review)
    return (
      <section className="panel">
        <EmptyPanel icon="review" title="The review follows the evidence">
          Complete the replay and confirm the disclosed map result. The series
          score and next-map pool change only after that confirmation.
        </EmptyPanel>
        <div className="empty-action">
          <Button onClick={onReplay} variant="secondary" icon="arrow">
            Open map replay
          </Button>
        </div>
      </section>
    );
  const picks = Object.values(state.draft.picks).flat();
  return (
    <>
      <section className="panel review-panel">
        <div className="panel-heading">
          <div>
            <div className="section-kicker">
              MAP {review.game_no} · CONFIRMED REVIEW
            </div>
            <h2>Carry the lesson forward.</h2>
          </div>
          <Badge tone="positive" dot>
            {state.stage === "COMPLETE" ? "Series complete" : "Map complete"}
          </Badge>
        </div>
        <div className="review-result">
          <span className="result-mark">
            <Icon name="check" size={25} />
          </span>
          <div>
            <span className="section-kicker">CONFIRMED FIXTURE WINNER</span>
            <h3>{nameFor(review.winner_team_id)}</h3>
          </div>
          <div className="review-score">
            {state.series.teams[0]?.score}
            <span>:</span>
            {state.series.teams[1]?.score}
          </div>
        </div>
        <p className="review-summary">{review.summary}</p>
        <div className="review-metrics">
          <div>
            <span>Accepted options</span>
            <strong>{review.accepted_options}</strong>
            <small>Coach intent recorded</small>
          </div>
          <div>
            <span>Observed executions</span>
            <strong
              className={
                review.observed_executions === null ? "metric-text" : undefined
              }
            >
              {review.observed_executions ?? "Unknown"}
            </strong>
            <small>Separate execution evidence</small>
          </div>
          <div>
            <span>Model conclusion</span>
            <strong className="metric-text">Unavailable</strong>
            <small>No causal benefit inferred</small>
          </div>
        </div>
        <div className="strategy-section">
          <h3>What changes next</h3>
          <ul className="lessons-list">
            {review.lessons.map((lesson, index) => (
              <li key={index}>
                <Icon name="arrow" size={16} />
                <span>{lesson}</span>
              </li>
            ))}
          </ul>
        </div>
        <div className="history-pool">
          <div>
            <h3>Committed pick history</h3>
            <p>
              Both teams' picks leave the available pool for the next map.
              Previous bans return under this custom ruleset.
            </p>
          </div>
          <div className="history-champions">
            {picks.map((id) => (
              <span key={id}>
                <Icon name="lock" size={12} />
                {championFor(id)}
              </span>
            ))}
          </div>
        </div>
        <div className="review-next">
          <div>
            <strong>
              {state.stage === "COMPLETE"
                ? "The connected rehearsal is complete."
                : "The next map starts from this evidence."}
            </strong>
            <p>
              {state.stage === "COMPLETE"
                ? "Your decisions and review remain saved in this workspace."
                : "A revised plan will be proposed. You will activate it after the next draft."}
            </p>
          </div>
          {state.stage === "COMPLETE" ? (
            <Button
              onClick={onCreate}
              disabled={disabled}
              variant="secondary"
              icon="arrow"
            >
              New synthetic series
            </Button>
          ) : (
            <Button onClick={onNext} disabled={disabled} icon="arrow">
              Prepare map {state.series.game_no + 1}
            </Button>
          )}
        </div>
      </section>
    </>
  );
}

function PlanSummary({
  state,
  onOpen,
}: {
  state: WorkspaceSnapshot;
  onOpen: () => void;
}) {
  const plan = state.plan;
  return (
    <section className="panel plan-summary">
      <div className="section-kicker">
        <Icon name="plan" size={15} />
        STRATEGIC INTENT
      </div>
      <div className="plan-summary-title">
        <h3>
          {plan ? `Map ${state.series.game_no} plan` : "Your plan, connected"}
        </h3>
        {plan && (
          <Badge tone={plan.lifecycle === "ACTIVE" ? "positive" : "warning"}>
            {plan.lifecycle === "ACTIVE" ? "Active" : "Proposed"}
          </Badge>
        )}
      </div>
      <p>
        {plan?.series_intent ??
          "Complete the draft to create a proposed plan with objectives and conditions."}
      </p>
      {plan && (
        <div className="summary-objectives">
          {plan.map_objectives.slice(0, 2).map((objective, index) => (
            <div key={index}>
              <span>{index + 1}</span>
              <p>{objective}</p>
            </div>
          ))}
        </div>
      )}
      <button className="text-button" onClick={onOpen}>
        {plan ? "Open strategy plan" : "How activation works"}
        <Icon name="arrow" size={15} />
      </button>
    </section>
  );
}
