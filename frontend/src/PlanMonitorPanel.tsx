import { Icon } from "./Icons";
import { useEffect, useMemo, useRef, useState } from "react";
import type {
  MonitorWindowDetailResponse,
  PlanMonitorResponse,
  ReviewAdaptationView,
} from "../../contracts/generated/http";
import { api, ApiError, isWorkspaceError, requireCurrentContext } from "./api";
import type { WorkspaceSnapshot } from "./types";
import "./plan-monitor.css";

function formatClock(seconds: number | null | undefined): string {
  if (typeof seconds !== "number" || Number.isNaN(seconds)) return "--:--";
  const clamped = Math.max(0, Math.floor(seconds));
  const mm = Math.floor(clamped / 60);
  const ss = clamped % 60;
  return `${String(mm).padStart(2, "0")}:${String(ss).padStart(2, "0")}`;
}

function formatClockMs(ms: number | null | undefined): string {
  if (typeof ms !== "number" || Number.isNaN(ms)) return "--:--";
  return formatClock(Math.floor(ms / 1000));
}

function windowTone(status: PlanMonitorResponse["active_window"]["status"]): string {
  switch (status) {
    case "OPEN":
      return "pm-pill-open";
    case "UNKNOWN":
      return "pm-pill-unknown";
    case "INVALIDATED":
      return "pm-pill-invalidated";
    default:
      return "pm-pill-neutral";
  }
}

function prereqTone(status: "SATISFIED" | "UNMET" | "UNKNOWN"): string {
  switch (status) {
    case "SATISFIED":
      return "pm-pill-open";
    case "UNMET":
      return "pm-pill-invalidated";
    default:
      return "pm-pill-unknown";
  }
}

function humanStatus(status: string): string {
  switch (status) {
    case "OPEN":
      return "Open";
    case "UNKNOWN":
      return "Unknown";
    case "INVALIDATED":
      return "Invalidated";
    case "CLOSED":
      return "Closed";
    case "NOT_STARTED":
      return "Not started";
    case "SATISFIED":
      return "Supported";
    case "UNMET":
      return "Unmet";
    case "ACTIVE":
      return "Active";
    case "REVOKED":
      return "Withdrawn";
    case "EXPIRED":
      return "Expired";
    case "SUPERSEDED":
      return "Superseded";
    default:
      return status;
  }
}

function humanBasis(basis: string): string {
  if (basis === "OBSERVED_OBJECTIVE") return "Observed objective";
  return "Observer spatial proxy";
}

const REPLAY_PRESETS = [
  { label: "08:00 Baseline", seconds: 480 },
  { label: "09:00 Checkpoint", seconds: 540 },
  { label: "09:40 Evidence gap", seconds: 580 },
  { label: "10:10 Late reversal", seconds: 610 },
  { label: "11:00 Recheck", seconds: 660 },
] as const;

function ReplayDial({ monitor, cursor }: { monitor: PlanMonitorResponse; cursor: number }) {
  const win = monitor.active_window;
  if (win.latest_feasible_start_ms === null || win.earliest_game_ms === null) return null;
  const span = win.latest_feasible_start_ms - win.earliest_game_ms;
  const remaining = win.latest_feasible_start_ms - cursor;
  // Deliberately tied to the replay clock, not wall time. Never extrapolate across gaps.
  if (span <= 0 || remaining < 0 || remaining > span) return null;
  return (
    <div className="kr-dial-outer" data-testid="replay-deadline">
      <div className="kr-dial-groove">
        <svg viewBox="0 0 148 148" aria-hidden="true">
          <circle cx="74" cy="74" r="59" stroke="var(--accent-cyan)" fill="none"
            strokeWidth="4" pathLength="1" strokeDasharray={`${remaining / span} 1`}
            transform="rotate(-90 74 74)" />
        </svg>
        <div className="kr-dial-core">
          <small>TIME TO START</small>
          <strong className="kr-dial-countdown">{formatClockMs(remaining)}</strong>
          <small>BY {formatClockMs(win.latest_feasible_start_ms)}</small>
        </div>
      </div>
    </div>
  );
}

