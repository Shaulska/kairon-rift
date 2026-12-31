"""Regression coverage for the 6 PR 1 core backend and runtime bugfixes."""
from __future__ import annotations

from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from rift_oracle.app import create_app
from rift_oracle.scouting import _synthetic_scouting_payload, populate_scouting_db
from rift_oracle.timed_replay import ReplayObserver
from test_assessment import INTENT
from test_connected_workflow import activate, command, lock, post, seek
from test_series_roster import _players, _select, _start
from test_stage04_shared_workspace import _bearer, _ephemeral_tokens, _shared_config


def _build_local_scouting_sqlite(path: Path) -> Path:
    payload = _synthetic_scouting_payload()
    with sqlite3.connect(path) as conn:
        populate_scouting_db(conn, payload)
    return path


def test_bug1_draft_forge_binds_real_scouting_team_id_with_regime_and_as_known_then(postgres, tmp_path):
    """Bug 1: Draft Forge resolves scouting_team_id directly from local SQLite OR synthetic fixture."""
    db_path = _build_local_scouting_sqlite(tmp_path / "scouting_stage02.sqlite")
    # The fictional C01 series must not depend on the developer's installed Riot catalog.
    offline = tmp_path / "no-catalog.sqlite"
    with TestClient(create_app(postgres.get_uri(), scouting_db_path=db_path, catalog_path=offline)) as client:
        assert not client.app.state.scouting.synthetic
        res = client.post(
            "/v1/draft-forge/evaluate",
            json={
                "opponent_frame": {"mode": "WORKSPACE_SCOUTING", "scouting_team_id": "team-ember"},
                "next_role": "TOP",
            },
        )
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["scouting_picks"], "Expected scouting picks from local SQLite opponent profile"
        assert "C01" in data["scouting_picks"] or "C07" in data["scouting_picks"]

        # Regime filter (from_patch) is respected: filtering past all available maps yields empty scouting_picks.
        empty_era = client.post(
            "/v1/draft-forge/evaluate",
            json={
                "from_patch": "27.01",
                "opponent_frame": {"mode": "WORKSPACE_SCOUTING", "scouting_team_id": "team-ember"},
                "next_role": "TOP",
            },
        )
        assert empty_era.status_code == 200, empty_era.text
        assert empty_era.json()["scouting_picks"] == []

        # Unknown scouting_team_id returns 404 cleanly.
        missing = client.post(
            "/v1/draft-forge/evaluate",
            json={
                "opponent_frame": {"mode": "WORKSPACE_SCOUTING", "scouting_team_id": "unknown-team-999"},
                "next_role": "TOP",
            },
        )
        assert missing.status_code == 404

    # Synthetic fallback + backward-compatible workspace_id-only mode also work cleanly.
    with TestClient(create_app(postgres.get_uri(), catalog_path=offline)) as syn_client:
        ws = _start(syn_client)
        compat = syn_client.post(
            "/v1/draft-forge/evaluate",
            json={
                "opponent_frame": {"mode": "WORKSPACE_SCOUTING", "workspace_id": ws["workspace_id"]},
                "next_role": "TOP",
            },
        )
        assert compat.status_code == 200, compat.text
        assert compat.json()["scouting_picks"]
        assert compat.json()["workspace_range"]["model_id"] == "M02_L2_cond"

        direct_syn = syn_client.post(
            "/v1/draft-forge/evaluate",
            json={
                "opponent_frame": {"mode": "WORKSPACE_SCOUTING", "scouting_team_id": "team-ember"},
                "next_role": "TOP",
            },
        )
        assert direct_syn.status_code == 200, direct_syn.text
        assert direct_syn.json()["scouting_picks"]


