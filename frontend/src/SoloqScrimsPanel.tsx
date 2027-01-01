// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { winRecord } from "./sampleSize";
import { WinRate, WinRateNote } from "./WinRate";
import { RoleMark } from "./RoleMark";
import { useEffect, useRef, useState, type DragEvent, type FormEvent } from "react";
import type {
  AuthStatusResponse,
  CatalogChampion,
  DraftForgeEvaluateResponse,
  KbHorizon,
  PracticeSummary,
  ScrimCsvImportResponse,
  ScrimImportRequest,
  ScrimPick,
} from "../../contracts/generated/http";
import { ApiError, kbApi, scrimsApi, soloqApi } from "./api";
import { ChampionPortrait } from "./Champion";
import "./soloq-scrims.css";

type Props = { auth: AuthStatusResponse; onAuthError: (error: unknown) => void };
const identity = (auth: AuthStatusResponse) => JSON.stringify([auth.auth_mode, auth.principal]);
const authFailure = (e: unknown) => e instanceof ApiError && (e.status === 401 || e.code === "FORBIDDEN_TEAM");
const message = (e: unknown) => (e instanceof Error ? e.message : "Could not verify this request.");
const pct = (n: number) => (n * 100).toFixed(1) + "%";

function filters(values: Record<string, string | null>) {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(values)) if (value) params.set(key, value);
  return params.toString();
}

// Keep the read keyed to the exact filter and principal, even before effect cleanup.
function useEvidence<T>(props: Props, query: string, read: (signal: AbortSignal) => Promise<T>) {
  const [revision, setRevision] = useState(0);
  const [result, setResult] = useState<{ key: string; data?: T; error?: string }>();
  const key = JSON.stringify([identity(props.auth), query, revision]);
  const retry = () => setRevision((n) => n + 1);
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    read(signal)
      .then((data) => {
        if (!signal.aborted) setResult({ key, data });
      })
      .catch((e) => {
        if (signal.aborted) return;
        setResult({ key, error: message(e) });
        if (authFailure(e)) props.onAuthError(e);
      });
    return () => controller.abort();
  }, [key]);
  const current = result?.key === key ? result : undefined;
  const status = current?.error ? (
    <div role="alert">
      {current.error}{" "}
      <button className="button button-secondary" onClick={retry}>
        Retry
      </button>
    </div>
  ) : !current ? (
    <span role="status">Checking evidence…</span>
  ) : null;
  return { data: current?.data, status, retry };
}

function Rate({ row }: { row: PracticeSummary }) {
  return (
    <div className="signal-rate">
      <strong>{winRecord(row.wins, row.games)}</strong>{" "}
      · <span className="kr-rate-pair">Smoothed win rate <WinRate value={row.shrunk_win_rate} /></span>
      <div>
        95% range · {row.wilson_95.map(pct).join(" – ")} {row.sparse_support && <b>· Low sample</b>}
      </div>
    </div>
  );
}

function RateHelp({ row }: { row?: PracticeSummary }) {
  return row && <details>
    <summary>How win rates are calculated</summary>
    <p><WinRateNote weight={row.prior_weight_m} /></p>
  </details>;
}

function Window({ horizon }: { horizon: KbHorizon }) {
  return (
    <div>
      Patch {horizon.effective_from_patch ?? "All"} – {horizon.to_patch ?? "latest"} · {horizon.pre_reset_matches}{" "}
      archival · {horizon.active_era_matches} active
      {horizon.warnings.map((w) => (
        <strong key={w}> · {w}</strong>
      ))}
    </div>
  );
}

