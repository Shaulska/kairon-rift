# SPDX-License-Identifier: AGPL-3.0-only
"""WF-203B. Release reconstruction, decision boundaries and hosted isolation."""
from copy import deepcopy
from dataclasses import replace
import json
import secrets
import sqlite3

import pytest
from fastapi.testclient import TestClient
from rift_contracts.models import Perspective

from rift_oracle import domain, draft_forge, draft_range, plan_monitor, scouting
from rift_oracle.accounts_auth import Attempts
from rift_oracle.adapters.grid.macro_extract import MacroExtractor
from rift_oracle.app import create_app
from rift_oracle.hosted import create_hosted_app
from rift_oracle.ops_runner import GateEvaluationInput, OpsRunner
from rift_oracle.patch_regimes import evaluate_model_regime_status
from rift_oracle.timed_replay import FICTION, TimedReplay
from tests.adapters.test_leaguepedia_scouting import RECEIVED, build_archive, later_game_rows, scouting_payload
from tests.adapters.test_timed_replay import Clock, archive
from tests.backend import test_pr2_unified_series_and_briefs as series
from tests.backend.test_phase_b3_draft_forge import evaluate, forge_fixture
from tests.backend.test_wf159_public_free_tier_clash import CLASH, pool
from tests.backend.test_wf170_hosted_security import _client, hosted
from tests.backend.test_wf201b_multiteam_lab_and_math_hardening import HOME, AWAY, setup


def test_batch_reconstruction_and_cutoffs(tmp_path):
    assert scouting.SCOUTING_STORE_VERSION == "2.1"
    payload = scouting_payload(later_game_rows(), retrieved_at_utc=RECEIVED)
    original = payload["series"][0]
    payload["series"] = []
    labels = []
    for i, stamp in enumerate(("02T01:30", "03T01:29", "03T01:30", "09T01:00")):
        current = deepcopy(original)
        row = current["maps"][0]
        row.update(game_id=str(i), released_at=f"2026-09-{stamp}:00Z")
        current.update(series_id=str(i), maps=[row])
        payload["series"].insert(0, current)
        with sqlite3.connect(":memory:") as db:
            scouting.populate_scouting_db(db, payload)
            counts = list(db.execute("SELECT game_id,sum(blind_status='BLIND') FROM role_picks GROUP BY game_id"))
            assert counts[:-1] == labels
            labels = counts
    assert labels[0][1] == labels[1][1] == 0 < labels[2][1]
    service = scouting.ScoutingService(build_archive(tmp_path / "source.sqlite", later_game_rows()))
    assert not service.build_profile("team-alpha", "2026-09-19T04:00:00Z")["eligible_team_maps"]
    assert service.build_profile("team-alpha", RECEIVED)["blind_picks"]["blind_picks"] > 0


@pytest.mark.parametrize(("opponent", "expected"), [
    ({}, "UNCLASSIFIABLE"), ({"TOP": 3, "MIDDLE": 1}, "UNCLASSIFIABLE"),
    ({"TOP": 1}, "RESPONSE"), ({"JUNGLE": 1}, "BLIND"),
])
def test_opposing_prefix(opponent, expected):
    actions = [dict(type="pick", team_id=a, opponent_id=b, champion_name=a, turn=n, side=a)
               for n, (a, b) in enumerate([("red", "blue"), ("blue", "red")], 1)]
    priors = dict(pair={}, player={}, champion={"blue": {"TOP": 1}, "red": opponent})
    assert scouting.classify_blind_picks_point_in_time(actions, priors)["blue", "blue"]["blind_status"] == expected


@pytest.mark.parametrize("pairs", [4, 12])
def test_opportunities_and_later_usage(tmp_path, pairs):
    db = build_archive(tmp_path / "archive.sqlite", later_game_rows()[:pairs * 3])
    profile = scouting.ScoutingService(db).profile("team-alpha")
    summary = profile["series_adaptation"]
    assert summary["paired_series_count"] == pairs
    assert (summary["champions_tested"] == 0) == (pairs < 5)
    for game in summary["games"]:
        for row in game["top_picks"]:
            assert row["k_picked"] <= row["n_open"] <= game["maps"]
    for ban in profile["role_pools"]["top_team_bans"]:
        assert ban["share"] == round(ban["count"] / (pairs * 3), 4)
    assert summary["after_ban"] and any(row["game_one"]["wilson_95"] for row in summary["comparisons"])
    findings = [f for f in profile["decision_findings"] if f["axis"] == "SERIES_ADAPTATION"]
    if pairs < 5:
        assert not findings
    else:
        assert "used more often" in findings[0]["summary"] and "banned" in findings[0]["summary"]