def test_bug2_draft_forge_auto_selects_first_unfilled_role_when_next_role_none(client):
    """Bug 2: evaluate_forge infers the first unfilled canonical role when next_role is omitted/None."""
    canonical = ["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT"]
    slots: list[dict[str, str]] = []
    for idx, expected_role in enumerate(canonical):
        res = client.post(
            "/v1/draft-forge/evaluate",
            json={"ally_slots": slots, "next_role": None},
        )
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["active_role"] == expected_role
        assert len(body["candidates"]) > 0
        slots.append({"role": expected_role, "champion_id": f"C{idx + 1:02}"})

    # When all 5 roles are filled, active_role is None and candidates is empty without crashing.
    full = client.post(
        "/v1/draft-forge/evaluate",
        json={"ally_slots": slots, "next_role": None},
    )
    assert full.status_code == 200, full.text
    assert full.json()["active_role"] is None
    assert full.json()["candidates"] == []

    # Filling TOP + MIDDLE out of order infers JUNGLE first.
    skipped = client.post(
        "/v1/draft-forge/evaluate",
        json={
            "ally_slots": [
                {"role": "TOP", "champion_id": "C01"},
                {"role": "MIDDLE", "champion_id": "C03"},
            ],
        },
    )
    assert skipped.status_code == 200, skipped.text
    assert skipped.json()["active_role"] == "JUNGLE"
    assert len(skipped.json()["candidates"]) > 0


def test_bug3_soft_manual_draft_edit_after_assessment_preserves_legality_and_readiness(client):
    """Bug 3: Direct draft action after assessment transitions softly to manual_draft + assessment_stale."""
    snap = _start(client)
    route = f"/v1/workspaces/{snap['workspace_id']}"
    players = _players()
    players[1]["champion_ids"].append("C08")
    snap = post(client, route + "/lineup", _select(snap, players=players))
    assessed = post(client, route + "/assessment", command(snap, operation="ASSESS", intent=INTENT))
    assert assessed["assessment"]["manual_draft"] is False
    assert assessed["assessment"]["assessment_stale"] is False
    assert assessed["assessment"]["selected_branch_id"] is None

    # Invalid action (wrong champion) still fails 422 without mutating manual_draft / assessment_stale.
    draft = assessed["draft"]
    invalid = client.post(
        f"/v1/drafts/{draft['draft_id']}/actions",
        json=command(
            assessed,
            expected_draft_version=draft["draft_version"],
            action={**draft["next_action"], "champion_id": "NOT_A_CHAMP"},
        ),
    )
    assert invalid.status_code == 422
    unchanged = client.get(route + "/snapshot").json()
    assert unchanged["assessment"]["manual_draft"] is False
    assert unchanged["assessment"]["assessment_stale"] is False

    # First legal draft action succeeds (no 422 dead click) and marks manual_draft + assessment_stale.
    actions = assessed["assessment"]["branches"][0]["actions"]
    step1 = post(
        client,
        f"/v1/drafts/{draft['draft_id']}/actions",
        command(assessed, expected_draft_version=draft["draft_version"], action=actions[0]),
    )
    assert step1["assessment"]["manual_draft"] is True
    assert step1["assessment"]["assessment_stale"] is True
    assert len(step1["draft"]["actions"]) == 1

    # Complete the remaining manual actions and lock -> readiness remains honest.
    cur = step1
    for action in actions[1:]:
        d = cur["draft"]
        cur = post(
            client,
            f"/v1/drafts/{d['draft_id']}/actions",
            command(cur, expected_draft_version=d["draft_version"], action=action),
        )
    locked = lock(client, cur)
    assert locked["readiness"]["status"] == "POOL_FITS"
    assert locked["readiness"]["stale"] is False
    active = activate(client, locked)
    assert active["stage"] == "REPLAY"