function Soloq(props: Props) {
  const [league, setLeague] = useState("ALL_TIER1");
  const [role, setRole] = useState("ALL");
  const [from, setFrom] = useState("");
  const [team, setTeam] = useState("");
  const [aliases, setAliases] = useState(false);
  const [catalog, setCatalog] = useState<CatalogChampion[]>([]);
  const query = filters({
    league,
    role,
    from_patch: from,
    team_id: team.trim(),
    include_unverified_aliases: String(aliases),
  });
  const { data, status } = useEvidence(props, query, (signal) => soloqApi.signals(query, signal));
  useEffect(() => {
    const controller = new AbortController();
    kbApi
      .catalog(controller.signal)
      .then((res) => {
        if (!controller.signal.aborted) setCatalog(res.champions);
      })
      .catch((e) => {
        if (!controller.signal.aborted && authFailure(e)) props.onAuthError(e);
      });
    return () => controller.abort();
  }, []);
  function champion(id: string) {
    const art = catalog.find((c) => c.id === id);
    return (
      <div className="signal-row">
        <ChampionPortrait compact imagePath={art?.image_url} name={art?.name ?? id} fallbackLabel="No local portrait" />
        <strong>{art?.name ?? id}</strong>
      </div>
    );
  }
  return (
    <>
      <section className="panel">
        <h2>Pro SoloQ early signal</h2>
        <div className="signal-fields">
          <label>
            League
            <select value={league} onChange={(e) => setLeague(e.target.value)}>
              {["ALL_TIER1", "LCK", "LPL", "LEC", "LCP", "LCS"].map((l) => (
                <option key={l} value={l}>{l === "ALL_TIER1" ? "All Tier-1" : l}</option>
              ))}
            </select>
          </label>
          <label>
            Role
            <select value={role} onChange={(e) => setRole(e.target.value)}>
              {["ALL", "TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT"].map((r) => (
                <option key={r} value={r}>{r === "ALL" ? "All roles" : r}</option>
              ))}
            </select>
          </label>
          <label>
            From patch
            <input
              value={from}
              placeholder={data?.horizon.active_reset_patch ?? "Active reset"}
              onChange={(e) => setFrom(e.target.value)}
            />
          </label>
          <label>
            Team ID
            <input type="search" value={team} onChange={(e) => setTeam(e.target.value)} />
          </label>
          <label className="signal-check">
            <input type="checkbox" checked={aliases} onChange={(e) => setAliases(e.target.checked)} />
            Include unverified aliases
          </label>
        </div>
        {aliases && (
          <strong role="status">
            INCLUDES_UNVERIFIED_ALIASES · Confirm identity before relying on practice volume.
          </strong>
        )}
        {status}
        {data && (
          <div className="signal-source">
            <strong>
              {data.synthetic && "Synthetic fixture · "}
              {data.configured ? data.total_soloq_games + " SoloQ games" : "KB not configured"} · Never mixed into
              PRO_STAGE
            </strong>
            <Window horizon={data.horizon} />
            <div>
              {data.source_cohort} · {data.evidence_basis} · {data.cohort_exclusion_policy} · {data.excluded_scope}
            </div>
            <div>{data.riot_product_registration_status}</div>
            <details>
              <summary>Account coverage and cutoff</summary>
              {data.tracked_verified_accounts} verified · {data.tracked_unverified_accounts} aliases · Excluded games{" "}
              {data.excluded_unverified_alias_games} unverified / {data.excluded_retired_games} retired
              <div>
                Through {data.as_of_reference_utc ?? "unknown"} · Snapshot {data.sqlite_sha256 ?? "unavailable"}
              </div>
            </details>
          </div>
        )}
      </section>
      {data && (
        <div className="signal-columns">
          <section className="panel">
            <h2>Pocket-pick spike alerts</h2>
            <p>Review practice before preparing a response. Threshold · 5 games or 4 in the last 7 days.</p>
            {!data.pocket_pick_alerts.length && <p>No qualifying player in this window.</p>}
            {data.pocket_pick_alerts.map((a) => (
              <article key={JSON.stringify([a.pro_player_id, a.champion_id, a.role])}>
                {champion(a.champion_id)}
                <h3>
                  {a.role && <RoleMark lane={a.role} />} {a.player_name} · {a.team_id} · {a.league}
                </h3>
                <strong>
                  {a.games} games · {a.last_7d_games} in 7 days
                </strong>
                <div>First seen on patch · {a.first_seen_on_patch}</div>
                <div>
                  {a.link_status} · {a.verification_source} {a.verified_at_utc}
                </div>
              </article>
            ))}
          </section>
          <section className="panel">
            <h2>Champion practice</h2>
            <RateHelp row={data.champions[0]} />
            {!data.champions.length && <p>No tracked games for these filters.</p>}
            {data.champions.map((c) => (
              <article key={c.champion_id}>
                {champion(c.champion_id)}
                <div>
                  {c.distinct_pros} distinct {c.distinct_pros === 1 ? "player" : "players"} · {c.last_7d_games} games in
                  7 days
                </div>
                <Rate row={c} />
                <div>
                  {c.verified_games} verified · {c.unverified_alias_games} unverified alias games
                </div>
                <div>
                  Top items · {c.top_items.join(", ") || "Unknown"} / Top runes · {c.top_runes.join(", ") || "Unknown"}
                </div>
              </article>
            ))}
          </section>
        </div>
      )}
    </>
  );
}

