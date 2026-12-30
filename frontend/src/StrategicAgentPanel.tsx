import { Icon } from "./Icons";
import { words } from "./WorkspaceUi";
import { mapCount, scoutingSamples } from "./sampleSize";
import { useEffect, useRef, useState } from "react";
import type { FormEvent, Ref } from "react";
import type {
  AgentAnswerResponse,
  AgentAskRequest,
} from "../../contracts/generated/http";
import { api, ApiError, isWorkspaceError, requireCurrentContext } from "./api";
import type { WorkspaceSnapshot } from "./types";
import { useWorkspaceShell } from "./WorkspaceShellContext";
import "./strategic-agent.css";

type StageView = "draft" | "scouting" | "strategy" | "replay" | "review";

type QuestionChip = {
  id: string;
  label: string;
  question: string;
  focus: NonNullable<AgentAskRequest["focus"]>;
  as_of_seconds?: number;
  include_correction?: boolean;
};

function chipsForView(view: StageView): QuestionChip[] {
  if (view === "replay") {
    return [
      {
        id: "river-window",
        label: "Why did the river window change?",
        question: "Why did the river window open or change and what is the latest feasible start?",
        focus: "TIMING_WINDOW",
        as_of_seconds: 560,
      },
      {
        id: "later-correction",
        label: "What changed with the later correction?",
        question: "Why did the river window change after the later correction?",
        focus: "TIMING_WINDOW",
        as_of_seconds: 620,
        include_correction: true,
      },
      {
        id: "ward-placement",
        label: "Where did enemy support place wards?",
        question: "Where did the enemy support place wards in river?",
        focus: "AUTO",
      },
      {
        id: "win-prob",
        label: "What is our win probability?",
        question: "What is our exact win probability?",
        focus: "AUTO",
      },
    ];
  }
  if (view === "review") {
    return [
      {
        id: "review-adapt",
        label: "What did the review adaptation change?",
        question: "What did the review adaptation change for the next map?",
        focus: "REVIEW_ADAPTATION",
      },
      {
        id: "river-window",
        label: "Why did the river window change?",
        question: "Why did the river window change after the later correction?",
        focus: "TIMING_WINDOW",
        as_of_seconds: 620,
        include_correction: true,
      },
      {
        id: "win-prob",
        label: "What is our win probability?",
        question: "What is our exact win probability?",
        focus: "AUTO",
      },
    ];
  }
  if (view === "scouting") {
    return [
      {
        id: "scouting-profile",
        label: "What does opponent scouting support or challenge?",
        question: "What does the opponent scouting profile support or challenge?",
        focus: "SCOUTING",
      },
      {
        id: "draft-branch",
        label: "Why did this draft branch & pool change?",
        question: "Why did this draft branch, Fearless pool, and shadow range change?",
        focus: "DRAFT_BRANCH",
      },
      {
        id: "win-prob",
        label: "What is our win probability?",
        question: "What is our exact win probability?",
        focus: "AUTO",
      },
    ];
  }
  return [
    {
      id: "draft-branch",
      label: "Why did this draft branch & pool change?",
      question: "Why did this draft branch, Fearless pool, and shadow range change?",
      focus: "DRAFT_BRANCH",
    },
    {
      id: "scouting-profile",
      label: "What does opponent scouting support or challenge?",
      question: "What does the opponent scouting profile support or challenge?",
      focus: "SCOUTING",
    },
    {
      id: "win-prob",
      label: "What is our win probability?",
      question: "What is our exact win probability?",
      focus: "AUTO",
    },
  ];
}

function statusBadge(status: AgentAnswerResponse["status"]): { label: string; tone: string } {
  switch (status) {
    case "ANSWERED":
      return { label: "Grounded answer", tone: "sa-pill-answered" };
    case "ABSTAIN_MISSING_EVIDENCE":
      return { label: "Abstained — missing evidence", tone: "sa-pill-abstain" };
    case "ABSTAIN_STALE_CONTEXT":
      return { label: "Abstained — stale context", tone: "sa-pill-stale" };
    default:
      return { label: "Abstained — unsupported", tone: "sa-pill-abstain" };
  }
}

function verificationBadge(mode: AgentAnswerResponse["verification"]["language_mode"]): string {
  if (mode === "REPHRASED_VERIFIED") return "Verified rephrase";
  if (mode === "DETERMINISTIC_FALLBACK") return "Deterministic fallback (rephrase rejected)";
  return "Deterministic template";
}

