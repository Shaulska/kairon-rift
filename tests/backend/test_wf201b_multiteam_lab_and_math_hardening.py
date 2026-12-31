# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""WF-201B. Fictional source rows, server-validated histories and read-only research."""
from dataclasses import replace
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from rift_contracts.models import Perspective

from rift_oracle import domain, draft_forge, draft_range, plan_monitor, scouting, strategic_agent
from rift_oracle.adapters import riot_catalog
from rift_oracle.adapters.grid.macro_extract import _pit_proximity, _sector
from rift_oracle.adapters.kb.ddragon_structural import profile
from rift_oracle.app import create_app
from rift_oracle.hosted import create_hosted_app
from rift_oracle.http_models import ManualSeriesSetup
from rift_oracle.ops_runner import GateEvaluationInput, OpsRunner
from rift_oracle.scouting_models import ChampionPriority
from tests.adapters.test_grid_reconstruct import boot, event, initial, staged
from tests.backend.test_assessment import INTENT
from tests.backend.test_draft_practice import command, practice
from tests.backend.test_pr2_unified_series_and_briefs import CHAMPIONS, _manual_roster
from tests.backend.test_series_backup import base
from tests.backend.test_wf159_public_free_tier_clash import CLASH, pool
from tests.backend.test_wf170_hosted_security import _client, hosted, teams
from tests.backend.test_wf173_copilot_actions_and_brief import ask
from tests.backend.test_wf186_interactive_research_lab import COMPARE, prefix
from tests.backend.test_wf201a_agent_safety_and_temporal_math import archive

SAVED = "/v1/saved-series"
RUNS = "/v1/research/runs"
HOME, AWAY = "team-t1", "team-gen-g"


def setup(winners="A", fmt="BO5"):
    return dict(home_team_id=HOME, away_team_id=AWAY, home_team_name="T1", away_team_name="Gen.G",
                staff_team_id=HOME, series_format=fmt, patch_id="26.17", ruleset_id=f"fearless-{fmt.lower()}-v1",
                blue_team_id=AWAY, first_pick_team_id=HOME, prior_maps=[
                    dict(game_no=i+1, winner_team_id=HOME if winner == "H" else AWAY,
                         home_picks=CHAMPIONS[i*10:i*10+5], away_picks=CHAMPIONS[i*10+5:i*10+10])
                    for i, winner in enumerate(winners)])


def create(client, data):
    body = dict(schema_version="1.0", origin="MANUAL", manual_setup=data, idempotency_key=uuid4().hex)
    response = client.post("/v1/workspaces", json=body)
    assert response.status_code == 201, response.text[:300]
    return response.json()


def test_saved_series_authorization_and_restoration(teams):
    app, members = teams
    a, b = members["coach_a"], members["coach_b"]
    with _client(app) as guest:
        assert guest.get(SAVED).status_code == 401
    assert a.get(RUNS).json()["local_preflight"] is None
    other = create(b, setup())
    first = create(a, setup())
    second = create(a, dict(setup(), home_team_name="G2 Esports", away_team_name="Fnatic",
                            home_team_id="g2", away_team_id="fnc", staff_team_id="g2", first_pick_team_id="g2",
                            blue_team_id="fnc", prior_maps=[]))
    custom = create(a, dict(setup(""), home_team_name="T1", away_team_name="\uc11c\uc6b8", home_team_id="custom-t1",
                            first_pick_team_id="custom-t1", staff_team_id="custom-t1"))
    assert custom["series"]["teams"][0]["team_id"] != HOME
    preset = practice(a)
    entries = a.get(SAVED).json()["entries"]
    assert {r["label"] for r in entries} == {"T1 vs Gen.G", "G2 Esports vs Fnatic", "T1 vs \uc11c\uc6b8", "Cloud9 vs FlyQuest"}
    assert set(entries[0]) == set("workspace_id label origin fixture_id is_practice game_no max_games "
                                  "stage score patch_id state_version saved_at restored".split())
    assert [r["workspace_id"] for r in b.get(SAVED).json()["entries"]] == [other["workspace_id"]]
    assert a.get(base(other) + "/snapshot").status_code in (403, 404)
    assert a.get(SAVED, params={"origin": "PRACTICE"}).json()["entries"][0]["workspace_id"] == preset["workspace_id"]
    assert a.get(SAVED, params={"q": "fNaTic"}).json()["entries"][0]["workspace_id"] == second["workspace_id"]
    assert len(a.get(SAVED, params={"origin": "MANUAL"}).json()["entries"]) == 3
    assert not a.get(SAVED, params={"q": "%"}).json()["entries"]
    path = base(first)
    assert a.post(path + "/clear", json=command(first)).status_code == 201
    assert first["workspace_id"] not in {r["workspace_id"] for r in a.get(SAVED).json()["entries"]}
    archived = a.get(path + "/snapshot").json()
    assert a.post(path + "/restore", json=command(archived)).status_code == 200
    assert any(r["restored"] and r["workspace_id"] == first["workspace_id"] for r in a.get(SAVED).json()["entries"])


