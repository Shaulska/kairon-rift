"""Fictional synthetic unit tests for KR-GRID-02 invariants (zero GRID rows)."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
import math
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import stage01_kr_grid_02 as kr2
from rift_oracle.adapters.grid.roles import RoleObservation, build_priors, resolve_flex


T0 = datetime(2026, 2, 1, 12, 0, tzinfo=UTC)


def _synthetic_map(sid: str, winner: str, *, blue: str = "alpha", red: str = "beta", patch: str = "16.1"):
    return {
        "series_id": sid,
        "patch": patch,
        "outcome_valid": True,
        "team_blue": blue,
        "team_red": red,
        "winner_team_id": winner,
        "blue_picks": ["ChampA", "ChampB", "ChampC", "ChampD", "ChampE"],
        "red_picks": ["ChampF", "ChampG", "ChampH", "ChampI", "ChampJ"],
        "blue_bans": ["ChampK", "ChampL", "ChampM", "ChampN", "ChampO"],
        "red_bans": ["ChampP", "ChampQ", "ChampR", "ChampS", "ChampT"],
        "draft_complete": True,
        "draft_actions": [
            {"turn": 7, "type": "pick", "team_id": blue, "opponent_id": red, "side": "blue", "champion_name": "ChampA"},
            {"turn": 8, "type": "pick", "team_id": red, "opponent_id": blue, "side": "red", "champion_name": "ChampF"},
            {"turn": 1, "type": "ban", "team_id": blue, "opponent_id": red, "side": "blue", "champion_name": "ChampK"},
        ],
        "role_observations": [
            {"player_id": "p1", "champion_name": "ChampA", "role": "TOP"},
            {"player_id": "p2", "champion_name": "ChampB", "role": "JUNGLE"},
        ],
    }


def test_prequential_24h_embargo_excludes_recent_and_future_series():
    s_old = kr2.ReleasedSeries("s_old", T0 - timedelta(hours=25), [_synthetic_map("s_old", "alpha")])
    s_edge = kr2.ReleasedSeries("s_edge", T0 - timedelta(hours=24), [_synthetic_map("s_edge", "beta")])
    s_recent = kr2.ReleasedSeries("s_recent", T0 - timedelta(hours=2), [_synthetic_map("s_recent", "beta")])
    s_future = kr2.ReleasedSeries("s_future", T0 + timedelta(days=2), [_synthetic_map("s_future", "beta")])

    st_base = kr2.PrequentialState(elo_k=32.0)
    st_base.register_series([s_old])
    st_base.advance_to(T0)

    st_all = kr2.PrequentialState(elo_k=32.0)
    st_all.register_series([s_old, s_edge, s_recent, s_future])
    st_all.advance_to(T0)

    assert st_all.elo["alpha"] == pytest.approx(st_base.elo["alpha"])
    assert st_all.elo["beta"] == pytest.approx(st_base.elo["beta"])
    assert st_all.team_maps == st_base.team_maps
    assert st_all.global_actions["pick"] == st_base.global_actions["pick"]
    assert st_all.role_priors(T0) == st_base.role_priors(T0)
    # Advancing by 1 second past the 24h edge now admits s_edge.
    st_all.advance_to(T0 + timedelta(seconds=1))
    assert st_all.team_maps["beta"] == 2


def test_m02_legal_pool_construction_out_of_set_quarantine_and_ddragon_build_resolution():
    patch_roster = {"C1", "C2", "C3", "C4", "C5", "C6"}
    prior_series_picks = {"C1", "C2"}  # Fearless carryover from Map 1
    prior_map_actions = {"C3"}         # Already banned/picked earlier in Map 2
    legal = kr2.build_legal_pool(patch_roster, prior_series_picks, prior_map_actions)
    assert legal == ["C4", "C5", "C6"]

    # Illegal / out-of-set actions are quarantined and never expand C_i.
    assert kr2.check_action_in_pool("C1", legal) is False  # Fearless-used
    assert kr2.check_action_in_pool("C3", legal) is False  # Already banned
    assert kr2.check_action_in_pool("FutureChamp", legal) is False
    assert kr2.check_action_in_pool("C4", legal) is True
    assert legal == ["C4", "C5", "C6"]

    versions = ["16.2.1", "16.1.2", "16.1.1", "15.18.1"]
    assert kr2.resolve_ddragon_build("16.1", versions) == "16.1.1"
    assert kr2.resolve_ddragon_build("15.18", versions) == "15.18.1"
    assert kr2.resolve_ddragon_build("99.9", versions) is None


def test_blind_pick_classification_and_wilson_bounds():
    old = T0 - timedelta(days=2)
    history = [
        RoleObservation("p1", "TopOnly", "TOP", old),
        RoleObservation("p2", "FlexChamp", "MIDDLE", old),
        RoleObservation("p3", "FlexChamp", "SUPPORT", old),
        RoleObservation("p4", "TopCounter", "TOP", old),
    ]
    priors = build_priors(history, T0)
    draft_actions = [
        {"turn": 7, "type": "pick", "team_id": "blue", "opponent_id": "red", "side": "blue", "champion_name": "TopOnly"},
        {"turn": 8, "type": "pick", "team_id": "red", "opponent_id": "blue", "side": "red", "champion_name": "TopCounter"},
        {"turn": 9, "type": "pick", "team_id": "red", "opponent_id": "blue", "side": "red", "champion_name": "FlexChamp"},
        {"turn": 10, "type": "pick", "team_id": "blue", "opponent_id": "red", "side": "blue", "champion_name": "UnseenChamp"},
    ]
    rows = kr2.classify_blind_picks(draft_actions, priors)
    assert (rows[0]["role_status"], rows[0]["blind_status"]) == ("RESOLVED", "BLIND")
    assert (rows[1]["role_status"], rows[1]["blind_status"]) == ("RESOLVED", "RESPONSE")
    assert (rows[2]["role_status"], rows[2]["blind_status"]) == ("FLEX_AMBIGUOUS", "UNCLASSIFIABLE")
    assert (rows[3]["role_status"], rows[3]["blind_status"]) == ("UNKNOWN", "UNCLASSIFIABLE")

    lo, hi = kr2.wilson_ci(50, 100)
    assert lo is not None and hi is not None and 0.35 < lo < 0.5 < hi < 0.65


def test_prepare_modeling_records_out_of_order_released_at_heapq(monkeypatch):
    """Verify heapq embargo queue handles out-of-order released_at without dropping or leaking priors."""
    seen_priors_by_map: dict[str, dict[str, dict[str, int]]] = {}

    def spy_label_team(te, priors=None, window="120_420"):
        from rift_oracle.adapters.grid.roles import RoleLabel

        first_pid = next(iter(te))
        seen_priors_by_map[first_pid] = {
            champ: dict(counts) for champ, counts in (priors or {}).get("champion", {}).items()
        }
        return {pid: RoleLabel("TOP", "DIRECT_TELEMETRY", None) for pid in te}

    monkeypatch.setattr(kr2, "label_team", spy_label_team)

    def make_series(sid: str, as_of: datetime, released_at: datetime, pid: str, champ: str):
        return {
            "series_id": sid,
            "admitted": True,
            "split": "train",
            "released_at": released_at.isoformat(),
            "maps": [{
                "series_id": sid,
                "session": 1,
                "game_id": f"g_{sid}",
                "game_number": 1,
                "patch": "16.1",
                "split": "train",
                "as_of": as_of.isoformat(),
                "team_blue": "alpha",
                "team_red": "beta",
                "winner_team_id": "alpha",
                "outcome_valid": True,
                "draft_complete": False,
                "blue_picks": [],
                "red_picks": [],
                "blue_bans": [],
                "red_bans": [],
                "draft_actions": [],
                "p1_players": {
                    "alpha": {
                        pid: {
                            "champion_id": champ,
                            "champion_name": champ,
                            "neutral": 0,
                            "cs": 50,
                            "vision": 5,
                            "atlas_early": False,
                            "early_median": [0.2, 0.8],
                            "quarantined": False,
                        }
                    }
                },
            }],
        }

    # Out-of-order released_at:
    # - s_long starts early (T0) but finishes very late (T0+200h): must NOT leak into s_mid or s_probe.
    # - s_fast starts at T0+1h and releases at T0+10h: visible to s_mid (as_of T0+40h).
    # - s_ooo starts at T0+41h (after s_fast already popped!) with earlier released_at T0+5h:
    #   old list.sort()+pending_idx skipped s_ooo permanently; heapq must admit it at s_probe (as_of T0+80h).
    # - s_final at T0+250h must see all four earlier champions including s_long.
    series_list = [
        make_series("s_long", T0, T0 + timedelta(hours=200), "p_long", "ChampLong"),
        make_series("s_fast", T0 + timedelta(hours=1), T0 + timedelta(hours=10), "p_fast", "ChampFast"),
        make_series("s_mid", T0 + timedelta(hours=40), T0 + timedelta(hours=42), "p_mid", "ChampMid"),
        make_series("s_ooo", T0 + timedelta(hours=41), T0 + timedelta(hours=5), "p_ooo", "ChampOOO"),
        make_series("s_probe", T0 + timedelta(hours=80), T0 + timedelta(hours=82), "p_probe", "ChampProbe"),
        make_series("s_final", T0 + timedelta(hours=250), T0 + timedelta(hours=252), "p_final", "ChampFinal"),
    ]
    kr2.prepare_modeling_records(series_list)

    assert "ChampFast" in seen_priors_by_map["p_mid"]
    assert "ChampLong" not in seen_priors_by_map["p_mid"]
    # Heap must deliver out-of-order ChampOOO and ChampMid to p_probe while still withholding ChampLong.
    assert "ChampOOO" in seen_priors_by_map["p_probe"]
    assert "ChampMid" in seen_priors_by_map["p_probe"]
    assert "ChampLong" not in seen_priors_by_map["p_probe"]
    # Once past T0+200h+24h, ChampLong is admitted at p_final.
    assert "ChampLong" in seen_priors_by_map["p_final"]
    assert "ChampOOO" in seen_priors_by_map["p_final"]


def test_orientation_symmetry_m02_mask_normalization_and_bootstrap_ml_stack():
    np = pytest.importorskip("numpy")
    pytest.importorskip("scipy")

    st = kr2.PrequentialState(elo_k=24.0)
    old_series = kr2.ReleasedSeries("s1", T0 - timedelta(days=3), [_synthetic_map("s1", "alpha")])
    st.register_series([old_series])
    st.advance_to(T0)
    priors = st.role_priors(T0)
    champ_index = {f"Champ{c}": i for i, c in enumerate("ABCDEFGHIJKLMNOPQRST")}

    picks_a = ["ChampA", "ChampB"]
    picks_b = ["ChampF", "ChampG"]
    bans_a = ["ChampK"]
    bans_b = ["ChampP"]
    flex_a = resolve_flex([(None, c) for c in picks_a], priors)
    flex_b = resolve_flex([(None, c) for c in picks_b], priors)

    # Exact antisymmetry f(A, B) == -f(B, A)
    assert np.allclose(kr2.antisymmetric_features_b0(True), -kr2.antisymmetric_features_b0(False), atol=1e-15)
    b1_ab = kr2.antisymmetric_features_b1(st, "alpha", "beta", True)
    b1_ba = kr2.antisymmetric_features_b1(st, "beta", "alpha", False)
    assert np.allclose(b1_ab, -b1_ba, atol=1e-15)

    b2c_ab = kr2.antisymmetric_features_b2_compact(st, "alpha", "beta", True, picks_a, picks_b, flex_a, flex_b, 10)
    b2c_ba = kr2.antisymmetric_features_b2_compact(st, "beta", "alpha", False, picks_b, picks_a, flex_b, flex_a, 10)
    assert len(b2c_ab) == 9
    assert np.allclose(b2c_ab, -b2c_ba, atol=1e-15)

    b2_ab = kr2.antisymmetric_features_b2(st, "alpha", "beta", True, picks_a, picks_b, bans_a, bans_b, flex_a, flex_b, 10, champ_index)
    b2_ba = kr2.antisymmetric_features_b2(st, "beta", "alpha", False, picks_b, picks_a, bans_b, bans_a, flex_b, flex_a, 10, champ_index)
    assert np.allclose(b2_ab[:9], b2c_ab, atol=1e-15)
    assert np.allclose(b2_ab, -b2_ba, atol=1e-15)

    # Fit SymmetricLogistic + SymmetricCalibrator on fictional data and verify P(A>B)+P(B>A) == 1.0
    rng = np.random.default_rng(42)
    X = rng.normal(size=(80, len(b2_ab)))
    y = (X[:, 0] + 0.7 * X[:, 1] > 0).astype(np.float64)
    clf = kr2.SymmetricLogistic(l2=2.0).fit(X, y)
    cal = kr2.SymmetricCalibrator().fit(clf.predict_proba(X), y)

    p_ab = cal.transform(clf.predict_proba(b2_ab.reshape(1, -1)))[0]
    p_ba = cal.transform(clf.predict_proba(b2_ba.reshape(1, -1)))[0]
    assert abs((p_ab + p_ba) - 1.0) <= 1e-12

    Xc = X[:, :9]
    clfc = kr2.SymmetricLogistic(l2=2.0).fit(Xc, y)
    calc = kr2.SymmetricCalibrator().fit(clfc.predict_proba(Xc), y)
    pc_ab = calc.transform(clfc.predict_proba(b2c_ab.reshape(1, -1)))[0]
    pc_ba = calc.transform(clfc.predict_proba(b2c_ba.reshape(1, -1)))[0]
    assert abs((pc_ab + pc_ba) - 1.0) <= 1e-12

    # M02 popularity & ConditionalLogitM02 normalization strictly over C_i (0 outside C_i)
    legal = kr2.build_legal_pool({"C1", "C2", "C3", "C4", "C5", "C6"}, {"C1", "C2"}, {"C3"})
    pop = kr2.masked_popularity_probs(legal, {"C1": 100, "C3": 50, "C4": 10, "C5": 2}, alpha=5.0)
    assert len(pop) == len(legal)
    assert abs(float(pop.sum()) - 1.0) <= 1e-12
    assert pop[0] > pop[1] > pop[2] > 0.0

    train_steps = []
    for _ in range(40):
        k = int(rng.integers(3, 6))
        X_s = rng.normal(size=(k, 4))
        target = int(np.argmax(X_s[:, 0] - 0.5 * X_s[:, 1]))
        train_steps.append((X_s, target))
    model = kr2.ConditionalLogitM02(l2=0.5).fit(train_steps)
    p_step = model.predict_step_probs(train_steps[0][0])
    assert abs(float(p_step.sum()) - 1.0) <= 1e-12
    assert np.all(p_step > 0.0)

    # Series-clustered bootstrap reproducibility & ECE
    sids = ["s1", "s1", "s2", "s2", "s3", "s4"]
    diffs = np.array([-0.1, -0.05, -0.08, -0.04, -0.12, -0.09])
    b1 = kr2.series_clustered_bootstrap(sids, diffs, n_boot=500, seed=123)
    b2 = kr2.series_clustered_bootstrap(sids, diffs, n_boot=500, seed=123)
    assert b1 == b2
    assert b1["ci_low"] < b1["mean"] < b1["ci_high"] < 0.0
    assert math.isfinite(kr2.expected_calibration_error(np.array([0, 1, 0, 1]), np.array([0.2, 0.8, 0.3, 0.7])))
