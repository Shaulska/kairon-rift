# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""PostgreSQL-backed integration tests for PR 2: Unified Series Engine, Substitutions & Dual Briefs."""
from __future__ import annotations

import secrets
from uuid import uuid4

from fastapi.testclient import TestClient
import psycopg
import pytest

from rift_oracle.app import create_app
from rift_oracle.fixture import MANUAL_FALLBACK_CHAMPIONS
from test_connected_workflow import command, create
from test_stage04_shared_workspace import _bearer, _ephemeral_tokens, _shared_config

CHAMPIONS = [c["champion_id"] for c in MANUAL_FALLBACK_CHAMPIONS]


def post(client: TestClient, path: str, body: dict, *, headers: dict | None = None) -> dict:
    resp = client.post(path, headers=headers or {}, json=body)
    assert resp.status_code == 200, f"{resp.status_code} {resp.text}"
    return resp.json()


def _manual_roster(pool: list[str]) -> list[dict]:
    """Six-player roster with bench top P06 whose pools stay feasible across BO3 Fearless maps."""
    return [
        {"player_id": "P01", "display_name": "Kira", "role": "TOP", "champion_ids": [pool[0], pool[10], pool[20]]},
        {"player_id": "P02", "display_name": "Dante", "role": "JUNGLE", "champion_ids": [pool[1], pool[11], pool[21], pool[31]]},
        {"player_id": "P03", "display_name": "Vexen", "role": "MIDDLE", "champion_ids": [pool[2], pool[12], pool[22], pool[32]]},
        {"player_id": "P04", "display_name": "Sora", "role": "BOTTOM", "champion_ids": [pool[3], pool[13], pool[23], pool[33]]},
        {"player_id": "P05", "display_name": "Nilo", "role": "SUPPORT", "champion_ids": [pool[4], pool[14], pool[24], pool[34]]},
        {"player_id": "P06", "display_name": "Bram", "role": "TOP", "champion_ids": [pool[0], pool[25], pool[30], pool[35]]},
    ]