def test_resume_exact_revision_and_pagination(teams):
    # A fresh tenant keeps the selector independent of other loopback tests.
    client = teams[1]["coach_a"]
    assert ask(client, None, "Resume saved series T1 vs Gen.G")["fallback_code"] == "UNAVAILABLE_SCOPE"
    one = create(client, setup())
    answer = ask(client, None, "Resume saved series T1 vs Gen.G")
    target, = answer["proposed_actions"]
    assert (target["series_target"], target["series_revision"]) == (one["workspace_id"], one["context"]["state_version"])
    assert ask(client, None, "Open T1 vs Gen.G")["proposed_actions"] == [target]
    ids = [one["workspace_id"]] + [create(client, setup(""))["workspace_id"] for _ in range(20)]
    first = client.get(SAVED).json()
    second = client.get(SAVED, params={"offset": 20}).json()
    assert first["has_more"] and not second["has_more"]
    assert [r["workspace_id"] for r in first["entries"] + second["entries"]] == ids[::-1]
    assert "Several saved series" in ask(client, None, "Open T1 vs Gen.G series")["reply"]
    for params in ({"offset": -1}, {"limit": 51}, {"limit": 0}, {"origin": "INVALID"}):
        assert client.get(SAVED, params=params).status_code == 422


@pytest.mark.parametrize("winners,fmt", [("HA", "BO3"), ("A", "BO5"), ("HAHA", "BO5")])
def test_midseries_projection_and_reload(client, winners, fmt, monkeypatch):
    # Simulate a full local catalog even on a clean checkout.
    ids = CHAMPIONS + [f"Extra{i}" for i in range(173 - len(CHAMPIONS))]
    catalog = SimpleNamespace(status="ready", champions=[SimpleNamespace(id=c, name=c) for c in ids])
    monkeypatch.setattr(riot_catalog, "read_catalog", lambda *a, **kw: catalog)
    view = create(client, setup(winners, fmt))
    series = view["series"]
    game = len(winners) + 1
    assert series["game_no"] == game and series["reachable_games"] == list(range(game, int(fmt[-1]) + 1))
    assert [t["score"] for t in series["teams"]] == [winners.count("H"), winners.count("A")]
    assert not view["draft"]["actions"] and not view["draft"]["bans"]
    assert view["draft"]["selection"]["blue_team_id"] == AWAY
    assert view["draft"]["selection"]["first_pick_team_id"] == HOME
    assert all(m["history_basis"] == "STAFF_ATTESTED" and m["bans"] is m["selection"] is None
               for m in series["completed_maps"])
    available = [c["champion_id"] for c in view["draft"]["pool"] if c["available"]]
    assert len(available) == 173 - 10 * len(winners)
    assert client.get(base(view) + "/snapshot").json() == view
    players = _manual_roster(available)
    registered = client.patch(base(view) + f"/maps/{game}/lineup",
                              json=command(view, players=players, starter_ids=[p["player_id"] for p in players[:5]]))
    assert registered.status_code == 200, registered.text[:200]
    current = registered.json()
    assert current["series"]["completed_maps"] == series["completed_maps"]
    intent = dict(INTENT, required_pick=available[0], flexible_pick=available[1], window="MANUAL")
    response = client.post(base(view) + "/assessment", json=command(current, operation="ASSESS", intent=intent))
    assert response.status_code == 200, response.text[:200]
    projection = response.json()["series_projection"]
    assert projection["role_feasibility"] == "UNKNOWN"
    for branch in projection["branches"]:
        remaining = set(available)
        for row in branch["games"]:
            assert set(row["available_by_team"][HOME]) == remaining
            remaining -= set(sum(row["picks_by_team"].values(), []))
    assert client.get(base(view) + "/snapshot").json()["series_projection"] == projection


@pytest.mark.parametrize("wins,fmt", [("HH", "BO3"), ("HHH", "BO5"), ("AHHH", "BO5"), ("HHHA", "BO5")])
def test_clinched_history(wins, fmt):
    with pytest.raises(ValidationError, match="clinch"):
        ManualSeriesSetup.model_validate(setup(wins, fmt))


