import { useConfirmation } from "./ConfirmDialog";
// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { IconBase } from "./components/icons";
import { WinRate, WinRateNote } from "./WinRate";
import { gameCount, stageCount, winRecord } from "./sampleSize";
import { lazy, Suspense, useEffect, useLayoutEffect, useMemo, useRef, useState, type FormEvent } from "react";
import type {
  AuthStatusResponse,
  BlueprintSlot,
  CatalogChampion,
  CopilotForgeContext,
  DraftForgeEvaluateRequest as Query,
  DraftForgeEvaluateResponse as Result,
  ForgeCandidate,
  ForgePair,
  LeagueCohort,
  OpponentFrame,
  PatchRegimesResponse,
  PlaybookBlueprintView as Blueprint,
  RosterComfortOverrideView as Comfort,
  ScoutingTeamsResponse,
  SortBy,
  StructuralPassport,
  WorkspaceSnapshot,
} from "../../contracts/generated/http";
import { api as coreApi, ApiError, draftForgeApi, kbApi, playbookApi } from "./api";
import { ChampionChip, ChampionPortrait } from "./Champion";
import { RoleMark, lanes, roleOrder as roles } from "./RoleMark";
import { HandoffFields, handoffFields, handoffHint } from "./PlaybookHandoff";
import { ForgeSignals } from "./SoloqScrimsPanel";
import { readStorage, writeStorage } from "./storage";
import { useCopilotDirective, useDisplayedSubject, useWorkspaceShell } from "./WorkspaceShellContext";
import { KitComparison } from "./ChampionKitCard";
import { Button, useModalDialog, words } from "./WorkspaceUi";
import "./draft-forge.css";

const StrategicAgentPanel = lazy(() => import("./StrategicAgentPanel"));

type Role = BlueprintSlot["role"];
type RailRole = "ALL" | Role;
type Branch = "A" | "B";
type DrawerTab = "patch" | "opponent" | "playbooks" | "ask";
type Write = (action: (signal: AbortSignal) => Promise<void>) => void;

const PINS_STORAGE_KEY = "kairon-rift.forge-pins.v1";
const railRoles: RailRole[] = ["ALL", ...roles];
const leagues: LeagueCohort[] = ["ALL_TIER1", "LCK", "LPL", "LEC", "LCP", "LCS"];
const sortLabels: Record<SortBy, string> = {
  PRESENCE: "Role games", WIN_RATE: "Win rate", BLIND_PICK: "Blind Pick", SYNERGY: "Synergy",
  STRUCTURAL_FIT: "Structural Fit", COACH_COMFORT: "Roster Comfort",
};
const primarySorts: SortBy[] = ["PRESENCE", "WIN_RATE", "SYNERGY"];
const shortSortLabels = { ...sortLabels, BLIND_PICK: "Blind", STRUCTURAL_FIT: "Fit", COACH_COMFORT: "Comfort" };
const tiers = ["SIGNATURE", "COMFORT", "PRACTICING", "AVOID"] as const;
const pct = (n: number | null) => (n == null ? "—" : (100 * n).toFixed(1) + "%");
const numeric = (n: number | null) => (n == null ? "—" : n.toFixed(2));
const counts = (data: Record<string, number>) =>
  Object.entries(data)
    .map(([key, n]) => words(key) + " " + n)
    .join(" · ") || "Unknown";

function readInitialPins(key: string): string[] {
  try {
    const raw = readStorage("localStorage", key);
    const parsed = raw ? JSON.parse(raw) : [];
    if (!Array.isArray(parsed)) return [];
    return parsed.filter((item): item is string => typeof item === "string" && item.length > 0);
  } catch {
    return [];
  }
}

function pctSplit(value: number | null) {
  return value == null ? "—" : +value.toFixed(1) + "%";
}

function EvidenceDetails({ row }: { row: ForgeCandidate | ForgePair }) {
  return <>
    {row.wilson_95 && <div>95% range · {row.wilson_95.map(pct).join("–")}</div>}
    <div>{row.lane_delta_15m_avg !== null && row.lane_delta_15m_n > 0
      ? <>Gold gap at 15 min · {row.lane_delta_15m_avg}g across {gameCount(row.lane_delta_15m_n)}</>
      : "Gold at 15 min unavailable"}</div>
  </>;
}

function Evidence({ row }: { row: ForgePair }) {
  return (
    <div className="forge-evidence">
      <b>
        {winRecord(row.wins, row.games)}
      </b>{" "}
      ·{" "}
      {row.wilson_95 ? <span className="kr-rate-pair">Smoothed win rate <WinRate value={row.shrunk_win_rate} /></span> : "No measured rate"}
      {row.sparse_support && <span className="forge-warning">Low sample</span>}
      <EvidenceDetails row={row} />
    </div>
  );
}

function PairList({ rows, vs = false }: { rows: ForgePair[]; vs?: boolean }) {
  return (
    <>
      {rows.map((row) => (
        <div className="forge-pair" key={row.ally_id + "/" + row.champion_id + "/" + (row.other_role ?? "")}>
          <strong>
            {row.ally_id} {vs ? "vs" : "+"} {row.champion_id}
          </strong>
          {" · "}
          <RoleMark lane={row.ally_role} /> / {row.other_role ? <RoleMark lane={row.other_role} /> : "Open role"}
          <Evidence row={row} />
        </div>
      ))}
    </>
  );
}

function CandidateDetails({ candidate: c }: { candidate: ForgeCandidate }) {
  const [open, setOpen] = useState(false);
  return (
    <details className="forge-card-details" onToggle={event => setOpen(event.currentTarget.open)} onKeyDown={event => {
      if (event.key !== "Escape" || !event.currentTarget.open) return;
      event.preventDefault();
      event.stopPropagation();
      event.currentTarget.open = false;
      event.currentTarget.querySelector("summary")?.focus({ preventScroll: true });
    }}>
      <summary>
        Fit &amp; pairs · {!c.structural_profile ? "Unknown" :
          c.gaps_closed.length + " closed · " + c.gaps_introduced.length + " introduced"}
        {c.sparse_support && <span className="forge-warning">Low sample</span>}
      </summary>
      {open && <>
        <p>{c.structural_profile?.tags.join(" · ") || "No profile"} · Blind {pct(c.blind_rate)}</p>
        <p>{gameCount(c.games)} in role · {c.bans} {c.bans === 1 ? "ban" : "bans"} across all roles</p>
        <EvidenceDetails row={c} />
        {!!c.gaps_introduced.length && <p>Introduced · {c.gaps_introduced.map(words).join(", ")}</p>}
        {!!c.gaps_closed.length && <p>Closed · {c.gaps_closed.map(words).join(", ")}</p>}
        <p>{c.objective_score_basis}</p>
        <PairList rows={c.synergies} />
        <PairList rows={c.matchups} vs />
      </>}
    </details>
  );
}

function Attribution({ note }: { note?: Comfort | null }) {
  return (
    note && (
      <div className="forge-note">
        <strong>{note.comfort_tier}</strong> · {note.scope} · {note.coach_weight_delta}
        <div>COACH_OVERRIDE · By {note.author_display_name}</div>
        <time>{note.updated_at_utc}</time>
      </div>
    )
  );
}

function Passport({ value: p }: { value: StructuralPassport }) {
  return (
    <>
      <p className="forge-passport-meta">
        {(p.evaluated_slots < 5 || p.structural_coverage_count < p.evaluated_slots) && "Provisional · "}
        {p.structural_coverage_count} / {p.evaluated_slots} profiles · Data Dragon {p.ddragon_build ?? "unavailable"}
      </p>
      <strong>
        {words(p.damage_profile_label)} · AD {pctSplit(p.damage_ad_avg_pct)} / AP {pctSplit(p.damage_ap_avg_pct)}
      </strong>
      {p.damage_ad_avg_pct != null && (
        <div className="forge-split" aria-hidden="true">
          <div style={{ width: p.damage_ad_avg_pct + "%" }} />
        </div>
      )}
      <p>
        Engage {numeric(p.engage_max)} max · {numeric(p.engage_avg)} avg · Peel {numeric(p.disengage_max)} max
      </p>
      <div className="forge-passport-bands">
        <span>Range · {counts(p.range_counts)}</span>
        <span>Waveclear · {counts(p.waveclear_counts)}</span>
        <span>Scaling · {counts(p.scaling_counts)}</span>
      </div>
      {p.gaps.map((gap) => (
        <div className="forge-gap" key={gap.code}>
          <strong>{gap.remediation_hint}</strong>
          <p>{gap.summary}</p>
          <details><summary>Diagnostic code</summary><code>{gap.code}</code></details>
        </div>
      ))}
    </>
  );
}