function picks(rows: ScrimPick[]) {
  return rows.length ? rows.map((p, i) =>
    <span key={i} className="kr-role-pair">{p.role && <RoleMark lane={p.role} />} {p.champion_id}</span>
  ) : "Unknown";
}

function Scrims(props: Props) {
  const { auth } = props;
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [format, setFormat] = useState<ScrimImportRequest["source_format"]>("GRID_SCRIM");
  const [allyTeamName, setAllyTeamName] = useState("");
  const [opponentLabel, setOpponentLabel] = useState("");
  const [noteText, setNoteText] = useState("");
  const [jsonText, setJsonText] = useState("");
  const [csvText, setCsvText] = useState("");
  const [roflFile, setRoflFile] = useState<File | null>(null);
  const [droppedLabel, setDroppedLabel] = useState("");
  const [dragActive, setDragActive] = useState(false);
  const [csvPreview, setCsvPreview] = useState<ScrimCsvImportResponse | null>(null);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const pending = useRef<AbortController | null>(null);
  const query = filters({ from_patch: from, to_patch: to });
  const { data, status, retry } = useEvidence(props, query, (signal) => scrimsApi.list(auth, query, signal));
  const blocked = data?.team_required
    ? "Select a team"
    : !auth.allowed_operations.includes("workspace.assess")
      ? "Coach/Analyst authority required"
      : "";
  useEffect(() => () => pending.current?.abort(), []);

  async function write(action: (signal: AbortSignal) => Promise<string>, refreshList = true) {
    if (!data || blocked || pending.current) return;
    const controller = new AbortController();
    pending.current = controller;
    setBusy(true);
    setNotice("");
    try {
      const text = await action(controller.signal);
      if (!controller.signal.aborted) {
        setNotice(text);
        if (refreshList) retry();
      }
    } catch (e) {
      if (controller.signal.aborted) return;
      if (authFailure(e)) props.onAuthError(e);
      setNotice(message(e));
    } finally {
      pending.current = null;
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  async function ingestSelectedFile(file: File | null) {
    if (!file) {
      setRoflFile(null);
      setDroppedLabel("");
      return;
    }
    const lower = file.name.toLowerCase();
    setDroppedLabel(`${file.name} (${file.size.toLocaleString()} bytes)`);
    if (lower.endsWith(".rofl")) {
      setFormat("ROFL_HEADER");
      setRoflFile(file);
      setCsvPreview(null);
      setNotice("Ready to parse .rofl header (first 64 KiB only; replay payload is never uploaded).");
    } else if (lower.endsWith(".csv")) {
      setFormat("ORACLES_ELIXIR_CSV");
      setRoflFile(null);
      setCsvPreview(null);
      if (file.size > 524288) {
        setNotice("CSV file exceeds the 512 KB upload limit.");
        return;
      }
      const text = await file.text();
      setCsvText(text);
      setNotice("CSV loaded. Enter Ally team name and click Preview CSV mapping.");
    } else if (lower.endsWith(".json")) {
      setFormat("LCU_JSON");
      setRoflFile(null);
      setCsvPreview(null);
      if (file.size > 65536) {
        setNotice("JSON file exceeds the 64 KiB metadata limit.");
        return;
      }
      const text = await file.text();
      setJsonText(text);
      setNotice("JSON metadata loaded. Verify Ally side and click Import metadata.");
    } else {
      setRoflFile(file);
    }
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragActive(false);
    if (busy || !data || blocked) return;
    const file = event.dataTransfer.files?.[0] ?? null;
    void ingestSelectedFile(file);
  }

  function submitStandard(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    void write(async (signal) => {
      const body: ScrimImportRequest = {
        source_format: format,
        ally_side: values.get("side") === "RED" ? "RED" : "BLUE",
        opponent_label: opponentLabel,
        note: noteText,
      };
      const fileField = values.get("header");
      const activeFile = roflFile ?? (fileField instanceof File && fileField.name ? fileField : null);
      const trimmedJson = jsonText.trim();
      if (activeFile && format === "ROFL_HEADER") {
        if (trimmedJson) throw new Error("Choose a header file or paste JSON, one at a time.");
        const bytes = new Uint8Array(await activeFile.slice(0, 65536).arrayBuffer());
        if (signal.aborted) return "";
        let binary = "";
        for (const byte of bytes) binary += String.fromCharCode(byte);
        body.rofl_header_base64 = btoa(binary);
      } else {
        try {
          body.payload = JSON.parse(trimmedJson);
        } catch {
          throw new Error("Paste a valid metadata object or select a replay header.");
        }
      }
      const row = await scrimsApi.import(auth, body, signal);
      if (!signal.aborted) {
        setOpponentLabel("");
        setNoteText("");
        setJsonText("");
        setRoflFile(null);
        setDroppedLabel("");
        if (fileInputRef.current) fileInputRef.current.value = "";
      }
      return "Imported patch " + row.patch_id + " · Check the patch window if hidden.";
    });
  }

  function runCsvImport(previewOnly: boolean) {
    if (!csvText.trim()) {
      setNotice("Paste or drop an Oracle's Elixir CSV before previewing.");
      return;
    }
    if (!allyTeamName.trim()) {
      setNotice("Enter your Ally team name so CSV sides can be resolved cleanly.");
      return;
    }
    void write(async (signal) => {
      const res = await scrimsApi.importCsv(
        auth,
        {
          csv_text: csvText,
          ally_team_name: allyTeamName.trim(),
          opponent_label: opponentLabel.trim(),
          note: noteText.trim(),
          preview_only: previewOnly,
        },
        signal,
      );
      if (signal.aborted) return "";
      if (previewOnly) {
        setCsvPreview(res);
        return `CSV preview · ${res.imported_count} valid · ${res.duplicate_count} duplicate · ${res.quarantined_count} quarantined`;
      }
      setCsvPreview(res);
      if (res.imported_count > 0) {
        setCsvText("");
        setDroppedLabel("");
        if (fileInputRef.current) fileInputRef.current.value = "";
      }
      return `Imported ${res.imported_count} valid scrims · ${res.duplicate_count} duplicates skipped · ${res.quarantined_count} quarantined`;
    }, !previewOnly);
  }

  return (
    <>
      <div className="signal-fields">
        <label>
          From patch
          <input
            placeholder={data?.horizon.active_reset_patch ?? "Active reset"}
            value={from}
            onChange={(e) => setFrom(e.target.value)}
          />
        </label>
        <label>
          To patch
          <input value={to} onChange={(e) => setTo(e.target.value)} />
        </label>
      </div>
      {status}
      {notice && <strong role="status">{notice}</strong>}
      {data && (
        <div className="signal-source">
          <strong>
            Private practice · Team only ·{" "}
            {data.team_required ? "Select a team" : "Isolated to " + data.owner_team_id}
          </strong>
          <div>
            No live scrim feed · Separate from Tier 1 matches · Eligible for pick order{" "}
            {data.pick_order_eligible_count} / {data.scrims.length}
          </div>
          <details>
            <summary>Scrim source details</summary>
            {data.source_cohort} · {data.visibility} · {data.live_scrim_telemetry_status}
          </details>
          <Window horizon={data.horizon} />
        </div>
      )}
      <div className="signal-columns">
        <section className="panel">
          <h2>{data && !data.scrims.length ? "Review private practice metadata." : "Import Scrim Metadata"}</h2>
          {data && !blocked && <details>
            <summary>How to import metadata</summary>
            <p>Choose the source format and confirm your side. Import a local header or paste metadata.
              For CSV, preview valid games before importing.</p>
          </details>}
          {data && !data.scrims.length && !blocked &&
            <p>No scrims in this window. Add a practice record below or change the patch range.</p>}
          {blocked && <strong>{blocked}</strong>}
          <form onSubmit={submitStandard}>
            <fieldset disabled={busy || !data || !!blocked}>
              <div className="signal-fields">
                <label>
                  Source format
                  <select
                    value={format}
                    onChange={(e) => {
                      setFormat(e.target.value as typeof format);
                      setCsvPreview(null);
                    }}
                  >
                    <option>GRID_SCRIM</option>
                    <option>LCU_JSON</option>
                    <option>ROFL_HEADER</option>
                    <option>ORACLES_ELIXIR_CSV</option>
                  </select>
                </label>
                {format !== "ORACLES_ELIXIR_CSV" && (
                  <label>
                    Ally side
                    <select name="side">
                      <option>BLUE</option>
                      <option>RED</option>
                    </select>
                  </label>
                )}
              </div>

              <div
                className={`signal-dropzone ${dragActive ? "is-drag" : ""}`}
                aria-label="Unified BYOD scrim drop zone"
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragActive(true);
                }}
                onDragLeave={() => setDragActive(false)}
                onDrop={handleDrop}
              >
                <label>
                  Import file · .rofl header (64 KiB), Oracle&apos;s Elixir .csv or local .json
                  <input
                    ref={fileInputRef}
                    type="file"
                    name="header"
                    accept=".rofl,.csv,.json"
                    onChange={(e) => void ingestSelectedFile(e.target.files?.[0] ?? null)}
                  />
                </label>
                {droppedLabel && <span className="signal-drop-meta">Selected: {droppedLabel}</span>}
              </div>

              {format === "ORACLES_ELIXIR_CSV" ? (
                <>
                  <label>
                    Ally team name
                    <input
                      name="ally_team_name"
                      required
                      maxLength={160}
                      placeholder="Your team name as written in CSV teamname column"
                      value={allyTeamName}
                      onChange={(e) => {
                        setAllyTeamName(e.target.value);
                        setCsvPreview(null);
                      }}
                    />
                  </label>
                  <label>
                    Opponent label
                    <input
                      name="opponent"
                      maxLength={160}
                      placeholder="Optional override (defaults to opponent teamname)"
                      value={opponentLabel}
                      onChange={(e) => setOpponentLabel(e.target.value)}
                    />
                  </label>
                  <label>
                    Note
                    <textarea name="note" maxLength={2000} value={noteText} onChange={(e) => setNoteText(e.target.value)} />
                  </label>
                  <label>
                    Oracle&apos;s Elixir CSV
                    <textarea
                      name="csv_text"
                      rows={5}
                      spellCheck={false}
                      placeholder="gameid,patch,date,side,position,champion,teamname,result..."
                      value={csvText}
                      onChange={(e) => {
                        setCsvText(e.target.value);
                        setCsvPreview(null);
                      }}
                    />
                  </label>
                  <div className="signal-row">
                    <button
                      type="button"
                      className="button button-secondary"
                      onClick={() => runCsvImport(true)}
                    >
                      Preview CSV mapping
                    </button>
                    <button
                      type="button"
                      className="button button-primary"
                      disabled={!csvPreview || csvPreview.imported_count === 0}
                      onClick={() => runCsvImport(false)}
                    >
                      Import valid games
                    </button>
                  </div>

                  {csvPreview && (
                    <div className="signal-csv-preview" role="region" aria-label="CSV mapping preview">
                      <strong>
                        {csvPreview.preview_only ? "Preview" : "Commit"} · {csvPreview.total_games_seen} games seen ·{" "}
                        {csvPreview.imported_count} valid · {csvPreview.duplicate_count} duplicate ·{" "}
                        {csvPreview.quarantined_count} quarantined
                      </strong>
                      <div className="signal-mono">
                        Detected headers ({csvPreview.detected_headers.length}):{" "}
                        {csvPreview.detected_headers.join(", ")}
                      </div>
                      <div className="signal-mono">
                        Mapping:{" "}
                        {Object.entries(csvPreview.resolved_mapping)
                          .map(([k, v]) => `${k}->${v}`)
                          .join(" · ")}
                      </div>
                      {csvPreview.quarantined_rows.length > 0 && (
                        <div className="signal-quarantine-box">
                          <strong>Quarantined rows ({csvPreview.quarantined_rows.length})</strong>
                          <ul>
                            {csvPreview.quarantined_rows.map((q) => (
                              <li key={`${q.row_no}-${q.game_id}-${q.field}`}>
                                Row {q.row_no} ({q.game_id}) · {q.field}: {q.reason}
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </div>
                  )}
                </>
              ) : (
                <>
                  <label>
                    Opponent label
                    <input
                      name="opponent"
                      maxLength={160}
                      value={opponentLabel}
                      onChange={(e) => setOpponentLabel(e.target.value)}
                    />
                  </label>
                  <label>
                    Note
                    <textarea
                      name="note"
                      maxLength={2000}
                      value={noteText}
                      onChange={(e) => setNoteText(e.target.value)}
                    />
                  </label>
                  <label>
                    Metadata JSON
                    <textarea
                      name="json"
                      rows={4}
                      spellCheck={false}
                      maxLength={65536}
                      value={jsonText}
                      onChange={(e) => setJsonText(e.target.value)}
                    />
                  </label>
                  <button className="button button-primary">Import metadata</button>
                </>
              )}
            </fieldset>
          </form>
        </section>
        {data && (
          <div className="signal-stack">
            <section className="panel">
              <h2>Ally champion summary</h2>
              <RateHelp row={data.champion_summary[0]} />
              {!data.champion_summary.length && <p>No ally picks in this window.</p>}
              {data.champion_summary.map((row) => (
                <article key={row.champion_id}>
                  <h3>{row.champion_id}</h3>
                  <Rate row={row} />
                </article>
              ))}
            </section>
            <section className="panel">
              <h2>Scrim history · {data.scrims.length}</h2>
              {data.scrims.map((row) => (
                <article key={row.scrim_id}>
                  <h3>
                    {row.opponent_label || "Opponent unknown"} · {row.patch_id} · {row.ally_side} · {row.outcome}
                  </h3>
                  <span className={`signal-draft-badge ${row.draft_order_known ? "is-known" : "is-pool-only"}`}>
                    {row.draft_order_known && row.draft_id
                      ? `Pick order verified · ${row.draft_id}`
                      : "Pool only · pick order unknown"}
                  </span>
                  <div>Allies · {picks(row.ally_picks)}</div>
                  <div>Opponents · {picks(row.enemy_picks)}</div>
                  <div>
                    {row.played_at_utc ?? "Time unknown"} · {row.source_format} · By {row.author_display_name}
                  </div>
                  {row.note && <p>{row.note}</p>}
                  <details>
                    <summary>File SHA-256</summary>
                    {row.file_sha256}
                  </details>
                  {!blocked && (
                    <button
                      className="button button-secondary"
                      disabled={busy}
                      onClick={() =>
                        void write(async (signal) => {
                          await scrimsApi.remove(auth, row.scrim_id, signal);
                          return "Scrim removed.";
                        })
                      }
                    >
                      Remove
                    </button>
                  )}
                </article>
              ))}
            </section>
          </div>
        )}
      </div>
    </>
  );
}

function HostedPractice() {
  return (
    <section className="panel" aria-label="SoloQ availability">
      <h2>Pro SoloQ early signal</h2>
      <p>Player history is off for this demo. SoloQ sync is disabled. Try the fictional practice example below.</p>
      <p className="body-muted">
        Explore how a coach could review a week of practice. The example uses fictional matches
        and stays separate from professional stage statistics.
      </p>
      <div className="signal-row">
        <a className="button button-secondary" href="/overview/#practice" target="_blank" rel="noopener noreferrer">
          Try the practice example <span className="sr-only">(opens in a new tab)</span>
        </a>
      </div>
    </section>
  );
}

export function SoloqScrimsPanel(props: Props) {
  const [privateView, setPrivate] = useState(false);
  return (
    <section className="signals" aria-label="Practice evidence">
      <div className="signal-row">
        <button className="button button-secondary" aria-pressed={!privateView} onClick={() => setPrivate(false)}>
          Pro SoloQ
        </button>
        <button className="button button-secondary" aria-pressed={privateView} onClick={() => setPrivate(true)}>
          Private Club Scrims
        </button>
      </div>
      {privateView ? <Scrims key={identity(props.auth)} {...props} /> :
        props.auth.auth_mode === "HOSTED_TEAM" ? <HostedPractice /> : <Soloq key={identity(props.auth)} {...props} />}
    </section>
  );
}

export function ForgeSignals(props: Props & { result: DraftForgeEvaluateResponse }) {
  const { result, auth } = props;
  const horizon = { from_patch: result.horizon.effective_from_patch, to_patch: result.horizon.to_patch };
  const query = filters({ ...horizon, league: result.selected_cohort, limit: "3" });
  const locked = result.locked.map((p) => p.champion_id);
  const practice = useEvidence(props, JSON.stringify([query, result.sqlite_sha256, locked]), async (signal) => {
    const cohort = await soloqApi.signals(query, signal);
    // Keep every locked pick on the same seven-day clock, even outside the leaders.
    const rows =
      locked.length && cohort.total_soloq_games
        ? await Promise.all(
            locked.map(async (id) => {
              const leader = cohort.champions.find((c) => c.champion_id === id);
              if (leader) return leader;
              const detail = await soloqApi.signals(
                filters({
                  ...horizon,
                  league: result.selected_cohort,
                  champion_id: id,
                  as_of_utc: cohort.as_of_reference_utc,
                }),
                signal,
              );
              if (detail.sqlite_sha256 !== cohort.sqlite_sha256) throw new Error("Snapshot changed. Refresh Draft Forge.");
              return detail.champions[0] ?? { champion_id: id, games: 0, last_7d_games: 0 };
            }),
          )
        : cohort.champions;
    return { ...cohort, champions: rows };
  });
  const club = useEvidence(props, filters(horizon), (signal) => scrimsApi.list(auth, filters(horizon), signal));
  const solo = practice.data,
    team = club.data;
  return (
    <>
      <section className="panel signal-strip">
        <h3>Pro SoloQ early signal</h3>
        <div>Stage matches · {result.total_matches}. SoloQ is a separate early signal.</div>
        {practice.status}
        {solo &&
          (auth.auth_mode === "HOSTED_TEAM" ? (
            <p>Player history is off for this demo.</p>
          ) : solo.sqlite_sha256 !== result.sqlite_sha256 ? (
            "Snapshot changed. Refresh Draft Forge."
          ) : (
            <div>
              PRO_PLAYER_SOLOQ · {solo.configured ? solo.total_soloq_games + " verified games" : "KB not configured"}
              <Window horizon={solo.horizon} />
              {solo.champions.map((c) => (
                <div key={c.champion_id}>
                  {c.champion_id} · {c.games} games · {c.last_7d_games} in 7 days
                </div>
              ))}
            </div>
          ))}
      </section>
      <section className="panel signal-strip">
        <h3>Private club scrims</h3>
        {club.status}
        {team && (
          <div>
            Private practice · Team only ·{" "}
            {team.team_required ? "Select a team" : team.owner_team_id + " · " + team.scrims.length + " scrims"}
            <details>
              <summary>Scrim source details</summary>
              {team.source_cohort} · {team.visibility} · {team.live_scrim_telemetry_status}
            </details>
            {!team.team_required && <Window horizon={team.horizon} />}
            {!team.team_required &&
              result.locked.map((p) => (
                <div key={p.champion_id}>
                  {p.champion_id} · {team.champion_summary.find((c) => c.champion_id === p.champion_id)?.games ?? 0}{" "}
                  ally games
                </div>
              ))}
          </div>
        )}
      </section>
    </>
  );
}