def test_fearless_matching(client):
    def coverage(roster, bans=()):
        result = client.post(CLASH, json=dict(format="AMATEUR_BO3_FEARLESS", roster=roster,
                                              planned_bans=list(bans))).json()
        return result["squad_status"], result["maps_covered"]

    roles = draft_forge.CANONICAL_ROLES
    assert coverage([pool(r, *"ABCDE") for r in roles]) == ("GAP", 1)
    options = [pool(r, *(r + str(i) for i in range(5))) for r in roles]
    assert coverage(options) == ("READY", 3)
    assert coverage(options, ["TOP0", "TOP1", "TOP2"]) == ("GAP", 2)


def test_forge_rank_and_unknown_profile(client, monkeypatch):
    original = draft_forge.read_evidence
    def evidence(*args):
        meta, *_ = original(*args)
        meta["total_matches"] = 100
        neutral = dict(champion_id="Gnar", patch_id="26.17", profile_basis="DDRAGON_DETERMINISTIC_STRUCTURAL",
                       ddragon_build="test", damage_ad_pct=100, damage_ap_pct=0, engage_score=.1,
                       disengage_score=.1, waveclear_band="LOW", scaling_profile="MID", range_band="MEDIUM", tags=[])
        rows = {cid: dict(games=n, wins=0, bans=bans, blind=0, responses=0, lane_delta_15m_avg=None, lane_delta_15m_n=0)
                for cid, n, bans in [("Vi", 1, 80), ("Gnar", 8, 0), ("Ornn", 6, 2)]}
        return meta, {"Gnar": neutral, "Ornn": dict(neutral, champion_id="Ornn", engage_score=.9)}, rows, {}

    monkeypatch.setattr(draft_forge, "read_evidence", evidence)
    data = evaluate(client, next_role="TOP")
    assert len(data["structural_passport"]["gaps"]) == 3
    assert [r["champion_id"] for r in data["candidates"]] == ["Gnar", "Ornn", "Vi"]
    assert data["candidates"][0]["gaps_introduced"] == []
    order = evaluate(client, next_role="TOP", sort_by="STRUCTURAL_FIT")["candidates"]
    assert [r["structural_fit"] for r in order] == [1, 0, None]
    assert order[-1]["gaps_closed"] == order[-1]["gaps_introduced"] == []


def test_bound_forge_withholds_unfiltered_rates(postgres, tmp_path, monkeypatch):
    from rift_oracle.kb_service import summaries_cross_cutoff

    path = forge_fixture(tmp_path)
    with TestClient(create_app(postgres.get_uri(), kb_db_path=path)) as client:
        state = series.create(client)
        assert evaluate(client, next_role="TOP")["total_matches"]
        store = client.app.state.store
        read = store.read_state
        # Mature Leaguepedia rows (released_at_utc NULL, game_date_utc >26h before cutoff) stay eligible.
        monkeypatch.setattr(store, "read_state", lambda *a, **kw: dict(read(*a, **kw), history_cutoff="2099-01-01T00:00:00Z"))
        eligible = evaluate(client, next_role="TOP", pool_workspace_id=state["workspace_id"])
        assert "AS_KNOWN_THEN_CUTOFF_WITHHELD" not in eligible["horizon"]["warnings"]
        assert eligible["total_matches"] > 0 and any(row["shrunk_win_rate"] for row in eligible["candidates"])
        # Historical cutoff earlier than the KB rows fails closed and withholds unfiltered summary rates.
        monkeypatch.setattr(store, "read_state", lambda *a, **kw: dict(read(*a, **kw), history_cutoff="2020-01-01T00:00:00Z"))
        data = evaluate(client, next_role="TOP", pool_workspace_id=state["workspace_id"])
        assert "AS_KNOWN_THEN_CUTOFF_WITHHELD" in data["horizon"]["warnings"]
        assert not data["total_matches"] and not any(row["shrunk_win_rate"] for row in data["candidates"])

    # Direct boundary checks for released_at_utc (24h) and game_date_utc fallback (26h = 2h max match + 24h embargo).
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE kb_pro_matches (game_date_utc TEXT, released_at_utc TEXT)")
        db.execute("INSERT INTO kb_pro_matches VALUES ('2026-11-13T08:51:00Z', NULL)")
        assert summaries_cross_cutoff(db, "1=1", [], "2026-12-31T00:00:00Z") is False
        assert summaries_cross_cutoff(db, "1=1", [], "2026-11-14T10:52:00Z") is False
        assert summaries_cross_cutoff(db, "1=1", [], "2026-11-14T10:50:00Z") is True
        db.execute("UPDATE kb_pro_matches SET released_at_utc='2026-12-10T12:00:00Z'")
        assert summaries_cross_cutoff(db, "1=1", [], "2026-11-30T00:00:00Z") is True
        db.execute("UPDATE kb_pro_matches SET game_date_utc='', released_at_utc=NULL")
        assert summaries_cross_cutoff(db, "1=1", [], "2099-01-01T00:00:00Z") is True