function ComfortEditor({
  auth,
  canWrite,
  records,
  universe,
  write,
  refresh,
}: {
  auth: AuthStatusResponse;
  canWrite: boolean;
  records: Comfort[];
  universe: string[];
  write: Write;
  refresh: () => void;
}) {
  const [scope, setScope] = useState<"PERSONAL" | "TEAM">("PERSONAL");
  const [slot, setSlot] = useState<Role>("TOP");
  const [id, setId] = useState("");
  const blocked = scope === "TEAM" && !canWrite;
  const selected = records.find((r) => r.scope === scope && r.champion_id === id && r.player_slot === slot);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    write(async (signal) => {
      await draftForgeApi(auth).save(
        {
          scope,
          player_slot: slot,
          champion_id: id,
          player_label: String(values.get("player")),
          note: String(values.get("note")),
          comfort_tier: values.get("tier") as Comfort["comfort_tier"],
          coach_weight_delta: Number(values.get("weight")),
        },
        signal,
      );
      if (!signal.aborted) refresh();
    });
  }

  return (
    <section className="panel">
      <h3>Roster comfort</h3>
      <p className="forge-muted">COACH_OVERRIDE · Personal takes priority. Only roster sorting uses weights.</p>
      <form onSubmit={submit}>
        <div className="forge-fields">
          <label>
            Scope
            <select value={scope} onChange={(e) => setScope(e.target.value as typeof scope)}>
              <option>PERSONAL</option>
              <option>TEAM</option>
            </select>
          </label>
          <label>
            Player slot
            <select value={slot} onChange={(e) => setSlot(e.target.value as Role)}>
              {roles.map((r) => (
                <option key={r}>{r}</option>
              ))}
            </select>
          </label>
        </div>
        <label>
          Champion ID
          <input
            list="forge-ids"
            required
            pattern="[A-Za-z0-9][A-Za-z0-9._:\-]*"
            maxLength={160}
            value={id}
            onChange={(e) => setId(e.target.value)}
          />
        </label>
        <datalist id="forge-ids">
          {universe.map((c) => (
            <option key={c} value={c} />
          ))}
        </datalist>
        {blocked && <p>Coach/Analyst authority required</p>}
        <fieldset disabled={blocked} key={selected?.updated_at_utc ?? scope + slot + id}>
          <label>
            Player label
            <input name="player" maxLength={120} defaultValue={selected?.player_label} />
          </label>
          <div className="forge-fields">
            <label>
              Comfort tier
              <select name="tier" defaultValue={selected?.comfort_tier ?? "COMFORT"}>
                {tiers.map((t) => (
                  <option key={t}>{t}</option>
                ))}
              </select>
            </label>
            <label>
              Weight adjustment
              <input
                name="weight"
                type="number"
                required
                min="-1"
                max="1"
                step="any"
                defaultValue={selected?.coach_weight_delta ?? 0}
              />
            </label>
          </div>
          <label>
            Coach note
            <textarea name="note" maxLength={400} defaultValue={selected?.note} />
          </label>
          <Button type="submit">Save comfort</Button>
        </fieldset>
      </form>
      {records
        .filter((r) => r.scope === scope)
        .map((r) => (
          <div className="forge-pair" key={r.override_id}>
            <b>
              {r.champion_id} · {r.player_slot} {r.player_label}
            </b>
            <Attribution note={r} />
            <p>{r.note}</p>
            <div className="forge-row">
              <Button
                variant="secondary"
                disabled={blocked}
                onClick={() => {
                  setSlot(r.player_slot);
                  setId(r.champion_id);
                }}
              >
                Edit {r.champion_id}
              </Button>
              <Button
                variant="ghost"
                disabled={blocked}
                onClick={() =>
                  write(async (signal) => {
                    await draftForgeApi(auth).remove(r.override_id, signal);
                    if (!signal.aborted) refresh();
                  })
                }
              >
                Remove override {r.champion_id}
              </Button>
            </div>
          </div>
        ))}
    </section>
  );
}

type Props = {
  onAsk?: (context: CopilotForgeContext) => void;
  auth: AuthStatusResponse;
  state: WorkspaceSnapshot | null;
  disabled?: boolean;
  hidden?: boolean;
  onAuthError: (error: unknown) => void;
  onProposal?: (state: WorkspaceSnapshot) => void;
};

function BlueprintActions({
  auth,
  state,
  onProposal,
  write,
  canWrite,
  query,
  result,
}: Props & {
  write: Write;
  canWrite: boolean;
  query: Query;
  result?: Result;
}) {
  const [saved, setSaved] = useState<{ key: string; record: Blueprint }>();
  const [message, setMessage] = useState("");
  const frame = { ...query.opponent_frame, preparation_exclusions: query.unavailable_champions ?? [] };
  const hint = handoffHint(state, query.ally_slots ?? [], frame);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!result) return;
    const action = (event.nativeEvent as SubmitEvent).submitter?.getAttribute("value") ?? "save";
    const form = new FormData(event.currentTarget);
    const options = handoffFields(form);
    form.delete("pick_order");
    form.delete("reserve_pick");
    const data = Object.fromEntries(form);
    const fields = {
      ...data,
      ally_slots: query.ally_slots,
      league_cohort: query.league,
      from_patch: result.horizon.effective_from_patch,
      opponent_frame: frame,
      patch_id:
        result.horizon.to_patch ??
        result.locked.find((c) => c.structural_profile)?.structural_profile?.patch_id ??
        state?.context.patch_id ??
        result.horizon.effective_from_patch ??
        "unversioned",
      structural_passport: result.structural_passport,
      scope: "PERSONAL",
    };
    const key = JSON.stringify(fields);
    setMessage("");
    write(async (signal) => {
      const api = playbookApi(auth);
      let record = saved?.key === key ? saved.record : undefined;
      if (!record || (action === "save" && record.scope !== "PERSONAL")) {
        const personal = await api.save("", fields, signal);
        if (signal.aborted || "workspace" in personal) return;
        record = personal;
        setSaved({ key, record });
      }
      if (action === "publish" && record.scope === "PERSONAL") {
        const team = await api.save(
          "/" + record.blueprint_id + "/publish",
          { expected_version: record.version },
          signal,
        );
        if (signal.aborted || "workspace" in team) return;
        record = team;
        setSaved({ key, record });
      }
      if (action === "send" && state && onProposal) {
        const sent = await api.save(
          "/" + record.blueprint_id + "/send-to-workspace",
          {
            ...options,
            expected_version: record.version,
            workspace_id: state.workspace_id,
            expected_state_version: state.context.state_version,
            context_ref: state.context_ref,
          },
          signal,
        );
        if (!signal.aborted && "workspace" in sent) onProposal(sent.workspace);
        return;
      }
      setMessage(
        (record.scope === "TEAM" ? "Team Playbook" : "Personal Sandbox") +
          " · " +
          record.status +
          " · " +
          record.title,
      );
    });
  }

  return (
    <form className="panel" onSubmit={submit}>
      <h3>Save blueprint</h3>
      <label>
        Title
        <input name="title" maxLength={160} required />
      </label>
      <label>
        Win condition
        <textarea name="win_condition" required maxLength={400} />
      </label>
      <label>
        Fallback plan
        <textarea name="fallback_plan" required maxLength={400} />
      </label>
      <button className="button button-secondary" value="save" disabled={!result}>
        Save to Personal Sandbox
      </button>
      <button className="button button-secondary" value="publish" disabled={!result || !canWrite}>
        Publish to Team Playbook
      </button>
      {!canWrite && <p>Coach/Analyst authority required for team actions.</p>}
      <p className="forge-muted">
        {hint ||
          "Send shares the full preparation with your team for review. Two picks compare alternatives. Three or more stay together. No automatic lock or activation."}
      </p>
      {state && !hint && <HandoffFields state={state} slots={query.ally_slots ?? []} frame={frame} />}
      <button
        className="button button-primary"
        value="send"
        disabled={!state || !canWrite || !result || Boolean(hint)}
      >
        Send to Series Workspace
      </button>
      {message && <p role="status">{message}</p>}
    </form>
  );
}

