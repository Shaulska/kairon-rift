"""Offline fictional unit tests for KR-GRID-03 (M01-v3) invariants.

Zero network calls, zero raw GRID rows, strictly fictional synthetic entities.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
import inspect
import math
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import stage01_kr_grid_02 as k2
from scripts import stage01_kr_grid_03 as k3

T0 = datetime(2026, 6, 1, 12, 0, 0, tzinfo=UTC)


def _synth_map(
    sid: str,
    winner: str,
    *,
    as_of: datetime = T0,
    blue: str = "team_alpha",
    red: str = "team_beta",
    blue_roster: list[tuple[str, str]] | None = None,
    red_roster: list[tuple[str, str]] | None = None,
) -> dict:
    rb = blue_roster or [(f"pa{i}", f"ChampA{i}") for i in range(1, 6)]
    rr = red_roster or [(f"pb{i}", f"ChampB{i}") for i in range(1, 6)]
    return {
        "series_id": sid,
        "patch": "16.5",
        "as_of": as_of.isoformat(),
        "outcome_valid": True,
        "draft_complete": True,
        "team_blue": blue,
        "team_red": red,
        "winner_team_id": winner,
        "blue_roster": rb,
        "red_roster": rr,
        "blue_picks": [c for _, c in rb],
        "red_picks": [c for _, c in rr],
        "fearless_prior_picks": [],
    }


def test_glicko2_inactivity_inflates_rd_decays_mu_and_shrinks_toward_b0():
    phi_init = 350.0 / k3.GLICKO2_Q
    r0 = k3.DecayedRating(mu=0.0, phi=phi_init, sigma=0.06, w_eff=0.0, n_eff=0.0, last_at=None)
    # Alpha beats an equal opponent repeatedly -> positive mu, lower RD
    r = r0
    for day in range(1, 9):
        r = k3.glicko2_update_single(
            r, opp_mu=0.0, opp_phi=phi_init * 0.5, score=1.0,
            match_at=T0 + timedelta(days=day),
            half_life_days=120.0, phi_init=phi_init, tau=0.5,
        )
    assert r.mu > 0.5
    assert r.phi < phi_init * 0.7

    # Inactivity monotonically inflates phi toward phi_init, decays mu toward 0, and shrinks g(phi)
    gaps = [0, 30, 120, 360, 720]
    mus, phis, gs = [], [], []
    for g in gaps:
        mu_e, phi_e, _, _ = k3.evolve_rating(
            r, T0 + timedelta(days=8 + g), half_life_days=120.0, phi_init=phi_init
        )
        mus.append(mu_e)
        phis.append(phi_e)
        gs.append(k3.glicko2_g(math.sqrt(phi_e * phi_e + phi_init * phi_init)) * mu_e)

    assert all(mus[i] > mus[i + 1] for i in range(len(mus) - 1))
    assert all(phis[i] < phis[i + 1] <= phi_init for i in range(len(phis) - 1))
    assert all(gs[i] > gs[i + 1] for i in range(len(gs) - 1))
    assert phis[-1] > 0.99 * phi_init
    assert gs[-1] < 0.05 * gs[0]  # collapses smoothly toward B0_side


def test_player_team_state_strict_24h_embargo_and_heapq_out_of_order():
    s_old = k2.ReleasedSeries("s_old", T0 - timedelta(hours=30), [_synth_map("s_old", "team_alpha", as_of=T0 - timedelta(hours=31))])
    s_edge = k2.ReleasedSeries("s_edge", T0 - timedelta(hours=24), [_synth_map("s_edge", "team_beta", as_of=T0 - timedelta(hours=25))])
    s_recent = k2.ReleasedSeries("s_recent", T0 - timedelta(hours=4), [_synth_map("s_recent", "team_beta", as_of=T0 - timedelta(hours=5))])
    s_future = k2.ReleasedSeries("s_future", T0 + timedelta(days=2), [_synth_map("s_future", "team_beta", as_of=T0 + timedelta(days=2))])
    # Out-of-order registration: registered AFTER s_future but released BEFORE cutoff
    s_ooo = k2.ReleasedSeries("s_ooo", T0 - timedelta(hours=28), [_synth_map("s_ooo", "team_alpha", as_of=T0 - timedelta(hours=29))])

    st_base = k3.PlayerTeamState(half_life_days=120.0, init_rd=350.0, tau=0.5)
    st_base.register_series([s_old, s_ooo])
    st_base.advance_to(T0)

    st_all = k3.PlayerTeamState(half_life_days=120.0, init_rd=350.0, tau=0.5)
    st_all.register_series([s_future, s_recent, s_edge, s_old])
    st_all.register_series([s_ooo])  # Second registration out of chronological order
    st_all.advance_to(T0)

    assert st_all.ingested_series == 2
    assert st_all.team_raw_maps == st_base.team_raw_maps
    assert st_all.player_raw_maps == st_base.player_raw_maps
    assert st_all.team_effective("team_alpha", T0) == pytest.approx(st_base.team_effective("team_alpha", T0))
    assert st_all.roster_effective([(f"pa{i}", f"ChampA{i}") for i in range(1, 6)], T0) == pytest.approx(
        st_base.roster_effective([(f"pa{i}", f"ChampA{i}") for i in range(1, 6)], T0)
    )
    assert st_all.player_champ_stats == st_base.player_champ_stats

    # Advancing by 1 second past the exact 24h edge now admits s_edge (and still excludes s_recent/s_future)
    st_all.advance_to(T0 + timedelta(seconds=1))
    assert st_all.ingested_series == 3
    assert st_all.team_raw_maps["team_beta"] == 3


def test_roster_extraction_parity_starter_vs_series_state_and_bench_filtering():
    starter_map = {
        "p1_players": {
            "T1": {
                "p5": {"champion_name": "Orianna"},
                "p1": {"champion_name": "Gnar"},
                "p3": {"champion_name": "Ahri"},
                "p2": {"champion_name": "Vi"},
                "p4": {"champion_name": "Nautilus"},
                "p_sub": {"champion_name": None},  # 6th inactive bench player
            }
        }
    }
    series_state_team = {
        "id": "T1",
        "players": [
            {"id": "p3", "character": {"id": "c3", "name": "Ahri"}},
            {"id": "p_sub", "character": None},  # 6th inactive bench player
            {"id": "p1", "character": {"id": "c1", "name": "Gnar"}},
            {"id": "p4", "character": {"id": "c4", "name": "Nautilus"}},
            {"id": "p2", "character": {"id": "c2", "name": "Vi"}},
            {"id": "p5", "character": {"id": "c5", "name": "Orianna"}},
        ],
    }
    r_starter = k3.extract_starter_roster(starter_map, "T1")
    r_state = k3.extract_series_state_roster(series_state_team)
    assert len(r_starter) == 5
    assert r_starter == r_state
    assert all(pid != "p_sub" for pid, _ in r_starter)


def test_zero_exp_diff_and_cold_vs_neutral_warm_invariance():
    np = pytest.importorskip("numpy")

    # AST check: no exp_diff or raw map-count identifier in KR-GRID-03 feature builder
    import ast

    tree = ast.parse(inspect.getsource(k3.antisymmetric_features_g))
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | {
        n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)
    }
    assert "exp_diff" not in names
    assert "team_raw_maps" not in names
    assert "player_raw_maps" not in names

    # Construct a 100-game warm team/roster with neutral strength (mu=0, 50% WR) vs a 0-game cold team/roster:
    # Rating diff, WR diff, and comfort/champ WR diffs must all be identically 0.0 (zero corpus-count bias).
    st = k3.PlayerTeamState(half_life_days=120.0, init_rd=350.0, tau=0.5)
    warm_roster = [(f"pw{i}", f"CW{i}") for i in range(1, 6)]
    cold_roster = [(f"pc{i}", f"CC{i}") for i in range(1, 6)]
    st.team_ratings["warm_t"] = k3.DecayedRating(mu=0.0, phi=0.5, sigma=0.06, w_eff=50.0, n_eff=100.0, last_at=T0)
    st.team_raw_maps["warm_t"] = 100
    for pid, cname in warm_roster:
        st.player_ratings[pid] = k3.DecayedRating(mu=0.0, phi=0.5, sigma=0.06, w_eff=50.0, n_eff=100.0, last_at=T0)
        st.player_raw_maps[pid] = 100
        # Exact base-share comfort (8% of 100 games = 8 games, 50% WR)
        st.player_champ_stats[(pid, cname)] = (4.0, 8.0, T0)
        st.champ_stats[cname] = (50.0, 100.0, T0)

    f_wc = k3.antisymmetric_features_g(
        st, team_a="warm_t", team_b="cold_t", roster_a=warm_roster, roster_b=cold_roster,
        side_a_is_blue=True, as_of=T0, rd_scale=1.0,
    )
    assert np.allclose(f_wc["X3"][1:], 0.0, atol=1e-12)
    assert np.allclose(f_wc["X4"][1:8], 0.0, atol=1e-12)


def test_exact_antisymmetry_and_orientation_symmetry_lr_cb_and_gated():
    np = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    pytest.importorskip("catboost")

    st = k3.PlayerTeamState(half_life_days=120.0, init_rd=350.0, tau=0.5)
    ra = [(f"pa{i}", f"ChampA{i}") for i in range(1, 6)]
    rb = [(f"pb{i}", f"ChampB{i}") for i in range(1, 6)]
    st.register_series([
        k2.ReleasedSeries("s1", T0 - timedelta(days=3), [_synth_map("s1", "team_alpha", as_of=T0 - timedelta(days=4), blue_roster=ra, red_roster=rb)]),
        k2.ReleasedSeries("s2", T0 - timedelta(days=2), [_synth_map("s2", "team_alpha", as_of=T0 - timedelta(days=3), blue_roster=ra, red_roster=rb)]),
    ])
    st.advance_to(T0)

    f_ab = k3.antisymmetric_features_g(
        st, team_a="team_alpha", team_b="team_beta", roster_a=ra, roster_b=rb,
        side_a_is_blue=True, as_of=T0, rd_scale=1.5, flex_diff=(0.4, -0.2, 1.0), fearless_used_count=10,
    )
    f_ba = k3.antisymmetric_features_g(
        st, team_a="team_beta", team_b="team_alpha", roster_a=rb, roster_b=ra,
        side_a_is_blue=False, as_of=T0, rd_scale=1.5, flex_diff=(-0.4, 0.2, -1.0), fearless_used_count=10,
    )
    expected_dims = {"X0": 1, "X1": 3, "X2": 3, "X3": 5, "X4": 12}
    for xk, dim in expected_dims.items():
        assert len(f_ab[xk]) == dim
        assert np.allclose(f_ab[xk], -f_ba[xk], atol=1e-15)

    # Combined roster RD is strictly symmetric
    rd_ab = k3.roster_pair_rd(st, ra, rb, T0)
    rd_ba = k3.roster_pair_rd(st, rb, ra, T0)
    assert abs(rd_ab - rd_ba) <= 1e-15

    # Verify LR, CatBoost, and GATED_100PCT orientation symmetry <= 1e-12 across G1..G4
    rng = np.random.default_rng(2026)
    n = 90
    X4 = rng.normal(size=(n, 12))
    y = (0.3 * X4[:, 0] + 0.8 * X4[:, 1] + 0.6 * X4[:, 3] > 0).astype(np.float64)

    b0 = k2.SymmetricLogistic(l2=1e-4).fit(X4[:, :1], y)
    cal_b0 = k2.SymmetricCalibrator().fit(b0.predict_proba(X4[:, :1]), y)

    for xk, cols in (("X1", 3), ("X2", 3), ("X3", 5), ("X4", 12)):
        Xk = X4[:, :cols]
        lr = k2.SymmetricLogistic(l2=2.0).fit(Xk, y)
        cal_lr = k2.SymmetricCalibrator().fit(lr.predict_proba(Xk), y)
        cb = k2.SymmetricCatBoost(depth=3, l2_leaf_reg=10.0, iterations=40).fit(Xk, y)
        cal_cb = k2.SymmetricCalibrator().fit(cb.predict_proba(Xk), y)

        for mod, cal in ((lr, cal_lr), (cb, cal_cb)):
            p_pos = cal.transform(mod.predict_proba(f_ab[xk].reshape(1, -1)))[0]
            p_neg = cal.transform(mod.predict_proba(f_ba[xk].reshape(1, -1)))[0]
            assert abs((p_pos + p_neg) - 1.0) <= 1e-12

            # Gated symmetry check
            p_b0_pos = cal_b0.transform(b0.predict_proba(f_ab["X0"].reshape(1, -1)))[0]
            p_b0_neg = cal_b0.transform(b0.predict_proba(f_ba["X0"].reshape(1, -1)))[0]
            for thr in (rd_ab - 10.0, rd_ab + 10.0):
                pg_pos = p_pos if rd_ab <= thr else p_b0_pos
                pg_neg = p_neg if rd_ba <= thr else p_b0_neg
                assert abs((pg_pos + pg_neg) - 1.0) <= 1e-12
