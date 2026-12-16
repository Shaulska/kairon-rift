"""Stage 2 opponent scouting store, AS_KNOWN_THEN temporal integrity, and plan-attachment tests."""
from __future__ import annotations

import copy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
import stat
from uuid import uuid4

import pytest

from rift_oracle.scouting import ScoutingService, _synthetic_scouting_payload, rate_with_bounds, wilson_ci
from scripts.build_stage02_scouting_store import build_scouting_store
from test_connected_workflow import activate, command, fill_draft, lock, post


def _write_corpus(tmp_path: Path, name: str, payload: dict) -> Path:
    path = tmp_path / name
    path.write_text(json.dumps(payload, sort_keys=True), encoding="utf-8")
    return path


def test_sqlite_builder_determinism_permissions_and_readonly(tmp_path: Path):
    payload = _synthetic_scouting_payload()
    corpus_path = _write_corpus(tmp_path, "corpus.json", payload)
    out_a = tmp_path / "a" / "scouting_stage02.sqlite"
    out_b = tmp_path / "b" / "scouting_stage02.sqlite"

    res_a = build_scouting_store(corpus_path, out_a, expected_commit="synthetic-stage02-v1")
    res_b = build_scouting_store(corpus_path, out_b, expected_commit="synthetic-stage02-v1")

    assert res_a["sqlite_sha256"] == res_b["sqlite_sha256"]
    assert res_a["counts"] == res_b["counts"]
    assert stat.S_IMODE(out_a.stat().st_mode) == 0o600
    receipt = Path(res_a["receipt_path"])
    assert receipt.is_file()
    assert stat.S_IMODE(receipt.stat().st_mode) == 0o600
    assert json.loads(receipt.read_text(encoding="utf-8"))["sqlite_sha256"] == res_a["sqlite_sha256"]

    with pytest.raises(ValueError, match="source_commit mismatch"):
        build_scouting_store(corpus_path, tmp_path / "bad.sqlite", expected_commit="deadbeef")

    # Service opens external SQLite strictly read-only.
    service = ScoutingService(out_a)
    assert service.source_mode == "LOCAL_GRID_ARCHIVE"
    assert service.synthetic is False
    with service._connection() as conn:
        with pytest.raises(sqlite3.OperationalError):
            conn.execute("DELETE FROM team_maps")


def test_strict_as_known_then_excludes_embargo_and_future_series(tmp_path: Path):
    base_payload = _synthetic_scouting_payload()
    # Keep only series released strictly before 2026-11-26T00:00:00Z for base DB.
    as_of = "2026-11-27T00:00:00Z"  # effective release cutoff = 2026-11-26T00:00:00Z
    past_only = {
        **base_payload,
        "series": [s for s in base_payload["series"] if s["released_at"] < "2026-11-26T00:00:00Z"],
    }

    # Build a second corpus adding three post-cutoff series for team-ember:
    # 1) exact boundary released_at == as_of - 24h (MUST be excluded: strict <)
    # 2) inside 24h embargo (released_at == as_of - 12h)
    # 3) strictly after as_of
    with_future = copy.deepcopy(past_only)
    template = copy.deepcopy(base_payload["series"][-1])
    for idx, (rel, map_as_of) in enumerate([
        ("2026-11-26T00:00:00Z", "2026-11-25T22:00:00Z"),
        ("2026-11-26T12:00:00Z", "2026-11-26T10:00:00Z"),
        ("2026-12-03T12:00:00Z", "2026-12-03T10:00:00Z"),
    ], 1):
        extra = copy.deepcopy(template)
        extra["series_id"] = f"future-leak-{idx}"
        extra["released_at"] = rel
        extra["scheduled_start"] = map_as_of
        extra["maps"][0]["series_id"] = extra["series_id"]
        extra["maps"][0]["game_id"] = f"future-leak-{idx}-g1"
        extra["maps"][0]["as_of"] = map_as_of
        with_future["series"].append(extra)

    db_past = tmp_path / "past.sqlite"
    db_future = tmp_path / "future.sqlite"
    build_scouting_store(_write_corpus(tmp_path, "past.json", past_only), db_past, expected_commit="synthetic-stage02-v1")
    build_scouting_store(_write_corpus(tmp_path, "future.json", with_future), db_future, expected_commit="synthetic-stage02-v1")

    svc_past = ScoutingService(db_past)
    svc_future = ScoutingService(db_future)

    prof_past = svc_past.build_profile("team-ember", as_of)
    prof_future = svc_future.build_profile("team-ember", as_of)
    assert prof_past == prof_future
    assert prof_past["eligible_team_maps"] == 6

    # Advancing as_of by 1 second past the boundary makes the boundary series eligible.
    later = svc_future.build_profile("team-ember", "2026-11-27T00:00:01Z")
    assert later["eligible_team_maps"] == 7
    assert any(ep["series_id"] == "future-leak-1" for ep in later["episodes"])
    assert not any(ep["series_id"] == "future-leak-2" for ep in later["episodes"])


