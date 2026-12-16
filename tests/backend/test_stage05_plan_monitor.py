"""Stage 5 acceptance tests: real-telemetry Plan Monitor, 10 s / 2 s windows, PA37 perspective isolation, PA38 review-to-next-draft loop, and local real GRID archive parity."""
from __future__ import annotations

import json
from pathlib import Path
import secrets
from uuid import uuid4

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from rift_contracts.models import Perspective
from rift_oracle.app import create_app
from rift_oracle.auth import hash_token
from rift_oracle.plan_monitor import (
    PlanMonitorService,
    filter_for_perspective,
    load_local_grid_archive_spec,
)
from rift_oracle.plan_monitor_models import MacroTimingWindow, MonitorPrerequisite

ROOT = Path(__file__).resolve().parents[2]
STARTER_ROOT = ROOT.parent / "stl-hackathon-2026-grid-starter"


def _ephemeral_tokens() -> dict[str, str]:
    return {
        "coach_a": secrets.token_urlsafe(24),
        "analyst_a": secrets.token_urlsafe(24),
        "viewer_a": secrets.token_urlsafe(24),
        "coach_b": secrets.token_urlsafe(24),
        "session_secret": secrets.token_hex(32),
    }


def _shared_config(tokens: dict[str, str]) -> dict[str, object]:
    return {
        "session_secret": tokens["session_secret"],
        "accounts": [
            {
                "actor_id": "coach-a-1",
                "display_name": "Elena (Head Coach)",
                "team_id": "team-aurora",
                "role": "COACH",
                "token": tokens["coach_a"],
            },
            {
                "actor_id": "analyst-a-1",
                "display_name": "Nora (Lead Analyst)",
                "team_id": "team-aurora",
                "role": "ANALYST",
                "token_sha256": hash_token(tokens["analyst_a"]),
            },
            {
                "actor_id": "viewer-a-1",
                "display_name": "Sam (Observer)",
                "team_id": "team-aurora",
                "role": "VIEWER",
                "token": tokens["viewer_a"],
            },
            {
                "actor_id": "coach-b-1",
                "display_name": "Viktor (Rival Coach)",
                "team_id": "team-ember",
                "role": "COACH",
                "token": tokens["coach_b"],
            },
        ],
    }


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _cmd(snapshot: dict, **extra: object) -> dict[str, object]:
    return {
        "schema_version": "1.0",
        "workspace_id": snapshot["workspace_id"],
        "context_ref": snapshot["context_ref"],
        "expected_state_version": snapshot["context"]["state_version"],
        "idempotency_key": uuid4().hex,
        **extra,
    }


def _advance_to_replay(client: TestClient, headers: dict[str, str] | None = None) -> dict:
    hdrs = headers or {}
    snap = client.post(
        "/v1/workspaces",
        json={"schema_version": "1.0", "idempotency_key": uuid4().hex},
        headers=hdrs,
    )
    assert snap.status_code == 201, snap.text
    state = snap.json()

    while state["draft"]["next_action"] is not None:
        nxt = state["draft"]["next_action"]
        champ = next(item for item in state["draft"]["pool"] if item["available"])
        resp = client.post(
            f"/v1/drafts/{state['draft']['draft_id']}/actions",
            json=_cmd(
                state,
                expected_draft_version=state["draft"]["draft_version"],
                action={**nxt, "champion_id": champ["champion_id"]},
            ),
            headers=hdrs,
        )
        assert resp.status_code == 200, resp.text
        state = resp.json()

    locked = client.post(
        f"/v1/drafts/{state['draft']['draft_id']}/lock",
        json=_cmd(state, expected_draft_version=state["draft"]["draft_version"]),
        headers=hdrs,
    )
    assert locked.status_code == 200, locked.text
    state = locked.json()

    activated = client.post(
        f"/v1/plans/{state['plan']['plan_id']}/activate",
        json=_cmd(
            state,
            expected_plan_version=state["plan"]["plan_version"],
            selected_revision=state["plan"]["plan_version"],
            originating_context_hash=state["plan"]["originating_context_ref"]["context_hash"],
        ),
        headers=hdrs,
    )
    assert activated.status_code == 200, activated.text
    return activated.json()


