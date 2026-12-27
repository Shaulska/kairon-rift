// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { WinRate, WinRateNote } from "./WinRate";
import { gameCount, stageCount, winRecord } from "./sampleSize";
import { lazy, Suspense, useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import type {
  AuthStatusResponse,
  BlueprintSlot,
  CatalogChampion,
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
import { ChampionPortrait } from "./Champion";
import { RoleMark, lanes, roleOrder as roles } from "./RoleMark";
import { HandoffFields, handoffFields, handoffHint } from "./PlaybookHandoff";
import { ForgeSignals } from "./SoloqScrimsPanel";
import { readStorage, writeStorage } from "./storage";
import { useWorkspaceShell } from "./WorkspaceShellContext";
import { Button, words } from "./WorkspaceUi";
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
  PRESENCE: "Presence", BLIND_PICK: "Blind Pick", SYNERGY: "Synergy",
  STRUCTURAL_FIT: "Structural Fit", COACH_COMFORT: "Roster Comfort",
};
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

function Evidence({ row }: { row: ForgeCandidate | ForgePair }) {
  return (
    <div className="forge-evidence">
      <b>
        {winRecord(row.wins, row.games)}
      </b>{" "}
      ·{" "}
      {row.wilson_95 ? (
        <>
          Smoothed win rate <WinRate value={row.shrunk_win_rate} />
          <div>95% range · {row.wilson_95.map(pct).join("–")}</div>
        </>
      ) : (
        "No measured rate"
      )}
      {row.sparse_support && <span className="forge-warning">Low sample</span>}
      <div>
        {row.lane_delta_15m_avg !== null && row.lane_delta_15m_n > 0
          ? <>Gold gap at 15 min · {row.lane_delta_15m_avg}g across {gameCount(row.lane_delta_15m_n)}</>
          : "Gold at 15 min unavailable"}
      </div>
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
          <strong>{gap.code}</strong>
          <p>
            {gap.summary} {gap.remediation_hint}
          </p>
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
  const { state, auth, onAuthError, disabled, hidden = false } = props;
  const guest = !auth.authenticated;
  const { forgeHandoff, clearForgeHandoff, navigateView } = useWorkspaceShell();

  const [branch, setBranch] = useState<Branch>("A");
  const [savedTrees, setTrees] = useState<{ A: BlueprintSlot[]; B?: BlueprintSlot[] }>({ A: [] });
  const [target, setTarget] = useState<Role>("TOP");
  const [railRole, setRailRole] = useState<RailRole>("ALL");
  const [drawerTab, setDrawerTab] = useState<DrawerTab>("opponent");
  const pinsKey = guest ? PINS_STORAGE_KEY + ".guest" : PINS_STORAGE_KEY;
  const [pins, setPins] = useState<string[]>(() => readInitialPins(pinsKey));
  const [handoffBanner, setHandoffBanner] = useState<string>("");
  const [clashSource, setClashSource] = useState(false);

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
  const [blocked, setBlocked] = useState<string[]>([]);
  const [league, setLeague] = useState<LeagueCohort>("ALL_TIER1");
  const [sort, setSort] = useState<SortBy>("PRESENCE");
  const [patch, setPatch] = useState({ from: "", to: "" });
  const [search, setSearch] = useState("");
  const [catalog, setCatalog] = useState<CatalogChampion[]>([]);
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
  const match = catalog.find((c) => c.name.toLowerCase() === search.trim().toLowerCase());
  const query: Query = {
    ...context,
    ally_slots: slots as Query["ally_slots"],
    next_role: next,
    sort_by: sort,
    search: match?.id ?? search,
    limit: 100,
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

  // Consume incoming Matchups 1v1/2v2 -> Draft Forge handoff payload cleanly.
  useEffect(() => {
    if (!forgeHandoff || forgeHandoff === lastHandoff.current) return;
    lastHandoff.current = forgeHandoff;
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
    // Preserve other prepared roles, including an existing legal replacement for a rejected slot.
    const merged = [...imported, ...slots.filter(s => !usedIds.has(s.champion_id) &&
      !imported.some(i => i.role === s.role))];
    setTrees({ ...trees, [branch]: merged });
    setMode("MANUAL_DRAFT");
    setEnemy(opponents);
    setRailRole("ALL");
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
    if (nextOpen) setTarget(nextOpen);
    setClashSource(forgeHandoff.source === "clash");
    setHandoffBanner(forgeHandoff.sourceLabel);
    setDrawerTab("opponent");
    clearForgeHandoff();
  }, [branch, clearForgeHandoff, forgeHandoff]);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    kbApi
      .catalog(signal)
      .then((data) => {
        if (!signal.aborted) setCatalog(data.champions);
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

  function change(picks: BlueprintSlot[]) {
    setTrees({ ...trees, [branch]: picks });
    setSearch("");
    if (picks.length > slots.length && picks.length < 5) searchBox.current?.focus({ preventScroll: true });
  }

  function swapRole(fromRole: Role, toRole: Role) {
    if (fromRole === toRole) return;
    const nextSlots = slots.map((s) => {
      if (s.role === fromRole) return { ...s, role: toRole };
      if (s.role === toRole) return { ...s, role: fromRole };
      return s;
    });
    setTrees({ ...trees, [branch]: nextSlots });
  }

  function resetAll() {
    setBranch("A");
    setComparison(undefined);
    setTrees({ A: [] });
    setTarget("TOP");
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
    if (!trees[other]) setTrees({ ...trees, [other]: slots });
    setBranch(other);
    setSearch("");
  }

  function championMeta(id: string) {
    const art = catalog.find((c) => c.id === id);
    const name = art?.name ?? state?.draft.pool.find((c) => c.champion_id === id)?.name ?? id;
    return { art, name };
  }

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
  const railUniverse = universe.filter((id) => !pins.includes(id) && matchesSearch(id));
  const range = result?.workspace_range;
  const isDay1 = Boolean(result && result.total_matches === 0);
  const startPatch = patch.from || result?.horizon.effective_from_patch || regimes?.active_regime?.reset_patch || (result ? "All" : "Default");

  function renderRailItem(id: string, isPinned: boolean) {
    const { art, name } = championMeta(id);
    const override = overrideByChampion.get(id);
    const isExcluded = !eligible(id) || unavailableSet.has(id);
    const isLocked = lockedIds.has(id);
    const isEnemy = enemyIds.has(id);
    const canSlot = Boolean(result && universe.includes(id) && next && !isExcluded && !isLocked && !isEnemy);
    return (
      <div
        key={(isPinned ? "pin-" : "pool-") + id}
        className={`forge-rail-item ${isExcluded ? "is-dimmed" : ""} ${isLocked ? "is-locked" : ""}`}
      >
        <div className="forge-rail-id">
          <ChampionPortrait name={name} imagePath={art?.image_url} compact fallbackLabel="No local portrait" />
          <div className="forge-rail-text">
            <strong>{name}</strong>
            <div className="forge-rail-tags">
              {override && <span className="forge-tier-pill">{override.comfort_tier}</span>}
              {isExcluded && <span className="forge-dim-pill">Excluded</span>}
              {isLocked && <span className="forge-dim-pill">In tree</span>}
            </div>
          </div>
        </div>
        <div className="forge-rail-actions">
          <button
            type="button"
            className={`forge-pin-btn ${isPinned ? "is-pinned" : ""}`}
            aria-label={isPinned ? `Unpin ${id}` : `Pin ${id}`}
            aria-pressed={isPinned}
            title={isPinned ? "Remove from pinned" : "Pin champion to top"}
            onClick={() => togglePin(id)}
          >
            {isPinned ? "★" : "☆"}
          </button>
          <button
            type="button"
            className="forge-slot-btn"
            aria-label={isPinned ? `Slot pinned ${id}` : `Slot ${id}`}
            disabled={!canSlot}
            onClick={() => canSlot && next && change([...slots, { role: next, champion_id: id }])}
          >
            + Slot
          </button>
        </div>
      </div>
    );
  }

  return (
    <section className="forge" aria-label="Draft Forge workbench">
      <div className="forge-strip" role="status">
        {guest && <span>Sandbox mode · Sign in for Team Playbooks &amp; Coach Overrides</span>}
        <strong>
          Preparation · Branch {branch} · {slots.length} / 5
        </strong>
        {state && <span>G{state.series.game_no} · {state.series.teams.map(t => t.name).join(" vs ")}{state.context.patch_id && " · " + state.context.patch_id} ·
          {" "}{!state.draft.selection?.blue_team_id ? "Side pending" : state.draft.selection.blue_team_id === state.context.perspective.team_id ? "Blue" : "Red"} · Fearless · {fearless.length} spent</span>}
        <span>{mode === "NONE" ? "General meta · No opponent" : mode === "MANUAL_DRAFT" ? "Manual enemy picks" :
          "Opponent · " + (scoutingTeams.find(t => t.team_id === effectiveScoutingTeamId)?.name ??
            opponent?.name ?? "Choose team")}</span>
        {mode === "WORKSPACE_SCOUTING" && state && !state.synthetic && <span>
          {!effectiveScoutingTeamId ? "Series draft only" : effectiveScoutingTeamId === opponent?.team_id ?
            "Series opponent history" : "Comparison team history"}</span>}
        <span>{next ? <>Next <RoleMark lane={next} /></> : "Composition complete"}</span>
        <span>
          {writing
            ? "Saving…"
            : result
              ? words(result.pool_basis) + " · " + stageCount(result.total_matches)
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
          <span>
            <strong>{clashSource ? "Clash & 5-Stack" : "Matchups reference"}</strong> · {handoffBanner}
          </span>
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

      <fieldset className="forge-grid" disabled={disabled || writing}>
        {/* COLUMN 1: Champion Rail (280px, Z0/Z1 flat surface) */}
        <section className="panel forge-rail" aria-label="Champion rail">
          <div className="forge-rail-head">
            <h2>Champion universe</h2>
            <span className="forge-mono-count">{universe.length}</span>
          </div>

          <label>
            Find champion
            <input
              ref={searchBox}
              disabled={!next}
              type="search"
              maxLength={160}
              placeholder="Filter champion…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </label>

          <div className="forge-role-chips" role="group" aria-label="Role filter">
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
                    setRailRole(item);
                    if (item !== "ALL" && open.includes(item)) {
                      setTarget(item);
                    }
                  }}
                >
                  {item === "ALL" ? "All" : <RoleMark lane={item} />}
                </button>
              );
            })}
          </div>

          <details className="forge-filters">
            <summary>
              Filters
              <span>{league === "ALL_TIER1" ? "All Tier 1" : league} · {startPatch} – {patch.to || "Latest"}</span>
              <span>Target: {next ? lanes[next].name : "Full"} · {sortLabels[sort]}</span>
            </summary>
            <div className="forge-filter-fields">
              <div className="forge-fields">
                <label>
                  League cohort
                  <select value={league} onChange={(e) => setLeague(e.target.value as LeagueCohort)}>
                    {leagues.map((l) => (
                      <option key={l}>{l}</option>
                    ))}
                  </select>
                </label>
                <label>
                  Target role
                  <select disabled={!next} value={next ?? ""} onChange={(e) => setTarget(e.target.value as Role)}>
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
                  {Object.entries(sortLabels).filter(([id]) => !guest || id !== "COACH_COMFORT").map(([id, label]) => <option key={id} value={id}>{label}</option>)}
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
              <select value="" onChange={(e) => setBans([...bans, e.target.value])}>
                <option value="" disabled>
                  Exclude champion
                </option>
                {bannable.map((id) => (
                  <option key={id}>{id}</option>
                ))}
              </select>
            </label>
            {bans.map((id) => (
              <Button key={id} variant="ghost" onClick={() => setBans(bans.filter((c) => c !== id))}>
                Unban {id}
              </Button>
            ))}
            {result && <p>Excluded IDs · {result.unavailable_champions.join(", ") || "None"}</p>}
          </details>

          {railPinned.length > 0 && (
            <div className="forge-pinned-section" aria-label="Pinned champions">
              <div className="forge-rail-subhead">
                <span>Pinned</span>
                <span className="forge-mono-count">{railPinned.length}</span>
              </div>
              <div className="forge-rail-items">{railPinned.map((id) => renderRailItem(id, true))}</div>
            </div>
          )}

          <div className="forge-pool-section" aria-label="Champion pool">
            {(railPinned.length > 0 || searchNeedle) && (
              <div className="forge-rail-subhead">
                <span>Pool</span>
                <span className="forge-mono-count">{railUniverse.length}</span>
              </div>
            )}
            <div className="forge-rail-items">
              {railUniverse.slice(0, 80).map((id) => renderRailItem(id, false))}
              {railUniverse.length === 0 && <p className="forge-muted">No matching champions in rail.</p>}
            </div>
          </div>
        </section>

        {/* COLUMN 2: Interactive 1 -> 5 Draft Tree on 20px Dot-Grid Canvas + Passport + Candidates */}
        <div className="forge-column forge-canvas">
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
            <div className="forge-row">
              {!trees.B && <span className="forge-muted">Open Branch B to copy this sequence.</span>}
              <Button variant="secondary" disabled={!slots.length} onClick={() => change(slots.slice(0, -1))}>
                Undo last pick
              </Button>
              <Button variant="ghost" disabled={!slots.length} onClick={() => change([])}>
                Clear
              </Button>
              <Button variant="ghost" onClick={resetAll}>
                Reset
              </Button>
            </div>

            <ol className="forge-slot-tree">
              {roles.map((role, slotIdx) => {
                const index = slots.findIndex((s) => s.role === role);
                const id = slots[index]?.champion_id;
                const locked = result?.locked.find((c) => c.role === role);
                const profile = locked?.structural_profile;
                const pairs = result?.synergies.filter((p) => p.ally_id === id || p.champion_id === id) ?? [];
                return (
                  <li key={role} className="forge-tree-node">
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
                          </div>
                        ) : (
                          <div className="forge-slot-empty-row">
                            <span className="forge-slot-vacant" aria-hidden="true">
                              +
                            </span>
                            <Button variant="secondary" onClick={() => setTarget(role)}
                              aria-label={(next === role ? "Target " : "Select ") + lanes[role].name}>
                              {next === role ? "Target" : "Select"}
                            </Button>
                          </div>
                        )}
                      </div>
                      {id && (
                        <>
                          {profile && (
                            <div className="forge-slot-stats">
                              AD {profile.damage_ad_pct}% · AP {profile.damage_ap_pct}% · {words(profile.range_band)} ·
                              Engage {numeric(profile.engage_score)}
                            </div>
                          )}
                          <Attribution note={locked?.coach_override} />
                          {pairs.length > 0 && (
                            <details>
                              <summary>
                                Synergies ·{" "}
                                {pairs
                                  .map((p) => (p.ally_id === id ? p.champion_id : p.ally_id) + " " + p.wins + "/" + p.games)
                                  .join(" · ")}
                              </summary>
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
                                setTarget(role);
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
                {result.selected_cohort} · {result.horizon.effective_from_patch ?? "All"} –{" "}
                {result.horizon.to_patch ?? "latest"}
                <div>
                  {result.cohort_exclusion_policy} · {result.excluded_scope} · {result.evidence_basis}
                </div>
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

          <section className="panel" aria-label="Ranked candidate list">
            <div className="forge-row forge-space-between">
              <h3>{next ? <>Ranked candidates · <RoleMark lane={next} /></> : "Completed composition"}</h3>
              {next && result && <span className="forge-mono-count">{result.candidates.length} shown</span>}
            </div>
            {next && result && !result.candidates.length && <p>No matches. Clear search or check exclusions.</p>}
            {!next && (
              <>
                <p>Remove a pick to test another champion.</p>
                {result && (
                  <details>
                    <summary>All ten ally pairs</summary>
                    <PairList rows={result.synergies} />
                  </details>
                )}
              </>
            )}
            <div className="forge-list">
              {result?.candidates.map((c) => {
                const isPinned = pins.includes(c.champion_id);
                return (
                  <article key={c.champion_id}>
                    <div className="forge-row forge-space-between">
                      {portrait(c.champion_id)}
                      <button
                        type="button"
                        className={`forge-pin-btn ${isPinned ? "is-pinned" : ""}`}
                        aria-label={isPinned ? `Unpin candidate ${c.champion_id}` : `Pin candidate ${c.champion_id}`}
                        aria-pressed={isPinned}
                        onClick={() => togglePin(c.champion_id)}
                      >
                        {isPinned ? "★" : "☆"}
                      </button>
                    </div>
                    <div className="forge-candidate-meta">
                      {c.structural_profile?.tags.join(" · ") ?? "No profile"} · Presence {pct(c.presence_rate)} · Blind{" "}
                      {pct(c.blind_rate)}
                    </div>
                    <Evidence row={c} />
                    <Attribution note={c.coach_override} />
                    <details>
                      <summary>
                        Fit &amp; pairs · {c.structural_fit < 0 ? "Unknown" : c.structural_fit + " gaps closed"}
                      </summary>
                      <p>{c.objective_score_basis}</p>
                      <PairList rows={c.synergies} />
                      <PairList rows={c.matchups} vs />
                    </details>
                    <Button onClick={() => next && change([...slots, { role: next, champion_id: c.champion_id }])}>
                      Add to {words(next)} · {c.champion_id}
                    </Button>
                  </article>
                );
              })}
            </div>
          </section>
        </div>

        {/* COLUMN 3: 4-Tab Contextual Forge Drawer (340px) */}
        <aside className="forge-column forge-right forge-drawer" aria-label="Forge contextual drawer">
          <div className="forge-drawer-tabs" role="tablist" aria-label="Forge drawer sections">
            {(
              [
                ["patch", "Patch Delta"],
                ["opponent", guest ? "Opponent" : "Opponent & SoloQ"],
                ["playbooks", "Playbooks"],
                ["ask", "Ask Kairon"],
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
                  onChange={(e) => {
                    const nextMode = e.target.value as typeof mode;
                    if (state && nextMode === "NONE" && !window.confirm("Use general meta without an opponent? Series pool restrictions still apply.")) return;
                    setMode(nextMode);
                    if (nextMode === "WORKSPACE_SCOUTING" && !state && !scoutingTeamId && scoutingTeams.length > 0) {
                      setScoutingTeamId(scoutingTeams[0].team_id);
                    }
                  }}
                >
                  <option value="NONE">General Meta (No Opponent)</option>
                  <option value="MANUAL_DRAFT">Manual Enemy Picks</option>
                  {!guest && <option value="WORKSPACE_SCOUTING" disabled={!state && scoutingTeams.length === 0}>
                    Bound Series / Scouting Opponent
                  </option>}
                </select>
              </label>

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
                  <label key={role}>
                    <span>Enemy <RoleMark lane={role} /></span>
                    <select aria-label={"Enemy " + lanes[role].name}
                      value={enemy.find((s) => s.role === role)?.champion_id ?? ""}
                      onChange={(e) => {
                        const rest = enemy.filter((s) => s.role !== role);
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
                    Loading Ask Kairon…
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
                <h3>Ask Kairon</h3>
                <p>Open a Match Series workspace to run context-bound Q&amp;A.</p>
                <p className="forge-muted">
                  Strategic Agent queries bind to a versioned workspace context hash so cited evidence stays verified
                  and read-only.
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