def test_scouting_metrics_peers_sparse_support_and_null_honesty():
    # Verify Wilson CI and censoring bounds directly.
    bounds = rate_with_bounds(yes=4, no=1, unknown=2)
    assert bounds["known_denominator"] == 5
    assert bounds["total_denominator"] == 7
    assert bounds["known_rate"] == 0.8
    assert bounds["wilson_95"] == wilson_ci(4, 5)
    assert bounds["censoring_bounds"] == [round(4 / 7, 4), round(6 / 7, 4)]

    empty_bounds = rate_with_bounds(0, 0, 0)
    assert empty_bounds["known_rate"] is None
    assert empty_bounds["wilson_95"] is None
    assert empty_bounds["censoring_bounds"] is None

    service = ScoutingService()
    assert service.source_mode == "SYNTHETIC_FIXTURE"
    assert service.synthetic is True

    # Full eligible Ember profile at default fixture cutoff (6 maps -> not sparse).
    ember = service.build_profile("team-ember", "2026-11-30T11:59:59Z")
    assert ember["model_admission"] == "MODEL_NOT_ADMITTED"
    assert ember["eligible_team_maps"] == 6
    assert ember["exclusions"]["sparse_support"] is False
    assert ember["objectives"]["evidence_basis"] == "OBSERVED_OBJECTIVE"
    assert ember["objectives"]["cutoff_seconds"] == 600
    assert ember["spatial"]["evidence_basis"] == "OBSERVER_SPATIAL_PROXY"
    assert ember["spatial"]["visibility"] == "TEAM_VISION_UNKNOWN"
    # Ember had 1 unknown void grub map (syn-ser-04) so censoring bounds must be strictly wider than known rate.
    vg = ember["objectives"]["team"]["void_grub"]
    assert vg["unknown"] == 1
    assert vg["censoring_bounds"][0] < vg["censoring_bounds"][1]
    # Matched-patch peers must exclude team-ember completely: total 7 eligible series => 14 team-maps minus 6 Ember = 8 peer team-maps.
    assert ember["objectives"]["matched_patch_peers"]["team_maps"] == 8
    # Conditional trade-off rates present.
    assert ember["objectives"]["team"]["grub_given_first_dragon_yes"]["total_denominator"] == ember["objectives"]["team"]["first_dragon"]["yes"]
    assert ember["objectives"]["team"]["grub_given_first_dragon_no"]["total_denominator"] == ember["objectives"]["team"]["first_dragon"]["no"]

    # Patch filter narrows both team and matched-patch peers, and triggers SPARSE_SUPPORT (< 5 maps).
    ember_2622 = service.build_profile("team-ember", "2026-11-30T11:59:59Z", patch="26.22")
    assert ember_2622["eligible_team_maps"] == 2
    assert ember_2622["exclusions"]["sparse_support"] is True
    assert "SPARSE_SUPPORT" in ember_2622["exclusions"]["warnings"]
    assert ember_2622["objectives"]["matched_patch_peers"]["team_maps"] == 2

    # Early cutoff before any series -> zero maps, null rates (never 0.0!).
    empty = service.build_profile("team-ember", "2026-11-01T00:00:00Z")
    assert empty["eligible_team_maps"] == 0
    assert "NO_ELIGIBLE_MAPS" in empty["exclusions"]["warnings"]
    assert empty["objectives"]["team"]["first_dragon"]["known_rate"] is None
    assert empty["spatial"]["team"]["bot_river_2p_median_sec"] is None
    assert empty["blind_picks"]["blind_rate_among_resolved"] is None
    service.close()


