"""Stage 3 tests: pure-Python M02_L2_cond shadow parity, Fearless legality, +24h embargo, 5! flex, dual pool_basis."""
from __future__ import annotations

from collections import Counter
import copy
from datetime import datetime, timedelta, timezone
import importlib.util
import json
import math
from pathlib import Path
import sys
from uuid import uuid4

import pytest

from rift_oracle import draft_range as dr
from rift_oracle.adapters.grid.roles import RoleObservation
from rift_oracle.scouting import ScoutingService, _synthetic_scouting_payload
from rift_oracle.stage01_model import LIFECYCLE_STATUS, Stage01Scorer
from scripts.build_stage02_scouting_store import build_scouting_store

ROOT = Path(__file__).resolve().parents[2]
EXTERNAL_ARCHIVE_DIR = ROOT.parent / "stl-hackathon-2026-grid-starter" / "kairon-stage01-v016"
FROZEN_M02_DIR = EXTERNAL_ARCHIVE_DIR / "kr-grid-02-frozen"
SCOUTING_SQLITE = EXTERNAL_ARCHIVE_DIR / "scouting_stage02.sqlite"

HAS_ML_STACK = all(importlib.util.find_spec(mod) is not None for mod in ("numpy", "scipy"))


def _write_corpus(tmp_path: Path, name: str, payload: dict) -> Path:
    path = tmp_path / name
    path.write_text(json.dumps(payload, sort_keys=True), encoding="utf-8")
    return path


def _post(client, path: str, body: dict):
    return client.post(path, json=body, headers={"Content-Type": "application/json"})


def _command(state: dict, **extra) -> dict:
    return {
        "schema_version": "1.0",
        "workspace_id": state["workspace_id"],
        "context_ref": state["context_ref"],
        "expected_state_version": state["context"]["state_version"],
        "idempotency_key": str(uuid4()),
        **extra,
    }


def _create_workspace(client, fixture_id: str | None = None) -> dict:
    body = {"schema_version": "1.0", "idempotency_key": str(uuid4())}
    if fixture_id is not None:
        body["fixture_id"] = fixture_id
    resp = _post(client, "/v1/workspaces", body)
    assert resp.status_code == 201, resp.text
    return resp.json()


