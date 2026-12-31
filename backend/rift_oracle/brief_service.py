# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Dual Staff / Player-Safe brief issuance, revocation, and strict server-side whitelist export.

Player briefs are built exclusively from an explicit allowlist payload; internal staff notes,
carried notes, scouting findings, result corrections, STAFF_ONLY tasks, revoked tasks, and
raw provenance never enter player rendering functions across md, html, or chat formats.
"""
from __future__ import annotations

import copy
from hashlib import sha256
from threading import Lock
from time import monotonic
from datetime import datetime, timezone
from html import escape
import re
from typing import Any, Literal
from uuid import uuid4

from rift_contracts.models import sanitize_stop_prefix

from .copilot_models import BriefProjectionResponse, CustomBriefDraft
from .fixture import champions_for, opponent_team, rules_for, staff_team, team_ids_for, teams_for
from .http_models import BriefSnapshot, DualBriefExportResponse
from .roster_rules import ROLES, readiness

BriefAudience = Literal["staff", "player"]
BriefFormat = Literal["md", "html", "chat"]

_STOP_PREFIX_RE = re.compile(r"^stop(?:\s|[:.\-–—]|$)", re.IGNORECASE)

_BRIEF_HTML_HEAD = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>{title}</title><style>
body{{font:15px/1.55 'Plus Jakarta Sans',system-ui,-apple-system,sans-serif;color:#0A2458;background:#FFFFFF;margin:24px;overflow-wrap:anywhere}}
h1,h2,h3{{font-family:'Plus Jakarta Sans',system-ui,-apple-system,sans-serif;color:#0088CC;font-weight:700;break-after:avoid}}
h1{{font-size:22px;margin:0 0 8px;color:#0A2458;border-bottom:2px solid #0088CC;padding-bottom:6px}}
h2{{font-size:16px;margin:18px 0 6px}}
p,li{{margin:4px 0;break-inside:avoid}}
ul{{margin:4px 0 8px;padding-left:20px}}
.meta{{font-family:'IBM Plex Mono',ui-monospace,SFMono-Regular,monospace;font-size:12px;color:#334E7B}}
.tag{{display:inline-block;padding:1px 6px;border-radius:4px;font-size:11px;font-weight:600;background:#E6F4FC;color:#0A2458}}
.footer{{margin-top:20px;padding-top:8px;border-top:1px solid #C7DFF0;font-size:12px;color:#334E7B}}
@media print{{@page{{size:A4;margin:16mm}}body{{font-size:10pt;margin:0;color:#0A2458}}h1,h2,h3{{color:#0A2458}}}}
</style></head><body>"""


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _single_line(text: str) -> str:
    return " ".join(str(text).split())


def format_fallback_cue(fallback: str) -> str:
    """Render a normalized fallback line without ever duplicating a leading 'Stop'."""
    cleaned = _single_line(sanitize_stop_prefix(fallback))
    if _STOP_PREFIX_RE.match(cleaned):
        return cleaned
    return f"Stop: {cleaned}"


def brief_snapshots(state: dict[str, Any]) -> list[dict[str, Any]]:
    """Return only public BriefSnapshot metadata entries (never internal frozen bundles)."""
    return [BriefSnapshot.model_validate(item).model_dump(mode="json") for item in state.get("briefs") or []]


def active_brief_for_map(state: dict[str, Any], map_no: int) -> dict[str, Any] | None:
    for item in reversed(state.get("briefs") or []):
        if item["map_no"] == map_no and item["status"] == "ACTIVE":
            return BriefSnapshot.model_validate(item).model_dump(mode="json")
    return None


def revoke_active_brief(state: dict[str, Any], map_no: int, body: dict, actor_id: str, *,
                        reason: str, manual: bool = False) -> bool:
    """Mark any ACTIVE brief for map_no as REVOKED; returns True if a brief was revoked."""
    from . import domain

    now = _now_utc()
    revoked = False
    for item in state.get("briefs") or []:
        if item["map_no"] == map_no and item["status"] == "ACTIVE":
            item["status"] = "REVOKED"
            item["revoked_at"] = now
            item["revoked_reason"] = reason
            code = reason if not manual and reason in {"TASK_VISIBILITY_CHANGED", "RESULT_CORRECTED"} else "COACH_REVOKED"
            domain.record_staff_action(state, body, actor_id, "BRIEF_REVOKED", item["brief_version"],
                                       f"Revoked Brief v{item['brief_version']} ({code})", decision="REVOKED",
                                       parent=item["brief_id"], map_no=map_no)
            revoked = True
    return revoked