def _seek_replay(
    client: TestClient,
    state: dict,
    cursor_game_ms: int,
    headers: dict[str, str] | None = None,
) -> dict:
    resp = client.post(
        f"/v1/replay/sessions/{state['replay']['session_id']}/commands",
        json=_cmd(state, command="seek", cursor_game_ms=cursor_game_ms),
        headers=headers or {},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def _advance_to_review(client: TestClient, state: dict, headers: dict[str, str] | None = None) -> dict:
    hdrs = headers or {}
    seek = client.post(
        f"/v1/replay/sessions/{state['replay']['session_id']}/commands",
        json=_cmd(state, command="seek", cursor_game_ms=state["replay"]["max_game_ms"]),
        headers=hdrs,
    )
    assert seek.status_code == 200, seek.text
    state = seek.json()
    reviewed = client.post(
        f"/v1/maps/{state['context']['map_id']}/review",
        json=_cmd(state),
        headers=hdrs,
    )
    assert reviewed.status_code == 200, reviewed.text
    return reviewed.json()


@pytest.fixture
def pg_dsn(postgres) -> str:
    return postgres.get_uri()


def test_unknown_prerequisite_never_satisfied_contract() -> None:
    """PA37 / ADR-012: UNKNOWN prerequisites can never be satisfied and always require a reason_code."""
    with pytest.raises(ValidationError):
        MonitorPrerequisite(
            prerequisite_id="ward_placement_vision",
            label="Ward placement",
            status="UNKNOWN",
            satisfied=True,
            required_for_window=False,
            evidence_basis="OBSERVER_SPATIAL_PROXY",
            visibility_basis="TEAM_VISION_UNKNOWN",
            reason_code="TEAM_VISION_UNKNOWN",
            detail="Invalid: UNKNOWN cannot be satisfied.",
        )

    with pytest.raises(ValidationError):
        MonitorPrerequisite(
            prerequisite_id="ward_placement_vision",
            label="Ward placement",
            status="UNKNOWN",
            satisfied=False,
            required_for_window=False,
            evidence_basis="OBSERVER_SPATIAL_PROXY",
            visibility_basis="TEAM_VISION_UNKNOWN",
            reason_code=None,
            detail="Invalid: UNKNOWN requires reason_code.",
        )

    unmet_req = MonitorPrerequisite(
        prerequisite_id="river_pit_proximity",
        label="River proximity",
        status="UNKNOWN",
        satisfied=False,
        required_for_window=True,
        evidence_basis="OBSERVER_SPATIAL_PROXY",
        visibility_basis="TEAM_VISION_UNKNOWN",
        reason_code="NO_SPATIAL_OBSERVATION_IN_BIN",
        detail="Telemetry gap.",
    )
    with pytest.raises(ValidationError):
        MacroTimingWindow(
            window_id="ws-map-1-window",
            objective_name="Ocean Drake",
            status="OPEN",
            recommendation_lifecycle="ACTIVE",
            earliest_game_ms=540_000,
            latest_feasible_start_ms=590_000,
            ready_deadline_ms=650_000,
            preparation_lead_time_ms=60_000,
            consequence="Invalid OPEN window with UNKNOWN required prerequisite.",
            fallback="Defer.",
            status_reason="Invalid.",
            evidence_basis="OBSERVER_SPATIAL_PROXY",
            visibility_basis="TEAM_VISION_UNKNOWN",
            prerequisites=[unmet_req],
        )


def test_synthetic_plan_monitor_four_cases_and_review_carryover(pg_dsn: str) -> None:
    """Exercises all 4 Stage 5 cases end-to-end on real MacroExtractor over synthetic GRID stream."""
    app = create_app(pg_dsn)
    with TestClient(app) as client:
        state = _advance_to_replay(client)
        ws_id = state["workspace_id"]

        # Pre-window (08:00 / 480 s): NOT_STARTED + honest scrim/M08 abstention.
        pre = client.get(f"/v1/workspaces/{ws_id}/monitor?perspective_kind=OBSERVER&as_of_seconds=480")
        assert pre.status_code == 200, pre.text
        assert pre.headers.get("cache-control") == "no-store"
        pre_body = pre.json()
        assert pre_body["source_mode"] == "SYNTHETIC_FIXTURE"
        assert pre_body["scrim_admission_status"] == "SCRIM_FEED_NOT_PROVISIONED"
        assert pre_body["m08_dynamic_win"] == {
            "status": "ABSTAIN",
            "estimate": None,
            "serving_admission": "MODEL_NOT_ADMITTED",
            "reason_code": "M08_MODEL_NOT_ADMITTED",
            "message": pre_body["m08_dynamic_win"]["message"],
        }
        assert pre_body["active_window"]["status"] == "NOT_STARTED"
        grubs = next(p for p in pre_body["active_window"]["prerequisites"] if p["prerequisite_id"] == "void_grubs_trade")
        assert grubs["evidence_basis"] == "OBSERVED_OBJECTIVE"
        assert grubs["status"] == "SATISFIED"
        vision = next(p for p in pre_body["active_window"]["prerequisites"] if p["prerequisite_id"] == "ward_placement_vision")
        assert vision["status"] == "UNKNOWN"
        assert vision["satisfied"] is False
        assert vision["reason_code"] == "TEAM_VISION_UNKNOWN"

        # Case 1 (09:00 / 540 s): OPEN supported window under OBSERVER_SPATIAL_PROXY + TEAM_VISION_UNKNOWN.
        open_resp = client.get(f"/v1/workspaces/{ws_id}/monitor?perspective_kind=OBSERVER&as_of_seconds=540&include_correction=false")
        assert open_resp.status_code == 200, open_resp.text
        open_body = open_resp.json()
        win = open_body["active_window"]
        assert win["status"] == "OPEN"
        # Inspecting 09:00 while the current cursor is at 00:00 is not a permission.
        assert win["recommendation_lifecycle"] == "SUPERSEDED"
        assert "Inspection only" in win["consequence"]
        state = _seek_replay(client, state, 540_000)
        current_win = client.get(f"/v1/workspaces/{ws_id}/monitor?perspective_kind=OBSERVER").json()["active_window"]
        assert current_win["recommendation_lifecycle"] == "SUPERSEDED"
        assert current_win["status"] == "OPEN"
        assert state["timing_window"]["status"] == "UNKNOWN"
        team = client.get(f"/v1/workspaces/{ws_id}/monitor").json()
        assert team["perspective"]["kind"] == "TEAM"
        assert team["active_window"]["recommendation_lifecycle"] == "REVOKED"
        assert win["earliest_game_ms"] == 540_000
        assert win["latest_feasible_start_ms"] == 590_000
        assert win["ready_deadline_ms"] == 650_000
        assert win["evidence_basis"] == "OBSERVER_SPATIAL_PROXY"
        assert win["visibility_basis"] == "TEAM_VISION_UNKNOWN"
        prereqs = {p["prerequisite_id"]: p for p in win["prerequisites"]}
        assert prereqs["river_pit_proximity"]["status"] == "SATISFIED"
        assert prereqs["river_pit_proximity"]["evidence_basis"] == "OBSERVER_SPATIAL_PROXY"
        assert prereqs["river_pit_proximity"]["visibility_basis"] == "TEAM_VISION_UNKNOWN"
        assert prereqs["control_ward_purchase_proxy"]["status"] == "SATISFIED"
        assert prereqs["control_ward_purchase_proxy"]["evidence_basis"] == "OBSERVER_SPATIAL_PROXY"
        assert prereqs["ultimate_cast_proxy"]["status"] == "SATISFIED"
        assert prereqs["ultimate_cast_proxy"]["evidence_basis"] == "OBSERVER_SPATIAL_PROXY"
        assert prereqs["ward_placement_vision"]["status"] == "UNKNOWN"
        assert prereqs["ward_placement_vision"]["satisfied"] is False
        assert prereqs["ward_placement_vision"]["reason_code"] == "TEAM_VISION_UNKNOWN"

        # AS_KNOWN_THEN at 540 s must NOT expose the 610 s reversal yet.
        mark_540_before = next(m for m in open_body["marks"] if m["mark_id"] == "mark-open-540")
        assert mark_540_before["later_correction"] is None
        original_540 = mark_540_before["original_evidence"]
        assert original_540["window_status"] == "OPEN"
        assert original_540["prerequisite_status"] == "SATISFIED"

        # Case 2a (09:40 / 580 s): Loss-of-evidence withdrawal -> UNKNOWN & REVOKED.
        loss_resp = client.get(f"/v1/workspaces/{ws_id}/monitor?perspective_kind=OBSERVER&as_of_seconds=580")
        assert loss_resp.status_code == 200, loss_resp.text
        loss_body = loss_resp.json()
        assert loss_body["active_window"]["status"] == "UNKNOWN"
        assert loss_body["active_window"]["recommendation_lifecycle"] == "REVOKED"
        loss_river = next(
            p for p in loss_body["active_window"]["prerequisites"] if p["prerequisite_id"] == "river_pit_proximity"
        )
        assert loss_river["status"] == "UNKNOWN"
        assert loss_river["satisfied"] is False
        assert loss_river["reason_code"] == "NO_SPATIAL_OBSERVATION_IN_BIN"

        # Case 3 (AS_KNOWN_THEN gate + 10:10 / 610 s late !-reversal):
        # At 540 s even with include_correction=true, the 610 s reversal must NOT leak into the past.
        no_leak_540 = client.get(f"/v1/workspaces/{ws_id}/monitor?perspective_kind=OBSERVER&as_of_seconds=540&include_correction=true")
        assert no_leak_540.status_code == 200, no_leak_540.text
        mark_540_no_leak = next(m for m in no_leak_540.json()["marks"] if m["mark_id"] == "mark-open-540")
        assert mark_540_no_leak["later_correction"] is None

        # At 610 s with include_correction=true, late !-reversal is attached separately; original preserved verbatim.
        corr_resp = client.get(f"/v1/workspaces/{ws_id}/monitor?perspective_kind=OBSERVER&as_of_seconds=610&include_correction=true")
        assert corr_resp.status_code == 200, corr_resp.text
        mark_540_after = next(m for m in corr_resp.json()["marks"] if m["mark_id"] == "mark-open-540")
        assert mark_540_after["original_evidence"] == original_540
        assert mark_540_after["later_correction"] is not None
        assert mark_540_after["later_correction"]["reverted_event_id"] == "syn-cw-520"
        assert mark_540_after["later_correction"]["reason_code"] == "REVERSED_PURCHASE"
        assert mark_540_after["later_correction"]["corrected_prerequisite_status"] == "UNMET"

        # Case 2b (11:00 / 660 s): Invalidated window after reversal & enemy Drake capture.
        inv_resp = client.get(f"/v1/workspaces/{ws_id}/monitor?perspective_kind=OBSERVER&as_of_seconds=660")
        assert inv_resp.status_code == 200, inv_resp.text
        inv_body = inv_resp.json()
        assert inv_body["active_window"]["status"] == "INVALIDATED"
        assert inv_body["active_window"]["recommendation_lifecycle"] == "REVOKED"

        # Case 4: Map completion -> Review adaptation -> explicit Coach activation -> Map 2 carryover.
        review_state = _advance_to_review(client, state)
        assert review_state["stage"] == "REVIEW"
        mon_review = client.get(f"/v1/workspaces/{ws_id}/monitor")
        assert mon_review.status_code == 200, mon_review.text
        review_marks = mon_review.json()["marks"]
        complete_mark = next(m for m in review_marks if m["mark_id"] == "mark-map-complete-1200")
        assert len(complete_mark["adaptation_alternatives"]) >= 2
        alt_id = complete_mark["adaptation_alternatives"][0]["alternative_id"]

        adapt = client.post(
            f"/v1/workspaces/{ws_id}/review/adapt",
            json=_cmd(
                review_state,
                mark_id="mark-map-complete-1200",
                alternative_id=alt_id,
                coach_note="Shift Map 2 setup earlier.",
            ),
        )
        assert adapt.status_code == 200, adapt.text
        adapted_state = adapt.json()
        assert adapted_state["stage"] == "REVIEW"
        # NEVER auto-activated: plan and review_adaptation remain PROPOSED until Coach activates.
        assert adapted_state["plan"]["lifecycle"] == "PROPOSED"
        ra = adapted_state["review_adaptation"]
        assert ra is not None
        assert ra["status"] == "PROPOSED"
        assert ra["mark_id"] == "mark-map-complete-1200"
        assert ra["alternative_id"] == alt_id
        assert {item["field"] for item in ra["plan_diff"]} == {
            "objective_focus",
            "prerequisite_threshold",
            "fallback",
        }
        assert ra["activated_by_actor_id"] is None

        # Explicit Coach activation in REVIEW stage.
        act = client.post(
            f"/v1/plans/{adapted_state['plan']['plan_id']}/activate",
            json=_cmd(
                adapted_state,
                expected_plan_version=adapted_state["plan"]["plan_version"],
                selected_revision=adapted_state["plan"]["plan_version"],
                originating_context_hash=adapted_state["plan"]["originating_context_ref"]["context_hash"],
            ),
        )
        assert act.status_code == 200, act.text
        act_state = act.json()
        assert act_state["stage"] == "REVIEW"
        assert act_state["plan"]["lifecycle"] == "ACTIVE"
        assert act_state["review_adaptation"]["status"] == "ACTIVATED"
        assert act_state["review_adaptation"]["activated_by_actor_id"] == "local-coach"

        # Prepare Map 2 -> activated adaptation carries cleanly into Map 2 Draft and Map 2 plan proposal.
        nxt = client.post(f"/v1/workspaces/{ws_id}/next-map", json=_cmd(act_state))
        assert nxt.status_code == 200, nxt.text
        map2_state = nxt.json()
        assert map2_state["stage"] == "DRAFT"
        assert map2_state["series"]["game_no"] == 2
        assert map2_state["review_adaptation"] is None
        assert map2_state["carried_adaptation"] is not None
        assert map2_state["carried_adaptation"]["status"] == "ACTIVATED"
        assert map2_state["carried_adaptation"]["alternative_id"] == alt_id
        expected_obj = next(d["after"] for d in ra["plan_diff"] if d["field"] == "objective_focus")
        assert expected_obj in map2_state["plan"]["map_objectives"]


def test_unactivated_review_adaptation_never_carries_to_next_map(pg_dsn: str) -> None:
    """An unactivated review adaptation proposal must NOT carry into Map 2 as active intent."""
    app = create_app(pg_dsn)
    with TestClient(app) as client:
        state = _advance_to_replay(client)
        review_state = _advance_to_review(client, state)
        ws_id = review_state["workspace_id"]
        original_active_plan_v = review_state["plan"]["plan_version"]

        adapt = client.post(
            f"/v1/workspaces/{ws_id}/review/adapt",
            json=_cmd(
                review_state,
                mark_id="mark-open-540",
                alternative_id="alt-grubs-crossmap-trade",
            ),
        )
        assert adapt.status_code == 200, adapt.text
        adapted = adapt.json()
        assert adapted["review_adaptation"]["status"] == "PROPOSED"

        nxt = client.post(f"/v1/workspaces/{ws_id}/next-map", json=_cmd(adapted))
        assert nxt.status_code == 200, nxt.text
        map2 = nxt.json()
        assert map2["carried_adaptation"] is None
        assert map2["active_series_plan"]["plan_version"] == original_active_plan_v


def test_10s_overview_vs_bounded_on_demand_2s_detail_and_span_limit(pg_dsn: str) -> None:
    """Verifies 10 s downsampled overview vs bounded on-demand 2 s detail and 422 rejection > 120 s."""
    app = create_app(pg_dsn)
    with TestClient(app) as client:
        state = _advance_to_replay(client)
        state = _seek_replay(client, state, 600_000)
        ws_id = state["workspace_id"]

        overview = client.get(f"/v1/workspaces/{ws_id}/monitor?as_of_seconds=590")
        assert overview.status_code == 200, overview.text
        ov_body = overview.json()
        assert ov_body["overview_step_seconds"] == 10
        assert ov_body["detail_step_seconds"] == 2
        bins_in_window = [b for b in ov_body["overview_timeline"] if 530 <= b["seconds"] <= 590]
        assert len(bins_in_window) <= 7  # 10 s stride across 60 s

        detail = client.get(f"/v1/workspaces/{ws_id}/monitor/window-detail?start_seconds=530&end_seconds=590")
        assert detail.status_code == 200, detail.text
        assert detail.headers.get("cache-control") == "no-store"
        dt_body = detail.json()
        assert dt_body["step_seconds"] == 2
        assert dt_body["max_span_seconds"] == 120
        assert dt_body["frame_count"] == len(dt_body["frames"])
        assert dt_body["frame_count"] > len(bins_in_window)
        # Verify 2 s frames expose real {x, y} coordinates and oceanDrake NPC state.
        frame_540 = next(f for f in dt_body["frames"] if f["seconds"] == 540)
        assert any(p["team_side"] == "ALLY" and p["x"] is not None and p["sector"] == "BOT_RIVER" for p in frame_540["players"])
        assert any("Drake" in n["npc_id"] for n in frame_540["npcs"])

        # Reject requested 2 s span > 120 s with 422.
        too_wide = client.get(f"/v1/workspaces/{ws_id}/monitor/window-detail?start_seconds=400&end_seconds=600")
        assert too_wide.status_code == 422
        assert too_wide.json()["error"]["code"] == "WINDOW_SPAN_TOO_LARGE"


def test_pa37_perspective_isolation_redacts_observer_only_fields(pg_dsn: str) -> None:
    """PA37: TEAM perspective must strip observer-only enemy coordinates, wards, ultimates, and unseen NPC timers."""
    # Direct helper verification.
    raw_snapshot = {
        "frames": [
            {
                "seconds": 540,
                "players": [
                    {
                        "player_id": "ally-1",
                        "team_id": "team-aurora",
                        "position": {"x": 9200, "y": 4600},
                        "sector": "BOT_RIVER",
                        "pit_proximity": "DRAGON_PIT_PROXIMITY",
                        "visionScore": 14,
                    },
                    {
                        "player_id": "enemy-1",
                        "team_id": "team-ember",
                        "position": {"x": 9600, "y": 4800},
                        "sector": "BOT_RIVER",
                        "pit_proximity": "DRAGON_PIT_PROXIMITY",
                        "visionScore": 18,
                    },
                ],
                "npcs": [
                    {
                        "npc_id": "oceanDrake",
                        "alive": False,
                        "respawnClock": {"ticking": True, "currentSeconds": 60},
                        "position": {"x": 9866, "y": 4414},
                    }
                ],
            }
        ],
        "ward_purchases": [
            {"seconds": 520, "team_id": "team-aurora", "player_id": "ally-1", "category": "CONTROL_WARD"},
            {"seconds": 525, "team_id": "team-ember", "player_id": "enemy-1", "category": "CONTROL_WARD"},
        ],
        "ultimate_casts": [
            {"seconds": 510, "team_id": "team-ember", "player_id": "enemy-1", "ability_id": "e-r"},
            {"seconds": 515, "team_id": "team-aurora", "player_id": "ally-1", "ability_id": "a-r"},
        ],
    }
    team_perspective = Perspective(kind="TEAM", team_id="team-aurora")
    filtered, redacted = filter_for_perspective(raw_snapshot, team_perspective)
    assert "enemy_player_coordinates:OBSERVER_ONLY_REDACTED" in redacted
    assert "enemy_ward_purchases:OBSERVER_ONLY_REDACTED" in redacted
    assert "enemy_ultimate_casts:OBSERVER_ONLY_REDACTED" in redacted
    assert "unseen_npc_timers:OBSERVER_ONLY_REDACTED" in redacted
    enemy_row = next(p for p in filtered["frames"][0]["players"] if p["team_id"] == "team-ember")
    assert enemy_row["position"] is None
    assert enemy_row["sector"] is None
    assert enemy_row["pit_proximity"] is None
    assert enemy_row["visionScore"] is None
    assert enemy_row["redaction_status"] == "OBSERVER_ONLY_REDACTED"
    assert all(w["team_id"] == "team-aurora" for w in filtered["ward_purchases"])
    assert all(u["team_id"] == "team-aurora" for u in filtered["ultimate_casts"])
    assert filtered["frames"][0]["npcs"][0]["respawnClock"] is None
    assert filtered["frames"][0]["npcs"][0]["redaction_status"] == "OBSERVER_ONLY_REDACTED"

    # End-to-end HTTP TEAM perspective check.
    app = create_app(pg_dsn)
    with TestClient(app) as client:
        state = _advance_to_replay(client)
        state = _seek_replay(client, state, 600_000)
        ws_id = state["workspace_id"]

        mon = client.get(f"/v1/workspaces/{ws_id}/monitor?as_of_seconds=540&perspective_kind=TEAM")
        assert mon.status_code == 200, mon.text
        mon_body = mon.json()
        assert mon_body["perspective"]["kind"] == "TEAM"
        assert mon_body["active_window"]["status"] == "UNKNOWN"
        assert mon_body["active_window"]["visibility_basis"] == "OBSERVER_ONLY_REDACTED"
        assert all(b["enemy_river_count"] is None for b in mon_body["overview_timeline"])
        assert len(mon_body["redacted_observer_fields"]) > 0

        det = client.get(
            f"/v1/workspaces/{ws_id}/monitor/window-detail?start_seconds=536&end_seconds=544&perspective_kind=TEAM"
        )
        assert det.status_code == 200, det.text
        det_body = det.json()
        for frame in det_body["frames"]:
            for p in frame["players"]:
                if p["team_side"] == "ENEMY":
                    assert p["x"] is None and p["y"] is None
                    assert p["sector"] is None and p["pit_proximity"] is None
                    assert p["redaction_status"] == "OBSERVER_ONLY_REDACTED"
            for npc in frame["npcs"]:
                assert npc["respawn_seconds"] is None
                assert npc["redaction_status"] == "OBSERVER_ONLY_REDACTED"


def test_shared_staff_auth_team_isolation_role_gates_and_pa38_propagation(pg_dsn: str) -> None:
    """Verifies Stage 4 SHARED_STAFF auth, 401/403 isolation, Coach-only activation, and PA38 staff sync."""
    tokens = _ephemeral_tokens()
    app = create_app(pg_dsn, staff_auth=_shared_config(tokens))
    coach_a = _bearer(tokens["coach_a"])
    analyst_a = _bearer(tokens["analyst_a"])
    viewer_a = _bearer(tokens["viewer_a"])
    coach_b = _bearer(tokens["coach_b"])

    with TestClient(app) as client:
        state = _advance_to_replay(client, headers=coach_a)
        review_state = _advance_to_review(client, state, headers=coach_a)
        ws_id = review_state["workspace_id"]

        # Unauthenticated -> 401 on all 3 new Stage 5 endpoints.
        for method, path, payload in (
            ("GET", f"/v1/workspaces/{ws_id}/monitor", None),
            ("GET", f"/v1/workspaces/{ws_id}/monitor/window-detail?start_seconds=530&end_seconds=560", None),
            ("POST", f"/v1/workspaces/{ws_id}/review/adapt", _cmd(review_state, mark_id="mark-open-540", alternative_id="alt-early-ward-buffer")),
        ):
            r = client.request(method, path, json=payload)
            assert r.status_code == 401
            assert r.json()["error"]["code"] == "UNAUTHENTICATED"
            assert r.headers.get("cache-control") == "no-store"

        # Rival team Coach B -> 403 FORBIDDEN_TEAM on all 3 new Stage 5 endpoints.
        assert client.get(f"/v1/workspaces/{ws_id}/monitor", headers=coach_b).status_code == 403
        assert client.get(
            f"/v1/workspaces/{ws_id}/monitor/window-detail?start_seconds=530&end_seconds=560",
            headers=coach_b,
        ).status_code == 403
        rival_adapt = client.post(
            f"/v1/workspaces/{ws_id}/review/adapt",
            json=_cmd(review_state, mark_id="mark-open-540", alternative_id="alt-early-ward-buffer"),
            headers=coach_b,
        )
        assert rival_adapt.status_code == 403
        assert rival_adapt.json()["error"]["code"] == "FORBIDDEN_TEAM"

        # Viewer A can read monitor & window detail, but gets 403 FORBIDDEN_ROLE on review/adapt.
        assert client.get(f"/v1/workspaces/{ws_id}/monitor", headers=viewer_a).status_code == 200
        assert client.get(
            f"/v1/workspaces/{ws_id}/monitor/window-detail?start_seconds=530&end_seconds=560",
            headers=viewer_a,
        ).status_code == 200
        viewer_adapt = client.post(
            f"/v1/workspaces/{ws_id}/review/adapt",
            json=_cmd(review_state, mark_id="mark-open-540", alternative_id="alt-early-ward-buffer"),
            headers=viewer_a,
        )
        assert viewer_adapt.status_code == 403
        assert viewer_adapt.json()["error"]["code"] == "FORBIDDEN_ROLE"

        # Analyst A can propose review adaptation (200), but CANNOT activate the plan (403 FORBIDDEN_ROLE).
        analyst_adapt = client.post(
            f"/v1/workspaces/{ws_id}/review/adapt",
            json=_cmd(review_state, mark_id="mark-open-540", alternative_id="alt-early-ward-buffer"),
            headers=analyst_a,
        )
        assert analyst_adapt.status_code == 200, analyst_adapt.text
        proposed = analyst_adapt.json()
        assert proposed["review_adaptation"]["status"] == "PROPOSED"
        assert proposed["review_adaptation"]["proposed_by_actor_id"] == "analyst-a-1"

        analyst_activate = client.post(
            f"/v1/plans/{proposed['plan']['plan_id']}/activate",
            json=_cmd(
                proposed,
                expected_plan_version=proposed["plan"]["plan_version"],
                selected_revision=proposed["plan"]["plan_version"],
                originating_context_hash=proposed["plan"]["originating_context_ref"]["context_hash"],
            ),
            headers=analyst_a,
        )
        assert analyst_activate.status_code == 403
        assert analyst_activate.json()["error"]["code"] == "FORBIDDEN_ROLE"

        # Coach A explicitly activates -> Analyst A sees ACTIVATED revision & Map 2 carryover (PA38).
        coach_activate = client.post(
            f"/v1/plans/{proposed['plan']['plan_id']}/activate",
            json=_cmd(
                proposed,
                expected_plan_version=proposed["plan"]["plan_version"],
                selected_revision=proposed["plan"]["plan_version"],
                originating_context_hash=proposed["plan"]["originating_context_ref"]["context_hash"],
            ),
            headers=coach_a,
        )
        assert coach_activate.status_code == 200, coach_activate.text
        activated = coach_activate.json()
        assert activated["review_adaptation"]["status"] == "ACTIVATED"
        assert activated["review_adaptation"]["activated_by_actor_id"] == "coach-a-1"

        analyst_sync = client.get(f"/v1/workspaces/{ws_id}/snapshot", headers=analyst_a)
        assert analyst_sync.status_code == 200
        assert analyst_sync.json()["review_adaptation"]["status"] == "ACTIVATED"
        assert analyst_sync.json()["review_adaptation"]["activated_by_actor_id"] == "coach-a-1"

        nxt = client.post(f"/v1/workspaces/{ws_id}/next-map", json=_cmd(activated), headers=coach_a)
        assert nxt.status_code == 200, nxt.text
        analyst_map2 = client.get(f"/v1/workspaces/{ws_id}/snapshot", headers=analyst_a).json()
        assert analyst_map2["series"]["game_no"] == 2
        assert analyst_map2["carried_adaptation"]["status"] == "ACTIVATED"
        assert analyst_map2["carried_adaptation"]["alternative_id"] == "alt-early-ward-buffer"


@pytest.mark.skipif(not STARTER_ROOT.is_dir(), reason="Optional external pinned GRID starter corpus not present.")
def test_local_real_grid_archive_parity_and_privacy(pg_dsn: str) -> None:
    """Runs real MacroExtractor over pinned local GRID .jsonl.zst archive and confirms zero private ID leakage."""
    spec = load_local_grid_archive_spec(STARTER_ROOT)
    private_ids = {
        spec.game_id,
        spec.team_ids[0],
        spec.team_ids[1],
        spec.logical_path.split("_")[1],  # series_id
    }
    service = PlanMonitorService(archive_spec=spec)
    app = create_app(pg_dsn, plan_monitor_service=service)
    with TestClient(app) as client:
        state = _advance_to_replay(client)
        state = _seek_replay(client, state, 600_000)
        ws_id = state["workspace_id"]

        mon = client.get(f"/v1/workspaces/{ws_id}/monitor?as_of_seconds=600")
        assert mon.status_code == 200, mon.text
        mon_body = mon.json()
        assert mon_body["source_mode"] == "LOCAL_GRID_ARCHIVE"
        assert mon_body["synthetic"] is False
        assert mon_body["scrim_admission_status"] == "SCRIM_FEED_NOT_PROVISIONED"
        assert mon_body["m08_dynamic_win"]["status"] == "ABSTAIN"
        assert mon_body["m08_dynamic_win"]["serving_admission"] == "MODEL_NOT_ADMITTED"
        assert mon_body["active_window"]["evidence_basis"] == "OBSERVER_SPATIAL_PROXY"
        assert mon_body["active_window"]["visibility_basis"] == "OBSERVER_ONLY_REDACTED"
        assert len(mon_body["overview_timeline"]) > 10
        vision = next(
            p for p in mon_body["active_window"]["prerequisites"] if p["prerequisite_id"] == "ward_placement_vision"
        )
        assert vision["status"] == "UNKNOWN"
        assert vision["satisfied"] is False
        assert vision["reason_code"] == "TEAM_VISION_UNKNOWN"

        obs_mon = client.get(f"/v1/workspaces/{ws_id}/monitor?as_of_seconds=600&perspective_kind=OBSERVER")
        assert obs_mon.status_code == 200, obs_mon.text
        assert obs_mon.json()["active_window"]["visibility_basis"] == "TEAM_VISION_UNKNOWN"

        det = client.get(f"/v1/workspaces/{ws_id}/monitor/window-detail?start_seconds=540&end_seconds=600")
        assert det.status_code == 200, det.text
        det_body = det.json()
        assert det_body["source_mode"] == "LOCAL_GRID_ARCHIVE"
        assert det_body["step_seconds"] == 2
        assert det_body["frame_count"] > 0

        # Privacy check: zero raw GRID series/game/team/player IDs in response strings/labels.
        serialized = json.dumps(mon_body) + json.dumps(det_body)
        series_id = spec.logical_path.split("_")[1]
        assert spec.game_id not in serialized
        assert series_id not in serialized

        def _string_leaves(obj: object) -> list[str]:
            if isinstance(obj, str):
                return [obj]
            if isinstance(obj, dict):
                out: list[str] = []
                for k, v in obj.items():
                    out.append(str(k))
                    out.extend(_string_leaves(v))
                return out
            if isinstance(obj, list):
                out = []
                for item in obj:
                    out.extend(_string_leaves(item))
                return out
            return []

        leaves = _string_leaves(mon_body) + _string_leaves(det_body)
        for team_id in spec.team_ids:
            assert all(leaf != team_id for leaf in leaves)
        for frame in det_body["frames"]:
            for player in frame["players"]:
                assert player["player_label"].startswith(("ally-p", "enemy-p"))


def test_wf099_f1_review_adapt_preserves_revision_comparison_coach_intent(pg_dsn: str) -> None:
    """F1: POST /v1/workspaces/{id}/review/adapt must not HTTP 500 when revision_comparison already exists."""
    app = create_app(pg_dsn)
    with TestClient(app) as client:
        snap = client.post(
            "/v1/workspaces",
            json={"schema_version": "1.0", "idempotency_key": uuid4().hex},
        ).json()
        ws_id = snap["workspace_id"]
        avail = [item["champion_id"] for item in snap["draft"]["pool"] if item["available"]]

        # Create revision_comparison via ASSESS, then switch back to MANUAL_DRAFT to complete Map 1.
        assess = client.post(
            f"/v1/workspaces/{ws_id}/assessment",
            json=_cmd(
                snap,
                operation="ASSESS",
                intent={
                    "objective": "Establish early Dragon setup",
                    "win_condition": "Secure mid priority before river entry",
                    "priority": "Protect first rotation mid-jungle",
                    "fallback": "Trade opposite quadrant if mid loses push",
                    "required_pick": avail[0],
                    "flexible_pick": avail[1],
                    "pick_order": "FIRST",
                    "window": "RIVER_09",
                },
            ),
        )
        assert assess.status_code == 200, assess.text
        snap = assess.json()
        assert snap["assessment"] is not None

        branch_id = snap["assessment"]["branches"][0]["branch_id"]
        select_resp = client.post(
            f"/v1/workspaces/{ws_id}/assessment",
            json=_cmd(snap, operation="SELECT", branch_id=branch_id),
        )
        assert select_resp.status_code == 200, select_resp.text
        snap = select_resp.json()
        while snap["draft"]["next_action"] is not None:
            nxt = snap["draft"]["next_action"]
            champ = next(item for item in snap["draft"]["pool"] if item["available"])
            act = client.post(
                f"/v1/drafts/{snap['draft']['draft_id']}/actions",
                json=_cmd(
                    snap,
                    expected_draft_version=snap["draft"]["draft_version"],
                    action={**nxt, "champion_id": champ["champion_id"]},
                ),
            )
            assert act.status_code == 200, act.text
            snap = act.json()
        if snap["stage"] == "DRAFT":
            lock_resp = client.post(
                f"/v1/drafts/{snap['draft']['draft_id']}/lock",
                json=_cmd(snap, expected_draft_version=snap["draft"]["draft_version"]),
            )
            assert lock_resp.status_code == 200, lock_resp.text
            snap = lock_resp.json()
        act_plan = client.post(
            f"/v1/plans/{snap['plan']['plan_id']}/activate",
            json=_cmd(
                snap,
                expected_plan_version=snap["plan"]["plan_version"],
                selected_revision=snap["plan"]["plan_version"],
                originating_context_hash=snap["plan"]["originating_context_ref"]["context_hash"],
            ),
        )
        assert act_plan.status_code == 200, act_plan.text
        snap = act_plan.json()
        review_state = _advance_to_review(client, snap)
        assert review_state["revision_comparison"] is not None

        adapt = client.post(
            f"/v1/workspaces/{ws_id}/review/adapt",
            json=_cmd(
                review_state,
                mark_id="mark-open-540",
                alternative_id="alt-early-ward-buffer",
                coach_note="Keep CoachIntent intact.",
            ),
        )
        assert adapt.status_code == 200, adapt.text
        adapted = adapt.json()
        proposed_intent = adapted["revision_comparison"]["proposed_intent"]
        assert isinstance(proposed_intent, dict)
        assert proposed_intent["window"] == "RIVER_09"
        assert "objective" in proposed_intent and isinstance(proposed_intent["objective"], str)


def test_wf099_f3_local_archive_team_mode_sanitizes_team_id(pg_dsn: str) -> None:
    """F3: LOCAL_GRID_ARCHIVE TEAM perspective emits sanitized 'team-ally' and never leaks raw GRID team_id."""
    if not STARTER_ROOT.is_dir():
        pytest.skip("Optional external pinned GRID starter corpus not present.")
    spec = load_local_grid_archive_spec(STARTER_ROOT)
    service = PlanMonitorService(archive_spec=spec)
    app = create_app(pg_dsn, plan_monitor_service=service)
    with TestClient(app) as client:
        state = _advance_to_replay(client)
        state = _seek_replay(client, state, 600_000)
        ws_id = state["workspace_id"]

        mon = client.get(f"/v1/workspaces/{ws_id}/monitor?as_of_seconds=600&perspective_kind=TEAM")
        assert mon.status_code == 200, mon.text
        mon_body = mon.json()
        assert mon_body["perspective"] == {"kind": "TEAM", "team_id": "team-ally"}

        det = client.get(
            f"/v1/workspaces/{ws_id}/monitor/window-detail?start_seconds=540&end_seconds=600&perspective_kind=TEAM"
        )
        assert det.status_code == 200, det.text
        det_body = det.json()
        assert det_body["perspective"] == {"kind": "TEAM", "team_id": "team-ally"}

        def _string_leaves(obj: object) -> list[str]:
            if isinstance(obj, str):
                return [obj]
            if isinstance(obj, dict):
                out: list[str] = []
                for k, v in obj.items():
                    out.append(str(k))
                    out.extend(_string_leaves(v))
                return out
            if isinstance(obj, list):
                out = []
                for item in obj:
                    out.extend(_string_leaves(item))
                return out
            return []

        leaves = _string_leaves(mon_body) + _string_leaves(det_body)
        for raw_team_id in spec.team_ids:
            assert all(leaf != raw_team_id for leaf in leaves)
        assert spec.game_id not in (json.dumps(mon_body) + json.dumps(det_body))


def test_wf099_f4_as_known_then_cutoff_window_detail_bounds_and_overview_monotonicity(pg_dsn: str) -> None:
    """F4: Zero future leakage at 540s/560s, strict window-detail stage/cursor/422 bounds, monotonic overview bins."""
    app = create_app(pg_dsn)
    with TestClient(app) as client:
        # 1. DRAFT and PLAN stages reject /monitor/window-detail with 409 WINDOW_NOT_AVAILABLE.
        ws_draft = client.post("/v1/workspaces", json={"schema_version": "1.0", "idempotency_key": uuid4().hex}).json()
        ws_id = ws_draft["workspace_id"]
        draft_det = client.get(f"/v1/workspaces/{ws_id}/monitor/window-detail?start_seconds=530&end_seconds=540")
        assert draft_det.status_code == 409
        assert draft_det.json()["error"]["code"] == "WINDOW_NOT_AVAILABLE"

        while ws_draft["draft"]["next_action"] is not None:
            nxt = ws_draft["draft"]["next_action"]
            champ = next(item for item in ws_draft["draft"]["pool"] if item["available"])
            ws_draft = client.post(
                f"/v1/drafts/{ws_draft['draft']['draft_id']}/actions",
                json=_cmd(
                    ws_draft,
                    expected_draft_version=ws_draft["draft"]["draft_version"],
                    action={**nxt, "champion_id": champ["champion_id"]},
                ),
            ).json()
        ws_plan = client.post(
            f"/v1/drafts/{ws_draft['draft']['draft_id']}/lock",
            json=_cmd(ws_draft, expected_draft_version=ws_draft["draft"]["draft_version"]),
        ).json()
        assert ws_plan["stage"] == "PLAN"
        plan_det = client.get(f"/v1/workspaces/{ws_id}/monitor/window-detail?start_seconds=530&end_seconds=540")
        assert plan_det.status_code == 409
        assert plan_det.json()["error"]["code"] == "WINDOW_NOT_AVAILABLE"

        # 2. REPLAY cursor at 540s: future start_seconds (>540) returns 409; crossing span caps end_seconds <= 540; start > max_s returns 422.
        ws_rep = client.post(
            f"/v1/plans/{ws_plan['plan']['plan_id']}/activate",
            json=_cmd(
                ws_plan,
                expected_plan_version=ws_plan["plan"]["plan_version"],
                selected_revision=ws_plan["plan"]["plan_version"],
                originating_context_hash=ws_plan["plan"]["originating_context_ref"]["context_hash"],
            ),
        ).json()
        ws_rep = _seek_replay(client, ws_rep, 540_000)

        future_det = client.get(f"/v1/workspaces/{ws_id}/monitor/window-detail?start_seconds=560&end_seconds=590")
        assert future_det.status_code == 409
        assert future_det.json()["error"]["code"] == "WINDOW_NOT_AVAILABLE"

        clamped_det = client.get(f"/v1/workspaces/{ws_id}/monitor/window-detail?start_seconds=520&end_seconds=580")
        assert clamped_det.status_code == 200, clamped_det.text
        clamped_body = clamped_det.json()
        assert clamped_body["end_seconds"] <= 540
        assert all(f["seconds"] <= 540 for f in clamped_body["frames"])

        # Advance to review so max_s check (not cursor) triggers 422 on out-of-range start_seconds=900..960.
        _advance_to_review(client, ws_rep)
        oob_det = client.get(f"/v1/workspaces/{ws_id}/monitor/window-detail?start_seconds=900&end_seconds=960")
        assert oob_det.status_code == 422

        # 3. AS_KNOWN_THEN at 540s and 560s leaks zero 610s reversal text or later_correction.
        ws_rep2 = _advance_to_replay(client)
        ws_id2 = ws_rep2["workspace_id"]
        for cutoff in (540, 560):
            m_resp = client.get(f"/v1/workspaces/{ws_id2}/monitor?as_of_seconds={cutoff}&include_correction=true")
            assert m_resp.status_code == 200
            m_json = m_resp.json()
            serialized = json.dumps(m_json)
            assert "syn-cw-rev-610" not in serialized
            mark_540 = next(m for m in m_json["marks"] if m["mark_id"] == "mark-open-540")
            assert mark_540["later_correction"] is None
            for alt in mark_540["adaptation_alternatives"]:
                assert "610" not in alt["rationale"]
                assert "revers" not in alt["rationale"].lower()

        # 4. Overview timeline Void Grubs are monotonic per-bin (t <= sec) and 540..570s bins stay OPEN under AS_KNOWN_THEN.
        ov_660 = client.get(f"/v1/workspaces/{ws_id2}/monitor?perspective_kind=OBSERVER&as_of_seconds=660&include_correction=false").json()
        timeline = ov_660["overview_timeline"]
        early_bin = next(b for b in timeline if b["seconds"] <= 300)
        late_bin = next(b for b in timeline if b["seconds"] == 540)
        assert early_bin["void_grubs_allied"] is None
        assert late_bin["void_grubs_allied"] is not None and late_bin["void_grubs_allied"] >= 1
        for sec in (540, 550, 560, 570):
            b = next(item for item in timeline if item["seconds"] == sec)
            assert b["window_status"] == "OPEN", f"Bin {sec}s flipped retroactively to {b['window_status']}"


def test_wf099_f16_perspective_observed_at_redaction_enemy_reversal_and_team_bins(pg_dsn: str) -> None:
    """F16: Strip observed_at on redacted entities, scope REVERSED_PURCHASE to ally team, keep TEAM bins UNKNOWN."""
    raw_snapshot = {
        "frames": [
            {
                "seconds": 540,
                "players": [
                    {
                        "player_id": "ally-1",
                        "team_id": "team-aurora",
                        "position": {"x": 9200, "y": 4600},
                        "observed_at": "2026-01-01T00:09:00Z",
                    },
                    {
                        "player_id": "enemy-1",
                        "team_id": "team-ember",
                        "position": {"x": 9600, "y": 4800},
                        "observed_at": "2026-01-01T00:09:00Z",
                    },
                ],
                "npcs": [
                    {
                        "npc_id": "oceanDrake",
                        "alive": False,
                        "respawnClock": {"ticking": True, "currentSeconds": 60},
                        "observed_at": "2026-01-01T00:09:00Z",
                    }
                ],
            }
        ],
        "ward_purchases": [],
        "ultimate_casts": [],
    }
    filtered, _ = filter_for_perspective(raw_snapshot, Perspective(kind="TEAM", team_id="team-aurora"))
    ally_row = next(p for p in filtered["frames"][0]["players"] if p["team_id"] == "team-aurora")
    enemy_row = next(p for p in filtered["frames"][0]["players"] if p["team_id"] == "team-ember")
    assert ally_row["observed_at"] == "2026-01-01T00:09:00Z"
    assert enemy_row["observed_at"] is None
    assert filtered["frames"][0]["npcs"][0]["observed_at"] is None

    # Enemy purchase reversal must NOT invalidate allied control_ward_purchase_proxy.
    from rift_oracle.adapters.grid.macro_extract import MacroExtractor

    def _state(sec: int) -> dict[str, object]:
        return {
            "valid": True,
            "games": [
                {
                    "id": "g-f16",
                    "valid": True,
                    "started": True,
                    "clock": {"currentSeconds": sec},
                    "teams": [
                        {"id": "team-aurora", "objectives": []},
                        {"id": "team-ember", "objectives": []},
                    ],
                }
            ],
        }

    ext = MacroExtractor(game_id="g-f16", team_ids=("team-aurora", "team-ember"))
    ext.observe(
        {
            "id": "e-ally-cw",
            "type": "player-purchased-item",
            "includesFullState": False,
            "actor": {"type": "player", "id": "a1", "state": {"teamId": "team-aurora"}},
            "target": {"type": "item", "id": "2055", "state": {"name": "Control Ward"}},
            "seriesState": _state(520),
        },
        1,
    )
    ext.observe(
        {
            "id": "e-enemy-cw",
            "type": "player-purchased-item",
            "includesFullState": False,
            "actor": {"type": "player", "id": "e1", "state": {"teamId": "team-ember"}},
            "target": {"type": "item", "id": "2055", "state": {"name": "Control Ward"}},
            "seriesState": _state(522),
        },
        2,
    )
    ext.observe(
        {
            "id": "e-enemy-rev",
            "type": "player-!purchased-item",
            "includesFullState": False,
            "actor": {"type": "player", "id": "e1", "state": {"teamId": "team-ember"}},
            "target": {"type": "item", "id": "2055", "state": {"name": "Control Ward"}},
            "revertedEventId": "e-enemy-cw",
            "seriesState": _state(540),
        },
        3,
    )
    snap = ext.snapshot()
    assert "team-ember" in snap["reversed_purchase_teams"]
    assert "team-aurora" not in snap["reversed_purchase_teams"]

    # TEAM perspective keeps overview_timeline window_status == UNKNOWN when Drake timers are redacted.
    app = create_app(pg_dsn)
    with TestClient(app) as client:
        state = _advance_to_replay(client)
        mon = client.get(f"/v1/workspaces/{state['workspace_id']}/monitor?as_of_seconds=560&perspective_kind=TEAM").json()
        assert all(b["window_status"] == "UNKNOWN" for b in mon["overview_timeline"])


def test_wf099_f19_plan_history_dedup_archive_mark_rejection_and_gap_bin_nulls(pg_dsn: str) -> None:
    """F19: Deduplicate plan_history, reject mark-archive-* on synthetic workspaces, emit None on gap bins."""
    app = create_app(pg_dsn)
    with TestClient(app) as client:
        state = _advance_to_replay(client)
        state = _seek_replay(client, state, 600_000)
        ws_id = state["workspace_id"]

        # Spatial gap bin (580s in 574..584s) emits None (not 0) for allied_river_count & allied_pit_count.
        mon = client.get(f"/v1/workspaces/{ws_id}/monitor?as_of_seconds=590").json()
        gap_bin = next(b for b in mon["overview_timeline"] if b["seconds"] == 580)
        assert gap_bin["allied_river_count"] is None
        assert gap_bin["allied_pit_count"] is None

        det = client.get(f"/v1/workspaces/{ws_id}/monitor/window-detail?start_seconds=570&end_seconds=590").json()
        gap_frame = next(f for f in det["frames"] if f["seconds"] == 580)
        assert gap_frame["reason"] == "NO_PLAYER_OBSERVATION_IN_BIN"

        # Review stage checks: reject mark-archive-* on synthetic workspace and deduplicate plan_history.
        review_state = _advance_to_review(client, state)
        bad_mark = client.post(
            f"/v1/workspaces/{ws_id}/review/adapt",
            json=_cmd(review_state, mark_id="mark-archive-600", alternative_id="alt-archive-reposition-early"),
        )
        assert bad_mark.status_code == 404

        adapted = client.post(
            f"/v1/workspaces/{ws_id}/review/adapt",
            json=_cmd(review_state, mark_id="mark-open-540", alternative_id="alt-early-ward-buffer"),
        ).json()
        act_resp = client.post(
            f"/v1/plans/{adapted['plan']['plan_id']}/activate",
            json=_cmd(
                adapted,
                expected_plan_version=adapted["plan"]["plan_version"],
                selected_revision=adapted["plan"]["plan_version"],
                originating_context_hash=adapted["plan"]["originating_context_ref"]["context_hash"],
            ),
        )
        assert act_resp.status_code == 200, act_resp.text
        stored = app.state.store.read_state(ws_id)
        versions = [item["plan_version"] for item in stored["plan_history"]]
        assert len(versions) == len(set(versions)), f"Duplicate plan_version in plan_history: {versions}"