def _fill_and_lock_draft(client, state: dict) -> dict:
    while not state["draft"]["complete"]:
        nxt = state["draft"]["next_action"]
        champ = next(item["champion_id"] for item in state["draft"]["pool"] if item["available"])
        resp = _post(
            client,
            f"/v1/drafts/{state['draft']['draft_id']}/actions",
            _command(
                state,
                expected_draft_version=state["draft"]["draft_version"],
                action={"kind": nxt["kind"], "acting_team_id": nxt["acting_team_id"], "champion_id": champ},
            ),
        )
        assert resp.status_code == 200, resp.text
        state = resp.json()
    resp = _post(
        client,
        f"/v1/drafts/{state['draft']['draft_id']}/lock",
        _command(state, expected_draft_version=state["draft"]["draft_version"]),
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def _complete_map_and_advance(client, state: dict) -> dict:
    state = _fill_and_lock_draft(client, state)
    plan = state["plan"]
    resp = _post(
        client,
        f"/v1/plans/{plan['plan_id']}/activate",
        _command(
            state,
            expected_plan_version=plan["plan_version"],
            selected_revision=plan["plan_version"],
            originating_context_hash=state["context_ref"]["context_hash"],
        ),
    )
    assert resp.status_code == 200, resp.text
    state = resp.json()
    session_id = state["replay"]["session_id"]
    max_ms = state["replay"]["max_game_ms"]
    resp = _post(
        client,
        f"/v1/replay/sessions/{session_id}/commands",
        _command(state, command="seek", cursor_game_ms=max_ms),
    )
    assert resp.status_code == 200, resp.text
    state = resp.json()
    resp = _post(client, f"/v1/maps/{state['context']['map_id']}/review", _command(state))
    assert resp.status_code == 200, resp.text
    state = resp.json()
    resp = _post(client, f"/v1/workspaces/{state['workspace_id']}/next-map", _command(state))
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_stdlib_only_no_ml_runtime_deps_and_numerical_stability():
    # Pure-Python draft_range module must never import numpy/scipy/catboost.
    import ast

    tree = ast.parse(Path(dr.__file__).read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert not (imported & {"numpy", "scipy", "catboost", "sklearn", "torch"})

    # Dual pool_basis helper contract.
    assert dr.pool_basis_metadata(official_verified=True) == ("OFFICIAL_VERIFIED", [])
    assert dr.pool_basis_metadata(official_verified=False) == (
        "PATCH_POOL_MINUS_FEARLESS",
        ["DISABLEMENTS_UNVERIFIED"],
    )

    # Extreme logits stay finite and sum to 1.0 within 1e-12.
    feats = [
        [1000.0] + [0.0] * 9,
        [999.0] + [0.0] * 9,
        [-1000.0] + [0.0] * 9,
    ]
    weights = (1.0,) + (0.0,) * 9
    probs = dr.score_m02_step(feats, weights)
    assert all(math.isfinite(p) and 0.0 <= p <= 1.0 for p in probs)
    assert abs(sum(probs) - 1.0) <= 1e-12
    assert probs[0] > probs[1] > probs[2]
    assert dr.score_m02_step([], weights) == []


@pytest.mark.skipif(not HAS_ML_STACK, reason="Requires research venv with numpy/scipy for ConditionalLogitM02 parity")
def test_exact_numerical_parity_with_stage01_kr_grid_02():
    """Verify <= 1e-12 parity between stdlib draft_range.py and scripts/stage01_kr_grid_02.py:ConditionalLogitM02."""
    import numpy as np
    from scripts import stage01_kr_grid_02 as ref

    as_of = datetime(2026, 11, 30, 12, 0, 0, tzinfo=timezone.utc)
    t_old = as_of - timedelta(days=10)
    t_recent = as_of - timedelta(days=3)

    state = ref.PrequentialState()
    legal_pool = ["Ahri", "Azir", "Corki", "Gnar", "Jinx", "K'Sante", "Lee Sin", "Orianna", "Vi", "Xayah"]

    # Populate identical prequential counts across picks, bans, patches, teams, sides, phases, and role history.
    global_pick = Counter({"Ahri": 14, "Azir": 22, "Corki": 9, "Gnar": 11, "Jinx": 15, "Vi": 18, "Orianna": 7})
    global_ban = Counter({"Azir": 25, "Vi": 20, "K'Sante": 17, "Ahri": 8, "Gnar": 6})
    patch_pick = Counter({"Ahri": 6, "Azir": 10, "Corki": 4, "Vi": 9, "Jinx": 5})
    patch_ban = Counter({"Azir": 12, "Vi": 8, "K'Sante": 7, "Ahri": 3})
    recent_pick = Counter({"Ahri": 4, "Azir": 6, "Vi": 5, "Orianna": 2})
    recent_ban = Counter({"Azir": 7, "K'Sante": 4, "Vi": 3})
    team_pick = Counter({"Ahri": 5, "Vi": 4, "Jinx": 3})
    team_ban = Counter({"Azir": 6, "K'Sante": 3})
    opp_pick = Counter({"Azir": 8, "Gnar": 5, "Vi": 4, "Corki": 2})
    side_pick = Counter({"Ahri": 7, "Azir": 12, "Vi": 9, "Jinx": 8})
    side_ban = Counter({"Azir": 14, "Vi": 11, "K'Sante": 9})
    phase_pick = Counter({"Azir": 8, "Vi": 7, "Ahri": 5})
    phase_ban = Counter({"Azir": 15, "K'Sante": 11, "Vi": 10})

    state.global_actions["pick"] = global_pick
    state.global_total["pick"] = sum(global_pick.values())
    state.global_actions["ban"] = global_ban
    state.global_total["ban"] = sum(global_ban.values())
    state.patch_actions["pick"]["26.23"] = patch_pick
    state.patch_total["pick"]["26.23"] = sum(patch_pick.values())
    state.patch_actions["ban"]["26.23"] = patch_ban
    state.patch_total["ban"]["26.23"] = sum(patch_ban.values())
    state.team_actions["pick"]["team-a"] = team_pick
    state.team_total["pick"]["team-a"] = sum(team_pick.values())
    state.team_actions["ban"]["team-a"] = team_ban
    state.team_total["ban"]["team-a"] = sum(team_ban.values())
    state.team_actions["pick"]["team-b"] = opp_pick
    state.team_total["pick"]["team-b"] = sum(opp_pick.values())
    state.side_actions["pick"]["blue"] = side_pick
    state.side_total["pick"]["blue"] = sum(side_pick.values())
    state.side_actions["ban"]["blue"] = side_ban
    state.side_total["ban"]["blue"] = sum(side_ban.values())
    state.phase_actions["pick"]["PICK_B1"] = phase_pick
    state.phase_total["pick"]["PICK_B1"] = sum(phase_pick.values())
    state.phase_actions["ban"]["BAN_1"] = phase_ban
    state.phase_total["ban"]["BAN_1"] = sum(phase_ban.values())

    # Role observations (with a flex champion Corki split across MIDDLE/BOTTOM)
    role_specs = [
        ("p1", "Gnar", "TOP", t_old), ("p1", "Gnar", "TOP", t_recent),
        ("p2", "K'Sante", "TOP", t_old),
        ("p3", "Vi", "JUNGLE", t_old), ("p3", "Vi", "JUNGLE", t_recent),
        ("p4", "Lee Sin", "JUNGLE", t_old),
        ("p5", "Ahri", "MIDDLE", t_old), ("p5", "Azir", "MIDDLE", t_recent),
        ("p6", "Corki", "MIDDLE", t_old), ("p6", "Corki", "BOTTOM", t_recent),
        ("p7", "Jinx", "BOTTOM", t_old), ("p8", "Xayah", "BOTTOM", t_recent),
        ("p9", "Orianna", "MIDDLE", t_old),
    ]
    for pid, champ, role, rel in role_specs:
        state.role_history.append(RoleObservation(pid, champ, role, rel))

    priors = state.role_priors(as_of)

    # Use real frozen weights when available, plus synthetic weights.
    weight_sets = [dr.SYNTHETIC_M02_WEIGHTS]
    if (FROZEN_M02_DIR / "frozen_manifest.json").is_file():
        frozen_weights, _ = dr.load_frozen_m02_weights(FROZEN_M02_DIR)
        weight_sets.append(frozen_weights)

    for weights_map in weight_sets:
        for kind, phase, g_c, p_c, r_c, t_c, s_c, ph_c in [
            ("pick", "PICK_B1", global_pick, patch_pick, recent_pick, team_pick, side_pick, phase_pick),
            ("ban", "BAN_1", global_ban, patch_ban, recent_ban, team_ban, side_ban, phase_ban),
        ]:
            acting_picks = ["Gnar", "Corki"]
            opp_picks = ["Vi", "Ahri"]
            ref_X = ref.build_m02_step_matrix(
                legal_pool,
                kind=kind,
                patch="26.23",
                acting_team="team-a",
                opponent_team="team-b",
                side="blue",
                phase=phase,
                as_of=as_of,
                state=state,
                acting_picks_so_far=acting_picks,
                opponent_picks_so_far=opp_picks,
                recent_counts_pair=(r_c, sum(r_c.values())),
            )
            stdlib_X = dr.build_m02_features(
                legal_pool,
                kind=kind,
                global_counts=g_c,
                global_total=sum(g_c.values()),
                patch_counts=p_c,
                patch_total=sum(p_c.values()),
                recent_counts=r_c,
                recent_total=sum(r_c.values()),
                team_counts=t_c,
                team_total=sum(t_c.values()),
                opp_pick_counts=opp_pick,
                opp_pick_total=sum(opp_pick.values()),
                side_counts=s_c,
                side_total=sum(s_c.values()),
                phase_counts=ph_c,
                phase_total=sum(ph_c.values()),
                priors=priors,
                acting_picks_so_far=acting_picks,
                opponent_picks_so_far=opp_picks,
            )
            max_feat_diff = max(
                abs(float(ref_X[i, j]) - stdlib_X[i][j])
                for i in range(len(legal_pool))
                for j in range(10)
            )
            assert max_feat_diff <= 1e-12

            model = ref.ConditionalLogitM02(l2=1.0)
            model.weights = np.array(weights_map[kind], dtype=np.float64)
            ref_probs = model.predict_step_probs(ref_X)
            stdlib_probs = dr.score_m02_step(stdlib_X, weights_map[kind])

            max_prob_diff = max(abs(float(ref_probs[i]) - stdlib_probs[i]) for i in range(len(legal_pool)))
            assert max_prob_diff <= 1e-12
            assert abs(sum(stdlib_probs) - 1.0) <= 1e-12


def test_strict_as_known_then_embargo_on_sqlite_m02_counts(tmp_path: Path):
    base_payload = _synthetic_scouting_payload()
    as_of = "2026-11-27T00:00:00Z"  # effective cutoff = 2026-11-26T00:00:00Z
    past_only = {
        **base_payload,
        "series": [s for s in base_payload["series"] if s["released_at"] < "2026-11-26T00:00:00Z"],
    }
    with_future = copy.deepcopy(past_only)
    template = copy.deepcopy(base_payload["series"][-1])
    for idx, (rel, map_as_of, picks) in enumerate([
        ("2026-11-26T00:00:00Z", "2026-11-25T22:00:00Z", ["C23", "C24", "C25", "C26", "C27"]),  # exact boundary (excluded!)
        ("2026-11-26T12:00:00Z", "2026-11-26T10:00:00Z", ["C23", "C24", "C25", "C26", "C27"]),  # inside +24h embargo
        ("2026-12-03T12:00:00Z", "2026-12-03T10:00:00Z", ["C23", "C24", "C25", "C26", "C27"]),  # strictly future
    ], 1):
        extra = copy.deepcopy(template)
        extra["series_id"] = f"m02-future-{idx}"
        extra["released_at"] = rel
        extra["scheduled_start"] = map_as_of
        extra["maps"][0]["series_id"] = extra["series_id"]
        extra["maps"][0]["game_id"] = f"m02-future-{idx}-g1"
        extra["maps"][0]["as_of"] = map_as_of
        extra["maps"][0]["blue_picks"] = picks
        with_future["series"].append(extra)

    db_past = tmp_path / "past.sqlite"
    db_future = tmp_path / "future.sqlite"
    build_scouting_store(_write_corpus(tmp_path, "past.json", past_only), db_past, expected_commit="synthetic-stage02-v1")
    build_scouting_store(_write_corpus(tmp_path, "future.json", with_future), db_future, expected_commit="synthetic-stage02-v1")

    svc_past = dr.DraftRangeService(ScoutingService(db_past))
    svc_future = dr.DraftRangeService(ScoutingService(db_future))
    pool = ["C01", "C06", "C07", "C23", "C24"]

    res_past = svc_past.score_legal_pool(
        pool, kind="pick", turn=7, patch="26.23", acting_team_id="team-ember", opponent_team_id="team-aurora",
        side="blue", as_of=as_of, acting_picks_so_far=[], opponent_picks_so_far=[], top_k=5,
    )
    res_future = svc_future.score_legal_pool(
        pool, kind="pick", turn=7, patch="26.23", acting_team_id="team-ember", opponent_team_id="team-aurora",
        side="blue", as_of=as_of, acting_picks_so_far=[], opponent_picks_so_far=[], top_k=5,
    )
    assert res_past["all_probs"] == res_future["all_probs"]
    assert res_past["priors"] == res_future["priors"]

    # Advancing as_of by 1 second admits m02-future-1 (released at 2026-11-26T00:00:00Z), lifting C23 probability.
    res_later = svc_future.score_legal_pool(
        pool, kind="pick", turn=7, patch="26.23", acting_team_id="team-ember", opponent_team_id="team-aurora",
        side="blue", as_of="2026-11-27T00:00:01Z", acting_picks_so_far=[], opponent_picks_so_far=[], top_k=5,
    )
    assert res_later["all_probs"]["C23"] > res_past["all_probs"]["C23"]


def test_five_factorial_flex_resolved_ambiguous_unknown_and_unassigned_mass():
    priors = {
        "pair": {},
        "player": {},
        "champion": {
            "C01": {"TOP": 10},
            "C02": {"JUNGLE": 10},
            "C03": {"MIDDLE": 10},
            "C04": {"BOTTOM": 10},
            "C05": {"SUPPORT": 10},
            "C_FLEX_A": {"TOP": 5, "MIDDLE": 5},
            "C_FLEX_B": {"TOP": 5, "MIDDLE": 5},
        },
    }
    # 1a. Partial resolved composition: 2 of 5 roles filled -> unassigned_mass = 3/5 = 0.6.
    partial = dr._flex_assignment_view(
        "team-aurora", "Aurora", "BLUE", [("C01", "Champion 01"), ("C02", "Champion 02")], priors
    )
    assert partial["status"] == "RESOLVED"
    assert abs(partial["unassigned_mass"] - 0.6) <= 1e-6
    assert partial["picks"][0]["resolved_role"] == "TOP"
    assert partial["picks"][1]["resolved_role"] == "JUNGLE"

    # 1b. Full 5-champion resolved composition -> unassigned_mass = 0.0.
    full_resolved = dr._flex_assignment_view(
        "team-aurora",
        "Aurora",
        "BLUE",
        [("C01", "Champion 01"), ("C02", "Champion 02"), ("C03", "Champion 03"), ("C04", "Champion 04"), ("C05", "Champion 05")],
        priors,
    )
    assert full_resolved["status"] == "RESOLVED"
    assert full_resolved["unassigned_mass"] == 0.0

    # 2. Flex ambiguous: C_FLEX_A + C_FLEX_B symmetric TOP/MIDDLE swap -> 2 assignments, 1 bit entropy.
    ambiguous = dr._flex_assignment_view(
        "team-ember", "Ember", "RED", [("C_FLEX_A", "Flex A"), ("C_FLEX_B", "Flex B")], priors
    )
    assert ambiguous["status"] == "FLEX_AMBIGUOUS"
    assert ambiguous["assignment_count"] == 2
    assert abs(ambiguous["entropy_bits"] - 1.0) <= 1e-6
    assert abs(ambiguous["unassigned_mass"] - 0.6) <= 1e-6
    assert all(p["status"] == "FLEX_AMBIGUOUS" for p in ambiguous["picks"])

    # 3. Unknown champion with zero prior -> explicit UNKNOWN status & unassigned_mass == 1.0
    unknown = dr._flex_assignment_view(
        "team-ember", "Ember", "RED", [("C_UNSEEN", "Unseen")], priors
    )
    assert unknown["status"] == "UNKNOWN"
    assert unknown["unassigned_mass"] == 1.0
    assert unknown["picks"][0]["status"] == "UNKNOWN"
    assert unknown["picks"][0]["role_marginals"] == {}


def test_stage03_api_fearless_depletion_dual_pool_basis_governance_and_archival_stage01(client):
    # Legacy Stage01Scorer is explicitly marked ARCHIVAL_SUPERSEDED while preserving /v1/retrospective/map-strength.
    assert LIFECYCLE_STATUS == "ARCHIVAL_SUPERSEDED"
    assert Stage01Scorer.lifecycle_status == "ARCHIVAL_SUPERSEDED"

    # Create a BO3 series workspace (rehearsal-bo3-a plays Maps 1, 2, and 3) to verify Fearless depletion.
    ws = _create_workspace(client, fixture_id="rehearsal-bo3-a")
    wid = ws["workspace_id"]

    # Check draft-range endpoint on Map 1 Turn 1.
    r1 = client.get(f"/v1/workspaces/{wid}/draft-range?top_k=5")
    assert r1.status_code == 200, r1.text
    assert r1.headers.get("cache-control") == "no-store"
    body1 = r1.json()
    assert body1["status"] == "ACTIVE_TURN"
    assert body1["game_no"] == 1
    assert body1["turn"] == 1
    assert body1["action_kind"] == "BAN"
    assert body1["source_mode"] == "SYNTHETIC_FIXTURE"
    assert body1["synthetic"] is True
    assert body1["pool_basis"] == "PATCH_POOL_MINUS_FEARLESS"
    assert body1["pool_basis_caveats"] == ["DISABLEMENTS_UNVERIFIED"]
    assert body1["model_id"] == "M02_L2_cond"
    assert body1["serving_admission"] == "MODEL_NOT_ADMITTED"
    assert body1["shadow_status"] == "OFFLINE_PROSPECTIVE_CANDIDATE_PENDING_G0_G8"
    assert body1["m01_map_win"]["status"] == "ABSTAIN"
    assert body1["m01_map_win"]["serving_admission"] == "MODEL_NOT_ADMITTED"
    assert body1["m01_map_win"]["reason_code"] == "KR_GRID_03_AWAITING_SEALED_HOLDOUT"
    assert body1["m01_map_win"]["estimate"] is None
    assert len(body1["candidates"]) == 5
    assert body1["other_count"] == body1["legal_pool_size"] - 5
    assert abs(body1["probability_sum"] - 1.0) <= 1e-12
    assert abs(sum(c["probability"] for c in body1["candidates"]) + body1["other_mass"] - 1.0) <= 1e-12

    # Invalid top_k returns 422 + Cache-Control: no-store.
    r_bad = client.get(f"/v1/workspaces/{wid}/draft-range?top_k=11")
    assert r_bad.status_code == 422
    assert r_bad.headers.get("cache-control") == "no-store"

    # Unknown workspace returns 404 + Cache-Control: no-store.
    r_missing = client.get("/v1/workspaces/ws-does-not-exist/draft-range")
    assert r_missing.status_code == 404
    assert r_missing.headers.get("cache-control") == "no-store"

    # Ban the top-ranked candidate on Turn 1 and verify it gets zero mass / disappears from Turn 2 legal pool.
    top_champ_t1 = body1["candidates"][0]["champion_id"]
    nxt = ws["draft"]["next_action"]
    r_act = _post(
        client,
        f"/v1/drafts/{ws['draft']['draft_id']}/actions",
        _command(
            ws,
            expected_draft_version=ws["draft"]["draft_version"],
            action={"kind": nxt["kind"], "acting_team_id": nxt["acting_team_id"], "champion_id": top_champ_t1},
        ),
    )
    assert r_act.status_code == 200, r_act.text
    ws = r_act.json()
    r2 = client.get(f"/v1/workspaces/{wid}/draft-range?top_k=10")
    assert r2.status_code == 200
    body2 = r2.json()
    assert body2["turn"] == 2
    assert body2["legal_pool_size"] == body1["legal_pool_size"] - 1
    assert all(c["champion_id"] != top_champ_t1 for c in body2["candidates"])
    assert abs(sum(c["probability"] for c in body2["candidates"]) + body2["other_mass"] - 1.0) <= 1e-12

    # Advance through Map 1 -> Map 2 and verify Fearless carryover removes all 10 Map 1 picks from Map 2 legal pool!
    ws_map2 = _complete_map_and_advance(client, ws)
    assert ws_map2["series"]["game_no"] == 2
    map1_picks = {
        champ
        for team_picks in ws_map2["series"]["completed_maps"][0]["picks"].values()
        for champ in team_picks
    }
    assert len(map1_picks) == 10

    # Verify full internal probability vector assigns ZERO mass to Fearless picks and sums to 1.0.
    state_map2 = client.app.state.store.read_state(wid)
    r_m2 = client.get(f"/v1/workspaces/{wid}/draft-range?top_k=10")
    assert r_m2.status_code == 200
    body_m2 = r_m2.json()
    assert body_m2["game_no"] == 2
    assert body_m2["legal_pool_size"] == body1["legal_pool_size"] - 10
    assert not (map1_picks & {c["champion_id"] for c in body_m2["candidates"]})
    assert abs(body_m2["probability_sum"] - 1.0) <= 1e-12
    assert abs(sum(c["probability"] for c in body_m2["candidates"]) + body_m2["other_mass"] - 1.0) <= 1e-12

    # Also verify assessment view AND series_projection carry dual pool_basis on Map 2 before any Map 2 draft action.
    avail_m2 = [item["champion_id"] for item in ws_map2["draft"]["pool"] if item["available"]]
    r_assess = _post(
        client,
        f"/v1/workspaces/{wid}/assessment",
        _command(
            ws_map2,
            operation="ASSESS",
            intent={
                "objective": "Hold mid lane priority for first river spawn.",
                "win_condition": "Protect scaling carry through two neutral setups.",
                "priority": "Secure reliable engage before second ban phase.",
                "fallback": "Trade cross-map plates if mid priority is contested.",
                "required_pick": avail_m2[0],
                "flexible_pick": avail_m2[1],
                "pick_order": "FIRST",
                "window": "RIVER_09",
            },
        ),
    )
    assert r_assess.status_code == 200, r_assess.text
    ws_m2_assessed = r_assess.json()
    assessed = ws_m2_assessed["assessment"]
    assert assessed["pool_basis"] == "PATCH_POOL_MINUS_FEARLESS"
    assert assessed["pool_basis_caveats"] == ["DISABLEMENTS_UNVERIFIED"]
    assert ws_m2_assessed["series_projection"]["pool_basis"] == "PATCH_POOL_MINUS_FEARLESS"
    assert ws_m2_assessed["series_projection"]["pool_basis_caveats"] == ["DISABLEMENTS_UNVERIFIED"]

    # Legacy /v1/retrospective/map-strength endpoint remains backward compatible (NO_RECOMMENDATION, estimate=None).
    r_m01 = _post(client, "/v1/retrospective/map-strength", ws_map2["context"])
    assert r_m01.status_code == 200
    m01_body = r_m01.json()
    assert m01_body["status"] == "NO_RECOMMENDATION"
    assert m01_body["estimate"] is None
    assert m01_body["reason_codes"] == ["MODEL_WEIGHTS_MISSING"]
    assert any("ARCHIVAL_SUPERSEDED" in a for a in m01_body["assumptions"])

    # Also verify Map 2 -> Map 3 Fearless depletion removes 20 confirmed picks!
    # First return to manual draft so we can fill Map 2.
    ws_m2_assessed = r_assess.json()
    r_manual = _post(
        client,
        f"/v1/workspaces/{wid}/assessment",
        _command(ws_m2_assessed, operation="MANUAL_DRAFT"),
    )
    assert r_manual.status_code == 200, r_manual.text
    ws_map3 = _complete_map_and_advance(client, r_manual.json())
    assert ws_map3["series"]["game_no"] == 3
    all_prior_picks = {
        champ
        for cm in ws_map3["series"]["completed_maps"]
        for team_picks in cm["picks"].values()
        for champ in team_picks
    }
    assert len(all_prior_picks) == 20
    r_m3 = client.get(f"/v1/workspaces/{wid}/draft-range?top_k=10")
    assert r_m3.status_code == 200
    body_m3 = r_m3.json()
    assert body_m3["game_no"] == 3
    assert body_m3["legal_pool_size"] == body1["legal_pool_size"] - 20
    assert not (all_prior_picks & {c["champion_id"] for c in body_m3["candidates"]})
    assert abs(body_m3["probability_sum"] - 1.0) <= 1e-12
    # Confirm state_map2 reference stayed cleanly usable
    assert state_map2["game_no"] == 2


@pytest.mark.skipif(
    not ((FROZEN_M02_DIR / "frozen_manifest.json").is_file() and SCOUTING_SQLITE.is_file()),
    reason="External local GRID archive (kr-grid-02-frozen + scouting_stage02.sqlite) not present",
)
def test_local_grid_archive_smoke_frozen_weights_and_sqlite():
    scouting = ScoutingService(SCOUTING_SQLITE)
    service = dr.DraftRangeService(scouting, frozen_dir=FROZEN_M02_DIR)
    assert service.source_mode == "LOCAL_GRID_ARCHIVE"
    assert service.synthetic is False

    teams = scouting.list_teams()["teams"]
    assert len(teams) >= 2
    t1 = teams[0]["team_id"]
    t2 = teams[1]["team_id"]

    # Query top champions from the SQLite archive dynamically (zero hardcoded real match IDs in Git).
    with scouting._connection() as conn:
        champ_rows = conn.execute(
            "SELECT DISTINCT champion_name FROM draft_actions ORDER BY champion_name LIMIT 25"
        ).fetchall()
    legal_pool = [str(r["champion_name"]) for r in champ_rows]
    assert len(legal_pool) >= 10

    scored = service.score_legal_pool(
        legal_pool,
        kind="pick",
        turn=7,
        patch="26.23",
        acting_team_id=t1,
        opponent_team_id=t2,
        side="blue",
        as_of="2026-11-30T12:00:00Z",
        acting_picks_so_far=[],
        opponent_picks_so_far=[],
        top_k=5,
    )
    assert scored["legal_pool_size"] == len(legal_pool)
    assert abs(scored["probability_sum"] - 1.0) <= 1e-12
    top_sum = sum(p for _, p in scored["top_candidates"])
    assert abs(top_sum + scored["other_mass"] - 1.0) <= 1e-12
    assert len(scored["top_candidates"]) == 5
    assert scored["other_count"] == len(legal_pool) - 5


def test_f1_ieee754_probability_sum_over_one_clamped_before_schema_validation():
    import random
    from rift_oracle import domain
    from rift_oracle.draft_range_models import DraftRangeResponse

    # Reproduce exact IEEE-754 float64 sum == 1.0 + 2.22e-16 (1.0000000000000002)
    # across deterministic RNG trials (including rng = random.Random(42), trial 29, k = 10).
    rng = random.Random(42)
    saw_over_one = False
    for trial in range(60):
        logits = [rng.uniform(-5.0, 5.0) for _ in range(10)]
        feats = [[val] + [0.0] * 9 for val in logits]
        weights = (1.0,) + (0.0,) * 9
        probs = dr.score_m02_step(feats, weights)
        raw_sum = sum(probs)
        assert abs(raw_sum - 1.0) <= 1e-12
        if raw_sum > 1.0:
            saw_over_one = True
        assert all(0.0 <= p <= 1.0 for p in probs)
        # Clamped probability_sum and other_mass must strictly satisfy DraftRangeResponse Probability bounds [0, 1].
        clamped_sum = dr._clamp_unit(raw_sum)
        assert 0.0 <= clamped_sum <= 1.0
        if trial == 29 or raw_sum > 1.0:
            state = domain.new_state("connected-two-map-v1")
            ctx_ref = domain.context_reference(domain.current_context(state))
            top = sorted(enumerate(probs, 1), key=lambda x: (-x[1], x[0]))[:5]
            other_mass = dr._clamp_unit(1.0 - sum(p for _, p in top))
            validated = DraftRangeResponse.model_validate({
                "schema_version": "1.0",
                "workspace_id": state["workspace_id"],
                "branch_id": state["branch_id"],
                "game_no": 1,
                "draft_id": state["draft"]["draft_id"],
                "draft_version": 0,
                "context_hash": ctx_ref["context_hash"],
                "as_of": "2026-11-30T11:59:59Z",
                "embargo_hours": 24,
                "effective_release_cutoff": "2026-11-29T11:59:59Z",
                "status": "ACTIVE_TURN",
                "turn": 1,
                "acting_team_id": "team-aurora",
                "acting_team_name": "Aurora",
                "action_kind": "BAN",
                "phase": "BAN_1",
                "patch_id": "26.23",
                "legal_pool_size": 10,
                "pool_basis": "PATCH_POOL_MINUS_FEARLESS",
                "pool_basis_caveats": ["DISABLEMENTS_UNVERIFIED"],
                "source_mode": "SYNTHETIC_FIXTURE",
                "synthetic": True,
                "top_k": 5,
                "candidates": [
                    {
                        "rank": rank,
                        "champion_id": f"C{idx:02}",
                        "champion_name": f"Champion {idx:02}",
                        "probability": dr._clamp_unit(prob),
                        "riot_catalog_image_url": None,
                    }
                    for rank, (idx, prob) in enumerate(top, 1)
                ],
                "other_mass": other_mass,
                "other_count": 5,
                "probability_sum": clamped_sum,
                "model_id": dr.MODEL_ID,
                "model_weights_sha256": dr._weights_digest(dr.SYNTHETIC_M02_WEIGHTS),
                "serving_admission": dr.SERVING_ADMISSION,
                "shadow_status": dr.SHADOW_STATUS,
                "flex_by_team": [],
                "m01_map_win": {},
                "limitations": [],
            })
            assert 0.0 <= validated.probability_sum <= 1.0
    assert saw_over_one, "Expected at least one IEEE-754 float64 softmax sum > 1.0 in deterministic trials"


def _write_mock_frozen_dir(tmp_path: Path, *, with_checksums: bool = True) -> Path:
    import hashlib

    frozen = tmp_path / "frozen"
    frozen.mkdir(parents=True, exist_ok=True)
    manifest = {
        "model_admission": "MODEL_NOT_ADMITTED",
        "m02": {
            "picks": {"l2_weights": list(dr.SYNTHETIC_M02_WEIGHTS["pick"])},
            "bans": {"l2_weights": list(dr.SYNTHETIC_M02_WEIGHTS["ban"])},
        },
    }
    manifest_bytes = json.dumps(manifest, sort_keys=True).encode("utf-8")
    (frozen / "frozen_manifest.json").write_bytes(manifest_bytes)
    sibling_bytes = b"mock-frozen-model-artifact"
    (frozen / "m02_cb_pick.cbm").write_bytes(sibling_bytes)
    if with_checksums:
        checksums = {
            "frozen_manifest.json": hashlib.sha256(manifest_bytes).hexdigest(),
            "m02_cb_pick.cbm": hashlib.sha256(sibling_bytes).hexdigest(),
        }
        (frozen / "checksums.json").write_text(json.dumps(checksums, sort_keys=True), encoding="utf-8")
    return frozen


def test_f2_synthetic_workspace_never_labeled_local_grid_archive_and_zero_support_flagged(tmp_path: Path):
    from rift_oracle import domain

    # Build a LOCAL_GRID_ARCHIVE SQLite containing real-style champion/team IDs (no C01..C48 / team-aurora).
    payload = copy.deepcopy(_synthetic_scouting_payload())
    payload["team_names"] = {"grid-team-1": "Grid One", "grid-team-2": "Grid Two"}
    real_champs_b = ["Ahri", "Vi", "Gnar", "Jinx", "Rell"]
    real_champs_r = ["Azir", "Lee Sin", "K'Sante", "Xayah", "Rakan"]
    real_bans_b = ["Corki", "Orianna", "Poppy", "Sejuani", "Nautilus"]
    real_bans_r = ["Maokai", "Tristana", "Rumble", "Varus", "Alistar"]
    series = copy.deepcopy(payload["series"][0])
    series["series_id"] = "grid-ser-01"
    m = series["maps"][0]
    m["series_id"] = "grid-ser-01"
    m["game_id"] = "grid-ser-01-g1"
    m["team_blue"] = "grid-team-1"
    m["team_red"] = "grid-team-2"
    m["team1_id"] = "grid-team-1"
    m["team2_id"] = "grid-team-2"
    m["winner_team_id"] = "grid-team-1"
    m["blue_picks"] = real_champs_b
    m["red_picks"] = real_champs_r
    m["blue_bans"] = real_bans_b
    m["red_bans"] = real_bans_r
    counts: dict[tuple[str, str], int] = {}
    for step in m["draft_actions"]:
        step["team_id"] = "grid-team-1" if step["side"] == "blue" else "grid-team-2"
        step["opponent_id"] = "grid-team-2" if step["side"] == "blue" else "grid-team-1"
        key = (step["side"], step["type"])
        idx = counts.get(key, 0)
        counts[key] = idx + 1
        if step["type"] == "pick":
            step["champion_name"] = real_champs_b[idx] if step["side"] == "blue" else real_champs_r[idx]
        else:
            step["champion_name"] = real_bans_b[idx] if step["side"] == "blue" else real_bans_r[idx]
        step["champion_id"] = step["champion_name"]
    m["p1_players"] = {}
    payload["series"] = [series]

    db_path = tmp_path / "grid_archive.sqlite"
    build_scouting_store(_write_corpus(tmp_path, "grid.json", payload), db_path, expected_commit="synthetic-stage02-v1")
    frozen_dir = _write_mock_frozen_dir(tmp_path)

    scouting = ScoutingService(db_path)
    service = dr.DraftRangeService(scouting, frozen_dir=frozen_dir)
    try:
        assert service.source_mode == "LOCAL_GRID_ARCHIVE"
        assert service.synthetic is False

        # 1. Evaluating a synthetic connected workspace MUST emit SYNTHETIC_FIXTURE / synthetic=True
        # and produce non-uniform synthetic candidates (not silent 1/N uniform collapse).
        syn_state = domain.new_state("connected-two-map-v1")
        result = service.evaluate_workspace(syn_state, top_k=5)
        assert result["synthetic"] is True
        assert result["source_mode"] == "SYNTHETIC_FIXTURE"
        assert any("SYNTHETIC_WORKSPACE_PROVENANCE" in lim for lim in result["limitations"])
        probs = [c["probability"] for c in result["candidates"]]
        assert max(probs) > min(probs), "Expected non-uniform synthetic candidates rather than silent 1/N collapse"

        # 2. Direct score_legal_pool on unseen archive IDs surfaces ZERO_ARCHIVE_SUPPORT_UNIFORM_FALLBACK.
        unseen = service.score_legal_pool(
            ["UnseenChampA", "UnseenChampB", "UnseenChampC", "UnseenChampD"],
            kind="pick",
            turn=7,
            patch="26.23",
            acting_team_id="unseen-team-1",
            opponent_team_id="unseen-team-2",
            side="blue",
            as_of="2026-11-30T12:00:00Z",
            acting_picks_so_far=[],
            opponent_picks_so_far=[],
            top_k=4,
        )
        assert unseen["matched_archive_support"] == 0
        assert any("ZERO_ARCHIVE_SUPPORT_UNIFORM_FALLBACK" in lim for lim in unseen["limitations"])
    finally:
        service.close()


def test_f6_empty_legal_pool_returns_distinct_status():
    from rift_oracle import domain, fixture

    scouting = ScoutingService()
    service = dr.DraftRangeService(scouting)
    try:
        state = domain.new_state("connected-two-map-v1")
        all_champs = [c["champion_id"] for c in fixture.champions_for(state)]
        # Exhaust every champion in the fixture via prior completed map Fearless picks while Turn 1 is active.
        state["completed_maps"] = [{
            "game_no": 1,
            "picks": {"team-aurora": all_champs[: len(all_champs) // 2], "team-ember": all_champs[len(all_champs) // 2 :]},
            "bans": [],
            "winner_team_id": "team-aurora",
        }]
        result = service.evaluate_workspace(state, top_k=5)
        assert result["status"] == "EMPTY_LEGAL_POOL"
        assert result["legal_pool_size"] == 0
        assert result["candidates"] == []
        assert result["turn"] == 1
        assert result["acting_team_id"] is not None
        assert result["acting_team_name"] is not None
        assert result["action_kind"] == "BAN"
        assert result["other_mass"] is None
        assert result["probability_sum"] is None
    finally:
        service.close()
        scouting.close()


def test_f8_load_frozen_m02_weights_verifies_checksums_and_detects_tampering(tmp_path: Path):
    frozen_dir = _write_mock_frozen_dir(tmp_path, with_checksums=True)
    weights, digest = dr.load_frozen_m02_weights(frozen_dir)
    assert len(weights["pick"]) == 10
    assert len(weights["ban"]) == 10
    assert digest.startswith("sha256:")

    # Tampering with sibling model file listed in checksums.json raises ValueError.
    (frozen_dir / "m02_cb_pick.cbm").write_bytes(b"tampered-model-bytes")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        dr.load_frozen_m02_weights(frozen_dir)

    # Restore sibling and tamper with frozen_manifest.json -> raises ValueError.
    frozen_dir_2 = _write_mock_frozen_dir(tmp_path / "case2", with_checksums=True)
    manifest_path = frozen_dir_2 / "frozen_manifest.json"
    manifest_path.write_text(manifest_path.read_text(encoding="utf-8") + " ", encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        dr.load_frozen_m02_weights(frozen_dir_2)