def _approver(name: str) -> str:
    label = _single_line(name).strip()
    return label if label and not label.startswith("usr-") and "@" not in label else "Coach"


def issue_brief(state: dict[str, Any], target: str, body: dict[str, Any], *, actor_id: str,
                display_name: str = "Coach") -> None:
    """Freeze an immutable BriefSnapshot + server-side bundle for the current map's ACTIVE plan."""
    from . import domain

    ws_id, map_str = target.rsplit(":", 1)
    domain.require_resource(state["workspace_id"], ws_id)
    map_no = int(map_str)
    if map_no != state["game_no"]:
        raise domain.DomainError("STALE_CONTEXT", "Brief issuance must target the current map.", 409)
    if state.get("stage") in ("REVIEW", "COMPLETE") or state.get("review_adaptation") is not None:
        raise domain.DomainError(
            "ILLEGAL_ACTION",
            "Cannot issue a map brief after map completion or from a next-map review adaptation.",
            422,
            "Advance to the next map and activate its plan before issuing a new map brief.",
        )
    plan = state.get("plan")
    if not plan or plan.get("lifecycle") != "ACTIVE":
        raise domain.DomainError(
            "ILLEGAL_ACTION",
            "An ACTIVE plan on this map is required before issuing a brief.",
            422,
            "Activate the current map plan first, then issue the brief.",
        )

    briefs = state.setdefault("briefs", [])
    for existing in briefs:
        if existing["map_no"] == map_no and existing["status"] == "ACTIVE":
            existing["status"] = "SUPERSEDED"

    brief_version = max((b["brief_version"] for b in briefs if b["map_no"] == map_no), default=0) + 1
    context = domain.current_context(state)
    context_hash = domain.context_reference(context)["context_hash"]
    now = _now_utc()
    brief_id = f"{state['workspace_id']}-brief-m{map_no}-v{brief_version}"

    snapshot_record = BriefSnapshot(
        brief_id=brief_id,
        map_no=map_no,
        plan_version=plan["plan_version"],
        brief_version=brief_version,
        issued_by=actor_id,
        issued_at=now,
        context_hash=context_hash,
        status="ACTIVE",
        revoked_at=None,
        revoked_reason=None,
    ).model_dump(mode="json")

    teams = teams_for(state)
    team_name_by_id = {t["team_id"]: t["name"] for t in teams}
    home_id, away_id = team_ids_for(state)
    score_str = f"{team_name_by_id[home_id]} {state['scores'][home_id]}–{state['scores'][away_id]} {team_name_by_id[away_id]}"
    champ_name_by_id = {c["champion_id"]: c["name"] for c in champions_for(state)}
    picks_raw, bans_raw = domain.picks_and_bans(state)
    picks_by_team = {
        team_name_by_id.get(tid, tid): [champ_name_by_id.get(cid, cid) for cid in cids]
        for tid, cids in picks_raw.items()
    }
    bans = [champ_name_by_id.get(cid, cid) for cid in bans_raw]

    fit = readiness(state)
    role_assignments = {
        role: champ_name_by_id.get(cid, cid)
        for role, cid in (fit.get("assignments") or {}).items()
    }

    patch_id = context.get("patch_id") or state.get("patch_id") or "Unknown"
    own_id = staff_team(state)
    opp_id = opponent_team(state)
    rules = rules_for(state)

    # Activation puts the approved condition first only for a human revision.
    objectives = list(plan.get("map_objectives") or [])
    condition = objectives.pop(0) if plan.get("author_kind") == "HUMAN" and objectives else plan["series_intent"]
    assumptions = plan.get("assumptions") or []
    rationale = assumptions[0] if plan.get("author_kind") == "HUMAN" and assumptions else (
        objectives[0] if objectives else condition
    )
    bundle = {
        "draft_rationale": rationale,
        "brief_id": brief_id,
        "brief_version": brief_version,
        "map_no": map_no,
        "plan_version": plan["plan_version"],
        "team_names": [t["name"] for t in teams],
        "staff_team_name": team_name_by_id.get(own_id, own_id),
        "opponent_team_name": team_name_by_id.get(opp_id, opp_id),
        "score": score_str,
        "patch_id": patch_id,
        "ruleset_label": rules.label,
        "issued_by": _approver(display_name),
        "issued_at": now,
        "context_hash": context_hash,
        "picks_by_team": picks_by_team,
        "bans": bans,
        "role_assignments": role_assignments,
        "series_intent": plan["series_intent"],
        "win_condition": condition,
        "map_objectives": objectives,
        "constraints": list(plan.get("constraints") or []),
        "assumptions": list(plan.get("assumptions") or []),
        "scenario_options": list(plan.get("scenario_options") or []),
        "role_tasks": copy.deepcopy(plan.get("role_tasks") or []),
        "map_notes": copy.deepcopy([n for n in state.get("map_notes") or [] if n["map_no"] == map_no]),
        "carried_notes": copy.deepcopy(state.get("carried_notes") or []),
        "attached_scouting_findings": copy.deepcopy(state.get("attached_scouting_findings") or []),
        "result_corrections": copy.deepcopy(state.get("result_corrections") or []),
    }

    briefs.append(snapshot_record)
    state.setdefault("brief_bundles", {})[brief_id] = bundle
    domain.record_staff_action(state, body, actor_id, "BRIEF_ISSUED", brief_version,
                               f"Issued Brief v{brief_version} · Plan v{plan['plan_version']}", action_id=brief_id)
    domain.bump(state)