export function CarriedAdaptationBanner({
  adaptation,
}: {
  adaptation: ReviewAdaptationView;
}) {
  const diffMap = new Map(adaptation.plan_diff.map((d) => [d.field, d.after]));
  return (
    <section
      className="pm-carried-banner"
      aria-label="Activated between-map plan adaptation"
      data-testid="carried-adaptation-banner"
    >
      <div className="pm-header">
        <div>
          <p className="section-kicker">
            <Icon name="check" size={16} /> CARRIED FROM MAP {adaptation.source_game_no} REVIEW · APPROVED CHANGE V{adaptation.proposed_plan_version}
          </p>
          <h3>{adaptation.alternative_label}</h3>
        </div>
        <span className="pm-pill pm-pill-open">Coach activated the change</span>
      </div>
      <p>
        Review and activate this map’s plan after locking the draft.
      </p>
      <p>
        <strong>Objective focus:</strong> {diffMap.get("objective_focus") ?? adaptation.alternative_rationale}
      </p>
      <p>
        <strong>Prerequisite threshold:</strong> {diffMap.get("prerequisite_threshold") ?? "Not recorded"}
      </p>
      <p>
        <strong>Fallback:</strong> {diffMap.get("fallback") ?? "Not recorded"}
      </p>
      <p className="pm-mono">
        Mark {adaptation.mark_id} ({formatClock(adaptation.mark_game_clock_seconds)})
        {adaptation.activated_by_actor_id ? ` · Activated by ${adaptation.activated_by_actor_id}` : ""}
      </p>
    </section>
  );
}

