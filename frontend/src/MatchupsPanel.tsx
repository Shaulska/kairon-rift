// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { Fragment, useEffect, useState, type FormEvent } from "react";
import type {
  CatalogChampion,
  KbMatchupEntry,
  KbMatchupsResponse,
  LeagueCohort,
} from "../../contracts/generated/http";
import { ApiError, kbApi } from "./api";
import { ChampionPortrait } from "./Champion";
import { KaironIcon, type KaironIconName } from "./components/icons";
import { type ForgeHandoffSlot, type ForgeRole, useWorkspaceShell } from "./WorkspaceShellContext";
import { Button } from "./WorkspaceUi";
import "./matchups.css";

type MatchupMode = KbMatchupsResponse["mode"];
type MatchupLane = KbMatchupsResponse["lane"];

const LEAGUES: LeagueCohort[] = ["ALL_TIER1", "LCK", "LPL", "LEC", "LCP", "LCS"];

const LANES_1V1: Array<{ id: MatchupLane; label: string; icon: KaironIconName }> = [
  { id: "TOP", label: "Top", icon: "role-top" },
  { id: "JUNGLE", label: "Jungle", icon: "role-jungle" },
  { id: "MIDDLE", label: "Middle", icon: "role-mid" },
  { id: "BOTTOM", label: "Bottom", icon: "role-bot" },
  { id: "SUPPORT", label: "Support", icon: "role-support" },
];

const LANES_2V2: Array<{ id: MatchupLane; label: string; icon: KaironIconName }> = [
  { id: "BOT_2V2", label: "Bot + Sup (2v2)", icon: "role-bot" },
  { id: "MID_JGL_2V2", label: "Mid + Jgl (2v2)", icon: "role-mid" },
];

function pct(value: number | null | undefined): string {
  return value == null ? "—" : `${(value * 100).toFixed(1)}%`;
}

function delta15(value: number | null | undefined, n: number): string {
  if (value == null || n === 0) return "—";
  const sign = value > 0 ? "+" : "";
  return `${sign}${value.toFixed(0)}g (n=${n})`;
}

function rolesForLane(lane: MatchupLane): ForgeRole[] {
  if (lane === "BOT_2V2") return ["BOTTOM", "SUPPORT"];
  if (lane === "MID_JGL_2V2") return ["MIDDLE", "JUNGLE"];
  return [lane];
}