def revoke_brief(state: dict[str, Any], target: str, body: dict[str, Any], *, actor_id: str) -> None:
    """Revoke the current ACTIVE brief for map_no (COACH only)."""
    from . import domain

    ws_id, map_str = target.rsplit(":", 1)
    domain.require_resource(state["workspace_id"], ws_id)
    map_no = int(map_str)
    reason = body.get("reason") or "COACH_REVOKED"
    if not revoke_active_brief(state, map_no, body, actor_id, reason=reason, manual=True):
        raise domain.DomainError(
            "ILLEGAL_ACTION",
            "No active brief exists for this map to revoke.",
            422,
            "Issue a brief before revoking it.",
        )
    domain.bump(state)


def _build_player_whitelist(bundle: dict[str, Any]) -> dict[str, Any]:
    """Construct the strict allowlisted player payload; internal staff fields never cross this boundary."""
    role_order = {role: idx for idx, role in enumerate(ROLES)}
    player_tasks = [
        {
            "role": str(task["role"]),
            "phase": _single_line(task["phase"]),
            "trigger": _single_line(task["trigger"]),
            "fallback": format_fallback_cue(task["fallback"]),
        }
        for task in bundle.get("role_tasks") or []
        if task.get("audience") == "PLAYER_VISIBLE" and task.get("revoked_at") is None
    ]
    player_tasks.sort(key=lambda item: (role_order.get(item["role"], 99), item["phase"]))
    return {
        "team_names": [str(name) for name in bundle["team_names"]],
        "map_no": int(bundle["map_no"]),
        "score": str(bundle["score"]),
        "patch_id": str(bundle["patch_id"]),
        "brief_version": int(bundle["brief_version"]),
        "issued_by": str(bundle["issued_by"]),
        "issued_at": str(bundle["issued_at"]),
        "picks_by_team": {str(team): [str(c) for c in champs] for team, champs in bundle["picks_by_team"].items()},
        "role_assignments": {str(role): str(champ) for role, champ in (bundle.get("role_assignments") or {}).items()},
        "win_condition": _single_line(bundle["win_condition"]),
        "role_tasks": player_tasks,
    }


def _player_footer(payload: dict[str, Any]) -> str:
    return f"Brief v{payload['brief_version']} · Approved by {payload['issued_by']}"


def _render_player_md(payload: dict[str, Any]) -> str:
    teams_title = " vs ".join(payload["team_names"])
    lines = [
        f"# {teams_title} — Map {payload['map_no']} Player Brief",
        "",
        f"- **Score:** {payload['score']}",
        f"- **Patch:** {payload['patch_id']}",
        f"- **Issued:** {payload['issued_at']}",
        "",
        "## Win Condition",
        payload["win_condition"],
        "",
        "## Locked Draft Picks",
    ]
    for team, picks in payload["picks_by_team"].items():
        lines.append(f"- **{team}:** {', '.join(picks) if picks else 'None'}")
    if payload["role_assignments"]:
        assigned = " · ".join(f"{role}: {champ}" for role, champ in payload["role_assignments"].items())
        lines.append(f"- **Confirmed Roles:** {assigned}")
    lines.extend(["", "## Role Tasks"])
    if payload["role_tasks"]:
        for task in payload["role_tasks"]:
            lines.append(
                f"- **{task['role']}** ({task['phase']}): {task['trigger']} — {task['fallback']}"
            )
    else:
        lines.append("- No player-visible role tasks assigned for this map.")
    lines.extend(["", "---", _player_footer(payload), ""])
    return "\n".join(lines)


