"""Build one allowlisted set of staff-facing rows for both export formats."""
from datetime import UTC, datetime
from html import escape
import re
from uuid import uuid4

from . import domain
from .draft_range import SERVING_ADMISSION
from .export_models import WorkspaceExportRequest, WorkspaceExportResponse
from .plan_monitor import PlanMonitorService

_REDACTED = "Unknown / Redacted (OBSERVER_ONLY_REDACTED)"
_HIDDEN = ("enemy_player_coordinates", "enemy_team_economy", "enemy_ward_purchases",
           "unseen_npc_timers", "enemy_ultimate_casts")
_TEAM_CONDITIONS = {
    "control_ward_purchase_proxy": "Allied Control Ward purchase proxy",
    "river_pit_proximity": "Allied river and pit proximity",
    "void_grubs_trade": "Allied Void Grubs trade",
    "ward_placement_vision": "Ward placement visibility",
}
Rows = list[tuple[str, str]]
Sections = list[tuple[str, Rows]]


def _authorize(body: WorkspaceExportRequest, context: dict) -> None:
    if body.include_raw_payload:
        raise domain.DomainError("POLICY_DENIED", "Raw payloads and store records cannot be exported.", 403,
                                 "Request a staff brief without raw payloads.")
    # Only this policy is provisioned for connected workspaces. Fail closed on new scopes.
    if (body.perspective_kind != "TEAM" or body.include_observer_only_telemetry
            or context["perspective"]["kind"] != "TEAM"
            or context["visibility_scope"] not in ("synthetic-team-visible", "manual-team-visible")):
        raise domain.DomainError("POLICY_DENIED", "Workspace visibility does not permit this export.", 403,
                                 "Use TEAM without observer-only telemetry.")


def _plan_rows(view: dict) -> Rows:
    plan = view["plan"]
    if not plan:
        return [("Plan", "No current proposal or activation.")]
    rows = [("Intent", plan["series_intent"]), ("Origin", plan["originating_context_ref"]["context_hash"])]
    for key, label in (("map_objectives", "Objective"), ("constraints", "Constraint"),
                       ("assumptions", "Assumption"), ("scenario_options", "Option")):
        # Scouting summaries are embedded in prose without per-field visibility.
        if key == "assumptions" and view["attached_scouting_findings"]:
            rows.append((label, _REDACTED))
        else:
            rows.extend((label, text) for text in plan[key])
    window = view["timing_window"]
    if window and window["status"] == "OPEN":
        rows.append(("Plan window", f'{window["status"]} · {window["status_reason"] or "Unknown"}'))
        start = window["latest_start_game_ms"]
        rows.append(("Latest feasible start", f"{start} ms" if start is not None else "Unknown"))
        rows.append(("Fallback", window["fallback"]))
    return rows


def _review_rows(view: dict) -> Rows:
    rows = []
    for item in view["recommendations"]:
        current = item["lifecycle"] == "ACTIVE"
        label = "Current" if current else "History"
        clock = item["created_cursor_game_ms"]
        text = item["action_text"] if current else "Past record only."
        rows.append((f'{label} · {clock} ms · {item["kind"]}', f'{item["lifecycle"]} · {text}'))
        version = item["record"]["plan_version"]
        rows.append(("Decision basis", f'Plan {version or "unknown"} · {item["context_ref"]["context_hash"]}'))
        rows.append(("Coach response", item["coach_response"] or "Unknown"))
        rows.append(("Execution", item["execution_status"]))
        if item["withdrawal_reason"]:
            rows.append(("Withdrawal", item["withdrawal_reason"]))
    review = view["review"]
    if review:
        rows.append(("Review", review["summary"]))
        rows.append(("Accepted options", str(review["accepted_options"])))
        observed = review["observed_executions"]
        rows.append(("Observed executions", str(observed) if observed is not None else "Unknown"))
        rows.extend(("Lesson", lesson) for lesson in review["lessons"])
    for game in view["series"]["completed_maps"]:
        rows.append((f'Map {game["game_no"]} winner', game["winner_team_id"]))
    return rows or [("Review", "No disclosed decision or confirmed result yet.")]