def test_scouting_api_endpoints_no_store_and_plan_attachment(client):
    # 1. Read-only /v1/scouting/teams & /v1/scouting/profile carry Cache-Control: no-store.
    teams_resp = client.get("/v1/scouting/teams")
    assert teams_resp.status_code == 200
    assert teams_resp.headers.get("cache-control") == "no-store"
    teams = teams_resp.json()
    assert teams["source_mode"] == "SYNTHETIC_FIXTURE"
    assert teams["synthetic"] is True
    assert teams["model_admission"] == "MODEL_NOT_ADMITTED"
    assert any(t["team_id"] == "team-ember" for t in teams["teams"])

    prof_resp = client.get("/v1/scouting/profile", params={"team_id": "team-ember", "as_of": "2026-11-30T11:59:59Z"})
    assert prof_resp.status_code == 200
    assert prof_resp.headers.get("cache-control") == "no-store"
    profile = prof_resp.json()
    assert profile["eligible_team_maps"] == 6
    assert len(profile["decision_findings"]) >= 2

    # Error responses also enforce Cache-Control: no-store and loopback policy.
    missing = client.get("/v1/scouting/profile", params={"team_id": "unknown-team", "as_of": "2026-11-30T11:59:59Z"})
    assert missing.status_code == 404
    assert missing.headers.get("cache-control") == "no-store"
    bad_date = client.get("/v1/scouting/profile", params={"team_id": "team-ember", "as_of": "not-a-date"})
    assert bad_date.status_code == 422
    assert bad_date.headers.get("cache-control") == "no-store"
    foreign = client.get("/v1/scouting/teams", headers={"host": "evil.example"})
    assert foreign.status_code == 403
    assert foreign.headers.get("cache-control") == "no-store"

    # 2. Create workspace and attach a dated scouting finding during DRAFT stage -> NEVER auto-activates plan.
    created = client.post("/v1/workspaces", json={"schema_version": "1.0", "idempotency_key": uuid4().hex})
    assert created.status_code == 201
    ws = created.json()
    ws_id = ws["workspace_id"]
    candidate = profile["decision_findings"][0]
    finding_payload = {
        "finding_id": candidate["finding_id"],
        "team_id": profile["team_id"],
        "team_name": profile["team_name"],
        "as_of": profile["as_of"],
        "cutoff": candidate["cutoff"],
        "axis": candidate["axis"],
        "evidence_basis": candidate["evidence_basis"],
        "visibility": candidate["visibility"],
        "source_mode": profile["source_mode"],
        "summary": candidate["summary"],
        "target_assumption": "Contest first dragon at 06:00 rather than trading top Grubs.",
        "decision_effect": "CHALLENGES",
        "denominator": candidate["denominator"],
    }

    attached = post(
        client,
        f"/v1/workspaces/{ws_id}/assessment",
        command(ws, operation="ATTACH_SCOUTING", scouting_finding=finding_payload),
    )
    assert attached["stage"] == "DRAFT"
    assert attached["plan"] is None
    assert attached["context"]["plan_id"] is None
    assert len(attached["attached_scouting_findings"]) == 1
    saved = attached["attached_scouting_findings"][0]
    assert saved["finding_id"] == finding_payload["finding_id"]
    assert saved["decision_effect"] == "CHALLENGES"
    assert saved["evidence_basis"] == candidate["evidence_basis"]
    assert saved["attached_at"] is not None

    # Persists across snapshot reloads.
    reloaded = client.get(f"/v1/workspaces/{ws_id}/snapshot").json()
    assert reloaded["attached_scouting_findings"] == attached["attached_scouting_findings"]

    # 3. Assess plan: attached finding carries into AssessmentView and proposed plan assumptions (still PROPOSED!).
    intent = {
        "objective": "Control early bot river against Ember",
        "win_condition": "Secure mid priority before 06:00 dragon",
        "priority": "Match Ember's early bot river entry",
        "fallback": "Trade Void Grubs if bot lane lacks priority",
        "required_pick": "C07",
        "flexible_pick": "C21",
        "pick_order": "FIRST",
        "window": "RIVER_09",
    }
    assessed = post(
        client,
        f"/v1/workspaces/{ws_id}/assessment",
        command(attached, operation="ASSESS", intent=intent),
    )
    assert assessed["plan"]["lifecycle"] == "PROPOSED"
    assert assessed["context"]["plan_id"] is None
    assert len(assessed["assessment"]["attached_scouting_findings"]) == 1
    assert any("[CHALLENGES]" in line for line in assessed["plan"]["assumptions"])
    assert finding_payload["finding_id"] in assessed["plan"]["evidence_ids"]

    # 4. Select branch -> locks draft into PLAN stage; attaching a second finding in PLAN stage proposes a new revision without activating.
    locked = post(
        client,
        f"/v1/workspaces/{ws_id}/assessment",
        command(assessed, operation="SELECT", branch_id="primary"),
    )
    assert locked["stage"] == "PLAN"
    assert locked["plan"]["lifecycle"] == "PROPOSED"
    prev_plan_version = locked["plan"]["plan_version"]

    spatial_candidate = next(f for f in profile["decision_findings"] if f["axis"] == "RIVER_ENTRY_PROXY")
    spatial_payload = {
        "finding_id": spatial_candidate["finding_id"],
        "team_id": profile["team_id"],
        "team_name": profile["team_name"],
        "as_of": profile["as_of"],
        "cutoff": spatial_candidate["cutoff"],
        "axis": spatial_candidate["axis"],
        "evidence_basis": "OBSERVER_SPATIAL_PROXY",
        "visibility": "TEAM_VISION_UNKNOWN",
        "source_mode": profile["source_mode"],
        "summary": spatial_candidate["summary"],
        "target_assumption": "Support arrives at bot river before 05:30; verify ward coverage in game.",
        "decision_effect": "REOPENS",
        "denominator": spatial_candidate["denominator"],
    }
    reproposed = post(
        client,
        f"/v1/workspaces/{ws_id}/assessment",
        command(locked, operation="ATTACH_SCOUTING", scouting_finding=spatial_payload),
    )
    assert reproposed["stage"] == "PLAN"
    assert reproposed["plan"]["lifecycle"] == "PROPOSED"
    assert reproposed["context"]["plan_id"] is None
    assert reproposed["plan"]["plan_version"] == prev_plan_version + 1
    assert len(reproposed["attached_scouting_findings"]) == 2
    assert any("OBSERVER_SPATIAL_PROXY" in line and "TEAM_VISION_UNKNOWN" in line for line in reproposed["plan"]["assumptions"])

    # 5. Explicitly activate plan -> REPLAY stage; attaching scouting in REPLAY must be rejected (immutable history).
    active = activate(client, reproposed)
    assert active["stage"] == "REPLAY"
    assert active["plan"]["lifecycle"] == "ACTIVE"
    rejected = client.post(
        f"/v1/workspaces/{ws_id}/assessment",
        json=command(active, operation="ATTACH_SCOUTING", scouting_finding=finding_payload),
    )
    assert rejected.status_code == 422
    assert rejected.json()["error"]["code"] == "ILLEGAL_ACTION"


