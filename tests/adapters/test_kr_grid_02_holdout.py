"""Offline synthetic unit tests for KR-GRID-02 freeze & prospective FRESH_HOLDOUT runner.

Strictly fictional synthetic data; zero network calls, zero raw GRID rows.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import stage01_kr_grid_02 as k2
from scripts import stage01_kr_grid_02_holdout as h2
from rift_oracle.adapters.grid.roles import RoleObservation


def _make_draft_actions(blue_id: str, red_id: str, champs: list[str]) -> list[dict]:
    """Build a valid 20-step LoL draft (10 bans, 10 picks) using 20 distinct champions."""
    assert len(champs) == 20
    # Standard tournament draft order: 6 bans, 6 picks, 4 bans, 4 picks
    spec = [
        ("ban", blue_id), ("ban", red_id), ("ban", blue_id), ("ban", red_id), ("ban", blue_id), ("ban", red_id),
        ("pick", blue_id), ("pick", red_id), ("pick", red_id), ("pick", blue_id), ("pick", blue_id), ("pick", red_id),
        ("ban", red_id), ("ban", blue_id), ("ban", red_id), ("ban", blue_id),
        ("pick", red_id), ("pick", blue_id), ("pick", blue_id), ("pick", red_id),
    ]
    out = []
    for idx, ((kind, tid), cname) in enumerate(zip(spec, champs), 1):
        out.append({
            "sequenceNumber": str(idx),
            "type": kind,
            "drafter": {"id": tid},
            "draftable": {"id": f"cid_{cname}", "name": cname},
        })
    return out


def _make_series_state(
    sid: str,
    games: list[dict],
    *,
    valid: bool = True,
    started: bool = True,
    finished: bool = True,
    updated_at: str = "2026-11-01T15:00:00Z",
    started_at: str = "2026-11-01T12:00:00Z",
) -> dict:
    return {
        "id": sid,
        "valid": valid,
        "started": started,
        "finished": finished,
        "updatedAt": updated_at,
        "startedAt": started_at,
        "format": "best-of-3",
        "teams": [{"id": "T_A", "name": "Alpha", "score": 2, "won": True}, {"id": "T_B", "name": "Beta", "score": 0, "won": False}],
        "games": games,
    }


def _make_game(
    gid: str,
    seq: int,
    blue_id: str,
    red_id: str,
    blue_won: bool,
    champs: list[str],
    *,
    started_at: str = "2026-11-01T12:10:00Z",
    patch: str = "16.20",
    finished: bool = True,
) -> dict:
    return {
        "id": gid,
        "sequenceNumber": seq,
        "started": True,
        "finished": finished,
        "startedAt": started_at,
        "titleVersion": {"name": patch},
        "draftActions": _make_draft_actions(blue_id, red_id, champs),
        "teams": [
            {"id": blue_id, "name": blue_id, "side": "blue", "won": blue_won, "players": []},
            {"id": red_id, "name": red_id, "side": "red", "won": not blue_won, "players": []},
        ],
    }


class TestKRGrid02HoldoutUnit(unittest.TestCase):
    def test_validate_candidate_ids_rejects_starter_and_loopfeed_and_out_of_window(self) -> None:
        starter = {"100001", "100002"}
        floor = datetime(2026, 10, 14, 1, 0, 0, tzinfo=UTC)
        now = datetime(2026, 12, 6, 5, 0, 0, tzinfo=UTC)

        with self.assertRaisesRegex(ValueError, "STARTER_OR_LOOPFEED_OVERLAP"):
            h2.validate_candidate_ids(
                [{"series_id": "100001", "scheduled_start": "2026-11-01T12:00:00Z"}],
                starter, floor, now,
            )
        with self.assertRaisesRegex(ValueError, "STARTER_OR_LOOPFEED_OVERLAP"):
            h2.validate_candidate_ids(
                [{"series_id": "3", "scheduled_start": "2026-11-01T12:00:00Z"}],
                starter, floor, now,
            )
        with self.assertRaisesRegex(ValueError, "CANDIDATE_OUTSIDE_POST_STARTER_WINDOW"):
            h2.validate_candidate_ids(
                [{"series_id": "999001", "scheduled_start": "2026-10-14T01:00:00Z"}],
                starter, floor, now,
            )

        valid = h2.validate_candidate_ids(
            [
                {"series_id": "999002", "scheduled_start": "2026-11-02T12:00:00Z"},
                {"series_id": "999001", "scheduled_start": "2026-11-01T12:00:00Z"},
                {"series_id": "999001", "scheduled_start": "2026-11-01T12:00:00Z"},  # dedup
            ],
            starter, floor, now,
        )
        self.assertEqual([r["series_id"] for r in valid], ["999001", "999002"])

    def test_parse_series_state_fearless_carryover_and_corrupt_exclusions(self) -> None:
        champs_g1 = [f"Champ_{i:02d}" for i in range(1, 21)]
        champs_g2 = [f"Champ_{i:02d}" for i in range(21, 41)]
        g1 = _make_game("g1", 1, "T_A", "T_B", True, champs_g1, started_at="2026-11-01T12:10:00Z")
        g2 = _make_game("g2", 2, "T_B", "T_A", False, champs_g2, started_at="2026-11-01T13:10:00Z")
        state = _make_series_state("900001", [g2, g1], updated_at="2026-11-01T14:30:00Z")
        cand = {"series_id": "900001", "scheduled_start": "2026-11-01T12:00:00Z"}

        parsed = h2.parse_series_state_to_records(cand, state)
        self.assertTrue(parsed["eligible"])
        self.assertEqual(len(parsed["maps"]), 2)
        m1, m2 = parsed["maps"]
        self.assertEqual(m1["game_number"], 1)
        self.assertEqual(m2["game_number"], 2)
        self.assertEqual(m1["fearless_prior_picks"], [])
        self.assertEqual(len(m2["fearless_prior_picks"]), 10)
        self.assertEqual(set(m2["fearless_prior_picks"]), set(m1["blue_picks"]) | set(m1["red_picks"]))

        # Unfinished series excluded
        unfinished = h2.parse_series_state_to_records(cand, _make_series_state("900001", [g1], finished=False))
        self.assertFalse(unfinished["eligible"])
        self.assertEqual(unfinished["exclusion_reason"], "SERIES_NOT_FINISHED")

        # Duplicate side / missing winner / incomplete draft excluded deterministically
        bad_game = _make_game("g_bad", 1, "T_A", "T_B", True, champs_g1)
        bad_game["teams"][1]["side"] = "blue"
        bad_state = _make_series_state("900002", [bad_game])
        res_bad = h2.parse_series_state_to_records({"series_id": "900002", "scheduled_start": "2026-11-01T12:00:00Z"}, bad_state)
        self.assertFalse(res_bad["eligible"])
        self.assertEqual(res_bad["map_exclusions"]["MAP_INVALID_SIDE_OR_WINNER"], 1)

        short_draft_game = _make_game("g_short", 1, "T_A", "T_B", True, champs_g1)
        short_draft_game["draftActions"] = short_draft_game["draftActions"][:19]
        res_short = h2.parse_series_state_to_records(
            {"series_id": "900003", "scheduled_start": "2026-11-01T12:00:00Z"},
            _make_series_state("900003", [short_draft_game]),
        )
        self.assertTrue(res_short["eligible"])
        self.assertTrue(res_short["maps"][0]["outcome_valid"])
        self.assertFalse(res_short["maps"][0]["draft_complete"])
        self.assertEqual(res_short["maps"][0]["draft_exclusion_reason"], "DRAFT_LENGTH_NOT_20")

    def test_prequential_state_round_trip_serialization(self) -> None:
        st = k2.PrequentialState(elo_k=24.0, wr_prior=6.0)
        t0 = datetime(2026, 10, 1, 12, 0, 0, tzinfo=UTC)
        champs = [f"Champ_{i:02d}" for i in range(1, 21)]
        parsed = h2.parse_series_state_to_records(
            {"series_id": "800001", "scheduled_start": t0.isoformat()},
            _make_series_state("800001", [_make_game("g1", 1, "T_A", "T_B", True, champs, started_at=t0.isoformat())], updated_at=(t0 + timedelta(hours=2)).isoformat()),
        )
        parsed["maps"][0]["role_observations"] = [{"player_id": "P1", "champion_name": "Champ_07", "role": "TOP"}]
        st.register_series([k2.ReleasedSeries("800001", t0 + timedelta(hours=2), parsed["maps"])])
        st.advance_to(t0 + timedelta(hours=30))

        raw = h2.serialize_prequential_state(st)
        restored = h2.deserialize_prequential_state(json.loads(json.dumps(raw)))
        self.assertEqual(dict(st.elo), dict(restored.elo))
        self.assertEqual(dict(st.team_wins), dict(restored.team_wins))
        self.assertEqual(dict(st.global_actions["pick"]), dict(restored.global_actions["pick"]))
        self.assertEqual(st.seen_patches, restored.seen_patches)
        self.assertEqual(st.role_priors(t0 + timedelta(days=5)), restored.role_priors(t0 + timedelta(days=5)))

    def test_walk_forward_embargo_vs_static_masking_quarantine_and_symmetry(self) -> None:
        if not h2.HAS_ML_STACK:
            self.skipTest("ML stack (numpy/scipy/catboost) only installed in .local/stage01-research-venv")
        import numpy as np

        # Build a synthetic frozen bundle with exact known weights (zero CatBoost training needed for logistic + dummy CB)
        class _DummyCB:
            def predict_proba(self, X):
                z = np.clip(X[:, 0] * 0.25, -5.0, 5.0)
                p = 1.0 / (1.0 + np.exp(-z))
                return np.column_stack([1.0 - p, p])

        class _DummyRanker:
            def predict(self, X):
                return X[:, 0].astype(np.float64)

        train_champs = [f"Champ_{i:02d}" for i in range(1, 25)]
        st0 = k2.PrequentialState(elo_k=24.0, wr_prior=6.0)
        st0.elo["T_A"] = 1520.0
        st0.elo["T_B"] = 1480.0
        st0.team_maps["T_A"] = 4
        st0.team_wins["T_A"] = 3
        st0.team_maps["T_B"] = 4
        st0.team_wins["T_B"] = 1
        st0.seen_patches.add("16.20")
        st0.role_history.append(RoleObservation("P1", "Champ_07", "TOP", datetime(2026, 9, 1, tzinfo=UTC)))
        for c in train_champs:
            st0.global_actions["pick"][c] = 5
            st0.global_total["pick"] += 5
            st0.global_actions["ban"][c] = 5
            st0.global_total["ban"] += 5

        def _make_lr(dim: int, val: float = 0.2):
            m = k2.SymmetricLogistic()
            m.weights = np.full(dim, val, dtype=np.float64)
            cal = k2.SymmetricCalibrator()
            cal.scale = 0.85
            return (m, cal)

        def _make_cb():
            m = k2.SymmetricCatBoost()
            m.model = _DummyCB()
            cal = k2.SymmetricCalibrator()
            cal.scale = 0.9
            return (m, cal)

        b0_m, b0_c = _make_lr(1, 0.1)
        b1_m, b1_c = _make_lr(4, 0.2)
        b1_cb_m, b1_cb_c = _make_cb()
        b2c_m, b2c_c = _make_lr(9, 0.15)
        b2c_cb_m, b2c_cb_c = _make_cb()
        b2_cb_m, b2_cb_c = _make_cb()

        l2_pick = k2.ConditionalLogitM02()
        l2_pick.weights = np.linspace(0.1, 1.0, 10)
        l2_ban = k2.ConditionalLogitM02()
        l2_ban.weights = np.linspace(0.2, 0.8, 10)
        cb_pick = k2.MaskedCatBoostM02()
        cb_pick.model = _DummyRanker()
        cb_pick.temp = 1.2
        cb_ban = k2.MaskedCatBoostM02()
        cb_ban.model = _DummyRanker()
        cb_ban.temp = 1.1

        frozen = {
            "state_payload": h2.serialize_prequential_state(st0),
            "train_champs": train_champs,
            "champ_index": {c: i for i, c in enumerate(train_champs)},
            "m01_models": {
                "B0_side": (b0_m, b0_c, "X0"),
                "B1_lr": (b1_m, b1_c, "X1"),
                "B1_cb": (b1_cb_m, b1_cb_c, "X1"),
                "B2_compact_lr": (b2c_m, b2c_c, "X2c"),
                "B2_compact_cb": (b2c_cb_m, b2c_cb_c, "X2c"),
                "B2_cb": (b2_cb_m, b2_cb_c, "X2"),
            },
            "m02_models": {
                "pick": {"b0_alpha": 10.0, "l2_model": l2_pick, "cb_model": cb_pick},
                "ban": {"b0_alpha": 10.0, "l2_model": l2_ban, "cb_model": cb_ban},
            },
        }

        # Three synthetic holdout series:
        # S1 on Nov 1 (released Nov 1 15:00)
        # S2 on Nov 2 10:00 (< 24h after S1 release -> S1 MUST NOT enter state for S2!)
        # S3 on Nov 4 12:00 (> 24h after S1 & S2 release -> S1 & S2 enter state under WALK_FORWARD, NOT under STATIC!)
        # Also inject an out-of-set champion ("RogueChamp") in S3 to verify quarantine without expanding C_i.
        champs_1 = [f"Champ_{i:02d}" for i in range(1, 21)]
        champs_3 = [f"Champ_{i:02d}" for i in range(1, 20)] + ["RogueChamp"]
        roster_1620 = {f"Champ_{i:02d}" for i in range(1, 31)}  # RogueChamp intentionally NOT in roster!

        s1 = h2.parse_series_state_to_records(
            {"series_id": "910001", "scheduled_start": "2026-11-01T12:00:00Z"},
            _make_series_state("910001", [_make_game("g1", 1, "T_NEW1", "T_NEW2", True, champs_1, started_at="2026-11-01T12:10:00Z", patch="16.20")], updated_at="2026-11-01T15:00:00Z"),
        )
        s2 = h2.parse_series_state_to_records(
            {"series_id": "910002", "scheduled_start": "2026-11-02T10:00:00Z"},
            _make_series_state("910002", [_make_game("g2", 1, "T_NEW1", "T_NEW2", False, champs_1, started_at="2026-11-02T10:00:00Z", patch="16.21")], updated_at="2026-11-02T13:00:00Z"),
        )
        s3 = h2.parse_series_state_to_records(
            {"series_id": "910003", "scheduled_start": "2026-11-04T12:00:00Z"},
            _make_series_state("910003", [_make_game("g3", 1, "T_NEW1", "T_NEW2", True, champs_3, started_at="2026-11-04T12:00:00Z", patch="16.20")], updated_at="2026-11-04T15:00:00Z"),
        )
        rosters = {"16.20": roster_1620, "16.21": roster_1620}

        wf = h2.score_holdout_regime([s1, s2, s3], frozen, rosters, regime="WALK_FORWARD_24H_EMBARGO")
        st_res = h2.score_holdout_regime([s1, s2, s3], frozen, rosters, regime="STATIC_STARTER_STATE")

        # Embargo verification:
        # - S1 & S2 are cold (S2 is within 24h of S1 so S1 MUST NOT have warmed T_NEW1/T_NEW2 yet!)
        # - S3 is warm under WALK_FORWARD (2 prior holdout series crossed +24h), still cold under STATIC!
        self.assertEqual(wf["denominators"]["cold_team_maps"], 2)
        self.assertEqual(wf["denominators"]["warm_team_maps"], 1)
        self.assertEqual(wf["denominators"]["maps_with_prior_holdout_updates"], 1)
        self.assertEqual(wf["denominators"]["holdout_series_ingested_max"], 2)

        self.assertEqual(st_res["denominators"]["cold_team_maps"], 3)
        self.assertEqual(st_res["denominators"]["warm_team_maps"], 0)
        self.assertEqual(st_res["denominators"]["maps_with_prior_holdout_updates"], 0)
        self.assertEqual(st_res["denominators"]["holdout_series_ingested_max"], 0)

        # Orientation symmetry <= 1e-12 across every frozen model
        for name in h2.FROZEN_M01_MODELS:
            self.assertLessEqual(wf["m01_m04"]["orientation_symmetry_max_error"][name], 1e-12)
            self.assertLessEqual(st_res["m01_m04"]["orientation_symmetry_max_error"][name], 1e-12)

        # Out-of-set quarantine: RogueChamp (turn 20, pick) must be quarantined without expanding C_i
        self.assertEqual(wf["m02"]["quarantined_out_of_set_actions"], {"pick": 1})
        self.assertEqual(wf["m02"]["picks"]["metrics"]["M02_L2_cond"]["n_steps"], 29)  # 30 - 1 quarantined
        self.assertEqual(wf["m02"]["bans"]["metrics"]["M02_L2_cond"]["n_steps"], 30)
        for kind in ("picks", "bans"):
            for mname in h2.FROZEN_M02_MODELS:
                self.assertLessEqual(wf["m02"][kind]["metrics"][mname]["max_norm_error"], 1e-12)

    def test_verify_dir_checksums_detects_tampering(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "a.json").write_text('{"x":1}\n', encoding="utf-8")
            _, sha = h2._write_dir_checksums(d)
            _, sha2 = h2.verify_dir_checksums(d)
            self.assertEqual(sha, sha2)
            (d / "a.json").write_text('{"x":2}\n', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "CHECKSUM_MISMATCH"):
                h2.verify_dir_checksums(d)


if __name__ == "__main__":
    unittest.main()
