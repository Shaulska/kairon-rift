"""KR-GRID-02 Part C (Model Freeze) and Part D (Single-Shot Prospective FRESH_HOLDOUT).

Strict pre-registration discipline:
  - `--freeze` trains/calibrates strictly on starter `train`/`tune`/`cal` splits,
    ingests completed non-regression starter series into `PrequentialState`, and
    writes deterministic frozen artifacts + `checksums.json` outside Git (`0o700`).
    Makes ZERO network calls to GRID.
  - `--evaluate-holdout` verifies `STAGE01_KR_GRID_02_PROTOCOL.md`,
    `STAGE01_KR_GRID_02_HOLDOUT_LOCK.md`, and every file in `kr-grid-02-frozen/`
    before issuing any request, then executes ONE single-shot scoring pass over
    deterministic post-starter LoL Series State series (zero tuning/refitting).

MODEL_NOT_ADMITTED remains enforced.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from http.client import HTTPException
import json
import os
from pathlib import Path
import resource
import sys
import time
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, build_opener

try:
    import numpy as np
    HAS_ML_STACK = True
except ImportError:
    np = None  # type: ignore[assignment]
    HAS_ML_STACK = False

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import stage01_grid_extract as src
from scripts import stage01_kr_grid_02 as k2
from rift_oracle.adapters.grid.roles import EMBARGO, RoleObservation, resolve_flex
from rift_oracle.adapters.grid.series_state import (
    LOOPFEED_SERIES_ID,
    MAX_RESPONSE_BYTES,
    NoRedirects,
    OPEN_ACCESS_KEY_ENV,
    SERIES_ID,
    SERIES_STATE_URL,
)

CENTRAL_URL = "https://api-op.grid.gg/central-data/graphql"
PROTOCOL_PATH = ROOT / "docs/STAGE01_KR_GRID_02_PROTOCOL.md"
LOCK_PATH = ROOT / "docs/STAGE01_KR_GRID_02_HOLDOUT_LOCK.md"
FROZEN_DIR = src.PREFLIGHT / "kr-grid-02-frozen"
HOLDOUT_DIR = src.PREFLIGHT / "kr-grid-02-holdout"
HOLDOUT_ROSTER_CACHE = HOLDOUT_DIR / "ddragon-rosters"

PAGE_SIZE = 50
MAX_PAGES = 10
MAX_SERIES_PROBES = 120
WINDOW_DAYS = 90
REQUEST_PAUSE_SECONDS = 0.25
MAX_RETRIES = 4

FROZEN_M01_MODELS = (
    "B0_side",
    "B1_lr",
    "B1_cb",
    "B2_compact_lr",
    "B2_compact_cb",
    "B2_cb",
)
FROZEN_M02_MODELS = ("M02_B0_pop", "M02_L2_cond", "M02_CB_rank")


class HoldoutFetchError(Exception):
    """Sanitized network/protocol error without credential material."""

    def __init__(self, code: str, http_status: int | None = None):
        super().__init__(code)
        self.code = code
        self.http_status = http_status


# ---------------------------------------------------------------------------
# PrequentialState deterministic JSON serialization / deserialization
# ---------------------------------------------------------------------------


def serialize_prequential_state(state: k2.PrequentialState) -> dict[str, Any]:
    """Serialize PrequentialState counters and histories to canonical JSON."""
    return {
        "elo_k": state.elo_k,
        "elo_scale": state.elo_scale,
        "wr_prior": state.wr_prior,
        "elo": {k: float(v) for k, v in sorted(state.elo.items())},
        "team_wins": dict(sorted(state.team_wins.items())),
        "team_maps": dict(sorted(state.team_maps.items())),
        "champ_wins": dict(sorted(state.champ_wins.items())),
        "champ_maps": dict(sorted(state.champ_maps.items())),
        "role_history": [
            [o.player_id, o.champion, o.role, o.completed_at.astimezone(UTC).isoformat()]
            for o in state.role_history
        ],
        "global_actions": {kind: dict(sorted(state.global_actions[kind].items())) for kind in ("pick", "ban")},
        "global_total": {kind: int(state.global_total[kind]) for kind in ("pick", "ban")},
        "patch_actions": {
            kind: {p: dict(sorted(c.items())) for p, c in sorted(state.patch_actions[kind].items())}
            for kind in ("pick", "ban")
        },
        "patch_total": {kind: dict(sorted(state.patch_total[kind].items())) for kind in ("pick", "ban")},
        "team_actions": {
            kind: {t: dict(sorted(c.items())) for t, c in sorted(state.team_actions[kind].items())}
            for kind in ("pick", "ban")
        },
        "team_total": {kind: dict(sorted(state.team_total[kind].items())) for kind in ("pick", "ban")},
        "side_actions": {
            kind: {s: dict(sorted(c.items())) for s, c in sorted(state.side_actions[kind].items())}
            for kind in ("pick", "ban")
        },
        "side_total": {kind: dict(sorted(state.side_total[kind].items())) for kind in ("pick", "ban")},
        "phase_actions": {
            kind: {ph: dict(sorted(c.items())) for ph, c in sorted(state.phase_actions[kind].items())}
            for kind in ("pick", "ban")
        },
        "phase_total": {kind: dict(sorted(state.phase_total[kind].items())) for kind in ("pick", "ban")},
        "recent_events": {
            kind: [[dt.astimezone(UTC).isoformat(), champ] for dt, champ in state.recent_events[kind]]
            for kind in ("pick", "ban")
        },
        "seen_patches": sorted(state.seen_patches),
    }


def deserialize_prequential_state(payload: dict[str, Any]) -> k2.PrequentialState:
    """Restore an independent PrequentialState instance from canonical JSON."""
    st = k2.PrequentialState(
        elo_k=float(payload["elo_k"]),
        elo_scale=float(payload["elo_scale"]),
        wr_prior=float(payload["wr_prior"]),
    )
    for tid, val in payload["elo"].items():
        st.elo[tid] = float(val)
    st.team_wins = Counter({k: int(v) for k, v in payload["team_wins"].items()})
    st.team_maps = Counter({k: int(v) for k, v in payload["team_maps"].items()})
    st.champ_wins = Counter({k: int(v) for k, v in payload["champ_wins"].items()})
    st.champ_maps = Counter({k: int(v) for k, v in payload["champ_maps"].items()})
    st.role_history = [
        RoleObservation(p, c, r, k2.parse_utc(ts))
        for p, c, r, ts in payload["role_history"]
    ]
    for kind in ("pick", "ban"):
        st.global_actions[kind] = Counter({k: int(v) for k, v in payload["global_actions"][kind].items()})
        st.global_total[kind] = int(payload["global_total"][kind])
        st.patch_actions[kind] = defaultdict(
            Counter, {p: Counter({k: int(v) for k, v in c.items()}) for p, c in payload["patch_actions"][kind].items()}
        )
        st.patch_total[kind] = Counter({k: int(v) for k, v in payload["patch_total"][kind].items()})
        st.team_actions[kind] = defaultdict(
            Counter, {t: Counter({k: int(v) for k, v in c.items()}) for t, c in payload["team_actions"][kind].items()}
        )
        st.team_total[kind] = Counter({k: int(v) for k, v in payload["team_total"][kind].items()})
        st.side_actions[kind] = defaultdict(
            Counter, {s: Counter({k: int(v) for k, v in c.items()}) for s, c in payload["side_actions"][kind].items()}
        )
        st.side_total[kind] = Counter({k: int(v) for k, v in payload["side_total"][kind].items()})
        st.phase_actions[kind] = defaultdict(
            Counter, {ph: Counter({k: int(v) for k, v in c.items()}) for ph, c in payload["phase_actions"][kind].items()}
        )
        st.phase_total[kind] = Counter({k: int(v) for k, v in payload["phase_total"][kind].items()})
        st.recent_events[kind] = [(k2.parse_utc(ts), champ) for ts, champ in payload["recent_events"][kind]]
    st.seen_patches = set(payload["seen_patches"])
    st._pending = []
    st._cursor = 0
    st._prior_cache_key = None
    st._prior_cache_val = None
    return st


# ---------------------------------------------------------------------------
# Part C — Fit & Serialize Frozen Starter Bundle (ZERO fresh series touched)
# ---------------------------------------------------------------------------


def _write_dir_checksums(target_dir: Path) -> tuple[dict[str, str], str]:
    checksums: dict[str, str] = {}
    for p in sorted(target_dir.rglob("*")):
        if not p.is_file() or p.name == "checksums.json":
            continue
        rel = p.relative_to(target_dir).as_posix()
        checksums[rel] = sha256(p.read_bytes()).hexdigest()
    manifest_bytes = k2.canonical_bytes(checksums) + b"\n"
    (target_dir / "checksums.json").write_bytes(manifest_bytes)
    return checksums, sha256(manifest_bytes).hexdigest()


def verify_dir_checksums(target_dir: Path) -> tuple[dict[str, str], str]:
    manifest_path = target_dir / "checksums.json"
    if not manifest_path.exists():
        raise ValueError(f"MISSING_CHECKSUMS_MANIFEST: {manifest_path}")
    raw = manifest_path.read_bytes()
    manifest_sha = sha256(raw).hexdigest()
    expected = json.loads(raw.decode("utf-8"))
    if not isinstance(expected, dict) or not expected:
        raise ValueError("INVALID_CHECKSUMS_MANIFEST")
    for rel, exp_sha in sorted(expected.items()):
        p = target_dir / rel
        if not p.is_file():
            raise ValueError(f"MISSING_FROZEN_FILE: {rel}")
        actual = sha256(p.read_bytes()).hexdigest()
        if actual != exp_sha:
            raise ValueError(f"CHECKSUM_MISMATCH: {rel}")
    return expected, manifest_sha


def freeze_starter_bundle(frozen_dir: Path = FROZEN_DIR, workers: int = 4) -> dict[str, Any]:
    """Fit and freeze starter-only models, calibrators, and PrequentialState.

    ZERO training, tuning, or calibration touches late_dev or any fresh series.
    """
    if not HAS_ML_STACK:
        raise RuntimeError("ML research venv (numpy/scipy/sklearn/catboost) required for --freeze")
    from sklearn.metrics import log_loss

    os.umask(0o077)
    frozen_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    t0 = time.monotonic()

    series_list, extract_meta = k2.extract_or_load_corpus(workers=workers, refresh=False)
    patches = {m["patch"] for s in series_list if s["admitted"] for m in s["maps"] if m["patch"]}
    rosters, roster_prov = k2.fetch_ddragon_rosters(patches)
    all_maps, released = k2.prepare_modeling_records(series_list)
    valid_maps = [m for m in all_maps if m["outcome_valid"]]

    # 1. M01-v2 / M04: strictly identical train/tune/cal pipeline (ZERO fitting on late_dev)
    train_champs = sorted({
        c
        for m in valid_maps
        if m["split"] == "train" and m["draft_complete"]
        for c in (*m["blue_picks"], *m["red_picks"], *m["blue_bans"], *m["red_bans"])
    })
    champ_index = {c: i for i, c in enumerate(train_champs)}

    def build_features(elo_k: float, wr_prior: float):
        st = k2.PrequentialState(elo_k=elo_k, wr_prior=wr_prior)
        st.register_series(released)
        rows = {sp: {"X0": [], "X1": [], "X2c": [], "X2": [], "y": []} for sp in k2.SPLITS}
        for m in valid_maps:
            as_of = k2.parse_utc(m["as_of"])
            st.advance_to(as_of)
            tb, tr = m["team_blue"], m["team_red"]
            sp = m["split"]
            priors = st.role_priors(as_of)
            flex_b = resolve_flex([(None, c) for c in m["blue_picks"]], priors) if m["draft_complete"] else resolve_flex([], priors)
            flex_r = resolve_flex([(None, c) for c in m["red_picks"]], priors) if m["draft_complete"] else resolve_flex([], priors)
            rows[sp]["X0"].append(k2.antisymmetric_features_b0(True))
            rows[sp]["X1"].append(k2.antisymmetric_features_b1(st, tb, tr, True))
            rows[sp]["X2c"].append(
                k2.antisymmetric_features_b2_compact(
                    st, tb, tr, True, m["blue_picks"], m["red_picks"], flex_b, flex_r, len(m["fearless_prior_picks"])
                )
            )
            rows[sp]["X2"].append(
                k2.antisymmetric_features_b2(
                    st, tb, tr, True, m["blue_picks"], m["red_picks"], m["blue_bans"], m["red_bans"],
                    flex_b, flex_r, len(m["fearless_prior_picks"]), champ_index,
                )
            )
            rows[sp]["y"].append(1.0 if m["winner_team_id"] == tb else 0.0)
        for sp in k2.SPLITS:
            for k in ("X0", "X1", "X2c", "X2"):
                rows[sp][k] = np.vstack(rows[sp][k]) if rows[sp][k] else np.zeros((0, 1))
            rows[sp]["y"] = np.asarray(rows[sp]["y"], dtype=np.float64)
        return rows

    best_b1_cfg = None
    best_b1_loss = float("inf")
    cached_rows = {}
    for elo_k in (16.0, 24.0, 32.0, 48.0):
        rows = build_features(elo_k, wr_prior=6.0)
        cached_rows[elo_k] = rows
        for l2 in (0.1, 1.0, 5.0, 20.0):
            clf = k2.SymmetricLogistic(l2=l2).fit(rows["train"]["X1"], rows["train"]["y"])
            ll = float(log_loss(rows["tune"]["y"], clf.predict_proba(rows["tune"]["X1"]), labels=[0, 1]))
            if ll < best_b1_loss:
                best_b1_loss = ll
                best_b1_cfg = (elo_k, l2)
    assert best_b1_cfg is not None
    elo_k_best, l2_b1_best = best_b1_cfg
    rows = cached_rows[elo_k_best]

    m_b0 = k2.SymmetricLogistic(l2=1e-4).fit(rows["train"]["X0"], rows["train"]["y"])
    cal_b0 = k2.SymmetricCalibrator().fit(m_b0.predict_proba(rows["cal"]["X0"]), rows["cal"]["y"])

    m_b1_lr = k2.SymmetricLogistic(l2=l2_b1_best).fit(rows["train"]["X1"], rows["train"]["y"])
    cal_b1_lr = k2.SymmetricCalibrator().fit(m_b1_lr.predict_proba(rows["cal"]["X1"]), rows["cal"]["y"])

    best_cb1, best_cb1_ll = None, float("inf")
    for depth, l2_reg in ((3, 10.0), (4, 15.0), (4, 30.0)):
        cb = k2.SymmetricCatBoost(depth=depth, l2_leaf_reg=l2_reg, iterations=200).fit(rows["train"]["X1"], rows["train"]["y"])
        ll = float(log_loss(rows["tune"]["y"], cb.predict_proba(rows["tune"]["X1"]), labels=[0, 1]))
        if ll < best_cb1_ll:
            best_cb1_ll = ll
            best_cb1 = (cb, depth, l2_reg)
    m_b1_cb, b1_cb_depth, b1_cb_l2 = best_cb1
    cal_b1_cb = k2.SymmetricCalibrator().fit(m_b1_cb.predict_proba(rows["cal"]["X1"]), rows["cal"]["y"])

    best_b2c_lr, best_b2c_lr_ll = None, float("inf")
    for l2 in (0.1, 1.0, 5.0, 20.0, 50.0):
        clf = k2.SymmetricLogistic(l2=l2).fit(rows["train"]["X2c"], rows["train"]["y"])
        ll = float(log_loss(rows["tune"]["y"], clf.predict_proba(rows["tune"]["X2c"]), labels=[0, 1]))
        if ll < best_b2c_lr_ll:
            best_b2c_lr_ll = ll
            best_b2c_lr = (clf, l2)
    m_b2c_lr, l2_b2c_best = best_b2c_lr
    cal_b2c_lr = k2.SymmetricCalibrator().fit(m_b2c_lr.predict_proba(rows["cal"]["X2c"]), rows["cal"]["y"])

    best_cb2c, best_cb2c_ll = None, float("inf")
    for depth, l2_reg in ((3, 10.0), (3, 15.0), (4, 15.0), (4, 30.0)):
        cb = k2.SymmetricCatBoost(depth=depth, l2_leaf_reg=l2_reg, iterations=200).fit(rows["train"]["X2c"], rows["train"]["y"])
        ll = float(log_loss(rows["tune"]["y"], cb.predict_proba(rows["tune"]["X2c"]), labels=[0, 1]))
        if ll < best_cb2c_ll:
            best_cb2c_ll = ll
            best_cb2c = (cb, depth, l2_reg)
    m_b2c_cb, b2c_cb_depth, b2c_cb_l2 = best_cb2c
    cal_b2c_cb = k2.SymmetricCalibrator().fit(m_b2c_cb.predict_proba(rows["cal"]["X2c"]), rows["cal"]["y"])

    best_cb2, best_cb2_ll = None, float("inf")
    for depth, l2_reg in ((3, 15.0), (4, 25.0)):
        cb = k2.SymmetricCatBoost(depth=depth, l2_leaf_reg=l2_reg, iterations=220).fit(rows["train"]["X2"], rows["train"]["y"])
        ll = float(log_loss(rows["tune"]["y"], cb.predict_proba(rows["tune"]["X2"]), labels=[0, 1]))
        if ll < best_cb2_ll:
            best_cb2_ll = ll
            best_cb2 = (cb, depth, l2_reg)
    m_b2_cb, b2_cb_depth, b2_cb_l2 = best_cb2
    cal_b2_cb = k2.SymmetricCalibrator().fit(m_b2_cb.predict_proba(rows["cal"]["X2"]), rows["cal"]["y"])

    # 2. M02-v2: strictly identical train/tune/cal pipeline (Picks & Bans separately)
    st_m02 = k2.PrequentialState()
    st_m02.register_series(released)
    steps_by_kind: dict[str, dict[str, list[dict[str, Any]]]] = {
        "pick": {sp: [] for sp in k2.SPLITS},
        "ban": {sp: [] for sp in k2.SPLITS},
    }
    for m in all_maps:
        as_of = k2.parse_utc(m["as_of"])
        st_m02.advance_to(as_of)
        if not m["draft_complete"]:
            continue
        patch = m["patch"]
        if not patch or patch not in rosters:
            continue
        if m["split"] == "late_dev":
            continue  # Never even need late_dev steps for fitting/tuning/calibration
        patch_roster = rosters[patch]
        prior_series_picks = set(m["fearless_prior_picks"])
        prior_map_actions: set[str] = set()
        picks_so_far: dict[str, list[str]] = defaultdict(list)
        recent_cache = {
            "pick": st_m02.recent_counts("pick", as_of, days=30),
            "ban": st_m02.recent_counts("ban", as_of, days=30),
        }
        for step in m["draft_actions"]:
            kind = step["type"]
            champ = step["champion_name"]
            legal = k2.build_legal_pool(patch_roster, prior_series_picks, prior_map_actions)
            if not k2.check_action_in_pool(champ, legal):
                prior_map_actions.add(champ)
                if kind == "pick":
                    picks_so_far[step["team_id"]].append(champ)
                continue
            target_idx = legal.index(champ)
            X_step = k2.build_m02_step_matrix(
                legal,
                kind=kind,
                patch=patch,
                acting_team=step["team_id"],
                opponent_team=step["opponent_id"],
                side=step["side"],
                phase=k2.draft_phase(step["turn"], kind),
                as_of=as_of,
                state=st_m02,
                acting_picks_so_far=list(picks_so_far[step["team_id"]]),
                opponent_picks_so_far=list(picks_so_far[step["opponent_id"]]),
                recent_counts_pair=recent_cache[kind],
            )
            pop_counts = {c: st_m02.global_actions[kind].get(c, 0) for c in legal}
            steps_by_kind[kind][m["split"]].append({
                "series_id": m["series_id"],
                "legal": legal,
                "X": X_step,
                "y": target_idx,
                "pop_counts": Counter(pop_counts),
            })
            prior_map_actions.add(champ)
            if kind == "pick":
                picks_so_far[step["team_id"]].append(champ)

    m02_frozen: dict[str, Any] = {}
    for kind in ("pick", "ban"):
        sp_data = steps_by_kind[kind]
        best_alpha, best_b0_ll = 10.0, float("inf")
        for alpha in (1.0, 5.0, 10.0, 25.0, 50.0):
            ps = [k2.masked_popularity_probs(r["legal"], r["pop_counts"], alpha=alpha) for r in sp_data["tune"]]
            ev = k2.evaluate_m02_predictions(ps, [r["y"] for r in sp_data["tune"]], [r["series_id"] for r in sp_data["tune"]])
            if ev["log_loss"] is not None and ev["log_loss"] < best_b0_ll:
                best_b0_ll = ev["log_loss"]
                best_alpha = alpha

        train_pairs = [(r["X"], r["y"]) for r in sp_data["train"]]
        tune_pairs = [(r["X"], r["y"]) for r in sp_data["tune"]]
        cal_pairs = [(r["X"], r["y"]) for r in sp_data["cal"]]

        best_l2, best_l2_model, best_l2_ll = 1.0, None, float("inf")
        for l2 in (0.1, 1.0, 5.0, 20.0):
            mod = k2.ConditionalLogitM02(l2=l2).fit(train_pairs)
            ps = [mod.predict_step_probs(x) for x, _ in tune_pairs]
            ev = k2.evaluate_m02_predictions(ps, [r["y"] for r in sp_data["tune"]], [r["series_id"] for r in sp_data["tune"]])
            if ev["log_loss"] is not None and ev["log_loss"] < best_l2_ll:
                best_l2_ll = ev["log_loss"]
                best_l2 = l2
                best_l2_model = mod
        assert best_l2_model is not None and best_l2_model.weights is not None

        cb_model = (
            k2.MaskedCatBoostM02(depth=4, l2_leaf_reg=15.0, iterations=180, lr=0.08)
            .fit(train_pairs, eval_steps=tune_pairs)
            .calibrate_temperature(cal_pairs)
        )
        cbm_name = f"m02_cb_{kind}.cbm"
        cb_model.model.save_model(str(frozen_dir / cbm_name), format="cbm")
        m02_frozen[kind] = {
            "b0_alpha": float(best_alpha),
            "l2_penalty": float(best_l2),
            "l2_weights": [float(w) for w in best_l2_model.weights],
            "cb_model_file": cbm_name,
            "cb_temp": float(cb_model.temp),
        }

    # 3. Build frozen starter PrequentialState (ALL 720 non-regression starter series ingested)
    max_starter_released_at = max(s.released_at for s in released)
    starter_state = k2.PrequentialState(elo_k=elo_k_best, wr_prior=6.0)
    starter_state.register_series(released)
    starter_state.advance_to(max_starter_released_at + EMBARGO + timedelta(seconds=1))
    assert starter_state._cursor == len(released), "All non-regression starter series must be ingested"

    # Save CatBoost models for M01/M04
    m_b1_cb.model.save_model(str(frozen_dir / "b1_cb.cbm"), format="cbm")
    m_b2c_cb.model.save_model(str(frozen_dir / "b2_compact_cb.cbm"), format="cbm")
    m_b2_cb.model.save_model(str(frozen_dir / "b2_cb.cbm"), format="cbm")

    # Save starter PrequentialState
    state_payload = serialize_prequential_state(starter_state)
    (frozen_dir / "starter_prequential_state.json").write_bytes(k2.canonical_bytes(state_payload) + b"\n")

    # Sanity-verify parity against kr_grid_02_dev_summary.json if present
    dev_summary_path = k2.EXP_DIR / "kr_grid_02_dev_summary.json"
    parity_max_diff = None
    if dev_summary_path.exists():
        dev = json.loads(dev_summary_path.read_text(encoding="utf-8"))
        dev_scales = dev["m01_m04"]["selected_hyperparameters"]["calibrator_scales"]
        checks = {
            "B0_side": cal_b0.scale,
            "B1_lr": cal_b1_lr.scale,
            "B1_cb": cal_b1_cb.scale,
            "B2_compact_lr": cal_b2c_lr.scale,
            "B2_compact_cb": cal_b2c_cb.scale,
            "B2_cb": cal_b2_cb.scale,
        }
        parity_max_diff = max(abs(round(v, 4) - dev_scales[k]) for k, v in checks.items())
        if parity_max_diff > 1e-4:
            raise ValueError(f"FROZEN_DEV_PARITY_MISMATCH: {parity_max_diff}")

    protocol_sha = sha256(PROTOCOL_PATH.read_bytes()).hexdigest()
    manifest = {
        "protocol": "KR-GRID-02",
        "protocol_sha256": protocol_sha,
        "source_commit": src.COMMIT,
        "frozen_at_utc": datetime.now(UTC).isoformat(),
        "model_admission": "MODEL_NOT_ADMITTED",
        "training_splits_used": ["train", "tune", "cal"],
        "late_dev_used_for_fitting": False,
        "fresh_holdout_touched": 0,
        "starter_corpus": {
            "archives": extract_meta["archives"],
            "non_regression_released_series": len(released),
            "valid_completed_maps": len(valid_maps),
            "max_starter_released_at": max_starter_released_at.astimezone(UTC).isoformat(),
            "embargo_floor_utc": (max_starter_released_at + EMBARGO).astimezone(UTC).isoformat(),
            "role_observations_ingested": len(starter_state.role_history),
            "seen_patches": sorted(starter_state.seen_patches),
        },
        "train_champs": train_champs,
        "m01_m04": {
            "elo_k": float(elo_k_best),
            "wr_prior": 6.0,
            "models": {
                "B0_side": {
                    "kind": "logistic",
                    "feature_set": "X0",
                    "l2": 1e-4,
                    "weights": [float(w) for w in m_b0.weights],
                    "cal_scale": float(cal_b0.scale),
                },
                "B1_lr": {
                    "kind": "logistic",
                    "feature_set": "X1",
                    "l2": float(l2_b1_best),
                    "weights": [float(w) for w in m_b1_lr.weights],
                    "cal_scale": float(cal_b1_lr.scale),
                },
                "B1_cb": {
                    "kind": "catboost",
                    "feature_set": "X1",
                    "depth": b1_cb_depth,
                    "l2_leaf_reg": float(b1_cb_l2),
                    "model_file": "b1_cb.cbm",
                    "cal_scale": float(cal_b1_cb.scale),
                },
                "B2_compact_lr": {
                    "kind": "logistic",
                    "feature_set": "X2c",
                    "l2": float(l2_b2c_best),
                    "weights": [float(w) for w in m_b2c_lr.weights],
                    "cal_scale": float(cal_b2c_lr.scale),
                },
                "B2_compact_cb": {
                    "kind": "catboost",
                    "feature_set": "X2c",
                    "depth": b2c_cb_depth,
                    "l2_leaf_reg": float(b2c_cb_l2),
                    "model_file": "b2_compact_cb.cbm",
                    "cal_scale": float(cal_b2c_cb.scale),
                },
                "B2_cb": {
                    "kind": "catboost",
                    "feature_set": "X2",
                    "depth": b2_cb_depth,
                    "l2_leaf_reg": float(b2_cb_l2),
                    "model_file": "b2_cb.cbm",
                    "cal_scale": float(cal_b2_cb.scale),
                },
            },
        },
        "m02": {
            "pool_basis": "PATCH_POOL_MINUS_FEARLESS",
            "pool_basis_caveats": ["DISABLEMENTS_UNVERIFIED"],
            "picks": m02_frozen["pick"],
            "bans": m02_frozen["ban"],
        },
        "starter_ddragon_roster_count": len(roster_prov),
        "dev_scale_parity_max_diff": parity_max_diff,
        "freeze_runtime_seconds": round(time.monotonic() - t0, 2),
    }
    (frozen_dir / "frozen_manifest.json").write_bytes(k2.canonical_bytes(manifest) + b"\n")
    file_checksums, manifest_sha = _write_dir_checksums(frozen_dir)
    return {
        "status": "FROZEN_OK",
        "frozen_dir": str(frozen_dir),
        "protocol_sha256": protocol_sha,
        "frozen_checksums_sha256": manifest_sha,
        "frozen_files": file_checksums,
        "max_starter_released_at": manifest["starter_corpus"]["max_starter_released_at"],
        "embargo_floor_utc": manifest["starter_corpus"]["embargo_floor_utc"],
        "train_champ_vocab": len(train_champs),
        "dev_scale_parity_max_diff": parity_max_diff,
        "freeze_runtime_seconds": manifest["freeze_runtime_seconds"],
        "fresh_series_touched": 0,
    }


def load_frozen_bundle(frozen_dir: Path = FROZEN_DIR) -> dict[str, Any]:
    """Load and cryptographically verify frozen starter models and state."""
    if not HAS_ML_STACK:
        raise RuntimeError("ML research venv required to load frozen models")
    from catboost import CatBoostClassifier, CatBoostRanker

    file_checksums, checksums_sha = verify_dir_checksums(frozen_dir)
    manifest = json.loads((frozen_dir / "frozen_manifest.json").read_text(encoding="utf-8"))
    state_payload = json.loads((frozen_dir / "starter_prequential_state.json").read_text(encoding="utf-8"))

    m01_loaded: dict[str, tuple[Any, k2.SymmetricCalibrator, str]] = {}
    for name in FROZEN_M01_MODELS:
        spec = manifest["m01_m04"]["models"][name]
        cal = k2.SymmetricCalibrator()
        cal.scale = float(spec["cal_scale"])
        if spec["kind"] == "logistic":
            mod = k2.SymmetricLogistic(l2=float(spec["l2"]))
            mod.weights = np.asarray(spec["weights"], dtype=np.float64)
        elif spec["kind"] == "catboost":
            mod = k2.SymmetricCatBoost(depth=int(spec["depth"]), l2_leaf_reg=float(spec["l2_leaf_reg"]))
            cb = CatBoostClassifier(allow_writing_files=False)
            cb.load_model(str(frozen_dir / spec["model_file"]), format="cbm")
            mod.model = cb
        else:
            raise ValueError(f"UNSUPPORTED_MODEL_KIND: {spec['kind']}")
        m01_loaded[name] = (mod, cal, spec["feature_set"])

    m02_loaded: dict[str, dict[str, Any]] = {}
    for kind, key_name in (("pick", "picks"), ("ban", "bans")):
        spec = manifest["m02"][key_name]
        l2_mod = k2.ConditionalLogitM02(l2=float(spec["l2_penalty"]))
        l2_mod.weights = np.asarray(spec["l2_weights"], dtype=np.float64)
        cb_mod = k2.MaskedCatBoostM02()
        ranker = CatBoostRanker(allow_writing_files=False)
        ranker.load_model(str(frozen_dir / spec["cb_model_file"]), format="cbm")
        cb_mod.model = ranker
        cb_mod.temp = float(spec["cb_temp"])
        m02_loaded[kind] = {
            "b0_alpha": float(spec["b0_alpha"]),
            "l2_model": l2_mod,
            "cb_model": cb_mod,
        }

    return {
        "manifest": manifest,
        "checksums_sha256": checksums_sha,
        "file_checksums": file_checksums,
        "state_payload": state_payload,
        "train_champs": list(manifest["train_champs"]),
        "champ_index": {c: i for i, c in enumerate(manifest["train_champs"])},
        "m01_models": m01_loaded,
        "m02_models": m02_loaded,
    }


# ---------------------------------------------------------------------------
# Pure Series State Parsing, Eligibility & Candidate Guardrails (Unit-Tested)
# ---------------------------------------------------------------------------


def validate_candidate_ids(
    candidates: list[dict[str, Any]],
    starter_ids: set[str],
    embargo_floor: datetime,
    window_end: datetime,
) -> list[dict[str, Any]]:
    """Enforce zero starter overlap, unique numeric IDs, and strict post-embargo window."""
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for row in candidates:
        sid = str(row.get("series_id") or "")
        if not SERIES_ID.fullmatch(sid):
            raise ValueError(f"INVALID_CANDIDATE_SERIES_ID: {sid}")
        if sid in starter_ids or sid == LOOPFEED_SERIES_ID:
            raise ValueError(f"STARTER_OR_LOOPFEED_OVERLAP: {sid}")
        if sid in seen:
            continue
        sched = k2.parse_utc(row["scheduled_start"])
        if not (embargo_floor < sched <= window_end):
            raise ValueError(f"CANDIDATE_OUTSIDE_POST_STARTER_WINDOW: {sid}")
        seen.add(sid)
        out.append({
            "series_id": sid,
            "scheduled_start": sched.astimezone(UTC).isoformat(),
            "central_updated_at": row.get("central_updated_at"),
        })
    out.sort(key=lambda r: (k2.parse_utc(r["scheduled_start"]), r["series_id"]))
    return out


def parse_series_state_to_records(
    candidate: dict[str, Any],
    state: dict[str, Any] | None,
) -> dict[str, Any]:
    """Deterministically parse one GRID Series State payload into canonical evaluation maps.

    Never applies manual exclusions; every exclusion carries a deterministic reason code.
    """
    sid = candidate["series_id"]
    scheduled_start = candidate["scheduled_start"]
    if state is None:
        return {"series_id": sid, "eligible": False, "exclusion_reason": "SERIES_STATE_NULL", "maps": []}
    if not isinstance(state, dict) or str(state.get("id")) != sid:
        return {"series_id": sid, "eligible": False, "exclusion_reason": "SERIES_ID_MISMATCH", "maps": []}
    if state.get("valid") is False:
        return {"series_id": sid, "eligible": False, "exclusion_reason": "SERIES_MARKED_INVALID", "maps": []}
    if state.get("started") is not True:
        return {"series_id": sid, "eligible": False, "exclusion_reason": "SERIES_NOT_STARTED", "maps": []}
    if state.get("finished") is not True:
        return {"series_id": sid, "eligible": False, "exclusion_reason": "SERIES_NOT_FINISHED", "maps": []}

    raw_games = state.get("games")
    if not isinstance(raw_games, list) or not raw_games:
        return {"series_id": sid, "eligible": False, "exclusion_reason": "SERIES_NO_GAMES", "maps": []}

    # Determine conservative release timestamp: max(state.updatedAt / central.updatedAt, game.startedAt)
    ts_candidates: list[datetime] = []
    release_basis = None
    for basis_name, raw_ts in (
        ("series_state.updatedAt", state.get("updatedAt")),
        ("central.updatedAt", candidate.get("central_updated_at")),
    ):
        if isinstance(raw_ts, str) and raw_ts.strip():
            try:
                ts_candidates.append(k2.parse_utc(raw_ts.strip()))
                if release_basis is None:
                    release_basis = basis_name
            except ValueError:
                pass
    for g in raw_games:
        if isinstance(g, dict) and isinstance(g.get("startedAt"), str) and g["startedAt"].strip():
            try:
                ts_candidates.append(k2.parse_utc(g["startedAt"].strip()))
            except ValueError:
                pass
    if not ts_candidates or release_basis is None:
        return {"series_id": sid, "eligible": False, "exclusion_reason": "MISSING_RELEASE_TIMESTAMP", "maps": []}
    released_at = max(ts_candidates).astimezone(UTC).isoformat()

    # Sort games deterministically by integer sequenceNumber
    indexed_games: list[tuple[int, dict[str, Any]]] = []
    seen_seq: set[int] = set()
    for g in raw_games:
        if not isinstance(g, dict):
            continue
        seq_raw = g.get("sequenceNumber")
        try:
            seq = int(seq_raw)
        except (TypeError, ValueError):
            continue
        if seq <= 0 or seq in seen_seq:
            continue
        seen_seq.add(seq)
        indexed_games.append((seq, g))
    indexed_games.sort(key=lambda kv: kv[0])

    prior_series_picks: set[str] = set()
    parsed_maps: list[dict[str, Any]] = []
    map_exclusions: Counter[str] = Counter()

    for seq, g in indexed_games:
        gid = str(g.get("id") or f"{sid}_g{seq}")
        started = g.get("started") is True
        finished = g.get("finished") is True
        raw_teams = g.get("teams")
        blue_id = red_id = winner_id = None
        sides: dict[str, str] = {}
        outcome_reason = None

        if not started or not finished:
            outcome_reason = "MAP_NOT_FINISHED"
        elif not isinstance(raw_teams, list) or len(raw_teams) != 2:
            outcome_reason = "MAP_INVALID_TEAM_COUNT"
        else:
            winners = []
            valid_teams = True
            for t in raw_teams:
                if not isinstance(t, dict):
                    valid_teams = False
                    break
                tid = str(t.get("id") or "").strip()
                side = str(t.get("side") or "").strip().lower()
                won = t.get("won")
                if not tid or side not in ("blue", "red") or type(won) is not bool:
                    valid_teams = False
                    break
                if tid in sides or side in sides.values():
                    valid_teams = False
                    break
                sides[tid] = side
                if side == "blue":
                    blue_id = tid
                else:
                    red_id = tid
                if won:
                    winners.append(tid)
            if not valid_teams or blue_id is None or red_id is None or len(winners) != 1:
                outcome_reason = "MAP_INVALID_SIDE_OR_WINNER"
            else:
                winner_id = winners[0]

        outcome_valid = outcome_reason is None
        if outcome_reason is not None:
            map_exclusions[outcome_reason] += 1

        # Parse 20-step draftActions strictly
        raw_actions = g.get("draftActions")
        draft_reason = None
        enriched_actions: list[dict[str, Any]] = []
        blue_picks: list[str] = []
        red_picks: list[str] = []
        blue_bans: list[str] = []
        red_bans: list[str] = []

        if not outcome_valid:
            draft_reason = "MAP_OUTCOME_INVALID"
        elif not isinstance(raw_actions, list) or len(raw_actions) != 20:
            draft_reason = "DRAFT_LENGTH_NOT_20"
        else:
            parsed_steps: list[dict[str, Any]] = []
            for act in raw_actions:
                if not isinstance(act, dict):
                    draft_reason = "DRAFT_ACTION_MALFORMED"
                    break
                try:
                    turn = int(act.get("sequenceNumber"))
                except (TypeError, ValueError):
                    draft_reason = "DRAFT_BAD_SEQUENCE"
                    break
                act_type = str(act.get("type") or "").strip().lower()
                drafter = act.get("drafter") or {}
                draftable = act.get("draftable") or {}
                tid = str(drafter.get("id") or "").strip() if isinstance(drafter, dict) else ""
                cname = str(draftable.get("name") or "").strip() if isinstance(draftable, dict) else ""
                cid = str(draftable.get("id") or "").strip() if isinstance(draftable, dict) else ""
                if act_type not in ("pick", "ban") or tid not in (blue_id, red_id) or not cname:
                    draft_reason = "DRAFT_FIELD_INVALID"
                    break
                parsed_steps.append({
                    "turn": turn,
                    "type": act_type,
                    "team_id": tid,
                    "opponent_id": red_id if tid == blue_id else blue_id,
                    "side": sides[tid],
                    "champion_id": cid,
                    "champion_name": cname,
                })
            if draft_reason is None:
                parsed_steps.sort(key=lambda s: s["turn"])
                if [s["turn"] for s in parsed_steps] != list(range(1, 21)):
                    draft_reason = "DRAFT_NON_CONTIGUOUS_TURNS"
                else:
                    picks_by_side = Counter(s["side"] for s in parsed_steps if s["type"] == "pick")
                    bans_by_side = Counter(s["side"] for s in parsed_steps if s["type"] == "ban")
                    if picks_by_side != {"blue": 5, "red": 5} or bans_by_side != {"blue": 5, "red": 5}:
                        draft_reason = "DRAFT_UNBALANCED_PICK_BAN"
                    elif len({s["champion_name"] for s in parsed_steps}) != 20:
                        draft_reason = "DRAFT_DUPLICATE_CHAMPION_IN_MAP"
                    else:
                        enriched_actions = parsed_steps
                        for s in parsed_steps:
                            if s["type"] == "pick":
                                (blue_picks if s["team_id"] == blue_id else red_picks).append(s["champion_name"])
                            else:
                                (blue_bans if s["team_id"] == blue_id else red_bans).append(s["champion_name"])

        draft_complete = draft_reason is None
        if draft_reason is not None and outcome_valid:
            map_exclusions[draft_reason] += 1

        # Map as_of timestamp: prefer game.startedAt, else series.startedAt, else scheduled_start
        as_of_raw = None
        for cand_ts in (g.get("startedAt"), state.get("startedAt"), scheduled_start):
            if isinstance(cand_ts, str) and cand_ts.strip():
                try:
                    as_of_raw = k2.parse_utc(cand_ts.strip()).astimezone(UTC).isoformat()
                    break
                except ValueError:
                    continue
        if as_of_raw is None:
            outcome_valid = False
            draft_complete = False
            map_exclusions["MAP_MISSING_AS_OF"] += 1
            as_of_raw = scheduled_start

        tv = g.get("titleVersion")
        patch = str(tv.get("name") or "").strip() if isinstance(tv, dict) else ""

        map_record = {
            "series_id": sid,
            "game_id": gid,
            "game_number": seq,
            "patch": patch,
            "scheduled_start": scheduled_start,
            "as_of": as_of_raw,
            "released_at": released_at,
            "team_blue": blue_id,
            "team_red": red_id,
            "winner_team_id": winner_id,
            "outcome_valid": outcome_valid,
            "outcome_exclusion_reason": outcome_reason,
            "draft_complete": draft_complete,
            "draft_exclusion_reason": draft_reason,
            "draft_actions": enriched_actions,
            "blue_picks": blue_picks,
            "red_picks": red_picks,
            "blue_bans": blue_bans,
            "red_bans": red_bans,
            "fearless_prior_picks": sorted(prior_series_picks),
            "role_observations": [],  # Series State lacks event-stream lane/CS/vision telemetry; P1 priors stay starter-frozen.
        }
        parsed_maps.append(map_record)
        if draft_complete:
            prior_series_picks.update(blue_picks)
            prior_series_picks.update(red_picks)

    valid_count = sum(1 for m in parsed_maps if m["outcome_valid"])
    return {
        "series_id": sid,
        "eligible": valid_count > 0,
        "exclusion_reason": None if valid_count > 0 else "NO_VALID_COMPLETED_MAPS",
        "scheduled_start": scheduled_start,
        "released_at": released_at,
        "release_basis": release_basis,
        "format": state.get("format"),
        "maps": parsed_maps,
        "map_exclusions": dict(map_exclusions),
    }


# ---------------------------------------------------------------------------
# Single-Shot Frozen Scoring Engine (Primary Walk-Forward + Static Sensitivity)
# ---------------------------------------------------------------------------


def score_holdout_regime(
    parsed_series: list[dict[str, Any]],
    frozen: dict[str, Any],
    rosters: dict[str, set[str]],
    *,
    regime: str,
) -> dict[str, Any]:
    """Score all eligible fresh holdout maps/steps under a pre-declared state regime.

    regime in {"WALK_FORWARD_24H_EMBARGO", "STATIC_STARTER_STATE"}.
    Zero refitting, zero tuning, zero threshold changes.
    """
    if regime not in ("WALK_FORWARD_24H_EMBARGO", "STATIC_STARTER_STATE"):
        raise ValueError(f"UNSUPPORTED_REGIME: {regime}")
    if not HAS_ML_STACK:
        raise RuntimeError("ML research venv required for holdout scoring")

    state = deserialize_prequential_state(frozen["state_payload"])
    eligible_series = [s for s in parsed_series if s.get("eligible")]
    released_holdout = [
        k2.ReleasedSeries(s["series_id"], k2.parse_utc(s["released_at"]), s["maps"])
        for s in eligible_series
    ]
    if regime == "WALK_FORWARD_24H_EMBARGO":
        state.register_series(released_holdout)
    else:
        state.register_series([])

    all_maps = [m for s in eligible_series for m in s["maps"]]
    all_maps.sort(key=lambda m: (k2.parse_utc(m["as_of"]), m["series_id"], m["game_number"]))
    valid_maps = [m for m in all_maps if m["outcome_valid"]]

    champ_index = frozen["champ_index"]
    m01_models = frozen["m01_models"]
    m02_models = frozen["m02_models"]

    # Build M01/M04 features and M02 steps in ONE strict chronological walk-forward pass
    m01_rows: dict[str, list[Any]] = {
        "X0": [], "X1": [], "X2c": [], "X2": [], "y": [],
        "sid": [], "cold": [], "seen_patch": [], "draft_ok": [],
    }
    m02_steps: dict[str, list[dict[str, Any]]] = {"pick": [], "ban": []}
    m02_excluded_maps: Counter[str] = Counter()
    m02_quarantined: Counter[str] = Counter()
    m02_elig_by_patch: dict[str, Counter[str]] = defaultdict(Counter)
    blind_rows: list[dict[str, Any]] = []
    holdout_ingested_before_map: list[int] = []

    for m in valid_maps:
        as_of = k2.parse_utc(m["as_of"])
        state.advance_to(as_of)
        holdout_ingested_before_map.append(state._cursor)

        tb, tr = m["team_blue"], m["team_red"]
        priors = state.role_priors(as_of)
        flex_b = resolve_flex([(None, c) for c in m["blue_picks"]], priors) if m["draft_complete"] else resolve_flex([], priors)
        flex_r = resolve_flex([(None, c) for c in m["red_picks"]], priors) if m["draft_complete"] else resolve_flex([], priors)

        m01_rows["X0"].append(k2.antisymmetric_features_b0(True))
        m01_rows["X1"].append(k2.antisymmetric_features_b1(state, tb, tr, True))
        m01_rows["X2c"].append(
            k2.antisymmetric_features_b2_compact(
                state, tb, tr, True, m["blue_picks"], m["red_picks"],
                flex_b, flex_r, len(m["fearless_prior_picks"]),
            )
        )
        m01_rows["X2"].append(
            k2.antisymmetric_features_b2(
                state, tb, tr, True, m["blue_picks"], m["red_picks"], m["blue_bans"], m["red_bans"],
                flex_b, flex_r, len(m["fearless_prior_picks"]), champ_index,
            )
        )
        m01_rows["y"].append(1.0 if m["winner_team_id"] == tb else 0.0)
        m01_rows["sid"].append(m["series_id"])
        m01_rows["cold"].append(min(state.team_maps[tb], state.team_maps[tr]) == 0)
        m01_rows["seen_patch"].append(bool(m["patch"] and m["patch"] in state.seen_patches))
        m01_rows["draft_ok"].append(bool(m["draft_complete"]))

        # M02 steps for this map (same strictly embargoed state)
        if not m["draft_complete"]:
            m02_excluded_maps["incomplete_or_invalid_draft"] += 1
            continue
        patch = m["patch"]
        if not patch or patch not in rosters:
            m02_excluded_maps["missing_or_unmapped_patch"] += 1
            continue

        patch_roster = rosters[patch]
        prior_series_picks = set(m["fearless_prior_picks"])
        prior_map_actions: set[str] = set()
        picks_so_far: dict[str, list[str]] = defaultdict(list)

        for row in k2.classify_blind_picks(m["draft_actions"], priors):
            blind_rows.append({**row, "patch": patch})

        recent_cache = {
            "pick": state.recent_counts("pick", as_of, days=30),
            "ban": state.recent_counts("ban", as_of, days=30),
        }
        for step in m["draft_actions"]:
            kind = step["type"]
            champ = step["champion_name"]
            legal = k2.build_legal_pool(patch_roster, prior_series_picks, prior_map_actions)
            if not k2.check_action_in_pool(champ, legal):
                m02_quarantined[kind] += 1
                m02_elig_by_patch[patch][f"{kind}_quarantined"] += 1
                prior_map_actions.add(champ)
                if kind == "pick":
                    picks_so_far[step["team_id"]].append(champ)
                continue
            target_idx = legal.index(champ)
            X_step = k2.build_m02_step_matrix(
                legal,
                kind=kind,
                patch=patch,
                acting_team=step["team_id"],
                opponent_team=step["opponent_id"],
                side=step["side"],
                phase=k2.draft_phase(step["turn"], kind),
                as_of=as_of,
                state=state,
                acting_picks_so_far=list(picks_so_far[step["team_id"]]),
                opponent_picks_so_far=list(picks_so_far[step["opponent_id"]]),
                recent_counts_pair=recent_cache[kind],
            )
            pop_counts = Counter({c: state.global_actions[kind].get(c, 0) for c in legal})
            m02_steps[kind].append({
                "series_id": m["series_id"],
                "patch": patch,
                "legal": legal,
                "X": X_step,
                "y": target_idx,
                "pop_counts": pop_counts,
            })
            m02_elig_by_patch[patch][f"{kind}_eligible"] += 1
            prior_map_actions.add(champ)
            if kind == "pick":
                picks_so_far[step["team_id"]].append(champ)

    # Evaluate M01-v2 / M04
    y_arr = np.asarray(m01_rows["y"], dtype=np.float64)
    sids = m01_rows["sid"]
    cold_mask = np.asarray(m01_rows["cold"], dtype=bool)
    seen_mask = np.asarray(m01_rows["seen_patch"], dtype=bool)
    draft_ok_mask = np.asarray(m01_rows["draft_ok"], dtype=bool)
    X_mats = {
        k: np.vstack(m01_rows[k]) if m01_rows[k] else np.zeros((0, 1))
        for k in ("X0", "X1", "X2c", "X2")
    }

    m01_metrics: dict[str, Any] = {}
    m01_sym_err: dict[str, float] = {}
    m01_preds: dict[str, np.ndarray] = {}
    for name in FROZEN_M01_MODELS:
        mod, cal, xk = m01_models[name]
        X = X_mats[xk]
        if len(X):
            p_pos = cal.transform(mod.predict_proba(X))
            p_neg = cal.transform(mod.predict_proba(-X))
            sym_err = float(np.max(np.abs((p_pos + p_neg) - 1.0)))
        else:
            p_pos = np.zeros(0, dtype=np.float64)
            sym_err = 0.0
        m01_preds[name] = p_pos
        m01_sym_err[name] = sym_err
        m01_metrics[name] = {
            "overall": k2._eval_binary(y_arr, p_pos),
            "draft_complete_only": k2._eval_binary(y_arr[draft_ok_mask], p_pos[draft_ok_mask]),
            "subgroups": {
                "warm_team": k2._eval_binary(y_arr[~cold_mask], p_pos[~cold_mask]),
                "cold_team": k2._eval_binary(y_arr[cold_mask], p_pos[cold_mask]),
                "seen_patch": k2._eval_binary(y_arr[seen_mask], p_pos[seen_mask]),
                "unseen_patch": k2._eval_binary(y_arr[~seen_mask], p_pos[~seen_mask]),
            },
        }

    per_ll = {
        name: -(y_arr * np.log(p) + (1.0 - y_arr) * np.log(1.0 - p)) if len(y_arr) else np.zeros(0)
        for name, p in m01_preds.items()
    }
    per_br = {
        name: (p - y_arr) ** 2 if len(y_arr) else np.zeros(0)
        for name, p in m01_preds.items()
    }
    m01_paired: dict[str, Any] = {}
    for a, b in (
        ("B2_compact_cb", "B0_side"),
        ("B1_cb", "B0_side"),
        ("B1_lr", "B0_side"),
        ("B2_compact_lr", "B0_side"),
        ("B2_cb", "B0_side"),
        ("B2_compact_cb", "B1_cb"),
        ("B2_compact_cb", "B1_lr"),
        ("B2_compact_lr", "B1_lr"),
        ("B2_cb", "B1_cb"),
    ):
        m01_paired[f"{a}_minus_{b}"] = {
            "log_loss": k2.series_clustered_bootstrap(sids, per_ll[a] - per_ll[b]),
            "brier": k2.series_clustered_bootstrap(sids, per_br[a] - per_br[b]),
        }

    # Evaluate M02-v2 (Picks & Bans separately)
    m02_by_kind: dict[str, Any] = {}
    for kind in ("pick", "ban"):
        rows_k = m02_steps[kind]
        ys = [r["y"] for r in rows_k]
        sids_k = [r["series_id"] for r in rows_k]
        b0_alpha = m02_models[kind]["b0_alpha"]
        l2_mod = m02_models[kind]["l2_model"]
        cb_mod = m02_models[kind]["cb_model"]

        p_b0 = [k2.masked_popularity_probs(r["legal"], r["pop_counts"], alpha=b0_alpha) for r in rows_k]
        p_l2 = [l2_mod.predict_step_probs(r["X"]) for r in rows_k]
        p_cb = cb_mod.predict_batch([(r["X"], r["y"]) for r in rows_k]) if rows_k else []

        kind_metrics: dict[str, Any] = {}
        losses_k: dict[str, np.ndarray] = {}
        for mname, plist in (("M02_B0_pop", p_b0), ("M02_L2_cond", p_l2), ("M02_CB_rank", p_cb)):
            ev = k2.evaluate_m02_predictions(plist, ys, sids_k)
            losses_k[mname] = ev.pop("_losses")
            kind_metrics[mname] = ev

        m02_by_kind[kind] = {
            "metrics": kind_metrics,
            "paired_bootstrap_log_loss": {
                "M02_L2_minus_B0": k2.series_clustered_bootstrap(sids_k, losses_k["M02_L2_cond"] - losses_k["M02_B0_pop"]),
                "M02_CB_minus_B0": k2.series_clustered_bootstrap(sids_k, losses_k["M02_CB_rank"] - losses_k["M02_B0_pop"]),
                "M02_CB_minus_L2": k2.series_clustered_bootstrap(sids_k, losses_k["M02_CB_rank"] - losses_k["M02_L2_cond"]),
            },
        }

    blind_summary: dict[str, Any] = {"overall": Counter(), "by_side": defaultdict(Counter), "by_phase": defaultdict(Counter)}
    for r in blind_rows:
        blind_summary["overall"][r["role_status"]] += 1
        blind_summary["overall"][r["blind_status"]] += 1
        blind_summary["by_side"][r["side"]][r["role_status"]] += 1
        blind_summary["by_side"][r["side"]][r["blind_status"]] += 1
        blind_summary["by_phase"][r["phase"]][r["role_status"]] += 1
        blind_summary["by_phase"][r["phase"]][r["blind_status"]] += 1

    return _clean_nonfinite({
        "regime": regime,
        "evaluation_mode": "PROSPECTIVE_FRESH_HOLDOUT",
        "model_admission": "MODEL_NOT_ADMITTED",
        "denominators": {
            "eligible_series": len(eligible_series),
            "valid_completed_maps": len(valid_maps),
            "draft_complete_maps": int(np.sum(draft_ok_mask)),
            "warm_team_maps": int(np.sum(~cold_mask)),
            "cold_team_maps": int(np.sum(cold_mask)),
            "seen_patch_maps": int(np.sum(seen_mask)),
            "unseen_patch_maps": int(np.sum(~seen_mask)),
            "holdout_series_ingested_max": max(holdout_ingested_before_map) if holdout_ingested_before_map else 0,
            "maps_with_prior_holdout_updates": sum(1 for c in holdout_ingested_before_map if c > 0),
        },
        "m01_m04": {
            "orientation_symmetry_max_error": m01_sym_err,
            "metrics": m01_metrics,
            "paired_bootstrap": m01_paired,
        },
        "m02": {
            "pool_basis": "PATCH_POOL_MINUS_FEARLESS",
            "pool_basis_caveats": ["DISABLEMENTS_UNVERIFIED"],
            "excluded_maps": dict(m02_excluded_maps),
            "quarantined_out_of_set_actions": dict(m02_quarantined),
            "eligible_by_patch": {p: dict(c) for p, c in sorted(m02_elig_by_patch.items())},
            "picks": m02_by_kind["pick"],
            "bans": m02_by_kind["ban"],
            "p11_blind_pick_summary": {
                "overall": dict(blind_summary["overall"]),
                "by_side": {k: dict(v) for k, v in sorted(blind_summary["by_side"].items())},
                "by_phase": {k: dict(v) for k, v in sorted(blind_summary["by_phase"].items())},
            },
        },
    })


def _clean_nonfinite(obj: Any) -> Any:
    """Recursively convert NaN/Inf floats to None for strict allow_nan=False JSON."""
    if isinstance(obj, float):
        return obj if (obj == obj and abs(obj) != float("inf")) else None
    if isinstance(obj, dict):
        return {k: _clean_nonfinite(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_clean_nonfinite(v) for v in obj]
    return obj


# ---------------------------------------------------------------------------
# GRID Open Access Read-Only Network Helpers (Rate-Limited, Backoff)
# ---------------------------------------------------------------------------


def _post_graphql(url: str, query: str, api_key: str) -> tuple[int, dict[str, Any]]:
    payload_bytes = json.dumps({"query": query}).encode("utf-8")
    for attempt in range(MAX_RETRIES + 1):
        req = Request(url, data=payload_bytes, method="POST")
        req.add_header("Content-Type", "application/json")
        req.add_unredirected_header("x-api-key", api_key)
        try:
            with build_opener(NoRedirects()).open(req, timeout=15) as resp:
                status = resp.status
                body = resp.read(MAX_RESPONSE_BYTES + 1)
        except HTTPError as exc:
            code = exc.code
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            exc.close()
            if code == 429 and attempt < MAX_RETRIES:
                wait = int(retry_after) if (retry_after and retry_after.isdigit()) else min(60, 15 * (2 ** attempt))
                time.sleep(wait)
                continue
            if code in (500, 502, 503, 504) and attempt < MAX_RETRIES:
                time.sleep(min(30, 3 * (2 ** attempt)))
                continue
            raise HoldoutFetchError(
                {401: "AUTH_REJECTED", 403: "ACCESS_DENIED", 429: "RATE_LIMITED"}.get(code, "HTTP_ERROR"),
                code,
            ) from None
        except (OSError, HTTPException):
            if attempt < MAX_RETRIES:
                time.sleep(min(20, 2 * (2 ** attempt)))
                continue
            raise HoldoutFetchError("TRANSPORT_UNAVAILABLE") from None

        if len(body) > MAX_RESPONSE_BYTES:
            raise HoldoutFetchError("RESPONSE_TOO_LARGE", status)
        try:
            parsed = json.loads(body.decode("utf-8"))
        except (ValueError, UnicodeError, RecursionError):
            raise HoldoutFetchError("NON_JSON_RESPONSE", status) from None
        if not isinstance(parsed, dict):
            raise HoldoutFetchError("INVALID_RESPONSE", status)
        if parsed.get("errors"):
            raise HoldoutFetchError("GRAPHQL_ERRORS", status)
        if not isinstance(parsed.get("data"), dict):
            raise HoldoutFetchError("GRAPHQL_DATA_MISSING", status)
        return status, parsed["data"]
    raise HoldoutFetchError("RETRY_EXHAUSTED")


def fetch_central_candidates(
    api_key: str,
    starter_ids: set[str],
    embargo_floor: datetime,
    now_utc: datetime,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Deterministically fetch post-starter LoL Series IDs from Central Data."""
    window_start = max(now_utc - timedelta(days=WINDOW_DAYS), embargo_floor)
    cursor: str | None = None
    seen_cursors: set[str] = set()
    raw_candidates: list[dict[str, Any]] = []
    pages = 0
    total_edges = 0
    skipped_starter = 0
    skipped_embargo = 0
    http_statuses: Counter[str] = Counter()

    for _ in range(MAX_PAGES):
        query = f'''{{allSeries(first: {PAGE_SIZE}, after: {json.dumps(cursor)}, filter: {{
            titleId: "{LOOPFEED_SERIES_ID}", startTimeScheduled: {{
                gte: "{window_start.astimezone(UTC).isoformat()}", lte: "{now_utc.astimezone(UTC).isoformat()}" }}
            }}, orderBy: StartTimeScheduled) {{
            edges {{node {{id title {{id}} startTimeScheduled updatedAt}}}}
            pageInfo {{hasNextPage endCursor}}
        }} }}'''
        status, data = _post_graphql(CENTRAL_URL, query, api_key)
        http_statuses[str(status)] += 1
        pages += 1
        page = data["allSeries"]
        edges = page["edges"]
        info = page["pageInfo"]
        if not isinstance(edges, list) or len(edges) > PAGE_SIZE or type(info.get("hasNextPage")) is not bool:
            raise HoldoutFetchError("INVALID_CENTRAL_PAGE", status)

        for edge in edges:
            total_edges += 1
            node = edge["node"]
            sid = str(node["id"])
            if not SERIES_ID.fullmatch(sid) or str((node.get("title") or {}).get("id")) != LOOPFEED_SERIES_ID:
                raise HoldoutFetchError("INVALID_CENTRAL_NODE", status)
            sched = k2.parse_utc(node["startTimeScheduled"])
            if sid in starter_ids or sid == LOOPFEED_SERIES_ID:
                skipped_starter += 1
                continue
            if not (embargo_floor < sched <= now_utc):
                skipped_embargo += 1
                continue
            raw_candidates.append({
                "series_id": sid,
                "scheduled_start": sched.astimezone(UTC).isoformat(),
                "central_updated_at": node.get("updatedAt"),
            })
        if not info["hasNextPage"] or len(raw_candidates) >= MAX_SERIES_PROBES:
            break
        cursor = info.get("endCursor")
        if not isinstance(cursor, str) or not cursor or cursor in seen_cursors:
            raise HoldoutFetchError("INVALID_CENTRAL_CURSOR", status)
        seen_cursors.add(cursor)
        time.sleep(REQUEST_PAUSE_SECONDS)

    validated = validate_candidate_ids(raw_candidates, starter_ids, embargo_floor, now_utc)
    truncated = len(validated) > MAX_SERIES_PROBES
    capped = validated[:MAX_SERIES_PROBES]
    meta = {
        "window_start_utc": window_start.astimezone(UTC).isoformat(),
        "window_end_utc": now_utc.astimezone(UTC).isoformat(),
        "embargo_floor_utc": embargo_floor.astimezone(UTC).isoformat(),
        "pages_fetched": pages,
        "total_edges_seen": total_edges,
        "skipped_starter_or_loopfeed": skipped_starter,
        "skipped_before_embargo_floor": skipped_embargo,
        "unique_post_starter_candidates": len(validated),
        "probed_candidates_capped": len(capped),
        "capped_at_max_probes": truncated,
        "http_statuses": dict(http_statuses),
    }
    return capped, meta


