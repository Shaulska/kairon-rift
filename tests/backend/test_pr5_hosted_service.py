# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Real PostgreSQL tests for opt-in HOSTED_TEAM isolation, revocation, audit integrity, recovery, and deploy hygiene."""
from __future__ import annotations

from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import stat
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

from fastapi.testclient import TestClient
import psycopg
import pytest

from rift_oracle.domain import DomainError
from rift_oracle.fixture import MANUAL_FALLBACK_CHAMPIONS
from rift_oracle.hosted import create_hosted_app, create_hosted_app_from_env
from rift_oracle.hosted_ops import (
    close_release,
    delete_workspace,
    reconcile_restore,
    retire_expired_audit,
    verify_audit_integrity,
    verify_history,
)
from rift_oracle.hosted_store import (
    HOSTED_COOKIE,
    HOSTED_MODE,
    HostedSettings,
    migrate,
    provision_active_member,
    provision_team,
)
from test_connected_workflow import command

ROOT = Path(__file__).resolve().parents[2]
ORIGIN = "https://club.kairon.test"
CHAMPIONS = [c["champion_id"] for c in MANUAL_FALLBACK_CHAMPIONS]
PW_ADMIN_A = "AdminAlphaStrongPass123!"
PW_COACH_A = "CoachAlphaStrongPass123!"
PW_ANALYST_A = "AnalystAlphaStrongPass123!"
PW_VIEWER_A = "ViewerAlphaStrongPass123!"
PW_ADMIN_B = "AdminBravoStrongPass123!"
PW_COACH_B = "CoachBravoStrongPass123!"


def _db_uri_with_name(base_uri: str, db_name: str) -> str:
    parsed = urlsplit(base_uri)
    return urlunsplit((parsed.scheme, parsed.netloc, "/" + db_name, parsed.query, parsed.fragment))


@contextmanager
def _isolated_hosted_db(base_uri: str, tmp_path: Path, *, environment: str = "test", build: str = "0.1.0", trust_proxy: bool = False):
    db_name = f"kairon_hosted_{uuid4().hex[:12]}"
    inbox = (tmp_path / f"inbox_{db_name}").resolve()
    inbox.mkdir(mode=0o700)
    os.chmod(inbox, 0o700)
    with psycopg.connect(base_uri, autocommit=True) as admin_conn:
        admin_conn.execute(f'CREATE DATABASE "{db_name}"')
    url = _db_uri_with_name(base_uri, db_name)
    cfg = HostedSettings(
        url=url,
        origin=ORIGIN,
        inbox=inbox,
        environment=environment,  # type: ignore[arg-type]
        build=build,
        trust_proxy_proto=trust_proxy,
    )
    try:
        yield cfg
    finally:
        with psycopg.connect(base_uri, autocommit=True) as admin_conn:
            admin_conn.execute(f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)')


def _read_inbox_ticket(inbox: Path, ticket_id: str) -> dict:
    path = inbox / f"{ticket_id}.json"
    assert path.is_file()
    mode = stat.S_IMODE(os.lstat(path).st_mode)
    assert mode == 0o600
    return json.loads(path.read_text(encoding="utf-8"))


