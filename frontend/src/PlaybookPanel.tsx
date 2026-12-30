import { RoleMark, roleOrder as roles } from "./RoleMark";
import { useEffect, useRef, useState, type FormEvent } from "react";
import type {
  AuthStatusResponse, CatalogView, LeagueCohort, PlaybookBlueprintView as Blueprint, WorkspaceSnapshot,
} from "../../contracts/generated/http";
import { ChampionPortrait, useCatalogPortraits } from "./Champion";
import { type ChampionOption, resolveChampion, RoleChampionPicker, useLaneMeta } from "./RoleChampionPicker";
import { useWorkspaceShell } from "./WorkspaceShellContext";
import { ApiError, playbookApi } from "./api";
import { Badge, Button, words } from "./WorkspaceUi";
import { HandoffFields, handoffFields, handoffHint } from "./PlaybookHandoff";
import "./playbook.css";

const leagues: LeagueCohort[] = ["ALL_TIER1", "LCK", "LPL", "LEC", "LCP", "LCS"];
type Scope = Blueprint["scope"];

function Editor({ record, state, options, save, cancel, busy }: {
  options: ChampionOption[];
  record?: Blueprint;
  state: WorkspaceSnapshot | null;
  save: (fields: Record<string, unknown>) => void;
  cancel: () => void;
  busy: boolean;
}) {
  const [league, setLeague] = useState<LeagueCohort>(record?.league_cohort ?? "ALL_TIER1");
  const reference = useLaneMeta(league);
  const slots = record?.ally_slots ?? [];
  const order = [...new Set([...slots.map(slot => slot.role), ...roles])];
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const value = (key: string) => String(data.get(key) ?? "").trim();
    const ally_slots = order.filter(role => value(role)).map(role => ({
      role, champion_id: resolveChampion(options, value(role))?.id ?? value(role),
      note: slots.find(slot => slot.role === role)?.note ?? "",
    }));
    save({ title: value("title"), patch_id: value("patch"), from_patch: value("from") || null,
      league_cohort: value("league"), win_condition: value("win"), fallback_plan: value("fallback"), ally_slots });
  }
  return (
    <form className="panel planning-panel" onSubmit={submit}>
      <h2>{record ? "Edit blueprint" : "New blueprint"}</h2>
      <div className="book-fields">
        <label className="planning-field">Title
          <input name="title" required autoFocus maxLength={160} defaultValue={record?.title} /></label>
        <label className="planning-field">League cohort
          <select name="league" value={league} onChange={e => setLeague(e.target.value as LeagueCohort)}>
            {leagues.map(league => <option key={league}>{league}</option>)}
          </select></label>
        <label className="planning-field">Patch ID
          <input name="patch" required maxLength={160} defaultValue={record?.patch_id ?? state?.context.patch_id ?? ""} /></label>
        <label className="planning-field">From patch
          <input name="from" maxLength={160} defaultValue={record?.from_patch ?? ""} /></label>
      </div>
      <h3>Ally picks</h3>
      <p>Pick champions from Tier-1 pro meta or search by name/ID. Two picks compare an anchor and an alternative.
        Three to five travel together.</p>
      {reference && <small>{reference.synthetic && "Fictional stage fixture · "}Pro Stage Reference · Non-predictive ·
        Up to 12 active champions per role in the current cohort. Blueprint patches apply in Forge.</small>}
      <div className="book-slots book-editor">{order.map(role =>
        <div key={role} className="planning-field">
          <span className="book-role"><RoleMark lane={role} /> <span>{words(role)}</span></span>
          <RoleChampionPicker label={words(role)} name={role} options={options} heading={words(role) + " pro meta"}
            meta={reference?.lanes[role]} initial={slots.find(slot => slot.role === role)?.champion_id} />
        </div>)}</div>
      <div className="plan-fields">
        <label className="planning-field">Win condition
          <textarea name="win" required maxLength={400} defaultValue={record?.win_condition} /></label>
        <label className="planning-field">Fallback plan
          <textarea name="fallback" required maxLength={400} defaultValue={record?.fallback_plan} /></label>
      </div>
      <div className="book-row">
        <Button type="submit" disabled={busy}>{record ? "Save changes" : "Create blueprint"}</Button>
        <Button variant="secondary" disabled={busy} onClick={cancel}>Cancel</Button>
      </div>
    </form>
  );
}