def _monitor_sections(monitor: dict, corrections: bool) -> Sections:
    # Never serialize frame data, arbitrary redaction tags, evidence text or IDs.
    cutoff = monitor["as_of_seconds"]
    window = monitor["active_window"]
    rows = [("Source", monitor["source_mode"]), ("Availability", monitor["availability_basis"]),
            ("Window", window["status"]), ("Advice", window["recommendation_lifecycle"])]
    for condition in window["prerequisites"]:
        label = _TEAM_CONDITIONS.get(condition["prerequisite_id"])
        if label:
            value = _REDACTED if condition["reason_code"] == "OBSERVER_ONLY_REDACTED" else condition["status"]
            rows.append((label, value))
    rows.append(("Enemy telemetry and unseen objective clocks", _REDACTED))
    later = []
    for mark in monitor["marks"]:
        clock = mark["game_clock_seconds"]
        if clock > cutoff:
            continue
        original = mark["original_evidence"]
        label = _TEAM_CONDITIONS.get(original["changed_prerequisite"])
        if not label:
            rows.append((f"{clock} s", _REDACTED))
            continue
        rows.append((f"{clock} s", f'{label} · {original["prerequisite_status"]}'
                                  f' · window {original["window_status"]}'))
        correction = mark["later_correction"]
        if corrections and correction and correction["arrived_at_seconds"] <= cutoff:
            later.append((f'{correction["arrived_at_seconds"]} s',
                          f'Mark at {clock} s · {correction["corrected_prerequisite_status"]}'))
    sections = [("Monitor · AS_KNOWN_THEN", rows)]
    if corrections:
        sections.append(("Addendum · CORRECTED_RECONSTRUCTION", later or [("Correction", "None disclosed by cutoff.")]))
    return sections