@pytest.mark.parametrize("patch", ["14.10", "24.10", "26.18"])
def test_out_of_domain_complete_and_empty(monkeypatch, tmp_path, patch):
    assert evaluate_model_regime_status(draft_range.MODEL_PATCH_DOMAIN, None, patch) == "OUT_OF_DOMAIN"
    engine = draft_range.DraftRangeService(scouting.ScoutingService(
        build_archive(tmp_path / "source.sqlite", later_game_rows())))
    monkeypatch.setattr(engine, "query_priors", lambda *a, **kw: pytest.fail("withheld role query"))
    state = domain.new_manual_state("series", dict(setup(""), patch_id=patch, champion_pool=series.CHAMPIONS))
    monkeypatch.setattr(draft_range, "_is_synthetic_workspace", lambda *_: False)
    state["draft"]["locked"] = True
    assert engine.evaluate_workspace(state)["status"] == "DRAFT_COMPLETE"
    state["draft"]["locked"] = False
    monkeypatch.setattr(domain, "pool", lambda *_: [])
    assert engine.evaluate_workspace(state)["status"] == "EMPTY_LEGAL_POOL"


def test_registered_gates(tmp_path):
    registry = OpsRunner(tmp_path, mode="SYNTHETIC").model_registry
    registry.register_model(model_id="M02", version="test", target_domain="draft", patch_domain="26.17",
                            weights_sha256="sha256:" + "1"*64, dataset_version="ds", feature_version="v1",
                            as_of_cutoff_utc="2026-12-03T00:00:00Z")
    good = GateEvaluationInput(True, True, True, True, -.5, multiclass_calibration_verified=True,
                              subgroup_guardrails_passed=True, independent_review_completed=True,
                              ece=.01, support_series=50, coverage=.91, p95_latency_ms=20.)
    for field, value, gate in [
        ("max_delta_log_loss", 1, "G3"), ("max_ece", 1, "G4"), ("min_coverage", 0, "G5"),
        ("min_support_series", 1, "G5"), ("latency_budget_ms", 500, "G7"),
        ("delta_log_loss", None, "G3"), ("delta_log_loss", float("nan"), "G3"),
        ("provenance_verified", "false", "G0"), ("target_data_valid", 1, "G1"),
        ("leakage_free", "no", "G2"), ("multiclass_calibration_verified", "false", "G4"),
        ("subgroup_guardrails_passed", 1, "G6"), ("independent_review_completed", "no", "G8"),
    ]:
        decision = registry.evaluate_and_gate_promotion("M02", "test", replace(good, **{field: value}))
        assert decision.decision == "BLOCKED" and decision.failed_gates == [gate]


@pytest.mark.parametrize(("fmt", "wins"), [("BO3", "AH"), ("BO5", "AHH")])
@pytest.mark.parametrize("stage", ["DRAFT", "PLAN", "REPLAY"])
def test_clinch_revert(fmt, wins, stage):
    state = domain.new_manual_state("series", dict(setup(wins, fmt), champion_pool=series.CHAMPIONS))
    draft = state["draft"]
    domain.draft_action(state, draft["draft_id"], dict(expected_draft_version=0, action=dict(
        kind="BAN", acting_team_id=HOME, champion_id=series.CHAMPIONS[-1])))
    state["stage"] = stage
    before = deepcopy(state["draft"])
    domain.record_map_result(state, "series:1", dict(winner_team_id=HOME, reason="Correction"))
    assert state["stage"] == "COMPLETE"
    domain.record_map_result(state, "series:1", dict(winner_team_id=AWAY, reason="Recheck"))
    assert state["draft"] == before and state["stage"] == stage
    with pytest.raises(domain.DomainError):
        domain.next_map(state, "series", {})