def _render_player_html(payload: dict[str, Any]) -> str:
    teams_title = " vs ".join(payload["team_names"])
    title = escape(f"{teams_title} — Map {payload['map_no']} Player Brief", quote=True)
    parts = [
        _BRIEF_HTML_HEAD.format(title=title),
        f"<h1>{escape(teams_title, quote=True)} — Map {payload['map_no']} Player Brief</h1>",
        f"<p class=\"meta\">Score: {escape(payload['score'], quote=True)} · "
        f"Patch: {escape(payload['patch_id'], quote=True)} · "
        f"Issued: {escape(payload['issued_at'], quote=True)}</p>",
        "<h2>Win Condition</h2>",
        f"<p>{escape(payload['win_condition'], quote=True)}</p>",
        "<h2>Locked Draft Picks</h2><ul>",
    ]
    for team, picks in payload["picks_by_team"].items():
        picks_str = ", ".join(picks) if picks else "None"
        parts.append(f"<li><strong>{escape(team, quote=True)}:</strong> {escape(picks_str, quote=True)}</li>")
    if payload["role_assignments"]:
        assigned = " · ".join(f"{role}: {champ}" for role, champ in payload["role_assignments"].items())
        parts.append(f"<li><strong>Confirmed Roles:</strong> {escape(assigned, quote=True)}</li>")
    parts.append("</ul><h2>Role Tasks</h2><ul>")
    if payload["role_tasks"]:
        for task in payload["role_tasks"]:
            parts.append(
                f"<li><strong>{escape(task['role'], quote=True)}</strong> "
                f"({escape(task['phase'], quote=True)}): "
                f"{escape(task['trigger'], quote=True)} — "
                f"{escape(task['fallback'], quote=True)}</li>"
            )
    else:
        parts.append("<li>No player-visible role tasks assigned for this map.</li>")
    parts.append(f"</ul><p class=\"footer\">{escape(_player_footer(payload), quote=True)}</p></body></html>")
    return "\n".join(parts)


def _render_player_chat(payload: dict[str, Any]) -> str:
    teams_title = " vs ".join(payload["team_names"])
    lines = [
        f"**{teams_title} · Map {payload['map_no']}** ({payload['score']} · Patch {payload['patch_id']})",
        f"**Win Condition:** {payload['win_condition']}",
    ]
    pick_summary = " | ".join(
        f"{team}: {', '.join(picks) if picks else '—'}" for team, picks in payload["picks_by_team"].items()
    )
    lines.append(f"**Draft:** {pick_summary}")
    if payload["role_assignments"]:
        assigned = " · ".join(f"{role} {champ}" for role, champ in payload["role_assignments"].items())
        lines.append(f"**Roles:** {assigned}")
    if payload["role_tasks"]:
        for task in payload["role_tasks"]:
            lines.append(
                f"• **{task['role']}** [{task['phase']}]: {task['trigger']} ({task['fallback']})"
            )
    else:
        lines.append("• No player-visible role tasks assigned.")
    lines.append(f"_{_player_footer(payload)}_")
    return "\n".join(lines) + "\n"


def _sorted_staff_tasks(bundle: dict[str, Any]) -> list[dict[str, Any]]:
    role_order = {role: idx for idx, role in enumerate(ROLES)}
    tasks = [
        {
            "role": str(task["role"]),
            "phase": _single_line(task["phase"]),
            "trigger": _single_line(task["trigger"]),
            "fallback": format_fallback_cue(task["fallback"]),
            "audience": str(task.get("audience", "STAFF_ONLY")),
            "revoked_at": task.get("revoked_at"),
        }
        for task in bundle.get("role_tasks") or []
    ]
    tasks.sort(key=lambda item: (role_order.get(item["role"], 99), item["phase"]))
    return tasks


def _format_note_clock(game_ms: int | None) -> str:
    if game_ms is None:
        return "Map note"
    total_sec = game_ms // 1000
    return f"{total_sec // 60:02d}:{total_sec % 60:02d}"


def _staff_plan(bundle: dict[str, Any]) -> list[tuple[str, str]]:
    findings = bundle.get("attached_scouting_findings") or []
    tendency = (f"{findings[0]['team_name']} · {findings[0]['summary']} (as of {findings[0]['as_of']})"
                if findings else "No verified opponent finding attached.")
    rationale = bundle.get("draft_rationale") or bundle["win_condition"]
    # Pre-split snapshots only recorded intent under win_condition.
    return [
        ("Why this draft", _single_line(rationale)),
        ("Opponent tendency", _single_line(tendency)),
        ("Series Intent", _single_line(bundle.get("series_intent") or bundle["win_condition"])),
        ("Win Condition", _single_line(bundle["win_condition"])),
        *(("Objective", _single_line(obj)) for obj in bundle.get("map_objectives") or []),
    ]