def build_series_state_query(series_id: str) -> str:
    return f'''{{
      seriesState(id: "{series_id}") {{
        id valid started finished updatedAt startedAt format
        teams {{ id name score won }}
        games {{
          id sequenceNumber started finished startedAt
          titleVersion {{ name }}
          draftActions {{ sequenceNumber type drafter {{ id }} draftable {{ id name }} }}
          teams {{ id name side won players {{ id character {{ id name }} }} }}
        }}
      }}
    }}'''


def evaluate_fresh_holdout(
    *,
    api_key: str,
    frozen_dir: Path = FROZEN_DIR,
    holdout_dir: Path = HOLDOUT_DIR,
    lock_path: Path = LOCK_PATH,
    allow_overwrite: bool = False,
) -> dict[str, Any]:
    """Execute ONE single-shot prospective FRESH_HOLDOUT scoring pass."""
    os.umask(0o077)
    key = (api_key or "").strip()
    if not key:
        return {"status": "AUTH_NOT_PROVISIONED", "fresh_series_touched": 0}
    if len(key) > 1024 or not all(33 <= ord(c) <= 126 for c in key):
        return {"status": "AUTH_INVALID", "fresh_series_touched": 0}

    results_path = holdout_dir / "holdout_results.json"
    if results_path.exists() and not allow_overwrite:
        raise RuntimeError(
            "SINGLE_SHOT_GUARD: kr-grid-02-holdout/holdout_results.json already exists. "
            "Refusing to re-run prospective FRESH_HOLDOUT."
        )

    if not lock_path.is_file():
        raise RuntimeError(f"LOCK_REQUIRED_BEFORE_HOLDOUT: missing {lock_path}")
    lock_bytes = lock_path.read_bytes()
    lock_sha = sha256(lock_bytes).hexdigest()
    protocol_sha = sha256(PROTOCOL_PATH.read_bytes()).hexdigest()

    # Load and cryptographically verify frozen starter bundle BEFORE touching network
    frozen = load_frozen_bundle(frozen_dir)
    if frozen["manifest"]["protocol_sha256"] != protocol_sha:
        raise RuntimeError("PROTOCOL_SHA_MISMATCH_WITH_FROZEN_BUNDLE")
    lock_text = lock_bytes.decode("utf-8")
    if frozen["checksums_sha256"] not in lock_text or protocol_sha not in lock_text:
        raise RuntimeError("LOCK_DOC_MISSING_FROZEN_OR_PROTOCOL_HASH")

    starter_ids = set(src.schedule())
    embargo_floor = k2.parse_utc(frozen["manifest"]["starter_corpus"]["embargo_floor_utc"])
    now_utc = datetime.now(UTC)

    t0 = time.monotonic()
    candidates, central_meta = fetch_central_candidates(key, starter_ids, embargo_floor, now_utc)
    # Double-check zero overlap
    assert set(c["series_id"] for c in candidates).isdisjoint(starter_ids)

    holdout_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    raw_states: list[dict[str, Any]] = []
    parsed_series: list[dict[str, Any]] = []
    state_http_statuses: Counter[str] = Counter()
    state_fetch_errors: Counter[str] = Counter()
    series_exclusions: Counter[str] = Counter()
    map_exclusions: Counter[str] = Counter()
    release_bases: Counter[str] = Counter()

    for idx, cand in enumerate(candidates, 1):
        sid = cand["series_id"]
        query = build_series_state_query(sid)
        try:
            st_code, data = _post_graphql(SERIES_STATE_URL, query, key)
            state_http_statuses[str(st_code)] += 1
            state_obj = data.get("seriesState")
        except HoldoutFetchError as err:
            if err.http_status is not None:
                state_http_statuses[str(err.http_status)] += 1
            state_fetch_errors[err.code] += 1
            series_exclusions[f"FETCH_{err.code}"] += 1
            raw_states.append({"candidate": cand, "fetch_error": err.code, "seriesState": None})
            if err.code == "AUTH_REJECTED":
                raise
            time.sleep(REQUEST_PAUSE_SECONDS)
            continue

        raw_states.append({"candidate": cand, "fetch_error": None, "seriesState": state_obj})
        parsed = parse_series_state_to_records(cand, state_obj)
        parsed_series.append(parsed)
        if not parsed["eligible"]:
            series_exclusions[parsed["exclusion_reason"]] += 1
        else:
            release_bases[parsed["release_basis"]] += 1
        for k_ex, v_ex in parsed.get("map_exclusions", {}).items():
            map_exclusions[k_ex] += v_ex
        if idx % 20 == 0 or idx == len(candidates):
            print(f"[holdout] fetched {idx}/{len(candidates)} candidate Series State payloads", file=sys.stderr, flush=True)
        time.sleep(REQUEST_PAUSE_SECONDS)

    # Fetch official Riot Data Dragon historical patch rosters for unique holdout patches (no GRID data sent)
    holdout_patches = {
        m["patch"]
        for s in parsed_series
        if s["eligible"]
        for m in s["maps"]
        if m["outcome_valid"] and m["patch"]
    }
    rosters, roster_prov = k2.fetch_ddragon_rosters(holdout_patches, cache_dir=HOLDOUT_ROSTER_CACHE)

    # Score BOTH pre-declared regimes in ONE single-shot pass (zero tuning/refitting)
    primary_res = score_holdout_regime(parsed_series, frozen, rosters, regime="WALK_FORWARD_24H_EMBARGO")
    sensitivity_res = score_holdout_regime(parsed_series, frozen, rosters, regime="STATIC_STARTER_STATE")

    eligible_series = [s for s in parsed_series if s["eligible"]]
    all_raw_maps = [m for s in parsed_series for m in s["maps"]]
    valid_maps = [m for s in eligible_series for m in s["maps"] if m["outcome_valid"]]
    draft_maps = [m for m in valid_maps if m["draft_complete"]]
    sched_dates = sorted(s["scheduled_start"] for s in eligible_series)

    rss_unit = 1 if sys.platform == "darwin" else 1024
    peak_rss_mib = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * rss_unit / 2**20, 1)

    funnel = {
        "central_data": central_meta,
        "series_state_probes": len(candidates),
        "series_state_http_statuses": dict(state_http_statuses),
        "series_state_fetch_errors": dict(state_fetch_errors),
        "series_state_readable": sum(1 for r in raw_states if r["seriesState"] is not None),
        "eligible_finished_series": len(eligible_series),
        "series_exclusions": dict(series_exclusions),
        "release_timestamp_bases": dict(release_bases),
        "total_games_in_finished_series": len(all_raw_maps),
        "valid_completed_maps": len(valid_maps),
        "draft_complete_maps": len(draft_maps),
        "map_exclusions": dict(map_exclusions),
        "starter_overlap_count": 0,
        "eligible_scheduled_min_utc": sched_dates[0] if sched_dates else None,
        "eligible_scheduled_max_utc": sched_dates[-1] if sched_dates else None,
        "observed_patches": sorted(holdout_patches),
        "ddragon_rosters": roster_prov,
    }

    summary = {
        "protocol": "KR-GRID-02",
        "evaluation_regime": "PROSPECTIVE_FRESH_HOLDOUT",
        "model_admission": "MODEL_NOT_ADMITTED",
        "custody": {
            "local_kairon_rift_prior_reads": 0,
            "prior_external_opening_history": "UNVERIFIED_EXTERNAL",
        },
        "pre_lock_hashes": {
            "protocol_sha256": protocol_sha,
            "frozen_checksums_sha256": frozen["checksums_sha256"],
            "holdout_lock_sha256": lock_sha,
        },
        "executed_at_utc": now_utc.isoformat(),
        "runtime_seconds": round(time.monotonic() - t0, 1),
        "peak_rss_mib": peak_rss_mib,
        "eligibility_funnel": funnel,
        "primary_walk_forward_24h": primary_res,
        "sensitivity_static_starter": sensitivity_res,
        "m06_m07_v2": {
            "status": "FILE_DOWNLOAD_BLOCKED / NOT_EVALUATED_ON_FRESH_HOLDOUT",
            "reason": "Part A confirmed GRID File Download API returns HTTP 403 ACCESS_DENIED; WF-088 prohibits downloading archives.",
        },
    }

    # Save private raw responses + parsed records + aggregate summary strictly outside Git (0o700)
    (holdout_dir / "raw_series_states.json").write_bytes(k2.canonical_bytes(raw_states) + b"\n")
    (holdout_dir / "parsed_holdout_series.json").write_bytes(k2.canonical_bytes(parsed_series) + b"\n")
    results_path.write_bytes(k2.canonical_bytes(summary) + b"\n")
    _, holdout_checksums_sha = _write_dir_checksums(holdout_dir)

    return {
        "status": "HOLDOUT_COMPLETED",
        "holdout_dir": str(holdout_dir),
        "holdout_checksums_sha256": holdout_checksums_sha,
        "summary": summary,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--freeze", action="store_true", help="Part C: fit & freeze starter models/state (0 GRID requests)")
    group.add_argument("--evaluate-holdout", action="store_true", help="Part D: single-shot prospective FRESH_HOLDOUT")
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    parser.add_argument("--allow-overwrite", action="store_true")
    args = parser.parse_args()

    if args.freeze:
        out = freeze_starter_bundle(workers=args.workers)
        print(json.dumps(out, sort_keys=True, indent=2))
    else:
        api_key = os.environ.get(OPEN_ACCESS_KEY_ENV, "")
        out = evaluate_fresh_holdout(api_key=api_key, allow_overwrite=args.allow_overwrite)
        # Emit aggregate-only stdout (never raw series/player IDs or credentials)
        if out.get("status") == "HOLDOUT_COMPLETED":
            print(json.dumps({
                "status": out["status"],
                "holdout_checksums_sha256": out["holdout_checksums_sha256"],
                "pre_lock_hashes": out["summary"]["pre_lock_hashes"],
                "eligibility_funnel": out["summary"]["eligibility_funnel"],
                "runtime_seconds": out["summary"]["runtime_seconds"],
                "peak_rss_mib": out["summary"]["peak_rss_mib"],
            }, sort_keys=True, indent=2))
        else:
            print(json.dumps(out, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