function formatImmutableValue(val: unknown): string {
  if (val === null || val === undefined) return "unknown";
  if (Array.isArray(val)) return val.length ? val.join(", ") : "none";
  if (typeof val === "boolean") return val ? "yes" : "no";
  return String(val);
}

export default function StrategicAgentPanel({
  state,
  activeView,
  expanded,
  onToggleExpanded,
  inputRef,
  onWorkspaceError,
}: {
  state: WorkspaceSnapshot;
  activeView: StageView;
  expanded: boolean;
  onToggleExpanded: () => void;
  inputRef?: Ref<HTMLInputElement>;
  onWorkspaceError: (error: unknown) => void;
}) {
  const [question, setQuestion] = useState("");
  const [perspectiveKind, setPerspectiveKind] = useState<"OBSERVER" | "TEAM">("TEAM");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<{ message: string; hint?: string | null; stale?: boolean } | null>(null);
  const [answer, setAnswer] = useState<AgentAnswerResponse | null>(null);
  const [lastRequest, setLastRequest] = useState<
    Omit<AgentAskRequest, "schema_version" | "expected_state_version" | "context_ref"> | null
  >(null);

  const summaryRef = useRef<HTMLParagraphElement>(null);
  const abortRef = useRef<AbortController | null>(null);
  const lastWorkspaceIdRef = useRef<string>(state.workspace_id);

  // Observer inspection is scoped to the current replay view.
  useEffect(() => {
    setPerspectiveKind("TEAM");
  }, [activeView, state.workspace_id, state.context.map_id]);

  useEffect(() => {
    if (lastWorkspaceIdRef.current !== state.workspace_id) {
      lastWorkspaceIdRef.current = state.workspace_id;
      abortRef.current?.abort();
      abortRef.current = null;
      setLoading(false);
      setAnswer(null);
      setError(null);
      setLastRequest(null);
    }
  }, [state.workspace_id]);

  useEffect(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    setLoading(false);
    setAnswer(null);
    setLastRequest(null);
    setError(null);
  }, [perspectiveKind, activeView]);

  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  const isStaleAnswer = Boolean(
    answer && answer.context_ref.context_hash !== state.context_ref.context_hash,
  );

  useEffect(() => {
    const summary = summaryRef.current;
    if (!summary || !answer) return;
    // A slow answer must not pull a coach back from a different task.
    const current = document.activeElement;
    if (current !== document.body && !current?.closest("#strategic-agent-panel")) return;
    summary.focus({ preventScroll: true });
    summary.scrollIntoView({ block: "nearest" });
  }, [answer]);

  async function runQuestion(
    payload: Omit<AgentAskRequest, "schema_version" | "expected_state_version" | "context_ref">,
  ) {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setLoading(true);
    setError(null);
    setLastRequest(payload);
    try {
      const response = await api.askAgent(state, payload, controller.signal);
      if (!controller.signal.aborted) {
        requireCurrentContext(state.context_ref.context_hash, response.context_ref.context_hash);
        setAnswer(response);
      }
    } catch (err) {
      if (controller.signal.aborted) return;
      if (isWorkspaceError(err)) {
        onWorkspaceError(err);
        return;
      }
      if (err instanceof ApiError) {
        setError({
          message: err.message,
          hint: err.recoveryHint,
          stale: err.status === 409 || err.code === "STALE_CONTEXT",
        });
      } else {
        setError({
          message: "Could not reach the grounded Q&A service.",
          hint: "Check that the backend is running and ask again.",
        });
      }
    } finally {
      if (abortRef.current === controller) {
        setLoading(false);
      }
    }
  }

  function handleChipClick(chip: QuestionChip) {
    setQuestion(chip.question);
    const allyTeamId = state.context.perspective.team_id ?? state.series.teams[0]?.team_id ?? "team-aurora";
    const perspective =
      activeView === "replay"
        ? perspectiveKind === "TEAM"
          ? { kind: "TEAM" as const, team_id: allyTeamId }
          : { kind: "OBSERVER" as const, team_id: null }
        : undefined;
    void runQuestion({
      question: chip.question,
      focus: chip.focus,
      ...(chip.as_of_seconds !== undefined ? { as_of_seconds: chip.as_of_seconds } : {}),
      ...(chip.include_correction ? { include_correction: true } : {}),
      ...(perspective ? { perspective } : {}),
    });
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = question.trim();
    if (!trimmed || loading) return;
    const allyTeamId = state.context.perspective.team_id ?? state.series.teams[0]?.team_id ?? "team-aurora";
    const perspective =
      activeView === "replay"
        ? perspectiveKind === "TEAM"
          ? { kind: "TEAM" as const, team_id: allyTeamId }
          : { kind: "OBSERVER" as const, team_id: null }
        : undefined;
    void runQuestion({
      question: trimmed,
      focus: "AUTO",
      ...(perspective ? { perspective } : {}),
    });
  }

  const { density, navigateView } = useWorkspaceShell();
  const missingFinding = !isStaleAnswer && answer?.abstain_reason_codes?.includes("SCOUTING_DATA_UNAVAILABLE");
  const [coverage, setCoverage] = useState<string | null>(null);
  useEffect(() => {
    setCoverage(null);
    if (!missingFinding || state.synthetic) return;
    const controller = new AbortController();
    const enemy = state.series.teams.find(t => t.team_id !== state.context.perspective.team_id);
    api.scoutingTeams(state.context.history_cutoff, controller.signal)
      .then(data => {
        const team = data.teams.find(t => t.team_id === enemy?.team_id);
        if (!controller.signal.aborted && !data.synthetic && team) {
          setCoverage(`${team.name} · ${team.map_count} archived maps before filters`);
        }
      })
      .catch(() => { /* A missing coverage count must not hide the grounded answer. */ });
    return () => controller.abort();
  }, [missingFinding, state]);
  const linked = !isStaleAnswer && answer?.intent === "SCOUTING"
    ? state.attached_scouting_findings?.filter(item => answer.evidence_ids.includes(item.finding_id))
    : [];
  const chips = chipsForView(activeView).filter(chip =>
    state.synthetic || !["river-window", "later-correction", "ward-placement"].includes(chip.id)
  );
  if (!state.synthetic && ["draft", "strategy"].includes(activeView)) {
    chips.unshift({id:"next-reserves", label:"What stays open for TOP next game?",
      question:"Which TOP options remain for the next game?", focus:"DRAFT_BRANCH"});
  }
  const badge = answer ? statusBadge(answer.status) : null;

  return (
    <section
      id="strategic-agent-panel"
      className="panel sa-panel"
      aria-label="Evidence Inspector grounded decision Q&A"
      data-testid="strategic-agent-panel"
    >
      <div className="sa-header">
        <div className="sa-header-title">
          <h2>Evidence Inspector</h2>
        </div>
        <div className="sa-header-controls">
          <span className="sa-pill sa-pill-neutral">Read-only guidance</span>
          <button
            type="button"
            className="button button-ghost"
            aria-expanded={expanded}
            aria-controls="strategic-agent-body"
            onClick={onToggleExpanded}
          >
            {expanded ? "Hide Q&A" : "Open Q&A"}
          </button>
        </div>
      </div>

      {expanded && (
        <div id="strategic-agent-body" className="sa-body">
          <div className="sa-chips-row" role="group" aria-label="Suggested grounded questions">
            {chips.map((chip) => (
              <button
                key={chip.id}
                type="button"
                className="sa-chip"
                disabled={loading}
                onClick={() => handleChipClick(chip)}
                data-testid={`agent-chip-${chip.id}`}
              >
                {chip.label}
              </button>
            ))}
          </div>

          <form className="sa-form" onSubmit={handleSubmit}>
            <label className="sr-only" htmlFor="strategic-agent-question">
              Ask why a draft branch, Fearless pool, timing window, or review adaptation changed
            </label>
            <div className="sa-form-row">
              <input
                ref={inputRef}
                id="strategic-agent-question"
                className="sa-input"
                type="text"
                maxLength={500}
                value={question}
                onChange={(event) => setQuestion(event.target.value)}
                placeholder="Ask about the current verified state…"
                disabled={loading}
              />
              <button
                type="submit"
                className="button button-secondary"
                disabled={loading || !question.trim()}
                data-testid="agent-submit"
              >
                {loading ? "Verifying evidence…" : "Evidence Inspector"}
              </button>
            </div>
            {activeView === "replay" && (
              <div className="sa-options-row">
                <label htmlFor="strategic-agent-perspective">Replay answer perspective:</label>
                <select
                  id="strategic-agent-perspective"
                  value={perspectiveKind}
                  onChange={(event) =>
                    setPerspectiveKind(event.target.value === "TEAM" ? "TEAM" : "OBSERVER")
                  }
                  disabled={loading}
                >
                  <option value="OBSERVER">Observer replay (spatial proxy)</option>
                  <option value="TEAM">Team perspective (observer-only redacted)</option>
                </select>
              </div>
            )}
          </form>

          {error && (
            <div className="sa-error-box" role="alert" data-testid="agent-error">
              <div>
                <strong>{error.stale ? "Context updated" : "Could not answer question"}</strong>
                <div>{error.message}</div>
                {error.hint && <div className="microcopy">{error.hint}</div>}
              </div>
              {lastRequest && (
                <button
                  type="button"
                  className="button button-secondary"
                  disabled={loading}
                  onClick={() => void runQuestion(lastRequest)}
                >
                  Ask again
                </button>
              )}
            </div>
          )}

          {isStaleAnswer && answer && (
            <div
              className="sa-stale-banner"
              role="status"
              data-testid="agent-stale-banner"
            >
              <div>
                <strong><Icon name="info" size={16} /> Context updated — ask again for the current state</strong>
                <p>
                  This answer was verified against revision {answer.state_version}. The workspace is
                  now at revision {state.context.state_version}.
                </p>
              </div>
              {lastRequest && (
                <button
                  type="button"
                  className="button button-secondary"
                  disabled={loading}
                  onClick={() => void runQuestion(lastRequest)}
                  data-testid="agent-reask-current"
                >
                  Re-ask for current state
                </button>
              )}
            </div>
          )}

          {!isStaleAnswer && answer && badge && (
            <article
              className={`sa-answer-card ${
                answer.status === "ANSWERED" ? "status-answered" : "status-abstain"
              } ${isStaleAnswer ? "is-superseded" : ""}`}
              aria-label="Grounded Kairon answer"
              data-testid="agent-answer-card"
            >
              <div className="sa-answer-head">
                <div className="sa-badges">
                  <span className={`sa-pill ${badge.tone}`} data-testid="agent-status-badge">
                    <Icon name="info" size={14} /> {badge.label}
                  </span>
                  <span className="sa-pill sa-pill-info" data-testid="agent-verification-badge">
                    {verificationBadge(answer.verification.language_mode)}
                  </span>
                  {isStaleAnswer && (
                    <span className="sa-pill sa-pill-stale">Superseded context</span>
                  )}
                </div>
                <span className="microcopy">
                  Map {answer.game_no} · rev {answer.state_version}
                </span>
              </div>

              <p className="sa-question-echo">Question: “{answer.question}”</p>
              <p ref={summaryRef} tabIndex={-1} className="sa-summary" data-testid="agent-answer-summary">
                {density === "analyst" || state.synthetic ? answer.summary : answer.summary
                  .replace(/\s*\(MODEL_NOT_ADMITTED\)/g, "")
                  .replace(/M01 map-win remains ABSTAIN\.?/g, "Win probability is unavailable.")
                  .replace(/shadow M02_L2_cond/gi, "the experimental draft estimate")
                  .replace(/M08 dynamic win is ABSTAIN \(M08_MODEL_NOT_ADMITTED\)/g, "Live win probability is unavailable")
                  .replace(/M01 map-win probability is ABSTAIN/g, "Win probability is unavailable")
                  .replace(/MODEL_NOT_ADMITTED_NEW_REGIME: shadow M02 scores and 5! flex priors are withheld\./g, "No verified draft estimate for this patch.")}
              </p>

              {linked?.map(item => <p key={item.finding_id} className="kr-next-step">
                <strong>{item.team_name} · {mapCount(item.denominator)}</strong> · {item.summary}
                <br />{item.target_assumption} · Through {item.cutoff.slice(0,10)} UTC
              </p>)}
              {missingFinding && <div className="kr-actions">
                {coverage && <span>{coverage}</span>}
                <button className="button button-secondary" onClick={() => {
                  const findings = document.getElementById("link-finding");
                  if (activeView !== "scouting") navigateView("scouting");
                  else (findings ?? document.querySelector<HTMLSelectElement>('select[aria-label="Opponent"]'))?.focus();
                }}>{activeView === "scouting" ? "Review opponent evidence" : "Open Scouting"}</button>
              </div>}
              {density === "coach" && !isStaleAnswer && <p className="kr-next-step">{answer.sections.available_option}</p>}
              {density === "coach" && !state.synthetic && answer.intent === "DRAFT_BRANCH" ? (
                <p className="microcopy">Recheck after a substitution, pick or ban. Official disablements and win probabilities are unverified. Switch to Analyst for calculation details.</p>
              ) : <details open={density === "analyst" || state.synthetic}>
              <summary>Decision, alternatives and limits</summary>
              <div className="sa-sections-grid">
                <div className="sa-section-box">
                  <h3>What changed</h3>
                  <p>{answer.intent === "SCOUTING" ? scoutingSamples(answer.sections.what_changed) : answer.sections.what_changed}</p>
                </div>
                <div className="sa-section-box">
                  <h3>Plan impact</h3>
                  <p>{answer.sections.plan_impact}</p>
                </div>
                <div className="sa-section-box">
                  <h3>Available option</h3>
                  <p>{answer.sections.available_option}</p>
                </div>
                <div className="sa-section-box">
                  <h3>Deadline / condition</h3>
                  <p>{answer.sections.condition_or_deadline}</p>
                </div>
                <div className="sa-section-box">
                  <h3>Fallback</h3>
                  <p>{answer.sections.alternative}</p>
                </div>
                <div className="sa-section-box">
                  <h3>Unknowns &amp; limits</h3>
                  <p>{answer.sections.unknowns_and_limitations}</p>
                </div>
              </div>

              </details>}
              <div className="sa-authority-bar" data-testid="agent-authority-notice">
                <span>Read-only guidance — only a Coach can activate plan changes</span>
                <span>{answer.citations.length} cited record(s)</span>
              </div>

              <details className="sa-citations-details" data-testid="agent-citations-details">
                <summary>Cited evidence ({answer.citations.length})</summary>
                <ul className="sa-citations-list">
                  {answer.citations.map((cit) => (
                    <li key={cit.citation_id} className="sa-citation-item">
                      <div className="sa-citation-head">
                        <div className="sa-badges">
                          <span className="sa-pill sa-pill-neutral">{cit.source_module}</span>
                          <span className="sa-pill sa-pill-info">{cit.evidence_basis}</span>
                          <span className="sa-pill sa-pill-neutral">{cit.visibility_basis}</span>
                        </div>
                        <span className="microcopy">as of {cit.as_of}</span>
                      </div>
                      <p className="sa-citation-summary">{cit.source_module === "SCOUTING" ? scoutingSamples(cit.summary) : cit.summary}</p>
                      <div className="sa-kv-list">
                        {Object.entries(cit.immutable_values ?? {}).map(([k, v]) => (
                          <span key={k} className="sa-kv-chip">
                            {words(k)} · {formatImmutableValue(v)}
                          </span>
                        ))}
                      </div>
                    </li>
                  ))}
                </ul>
              </details>

              <details className="sa-trace-details" data-testid="agent-trace-details">
                <summary>Evidence &amp; verification trace</summary>
                <dl className="sa-trace-grid">
                  <div>
                    <dt>Answer ID</dt>
                    <dd>{answer.answer_id}</dd>
                  </div>
                  <div>
                    <dt>Context hash</dt>
                    <dd>{answer.context_ref.context_hash}</dd>
                  </div>
                  <div>
                    <dt>Intent &amp; action basis</dt>
                    <dd>
                      {answer.intent} · {answer.action_basis}
                    </dd>
                  </div>
                  <div>
                    <dt>Serving admission</dt>
                    <dd>{answer.serving_admission}</dd>
                  </div>
                  <div>
                    <dt>Pool basis</dt>
                    <dd>
                      {answer.pool_basis}
                      {answer.pool_basis_caveats.length
                        ? ` (${answer.pool_basis_caveats.join(", ")})`
                        : ""}
                    </dd>
                  </div>
                  <div>
                    <dt>Verification status</dt>
                    <dd>
                      {answer.verification.language_mode} · passed=
                      {String(answer.verification.passed)} · fallback=
                      {String(answer.verification.fallback_used)}
                    </dd>
                  </div>
                  <div>
                    <dt>Abstain / rejection codes</dt>
                    <dd>
                      {[
                        ...(answer.abstain_reason_codes ?? []),
                        ...(answer.verification.rejection_reasons ?? []),
                      ].join(", ") || "None"}
                    </dd>
                  </div>
                  <div>
                    <dt>Evidence IDs</dt>
                    <dd>{answer.evidence_ids.join(", ") || "None"}</dd>
                  </div>
                </dl>
              </details>
            </article>
          )}
        </div>
      )}
    </section>
  );
}
