import { useEffect, useState, type FormEvent } from "react";
import type {
  AttachedScoutingFinding,
  AuthStatusResponse,
  RateWithBounds,
  ScoutingFindingCandidate,
  ScoutingProfileResponse,
  ScoutingTeamsResponse,
} from "../../contracts/generated/http";
import { api, ApiError } from "./api";
import type { WorkspaceSnapshot } from "./types";
import "./scouting.css";

type DecisionEffect = AttachedScoutingFinding["decision_effect"];

function pct(value: number | null | undefined): string {
  if (value == null) return "Not observed";
  return `${(value * 100).toFixed(1)}%`;
}

function interval(bounds: number[] | null | undefined): string {
  if (!bounds || bounds.length !== 2) return "Not estimable";
  return `[${(bounds[0] * 100).toFixed(1)}%, ${(bounds[1] * 100).toFixed(1)}%]`;
}

function seconds(value: number | null | undefined): string {
  if (value == null) return "Not observed";
  return `${value.toFixed(0)} s`;
}

function num(value: number | null | undefined, digits = 2): string {
  if (value == null) return "Not observed";
  return value.toFixed(digits);
}

function axisLabel(axis: AttachedScoutingFinding["axis"]): string {
  if (axis === "ROLE_POOL_BLIND") return "Role pool & blind picks";
  if (axis === "OBJECTIVE_TRADEOFF") return "0-10 min objectives";
  return "Early river-entry proxy";
}

function effectLabel(effect: DecisionEffect): string {
  if (effect === "CONFIRMS") return "Confirms";
  if (effect === "CHALLENGES") return "Challenges";
  return "Reopens";
}

function effectTone(effect: DecisionEffect): "positive" | "warning" | "neutral" {
  if (effect === "CONFIRMS") return "positive";
  if (effect === "CHALLENGES" || effect === "REOPENS") return "warning";
  return "neutral";
}

function RateSummary({ label, rate }: { label: string; rate: RateWithBounds }) {
  return (
    <div className="scouting-metric-box">
      <span className="scouting-metric-label">{label}</span>
      <span className="scouting-metric-value">{pct(rate.known_rate)}</span>
      <span className="scouting-metric-sub">
        {rate.yes}/{rate.known_denominator} known (n={rate.total_denominator}, unk={rate.unknown})
      </span>
      <span className="scouting-metric-sub">
        Wilson 95%: {interval(rate.wilson_95)}
      </span>
      <span className="scouting-metric-sub">
        Bounds: {interval(rate.censoring_bounds)}
      </span>
    </div>
  );
}

function FindingAttachCard({
  finding,
  profile,
  attached,
  canAttach,
  disabled,
  onAttach,
}: {
  finding: ScoutingFindingCandidate;
  profile: ScoutingProfileResponse;
  attached: AttachedScoutingFinding | undefined;
  canAttach: boolean;
  disabled: boolean;
  onAttach: (finding: AttachedScoutingFinding) => void;
}) {
  const [effect, setEffect] = useState<DecisionEffect>(
    attached?.decision_effect ?? "CHALLENGES",
  );
  const [assumption, setAssumption] = useState<string>(
    attached?.target_assumption ?? finding.suggested_assumption,
  );

  useEffect(() => {
    setEffect(attached?.decision_effect ?? "CHALLENGES");
    setAssumption(attached?.target_assumption ?? finding.suggested_assumption);
  }, [attached?.decision_effect, attached?.target_assumption, finding.finding_id, finding.suggested_assumption]);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleaned = assumption.trim();
    if (disabled || !canAttach || !cleaned) return;
    onAttach({
      finding_id: finding.finding_id,
      team_id: profile.team_id,
      team_name: profile.team_name,
      as_of: profile.as_of,
      cutoff: finding.cutoff,
      axis: finding.axis,
      evidence_basis: finding.evidence_basis,
      visibility: finding.visibility,
      source_mode: profile.source_mode,
      summary: finding.summary,
      target_assumption: cleaned,
      decision_effect: effect,
      denominator: finding.denominator,
      attached_at: null,
    });
  }

  return (
    <article className="scouting-finding" aria-label={finding.title}>
      <div className="scouting-card-head">
        <h3>{finding.title}</h3>
        <div className="scouting-badges">
          <span className={`badge badge-${finding.evidence_basis === "OBSERVER_SPATIAL_PROXY" ? "warning" : "neutral"}`}>
            {finding.evidence_basis}
          </span>
          {finding.visibility === "TEAM_VISION_UNKNOWN" && (
            <span className="badge badge-warning">TEAM_VISION_UNKNOWN</span>
          )}
          <span className="badge badge-muted">n={finding.denominator}</span>
          {attached && <span className="badge badge-positive">Attached</span>}
        </div>
      </div>
      <p>{finding.summary}</p>
      <p className="body-muted">{finding.caveat}</p>
      <form className="scouting-attach-form" onSubmit={submit}>
        <label className="scouting-control">
          Decision effect
          <select
            name="decision_effect"
            value={effect}
            disabled={disabled || !canAttach}
            onChange={(event) => setEffect(event.target.value as DecisionEffect)}
          >
            <option value="CONFIRMS">Confirms assumption</option>
            <option value="CHALLENGES">Challenges assumption</option>
            <option value="REOPENS">Reopens assumption</option>
          </select>
        </label>
        <label className="scouting-control">
          Plan assumption
          <input
            name="target_assumption"
            type="text"
            required
            maxLength={400}
            value={assumption}
            disabled={disabled || !canAttach}
            onChange={(event) => setAssumption(event.target.value)}
          />
        </label>
        <button
          type="submit"
          className="button button-secondary"
          disabled={disabled || !canAttach || !assumption.trim()}
        >
          {attached ? "Update plan assumption" : "Attach to plan assumption"}
        </button>
      </form>
    </article>
  );
}