def test_http_local_grid_archive_and_assess_inline_attachment(tmp_path: Path, postgres, client):
    from fastapi.testclient import TestClient
    from rift_oracle.app import create_app

    # 1. External SQLite configured via create_app(..., scouting_db_path=...) serves LOCAL_GRID_ARCHIVE.
    corpus_path = _write_corpus(tmp_path, "corpus.json", _synthetic_scouting_payload())
    sqlite_path = tmp_path / "scouting_stage02.sqlite"
    build_scouting_store(corpus_path, sqlite_path, expected_commit="synthetic-stage02-v1")

    local_app = create_app(database_url=postgres.get_uri(), scouting_db_path=sqlite_path)
    with TestClient(local_app, base_url="http://127.0.0.1") as local_client:
        teams_res = local_client.get("/v1/scouting/teams")
        assert teams_res.status_code == 200
        assert teams_res.headers.get("cache-control") == "no-store"
        teams = teams_res.json()
        assert teams["source_mode"] == "LOCAL_GRID_ARCHIVE"
        assert teams["synthetic"] is False
        assert teams["model_admission"] == "MODEL_NOT_ADMITTED"

        prof_res = local_client.get(
            "/v1/scouting/profile",
            params={"team_id": "team-aurora", "as_of": "2026-11-27T00:00:00Z"},
        )
        assert prof_res.status_code == 200
        prof = prof_res.json()
        assert prof["source_mode"] == "LOCAL_GRID_ARCHIVE"
        assert prof["synthetic"] is False
        assert prof["eligible_team_maps"] == 2
        assert prof["exclusions"]["sparse_support"] is True

    # 2. Inline attached_scouting_findings on ASSESS persists with coach intent and never auto-activates.
    created = client.post("/v1/workspaces", json={"schema_version": "1.0", "idempotency_key": uuid4().hex})
    assert created.status_code == 201
    workspace = created.json()
    ws_id = workspace["workspace_id"]
    pool_ids = [c["champion_id"] for c in workspace["draft"]["pool"] if c["available"]]
    prof_syn = client.get(
        "/v1/scouting/profile",
        params={"team_id": "team-ember", "as_of": "2026-11-27T00:00:00Z"},
    ).json()
    cand = prof_syn["decision_findings"][0]
    attached_inline = {
        "finding_id": cand["finding_id"],
        "team_id": prof_syn["team_id"],
        "team_name": prof_syn["team_name"],
        "as_of": prof_syn["as_of"],
        "cutoff": cand["cutoff"],
        "axis": cand["axis"],
        "evidence_basis": cand["evidence_basis"],
        "visibility": cand["visibility"],
        "source_mode": prof_syn["source_mode"],
        "summary": cand["summary"],
        "target_assumption": "Respect Ember First Dragon pressure on Map 1",
        "decision_effect": "CONFIRMS",
        "denominator": cand["denominator"],
    }
    assessed = post(
        client,
        f"/v1/workspaces/{ws_id}/assessment",
        command(
            workspace,
            operation="ASSESS",
            intent={
                "objective": "Control early river setup around Map 1",
                "win_condition": "Match bot-river tempo and contest first neutral",
                "priority": "Secure comfort engage before second ban phase",
                "fallback": "Trade opposite-side Void Grubs if bot priority slips",
                "required_pick": pool_ids[0],
                "flexible_pick": pool_ids[1],
                "pick_order": "FIRST",
                "window": "RIVER_09",
            },
            attached_scouting_findings=[attached_inline],
        ),
    )
    assert assessed["stage"] == "DRAFT"
    assert assessed["context"]["plan_id"] is None
    assert len(assessed["attached_scouting_findings"]) == 1
    assert assessed["attached_scouting_findings"][0]["decision_effect"] == "CONFIRMS"
    assert len(assessed["assessment"]["attached_scouting_findings"]) == 1