def _latest_inbox_ticket(inbox: Path, *, kind: str, email: str) -> dict:
    matches = []
    for path in sorted(inbox.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        mode = stat.S_IMODE(os.lstat(path).st_mode)
        assert mode == 0o600
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload.get("kind") == kind and payload.get("email") == email.lower():
            matches.append(payload)
    assert matches, f"No {kind} ticket found in inbox for {email}"
    return matches[0]


def _client(app, *, base_url: str = ORIGIN, origin_header: str | None = ORIGIN) -> TestClient:
    headers = {"Origin": origin_header} if origin_header is not None else {}
    return TestClient(app, base_url=base_url, headers=headers)


def _manual_setup(home_id: str = "team-pine", away_id: str = "team-ember") -> dict:
    return {
        "home_team_id": home_id,
        "home_team_name": "Pine",
        "away_team_id": away_id,
        "away_team_name": "Ember",
        "staff_team_id": home_id,
        "series_format": "BO3",
        "patch_id": "27.01",
        "ruleset_id": "fearless-bo3-v1",
        "roster": [
            {"player_id": "P01", "display_name": "Kira", "role": "TOP", "champion_ids": [CHAMPIONS[0], CHAMPIONS[10], CHAMPIONS[20]]},
            {"player_id": "P02", "display_name": "Dante", "role": "JUNGLE", "champion_ids": [CHAMPIONS[1], CHAMPIONS[11], CHAMPIONS[21]]},
            {"player_id": "P03", "display_name": "Vexen", "role": "MIDDLE", "champion_ids": [CHAMPIONS[2], CHAMPIONS[12], CHAMPIONS[22]]},
            {"player_id": "P04", "display_name": "Sora", "role": "BOTTOM", "champion_ids": [CHAMPIONS[3], CHAMPIONS[13], CHAMPIONS[23]]},
            {"player_id": "P05", "display_name": "Nilo", "role": "SUPPORT", "champion_ids": [CHAMPIONS[4], CHAMPIONS[14], CHAMPIONS[24]]},
        ],
        "starter_ids": ["P01", "P02", "P03", "P04", "P05"],
    }


def _complete_draft_and_activate(client: TestClient, state: dict) -> dict:
    own_team = state["context"]["perspective"]["team_id"]
    preferred = list(CHAMPIONS[:5])
    while not state["draft"]["complete"]:
        nxt = state["draft"]["next_action"]
        available = [c["champion_id"] for c in state["draft"]["pool"] if c["available"]]
        if nxt["kind"] == "PICK" and nxt["acting_team_id"] == own_team and preferred:
            choice = next((c for c in preferred if c in available), available[0])
            if choice in preferred:
                preferred.remove(choice)
        else:
            choice = next((c for c in available if c not in preferred), available[0])
        resp = client.post(
            f"/v1/drafts/{state['draft']['draft_id']}/actions",
            json=command(
                state,
                expected_draft_version=state["draft"]["draft_version"],
                action={**nxt, "champion_id": choice},
            ),
        )
        assert resp.status_code == 200, resp.text
        state = resp.json()

    locked = client.post(
        f"/v1/drafts/{state['draft']['draft_id']}/lock",
        json=command(state, expected_draft_version=state["draft"]["draft_version"]),
    )
    assert locked.status_code == 200, locked.text
    state = locked.json()

    activated = client.post(
        f"/v1/plans/{state['plan']['plan_id']}/activate",
        json=command(
            state,
            expected_plan_version=state["plan"]["plan_version"],
            selected_revision=state["plan"]["plan_version"],
            originating_context_hash=state["context_ref"]["context_hash"],
        ),
    )
    assert activated.status_code == 200, activated.text
    return activated.json()


def _provision_and_onboard_teams(cfg: HostedSettings, app):
    prov_a = provision_team(
        cfg,
        team_id="team-alpha",
        team_label="Alpha",
        organization_id="org-alpha",
        organization_name="Alpha Esports",
        admin_email="admin@alpha.test",
    )
    prov_b = provision_team(
        cfg,
        team_id="team-bravo",
        team_label="Bravo",
        organization_id="org-bravo",
        organization_name="Bravo Esports",
        admin_email="admin@bravo.test",
    )
    tkt_admin_a = _read_inbox_ticket(cfg.inbox, prov_a["ticket_id"])
    tkt_admin_b = _read_inbox_ticket(cfg.inbox, prov_b["ticket_id"])

    admin_a = _client(app)
    r = admin_a.post(
        "/v1/auth/accept",
        json={"ticket": tkt_admin_a["token"], "password": PW_ADMIN_A, "display_name": "Alpha Admin"},
    )
    assert r.status_code == 200, r.text
    set_cookie = r.headers["set-cookie"]
    assert set_cookie.startswith("__Host-kairon-team=")
    assert all(flag in set_cookie for flag in ("HttpOnly", "Secure", "Path=/"))
    # Keep the session on top-level links from the judging portal. Writes require same-origin headers.
    assert "samesite=lax" in set_cookie.lower()

    admin_b = _client(app)
    r = admin_b.post(
        "/v1/auth/accept",
        json={"ticket": tkt_admin_b["token"], "password": PW_ADMIN_B, "display_name": "Bravo Admin"},
    )
    assert r.status_code == 200, r.text

    # Admin A invites Coach A, Analyst A, Viewer A; Admin B invites Coach B.
    inv_coach_a = admin_a.post(
        "/v1/team/invites",
        json={"email": "coach@alpha.test", "role": "COACH", "grants": ["EXPORT_STAFF", "EXPORT_PLAYERS"]},
    )
    assert inv_coach_a.status_code == 201, inv_coach_a.text
    assert "token" not in inv_coach_a.json()

    inv_analyst_a = admin_a.post(
        "/v1/team/invites",
        json={"email": "analyst@alpha.test", "role": "ANALYST", "grants": []},
    )
    assert inv_analyst_a.status_code == 201, inv_analyst_a.text

    inv_viewer_a = admin_a.post(
        "/v1/team/invites",
        json={"email": "viewer@alpha.test", "role": "VIEWER", "grants": []},
    )
    assert inv_viewer_a.status_code == 201, inv_viewer_a.text

    inv_coach_b = admin_b.post(
        "/v1/team/invites",
        json={"email": "coach@bravo.test", "role": "COACH", "grants": ["EXPORT_STAFF"]},
    )
    assert inv_coach_b.status_code == 201, inv_coach_b.text

    coach_a = _client(app)
    assert coach_a.post(
        "/v1/auth/accept",
        json={
            "ticket": _read_inbox_ticket(cfg.inbox, inv_coach_a.json()["ticket_id"])["token"],
            "password": PW_COACH_A,
            "display_name": "Coach Alpha",
        },
    ).status_code == 200

    analyst_a = _client(app)
    assert analyst_a.post(
        "/v1/auth/accept",
        json={
            "ticket": _read_inbox_ticket(cfg.inbox, inv_analyst_a.json()["ticket_id"])["token"],
            "password": PW_ANALYST_A,
            "display_name": "Analyst Alpha",
        },
    ).status_code == 200

    viewer_a = _client(app)
    assert viewer_a.post(
        "/v1/auth/accept",
        json={
            "ticket": _read_inbox_ticket(cfg.inbox, inv_viewer_a.json()["ticket_id"])["token"],
            "password": PW_VIEWER_A,
            "display_name": "Viewer Alpha",
        },
    ).status_code == 200

    coach_b = _client(app)
    assert coach_b.post(
        "/v1/auth/accept",
        json={
            "ticket": _read_inbox_ticket(cfg.inbox, inv_coach_b.json()["ticket_id"])["token"],
            "password": PW_COACH_B,
            "display_name": "Coach Bravo",
        },
    ).status_code == 200

    return {
        "admin_a": admin_a,
        "coach_a": coach_a,
        "analyst_a": analyst_a,
        "viewer_a": viewer_a,
        "admin_b": admin_b,
        "coach_b": coach_b,
    }


def test_hosted_provisioning_https_boundary_and_tenant_isolation(postgres, tmp_path):
    with _isolated_hosted_db(postgres.get_uri(), tmp_path, environment="staging", trust_proxy=False) as cfg:
        mig = migrate(cfg)
        assert mig["ready"] is True and mig["revision"] == 1
        assert stat.S_IMODE(os.lstat(cfg.inbox).st_mode) == 0o700

        # Normal domain emails work in staging/production (no .test-only lock).
        prov_prod_domain = provision_team(
            cfg,
            team_id="team-omega",
            team_label="Omega",
            organization_id="org-omega",
            organization_name="Omega Club",
            admin_email="director@omega-esports.gg",
        )
        assert prov_prod_domain["email"] == "director@omega-esports.gg"

        app = create_hosted_app(cfg)
        with _client(app) as anon:
            ready = anon.get("/ready")
            assert ready.status_code == 200
            assert ready.json() == {
                "release": "0.1.0",
                "schema": 1,
                "environment": "staging",
                "mode": HOSTED_MODE,
            }
            assert ready.headers["cache-control"] == "no-store"
            assert ready.headers["x-content-type-options"] == "nosniff"
            assert ready.headers["referrer-policy"] == "no-referrer"
            assert ready.headers["x-frame-options"] == "DENY"
            assert ready.headers["x-request-id"].startswith("req-")
            assert "app;dur=" in ready.headers["server-timing"]

            # Reject non-HTTPS, wrong Host, wrong Origin with 403 POLICY_DENIED.
            with TestClient(app, base_url="http://club.kairon.test") as http_client:
                resp = http_client.get("/v1/auth/me")
                assert resp.status_code == 403 and resp.json()["error"]["code"] == "POLICY_DENIED"
                # X-Forwarded-Proto MUST be ignored when trust_proxy_proto=False!
                spoofed = http_client.get("/v1/auth/me", headers={"X-Forwarded-Proto": "https"})
                assert spoofed.status_code == 403 and spoofed.json()["error"]["code"] == "POLICY_DENIED"

            with TestClient(app, base_url="https://evil.kairon.test") as wrong_host:
                resp = wrong_host.get("/v1/auth/me")
                assert resp.status_code == 403 and resp.json()["error"]["code"] == "POLICY_DENIED"

            wrong_origin = anon.get("/v1/auth/me", headers={"Origin": "https://evil.example"})
            assert wrong_origin.status_code == 403 and wrong_origin.json()["error"]["code"] == "POLICY_DENIED"

        # Verify trusted proxy header works ONLY when trust_proxy_proto=True.
        proxy_cfg = HostedSettings(
            url=cfg.url,
            origin=cfg.origin,
            inbox=cfg.inbox,
            environment=cfg.environment,
            build=cfg.build,
            trust_proxy_proto=True,
        )
        proxy_app = create_hosted_app(proxy_cfg)
        with TestClient(proxy_app, base_url="http://club.kairon.test") as proxied:
            assert proxied.get("/ready").status_code == 403
            ok = proxied.get("/ready", headers={"X-Forwarded-Proto": "https"})
            assert ok.status_code == 200 and ok.json()["mode"] == HOSTED_MODE

        clients = _provision_and_onboard_teams(cfg, app)
        admin_a = clients["admin_a"]
        coach_a = clients["coach_a"]
        analyst_a = clients["analyst_a"]
        viewer_a = clients["viewer_a"]
        coach_b = clients["coach_b"]

        try:
            # MEMBERSHIP_ADMIN without coaching role cannot access coaching workspaces (403 FORBIDDEN_ROLE).
            me_admin = admin_a.get("/v1/auth/me").json()
            assert me_admin["auth_mode"] == HOSTED_MODE and me_admin["principal"]["role"] is None
            assert "MEMBERSHIP_ADMIN" in me_admin["grants"]
            assert admin_a.get("/v1/demo/fixture").status_code == 403

            # Team A Coach creates Manual BO3 workspace, completes draft, activates plan, adds tasks, issues Dual Brief.
            create_resp = coach_a.post(
                "/v1/workspaces",
                json={"schema_version": "1.0", "idempotency_key": uuid4().hex, "origin": "MANUAL", "manual_setup": _manual_setup()},
            )
            assert create_resp.status_code == 201, create_resp.text
            state = _complete_draft_and_activate(coach_a, create_resp.json())
            ws_id = state["workspace_id"]

            # Add STAFF_ONLY and PLAYER_VISIBLE role tasks.
            t1 = coach_a.post(
                f"/v1/workspaces/{ws_id}/maps/1/tasks",
                json=command(
                    state,
                    role="TOP",
                    phase="Early 1-6",
                    trigger="Crash wave 3",
                    fallback="Reset if enemy jungle shows top",
                    audience="PLAYER_VISIBLE",
                ),
            )
            assert t1.status_code == 200, t1.text
            state = t1.json()
            t2 = coach_a.post(
                f"/v1/workspaces/{ws_id}/maps/1/tasks",
                json=command(
                    state,
                    role="JUNGLE",
                    phase="Prep",
                    trigger="Internal scout cue",
                    fallback="Hold smite",
                    audience="STAFF_ONLY",
                ),
            )
            assert t2.status_code == 200, t2.text
            state = t2.json()

            # ANALYST cannot issue briefs or record map results (403 FORBIDDEN_ROLE).
            an_issue = analyst_a.post(
                f"/v1/workspaces/{ws_id}/maps/1/brief/issue",
                json=command(state),
            )
            assert an_issue.status_code == 403 and an_issue.json()["error"]["code"] == "FORBIDDEN_ROLE"
            an_result = analyst_a.post(
                f"/v1/workspaces/{ws_id}/maps/1/result",
                json=command(state, winner_team_id="team-pine"),
            )
            assert an_result.status_code == 403 and an_result.json()["error"]["code"] == "FORBIDDEN_ROLE"

            # COACH issues Dual Brief; VIEWER can export player brief but NOT staff brief (403 FORBIDDEN_ROLE).
            issued = coach_a.post(f"/v1/workspaces/{ws_id}/maps/1/brief/issue", json=command(state))
            assert issued.status_code == 200, issued.text
            state = issued.json()

            viewer_staff = viewer_a.get(f"/v1/workspaces/{ws_id}/maps/1/brief/export?audience=staff&format=md")
            assert viewer_staff.status_code == 403 and viewer_staff.json()["error"]["code"] == "FORBIDDEN_ROLE"
            viewer_player = viewer_a.get(f"/v1/workspaces/{ws_id}/maps/1/brief/export?audience=player&format=md")
            assert viewer_player.status_code == 200 and "Crash wave 3" in viewer_player.json()["content"]
            assert "Internal scout cue" not in viewer_player.json()["content"]

            # Team A Coach imports a BYOD scrim and creates a Team Playbook.
            scrim_resp = coach_a.post(
                "/v1/scrims/import",
                json={
                    "source_format": "LCU_JSON",
                    "ally_side": "BLUE",
                    "opponent_label": "Scrim Partner",
                    "note": "Private scrim note",
                    "payload": {
                        "gameVersion": "27.01.1",
                        "gameDuration": 1820,
                        "participants": [
                            {"teamId": 100, "championName": "Aatrox", "teamPosition": "TOP", "win": True},
                            {"teamId": 100, "championName": "LeeSin", "teamPosition": "JUNGLE", "win": True},
                            {"teamId": 100, "championName": "Ahri", "teamPosition": "MIDDLE", "win": True},
                            {"teamId": 100, "championName": "Jinx", "teamPosition": "BOTTOM", "win": True},
                            {"teamId": 100, "championName": "Thresh", "teamPosition": "UTILITY", "win": True},
                            {"teamId": 200, "championName": "Gnar", "teamPosition": "TOP", "win": False},
                            {"teamId": 200, "championName": "Vi", "teamPosition": "JUNGLE", "win": False},
                            {"teamId": 200, "championName": "Azir", "teamPosition": "MIDDLE", "win": False},
                            {"teamId": 200, "championName": "Caitlyn", "teamPosition": "BOTTOM", "win": False},
                            {"teamId": 200, "championName": "Leona", "teamPosition": "UTILITY", "win": False},
                        ],
                    },
                },
            )
            assert scrim_resp.status_code == 200, scrim_resp.text
            scrim_id = scrim_resp.json()["scrim_id"]

            bp_resp = coach_a.post(
                "/v1/playbooks/blueprints",
                json={
                    "scope": "TEAM",
                    "approve": True,
                    "title": "Alpha Front-to-Back",
                    "patch_id": "27.01",
                    "league_cohort": "ALL_TIER1",
                    "ally_slots": [
                        {"role": "TOP", "champion_id": CHAMPIONS[0], "note": "Weakside"},
                        {"role": "MIDDLE", "champion_id": CHAMPIONS[2], "note": "Control"},
                    ],
                    "win_condition": "Control dragon river 45s early",
                    "fallback_plan": "Trade cross-map herald",
                },
            )
            assert bp_resp.status_code == 201, bp_resp.text
            bp_id = bp_resp.json()["blueprint_id"]

            # Team B Coach gets 404 NOT_FOUND (masked FORBIDDEN_TEAM) across ALL Team A resources!
            b_ws = coach_b.get(f"/v1/workspaces/{ws_id}/snapshot")
            assert b_ws.status_code == 404 and b_ws.json()["error"]["code"] == "NOT_FOUND"

            b_brief = coach_b.get(f"/v1/workspaces/{ws_id}/maps/1/brief/export?audience=player&format=md")
            assert b_brief.status_code == 404 and b_brief.json()["error"]["code"] == "NOT_FOUND"

            b_scrim_list = coach_b.get("/v1/scrims")
            assert b_scrim_list.status_code == 200 and b_scrim_list.json()["scrims"] == []
            b_scrim_del = coach_b.delete(f"/v1/scrims/{scrim_id}")
            assert b_scrim_del.status_code == 404 and b_scrim_del.json()["error"]["code"] == "NOT_FOUND"

            b_bp = coach_b.get(f"/v1/playbooks/blueprints/{bp_id}")
            assert b_bp.status_code == 404 and b_bp.json()["error"]["code"] == "NOT_FOUND"

            # Close release parks traffic with 503 UNAVAILABLE until re-opened.
            close_release(cfg)
            assert coach_a.get("/ready").status_code == 503
            assert coach_a.get(f"/v1/workspaces/{ws_id}/snapshot").status_code == 503
            migrate(cfg)
            assert coach_a.get("/ready").status_code == 200
            assert coach_a.get(f"/v1/workspaces/{ws_id}/snapshot").status_code == 200
        finally:
            for cli in clients.values():
                cli.close()


def test_hosted_session_revocation_recovery_and_member_suspension(postgres, tmp_path):
    with _isolated_hosted_db(postgres.get_uri(), tmp_path) as cfg:
        migrate(cfg)
        app = create_hosted_app(cfg)
        clients = _provision_and_onboard_teams(cfg, app)
        admin_a = clients["admin_a"]
        coach_a_s1 = clients["coach_a"]

        # Open second concurrent session for Coach A.
        coach_a_s2 = _client(app)
        try:
            login2 = coach_a_s2.post("/v1/auth/login", json={"email": "coach@alpha.test", "password": PW_COACH_A})
            assert login2.status_code == 200, login2.text

            sessions = coach_a_s2.get("/v1/auth/sessions")
            assert sessions.status_code == 200
            items = sessions.json()["sessions"]
            assert len(items) == 2
            other_sid = next(item["session_id"] for item in items if not item["current"])

            # Terminate session 1 from session 2 -> session 1 immediately 401, session 2 remains valid!
            end_resp = coach_a_s2.post("/v1/auth/end", json={"session_id": other_sid, "all_sessions": False})
            assert end_resp.status_code == 200 and end_resp.json() == {"ok": True}
            assert coach_a_s1.get("/v1/demo/fixture").status_code == 401
            assert coach_a_s2.get("/v1/demo/fixture").status_code == 200

            # Admin suspends Coach A -> session 2 immediately invalidated!
            members = admin_a.get("/v1/team/members").json()["members"]
            coach_member = next(m for m in members if m["email"] == "coach@alpha.test")
            assert coach_member["revision"] == 1

            # Stale revision triggers 409 VERSION_CONFLICT.
            stale = admin_a.patch(
                f"/v1/team/members/{coach_member['member_id']}",
                json={"expected_revision": 99, "status": "SUSPENDED"},
            )
            assert stale.status_code == 409

            suspended = admin_a.patch(
                f"/v1/team/members/{coach_member['member_id']}",
                json={"expected_revision": 1, "status": "SUSPENDED"},
            )
            assert suspended.status_code == 200 and suspended.json()["status"] == "SUSPENDED"
            assert suspended.json()["revision"] == 2
            assert coach_a_s2.get("/v1/demo/fixture").status_code == 401

            # Reactivate Coach A, sign in, and test non-enumerating password recovery + reset!
            reactivated = admin_a.patch(
                f"/v1/team/members/{coach_member['member_id']}",
                json={"expected_revision": 2, "status": "ACTIVE"},
            )
            assert reactivated.status_code == 200 and reactivated.json()["revision"] == 3

            coach_a_s3 = _client(app)
            try:
                assert coach_a_s3.post(
                    "/v1/auth/login", json={"email": "coach@alpha.test", "password": PW_COACH_A}
                ).status_code == 200
                assert coach_a_s3.get("/v1/demo/fixture").status_code == 200

                # Non-enumerating recover: unknown email and real email both return { ok: true }.
                with _client(app) as anon:
                    r_unknown = anon.post("/v1/auth/recover", json={"email": "nobody@nowhere.test"})
                    assert r_unknown.status_code == 200 and r_unknown.json() == {"ok": True}

                    r_known = anon.post("/v1/auth/recover", json={"email": "coach@alpha.test"})
                    assert r_known.status_code == 200 and r_known.json() == {"ok": True}

                    rec_ticket = _latest_inbox_ticket(cfg.inbox, kind="RECOVER", email="coach@alpha.test")
                    new_pw = "RotatedCoachPassword456!"
                    reset = anon.post("/v1/auth/reset", json={"ticket": rec_ticket["token"], "password": new_pw})
                    assert reset.status_code == 200 and reset.json()["authenticated"] is True

                    # Prior session s3 immediately invalidated; old password fails; new password works!
                    assert coach_a_s3.get("/v1/demo/fixture").status_code == 401
                    assert anon.get("/v1/demo/fixture").status_code == 200
                    with _client(app) as verify_login:
                        assert verify_login.post(
                            "/v1/auth/login", json={"email": "coach@alpha.test", "password": PW_COACH_A}
                        ).status_code == 401
                        assert verify_login.post(
                            "/v1/auth/login", json={"email": "coach@alpha.test", "password": new_pw}
                        ).status_code == 200
            finally:
                coach_a_s3.close()
        finally:
            coach_a_s2.close()
            for cli in clients.values():
                cli.close()


def test_hosted_audit_integrity_deletion_tombstone_and_reconcile_restore(postgres, tmp_path):
    with (
        _isolated_hosted_db(postgres.get_uri(), tmp_path, environment="test", build="0.1.0") as src_cfg,
        _isolated_hosted_db(postgres.get_uri(), tmp_path, environment="test", build="0.1.0") as dst_cfg,
    ):
        migrate(src_cfg)
        migrate(dst_cfg)
        app = create_hosted_app(src_cfg)
        clients = _provision_and_onboard_teams(src_cfg, app)
        admin_a = clients["admin_a"]
        coach_a = clients["coach_a"]
        coach_b = clients["coach_b"]

        try:
            # Create one workspace for Team A (to be deleted) and one for Team B (to survive restore).
            create_key_a = uuid4().hex
            ws_a_body = {
                "schema_version": "1.0",
                "idempotency_key": create_key_a,
                "origin": "MANUAL",
                "manual_setup": _manual_setup("team-pine", "team-ember"),
            }
            ws_a = coach_a.post("/v1/workspaces", json=ws_a_body)
            assert ws_a.status_code == 201, ws_a.text
            ws_a_id = ws_a.json()["workspace_id"]

            ws_b = coach_b.post(
                "/v1/workspaces",
                json={
                    "schema_version": "1.0",
                    "idempotency_key": uuid4().hex,
                    "origin": "MANUAL",
                    "manual_setup": _manual_setup("team-oak", "team-ash"),
                },
            )
            assert ws_b.status_code == 201, ws_b.text
            ws_b_id = ws_b.json()["workspace_id"]

            # Create a pending invite on Team A (must be CANCELLED during reconcile_restore).
            pending_inv = admin_a.post(
                "/v1/team/invites",
                json={"email": "pending@alpha.test", "role": "VIEWER", "grants": []},
            )
            assert pending_inv.status_code == 201

            # Capture Team A session selection prior to workspace deletion.
            with psycopg.connect(src_cfg.url) as db:
                sel_before = db.execute(
                    """
                    SELECT s.selection FROM hosted.sessions s
                    JOIN hosted.members m ON m.id = s.member
                    WHERE m.team_id = 'team-alpha'
                    """
                ).fetchall()
                assert sel_before

            # Delete Team A workspace -> removes workspace, records tombstone, scrubs create receipt, invalidates sessions.
            deleted = delete_workspace(src_cfg, "team-alpha", ws_a_id)
            assert deleted["deleted"] is True and deleted["already_deleted"] is False
            assert deleted["invalidated_sessions"] >= 1
            # Idempotent second call.
            deleted_again = delete_workspace(src_cfg, "team-alpha", ws_a_id)
            assert deleted_again["deleted"] is True and deleted_again["already_deleted"] is True

            with psycopg.connect(src_cfg.url) as db:
                assert db.execute("SELECT 1 FROM public.rift_workspaces WHERE workspace_id=%s", (ws_a_id,)).fetchone() is None
                assert db.execute("SELECT team FROM hosted.deleted WHERE workspace=%s", (ws_a_id,)).fetchone() == ("team-alpha",)
                cmd_resp = db.execute(
                    "SELECT response FROM public.rift_commands WHERE operation='workspace.create' AND idempotency_key=%s",
                    (create_key_a,),
                ).fetchone()
                assert cmd_resp == ({"deleted": True},)
                sel_after = db.execute(
                    """
                    SELECT s.selection FROM hosted.sessions s
                    JOIN hosted.members m ON m.id = s.member
                    WHERE m.team_id = 'team-alpha'
                    """
                ).fetchall()
                assert sel_after == []

            # Active Team A session is genuinely invalidated immediately (401 on next request).
            assert coach_a.get("/v1/demo/fixture").status_code == 401
            assert coach_a.post("/v1/auth/login", json={"email": "coach@alpha.test", "password": PW_COACH_A}).status_code == 200

            # Replaying workspace.create with the same idempotency key fails closed with 404 (cannot recreate!).
            replay = coach_a.post("/v1/workspaces", json=ws_a_body)
            assert replay.status_code == 404 and replay.json()["error"]["code"] == "NOT_FOUND"

            # Reconcile restore from src_cfg -> dst_cfg (distinct DB & distinct installation).
            rec = reconcile_restore(dst_cfg, src_cfg)
            assert rec["ready"] is True
            assert rec["cancelled_tickets"] >= 1
            assert rec["source_installation"] != rec["target_installation"]

            with psycopg.connect(dst_cfg.url) as dst_db:
                verify_audit_integrity(dst_db)
                # All sessions wiped on target.
                assert dst_db.execute("SELECT COUNT(*) FROM hosted.sessions").fetchone()[0] == 0
                # Pending tickets cancelled.
                assert dst_db.execute("SELECT COUNT(*) FROM hosted.tickets WHERE status='PENDING'").fetchone()[0] == 0
                # Team B workspace survived; Team A deletion tombstone preserved.
                assert dst_db.execute("SELECT owner_team_id FROM public.rift_workspaces WHERE workspace_id=%s", (ws_b_id,)).fetchone() == ("team-bravo",)
                assert dst_db.execute("SELECT team FROM hosted.deleted WHERE workspace=%s", (ws_a_id,)).fetchone() == ("team-alpha",)

            # Verify retention rotation rejects <30 days and passes integrity after retiring >30-day rows.
            with pytest.raises(DomainError) as exc_short:
                retire_expired_audit(dst_cfg, retention_days=10)
            assert exc_short.value.status == 409

            with psycopg.connect(dst_cfg.url) as dst_db:
                with dst_db.transaction():
                    # Backdate first audit + checkpoint row to 45 days ago to exercise safe retirement.
                    dst_db.execute("UPDATE hosted.audit SET at = NOW() - INTERVAL '45 days' WHERE seq = 1")
                    dst_db.execute("UPDATE hosted.audit_checkpoints SET at = (SELECT at FROM hosted.audit WHERE seq = 1) WHERE seq = 1")
            retired = retire_expired_audit(dst_cfg, retention_days=30)
            assert retired["retired_rows"] == 1
            with psycopg.connect(dst_cfg.url) as dst_db:
                verify_audit_integrity(dst_db)

            # Tamper test 1: mutating a hosted.audit row triggers 409 in verify_audit_integrity & reconcile_restore.
            with psycopg.connect(src_cfg.url) as src_db:
                with src_db.transaction():
                    src_db.execute("UPDATE hosted.audit SET action = 'tampered' WHERE seq = (SELECT MAX(seq) FROM hosted.audit)")
                with pytest.raises(DomainError) as exc_tamper:
                    verify_audit_integrity(src_db)
                assert exc_tamper.value.status == 409
            with pytest.raises(DomainError) as exc_rec_tamper:
                reconcile_restore(dst_cfg, src_cfg)
            assert exc_rec_tamper.value.status == 409

            # Tamper test 2: deleting a checkpoint row on dst_cfg triggers 409.
            with psycopg.connect(dst_cfg.url) as dst_db:
                with dst_db.transaction():
                    dst_db.execute("DELETE FROM hosted.audit_checkpoints WHERE seq = (SELECT MAX(seq) FROM hosted.audit_checkpoints)")
                with pytest.raises(DomainError) as exc_cp:
                    verify_audit_integrity(dst_db)
                assert exc_cp.value.status == 409

            # Tamper test 3: verify_history rejects reverting a REMOVED member.
            with (
                _isolated_hosted_db(postgres.get_uri(), tmp_path, environment="test", build="0.1.0") as db1,
                _isolated_hosted_db(postgres.get_uri(), tmp_path, environment="test", build="0.1.0") as db2,
            ):
                migrate(db1)
                migrate(db2)
                p1 = provision_team(
                    db1,
                    team_id="team-x",
                    team_label="Team X",
                    organization_id="org-x",
                    organization_name="Org X",
                    admin_email="admin@x.test",
                )
                app1 = create_hosted_app(db1)
                with _client(app1) as c_admin:
                    c_admin.post("/v1/auth/accept", json={"ticket": _read_inbox_ticket(db1.inbox, p1["ticket_id"])["token"], "password": PW_ADMIN_A})
                    inv = c_admin.post("/v1/team/invites", json={"email": "v@x.test", "role": "VIEWER", "grants": []}).json()
                    with _client(app1) as c_viewer:
                        c_viewer.post("/v1/auth/accept", json={"ticket": _read_inbox_ticket(db1.inbox, inv["ticket_id"])["token"], "password": PW_VIEWER_A})
                    # Sync db1 -> db2 BEFORE removing member.
                    reconcile_restore(db2, db1)
                    # Now remove member on db2 directly (simulate newer db2 than older snapshot db1).
                    members = c_admin.get("/v1/team/members").json()["members"]
                    v_member = next(m for m in members if m["email"] == "v@x.test")
                    with psycopg.connect(db2.url) as conn2:
                        with conn2.transaction():
                            conn2.execute("UPDATE hosted.members SET status='REMOVED', revision=revision+1 WHERE id=%s", (v_member["member_id"],))
                    # Attempting to restore older db1 (ACTIVE) onto db2 (REMOVED) MUST fail 409!
                    with psycopg.connect(db1.url) as c1, psycopg.connect(db2.url) as c2:
                        with pytest.raises(DomainError) as exc_hist:
                            verify_history(c1, c2)
                        assert exc_hist.value.status == 409
        finally:
            for cli in clients.values():
                cli.close()


def test_hosted_team_switch_logout_admin_guard_and_local_default(postgres, tmp_path, monkeypatch, capsys):
    from rift_oracle.app import create_app
    from rift_oracle.hosted_ops import main as ops_main

    # 1. Default LOCAL_LOOPBACK mode remains 100% preserved without hosted configuration.
    with TestClient(create_app(postgres.get_uri())) as local_client:
        me = local_client.get("/v1/auth/me")
        assert me.status_code == 200
        assert me.json()["auth_mode"] == "LOCAL_LOOPBACK"
        assert me.json()["authenticated"] is True

    # 2. Multi-team switch, logout, last-admin guard, and hosted_ops CLI verify-audit.
    with _isolated_hosted_db(postgres.get_uri(), tmp_path) as cfg:
        migrate(cfg)
        app = create_hosted_app(cfg)
        clients = _provision_and_onboard_teams(cfg, app)
        admin_a = clients["admin_a"]
        admin_b = clients["admin_b"]
        coach_a = clients["coach_a"]
        try:
            # Admin A cannot suspend/remove the last active MEMBERSHIP_ADMIN on team-alpha.
            a_members = admin_a.get("/v1/team/members").json()["members"]
            admin_a_row = next(m for m in a_members if m["email"] == "admin@alpha.test")
            block = admin_a.patch(
                f"/v1/team/members/{admin_a_row['member_id']}",
                json={"expected_revision": admin_a_row["revision"], "status": "SUSPENDED"},
            )
            assert block.status_code == 409

            # Admin B invites Coach A to Team Bravo as ANALYST; Coach A redeems and switches teams.
            inv_b = admin_b.post(
                "/v1/team/invites",
                json={"email": "coach@alpha.test", "role": "ANALYST", "grants": []},
            )
            assert inv_b.status_code == 201
            with _client(app) as accept_b:
                acc = accept_b.post(
                    "/v1/auth/accept",
                    json={"ticket": _read_inbox_ticket(cfg.inbox, inv_b.json()["ticket_id"])["token"], "password": PW_COACH_A},
                )
                assert acc.status_code == 200
                assert acc.json()["principal"]["team_id"] == "team-bravo"
                assert acc.json()["principal"]["role"] == "ANALYST"
                assert len(acc.json()["memberships"]) == 2

                with psycopg.connect(cfg.url) as db:
                    sel1 = db.execute("SELECT selection FROM hosted.sessions ORDER BY created_at DESC LIMIT 1").fetchone()[0]

                switched = accept_b.post("/v1/auth/team-switch", json={"team_id": "team-alpha"})
                assert switched.status_code == 200
                assert switched.json()["principal"]["team_id"] == "team-alpha"
                assert switched.json()["principal"]["role"] == "COACH"

                with psycopg.connect(cfg.url) as db:
                    sel2 = db.execute("SELECT selection FROM hosted.sessions ORDER BY created_at DESC LIMIT 1").fetchone()[0]
                assert sel2 != sel1

                # Switching to an unauthorized team is masked as 404 NOT_FOUND.
                denied_sw = accept_b.post("/v1/auth/team-switch", json={"team_id": "team-nonexistent"})
                assert denied_sw.status_code == 404 and denied_sw.json()["error"]["code"] == "NOT_FOUND"

                # Logout deletes session row and invalidates further requests.
                out = accept_b.post("/v1/auth/logout", json={})
                assert out.status_code == 200 and out.json()["authenticated"] is False
                assert accept_b.get("/v1/demo/fixture").status_code == 401

            # CLI verify-audit succeeds on healthy DB.
            monkeypatch.setenv("RIFT_DATABASE_URL", cfg.url)
            monkeypatch.setenv("RIFT_HOSTED_ORIGIN", cfg.origin)
            monkeypatch.setenv("RIFT_HOSTED_INBOX", str(cfg.inbox))
            monkeypatch.setenv("RIFT_HOSTED_ENV", cfg.environment)
            monkeypatch.setenv("RIFT_HOSTED_BUILD", cfg.build)
            assert ops_main(["verify-audit"]) == 0
            cli_out = json.loads(capsys.readouterr().out)
            assert cli_out["audit_rows"] == cli_out["checkpoints"]
        finally:
            for cli in clients.values():
                cli.close()


def test_self_hosted_deployment_configs_and_hygiene():
    compose_text = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    nginx_text = (ROOT / "deploy/nginx.conf").read_text(encoding="utf-8")
    dockerfile_text = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    deploy_doc = (ROOT / "docs/DEPLOY.md").read_text(encoding="utf-8")

    # 1. docker-compose.yml binds nginx strictly to 127.0.0.1:8080:8080 and publishes zero db/api ports.
    assert "127.0.0.1:8080:8080" in compose_text
    assert "0.0.0.0:8080" not in compose_text
    db_section = compose_text.split("  api:")[0]
    assert "ports:" not in db_section
    assert "5432:5432" not in compose_text
    assert "${POSTGRES_PASSWORD:?" in compose_text
    assert "RIFT_MODE: hosted" in compose_text
    assert "RIFT_TRUST_PROXY_PROTO: \"1\"" in compose_text

    # 2. deploy/nginx.conf sets client_max_body_size >= 1m, Cache-Control: no-store on API, and preserves image caching.
    body_match = re.search(r"client_max_body_size\s+(\d+)([mMkK])\s*;", nginx_text)
    assert body_match is not None
    size_val, unit = int(body_match.group(1)), body_match.group(2).lower()
    size_bytes = size_val * (1024 * 1024 if unit == "m" else 1024)
    assert size_bytes >= 1024 * 1024
    assert 'Cache-Control "no-store"' in nginx_text
    assert "X-Forwarded-Proto https" in nginx_text
    assert "X-Frame-Options" in nginx_text and "DENY" in nginx_text
    assert "X-Content-Type-Options" in nginx_text and "nosniff" in nginx_text
    img_block = re.search(r"location\s+/v1/catalog/images/\s*\{([^}]*)\}", nginx_text, re.DOTALL)
    assert img_block is not None
    assert "proxy_pass http://api:8000;" in img_block.group(1)
    assert "no-store" not in img_block.group(1)
    v1_block = re.search(r"location\s+/v1/\s*\{([^}]*)\}", nginx_text, re.DOTALL)
    assert v1_block is not None
    assert "proxy_hide_header Cache-Control;" in v1_block.group(1)

    # 3. Dockerfile copies AGPLv3 notices before pip install, builds frontend, runs as non-root kairon user, uses hosted factory.
    assert "USER kairon" in dockerfile_text
    assert "rift_oracle.hosted:create_hosted_app_from_env" in dockerfile_text
    assert "chmod 0700 /var/lib/kairon/inbox" in dockerfile_text
    pip_pos = dockerfile_text.index("RUN pip install")
    for notice_file in ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md"):
        assert notice_file in dockerfile_text[:pip_pos], f"{notice_file} must be copied before pip install"

    # 4. DEPLOY.md documents tailscale serve, migrate, provision-team, close-release, reconcile-restore, and session invalidation.
    for token in ("tailscale serve", "hosted_ops migrate", "provision-team", "close-release", "reconcile-restore", "delete-workspace", "invalidates active team sessions"):
        assert token in deploy_doc


def test_wf119_f2_cross_tenant_invite_takeover_and_disabled_user_protection(postgres, tmp_path):
    with _isolated_hosted_db(postgres.get_uri(), tmp_path) as cfg:
        migrate(cfg)
        app = create_hosted_app(cfg)
        clients = _provision_and_onboard_teams(cfg, app)
        admin_b = clients["admin_b"]
        try:
            # Team B invites existing Team A Coach; wrong password MUST return 401 and preserve Coach A's password.
            inv = admin_b.post(
                "/v1/team/invites",
                json={"email": "coach@alpha.test", "role": "ANALYST", "grants": []},
            )
            assert inv.status_code == 201
            token = _read_inbox_ticket(cfg.inbox, inv.json()["ticket_id"])["token"]

            with _client(app) as attacker:
                hijack = attacker.post(
                    "/v1/auth/accept",
                    json={"ticket": token, "password": "AttackerHijackPassword999!", "display_name": "Hijacked"},
                )
                assert hijack.status_code == 401
                assert hijack.json()["error"]["code"] == "UNAUTHENTICATED"

            # Coach A's real password still works; hijacker password fails.
            with _client(app) as verify:
                assert verify.post(
                    "/v1/auth/login",
                    json={"email": "coach@alpha.test", "password": "AttackerHijackPassword999!"},
                ).status_code == 401
                assert verify.post(
                    "/v1/auth/login",
                    json={"email": "coach@alpha.test", "password": PW_COACH_A},
                ).status_code == 200

            # Redeeming with Coach A's real existing password succeeds without changing password_hash.
            with psycopg.connect(cfg.url) as db:
                hash_before = db.execute(
                    "SELECT password_hash FROM public.rift_users WHERE email = 'coach@alpha.test'"
                ).fetchone()[0]
            with _client(app) as legitimate:
                ok = legitimate.post("/v1/auth/accept", json={"ticket": token, "password": PW_COACH_A})
                assert ok.status_code == 200
                assert ok.json()["principal"]["team_id"] == "team-bravo"
            with psycopg.connect(cfg.url) as db:
                hash_after = db.execute(
                    "SELECT password_hash FROM public.rift_users WHERE email = 'coach@alpha.test'"
                ).fetchone()[0]
            assert hash_after == hash_before

            # Globally DISABLED user invited to another team fails 401 and stays DISABLED.
            with psycopg.connect(cfg.url) as db:
                with db.transaction():
                    db.execute("UPDATE public.rift_users SET status = 'DISABLED' WHERE email = 'viewer@alpha.test'")
            inv_disabled = admin_b.post(
                "/v1/team/invites",
                json={"email": "viewer@alpha.test", "role": "VIEWER", "grants": []},
            )
            assert inv_disabled.status_code == 201
            disabled_tok = _read_inbox_ticket(cfg.inbox, inv_disabled.json()["ticket_id"])["token"]
            with _client(app) as disabled_cli:
                denied = disabled_cli.post(
                    "/v1/auth/accept",
                    json={"ticket": disabled_tok, "password": PW_VIEWER_A},
                )
                assert denied.status_code == 401
            with psycopg.connect(cfg.url) as db:
                status_after = db.execute(
                    "SELECT status FROM public.rift_users WHERE email = 'viewer@alpha.test'"
                ).fetchone()[0]
            assert status_after == "DISABLED"
        finally:
            for cli in clients.values():
                cli.close()


def test_wf119_f3_ticket_rate_limits_zero_scrypt_and_recover_cooldown(postgres, tmp_path, monkeypatch):
    import rift_oracle.hosted_store as hs

    with _isolated_hosted_db(postgres.get_uri(), tmp_path) as cfg:
        migrate(cfg)
        app = create_hosted_app(cfg)
        clients = _provision_and_onboard_teams(cfg, app)
        try:
            # 1. Invalid random tokens on /accept and /reset return 401 with ZERO scrypt hash_password calls.
            hash_calls = []
            real_hash = hs.hash_password

            def spy_hash(pw: str) -> str:
                hash_calls.append(pw)
                return real_hash(pw)

            monkeypatch.setattr(hs, "hash_password", spy_hash)

            with _client(app) as anon:
                for i in range(10):
                    r = anon.post(
                        "/v1/auth/accept",
                        json={"ticket": f"invalid-accept-token-{i:02d}-padding", "password": "ValidLengthPassword123!"},
                    )
                    assert r.status_code == 401
                assert len(hash_calls) == 0
                r_accept_429 = anon.post(
                    "/v1/auth/accept",
                    json={"ticket": "invalid-accept-token-99-padding", "password": "ValidLengthPassword123!"},
                )
                assert r_accept_429.status_code == 429
                assert r_accept_429.json()["error"]["code"] == "RATE_LIMITED"
                assert int(r_accept_429.headers["retry-after"]) >= 1

                for i in range(10):
                    r = anon.post(
                        "/v1/auth/reset",
                        json={"ticket": f"invalid-reset-token-{i:02d}-padding", "password": "ValidLengthPassword123!"},
                    )
                    assert r.status_code == 401
                assert len(hash_calls) == 0
                r_reset_429 = anon.post(
                    "/v1/auth/reset",
                    json={"ticket": "invalid-reset-token-99-padding", "password": "ValidLengthPassword123!"},
                )
                assert r_reset_429.status_code == 429
                assert r_reset_429.json()["error"]["code"] == "RATE_LIMITED"
                assert int(r_reset_429.headers["retry-after"]) >= 1

                # 2. Repeat /v1/auth/recover within 5 min keeps existing ticket, writes 1 inbox file, and throttles after 10 calls.
                rec_files_before = set(cfg.inbox.glob("rec-*.json"))
                assert rec_files_before == set()
                for _ in range(10):
                    r = anon.post("/v1/auth/recover", json={"email": "coach@alpha.test"})
                    assert r.status_code == 200 and r.json() == {"ok": True}
                rec_files_after = list(cfg.inbox.glob("rec-*.json"))
                assert len(rec_files_after) == 1
                with psycopg.connect(cfg.url) as db:
                    pending_rows = db.execute(
                        "SELECT id, status FROM hosted.tickets WHERE kind = 'RECOVER' AND email = 'coach@alpha.test'"
                    ).fetchall()
                    assert len(pending_rows) == 1 and pending_rows[0][1] == "PENDING"
                    audit_count = db.execute(
                        "SELECT COUNT(*) FROM hosted.audit WHERE action = 'recover.request'"
                    ).fetchone()[0]
                    assert audit_count == 1
                r_recover_429 = anon.post("/v1/auth/recover", json={"email": "coach@alpha.test"})
                assert r_recover_429.status_code == 429
                assert r_recover_429.json()["error"]["code"] == "RATE_LIMITED"
                assert int(r_recover_429.headers["retry-after"]) >= 1
        finally:
            for cli in clients.values():
                cli.close()


def test_wf119_f4_hosted_export_grants_and_viewer_legacy_export_block(postgres, tmp_path):
    with _isolated_hosted_db(postgres.get_uri(), tmp_path) as cfg:
        migrate(cfg)
        app = create_hosted_app(cfg)
        clients = _provision_and_onboard_teams(cfg, app)
        admin_a = clients["admin_a"]
        coach_a = clients["coach_a"]
        viewer_a = clients["viewer_a"]
        coach_no_grants = _client(app)
        try:
            # Invite second Coach on Team A with grants=[]
            inv = admin_a.post(
                "/v1/team/invites",
                json={"email": "coach-nogrants@alpha.test", "role": "COACH", "grants": []},
            )
            assert inv.status_code == 201
            assert coach_no_grants.post(
                "/v1/auth/accept",
                json={
                    "ticket": _read_inbox_ticket(cfg.inbox, inv.json()["ticket_id"])["token"],
                    "password": "CoachNoGrantsPassword123!",
                    "display_name": "Coach NoGrants",
                },
            ).status_code == 200

            # Coach A creates workspace, activates plan, issues brief.
            ws_resp = coach_a.post(
                "/v1/workspaces",
                json={"schema_version": "1.0", "idempotency_key": uuid4().hex, "origin": "MANUAL", "manual_setup": _manual_setup()},
            )
            assert ws_resp.status_code == 201
            state = _complete_draft_and_activate(coach_a, ws_resp.json())
            ws_id = state["workspace_id"]
            issued = coach_a.post(f"/v1/workspaces/{ws_id}/maps/1/brief/issue", json=command(state))
            assert issued.status_code == 200

            # Coach with grants=[] gets 403 FORBIDDEN_ROLE on staff brief, player brief, and legacy /export.
            r_staff = coach_no_grants.get(f"/v1/workspaces/{ws_id}/maps/1/brief/export?audience=staff&format=md")
            assert r_staff.status_code == 403 and r_staff.json()["error"]["code"] == "FORBIDDEN_ROLE"
            r_player = coach_no_grants.get(f"/v1/workspaces/{ws_id}/maps/1/brief/export?audience=player&format=md")
            assert r_player.status_code == 403 and r_player.json()["error"]["code"] == "FORBIDDEN_ROLE"
            r_legacy = coach_no_grants.post(
                f"/v1/workspaces/{ws_id}/export",
                json={"format": "MARKDOWN", "scope": "FULL_BRIEF"},
            )
            assert r_legacy.status_code == 403 and r_legacy.json()["error"]["code"] == "FORBIDDEN_ROLE"

            # Coach A with grants=["EXPORT_STAFF", "EXPORT_PLAYERS"] gets 200 on all three.
            assert coach_a.get(f"/v1/workspaces/{ws_id}/maps/1/brief/export?audience=staff&format=md").status_code == 200
            assert coach_a.get(f"/v1/workspaces/{ws_id}/maps/1/brief/export?audience=player&format=md").status_code == 200
            assert coach_a.post(
                f"/v1/workspaces/{ws_id}/export",
                json={"format": "MARKDOWN", "scope": "FULL_BRIEF"},
            ).status_code == 200

            # Hosted VIEWER gets 403 FORBIDDEN_ROLE on legacy /export.
            v_legacy = viewer_a.post(
                f"/v1/workspaces/{ws_id}/export",
                json={"format": "MARKDOWN", "scope": "FULL_BRIEF"},
            )
            assert v_legacy.status_code == 403 and v_legacy.json()["error"]["code"] == "FORBIDDEN_ROLE"
        finally:
            coach_no_grants.close()
            for cli in clients.values():
                cli.close()


def test_wf119_f6_corrupted_source_overlap_and_proxy_ip_login_isolation(postgres, tmp_path):
    # 1. Corrupted source_db with workspace in BOTH hosted.deleted and public.rift_workspaces fails 409 even on fresh target DB!
    with (
        _isolated_hosted_db(postgres.get_uri(), tmp_path, environment="test", build="0.1.0") as src_cfg,
        _isolated_hosted_db(postgres.get_uri(), tmp_path, environment="test", build="0.1.0") as fresh_dst_cfg,
    ):
        migrate(src_cfg)
        migrate(fresh_dst_cfg)
        app = create_hosted_app(src_cfg)
        clients = _provision_and_onboard_teams(src_cfg, app)
        try:
            ws = clients["coach_a"].post(
                "/v1/workspaces",
                json={"schema_version": "1.0", "idempotency_key": uuid4().hex, "origin": "MANUAL", "manual_setup": _manual_setup()},
            )
            assert ws.status_code == 201
            ws_id = ws.json()["workspace_id"]
            # Corrupt source_db: insert ws_id into hosted.deleted while it still exists in public.rift_workspaces.
            with psycopg.connect(src_cfg.url) as src_db:
                with src_db.transaction():
                    src_db.execute("INSERT INTO hosted.deleted (workspace, team) VALUES (%s, 'team-alpha')", (ws_id,))
            with psycopg.connect(src_cfg.url) as src_db, psycopg.connect(fresh_dst_cfg.url) as dst_db:
                with pytest.raises(DomainError) as exc_v:
                    verify_history(src_db, dst_db)
                assert exc_v.value.status == 409
                assert exc_v.value.code == "HISTORY_INTEGRITY_VIOLATION"
            with pytest.raises(DomainError) as exc_r:
                reconcile_restore(fresh_dst_cfg, src_cfg)
            assert exc_r.value.status == 409
            assert exc_r.value.code == "HISTORY_INTEGRITY_VIOLATION"
        finally:
            for cli in clients.values():
                cli.close()

    # 2. Behind trust_proxy_proto=True, distinct X-Real-IP clients have independent login attempt buckets.
    with _isolated_hosted_db(postgres.get_uri(), tmp_path, trust_proxy=True) as proxy_cfg:
        migrate(proxy_cfg)
        proxy_app = create_hosted_app(proxy_cfg)
        clients = _provision_and_onboard_teams(proxy_cfg, proxy_app)
        try:
            with TestClient(proxy_app, base_url="http://club.kairon.test") as c:
                # Attacker on IP 1 exhausts the 30-attempt IP window across multiple emails -> IP 1 locked out (429).
                for i in range(30):
                    r = c.post(
                        "/v1/auth/login",
                        json={"email": f"probe{i % 5}@alpha.test", "password": "WrongPassword12345!"},
                        headers={"Origin": ORIGIN, "X-Forwarded-Proto": "https", "X-Real-IP": "100.64.0.10"},
                    )
                    assert r.status_code == 401
                locked = c.post(
                    "/v1/auth/login",
                    json={"email": "coach@bravo.test", "password": PW_COACH_B},
                    headers={"Origin": ORIGIN, "X-Forwarded-Proto": "https", "X-Real-IP": "100.64.0.10"},
                )
                assert locked.status_code == 429 and locked.json()["error"]["code"] == "RATE_LIMITED"

                # Legitimate user on distinct X-Real-IP 100.64.0.20 logs in cleanly with 200!
                ok = c.post(
                    "/v1/auth/login",
                    json={"email": "coach@bravo.test", "password": PW_COACH_B},
                    headers={"Origin": ORIGIN, "X-Forwarded-Proto": "https", "X-Real-IP": "100.64.0.20"},
                )
                assert ok.status_code == 200 and ok.json()["authenticated"] is True
        finally:
            for cli in clients.values():
                cli.close()


def test_wf122_provision_active_member_per_judge_isolation_and_concurrent_replay(postgres, tmp_path):
    with _isolated_hosted_db(postgres.get_uri(), tmp_path) as cfg:
        migrate(cfg)
        j1 = provision_active_member(
            cfg,
            team_id="judge-01",
            team_label="Judge 01",
            organization_id="org-judges",
            organization_name="Hackathon Judges",
            email="judge01@demo.test",
            password="JudgeOneStrongPassword!123",
            display_name="Judge 01",
            role="COACH",
            grants=["EXPORT_STAFF", "EXPORT_PLAYERS"],
        )
        j2 = provision_active_member(
            cfg,
            team_id="judge-02",
            team_label="Judge 02",
            organization_id="org-judges",
            organization_name="Hackathon Judges",
            email="judge02@demo.test",
            password="JudgeTwoStrongPassword!456",
            display_name="Judge 02",
            role="COACH",
            grants=["EXPORT_STAFF", "EXPORT_PLAYERS"],
        )
        assert j1["status"] == "ACTIVE" and j1["created_team"] is True
        assert j1["grants"] == ["EXPORT_PLAYERS", "EXPORT_STAFF"]
        assert "password" not in j1
        assert j2["team_id"] == "judge-02" and j2["created_team"] is True

        # Reject duplicate membership or mismatched password on existing email without overwriting.
        with pytest.raises(DomainError) as dup_exc:
            provision_active_member(
                cfg,
                team_id="judge-01",
                team_label="Judge 01",
                organization_id="org-judges",
                organization_name="Hackathon Judges",
                email="judge01@demo.test",
                password="JudgeOneStrongPassword!123",
            )
        assert dup_exc.value.status == 409
        with pytest.raises(DomainError) as pw_exc:
            provision_active_member(
                cfg,
                team_id="judge-03",
                team_label="Judge 03",
                organization_id="org-judges",
                organization_name="Hackathon Judges",
                email="judge01@demo.test",
                password="WrongOtherPassword!789",
            )
        assert pw_exc.value.status == 401

        app = create_hosted_app(cfg)
        with (
            TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN}) as c1,
            TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN}) as c2,
        ):
            l1 = c1.post("/v1/auth/login", json={"email": "judge01@demo.test", "password": "JudgeOneStrongPassword!123"})
            l2 = c2.post("/v1/auth/login", json={"email": "judge02@demo.test", "password": "JudgeTwoStrongPassword!456"})
            assert l1.status_code == 200 and l1.json()["principal"]["team_id"] == "judge-01"
            assert l2.status_code == 200 and l2.json()["principal"]["team_id"] == "judge-02"
            assert "MEMBERSHIP_ADMIN" not in l1.json()["grants"]

            # No MEMBERSHIP_ADMIN access.
            assert c1.get("/v1/team/members").status_code == 403

            # Isolated workspaces + both Staff and Player briefs permitted by EXPORT_STAFF/EXPORT_PLAYERS grants.
            w1 = c1.post(
                "/v1/workspaces",
                json={"schema_version": "1.0", "idempotency_key": uuid4().hex, "origin": "MANUAL", "manual_setup": _manual_setup()},
            )
            w2 = c2.post(
                "/v1/workspaces",
                json={"schema_version": "1.0", "idempotency_key": uuid4().hex, "origin": "MANUAL", "manual_setup": _manual_setup()},
            )
            assert w1.status_code == 201 and w2.status_code == 201
            state1 = _complete_draft_and_activate(c1, w1.json())
            ws1, ws2 = state1["workspace_id"], w2.json()["workspace_id"]
            assert c1.get(f"/v1/workspaces/{ws2}").status_code == 404
            assert c2.get(f"/v1/workspaces/{ws1}").status_code == 404
            assert c1.post(f"/v1/workspaces/{ws1}/maps/1/brief/issue", json=command(state1)).status_code == 200
            assert c1.get(f"/v1/workspaces/{ws1}/maps/1/brief/export?audience=staff&format=md").status_code == 200
            assert c1.get(f"/v1/workspaces/{ws1}/maps/1/brief/export?audience=player&format=md").status_code == 200
            assert c1.post(f"/v1/workspaces/{ws1}/export", json={"format": "MARKDOWN", "scope": "FULL_BRIEF"}).status_code == 200

            # Concurrent timed_replay sessions remain strictly isolated between judges.
            r1 = c1.post("/v1/retrospective/replay", json={"source": "SYNTHETIC"})
            r2 = c2.post("/v1/retrospective/replay", json={"source": "SYNTHETIC"})
            assert r1.status_code == 201 and r2.status_code == 201
            s1, s2 = r1.json()["session_id"], r2.json()["session_id"]
            assert s1 != s2
            assert c2.post(f"/v1/retrospective/replay/{s2}", json={"command": "play"}).status_code == 200
            # Judge 1's replay is still active and undisturbed.
            chk1 = c1.get(f"/v1/retrospective/replay/{s1}")
            assert chk1.status_code == 200 and chk1.json()["session_id"] == s1
            # Cross-team replay access is masked as 404 NOT_FOUND.
            assert c1.get(f"/v1/retrospective/replay/{s2}").status_code == 404

        with psycopg.connect(cfg.url) as db:
            integrity = verify_audit_integrity(db)
            assert integrity["audit_rows"] == integrity["checkpoints"] >= 4