export default function PlanMonitorPanel({
  state,
  mode,
  disabled = false,
  canAdaptReview = false,
  canActivatePlan = false,
  onAdaptReview,
  onActivatePlan,
  onAuthError,
}: {
  state: WorkspaceSnapshot;
  mode: "replay" | "review";
  disabled?: boolean;
  canAdaptReview?: boolean;
  canActivatePlan?: boolean;
  onAdaptReview?: (markId: string, alternativeId: string, coachNote?: string) => void;
  onActivatePlan?: () => void;
  onAuthError?: (error: unknown) => void;
}) {
  const cursorSeconds = state.replay ? Math.floor(state.replay.cursor_game_ms / 1000) : null;
  const [inspectSeconds, setInspectSeconds] = useState<number | null>(null);
  const [includeCorrection, setIncludeCorrection] = useState<boolean>(mode === "review");
  const [perspectiveKind, setPerspectiveKind] = useState<"OBSERVER" | "TEAM">("TEAM");
  const [loaded, setLoaded] = useState<{ key: string; data: PlanMonitorResponse } | null>(null);
  const [retry, setRetry] = useState(0);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const [detail, setDetail] = useState<MonitorWindowDetailResponse | null>(null);
  const [detailLoading, setDetailLoading] = useState<boolean>(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [showAllDetailFrames, setShowAllDetailFrames] = useState<boolean>(false);
  const detailAbortRef = useRef<AbortController | null>(null);

  const [selectedMarkId, setSelectedMarkId] = useState<string>("");
  const [selectedAltId, setSelectedAltId] = useState<string>("");
  const [coachNote, setCoachNote] = useState<string>("");

  // Follow asks the server for its bounded observation cursor, not the later result-disclosure clock.
  const effectiveAsOf = mode === "review" ? null : inspectSeconds;
  const contextHash = state.context_ref.context_hash;
  const requestKey = JSON.stringify([
    state.workspace_id, state.context.map_id, contextHash, mode, effectiveAsOf, includeCorrection, perspectiveKind, retry,
  ]);
  const monitor = loaded?.key === requestKey ? loaded.data : null;

  useEffect(() => {
    detailAbortRef.current?.abort();
    detailAbortRef.current = null;
    setDetail(null);
    setDetailError(null);
    setDetailLoading(false);
    setShowAllDetailFrames(false);
  }, [requestKey]);

  useEffect(() => {
    return () => {
      detailAbortRef.current?.abort();
    };
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setLoaded(null);
    setError(null);
    api
      .planMonitor(
        state.workspace_id,
        {
          asOfSeconds: effectiveAsOf,
          includeCorrection,
          perspectiveKind,
        },
        controller.signal,
      )
      .then((data) => {
        if (!controller.signal.aborted) {
          requireCurrentContext(contextHash, data.context_hash);
          if (data.workspace_id !== state.workspace_id || data.map_id !== state.context.map_id ||
              data.perspective.kind !== perspectiveKind ||
              (effectiveAsOf !== null && data.as_of_seconds !== effectiveAsOf)) {
            setError("The workspace changed. Refresh the workspace to inspect the current snapshot.");
            return;
          }
          setLoaded({ key: requestKey, data });
        }
      })
      .catch((err) => {
        if (!controller.signal.aborted) {
          if (isWorkspaceError(err)) {
            onAuthError?.(err);
          }
          setError(
            err instanceof ApiError
              ? err.message
              : "Could not load plan monitor telemetry.",
          );
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });
    return () => controller.abort();
  }, [
    state.workspace_id,
    state.context.map_id,
    contextHash,
    requestKey,
    effectiveAsOf,
    includeCorrection,
    perspectiveKind,
    onAuthError,
  ]);

  const marks = monitor?.marks ?? [];
  const activeMark = useMemo(() => {
    if (!marks.length) return null;
    return marks.find((m) => m.mark_id === selectedMarkId) ?? marks[marks.length - 1];
  }, [marks, selectedMarkId]);

  useEffect(() => {
    if (!activeMark) return;
    if (selectedMarkId !== activeMark.mark_id) {
      setSelectedMarkId(activeMark.mark_id);
    }
    const alts = activeMark.adaptation_alternatives ?? [];
    if (alts.length > 0 && !alts.some((a) => a.alternative_id === selectedAltId)) {
      setSelectedAltId(alts[0].alternative_id);
    }
  }, [activeMark, selectedMarkId, selectedAltId]);

  async function handleLoadWindowDetail() {
    if (!monitor) return;
    detailAbortRef.current?.abort();
    const controller = new AbortController();
    detailAbortRef.current = controller;
    setDetail(null);
    setDetailLoading(true);
    setDetailError(null);
    setShowAllDetailFrames(false);
    try {
      const start = monitor.recommended_detail_start_seconds;
      const end = Math.max(start, monitor.recommended_detail_end_seconds);
      const data = await api.monitorWindowDetail(
        state.workspace_id,
        start,
        end,
        perspectiveKind,
        controller.signal,
      );
      if (!controller.signal.aborted) {
        requireCurrentContext(contextHash, data.context_hash);
        if (data.workspace_id !== state.workspace_id || data.map_id !== state.context.map_id ||
            data.perspective.kind !== perspectiveKind ||
            data.start_seconds !== start || data.end_seconds !== end) {
          setDetail(null);
          setDetailError("The detail belongs to another snapshot. Refresh before reviewing it.");
          return;
        }
        setDetail(data);
      }
    } catch (err) {
      if (controller.signal.aborted) return;
      if (isWorkspaceError(err)) {
        onAuthError?.(err);
      }
      setDetailError(
        err instanceof ApiError
          ? err.message
          : "Could not load 2 s spatial detail frames.",
      );
    } finally {
      if (detailAbortRef.current === controller) {
        setDetailLoading(false);
      }
    }
  }

  const win = monitor?.active_window ?? null;
  const manual = win?.changed_prerequisite === "manual_verification";
  const inspecting = mode === "replay" && (inspectSeconds !== null || perspectiveKind === "OBSERVER");
  const canShowTiming = win?.recommendation_lifecycle === "ACTIVE" && !manual && !disabled && !inspecting && mode === "replay" &&
    state.stage === "REPLAY" && state.timing_window?.status === "OPEN" && win?.status === "OPEN" &&
    state.timing_window.plan_id === win.plan_id && state.timing_window.plan_version === win.plan_version;
  const adaptation = state.review_adaptation ?? null;
  const selectedAlternative = activeMark?.adaptation_alternatives?.find(alt => alt.alternative_id === selectedAltId);
  const canSubmitAdapt = Boolean(
    mode === "review" &&
      state.stage === "REVIEW" &&
      canAdaptReview &&
      !disabled &&
      selectedAlternative &&
      onAdaptReview,
  );
  const canActivateAdaptation = Boolean(
    adaptation &&
      adaptation.status === "PROPOSED" &&
      state.plan?.lifecycle === "PROPOSED" &&
      state.stage === "REVIEW" &&
      canActivatePlan &&
      !disabled &&
      onActivatePlan,
  );

  // Show the most relevant 10 s overview rows (tail window around effectiveAsOf so table stays crisp).
  const displayedOverviewBins = useMemo(() => {
    const bins = monitor?.overview_timeline ?? [];
    if (bins.length <= 16) return bins;
    return bins.slice(bins.length - 16);
  }, [monitor?.overview_timeline]);

  const visibleDetailFrames = useMemo(() => {
    if (!detail) return [];
    if (showAllDetailFrames || detail.frames.length <= 16) return detail.frames;
    return detail.frames.slice(0, 16);
  }, [detail, showAllDetailFrames]);

  return (
    <section
      className="panel pm-panel"
      aria-label="Plan monitor and timing telemetry"
      data-testid="plan-monitor-panel"
      id={mode === "review" ? "review-adjustments" : undefined}
      tabIndex={mode === "review" ? -1 : undefined}
    >
      <div className="pm-header">
        <div>
          <p className="section-kicker">
            {mode === "review"
              ? "CONFIRMED MAP · AS_KNOWN_THEN"
              : state.synthetic ? "PLAN MONITOR · SYNTHETIC REPLAY" : "PLAN MONITOR · REPLAY"}
          </p>
          <h2>
            {win
              ? manual ? win.objective_name : `${win.objective_name} preparation monitor`
              : "Active-plan timing monitor"}
          </h2>
        </div>
        <div className="pm-header-meta">
          {win && (
            <span
              className={`pm-pill ${windowTone(win.status)}`}
              data-testid="monitor-window-status"
            >
              <Icon name="clock" size={16} /> {inspecting ? "Inspected" : mode === "review" ? "Final observation" : "Window"} · {win.status}
            </span>
          )}
          {win && (
            <span className="pm-pill pm-pill-neutral">
              {manual ? "Manual verification only" : inspecting || mode === "review" ? "Read-only inspection"
                : disabled ? "Decision paused" : canShowTiming ? "See current plan decision" : "No automatic action"}
            </span>
          )}
          <span className="pm-pill pm-pill-warning">Team vision unknown</span>
          <span className="pm-pill pm-pill-neutral">Scrim feed not provisioned</span>
          <span className="pm-pill pm-pill-neutral">Win prob abstained</span>
        </div>
      </div>

      {mode === "replay" && (
        <div className="pm-controls-bar" aria-label="Monitor inspection controls">
          <div className="pm-preset-row">
            <button
              type="button"
              className={`pm-preset-btn ${inspectSeconds === null ? "is-active" : ""}`}
              aria-pressed={inspectSeconds === null}
              onClick={() => setInspectSeconds(null)}
            >
              Follow replay ({formatClock(cursorSeconds)})
            </button>
            {REPLAY_PRESETS.map((preset) => (
              <button
                key={preset.seconds}
                type="button"
                className={`pm-preset-btn ${inspectSeconds === preset.seconds ? "is-active" : ""}`}
                aria-pressed={inspectSeconds === preset.seconds}
                onClick={() => setInspectSeconds(preset.seconds)}
                data-testid={`monitor-preset-${preset.seconds}`}
              >
                {preset.label}
              </button>
            ))}
          </div>
          <div className="pm-toggles">
            <label className="pm-toggle-label">
              <input
                type="checkbox"
                checked={includeCorrection}
                onChange={(e) => setIncludeCorrection(e.target.checked)}
                data-testid="monitor-include-correction"
              />
              Show later corrections
            </label>
            <label className="pm-toggle-label">
              <span>Perspective</span>
              <select
                className="pm-select"
                value={perspectiveKind}
                onChange={(e) =>
                  setPerspectiveKind(e.target.value as "OBSERVER" | "TEAM")
                }
                aria-label="Monitor perspective"
                data-testid="monitor-perspective-select"
              >
                <option value="OBSERVER">Observer replay</option>
                <option value="TEAM">Team perspective (PA37)</option>
              </select>
            </label>
          </div>
        </div>
      )}

      {loading && !monitor && (
        <p className="body-muted" role="status">
          Loading 10 s plan monitor overview…
        </p>
      )}
      {error && (
        <p className="notice" role="alert">
          {error}
          <button type="button" className="button button-secondary" onClick={() => setRetry(value => value + 1)}>
            Retry monitor
          </button>
        </p>
      )}

      {monitor && win && (
        <>
          {mode === "review" && state.stage === "REVIEW" && (
            <div id="review-adaptation" tabIndex={-1} className="pm-adapt-panel" data-testid="review-adaptation-section">
              <div className="pm-header">
                <div>
                  <p className="section-kicker">BETWEEN MAPS · NO AUTO-ACTIVATION</p>
                  <h3>Adapt plan for Map {state.series.game_no + 1}</h3>
                </div>
                <span className="pm-pill pm-pill-info">
                  {adaptation?.status === "ACTIVATED" ? "Change approved" : "Coach activation required"}
                </span>
              </div>

              {activeMark ? <div className="pm-evidence-preview">
                <h4>Evidence at {formatClock(activeMark.game_clock_seconds)} · {activeMark.mark_id}</h4>
                <p>{activeMark.original_evidence.summary}</p>
                {activeMark.later_correction && <p>
                  <strong>Later correction · {formatClock(activeMark.later_correction.arrived_at_seconds)}</strong>{" "}
                  {activeMark.later_correction.impact_summary}
                </p>}
              </div> : <p>No eligible episode. No change can be proposed.</p>}
              <div className="pm-adapt-form">
                <label className="pm-adapt-field">
                  Episode mark
                  <select
                    value={activeMark?.mark_id ?? ""}
                    onChange={(e) => setSelectedMarkId(e.target.value)}
                    disabled={disabled || !canAdaptReview}
                    data-testid="adapt-mark-select"
                  >
                    {marks.map((mark) => (
                      <option key={mark.mark_id} value={mark.mark_id}>
                        {formatClock(mark.game_clock_seconds)} · {mark.mark_id} ({mark.original_evidence.window_status})
                      </option>
                    ))}
                  </select>
                </label>

                <div className="pm-adapt-field">
                  <label htmlFor="adapt-alternative">Adaptation alternative</label>
                  <select
                    id="adapt-alternative"
                    value={selectedAltId}
                    onChange={(e) => setSelectedAltId(e.target.value)}
                    disabled={disabled || !canAdaptReview}
                    data-testid="adapt-alternative-select"
                  >
                    {(activeMark?.adaptation_alternatives ?? []).map((alt) => (
                      <option key={alt.alternative_id} value={alt.alternative_id}>
                        {alt.label}
                      </option>
                    ))}
                  </select>
                  {selectedAlternative && <p className="pm-adapt-selected-summary">{selectedAlternative.label}</p>}
                </div>

                <label className="pm-adapt-field pm-adapt-field-wide">
                  Coach / Analyst note (optional)
                  <input
                    type="text"
                    maxLength={280}
                    value={coachNote}
                    onChange={(e) => setCoachNote(e.target.value)}
                    placeholder="Record why this change applies to the next map…"
                    disabled={disabled || !canAdaptReview}
                    data-testid="adapt-note-input"
                  />
                </label>
              </div>

              <div className="pm-actions-row">
                <button
                  type="button"
                  className="button button-secondary"
                  disabled={!canSubmitAdapt}
                  title={!canAdaptReview ? "Coach or Analyst role required" : undefined}
                  onClick={() => {
                    if (activeMark && selectedAltId && onAdaptReview) {
                      onAdaptReview(activeMark.mark_id, selectedAltId, coachNote.trim() || undefined);
                    }
                  }}
                  data-testid="propose-adaptation-btn"
                >
                  Propose next-map adaptation
                </button>
                {!canAdaptReview && (
                  <span className="role-authority-hint">Coach or Analyst role required</span>
                )}
              </div>

              {adaptation && (
                <div className="pm-diff-card" data-testid="review-plan-diff">
                  <div className="pm-header">
                    <div>
                      <p className="section-kicker">
                        <Icon name="branch" size={16} /> NEXT-MAP PLAN DIFF · V{adaptation.prior_plan_version} → V{adaptation.proposed_plan_version}
                      </p>
                      <h4>{adaptation.alternative_label}</h4>
                      <p className="body-muted">
                        Proposed by {adaptation.proposed_by_actor_id} from {adaptation.mark_id}
                        {adaptation.coach_note ? ` · Note: "${adaptation.coach_note}"` : ""}
                      </p>
                    </div>
                    <span
                      className={`pm-pill ${adaptation.status === "ACTIVATED" ? "pm-pill-open" : "pm-pill-warning"}`}
                      data-testid="review-adaptation-status"
                    >
                      {adaptation.status === "ACTIVATED"
                        ? `Activated by ${adaptation.activated_by_actor_id ?? "coach"}`
                        : "Proposed · awaits Coach activation"}
                    </span>
                  </div>

                  <p className="body-muted">Manual verification after the draft. This change has no automatic timing window.</p>
                  <div className="pm-diff-list">
                    {adaptation.plan_diff.map((entry) => (
                      <div key={entry.field} className="pm-diff-row">
                        <strong>{entry.label}</strong>
                        <div className="pm-diff-before-after">
                          <div className="pm-diff-before">
                            <strong>Before:</strong> {entry.before}
                          </div>
                          <div className="pm-diff-after">
                            <strong>After:</strong> {entry.after}
                          </div>
                        </div>
                        <p className="body-muted">{entry.reason}</p>
                      </div>
                    ))}
                  </div>

                  <div className="pm-actions-row">
                    {adaptation.status === "ACTIVATED" ? (
                      <span className="pm-pill pm-pill-open">
                        Ready to carry into Map {adaptation.target_game_no} draft when you click Prepare map {adaptation.target_game_no}
                      </span>
                    ) : (
                      <>
                        <button
                          type="button"
                          className="button button-primary"
                          disabled={!canActivateAdaptation}
                          title={!canActivatePlan ? "Coach authority required" : undefined}
                          onClick={() => onActivatePlan?.()}
                          data-testid="activate-adapted-revision"
                        >
                          Activate adapted revision (v{adaptation.proposed_plan_version})
                        </button>
                        {!canActivatePlan && (
                          <span className="role-authority-hint" data-testid="activate-authority-hint">
                            Coach authority required
                          </span>
                        )}
                      </>
                    )}
                  </div>
                </div>
              )}
              <div className="pm-actions-row">
                <a className="button button-secondary" href="#draft-handoff">See draft options</a>
                <a className="button button-ghost" href="#monitor-recorded-marks">All episode marks</a>
              </div>
            </div>
          )}

          <article
            className={`pm-window-card status-${win.status.toLowerCase()}`}
            aria-label={manual ? "Manual verification" : inspecting || mode === "review" ? "Timing evidence" : "Active macro timing window"}
          >
            <p className="pm-inspection-note" data-testid="monitor-observation">
              Observation cutoff {formatClock(monitor.as_of_seconds)} · {monitor.source_mode}
              {monitor.overview_timeline.length
                ? ` · Latest overview sample ${formatClock(monitor.overview_timeline.at(-1)?.seconds)}`
                : " · No overview samples"}
              {inspecting && ` · Inspection only. Replay remains at ${formatClock(cursorSeconds)}.`}
              {inspectSeconds === null && cursorSeconds !== null && cursorSeconds > monitor.as_of_seconds &&
                ` · Disclosure clock ${formatClock(cursorSeconds)}. No later telemetry.`}
            </p>
            {manual ? (
              <div className="pm-manual-summary" data-testid="manual-verification">
                <h3>Manual check · no automatic window</h3>
                {mode === "replay" && state.stage === "REPLAY" && <p>{state.plan?.series_intent}</p>}
                <p><strong>Verify</strong> · {win.status_reason}</p>
                <p><strong>Fallback</strong> · {win.fallback}</p>
              </div>
            ) : <>
              <div className="pm-dial-line">
              {canShowTiming && state.replay && <ReplayDial monitor={monitor} cursor={state.replay.cursor_game_ms} />}
              <div className="pm-clock-grid">
              <div className="pm-clock-cell">
                <span>Observation cutoff</span>
                <strong>{formatClock(monitor.as_of_seconds)}</strong>
              </div>
              {(canShowTiming || perspectiveKind === "OBSERVER") && <>
              <div className="pm-clock-cell">
                <span>Earliest start</span>
                <strong>{formatClockMs(win.earliest_game_ms)}</strong>
              </div>
              <div className="pm-clock-cell">
                <span>Latest feasible start</span>
                <strong>{formatClockMs(win.latest_feasible_start_ms)}</strong>
              </div>
              <div className="pm-clock-cell">
                <span>Ready deadline</span>
                <strong>{formatClockMs(win.ready_deadline_ms)}</strong>
              </div></>}
              </div>
            </div>
            <div className="pm-decision-summary">
              <div className="pm-decision-item">
                <span>Changed prerequisite</span>
                <p>
                  <strong>{win.changed_prerequisite ?? "None"}</strong> — {win.status_reason}
                </p>
              </div>
              <div className="pm-decision-item">
                <span>Consequence</span>
                <p>{inspecting || mode === "review"
                  ? "Observation only. This comparison does not authorize a current action."
                  : disabled ? "Actions paused. Verify the current workspace before acting."
                  : win.status === "OPEN" && !canShowTiming
                    ? "Timing evidence alone does not authorize an action. Check the current plan decision."
                    : win.consequence}</p>
              </div>
              <div className="pm-decision-item">
                <span>Fallback</span>
                <p>{win.fallback}</p>
              </div>
            </div>

            <div className="pm-prereq-grid" aria-label="Window prerequisites">
              {win.prerequisites.map((prereq) => (
                <div key={prereq.prerequisite_id} className="pm-prereq-card">
                  <div className="pm-prereq-top">
                    <strong>{prereq.label}</strong>
                    <span className={`pm-pill ${prereqTone(prereq.status)}`}>
                      {humanStatus(prereq.status)}
                    </span>
                  </div>
                  <p>{prereq.detail}</p>
                  <p className="pm-mono">
                    {humanBasis(prereq.evidence_basis)}
                    {prereq.reason_code ? ` · ${prereq.reason_code}` : ""}
                  </p>
                </div>
              ))}
            </div>
            </>}
          </article>

          <details className="pm-provenance-drawer" data-testid="monitor-provenance-drawer">
            <summary>
              Provenance, perspective rules & model abstention ({monitor.source_mode})
            </summary>
            <dl className="pm-provenance-grid">
              <div>
                <dt>Evidence basis</dt>
                <dd>{win.evidence_basis} / OBSERVED_OBJECTIVE</dd>
              </div>
              <div>
                <dt>Visibility basis</dt>
                <dd>{win.visibility_basis}</dd>
              </div>
              <div>
                <dt>Scrim admission</dt>
                <dd>{monitor.scrim_admission_status}</dd>
              </div>
              <div>
                <dt>Dynamic win probability (M08)</dt>
                <dd>
                  M08 {monitor.m08_dynamic_win.status} ({monitor.m08_dynamic_win.serving_admission} · {monitor.m08_dynamic_win.reason_code})
                </dd>
              </div>
              <div>
                <dt>Perspective</dt>
                <dd>
                  {monitor.perspective.kind}
                  {monitor.perspective.team_id ? ` (${monitor.perspective.team_id})` : ""}
                </dd>
              </div>
              <div>
                <dt>Redacted observer fields</dt>
                <dd>
                  {(monitor.redacted_observer_fields?.length ?? 0) > 0
                    ? monitor.redacted_observer_fields?.join(", ")
                    : "None (observer replay view)"}
                </dd>
              </div>
            </dl>
            <ul className="pm-limitations">
              {monitor.limitations.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          </details>

          <div className="pm-subsection">
            <div className="pm-subsection-head">
              <div>
                <h3>10 s overview timeline</h3>
                <p className="body-muted">
                  Downsampled every {monitor.overview_step_seconds} s ({monitor.overview_timeline.length} bins loaded).
                  Historical states are not current recommendations.
                </p>
              </div>
              <button
                type="button"
                className="button button-secondary"
                onClick={() => void handleLoadWindowDetail()}
                disabled={detailLoading}
                data-testid="load-2s-detail"
              >
                {detailLoading
                  ? "Loading 2 s detail…"
                  : `Load 2 s window detail (${formatClock(monitor.recommended_detail_start_seconds)}–${formatClock(monitor.recommended_detail_end_seconds)})`}
              </button>
            </div>

            <div className="pm-table-scroll" tabIndex={0}>
              <table className="pm-table">
                <thead>
                  <tr>
                    <th>Clock</th>
                    <th>Historical window</th>
                    <th>Drake</th>
                    <th>Allies River / Pit</th>
                    <th>Enemy River</th>
                    <th>Control Wards</th>
                    <th>Grubs (Ally / Opp)</th>
                    <th>Ults</th>
                  </tr>
                </thead>
                <tbody>
                  {displayedOverviewBins.map((bin) => (
                    <tr
                      key={bin.seconds}
                      className={bin.seconds === monitor.as_of_seconds ? "is-selected" : ""}
                    >
                      <td>
                        {mode === "replay" ? (
                          <button
                            type="button"
                            className="pm-preset-btn"
                            onClick={() => setInspectSeconds(bin.seconds)}
                          >
                            {formatClock(bin.seconds)}
                          </button>
                        ) : (
                          formatClock(bin.seconds)
                        )}
                      </td>
                      <td>
                        <span className={`pm-pill ${windowTone(bin.window_status)}`}>
                          {bin.window_status}
                        </span>
                      </td>
                      <td>
                        {bin.drake_alive === true
                          ? "Alive"
                          : bin.drake_respawn_seconds !== null && bin.drake_respawn_seconds !== undefined
                            ? `${Math.round(bin.drake_respawn_seconds)}s`
                            : "Unknown"}
                      </td>
                      <td>
                        {bin.allied_river_count === null ||
                        bin.allied_river_count === undefined ||
                        bin.allied_pit_count === null ||
                        bin.allied_pit_count === undefined
                          ? "Not observed"
                          : `${bin.allied_river_count} / ${bin.allied_pit_count}`}
                      </td>
                      <td>
                        {bin.enemy_river_count === null || bin.enemy_river_count === undefined
                          ? bin.allied_river_count === null || bin.allied_river_count === undefined
                            ? "Not observed"
                            : "Redacted"
                          : bin.enemy_river_count}
                      </td>
                      <td>{bin.control_wards_purchased}</td>
                      <td>
                        {bin.void_grubs_allied ?? "—"} / {bin.void_grubs_enemy ?? "—"}
                      </td>
                      <td>{bin.ultimate_casts_observed}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {detailError && (
              <p className="notice" role="alert">
                {detailError}
              </p>
            )}

            {detail && (
              <div className="pm-detail-box" data-testid="monitor-2s-detail">
                <div className="pm-subsection-head">
                  <strong>
                    On-demand 2 s spatial detail · {formatClock(detail.start_seconds)}–{formatClock(detail.end_seconds)} (showing {visibleDetailFrames.length} of {detail.frame_count} frames, max {detail.max_span_seconds} s)
                  </strong>
                  <div className="pm-header-meta">
                    {detail.frames.length > 16 && (
                      <button
                        type="button"
                        className="pm-preset-btn"
                        onClick={() => setShowAllDetailFrames((prev) => !prev)}
                        data-testid="toggle-all-2s-frames"
                      >
                        {showAllDetailFrames
                          ? "Show first 16 frames"
                          : `Show all ${detail.frames.length} frames`}
                      </button>
                    )}
                    <span className="pm-pill pm-pill-info">{detail.visibility_basis}</span>
                  </div>
                </div>
                <div className="pm-table-scroll" tabIndex={0}>
                  <table className="pm-table">
                    <thead>
                      <tr>
                        <th>Clock</th>
                        <th>Allies in river / pit (x, y)</th>
                        <th>Enemies</th>
                        <th>Drake NPC</th>
                        <th>Status / Gap</th>
                      </tr>
                    </thead>
                    <tbody>
                      {visibleDetailFrames.map((frame) => {
                        const allies = frame.players.filter((p) => p.team_side === "ALLY");
                        const enemies = frame.players.filter((p) => p.team_side === "ENEMY");
                        const isGap = frame.reason === "NO_PLAYER_OBSERVATION_IN_BIN" || frame.players.length === 0;
                        const allyText = isGap
                          ? "Not observed"
                          : allies
                              .filter((p) => p.sector === "BOT_RIVER" || p.sector === "TOP_RIVER" || p.pit_proximity)
                              .map((p) => `${p.player_label}(${p.x ?? "?"},${p.y ?? "?"})`)
                              .join(", ") || `${allies.length} tracked`;
                        const enemyText = isGap
                          ? "Not observed"
                          : enemies.some((p) => p.redaction_status === "OBSERVER_ONLY_REDACTED")
                            ? "OBSERVER_ONLY_REDACTED"
                            : `${enemies.filter((p) => p.sector === "BOT_RIVER" || p.sector === "TOP_RIVER").length} in river`;
                        const drake = frame.npcs.find((n) => n.npc_id.toLowerCase().includes("drake"));
                        const drakeText = !drake
                          ? "—"
                          : drake.redaction_status === "OBSERVER_ONLY_REDACTED"
                            ? "OBSERVER_ONLY_REDACTED"
                            : drake.alive
                              ? "Alive"
                              : drake.respawn_seconds !== null && drake.respawn_seconds !== undefined
                                ? `Respawn ${Math.round(drake.respawn_seconds)}s`
                                : "Down";
                        return (
                          <tr key={frame.seconds}>
                            <td>{formatClock(frame.seconds)}</td>
                            <td>{allyText}</td>
                            <td>{enemyText}</td>
                            <td>{drakeText}</td>
                            <td>{frame.reason ?? "OK"}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>

          <div className="pm-subsection" data-testid="monitor-marks" id="monitor-recorded-marks" tabIndex={-1}>
            <div className="pm-subsection-head">
              <h3>Episode marks & late corrections</h3>
              <span className="pm-pill pm-pill-neutral">{marks.length} recorded</span>
            </div>
            {marks.length === 0 ? (
              <p className="body-muted">
                No monitor episode marks have been reached yet at {formatClock(monitor.as_of_seconds)}.
                Advance past 09:00 to inspect setup marks and corrections.
              </p>
            ) : (
              <div className="pm-marks-list">
                {marks.map((mark) => (
                  <article key={mark.mark_id} className="pm-mark-card" data-testid={`mark-${mark.mark_id}`}>
                    <div className="pm-header">
                      <div>
                        <strong>
                          {formatClock(mark.game_clock_seconds)} · {mark.mark_id}
                        </strong>
                        <p className="body-muted">{mark.consequence}</p>
                      </div>
                      <span className={`pm-pill ${windowTone(mark.original_evidence.window_status)}`}>
                        Original: {mark.original_evidence.window_status}
                      </span>
                    </div>
                    <div className="pm-mark-columns">
                      <div className="pm-mark-original" data-testid={`mark-original-${mark.mark_id}`}>
                        <strong>Original evidence (AS_KNOWN_THEN)</strong>
                        <p>{mark.original_evidence.summary}</p>
                        <p className="pm-mono">
                          Prereq: {mark.original_evidence.changed_prerequisite} ({mark.original_evidence.prerequisite_status}) · cursor {mark.original_evidence.source_cursor}
                        </p>
                      </div>
                      {mark.later_correction ? (
                        <div className="pm-mark-correction" data-testid={`mark-correction-${mark.mark_id}`}>
                          <strong>
                            Later correction received at {formatClock(mark.later_correction.arrived_at_seconds)}
                          </strong>
                          <p>{mark.later_correction.impact_summary}</p>
                          <p className="pm-mono">
                            {mark.later_correction.reason_code} · reverted {mark.later_correction.reverted_event_id} → {mark.later_correction.corrected_prerequisite_status}
                          </p>
                        </div>
                      ) : (
                        <div className="pm-mark-original">
                          <strong>Later corrections</strong>
                          <p>
                            None disclosed at {formatClock(monitor.as_of_seconds)}
                            {!includeCorrection && mode === "replay"
                              ? " (toggle 'Show later corrections' to inspect retrospective reversals)."
                              : "."}
                          </p>
                        </div>
                      )}
                    </div>
                  </article>
                ))}
              </div>
            )}
          </div>
        </>
      )}
    </section>
  );
}