def test_parse_utc_bare_date_is_conservative_start_of_day_f5():
    from rift_oracle.scouting import parse_utc

    parsed = parse_utc("2026-11-27")
    assert parsed == datetime(2026, 11, 27, 0, 0, 0, tzinfo=timezone.utc)

    # An intra-day match released at 2026-11-26T08:00:00Z (<24h before 2026-11-27T00:00:00Z)
    # must NOT be admitted when as_of is bare "2026-11-27".
    service = ScoutingService()
    try:
        # syn-ser-07 released 2026-11-27T16:00:00Z, syn-ser-06 released 2026-11-25T16:00:00Z.
        # At bare "2026-11-27" -> cutoff 2026-11-26T00:00:00Z -> syn-ser-01..06 eligible (6 Ember maps).
        ember = service.build_profile("team-ember", "2026-11-27")
        assert ember["as_of"] == "2026-11-27T00:00:00Z"
        assert ember["effective_release_cutoff"] == "2026-11-26T00:00:00Z"
        assert ember["eligible_team_maps"] == 6
        # At bare "2026-11-26" -> cutoff 2026-11-25T00:00:00Z -> syn-ser-06 (released Nov 25 16:00Z) excluded!
        ember_prev = service.build_profile("team-ember", "2026-11-26")
        assert ember_prev["as_of"] == "2026-11-26T00:00:00Z"
        assert ember_prev["eligible_team_maps"] == 5
        assert not any(ep["series_id"] == "syn-ser-06" for ep in ember_prev["episodes"])
    finally:
        service.close()