export function MatchupsPanel({
  onAuthError,
}: {
  onAuthError: (error: unknown) => void;
}) {
  const { handoffToDraftForge } = useWorkspaceShell();

  const [mode, setMode] = useState<MatchupMode>("1v1");
  const [lane, setLane] = useState<MatchupLane>("TOP");
  const [league, setLeague] = useState<LeagueCohort>("ALL_TIER1");
  const [championInput, setChampionInput] = useState("");
  const [opponentInput, setOpponentInput] = useState("");
  const [fromInput, setFromInput] = useState("");
  const [toInput, setToInput] = useState("");
  const [applied, setApplied] = useState({
    champion: "",
    opponent: "",
    fromPatch: "",
    toPatch: "",
  });
  const [expandedKey, setExpandedKey] = useState<string | null>(null);
  const [reloadNonce, setReloadNonce] = useState(0);

  const [catalog, setCatalog] = useState<CatalogChampion[]>([]);
  const [data, setData] = useState<KbMatchupsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    kbApi
      .catalog(controller.signal)
      .then((res) => {
        if (!controller.signal.aborted) setCatalog(res.champions);
      })
      .catch(() => {
        // Cosmetic portrait catalog failure does not block matchup stats.
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const params = new URLSearchParams({
      mode,
      lane,
      league,
      limit: "40",
    });
    if (applied.champion) params.set("champion_id", applied.champion);
    if (applied.opponent) params.set("opponent_id", applied.opponent);
    if (applied.fromPatch) params.set("from_patch", applied.fromPatch);
    if (applied.toPatch) params.set("to_patch", applied.toPatch);

    setLoading(true);
    setError(null);
    kbApi
      .matchups(controller.signal, params.toString())
      .then((res) => {
        if (!controller.signal.aborted) {
          setData(res);
          setExpandedKey(null);
        }
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        if (err instanceof ApiError && (err.status === 401 || err.code === "FORBIDDEN_TEAM")) {
          onAuthError(err);
        }
        setError(err instanceof Error ? err.message : "Could not load KB matchups.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [applied, lane, league, mode, onAuthError, reloadNonce]);

  function switchMode(nextMode: MatchupMode) {
    if (nextMode === mode) return;
    setMode(nextMode);
    setLane(nextMode === "2v2" ? "BOT_2V2" : "TOP");
    setExpandedKey(null);
  }

  const keyFor = (name: string) => name.normalize("NFKD").toLowerCase().replace(/[^a-z0-9]/g, "");
  const unrecognized = catalog.length ? [applied.champion, applied.opponent].filter(value =>
    value && !catalog.some(c => [c.id, c.name].some(n => keyFor(n) === keyFor(value)))) : [];

  function submitFilters(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setApplied({
      champion: championInput.trim(),
      opponent: opponentInput.trim(),
      fromPatch: fromInput.trim(),
      toPatch: toInput.trim(),
    });
  }

  function clearFilters() {
    setChampionInput("");
    setOpponentInput("");
    setFromInput("");
    setToInput("");
    setApplied({ champion: "", opponent: "", fromPatch: "", toPatch: "" });
  }

  function champArt(id: string) {
    const found = catalog.find((c) => c.id === id);
    return { name: found?.name ?? id, imageUrl: found?.image_url };
  }

  function handleTestInForge(entry: KbMatchupEntry) {
    const laneRoles = rolesForLane(data?.lane ?? lane);
    const allySlots: ForgeHandoffSlot[] = entry.ally_champions.slice(0, laneRoles.length).map((cid, idx) => ({
      role: laneRoles[idx],
      champion_id: cid,
    }));
    const enemySlots: ForgeHandoffSlot[] = entry.enemy_champions.slice(0, laneRoles.length).map((cid, idx) => ({
      role: laneRoles[idx],
      champion_id: cid,
    }));
    handoffToDraftForge({
      sourceLabel: `${entry.ally_champions.map(cid => champArt(cid).name).join(" + ")} vs ${entry.enemy_champions.map(cid => champArt(cid).name).join(" + ")} (${data?.lane ?? lane})`,
      league,
      fromPatch: applied.fromPatch || data?.horizon.effective_from_patch || "",
      toPatch: applied.toPatch || data?.horizon.to_patch || "",
      allySlots,
      enemySlots,
    });
  }

  const laneOptions = mode === "1v1" ? LANES_1V1 : LANES_2V2;

  return (
    <section className="matchups-panel" aria-label="Matchups 1v1 and 2v2 explorer">
      <section className="panel matchups-controls-card">
        <div className="matchups-header">
          <div>
            <p className="section-kicker">TIER-1 PRO KNOWLEDGE BASE · DESCRIPTIVE LANE &amp; DUO MATCHUPS</p>
            <h2>Matchups 1v1 &amp; 2v2</h2>
            <p className="matchups-muted">
              Inspect direct Tier-1 pro lane and 2v2 duo pairings with Empirical Bayes shrinkage, Wilson 95% CI, and
              sample matches. Stage win rates stay strictly isolated from Pro SoloQ items and runes.
            </p>
          </div>
          <div className="matchups-mode-toggle" role="group" aria-label="Matchup mode">
            <button
              type="button"
              className={`matchups-seg-btn ${mode === "1v1" ? "is-active" : ""}`}
              aria-pressed={mode === "1v1"}
              onClick={() => switchMode("1v1")}
            >
              1v1 Lane
            </button>
            <button
              type="button"
              className={`matchups-seg-btn ${mode === "2v2" ? "is-active" : ""}`}
              aria-pressed={mode === "2v2"}
              onClick={() => switchMode("2v2")}
            >
              2v2 Duo
            </button>
          </div>
        </div>

        <div className="matchups-lane-chips" role="group" aria-label="Lane selector">
          {laneOptions.map((opt) => {
            const active = lane === opt.id;
            return (
              <button
                key={opt.id}
                type="button"
                className={`matchups-lane-chip ${active ? "is-active" : ""}`}
                aria-pressed={active}
                onClick={() => setLane(opt.id)}
              >
                <KaironIcon name={opt.icon} size={15} />
                <span>{opt.label}</span>
              </button>
            );
          })}
        </div>

        <datalist id="matchup-catalog">
          {catalog.map(c => <option key={c.id} value={c.name}>{c.id}</option>)}
        </datalist>
        <form className="matchups-filter-form" onSubmit={submitFilters}>
          <label>
            Champion
            <input
              type="search"
              list="matchup-catalog"
              placeholder="e.g. Ahri, C1"
              value={championInput}
              onChange={(e) => setChampionInput(e.target.value)}
            />
          </label>
          <label>
            Opponent
            <input
              type="search"
              list="matchup-catalog"
              placeholder="e.g. Orianna, C6"
              value={opponentInput}
              onChange={(e) => setOpponentInput(e.target.value)}
            />
          </label>
          <label>
            League cohort
            <select value={league} onChange={(e) => setLeague(e.target.value as LeagueCohort)}>
              {LEAGUES.map((l) => (
                <option key={l} value={l}>
                  {l}
                </option>
              ))}
            </select>
          </label>
          <label>
            From patch
            <input
              placeholder={data?.horizon.active_reset_patch ?? "All"}
              value={fromInput}
              onChange={(e) => setFromInput(e.target.value)}
            />
          </label>
          <label>
            To patch
            <input placeholder="Latest" value={toInput} onChange={(e) => setToInput(e.target.value)} />
          </label>
          <div className="matchups-filter-actions">
            <Button type="submit" variant="primary">
              Apply filters
            </Button>
            <Button type="button" variant="ghost" onClick={clearFilters}>
              Reset
            </Button>
          </div>
        </form>

        {data && (
          <div className="matchups-provenance" role="status">
            <div className="matchups-badge-row">
              <span className="matchups-badge matchups-badge-stage">{data.source_cohort}</span>
              <span className="matchups-badge matchups-badge-policy">{data.cohort_exclusion_policy}</span>
              <span className="matchups-badge matchups-badge-neutral">{data.evidence_basis}</span>
              {data.synthetic && <span className="matchups-badge matchups-badge-warn">Synthetic fixture</span>}
              {!data.configured && <span className="matchups-badge matchups-badge-warn">KB not configured</span>}
            </div>
            <div className="matchups-mono-line">
              Matches in window: <strong>{data.total_matches}</strong> · Horizon:{" "}
              {data.horizon.effective_from_patch ?? "All"} – {data.horizon.to_patch ?? "latest"} ·{" "}
              {data.horizon.active_era_matches} active-era / {data.horizon.pre_reset_matches} pre-reset
              {data.horizon.warnings.length > 0 && ` · ${data.horizon.warnings.join(" · ")}`}
            </div>
          </div>
        )}
      </section>

      {error && (
        <div className="notice" role="alert">
          <div>
            <strong>Matchups query failed</strong>
            <p>{error}</p>
          </div>
          <Button variant="secondary" onClick={() => setReloadNonce((n) => n + 1)}>
            Retry
          </Button>
        </div>
      )}

      {loading && (
        <div className="operation-status" role="status" aria-live="polite">
          <span className="loading-dot" />
          Loading Tier-1 pro matchups…
        </div>
      )}

      {!loading && data && !data.configured && (
        <section className="panel">
          <h3>Local Tier-1 Knowledge Base not configured</h3>
          <p className="matchups-muted">
            Start the backend with <code>--kb-db</code> or <code>RIFT_KB_DB_PATH</code> built via{" "}
            <code>scripts/build_tier1_kb.py</code> to explore 1v1 and 2v2 pro matchups.
          </p>
        </section>
      )}

      {!loading && data && data.configured && (
        <section className="kr-surface-z0 matchups-table-card" aria-label="Matchup table">
          {data.matchups.length === 0 ? (
            <div className="matchups-empty">
              <strong>No matchups recorded for these filters.</strong>
              {unrecognized.length > 0 && <p role="status">Check spelling · {unrecognized.join(", ")} could not be matched to the current catalog.</p>}
              <p className="matchups-muted">
                Check both names or use a catalog ID (for example, K'Sante or KSante). Clear a filter or widen From patch (active reset floor:{" "}
                {data.horizon.active_reset_patch ?? "none"}) to inspect archival Tier-1 matches.
              </p>
            </div>
          ) : (
            <div className="matchups-table-scroll">
              <table className="matchups-table">
                <caption>Map results for the first champion or duo shown. Lane gold is separate and only shown when recorded.</caption>
                <thead>
                  <tr>
                    <th scope="col">Matchup ({data.mode === "1v1" ? data.lane : data.lane.replace("_", " ")})</th>
                    <th scope="col">Source</th>
                    <th scope="col">Map wins / games</th>
                    <th scope="col">Smoothed map win rate</th>
                    <th scope="col">Wilson 95% CI</th>
                    <th scope="col">Support</th>
                    <th scope="col">@15m Gold Δ</th>
                    <th scope="col">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {data.matchups.map((entry) => {
                    const rowKey = `${entry.ally_champions.join("+")}::${entry.enemy_champions.join("+")}`;
                    const expanded = expandedKey === rowKey;
                    return (
                      <Fragment key={rowKey}>
                        <tr className={expanded ? "is-expanded" : ""}>
                          <td>
                            <div className="matchups-pair-cell">
                              <div className="matchups-side-group">
                                {entry.ally_champions.map((cid) => {
                                  const art = champArt(cid);
                                  return (
                                    <span key={"a-" + cid} className="matchups-champ-chip">
                                      <ChampionPortrait
                                        compact
                                        name={art.name}
                                        imagePath={art.imageUrl}
                                        fallbackLabel="No local portrait"
                                      />
                                      <strong>{art.name}</strong>
                                    </span>
                                  );
                                })}
                              </div>
                              <span className="matchups-vs-tag">vs</span>
                              <div className="matchups-side-group">
                                {entry.enemy_champions.map((cid) => {
                                  const art = champArt(cid);
                                  return (
                                    <span key={"e-" + cid} className="matchups-champ-chip">
                                      <ChampionPortrait
                                        compact
                                        name={art.name}
                                        imagePath={art.imageUrl}
                                        fallbackLabel="No local portrait"
                                      />
                                      <span>{art.name}</span>
                                    </span>
                                  );
                                })}
                              </div>
                            </div>
                          </td>
                          <td>
                            <div className="matchups-badge-col">
                              <span className="matchups-badge matchups-badge-stage">{entry.source_cohort}</span>
                              <span className="matchups-badge matchups-badge-policy">TIER1_MAJOR_ONLY</span>
                            </div>
                          </td>
                          <td className="matchups-mono">
                            <strong>
                              {entry.wins} / {entry.games}
                            </strong>
                            <small className="matchups-sub">{pct(entry.wins / entry.games)} raw</small>
                          </td>
                          <td className="matchups-mono">
                            {pct(entry.shrunk_win_rate)}
                            <small className="matchups-sub">m={entry.prior_weight_m}</small>
                          </td>
                          <td className="matchups-mono">
                            {entry.wilson_95 ? `${pct(entry.wilson_95[0])} – ${pct(entry.wilson_95[1])}` : "—"}
                          </td>
                          <td>
                            {entry.sparse_support ? (
                              <span className="matchups-badge matchups-badge-warn">Low sample · SPARSE_SUPPORT</span>
                            ) : (
                              <span className="matchups-badge matchups-badge-ok">n={entry.games}</span>
                            )}
                          </td>
                          <td className="matchups-mono">{delta15(entry.lane_delta_15m_avg, entry.lane_delta_15m_n)}</td>
                          <td>
                            <div className="matchups-row-actions">
                              <button
                                type="button"
                                className="button button-secondary matchups-detail-btn"
                                aria-expanded={expanded}
                                onClick={() => setExpandedKey(expanded ? null : rowKey)}
                              >
                                {expanded ? "Hide matches" : `Matches (${entry.sample_matches.length})`}
                              </button>
                              <button
                                type="button"
                                className="button button-primary matchups-forge-btn"
                                onClick={() => handleTestInForge(entry)}
                              >
                                Test in Draft Forge →
                              </button>
                            </div>
                          </td>
                        </tr>
                        {expanded && (
                          <tr className="matchups-detail-row">
                            <td colSpan={8}>
                              <div className="matchups-detail-grid">
                                <div className="matchups-samples-box">
                                  <h4>
                                    Sample Tier-1 Pro Matches ({entry.sample_matches.length}) ·{" "}
                                    <span className="matchups-badge matchups-badge-stage">PRO_STAGE</span>
                                  </h4>
                                  {entry.sample_matches.length === 0 ? (
                                    <p className="matchups-muted">No sample matches recorded.</p>
                                  ) : (
                                    <ul className="matchups-sample-list">
                                      {entry.sample_matches.map((m) => (
                                        <li key={m.match_id + "-" + m.ally_side} className="matchups-sample-item">
                                          <div className="matchups-sample-head">
                                            <strong>
                                              {m.blue_team ?? "Blue"} vs {m.red_team ?? "Red"}
                                            </strong>
                                            <span
                                              className={`matchups-badge ${m.win ? "matchups-badge-ok" : "matchups-badge-warn"}`}
                                            >
                                              {entry.ally_champions.map(cid => champArt(cid).name).join(" + ")} · {m.ally_side === "BLUE" ? m.blue_team ?? "Blue" : m.red_team ?? "Red"} · {m.win ? "MAP WIN" : "MAP LOSS"}
                                            </span>
                                            <span className="matchups-mono">
                                              {m.league} · Patch {m.patch_id} · {m.game_date_utc.slice(0, 10)}
                                              {m.lane_delta_15m != null
                                                ? ` · @15m ${m.lane_delta_15m > 0 ? "+" : ""}${m.lane_delta_15m.toFixed(0)}g`
                                                : " · No gold data at 15 min"}
                                            </span>
                                          </div>
                                          <div className="matchups-comps">
                                            <div>
                                              <span className="matchups-comp-label">Ally 5:</span>{" "}
                                              {m.ally_comp.map(cid => champArt(cid).name).join(" · ") || "Unknown"}
                                            </div>
                                            <div>
                                              <span className="matchups-comp-label">Enemy 5:</span>{" "}
                                              {m.enemy_comp.map(cid => champArt(cid).name).join(" · ") || "Unknown"}
                                            </div>
                                          </div>
                                        </li>
                                      ))}
                                    </ul>
                                  )}
                                </div>

                                <div className="matchups-side-cards">
                                  <div className="matchups-honesty-card">
                                    <h4>Telemetry &amp; Field Availability</h4>
                                    <dl className="matchups-avail-dl">
                                      <div>
                                        <dt>5v5 Scoreboard Drafts</dt>
                                        <dd>{data.detail_availability.scoreboard_comp}</dd>
                                      </div>
                                      <div>
                                        <dt>@15m Lane Gold Δ</dt>
                                        <dd>{data.detail_availability.lane_delta_15m}</dd>
                                      </div>
                                      <div>
                                        <dt>@7m Lane Gold Δ</dt>
                                        <dd>{data.detail_availability.lane_delta_7m}</dd>
                                      </div>
                                      <div>
                                        <dt>Pro Stage Builds / Skill Order</dt>
                                        <dd>{data.detail_availability.pro_stage_builds_runes}</dd>
                                      </div>
                                    </dl>
                                  </div>

                                  <div className="matchups-soloq-card" aria-label="Separate Pro SoloQ item and rune reference">
                                    <div className="matchups-soloq-head">
                                      <h4>Pro SoloQ Item &amp; Rune Reference</h4>
                                      <span className="matchups-badge matchups-badge-soloq">PRO_PLAYER_SOLOQ</span>
                                    </div>
                                    <p className="matchups-muted">
                                      Separate cohort (SOLOQ_EARLY_SIGNAL). Never blended into PRO_STAGE win rates.
                                    </p>
                                    {(entry.soloq_reference ?? []).length === 0 ? (
                                      <p className="matchups-muted">
                                        No verified Pro SoloQ item/rune rows for these champions in this patch horizon.
                                      </p>
                                    ) : (
                                      <ul className="matchups-soloq-list">
                                        {(entry.soloq_reference ?? []).map((ref) => (
                                          <li key={ref.champion_id} className="matchups-soloq-item">
                                            <strong>
                                              {champArt(ref.champion_id).name} ({ref.games} SoloQ games)
                                            </strong>
                                            <div className="matchups-mono">
                                              Top items: {ref.top_items.join(", ") || "None"} · Top runes:{" "}
                                              {ref.top_runes.join(", ") || "None"}
                                            </div>
                                          </li>
                                        ))}
                                      </ul>
                                    )}
                                  </div>
                                </div>
                              </div>
                            </td>
                          </tr>
                        )}
                      </Fragment>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}
    </section>
  );
}