def _create_manual_bo3(
    client: TestClient,
    *,
    headers: dict | None = None,
    away_team_id: str = "team-ember",
    away_team_name: str = "Ember",
    series_format: str = "BO3",
    with_roster: bool = True,
    with_starters: bool = True,
    champion_pool: list[str] | None = None,
) -> dict:
    pool = champion_pool if champion_pool is not None else CHAMPIONS
    setup: dict = {
        "home_team_id": "team-pine",
        "home_team_name": "Pine",
        "away_team_id": away_team_id,
        "away_team_name": away_team_name,
        "staff_team_id": "team-pine",
        "series_format": series_format,
        "patch_id": "27.01",
        "ruleset_id": f"fearless-{series_format.lower()}-v1",
    }
    if champion_pool is not None:
        setup["champion_pool"] = champion_pool
    if with_roster:
        setup["roster"] = _manual_roster(pool)
        if with_starters:
            setup["starter_ids"] = ["P01", "P02", "P03", "P04", "P05"]
    response = client.post(
        "/v1/workspaces",
        headers=headers or {},
        json={
            "schema_version": "1.0",
            "idempotency_key": uuid4().hex,
            "origin": "MANUAL",
            "manual_setup": setup,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _fill_manual_draft(
    client: TestClient,
    state: dict,
    *,
    headers: dict | None = None,
    preferred_own_picks: list[str] | None = None,
) -> dict:
    """Commit all 20 legal actions for the current map; prefers own roster picks when provided."""
    own_team = state["context"]["perspective"]["team_id"]
    own_queue = list(preferred_own_picks or [])
    reserved = set(own_queue)
    while not state["draft"]["complete"]:
        nxt = state["draft"]["next_action"]
        available = [c["champion_id"] for c in state["draft"]["pool"] if c["available"]]
        if nxt["kind"] == "PICK" and nxt["acting_team_id"] == own_team and own_queue:
            choice = own_queue.pop(0)
            assert choice in available, f"{choice} not available in pool"
        else:
            # Draw opponent picks/bans from the tail of the pool so planned own roster picks stay open.
            choice = next(cid for cid in reversed(available) if cid not in reserved)
        resp = client.post(
            f"/v1/drafts/{state['draft']['draft_id']}/actions",
            headers=headers or {},
            json=command(
                state,
                expected_draft_version=state["draft"]["draft_version"],
                action={**nxt, "champion_id": choice},
            ),
        )
        assert resp.status_code == 200, resp.text
        state = resp.json()
    return state


def _lock(client: TestClient, state: dict, *, headers: dict | None = None) -> dict:
    resp = client.post(
        f"/v1/drafts/{state['draft']['draft_id']}/lock",
        headers=headers or {},
        json=command(state, expected_draft_version=state["draft"]["draft_version"]),
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def _activate(client: TestClient, state: dict, *, headers: dict | None = None, record_only: bool = False) -> dict:
    body = command(
        state,
        expected_plan_version=state["plan"]["plan_version"],
        selected_revision=state["plan"]["plan_version"],
        originating_context_hash=state["plan"]["originating_context_ref"]["context_hash"],
    )
    if record_only:
        body["record_only"] = True
    resp = client.post(f"/v1/plans/{state['plan']['plan_id']}/activate", headers=headers or {}, json=body)
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_full_manual_bo3_lifecycle_substitutions_carryover_and_briefs(client):
    """Test 1: End-to-end Manual BO3 2-1 lifecycle with zero synthetic fixtures."""
    pool = CHAMPIONS
    state = _create_manual_bo3(client, champion_pool=pool)
    ws = f"/v1/workspaces/{state['workspace_id']}"

    assert state["synthetic"] is False
    assert state["series"]["origin"] == "MANUAL"
    assert state["series"]["wins_required"] == 2
    assert state["series"]["max_games"] == 3
    assert state["ruleset"]["provenance"] == "CUSTOM_SIMULATION"
    assert state["context"]["patch_id"] == "27.01"
    assert state["roster"]["status"] == "POOL_FITS"
    assert state["roster"]["map_lineups"]["1"]["TOP"] == "P01"
    assert state["roster"]["players"][0]["display_name"] == "Kira"
    assert "urn:fictional:" not in str(state)
    assert state["model_result"]["status"] == "NO_RECOMMENDATION"
    assert state["model_result"]["estimate"] is None

    # Map 1: 20-action draft -> Lock -> Activate -> MapNote + RoleTasks -> Issue Brief -> Export all 3 formats
    m1_own = [pool[0], pool[1], pool[2], pool[3], pool[4]]
    state = _fill_manual_draft(client, state, preferred_own_picks=m1_own)
    assert len(state["draft"]["actions"]) == 20
    state = _lock(client, state)
    assert state["stage"] == "PLAN"
    assert state["plan"]["lifecycle"] == "PROPOSED"
    assert state["plan"]["activation"] is None
    assert state["readiness"]["status"] == "POOL_FITS"

    state = _activate(client, state)
    assert state["stage"] == "REPLAY"
    assert state["replay"] is None  # Zero fabricated replay ticks in MANUAL mode
    assert state["plan"]["lifecycle"] == "ACTIVE"

    state = post(
        client,
        f"{ws}/maps/1/notes",
        command(state, text="Track Ember jungler lvl 3 invade timing", source="MANUAL", game_ms=195000, carry_to_next=False),
    )
    assert len(state["map_notes"]) == 1
    assert state["map_notes"][0]["map_no"] == 1

    state = post(
        client,
        f"{ws}/maps/1/tasks",
        command(
            state,
            role="JUNGLE",
            phase="03:30-05:30 · First Grubs",
            trigger="Cross-map vertical clear if bot lacks prio",
            fallback="Concede Grubs and cover top dive",
            audience="STAFF_ONLY",
        ),
    )
    state = post(
        client,
        f"{ws}/maps/1/tasks",
        command(
            state,
            role="TOP",
            phase="05:00-06:00 · First Grubs",
            trigger="Crash wave three before stepping to river",
            fallback="Stop contesting river and soak top plates",
            audience="PLAYER_VISIBLE",
        ),
    )
    assert len(state["plan"]["role_tasks"]) == 2

    state = post(client, f"{ws}/maps/1/brief/issue", command(state))
    assert state["active_brief"] is not None
    assert state["active_brief"]["brief_version"] == 1
    assert state["active_brief"]["status"] == "ACTIVE"

    for audience in ("staff", "player"):
        for fmt in ("md", "html", "chat"):
            exp = client.get(f"{ws}/maps/1/brief/export", params={"audience": audience, "format": fmt})
            assert exp.status_code == 200, exp.text
            assert exp.headers["cache-control"] == "no-store"
            body = exp.json()
            assert body["audience"] == audience
            assert body["format"] == fmt
            assert body["brief_version"] == 1
            assert "Crash wave three before stepping to river" in body["content"]
            assert "Stop Stop" not in body["content"]
            assert "urn:fictional:" not in body["content"]
            if fmt == "html":
                assert "Content-Security-Policy" in body["content"]
                assert "Plus Jakarta Sans" in body["content"]
                assert "#0A2458" in body["content"]
                assert "color:#0C5E78;font-weight:700" in body["content"]
                assert "background:#FFFFFF" in body["content"]
                assert "@media print{@page{size:A4" in body["content"]
                assert "h1,h2,h3{color:#0A2458}" in body["content"]
                # Relative luminance of the preview heading on white paper.
                r, g, b = (channel / 255 for channel in bytes.fromhex("0C5E78"))
                luminance = sum(
                    weight * (((value + 0.055) / 1.055) ** 2.4 if value > 0.04045 else value / 12.92)
                    for weight, value in zip((0.2126, 0.7152, 0.0722), (r, g, b), strict=True)
                )
                assert 1.05 / (luminance + 0.05) >= 7
            if audience == "player":
                assert "Brief v1 · Approved by Local Coach" in body["content"]
                assert "Cross-map vertical clear" not in body["content"]
                assert "Track Ember jungler" not in body["content"]
                assert body["context_hash"] not in body["content"]
            else:
                assert "Cross-map vertical clear" in body["content"]
                assert "Track Ember jungler" in body["content"]

    # Map 1 1-click result -> 1-0
    state = post(client, f"{ws}/maps/1/result", command(state, winner_team_id="team-pine"))
    assert state["stage"] == "REVIEW"
    assert {t["team_id"]: t["score"] for t in state["series"]["teams"]} == {"team-pine": 1, "team-ember": 0}
    assert len(state["series"]["completed_maps"]) == 1

    # Advance to Map 2 with custom side/first-pick selection; verify 10 Fearless exclusions
    state = post(
        client,
        f"{ws}/next-map",
        command(state, blue_team_id="team-ember", first_pick_team_id="team-ember"),
    )
    assert state["series"]["game_no"] == 2
    assert state["draft"]["selection"]["blue_team_id"] == "team-ember"
    assert state["draft"]["selection"]["first_pick_team_id"] == "team-ember"
    excluded_m2 = [c for c in state["draft"]["pool"] if not c["available"]]
    assert len(excluded_m2) == 10
    assert all("FEARLESS_MAP_1_PICK" in c["reasons"] for c in excluded_m2)

    # Confirm Map 2 lineup via PATCH, draft Map 2, record result (1-1) directly after lock
    state = client.patch(
        f"{ws}/maps/2/lineup",
        json=command(state, starter_ids=["P01", "P02", "P03", "P04", "P05"]),
    )
    assert state.status_code == 200, state.text
    state = state.json()

    m2_own = [pool[10], pool[11], pool[12], pool[13], pool[14]]
    state = _fill_manual_draft(client, state, preferred_own_picks=m2_own)
    state = _lock(client, state)
    state = post(client, f"{ws}/maps/2/result", command(state, winner_team_id="team-ember"))
    assert state["stage"] == "REVIEW"
    assert {t["team_id"]: t["score"] for t in state["series"]["teams"]} == {"team-pine": 1, "team-ember": 1}

    # Add Map 2 note with carry_to_next=True -> advance to Map 3 -> verify 20 exclusions + carried_notes
    state = post(
        client,
        f"{ws}/maps/2/notes",
        command(state, text="Ban Ember double-engage pairing on Map 3", source="MANUAL", carry_to_next=True),
    )
    state = post(client, f"{ws}/next-map", command(state))
    assert state["series"]["game_no"] == 3
    excluded_m3 = {c["champion_id"] for c in state["draft"]["pool"] if not c["available"]}
    assert len(excluded_m3) == 20
    assert len(state["carried_notes"]) == 1
    assert state["carried_notes"][0]["text"] == "Ban Ember double-engage pairing on Map 3"
    assert state["map_notes"] == []

    # Completed Map 1 lineup cannot be patched
    completed_patch = client.patch(
        f"{ws}/maps/1/lineup",
        json=command(state, substitutions={"TOP": "P06"}),
    )
    assert completed_patch.status_code == 422

    # Substitute P01 -> P06 for Map 3 via PATCH; verify Map 1 & Map 2 history & 20 exclusions untouched
    completed_before = state["series"]["completed_maps"]
    lineups_before = state["roster"]["lineups"]
    sub_resp = client.patch(
        f"{ws}/maps/3/lineup",
        json=command(state, substitutions={"TOP": "P06"}),
    )
    assert sub_resp.status_code == 200, sub_resp.text
    state = sub_resp.json()
    assert state["roster"]["map_lineups"]["1"]["TOP"] == "P01"
    assert state["roster"]["map_lineups"]["2"]["TOP"] == "P01"
    assert state["roster"]["map_lineups"]["3"]["TOP"] == "P06"
    assert state["roster"]["lineups"][:-1] == lineups_before
    assert state["series"]["completed_maps"] == completed_before
    assert {c["champion_id"] for c in state["draft"]["pool"] if not c["available"]} == excluded_m3
    assert pool[0] not in state["roster"]["options_by_player"]["P06"]  # excluded from Map 1
    assert pool[25] in state["roster"]["options_by_player"]["P06"]

    # Map 3 draft -> Lock -> Activate -> Result (2-1, COMPLETE) -> Map 4 blocked
    m3_own = [pool[25], pool[21], pool[22], pool[23], pool[24]]
    state = _fill_manual_draft(client, state, preferred_own_picks=m3_own)
    state = _lock(client, state)
    state = _activate(client, state)
    state = post(client, f"{ws}/maps/3/result", command(state, winner_team_id="team-pine"))
    assert state["stage"] == "COMPLETE"
    assert {t["team_id"]: t["score"] for t in state["series"]["teams"]} == {"team-pine": 2, "team-ember": 1}
    assert state["series"]["reachable_games"] == []

    no_map4 = client.post(f"{ws}/next-map", json=command(state))
    assert no_map4.status_code == 422


def test_manual_bo5_and_setup_validation(client):
    """BO5 creation and strict ManualSeriesSetup validation boundaries."""
    bo5 = _create_manual_bo3(client, series_format="BO5", with_roster=False)
    assert bo5["series"]["wins_required"] == 3
    assert bo5["series"]["max_games"] == 5
    assert bo5["synthetic"] is False

    # Reject MANUAL without manual_setup
    assert client.post(
        "/v1/workspaces",
        json={"schema_version": "1.0", "idempotency_key": uuid4().hex, "origin": "MANUAL"},
    ).status_code == 422

    # Reject SYNTHETIC with manual_setup
    assert client.post(
        "/v1/workspaces",
        json={
            "schema_version": "1.0",
            "idempotency_key": uuid4().hex,
            "origin": "SYNTHETIC",
            "manual_setup": {
                "home_team_id": "a", "home_team_name": "A",
                "away_team_id": "b", "away_team_name": "B",
                "staff_team_id": "a", "patch_id": "27.01",
            },
        },
    ).status_code == 422

    # Reject case-insensitively equal team IDs and undersized BO5 pool
    for bad_setup in (
        {"home_team_id": "Pine", "home_team_name": "Pine", "away_team_id": "pine", "away_team_name": "Pine2", "staff_team_id": "Pine", "patch_id": "27.01"},
        {"home_team_id": "a", "home_team_name": "A", "away_team_id": "b", "away_team_name": "B", "staff_team_id": "c", "patch_id": "27.01"},
        {"home_team_id": "a", "home_team_name": "A", "away_team_id": "b", "away_team_name": "B", "staff_team_id": "a", "patch_id": "27.01", "series_format": "BO5", "champion_pool": CHAMPIONS[:50]},
    ):
        resp = client.post(
            "/v1/workspaces",
            json={"schema_version": "1.0", "idempotency_key": uuid4().hex, "origin": "MANUAL", "manual_setup": bad_setup},
        )
        assert resp.status_code == 422


def test_result_correction_audit_trail_and_downstream_invalidation(client):
    """Test 2: Result corrections require a reason, preserve audit trail, and recompute scores/stage."""
    state = _create_manual_bo3(client, with_roster=False)
    ws = f"/v1/workspaces/{state['workspace_id']}"

    # Complete Map 1 (Pine wins 1-0)
    state = _lock(client, _fill_manual_draft(client, state))
    state = post(client, f"{ws}/maps/1/result", command(state, winner_team_id="team-pine"))
    orig_confirmed_at = state["series"]["completed_maps"][0]["confirmed_at"]
    orig_picks = state["series"]["completed_maps"][0]["picks"]

    # Advance to Map 2, draft, lock, activate, issue active brief on unclosed Map 2
    state = post(client, f"{ws}/next-map", command(state))
    state = _activate(client, _lock(client, _fill_manual_draft(client, state)))
    state = post(client, f"{ws}/maps/2/brief/issue", command(state))
    assert state["active_brief"]["status"] == "ACTIVE"

    # Repeating Map 1 result without reason -> 422 REASON_REQUIRED
    missing_reason = client.post(
        f"{ws}/maps/1/result",
        json=command(state, winner_team_id="team-ember"),
    )
    assert missing_reason.status_code == 422
    assert missing_reason.json()["error"]["code"] == "REASON_REQUIRED"

    # With reason -> 200, appends ResultCorrection, recomputes scores, preserves original history, revokes unclosed Map 2 brief
    corrected = post(
        client,
        f"{ws}/maps/1/result",
        command(state, winner_team_id="team-ember", reason="Official match sheet confirmed Ember nexus take"),
    )
    assert {t["team_id"]: t["score"] for t in corrected["series"]["teams"]} == {"team-pine": 0, "team-ember": 1}
    assert corrected["series"]["completed_maps"][0]["winner_team_id"] == "team-ember"
    original = client.get(f"{ws}/reviews/" + corrected["series"]["completed_maps"][0]["map_id"])
    assert original.status_code == 200
    assert original.json()["review"]["winner_team_id"] == "team-pine"
    assert corrected["series"]["completed_maps"][0]["confirmed_at"] == orig_confirmed_at
    assert corrected["series"]["completed_maps"][0]["picks"] == orig_picks
    assert len(corrected["series"]["result_corrections"]) == 1
    corr = corrected["series"]["result_corrections"][0]
    assert corr["map_no"] == 1
    assert corr["previous_winner_team_id"] == "team-pine"
    assert corr["new_winner_team_id"] == "team-ember"
    assert corr["reason"] == "Official match sheet confirmed Ember nexus take"
    assert corrected["series"]["completed_maps"][0]["corrections"] == [corr]
    assert corrected["active_brief"] is None
    assert corrected["briefs"][-1]["status"] == "REVOKED"
    assert corrected["briefs"][-1]["revoked_reason"] == "RESULT_CORRECTED"

    # Now finish Map 2 with Ember winning -> 0-2 COMPLETE; then correct Map 2 to Pine -> back to 1-1 REVIEW!
    state = post(client, f"{ws}/maps/2/result", command(corrected, winner_team_id="team-ember"))
    assert state["stage"] == "COMPLETE"
    reopened = post(
        client,
        f"{ws}/maps/2/result",
        command(state, winner_team_id="team-pine", reason="Map 2 winner entered inverted"),
    )
    assert reopened["stage"] == "REVIEW"
    assert {t["team_id"]: t["score"] for t in reopened["series"]["teams"]} == {"team-pine": 1, "team-ember": 1}
    assert len(reopened["series"]["result_corrections"]) == 2


def test_rbac_coach_authority_and_team_isolation_shared_staff(postgres):
    """Test 3: SHARED_STAFF RBAC, Coach authority gates, and cross-team isolation."""
    tokens = _ephemeral_tokens()
    with TestClient(create_app(postgres.get_uri(), staff_auth=_shared_config(tokens))) as client:
        coach_a = _bearer(tokens["coach_a"])
        analyst_a = _bearer(tokens["analyst_a"])
        viewer_a = _bearer(tokens["viewer_a"])
        coach_b = _bearer(tokens["coach_b"])

        # Analyst CAN create manual series
        state = _create_manual_bo3(client, headers=analyst_a, champion_pool=CHAMPIONS)
        ws = f"/v1/workspaces/{state['workspace_id']}"

        # Analyst CAN validate draft action
        nxt = state["draft"]["next_action"]
        val = client.post(
            "/v1/drafts/validate",
            headers=analyst_a,
            json=command(state, expected_draft_version=0, action={**nxt, "champion_id": CHAMPIONS[0]}),
        )
        assert val.status_code == 200

        # Analyst & Viewer CANNOT PATCH lineup (403 FORBIDDEN_ROLE); Rival Coach gets 403 FORBIDDEN_TEAM
        for hdr, code in ((analyst_a, "FORBIDDEN_ROLE"), (viewer_a, "FORBIDDEN_ROLE"), (coach_b, "FORBIDDEN_TEAM")):
            r = client.patch(f"{ws}/maps/1/lineup", headers=hdr, json=command(state, substitutions={"TOP": "P06"}))
            assert r.status_code == 403 and r.json()["error"]["code"] == code

        # Coach drafts, locks, activates
        state = _activate(
            client,
            _lock(client, _fill_manual_draft(client, state, headers=coach_a, preferred_own_picks=CHAMPIONS[:5]), headers=coach_a),
            headers=coach_a,
        )

        # Analyst CAN add MapNote and STAFF_ONLY RoleTask
        state = post(client, f"{ws}/maps/1/notes", command(state, text="Analyst map note"), headers=analyst_a)
        state = post(
            client,
            f"{ws}/maps/1/tasks",
            command(state, role="MIDDLE", phase="04:00", trigger="Hold mid prio", fallback="Reset mid", audience="STAFF_ONLY"),
            headers=analyst_a,
        )
        assert len(state["plan"]["role_tasks"]) == 1

        # Analyst CANNOT submit PLAYER_VISIBLE task
        denied_vis = client.post(
            f"{ws}/maps/1/tasks",
            headers=analyst_a,
            json=command(state, role="TOP", phase="05:00", trigger="Push", fallback="Drop", audience="PLAYER_VISIBLE"),
        )
        assert denied_vis.status_code == 403 and denied_vis.json()["error"]["code"] == "FORBIDDEN_ROLE"

        # Coach creates PLAYER_VISIBLE task; Analyst CANNOT toggle it back to STAFF_ONLY or revoke it
        state = post(
            client,
            f"{ws}/maps/1/tasks",
            command(state, task_id="task-top-1", role="TOP", phase="05:00", trigger="Push wave", fallback="Drop wave", audience="PLAYER_VISIBLE"),
            headers=coach_a,
        )
        toggle_off = client.post(
            f"{ws}/maps/1/tasks",
            headers=analyst_a,
            json=command(state, task_id="task-top-1", role="TOP", phase="05:00", trigger="Push wave", fallback="Drop wave", audience="STAFF_ONLY"),
        )
        assert toggle_off.status_code == 403 and toggle_off.json()["error"]["code"] == "FORBIDDEN_ROLE"

        revoke_task = client.post(
            f"{ws}/maps/1/tasks",
            headers=analyst_a,
            json=command(state, task_id="task-top-1", role="TOP", phase="05:00", trigger="Push wave", fallback="Drop wave", audience="STAFF_ONLY", revoke=True),
        )
        assert revoke_task.status_code == 403 and revoke_task.json()["error"]["code"] == "FORBIDDEN_ROLE"

        # Analyst CANNOT issue brief, revoke brief, or record result
        for path, payload in (
            (f"{ws}/maps/1/brief/issue", command(state)),
            (f"{ws}/maps/1/brief/revoke", command(state, reason="test")),
            (f"{ws}/maps/1/result", command(state, winner_team_id="team-pine")),
        ):
            r = client.post(path, headers=analyst_a, json=payload)
            assert r.status_code == 403 and r.json()["error"]["code"] == "FORBIDDEN_ROLE"
            r_b = client.post(path, headers=coach_b, json=payload)
            assert r_b.status_code == 403 and r_b.json()["error"]["code"] == "FORBIDDEN_TEAM"

        # Coach issues brief -> Coach & Analyst can export staff & player; Viewer can export ONLY player; Rival blocked on both
        state = post(client, f"{ws}/maps/1/brief/issue", command(state), headers=coach_a)
        assert client.get(f"{ws}/maps/1/brief/export", params={"audience": "staff", "format": "md"}, headers=analyst_a).status_code == 200
        assert client.get(f"{ws}/maps/1/brief/export", params={"audience": "player", "format": "md"}, headers=analyst_a).status_code == 200
        assert client.get(f"{ws}/maps/1/brief/export", params={"audience": "player", "format": "md"}, headers=viewer_a).status_code == 200
        viewer_staff = client.get(f"{ws}/maps/1/brief/export", params={"audience": "staff", "format": "md"}, headers=viewer_a)
        assert viewer_staff.status_code == 403 and viewer_staff.json()["error"]["code"] == "FORBIDDEN_ROLE"

        for aud in ("staff", "player"):
            rival = client.get(f"{ws}/maps/1/brief/export", params={"audience": aud, "format": "md"}, headers=coach_b)
            assert rival.status_code == 403 and rival.json()["error"]["code"] == "FORBIDDEN_TEAM"
        # Rival blocked on notes & tasks too
        assert client.post(f"{ws}/maps/1/notes", headers=coach_b, json=command(state, text="spy")).json()["error"]["code"] == "FORBIDDEN_TEAM"
        assert client.post(
            f"{ws}/maps/1/tasks",
            headers=coach_b,
            json=command(state, role="TOP", phase="01:00", trigger="x", fallback="y"),
        ).json()["error"]["code"] == "FORBIDDEN_TEAM"


def test_zero_leakage_in_player_safe_brief_xss_and_stop_dedup(client):
    """Test 4: Canary non-leakage across md/html/chat, XSS escaping, and 'Stop Stop' prevention."""
    canary_staff_task = "CANARY_STAFF_ONLY_TASK_77A"
    canary_carried_note = "CANARY_CARRIED_NOTE_77B"
    canary_current_note = "CANARY_CURRENT_NOTE_77C"
    canary_scouting = "CANARY_SCOUTING_ASSUMPTION_77D"
    canary_correction = "CANARY_CORRECTION_REASON_77E"
    xss_payload = '<script>alert("xss")</script>'

    state = _create_manual_bo3(client, away_team_id="team-ember", away_team_name="Ember", with_roster=False)
    ws = f"/v1/workspaces/{state['workspace_id']}"

    # Complete Map 1, add carried note, then correct Map 1 winner with canary correction reason
    state = _lock(client, _fill_manual_draft(client, state))
    state = post(client, f"{ws}/maps/1/result", command(state, winner_team_id="team-pine"))
    state = post(client, f"{ws}/maps/1/notes", command(state, text=canary_carried_note, carry_to_next=True))
    state = post(client, f"{ws}/maps/1/result", command(state, winner_team_id="team-ember", reason=canary_correction))

    # Advance to Map 2 (carried_notes now has canary_carried_note; result_corrections has canary_correction)
    state = post(client, f"{ws}/next-map", command(state))
    assert any(canary_carried_note in n["text"] for n in state["carried_notes"])

    # Attach real verified scouting finding for team-ember with canary target_assumption
    profile = client.get("/v1/scouting/profile", params={"team_id": "team-ember", "as_of": state["context"]["history_cutoff"]}).json()
    finding = profile["decision_findings"][0]
    state = post(
        client,
        f"{ws}/assessment",
        command(
            state,
            operation="ATTACH_SCOUTING",
            scouting_finding={
                "finding_id": finding["finding_id"],
                "team_id": "team-ember",
                "team_name": profile["team_name"],
                "as_of": profile["as_of"],
                "cutoff": finding["cutoff"],
                "axis": finding["axis"],
                "evidence_basis": finding["evidence_basis"],
                "visibility": finding["visibility"],
                "source_mode": profile["source_mode"],
                "summary": finding["summary"],
                "target_assumption": canary_scouting,
                "decision_effect": "CONFIRMS",
                "denominator": finding["denominator"],
            },
        ),
    )

    # Draft Map 2, Lock, Activate
    state = _activate(client, _lock(client, _fill_manual_draft(client, state)))

    source_note_id = next(n["note_id"] for n in state["carried_notes"] if canary_carried_note in n["text"])
    wrong_note = client.post(f"{ws}/maps/2/tasks", json=command(
        state, source_note_id="missing-note", role="TOP", phase="Start", trigger="Move", fallback="Hold"))
    assert wrong_note.status_code == 422
    # Add current Map 2 note, STAFF_ONLY task, and PLAYER_VISIBLE tasks (with XSS and leading "Stop")
    state = post(client, f"{ws}/maps/2/notes", command(state, text=f"{canary_current_note} {xss_payload}"))
    state = post(
        client,
        f"{ws}/maps/2/tasks",
        command(state, role="SUPPORT", phase="04:00", trigger=canary_staff_task, fallback="Hold bush", audience="STAFF_ONLY"),
    )
    state = post(
        client,
        f"{ws}/maps/2/tasks",
        command(
            state,
            role="MIDDLE",
            phase="06:00 · Void Grubs",
            source_note_id=source_note_id,
            trigger=f"Shove mid wave {xss_payload}",
            fallback="Stop contesting if jungle shows top",
            audience="PLAYER_VISIBLE",
        ),
    )
    state = post(
        client,
        f"{ws}/maps/2/tasks",
        command(
            state,
            role="BOTTOM",
            phase="08:00 · Drake",
            trigger="Hold wave freeze",
            fallback="Stop Stop forcing bot skirmish",
            audience="PLAYER_VISIBLE",
        ),
    )
    state = post(client, f"{ws}/maps/2/brief/issue", command(state))

    all_canaries = (
        canary_staff_task,
        canary_carried_note,
        canary_current_note,
        canary_scouting,
        canary_correction,
    )

    # Staff audience carries all staff-only evidence across md/html/chat
    for fmt in ("md", "html", "chat"):
        staff_resp = client.get(f"{ws}/maps/2/brief/export", params={"audience": "staff", "format": fmt})
        assert staff_resp.status_code == 200
        staff_content = staff_resp.json()["content"]
        for canary in (canary_staff_task, canary_carried_note, canary_current_note, canary_correction):
            assert canary in staff_content, f"{canary} missing in staff {fmt}"
        if fmt in ("md", "html"):
            assert canary_scouting in staff_content, f"{canary_scouting} missing in staff {fmt}"
        if fmt == "html":
            assert "<script>" not in staff_content
            assert "&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;" in staff_content

    # Player audience MUST contain ZERO canaries, ZERO context_hash, ZERO unescaped XSS, and ZERO "Stop Stop"
    for fmt in ("md", "html", "chat"):
        player_resp = client.get(f"{ws}/maps/2/brief/export", params={"audience": "player", "format": fmt})
        assert player_resp.status_code == 200
        payload = player_resp.json()
        content = payload["content"]
        for canary in all_canaries:
            assert canary not in content, f"LEAKED {canary} into player {fmt}"
        assert source_note_id not in content
        assert payload["context_hash"] not in content
        assert "stop stop" not in content.lower()
        assert "Stop contesting if jungle shows top" in content
        assert "Stop forcing bot skirmish" in content
        assert "Brief v1 · Approved by Local Coach" in content
        if fmt == "html":
            assert "<script>" not in content
            assert "&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;" in content
            assert "Content-Security-Policy" in content


def test_stale_and_revoked_brief_concurrency_409(client):
    """Test 5: Toggling PLAYER_VISIBLE -> STAFF_ONLY or revoking causes 409 BRIEF_STALE_OR_REVOKED."""
    state = _create_manual_bo3(client, with_roster=False)
    ws = f"/v1/workspaces/{state['workspace_id']}"
    state = _activate(client, _lock(client, _fill_manual_draft(client, state)))

    state = post(
        client,
        f"{ws}/maps/1/tasks",
        command(
            state,
            task_id="task-jg-1",
            role="JUNGLE",
            phase="03:30",
            trigger="Path top to bot",
            fallback="Reset to camps",
            audience="PLAYER_VISIBLE",
        ),
    )
    state = post(client, f"{ws}/maps/1/brief/issue", command(state))
    assert state["active_brief"]["brief_version"] == 1

    ok_v1 = client.get(f"{ws}/maps/1/brief/export", params={"audience": "player", "format": "md", "brief_version": 1})
    assert ok_v1.status_code == 200

    # Toggle PLAYER_VISIBLE -> STAFF_ONLY auto-revokes v1
    state = post(
        client,
        f"{ws}/maps/1/tasks",
        command(
            state,
            task_id="task-jg-1",
            role="JUNGLE",
            phase="03:30",
            trigger="Path top to bot",
            fallback="Reset to camps",
            audience="STAFF_ONLY",
        ),
    )
    assert state["active_brief"] is None
    assert state["briefs"][-1]["status"] == "REVOKED"
    assert state["briefs"][-1]["revoked_reason"] == "TASK_VISIBILITY_CHANGED"

    # Both explicit brief_version=1 and default export fail closed with 409 BRIEF_STALE_OR_REVOKED
    for params in (
        {"audience": "player", "format": "md", "brief_version": 1},
        {"audience": "player", "format": "md"},
        {"audience": "staff", "format": "html"},
    ):
        r = client.get(f"{ws}/maps/1/brief/export", params=params)
        assert r.status_code == 409
        assert r.json()["error"]["code"] == "BRIEF_STALE_OR_REVOKED"

    # Issue v2 -> v2 succeeds, v1 stays 409
    state = post(client, f"{ws}/maps/1/brief/issue", command(state))
    assert state["active_brief"]["brief_version"] == 2
    assert client.get(f"{ws}/maps/1/brief/export", params={"audience": "player", "format": "md", "brief_version": 2}).status_code == 200
    assert client.get(f"{ws}/maps/1/brief/export", params={"audience": "player", "format": "md"}).status_code == 200
    stale_v1 = client.get(f"{ws}/maps/1/brief/export", params={"audience": "player", "format": "md", "brief_version": 1})
    assert stale_v1.status_code == 409 and stale_v1.json()["error"]["code"] == "BRIEF_STALE_OR_REVOKED"

    # Explicit revoke of v2 -> fails closed 409
    state = post(client, f"{ws}/maps/1/brief/revoke", command(state, reason="Late draft adjustment"))
    assert state["active_brief"] is None
    revoked_v2 = client.get(f"{ws}/maps/1/brief/export", params={"audience": "player", "format": "chat", "brief_version": 2})
    assert revoked_v2.status_code == 409 and revoked_v2.json()["error"]["code"] == "BRIEF_STALE_OR_REVOKED"
    revoked_default = client.get(f"{ws}/maps/1/brief/export", params={"audience": "player", "format": "chat"})
    assert revoked_default.status_code == 409 and revoked_default.json()["error"]["code"] == "BRIEF_STALE_OR_REVOKED"


def test_analytical_core_interoperability_in_manual_series(client):
    """Test 6: DraftForge, Playbooks send-to-workspace, DraftRange, PlanMonitor, StrategicAgent & Export v1.1."""
    state = _create_manual_bo3(client, away_team_id="team-ember", away_team_name="Ember", with_roster=False)
    ws_id = state["workspace_id"]
    ws = f"/v1/workspaces/{ws_id}"

    # 1. Draft Forge with pool_workspace_id & scouting_team_id
    forge_resp = client.post(
        "/v1/draft-forge/evaluate",
        json={
            "next_role": "TOP",
            "pool_workspace_id": ws_id,
            "opponent_frame": {
                "mode": "WORKSPACE_SCOUTING",
                "scouting_team_id": "team-ember",
            },
        },
    )
    assert forge_resp.status_code == 200, forge_resp.text
    forge_data = forge_resp.json()
    assert forge_data["pool_basis"] == "WORKSPACE_POOL"
    assert forge_data["m04_composition_model"]["estimate"] is None
    assert forge_data["m04_composition_model"]["admission_status"] in ("MODEL_NOT_ADMITTED", "MODEL_NOT_ADMITTED_NEW_REGIME")
    assert forge_data["candidates"]

    # Also test binding opponent_frame.workspace_id + scouting_team_id directly
    forge_bound = client.post(
        "/v1/draft-forge/evaluate",
        json={
            "next_role": "TOP",
            "opponent_frame": {
                "mode": "WORKSPACE_SCOUTING",
                "workspace_id": ws_id,
                "scouting_team_id": "team-ember",
            },
        },
    )
    assert forge_bound.status_code == 200, forge_bound.text
    assert forge_bound.json()["workspace_range"]["serving_admission"] == "MODEL_NOT_ADMITTED"

    # 2. Playbook Blueprint send-to-workspace -> PROPOSED, activation=None
    bp = client.post(
        "/v1/playbooks/blueprints",
        json={
            "scope": "TEAM",
            "title": "Pine Front-to-Back Core",
            "patch_id": "27.01",
            "ally_slots": [
                {"role": "TOP", "champion_id": CHAMPIONS[0]},
                {"role": "MIDDLE", "champion_id": CHAMPIONS[2]},
            ],
            "win_condition": "Control first two dragons around mid wave priority.",
            "fallback_plan": "Trade cross-map Void Grubs when mid lacks prio.",
        },
    )
    assert bp.status_code == 201, bp.text
    bp_id = bp.json()["blueprint_id"]
    sent = client.post(
        f"/v1/playbooks/blueprints/{bp_id}/send-to-workspace",
        json={"expected_version": 1, "workspace_id": ws_id},
    )
    assert sent.status_code == 200, sent.text
    sent_ws = sent.json()["workspace"]
    assert sent_ws["plan"]["lifecycle"] == "PROPOSED"
    assert sent_ws["plan"]["activation"] is None
    assert sent_ws["series"]["origin"] == "MANUAL"

    # 3. Draft Range on MANUAL workspace -> 200, MODEL_NOT_ADMITTED, M01 ABSTAIN
    dr = client.get(f"{ws}/draft-range")
    assert dr.status_code == 200, dr.text
    dr_data = dr.json()
    assert dr_data["serving_admission"] == "MODEL_NOT_ADMITTED"
    assert dr_data["m01_map_win"]["status"] == "ABSTAIN"
    assert dr_data["m01_map_win"]["estimate"] is None

    # 4. Plan Monitor on MANUAL workspace -> 200, MANUAL_NO_TELEMETRY, M08 ABSTAIN, SCRIM_FEED_NOT_PROVISIONED
    mon = client.get(f"{ws}/monitor")
    assert mon.status_code == 200, mon.text
    mon_data = mon.json()
    assert mon_data["source_mode"] == "MANUAL_NO_TELEMETRY"
    assert mon_data["synthetic"] is False
    assert mon_data["m08_dynamic_win"]["reason_code"] == "M08_MODEL_NOT_ADMITTED"
    assert mon_data["scrim_admission_status"] == "SCRIM_FEED_NOT_PROVISIONED"

    # 5. Strategic Agent on MANUAL workspace -> 200, ClaimVerifier active, zero fabricated win probabilities
    ask_draft = client.post(
        f"{ws}/agent/ask",
        json={
            "schema_version": "1.0",
            "context_ref": sent_ws["context_ref"],
            "expected_state_version": sent_ws["context"]["state_version"],
            "question": "Compare our draft branches and remaining Fearless pool.",
            "focus": "DRAFT_BRANCH",
        },
    )
    assert ask_draft.status_code == 200, ask_draft.text
    ans = ask_draft.json()
    assert ans["serving_admission"] == "MODEL_NOT_ADMITTED"
    assert ans["verification"]["passed"] is True

    ask_win = client.post(
        f"{ws}/agent/ask",
        json={
            "schema_version": "1.0",
            "context_ref": sent_ws["context_ref"],
            "expected_state_version": sent_ws["context"]["state_version"],
            "question": "What is our exact win probability to win this map?",
        },
    )
    assert ask_win.status_code == 200, ask_win.text
    assert ask_win.json()["status"] == "ABSTAIN_UNSUPPORTED"
    assert "MODEL_NOT_ADMITTED" in ask_win.json()["abstain_reason_codes"]

    # 6. Legacy PRINT_HTML export uses Visual System v1.1 palette/typography
    legacy_html = client.post(
        f"{ws}/export",
        json={"format": "PRINT_HTML", "scope": "FULL_BRIEF", "include_monitor": False},
    )
    assert legacy_html.status_code == 200, legacy_html.text
    html_text = legacy_html.json()["content"]
    assert "Plus Jakarta Sans" in html_text
    assert "#0A2458" in html_text
    assert "#0088CC" in html_text
    assert "Inter,sans-serif" not in html_text
    assert "Poppins" not in html_text
    assert "#0B1726" not in html_text
    assert "#006A92" not in html_text


def test_rbac_coach_authority_and_team_isolation_accounts_mode(postgres):
    """Test 3b: ACCOUNTS_OIDC_EMAIL RBAC, Coach authority gates, and cross-team isolation."""
    app = create_app(postgres.get_uri(), accounts_auth={"session_secret": secrets.token_hex(32)})

    def _register_and_assign(email: str, team_id: str, role: str) -> TestClient:
        c = TestClient(app)
        reg = c.post("/v1/auth/register", json={"email": email, "password": "strong password 1234", "display_name": email.split("@")[0]})
        assert reg.status_code == 201, reg.text
        user_id = reg.json()["user_id"]
        with app.state.store.connect() as db:
            db.execute(
                "INSERT INTO rift_team_memberships(team_id, user_id, role, status) VALUES (%s,%s,%s,'ACTIVE')",
                (team_id, user_id, role),
            )
        sw = c.post("/v1/auth/team-switch", json={"team_id": team_id})
        assert sw.status_code == 200, sw.text
        return c

    with TestClient(app):
        coach_a = _register_and_assign("coach-a@pine.gg", "team-pine", "COACH")
        analyst_a = _register_and_assign("analyst-a@pine.gg", "team-pine", "ANALYST")
        viewer_a = _register_and_assign("viewer-a@pine.gg", "team-pine", "VIEWER")
        coach_b = _register_and_assign("coach-b@rival.gg", "team-rival", "COACH")

        state = _create_manual_bo3(analyst_a, champion_pool=CHAMPIONS)
        ws = f"/v1/workspaces/{state['workspace_id']}"

        # Analyst blocked on lineup patch
        assert analyst_a.patch(f"{ws}/maps/1/lineup", json=command(state, substitutions={"TOP": "P06"})).status_code == 403
        # Coach completes draft, locks, activates
        state = _activate(
            coach_a,
            _lock(coach_a, _fill_manual_draft(coach_a, state, preferred_own_picks=CHAMPIONS[:5])),
        )
        # Analyst can write note + STAFF_ONLY task, cannot set PLAYER_VISIBLE
        state = post(analyst_a, f"{ws}/maps/1/notes", command(state, text="Accounts analyst note"))
        state = post(
            analyst_a,
            f"{ws}/maps/1/tasks",
            command(state, role="TOP", phase="04:00", trigger="Wave check", fallback="Hold freeze", audience="STAFF_ONLY"),
        )
        assert analyst_a.post(
            f"{ws}/maps/1/tasks",
            json=command(state, role="MIDDLE", phase="05:00", trigger="Roam", fallback="Stay mid", audience="PLAYER_VISIBLE"),
        ).status_code == 403

        # Coach sets PLAYER_VISIBLE & issues brief
        state = post(
            coach_a,
            f"{ws}/maps/1/tasks",
            command(state, role="MIDDLE", phase="05:00", trigger="Roam bot", fallback="Stay mid", audience="PLAYER_VISIBLE"),
        )
        state = post(coach_a, f"{ws}/maps/1/brief/issue", command(state))

        # Viewer reads player brief, blocked on staff brief; rival blocked on both
        assert viewer_a.get(f"{ws}/maps/1/brief/export", params={"audience": "player", "format": "md"}).status_code == 200
        assert viewer_a.get(f"{ws}/maps/1/brief/export", params={"audience": "staff", "format": "md"}).status_code == 403
        assert coach_b.get(f"{ws}/maps/1/brief/export", params={"audience": "player", "format": "md"}).status_code == 403
        assert coach_b.post(f"{ws}/maps/1/result", json=command(state, winner_team_id="team-pine")).status_code == 403


def test_optimistic_concurrency_notes_update_and_synthetic_result_gate(client):
    """Verify 409 concurrency, assessment staleness, note updates, fail-closed task audience, and synthetic outcome gate."""
    state = _create_manual_bo3(client, champion_pool=CHAMPIONS)
    ws = f"/v1/workspaces/{state['workspace_id']}"

    # Assess before lineup substitution -> PATCH lineup marks branch readiness.stale=True & assessment_stale=True
    assessed = post(
        client,
        f"{ws}/assessment",
        command(
            state,
            operation="ASSESS",
            intent={
                "objective": "Control early grubs around top priority.",
                "win_condition": "Secure first two objectives cleanly.",
                "priority": "Top push before 05:30.",
                "fallback": "Concede grubs and push bot tower.",
                "required_pick": CHAMPIONS[0],
                "flexible_pick": CHAMPIONS[25],
                "pick_order": "FIRST",
                "window": "MANUAL",
            },
        ),
    )
    patched = client.patch(f"{ws}/maps/1/lineup", json=command(assessed, substitutions={"TOP": "P06"}))
    assert patched.status_code == 200, patched.text
    state = patched.json()
    assert state["assessment"]["assessment_stale"] is True
    assert all(b["readiness"]["stale"] is True for b in state["assessment"]["branches"])

    # Stale version rejected 409 on PATCH /lineup and POST /notes
    assert client.patch(f"{ws}/maps/1/lineup", json=command(assessed, substitutions={"TOP": "P01"})).status_code == 409
    assert client.post(f"{ws}/maps/1/notes", json=command(assessed, text="stale")).status_code == 409

    # Re-assessing after substitution clears readiness.stale so the locked plan can be activated cleanly
    state = post(
        client,
        f"{ws}/assessment",
        command(
            state,
            operation="ASSESS",
            intent={
                "objective": "Control early grubs around top priority.",
                "win_condition": "Secure first two objectives cleanly.",
                "priority": "Top push before 05:30.",
                "fallback": "Concede grubs and push bot tower.",
                "required_pick": CHAMPIONS[25],
                "flexible_pick": CHAMPIONS[30],
                "pick_order": "FIRST",
                "window": "MANUAL",
            },
        ),
    )
    assert all(b["readiness"]["stale"] is False for b in state["assessment"]["branches"])

    # Create note then update same note_id & toggle carry_to_next
    state = post(client, f"{ws}/maps/1/notes", command(state, text="Initial map note", carry_to_next=False))
    nid = state["map_notes"][0]["note_id"]
    state = post(client, f"{ws}/maps/1/notes", command(state, note_id=nid, text="Revised map note", carry_to_next=True))
    assert len(state["map_notes"]) == 1
    assert state["map_notes"][0]["text"] == "Revised map note"
    assert state["map_notes"][0]["carry_to_next"] is True

    # Lock draft -> issue brief BEFORE activation must fail 422; RoleTask without audience defaults to STAFF_ONLY
    state = _lock(client, _fill_manual_draft(client, state, preferred_own_picks=[CHAMPIONS[25], *CHAMPIONS[1:5]]))
    assert client.post(f"{ws}/maps/1/brief/issue", json=command(state)).status_code == 422

    # Adding a task with omitted audience during PLAN defaults fail-closed to STAFF_ONLY and still allows activation
    stale_pre_task = state
    state = post(
        client,
        f"{ws}/maps/1/tasks",
        command(state, role="SUPPORT", phase="04:00", trigger="Sweep tribrush", fallback="Hold lane"),
    )
    assert state["plan"]["role_tasks"][0]["audience"] == "STAFF_ONLY"
    assert client.post(
        f"{ws}/maps/1/tasks",
        json=command(stale_pre_task, role="TOP", phase="04:00", trigger="x", fallback="y"),
    ).status_code == 409
    state = _activate(client, state)
    assert client.post(f"{ws}/maps/1/brief/issue", json=command(stale_pre_task)).status_code == 409
    assert client.post(f"{ws}/maps/1/result", json=command(stale_pre_task, winner_team_id="team-pine")).status_code == 409

    # Synthetic workspace: notes work, and /result respects outcome_available in replay
    syn_resp = client.post("/v1/workspaces", json={"schema_version": "1.0", "idempotency_key": uuid4().hex})
    assert syn_resp.status_code == 201
    syn = syn_resp.json()
    syn_ws = f"/v1/workspaces/{syn['workspace_id']}"
    syn = post(client, f"{syn_ws}/maps/1/notes", command(syn, text="Synthetic replay note", source="MONITOR", game_ms=300000))
    assert len(syn["map_notes"]) == 1

    # Draft, lock, activate into synthetic replay (cursor=0, outcome_available=False)
    syn = _activate(client, _lock(client, _fill_manual_draft(client, syn)))
    assert syn["replay"]["outcome_available"] is False
    early_res = client.post(f"{syn_ws}/maps/1/result", json=command(syn, winner_team_id="team-aurora"))
    assert early_res.status_code == 422

    # Seek to disclosed end -> /result succeeds
    syn = post(
        client,
        f"/v1/replay/sessions/{syn['replay']['session_id']}/commands",
        command(syn, command="seek", cursor_game_ms=1_201_000),
    )
    assert syn["replay"]["outcome_available"] is True
    syn = post(client, f"{syn_ws}/maps/1/result", command(syn, winner_team_id="team-aurora"))
    assert syn["stage"] == "REVIEW"


def test_manual_patch_27_01_draft_range_regime_withheld_when_reset_active(postgres, tmp_path):
    """Manual patch 27.01 workspace honestly returns REGIME_WITHHELD when 27.01 reset is active."""
    from rift_oracle.ops_runner import OpsRunner

    runner = OpsRunner(tmp_path / "ops")
    runner.patch_analyzer.register_snapshot(build="27.01.1", observed_at_utc="2027-01-07T00:00:00Z", champions={})
    with TestClient(create_app(postgres.get_uri(), ops_runner=runner)) as client:
        state = _create_manual_bo3(client, with_roster=False)
        dr = client.get(f"/v1/workspaces/{state['workspace_id']}/draft-range")
        assert dr.status_code == 200, dr.text
        data = dr.json()
        assert data["status"] == "REGIME_WITHHELD"
        assert data["regime_admission_status"] == "MODEL_NOT_ADMITTED_NEW_REGIME"
        assert data["candidates"] == []
        assert data["serving_admission"] == "MODEL_NOT_ADMITTED"
        assert data["m01_map_win"]["estimate"] is None


def test_wf119_f5_analyst_cannot_unrevoke_staff_task_and_review_blocks_brief_issue(postgres):
    """WF-119 F5: Analyst cannot un-revoke Coach-revoked STAFF_ONLY task; REVIEW/review_adaptation blocks brief.issue."""
    from test_stage05_plan_monitor import _advance_to_replay, _advance_to_review

    # 1. Coach revokes STAFF_ONLY task -> Analyst attempting to clear revoked_at gets 403 FORBIDDEN_ROLE.
    tokens = _ephemeral_tokens()
    with TestClient(create_app(postgres.get_uri(), staff_auth=_shared_config(tokens))) as client:
        coach_a = _bearer(tokens["coach_a"])
        analyst_a = _bearer(tokens["analyst_a"])
        state = _create_manual_bo3(client, headers=coach_a, champion_pool=CHAMPIONS)
        ws = f"/v1/workspaces/{state['workspace_id']}"
        state = _activate(
            client,
            _lock(client, _fill_manual_draft(client, state, headers=coach_a, preferred_own_picks=CHAMPIONS[:5]), headers=coach_a),
            headers=coach_a,
        )
        state = post(
            client,
            f"{ws}/maps/1/tasks",
            command(state, task_id="task-staff-rev", role="JUNGLE", phase="04:00", trigger="Track path", fallback="Drop camp", audience="STAFF_ONLY"),
            headers=analyst_a,
        )
        state = post(
            client,
            f"{ws}/maps/1/tasks",
            command(state, task_id="task-staff-rev", role="JUNGLE", phase="04:00", trigger="Track path", fallback="Drop camp", audience="STAFF_ONLY", revoke=True),
            headers=coach_a,
        )
        revoked_task = next(t for t in state["plan"]["role_tasks"] if t["task_id"] == "task-staff-rev")
        assert revoked_task["revoked_at"] is not None

        unrevoke_attempt = client.post(
            f"{ws}/maps/1/tasks",
            headers=analyst_a,
            json=command(state, task_id="task-staff-rev", role="JUNGLE", phase="04:00", trigger="Track path", fallback="Drop camp", audience="STAFF_ONLY", revoke=False),
        )
        assert unrevoke_attempt.status_code == 403
        assert unrevoke_attempt.json()["error"]["code"] == "FORBIDDEN_ROLE"
        reloaded = client.get(f"{ws}/snapshot", headers=coach_a).json()
        still_revoked = next(t for t in reloaded["plan"]["role_tasks"] if t["task_id"] == "task-staff-rev")
        assert still_revoked["revoked_at"] == revoked_task["revoked_at"]

    # 2. During Map 1 REVIEW with activated Map 2 review_adaptation, brief.issue fails 422 ILLEGAL_ACTION.
    with TestClient(create_app(postgres.get_uri())) as local_client:
        review = _advance_to_review(local_client, _advance_to_replay(local_client))
        ws = f"/v1/workspaces/{review['workspace_id']}"
        assert review["stage"] == "REVIEW"
        r_plain = local_client.post(f"{ws}/maps/1/brief/issue", json=command(review))
        assert r_plain.status_code == 422 and r_plain.json()["error"]["code"] == "ILLEGAL_ACTION"

        mark = local_client.get(f"{ws}/monitor").json()["marks"][-1]
        adapted = post(
            local_client,
            f"{ws}/review/adapt",
            command(
                review,
                mark_id=mark["mark_id"],
                alternative_id=mark["adaptation_alternatives"][0]["alternative_id"],
                coach_note="Adapt for Map 2 river setup",
            ),
        )
        activated_adapt = _activate(local_client, adapted)
        assert activated_adapt["stage"] == "REVIEW"
        assert activated_adapt["review_adaptation"]["status"] == "ACTIVATED"
        r_adapt = local_client.post(f"{ws}/maps/1/brief/issue", json=command(activated_adapt))
        assert r_adapt.status_code == 422 and r_adapt.json()["error"]["code"] == "ILLEGAL_ACTION"


def test_wf119_f7_stop_prefix_punctuation_dedup_in_brief_exports(client):
    """WF-119 F7: 'Stop:Stop: ...', 'Stop. Stop ...', and 'Stop. ...' never duplicate Stop in brief exports."""
    state = _create_manual_bo3(client, with_roster=False)
    ws = f"/v1/workspaces/{state['workspace_id']}"
    state = _activate(client, _lock(client, _fill_manual_draft(client, state)))

    for role, fallback in (
        ("TOP", "Stop:Stop: give dragon"),
        ("JUNGLE", "Stop. Stop giving dragon"),
        ("MIDDLE", "Stop. Concede mid prio"),
    ):
        state = post(
            client,
            f"{ws}/maps/1/tasks",
            command(state, role=role, phase="06:00", trigger=f"{role} trigger", fallback=fallback, audience="PLAYER_VISIBLE"),
        )
    state = post(client, f"{ws}/maps/1/brief/issue", command(state))

    for audience in ("staff", "player"):
        for fmt in ("md", "html", "chat"):
            content = client.get(f"{ws}/maps/1/brief/export", params={"audience": audience, "format": fmt}).json()["content"]
            lowered = content.lower()
            assert "stop: stop" not in lowered, content
            assert "stop:stop" not in lowered, content
            assert "stop. stop" not in lowered, content
            assert "stop stop" not in lowered, content
            assert "Stop give dragon" in content
            assert "Stop giving dragon" in content
            assert "Stop. Concede mid prio" in content


def _cloud9_practice(client):
    setup = {
        "home_team_id": "team-cloud9", "home_team_name": "Cloud9",
        "away_team_id": "team-flyquest", "away_team_name": "FlyQuest",
        "series_format": "BO5", "ruleset_id": "fearless-bo5-v1",
        "patch_id": "26.17", "staff_team_id": "team-cloud9",
    }
    request = {"origin": "MANUAL", "schema_version": "1.0", "idempotency_key": uuid4().hex,
               "manual_setup": setup, "fixture_id": "practice-cloud9-g2"}
    result = client.post("/v1/workspaces", json=request)
    assert result.status_code == 201, result.text
    state = result.json()
    assert client.post("/v1/workspaces", json=request).json() == state
    return state


def test_cloud9_practice_and_audited_undo(client):
    state = _cloud9_practice(client)
    assert state["series"]["game_no"] == 2
    assert state["series"]["teams"][1]["score"] == 1
    assert state["carried_notes"][0]["game_ms"] == 320_000
    assert state["plan"]["lifecycle"] == "PROPOSED"
    assert sum(not c["available"] for c in state["draft"]["pool"]) == 10
    root = f"/v1/drafts/{state['draft']['draft_id']}"
    def undo(s):
        return client.post(root + "/undo", json=command(s, expected_draft_version=s["draft"]["draft_version"]))
    assert undo(state).status_code >= 400
    action = {**state["draft"]["next_action"], "champion_id": "Rumble"}
    first = client.post(root + "/actions", json=command(state, expected_draft_version=0, action=action)).json()
    assert undo(state).status_code == 409
    corrected = undo(first).json()
    assert corrected["draft"]["actions"] == []
    assert corrected["draft"]["draft_version"] == 2
    assert corrected["draft"]["pool"] == state["draft"]["pool"]
    request = command(corrected, expected_draft_version=2)
    preview = client.post(root + "/preview-practice", json=request)
    assert preview.status_code == 200, preview.text
    assert not client.get(f"/v1/workspaces/{state['workspace_id']}/snapshot").json()["draft"]["actions"]
    filled = client.post(root + "/apply-practice", json=request).json()
    assert filled["draft"]["actions"] == preview.json()["actions"]
    assert filled["workspace_id"] != corrected["workspace_id"]
    assert filled["series"]["practice_source_id"] == corrected["workspace_id"]
    assert filled["plan"] is None and not filled["briefs"]
    assert filled["carried_notes"] == corrected["carried_notes"]
    assert client.post(root + "/apply-practice", json=request).json() == filled
    assert client.get(f"/v1/workspaces/{state['workspace_id']}/snapshot").json() == corrected
    assert client.post(root + "/apply-practice", json=command(first, expected_draft_version=1)).status_code == 409
    assert len(filled["draft"]["actions"]) == 20
    root = f"/v1/drafts/{filled['draft']['draft_id']}"
    locked = _lock(client, filled)
    assert undo(locked).status_code >= 400


def test_draft_reset_preserves_earlier_map_and_ledger(client, postgres):
    initial = _cloud9_practice(client)
    root = f"/v1/drafts/{initial['draft']['draft_id']}"
    filled = _fill_manual_draft(client, initial)
    body = command(filled, expected_draft_version=filled["draft"]["draft_version"])
    reset = post(client, root + "/reset", body)
    assert reset["draft"]["actions"] == []
    assert reset["draft"]["next_action"] == initial["draft"]["next_action"]
    assert reset["draft"]["draft_version"] == filled["draft"]["draft_version"] + 1
    assert reset["context"]["state_version"] == filled["context"]["state_version"] + 1
    assert reset["series"] == initial["series"]
    assert reset["carried_notes"] == initial["carried_notes"]
    assert reset["draft"]["pool"] == initial["draft"]["pool"]
    assert sum(not c["available"] for c in reset["draft"]["pool"]) == 10
    assert post(client, root + "/reset", body) == reset

    with psycopg.connect(postgres.get_uri()) as db:
        rows = db.execute(
            "SELECT operation, snapshot, actor_role FROM rift_decision_ledger "
            "WHERE workspace_id=%s ORDER BY sequence", (initial["workspace_id"],),
        ).fetchall()
    assert [op for op, _, _ in rows[-21:]] == ["draft.action"] * 20 + ["draft.reset"]
    assert rows[-2][1]["draft"]["actions"] == filled["draft"]["actions"]
    assert rows[-1][1]["draft"]["actions"] == []
    assert rows[-1][2] == "COACH"


@pytest.mark.parametrize("role", ["analyst_a", "viewer_a", "coach_a"])
def test_draft_reset_authority(postgres, role):
    tokens = _ephemeral_tokens()
    with TestClient(create_app(postgres.get_uri(), staff_auth=_shared_config(tokens))) as client:
        coach = _bearer(tokens["coach_a"])
        state = _create_manual_bo3(client, headers=coach, champion_pool=CHAMPIONS)
        root = f"/v1/drafts/{state['draft']['draft_id']}"
        action = {**state["draft"]["next_action"], "champion_id": CHAMPIONS[0]}
        state = post(client, root + "/actions", command(state, expected_draft_version=0, action=action), headers=coach)
        response = client.post(root + "/reset", headers=_bearer(tokens[role]), json=command(state, expected_draft_version=1))
        if role == "coach_a":
            assert response.status_code == 200 and response.json()["draft"]["actions"] == []
        else:
            assert response.status_code == 403 and response.json()["error"]["code"] == "FORBIDDEN_ROLE"
            assert client.get(f"/v1/workspaces/{state['workspace_id']}/snapshot", headers=coach).json() == state


@pytest.mark.parametrize("case", ["empty", "locked", "synthetic", "stale"])
def test_draft_reset_rejects_invalid_state(client, case):
    state = create(client) if case == "synthetic" else _create_manual_bo3(client, champion_pool=CHAMPIONS)
    if case != "empty":
        state = _fill_manual_draft(client, state)
    if case == "locked":
        state = _lock(client, state)
    draft = state["draft"]
    version = draft["draft_version"] - 1 if case == "stale" else draft["draft_version"]
    response = client.post(f"/v1/drafts/{draft['draft_id']}/reset", json=command(state, expected_draft_version=version))
    expected = (409, "VERSION_CONFLICT") if case == "stale" else (400, "ILLEGAL_ACTION")
    assert (response.status_code, response.json()["error"]["code"]) == expected
    assert client.get(f"/v1/workspaces/{state['workspace_id']}/snapshot").json() == state