def test_wf122_hosted_demo_env_catalog_fallback_and_deploy_hardening(postgres, tmp_path, monkeypatch):
    with _isolated_hosted_db(postgres.get_uri(), tmp_path) as cfg:
        migrate(cfg)
        custom_cat = tmp_path / "riot" / "catalog.sqlite3"
        monkeypatch.setenv("RIFT_DATABASE_URL", cfg.url)
        monkeypatch.setenv("RIFT_HOSTED_ORIGIN", cfg.origin)
        monkeypatch.setenv("RIFT_HOSTED_INBOX", str(cfg.inbox))
        monkeypatch.setenv("RIFT_HOSTED_ENV", cfg.environment)
        monkeypatch.setenv("RIFT_HOSTED_BUILD", cfg.build)
        monkeypatch.delenv("RIFT_CATALOG_PATH", raising=False)
        monkeypatch.setenv("RIFT_RIOT_CATALOG_PATH", str(custom_cat))
        monkeypatch.setenv("RIFT_API_ONLY", "1")
        app = create_hosted_app_from_env()
        assert app.state.store.catalog_path == custom_cat

    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "groupadd -r -g 10001 kairon" in dockerfile
    assert "useradd -r -u 10001 -g 10001" in dockerfile

    nginx_conf = (ROOT / "deploy/nginx.conf").read_text(encoding="utf-8")
    assert "set_real_ip_from 127.0.0.1;" in nginx_conf
    assert "set_real_ip_from ::1;" in nginx_conf
    assert "set_real_ip_from 172.30.0.0/24;" in nginx_conf
    assert "real_ip_header X-Forwarded-For;" in nginx_conf
    assert "real_ip_recursive on;" in nginx_conf
    assert "proxy_set_header X-Real-IP $remote_addr;" in nginx_conf
    assert "proxy_set_header X-Forwarded-For $remote_addr;" in nginx_conf
    assert 'proxy_set_header CF-Connecting-IP "";' in nginx_conf

    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert "subnet: 172.30.0.0/24" in compose
    assert "RIFT_CATALOG_PATH" in compose
    assert "RATE_LIMIT_RPM" in compose

    demo_compose = (ROOT / "docker-compose.demo.yml").read_text(encoding="utf-8")
    assert "ports: !reset []" in demo_compose
    assert "RATE_LIMIT_RPM:-600" in demo_compose
    assert ":/data:ro" in demo_compose

    caddyfile = (ROOT / "deploy/Caddyfile.demo").read_text(encoding="utf-8")
    assert "trusted_proxies static " in caddyfile
    assert "trusted_proxies_strict" in caddyfile
    assert "client_ip_headers CF-Connecting-IP\n" in caddyfile
    assert "header_up X-Forwarded-For {client_ip}" in caddyfile
    assert "header_up -CF-Connecting-IP" in caddyfile
    assert "header_up -X-Real-IP" in caddyfile
    assert "reverse_proxy nginx:8080" in caddyfile
    for cidr in (
        "173.245.48.0/20",
        "103.21.244.0/22",
        "103.22.200.0/22",
        "103.31.4.0/22",
        "141.101.64.0/18",
        "108.162.192.0/18",
        "190.93.240.0/20",
        "188.114.96.0/20",
        "197.234.240.0/22",
        "198.41.128.0/17",
        "162.158.0.0/15",
        "104.16.0.0/13",
        "104.24.0.0/14",
        "172.64.0.0/13",
        "131.0.72.0/22",
        "2400:cb00::/32",
        "2606:4700::/32",
        "2803:f800::/32",
        "2405:b500::/32",
        "2405:8100::/32",
        "2a06:98c0::/29",
        "2c0f:f248::/32",
    ):
        assert cidr in caddyfile
    trusted_line = next(line for line in caddyfile.splitlines() if "trusted_proxies static " in line)
    for forbidden in ("0.0.0.0/0", "::/0", "127.0.0.1", "172.30.0.0/24", "private_ranges"):
        assert forbidden not in trusted_line