def _render_staff_md(bundle: dict[str, Any]) -> str:
    teams_title = " vs ".join(bundle["team_names"])
    lines = [
        f"# {teams_title} — Map {bundle['map_no']} Staff Brief",
        "",
        f"- **Score:** {bundle['score']}",
        f"- **Patch:** {bundle['patch_id']}",
        f"- **Ruleset:** {bundle['ruleset_label']}",
        f"- **Plan Version:** v{bundle['plan_version']}",
        f"- **Brief Version:** v{bundle['brief_version']}",
        f"- **Issued By:** {bundle['issued_by']} at {bundle['issued_at']}",
        f"- **Context Hash:** `{bundle['context_hash']}`",
        "",
        "## Win Condition & Plan",
        *(f"- **{label}:** {value}" for label, value in _staff_plan(bundle)),
    ]
    for opt in bundle.get("scenario_options") or []:
        lines.append(f"- **Fallback Option:** {_single_line(opt)}")
    lines.extend(["", "## Locked Draft"])
    for team, picks in bundle["picks_by_team"].items():
        lines.append(f"- **{team} Picks:** {', '.join(picks) if picks else 'None'}")
    lines.append(f"- **Bans:** {', '.join(bundle.get('bans') or []) or 'None'}")
    if bundle.get("role_assignments"):
        assigned = " · ".join(f"{role}: {champ}" for role, champ in bundle["role_assignments"].items())
        lines.append(f"- **Confirmed Roles:** {assigned}")

    lines.extend(["", "## Role Tasks (Staff & Player)"])
    tasks = _sorted_staff_tasks(bundle)
    if tasks:
        for task in tasks:
            status_tag = "REVOKED" if task["revoked_at"] else task["audience"]
            lines.append(
                f"- [{status_tag}] **{task['role']}** ({task['phase']}): {task['trigger']} — {task['fallback']}"
            )
    else:
        lines.append("- No role tasks recorded.")

    lines.extend(["", "## Map Notes"])
    map_notes = bundle.get("map_notes") or []
    if map_notes:
        for note in map_notes:
            carry = " · carry to next" if note.get("carry_to_next") else ""
            lines.append(
                f"- [{note['source']} · {_format_note_clock(note.get('game_ms'))}{carry}] {_single_line(note['text'])}"
            )
    else:
        lines.append("- No notes recorded for this map.")

    carried = bundle.get("carried_notes") or []
    if carried:
        lines.extend(["", "## Carried Notes (Prior Maps)"])
        for note in carried:
            lines.append(
                f"- [From Map {note['map_no']} · {note['source']}] {_single_line(note['text'])}"
            )

    scouting = bundle.get("attached_scouting_findings") or []
    if scouting:
        lines.extend(["", "## Attached Scouting Findings"])
        for finding in scouting:
            lines.append(
                f"- [{finding['decision_effect']}] {_single_line(finding['target_assumption'])} — "
                f"{_single_line(finding['summary'])} ({finding['evidence_basis']}, {finding['visibility']}, cutoff {finding['cutoff']})"
            )

    corrections = bundle.get("result_corrections") or []
    if corrections:
        lines.extend(["", "## Result Corrections Audit"])
        for corr in corrections:
            lines.append(
                f"- Map {corr['map_no']}: {corr['previous_winner_team_id']} -> {corr['new_winner_team_id']} "
                f"by {_approver(corr['recorded_by'])} ({corr['recorded_at']}): {_single_line(corr['reason'])}"
            )

    lines.extend([
        "",
        "---",
        f"Staff Brief v{bundle['brief_version']} · Approved by {bundle['issued_by']} · {bundle['context_hash']}",
        "",
    ])
    return "\n".join(lines)


