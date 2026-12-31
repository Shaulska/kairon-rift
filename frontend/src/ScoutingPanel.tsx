// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { useObjectiveClocks } from "./useObjectiveClocks";
import { ScoutingCatalog, ScoutingPortrait } from "./ScoutingPortrait";
import { WinRate } from "./WinRate";
import { mapCount, scoutingSamples, winRecord } from "./sampleSize";
import { RoleMark } from "./RoleMark";
import { useCopilotDirective, useWorkspaceShell } from "./WorkspaceShellContext";
import { useEffect, useMemo, useState, type FormEvent } from "react";
import type {
  AttachedScoutingFinding,
  AuthStatusResponse,
  ChampionFrequency,
  ChampionPriority,
  RateWithBounds,
  ScoutingFindingCandidate,
  ScoutingProfileResponse,
  ScoutingTeamsResponse,
  ScrimListResponse,
  SoloqSignalsResponse,
} from "../../contracts/generated/http";
import { api, ApiError, scrimsApi, soloqApi } from "./api";
import { KaironIcon } from "./components/icons";
import type { WorkspaceSnapshot } from "./types";
import { CoachEvidence } from "./CoachEvidence";
import "./scouting.css";

type DecisionEffect = AttachedScoutingFinding["decision_effect"];
type ScoutingTab = "overview" | "lvl1_wards" | "jungle_clear" | "support_flow";

function pct(value: number | null | undefined): string {
  if (value == null) return "Not observed";
  return `${(value * 100).toFixed(1)}%`;
}

function interval(bounds: number[] | null | undefined): string {
  if (!bounds || bounds.length !== 2) return "Not estimable";
  return pct(bounds[0]) + " – " + pct(bounds[1]);
}

function seconds(value: number | null | undefined): string {
  if (value == null) return "Not observed";
  return `${value.toFixed(0)} s`;
}