def test_decider_can_use_entire_minimum_pool(client, monkeypatch):
    catalog = SimpleNamespace(status="ready", champions=[SimpleNamespace(id=c, name=c) for c in CHAMPIONS])
    monkeypatch.setattr(riot_catalog, "read_catalog", lambda *a, **kw: catalog)
    data = dict(setup("HAHA"), champion_pool=CHAMPIONS[:60])
    current = create(client, data)
    intent = dict(INTENT, required_pick=CHAMPIONS[40], flexible_pick=CHAMPIONS[41], window="MANUAL")
    response = client.post(base(current) + "/assessment", json=command(current, operation="ASSESS", intent=intent))
    assert response.status_code == 200, response.text[:200]
    for branch in response.json()["series_projection"]["branches"]:
        game, = branch["games"]
        assert game["game_no"] == 5 and len(game["available_by_team"][HOME]) == 20


def test_reject_malformed_and_unknown_history(client):
    for key, value in [("winner_team_id", None), ("winner_team_id", "other"), ("game_no", 3),
                       ("blue_team_id", "other"), ("away_picks", CHAMPIONS[:5]),
                       ("home_picks", CHAMPIONS[:4]), ("away_picks", ["Unknown"] + CHAMPIONS[1:5])]:
        data = setup("AH")
        data["prior_maps"][1][key] = value
        if value is None:
            del data["prior_maps"][1][key]
        body = dict(origin="MANUAL", schema_version="1.0", idempotency_key=uuid4().hex, manual_setup=data)
        assert client.post("/v1/workspaces", json=body).status_code in (400, 422)
    data = setup()
    data["prior_maps"][0]["home_picks"][0] = "InvalidRiotId"
    with pytest.raises(domain.DomainError):
        domain.new_manual_state("test", data)


def test_matched_public_counts_and_isolated_tutorial(tmp_path, postgres, monkeypatch):
    store = archive(tmp_path / "public.sqlite", ["A", "B"])
    with TestClient(create_app(postgres.get_uri(), scouting_service=store)) as client:
        runs = client.get(RUNS).json()
        assert len(runs["runs"]) == 10 and runs["public_matchup"]["patch_id"] == "26.17"
        assert runs["latest_receipt_utc"] and runs["latest_match_utc"]
        checks = runs["local_preflight"]
        assert checks["scouting_mode"] == "LEAGUEPEDIA_ARCHIVE" and checks["scouting_schema_v2"]
        assert not checks["grid_archive_admitted"]
        assert not checks["frozen_m02_matched"] and type(checks["grid_open_access_key_present"]) is bool
        engine = client.app.state.draft_range
        with monkeypatch.context() as guard:
            guard.setattr(draft_range, "score_m02_step", lambda *_: pytest.fail("unmatched weights"))
            result = engine.score_legal_pool(["JarvanIV", "Jax"], kind="pick", turn=7, patch="26.17",
                acting_team_id="blue", opponent_team_id="red", side="blue", as_of="2026-10-10T00:00:00Z",
                acting_picks_so_far=[], opponent_picks_so_far=[])
            assert result["eligible_maps"] == result["eligible_actions"] == 1
            assert result["baseline_probs"] == {"JarvanIV": 26/51, "Jax": 25/51}
            assert result["m02_status"] == "UNMATCHED_SOURCE" and not result["all_probs"]
            ids = [f"C{i:02}" for i in range(1, 7)] + ["JarvanIV", "Jax"]
            catalog = SimpleNamespace(status="ready", version="test", champions=[
                SimpleNamespace(id=cid, name=cid, image_url=None) for cid in ids])
            guard.setattr(draft_range, "read_catalog", lambda *_: catalog)
            request = prefix(6, patch_id="26.17", blue_team_id="blue", red_team_id="red",
                             prior_map_champions=[])
            comparison = client.post(COMPARE, json=request).json()
            assert comparison["source_mode"] == "LEAGUEPEDIA_ARCHIVE"
            assert comparison["m02_status"] == "UNMATCHED_SOURCE"
            assert comparison["m02_probability_sum"] is None
            assert comparison["b0_probability_sum"] == pytest.approx(1)
            assert comparison["candidates"][0]["champion_id"] == "JarvanIV"
            assert all(c["m02_probability"] is None and c["delta_vs_b0"] is None
                       for c in comparison["candidates"])
        tutorial = client.post(COMPARE, json=prefix()).json()
        assert tutorial["m02_probability_sum"] == pytest.approx(1)
        assert tutorial["b0_probability_sum"] == pytest.approx(1)