def test_scouting_teams_as_of_cutoff_and_future_patch_hiding_f4(tmp_path: Path, client):
    # Synthetic API: unscoped teams includes syn-ser-08-future (7 Ember maps),
    # while ?as_of=2026-11-30T11:59:59Z or ?as_of=2026-11-27 excludes syn-ser-08-future (6 Ember maps).
    resp_scoped = client.get("/v1/scouting/teams", params={"as_of": "2026-11-30T11:59:59Z"})
    assert resp_scoped.status_code == 200
    assert resp_scoped.headers.get("cache-control") == "no-store"
    teams_scoped = resp_scoped.json()
    ember_scoped = next(t for t in teams_scoped["teams"] if t["team_id"] == "team-ember")
    assert ember_scoped["map_count"] == 6
    assert ember_scoped["series_count"] == 6
    assert ember_scoped["latest_release"] == "2026-11-25T16:00:00Z"

    # Invalid as_of returns 422 with Cache-Control: no-store.
    resp_bad = client.get("/v1/scouting/teams", params={"as_of": "not-a-date"})
    assert resp_bad.status_code == 422
    assert resp_bad.headers.get("cache-control") == "no-store"

    # Verify future-only patch and future-only team are completely hidden when as_of precedes them.
    payload = copy.deepcopy(_synthetic_scouting_payload())
    future_series = copy.deepcopy(payload["series"][-1])
    future_series["series_id"] = "syn-ser-09-future-patch"
    future_series["released_at"] = "2026-12-05T16:00:00Z"
    future_series["maps"][0]["series_id"] = future_series["series_id"]
    future_series["maps"][0]["game_id"] = "syn-ser-09-g1"
    future_series["maps"][0]["patch"] = "26.99"
    future_series["maps"][0]["team_blue"] = "team-ember"
    future_series["maps"][0]["team_red"] = "team-future-only"
    payload["team_names"]["team-future-only"] = "Future Only"
    payload["series"].append(future_series)

    db_path = tmp_path / "teams_cutoff.sqlite"
    build_scouting_store(_write_corpus(tmp_path, "teams_cutoff.json", payload), db_path, expected_commit="synthetic-stage02-v1")
    svc = ScoutingService(db_path)
    before = svc.list_teams(as_of="2026-11-30T11:59:59Z")
    assert "26.99" not in before["patches"]
    assert all(t["team_id"] != "team-future-only" for t in before["teams"])
    ember_before = next(t for t in before["teams"] if t["team_id"] == "team-ember")
    assert ember_before["map_count"] == 6
    assert "26.99" not in ember_before["patches"]

    # After 2026-12-07, the future patch and team become visible.
    after = svc.list_teams(as_of="2026-12-07T00:00:00Z")
    assert "26.99" in after["patches"]
    assert any(t["team_id"] == "team-future-only" for t in after["teams"])


def test_populate_excludes_regression_split_f8_and_quoted_sqlite_uri_f9(tmp_path: Path):
    payload = copy.deepcopy(_synthetic_scouting_payload())
    reg_series = copy.deepcopy(payload["series"][0])
    reg_series["series_id"] = "syn-ser-regression-excluded"
    reg_series["split"] = "regression"
    reg_series["maps"][0]["series_id"] = reg_series["series_id"]
    reg_series["maps"][0]["game_id"] = "syn-ser-regression-g1"
    payload["series"].append(reg_series)

    # Path with URI-sensitive characters (#, ?, space) verifies F9 urllib.parse.quote handling.
    weird_dir = tmp_path / "dir #1?x"
    weird_dir.mkdir(parents=True)
    db_path = weird_dir / "scouting #stage02.sqlite"
    res = build_scouting_store(_write_corpus(tmp_path, "reg.json", payload), db_path, expected_commit="synthetic-stage02-v1")
    # 8 non-regression synthetic series remain; the 9th regression series is excluded.
    assert res["counts"]["admitted_series"] == 8

    svc = ScoutingService(db_path)
    with svc._connection() as conn:
        ids = {row["series_id"] for row in conn.execute("SELECT DISTINCT series_id FROM team_maps").fetchall()}
    assert "syn-ser-regression-excluded" not in ids
    assert len(ids) == 8


def _finding(client, *, team="team-ember", at="2026-11-30T11:59:59Z", **filters):
    response = client.get("/v1/scouting/profile", params={"team_id": team, "as_of": at, **filters})
    assert response.status_code == 200
    profile = response.json()
    candidate = profile["decision_findings"][0]
    return {
        **{key: profile[key] for key in ("team_id", "team_name", "as_of", "source_mode")},
        **{key: candidate[key] for key in (
            "finding_id", "cutoff", "axis", "evidence_basis", "visibility", "summary", "denominator",
        )},
        "target_assumption": "Verify the first river setup.", "decision_effect": "CHALLENGES",
    }