function clockMmSs(totalSec: number): string {
  const mins = Math.floor(totalSec / 60);
  const secs = totalSec % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

function num(value: number | null | undefined, digits = 2): string {
  if (value == null) return "Not observed";
  return value.toFixed(digits);
}

function axisLabel(axis: AttachedScoutingFinding["axis"]): string {
  if (axis === "ROLE_POOL_BLIND") return "Role pool & blind picks";
  if (axis === "OBJECTIVE_TRADEOFF") return "0-10 min objectives";
  if (axis === "SERIES_ADAPTATION") return "Series-game draft pattern";
  return "Early river-entry proxy";
}

function evidenceBasisLabel(basis: AttachedScoutingFinding["evidence_basis"]): string {
  if (basis === "OBSERVED_DRAFT") return "Recorded pro drafts";
  if (basis === "OBSERVED_OBJECTIVE") return "Observed objectives";
  return "Observer-only movement proxy";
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

function junglePhaseSummary(sec: number): { label: string; detail: string } {
  if (sec < 135) {
    return {
      label: "01:30–02:15 · Opening camp & leash commitment",
      detail: "Evaluates starting quadrant commitment before first river vision timers.",
    };
  }
  if (sec < 195) {
    return {
      label: "02:15–03:15 · 3-camp gank vs full-clear inflection",
      detail: "Compare early lane pressure with the time needed to reach the river.",
    };
  }
  return {
    label: "03:15–04:00 · First Scuttle & river-entry transition",
    detail: "Links opening clear tempo to first river convergence and 0–10 min Dragon / Void Grubs priority.",
  };
}

function ChampionCounts({ rows, view, maps }: {
  rows: (ChampionFrequency & Partial<ChampionPriority>)[];
  view: "game" | "role" | "stage" | "ban";
  maps?: number;
}) {
  return <span className={`scout-counts scout-counts-${view}`}>
    {rows.map(row => <span className="scout-pick" key={row.champion_name}>
      <ScoutingPortrait champion={row.champion_name} />
      <span className="scout-numbers">
        <strong>{row.count}{maps !== undefined && "/" + maps}</strong>
        {(view === "game" || view === "role") && <span>{Math.round(row.share * 100)}%</span>}
        {view === "game" && row.n_open != null && <>
          <span>{row.k_picked}/{row.n_open} when open</span>
          <span>{row.unknown_count} unknown</span>
        </>}
        {view === "stage" && row.count < 5 && <span>Low sample</span>}
      </span>
    </span>)}
  </span>;
}

function PoolRecord({ row }: {
  row: { champion_id: string; wins: number; games: number; wilson_95: number[]; sparse_support: boolean };
}) {
  return <div className="scout-record">
    <ScoutingPortrait champion={row.champion_id} />
    <div>
      {winRecord(row.wins, row.games)} · <span className="kr-rate-pair">Win rate <WinRate value={row.games > 0 ? row.wins / row.games : null} /></span>
      <div>95% range · {interval(row.wilson_95)}{row.sparse_support && " · Low sample"}</div>
    </div>
  </div>;
}

function RateSummary({ label, rate }: { label: string; rate: RateWithBounds }) {
  return (
    <div className="scouting-metric-box scouting-rate">
      <span className="scouting-metric-label">{label}</span>
      <span className="scouting-metric-value">{pct(rate.known_rate)}</span>
      <span className="scouting-metric-sub">
        {rate.known_denominator > 0
          ? <>{rate.yes} of {mapCount(rate.known_denominator)}{rate.unknown > 0 && " with known results"}</>
          : "No known results"}
        {rate.unknown > 0 && <span className="scouting-unknown">{rate.unknown} unknown ({rate.total_denominator} total)</span>}
      </span>
      <span className="scouting-metric-sub">95% range · {interval(rate.wilson_95)}</span>
      {rate.unknown > 0 && (
        <span className="scouting-metric-sub">Including unknowns · {interval(rate.censoring_bounds)}</span>
      )}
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
  const [effect, setEffect] = useState<DecisionEffect | "">(attached?.decision_effect ?? "");
  const initialAssumption = attached?.target_assumption ?? scoutingSamples(finding.suggested_assumption);
  const [assumption, setAssumption] = useState(initialAssumption);

  useEffect(() => {
    setEffect(attached?.decision_effect ?? "");
    setAssumption(initialAssumption);
  }, [attached?.decision_effect, finding.finding_id, initialAssumption]);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleaned = assumption.trim();
    if (disabled || !canAttach || !effect || !cleaned) return;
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
    <article id={"finding-" + finding.finding_id} className="scouting-finding" aria-label={finding.title}>
      <div className="scouting-card-head">
        <h3>{finding.title}</h3>
        <div className="scouting-badges">
          <span
            className={`badge badge-${finding.evidence_basis === "OBSERVER_SPATIAL_PROXY" ? "warning" : "neutral"}`}
          >
            {evidenceBasisLabel(finding.evidence_basis)}
          </span>
          {finding.visibility === "PUBLIC_DRAFT" && (
            <span className="badge badge-neutral">Public draft history</span>
          )}
          {finding.visibility === "TEAM_VISION_UNKNOWN" && (
            <span className="badge badge-warning">TEAM_VISION_UNKNOWN</span>
          )}
          <span className="badge badge-muted">{mapCount(finding.denominator)}</span>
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
            <option value="" disabled>Choose an effect</option>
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
          disabled={disabled || !canAttach || !effect || !assumption.trim()}
        >
          {attached ? "Update plan assumption" : "Attach to plan assumption"}
        </button>
      </form>
    </article>
  );
}

function RiftSchematic({
  profile,
  toBluePerspective,
}: {
  profile: ScoutingProfileResponse;
  toBluePerspective: boolean;
}) {
  const topLabelY = toBluePerspective ? 86 : 236;
  const botLabelY = toBluePerspective ? 236 : 86;
  const blueBasePos = toBluePerspective ? { x: 42, y: 278 } : { x: 278, y: 42 };
  const redBasePos = toBluePerspective ? { x: 278, y: 42 } : { x: 42, y: 278 };
  const grubPos = toBluePerspective ? { x: 108, y: 108 } : { x: 212, y: 212 };
  const dragonPos = toBluePerspective ? { x: 212, y: 212 } : { x: 108, y: 108 };

  return (
    <div className="kr-surface-z0 scouting-map-box">
      <span className="scouting-metric-label">Median time for two players to reach the river</span>
      <svg
        viewBox="0 0 320 320"
        className="scouting-rift-svg"
        role="img"
        aria-label={`Summoner's Rift river-entry schematic (${toBluePerspective ? "Blue-normalized perspective" : "Canonical orientation"})`}
      >
        <rect x="8" y="8" width="304" height="304" rx="16" className="rift-bg" />
        {/* Outer lanes + mid diagonal */}
        <path d="M 36 284 L 36 36 L 284 36" className="rift-lane" />
        <path d="M 36 284 L 284 284 L 284 36" className="rift-lane" />
        <path d="M 42 278 L 278 42" className="rift-lane" />
        {/* River diagonal */}
        <path d="M 44 44 L 276 276" className="rift-river" />

        {/* Bases */}
        <circle cx={blueBasePos.x} cy={blueBasePos.y} r="16" className="rift-base-blue" />
        <text x={blueBasePos.x} y={blueBasePos.y + 4} textAnchor="middle" className="rift-label">
          BLU
        </text>
        <circle cx={redBasePos.x} cy={redBasePos.y} r="16" className="rift-base-red" />
        <text x={redBasePos.x} y={redBasePos.y + 4} textAnchor="middle" className="rift-label">
          RED
        </text>

        {/* Top river / Grubs zone */}
        <circle cx={grubPos.x} cy={grubPos.y} r="28" className="rift-zone" />
        <text x={grubPos.x} y={grubPos.y - 4} textAnchor="middle" className="rift-zone-title">
          TOP RIVER
        </text>
        <text x={grubPos.x} y={grubPos.y + 11} textAnchor="middle" className="rift-zone-val">
          {seconds(profile.spatial.team.top_river_2p_median_sec)}
        </text>

        {/* Bot river / Dragon zone */}
        <circle cx={dragonPos.x} cy={dragonPos.y} r="28" className="rift-zone" />
        <text x={dragonPos.x} y={dragonPos.y - 4} textAnchor="middle" className="rift-zone-title">
          BOT RIVER
        </text>
        <text x={dragonPos.x} y={dragonPos.y + 11} textAnchor="middle" className="rift-zone-val">
          {seconds(profile.spatial.team.bot_river_2p_median_sec)}
        </text>

        {/* Perspective indicator */}
        <text x="160" y={topLabelY > botLabelY ? 26 : 302} textAnchor="middle" className="rift-caption">
          {toBluePerspective ? "PERSPECTIVE: MIRRORED TO BLUE" : "PERSPECTIVE: CANONICAL MAP"}
        </text>
      </svg>
    </div>
  );
}

export function ScoutingPanel({
  auth = null,
  state,
  disabled,
  canAttachScouting = true,
  onAttach,
  onStrategy,
  onCompare,
  onAuthError,
}: {
  auth?: AuthStatusResponse | null;
  state: WorkspaceSnapshot;
  disabled: boolean;
  canAttachScouting?: boolean;
  onAttach: (finding: AttachedScoutingFinding) => void;
  onStrategy: () => void;
  onCompare?: (champion: string) => void;
  onAuthError?: (error: unknown) => void;
}) {
  const { density } = useWorkspaceShell();
  const coaching = density === "coach" && !state.synthetic;
  const localTime = (value: string) => {
    const stamp = new Date(value);
    const local = stamp.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "long" });
    const utc = stamp.toISOString().slice(0, 16).replace("T", " ") + " UTC";
    return stamp.getTimezoneOffset() === 0 ? utc : local + " · " + utc;
  };
  const [activeTab, setActiveTab] = useState<ScoutingTab>("overview");
  const [toBluePerspective, setToBluePerspective] = useState(true);
  const clocks = useObjectiveClocks(state.context.patch_id);
  const [jungleSliceSec, setJungleSliceSec] = useState(195);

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

  const [scrimCohort, setScrimCohort] = useState<ScrimListResponse | null>(null);
  const [soloqCohort, setSoloqCohort] = useState<SoloqSignalsResponse | null>(null);

  const ourTeamId = state.context.perspective.team_id;
  const opponentTeam = state.series.teams.find((team) => team.team_id !== ourTeamId) ?? null;
  const opponentTeamId = opponentTeam?.team_id ?? "";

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
        const preferred = data.teams.find((t) => t.team_id === opponentTeamId)?.team_id ?? "";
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
        setTeamsError(error instanceof ApiError ? error.message : "Could not load opponent scouting index.");
      });
    return () => controller.abort();
  }, [effectiveAsOf, opponentTeamId, reloadNonce, onAuthError]);

  useCopilotDirective("scouting", directive => {
    const target = (directive.opponent ?? opponentTeam?.name)?.toLowerCase();
    const match = teamsData?.teams.find(t => [t.team_id, t.name].some(id => id.toLowerCase() === target));
    setTeamId(match?.team_id ?? "");
    setAsOfDate(defaultAsOf.slice(0, 10));
    setActiveTab("overview");
    setFromPatch("");
    setPatch(directive.patch ?? "");
    setTeamsError(match || !directive.opponent ? null : "No matching team at the series cutoff.");
  }, !!teamsData);

  const selectedTeam = teamsData?.teams.find((t) => t.team_id === teamId) ?? null;

  useEffect(() => {
    if (!selectedTeam) return;
    if (patch && !selectedTeam.patches.includes(patch)) setPatch("");
    if (fromPatch && !selectedTeam.patches.includes(fromPatch)) setFromPatch("");
  }, [patch, fromPatch, selectedTeam]);

  useEffect(() => {
    if (teamsData?.source_mode === "LEAGUEPEDIA_ARCHIVE") setActiveTab("overview");
  }, [teamsData?.source_mode]);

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
        setProfileError(error instanceof ApiError ? error.message : "Could not load opponent scouting profile.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoadingProfile(false);
      });
    return () => controller.abort();
  }, [teamId, effectiveAsOf, patch, fromPatch, reloadNonce, onAuthError]);

  // Auxiliary read-only reads for the separated Team Scrims & Pro SoloQ cohort columns.
  useEffect(() => {
    const controller = new AbortController();
    const params = new URLSearchParams();
    if (fromPatch) params.set("from_patch", fromPatch);
    if (auth) {
      scrimsApi
        .list(auth, params.toString(), controller.signal)
        .then((res) => {
          if (!controller.signal.aborted) setScrimCohort(res);
        })
        .catch(() => {
          if (!controller.signal.aborted) setScrimCohort(null);
        });
    } else {
      setScrimCohort(null);
    }

    const soloqParams = new URLSearchParams({ limit: "8" });
    if (selectedTeam?.name || teamId) soloqParams.set("team_id", selectedTeam?.name ?? teamId);
    if (fromPatch) soloqParams.set("from_patch", fromPatch);
    soloqApi
      .signals(soloqParams.toString(), controller.signal)
      .then((res) => {
        if (!controller.signal.aborted) setSoloqCohort(res);
      })
      .catch(() => {
        if (!controller.signal.aborted) setSoloqCohort(null);
      });

    return () => controller.abort();
  }, [auth, fromPatch, selectedTeam?.name, teamId]);

  const scrimPoolView = useMemo(() => {
    if (!scrimCohort || scrimCohort.team_required) {
      return { scopedToOpponent: false, count: 0, picks: [] as Array<{ champion_id: string; games: number; wins: number; wilson_95: number[]; sparse_support: boolean }> };
    }
    const targetName = (profile?.team_name ?? selectedTeam?.name ?? "").trim().toLowerCase();
    const matching = targetName
      ? scrimCohort.scrims.filter((s) => s.opponent_label.trim().toLowerCase().includes(targetName))
      : [];
    if (matching.length > 0) {
      const counts = new Map<string, { games: number; wins: number }>();
      for (const s of matching) {
        for (const p of s.ally_picks) {
          const entry = counts.get(p.champion_id) ?? { games: 0, wins: 0 };
          entry.games += 1;
          entry.wins += s.outcome === "WIN" ? 1 : 0;
          counts.set(p.champion_id, entry);
        }
      }
      const rows = [...counts.entries()]
        .sort((a, b) => b[1].games - a[1].games || a[0].localeCompare(b[0]))
        .slice(0, 8)
        .map(([cid, st]) => {
          const z = 1.959963984540054;
          const p = st.wins / st.games;
          const center = st.wins + (z * z) / 2;
          const margin = z * Math.sqrt(st.games * p * (1 - p) + (z * z) / 4);
          return {
            champion_id: cid,
            games: st.games,
            wins: st.wins,
            wilson_95: [Math.max(0, (center - margin) / (st.games + z * z)), Math.min(1, (center + margin) / (st.games + z * z))],
            sparse_support: st.games < 5,
          };
        });
      return { scopedToOpponent: true, count: matching.length, picks: rows };
    }
    return {
      scopedToOpponent: false,
      count: scrimCohort.scrims.length,
      picks: scrimCohort.champion_summary.slice(0, 8).map((c) => ({
        champion_id: c.champion_id,
        games: c.games,
        wins: c.wins,
        wilson_95: c.wilson_95,
        sparse_support: c.sparse_support,
      })),
    };
  }, [profile?.team_name, scrimCohort, selectedTeam?.name]);

  const comparisonOnly =
    profile &&
    (profile.team_id !== opponentTeamId ||
      Boolean(state.synthetic) !== (profile.source_mode === "SYNTHETIC_FIXTURE") ||
      Date.parse(profile.as_of) > Date.parse(defaultAsOf) ||
      profile.regime.crosses_regime_reset_boundary);
  const canAttach = Boolean(
    profile &&
      !comparisonOnly &&
      canAttachScouting &&
      !loadingProfile &&
      profile.team_id === teamId &&
      profile.as_of === effectiveAsOf &&
      (state.stage === "DRAFT" || state.stage === "PLAN"),
  );
  const attachedFindings = state.attached_scouting_findings ?? [];

  if (teamsError) {
    return (
      <section className="panel scouting-panel" aria-label="Scouting">
        <h2>Scouting unavailable</h2>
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
      <section className="panel scouting-panel" aria-label="Scouting">
        <div className="operation-status" role="status" aria-live="polite">
          <span className="loading-dot" />
          Loading opponent scouting store…
        </div>
      </section>
    );
  }

  if (coaching && teamsData.synthetic) {
    return <section className="panel scouting-panel" aria-label="Scouting">
      <h2>No match archive connected</h2>
      <p>There is no observed opponent history here. You can still compare legal picks and record staff observations in the match log.</p>
      <button type="button" className="button button-secondary" onClick={onStrategy}>Open Plan</button>
    </section>;
  }

  const junglePhase = junglePhaseSummary(jungleSliceSec);
  const tabOptions = [
    ["overview", "Overview & Pools"],
    ["lvl1_wards", "Early Game: Lvl 1 & Wards"],
    ["jungle_clear", "Early Game: Jungle Clear"],
    ["support_flow", "Early Game: Support Flow"],
  ] as const;
  const visibleTabs = teamsData.source_mode === "LEAGUEPEDIA_ARCHIVE" ? tabOptions.slice(0, 1) : tabOptions;

  return <ScoutingCatalog>
    <section className="panel scouting-panel" aria-label="Scouting">
      <div className="scouting-header">
        <div>
          <p className="section-kicker">
            G{state.series.game_no} · {state.series.teams.find(t => t.team_id === ourTeamId)?.name} ·
            {" "}{!state.draft.selection?.blue_team_id ? "Side pending" : state.draft.selection.blue_team_id === ourTeamId ? "Blue" : "Red"} ·
            {" "}Patch {state.context.patch_id} · {teamId === ourTeamId ? "Self-scout" : teamId === opponentTeamId ? "Opponent history" : "Comparison"} · {teamsData.embargo_hours}h release delay
          </p>
          <h2>Opponent preparation profile</h2>
          <p className="body-muted">
            {teamsData.source_mode === "LEAGUEPEDIA_ARCHIVE"
              ? "Review public pro-draft patterns by series game, with patch, sample size, release cutoff, and uncertainty visible before revising a plan."
              : "Evaluate opponent role pools, blind-pick tendencies, and 0–10 min Dragon vs Void Grubs trade-offs before locking draft or activating a series plan."}
          </p>
        </div>
        <div className="scouting-badges">
          <span className={`badge ${teamsData.synthetic ? "badge-warning" : "badge-neutral"}`}>
            {teamsData.source_mode === "LOCAL_GRID_ARCHIVE"
              ? "LOCAL GRID ARCHIVE"
              : teamsData.source_mode === "LEAGUEPEDIA_ARCHIVE"
                ? "LEAGUEPEDIA PUBLIC DRAFTS"
                : "SYNTHETIC FIXTURE"}
          </span>
          <span className="badge badge-muted">Observed patterns only</span>
          {profile?.exclusions.sparse_support && <span className="badge badge-warning">SPARSE SUPPORT</span>}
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
          <select aria-label="From patch" value={fromPatch} onChange={(event) => setFromPatch(event.target.value)}>
            <option value="">Active era default</option>
            {(selectedTeam?.patches ?? teamsData.patches).map((code) => (
              <option key={code} value={code}>
                {code}
              </option>
            ))}
          </select>
        </label>
        <label className="scouting-control">
          Patch filter
          <select aria-label="Patch filter" value={patch} onChange={(event) => setPatch(event.target.value)}>
            <option value="">All matched patches</option>
            {(selectedTeam?.patches ?? teamsData.patches).map((patchCode) => (
              <option key={patchCode} value={patchCode}>
                Patch {patchCode}
              </option>
            ))}
          </select>
        </label>
      </div>

      {/* Sub-tabs: Overview & Pools | Early Game: Lvl 1 & Wards | Early Game: Jungle Clear | Early Game: Support Flow */}
      <div className="scouting-subtabs" role="tablist" aria-label="Scouting sections">
        {visibleTabs.map(([id, labelText]) => (
          <button
            key={id}
            id={`scouting-tab-${id}`}
            type="button"
            role="tab"
            aria-selected={activeTab === id}
            aria-controls={`scouting-panel-${id}`}
            className={`scouting-subtab ${activeTab === id ? "is-active" : ""}`}
            onClick={() => setActiveTab(id)}
          >
            {labelText}
          </button>
        ))}
      </div>

      {teamsData.teams.length === 0 && (
        <div className="scouting-caveat" role="status">
          {teamsData.source_mode === "LEAGUEPEDIA_ARCHIVE"
            ? `No Leaguepedia draft rows have passed the 24-hour local-receipt cutoff yet (${effectiveAsOf}); source publication times are unavailable.`
            : `No eligible teams or matches were released before this cutoff (${effectiveAsOf}).`}
        </div>
      )}

      {profileError && (
        <div className="notice" role="alert">
          <div>
            <strong>Profile could not be loaded</strong>
            <p>{profileError}</p>
          </div>
          <button type="button" className="button button-secondary" onClick={() => setReloadNonce((n) => n + 1)}>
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

      {!profile && <details className="planning-details" open={!coaching}>
        <summary>Technical details &amp; provenance</summary>
        <p>{teamsData.model_admission} · Series cutoff {defaultAsOf} · As of {effectiveAsOf}</p>
      </details>}
      {profile && (
        <>
          {comparisonOnly && (
            <div className="scouting-caveat" role="status">
              <strong>Comparison only.</strong> Plan assumptions require the current series opponent (
              {opponentTeam?.name ?? "unknown"}), a matching evidence mode and active patch era, and evidence available by{" "}
              {localTime(defaultAsOf)}.
            </div>
          )}
          {profile.regime.warnings.length > 0 && (
            <div className="scouting-caveat regime-warning" role="status">
              {profile.regime.crosses_regime_reset_boundary ? (
                <strong>Earlier maps included in the search · CROSSES_REGIME_RESET_BOUNDARY</strong>
              ) : (
                <strong>Earlier maps excluded · PRE_RESET_ARCHIVAL</strong>
              )}
              <p>
                Reset at {profile.regime.active_reset_patch} · {profile.regime.active_era_maps} active maps ·{" "}
                {profile.regime.pre_reset_maps} archival maps included · {profile.regime.pre_reset_excluded_maps}{" "}
                archival maps excluded.
              </p>
              {profile.regime.crosses_regime_reset_boundary
                ? "Treat earlier tendencies as historical. Choose Active era default to isolate current play."
                : "Choose an earlier From patch to inspect historical play."}
            </div>
          )}
          {activeTab === "overview" && <CoachEvidence state={state} profile={profile} canAttach={canAttach}
            renderFinding={finding => <FindingAttachCard key={finding.finding_id} finding={finding} profile={profile}
              attached={attachedFindings.find(item => item.finding_id === finding.finding_id)}
              canAttach={canAttach} disabled={disabled} onAttach={onAttach}/>}
            key={[profile.team_id,profile.as_of,patch,fromPatch,state.series.game_no].join(":")}
            onCompare={!comparisonOnly && !disabled && profile.team_id === teamId && profile.as_of === effectiveAsOf ? onCompare : undefined} />}
          <details className="planning-details" open={!coaching}>
            <summary>{profile.eligible_team_maps} maps · {profile.eligible_series_count} series · Released by {localTime(profile.effective_release_cutoff)} · Source and filters</summary>
          <div className="scouting-strip" aria-label="Point-in-time cohort summary">
            <span>{teamsData.model_admission}</span>
            <span>Series cutoff: {defaultAsOf}</span>
            <span>Team: {profile.team_name}</span>
            <span>
              Source: {profile.source_mode === "LEAGUEPEDIA_ARCHIVE"
                ? "Leaguepedia public pro drafts"
                : profile.source_mode === "LOCAL_GRID_ARCHIVE"
                  ? "Local GRID archive"
                  : "Synthetic fixture"}
            </span>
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

          {profile.source_mode === "LEAGUEPEDIA_ARCHIVE" && (
            <p className="scouting-caveat" role="note">
              Leaguepedia publication time is unavailable. The 24-hour maturity proxy starts at match end, and a row stays hidden until its first local receipt is at or before this as-of time.
            </p>
          )}

          </details>
          {profile.exclusions.warnings.length > 0 && (
            <div className="scouting-caveat" role="status">
              {profile.exclusions.warnings.join(" · ")}
            </div>
          )}

          {/* TAB 1: Overview & Pools */}
          <div
            id="scouting-panel-overview"
            role="tabpanel"
            aria-labelledby="scouting-tab-overview"
            hidden={activeTab !== "overview"}
            className="scouting-tabpanel"
          >
            {profile.series_adaptation.complete_draft_maps > 0 && (
              <section className="scouting-card scouting-game-patterns" aria-label="Draft tendencies by game number">
                <div className="scouting-card-head">
                  <div>
                    <h3>Draft tendencies by game number</h3>
                    <p className="body-muted">
                      How many maps contained each champion. Counts describe past drafts; they are not a forecast.
                    </p>
                  </div>
                  <span className="badge badge-neutral">{profile.series_adaptation.complete_draft_maps} complete drafts</span>
                </div>
                <div className="scouting-game-pattern-grid">
                  {profile.series_adaptation.games.map((game) => (
                    <article key={game.game_number} className="scouting-game-pattern">
                      <div className="scouting-card-head">
                        <h4>Game {game.game_number}</h4>
                        <span className="badge badge-muted">
                          {game.maps ? `${game.maps} drafts · ${game.series} series` : "No complete drafts"}
                        </span>
                      </div>
                      {(["picks", "bans"] as const).map(kind => {
                        const rows = kind === "picks" ? game.top_picks : game.top_bans;
                        return <div key={kind} className="scout-pattern-group">
                          <strong>{kind === "picks" ? "Picks" : "Bans"}</strong>
                          {rows.length
                            ? <ChampionCounts rows={rows.slice(0, 3)} view="game" maps={game.maps} />
                            : <span>No released {kind}</span>}
                        </div>;
                      })}
                    </article>
                  ))}
                </div>
                {!!profile.series_adaptation.comparisons?.length && <details className="kr-access-comparison">
                  <summary>When open · Game 1 vs Games 3–5 · 95% Wilson ranges</summary>
                  {profile.series_adaptation.comparisons.map(row => <div key={row.champion_name}>
                    <strong>{row.champion_name}</strong>
                    {[row.game_one, row.game_three_plus].map((sample, i) => <span key={i}>
                      {i ? "G3+" : "G1"} {sample.k_picked}/{sample.n_open} · {interval(sample.wilson_95)} · {sample.unknown_count} unknown
                    </span>)}
                  </div>)}
                </details>}
                {!!profile.series_adaptation.after_ban?.length && <details>
                  <summary>Observed picks after an opponent ban</summary>
                  {profile.series_adaptation.after_ban.map(row => <p key={row.ban + row.pick}>
                    After a {row.ban} ban · {row.pick} in {row.count}/{row.maps} drafts
                  </p>)}
                </details>}
                {profile.source_mode === "LEAGUEPEDIA_ARCHIVE" && (
                    <p className="body-muted">
                      {profile.decision_findings.find(finding => finding.axis === "SERIES_ADAPTATION")?.summary ??
                        (profile.series_adaptation.champions_tested
                          ? "No champion was used more often in later games at the adjusted threshold."
                          : "Not enough paired series to test")}
                      {" "}· {profile.series_adaptation.paired_series_count} paired series · {profile.series_adaptation.champions_tested} champions tested
                    </p>
                  )}
              </section>
            )}

            {/* 3-Cohort Source-Separated Pool Comparison */}
            {profile.source_mode !== "LEAGUEPEDIA_ARCHIVE" && <section className="scouting-card" aria-label="3-Cohort Pool Comparison">
              <div className="scouting-card-head">
                <div>
                  <h3>3-Cohort Pool Comparison</h3>
                  <p className="body-muted">
                    Strict cohort separation: Official Stage, Team Scrims, and Pro SoloQ are never merged or averaged.
                  </p>
                </div>
                <span className="badge badge-muted">Zero cross-cohort blending</span>
              </div>
              <div className="scouting-cohorts-grid">
                <article className="scouting-cohort-col" aria-label="Official Stage cohort">
                  <div className="scouting-card-head">
                    <strong>Official Stage</strong>
                    <span className="badge badge-neutral">PRO_STAGE</span>
                  </div>
                  <span className="scouting-metric-sub">
                    Blind pick 95% range · {interval(profile.blind_picks.blind_wilson_95)}
                    {profile.eligible_team_maps < 5 && " · Low sample"}
                  </span>
                  <ul className="scouting-cohort-list">
                    {profile.role_pools.roles.map((r) => (
                      <li key={r.role} className="scout-stage-row">
                        <span className="scouting-role-tag"><RoleMark lane={r.role} /></span>
                        {r.top_champions.length > 0
                          ? <ChampionCounts rows={r.top_champions.slice(0, 2)} view="stage" />
                          : "No resolved picks"}
                      </li>
                    ))}
                  </ul>
                </article>

                <article className="scouting-cohort-col" aria-label="Team Scrims cohort">
                  <div className="scouting-card-head">
                    <strong>Team Scrims</strong>
                    <span className="badge badge-warning">PRIVATE_CLUB_SCRIM</span>
                  </div>
                  <span className="scouting-metric-sub">TEAM_PRIVATE · SCRIM_FEED_NOT_PROVISIONED</span>
                  {scrimPoolView.picks.length === 0 ? (
                    <p className="body-muted">No logged club scrims in this horizon.</p>
                  ) : (
                    <>
                      <span className="scouting-metric-sub">
                        {scrimPoolView.scopedToOpponent
                          ? `Matched opponent scrims (${scrimPoolView.count})`
                          : `Team scrim pool (${scrimPoolView.count} total)`}
                      </span>
                      <ul className="scouting-cohort-list">
                        {scrimPoolView.picks.map((row) => (
                          <li key={row.champion_id}>
                            <PoolRecord row={row} />
                          </li>
                        ))}
                      </ul>
                    </>
                  )}
                </article>

                <article className="scouting-cohort-col" aria-label="Pro SoloQ cohort">
                  <div className="scouting-card-head">
                    <strong>Pro SoloQ</strong>
                    <span className="badge badge-muted">PRO_PLAYER_SOLOQ</span>
                  </div>
                  <span className="scouting-metric-sub">SOLOQ_EARLY_SIGNAL · Never mixed into PRO_STAGE</span>
                  {auth?.auth_mode === "HOSTED_TEAM" ? (
                    <p className="body-muted">Player history is off for this demo.</p>
                  ) : !soloqCohort || soloqCohort.champions.length === 0 ? (
                    <p className="body-muted">No verified Pro SoloQ games tracked for {profile.team_name}.</p>
                  ) : (
                    <ul className="scouting-cohort-list">
                      {soloqCohort.champions.slice(0, 6).map((c) => (
                        <li key={c.champion_id}>
                          <PoolRecord row={c} />
                        </li>
                      ))}
                    </ul>
                  )}
                </article>
              </div>
            </section>}

            <div className="scouting-grid">
              <article
                className={`scouting-card ${profile.source_mode === "LEAGUEPEDIA_ARCHIVE" ? "scouting-card-wide" : ""}`}
                aria-label="Role-resolved champion pools and blind picks"
              >
                <div className="scouting-card-head">
                  <h3>{profile.source_mode === "LEAGUEPEDIA_ARCHIVE" ? "Role pools & blind picks" : "1. Role pools (P1) & blind picks"}</h3>
                  <span className="badge badge-neutral">{profile.role_pools.evidence_basis}</span>
                </div>
                <p className="body-muted">
                  Completed-map role labels: {profile.role_pools.resolved_picks}/{profile.role_pools.total_picks}{" "}
                  resolved · unresolved {profile.role_pools.unresolved_picks} · quarantined{" "}
                  {profile.role_pools.quarantined_picks}.
                </p>
                <ul className="scouting-roles">
                  {profile.role_pools.roles.map((entry) => (
                    <li key={entry.role} className="scouting-role-row">
                      <span className="scouting-role-tag"><RoleMark lane={entry.role} /></span>
                      {entry.top_champions.length
                        ? <ChampionCounts rows={entry.top_champions} view="role" />
                        : <span>No resolved picks in cohort</span>}
                    </li>
                  ))}
                </ul>
                <div className="scouting-metrics">
                  <div className="scouting-metric-box">
                    <span className="scouting-metric-label">Blind Pick % · classified matchups</span>
                    <span className="scouting-metric-value">
                      {pct(profile.blind_picks.blind_rate_among_resolved)}
                    </span>
                    <span className="scouting-metric-sub">
                      {profile.blind_picks.blind_picks} blind · {profile.blind_picks.response_picks} response ·{" "}
                      {profile.blind_picks.unclassifiable_picks} unclassified
                      {profile.source_mode === "LEAGUEPEDIA_ARCHIVE" && <span> · Reconstructed from earlier maps (released ≥24h prior)</span>}
                    </span>
                    <span className="scouting-metric-sub">
                      95% range · {interval(profile.blind_picks.blind_wilson_95)}
                    </span>
                    <span className="scouting-metric-sub">
                      Flex ambiguous: {profile.blind_picks.flex_ambiguous} · Unknown:{" "}
                      {profile.blind_picks.unknown_role}
                    </span>
                  </div>
                  <div className="scouting-metric-box scout-bans">
                    <span className="scouting-metric-label">Draft bans</span>
                    <strong>Team bans</strong>
                    {profile.role_pools.top_team_bans.length
                      ? <ChampionCounts rows={profile.role_pools.top_team_bans} view="ban" />
                      : "None"}
                    <strong>Bans against</strong>
                    {profile.role_pools.top_bans_against.length
                      ? <ChampionCounts rows={profile.role_pools.top_bans_against} view="ban" />
                      : "None"}
                  </div>
                </div>
              </article>

              {profile.source_mode !== "LEAGUEPEDIA_ARCHIVE" && <>
              <article className="scouting-card" aria-label="First Dragon and Void Grubs trade-off">
                <div className="scouting-card-head">
                  <h3>2. 0–10 min Dragon × Void Grubs</h3>
                  <span className="badge badge-neutral">{profile.objectives.evidence_basis}</span>
                </div>
                <p className="body-muted">
                  Other teams on the same patches, through the same date ·{" "}
                  {mapCount(profile.objectives.matched_patch_peers.team_maps)}.
                </p>
                <div className="scouting-metrics">
                  <RateSummary label="Team First Dragon" rate={profile.objectives.team.first_dragon} />
                  <RateSummary label="Peer First Dragon" rate={profile.objectives.matched_patch_peers.first_dragon} />
                  <RateSummary label="Team Void Grubs" rate={profile.objectives.team.void_grub} />
                  <RateSummary label="Peer Void Grubs" rate={profile.objectives.matched_patch_peers.void_grub} />
                </div>
                <div className="scouting-metrics">
                  <RateSummary
                    label="Grubs when the team took first dragon"
                    rate={profile.objectives.team.grub_given_first_dragon_yes}
                  />
                  <RateSummary
                    label="Grubs when the team missed first dragon"
                    rate={profile.objectives.team.grub_given_first_dragon_no}
                  />
                </div>
                <p className="scouting-metric-sub">
                  Joint observed: Both {profile.objectives.team.joint_counts.dragon_YES_grub_YES ?? 0} · FD only{" "}
                  {profile.objectives.team.joint_counts.dragon_YES_grub_NO ?? 0} · Grubs only{" "}
                  {profile.objectives.team.joint_counts.dragon_NO_grub_YES ?? 0} · Neither{" "}
                  {profile.objectives.team.joint_counts.dragon_NO_grub_NO ?? 0}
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
                      Two players in bot river · median <strong>{seconds(profile.spatial.team.bot_river_2p_median_sec)}</strong> · {mapCount(profile.spatial.team.bot_river_2p_observed)}
                    </span>
                    <span className="scouting-metric-sub">
                      Two players in top river · median <strong>{seconds(profile.spatial.team.top_river_2p_median_sec)}</strong> · {mapCount(profile.spatial.team.top_river_2p_observed)}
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
                      Matched-patch peers ({profile.spatial.matched_patch_peers.observed_maps}/
                      {profile.spatial.matched_patch_peers.team_maps} maps observed)
                    </span>
                    <span className="scouting-metric-sub">
                      Two players in bot river · median{" "}
                      <strong>{seconds(profile.spatial.matched_patch_peers.bot_river_2p_median_sec)}</strong> · {mapCount(profile.spatial.matched_patch_peers.bot_river_2p_observed)}
                    </span>
                    <span className="scouting-metric-sub">
                      Two players in top river · median{" "}
                      <strong>{seconds(profile.spatial.matched_patch_peers.top_river_2p_median_sec)}</strong> · {mapCount(profile.spatial.matched_patch_peers.top_river_2p_observed)}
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
              </>}

              <article id="link-finding" tabIndex={-1}
                className="scouting-card scouting-card-wide"
                aria-label="Attach dated scouting findings to plan assumptions"
              >
                <div className="scouting-card-head">
                  <h3>{profile.source_mode === "LEAGUEPEDIA_ARCHIVE" ? "" : "4. "}Attach dated findings to series-plan assumptions</h3>
                  <span className="badge badge-muted">Coach authority · never auto-activates</span>
                </div>
                <p className="body-muted">
                  Attaching a finding records its cutoff, cohort denominator, and provenance on the active workspace plan
                  assumptions. Activating a plan remains a separate coach command.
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
                    Review in Plan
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
                          <span className="badge badge-muted">{mapCount(item.denominator)}</span>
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
                Traceable episodes &amp; exclusions ({profile.episodes.length} shown · {profile.eligible_team_maps}{" "}
                total)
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
                            <td>
                              {ep.patch ?? "UNKNOWN"}
                              {ep.archival_status === "PRE_RESET_ARCHIVAL" && " · Archival"}
                            </td>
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
          </div>

          {/* TAB 2: Early Game: Lvl 1 & Wards */}
          <div
            id="scouting-panel-lvl1_wards"
            role="tabpanel"
            aria-labelledby="scouting-tab-lvl1_wards"
            hidden={activeTab !== "lvl1_wards"}
            className="scouting-tabpanel"
          >
            <section className="scouting-card" aria-label="Early Game Level 1 and Wards">
              <div className="scouting-card-head">
                <div className="scouting-title-icon">
                  <KaironIcon name="ward-add" size={18} />
                  <h3>Early Game: Lvl 1 &amp; Wards</h3>
                </div>
                <div className="scouting-badges">
                  <span className="badge badge-warning">OBSERVER_SPATIAL_PROXY</span>
                  <span className="badge badge-warning">TEAM_VISION_UNKNOWN</span>
                  <span className="badge badge-warning">COORDINATE_FEED_NOT_PROVISIONED</span>
                </div>
              </div>

              <div className="scouting-early-toolbar">
                <button
                  type="button"
                  className={`button ${toBluePerspective ? "button-primary" : "button-secondary"}`}
                  aria-pressed={toBluePerspective}
                  onClick={() => setToBluePerspective((v) => !v)}
                >
                  Mirror red-side to Blue perspective ({toBluePerspective ? "On" : "Off"})
                </button>
              </div>

              <div className="scouting-caveat" role="status">
                <strong>COORDINATE_FEED_NOT_PROVISIONED:</strong> Raw per-tick Level-1 pathing and ward-placement
                coordinates are not attached to the current archive. No synthetic ward coordinates are rendered.
                Verified aggregate river-entry timings from the observer spatial proxy are shown below.
              </div>

              <div className="scouting-early-grid">
                <RiftSchematic profile={profile} toBluePerspective={toBluePerspective} />
                <div className="scouting-early-metrics">
                  <div className="scouting-metric-box">
                    <span className="scouting-metric-label">Observed River Convergence (Team vs Peers)</span>
                    <span className="scouting-metric-sub">
                      Two players in bot river · median <strong>{seconds(profile.spatial.team.bot_river_2p_median_sec)}</strong> vs
                      peers {seconds(profile.spatial.matched_patch_peers.bot_river_2p_median_sec)}
                    </span>
                    <span className="scouting-metric-sub">
                      Two players in top river · median <strong>{seconds(profile.spatial.team.top_river_2p_median_sec)}</strong> vs
                      peers {seconds(profile.spatial.matched_patch_peers.top_river_2p_median_sec)}
                    </span>
                  </div>
                  <div className="scouting-metric-box">
                    <span className="scouting-metric-label">River Density Windows (300–360 s &amp; 480–540 s)</span>
                    <span className="scouting-metric-sub">
                      300–360 s: bot {num(profile.spatial.team.mean_bot_300_360)} · top{" "}
                      {num(profile.spatial.team.mean_top_300_360)} (peers: bot{" "}
                      {num(profile.spatial.matched_patch_peers.mean_bot_300_360)} · top{" "}
                      {num(profile.spatial.matched_patch_peers.mean_top_300_360)})
                    </span>
                    <span className="scouting-metric-sub">
                      480–540 s: bot {num(profile.spatial.team.mean_bot_480_540)} · top{" "}
                      {num(profile.spatial.team.mean_top_480_540)} (peers: bot{" "}
                      {num(profile.spatial.matched_patch_peers.mean_bot_480_540)} · top{" "}
                      {num(profile.spatial.matched_patch_peers.mean_top_480_540)})
                    </span>
                  </div>
                </div>
              </div>
            </section>
          </div>

          {/* TAB 3: Early Game: Jungle Clear */}
          <div
            id="scouting-panel-jungle_clear"
            role="tabpanel"
            aria-labelledby="scouting-tab-jungle_clear"
            hidden={activeTab !== "jungle_clear"}
            className="scouting-tabpanel"
          >
            <section className="scouting-card" aria-label="Early Game Jungle Clear">
              <div className="scouting-card-head">
                <div className="scouting-title-icon">
                  <KaironIcon name="jungle-clear" size={18} />
                  <h3>Early Game: Jungle Clear (01:30 – 04:00)</h3>
                </div>
                <div className="scouting-badges">
                  <span className="badge badge-neutral">OBSERVED_OBJECTIVE</span>
                  <span className="badge badge-warning">COORDINATE_FEED_NOT_PROVISIONED</span>
                </div>
              </div>

              <div className="scouting-slider-box">
                <label className="scouting-control">
                  <span>
                    Early game time slice (01:30–04:00): <strong>{clockMmSs(jungleSliceSec)}</strong>
                  </span>
                  <input
                    type="range"
                    aria-label="Early game time slice (01:30–04:00)"
                    min={90}
                    max={240}
                    step={15}
                    value={jungleSliceSec}
                    onChange={(e) => setJungleSliceSec(Number(e.target.value))}
                  />
                </label>
                <div className="scouting-phase-callout">
                  <strong>{junglePhase.label}</strong>
                  <p className="body-muted">{clocks.FIRST_SCUTTLE
                    ? `${clocks.FIRST_SCUTTLE} Scuttle Crab spawn · Series patch ${state.context.patch_id}. `
                    : "Check the Scuttle Crab timer on the realm. "}{junglePhase.detail}</p>
                </div>
              </div>

              <div className="scouting-caveat" role="status">
                <strong>COORDINATE_FEED_NOT_PROVISIONED:</strong> Per-camp jungle pathing families (e.g. Raptor start,
                3-camp quadrant splits) require coordinate streams that are not attached to this archive. Zero synthetic
                clear routes are fabricated.
              </div>

              <div className="scouting-metrics">
                <RateSummary label="Team First Dragon (0–10m)" rate={profile.objectives.team.first_dragon} />
                <RateSummary
                  label="Peer First Dragon (0–10m)"
                  rate={profile.objectives.matched_patch_peers.first_dragon}
                />
                <RateSummary label="Team Void Grubs (0–10m)" rate={profile.objectives.team.void_grub} />
                <RateSummary label="Peer Void Grubs (0–10m)" rate={profile.objectives.matched_patch_peers.void_grub} />
              </div>
            </section>
          </div>

          {/* TAB 4: Early Game: Support Flow */}
          <div
            id="scouting-panel-support_flow"
            role="tabpanel"
            aria-labelledby="scouting-tab-support_flow"
            hidden={activeTab !== "support_flow"}
            className="scouting-tabpanel"
          >
            <section className="scouting-card" aria-label="Early Game Support Flow">
              <div className="scouting-card-head">
                <div className="scouting-title-icon">
                  <KaironIcon name="support-flow" size={18} />
                  <h3>Early Game: Support Flow (Plays vs Vision)</h3>
                </div>
                <div className="scouting-badges">
                  <span className="badge badge-warning">OBSERVER_SPATIAL_PROXY</span>
                  <span className="badge badge-warning">TEAM_VISION_UNKNOWN</span>
                  <span className="badge badge-warning">COORDINATE_FEED_NOT_PROVISIONED</span>
                </div>
              </div>

              <p className="body-muted">
                Phase-separated table isolating Plays / Objective Setup from Vision / River Presence without raw roam
                spaghetti overlays.
              </p>

              <div className="scouting-table-scroll">
                <table className="scouting-episodes-table">
                  <thead>
                    <tr>
                      <th scope="col">Game phase</th>
                      <th scope="col">Plays / Objective Setup</th>
                      <th scope="col">Vision / River Presence</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td>
                        <strong>0–7 min</strong>
                      </td>
                      <td>
                        Two players in river · median time at bot {seconds(profile.spatial.team.bot_river_2p_median_sec)} · top{" "}
                        {seconds(profile.spatial.team.top_river_2p_median_sec)} · 300–360 s players (bot{" "}
                        {num(profile.spatial.team.mean_bot_300_360)} / top {num(profile.spatial.team.mean_top_300_360)})
                      </td>
                      <td>TEAM_VISION_UNKNOWN · COORDINATE_FEED_NOT_PROVISIONED (no ward coordinates)</td>
                    </tr>
                    <tr>
                      <td>
                        <strong>7–15 min</strong>
                      </td>
                      <td>
                        480–540 s river convergence: bot {num(profile.spatial.team.mean_bot_480_540)} / top{" "}
                        {num(profile.spatial.team.mean_top_480_540)} · First Dragon{" "}
                        {pct(profile.objectives.team.first_dragon.known_rate)} · Void Grubs{" "}
                        {pct(profile.objectives.team.void_grub.known_rate)}
                      </td>
                      <td>TEAM_VISION_UNKNOWN · COORDINATE_FEED_NOT_PROVISIONED (observer proxy only)</td>
                    </tr>
                    <tr>
                      <td>
                        <strong>15+ min</strong>
                      </td>
                      <td>NOT_OBSERVED (mid/late roam telemetry outside 240–600 s window)</td>
                      <td>NOT_OBSERVED · COORDINATE_FEED_NOT_PROVISIONED</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </section>
          </div>
        </>
      )}
    </section>
  </ScoutingCatalog>;
}