export function DraftForgePanel(props: Props) {
  const confirm = useConfirmation();
  const { state, auth, onAuthError, disabled, hidden = false } = props;
  const guest = !auth.authenticated;
  const { forgeHandoff, clearForgeHandoff, navigateView } = useWorkspaceShell();

  const [branch, setBranch] = useState<Branch>("A");
  const [savedTrees, setTrees] = useState<{ A: BlueprintSlot[]; B?: BlueprintSlot[] }>({ A: [] });
  const [target, setTarget] = useState<Role>("TOP");
  const [railRole, setRailRole] = useState<RailRole>("TOP");
  const [showOffMeta, setShowOffMeta] = useState(false);
  const sorts = (Object.keys(sortLabels) as SortBy[]).filter(id => !guest || id !== "COACH_COMFORT");
  const [drawerTab, setDrawerTab] = useState<DrawerTab>("opponent");
  const pinsKey = guest ? PINS_STORAGE_KEY + ".guest" : PINS_STORAGE_KEY;
  const [pins, setPins] = useState<string[]>(() => readInitialPins(pinsKey));
  const [priorityBans, setPriorityBans] = useState<NonNullable<typeof forgeHandoff>["priorityBans"]>();
  const [handoffBanner, setHandoffBanner] = useState<string>("");

  const [mode, setMode] = useState<NonNullable<OpponentFrame["mode"]>>(state && !state.synthetic ? "WORKSPACE_SCOUTING" : "NONE");
  const [scoutingTeamId, setScoutingTeamId] = useState<string | null>(null);
  const [teamSource, setTeamSource] = useState<boolean | null>(null);
  const previousSeries = useRef(state?.workspace_id);
  useEffect(() => {
    if (previousSeries.current === state?.workspace_id) return;
    previousSeries.current = state?.workspace_id;
    setScoutingTeamId(null);
    if (!forgeHandoff) setMode(state && !state.synthetic ? "WORKSPACE_SCOUTING" : "NONE");
  }, [state?.workspace_id, state?.synthetic, forgeHandoff]);
  const [scoutingTeams, setScoutingTeams] = useState<ScoutingTeamsResponse["teams"]>([]);
  const [regimes, setRegimes] = useState<PatchRegimesResponse | null>(null);
  const [savedEnemy, setEnemy] = useState<BlueprintSlot[]>([]);
  const [bans, setBans] = useState<string[]>([]);
  type Snapshot = {
    allies: BlueprintSlot[]; enemies: BlueprintSlot[]; priority: typeof priorityBans;
    target: Role; mode: typeof mode; exclusions: string[]; revision: number;
  };
  const history = useRef<Record<Branch, Snapshot[]>>({ A: [], B: [] });
  const inactive = useRef<Snapshot | null>(null);
  const clonedFrom = useRef<Partial<Record<Branch, Branch>>>({});
  const [revision, setRevision] = useState(0);
  const [blocked, setBlocked] = useState<string[]>([]);
  const [league, setLeague] = useState<LeagueCohort>("ALL_TIER1");
  const [sort, setSort] = useState<SortBy>("PRESENCE");
  const [poolExpanded, setPoolExpanded] = useState(false);
  const [inspectorOpen, setInspectorOpen] = useState(false);
  const canvas = useRef<HTMLDivElement>(null);
  const previewRole = useRef<Role | null>(null);
  const poolAnchor = useRef<{ card: HTMLElement; scroller: HTMLElement; top: number } | null>(null);
  const [moreSorts, setMoreSorts] = useState(false);
  const [patch, setPatch] = useState({ from: "", to: "" });
  const [search, setSearch] = useState("");
  const [catalog, setCatalog] = useState<CatalogChampion[]>([]);
  const [edition, setEdition] = useState<{ build: string | null; locale: string }>();
  const [inspect, setInspect] = useState<string>();
  const [compareFrom, setCompareFrom] = useState<string>();
  const kitDialog = useModalDialog(() => setInspect(undefined), Boolean(inspect && !hidden));
  useEffect(() => { if (hidden) setInspect(undefined); }, [hidden]);
  const [records, setRecords] = useState<Comfort[]>([]);
  const [snapshot, setSnapshot] = useState<{ key: string; data: Result }>();
  const [comparison, setComparison] = useState<{ key: string; data?: Result; pending?: Query }>();
  const [error, setError] = useState("");
  const searchBox = useRef<HTMLInputElement>(null);
  const [refresh, setRefresh] = useState(0);
  const [writing, setWriting] = useState(false);
  const pending = useRef<AbortController | null>(null);
  const lastHandoff = useRef<typeof forgeHandoff>(null);

  const api = draftForgeApi(auth);
  const canWrite =
    auth.allowed_operations.includes("workspace.assess") &&
    Boolean(auth.auth_mode === "LOCAL_LOOPBACK" || auth.principal?.team_id);
  const seriesPool = useMemo(() => new Map(state?.draft.pool.map(c => [c.champion_id, c])), [state]);
  const eligible = (id: string) => !bans.includes(id) && (!state || !!seriesPool.get(id)?.available);
  function explain(id: string) {
    const row = seriesPool.get(id);
    const prior = row?.reasons.find(reason => reason.startsWith("FEARLESS_"));
    const reason = prior ? "Fearless · picked in Game " + prior.split("_")[2]
      : bans.includes(id) ? "manual exclusion" : !row ? "outside this series pool"
      : row.reasons.includes("CURRENT_MAP_BAN") ? "banned this game" : "picked this game";
    return (row?.name ?? id) + " (" + reason + ")";
  }
  // Sanitize synchronously, including the hidden comparison and the first render after a map change.
  const valid = (s: BlueprintSlot) => eligible(s.champion_id);
  const trees = { A: savedTrees.A.filter(valid), B: savedTrees.B?.filter(valid) };
  const slots = trees[branch] ?? [];
  const other = branch === "A" ? "B" : "A";
  const open = roles.filter((role) => !slots.some((s) => s.role === role));
  const next = open.includes(target) ? target : open[0] ?? null;
  const enemy = savedEnemy.filter(s => valid(s) && !slots.some(a => a.champion_id === s.champion_id));
  const fearless = state?.draft.pool.filter(c => c.reasons.some(r => r.startsWith("FEARLESS_"))) ?? [];
  // Keep map restrictions separate from reusable playbook exclusions. The server reads the current pool.
  const unavailable = [...new Set(bans)];
  useEffect(() => {
    const removed = [...savedTrees.A, ...(savedTrees.B ?? []), ...savedEnemy].filter(s => !valid(s));
    if (!removed.length) return;
    setBlocked([...new Set(removed.map(s => explain(s.champion_id)))]);
    setTrees(trees);
    setRevision(n => n + 1);
    setEnemy(savedEnemy.filter(valid));
  }, [savedTrees, savedEnemy, seriesPool, bans]);

  const opponent = state?.series.teams.find(t => t.team_id !== state.context.perspective.team_id);
  const matchingArchiveId = state && !state.synthetic && teamSource === false ? opponent?.team_id : undefined;
  const requestedTeamId = scoutingTeamId ?? matchingArchiveId;
  const effectiveScoutingTeamId =
    requestedTeamId && scoutingTeams.some((t) => t.team_id === requestedTeamId)
      ? requestedTeamId
      : !state && mode === "WORKSPACE_SCOUTING"
        ? scoutingTeams[0]?.team_id ?? ""
        : "";

  const bindWorkspacePool = Boolean(state?.workspace_id);

  const frame: OpponentFrame =
    mode === "MANUAL_DRAFT"
      ? { mode, slots: enemy as OpponentFrame["slots"] }
      : mode === "WORKSPACE_SCOUTING" && (bindWorkspacePool || effectiveScoutingTeamId)
        ? {
            mode,
            ...(bindWorkspacePool && state?.workspace_id ? { workspace_id: state.workspace_id } : {}),
            ...(effectiveScoutingTeamId ? { scouting_team_id: effectiveScoutingTeamId } : {}),
          }
        : { mode: "NONE" };

  const context = {
    league,
    from_patch: patch.from || null,
    to_patch: patch.to || null,
    pool_workspace_id: bindWorkspacePool ? state?.workspace_id : null,
    opponent_frame: frame,
    unavailable_champions: unavailable,
  };
  const query: Query = {
    ...context,
    ally_slots: slots as Query["ally_slots"],
    next_role: railRole !== "ALL" && open.includes(railRole) ? railRole : next,
    sort_by: sort,
    // Filter the current ranking locally so partial display names and IDs work without a request per key.
    limit: 200,
  };
  const key = JSON.stringify([query, refresh, state?.context_ref]);
  const comparisonKey = JSON.stringify([context, trees[other], state?.context_ref]);
  const result = snapshot?.key === key ? snapshot.data : undefined;
  const previous =
    comparison?.key === comparisonKey && comparison.data && result &&
    comparison.data.sqlite_sha256 === result.sqlite_sha256 &&
    comparison.data.horizon.active_reset_patch === result.horizon.active_reset_patch
      ? comparison.data
      : undefined;
  const universe = snapshot?.data.universe ?? [];
  const reload = () => setRefresh((n) => n + 1);

  const overrideByChampion = useMemo(() => {
    const map = new Map<string, Comfort>();
    for (const rec of records) {
      const existing = map.get(rec.champion_id);
      if (!existing || (rec.scope === "PERSONAL" && existing.scope !== "PERSONAL")) {
        map.set(rec.champion_id, rec);
      }
    }
    return map;
  }, [records]);

  function failure(reason: unknown) {
    if (reason instanceof ApiError && (reason.status === 401 || reason.code === "FORBIDDEN_TEAM")) {
      setSnapshot(undefined);
      setRecords([]);
      onAuthError(reason);
    } else setError(reason instanceof Error ? reason.message : "Could not verify this change.");
  }

  // A read-only pool filter has a separate return point. It never consumes a
  // rehearsal undo or changes the role the coach is filling.
  type PoolReturn = {
    railRole: RailRole; sort: SortBy; patch: typeof patch; search: string; showOffMeta: boolean;
    focus: Element | null; rail: number; pool: number; page: number;
  };
  const [priorPool, setPriorPool] = useState<PoolReturn>();
  const restorePool = useRef<PoolReturn | undefined>(undefined);
  useEffect(() => {
    setPriorPool(undefined);
    restorePool.current = undefined;
  }, [hidden, revision, state?.workspace_id]);

  useLayoutEffect(() => {
    const previous = restorePool.current;
    if (!previous || (!result && !error)) return;
    const rail = searchBox.current?.closest(".forge-rail");
    rail?.scrollTo(0, previous.rail);
    rail?.querySelector(".forge-pool-section")?.scrollTo(0, previous.pool);
    window.scrollTo(0, previous.page);
    const focus = previous.focus;
    (focus instanceof HTMLElement && focus.isConnected ? focus : searchBox.current)?.focus({ preventScroll: true });
    restorePool.current = undefined;
  }, [result, error, priorPool]);

  useCopilotDirective("forge", directive => {
    if (directive.kit) {
      if (catalog.some(c => c.id === directive.kit) && (!directive.compareTo || edition?.build === directive.compareTo)) {
        setCompareFrom(directive.compareFrom);
        setInspect(directive.kit);
      }
      return;
    }
    if (directive.role || directive.sortBy || directive.patch || directive.championSearch || search) {
      const rail = searchBox.current?.closest(".forge-rail");
      setPriorPool({ railRole, sort, patch, search, showOffMeta, focus: document.activeElement,
        rail: rail?.scrollTop ?? 0, pool: rail?.querySelector(".forge-pool-section")?.scrollTop ?? 0,
        page: window.scrollY });
    }
    if (directive.role) {
      setRailRole(directive.role);
      setShowOffMeta(false);
    }
    if (directive.sortBy) setSort(directive.sortBy);
    if (directive.patch) setPatch({ from: directive.patch, to: directive.patch });
    setSearch(directive.championSearch ?? "");
  }, !hidden && !!edition);

  function capture(): Snapshot {
    return { allies: slots, enemies: enemy, priority: priorityBans, target, mode, exclusions: bans, revision };
  }

  function checkpoint(which = branch, before = capture()) {
    history.current[which] = [...history.current[which].slice(-49), before];
    setRevision(n => n + 1);
  }

  function restore(before: Snapshot) {
    setEnemy(before.enemies);
    setPriorityBans(before.priority);
    setBans(before.exclusions);
    setMode(before.mode);
    setTarget(before.target);
    setRailRole(before.target);
    setSearch("");
    setBlocked([]);
    setHandoffBanner("");
    setRevision(n => Math.max(n, before.revision) + 1);
  }

  function undo(): string | undefined {
    const before = history.current[branch].at(-1);
    if (!before) return "No previous edit in this branch.";
    if (state && [...before.allies, ...before.enemies, ...(before.priority ?? [])].some(
      s => !seriesPool.get(s.champion_id)?.available)) return "The series pool changed. Review the earlier slots manually.";
    history.current[branch].pop();
    setTrees({ ...savedTrees, [branch]: before.allies });
    restore(before);
  }

  async function applyRehearsal(payload: NonNullable<typeof forgeHandoff>): Promise<string | undefined> {
    const action = payload.rehearsal!;
    if (disabled || hidden) return "Open the current Forge workspace first.";
    if (action.base_revision != null && action.base_revision !== revision) return "Branch edited. Ask again.";
    const destination = action.target_branch ?? branch;
    const copying = action.operation === "copy_to_branch";
    const empty: Snapshot = { ...capture(), allies: [], enemies: [], priority: [], target: "TOP" };
    if (action.operation === "undo") return destination === branch ? undo() : "Open the requested branch first.";
    if (copying && destination === branch) return "Choose the other branch.";
    const current = capture();
    const prior = destination === branch ? current : inactive.current ?? empty;
    if (action.base_revision == null && (prior.allies.length || prior.enemies.length || prior.priority?.length))
      return "Open the existing branch and request an updated preview.";
    const base = copying ? current : prior;
    const removing = action.operation === "remove";
    const incoming = [...payload.allySlots, ...payload.enemySlots];
    const moving = new Set(incoming.map(s => s.champion_id));
    const errors: string[] = [];
    function merge(existing: BlueprintSlot[], picks: typeof payload.allySlots) {
      if (removing) {
        for (const p of picks) if (!existing.some(s => s.role === p.role && s.champion_id === p.champion_id))
          errors.push(p.champion_id + " is not in that slot.");
        return existing.filter(s => !moving.has(s.champion_id));
      }
      const remaining = existing.filter(s => !picks.some(p => p.role === s.role) &&
        (action.operation !== "replace" || !moving.has(s.champion_id)));
      return [...remaining, ...picks.map(({ role, champion_id }) => ({ role, champion_id, note: "" }))];
    }
    const allies = merge(base.allies, payload.allySlots);
    const enemies = merge(base.enemies, payload.enemySlots);
    const priority = payload.priorityBans?.length ? payload.priorityBans : base.priority;
    const ids = new Set<string>();
    for (const {champion_id: id} of [...allies, ...enemies, ...(priority ?? [])]) {
      if (ids.has(id)) errors.push(id + " conflicts with another pick or ban.");
      if (!catalog.some(c => c.id === id) || base.exclusions.includes(id) || (state && !seriesPool.get(id)?.available))
        errors.push(explain(id));
      ids.add(id);
    }
    if (errors.length) return errors.join(" ");
    if (copying && (prior.allies.length || prior.enemies.length || prior.priority?.length) &&
        !await confirm("Replace Branch " + destination + " with this copy? Undo will restore the previous branch.", "Replace branch"))
      return "Copy cancelled.";
    const nextBoard: Snapshot = { ...base, allies, enemies, priority, mode: enemies.length ? "MANUAL_DRAFT" : base.mode,
      target: roles.find(r => !allies.some(s => s.role === r)) ?? base.target };
    const copyAfter = action.copy_after_stage;
    const otherBoard = destination === branch ? inactive.current : current;
    if (copyAfter && otherBoard && (otherBoard.allies.length || otherBoard.enemies.length || otherBoard.priority?.length) &&
        !await confirm("Replace the other branch with the staged lineup? Undo will restore its previous state.", "Replace branch"))
      return "Copy cancelled.";
    if (copying || copyAfter) {
      // Evaluate the copied source against its own opponent and exclusions.
      const source = copyAfter ? nextBoard : current;
      const compared = {
        ...context,
        opponent_frame: source.mode === "MANUAL_DRAFT"
          ? { mode: source.mode, slots: source.enemies as OpponentFrame["slots"] } : frame,
        unavailable_champions: [...new Set(source.exclusions)],
      };
      const data = copyAfter ? undefined : result;
      setComparison({
        key: JSON.stringify([compared, source.allies, state?.context_ref]),
        data,
        pending: data || !source.allies.length ? undefined : {
          ...query, ...compared, ally_slots: source.allies as Query["ally_slots"],
          next_role: roles.find(r => !source.allies.some(s => s.role === r)) ?? null,
        },
      });
    }
    checkpoint(destination, prior);
    if (copyAfter) {
      const second = destination === "A" ? "B" : "A";
      checkpoint(second, branch === second ? current : inactive.current ?? empty);
      inactive.current = nextBoard;
      setTrees({ A: allies, B: allies });
      setBranch(second);
    } else {
      if (destination !== branch) inactive.current = current;
      setTrees({ ...savedTrees, [destination]: allies });
      setBranch(destination);
    }
    restore(nextBoard);
    setHandoffBanner(payload.sourceLabel);
    return undefined;
  }

  // Accept each preparation handoff once. Preserve map restrictions on both sides.
  useEffect(() => {
    if (!forgeHandoff || forgeHandoff === lastHandoff.current) return;
    if (forgeHandoff.rehearsal && (!edition || hidden)) return;
    lastHandoff.current = forgeHandoff;
    if (forgeHandoff.rehearsal) {
      void applyRehearsal(forgeHandoff).then(reason => {
        clearForgeHandoff();
        forgeHandoff.acknowledge?.({ applied: !reason, actualView: "forge", reason });
      });
      return;
    }
    checkpoint();
    const incomingAllies: BlueprintSlot[] = forgeHandoff.allySlots.map((s) => ({
      role: s.role,
      champion_id: s.champion_id,
      note: "",
    }));
    const incomingEnemies: BlueprintSlot[] = forgeHandoff.enemySlots.map((s) => ({
      role: s.role,
      champion_id: s.champion_id,
      note: "",
    }));
    const rejected = [...incomingAllies, ...incomingEnemies].filter(s => !valid(s));
    setBlocked(rejected.map(s => words(s.role) + " · " + explain(s.champion_id)));
    const imported = incomingAllies.filter(valid);
    const opponents = incomingEnemies.filter(valid);
    const usedIds = new Set([...imported, ...opponents].map(s => s.champion_id));
    // A saved blueprint opens as authored. Matchups may supplement an existing rehearsal.
    const merged = forgeHandoff.source === "playbook" ? imported : [...imported, ...slots.filter(s => !usedIds.has(s.champion_id) &&
      !imported.some(i => i.role === s.role))];
    setTrees({ ...trees, [branch]: merged });
    setMode(forgeHandoff.source === "playbook" && !opponents.length ? "NONE" : "MANUAL_DRAFT");
    setEnemy(opponents);
    setSearch("");
    if (forgeHandoff.league && leagues.includes(forgeHandoff.league as LeagueCohort)) {
      setLeague(forgeHandoff.league as LeagueCohort);
    }
    if (forgeHandoff.fromPatch !== undefined || forgeHandoff.toPatch !== undefined) {
      setPatch({
        from: forgeHandoff.fromPatch ?? "",
        to: forgeHandoff.toPatch ?? "",
      });
    }
    const nextOpen = incomingAllies.find(s => !valid(s) && !merged.some(m => m.role === s.role))?.role ?? roles.find((r) => !merged.some((s) => s.role === r));
    selectRole(nextOpen ?? "TOP");
    setPriorityBans(forgeHandoff.priorityBans);
    const prefix = forgeHandoff.source === "playbook" || forgeHandoff.source === "copilot" ? "" :
      forgeHandoff.source === "clash" ? "Clash · " : "Matchups reference · ";
    setHandoffBanner(prefix + forgeHandoff.sourceLabel);
    setDrawerTab("opponent");
    clearForgeHandoff();
  }, [branch, clearForgeHandoff, forgeHandoff, edition, hidden]);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    kbApi
      .catalog(signal)
      .then((data) => {
        if (!signal.aborted) {
          setCatalog(data.champions);
          setEdition({ build: data.version, locale: data.locale });
        }
      })
      .catch((reason) => {
        if (
          !signal.aborted &&
          reason instanceof ApiError &&
          (reason.status === 401 || reason.code === "FORBIDDEN_TEAM")
        ) {
          failure(reason);
        }
      });
    coreApi
      .patchRegimes(signal)
      .then((data) => {
        if (!signal.aborted) setRegimes(data);
      })
      .catch(() => {
        // Patch regimes metadata is auxiliary; core evaluation still succeeds.
      });
    return () => {
      controller.abort();
      pending.current?.abort();
    };
  }, [auth]);

  useEffect(() => {
    if (guest) return;
    const controller = new AbortController();
    coreApi
      .scoutingTeams(state?.context.history_cutoff, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) {
          setScoutingTeams(data.teams);
          setTeamSource(data.synthetic);
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setScoutingTeams([]);
      });
    return () => controller.abort();
  }, [auth, state?.context.history_cutoff]);

  useEffect(() => {
    if (guest) return;
    const controller = new AbortController();
    api
      .list(controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setRecords(data.overrides);
      })
      .catch((reason) => {
        if (!controller.signal.aborted) failure(reason);
      });
    return () => controller.abort();
  }, [auth, refresh]);

  useEffect(() => {
    const controller = new AbortController();
    setError("");
    api
      .evaluate(query, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setSnapshot({ key, data });
      })
      .catch((reason) => {
        if (!controller.signal.aborted) {
          setSnapshot(undefined);
          failure(reason);
        }
      });
    return () => controller.abort();
  }, [auth, key]);

  // Switching branches aborts the active evaluation. Finish a missing comparison
  // independently, only while its lineup, opponent and series still match.
  useEffect(() => {
    if (comparison?.key !== comparisonKey || !comparison.pending) return;
    const controller = new AbortController();
    api.evaluate(comparison.pending, controller.signal)
      .then(data => {
        if (!controller.signal.aborted) setComparison({ key: comparisonKey, data });
      })
      .catch(reason => {
        if (controller.signal.aborted) return;
        setComparison(undefined);
        if (reason instanceof ApiError && (reason.status === 401 || reason.code === "FORBIDDEN_TEAM")) {
          failure(reason);
        }
      });
    return () => controller.abort();
  }, [auth, comparison, comparisonKey]);

  const write: Write = async (action) => {
    if (pending.current || disabled) return;
    const controller = new AbortController();
    pending.current = controller;
    setWriting(true);
    setError("");
    try {
      await action(controller.signal);
    } catch (reason) {
      if (!controller.signal.aborted) failure(reason);
    } finally {
      pending.current = null;
      if (!controller.signal.aborted) setWriting(false);
    }
  };

  function togglePin(id: string) {
    setPins((prev) => {
      const nextPins = prev.includes(id) ? prev.filter((item) => item !== id) : [id, ...prev];
      writeStorage("localStorage", pinsKey, JSON.stringify(nextPins));
      return nextPins;
    });
  }

  function selectRole(role: Role) {
    if (role !== target) setRevision(n => n + 1);
    setTarget(role);
    setRailRole(role);
    setShowOffMeta(false);
  }

  function change(picks: BlueprintSlot[]) {
    checkpoint();
    previewRole.current = poolExpanded && picks.length > slots.length ? picks[picks.length - 1].role : null;
    setTrees({ ...trees, [branch]: picks });
    setSearch("");
    const nextOpen = roles.find(role => !picks.some(s => s.role === role));
    if (nextOpen) {
      if (railRole === "ALL") setTarget(nextOpen);
      else selectRole(nextOpen);
      if (picks.length > slots.length) searchBox.current?.focus({ preventScroll: true });
    }
  }

  function swapRole(fromRole: Role, toRole: Role) {
    if (fromRole === toRole) return;
    checkpoint();
    const nextSlots = slots.map((s) => {
      if (s.role === fromRole) return { ...s, role: toRole };
      if (s.role === toRole) return { ...s, role: fromRole };
      return s;
    });
    setTrees({ ...trees, [branch]: nextSlots });
    if (toRole === next) selectRole(fromRole);
  }

  function resetAll() {
    history.current = { A: [], B: [] };
    inactive.current = null;
    clonedFrom.current = {};
    setRevision(n => n + 1);
    setPriorityBans([]);
    setBranch("A");
    setComparison(undefined);
    setTrees({ A: [] });
    selectRole("TOP");
    setMode(state && !state.synthetic ? "WORKSPACE_SCOUTING" : "NONE");
    setScoutingTeamId(null);
    setEnemy([]);
    setBans([]);
    setBlocked([]);
    setSearch("");
    setHandoffBanner("");
  }

  function switchBranch() {
    setComparison({
      key: JSON.stringify([context, slots, state?.context_ref]),
      data: result,
      pending: result || !slots.length ? undefined : query,
    });
    const current = capture();
    if (!inactive.current) clonedFrom.current[other] = branch;
    const destination = inactive.current ?? current;
    inactive.current = current;
    setTrees({ ...savedTrees, [other]: destination.allies });
    setBranch(other);
    restore(destination);
  }

  function championMeta(id: string) {
    const art = catalog.find((c) => c.id === id);
    const name = art?.name ?? state?.draft.pool.find((c) => c.champion_id === id)?.name ?? id;
    return { art, name };
  }

  function kitButton(id: string) {
    return <button type="button" className="forge-kit-btn" aria-label={"Kit · " + championMeta(id).name}
      aria-haspopup="dialog" onClick={e => {
        e.currentTarget.focus({ preventScroll: true });
        setCompareFrom(undefined);
        setInspect(id);
      }}>Kit</button>;
  }
  const simulatedEnemy = mode === "MANUAL_DRAFT" ? enemy : [];
  function forgeSlots(picks: BlueprintSlot[]) {
    return [...picks].sort((a, b) => roles.indexOf(a.role) - roles.indexOf(b.role)).map(({ role, champion_id }) => ({
      role, champion_id, champion_name: championMeta(champion_id).name,
    })) as CopilotForgeContext["ally_slots"];
  }

  const subject: CopilotForgeContext = {
    branch, branch_revision: revision, can_undo: history.current[branch].length > 0,
    cloned_from: clonedFrom.current[branch], selected_role: next, role: next, league,
    evaluation_id: result?.sqlite_sha256, sort_by: sort, pool_role: railRole,
    ally_slots: forgeSlots(slots), enemy_slots: forgeSlots(simulatedEnemy),
    priority_bans: (priorityBans ?? []).map(ban => ban.champion_id) as CopilotForgeContext["priority_bans"],
    is_empty_branch: !slots.length && !simulatedEnemy.length, from_patch: context.from_patch, to_patch: context.to_patch,
  };
  useDisplayedSubject({ view: "forge", filter: railRole, sort, search,
    evaluation: JSON.stringify([result?.horizon, mode, bans]),
    exclusions: [...bans, ...fearless.map(c => c.champion_id)],
    sample: result && { from: result.horizon.effective_from_patch, to: result.horizon.to_patch,
      synthetic: result.synthetic, matches: result.total_matches },
    subject: inspect ? { kit_context: { champion_id: inspect, from_version: compareFrom,
      to_version: edition?.build, locale: "en_US" } }
      : { forge_context: subject } });

  function portrait(id: string) {
    const { art, name } = championMeta(id);
    return (
      <div className="forge-row">
        <ChampionPortrait name={name} imagePath={art?.image_url} compact fallbackLabel="No local portrait" />
        <b>
          {name}
          {name !== id && " · " + id}
        </b>
      </div>
    );
  }

  // Follow an explicit addition in the preview without moving focus or the page.
  // The server response may increase the height of earlier slots.
  useLayoutEffect(() => {
    const panel = canvas.current;
    const role = previewRole.current;
    if (!role || !panel) return;
    const header = panel.querySelector<HTMLElement>(`.forge-tree-node[data-role="${role}"] .forge-slot-header`);
    if (poolExpanded && header && panel.scrollHeight > panel.clientHeight) {
      const bounds = panel.getBoundingClientRect();
      const slot = header.getBoundingClientRect();
      if (slot.bottom > bounds.bottom || slot.top < bounds.top) {
        panel.scrollTop += slot.top - bounds.top - 12;
      }
    }
    if (result || !poolExpanded) previewRole.current = null;
  }, [poolExpanded, savedTrees, result]);

  useLayoutEffect(() => {
    const anchor = poolAnchor.current;
    if (!anchor) return;
    anchor.scroller.scrollTop += anchor.card.getBoundingClientRect().top - anchor.top;
    poolAnchor.current = null;
  }, [poolExpanded]);

  if (hidden) return null;

  const bannable = universe.filter(
    (id) =>
      eligible(id) &&
      !slots.some((s) => s.champion_id === id) &&
      !frame.slots?.some((s) => s.champion_id === id),
  );
  const free = bannable.filter((id) => !trees[other]?.some((s) => s.champion_id === id));
  const lockedIds = new Set(slots.map((s) => s.champion_id));
  const enemyIds = new Set((frame.slots ?? []).map((s) => s.champion_id));
  const unavailableSet = new Set(result?.unavailable_champions ?? unavailable);
  const searchNeedle = search.trim().toLowerCase();

  const matchesSearch = (id: string) => {
    if (!searchNeedle) return true;
    const { name } = championMeta(id);
    return id.toLowerCase().includes(searchNeedle) || name.toLowerCase().includes(searchNeedle);
  };

  const railPinned = pins.filter((id) => (universe.length === 0 || universe.includes(id)) && matchesSearch(id));
  const railUniverse = railRole === "ALL" ? universe.filter(id => !pins.includes(id) && matchesSearch(id))
    .sort((a, b) => championMeta(a).name.localeCompare(championMeta(b).name, "en")) : [];
  const candidates = (result?.candidates ?? []).filter(c => matchesSearch(c.champion_id));
  const ranked = candidates.filter(c => !pins.includes(c.champion_id));
  // Searches and explicit fit or comfort orders include champions without recorded games.
  const groupByActivity = !searchNeedle && !!result?.total_matches && ranked.some(c => c.games > 0) && (sort === "PRESENCE" || sort === "WIN_RATE");
  const threshold = sort === "PRESENCE" && ranked.some(c => c.games >= 5) ? 5 : 1;
  const leaders = groupByActivity ? ranked.filter(c => c.games >= threshold) : ranked;
  const rare = groupByActivity ? ranked.filter(c => c.games > 0 && c.games < threshold) : [];
  const unplayed = groupByActivity ? ranked.filter(c => !c.games) : [];
  const offMetaCount = rare.length + unplayed.length;
  const occupied = railRole !== "ALL" && next && slots.find(s => s.role === railRole);

  const range = result?.workspace_range;
  const isDay1 = Boolean(result && result.total_matches === 0);
  const startPatch = patch.from || result?.horizon.effective_from_patch || regimes?.active_regime?.reset_patch || (result ? "Earliest" : "Default");

  function togglePool(button: HTMLButtonElement) {
    const rail = button.closest<HTMLElement>(".forge-rail")!;
    const pool = rail.querySelector<HTMLElement>(".forge-pool-section");
    if (pool) {
      // Desktop scrolls the rail. Smaller layouts scroll the candidate list itself.
      const scroller = pool.scrollHeight > pool.clientHeight ? pool : rail;
      const top = Math.max(button.getBoundingClientRect().bottom, scroller.getBoundingClientRect().top);
      const focused = pool.querySelector<HTMLElement>(".forge-rail-item:focus-within");
      const card = focused ?? Array.from(pool.querySelectorAll<HTMLElement>(".forge-rail-item"))
        .find(item => item.getBoundingClientRect().top >= top);
      if (card && scroller.scrollTop > 0) {
        poolAnchor.current = { card, scroller, top: card.getBoundingClientRect().top };
      }
    }
    setPoolExpanded(value => !value);
  }

  function renderRailItem(id: string, isPinned: boolean, c?: ForgeCandidate) {
    const { art, name } = championMeta(id);
    const override = overrideByChampion.get(id);
    const isExcluded = !eligible(id) || unavailableSet.has(id);
    const isLocked = lockedIds.has(id);
    const isEnemy = enemyIds.has(id);
    const canSlot = Boolean(result && universe.includes(id) && next && !isExcluded && !isLocked && !isEnemy);
    const action = isPinned ? "Slot pinned " + id : c && next ? "Add to " + words(next) + " · " + id : "Slot " + id;
    const controls = (
      <div className="forge-item-head">
        <div className="forge-rail-id">
          <ChampionPortrait name={name} imagePath={art?.image_url} compact fallbackLabel="No local portrait" />
          <div className="forge-rail-text">
            <strong title={name === id ? name : name + " · " + id}>{name}</strong>
            <div className="forge-rail-tags">
              {!c && override && <span className="forge-tier-pill">{override.comfort_tier}</span>}
              {isExcluded && <span className="forge-dim-pill" title={isEnemy ? "Manual opponent" : explain(id)}>{isEnemy ? "Opponent" : "Excluded"}</span>}
              {isLocked && <span className="forge-dim-pill">In tree</span>}
            </div>
          </div>
        </div>
        <div className="forge-rail-actions">
          {kitButton(id)}
          <button
            type="button"
            className={`forge-pin-btn ${isPinned ? "is-pinned" : ""}`}
            aria-label={isPinned ? `Unpin ${id}` : `Pin ${id}`}
            aria-pressed={isPinned}
            title={isPinned ? "Remove from pinned" : "Pin champion to top"}
            onClick={() => togglePin(id)}
          >
            <IconBase size={16} variant={isPinned ? "solid" : "linear"}>
              <path d="m12 2 3 6.4 7 1-5 5 .99 7L12 18l-6 3.4 1-7-5-5 7-1Z" />
            </IconBase>
          </button>
          <button
            type="button"
            className="forge-slot-btn"
            aria-label={action}
            disabled={!canSlot}
            onClick={() => canSlot && next && change([...slots, { role: next, champion_id: id }])}
          >
            {c ? "+ Add" : "+ Slot"}
          </button>
        </div>
      </div>
    );
    if (!c) return (
      <div key={id} className={`forge-rail-item ${isExcluded ? "is-dimmed" : ""} ${isLocked ? "is-locked" : ""}`}>
        {controls}
      </div>
    );
    return (
      <article key={id} className="forge-rail-item forge-candidate-card">
        {controls}
        <div className="forge-evidence">
          {c.wilson_95 ? <>
            <span className="kr-rate-pair">Smoothed<span className="sr-only"> win rate</span> <WinRate value={c.shrunk_win_rate} /></span>
            <span>{winRecord(c.wins, c.games)}</span>
          </> : <>
            <span>No measured rate</span>
            {c.bans > 0 && <span>{c.bans} {c.bans === 1 ? "ban" : "bans"}</span>}
          </>}
          <span title="Role picks plus bans across the cohort">
            <span className="sr-only"><abbr title="Presence">Pres</abbr> {pct(c.presence_rate)}</span>
            <span aria-hidden="true">Presence {pct(c.presence_rate)}</span>
          </span>
        </div>
        <Attribution note={c.coach_override} />
        <CandidateDetails candidate={c} />
      </article>
    );
  }

  function sortButton(id: SortBy) {
    return <button key={id} type="button" aria-pressed={sort === id} onClick={() => setSort(id)}
      title={id === "WIN_RATE" ? "Smoothed pro stage win rate · Non-predictive" : sortLabels[id]}>
      {shortSortLabels[id]}
    </button>;
  }

  return (
    <section className="forge" aria-label="Draft Forge workbench">
      {inspect && !hidden && <dialog {...kitDialog} aria-label="Kit Inspector" className="forge-kit-dialog">
        <header><strong>Kit Inspector</strong>
          <Button variant="secondary" onClick={() => setInspect(undefined)}>Close</Button>
        </header>
        <div className="forge-kit-body" role="region" aria-label="Kit details" tabIndex={0}>
          {edition && championMeta(inspect).art
            ? <KitComparison champions={[championMeta(inspect).art!]} {...edition} />
            : <p role="status">No local kit for {championMeta(inspect).name}.</p>}
        </div>
      </dialog>}
      <div className="forge-strip" role="status">
        {guest && <span>Sandbox mode · Sign in for Team Playbooks &amp; Coach Overrides</span>}
        <strong>
          Preparation · Branch {branch} · {slots.length} / 5{slots.length > 0 && slots.length < 5 && " · Provisional"}
        </strong>
        {state && <span>G{state.series.game_no} · {state.series.teams.map(t => t.name).join(" vs ")}{state.context.patch_id && " · Match " + state.context.patch_id} ·
          {" "}{!state.draft.selection?.blue_team_id ? "Side pending" : state.draft.selection.blue_team_id === state.context.perspective.team_id ? "Blue" : "Red"} · Fearless · {fearless.length} spent</span>}
        <span>{mode === "NONE" ? "General meta · No opponent" : mode === "MANUAL_DRAFT" ? "Manual enemy picks" :
          "Opponent · " + (scoutingTeams.find(t => t.team_id === effectiveScoutingTeamId)?.name ??
            opponent?.name ?? "Choose team")}</span>
        {mode === "WORKSPACE_SCOUTING" && state && !state.synthetic && <span>
          {!effectiveScoutingTeamId ? "Series draft only" : effectiveScoutingTeamId === opponent?.team_id ?
            "Series opponent history" : "Comparison team history"}</span>}
        <strong>{next ? <>Next pick · {lanes[next].name} <RoleMark lane={next} /></> : "Composition complete"}</strong>
        <span className="forge-sample">
          {writing
            ? "Saving…"
            : result
              ? stageCount(result.total_matches) + " · Stage sample " + startPatch + "–" + (result.horizon.to_patch ?? "latest") + (result.synthetic ? " · Fictional" : " · Historical")
              : error
                ? "Evaluation unavailable"
                : "Checking evidence…"}
        </span>
      </div>

      {blocked.length > 0 && (
        <div className="forge-handoff-banner" role="status" data-testid="forge-blocked">
          <span><strong>Unavailable on this map</strong> · {blocked.join(" · ")}. Legal slots kept.</span>
          <Button variant="secondary" onClick={() => { setSearch(""); setRailRole("ALL"); searchBox.current?.focus(); }}>Find replacement</Button>
          <Button variant="ghost" onClick={() => navigateView("matchups")}>Review in Matchups</Button>
          <Button variant="ghost" onClick={() => setBlocked([])}>Got it</Button>
        </div>
      )}

      {handoffBanner && !blocked.length && (
        <div className="forge-handoff-banner" role="status" data-testid="forge-handoff-banner">
          <strong>{handoffBanner}</strong>
          {!!priorityBans?.length && <div className="kb-line">
            <strong>Priority bans</strong>
            {priorityBans.map(ban => <ChampionChip key={ban.champion_id} name={ban.champion_name} size="sm"
              imagePath={catalog.find(c => c.id === ban.champion_id)?.image_url} />)}
          </div>}
          <Button variant="ghost" onClick={() => setHandoffBanner("")}>
            Dismiss
          </Button>
        </div>
      )}

      {error && (
        <div role="alert" className="forge-gap">
          {error}{" "}
          <Button variant="secondary" onClick={reload}>
            Retry
          </Button>
        </div>
      )}

      <fieldset className="forge-grid" data-pool-expanded={poolExpanded} disabled={disabled || writing}>
        <section className="panel forge-rail" aria-label="Champion rail">
          <div className="forge-rail-head">
            <h2>{railRole === "ALL" ? "Champion universe" : !next ? "Ally picks" :
              (isDay1 || occupied ? "Champions" : "Pro meta") + " · " + lanes[railRole].name}</h2>
            {railRole === "ALL" && <span className="forge-mono-count">{universe.length}</span>}
            <button type="button" className="button button-secondary forge-pool-toggle"
              aria-expanded={poolExpanded}
              onMouseDown={event => {
                if (document.activeElement?.closest(".forge-rail-item")) event.preventDefault();
              }}
              onClick={event => togglePool(event.currentTarget)}>
              {poolExpanded ? "Compact pool" : "Expand pool"}
            </button>
          </div>
          {priorPool && <button type="button" className="button button-secondary" onClick={() => {
            restorePool.current = priorPool;
            setRailRole(priorPool.railRole);
            setSort(priorPool.sort);
            setPatch(priorPool.patch);
            setSearch(priorPool.search);
            setShowOffMeta(priorPool.showOffMeta);
            setPriorPool(undefined);
          }}>Back to previous filters</button>}
          <input ref={searchBox} disabled={!next && railRole !== "ALL"} type="search" maxLength={160}
            aria-label="Find champion" placeholder="Find champion" value={search} onChange={e => setSearch(e.target.value)} />

          <div className="forge-role-chips kr-role-dock" role="group" aria-label="Role filter">
            {railRoles.map((item) => {
              const active = railRole === item;
              return (
                <button
                  key={item}
                  type="button"
                  className={`forge-role-chip ${active ? "is-active" : ""}`}
                  aria-label={item === "ALL" ? "All" : lanes[item].name}
                  title={item === "ALL" ? "All roles" : lanes[item].name}
                  aria-pressed={active}
                  onClick={() => {
                    if (item === "ALL" || !open.includes(item)) setRailRole(item);
                    else selectRole(item);
                  }}
                >
                  {item === "ALL" ? "All" : <RoleMark lane={item} />}
                </button>
              );
            })}
          </div>

          {next && railRole !== "ALL" && !occupied && (
            <div className="forge-sorts" role="group" aria-label="Sort candidates">
              {primarySorts.map(sortButton)}
              <button type="button" aria-expanded={moreSorts} aria-label="More sorts"
                onClick={() => setMoreSorts(!moreSorts)}>
                More <span aria-hidden="true">{moreSorts ? "▴" : "▾"}</span>
              </button>
              {moreSorts && <div className="forge-extra-sorts">
                {sorts.filter(id => !primarySorts.includes(id)).map(sortButton)}
              </div>}
            </div>
          )}
          <details className="forge-filters">
            <summary>
              Filters
              <span>{league === "ALL_TIER1" ? "All Tier 1" : league} · {startPatch} – {patch.to || "Latest"}</span>
              <span>Target: {next ? lanes[next].name : "Full"} · {sortLabels[sort]}</span>
            </summary>
            <div className="forge-filter-fields">
              {railRole !== "ALL" && result && !isDay1 && <p className="forge-caption">
                Smoothed win rate · {lanes[railRole].name} picks + all bans
              </p>}
              <div className="forge-fields">
                <label>
                  League cohort
                  <select value={league} onChange={(e) => setLeague(e.target.value as LeagueCohort)}>
                    {leagues.map((l) => (
                      <option key={l} value={l}>{l === "ALL_TIER1" ? "All Tier 1" : l}</option>
                    ))}
                  </select>
                </label>
                <label>
                  Target role
                  <select disabled={!next} value={next ?? ""} onChange={(e) => selectRole(e.target.value as Role)}>
                    {!next && <option value="">Full</option>}
                    {open.map((r) => (
                      <option key={r}>{r}</option>
                    ))}
                  </select>
                </label>
              </div>

              <label>
                Sort by
                <select value={sort} onChange={(e) => setSort(e.target.value as SortBy)}>
                  {sorts.map(id => <option key={id} value={id}>{sortLabels[id]}</option>)}
                </select>
              </label>

              <form
                key={JSON.stringify(patch)}
                className="forge-horizon-form"
                onSubmit={(e) => {
                  e.preventDefault();
                  const values = new FormData(e.currentTarget);
                  setPatch({
                    from: String(values.get("from")).trim(),
                    to: String(values.get("to")).trim(),
                  });
                }}
              >
                <div className="forge-fields">
                  <label>
                    From patch
                    <input name="from" defaultValue={patch.from} placeholder={result?.horizon.active_reset_patch ?? "All"} />
                  </label>
                  <label>
                    To patch
                    <input name="to" defaultValue={patch.to} placeholder="Latest" />
                  </label>
                </div>
                <Button type="submit" variant="secondary">
                  Apply horizon
                </Button>
              </form>
            </div>
          </details>

          <details>
            <summary>
              Availability · {result ? `${result.unavailable_champions.length} excluded` : error ? "Unavailable" : "Checking…"}
            </summary>
            {state && <p>Game {state.series.game_no} · Fearless always on · {fearless.map(c => c.name).join(", ") || "No earlier picks"}</p>}
            <label>
              {guest ? "Manual ban · Standard or Fearless prior pick" : "Manual ban"}
              <select value="" onChange={(e) => { checkpoint(); setBans([...bans, e.target.value]); }}>
                <option value="" disabled>
                  Exclude champion
                </option>
                {bannable.map((id) => (
                  <option key={id}>{id}</option>
                ))}
              </select>
            </label>
            {bans.map((id) => (
              <Button key={id} variant="ghost" onClick={() => { checkpoint(); setBans(bans.filter((c) => c !== id)); }}>
                Unban {id}
              </Button>
            ))}
            {result && <p>Excluded IDs · {result.unavailable_champions.join(", ") || "None"}</p>}
          </details>

          {!next && <div className="forge-complete">
            <strong>Composition complete · 5 / 5</strong>
            <p>Remove or swap any slot in the tree to explore alternatives.</p>
            {result && <details>
              <summary>All ten ally pairs</summary>
              <PairList rows={result.synergies} />
            </details>}
          </div>}
          {occupied ? <p>{lanes[occupied.role].name} already has {championMeta(occupied.champion_id).name}.
            Remove that pick in the tree or select an open role.</p> :
            (next || railRole === "ALL") && result && (
              <div className="forge-pool-section" aria-label="Champion pool" key={railRole}>
                {railRole !== "ALL" && <p className="forge-caption">
                  {result.horizon.warnings.includes("AS_KNOWN_THEN_CUTOFF_WITHHELD")
                    ? "Historical series · Rates withheld because the sample crosses the cutoff."
                    : (result.synthetic ? "Fictional · " : "") + "Pro stage · non-predictive"}
                </p>}
                <div className="forge-list" aria-label="Ranked candidate list">
                  {!!railPinned.length && <div className="forge-pinned-section" aria-label="Pinned champions">
                    <div className="forge-rail-subhead">Pinned · {railPinned.length}</div>
                    {railPinned.map(id => renderRailItem(id, true, railRole === "ALL" ? undefined :
                      candidates.find(c => c.champion_id === id)))}
                  </div>}
                  {railRole === "ALL" ? <>
                    {railUniverse.map(id => renderRailItem(id, false))}
                    {!railUniverse.length && !railPinned.length && <p>No matching champions.</p>}
                  </> : <>
                    {leaders.map(c => renderRailItem(c.champion_id, false, c))}
                    {!!offMetaCount && <button type="button" className="button button-secondary"
                      aria-expanded={showOffMeta} onClick={() => setShowOffMeta(!showOffMeta)}>
                      {threshold === 5
                        ? `Rare (< 5 role games) · ${offMetaCount} ${showOffMeta ? "−" : "+"}`
                        : (showOffMeta ? "Hide off-meta" : `Show ${unplayed.length} off-meta champions`)}
                    </button>}
                    {!!rare.length && <div hidden={!showOffMeta}>
                      {rare.map(c => renderRailItem(c.champion_id, false, c))}
                    </div>}
                    {showOffMeta && unplayed.map(c => renderRailItem(c.champion_id, false, c))}
                    {!candidates.length && <p>No matches. Clear search or check exclusions.</p>}
                  </>}
                </div>
              </div>
            )}
        </section>

        <div className="forge-column forge-canvas" ref={canvas}>
          <section className="panel kr-canvas-dotgrid forge-tree-canvas" aria-label="Interactive draft tree">
            <div className="forge-tree-head">
              <h2>Composition tree</h2>
              <div className="forge-row">
                {(["A", "B"] as const).map((b) => (
                  <button
                    type="button"
                    key={b}
                    aria-pressed={branch === b}
                    className={"button button-" + (branch === b ? "primary" : "secondary")}
                    onClick={() => branch !== b && switchBranch()}
                  >
                    Branch {b}
                  </button>
                ))}
              </div>
            </div>
            <div className="forge-row forge-tree-actions">
              {!trees.B && <span className="forge-muted">Open Branch B to copy this sequence.</span>}
              <Button variant="secondary" disabled={!history.current[branch].length} onClick={() => { const reason = undo(); if (reason) setBlocked([reason]); }}>
                Undo last pick
              </Button>
              <Button variant="ghost" disabled={!slots.length} onClick={() => change([])}>
                Clear
              </Button>
              <Button variant="ghost" onClick={resetAll}>
                Reset
              </Button>
            </div>

            {props.onAsk && !guest && <button type="button" className="button button-secondary"
              disabled={!slots.length && !simulatedEnemy.length || !result ||
                [...slots, ...simulatedEnemy].some(slot => !championMeta(slot.champion_id).art)}
              onClick={event => { event.currentTarget.focus({ preventScroll: true }); props.onAsk?.(subject); }}>Analyze Branch {branch} · {slots.length
                ? slots.length + "/5 picks" : "synergies & cooldowns"}</button>}
            <ol className="forge-slot-tree">
              {roles.map((role, slotIdx) => {
                const index = slots.findIndex((s) => s.role === role);
                const id = slots[index]?.champion_id;
                const locked = result?.locked.find((c) => c.role === role);
                const profile = locked?.structural_profile;
                const pairs = result?.synergies.filter((p) => p.ally_id === id || p.champion_id === id) ?? [];
                return (
                  <li key={role} className="forge-tree-node" data-role={role}>
                    <article className={`forge-slot-card ${role === next ? "forge-target" : ""}`}>
                      <div className="forge-slot-header">
                        <span className="forge-slot-role">
                          <span className="forge-step-num">{slotIdx + 1}</span>
                          <RoleMark lane={role} size={24} />
                        </span>
                        {id ? (
                          <div className="forge-row">
                            <span className="forge-pick-order">#{index + 1}</span>
                            {portrait(id)}
                            {kitButton(id)}
                          </div>
                        ) : (
                          <div className="forge-slot-empty-row">
                            <span className="forge-slot-vacant" aria-hidden="true">
                              +
                            </span>
                            <button type="button" className="button button-secondary" onClick={() => selectRole(role)}
                              aria-label={(next === role ? "Target " : "Select ") + lanes[role].name}>
                              {next === role ? "Target" : "Select"}
                            </button>
                          </div>
                        )}
                      </div>
                      {id && (
                        <>
                          {profile && (
                            <div className="forge-slot-stats">
                              AD {pctSplit(profile.damage_ad_pct)} · AP {pctSplit(profile.damage_ap_pct)} · {words(profile.range_band)} ·
                              Engage {numeric(profile.engage_score)}
                            </div>
                          )}
                          <Attribution note={locked?.coach_override} />
                          {pairs.length > 0 && (
                            <details>
                              <summary>
                                Synergies · wins / games together ·{" "}
                                {pairs
                                  .map((p) => (p.ally_id === id ? p.champion_id : p.ally_id) + " " + p.wins + "/" + p.games)
                                  .join(" · ")}
                              </summary>
                              <p>{result?.synthetic ? "Synthetic" : "Historical"} stage sample · {startPatch}–{result?.horizon.to_patch ?? "latest"} · {words(league)}</p>
                              <PairList rows={pairs} />
                            </details>
                          )}
                          <div className="forge-row">
                            <div className="forge-swap-label">
                              <select
                                aria-label={`Swap ${role} role`}
                                value={role}
                                onChange={(e) => swapRole(role, e.target.value as Role)}
                              >
                                {roles.map((r) => (
                                  <option key={r} value={r}>
                                    {r === role ? `Role: ${r}` : `Swap -> ${r}`}
                                  </option>
                                ))}
                              </select>
                            </div>
                            <Button
                              variant="ghost"
                              onClick={() => {
                                change(slots.filter((s) => s.role !== role));
                                selectRole(role);
                              }}
                            >
                              Remove {id}
                            </Button>
                          </div>
                        </>
                      )}
                    </article>
                  </li>
                );
              })}
            </ol>

            {!!trees[other]?.length && (
              <details>
                <summary>Compare with Branch {other}</summary>
                <p>{trees[other].map(p => (
                  <span key={p.role} className="kr-role-pair">
                    <RoleMark lane={p.role} size={16} /> {championMeta(p.champion_id).name}
                  </span>
                ))}</p>
                {previous ? (
                  <>
                    <Passport value={previous.structural_passport} />
                    <PairList rows={previous.synergies} />
                  </>
                ) : (
                  <p className="forge-muted" role="status">
                    {comparison?.key === comparisonKey && (comparison.pending || (!result && !error))
                      ? "Checking comparison evidence…"
                      : "Lineup only. Reopen this branch to refresh its evidence."}
                  </p>
                )}
              </details>
            )}
          </section>

          {result && (
            <section className="panel" aria-label="Structural composition passport">
              <div className="forge-row forge-space-between">
                <h2>Structural passport</h2>
                {isDay1 && <span className="forge-day1-badge">Day 1 · No stage games</span>}
              </div>
              <div className="forge-source">
                {result.synthetic && <b>Synthetic fixture · </b>}
                {!result.kb_configured && <b>KB not configured · </b>}
                {result.selected_cohort === "ALL_TIER1" ? "All Tier 1" : result.selected_cohort} · {result.horizon.effective_from_patch ?? "All"} –{" "}
                {result.horizon.to_patch ?? "latest"}
                <details>
                  <summary>{result.synthetic ? "Synthetic pro sample" : "Historical pro matches"} · Major leagues (academy excluded)</summary>
                  {result.cohort_exclusion_policy} · {result.excluded_scope} · {result.evidence_basis}
                </details>
                <div>
                  {result.horizon.pre_reset_matches} pre-reset · {result.horizon.active_era_matches} active-era
                </div>
                {result.horizon.warnings.map((w) => (
                  <strong className="forge-warning" key={w}>
                    {w}
                  </strong>
                ))}
                <p>M04 · {result.m04_composition_model.admission_status}</p>
              </div>
              <Passport value={result.structural_passport} />
              {result.fearless_resilience.length > 0 && (
                <div className="forge-resilience-block">
                  <h3>Fearless series resilience</h3>
                  <p className="forge-muted">Maps 2–5 · Similar profiles. Recheck the pool after each map.</p>
                  {result.fearless_resilience.map((r) => (
                    <article key={r.champion_id}>
                      <strong>
                        {r.champion_id}
                        {r.single_point_of_failure && " · Sole anchor · " + r.anchor_reasons.join(", ")}
                      </strong>
                      <div className="forge-row">
                        {r.substitutes.length
                          ? r.substitutes.map((s) => (
                              <span className="forge-note" key={s.champion_id}>
                                {s.champion_id}
                                <Attribution note={s.coach_override} />
                              </span>
                            ))
                          : "No comparable profile"}
                      </div>
                    </article>
                  ))}
                </div>
              )}
            </section>
          )}

        </div>

        {/* COLUMN 3: 4-Tab Contextual Forge Drawer (340px) */}
        <aside className="forge-column forge-right forge-drawer" aria-label="Forge contextual drawer">
          {poolExpanded && (
            <button type="button" className="button button-secondary forge-inspector-toggle"
              aria-expanded={inspectorOpen} onClick={() => setInspectorOpen(!inspectorOpen)}>
              {inspectorOpen ? "Hide inspector" : "Show inspector"}
            </button>
          )}
          <div className="forge-drawer-tabs" role="tablist" aria-label="Forge drawer sections">
            {(
              [
                ["patch", "Patch Delta"],
                ["opponent", guest ? "Opponent" : "Opponent & SoloQ"],
                ["playbooks", "Playbooks"],
                ["ask", "Evidence Inspector"],
              ] as const
            ).filter(([id]) => !guest || id === "patch" || id === "opponent").map(([tabId, labelText]) => (
              <button
                key={tabId}
                id={`forge-tab-${tabId}`}
                type="button"
                role="tab"
                aria-selected={drawerTab === tabId}
                aria-controls={`forge-panel-${tabId}`}
                className={`forge-drawer-tab ${drawerTab === tabId ? "is-active" : ""}`}
                onClick={() => setDrawerTab(tabId)}
              >
                {labelText}
              </button>
            ))}
          </div>

          <div
            id="forge-panel-patch"
            role="tabpanel"
            aria-labelledby="forge-tab-patch"
            hidden={drawerTab !== "patch"}
            className="forge-drawer-panel"
          >
            <section className="panel">
              <h3>Patch Delta &amp; Regime Status</h3>
              {regimes?.active_regime ? (
                <div className="forge-source">
                  <strong>
                    Active regime · {regimes.active_regime.era_id} ({regimes.active_regime.reset_patch}+)
                  </strong>
                  <div>
                    Class: {regimes.active_regime.regime_class} · Build:{" "}
                    {regimes.active_regime.ddragon_build ?? result?.structural_passport.ddragon_build ?? "unavailable"}
                  </div>
                  <div>
                    Floor policy: {regimes.default_floor_policy} · Pre-reset: {regimes.pre_reset_status}
                  </div>
                </div>
              ) : (
                <div className="forge-source">
                  <strong>No active regime reset recorded</strong>
                  <div>Data Dragon build: {result?.structural_passport.ddragon_build ?? "unavailable"}</div>
                </div>
              )}

              {result && (
                <div className="forge-source">
                  <div>
                    Horizon: {result.horizon.effective_from_patch ?? "All"} – {result.horizon.to_patch ?? "latest"}
                  </div>
                  <div>
                    Active-era matches: <b>{result.horizon.active_era_matches}</b> · Pre-reset archival:{" "}
                    <b>{result.horizon.pre_reset_matches}</b> · Excluded archival:{" "}
                    <b>{result.horizon.pre_reset_excluded_matches}</b>
                  </div>
                  {result.horizon.warnings.map((w) => (
                    <strong className="forge-warning" key={w}>
                      {w}
                    </strong>
                  ))}
                  <details>
                    <summary>Evidence &amp; limits</summary>
                    <p>{result.m04_composition_model.reason}</p>
                    <p>
                      <WinRateNote weight={(result.candidates[0] ?? result.synergies[0] ?? result.matchups[0])?.prior_weight_m} />
                    </p>
                    <p>
                      Rates are specific to each role. Ties use observed pair averages, gaps closed,
                      presence and games. Structural metrics use tag and stat proxies. Check role fit and event
                      eligibility separately. Local portraits are cosmetic.
                    </p>
                    <p>
                      {result.admitted_leagues.join(" · ")} · {result.license_tags.join(" · ")}
                    </p>
                    <p className="forge-mono-wrap">{result.sqlite_sha256 ?? "No SQLite snapshot"}</p>
                  </details>
                </div>
              )}

              {regimes && Object.keys(regimes.model_regime_status).length > 0 && (
                <div className="forge-source">
                  <strong>Model regime status</strong>
                  {Object.entries(regimes.model_regime_status).map(([mid, status]) => (
                    <div key={mid}>
                      {mid}: <b>{status}</b>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>

          <div
            id="forge-panel-opponent"
            role="tabpanel"
            aria-labelledby="forge-tab-opponent"
            hidden={drawerTab !== "opponent"}
            className="forge-drawer-panel"
          >
            <section className="panel">
              <h3>Opponent frame</h3>
              <label>
                Opponent
                <select
                  value={mode}
                  onChange={async (e) => {
                    const nextMode = e.target.value as typeof mode;
                    if (state && nextMode === "NONE" && !await confirm("Use general meta without an opponent? Series pool restrictions still apply.", "Use general meta")) return;
                    checkpoint();
                    setMode(nextMode);
                    if (nextMode === "WORKSPACE_SCOUTING" && !state && !scoutingTeamId && scoutingTeams.length > 0) {
                      setScoutingTeamId(scoutingTeams[0].team_id);
                    }
                  }}
                >
                  <option value="NONE">General meta</option>
                  <option value="MANUAL_DRAFT">Manual enemy picks</option>
                  {!guest && <option value="WORKSPACE_SCOUTING" disabled={!state && scoutingTeams.length === 0}>
                    {state ? "Series opponent" : "Scouting opponent"}
                  </option>}
                </select>
              </label>

              {state && opponent && mode === "WORKSPACE_SCOUTING" && <p>Series opponent · {opponent.name}</p>}
              {mode === "WORKSPACE_SCOUTING" && (
                <label>
                  Scouting opponent team
                  <select
                    aria-label="Scouting opponent team"
                    value={effectiveScoutingTeamId}
                    onChange={(e) => setScoutingTeamId(e.target.value)}
                  >
                    {state && <option value="">{state.synthetic ? "Workspace default opponent" : "Series draft only"}</option>}
                    {scoutingTeams.map((team) => (
                      <option key={team.team_id} value={team.team_id}>
                        {team.name} ({team.map_count} maps)
                      </option>
                    ))}
                  </select>
                </label>
              )}

              {mode === "MANUAL_DRAFT" &&
                roles.map((role) => (
                  <div className="forge-enemy-kit" key={role}>
                    <label>
                    <span>Enemy <RoleMark lane={role} /></span>
                    <select aria-label={"Enemy " + lanes[role].name}
                      value={enemy.find((s) => s.role === role)?.champion_id ?? ""}
                      onChange={(e) => {
                        const rest = enemy.filter((s) => s.role !== role);
                        checkpoint();
                        setEnemy(e.target.value ? [...rest, { role, champion_id: e.target.value }] : rest);
                      }}
                    >
                      <option value="">Open</option>
                      {[...new Set([...free, ...enemy.filter((s) => s.role === role).map((s) => s.champion_id)])].map(
                        (id) => (
                          <option key={id}>{id}</option>
                        ),
                      )}
                    </select>
                    </label>
                    {enemy.filter(s => s.role === role).map(s => <span key={s.role}>{kitButton(s.champion_id)}</span>)}
                  </div>
                ))}

              {range && (
                <div className="forge-source">
                  <p>{range.acting_team_name} · {words(range.action_kind)} · {range.candidates.map(c => c.champion_id).join(", ") || "No range"}</p>
                  <p>Role leaders · {result?.scouting_picks.join(", ") || "None available"}</p>
                  <details>
                    <summary>{words(range.status)} · {words(range.serving_admission)}</summary>
                    <p>{range.model_id} · {range.serving_admission} · {range.status}</p>
                    <p>{range.source_mode} · As of {range.as_of} · Only opponent pick turns enter the matrix as possible threats.</p>
                  </details>
                </div>
              )}

              {!range && mode === "WORKSPACE_SCOUTING" && result && (
                <div className="forge-source">
                  <strong>Bound scouting opponent</strong>
                  <p>Opponent role leaders · {result.scouting_picks.join(", ") || "None available"}</p>
                </div>
              )}
            </section>

            {result && (
              <>
                <section className="panel">
                  <h3>Matchup &amp; threat matrix</h3>
                  {!result.matchups.length && <p className="forge-muted">Add an ally and opponent to compare.</p>}
                  <div className="forge-matrix">
                    <PairList rows={result.matchups} vs />
                  </div>
                </section>
                {!guest && <ForgeSignals auth={auth} result={result} onAuthError={onAuthError} />}
              </>
            )}
          </div>

          {!guest && <>
          <div
            id="forge-panel-playbooks"
            role="tabpanel"
            aria-labelledby="forge-tab-playbooks"
            hidden={drawerTab !== "playbooks"}
            className="forge-drawer-panel"
          >
            <BlueprintActions {...props} query={query} result={result} canWrite={canWrite} write={write} />
            <ComfortEditor
              auth={auth}
              canWrite={canWrite}
              records={records}
              universe={universe}
              write={write}
              refresh={reload}
            />
          </div>

          <div
            id="forge-panel-ask"
            role="tabpanel"
            aria-labelledby="forge-tab-ask"
            hidden={drawerTab !== "ask"}
            className="forge-drawer-panel"
          >
            {state ? (
              <Suspense
                fallback={
                  <div className="operation-status" role="status">
                    Loading Evidence Inspector…
                  </div>
                }
              >
                <StrategicAgentPanel
                  state={state}
                  activeView="draft"
                  expanded={true}
                  onToggleExpanded={() => {}}
                  onWorkspaceError={onAuthError}
                />
              </Suspense>
            ) : (
              <section className="panel">
                <h3>Evidence Inspector · Read-only</h3>
                <p>Open a Series workspace to run context-bound Q&amp;A.</p>
                <p className="forge-muted">
                  Each answer cites evidence from the selected workspace revision.
                </p>
              </section>
            )}
          </div>
          </>}
        </aside>
      </fieldset>
    </section>
  );
}