export function PlaybookPanel({ auth, state, disabled, onAuthError, onReview }: {
  auth: AuthStatusResponse;
  state: WorkspaceSnapshot | null;
  disabled?: boolean;
  onAuthError: (error: unknown) => void;
  onReview: (state: WorkspaceSnapshot) => void;
}) {
  const { handoffToDraftForge, navigateView } = useWorkspaceShell();
  const [catalog, setCatalog] = useState<CatalogView | null>(null);
  const images = useCatalogPortraits(true, setCatalog);
  const options: ChampionOption[] = [...(catalog?.champions ?? [])];
  for (const pick of state?.draft.pool ?? []) {
    if (!options.some(c => c.id === pick.champion_id)) options.push({ id: pick.champion_id, name: pick.name });
  }
  const [scope, setScope] = useState<Scope>("PERSONAL");
  const [records, setRecords] = useState<Blueprint[]>([]);
  const [editing, setEditing] = useState<Blueprint | "new" | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [refresh, setRefresh] = useState(0);
  const pending = useRef<AbortController | null>(null);
  const reload = useRef<HTMLButtonElement>(null);
  const busy = loading || Boolean(disabled);
  const coach = auth.principal?.role === "COACH";
  const team = auth.auth_mode === "LOCAL_LOOPBACK" ? "local-team" : auth.principal?.team_id;
  const write = Boolean(team && (coach || auth.principal?.role === "ANALYST"));
  const personal = scope === "PERSONAL";
  const visible = records.filter(item => item.scope === scope);

  function failure(reason: unknown) {
    if (reason instanceof ApiError && (reason.status === 401 || reason.code === "FORBIDDEN_TEAM")) {
      setRecords([]);
      onAuthError(reason);
    } else {
      setError(reason instanceof Error ? reason.message : "Could not confirm this change.");
    }
  }

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError("");
    playbookApi(auth).list(controller.signal).then(data => {
      if (!controller.signal.aborted) setRecords(data.blueprints);
    }).catch(reason => {
      if (!controller.signal.aborted) failure(reason);
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => { controller.abort(); pending.current?.abort(); };
  }, [refresh, auth, onAuthError]);

  async function submit(item?: Blueprint, action?: string, fields: Record<string, unknown> = {}) {
    if (pending.current || busy) return;
    const controller = new AbortController();
    pending.current = controller;
    setLoading(true);
    setError("");
    try {
      const path = item ? "/" + encodeURIComponent(item.blueprint_id) + "/" + action : "";
      const result = await playbookApi(auth).save(path,
        item ? { expected_version: item.version, ...fields } : { scope, ...fields }, controller.signal);
      if (controller.signal.aborted) return;
      if ("workspace" in result) {
        onReview(result.workspace);
        return;
      }
      setRecords(previous => [result, ...previous.filter(row => row.blueprint_id !== result.blueprint_id)]);
      setScope(result.scope);
      setEditing(null);
    } catch (reason) {
      if (!controller.signal.aborted) failure(reason);
    } finally {
      pending.current = null;
      if (!controller.signal.aborted) setLoading(false);
    }
  }

  const record = editing && editing !== "new" ? editing : undefined;
  return (
    <section className="playbook planning-panel" aria-label="Playbook spaces">
      <div className="book-row">
        <div className="book-row" role="group" aria-label="Playbook space">
          {(["PERSONAL", "TEAM"] as const).map(space =>
            <button key={space} type="button" className="button button-secondary" aria-pressed={scope === space}
              disabled={loading || Boolean(editing)} onClick={() => setScope(space)}>
              {space === "PERSONAL" ? "Personal Sandbox" : "Team Playbook"}
            </button>)}
        </div>
        {!editing && <button className="button button-ghost" type="button" ref={reload}
          aria-disabled={busy} aria-busy={loading} aria-label="Reload Playbook"
          onClick={() => { if (!busy) setRefresh(n => n + 1); }}>Reload</button>}
      </div>
      <p>{personal ? "Personal Sandbox blueprints are private to your account until published."
        : team ? "Shared with " + team + ". Only coaches can approve a blueprint or activate a plan."
        : "Select a team to open its Playbook."}</p>
      {!write && <p className="role-authority-hint">Publishing requires an active Coach or Analyst membership.</p>}
      {error && <div role="alert">{error} <Button variant="secondary" onClick={() => {
        setEditing(null); setRefresh(n => n + 1);
        requestAnimationFrame(() => reload.current?.focus());
      }}>Discard edits and reload</Button></div>}
      {loading && <p role="status">Checking Playbook…</p>}
      {editing ? <Editor record={record} state={state} options={options} busy={busy} cancel={() => setEditing(null)}
        save={fields => void submit(record, "update", fields)} /> :
        <>
          <div className="book-row">
            <h2>{personal ? "Private drafts" : "Team blueprints"}</h2>
            <Button variant="secondary" disabled={busy} onClick={() => navigateView("forge")}>Build visually in Draft Forge</Button>
            {(personal || write) && <Button disabled={busy} onClick={() => setEditing("new")}>New blueprint</Button>}
          </div>
          {!visible.length && !loading && !error && <p>{personal || write ? "No saved plans. Choose New blueprint or build in Draft Forge." : "No team blueprints yet. Explore a composition in Draft Forge."}</p>}
          {visible.map(item => {
            const slots = item.ally_slots ?? [];
            const archived = item.status === "ARCHIVED";
            const canEdit = !archived && (personal || coach || (write && item.status === "PROPOSED"));
            const sendHint = handoffHint(state, slots, item.opponent_frame);
            return (
              <article key={item.blueprint_id} className="panel planning-panel">
                <div className="book-row"><h3>{item.title}</h3><Badge>{item.status} · v{item.version}</Badge>
                  <Badge>By {item.author_display_name}</Badge>
                  {item.source_blueprint_id && <Badge>Source {item.source_blueprint_id.slice(0, 8)} · v{item.source_version}</Badge>}
                </div>
                <p>Patch {item.patch_id}{item.from_patch && " · From " + item.from_patch} · {item.league_cohort}</p>
                {!!slots.length && <div className="book-slots">{slots.map((slot, i) => {
                  const name = options.find(c => c.id === slot.champion_id)?.name ?? slot.champion_id;
                  return <div key={slot.role}>
                    <small className="book-role"><RoleMark lane={slot.role} /> <span>{words(slot.role)}</span>
                      {i === 0 ? " · Required" : i === 1 && slots.length === 2 ? " · Flexible" : ""}</small>
                    <strong title={slot.champion_id}>
                      <ChampionPortrait name={name} imagePath={images[slot.champion_id]} compact fallbackLabel="No local portrait" />
                      {name}
                    </strong>
                    {slot.note && <span>{slot.note}</span>}
                  </div>;
                })}</div>}
                <div className="assessment-evidence">
                  <div>Win condition<strong>{item.win_condition}</strong></div>
                  <div>Fallback plan<strong>{item.fallback_plan}</strong></div>
                </div>
                <div className="book-row">
                  <Button variant="secondary" disabled={busy} onClick={() => handoffToDraftForge({
                    source: "playbook", sourceLabel: "Playbook · " + item.title, league: item.league_cohort,
                    fromPatch: item.from_patch ?? "", toPatch: item.patch_id,
                    allySlots: slots.map(({ role, champion_id }) => ({ role, champion_id })),
                    enemySlots: item.opponent_frame?.mode === "MANUAL_DRAFT"
                      ? (item.opponent_frame.slots ?? []).map(({ role, champion_id }) => ({ role, champion_id })) : [],
                  })}>Open in Draft Forge</Button>
                  {canEdit && <Button variant="secondary" disabled={busy} onClick={() => setEditing(item)}>Edit</Button>}
                  {personal && !archived && <Button disabled={busy || !write} onClick={() => void submit(item, "publish")}>
                    Publish to Team</Button>}
                  {!personal && <Button variant="secondary" disabled={busy} onClick={() => void submit(item, "fork")}>
                    Fork to Personal</Button>}
                  {!personal && item.status === "PROPOSED" && <>
                    <Button disabled={busy || !coach} onClick={() => void submit(item, "approve")}>Approve</Button>
                    {!coach && <small>Coach authority required</small>}
                  </>}
                  {!archived && (personal || coach) && <Button variant="ghost" disabled={busy}
                    onClick={() => void submit(item, "archive")}>Archive</Button>}
                </div>
                {item.linked_workspace_id && <p>Sent to series {item.linked_workspace_id}</p>}
                {!archived && write && <form className="book-send" onSubmit={event => {
                  event.preventDefault();
                  if (!state || sendHint) return;
                  void submit(item, "send-to-workspace", {
                    workspace_id: state.workspace_id, expected_state_version: state.context.state_version,
                    context_ref: state.context_ref, ...handoffFields(new FormData(event.currentTarget)),
                  });
                }}>
                  <p>{sendHint || `Shares intent, all submitted picks, opponent frame and structural context with ${team} as PROPOSED. No personal slot notes or automatic locks.`}</p>
                  {state && !sendHint && <HandoffFields state={state} slots={slots} frame={item.opponent_frame} />}
                  <Button type="submit" variant="secondary" disabled={busy || Boolean(sendHint)}>Send to Series Workspace</Button>
                </form>}
              </article>
            );
          })}
        </>}
    </section>
  );
}