export function ScoutingPanel({
  auth: _auth = null,
  state,
  disabled,
  canAttachScouting = true,
  onAttach,
  onStrategy,
  onAuthError,
}: {
  auth?: AuthStatusResponse | null;
  state: WorkspaceSnapshot;
  disabled: boolean;
  canAttachScouting?: boolean;
  onAttach: (finding: AttachedScoutingFinding) => void;
  onStrategy: () => void;
  onAuthError?: (error: unknown) => void;
}) {
  const [teamsData, setTeamsData] = useState<ScoutingTeamsResponse | null>(null);
  const [teamsError, setTeamsError] = useState<string | null>(null);
  const defaultAsOf = state.context.history_cutoff;
  const [teamId, setTeamId] = useState<string>("");
  const [asOfDate, setAsOfDate] = useState<string>(defaultAsOf.slice(0, 10));
  const [fromPatch, setFromPatch] = useState("");
  const [patch, setPatch] = useState<string>("");
  const [reloadNonce, setReloadNonce] = useState(0);

  const [profile, setProfile] = useState<ScoutingProfileResponse | null>(null);
  const [loadingProfile, setLoadingProfile] = useState(false);
  const [profileError, setProfileError] = useState<string | null>(null);

  const opponentTeamId = state.series.teams[1]?.team_id ?? "";

  // Start from the series' own cutoff. A later date is an explicit
  // comparison, not the source's most recent available snapshot by default.
  const effectiveAsOf =
    defaultAsOf && asOfDate === defaultAsOf.slice(0, 10)
      ? defaultAsOf
      : asOfDate
        ? `${asOfDate}T00:00:00Z`
        : "";

  // Fetch team counts and available patches strictly scoped to the active as_of cutoff.
  useEffect(() => {
    if (!effectiveAsOf) {
      setTeamId("");
      return;
    }
    const controller = new AbortController();
    setTeamsError(null);
    api
      .scoutingTeams(effectiveAsOf, controller.signal)
      .then((data) => {
        if (controller.signal.aborted) return;
        setTeamsData(data);
        const preferred =
          data.teams.find((t) => t.team_id === opponentTeamId)?.team_id ?? "";
        setTeamId((current) =>
          current && data.teams.some((t) => t.team_id === current) ? current : preferred,
        );
      })
      .catch((error) => {
        if (controller.signal.aborted) return;
        if (
          error instanceof ApiError &&
          (error.status === 401 || (error.status === 403 && error.code === "FORBIDDEN_TEAM"))
        ) {
          onAuthError?.(error);
        }
        setTeamsError(
          error instanceof ApiError
            ? error.message
            : "Could not load opponent scouting index.",
        );
      });
    return () => controller.abort();
  }, [effectiveAsOf, opponentTeamId, reloadNonce, onAuthError]);

  const selectedTeam = teamsData?.teams.find((t) => t.team_id === teamId) ?? null;

  useEffect(() => {
    if (!selectedTeam) return;
    if (patch && !selectedTeam.patches.includes(patch)) setPatch("");
    if (fromPatch && !selectedTeam.patches.includes(fromPatch)) setFromPatch("");
  }, [patch, fromPatch, selectedTeam]);

  useEffect(() => {
    if (!teamId || !effectiveAsOf) {
      setProfile(null);
      setLoadingProfile(false);
      return;
    }
    const controller = new AbortController();
    setProfile(null);
    setLoadingProfile(true);
    setProfileError(null);
    api
      .scoutingProfile(teamId, effectiveAsOf, patch || undefined, controller.signal, fromPatch || undefined)
      .then((data) => {
        if (!controller.signal.aborted) setProfile(data);
      })
      .catch((error) => {
        if (controller.signal.aborted) return;
        if (
          error instanceof ApiError &&
          (error.status === 401 || (error.status === 403 && error.code === "FORBIDDEN_TEAM"))
        ) {
          onAuthError?.(error);
        }
        setProfileError(
          error instanceof ApiError
            ? error.message
            : "Could not load opponent scouting profile.",
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoadingProfile(false);
      });
    return () => controller.abort();
  }, [teamId, effectiveAsOf, patch, fromPatch, reloadNonce, onAuthError]);

  const comparisonOnly = profile && (
    profile.team_id !== opponentTeamId || profile.source_mode !== "SYNTHETIC_FIXTURE" ||
    Date.parse(profile.as_of) > Date.parse(defaultAsOf) ||
    profile.regime.crosses_regime_reset_boundary
  );
  const canAttach = Boolean(
    profile && !comparisonOnly && canAttachScouting && !loadingProfile &&
    profile.team_id === teamId && profile.as_of === effectiveAsOf &&
    (state.stage === "DRAFT" || state.stage === "PLAN")
  );
  const attachedFindings = state.attached_scouting_findings ?? [];

  if (teamsError) {
    return (
      <section className="panel scouting-panel" aria-label="Opponent scouting">
        <h2>Opponent scouting unavailable</h2>
        <p role="alert">{teamsError}</p>
        <div>
          <button
            type="button"
            className="button button-secondary"
            onClick={() => setReloadNonce((n) => n + 1)}
          >
            Retry scouting index
          </button>
        </div>
      </section>
    );
  }

  if (!teamsData) {
    return (
      <section className="panel scouting-panel" aria-label="Opponent scouting">
        <div className="operation-status" role="status" aria-live="polite">
          <span className="loading-dot" />
          Loading opponent scouting store…
        </div>
      </section>
    );
  }

  return (
    <section className="panel scouting-panel" aria-label="Opponent scouting">
      <div className="scouting-header">
        <div>
          <p className="section-kicker">
            STAGE 2 · AS_KNOWN_THEN · {teamsData.embargo_hours}H RELEASE EMBARGO
          </p>
          <h2>Opponent preparation profile</h2>
          <p className="body-muted">
            Evaluate opponent role pools, blind-pick tendencies, and 0–10 min Dragon vs Void Grubs
            trade-offs before locking draft or activating a series plan.
          </p>
        </div>
        <div className="scouting-badges">
          <span className={`badge ${teamsData.synthetic ? "badge-warning" : "badge-neutral"}`}>
            {teamsData.source_mode === "LOCAL_GRID_ARCHIVE"
              ? "LOCAL GRID ARCHIVE"
              : "SYNTHETIC FIXTURE"}
          </span>
          <span className="badge badge-muted">{teamsData.model_admission}</span>
          {profile?.exclusions.sparse_support && (
            <span className="badge badge-warning">SPARSE SUPPORT</span>
          )}
        </div>
      </div>

      <div className="scouting-controls" role="region" aria-label="Scouting query controls">
        <label className="scouting-control">
          Opponent
          <select
            aria-label="Opponent"
            value={teamId}
            onChange={(event) => {
              setTeamId(event.target.value);
              setPatch("");
              setFromPatch("");
            }}
          >
            {!teamId && teamsData.teams.length > 0 && (
              <option value="">Opponent unavailable · select a comparison</option>
            )}
            {teamsData.teams.length === 0 ? (
              <option value="">No teams before cutoff</option>
            ) : (
              teamsData.teams.map((team) => (
                <option key={team.team_id} value={team.team_id}>
                  {team.name} ({team.map_count} maps)
                </option>
              ))
            )}
          </select>
        </label>
        <label className="scouting-control">
          As-of cutoff (UTC date)
          <input
            aria-label="As-of cutoff (UTC date)"
            type="date"
            value={asOfDate}
            onChange={(event) => setAsOfDate(event.target.value)}
          />
        </label>
        <label className="scouting-control">
          From patch
          <select aria-label="From patch" value={fromPatch} onChange={event => setFromPatch(event.target.value)}>
            <option value="">Active era default</option>
            {(selectedTeam?.patches ?? teamsData.patches).map(code => (
              <option key={code} value={code}>{code}</option>
            ))}
          </select>
        </label>
        <label className="scouting-control">
          Patch filter
          <select
            aria-label="Patch filter"
            value={patch}
            onChange={(event) => setPatch(event.target.value)}
          >
            <option value="">All matched patches</option>
            {(selectedTeam?.patches ?? teamsData.patches).map((patchCode) => (
              <option key={patchCode} value={patchCode}>
                Patch {patchCode}
              </option>
            ))}
          </select>
        </label>
      </div>

      {teamsData.teams.length === 0 && (
        <div className="scouting-caveat" role="status">
          No eligible teams or matches were released before this cutoff ({effectiveAsOf}).
        </div>
      )}

      {profileError && (
        <div className="notice" role="alert">
          <div>
            <strong>Profile could not be loaded</strong>
            <p>{profileError}</p>
          </div>
          <button
            type="button"
            className="button button-secondary"
            onClick={() => setReloadNonce((n) => n + 1)}
          >
            Retry
          </button>
        </div>
      )}

      {loadingProfile && (
        <div className="operation-status" role="status" aria-live="polite">
          <span className="loading-dot" />
          Computing point-in-time cohort…
        </div>
      )}

      {profile && (
        <>
          {comparisonOnly && (
            <div className="scouting-caveat" role="status">
              <strong>Comparison only.</strong> Plan assumptions require the current series opponent
              {" "}({state.series.teams[1]?.name}), a matching source and active patch era, and
              evidence available by {defaultAsOf}.
            </div>
          )}
          {profile.regime.warnings.length > 0 && (
            <div className="scouting-caveat regime-warning" role="status">
              {profile.regime.crosses_regime_reset_boundary ? (
                <strong>Earlier maps included in the search · CROSSES_REGIME_RESET_BOUNDARY</strong>
              ) : (
                <strong>Earlier maps excluded · PRE_RESET_ARCHIVAL</strong>
              )}
              <p>Reset at {profile.regime.active_reset_patch} · {profile.regime.active_era_maps} active maps ·{" "}
                {profile.regime.pre_reset_maps} archival maps included · {profile.regime.pre_reset_excluded_maps} archival maps excluded.</p>
              {profile.regime.crosses_regime_reset_boundary
                ? "Treat earlier tendencies as historical. Choose Active era default to isolate current play."
                : "Choose an earlier From patch to inspect historical play."}
            </div>
          )}
          <div className="scouting-strip" aria-label="Point-in-time cohort summary">
            <span>Team: {profile.team_name}</span>
            <span>From patch: {profile.regime.effective_from_patch ?? "All available"}</span>
            <span>As-of: {profile.as_of}</span>
            <span>Released before: {profile.effective_release_cutoff}</span>
            <span>
              Eligible: {profile.eligible_series_count} series · {profile.eligible_team_maps} maps
            </span>
            <span>
              Matched patches: {profile.matched_patches.length ? profile.matched_patches.join(", ") : "None"}
            </span>
          </div>

          {profile.exclusions.warnings.length > 0 && (
            <div className="scouting-caveat" role="status">
              {profile.exclusions.warnings.join(" · ")}
            </div>
          )}

          <div className="scouting-grid">
            <article className="scouting-card" aria-label="Role-resolved champion pools and blind picks">
              <div className="scouting-card-head">
                <h3>1. Role pools (P1) &amp; blind picks</h3>
                <span className="badge badge-neutral">{profile.role_pools.evidence_basis}</span>
              </div>
              <p className="body-muted">
                Completed-map role labels: {profile.role_pools.resolved_picks}/{profile.role_pools.total_picks} resolved
                {" · "}unresolved {profile.role_pools.unresolved_picks}
                {" · "}quarantined {profile.role_pools.quarantined_picks}.
              </p>
              <ul className="scouting-roles">
                {profile.role_pools.roles.map((entry) => (
                  <li key={entry.role} className="scouting-role-row">
                    <span className="scouting-role-tag">{entry.role}</span>
                    <span>
                      {entry.top_champions.length > 0
                        ? entry.top_champions
                            .map((c) => `${c.champion_name} (${c.count}, ${(c.share * 100).toFixed(0)}%)`)
                            .join(" · ")
                        : "No resolved picks in cohort"}
                    </span>
                  </li>
                ))}
              </ul>
              <div className="scouting-metrics">
                <div className="scouting-metric-box">
                  <span className="scouting-metric-label">Blind pick % (resolved at pick)</span>
                  <span className="scouting-metric-value">
                    {pct(profile.blind_picks.blind_rate_among_resolved)}
                  </span>
                  <span className="scouting-metric-sub">
                    {profile.blind_picks.blind_picks} blind / {profile.blind_picks.response_picks} response
                    {" "}({profile.blind_picks.resolved_at_pick}/{profile.blind_picks.total_draft_picks} resolved)
                  </span>
                  <span className="scouting-metric-sub">
                    Wilson 95%: {interval(profile.blind_picks.blind_wilson_95)}
                  </span>
                  <span className="scouting-metric-sub">
                    Flex ambiguous: {profile.blind_picks.flex_ambiguous} · Unknown: {profile.blind_picks.unknown_role}
                  </span>
                </div>
                <div className="scouting-metric-box">
                  <span className="scouting-metric-label">Draft bans</span>
                  <span className="scouting-metric-sub">
                    <strong>Team bans:</strong>{" "}
                    {profile.role_pools.top_team_bans.length
                      ? profile.role_pools.top_team_bans.map((b) => `${b.champion_name} (${b.count})`).join(", ")
                      : "None"}
                  </span>
                  <span className="scouting-metric-sub">
                    <strong>Bans against:</strong>{" "}
                    {profile.role_pools.top_bans_against.length
                      ? profile.role_pools.top_bans_against.map((b) => `${b.champion_name} (${b.count})`).join(", ")
                      : "None"}
                  </span>
                </div>
              </div>
            </article>

            <article className="scouting-card" aria-label="First Dragon and Void Grubs trade-off">
              <div className="scouting-card-head">
                <h3>2. 0–10 min Dragon × Void Grubs</h3>
                <span className="badge badge-neutral">{profile.objectives.evidence_basis}</span>
              </div>
              <p className="body-muted">
                Matched-patch non-team peer cohort at identical cutoff: {profile.objectives.matched_patch_peers.team_maps} peer team-maps.
              </p>
              <div className="scouting-metrics">
                <RateSummary label="Team First Dragon" rate={profile.objectives.team.first_dragon} />
                <RateSummary label="Peer First Dragon" rate={profile.objectives.matched_patch_peers.first_dragon} />
                <RateSummary label="Team Void Grubs" rate={profile.objectives.team.void_grub} />
                <RateSummary label="Peer Void Grubs" rate={profile.objectives.matched_patch_peers.void_grub} />
              </div>
              <div className="scouting-metrics">
                <RateSummary
                  label="Team P(Grubs | First Dragon YES)"
                  rate={profile.objectives.team.grub_given_first_dragon_yes}
                />
                <RateSummary
                  label="Team P(Grubs | First Dragon NO)"
                  rate={profile.objectives.team.grub_given_first_dragon_no}
                />
              </div>
              <p className="scouting-metric-sub">
                Joint observed: Both {profile.objectives.team.joint_counts.dragon_YES_grub_YES ?? 0}
                {" · "}FD only {profile.objectives.team.joint_counts.dragon_YES_grub_NO ?? 0}
                {" · "}Grubs only {profile.objectives.team.joint_counts.dragon_NO_grub_YES ?? 0}
                {" · "}Neither {profile.objectives.team.joint_counts.dragon_NO_grub_NO ?? 0}
              </p>
            </article>

            <article className="scouting-card scouting-card-wide" aria-label="Early river-entry proximity">
              <div className="scouting-card-head">
                <h3>3. Early river-entry proximity (240–600 s)</h3>
                <div className="scouting-badges">
                  <span className="badge badge-warning">{profile.spatial.evidence_basis}</span>
                  <span className="badge badge-warning">{profile.spatial.visibility}</span>
                </div>
              </div>
              <div className="scouting-caveat">{profile.spatial.caveat}</div>
              <div className="scouting-metrics">
                <div className="scouting-metric-box">
                  <span className="scouting-metric-label">
                    Team ({profile.spatial.team.observed_maps}/{profile.spatial.team.team_maps} maps observed)
                  </span>
                  <span className="scouting-metric-sub">
                    Bot river 2p median: <strong>{seconds(profile.spatial.team.bot_river_2p_median_sec)}</strong>{" "}
                    (n={profile.spatial.team.bot_river_2p_observed})
                  </span>
                  <span className="scouting-metric-sub">
                    Top river 2p median: <strong>{seconds(profile.spatial.team.top_river_2p_median_sec)}</strong>{" "}
                    (n={profile.spatial.team.top_river_2p_observed})
                  </span>
                  <span className="scouting-metric-sub">
                    Mean 300–360 s players: bot {num(profile.spatial.team.mean_bot_300_360)} · top{" "}
                    {num(profile.spatial.team.mean_top_300_360)}
                  </span>
                  <span className="scouting-metric-sub">
                    Mean 480–540 s players: bot {num(profile.spatial.team.mean_bot_480_540)} · top{" "}
                    {num(profile.spatial.team.mean_top_480_540)}
                  </span>
                </div>
                <div className="scouting-metric-box">
                  <span className="scouting-metric-label">
                    Matched-patch peers ({profile.spatial.matched_patch_peers.observed_maps}/{profile.spatial.matched_patch_peers.team_maps} maps observed)
                  </span>
                  <span className="scouting-metric-sub">
                    Bot river 2p median: <strong>{seconds(profile.spatial.matched_patch_peers.bot_river_2p_median_sec)}</strong>{" "}
                    (n={profile.spatial.matched_patch_peers.bot_river_2p_observed})
                  </span>
                  <span className="scouting-metric-sub">
                    Top river 2p median: <strong>{seconds(profile.spatial.matched_patch_peers.top_river_2p_median_sec)}</strong>{" "}
                    (n={profile.spatial.matched_patch_peers.top_river_2p_observed})
                  </span>
                  <span className="scouting-metric-sub">
                    Mean 300–360 s players: bot {num(profile.spatial.matched_patch_peers.mean_bot_300_360)} · top{" "}
                    {num(profile.spatial.matched_patch_peers.mean_top_300_360)}
                  </span>
                  <span className="scouting-metric-sub">
                    Mean 480–540 s players: bot {num(profile.spatial.matched_patch_peers.mean_bot_480_540)} · top{" "}
                    {num(profile.spatial.matched_patch_peers.mean_top_480_540)}
                  </span>
                </div>
              </div>
            </article>

            <article className="scouting-card scouting-card-wide" aria-label="Attach dated scouting findings to plan assumptions">
              <div className="scouting-card-head">
                <h3>4. Attach dated findings to series-plan assumptions</h3>
                <span className="badge badge-muted">Coach authority · never auto-activates</span>
              </div>
              <p className="body-muted">
                Attaching a finding records its cutoff, cohort denominator, and provenance on the active
                workspace plan assumptions. Activating a plan remains a separate coach command.
              </p>
              {!canAttach && (
                <div className="scouting-caveat">
                  {comparisonOnly
                    ? "Comparison evidence cannot be attached to this plan."
                    : !canAttachScouting
                      ? "Only a coach or analyst can attach evidence."
                      : state.stage !== "DRAFT" && state.stage !== "PLAN"
                        ? "Confirmed history is read-only. Attach evidence during draft or plan preparation."
                        : "Wait for the selected profile to load."}
                </div>
              )}
              {profile.decision_findings.length === 0 ? (
                <p className="body-muted">
                  No eligible maps exist before this cutoff; no scouting finding can be attached.
                </p>
              ) : (
                <div className="scouting-findings-list">
                  {profile.decision_findings.map((finding) => (
                    <FindingAttachCard
                      key={finding.finding_id}
                      finding={finding}
                      profile={profile}
                      attached={attachedFindings.find((item) => item.finding_id === finding.finding_id)}
                      canAttach={canAttach}
                      disabled={disabled}
                      onAttach={onAttach}
                    />
                  ))}
                </div>
              )}
            </article>
          </div>

          {attachedFindings.length > 0 && (
            <section className="scouting-card" aria-label="Attached scouting findings">
              <div className="scouting-card-head">
                <h3>Attached to current workspace ({attachedFindings.length})</h3>
                <button type="button" className="button button-secondary" onClick={onStrategy}>
                  Review in strategy plan
                </button>
              </div>
              <ul className="scouting-attached-list">
                {attachedFindings.map((item) => (
                  <li key={item.finding_id} className="scouting-attached-item">
                    <div className="scouting-card-head">
                      <strong>
                        {effectLabel(item.decision_effect)} · {item.target_assumption}
                      </strong>
                      <div className="scouting-badges">
                        <span className={`badge badge-${effectTone(item.decision_effect)}`}>
                          {item.decision_effect}
                        </span>
                        <span className="badge badge-muted">{item.evidence_basis}</span>
                        <span className="badge badge-muted">n={item.denominator}</span>
                      </div>
                    </div>
                    <p className="body-muted">
                      {item.team_name} · {axisLabel(item.axis)} · as of {item.as_of} · {item.summary}
                    </p>
                  </li>
                ))}
              </ul>
            </section>
          )}

          <details className="planning-details">
            <summary>
              Traceable episodes &amp; exclusions ({profile.episodes.length} shown · {profile.eligible_team_maps} total)
            </summary>
            <dl className="context-grid">
              <div>
                <dt>Missing patch maps</dt>
                <dd>{profile.exclusions.missing_patch_maps}</dd>
              </div>
              <div>
                <dt>Incomplete draft maps</dt>
                <dd>{profile.exclusions.incomplete_draft_maps}</dd>
              </div>
              <div>
                <dt>Invalid outcome maps</dt>
                <dd>{profile.exclusions.invalid_outcome_maps}</dd>
              </div>
              <div>
                <dt>Unknown First Dragon</dt>
                <dd>{profile.exclusions.unknown_first_dragon_maps}</dd>
              </div>
              <div>
                <dt>Unknown Void Grubs</dt>
                <dd>{profile.exclusions.unknown_void_grub_maps}</dd>
              </div>
              <div>
                <dt>Unresolved / quarantined P1 roles</dt>
                <dd>
                  {profile.exclusions.unresolved_role_picks} / {profile.exclusions.quarantined_role_picks}
                </dd>
              </div>
            </dl>
            {profile.episodes.length > 0 && (
              <>
                <p className="scouting-scroll-cue">Scroll horizontally to inspect all episode fields.</p>
                <div className="scouting-table-scroll">
                  <table className="scouting-episodes-table">
                    <thead>
                      <tr>
                        <th>Episode ref</th>
                        <th>Patch</th>
                        <th>Side</th>
                        <th>Released (UTC)</th>
                        <th>First Dragon</th>
                        <th>Void Grubs</th>
                        <th>Spatial bins</th>
                      </tr>
                    </thead>
                    <tbody>
                      {profile.episodes.map((ep) => (
                        <tr key={ep.episode_ref}>
                          <td>{ep.episode_ref}</td>
                          <td>{ep.patch ?? "UNKNOWN"}{ep.archival_status === "PRE_RESET_ARCHIVAL" && " · Archival"}</td>
                          <td>{ep.side}</td>
                          <td>{ep.released_at.slice(0, 10)}</td>
                          <td>{ep.first_dragon}</td>
                          <td>{ep.void_grub}</td>
                          <td>{ep.spatial_observed_bins ?? "Not observed"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </details>

          <details className="planning-details">
            <summary>Limitations &amp; evidence boundaries</summary>
            <ul>
              {profile.limitations.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          </details>
        </>
      )}
    </section>
  );
}