def test_hosted_rejects_private_inputs(hosted, tmp_path):
    for kwargs in (dict(m02_frozen_dir=tmp_path), dict(monitor_source_root=tmp_path),
                   dict(plan_monitor_service=SimpleNamespace(source_mode="LOCAL_GRID_ARCHIVE"))):
        with pytest.raises(ValueError, match="require local judge mode"):
            create_hosted_app(hosted, **kwargs)


def test_preflight_uses_monitor_admission(postgres):
    # The monitor may be admitted independently of the retrospective coaching scenario.
    monitor = SimpleNamespace(source_mode="LOCAL_GRID_ARCHIVE")
    with TestClient(create_app(postgres.get_uri(), plan_monitor_service=monitor)) as client:
        assert client.get(RUNS).json()["local_preflight"]["grid_archive_admitted"] is True


def test_prefix_revelation():
    picks = [dict(turn=i, team_id=t, opponent_id=o, side=t, champion_name=c, type="pick")
             for i, t, o, c in [(8, "red", "blue", "Flex"), (9, "red", "blue", "Top"),
                               (10, "blue", "red", "Mid")]]
    priors = dict(pair={}, player={}, champion={"Flex": {"TOP": 1, "MIDDLE": 1},
                                               "Top": {"TOP": 1}, "Mid": {"MIDDLE": 1}})
    result = scouting.classify_blind_picks_point_in_time(picks, priors)
    assert result["red", "Flex"]["draft_role_status"] == "FLEX_AMBIGUOUS"
    assert result["red", "Flex"]["blind_status"] == "UNCLASSIFIABLE"
    assert result["blue", "Mid"]["blind_status"] == "RESPONSE"


def test_access_partition_and_adjustment(monkeypatch):
    game = dict(game_number=2, top_picks=[dict(champion_name="A", count=1, share=1)], maps=1, opening_access=[])
    scouting._draft_exercise("a", {}, [], [game])
    item = ChampionPriority.model_validate(game["top_picks"][0])
    assert item.k_picked <= item.n_open == 0 and item.pick_when_open_rate is None
    assert item.unknown_count + item.n_open + sum(item.access_exclusions.model_dump().values()) == item.n_total == 1
    with pytest.raises(ValidationError):
        ChampionPriority.model_validate(dict(item.model_dump(), k_picked=1))
    monkeypatch.setattr(scouting, "ADAPTATION_ALPHA", 1)
    series = {i: {1: ["A", "B"], 2: []} for i in range(30)}
    finding = scouting._series_adaptation_finding("team", "Team", "2026-11-01T00:00:00Z", series)
    assert finding["adjusted_p_value"] == 1 and finding["title"] == "Observed later-game usage"


def test_unknown_split_and_new_gap(client, monkeypatch):
    raw = dict(tags=["Mage"], stats={"attackrange": 500}, info=dict(attack=0, magic=0, defense=3))
    assert profile(raw)[:2] == (None, None)
    row = dict(champion_id="A", patch_id="26.17", profile_basis="DDRAGON_DETERMINISTIC_STRUCTURAL",
               ddragon_build="test", damage_ad_pct=None, damage_ap_pct=None, engage_score=.7,
               disengage_score=.7, waveclear_band="HIGH", scaling_profile="MID", range_band="MEDIUM", tags=["Mage"])
    rows = {"A": row, "B": dict(row, champion_id="B", damage_ad_pct=100, damage_ap_pct=0)}
    assert draft_forge.passport(["A"], rows).damage_ad_avg_pct is None
    assert draft_forge.passport(["A", "B"], rows).damage_ad_avg_pct == 100
    original = draft_forge.read_evidence

    def evidence(*args):
        meta, _, summary, pairs = original(*args)
        return meta, rows, summary, pairs

    monkeypatch.setattr(draft_forge, "read_evidence", evidence)
    response = client.post("/v1/draft-forge/evaluate", json=dict(next_role="MIDDLE", ally_slots=[dict(role="TOP", champion_id="A")]))
    candidate = next(c for c in response.json()["candidates"] if c["champion_id"] == "B")
    assert candidate["gaps_introduced"] == ["SINGLE_DAMAGE_PROFILE_HEAVY_AD"]
    assert candidate["synergies"][0]["shrunk_win_rate"] is None


