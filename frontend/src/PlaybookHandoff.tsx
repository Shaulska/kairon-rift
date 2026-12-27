import type { BlueprintSlot, OpponentFrame, WorkspaceSnapshot } from "../../contracts/generated/http";
import { words } from "./WorkspaceUi";
import { RoleMark } from "./RoleMark";
import { DraftSlot, useChampionDisplay } from "./Champion";
import "./playbook-handoff.css";

type Assessment = NonNullable<WorkspaceSnapshot["assessment"]>;
type Review = NonNullable<Assessment["playbook_review"]>;

export function handoffHint(state: WorkspaceSnapshot | null, slots: BlueprintSlot[], frame?: OpponentFrame | null) {
  if (!state) return "Open a series to propose a plan.";
  if (state.stage !== "DRAFT" || state.draft.actions.length) return "Send before the first draft action.";
  if (state.draft.selection?.missing_reason) return "Resolve draft priority before sending.";
  if (frame?.workspace_id && frame.workspace_id !== state.workspace_id) return "Rebind scouting to the current workspace.";
  if (slots.length < 2) return "Add at least two picks for comparison.";
  const available = new Set(state.draft.pool.filter(c => c.available).map(c => c.champion_id));
  const unavailable = [...slots, ...(frame?.slots ?? [])].filter(s => !available.has(s.champion_id));
  const names = unavailable.map(s => state.draft.pool.find(c => c.champion_id === s.champion_id)?.name ?? s.champion_id);
  return names.length ? "Unavailable in the current draft: " + names.join(", ") : "";
}

export function HandoffFields({ state, slots, frame }: {
  state: WorkspaceSnapshot; slots: BlueprintSlot[]; frame?: OpponentFrame | null;
}) {
  const { chip } = useChampionDisplay(state);
  const reserved = new Set([...(frame?.preparation_exclusions ?? []),
    ...[...slots, ...(frame?.slots ?? [])].map(s => s.champion_id)]);
  const options = state.draft.pool.filter(c => c.available && !reserved.has(c.champion_id));
  return <div className="handoff-fields">
    <label className="planning-field">Anchor timing
      <select name="pick_order" defaultValue="FIRST">
        <option value="FIRST">First team pick</option>
        <option value="SECOND">Second team pick</option>
      </select>
    </label>
    {slots.length > 2 && <label className="planning-field"><span>If {chip(slots[0].champion_id)} is banned</span>
      <select name="reserve_pick" defaultValue="">
        <option value="">Practice placeholder</option>
        {options.map(c => <option key={c.champion_id} value={c.champion_id}>{c.name}</option>)}
      </select>
    </label>}
  </div>;
}

export function handoffFields(form: FormData) {
  return { pick_order: form.get("pick_order") ?? "FIRST", reserve_pick: form.get("reserve_pick") || null };
}

export function lineupChanged(state: WorkspaceSnapshot, review: Review) {
  const confirmedAt = state.roster?.lineups.find(l => l.game_no === state.series.game_no)?.confirmed_at ?? null;
  return confirmedAt !== review.lineup_confirmed_at;
}

export function SubmittedLineup({ state, review, assessment, championFor }: {
  state: WorkspaceSnapshot; review: Review; assessment: Assessment; championFor: (id: string) => string;
}) {
  const { chip, chips, images } = useChampionDisplay(state);
  const slots = review.ally_slots ?? [];
  const frame = review.opponent_frame;
  const opponents = frame?.slots ?? [];
  const passport = review.structural_passport;
  const outline = review.reserve_basis === "TWO_PICK_ALTERNATIVE";
  return <section className="submitted-lineup" aria-label="Submitted playbook">
    <div className="section-kicker">{words(review.scope)} · {review.blueprint_id.slice(0, 8)} · v{review.version}
      {review.source_blueprint_id && <> · From {review.source_blueprint_id.slice(0, 8)} v{review.source_version}</>}
    </div>
    <h3>{outline ? "Two-pick outline" : "Submitted lineup · " + slots.length + " / 5"}</h3>
    {outline && <p>Practice only. Unfilled roles do not establish readiness.</p>}
    <div className="handoff-slots">{slots.map((slot, index) =>
      <DraftSlot key={slot.role} name={championFor(slot.champion_id)} imagePath={images[slot.champion_id]}
        fallbackLabel={state.synthetic ? "Fictional champion" : "Portrait unavailable"}
        label={<><RoleMark lane={words(slot.role)} size={16} />
          {outline && index === 1 && " · Alternative"}</>} compact />
    )}</div>
    <p>Opponent · {frame?.mode === "MANUAL_DRAFT"
      ? opponents.length ? opponents.map(s => (
        <span className="kr-role-pair" key={s.role}>
          <RoleMark lane={words(s.role)} size={16} /> {chip(s.champion_id)}
        </span>
      )) : "No picks entered"
      : frame?.mode === "WORKSPACE_SCOUTING" ? "Current workspace scouting, not locked picks" : "Unspecified"}</p>
    {!!frame?.preparation_exclusions?.length && <p>Practice exclusions · {chips(frame.preparation_exclusions)}</p>}
    <p>Source patch {review.patch_id} · {review.league_cohort} · Series patch {assessment.patch_id}.
      {review.patch_id !== assessment.patch_id && " Different patches: no source-patch effect transferred."}</p>
    <p>Replacement · {chip(assessment.intent.flexible_pick)} · {words(review.reserve_basis)}.
      {" "}Manual review only. No automatic activation.</p>
    {lineupChanged(state, review) && <p role="alert">Lineup changed. Send the blueprint again before choosing a branch.</p>}
    {passport && <details>
      <summary>Submitted structural evidence · {passport.structural_coverage_count} / {passport.evaluated_slots} profiles</summary>
      <p>Unverified snapshot · {passport.ddragon_build ?? "No catalog build"} · {words(passport.damage_profile_label)}</p>
      {passport.gaps.map(g => <p key={g.code}>{g.summary} {g.remediation_hint}</p>)}
    </details>}
  </section>;
}