def test_workspace_scouting_rejects_comparison_and_tampered_evidence_atomically(client):
    from test_connected_workflow import create

    initial = create(client)
    url = f"/v1/workspaces/{initial['workspace_id']}"
    valid = _finding(client)
    future = _finding(client, at="2026-12-02T00:00:00Z")
    assert "5/7" in future["summary"] and "5/6" in valid["summary"]
    assert valid["finding_id"] != _finding(client, at="2026-11-30T02:00:00Z")["finding_id"]
    wrong = _finding(client, team="team-vanguard")
    invalid = [
        future, wrong, _finding(client, team="team-aurora"),
        valid | {"team_name": wrong["team_name"]}, valid | {"summary": future["summary"]},
        valid | {"denominator": 100}, valid | {"source_mode": "LOCAL_GRID_ARCHIVE"},
        valid | {"axis": "ROLE_POOL_BLIND"}, valid | {"evidence_basis": "OBSERVER_SPATIAL_PROXY"},
        valid | {"visibility": "TEAM_VISION_UNKNOWN"}, valid | {"cutoff": future["cutoff"]},
        valid | {"attached_at": valid["as_of"]}, valid | {"finding_id": "invented"},
        future | {"as_of": valid["as_of"], "cutoff": valid["cutoff"]},
    ]
    intent = {
        "objective": "River setup", "win_condition": "Secure priority", "priority": "Vision",
        "fallback": "Trade top side", "required_pick": "C07", "flexible_pick": "C21",
        "pick_order": "FIRST", "window": "RIVER_09",
    }
    for item in invalid:
        for payload in (dict(operation="ATTACH_SCOUTING", scouting_finding=item),
                        dict(operation="ASSESS", intent=intent, attached_scouting_findings=[valid, item])):
            response = client.post(url + "/assessment", json=command(initial, **payload))
            assert response.status_code == 422 and response.json()["error"]["code"] == "SCOUTING_SCOPE"
    assert client.get(url + "/snapshot").json() == initial
    scoped = _finding(client, patch="26.23", from_patch="26.22")
    assert scoped["finding_id"] != valid["finding_id"]
    payload = command(initial, operation="ASSESS", intent=intent, attached_scouting_findings=[scoped])
    proposed = post(client, url + "/assessment", payload)
    assert post(client, url + "/assessment", payload) == proposed
    assert len(proposed["attached_scouting_findings"]) == 1
    locked = post(client, url + "/assessment", command(proposed, operation="SELECT", branch_id="primary"))
    active = activate(client, locked)
    assert scoped["finding_id"] in active["plan"]["evidence_ids"]
    assert not {future["finding_id"], wrong["finding_id"]}.intersection(active["plan"]["evidence_ids"])


def test_scouting_activation_rechecks_era_and_rejects_archival_comparison(client):
    from test_connected_workflow import create

    initial = create(client)
    url = f"/v1/workspaces/{initial['workspace_id']}"
    first = post(client, url + "/assessment",
                 command(initial, operation="ATTACH_SCOUTING", scouting_finding=_finding(client)))
    locked = lock(client, fill_draft(client, first))
    plan = locked["plan"]
    client.app.state.scouting.active_reset_patch = lambda: "27.01"
    comparison = _finding(client, from_patch="26.22")
    result = client.post(url + "/assessment",
                         json=command(locked, operation="ATTACH_SCOUTING", scouting_finding=comparison))
    assert result.status_code == 422 and result.json()["error"]["code"] == "SCOUTING_SCOPE"
    result = client.post(f"/v1/plans/{plan['plan_id']}/activate", json=command(
        locked, expected_plan_version=plan["plan_version"], selected_revision=plan["plan_version"],
        originating_context_hash=plan["originating_context_ref"]["context_hash"]))
    assert result.status_code == 422 and result.json()["error"]["code"] == "SCOUTING_SCOPE"
    assert client.get(url + "/snapshot").json() == locked


def test_scouting_admission_checks_complete_draft_before_aggregation():
    from contextlib import closing
    from rift_oracle.scouting import populate_scouting_db

    payload = _synthetic_scouting_payload()
    for series in payload["series"]:
        actions = series["maps"][0]["draft_actions"]
        assert len({step["champion_name"] for step in actions}) == len(actions) == 20
    actions = payload["series"][0]["maps"][0]["draft_actions"]
    actions[0]["champion_name"] = actions[6]["champion_name"]
    with closing(sqlite3.connect(":memory:")) as conn:
        with pytest.raises(ValueError, match="reused champion"):
            populate_scouting_db(conn, payload)
        assert not conn.execute("SELECT COUNT(*) FROM team_maps").fetchone()[0]


