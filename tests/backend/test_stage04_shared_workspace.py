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


def _scouting_finding(client, headers, snapshot) -> dict[str, object]:
    response = client.get("/v1/scouting/profile", headers=headers, params={
        "team_id": snapshot["series"]["teams"][1]["team_id"], "as_of": snapshot["context"]["history_cutoff"],
    })
    assert response.status_code == 200
    profile = response.json()
    candidate = next(item for item in profile["decision_findings"] if item["axis"] == "ROLE_POOL_BLIND")
    return {
        **{key: profile[key] for key in ("team_id", "team_name", "as_of", "source_mode")},
        **{key: candidate[key] for key in (
            "finding_id", "cutoff", "axis", "evidence_basis", "visibility", "summary", "denominator",
        )},
        "target_assumption": "Ember favors mid control",
        "decision_effect": "CONFIRMS",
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
        logout = client.post("/v1/auth/logout", json={})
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
            json=_cmd(snap, operation="ATTACH_SCOUTING", scouting_finding=_scouting_finding(client, h_analyst_a, snap)),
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


def test_wf099_f2_retrospective_and_replay_rbac_and_team_isolation(pg_dsn: str) -> None:
    """F2: /v1/retrospective/sessions* and /v1/retrospective/replay* enforce auth, RBAC, and team isolation."""
    from rift_oracle.adapters.grid.coaching import CoachingScenario
    from rift_oracle.http_models import RetrospectiveFrame

    frames = tuple(
        RetrospectiveFrame(
            map_number=1,
            checkpoint=name,
            file_line=i + 1,
            clock_seconds=None,
            phase="UNKNOWN",
            teams=[],
            draft=[],
            previous_map_draft=[],
            winner="Fictional winner" if name == "Map review" else None,
        )
        for i, name in enumerate(("Opening draft", "In game", "Map review"))
    )
    scenario = CoachingScenario("wf099-f2-rev", "b" * 64, frames)
    tokens = _ephemeral_tokens()
    app = create_app(pg_dsn, scenario=scenario, staff_auth=_shared_config(tokens))
    h_coach_a = _bearer(tokens["coach_a"])
    h_analyst_a = _bearer(tokens["analyst_a"])
    h_viewer_a = _bearer(tokens["viewer_a"])
    h_coach_b = _bearer(tokens["coach_b"])

    with TestClient(app) as client:
        # Unauthenticated calls fail with 401.
        assert client.post("/v1/retrospective/sessions", json={"schema_version": "1.0", "idempotency_key": uuid4().hex}).status_code == 401
        assert client.post("/v1/retrospective/replay", json={"source": "SYNTHETIC"}).status_code == 401

        # VIEWER is blocked from POST (403 FORBIDDEN_ROLE) on both observer sessions and timed replay.
        v_sess = client.post(
            "/v1/retrospective/sessions",
            json={"schema_version": "1.0", "idempotency_key": uuid4().hex},
            headers=h_viewer_a,
        )
        assert v_sess.status_code == 403 and _err_code(v_sess) == "FORBIDDEN_ROLE"

        v_rep = client.post(
            "/v1/retrospective/replay",
            json={"source": "SYNTHETIC"},
            headers=h_viewer_a,
        )
        assert v_rep.status_code == 403 and _err_code(v_rep) == "FORBIDDEN_ROLE"

        # ANALYST A creates an observer session; VIEWER A can read it; Team B Coach gets 403 FORBIDDEN_TEAM.
        shared_key = f"obs-key-{uuid4().hex}"
        s_a = client.post(
            "/v1/retrospective/sessions",
            json={"schema_version": "1.0", "idempotency_key": shared_key},
            headers=h_analyst_a,
        )
        assert s_a.status_code == 201, s_a.text
        sess_a = s_a.json()
        sid_a = sess_a["session_id"]

        assert client.get(f"/v1/retrospective/sessions/{sid_a}", headers=h_viewer_a).status_code == 200
        b_read = client.get(f"/v1/retrospective/sessions/{sid_a}", headers=h_coach_b)
        assert b_read.status_code == 403 and _err_code(b_read) == "FORBIDDEN_TEAM"

        seek_payload = {
            "schema_version": "1.0",
            "expected_version": sess_a["version"],
            "context_hash": sess_a["context_hash"],
            "idempotency_key": uuid4().hex,
            "cursor": 1,
            "command": "seek",
        }
        v_seek = client.post(f"/v1/retrospective/sessions/{sid_a}", json=seek_payload, headers=h_viewer_a)
        assert v_seek.status_code == 403 and _err_code(v_seek) == "FORBIDDEN_ROLE"
        b_seek = client.post(f"/v1/retrospective/sessions/{sid_a}", json=seek_payload, headers=h_coach_b)
        assert b_seek.status_code == 403 and _err_code(b_seek) == "FORBIDDEN_TEAM"

        # Same creation_key for Team B yields an isolated Team B session (not Team A's session).
        s_b = client.post(
            "/v1/retrospective/sessions",
            json={"schema_version": "1.0", "idempotency_key": shared_key},
            headers=h_coach_b,
        )
        assert s_b.status_code == 201, s_b.text
        assert s_b.json()["session_id"] != sid_a

        # Timed ReplayObserver sessions are isolated per team.
        rep_a = client.post(
            "/v1/retrospective/replay",
            json={"source": "SYNTHETIC"},
            headers=h_coach_a,
        )
        assert rep_a.status_code == 201, rep_a.text
        rid_a = rep_a.json()["session_id"]

        # VIEWER A can read Team A's replay, cannot send control command.
        assert client.get(f"/v1/retrospective/replay/{rid_a}", headers=h_viewer_a).status_code == 200
        v_ctrl = client.post(
            f"/v1/retrospective/replay/{rid_a}",
            json={"command": "play"},
            headers=h_viewer_a,
        )
        assert v_ctrl.status_code == 403 and _err_code(v_ctrl) == "FORBIDDEN_ROLE"

        # Team B Coach cannot read or command Team A's replay, and starting Team B's replay does not replace Team A's.
        b_rep_get = client.get(f"/v1/retrospective/replay/{rid_a}", headers=h_coach_b)
        assert b_rep_get.status_code == 403 and _err_code(b_rep_get) == "FORBIDDEN_TEAM"
        b_rep_ctrl = client.post(
            f"/v1/retrospective/replay/{rid_a}",
            json={"command": "play"},
            headers=h_coach_b,
        )
        assert b_rep_ctrl.status_code == 403 and _err_code(b_rep_ctrl) == "FORBIDDEN_TEAM"

        rep_b = client.post(
            "/v1/retrospective/replay",
            json={"source": "SYNTHETIC"},
            headers=h_coach_b,
        )
        assert rep_b.status_code == 201
        assert rep_b.json()["session_id"] != rid_a
        # Team A's replay session remains active and intact.
        assert client.get(f"/v1/retrospective/replay/{rid_a}", headers=h_coach_a).status_code == 200


def test_wf099_f12_analyst_cannot_clobber_coach_activated_adaptation(pg_dsn: str) -> None:
    """F12: Once Coach activates a Stage 5 review adaptation, ANALYST cannot overwrite it with review/adapt."""
    tokens = _ephemeral_tokens()
    app = create_app(pg_dsn, staff_auth=_shared_config(tokens))
    h_coach_a = _bearer(tokens["coach_a"])
    h_analyst_a = _bearer(tokens["analyst_a"])

    with TestClient(app) as client:
        snap = _create_workspace(client, h_coach_a)
        ws_id = snap["workspace_id"]
        snap = _fill_draft(client, snap, h_coach_a)
        snap = client.post(
            f"/v1/drafts/{snap['draft']['draft_id']}/lock",
            json=_cmd(snap, expected_draft_version=snap["draft"]["draft_version"]),
            headers=h_coach_a,
        ).json()
        snap = client.post(
            f"/v1/plans/{snap['plan']['plan_id']}/activate",
            json=_cmd(
                snap,
                expected_plan_version=snap["plan"]["plan_version"],
                selected_revision=snap["plan"]["plan_version"],
                originating_context_hash=snap["plan"]["originating_context_ref"]["context_hash"],
            ),
            headers=h_coach_a,
        ).json()
        snap = client.post(
            f"/v1/replay/sessions/{snap['replay']['session_id']}/commands",
            json=_cmd(snap, command="seek", cursor_game_ms=snap["replay"]["max_game_ms"]),
            headers=h_coach_a,
        ).json()
        snap = client.post(
            f"/v1/maps/{snap['context']['map_id']}/review",
            json=_cmd(snap),
            headers=h_coach_a,
        ).json()

        # Analyst proposes adaptation, Coach activates it.
        prop = client.post(
            f"/v1/workspaces/{ws_id}/review/adapt",
            json=_cmd(snap, mark_id="mark-open-540", alternative_id="alt-early-ward-buffer"),
            headers=h_analyst_a,
        )
        assert prop.status_code == 200, prop.text
        snap = prop.json()
        act = client.post(
            f"/v1/plans/{snap['plan']['plan_id']}/activate",
            json=_cmd(
                snap,
                expected_plan_version=snap["plan"]["plan_version"],
                selected_revision=snap["plan"]["plan_version"],
                originating_context_hash=snap["plan"]["originating_context_ref"]["context_hash"],
            ),
            headers=h_coach_a,
        )
        assert act.status_code == 200, act.text
        snap = act.json()
        assert snap["review_adaptation"]["status"] == "ACTIVATED"

        # Analyst trying to supersede activated adaptation is rejected with 403 FORBIDDEN_ROLE.
        clobber = client.post(
            f"/v1/workspaces/{ws_id}/review/adapt",
            json=_cmd(snap, mark_id="mark-open-540", alternative_id="alt-grubs-crossmap-trade"),
            headers=h_analyst_a,
        )
        assert clobber.status_code == 403, clobber.text
        assert _err_code(clobber) == "FORBIDDEN_ROLE"

        # Coach retains authority to supersede activated adaptation.
        coach_supersede = client.post(
            f"/v1/workspaces/{ws_id}/review/adapt",
            json=_cmd(snap, mark_id="mark-open-540", alternative_id="alt-grubs-crossmap-trade"),
            headers=h_coach_a,
        )
        assert coach_supersede.status_code == 200, coach_supersede.text
        assert coach_supersede.json()["review_adaptation"]["alternative_id"] == "alt-grubs-crossmap-trade"


def test_wf099_f13_auth_host_cookie_rotation_logout_cors_and_idempotency(pg_dsn: str) -> None:
    """F13: Non-ASCII cookies, strict Host/IPv6 validation, typed config, token rotation, logout JSON+CORS, team-scoped idempotency."""
    tokens = _ephemeral_tokens()
    cfg = _shared_config(
        tokens,
        allowed_hosts=["staff.kairon.local", "testserver", "::1"],
        allowed_origins=["https://staff.kairon.local"],
    )

    # 1. StaffAuthenticator.from_dict rejects None/non-string actor_id, team_id, display_name.
    for bad_field in ("actor_id", "team_id", "display_name"):
        bad_cfg = _shared_config(tokens)
        bad_cfg["accounts"][0][bad_field] = None  # type: ignore[index]
        with pytest.raises(ValueError):
            StaffAuthenticator.from_dict(bad_cfg)

    bad_id_cfg = _shared_config(tokens)
    bad_id_cfg["accounts"][0]["actor_id"] = "bad actor/id"  # type: ignore[index]
    with pytest.raises(ValueError):
        StaffAuthenticator.from_dict(bad_id_cfg)

    # 2. Non-ASCII session cookie fails closed as None (never raises UnicodeEncodeError / 500).
    auth = StaffAuthenticator.from_dict(cfg)
    assert auth.verify_session_cookie("bad-cookie-é-π") is None
    assert auth.verify_session_cookie("a.b-é-π") is None

    app = create_app(pg_dsn, staff_auth=cfg)
    with TestClient(app) as client:
        bad_cookie = client.post(
            "/v1/workspaces",
            json={"schema_version": "1.0", "idempotency_key": uuid4().hex},
            headers={"Cookie": "kairon_staff_session=bad.cookie.value"},
        )
        assert bad_cookie.status_code == 401

        # 3. Malformed Host headers fail with 403; normalized IPv6 [::1]:8000 is allowed when ::1 is in allowed_hosts.
        for bad_host in ("user@staff.kairon.local", "staff.kairon.local/evil", "staff.kairon.local evil"):
            resp = client.get("/v1/auth/me", headers={"Host": bad_host})
            assert resp.status_code == 403, (bad_host, resp.status_code)
            assert _err_code(resp) == "POLICY_DENIED"
        ipv6_ok = client.get("/v1/auth/me", headers={"Host": "[::1]:8000"})
        assert ipv6_ok.status_code == 200

        # 4. Logout without Content-Type: application/json returns 422 AND carries CORS headers when origin matches.
        bad_logout = client.post(
            "/v1/auth/logout",
            headers={"Host": "staff.kairon.local", "Origin": "https://staff.kairon.local"},
        )
        assert bad_logout.status_code == 422
        assert bad_logout.headers.get("access-control-allow-origin") == "https://staff.kairon.local"
        assert bad_logout.headers.get("access-control-allow-credentials") == "true"

        # 5. Rotating a user's token immediately invalidates existing HMAC session cookies.
        login = client.post("/v1/auth/session", json={"token": tokens["coach_a"]})
        assert login.status_code == 200
        cookie_val = client.cookies.get("kairon_staff_session")
        assert cookie_val
        assert client.get("/v1/auth/me").json()["authenticated"] is True

        rotated_tokens = {**tokens, "coach_a": secrets.token_urlsafe(24)}
        rotated_cfg = _shared_config(
            rotated_tokens,
            allowed_hosts=["staff.kairon.local", "testserver", "::1"],
            allowed_origins=["https://staff.kairon.local"],
        )
        rotated_app = create_app(pg_dsn, staff_auth=rotated_cfg)
        with TestClient(rotated_app) as rotated_client:
            rotated_client.cookies.set("kairon_staff_session", cookie_val)
            stale_me = rotated_client.get("/v1/auth/me")
            assert stale_me.status_code == 200
            assert stale_me.json()["authenticated"] is False
            stale_ws = rotated_client.post(
                "/v1/workspaces",
                json={"schema_version": "1.0", "idempotency_key": uuid4().hex},
            )
            assert stale_ws.status_code == 401

    # 6. create_workspace idempotency is scoped by (actor_id, owner_team_id, idempotency_key).
    shared_idem = f"team-switch-{uuid4().hex}"
    with TestClient(create_app(pg_dsn, staff_auth=_shared_config(tokens))) as client_a:
        ws_a = client_a.post(
            "/v1/workspaces",
            json={"schema_version": "1.0", "idempotency_key": shared_idem},
            headers=_bearer(tokens["coach_a"]),
        )
        assert ws_a.status_code == 201
        ws_a_id = ws_a.json()["workspace_id"]

    moved_cfg = _shared_config(tokens)
    moved_cfg["accounts"][0]["team_id"] = "team-ember"  # type: ignore[index]
    with TestClient(create_app(pg_dsn, staff_auth=moved_cfg)) as client_moved:
        ws_b = client_moved.post(
            "/v1/workspaces",
            json={"schema_version": "1.0", "idempotency_key": shared_idem},
            headers=_bearer(tokens["coach_a"]),
        )
        assert ws_b.status_code == 201
        assert ws_b.json()["workspace_id"] != ws_a_id