def _render_staff_html(bundle: dict[str, Any]) -> str:
    teams_title = " vs ".join(bundle["team_names"])
    title = escape(f"{teams_title} — Map {bundle['map_no']} Staff Brief", quote=True)
    parts = [
        _BRIEF_HTML_HEAD.format(title=title),
        f"<h1>{escape(teams_title, quote=True)} — Map {bundle['map_no']} Staff Brief</h1>",
        f"<p class=\"meta\">Score: {escape(bundle['score'], quote=True)} · "
        f"Patch: {escape(bundle['patch_id'], quote=True)} · "
        f"Plan v{bundle['plan_version']} · Brief v{bundle['brief_version']} · "
        f"Approved by {escape(bundle['issued_by'], quote=True)}</p>",
        "<h2>Win Condition &amp; Plan</h2><ul>",
        *(f"<li><strong>{label}:</strong> {escape(value, quote=True)}</li>" for label, value in _staff_plan(bundle)),
    ]
    for opt in bundle.get("scenario_options") or []:
        parts.append(f"<li><strong>Fallback Option:</strong> {escape(_single_line(opt), quote=True)}</li>")
    parts.append("</ul><h2>Locked Draft</h2><ul>")
    for team, picks in bundle["picks_by_team"].items():
        picks_str = ", ".join(picks) if picks else "None"
        parts.append(f"<li><strong>{escape(team, quote=True)} Picks:</strong> {escape(picks_str, quote=True)}</li>")
    bans_str = ", ".join(bundle.get("bans") or []) or "None"
    parts.append(f"<li><strong>Bans:</strong> {escape(bans_str, quote=True)}</li>")
    if bundle.get("role_assignments"):
        assigned = " · ".join(f"{role}: {champ}" for role, champ in bundle["role_assignments"].items())
        parts.append(f"<li><strong>Confirmed Roles:</strong> {escape(assigned, quote=True)}</li>")

    parts.append("</ul><h2>Role Tasks (Staff &amp; Player)</h2><ul>")
    tasks = _sorted_staff_tasks(bundle)
    if tasks:
        for task in tasks:
            status_tag = "REVOKED" if task["revoked_at"] else task["audience"]
            parts.append(
                f"<li><span class=\"tag\">{escape(status_tag, quote=True)}</span> "
                f"<strong>{escape(task['role'], quote=True)}</strong> "
                f"({escape(task['phase'], quote=True)}): "
                f"{escape(task['trigger'], quote=True)} — "
                f"{escape(task['fallback'], quote=True)}</li>"
            )
    else:
        parts.append("<li>No role tasks recorded.</li>")

    parts.append("</ul><h2>Map Notes</h2><ul>")
    map_notes = bundle.get("map_notes") or []
    if map_notes:
        for note in map_notes:
            carry = " · carry to next" if note.get("carry_to_next") else ""
            meta = f"{note['source']} · {_format_note_clock(note.get('game_ms'))}{carry}"
            parts.append(
                f"<li><strong>[{escape(meta, quote=True)}]</strong> {escape(_single_line(note['text']), quote=True)}</li>"
            )
    else:
        parts.append("<li>No notes recorded for this map.</li>")
    parts.append("</ul>")

    carried = bundle.get("carried_notes") or []
    if carried:
        parts.append("<h2>Carried Notes (Prior Maps)</h2><ul>")
        for note in carried:
            meta = f"From Map {note['map_no']} · {note['source']}"
            parts.append(
                f"<li><strong>[{escape(meta, quote=True)}]</strong> {escape(_single_line(note['text']), quote=True)}</li>"
            )
        parts.append("</ul>")

    scouting = bundle.get("attached_scouting_findings") or []
    if scouting:
        parts.append("<h2>Attached Scouting Findings</h2><ul>")
        for finding in scouting:
            parts.append(
                f"<li><strong>[{escape(finding['decision_effect'], quote=True)}]</strong> "
                f"{escape(_single_line(finding['target_assumption']), quote=True)} — "
                f"{escape(_single_line(finding['summary']), quote=True)} "
                f"({escape(finding['evidence_basis'], quote=True)}, {escape(finding['visibility'], quote=True)})</li>"
            )
        parts.append("</ul>")

    corrections = bundle.get("result_corrections") or []
    if corrections:
        parts.append("<h2>Result Corrections Audit</h2><ul>")
        for corr in corrections:
            parts.append(
                f"<li>Map {corr['map_no']}: {escape(corr['previous_winner_team_id'], quote=True)} &rarr; "
                f"{escape(corr['new_winner_team_id'], quote=True)} by {escape(_approver(corr['recorded_by']), quote=True)} "
                f"({escape(corr['recorded_at'], quote=True)}): {escape(_single_line(corr['reason']), quote=True)}</li>"
            )
        parts.append("</ul>")

    footer = f"Staff Brief v{bundle['brief_version']} · Approved by {bundle['issued_by']}"
    parts.append(f"<p class=\"footer\">{escape(footer, quote=True)}</p></body></html>")
    return "\n".join(parts)