def test_bug4_replay_prev_command_generation_isolation_and_at_end(client):
    """Bug 4: Replay supports prev/next alongside step/seek/reset, advances generation on prev, exposes at_end."""
    snap = _start(client)
    route = f"/v1/workspaces/{snap['workspace_id']}"
    players = _players()
    players[1]["champion_ids"].append("C08")
    snap = post(client, route + "/lineup", _select(snap, players=players))
    snap = post(client, route + "/assessment", command(snap, operation="ASSESS", intent=INTENT))
    snap = post(client, route + "/assessment", command(snap, operation="SELECT", branch_id="primary"))
    replay = activate(client, snap)
    replay_url = f"/v1/replay/sessions/{replay['replay']['session_id']}/commands"

    assert replay["replay"]["cursor_game_ms"] == 0
    assert replay["replay"]["at_end"] is False

    # prev at cursor 0 clamps cleanly at 0 without error.
    at_zero = post(client, replay_url, command(replay, command="prev"))
    assert at_zero["replay"]["cursor_game_ms"] == 0
    assert at_zero["replay"]["at_end"] is False

    # next advances checkpoint by checkpoint until at_end is True.
    gen_initial = at_zero["context"]["generation_id"]
    step1 = post(client, replay_url, command(at_zero, command="next"))
    assert step1["replay"]["cursor_game_ms"] > 0
    assert step1["context"]["generation_id"] == gen_initial
    step2 = post(client, replay_url, command(step1, command="next"))
    assert step2["replay"]["cursor_game_ms"] > step1["replay"]["cursor_game_ms"]

    # prev steps back to step1's checkpoint and rotates generation_id for AS_KNOWN_THEN isolation.
    backed = post(client, replay_url, command(step2, command="prev"))
    assert backed["replay"]["cursor_game_ms"] == step1["replay"]["cursor_game_ms"]
    assert backed["context"]["generation_id"] != step2["context"]["generation_id"]
    assert backed["replay"]["at_end"] is False

    # Seeking to final checkpoint sets at_end=True; next at end stays at_end=True cleanly.
    at_end = seek(client, backed, backed["replay"]["max_game_ms"])
    assert at_end["replay"]["at_end"] is True
    still_end = post(client, replay_url, command(at_end, command="next"))
    assert still_end["replay"]["cursor_game_ms"] == at_end["replay"]["max_game_ms"]
    assert still_end["replay"]["at_end"] is True


def test_bug5_timed_replay_per_actor_isolation_and_lru_cap(postgres):
    """Bug 5: Per-actor isolation across SHARED_STAFF and ACCOUNTS_OIDC_EMAIL plus bounded LRU cap of 16."""
    tokens = _ephemeral_tokens()
    observer = ReplayObserver(clock=lambda: 0.0)
    app = create_app(postgres.get_uri(), replay_observer=observer, staff_auth=_shared_config(tokens))
    h_coach_a = _bearer(tokens["coach_a"])
    h_analyst_a = _bearer(tokens["analyst_a"])
    h_coach_b = _bearer(tokens["coach_b"])

    with TestClient(app) as client:
        # Coach A and Analyst A on the SAME team operate independent sessions without clobbering each other.
        r_coach = client.post("/v1/retrospective/replay", json={"source": "SYNTHETIC"}, headers=h_coach_a)
        assert r_coach.status_code == 201
        sid_coach = r_coach.json()["session_id"]

        r_analyst = client.post("/v1/retrospective/replay", json={"source": "SYNTHETIC"}, headers=h_analyst_a)
        assert r_analyst.status_code == 201
        sid_analyst = r_analyst.json()["session_id"]
        assert sid_analyst != sid_coach

        # Both sessions stay independently alive and mutable by their own actor.
        assert client.post(f"/v1/retrospective/replay/{sid_coach}", json={"command": "play"}, headers=h_coach_a).status_code == 200
        assert client.post(f"/v1/retrospective/replay/{sid_analyst}", json={"command": "play"}, headers=h_analyst_a).status_code == 200

        # Analyst A cannot read or mutate Coach A's session (403); Coach B gets 403 FORBIDDEN_TEAM; unknown gets 404.
        assert client.get(f"/v1/retrospective/replay/{sid_coach}", headers=h_analyst_a).status_code == 403
        assert client.post(f"/v1/retrospective/replay/{sid_coach}", json={"command": "pause"}, headers=h_analyst_a).status_code == 403
        assert client.get(f"/v1/retrospective/replay/{sid_coach}", headers=h_coach_b).status_code == 403
        assert client.get("/v1/retrospective/replay/nonexistent-session", headers=h_coach_a).status_code == 404

    # LRU cap of 16 across 18 distinct authenticated users in ACCOUNTS_OIDC_EMAIL mode.
    users = [
        {"user_id": f"lru-user-{i:02d}", "email": f"lru{i:02d}@example.org", "password": f"StrongPass-{i:02d}-{secrets.token_hex(4)}"}
        for i in range(18)
    ]
    memberships = [{"user_id": u["user_id"], "team_id": "team-lru", "role": "COACH"} for u in users]
    lru_observer = ReplayObserver(clock=lambda: 0.0)
    app_lru = create_app(
        postgres.get_uri(),
        replay_observer=lru_observer,
        accounts_auth={"bootstrap_users": users, "bootstrap_memberships": memberships},
    )
    sessions: list[tuple[TestClient, str]] = []
    with TestClient(app_lru) as base:
        for i, u in enumerate(users):
            c = TestClient(app_lru)
            login = c.post("/v1/auth/login", json={"email": u["email"], "password": u["password"]})
            assert login.status_code == 200, login.text
            started = c.post("/v1/retrospective/replay", json={"source": "SYNTHETIC"})
            assert started.status_code == 201, started.text
            sessions.append((c, started.json()["session_id"]))
            # Touch user 0's session right before eviction so user 0 stays hot while user 1 gets evicted first.
            if i == 15:
                assert sessions[0][0].get(f"/v1/retrospective/replay/{sessions[0][1]}").status_code == 200
        assert len(lru_observer._sessions) == 16
        # User 0 survived LRU eviction because it was touched; user 1 and user 2 were evicted (409).
        assert sessions[0][0].get(f"/v1/retrospective/replay/{sessions[0][1]}").status_code == 200
        assert sessions[1][0].get(f"/v1/retrospective/replay/{sessions[1][1]}").status_code == 409
        assert sessions[2][0].get(f"/v1/retrospective/replay/{sessions[2][1]}").status_code == 409
        # User 0 cannot read user 17's active session.
        assert sessions[0][0].get(f"/v1/retrospective/replay/{sessions[17][1]}").status_code == 403
        for c, _ in sessions:
            c.close()