_PRINT = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Kairon Rift Export</title><style>
body{font:16px/1.5 'Plus Jakarta Sans',system-ui,-apple-system,sans-serif;color:#0A2458;background:#FFFFFF;margin:24px;overflow-wrap:anywhere}
h1,h2{font-family:'Plus Jakarta Sans',system-ui,-apple-system,sans-serif;color:#0088CC;font-weight:700;break-after:avoid}
h1{font-size:24px}h2{font-size:18px}p{margin:4px 0;break-inside:avoid}
@media print{@page{size:A4;margin:16mm}body{font-size:10pt;margin:0;color:#0A2458}h1,h2{color:#0A2458}}
</style></head><body><h1>Kairon Rift Export</h1>"""


def _markdown(text: str) -> str:
    # Keep user prose on one line and disable links, images and raw HTML.
    return re.sub(r'([\\`*\[\]~|])', r'\\\1', escape(" ".join(text.split()), quote=True))


def _render(sections: Sections, print_html: bool) -> str:
    if print_html:
        parts = [_PRINT]
        for heading, rows in sections:
            parts.append(f"<h2>{escape(heading, quote=True)}</h2>")
            parts.extend(f"<p><strong>{escape(k, quote=True)}</strong> · {escape(v, quote=True)}</p>" for k, v in rows)
        return "\n".join([*parts, "</body></html>"])
    parts = ["# Kairon Rift Export"]
    for heading, rows in sections:
        parts.append(f"\n## {heading}\n")
        parts.extend(f"- **{_markdown(k)}** · {_markdown(v)}" for k, v in rows)
    return "\n".join(parts) + "\n"


def export_brief(state: dict, body: WorkspaceExportRequest, service: PlanMonitorService) -> WorkspaceExportResponse:
    view = domain.snapshot(state)
    context = view["context"]
    _authorize(body, context)
    context_hash = view["context_ref"]["context_hash"]
    monitor = None
    detached = body.as_of_seconds is not None
    if body.include_monitor or detached:
        monitor = service.evaluate_workspace(state, as_of_seconds=body.as_of_seconds,
                                             include_correction=body.include_correction, perspective_kind="TEAM")
        if monitor["perspective"]["kind"] != "TEAM" or monitor["context_hash"] != context_hash:
            raise domain.DomainError("POLICY_DENIED", "Monitor context mismatch.", 403,
                                     "Refresh the workspace or omit the monitor.")
    if detached:
        # Do not mix current instructions or later responses into a historical slice.
        observed_plan = state.get("reviewed_plan") or view["plan"]
        view = {**view, "timing_window": None, "recommendations": [], "review": None,
                "plan": observed_plan, "active_series_plan": None,
                "series": {**view["series"], "completed_maps": []}}
    export_id = "export-" + uuid4().hex
    plan = view["plan"]
    active = view["active_series_plan"]
    metadata = [
        ("export_id", export_id), ("generated_at_utc", datetime.now(UTC).isoformat()),
        ("workspace_id", view["workspace_id"]), ("scope", body.scope), ("format", body.format),
        ("mode", context["mode"]), ("perspective_kind", body.perspective_kind),
        ("visibility_scope", context["visibility_scope"]), ("context_hash", context_hash),
        ("state_version", str(context["state_version"])), ("workspace_as_of", context["as_of"]),
        ("history_cutoff", context["history_cutoff"]), ("team_id", context["perspective"]["team_id"]),
        ("map_id", context["map_id"]), ("ruleset_id", context["ruleset_id"]),
        ("as_of_cutoff", f'{monitor["as_of_seconds"]} s (inspection)' if detached else context["as_of"]),
        ("replay_cursor_ms", str(context["cursor_game_ms"]) if context["cursor_game_ms"] is not None else "Not started"),
        ("generation", context["generation_id"]),
        ("plan_version", str(plan["plan_version"]) if plan else "None"),
        ("plan_status", plan["lifecycle"] if plan else "None"),
        ("active_series_plan_version", str(active["plan_version"]) if active else "None"),
        ("serving_admission", SERVING_ADMISSION),
        ("redacted_observer_fields", ", ".join(_HIDDEN) + " · " + _REDACTED),
        ("limitations", "Synthetic workspace. Monitor cutoff applies only to replay evidence. "
                        "TEAM_VISION_UNKNOWN · DISABLEMENTS_UNVERIFIED · M08_MODEL_NOT_ADMITTED. "
                        "Coach activation required. No causal benefit established."),
    ]
    series = view["series"]
    sections = [("Provenance", metadata), (f'Map {series["game_no"]}', [
        ("Teams", " vs ".join(team["name"] for team in series["teams"])),
        ("Fixture", series["fixture_id"]), ("Rules", view["ruleset"]["label"]),
        ("Patch", context["patch_id"] or "Unknown"),
    ])]
    fit = view["readiness"]
    lineup = [("Starting five", fit["status"]), ("Lineup revision", fit["lineup_confirmed_at"] or "Unconfirmed"),
              ("Basis", fit["reason"]), ("Fallback", fit["fallback"])]
    if fit["assignments"]:
        lineup.append(("Role assignment", " · ".join(f"{role} {pick}" for role, pick in fit["assignments"].items())))
    for branch in (view["assessment"] or {}).get("branches", []):
        check = branch["readiness"]
        lineup.append((branch["branch_id"], f'{check["status"]} · {check["reason"]}'))
    sections.append(("Lineup and alternatives", lineup))
    window = view["timing_window"]
    if detached:
        decision = [("Inspection only", "No current instruction or decision history in this slice."),
                    ("Observation", monitor["active_window"]["status"]),
                    ("Check", monitor["active_window"]["status_reason"]),
                    ("Fallback", monitor["active_window"]["fallback"])]
    elif window:
        decision = [("Window", window["status"]), ("Basis", window["status_reason"]), ("Fallback", window["fallback"])]
    else:
        decision = [("Manual check", "No automatic action is authorized."),
                    ("Fallback", plan["scenario_options"][-1] if plan and plan["scenario_options"] else fit["fallback"])]
    sections.append(("TEAM decision", decision))
    if body.scope != "DECISION_REVIEW":
        sections.append(("Inspected map plan" if detached else "Current plan", _plan_rows(view)))
        if active and (not plan or active["plan_version"] != plan["plan_version"]):
            sections.append(("Active series intent", [("Intent", active["series_intent"])]))
    if body.scope != "PLAN" and not detached:
        sections.append(("Current decisions and review", _review_rows(view)))
    adaptation = view["review_adaptation"] or view["carried_adaptation"]
    if adaptation and not detached:
        rows = [("Target map", str(adaptation["target_game_no"])), ("Status", adaptation["status"])]
        if adaptation["coach_note"]:
            rows.append(("Coach note", adaptation["coach_note"]))
        sections.append(("Between-map adaptation", rows))
    if monitor and body.include_monitor:
        sections.extend(_monitor_sections(monitor, body.include_correction))
    return WorkspaceExportResponse(export_id=export_id, context_hash=context_hash, format=body.format,
                                   content=_render(sections, body.format == "PRINT_HTML"))
