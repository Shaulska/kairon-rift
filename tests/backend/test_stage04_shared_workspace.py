"""Stage 4 acceptance tests: shared staff auth, team/role isolation, actor lineage, and concurrency."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import secrets
from threading import Barrier
from uuid import uuid4

from fastapi.testclient import TestClient
import psycopg
import pytest

from rift_oracle.app import create_app
from rift_oracle.auth import StaffAuthenticator, hash_token, resolve_authenticator


def _ephemeral_tokens() -> dict[str, str]:
    return {
        "coach_a": secrets.token_urlsafe(24),
        "coach_a2": secrets.token_urlsafe(24),
        "analyst_a": secrets.token_urlsafe(24),
        "viewer_a": secrets.token_urlsafe(24),
        "coach_b": secrets.token_urlsafe(24),
        "session_secret": secrets.token_hex(32),
    }


def _shared_config(tokens: dict[str, str], **extra: object) -> dict[str, object]:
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
                "actor_id": "coach-a-2",
                "display_name": "Marek (Assistant Coach)",
                "team_id": "team-aurora",
                "role": "COACH",
                "token_sha256": hash_token(tokens["coach_a2"]),
            },
            {
                "actor_id": "analyst-a-1",
                "display_name": "Nora (Lead Analyst)",
                "team_id": "team-aurora",
                "role": "ANALYST",
                "token": tokens["analyst_a"],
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
        **extra,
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


def _create_workspace(client: TestClient, headers: dict[str, str] | None = None) -> dict:
    resp = client.post(
        "/v1/workspaces",
        json={"schema_version": "1.0", "idempotency_key": uuid4().hex},
        headers=headers or {},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _fill_draft(client: TestClient, snapshot: dict, headers: dict[str, str]) -> dict:
    while snapshot["draft"]["next_action"] is not None:
        nxt = snapshot["draft"]["next_action"]
        champ = next(item for item in snapshot["draft"]["pool"] if item["available"])
        resp = client.post(
            f"/v1/drafts/{snapshot['draft']['draft_id']}/actions",
            json=_cmd(
                snapshot,
                expected_draft_version=snapshot["draft"]["draft_version"],
                action={**nxt, "champion_id": champ["champion_id"]},
            ),
            headers=headers,
        )
        assert resp.status_code == 200, resp.text
        snapshot = resp.json()
    return snapshot


@pytest.fixture
def pg_dsn(postgres) -> str:
    return postgres.get_uri()


def test_auth_config_fails_closed_on_invalid_inputs() -> None:
    good_token = secrets.token_urlsafe(24)
    base_account = {
        "actor_id": "coach-1",
        "display_name": "Coach",
        "team_id": "team-a",
        "role": "COACH",
        "token": good_token,
    }

    with pytest.raises(ValueError, match="non-empty"):
        StaffAuthenticator.from_dict({"accounts": []})

    with pytest.raises(ValueError, match="at least 16"):
        StaffAuthenticator.from_dict({"accounts": [{**base_account, "token": "short"}]})

    with pytest.raises(ValueError, match="Duplicate staff credentials"):
        StaffAuthenticator.from_dict({
            "accounts": [
                base_account,
                {**base_account, "actor_id": "coach-2", "token_sha256": hash_token(good_token), "token": None},
            ]
        })

    with pytest.raises(ValueError, match="Duplicate actor_id"):
        StaffAuthenticator.from_dict({
            "accounts": [
                base_account,
                {**base_account, "token": secrets.token_urlsafe(24)},
            ]
        })

    with pytest.raises(ValueError, match="invalid role"):
        StaffAuthenticator.from_dict({"accounts": [{**base_account, "role": "ADMIN"}]})

    with pytest.raises(ValueError, match="wildcards"):
        StaffAuthenticator.from_dict({"accounts": [base_account], "allowed_hosts": ["*"]})

    with pytest.raises(ValueError, match="wildcards"):
        StaffAuthenticator.from_dict({"accounts": [base_account], "allowed_origins": ["https://*.example.com"]})

    with pytest.raises(ValueError, match="session_secret"):
        StaffAuthenticator.from_dict({"accounts": [base_account], "session_secret": "too-short"})

    with pytest.raises(ValueError, match="exactly one"):
        StaffAuthenticator.from_dict({
            "accounts": [{**base_account, "token_sha256": hash_token(good_token)}]
        })

    assert resolve_authenticator(None).mode == "LOCAL_LOOPBACK"


def _err_code(resp) -> str:
    return resp.json()["error"]["code"]


def _intent(snapshot: dict, objective: str = "Control first dragon") -> dict[str, object]:
    avail = [item["champion_id"] for item in snapshot["draft"]["pool"] if item["available"]]
    return {
        "objective": objective,
        "win_condition": "Secure mid priority before river entry",
        "priority": "Protect first rotation mid-jungle",
        "fallback": "Trade opposite quadrant if mid loses push",
        "required_pick": avail[0],
        "flexible_pick": avail[1],
        "pick_order": "FIRST",
        "window": "RIVER_09",
    }


def _scouting_finding() -> dict[str, object]:
    return {
        "finding_id": "sc-stage04-1",
        "team_id": "team-ember",
        "team_name": "Ember",
        "as_of": "2026-12-06T00:00:00Z",
        "cutoff": "2026-12-05T00:00:00Z",
        "axis": "ROLE_POOL_BLIND",
        "evidence_basis": "OBSERVED_OBJECTIVE",
        "visibility": "OBSERVER_OBJECTIVE",
        "source_mode": "SYNTHETIC_FIXTURE",
        "summary": "Observed in synthetic rehearsal check.",
        "target_assumption": "Ember favors mid control",
        "decision_effect": "CONFIRMS",
        "denominator": 6,
    }


def test_local_loopback_mode_preserves_single_user_behavior(pg_dsn: str) -> None:
    app = create_app(pg_dsn)
    with TestClient(app) as client:
        me = client.get("/v1/auth/me")
        assert me.status_code == 200
        assert me.headers["cache-control"] == "no-store"
        body = me.json()
        assert body["auth_mode"] == "LOCAL_LOOPBACK"
        assert body["authenticated"] is True
        assert body["principal"]["actor_id"] == "local-coach"
        assert body["principal"]["role"] == "COACH"
        assert body["principal"]["team_id"] is None
        assert "plan.activate" in body["allowed_operations"]

        # Shared session endpoint is not enabled in local loopback mode.
        denied = client.post("/v1/auth/session", json={"token": secrets.token_urlsafe(24)})
        assert denied.status_code == 403
        assert _err_code(denied) == "POLICY_DENIED"

        # Workspace created with NULL owner_team_id and local-coach ledger attribution.
        snap = _create_workspace(client)
        with psycopg.connect(pg_dsn) as conn:
            row = conn.execute(
                "SELECT owner_team_id FROM rift_workspaces WHERE workspace_id = %s",
                (snap["workspace_id"],),
            ).fetchone()
            assert row == (None,)
            ledger = conn.execute(
                "SELECT actor_id, actor_role FROM rift_decision_ledger WHERE workspace_id = %s ORDER BY sequence",
                (snap["workspace_id"],),
            ).fetchall()
            assert ledger == [("local-coach", "COACH")]


def test_shared_auth_bearer_cookie_and_host_origin_guards(pg_dsn: str) -> None:
    tokens = _ephemeral_tokens()
    cfg = _shared_config(
        tokens,
        allowed_hosts=["staff.kairon.local", "testserver"],
        allowed_origins=["https://staff.kairon.local"],
    )
    app = create_app(pg_dsn, staff_auth=cfg)
    with TestClient(app) as client:
        # Unauthenticated /v1/auth/me reports unauthenticated, never echoes secrets.
        me = client.get("/v1/auth/me")
        assert me.status_code == 200
        assert me.headers["cache-control"] == "no-store"
        assert me.json()["auth_mode"] == "SHARED_STAFF"
        assert me.json()["authenticated"] is False
        assert me.json()["principal"] is None
        assert me.json()["allowed_operations"] == []

        # Unauthenticated protected API route fails with 401 UNAUTHENTICATED.
        unauth = client.post("/v1/workspaces", json={"schema_version": "1.0", "idempotency_key": uuid4().hex})
        assert unauth.status_code == 401
        assert _err_code(unauth) == "UNAUTHENTICATED"

        # Wrong token fails 401 and never echoes token.
        bad_token = secrets.token_urlsafe(24)
        bad_login = client.post("/v1/auth/session", json={"token": bad_token})
        assert bad_login.status_code == 401
        assert bad_token not in bad_login.text

        # Cookie login sets HttpOnly SameSite=Lax cookie and never echoes token.
        login = client.post("/v1/auth/session", json={"token": tokens["coach_a"]})
        assert login.status_code == 200, login.text
        assert login.headers["cache-control"] == "no-store"
        assert tokens["coach_a"] not in login.text
        set_cookie = login.headers.get("set-cookie", "").lower()
        assert "kairon_staff_session=" in set_cookie
        assert "httponly" in set_cookie
        assert "samesite=lax" in set_cookie
        assert login.json()["authenticated"] is True
        assert login.json()["principal"]["actor_id"] == "coach-a-1"

        # Cookie works automatically on subsequent requests.
        me_cookie = client.get("/v1/auth/me")
        assert me_cookie.status_code == 200
        assert me_cookie.json()["authenticated"] is True
        assert me_cookie.json()["principal"]["team_id"] == "team-aurora"

        # Explicit invalid Bearer must NOT silently fall back to the valid cookie.
        bad_bearer = client.get("/v1/auth/me", headers=_bearer(bad_token))
        assert bad_bearer.status_code == 200
        assert bad_bearer.json()["authenticated"] is False
        bad_ws = client.post(
            "/v1/workspaces",
            json={"schema_version": "1.0", "idempotency_key": uuid4().hex},
            headers=_bearer(bad_token),
        )
        assert bad_ws.status_code == 401

        # Allowed host/origin pass; disallowed host/origin fail closed with 403.
        ok_origin = client.get(
            "/v1/auth/me",
            headers={"Host": "staff.kairon.local", "Origin": "https://staff.kairon.local"},
        )
        assert ok_origin.status_code == 200
        evil_host = client.get("/v1/auth/me", headers={"Host": "evil.example.com"})
        assert evil_host.status_code == 403
        assert _err_code(evil_host) == "POLICY_DENIED"
        evil_origin = client.get(
            "/v1/auth/me",
            headers={"Host": "staff.kairon.local", "Origin": "https://evil.example.com"},
        )
        assert evil_origin.status_code == 403
        assert _err_code(evil_origin) == "POLICY_DENIED"

        # Logout clears cookie and returns unauthenticated status.
        logout = client.post("/v1/auth/logout")
        assert logout.status_code == 200
        assert logout.headers["cache-control"] == "no-store"
        assert logout.json()["authenticated"] is False
        after_logout = client.get("/v1/auth/me")
        assert after_logout.json()["authenticated"] is False

        # Bearer token works via sha256-only account too.
        me_bearer = client.get("/v1/auth/me", headers=_bearer(tokens["coach_a2"]))
        assert me_bearer.status_code == 200
        assert me_bearer.json()["principal"]["actor_id"] == "coach-a-2"


def test_team_isolation_and_role_authorization_across_every_workspace_route(pg_dsn: str) -> None:
    tokens = _ephemeral_tokens()
    app = create_app(pg_dsn, staff_auth=_shared_config(tokens))
    h_coach_a = _bearer(tokens["coach_a"])
    h_analyst_a = _bearer(tokens["analyst_a"])
    h_viewer_a = _bearer(tokens["viewer_a"])
    h_coach_b = _bearer(tokens["coach_b"])

    with TestClient(app) as client:
        # VIEWER cannot create a workspace.
        viewer_create = client.post(
            "/v1/workspaces",
            json={"schema_version": "1.0", "idempotency_key": uuid4().hex},
            headers=h_viewer_a,
        )
        assert viewer_create.status_code == 403
        assert _err_code(viewer_create) == "FORBIDDEN_ROLE"

        # ANALYST can create a team-scoped workspace.
        snap = _create_workspace(client, h_analyst_a)
        ws_id = snap["workspace_id"]
        draft_id = snap["draft"]["draft_id"]
        ctx_id = snap["context_ref"]["immutable_context_id"]

        # Cache-Control: no-store enforced on sensitive routes.
        snap_resp = client.get(f"/v1/workspaces/{ws_id}/snapshot", headers=h_viewer_a)
        assert snap_resp.status_code == 200
        assert snap_resp.headers["cache-control"] == "no-store"

        dr_resp = client.get(f"/v1/workspaces/{ws_id}/draft-range", headers=h_viewer_a)
        assert dr_resp.status_code == 200
        assert dr_resp.headers["cache-control"] == "no-store"

        # ANALYST can validate draft and run ASSESS / ATTACH_SCOUTING.
        next_act = snap["draft"]["next_action"]
        first_champ = next(item["champion_id"] for item in snap["draft"]["pool"] if item["available"])
        val_ok = client.post(
            "/v1/drafts/validate",
            json={
                "schema_version": "1.0",
                "workspace_id": ws_id,
                "context_ref": snap["context_ref"],
                "expected_state_version": snap["context"]["state_version"],
                "expected_draft_version": snap["draft"]["draft_version"],
                "idempotency_key": uuid4().hex,
                "action": {**next_act, "champion_id": first_champ},
            },
            headers=h_analyst_a,
        )
        assert val_ok.status_code == 200, val_ok.text

        # VIEWER cannot validate draft.
        val_viewer = client.post(
            "/v1/drafts/validate",
            json={
                "schema_version": "1.0",
                "workspace_id": ws_id,
                "context_ref": snap["context_ref"],
                "expected_state_version": snap["context"]["state_version"],
                "expected_draft_version": snap["draft"]["draft_version"],
                "idempotency_key": uuid4().hex,
                "action": {**next_act, "champion_id": first_champ},
            },
            headers=h_viewer_a,
        )
        assert val_viewer.status_code == 403
        assert _err_code(val_viewer) == "FORBIDDEN_ROLE"

        # ANALYST can run ASSESS & ATTACH_SCOUTING.
        assess_resp = client.post(
            f"/v1/workspaces/{ws_id}/assessment",
            json=_cmd(snap, operation="ASSESS", intent=_intent(snap)),
            headers=h_analyst_a,
        )
        assert assess_resp.status_code == 200, assess_resp.text
        snap = assess_resp.json()

        attach_resp = client.post(
            f"/v1/workspaces/{ws_id}/assessment",
            json=_cmd(snap, operation="ATTACH_SCOUTING", scouting_finding=_scouting_finding()),
            headers=h_analyst_a,
        )
        assert attach_resp.status_code == 200, attach_resp.text
        snap = attach_resp.json()
        assert len(snap["attached_scouting_findings"]) == 1

        # ANALYST is blocked from SELECT (which locks draft), draft.action, draft.lock.
        analyst_select = client.post(
            f"/v1/workspaces/{ws_id}/assessment",
            json=_cmd(snap, operation="SELECT", branch_id="primary"),
            headers=h_analyst_a,
        )
        assert analyst_select.status_code == 403
        assert _err_code(analyst_select) == "FORBIDDEN_ROLE"

        analyst_action = client.post(
            f"/v1/drafts/{draft_id}/actions",
            json=_cmd(
                snap,
                expected_draft_version=snap["draft"]["draft_version"],
                action={**snap["draft"]["next_action"], "champion_id": first_champ},
            ),
            headers=h_analyst_a,
        )
        assert analyst_action.status_code == 403
        assert _err_code(analyst_action) == "FORBIDDEN_ROLE"

        # Team B Coach is blocked with 403 FORBIDDEN_TEAM on reads and writes (zero state leaked).
        for path in [
            f"/v1/workspaces/{ws_id}/snapshot",
            f"/v1/workspaces/{ws_id}/context",
            f"/v1/workspaces/{ws_id}/contexts/{ctx_id}",
            f"/v1/workspaces/{ws_id}/draft-range",
        ]:
            resp = client.get(path, headers=h_coach_b)
            assert resp.status_code == 403, (path, resp.status_code, resp.text)
            assert _err_code(resp) == "FORBIDDEN_TEAM"
            assert "Aurora" not in resp.text

        team_b_validate = client.post(
            "/v1/drafts/validate",
            json={
                "schema_version": "1.0",
                "workspace_id": ws_id,
                "context_ref": snap["context_ref"],
                "expected_state_version": snap["context"]["state_version"],
                "expected_draft_version": snap["draft"]["draft_version"],
                "idempotency_key": uuid4().hex,
                "action": {**snap["draft"]["next_action"], "champion_id": first_champ},
            },
            headers=h_coach_b,
        )
        assert team_b_validate.status_code == 403
        assert _err_code(team_b_validate) == "FORBIDDEN_TEAM"

        team_b_assess = client.post(
            f"/v1/workspaces/{ws_id}/assessment",
            json=_cmd(snap, operation="ASSESS", intent=_intent(snap, "Intrusion attempt")),
            headers=h_coach_b,
        )
        assert team_b_assess.status_code == 403
        assert _err_code(team_b_assess) == "FORBIDDEN_TEAM"

        # Analyst can switch back to MANUAL_DRAFT so Coach A can draft turn by turn.
        manual_resp = client.post(
            f"/v1/workspaces/{ws_id}/assessment",
            json=_cmd(snap, operation="MANUAL_DRAFT"),
            headers=h_analyst_a,
        )
        assert manual_resp.status_code == 200, manual_resp.text
        snap = manual_resp.json()

        # Coach A fills and locks the draft.
        snap = _fill_draft(client, snap, h_coach_a)
        analyst_lock = client.post(
            f"/v1/drafts/{draft_id}/lock",
            json=_cmd(snap, expected_draft_version=snap["draft"]["draft_version"]),
            headers=h_analyst_a,
        )
        assert analyst_lock.status_code == 403
        assert _err_code(analyst_lock) == "FORBIDDEN_ROLE"

        team_b_lock = client.post(
            f"/v1/drafts/{draft_id}/lock",
            json=_cmd(snap, expected_draft_version=snap["draft"]["draft_version"]),
            headers=h_coach_b,
        )
        assert team_b_lock.status_code == 403
        assert _err_code(team_b_lock) == "FORBIDDEN_TEAM"

        lock_resp = client.post(
            f"/v1/drafts/{draft_id}/lock",
            json=_cmd(snap, expected_draft_version=snap["draft"]["draft_version"]),
            headers=h_coach_a,
        )
        assert lock_resp.status_code == 200, lock_resp.text
        snap = lock_resp.json()
        plan = snap["plan"]

        # ANALYST, VIEWER, and Team B Coach cannot activate the strategic plan.
        activate_payload = lambda s: _cmd(
            s,
            expected_plan_version=s["plan"]["plan_version"],
            selected_revision=s["plan"]["plan_version"],
            originating_context_hash=s["plan"]["originating_context_ref"]["context_hash"],
        )
        for hdr, expected_code in [
            (h_analyst_a, "FORBIDDEN_ROLE"),
            (h_viewer_a, "FORBIDDEN_ROLE"),
            (h_coach_b, "FORBIDDEN_TEAM"),
        ]:
            resp = client.post(f"/v1/plans/{plan['plan_id']}/activate", json=activate_payload(snap), headers=hdr)
            assert resp.status_code == 403, resp.text
            assert _err_code(resp) == expected_code

        # Coach A activates the plan -> activation.actor_id stamped to coach-a-1.
        act_resp = client.post(f"/v1/plans/{plan['plan_id']}/activate", json=activate_payload(snap), headers=h_coach_a)
        assert act_resp.status_code == 200, act_resp.text
        snap = act_resp.json()
        assert snap["plan"]["activation"]["actor_id"] == "coach-a-1"
        session_id = snap["replay"]["session_id"]

        # Replay commands blocked for Analyst/Viewer/Team B; allowed for Coach A.
        for hdr, expected_code in [
            (h_analyst_a, "FORBIDDEN_ROLE"),
            (h_viewer_a, "FORBIDDEN_ROLE"),
            (h_coach_b, "FORBIDDEN_TEAM"),
        ]:
            r = client.post(
                f"/v1/replay/sessions/{session_id}/commands",
                json=_cmd(snap, command="seek", cursor_game_ms=540000),
                headers=hdr,
            )
            assert r.status_code == 403
            assert _err_code(r) == expected_code

        seek_resp = client.post(
            f"/v1/replay/sessions/{session_id}/commands",
            json=_cmd(snap, command="seek", cursor_game_ms=540000),
            headers=h_coach_a,
        )
        assert seek_resp.status_code == 200, seek_resp.text
        snap = seek_resp.json()
        active_rec = next(item for item in snap["recommendations"] if item["lifecycle"] == "ACTIVE")

        # Recommendation response blocked for Analyst/Viewer/Team B; allowed for Coach A.
        for hdr, expected_code in [
            (h_analyst_a, "FORBIDDEN_ROLE"),
            (h_viewer_a, "FORBIDDEN_ROLE"),
            (h_coach_b, "FORBIDDEN_TEAM"),
        ]:
            r = client.post(
                f"/v1/recommendations/{active_rec['recommendation_id']}/responses",
                json=_cmd(snap, response="ACCEPTED", expected_response_id=active_rec["latest_response_id"]),
                headers=hdr,
            )
            assert r.status_code == 403
            assert _err_code(r) == expected_code

        # Seek to map end so review can be confirmed.
        max_ms = snap["replay"]["max_game_ms"]
        snap = client.post(
            f"/v1/replay/sessions/{session_id}/commands",
            json=_cmd(snap, command="seek", cursor_game_ms=max_ms),
            headers=h_coach_a,
        ).json()
        map_id = snap["context"]["map_id"]

        # Map review blocked for Analyst/Viewer/Team B; allowed for Coach A.
        for hdr, expected_code in [
            (h_analyst_a, "FORBIDDEN_ROLE"),
            (h_viewer_a, "FORBIDDEN_ROLE"),
            (h_coach_b, "FORBIDDEN_TEAM"),
        ]:
            r = client.post(f"/v1/maps/{map_id}/review", json=_cmd(snap), headers=hdr)
            assert r.status_code == 403
            assert _err_code(r) == expected_code

        rev_resp = client.post(f"/v1/maps/{map_id}/review", json=_cmd(snap), headers=h_coach_a)
        assert rev_resp.status_code == 200, rev_resp.text
        snap = rev_resp.json()

        # Saved review read allowed for Team A Viewer, blocked for Team B Coach.
        assert client.get(f"/v1/workspaces/{ws_id}/reviews/{map_id}", headers=h_viewer_a).status_code == 200
        rev_b = client.get(f"/v1/workspaces/{ws_id}/reviews/{map_id}", headers=h_coach_b)
        assert rev_b.status_code == 403
        assert _err_code(rev_b) == "FORBIDDEN_TEAM"

        # Next map blocked for Analyst/Viewer/Team B; allowed for Coach A.
        for hdr, expected_code in [
            (h_analyst_a, "FORBIDDEN_ROLE"),
            (h_viewer_a, "FORBIDDEN_ROLE"),
            (h_coach_b, "FORBIDDEN_TEAM"),
        ]:
            r = client.post(f"/v1/workspaces/{ws_id}/next-map", json=_cmd(snap), headers=hdr)
            assert r.status_code == 403
            assert _err_code(r) == expected_code

        next_resp = client.post(f"/v1/workspaces/{ws_id}/next-map", json=_cmd(snap), headers=h_coach_a)
        assert next_resp.status_code == 200, next_resp.text

        # Verify actor lineage in PostgreSQL rift_decision_ledger.
        with psycopg.connect(pg_dsn) as conn:
            ledger = conn.execute(
                "SELECT operation, actor_id, actor_role FROM rift_decision_ledger WHERE workspace_id = %s ORDER BY sequence",
                (ws_id,),
            ).fetchall()
        assert ledger[0] == ("workspace.create", "analyst-a-1", "ANALYST")
        assert ("workspace.assess", "analyst-a-1", "ANALYST") in ledger
        assert ("plan.activate", "coach-a-1", "COACH") in ledger
        assert ("map.review", "coach-a-1", "COACH") in ledger
        assert ("workspace.next-map", "coach-a-1", "COACH") in ledger


def test_per_actor_idempotency_namespace_and_concurrent_conflict_isolation(pg_dsn: str) -> None:
    tokens = _ephemeral_tokens()
    app = create_app(pg_dsn, staff_auth=_shared_config(tokens))
    h_coach_a = _bearer(tokens["coach_a"])
    h_coach_a2 = _bearer(tokens["coach_a2"])
    h_analyst_a = _bearer(tokens["analyst_a"])

    with TestClient(app) as client:
        snap = _create_workspace(client, h_coach_a)
        ws_id = snap["workspace_id"]
        shared_key = f"shared-idem-{uuid4().hex}"

        # Coach A runs ASSESS with shared_key.
        r1 = client.post(
            f"/v1/workspaces/{ws_id}/assessment",
            json={**_cmd(snap, operation="ASSESS", intent=_intent(snap, "Coach intent A")), "idempotency_key": shared_key},
            headers=h_coach_a,
        )
        assert r1.status_code == 200, r1.text
        snap = r1.json()

        # Analyst A reuses the exact same idempotency_key with a different body -> succeeds independently!
        r2 = client.post(
            f"/v1/workspaces/{ws_id}/assessment",
            json={**_cmd(snap, operation="ASSESS", intent=_intent(snap, "Analyst intent B")), "idempotency_key": shared_key},
            headers=h_analyst_a,
        )
        assert r2.status_code == 200, r2.text
        snap = r2.json()

        # Same actor (Coach A) reusing shared_key with a different payload still triggers 409 IDEMPOTENCY_CONFLICT.
        r3 = client.post(
            f"/v1/workspaces/{ws_id}/assessment",
            json={**_cmd(snap, operation="ASSESS", intent=_intent(snap, "Different coach intent")), "idempotency_key": shared_key},
            headers=h_coach_a,
        )
        assert r3.status_code == 409
        assert _err_code(r3) == "IDEMPOTENCY_CONFLICT"

        # Return to manual draft before racing draft commits.
        snap = client.post(
            f"/v1/workspaces/{ws_id}/assessment",
            json=_cmd(snap, operation="MANUAL_DRAFT"),
            headers=h_coach_a,
        ).json()

        # Two coaches submit conflicting draft commits at the exact same expected_state_version concurrently.
        # Exactly 1 must succeed (200) and 1 must fail (409), with monotonic ledger and zero lost updates.
        avail = [item["champion_id"] for item in snap["draft"]["pool"] if item["available"]]
        nxt = snap["draft"]["next_action"]
        barrier = Barrier(2)

        def race(headers: dict[str, str], champ_id: str) -> int:
            barrier.wait(timeout=10)
            resp = client.post(
                f"/v1/drafts/{snap['draft']['draft_id']}/actions",
                json=_cmd(
                    snap,
                    expected_draft_version=snap["draft"]["draft_version"],
                    action={**nxt, "champion_id": champ_id},
                ),
                headers=headers,
            )
            return resp.status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(race, h_coach_a, avail[0])
            f2 = pool.submit(race, h_coach_a2, avail[1])
            statuses = sorted([f1.result(), f2.result()])

        assert statuses == [200, 409], f"Expected [200, 409], got {statuses}"
        latest = client.get(f"/v1/workspaces/{ws_id}/snapshot", headers=h_coach_a).json()
        assert latest["context"]["state_version"] == snap["context"]["state_version"] + 1
        assert len(latest["draft"]["actions"]) == 1

        with psycopg.connect(pg_dsn) as conn:
            versions = [
                row[0]
                for row in conn.execute(
                    "SELECT (snapshot->'context'->>'state_version')::int FROM rift_decision_ledger WHERE workspace_id = %s ORDER BY sequence",
                    (ws_id,),
                ).fetchall()
            ]
        assert versions == list(range(len(versions)))