def monitor(snapshot, alive=False, observed=560):
    drake = dict(npc_id="oceanDrake", alive=alive, respawnClock=dict(currentSeconds=40, ticking=True, ticksBackwards=True),
                 observed_at={"respawnClock": {"seconds": observed}})
    return plan_monitor._evaluate_window_at(snapshot, [dict(seconds=560, players=[], npcs=[drake])],
        as_of_seconds=560, ally_team="home", enemy_team="away", perspective=Perspective(kind="OBSERVER", team_id=None),
        plan_id=None, plan_version=None, window_id="dragon", fallback_text="Back away.")


def test_live_and_stale_deadlines():
    assert monitor({}).earliest_game_ms == 540000
    assert monitor({}, alive=True).status == "CLOSED"
    assert monitor({}, observed=480).status == "UNKNOWN"
    for window in (monitor({}, alive=True), monitor({}, observed=480)):
        assert window.earliest_game_ms is window.latest_feasible_start_ms is window.ready_deadline_ms is None


@pytest.mark.parametrize(("item", "at", "retracted"), [
    ("Oracle Lens", 120, False), ("Oracle Lens", 520, False), ("Control Ward", 120, False), ("Control Ward", 520, True),
])
def test_ward_reversal(item, at, retracted):
    extractor = MacroExtractor("map", ("home", "away"), cutoff_seconds=560)
    for i, kind in enumerate(("player-purchased-item", "player-!purchased-item")):
        game = dict(id="map", started=True, valid=True, teams=[], clock=dict(currentSeconds=at+i))
        extractor.observe(dict(id=f"e{i}", type=kind, includesFullState=False,
                               actor=dict(id="sup", state=dict(teamId="home")), target=dict(state=dict(name=item)),
                               seriesState=dict(valid=True, games=[game]), **({"revertedEventId": "e0"} if i else {})), i+1)
    window = monitor(extractor.snapshot())
    assert ("Control Ward purchase proxy was retracted" in window.status_reason) == retracted


def test_timed_replay_waits_for_full_snapshot(tmp_path):
    rows = [json.loads(line) for line in FICTION.path.read_text().splitlines()]
    full = deepcopy(rows[0]["events"][0]["seriesState"])
    full["games"][0].update(started=True, clock=dict(currentSeconds=150))
    rows[5:5] = [dict(id="reverse", seriesId="offline-rehearsal", events=[
        dict(id="undo", type="player-!killed-player", includesFullState=False, revertedEventId="k")]),
        dict(id="fix", seriesId="offline-rehearsal", events=[
            dict(id="fresh", type="grid-updated-state", includesFullState=True, seriesState=full)])]
    for i, row in enumerate(rows, 1):
        row["sequenceNumber"] = i
    clock = Clock()
    replay = TimedReplay(archive(tmp_path, b"\n".join(json.dumps(r).encode() for r in rows)), clock)
    replay.read("play")
    clock.now = 6
    view = replay.read()
    assert view.status == "PLAYING" and view.frame is None and "DOWNSTREAM_STATE_INVALIDATED" in view.replay_warnings
    clock.now += 1
    resumed = replay.read()
    assert resumed.frame.clock_seconds == 150 and resumed.replay_warnings == ["UNSUPPORTED_REVERSAL_SEMANTICS"]
    clock.now += 3
    assert replay.read().status == "EOF"


