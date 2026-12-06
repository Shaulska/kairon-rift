import { useEffect, useState } from "react";
import type { DraftRangeResponse, FlexPickMarginal } from "../../contracts/generated/http";
import type { WorkspaceSnapshot } from "./types";
import { ChampionPortrait } from "./Champion";
import { Icon } from "./Icons";
import { api } from "./api";
import "./draft-range.css";

interface DraftRangePanelProps {
  state: WorkspaceSnapshot;
  selectedChampionId: string | null;
  onPreviewCandidate: (championId: string) => void;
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

function flexPickSummary(pick: FlexPickMarginal): string {
  if (pick.status === "RESOLVED" && pick.resolved_role) {
    return `${pick.resolved_role} (${pick.basis})`;
  }
  const entries = Object.entries(pick.role_marginals)
    .filter(([, prob]) => typeof prob === "number" && prob > 0.01)
    .sort((a, b) => (b[1] ?? 0) - (a[1] ?? 0))
    .slice(0, 3);
  if (!entries.length) {
    return "UNKNOWN (no prior)";
  }
  const dist = entries.map(([role, prob]) => `${role} ${Math.round((prob ?? 0) * 100)}%`).join(" · ");
  return `${pick.status} · ${dist}`;
}

export function DraftRangePanel({
  state,
  selectedChampionId,
  onPreviewCandidate,
}: DraftRangePanelProps) {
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

  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    setLoading(true);
    setError(null);
    api
      .draftRange(workspaceId, topK, controller.signal)
      .then((response) => {
        if (!active || controller.signal.aborted) return;
        setData(response);
        setLoading(false);
      })
      .catch((err: unknown) => {
        if (!active || controller.signal.aborted) return;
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
  }, [workspaceId, branchId, gameNo, draftVersion, contextId, topK, attempt]);

  return (
    <section
      className="dw-panel dr-panel"
      aria-label="Opponent Draft Range (Shadow · M02_L2_cond)"
      data-testid="draft-range-panel"
    >
      <div className="dr-head">
        <div className="dr-head-copy">
          <p className="dw-eyebrow">Stage 3 Shadow Draft Range · M02_L2_cond</p>
          <h2>Opponent Draft Range (Shadow · M02_L2_cond)</h2>
          <p>
            {data
              ? data.status === "ACTIVE_TURN" && data.acting_team_name && data.action_kind
                ? `Map ${data.game_no} · Turn ${data.turn} · ${data.acting_team_name} ${data.action_kind} (${data.phase}) · Legal pool |C_i| = ${data.legal_pool_size}`
                : data.status === "PRIORITY_UNRESOLVED"
                  ? `Map ${data.game_no} · Draft priority unresolved · Legal pool |C_i| = ${data.legal_pool_size}`
                  : `Map ${data.game_no} · Draft complete · Legal pool |C_i| = ${data.legal_pool_size}`
              : "Loading shadow draft-range distribution over the server-validated legal pool…"}
          </p>
        </div>
        <div className="dr-controls">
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

      {data && (
        <div className="dr-pills" aria-label="Shadow governance and pool provenance">
          <span className="dr-pill dr-pill-shadow" data-testid="dr-admission-badge">
            Shadow · Model Not Admitted
          </span>
          <span className="dr-pill dr-pill-pool" data-testid="dr-pool-basis-pill">
            {poolBasisLabel(data)}
          </span>
          <span className="dr-pill dr-pill-source" data-testid="dr-source-pill">
            {data.source_mode === "SYNTHETIC_FIXTURE"
              ? "SYNTHETIC FIXTURE"
              : "LOCAL GRID ARCHIVE"}
          </span>
        </div>
      )}

      {error && (
        <div className="dw-message" data-blocked="true" role="alert">
          {error}
        </div>
      )}

      {data && (
        <div className="dr-body">
          <div className="dr-block" aria-label="Ranked shadow candidates">
            <div className="dr-block-head">
              <h3>Shadow Candidates (Top {data.top_k})</h3>
              <span className="dr-meta">
                |C_i| = {data.legal_pool_size}
                {data.probability_sum !== null
                  ? ` · Σp = ${(data.probability_sum * 100).toFixed(1)}%`
                  : ""}
              </span>
            </div>

            {data.status === "ACTIVE_TURN" && data.candidates.length > 0 ? (
              <>
                <p className="dr-hint">
                  Click any candidate to preview it in Candidate preview. Coach
                  retains manual confirmation; nothing auto-picks or auto-locks.
                </p>
                <ol className="dr-candidates" data-testid="dr-candidates-list">
                  {data.candidates.map((cand) => {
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
                          <ChampionPortrait
                            name={cand.champion_name}
                            imagePath={cand.riot_catalog_image_url}
                            fallbackLabel={data.synthetic ? "Fictional" : "Portrait unavailable"}
                            compact
                          />
                          <span className="dr-cand-copy">
                            <span className="dr-cand-name">
                              {cand.champion_name}{" "}
                              <span className="dr-cand-id">{cand.champion_id}</span>
                            </span>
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
                {data.other_mass !== null && (
                  <div className="dr-other" data-testid="dr-other-mass">
                    <div className="dr-other-copy">
                      <span className="dr-other-label">
                        Other ({data.other_count} remaining legal champions)
                      </span>
                      <span className="dr-bar-track" aria-hidden="true">
                        <span
                          className="dr-bar-fill dr-bar-fill-other"
                          style={{
                            width: `${Math.max(0, Math.min(100, data.other_mass * 100))}%`,
                          }}
                        />
                      </span>
                    </div>
                    <span className="dr-prob">{formatPct(data.other_mass)}</span>
                  </div>
                )}
              </>
            ) : (
              <p className="dr-hint">
                {data.status === "PRIORITY_UNRESOLVED"
                  ? "Shadow turn distribution pauses until first-pick priority is confirmed."
                  : "All draft actions on this map are confirmed. Advance to the next map to see updated Fearless depletion."}
              </p>
            )}
          </div>

          <div className="dr-right">
            <div className="dr-block" aria-label="5! Flex Role Ambiguity">
              <div className="dr-block-head">
                <h3>5! Flex Role Ambiguity</h3>
                <span className="dr-meta">Exact role-assignment marginals</span>
              </div>
              <div className="dr-flex-teams" data-testid="dr-flex-strip">
                {data.flex_by_team.map((team) => (
                  <div key={team.team_id} className="dr-flex-team">
                    <div className="dr-flex-team-head">
                      <span className="dr-flex-team-title">
                        {team.team_name} · {team.side}
                      </span>
                      <span className={flexStatusPillClass(team.status)}>
                        {team.status}
                      </span>
                    </div>
                    <div className="dr-meta">
                      Entropy {team.entropy_bits.toFixed(2)} bits · Unassigned mass{" "}
                      {formatPct(team.unassigned_mass)}
                    </div>
                    {team.picks.length === 0 ? (
                      <p className="dr-hint">No confirmed picks yet.</p>
                    ) : (
                      <ul className="dr-flex-picks">
                        {team.picks.map((pick) => (
                          <li key={pick.champion_id} className="dr-flex-pick">
                            <span className="dr-flex-pick-name">
                              {pick.champion_name} ({pick.champion_id})
                            </span>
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
                Map Win Forecast: Unavailable ({data.m01_map_win.serving_admission})
              </p>
              <p className="dr-m01-detail">
                Status: {data.m01_map_win.status} · Reason:{" "}
                {data.m01_map_win.reason_code} · Estimate: null
              </p>
            </div>
          </div>
        </div>
      )}

      {data && (
        <details className="dw-details">
          <summary>Shadow provenance &amp; limitations</summary>
          <dl className="dr-prov-dl">
            <dt>Model</dt>
            <dd>{data.model_id} ({data.shadow_status})</dd>
            <dt>Serving admission</dt>
            <dd>{data.serving_admission}</dd>
            <dt>AS_KNOWN_THEN</dt>
            <dd>
              as_of {data.as_of} · +{data.embargo_hours}h embargo cutoff{" "}
              {data.effective_release_cutoff}
            </dd>
            <dt>Weights digest</dt>
            <dd>{data.model_weights_sha256}</dd>
            <dt>Context hash</dt>
            <dd>{data.context_hash}</dd>
          </dl>
          <ul className="dr-limits">
            {data.limitations.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}