def test_clash_joint_coverage(client):
    roster = [pool(role, "a", "b", "c") for role in draft_forge.CANONICAL_ROLES]
    result = client.post(CLASH, json=dict(roster=roster)).json()
    assert result["max_distinct_fill"] == 3 and result["squad_status"] == "GAP"
    assert result["deficient_roles"] == list(draft_forge.CANONICAL_ROLES)
    roster = [pool(role, "a", "b", "c", "d", "e", "f") for role in draft_forge.CANONICAL_ROLES]
    joint = client.post(CLASH, json=dict(roster=roster, planned_bans=["a"], enemy_target_bans=["b"])).json()
    assert len(joint["primary_comp"]) == 5 and joint["max_distinct_fill"] == 4
    assert joint["squad_status"] == "GAP" and "4/5" in joint["draft_checklist"][0]


def test_timer_and_distinct_spatial_prerequisites():
    _, snap = plan_monitor._extract_synthetic_at(1, 560)
    home, away = plan_monitor.TEAM_IDS

    def player(pid, x, y, alive=True):
        point = dict(x=x, y=y)
        return dict(team_id=home, player_id=pid, alive=alive, position=point, sector=_sector(point),
                    pit_proximity=_pit_proximity(point))

    dragon = player("one", 9850, 4400)
    other = player("two", 9840, 4420)
    upper = player("upper", 5000, 10400)
    valid = dict(currentSeconds=40, ticking=True, ticksBackwards=True)

    def evaluate(players, clock):
        frame = dict(seconds=560, players=players, npcs=[dict(npc_id="oceanDrake", alive=False, respawnClock=clock)])
        return plan_monitor._evaluate_window_at(snap, [frame], as_of_seconds=560, ally_team=home, enemy_team=away,
            perspective=Perspective(kind="OBSERVER", team_id=None), plan_id=None, plan_version=None,
            window_id="dragon", fallback_text="Back away.")

    for clock in (None, {}, dict(valid, currentSeconds="40"), dict(valid, ticking=False), dict(valid, ticksBackwards=False)):
        window = evaluate([dragon, other], clock)
        assert window.status == "UNKNOWN" and not window.prerequisites[0].satisfied and window.earliest_game_ms is None
    for group, expected in [([upper], 0), ([dragon], 1), ([dragon, dragon], 1), ([dragon, dict(other, alive=False)], 1)]:
        window = evaluate(group, valid)
        assert window.status != "OPEN" and window.prerequisites[1].detail.startswith(str(expected))
    assert all(p.satisfied for p in evaluate([dragon, other], valid).prerequisites[:2])


def test_unsupported_reversal_invalidates_until_full_state():
    reducer = boot()
    reducer.apply(staged(2, [event("reverse", "team-!picked-character")]))
    assert not reducer.snapshot()["observed_state"]
    assert "DOWNSTREAM_STATE_INVALIDATED" in reducer.snapshot()["warnings"]
    reducer.apply(staged(3, [event("fresh", full=True, seriesState=initial())]))
    assert reducer.snapshot()["observed_state"] and "DOWNSTREAM_STATE_INVALIDATED" not in reducer.snapshot()["warnings"]


def test_missing_gate_metrics_and_unknown_mass(tmp_path):
    assert strategic_agent._format_pct(None) == "unknown"
    registry = OpsRunner(tmp_path, mode="SYNTHETIC").model_registry
    registry.register_model(model_id="M02", version="test", target_domain="draft", patch_domain="16.23",
                            weights_sha256="sha256:" + "1"*64, dataset_version="ds", feature_version="v1",
                            as_of_cutoff_utc="2026-12-03T00:00:00Z")
    metrics = GateEvaluationInput(True, True, True, True, -0.5, multiclass_calibration_verified=True,
                                  subgroup_guardrails_passed=True, independent_review_completed=True)
    assert registry.evaluate_and_gate_promotion("M02", "test", metrics).failed_gates == ["G4", "G5", "G7"]
    good = replace(metrics, ece=.01, support_series=50, coverage=.91, p95_latency_ms=20.)
    for field, gate in [("ece", "G4"), ("coverage", "G5"), ("support_series", "G5"), ("p95_latency_ms", "G7")]:
        for value in (None, float("nan"), float("inf")):
            decision = registry.evaluate_and_gate_promotion("M02", "test", replace(good, **{field: value}))
            assert decision.decision == "BLOCKED" and decision.failed_gates == [gate]
            assert decision.gate_results[int(gate[1])].detail == "Required measured evidence missing or non-finite."