def test_viewer_snapshot_review_and_agent(postgres):
    credentials = series._ephemeral_tokens()
    config = series._shared_config(credentials)
    config["accounts"][0].update(actor_id="usr-fixture", display_name="Judge Coach")
    with TestClient(create_app(postgres.get_uri(), staff_auth=config)) as client:
        coach, analyst, viewer = [series._bearer(credentials[x + "_a"]) for x in ("coach", "analyst", "viewer")]
        state = series._create_manual_bo3(client, headers=coach, champion_pool=series.CHAMPIONS)
        state = series._fill_manual_draft(client, state, headers=coach, preferred_own_picks=series.CHAMPIONS[:5])
        state = series._activate(client, series._lock(client, state, headers=coach), headers=coach)
        root = "/v1/workspaces/" + state["workspace_id"]
        def write(path, **data):
            return series.post(client, root + "/maps/1/" + path, series.command(state, **data), headers=coach)
        state = write("notes", text="CANARY_NOTE", carry_to_next=True)
        for audience, text in [("STAFF_ONLY", "CANARY_TASK"), ("PLAYER_VISIBLE", "Push wave")]:
            state = write("tasks", role="TOP", phase="04:00", trigger=text, fallback="Stop at river", audience=audience)
        state = write("brief/issue")
        for fmt in ("md", "html", "chat"):
            for audience in ("staff", "player"):
                result = client.get(root + "/maps/1/brief/export", params=dict(audience=audience, format=fmt), headers=coach)
                assert result.status_code == 200
                content = result.json()["content"]
                assert "Judge Coach" in content and "usr-fixture" not in content
                for marker in ("Why this draft", "Opponent tendency", "CANARY_NOTE", "CANARY_TASK"):
                    assert (marker in content) == (audience == "staff")
        state = write("result", winner_team_id="team-pine")
        for endpoint in ("/snapshot", "/reviews/" + state["review"]["map_id"]):
            for headers in (viewer, coach, analyst):
                result = client.get(root + endpoint, headers=headers)
                assert result.status_code == 200 and "Push wave" in result.text
                for marker in ("CANARY_NOTE", "CANARY_TASK"):
                    assert (marker in result.text) == (headers != viewer)
        snap = client.get(root + "/snapshot", headers=viewer).json()
        assert snap["context_ref"] == state["context_ref"]
        result = client.post("/v1/copilot/chat", headers=viewer, json=dict(
            workspace_id=state["workspace_id"], context_id=snap["context_ref"]["immutable_context_id"],
            mode="deterministic", messages=[dict(role="user", content="Review the map and tasks.")]))
        assert result.status_code == 200 and "CANARY_" not in result.text


@pytest.mark.parametrize("operation", ["recover", "accept", "reset"])
def test_hosted_attempt_scopes(hosted, monkeypatch, operation):
    app = create_hosted_app(hosted)
    monkeypatch.setattr("rift_oracle.hosted._hosted_client_ip", lambda request, cfg: request.headers["X-Test-Client"])
    with _client(app) as client:
        def send(i):
            data = (dict(email=f"unknown{i}" + chr(64) + "example.test") if operation == "recover" else
                    dict(ticket=secrets.token_urlsafe(), password=secrets.token_urlsafe()))
            return client.post("/v1/auth/" + operation, headers={"X-Test-Client": f"192.0.2.{i}"}, json=data).status_code
        expected = 200 if operation == "recover" else 401
        for i in (1, 2):
            assert [send(i) for _ in range(10)] == [expected] * 10
            assert send(i) == 429
        assert send(3) == expected


def test_email_and_ip_dimensions():
    attempts = Attempts()
    for i in range(20):
        attempts.reserve((str(i), "same", "recover"))
        attempts.reserve((str(i), None, "unlock"))
    with pytest.raises(domain.DomainError):
        attempts.reserve(("third", "same", "recover"))
    assert attempts.reserve(("third", None, "unlock"))


def test_ledger_projection_hides_references_and_revoked_tasks():
    from rift_oracle.auth import StaffPrincipal
    from rift_oracle.store import _project_workspace

    viewer = StaffPrincipal("actor", "Observer", "club", "VIEWER", "SHARED_STAFF")
    public = dict(audience="PLAYER_VISIBLE", trigger="Show wave")
    plan = dict(
        role_tasks=[public, dict(public, revoked_at=RECEIVED, trigger="CANARY"), dict(audience="STAFF_ONLY", trigger="CANARY")],
        assumptions=["CANARY"], evidence_ids=["scout:CANARY", "patch"],
    )
    original = dict(
        plan_history=[plan], active_plan=plan, attached_scouting_findings=[dict(summary="CANARY")],
        carried_notes=["CANARY"], map_notes=["CANARY"], staff_action_history=["CANARY"],
        brief_bundles={"prior": dict(assumptions=["CANARY"], draft_rationale="CANARY",
                                     attached_scouting_findings=[dict(summary="CANARY")])},
    )
    for role in ("COACH", "ANALYST"):
        assert _project_workspace(deepcopy(original), replace(viewer, role=role), ledger=True) == original
    result = _project_workspace(deepcopy(original), viewer, ledger=True)
    assert "CANARY" not in json.dumps(result)
    assert result["active_plan"]["role_tasks"] == [public]
    assert result["plan_history"][0]["evidence_ids"] == ["patch"]
    assert result["map_notes"] == result["staff_action_history"] == result["carried_notes"] == []