def test_scouting_agent_has_no_first_team_fallback_or_cross_perspective_attachments(client, monkeypatch):
    from test_connected_workflow import create
    from test_phase_a2_llm_rephraser import ask

    initial = create(client)
    url = f"/v1/workspaces/{initial['workspace_id']}"
    item = _finding(client)
    attached = post(client, url + "/assessment", command(initial, operation="ATTACH_SCOUTING", scouting_finding=item))
    reversed_answer = ask(client, attached, "Show opponent scouting evidence.", focus="SCOUTING",
                          perspective={"kind": "TEAM", "team_id": "team-ember"})
    assert "Aurora" in reversed_answer["summary"]
    assert item["finding_id"] not in reversed_answer["evidence_ids"]
    empty = create(client)
    monkeypatch.setattr(client.app.state.scouting, "list_teams", lambda **kw: {"teams": [{"team_id": "team-vanguard"}]})
    missing = ask(client, empty, "Show opponent scouting evidence.", focus="SCOUTING")
    assert missing["status"] == "ABSTAIN_MISSING_EVIDENCE"
    assert "SCOUTING_DATA_UNAVAILABLE" in missing["abstain_reason_codes"]


def test_scouting_reassessment_withdraws_old_era_without_silent_branch_selection(client):
    from test_connected_workflow import create

    start = create(client)
    url = f"/v1/workspaces/{start['workspace_id']}"
    item = _finding(client)
    intent = {
        "objective": "River setup", "win_condition": "Secure priority", "priority": "Vision",
        "fallback": "Trade top side", "required_pick": "C07", "flexible_pick": "C21",
        "pick_order": "FIRST", "window": "RIVER_09",
    }
    assessed = post(client, url + "/assessment",
                    command(start, operation="ASSESS", intent=intent, attached_scouting_findings=[item]))
    assert item["finding_id"] in assessed["plan"]["evidence_ids"]
    client.app.state.scouting.active_reset_patch = lambda: "27.01"
    rejected = client.post(url + "/assessment", json=command(assessed, operation="SELECT", branch_id="primary"))
    assert rejected.status_code == 422 and rejected.json()["error"]["code"] == "SCOUTING_SCOPE"
    assert client.get(url + "/snapshot").json() == assessed
    refreshed = post(client, url + "/assessment", command(assessed, operation="ASSESS", intent=intent))
    assert "Withdrawn scouting findings: 1" in refreshed["plan"]["change_reason"]
    assert refreshed["attached_scouting_findings"] == refreshed["assessment"]["attached_scouting_findings"] == []
    assert item["finding_id"] not in refreshed["plan"]["evidence_ids"]
    assert item["summary"] not in str(refreshed["plan"]["assumptions"])
    locked = post(client, url + "/assessment", command(refreshed, operation="SELECT", branch_id="primary"))
    active = activate(client, locked)
    assert item["finding_id"] not in active["plan"]["evidence_ids"]


@pytest.mark.parametrize("prepare_review", [False, True])
def test_new_era_does_not_rewrite_historical_review_or_reuse_superseded_scouting(client, prepare_review):
    from test_connected_workflow import create, seek

    start = create(client)
    url = f"/v1/workspaces/{start['workspace_id']}"
    item = _finding(client)
    first = post(client, url + "/assessment", command(start, operation="ATTACH_SCOUTING", scouting_finding=item))
    played = seek(client, activate(client, lock(client, fill_draft(client, first))), 1201000)
    map_id = played["context"]["map_id"]
    reviewed = post(client, f"/v1/maps/{map_id}/review", command(played))
    original = client.get(url + "/reviews/" + map_id).json()
    assert original == reviewed and item["finding_id"] in original["plan"]["evidence_ids"]
    client.app.state.scouting.active_reset_patch = lambda: "27.01"
    if prepare_review:
        proposal = post(client, url + "/review/adapt", command(
            reviewed, mark_id="mark-map-complete-1200", alternative_id="alt-grubs-crossmap-trade"))
        assert proposal["review_adaptation"]["status"] == "PROPOSED"
    else:
        proposal = post(client, url + "/next-map", command(reviewed))
        assert proposal["stage"] == "DRAFT"
    assert proposal["plan"]["lifecycle"] == "PROPOSED"
    assert "Withdrawn scouting findings: 1" in proposal["plan"]["change_reason"]
    assert proposal["attached_scouting_findings"] == []
    assert item["finding_id"] not in proposal["plan"]["evidence_ids"]
    assert item["summary"] not in str(proposal["plan"]["assumptions"])
    assert item["finding_id"] in proposal["active_series_plan"]["evidence_ids"]
    if prepare_review:
        approved = activate(client, proposal)
        assert approved["review_adaptation"]["status"] == "ACTIVATED"
        assert item["finding_id"] not in approved["plan"]["evidence_ids"]
    assert client.get(url + "/reviews/" + map_id).json() == original