def _render_staff_chat(bundle: dict[str, Any]) -> str:
    teams_title = " vs ".join(bundle["team_names"])
    lines = [
        f"**[STAFF] {teams_title} · Map {bundle['map_no']}** ({bundle['score']} · Patch {bundle['patch_id']})",
        f"**Plan v{bundle['plan_version']}**",
        *(f"**{label}:** {value}" for label, value in _staff_plan(bundle)),
    ]
    pick_summary = " | ".join(
        f"{team}: {', '.join(picks) if picks else '—'}" for team, picks in bundle["picks_by_team"].items()
    )
    lines.append(f"**Draft:** {pick_summary}")
    for task in _sorted_staff_tasks(bundle):
        tag = "REVOKED" if task["revoked_at"] else task["audience"]
        lines.append(f"• [{tag}] **{task['role']}** [{task['phase']}]: {task['trigger']} ({task['fallback']})")
    for note in bundle.get("map_notes") or []:
        lines.append(f"• [NOTE/{note['source']}] {_single_line(note['text'])}")
    for note in bundle.get("carried_notes") or []:
        lines.append(f"• [CARRIED M{note['map_no']}] {_single_line(note['text'])}")
    for finding in bundle.get("attached_scouting_findings") or []:
        lines.append(f"• [SCOUT/{finding['decision_effect']}] {_single_line(finding['summary'])}")
    for corr in bundle.get("result_corrections") or []:
        lines.append(
            f"• [CORRECTION M{corr['map_no']}] {corr['previous_winner_team_id']}->{corr['new_winner_team_id']}: "
            f"{_single_line(corr['reason'])}"
        )
    lines.append(f"_Staff Brief v{bundle['brief_version']} · Approved by {bundle['issued_by']} · {bundle['context_hash']}_")
    return "\n".join(lines) + "\n"