def test_bug6_packaged_synthetic_fixtures_load_from_unrelated_cwd(tmp_path):
    """Bug 6: Synthetic fixtures load via importlib.resources from an unrelated cwd and match repo fixtures."""
    repo_root = Path(__file__).resolve().parents[2]
    repo_dir = repo_root / "fixtures" / "synthetic"
    pkg_dir = repo_root / "backend" / "rift_oracle" / "synthetic_fixtures"

    expected_files = sorted(p.name for p in repo_dir.iterdir() if p.suffix in (".json", ".jsonl"))
    assert expected_files
    for name in expected_files:
        assert (pkg_dir / name).is_file(), f"Missing packaged synthetic fixture: {name}"
        assert (pkg_dir / name).read_bytes() == (repo_dir / name).read_bytes(), f"Fixture drift: {name}"

    # Import modules from an unrelated temporary working directory with repo fallback disabled.
    code = (
        "import os; from pathlib import Path; "
        "import rift_oracle.synthetic_fixtures as sf; "
        "sf._REPO_SYNTHETIC_DIR = Path('/nonexistent-kairon-repo/fixtures/synthetic'); "
        "assert sf.synthetic_fixture_bytes('two_map_v1.json'); "
        "assert sf.synthetic_fixture_text('plan_assessment_v1.json'); "
        "assert sf.synthetic_fixture_path('timed_replay.jsonl').is_file(); "
        "from rift_oracle import fixture, assessment, series_projection, timed_replay; "
        "assert fixture.FIXTURE['fixture_id'] == 'connected-two-map-v1'; "
        "assert assessment.SOURCE['match_patch'] == 'fixture-2'; "
        "assert timed_replay.FICTION.path.is_file(); "
        "print('PKG_RESOURCES_OK')"
    )
    env = {
        "PATH": str(Path(sys.executable).parent),
        "PYTHONPATH": f"{repo_root / 'backend'}:{repo_root / 'contracts' / 'python'}",
    }
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "PKG_RESOURCES_OK" in proc.stdout
