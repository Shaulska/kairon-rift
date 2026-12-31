import { useEffect, useState } from "react";
import type { DraftRangeResponse, FlexPickMarginal } from "../../contracts/generated/http";
import type { WorkspaceSnapshot } from "./types";
import { RoleMark } from "./RoleMark";
import { ChampionChip, useChampionDisplay } from "./Champion";
import { Icon } from "./Icons";
import { api, isWorkspaceError, requireCurrentContext, type ApiError } from "./api";
import "./draft-range.css";

interface DraftRangePanelProps {
  state: WorkspaceSnapshot;
  busy: boolean;
  selectedChampionId: string | null;
  onPreviewCandidate: (championId: string) => void;
  onAuthError?: (error: ApiError) => void;
}

function formatPct(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

function poolBasisLabel(data: DraftRangeResponse): string {
  if (data.pool_basis === "OFFICIAL_VERIFIED") return "OFFICIAL_VERIFIED";
  const caveatText = data.pool_basis_caveats.includes("DISABLEMENTS_UNVERIFIED")
    ? "Disablements unverified"
    : data.pool_basis_caveats.join(", ");
  return caveatText ? `${data.pool_basis} · ${caveatText}` : data.pool_basis;
}

function flexStatusPillClass(status: "RESOLVED" | "FLEX_AMBIGUOUS" | "UNKNOWN"): string {
  if (status === "RESOLVED") return "dr-pill dr-pill-resolved";
  if (status === "FLEX_AMBIGUOUS") return "dr-pill dr-pill-ambiguous";
  return "dr-pill dr-pill-unknown";
}

function flexPickSummary(pick: FlexPickMarginal) {
  if (pick.status === "RESOLVED" && pick.resolved_role) {
    return <><RoleMark lane={pick.resolved_role} size={16} /> ({pick.basis})</>;
  }
  const entries = Object.entries(pick.role_marginals)
    .filter(([, prob]) => typeof prob === "number" && prob > 0.01)
    .sort((a, b) => (b[1] ?? 0) - (a[1] ?? 0))
    .slice(0, 3);
  if (!entries.length) {
    return "UNKNOWN (no prior)";
  }
  return (
    <>{pick.status} · {entries.map(([role, prob]) => (
      <span key={role} className="kr-role-pair">
        <RoleMark lane={role} size={16} /> {Math.round((prob ?? 0) * 100)}%
      </span>
    ))}</>
  );
}

export function DraftRangePanel({
  state,
  busy,
  selectedChampionId,
  onPreviewCandidate,
  onAuthError,
}: DraftRangePanelProps) {
  const { images, name } = useChampionDisplay(state);
  const [topK, setTopK] = useState<5 | 10>(5);
  const [attempt, setAttempt] = useState(0);
  const [data, setData] = useState<DraftRangeResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const workspaceId = state.workspace_id;
  const branchId = state.context.branch_id;
  const gameNo = state.series.game_no;
  const draftVersion = state.draft.draft_version;
  const contextId = state.context_ref.immutable_context_id;
  const contextHash = state.context_ref.context_hash;

  useEffect(() => {
    setLoading(true);
    setError(null);
    // The server may already hold this client's own next action; its reply would look like another session's change.
    if (busy) return;
    const controller = new AbortController();
    let active = true;
    api
      .draftRange(workspaceId, topK, controller.signal)
      .then((response) => {
        if (!active || controller.signal.aborted) return;
        requireCurrentContext(contextHash, response.context_hash);
        setData(response);
        setLoading(false);
      })
      .catch((err: unknown) => {
        if (!active || controller.signal.aborted) return;
        if (isWorkspaceError(err)) {
          onAuthError?.(err);
        }
        setData(null);
        setError(
          err instanceof Error
            ? err.message
            : "Could not load shadow draft range.",
        );
        setLoading(false);
      });
    return () => {
      active = false;
      controller.abort();
    };
  }, [workspaceId, branchId, gameNo, draftVersion, contextId, contextHash, topK, attempt, busy, onAuthError]);

  const currentData = data && data.context_hash === contextHash ? data : null;
  const publicHistory = currentData?.source_mode === "LEAGUEPEDIA_ARCHIVE";
  const withheld = currentData?.status === "REGIME_WITHHELD" ||
    (publicHistory && currentData.status === "ACTIVE_TURN");
  const priorsWithheld = currentData?.status === "REGIME_WITHHELD" ||
    (publicHistory && currentData.regime_admission_status !== "SAME_REGIME");

  return (
    <section
      className="dw-panel dr-panel"
      aria-label="Opponent Draft Range (Shadow)"
      data-testid="draft-range-panel"
    >
      <div className="dr-head">
        <div className="dr-head-copy">
          <p className="dw-eyebrow">Stage 3 · Shadow draft range</p>
          <h2>Opponent Draft Range (Shadow)</h2>
          <p>
            {currentData
              ? (withheld || currentData.status === "ACTIVE_TURN") && currentData.turn !== null && currentData.acting_team_name && currentData.action_kind
                ? `Map ${currentData.game_no} · Turn ${currentData.turn} · ${currentData.acting_team_name} ${currentData.action_kind} (${currentData.phase}) · Legal pool ${currentData.legal_pool_size}`
                : currentData.status === "EMPTY_LEGAL_POOL" && currentData.acting_team_name && currentData.action_kind
                  ? `Map ${currentData.game_no} · Turn ${currentData.turn} · ${currentData.acting_team_name} ${currentData.action_kind} · Legal pool exhausted (0 available)`
                  : currentData.status === "PRIORITY_UNRESOLVED" || (withheld && !state.draft.complete)
                    ? `Map ${currentData.game_no} · Draft priority unresolved · Legal pool ${currentData.legal_pool_size}`
                    : `Map ${currentData.game_no} · Draft complete · Legal pool ${currentData.legal_pool_size}`
              : error
                ? "Shadow draft range unavailable for the current turn; previous-turn candidates are withheld."
                : "Loading shadow draft-range distribution over the server-validated legal pool…"}
          </p>
        </div>
        <div className="dr-controls">
          {!withheld && (
            <div className="dr-topk" role="group" aria-label="Shadow candidates count">
              <button
                type="button"
                aria-pressed={topK === 5}
                onClick={() => setTopK(5)}
              >
                Top 5
              </button>
              <button
                type="button"
                aria-pressed={topK === 10}
                onClick={() => setTopK(10)}
              >
                Top 10
              </button>
            </div>
          )}
          <button
            type="button"
            className="dw-control"
            disabled={loading}
            onClick={() => setAttempt((v) => v + 1)}
          >
            <Icon name="refresh" size={14} />
            Refresh
          </button>
        </div>
      </div>

      {currentData && (
        <div className="dr-pills" aria-label="Shadow governance and pool provenance">
          <span className="dr-pill dr-pill-shadow" data-testid="dr-admission-badge">
            Shadow · Model Not Admitted
          </span>
          <span className="dr-pill dr-pill-pool" data-testid="dr-pool-basis-pill">
            {poolBasisLabel(currentData)}
          </span>
          <span className="dr-pill dr-pill-source" data-testid="dr-source-pill">
            {currentData.source_mode.replaceAll("_", " ")}
          </span>
        </div>
      )}

      {error && (
        <div className="dw-message" data-blocked="true" role="alert" data-testid="dr-unavailable-alert">
          {error} Stale prior-turn candidates are hidden until the current turn refreshes.
        </div>
      )}

      {currentData && (
        <div className="dr-body">
          <div className="dr-block" aria-label="Ranked shadow candidates">
            <div className="dr-block-head">
              <h3>{withheld ? "Shadow scores withheld" : `Shadow Candidates (Top ${currentData.top_k})`}</h3>
              <span className="dr-meta">
                Legal pool {currentData.legal_pool_size}
                {currentData.probability_sum !== null
                  ? ` · Mass check ${(currentData.probability_sum * 100).toFixed(1)}%`
                  : ""}
              </span>
            </div>

            {currentData.status === "REGIME_WITHHELD" ? (
              <div className="dw-message" data-blocked="true" role="status" data-testid="dr-regime-withheld">
                {currentData.regime_admission_status} · Draft scores and role priors are withheld for this patch.
                {" "}Use the legal pool for manual choices.
              </div>
            ) : publicHistory && currentData.status === "ACTIVE_TURN" ? (
              <p className="dr-hint" role="status">
                M02 has no validated Leaguepedia bundle. Check the descriptive B0 baseline in Lab.
              </p>
            ) : currentData.status === "ACTIVE_TURN" && currentData.candidates.length > 0 ? (
              <>
                <p className="dr-hint">
                  Click any candidate to preview it in Candidate preview. Coach
                  retains manual confirmation; nothing auto-picks or auto-locks.
                </p>
                <ol className="dr-candidates" data-testid="dr-candidates-list">
                  {currentData.candidates.map((cand) => {
                    const isSelected = selectedChampionId === cand.champion_id;
                    const pctWidth = Math.max(2, Math.min(100, cand.probability * 100));
                    return (
                      <li key={cand.champion_id}>
                        <button
                          type="button"
                          className="dr-candidate"
                          aria-pressed={isSelected}
                          data-champion-id={cand.champion_id}
                          onClick={() => onPreviewCandidate(cand.champion_id)}
                        >
                          <span className="dr-rank">#{cand.rank}</span>
                          <span className="dr-cand-copy">
                            <ChampionChip size="sm" name={name(cand.champion_id)}
                              imagePath={state.synthetic ? null : cand.riot_catalog_image_url ?? images[cand.champion_id]}
                              sublabel={cand.champion_id !== name(cand.champion_id) ? cand.champion_id : undefined} highlighted={isSelected} />
                            <span className="dr-bar-track" aria-hidden="true">
                              <span
                                className="dr-bar-fill"
                                style={{ width: `${pctWidth}%` }}
                              />
                            </span>
                          </span>
                          <span className="dr-prob">{formatPct(cand.probability)}</span>
                        </button>
                      </li>
                    );
                  })}
                </ol>
                {currentData.other_mass !== null && (
                  <div className="dr-other" data-testid="dr-other-mass">
                    <div className="dr-other-copy">
                      <span className="dr-other-label">
                        Other ({currentData.other_count} remaining legal champions)
                      </span>
                      <span className="dr-bar-track" aria-hidden="true">
                        <span
                          className="dr-bar-fill dr-bar-fill-other"
                          style={{
                            width: `${Math.max(0, Math.min(100, currentData.other_mass * 100))}%`,
                          }}
                        />
                      </span>
                    </div>
                    <span className="dr-prob">{formatPct(currentData.other_mass)}</span>
                  </div>
                )}
              </>
            ) : currentData.status === "EMPTY_LEGAL_POOL" ? (
              <div className="dw-message" data-blocked="true" role="alert" data-testid="dr-empty-pool-blocker">
                Legal champion pool exhausted (0 available champions) for Turn {currentData.turn}
                {currentData.acting_team_name && currentData.action_kind
                  ? ` (${currentData.acting_team_name} ${currentData.action_kind})`
                  : ""}
                . No shadow candidates can be scored or confirmed.
              </div>
            ) : (
              <p className="dr-hint">
                {currentData.status === "PRIORITY_UNRESOLVED"
                  ? "Shadow turn distribution pauses until first-pick priority is confirmed."
                  : "All draft actions on this map are confirmed. Advance to the next map to see updated Fearless depletion."}
              </p>
            )}
          </div>

          <div className="dr-right">
            <div className="dr-block" aria-label="5! Flex Role Ambiguity">
              <div className="dr-block-head">
                <h3>5! Flex Role Ambiguity</h3>
                <span className="dr-meta">{priorsWithheld ? "Role priors withheld" : "Exact role-assignment marginals"}</span>
              </div>
              <div className="dr-flex-teams" data-testid="dr-flex-strip">
                {currentData.flex_by_team.map((team) => (
                  <div key={team.team_id} className="dr-flex-team">
                    <div className="dr-flex-team-head">
                      <span className="dr-flex-team-title">
                        {team.team_name} · {team.side}
                      </span>
                      <span className={flexStatusPillClass(team.status)}>
                        {team.status}
                      </span>
                    </div>
                    {!priorsWithheld && (
                      <div className="dr-meta">
                        Entropy {team.entropy_bits.toFixed(2)} bits · Unassigned mass{" "}
                        {formatPct(team.unassigned_mass)}
                      </div>
                    )}
                    {team.picks.length === 0 ? (
                      <p className="dr-hint">No confirmed picks yet.</p>
                    ) : (
                      <ul className="dr-flex-picks">
                        {team.picks.map((pick) => (
                          <li key={pick.champion_id} className="dr-flex-pick">
                            <ChampionChip name={name(pick.champion_id)} size="sm"
                              imagePath={state.synthetic ? null : images[pick.champion_id]}
                              sublabel={pick.champion_id !== name(pick.champion_id) ? pick.champion_id : undefined} />
                            <span className="dr-flex-pick-detail">
                              {flexPickSummary(pick)}
                            </span>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                ))}
              </div>
            </div>

            <div
              className="dr-m01"
              role="note"
              aria-label="Map Win Forecast status"
              data-testid="dr-m01-abstention"
            >
              <p className="dr-m01-title">
                Map win probability is withheld until offline validation passes.
              </p>
              <p className="dr-m01-detail">
                {currentData.m01_map_win.serving_admission} · Estimate: null
              </p>
              <details className="dw-details">
                <summary>Forecast status</summary>
                Map Win Forecast: Unavailable ({currentData.m01_map_win.serving_admission}) ·{" "}
                {currentData.m01_map_win.status} · {currentData.m01_map_win.reason_code}
              </details>
            </div>
          </div>
        </div>
      )}

      {currentData && (
        <details className="dw-details" data-testid="dr-provenance-details">
          <summary>Shadow provenance &amp; limitations</summary>
          <dl className="dr-prov-dl">
            <dt>Model</dt>
            <dd>{currentData.model_id} ({currentData.shadow_status})</dd>
            <dt>Pool &amp; normalization</dt>
            <dd>
              |C_i| = {currentData.legal_pool_size}
              {currentData.probability_sum !== null
                ? ` · Σp = ${(currentData.probability_sum * 100).toFixed(1)}%`
                : ""}
            </dd>
            {withheld && <>
              <dt>Patch regime</dt>
              <dd>{currentData.status} · {currentData.regime_admission_status}</dd>
            </>}
            <dt>Serving admission</dt>
            <dd>{currentData.serving_admission}</dd>
            <dt>AS_KNOWN_THEN</dt>
            <dd>
              as_of {currentData.as_of} · +{currentData.embargo_hours}h embargo cutoff{" "}
              {currentData.effective_release_cutoff}
            </dd>
            <dt>Weights digest</dt>
            <dd>{currentData.model_weights_sha256 ?? "No matched bundle"}</dd>
            <dt>Context hash</dt>
            <dd>{currentData.context_hash}</dd>
          </dl>
          <ul className="dr-limits">
            {currentData.limitations.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}