def export_dual_brief(
    state: dict[str, Any],
    map_no: int,
    *,
    audience: BriefAudience,
    fmt: BriefFormat,
    brief_version: int | None = None,
    principal_role: str | None = "COACH",
    auth_mode: str = "LOCAL_LOOPBACK",
    principal_grants: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Export an ACTIVE brief for staff or player audience in md, html, or chat format.

    Fails closed with 409 BRIEF_STALE_OR_REVOKED whenever the requested or latest brief is
    REVOKED, SUPERSEDED, or does not match the current ACTIVE brief version.
    """
    from . import domain

    if audience == "staff" and principal_role not in ("COACH", "ANALYST"):
        raise domain.DomainError(
            "FORBIDDEN_ROLE",
            "Staff briefs are restricted to Coach and Analyst roles.",
            403,
            "Request the player-safe brief (audience=player) or sign in as Analyst or Coach.",
        )
    if auth_mode == "HOSTED_TEAM" and principal_role == "COACH":
        required_grant = "EXPORT_STAFF" if audience == "staff" else "EXPORT_PLAYERS"
        if required_grant not in principal_grants:
            raise domain.DomainError(
                "FORBIDDEN_ROLE",
                f"{required_grant} grant is required to export {audience} briefs in hosted mode.",
                403,
                f"Ask a team membership administrator to assign the {required_grant} grant.",
            )

    map_briefs = [b for b in state.get("briefs") or [] if b["map_no"] == map_no]
    if not map_briefs:
        if brief_version is not None:
            raise domain.DomainError(
                "BRIEF_STALE_OR_REVOKED",
                f"Brief v{brief_version} is not active for Map {map_no}.",
                409,
                "Ask a Coach to issue an active brief for this map.",
            )
        raise domain.DomainError(
            "NOT_FOUND",
            f"No brief has been issued for Map {map_no}.",
            404,
            "Activate the map plan and issue a brief first.",
        )

    active = next((b for b in reversed(map_briefs) if b["status"] == "ACTIVE"), None)
    if active is None:
        raise domain.DomainError(
            "BRIEF_STALE_OR_REVOKED",
            f"The brief for Map {map_no} has been revoked or superseded and cannot be exported.",
            409,
            "Ask an authorized Coach to issue a new brief revision.",
        )
    if brief_version is not None and brief_version != active["brief_version"]:
        raise domain.DomainError(
            "BRIEF_STALE_OR_REVOKED",
            f"Requested brief v{brief_version} is stale; current active brief is v{active['brief_version']}.",
            409,
            f"Refresh and request brief v{active['brief_version']}.",
        )

    bundle = (state.get("brief_bundles") or {}).get(active["brief_id"])
    if not isinstance(bundle, dict):
        raise domain.DomainError(
            "BRIEF_STALE_OR_REVOKED",
            "Active brief snapshot payload is unavailable; reissue the brief.",
            409,
        )

    bundle = {**bundle, "issued_by": _approver(bundle["issued_by"])}
    if audience == "player":
        player_payload = _build_player_whitelist(bundle)
        if fmt == "md":
            content = _render_player_md(player_payload)
        elif fmt == "html":
            content = _render_player_html(player_payload)
        else:
            content = _render_player_chat(player_payload)
    else:
        if fmt == "md":
            content = _render_staff_md(bundle)
        elif fmt == "html":
            content = _render_staff_html(bundle)
        else:
            content = _render_staff_chat(bundle)

    return DualBriefExportResponse(
        export_id="bexp-" + uuid4().hex[:12],
        brief_id=active["brief_id"],
        brief_version=active["brief_version"],
        map_no=map_no,
        audience=audience,
        format=fmt,
        context_hash=active["context_hash"],
        content=content,
    ).model_dump(mode="json")


# A preview is not a workspace command. Keep a short-lived, bounded, process-local
# copy of the exact verified projection. Losing it must require a fresh review.
class CustomProjections:
    def __init__(self):
        self._entries = {}
        self._lock = Lock()

    @staticmethod
    def _owner(actor):
        return actor.auth_mode, actor.team_id, actor.actor_id, actor.role, actor.session_id

    @staticmethod
    def _revision(state):
        if not state:
            return None
        active = active_brief_for_map(state, state["game_no"])
        plan = state.get("plan") or {}
        return (state["game_no"], state["state_version"], state.get("cursor_game_ms"),
                active and active["brief_id"], active and active["brief_version"],
                plan.get("plan_id"), plan.get("plan_version"), plan.get("lifecycle"))

    def preview(self, actor, state, draft, evidence):
        key = uuid4().hex
        data = draft.model_dump_json().encode()
        entry = dict(owner=self._owner(actor), workspace=state and state["workspace_id"],
                     revision=self._revision(state), evidence=evidence, data=data,
                     digest=sha256(data).hexdigest(), issued=False, expires=monotonic() + 900)
        with self._lock:
            while self._entries:
                first = next(iter(self._entries))
                if len(self._entries) < 256 and self._entries[first]["expires"] > monotonic():
                    break
                del self._entries[first]
            # A fresh preview supersedes this session's older exports for this
            # workspace, including a previously approved recipient selection.
            for prior, value in list(self._entries.items()):
                if value["owner"] == entry["owner"] and value["workspace"] == entry["workspace"]:
                    del self._entries[prior]
            self._entries[key] = entry
        return key

    def resolve(self, actor, request, read_state):
        from .domain import DomainError

        stale = DomainError("BRIEF_STALE_OR_REVOKED", "Refresh the current brief and approve a new preview.", 409)
        key = request.projection_id
        with self._lock:
            entry = self._entries.get(key)
            if not entry or entry["owner"] != self._owner(actor):
                raise stale
            if request.operation in ("discard", "revoke"):
                del self._entries[key]
                return BriefProjectionResponse(draft=None, digest=None)

        # Reload through the authenticated workspace boundary on *every* check,
        # including the one after encoding. Never hold the cache lock across I/O.
        state = read_state(actor, entry["workspace"])
        draft = CustomBriefDraft.model_validate_json(entry["data"])
        player = draft.audience == "PLAYER_SAFE"
        grant = "EXPORT_PLAYERS" if player else "EXPORT_STAFF"
        permitted = actor.role in (("COACH",) if player else ("COACH", "ANALYST"))
        if actor.auth_mode == "HOSTED_TEAM" and grant not in actor.grants:
            permitted = False
        active_plan = state and (state.get("plan") or {}).get("lifecycle") == "ACTIVE"
        invalid = self._revision(state) != entry["revision"]
        if player and state:
            active = active_brief_for_map(state, state["game_no"])
            invalid |= state["stage"] in ("REVIEW", "COMPLETE") or bool(state.get("review_adaptation"))
            if active_plan or any(b["map_no"] == state["game_no"] for b in state.get("briefs", [])):
                invalid |= (not active or not active_plan or active["plan_version"] != state["plan"]["plan_version"]
                            or active["brief_id"] not in (state.get("brief_bundles") or {}))
        with self._lock:
            if self._entries.get(key) is not entry:
                raise stale
            if not permitted or invalid or entry["expires"] <= monotonic():
                del self._entries[key]
                if not permitted:
                    raise DomainError("FORBIDDEN_ROLE", f"Check your role and {grant} permission.", 403)
                raise stale
            if request.operation == "issue":
                entry["issued"] = True
            if not entry["issued"]:
                raise stale
            return BriefProjectionResponse(draft=draft, digest=entry["digest"])
