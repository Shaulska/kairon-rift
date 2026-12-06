"""KR-GRID-02 EXPLORATORY_DEV runner (M01-v2/M04, M02-v2, M06/M07-v2) on 745 pinned archives.

All 745-corpus outputs are strictly EXPLORATORY_DEV (non-confirmatory because kr-grid-01-v1
late split was previously opened). The 60 fresh Series State LoL series remain 100% SEALED
for separately authorized WF-087. MODEL_NOT_ADMITTED remains enforced.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha1, sha256
import heapq
from io import BufferedReader, BytesIO
import json
import math
import os
from pathlib import Path
import resource
import sys
import time
import random
from typing import Any

try:
    import numpy as np
    from scipy.optimize import minimize, minimize_scalar
    from scipy.special import expit, logsumexp
    from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
    HAS_ML_STACK = True
except ImportError:
    np = None  # type: ignore[assignment]
    minimize = minimize_scalar = expit = logsumexp = None  # type: ignore[assignment]
    brier_score_loss = log_loss = roc_auc_score = None  # type: ignore[assignment]
    HAS_ML_STACK = False
import zstandard

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import stage01_grid_extract as src
from scripts.process_grid_corpus import pinned_catalog
from scripts.stage01_delivery import Deliveries
from rift_oracle.adapters.grid.envelopes import ReaderLimits
from rift_oracle.adapters.grid.hygiene import RosterIdentity, stable_id
from rift_oracle.adapters.grid.macro_extract import MacroExtractor
from rift_oracle.adapters.grid.roles import (
    EMBARGO,
    ROLES,
    RoleCollector,
    RoleObservation,
    build_priors,
    label_team,
    resolve_flex,
)
from rift_oracle.adapters.riot_static import JSON_LIMIT, official_get

EXP_DIR = src.PREFLIGHT / "kr-grid-02-exp"
ROSTER_CACHE = EXP_DIR / "ddragon-rosters"
SEED = 20261206
N_BOOT = 2000
SPLITS = ("train", "tune", "cal", "late_dev")
DDRAGON_VERSIONS_PATH = "/api/versions.json"


def canonical_bytes(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def split_of(scheduled_start: str) -> str:
    ts = src.timestamp(scheduled_start)
    idx = sum(ts >= src.timestamp(edge + "T00:00:00Z") for edge in src.EDGES)
    return SPLITS[idx]


def parse_utc(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("Timezone-aware ISO timestamp required")
    return dt.astimezone(UTC)


# ---------------------------------------------------------------------------
# Official Riot Data Dragon historical patch roster caching (read-only static)
# ---------------------------------------------------------------------------


def resolve_ddragon_build(patch: str, versions: list[str]) -> str | None:
    """Resolve a catalog patch like '15.6' to an official Data Dragon version like '15.6.1'."""
    parts = [p for p in patch.strip().split(".") if p]
    if len(parts) < 2:
        return None
    prefix = f"{parts[0]}.{parts[1]}."
    exact = f"{parts[0]}.{parts[1]}.1"
    if exact in versions:
        return exact
    matches = [v for v in versions if v.startswith(prefix)]
    return matches[0] if matches else None


def fetch_ddragon_rosters(patches: set[str], cache_dir: Path = ROSTER_CACHE) -> tuple[dict[str, set[str]], dict[str, dict[str, Any]]]:
    """Fetch and cache official Data Dragon champion.json rosters per historical patch."""
    cache_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    versions_path = cache_dir / "versions.json"
    if versions_path.exists():
        raw_versions = versions_path.read_bytes()
    else:
        raw_versions = official_get(DDRAGON_VERSIONS_PATH, JSON_LIMIT)
        versions_path.write_bytes(raw_versions)
    versions = json.loads(raw_versions.decode("utf-8"))
    if not isinstance(versions, list):
        raise ValueError("INVALID_DDRAGON_VERSIONS")

    rosters: dict[str, set[str]] = {}
    provenance: dict[str, dict[str, Any]] = {}
    for patch in sorted(p for p in patches if p):
        build = resolve_ddragon_build(patch, versions)
        if build is None:
            provenance[patch] = {"build": None, "status": "UNMAPPED_PATCH", "champion_count": 0, "sha256": None}
            continue
        target = cache_dir / f"champion_{build}.json"
        if target.exists():
            raw = target.read_bytes()
        else:
            path = f"/cdn/{build}/data/en_US/champion.json"
            raw = official_get(path, JSON_LIMIT)
            target.write_bytes(raw)
        payload = json.loads(raw.decode("utf-8"))
        data = payload.get("data") or {}
        names = {str(row["name"]).strip() for row in data.values() if isinstance(row, dict) and row.get("name")}
        rosters[patch] = names
        provenance[patch] = {
            "build": build,
            "status": "CACHED_OFFICIAL_DDRAGON",
            "champion_count": len(names),
            "sha256": sha256(raw).hexdigest(),
        }
    return rosters, provenance


# ---------------------------------------------------------------------------
# Pure, unit-testable domain helpers (used by tests/adapters/test_kr_grid_02.py)
# ---------------------------------------------------------------------------


def build_legal_pool(
    patch_roster: set[str],
    prior_series_picks: set[str],
    prior_map_actions: set[str],
) -> list[str]:
    """Construct PATCH_POOL_MINUS_FEARLESS legal set C_i for one draft step."""
    return sorted(patch_roster - prior_series_picks - prior_map_actions)


def check_action_in_pool(action: str, legal_pool: list[str] | set[str]) -> bool:
    """Verify whether observed action is in C_i; never expands C_i."""
    return action in legal_pool


def draft_phase(turn: int, kind: str) -> str:
    if kind == "ban":
        return "BAN_1" if turn <= 6 else "BAN_2"
    if turn == 7:
        return "PICK_B1"
    if turn in (8, 9):
        return "PICK_R1_R2"
    if turn in (10, 11):
        return "PICK_B2_B3"
    if turn == 12:
        return "PICK_R3"
    if turn == 17:
        return "PICK_R4"
    if turn in (18, 19):
        return "PICK_B4_B5"
    return "PICK_R5"


def expected_calibration_error(y_true: np.ndarray, probs: np.ndarray, n_bins: int = 10) -> float:
    if len(y_true) == 0:
        return float("nan")
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true)
    for lo, hi in zip(edges[:-1], edges[1:]):
        mask = (probs >= lo) & (probs <= hi if hi == 1.0 else probs < hi)
        if np.any(mask):
            ece += (np.sum(mask) / n) * abs(float(np.mean(y_true[mask])) - float(np.mean(probs[mask])))
    return float(ece)


def series_clustered_bootstrap(
    series_ids: list[str],
    diffs: np.ndarray,
    *,
    n_boot: int = N_BOOT,
    seed: int = SEED,
) -> dict[str, float]:
    """Paired whole-series clustered bootstrap over per-observation metric differences."""
    by_series: dict[str, list[float]] = defaultdict(list)
    for sid, d in zip(series_ids, diffs):
        by_series[sid].append(float(d))
    groups = [np.asarray(v, dtype=np.float64) for v in by_series.values()]
    n_series = len(groups)
    if n_series == 0:
        return {"mean": float("nan"), "ci_low": float("nan"), "ci_high": float("nan"), "n_series": 0}
    sums = np.array([g.sum() for g in groups], dtype=np.float64)
    counts = np.array([len(g) for g in groups], dtype=np.float64)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n_series, size=(n_boot, n_series))
    boot_means = sums[idx].sum(axis=1) / counts[idx].sum(axis=1)
    return {
        "mean": float(np.mean(diffs)),
        "ci_low": float(np.percentile(boot_means, 2.5)),
        "ci_high": float(np.percentile(boot_means, 97.5)),
        "n_series": n_series,
    }


def wilson_ci(successes: int, total: int, z: float = 1.959963984540054) -> tuple[float | None, float | None]:
    if total <= 0:
        return None, None
    p = successes / total
    denom = 1.0 + z * z / total
    center = (p + z * z / (2.0 * total)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * total)) / total)) / denom
    return max(0.0, center - half), min(1.0, center + half)


@dataclass
class ReleasedSeries:
    series_id: str
    released_at: datetime
    maps: list[dict[str, Any]]


class PrequentialState:
    """Strictly +24h embargoed walk-forward state for M01/M04 and M02.

    Series enter state only once released_at + EMBARGO < as_of.
    """

    def __init__(self, *, elo_k: float = 24.0, elo_scale: float = 400.0, wr_prior: float = 6.0):
        self.elo_k = float(elo_k)
        self.elo_scale = float(elo_scale)
        self.wr_prior = float(wr_prior)
        self.elo: dict[str, float] = defaultdict(lambda: 1500.0)
        self.team_wins: Counter[str] = Counter()
        self.team_maps: Counter[str] = Counter()
        self.champ_wins: Counter[str] = Counter()
        self.champ_maps: Counter[str] = Counter()
        self.role_history: list[RoleObservation] = []
        # Action counters by kind ("pick" / "ban")
        self.global_actions: dict[str, Counter[str]] = {"pick": Counter(), "ban": Counter()}
        self.global_total: dict[str, int] = {"pick": 0, "ban": 0}
        self.patch_actions: dict[str, dict[str, Counter[str]]] = {"pick": defaultdict(Counter), "ban": defaultdict(Counter)}
        self.patch_total: dict[str, Counter[str]] = {"pick": Counter(), "ban": Counter()}
        self.team_actions: dict[str, dict[str, Counter[str]]] = {"pick": defaultdict(Counter), "ban": defaultdict(Counter)}
        self.team_total: dict[str, Counter[str]] = {"pick": Counter(), "ban": Counter()}
        self.side_actions: dict[str, dict[str, Counter[str]]] = {"pick": defaultdict(Counter), "ban": defaultdict(Counter)}
        self.side_total: dict[str, Counter[str]] = {"pick": Counter(), "ban": Counter()}
        self.phase_actions: dict[str, dict[str, Counter[str]]] = {"pick": defaultdict(Counter), "ban": defaultdict(Counter)}
        self.phase_total: dict[str, Counter[str]] = {"pick": Counter(), "ban": Counter()}
        self.recent_events: dict[str, list[tuple[datetime, str]]] = {"pick": [], "ban": []}
        self.seen_patches: set[str] = set()
        self._pending: list[ReleasedSeries] = []
        self._cursor: int = 0
        self._prior_cache_key: tuple[int, datetime] | None = None
        self._prior_cache_val: dict[str, Any] | None = None

    def register_series(self, series_list: list[ReleasedSeries]) -> None:
        self._pending = sorted(series_list, key=lambda s: (s.released_at, s.series_id))
        self._cursor = 0

    def advance_to(self, as_of: datetime) -> None:
        cutoff = as_of - EMBARGO
        while self._cursor < len(self._pending) and self._pending[self._cursor].released_at < cutoff:
            self._ingest_series(self._pending[self._cursor])
            self._cursor += 1
            self._prior_cache_key = None

    def _ingest_series(self, series: ReleasedSeries) -> None:
        for m in series.maps:
            if m.get("patch"):
                self.seen_patches.add(m["patch"])
            if m.get("outcome_valid"):
                tb, tr = m["team_blue"], m["team_red"]
                y_blue = 1.0 if m["winner_team_id"] == tb else 0.0
                rb, rr = self.elo[tb], self.elo[tr]
                exp_b = 1.0 / (1.0 + 10.0 ** ((rr - rb) / self.elo_scale))
                delta = self.elo_k * (y_blue - exp_b)
                self.elo[tb] = rb + delta
                self.elo[tr] = rr - delta
                self.team_maps[tb] += 1
                self.team_maps[tr] += 1
                if y_blue == 1.0:
                    self.team_wins[tb] += 1
                else:
                    self.team_wins[tr] += 1
                for c in m.get("blue_picks", ()):
                    self.champ_maps[c] += 1
                    if y_blue == 1.0:
                        self.champ_wins[c] += 1
                for c in m.get("red_picks", ()):
                    self.champ_maps[c] += 1
                    if y_blue == 0.0:
                        self.champ_wins[c] += 1
            for obs in m.get("role_observations", ()):
                self.role_history.append(
                    RoleObservation(obs["player_id"], obs["champion_name"], obs["role"], series.released_at)
                )
            if m.get("draft_complete"):
                patch = m.get("patch") or ""
                for step in m.get("draft_actions", ()):
                    kind = step["type"]
                    champ = step["champion_name"]
                    tid = step["team_id"]
                    side = step["side"]
                    phase = draft_phase(step["turn"], kind)
                    self.global_actions[kind][champ] += 1
                    self.global_total[kind] += 1
                    if patch:
                        self.patch_actions[kind][patch][champ] += 1
                        self.patch_total[kind][patch] += 1
                    self.team_actions[kind][tid][champ] += 1
                    self.team_total[kind][tid] += 1
                    self.side_actions[kind][side][champ] += 1
                    self.side_total[kind][side] += 1
                    self.phase_actions[kind][phase][champ] += 1
                    self.phase_total[kind][phase] += 1
                    self.recent_events[kind].append((series.released_at, champ))

    def role_priors(self, as_of: datetime) -> dict[str, Any]:
        key = (self._cursor, as_of)
        if self._prior_cache_key != key:
            self._prior_cache_val = build_priors(self.role_history, as_of)
            self._prior_cache_key = key
        return self._prior_cache_val

    def smoothed_wr(self, team_id: str) -> float:
        return (self.team_wins[team_id] + 0.5 * self.wr_prior) / (self.team_maps[team_id] + self.wr_prior)

    def smoothed_champ_wr(self, champ: str, prior: float = 10.0) -> float:
        return (self.champ_wins[champ] + 0.5 * prior) / (self.champ_maps[champ] + prior)

    def recent_counts(self, kind: str, as_of: datetime, days: int = 30) -> tuple[Counter[str], int]:
        lo = as_of - timedelta(days=days)
        hi = as_of - EMBARGO
        c: Counter[str] = Counter()
        tot = 0
        for dt, champ in self.recent_events[kind]:
            if lo <= dt < hi:
                c[champ] += 1
                tot += 1
        return c, tot


# ---------------------------------------------------------------------------
# M01-v2 / M04: Strict antisymmetric features & orientation-invariant models
# ---------------------------------------------------------------------------


def antisymmetric_features_b0(side_a_is_blue: bool) -> np.ndarray:
    return np.array([1.0 if side_a_is_blue else -1.0], dtype=np.float64)


def antisymmetric_features_b1(
    state: PrequentialState,
    team_a: str,
    team_b: str,
    side_a_is_blue: bool,
) -> np.ndarray:
    s = 1.0 if side_a_is_blue else -1.0
    elo_diff = (state.elo[team_a] - state.elo[team_b]) / state.elo_scale
    wr_diff = state.smoothed_wr(team_a) - state.smoothed_wr(team_b)
    exp_diff = math.log1p(state.team_maps[team_a]) - math.log1p(state.team_maps[team_b])
    return np.array([s, elo_diff, wr_diff, exp_diff], dtype=np.float64)


def antisymmetric_features_b2_compact(
    state: PrequentialState,
    team_a: str,
    team_b: str,
    side_a_is_blue: bool,
    picks_a: list[str],
    picks_b: list[str],
    flex_a: Any,
    flex_b: Any,
    fearless_used_count: int,
) -> np.ndarray:
    """Compact 9-dim B2 features: B1 (4) + 5 dense draft/role/Fearless features (no sparse champion one-hots)."""
    base = antisymmetric_features_b1(state, team_a, team_b, side_a_is_blue)
    s = 1.0 if side_a_is_blue else -1.0
    entropy_diff = float(flex_a.entropy_bits) - float(flex_b.entropy_bits)
    unassigned_diff = float(flex_a.unassigned_mass) - float(flex_b.unassigned_mass)
    resolved_a = 1.0 if flex_a.status == "RESOLVED" else 0.0
    resolved_b = 1.0 if flex_b.status == "RESOLVED" else 0.0
    resolved_diff = resolved_a - resolved_b
    champ_wr_a = float(np.mean([state.smoothed_champ_wr(c) for c in picks_a])) if picks_a else 0.5
    champ_wr_b = float(np.mean([state.smoothed_champ_wr(c) for c in picks_b])) if picks_b else 0.5
    champ_wr_diff = champ_wr_a - champ_wr_b
    fearless_side = s * math.log1p(max(0, fearless_used_count))
    extra = np.array([entropy_diff, unassigned_diff, resolved_diff, champ_wr_diff, fearless_side], dtype=np.float64)
    return np.concatenate([base, extra])


def antisymmetric_features_b2(
    state: PrequentialState,
    team_a: str,
    team_b: str,
    side_a_is_blue: bool,
    picks_a: list[str],
    picks_b: list[str],
    bans_a: list[str],
    bans_b: list[str],
    flex_a: Any,
    flex_b: Any,
    fearless_used_count: int,
    champ_index: dict[str, int],
) -> np.ndarray:
    compact = antisymmetric_features_b2_compact(
        state, team_a, team_b, side_a_is_blue, picks_a, picks_b, flex_a, flex_b, fearless_used_count
    )
    v = len(champ_index)
    pick_vec = np.zeros(v, dtype=np.float64)
    ban_vec = np.zeros(v, dtype=np.float64)
    for c in picks_a:
        if c in champ_index:
            pick_vec[champ_index[c]] += 1.0
    for c in picks_b:
        if c in champ_index:
            pick_vec[champ_index[c]] -= 1.0
    for c in bans_a:
        if c in champ_index:
            ban_vec[champ_index[c]] += 1.0
    for c in bans_b:
        if c in champ_index:
            ban_vec[champ_index[c]] -= 1.0
    return np.concatenate([compact, pick_vec, ban_vec])


class SymmetricLogistic:
    """Intercept-free L2 logistic regression: guarantees P(A>B) + P(B>A) == 1.0 identically."""

    def __init__(self, l2: float = 1.0):
        self.l2 = float(l2)
        self.weights: np.ndarray | None = None

    def fit(self, X: np.ndarray, y: np.ndarray) -> "SymmetricLogistic":
        n, d = X.shape
        y = y.astype(np.float64)

        def loss_and_grad(w: np.ndarray) -> tuple[float, np.ndarray]:
            z = X @ w
            # Stable log(1 + exp(z)) - y*z
            loss = float(np.mean(np.logaddexp(0.0, z) - y * z) + 0.5 * (self.l2 / max(n, 1)) * np.dot(w, w))
            p = expit(z)
            grad = (X.T @ (p - y)) / max(n, 1) + (self.l2 / max(n, 1)) * w
            return loss, grad

        res = minimize(loss_and_grad, np.zeros(d, dtype=np.float64), jac=True, method="L-BFGS-B")
        self.weights = res.x.copy()
        return self

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        assert self.weights is not None
        return np.clip(expit(X @ self.weights), 1e-12, 1.0 - 1e-12)


class SymmetricCatBoost:
    """Antisymmetric CatBoost CPU classifier: mirrored training + pair-averaged scoring."""

    def __init__(self, *, depth: int = 4, l2_leaf_reg: float = 10.0, iterations: int = 250, lr: float = 0.05):
        self.depth = depth
        self.l2_leaf_reg = l2_leaf_reg
        self.iterations = iterations
        self.lr = lr
        self.model: Any = None

    def fit(self, X: np.ndarray, y: np.ndarray) -> "SymmetricCatBoost":
        from catboost import CatBoostClassifier

        X_aug = np.vstack([X, -X])
        y_aug = np.concatenate([y, 1.0 - y])
        self.model = CatBoostClassifier(
            loss_function="Logloss",
            iterations=self.iterations,
            depth=self.depth,
            l2_leaf_reg=self.l2_leaf_reg,
            learning_rate=self.lr,
            random_seed=SEED,
            thread_count=4,
            allow_writing_files=False,
            verbose=False,
        )
        self.model.fit(X_aug, y_aug)
        return self

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        assert self.model is not None
        p_pos = self.model.predict_proba(X)[:, 1]
        p_neg = self.model.predict_proba(-X)[:, 1]
        return np.clip(0.5 * (p_pos + (1.0 - p_neg)), 1e-12, 1.0 - 1e-12)


class SymmetricCalibrator:
    """Intercept-free temperature scaling preserving P(A>B) + P(B>A) == 1.0."""

    def __init__(self) -> None:
        self.scale: float = 1.0

    @staticmethod
    def _logit(p: np.ndarray) -> np.ndarray:
        clipped = np.clip(p, 1e-9, 1.0 - 1e-9)
        return np.log(clipped / (1.0 - clipped))

    def fit(self, raw_probs: np.ndarray, y: np.ndarray) -> "SymmetricCalibrator":
        logits = self._logit(raw_probs)
        y = y.astype(np.float64)

        def obj(a: np.ndarray) -> float:
            z = a[0] * logits
            return float(np.mean(np.logaddexp(0.0, z) - y * z))

        res = minimize(obj, np.array([1.0]), bounds=[(0.05, 5.0)], method="L-BFGS-B")
        self.scale = float(res.x[0])
        return self

    def transform(self, raw_probs: np.ndarray) -> np.ndarray:
        return np.clip(expit(self.scale * self._logit(raw_probs)), 1e-12, 1.0 - 1e-12)


# ---------------------------------------------------------------------------
# M02-v2: Conditional choice models strictly normalized over C_i
# ---------------------------------------------------------------------------


def masked_popularity_probs(
    legal_pool: list[str],
    global_counts: Counter[str],
    alpha: float = 10.0,
) -> np.ndarray:
    k = len(legal_pool)
    if k == 0:
        return np.array([], dtype=np.float64)
    counts = np.array([global_counts.get(c, 0) for c in legal_pool], dtype=np.float64)
    probs = (counts + alpha / k) / (counts.sum() + alpha)
    return probs / probs.sum()


def role_need_scores(
    legal_pool: list[str],
    team_picks_so_far: list[str],
    priors: dict[str, Any],
) -> np.ndarray:
    """Point-in-time role fit score for each legal champion given team's current pick prefix."""
    k = len(legal_pool)
    if k == 0:
        return np.array([], dtype=np.float64)
    filled = {r: 0.0 for r in ROLES}
    if team_picks_so_far:
        flex = resolve_flex([(None, c) for c in team_picks_so_far], priors)
        for m in flex.marginals:
            for r, prob in m.items():
                filled[r] = min(1.0, filled[r] + prob)
    unfilled = {r: max(0.0, 1.0 - filled[r]) for r in ROLES}
    champ_priors = priors["champion"]
    scores = np.zeros(k, dtype=np.float64)
    for i, champ in enumerate(legal_pool):
        tab = champ_priors.get(champ)
        if not tab:
            scores[i] = 0.2
            continue
        tot = sum(tab.values()) + 0.5 * len(tab)
        scores[i] = sum(unfilled[r] * ((tab[r] + 0.5) / tot) for r in tab)
    return np.log(np.clip(scores, 1e-4, 1.0))


def build_m02_step_matrix(
    legal_pool: list[str],
    *,
    kind: str,
    patch: str,
    acting_team: str,
    opponent_team: str,
    side: str,
    phase: str,
    as_of: datetime,
    state: PrequentialState,
    acting_picks_so_far: list[str],
    opponent_picks_so_far: list[str],
    recent_counts_pair: tuple[Counter[str], int],
) -> np.ndarray:
    """Build (|C_i|, 10) candidate feature matrix using strictly +24h embargoed state."""
    k = len(legal_pool)
    mat = np.zeros((k, 10), dtype=np.float64)
    if k == 0:
        return mat
    g_cnt = state.global_actions[kind]
    g_tot = state.global_total[kind]
    p_cnt = state.patch_actions[kind].get(patch, {})
    p_tot = state.patch_total[kind].get(patch, 0)
    r_cnt, r_tot = recent_counts_pair
    t_cnt = state.team_actions[kind].get(acting_team, {})
    t_tot = state.team_total[kind].get(acting_team, 0)
    opp_pick_cnt = state.team_actions["pick"].get(opponent_team, {})
    opp_pick_tot = state.team_total["pick"].get(opponent_team, 0)
    s_cnt = state.side_actions[kind].get(side, {})
    s_tot = state.side_total[kind].get(side, 0)
    ph_cnt = state.phase_actions[kind].get(phase, {})
    ph_tot = state.phase_total[kind].get(phase, 0)
    priors = state.role_priors(as_of)
    target_picks = acting_picks_so_far if kind == "pick" else opponent_picks_so_far
    r_need = role_need_scores(legal_pool, target_picks, priors)
    for i, c in enumerate(legal_pool):
        mat[i, 0] = math.log((g_cnt.get(c, 0) + 0.5) / (g_tot + 0.5 * k))
        mat[i, 1] = math.log((p_cnt.get(c, 0) + 0.5) / (p_tot + 0.5 * k))
        mat[i, 2] = math.log((r_cnt.get(c, 0) + 0.5) / (r_tot + 0.5 * k))
        mat[i, 3] = math.log((t_cnt.get(c, 0) + 0.25) / (t_tot + 0.25 * k))
        mat[i, 4] = math.log((opp_pick_cnt.get(c, 0) + 0.25) / (opp_pick_tot + 0.25 * k))
        mat[i, 5] = math.log((s_cnt.get(c, 0) + 0.5) / (s_tot + 0.5 * k))
        mat[i, 6] = math.log((ph_cnt.get(c, 0) + 0.5) / (ph_tot + 0.5 * k))
        mat[i, 7] = r_need[i]
        mat[i, 8] = 1.0 if (t_cnt.get(c, 0) > 0 if kind == "pick" else opp_pick_cnt.get(c, 0) > 0) else 0.0
        mat[i, 9] = 1.0 if g_cnt.get(c, 0) > 0 else 0.0
    return mat


class ConditionalLogitM02:
    """SciPy L2 conditional multinomial choice model normalized strictly over C_i."""

    def __init__(self, l2: float = 1.0):
        self.l2 = float(l2)
        self.weights: np.ndarray | None = None

    def fit(self, steps: list[tuple[np.ndarray, int]]) -> "ConditionalLogitM02":
        if not steps:
            raise ValueError("EMPTY_M02_TRAIN_SET")
        d = steps[0][0].shape[1]
        n = len(steps)
        # Concatenate once for fast vectorized loss & gradient via segment offsets.
        X_all = np.vstack([x for x, _ in steps])
        offsets = np.cumsum([0] + [len(x) for x, _ in steps])
        y_abs = np.array([offsets[i] + idx for i, (_, idx) in enumerate(steps)], dtype=np.int64)
        X_pos = X_all[y_abs]

        def loss_and_grad(w: np.ndarray) -> tuple[float, np.ndarray]:
            scores = X_all @ w
            total_loss = 0.0
            grad = np.zeros(d, dtype=np.float64)
            # Vectorized per-step softmax over variable C_i sizes.
            for i in range(n):
                lo, hi = offsets[i], offsets[i + 1]
                seg = scores[lo:hi]
                lse = float(logsumexp(seg))
                total_loss += lse - scores[y_abs[i]]
                probs = np.exp(seg - lse)
                grad += probs @ X_all[lo:hi] - X_pos[i]
            loss = (total_loss / n) + 0.5 * (self.l2 / n) * float(np.dot(w, w))
            grad = (grad / n) + (self.l2 / n) * w
            return loss, grad

        res = minimize(loss_and_grad, np.zeros(d, dtype=np.float64), jac=True, method="L-BFGS-B")
        self.weights = res.x.copy()
        return self

    def predict_step_probs(self, X_step: np.ndarray) -> np.ndarray:
        assert self.weights is not None
        scores = X_step @ self.weights
        lse = float(logsumexp(scores))
        probs = np.exp(scores - lse)
        return probs / probs.sum()


class MaskedCatBoostM02:
    """Nonlinear candidate ranker (CatBoost QuerySoftMax) normalized strictly over C_i."""

    def __init__(self, *, depth: int = 4, l2_leaf_reg: float = 10.0, iterations: int = 180, lr: float = 0.08):
        self.depth = depth
        self.l2_leaf_reg = l2_leaf_reg
        self.iterations = iterations
        self.lr = lr
        self.model: Any = None
        self.temp: float = 1.0

    @staticmethod
    def _pack(steps: list[tuple[np.ndarray, int]]):
        from catboost import Pool

        X_all = np.vstack([x for x, _ in steps]).astype(np.float32)
        y_all = np.zeros(len(X_all), dtype=np.float32)
        groups = np.empty(len(X_all), dtype=np.int32)
        pos = 0
        for gid, (x, target_idx) in enumerate(steps):
            m = len(x)
            groups[pos:pos + m] = gid
            y_all[pos + target_idx] = 1.0
            pos += m
        return Pool(data=X_all, label=y_all, group_id=groups)

    def fit(self, train_steps: list[tuple[np.ndarray, int]], eval_steps: list[tuple[np.ndarray, int]] | None = None) -> "MaskedCatBoostM02":
        from catboost import CatBoostRanker

        train_pool = self._pack(train_steps)
        eval_pool = self._pack(eval_steps) if eval_steps else None
        self.model = CatBoostRanker(
            loss_function="QuerySoftMax",
            iterations=self.iterations,
            depth=self.depth,
            l2_leaf_reg=self.l2_leaf_reg,
            learning_rate=self.lr,
            random_seed=SEED,
            thread_count=4,
            allow_writing_files=False,
            verbose=False,
        )
        self.model.fit(train_pool, eval_set=eval_pool, use_best_model=bool(eval_pool))
        self.temp = 1.0
        return self

    def _raw_segments(self, steps: list[tuple[np.ndarray, int]]) -> list[np.ndarray]:
        assert self.model is not None
        if not steps:
            return []
        X_all = np.vstack([x for x, _ in steps]).astype(np.float32)
        scores = self.model.predict(X_all).astype(np.float64)
        segs: list[np.ndarray] = []
        pos = 0
        for x, _ in steps:
            m = len(x)
            segs.append(scores[pos:pos + m])
            pos += m
        return segs

    def calibrate_temperature(self, cal_steps: list[tuple[np.ndarray, int]]) -> "MaskedCatBoostM02":
        if not cal_steps:
            return self
        segs = self._raw_segments(cal_steps)
        ys = [y for _, y in cal_steps]

        def nll(temp: float) -> float:
            total = 0.0
            for seg, y in zip(segs, ys):
                scaled = temp * seg
                total += float(logsumexp(scaled)) - float(scaled[y])
            return total / len(ys)

        res = minimize_scalar(nll, bounds=(0.1, 30.0), method="bounded")
        self.temp = float(res.x) if res.success else 1.0
        return self

    def predict_batch(self, steps: list[tuple[np.ndarray, int]]) -> list[np.ndarray]:
        out: list[np.ndarray] = []
        for seg in self._raw_segments(steps):
            scaled = self.temp * seg
            lse = float(logsumexp(scaled))
            p = np.exp(scaled - lse)
            out.append(p / p.sum())
        return out


def evaluate_m02_predictions(
    probs_list: list[np.ndarray],
    targets: list[int],
    series_ids: list[str],
) -> dict[str, Any]:
    losses = np.zeros(len(targets), dtype=np.float64)
    rec5 = np.zeros(len(targets), dtype=np.float64)
    rec10 = np.zeros(len(targets), dtype=np.float64)
    mrr = np.zeros(len(targets), dtype=np.float64)
    other5 = np.zeros(len(targets), dtype=np.float64)
    other10 = np.zeros(len(targets), dtype=np.float64)
    max_norm_err = 0.0
    for i, (p, y) in enumerate(zip(probs_list, targets)):
        max_norm_err = max(max_norm_err, abs(float(np.sum(p)) - 1.0))
        losses[i] = -math.log(max(float(p[y]), 1e-12))
        order = np.argsort(-p, kind="mergesort")
        rank = int(np.where(order == y)[0][0]) + 1
        rec5[i] = 1.0 if rank <= 5 else 0.0
        rec10[i] = 1.0 if rank <= 10 else 0.0
        mrr[i] = 1.0 / rank
        other5[i] = max(0.0, 1.0 - float(np.sum(p[order[:5]])))
        other10[i] = max(0.0, 1.0 - float(np.sum(p[order[:10]])))
    return {
        "n_steps": len(targets),
        "n_series": len(set(series_ids)),
        "log_loss": float(np.mean(losses)) if len(losses) else None,
        "recall_at_5": float(np.mean(rec5)) if len(rec5) else None,
        "recall_at_10": float(np.mean(rec10)) if len(rec10) else None,
        "mrr": float(np.mean(mrr)) if len(mrr) else None,
        "other_mass_at_5": float(np.mean(other5)) if len(other5) else None,
        "other_mass_at_10": float(np.mean(other10)) if len(other10) else None,
        "max_norm_error": max_norm_err,
        "_losses": losses,
    }


def classify_blind_picks(
    draft_actions: list[dict[str, Any]],
    priors: dict[str, Any],
) -> list[dict[str, Any]]:
    """Point-in-time role-conditioned Blind Pick classification using embargoed P1 priors."""
    picks_by_team: dict[str, list[str]] = defaultdict(list)
    resolved_roles_by_team: dict[str, set[str]] = defaultdict(set)
    rows: list[dict[str, Any]] = []
    for step in draft_actions:
        if step["type"] != "pick":
            continue
        tid = step["team_id"]
        opp = step["opponent_id"]
        champ = step["champion_name"]
        picks_by_team[tid].append(champ)
        flex = resolve_flex([(None, c) for c in picks_by_team[tid]], priors)
        pick_marginal = flex.marginals[-1]
        status = flex.status
        resolved_role = None
        if len(pick_marginal) == 1:
            resolved_role = next(iter(pick_marginal))
            status = "RESOLVED"
        elif len(pick_marginal) > 1:
            status = "FLEX_AMBIGUOUS"
        else:
            status = "UNKNOWN"
        blind_status = "UNCLASSIFIABLE"
        if resolved_role is not None:
            blind_status = "RESPONSE" if resolved_role in resolved_roles_by_team[opp] else "BLIND"
            resolved_roles_by_team[tid].add(resolved_role)
        rows.append({
            "turn": step["turn"],
            "side": step["side"],
            "phase": draft_phase(step["turn"], "pick"),
            "role_status": status,
            "resolved_role": resolved_role,
            "blind_status": blind_status,
        })
    return rows


# ---------------------------------------------------------------------------
# Single-pass 745-archive extraction worker
# ---------------------------------------------------------------------------


def _iter_verified_envelopes(sid: str, item: dict[str, Any], pre: dict[str, Any]):
    limits = ReaderLimits()
    name = f"lol/events_{sid}_grid.jsonl.zst"
    if name != item["path"] or pre["source_path"] != name or pre["source_commit"] != src.COMMIT:
        raise ValueError("CORPUS_IDENTITY")
    with (src.SOURCE / name).open("rb") as stream:
        packed = stream.read(limits.max_compressed_bytes + 1)
    reader = pre["reader"]
    digest = sha256(packed).hexdigest()
    blob = sha1(f"blob {len(packed)}\0".encode() + packed).hexdigest()
    if (
        not reader["completed"]
        or len(packed) != item["bytes"]
        or len(packed) > limits.max_compressed_bytes
        or blob != item["git_blob_sha"]
        or digest != pre["sha256"]
        or reader["compressed_sha256"] != "sha256:" + digest
    ):
        raise ValueError("PINNED_BLOB_OR_PREFLIGHT_MISMATCH")
    lines = size = 0
    decoder = zstandard.ZstdDecompressor(max_window_size=limits.max_window_bytes)
    with decoder.stream_reader(BytesIO(packed), read_across_frames=True) as decompressed:
        with BufferedReader(decompressed) as stream:
            while raw := stream.readline(limits.max_line_bytes + 1):
                lines += 1
                size += len(raw)
                if len(raw) > limits.max_line_bytes or size > limits.max_expanded_bytes:
                    raise ValueError("ARCHIVE_LIMIT")
                record = json.loads(raw)
                if str(record.get("seriesId")) != sid:
                    raise ValueError("SERIES_IDENTITY")
                yield lines, sha256(raw).digest(), record
    if size != reader["expanded_bytes"] or lines != reader["lines_seen"]:
        raise ValueError("ARCHIVE_EOF_MISMATCH")


def _extract_spatial_summary(snapshot: dict[str, Any], team_ids: tuple[str, str]) -> dict[str, dict[str, Any]]:
    """Compute observer-spatial river-entry proximity summaries (OBSERVER_SPATIAL_PROXY)."""
    out: dict[str, dict[str, Any]] = {}
    for tid in team_ids:
        first_bot_2p = None
        first_top_2p = None
        bot_300_360: list[int] = []
        top_300_360: list[int] = []
        bot_480_540: list[int] = []
        top_480_540: list[int] = []
        observed_bins = 0
        for frame in snapshot["frames"]:
            sec = frame["seconds"]
            if sec < 240 or sec > 600:
                continue
            team_players = [p for p in frame["players"] if p["team_id"] == tid and p["position"] is not None]
            if not team_players:
                continue
            observed_bins += 1
            bot_n = sum(
                1 for p in team_players
                if p["sector"] == "BOT_RIVER" or p["pit_proximity"] == "DRAGON_PIT_PROXIMITY"
            )
            top_n = sum(
                1 for p in team_players
                if p["sector"] == "TOP_RIVER" or p["pit_proximity"] == "UPPER_PIT_PROXIMITY"
            )
            if bot_n >= 2 and first_bot_2p is None:
                first_bot_2p = sec
            if top_n >= 2 and first_top_2p is None:
                first_top_2p = sec
            if 300 <= sec <= 360:
                bot_300_360.append(bot_n)
                top_300_360.append(top_n)
            if 480 <= sec <= 540:
                bot_480_540.append(bot_n)
                top_480_540.append(top_n)
        out[tid] = {
            "evidence_basis": "OBSERVER_SPATIAL_PROXY",
            "visibility": "TEAM_VISION_UNKNOWN",
            "observed_bins_240_600": observed_bins,
            "first_bot_river_2p_sec": first_bot_2p,
            "first_top_river_2p_sec": first_top_2p,
            "mean_bot_300_360": round(float(np.mean(bot_300_360)), 4) if bot_300_360 else None,
            "mean_top_300_360": round(float(np.mean(top_300_360)), 4) if top_300_360 else None,
            "mean_bot_480_540": round(float(np.mean(bot_480_540)), 4) if bot_480_540 else None,
            "mean_top_480_540": round(float(np.mean(top_480_540)), 4) if top_480_540 else None,
        }
    return out


def _scan_series(job: tuple[str, dict[str, Any], dict[str, Any], list[dict[str, Any]]]) -> dict[str, Any]:
    sid, schedule_row, item, catalog_games = job
    pre = src.read(src.PREFLIGHT / "series" / f"{sid}.json")
    valid = {
        s["ordinal"]
        for s in pre["sessions"]
        if s["status"] == "VALID_ENDED"
        and pre["status"] in {"COMPLETE", "COMPLETE_WITH_EXCLUDED_SESSIONS"}
    }
    sessions = {s["start_line"]: s["ordinal"] for s in pre["sessions"]}
    if not valid:
        return {"series_id": sid, "admitted": False, "maps": [], "rss": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}

    roles_by_sess = {o: RoleCollector() for o in valid}
    rosters_by_sess = {o: RosterIdentity() for o in valid}
    macros_by_sess: dict[int, dict[str, MacroExtractor]] = defaultdict(dict)
    game_meta: dict[tuple[int, str], dict[str, Any]] = {}
    for g in catalog_games:
        ordinal = int(g["session"])
        if ordinal not in valid or g["session_valid"].lower() != "true":
            continue
        gid = g["game_id"]
        teams = (g["team1_id"], g["team2_id"])
        macros_by_sess[ordinal][gid] = MacroExtractor(gid, teams, cutoff_seconds=600, allow_post_cutoff_witness=True)
        game_meta[(ordinal, gid)] = g

    draft_started: set[int] = set()
    draft_actions_by_game: dict[tuple[int, str], list[dict[str, Any]]] = defaultdict(list)
    draft_invalid_by_game: set[tuple[int, str]] = set()
    side_by_game: dict[tuple[int, str], dict[str, str]] = defaultdict(dict)
    winner_by_game: dict[tuple[int, str], str] = {}
    champ_name_by_id: dict[str, str] = {}
    ordinal = None
    latest_at: datetime | None = None

    for line, raw_digest, envelope in _iter_verified_envelopes(sid, item, pre):
        if line in sessions:
            ordinal = sessions[line]
            deliveries = Deliveries()
        if ordinal not in valid:
            continue
        at = parse_utc(envelope["occurredAt"])
        latest_at = max(at, latest_at or at)
        for _, event in deliveries.unique_events(envelope, raw_digest):
            if event is None:
                raise ValueError("SOURCE_DELIVERY_CONFLICT")
            state = event.get("seriesState") or {}
            kind = event.get("type")
            if kind in ("team-picked-character", "team-banned-character"):
                draft_started.add(ordinal)
            if ordinal not in draft_started:
                for team in state.get("teams", ()):
                    for pl in team.get("players", ()):
                        rosters_by_sess[ordinal].observe(team.get("id"), pl.get("id"), pl.get("name"), predraft=True)
            games = state.get("games") or ()
            for g in games:
                gid = stable_id(g.get("id"))
                if g.get("started") is not False:
                    for team in g.get("teams", ()):
                        for pl in team.get("players", ()):
                            rosters_by_sess[ordinal].observe(team.get("id"), pl.get("id"), pl.get("name"), predraft=False)
                            ch = pl.get("character") or {}
                            cid, cname = stable_id(ch.get("id")), ch.get("name")
                            if cid and isinstance(cname, str) and cname.strip():
                                champ_name_by_id[cid] = cname.strip()
                if gid is None or (ordinal, gid) not in game_meta:
                    continue
                for t in g.get("teams") or ():
                    tid = stable_id(t.get("id"))
                    sd = t.get("side")
                    if tid and isinstance(sd, str) and sd.lower() in ("blue", "red"):
                        side_by_game[(ordinal, gid)][tid] = sd.lower()
                if (
                    g.get("started") is True
                    and g.get("finished") is True
                    and len(g.get("teams") or ()) == 2
                    and all(type(t.get("won")) is bool for t in g["teams"])
                    and sum(t["won"] for t in g["teams"]) == 1
                ):
                    winner_by_game[(ordinal, gid)] = next(t["id"] for t in g["teams"] if t["won"])
                if kind in ("team-picked-character", "team-banned-character"):
                    if len(games) != 1:
                        draft_invalid_by_game.add((ordinal, gid))
                    else:
                        actions = g.get("draftActions") or ()
                        act = actions[0] if len(actions) == 1 else {}
                        actor, target = event.get("actor") or {}, event.get("target") or {}
                        drafter, draftable = act.get("drafter") or {}, act.get("draftable") or {}
                        seq = act.get("sequenceNumber")
                        act_kind = "pick" if kind == "team-picked-character" else "ban"
                        tid = stable_id(actor.get("id"))
                        cid = stable_id(target.get("id"))
                        cname = (target.get("state") or {}).get("name") or draftable.get("name")
                        if (
                            type(seq) is int
                            and tid
                            and tid == drafter.get("id")
                            and cid
                            and cid == draftable.get("id")
                            and isinstance(cname, str)
                            and cname.strip()
                        ):
                            champ_name_by_id[cid] = cname.strip()
                            draft_actions_by_game[(ordinal, gid)].append({
                                "turn": seq,
                                "type": act_kind,
                                "team_id": tid,
                                "champion_id": cid,
                                "champion_name": cname.strip(),
                                "at": at.isoformat(),
                            })
                        else:
                            draft_invalid_by_game.add((ordinal, gid))
            roles_by_sess[ordinal].observe(event, at)
            for window in macros_by_sess[ordinal].values():
                window.observe(event, line)

    out_maps: list[dict[str, Any]] = []
    for (ordinal, gid), meta in sorted(game_meta.items(), key=lambda kv: (kv[0][0], int(kv[1]["game_number"]))):
        collector = roles_by_sess[ordinal]
        roster = rosters_by_sess[ordinal]
        gm = collector.maps.get(gid)
        snap = macros_by_sess[ordinal][gid].snapshot()
        t1, t2 = meta["team1_id"], meta["team2_id"]
        sides = dict(side_by_game[(ordinal, gid)])
        if t1 not in sides and meta.get("team1_side", "").lower() in ("blue", "red"):
            sides[t1] = meta["team1_side"].lower()
        if t2 not in sides and meta.get("team2_side", "").lower() in ("blue", "red"):
            sides[t2] = meta["team2_side"].lower()
        blue = next((t for t, s in sides.items() if s == "blue"), None)
        red = next((t for t, s in sides.items() if s == "red"), None)
        winner = winner_by_game.get((ordinal, gid))
        outcome_valid = bool(
            gm is not None
            and gm.completed_at is not None
            and not gm.invalid
            and blue
            and red
            and blue != red
            and winner in (blue, red)
        )
        # Apply roster quarantine & compact P1 evidence (serialized medians only, no raw traces)
        p1_players: dict[str, dict[str, Any]] = {}
        if gm is not None:
            for tid, players in gm.teams.items():
                for pid, pl in players.items():
                    if pid in roster.quarantined or roster.reason(tid, pid) == "PLAYER_TEAM_CONFLICT":
                        pl.quarantined = True
            gm.compact()
            if gm.completed_at is not None and not gm.invalid:
                for tid, players in gm.teams.items():
                    p1_players[tid] = {
                        pid: {
                            "champion_id": pl.champion,
                            "champion_name": champ_name_by_id.get(pl.champion) if pl.champion else None,
                            "neutral": pl.neutral,
                            "cs": pl.cs,
                            "vision": pl.vision,
                            "atlas_early": bool(pl.early_atlas_inventory or any(0 <= s <= 90 for s in pl.atlas_seconds.values())),
                            "early_median": pl.early_median,
                            "quarantined": pl.quarantined,
                        }
                        for pid, pl in players.items()
                    }
        actions = draft_actions_by_game[(ordinal, gid)]
        draft_complete = bool(
            gm is not None
            and gm.draft_complete
            and (ordinal, gid) not in draft_invalid_by_game
            and len(actions) == 20
            and [a["turn"] for a in actions] == list(range(1, 21))
            and blue
            and red
        )
        enriched_actions = []
        blue_picks, red_picks, blue_bans, red_bans = [], [], [], []
        if draft_complete:
            for a in actions:
                tid = a["team_id"]
                side = sides.get(tid)
                opp = red if tid == blue else blue
                enriched_actions.append({**a, "side": side, "opponent_id": opp})
                if a["type"] == "pick":
                    (blue_picks if tid == blue else red_picks).append(a["champion_name"])
                else:
                    (blue_bans if tid == blue else red_bans).append(a["champion_name"])
        as_of = None
        if gm is not None and (gm.first_draft_at or gm.started_at):
            as_of = (gm.first_draft_at or gm.started_at).isoformat()
        elif meta.get("started_at"):
            as_of = meta["started_at"]
        elif schedule_row.get("scheduled_start"):
            as_of = schedule_row["scheduled_start"]

        macro_summary = {
            "first_dragon_team": snap["first_dragon"]["team_id"],
            "first_dragon_reason": snap["first_dragon"]["reason"],
            "first_dragon_by_team": {
                tid: {
                    "label": snap["first_dragon_by_team"][tid]["label"],
                    "reason": snap["first_dragon_by_team"][tid]["reason"],
                    "outcome_seconds": snap["first_dragon_by_team"][tid]["outcome_seconds"],
                    "witness_seconds": snap["first_dragon_by_team"][tid]["witness_seconds"],
                }
                for tid in (t1, t2)
            },
            "void_grub_by_team": {
                tid: {
                    "count": snap["objectives"]["VOID_GRUB"][tid]["count"],
                    "count_basis": snap["objectives"]["VOID_GRUB"][tid]["count_basis"],
                    "reason": snap["objectives"]["VOID_GRUB"][tid]["reason"],
                    "cutoff_seconds": snap["objectives"]["VOID_GRUB"][tid]["cutoff_seconds"],
                    "witness_seconds": snap["objectives"]["VOID_GRUB"][tid]["witness_seconds"],
                    "times": snap["objectives"]["VOID_GRUB"][tid]["times"],
                }
                for tid in (t1, t2)
            },
            "spatial": _extract_spatial_summary(snap, (t1, t2)),
        }
        out_maps.append({
            "series_id": sid,
            "session": ordinal,
            "game_id": gid,
            "game_number": int(meta["game_number"]),
            "patch": (meta.get("patch") or "").strip(),
            "scheduled_start": schedule_row["scheduled_start"],
            "split": "regression" if sid in src.REGRESSION else split_of(schedule_row["scheduled_start"]),
            "as_of": as_of,
            "team_blue": blue,
            "team_red": red,
            "team1_id": t1,
            "team2_id": t2,
            "winner_team_id": winner,
            "outcome_valid": outcome_valid,
            "draft_complete": draft_complete,
            "draft_actions": enriched_actions,
            "blue_picks": blue_picks,
            "red_picks": red_picks,
            "blue_bans": blue_bans,
            "red_bans": red_bans,
            "p1_players": p1_players,
            "macro": macro_summary,
        })

    return {
        "series_id": sid,
        "admitted": True,
        "scheduled_start": schedule_row["scheduled_start"],
        "split": "regression" if sid in src.REGRESSION else split_of(schedule_row["scheduled_start"]),
        "released_at": latest_at.isoformat() if latest_at else None,
        "maps": out_maps,
        "rss": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    }


def _reconstruct_team_evidence(raw_team: dict[str, dict[str, Any]]):
    from rift_oracle.adapters.grid.roles import PlayerEvidence, TeamEvidence

    te = TeamEvidence()
    te.completed = True
    te.invalid = False
    for pid, r in raw_team.items():
        pe = PlayerEvidence(
            champion=r["champion_name"] or r["champion_id"],
            neutral=r["neutral"],
            cs=r["cs"],
            vision=r["vision"],
            early_atlas_inventory=r["atlas_early"],
            early_median=r["early_median"],
            quarantined=r["quarantined"],
        )
        te[pid] = pe
    return te


def extract_or_load_corpus(workers: int = 4, refresh: bool = False) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    EXP_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    cache_path = EXP_DIR / "extracted_corpus.json"
    if cache_path.exists() and not refresh:
        payload = json.loads(cache_path.read_text(encoding="utf-8"))
        if payload.get("source_commit") == src.COMMIT:
            return payload["series"], payload["meta"]

    t0 = time.monotonic()
    sample = src.read(ROOT / "data_sources/grid_starter_sample_v1.json")
    if sample["source_commit"] != src.COMMIT:
        raise ValueError("SAMPLE_SOURCE_IDENTITY")
    tree = pinned_catalog(src.PREFLIGHT / "pinned-github-tree.json", {f["path"]: f for f in sample["files"]})
    schedule = src.schedule()
    games = src.catalog(set(schedule))
    if len(schedule) != 745 or sum(map(len, games.values())) != 1741:
        raise ValueError("CORPUS_DENOMINATORS")

    jobs = [(sid, row, tree[row["file"]], games[sid]) for sid, row in sorted(schedule.items())]
    series_out: list[dict[str, Any]] = []
    peak_worker_rss = 0
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for n, res in enumerate(pool.map(_scan_series, jobs), 1):
            peak_worker_rss = max(peak_worker_rss, res.pop("rss", 0))
            series_out.append(res)
            if n % 150 == 0:
                print(f"[extract] {n}/745 archives scanned", file=sys.stderr, flush=True)

    rss_unit = 1 if sys.platform == "darwin" else 1024
    meta = {
        "source_commit": src.COMMIT,
        "archives": len(tree),
        "catalog_maps": sum(map(len, games.values())),
        "admitted_series": sum(1 for s in series_out if s["admitted"]),
        "admitted_maps": sum(len(s["maps"]) for s in series_out if s["admitted"]),
        "extract_seconds": round(time.monotonic() - t0, 1),
        "peak_worker_rss_mib": round(peak_worker_rss * rss_unit / 2**20, 1),
    }
    cache_path.write_bytes(canonical_bytes({"source_commit": src.COMMIT, "meta": meta, "series": series_out}) + b"\n")
    return series_out, meta


# ---------------------------------------------------------------------------
# Chronological P1 role labeling & Fearless carryover annotation
# ---------------------------------------------------------------------------


def prepare_modeling_records(series_list: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[ReleasedSeries]]:
    """Run chronological +24h embargoed P1 role labeling and compute Fearless carryover pools."""
    all_maps: list[dict[str, Any]] = []
    series_release: dict[str, datetime] = {}
    for s in series_list:
        if not s["admitted"] or s["split"] == "regression" or not s.get("released_at"):
            continue
        rel = parse_utc(s["released_at"])
        series_release[s["series_id"]] = rel
        # Compute Fearless carryover (champions picked in earlier maps of the same session)
        by_sess: dict[int, list[dict[str, Any]]] = defaultdict(list)
        for m in s["maps"]:
            by_sess[m["session"]].append(m)
        for sess_maps in by_sess.values():
            prior_picks: set[str] = set()
            for m in sorted(sess_maps, key=lambda x: x["game_number"]):
                m = dict(m)
                m["released_at"] = s["released_at"]
                m["fearless_prior_picks"] = sorted(prior_picks)
                all_maps.append(m)
                if m["draft_complete"]:
                    prior_picks.update(m["blue_picks"])
                    prior_picks.update(m["red_picks"])

    # Assign completed-map P1 roles chronologically with strictly +24h embargoed priors
    all_maps.sort(key=lambda m: (parse_utc(m["as_of"]), m["series_id"], m["session"], m["game_number"]))
    role_history: list[RoleObservation] = []
    pending_heap: list[tuple[datetime, int, list[RoleObservation]]] = []
    heap_seq = 0

    for m in all_maps:
        as_of = parse_utc(m["as_of"])
        cutoff = as_of - EMBARGO
        while pending_heap and pending_heap[0][0] < cutoff:
            role_history.extend(heapq.heappop(pending_heap)[2])
        priors = build_priors(role_history, as_of)
        obs_for_map: list[dict[str, Any]] = []
        if m["outcome_valid"] and m["p1_players"]:
            for tid, raw_team in m["p1_players"].items():
                te = _reconstruct_team_evidence(raw_team)
                labels = label_team(te, priors=priors, window="120_420")
                for pid, lbl in labels.items():
                    if lbl.role is not None:
                        cname = raw_team[pid]["champion_name"] or raw_team[pid]["champion_id"]
                        obs_for_map.append({"player_id": pid, "champion_name": cname, "role": lbl.role})
        m["role_observations"] = obs_for_map
        if obs_for_map:
            rel = series_release[m["series_id"]]
            heap_seq += 1
            heapq.heappush(
                pending_heap,
                (rel, heap_seq, [RoleObservation(o["player_id"], o["champion_name"], o["role"], rel) for o in obs_for_map]),
            )

    # Bundle ReleasedSeries for walk-forward PrequentialState
    by_sid: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for m in all_maps:
        by_sid[m["series_id"]].append(m)
    released = [
        ReleasedSeries(sid, series_release[sid], ms)
        for sid, ms in by_sid.items()
    ]
    return all_maps, released


# ---------------------------------------------------------------------------
# M01-v2 / M04 Execution
# ---------------------------------------------------------------------------


def _eval_binary(y: np.ndarray, p: np.ndarray) -> dict[str, Any]:
    if len(y) == 0:
        return {"n_maps": 0, "log_loss": None, "brier": None, "auc": None, "ece": None}
    auc = float(roc_auc_score(y, p)) if len(set(y.tolist())) == 2 else None
    return {
        "n_maps": int(len(y)),
        "log_loss": float(log_loss(y, p, labels=[0, 1])),
        "brier": float(brier_score_loss(y, p)),
        "auc": auc,
        "ece": expected_calibration_error(y, p, n_bins=10),
    }


def run_m01_m04(all_maps: list[dict[str, Any]], released: list[ReleasedSeries]) -> dict[str, Any]:
    valid_maps = [m for m in all_maps if m["outcome_valid"]]
    # Champion vocabulary built strictly from train split complete drafts only
    train_champs = sorted({
        c
        for m in valid_maps
        if m["split"] == "train" and m["draft_complete"]
        for c in (*m["blue_picks"], *m["red_picks"], *m["blue_bans"], *m["red_bans"])
    })
    champ_index = {c: i for i, c in enumerate(train_champs)}

    def build_features(elo_k: float, wr_prior: float):
        st = PrequentialState(elo_k=elo_k, wr_prior=wr_prior)
        st.register_series(released)
        rows = {
            sp: {"X0": [], "X1": [], "X2c": [], "X2": [], "y": [], "sid": [], "cold": [], "seen_patch": [], "draft_ok": []}
            for sp in SPLITS
        }
        for m in valid_maps:
            as_of = parse_utc(m["as_of"])
            st.advance_to(as_of)
            tb, tr = m["team_blue"], m["team_red"]
            sp = m["split"]
            priors = st.role_priors(as_of)
            flex_b = resolve_flex([(None, c) for c in m["blue_picks"]], priors) if m["draft_complete"] else resolve_flex([], priors)
            flex_r = resolve_flex([(None, c) for c in m["red_picks"]], priors) if m["draft_complete"] else resolve_flex([], priors)
            x0 = antisymmetric_features_b0(True)
            x1 = antisymmetric_features_b1(st, tb, tr, True)
            x2c = antisymmetric_features_b2_compact(
                st, tb, tr, True,
                m["blue_picks"], m["red_picks"],
                flex_b, flex_r, len(m["fearless_prior_picks"]),
            )
            x2 = antisymmetric_features_b2(
                st, tb, tr, True,
                m["blue_picks"], m["red_picks"], m["blue_bans"], m["red_bans"],
                flex_b, flex_r, len(m["fearless_prior_picks"]), champ_index,
            )
            rows[sp]["X0"].append(x0)
            rows[sp]["X1"].append(x1)
            rows[sp]["X2c"].append(x2c)
            rows[sp]["X2"].append(x2)
            rows[sp]["y"].append(1.0 if m["winner_team_id"] == tb else 0.0)
            rows[sp]["sid"].append(m["series_id"])
            rows[sp]["cold"].append(min(st.team_maps[tb], st.team_maps[tr]) == 0)
            rows[sp]["seen_patch"].append(bool(m["patch"] and m["patch"] in st.seen_patches))
            rows[sp]["draft_ok"].append(m["draft_complete"])
        for sp in SPLITS:
            for k in ("X0", "X1", "X2c", "X2"):
                rows[sp][k] = np.vstack(rows[sp][k]) if rows[sp][k] else np.zeros((0, 1))
            rows[sp]["y"] = np.asarray(rows[sp]["y"], dtype=np.float64)
            rows[sp]["cold"] = np.asarray(rows[sp]["cold"], dtype=bool)
            rows[sp]["seen_patch"] = np.asarray(rows[sp]["seen_patch"], dtype=bool)
        return rows

    # Tune Elo K and L2 on tune split ONLY
    best_b1_cfg = None
    best_b1_loss = float("inf")
    cached_rows = {}
    for elo_k in (16.0, 24.0, 32.0, 48.0):
        rows = build_features(elo_k, wr_prior=6.0)
        cached_rows[elo_k] = rows
        for l2 in (0.1, 1.0, 5.0, 20.0):
            clf = SymmetricLogistic(l2=l2).fit(rows["train"]["X1"], rows["train"]["y"])
            p_tune = clf.predict_proba(rows["tune"]["X1"])
            ll = float(log_loss(rows["tune"]["y"], p_tune, labels=[0, 1]))
            if ll < best_b1_loss:
                best_b1_loss = ll
                best_b1_cfg = (elo_k, l2)

    assert best_b1_cfg is not None
    elo_k_best, l2_b1_best = best_b1_cfg
    rows = cached_rows[elo_k_best]

    # B0 (side-only)
    m_b0 = SymmetricLogistic(l2=1e-4).fit(rows["train"]["X0"], rows["train"]["y"])
    cal_b0 = SymmetricCalibrator().fit(m_b0.predict_proba(rows["cal"]["X0"]), rows["cal"]["y"])

    # B1 (L2 Logistic)
    m_b1_lr = SymmetricLogistic(l2=l2_b1_best).fit(rows["train"]["X1"], rows["train"]["y"])
    cal_b1_lr = SymmetricCalibrator().fit(m_b1_lr.predict_proba(rows["cal"]["X1"]), rows["cal"]["y"])

    # B1 (Antisymmetric CatBoost CPU, depth/l2 tuned on tune)
    best_cb1, best_cb1_ll = None, float("inf")
    for depth, l2_reg in ((3, 10.0), (4, 15.0), (4, 30.0)):
        cb = SymmetricCatBoost(depth=depth, l2_leaf_reg=l2_reg, iterations=200).fit(rows["train"]["X1"], rows["train"]["y"])
        ll = float(log_loss(rows["tune"]["y"], cb.predict_proba(rows["tune"]["X1"]), labels=[0, 1]))
        if ll < best_cb1_ll:
            best_cb1_ll = ll
            best_cb1 = (cb, depth, l2_reg)
    m_b1_cb, b1_cb_depth, b1_cb_l2 = best_cb1
    cal_b1_cb = SymmetricCalibrator().fit(m_b1_cb.predict_proba(rows["cal"]["X1"]), rows["cal"]["y"])

    # B2_compact (9-dim dense B1 + draft/role/Fearless features, no sparse champion one-hots)
    best_b2c_lr, best_b2c_lr_ll = None, float("inf")
    for l2 in (0.1, 1.0, 5.0, 20.0, 50.0):
        clf = SymmetricLogistic(l2=l2).fit(rows["train"]["X2c"], rows["train"]["y"])
        ll = float(log_loss(rows["tune"]["y"], clf.predict_proba(rows["tune"]["X2c"]), labels=[0, 1]))
        if ll < best_b2c_lr_ll:
            best_b2c_lr_ll = ll
            best_b2c_lr = (clf, l2)
    m_b2c_lr, l2_b2c_best = best_b2c_lr
    cal_b2c_lr = SymmetricCalibrator().fit(m_b2c_lr.predict_proba(rows["cal"]["X2c"]), rows["cal"]["y"])

    best_cb2c, best_cb2c_ll = None, float("inf")
    for depth, l2_reg in ((3, 10.0), (3, 15.0), (4, 15.0), (4, 30.0)):
        cb = SymmetricCatBoost(depth=depth, l2_leaf_reg=l2_reg, iterations=200).fit(rows["train"]["X2c"], rows["train"]["y"])
        ll = float(log_loss(rows["tune"]["y"], cb.predict_proba(rows["tune"]["X2c"]), labels=[0, 1]))
        if ll < best_cb2c_ll:
            best_cb2c_ll = ll
            best_cb2c = (cb, depth, l2_reg)
    m_b2c_cb, b2c_cb_depth, b2c_cb_l2 = best_cb2c
    cal_b2c_cb = SymmetricCalibrator().fit(m_b2c_cb.predict_proba(rows["cal"]["X2c"]), rows["cal"]["y"])

    # B2 (L2 Logistic, regularization tuned on tune)
    best_b2_lr, best_b2_ll = None, float("inf")
    for l2 in (5.0, 20.0, 50.0, 150.0, 400.0):
        clf = SymmetricLogistic(l2=l2).fit(rows["train"]["X2"], rows["train"]["y"])
        ll = float(log_loss(rows["tune"]["y"], clf.predict_proba(rows["tune"]["X2"]), labels=[0, 1]))
        if ll < best_b2_ll:
            best_b2_ll = ll
            best_b2_lr = (clf, l2)
    m_b2_lr, l2_b2_best = best_b2_lr
    cal_b2_lr = SymmetricCalibrator().fit(m_b2_lr.predict_proba(rows["cal"]["X2"]), rows["cal"]["y"])

    # B2 (Antisymmetric CatBoost CPU, tuned on tune)
    best_cb2, best_cb2_ll = None, float("inf")
    for depth, l2_reg in ((3, 15.0), (4, 25.0)):
        cb = SymmetricCatBoost(depth=depth, l2_leaf_reg=l2_reg, iterations=220).fit(rows["train"]["X2"], rows["train"]["y"])
        ll = float(log_loss(rows["tune"]["y"], cb.predict_proba(rows["tune"]["X2"]), labels=[0, 1]))
        if ll < best_cb2_ll:
            best_cb2_ll = ll
            best_cb2 = (cb, depth, l2_reg)
    m_b2_cb, b2_cb_depth, b2_cb_l2 = best_cb2
    cal_b2_cb = SymmetricCalibrator().fit(m_b2_cb.predict_proba(rows["cal"]["X2"]), rows["cal"]["y"])

    models = {
        "B0_side": (m_b0, cal_b0, "X0"),
        "B1_lr": (m_b1_lr, cal_b1_lr, "X1"),
        "B1_cb": (m_b1_cb, cal_b1_cb, "X1"),
        "B2_compact_lr": (m_b2c_lr, cal_b2c_lr, "X2c"),
        "B2_compact_cb": (m_b2c_cb, cal_b2c_cb, "X2c"),
        "B2_lr": (m_b2_lr, cal_b2_lr, "X2"),
        "B2_cb": (m_b2_cb, cal_b2_cb, "X2"),
    }

    # Orientation symmetry verification across all splits
    max_sym_err = {}
    metrics: dict[str, dict[str, Any]] = {name: {} for name in models}
    preds_late: dict[str, np.ndarray] = {}
    for name, (mod, cal, xk) in models.items():
        worst = 0.0
        for sp in SPLITS:
            X = rows[sp][xk]
            y = rows[sp]["y"]
            p_pos = cal.transform(mod.predict_proba(X))
            p_neg = cal.transform(mod.predict_proba(-X))
            worst = max(worst, float(np.max(np.abs((p_pos + p_neg) - 1.0)))) if len(X) else worst
            metrics[name][sp] = _eval_binary(y, p_pos)
            if sp == "late_dev":
                preds_late[name] = p_pos
                cold_m = rows[sp]["cold"]
                seen_m = rows[sp]["seen_patch"]
                metrics[name]["late_dev_subgroups"] = {
                    "cold_team": _eval_binary(y[cold_m], p_pos[cold_m]),
                    "warm_team": _eval_binary(y[~cold_m], p_pos[~cold_m]),
                    "seen_patch": _eval_binary(y[seen_m], p_pos[seen_m]),
                    "unseen_patch": _eval_binary(y[~seen_m], p_pos[~seen_m]),
                }
        max_sym_err[name] = worst

    # Paired 2,000-draw series-clustered bootstrap on late_dev (EXPLORATORY_DEV)
    y_late = rows["late_dev"]["y"]
    sid_late = rows["late_dev"]["sid"]
    per_ll = {name: -(y_late * np.log(p) + (1.0 - y_late) * np.log(1.0 - p)) for name, p in preds_late.items()}
    per_br = {name: (p - y_late) ** 2 for name, p in preds_late.items()}
    paired = {}
    for a, b in (
        ("B1_lr", "B0_side"), ("B1_cb", "B0_side"),
        ("B2_compact_lr", "B0_side"), ("B2_compact_cb", "B0_side"),
        ("B2_lr", "B0_side"), ("B2_cb", "B0_side"),
        ("B2_compact_lr", "B1_lr"), ("B2_compact_cb", "B1_cb"), ("B2_compact_cb", "B1_lr"),
        ("B2_compact_lr", "B2_lr"),
        ("B2_lr", "B1_lr"), ("B2_cb", "B1_cb"), ("B2_cb", "B1_lr"),
    ):
        paired[f"{a}_minus_{b}"] = {
            "log_loss": series_clustered_bootstrap(sid_late, per_ll[a] - per_ll[b]),
            "brier": series_clustered_bootstrap(sid_late, per_br[a] - per_br[b]),
        }

    return {
        "regime": "EXPLORATORY_DEV",
        "model_admission": "MODEL_NOT_ADMITTED",
        "denominators": {
            "total_non_regression_maps": len(all_maps),
            "valid_completed_maps": len(valid_maps),
            "by_split": {sp: {"maps": int(len(rows[sp]["y"])), "series": len(set(rows[sp]["sid"]))} for sp in SPLITS},
            "train_champion_vocab": len(train_champs),
        },
        "selected_hyperparameters": {
            "elo_k": elo_k_best,
            "b1_lr_l2": l2_b1_best,
            "b1_cb": {"depth": b1_cb_depth, "l2_leaf_reg": b1_cb_l2},
            "b2_compact_lr_l2": l2_b2c_best,
            "b2_compact_cb": {"depth": b2c_cb_depth, "l2_leaf_reg": b2c_cb_l2},
            "b2_lr_l2": l2_b2_best,
            "b2_cb": {"depth": b2_cb_depth, "l2_leaf_reg": b2_cb_l2},
            "calibrator_scales": {name: round(cal.scale, 4) for name, (_, cal, _) in models.items()},
        },
        "orientation_symmetry_max_error": max_sym_err,
        "metrics": metrics,
        "paired_bootstrap_late_dev": paired,
    }


# ---------------------------------------------------------------------------
# M02-v2 Execution (Picks & Bans separately under PATCH_POOL_MINUS_FEARLESS)
# ---------------------------------------------------------------------------


def run_m02(
    all_maps: list[dict[str, Any]],
    released: list[ReleasedSeries],
    rosters: dict[str, set[str]],
    roster_prov: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    st = PrequentialState()
    st.register_series(released)

    steps_by_kind: dict[str, dict[str, list[dict[str, Any]]]] = {
        "pick": {sp: [] for sp in SPLITS},
        "ban": {sp: [] for sp in SPLITS},
    }
    elig_by_patch: dict[str, Counter[str]] = defaultdict(Counter)
    quarantined_out_of_set = Counter()
    excluded_maps = Counter()
    blind_rows: list[dict[str, Any]] = []

    for m in all_maps:
        as_of = parse_utc(m["as_of"])
        st.advance_to(as_of)
        if not m["draft_complete"]:
            excluded_maps["incomplete_or_invalid_draft"] += 1
            continue
        patch = m["patch"]
        if not patch or patch not in rosters:
            excluded_maps["missing_or_unmapped_patch"] += 1
            continue
        patch_roster = rosters[patch]
        prior_series_picks = set(m["fearless_prior_picks"])
        prior_map_actions: set[str] = set()
        picks_so_far: dict[str, list[str]] = defaultdict(list)

        # P11 Blind Pick % classification using embargoed P1 priors
        priors = st.role_priors(as_of)
        for row in classify_blind_picks(m["draft_actions"], priors):
            blind_rows.append({**row, "split": m["split"], "patch": patch})

        recent_cache = {
            "pick": st.recent_counts("pick", as_of, days=30),
            "ban": st.recent_counts("ban", as_of, days=30),
        }

        for step in m["draft_actions"]:
            kind = step["type"]
            champ = step["champion_name"]
            legal = build_legal_pool(patch_roster, prior_series_picks, prior_map_actions)
            if not check_action_in_pool(champ, legal):
                quarantined_out_of_set[kind] += 1
                elig_by_patch[patch][f"{kind}_quarantined"] += 1
                # Do NOT expand C_i; still record prior_map_actions to keep subsequent legality truthful.
                prior_map_actions.add(champ)
                if kind == "pick":
                    picks_so_far[step["team_id"]].append(champ)
                continue
            target_idx = legal.index(champ)
            X_step = build_m02_step_matrix(
                legal,
                kind=kind,
                patch=patch,
                acting_team=step["team_id"],
                opponent_team=step["opponent_id"],
                side=step["side"],
                phase=draft_phase(step["turn"], kind),
                as_of=as_of,
                state=st,
                acting_picks_so_far=list(picks_so_far[step["team_id"]]),
                opponent_picks_so_far=list(picks_so_far[step["opponent_id"]]),
                recent_counts_pair=recent_cache[kind],
            )
            pop_counts = {c: st.global_actions[kind].get(c, 0) for c in legal}
            steps_by_kind[kind][m["split"]].append({
                "series_id": m["series_id"],
                "patch": patch,
                "legal": legal,
                "X": X_step,
                "y": target_idx,
                "pop_counts": Counter(pop_counts),
            })
            elig_by_patch[patch][f"{kind}_eligible"] += 1
            prior_map_actions.add(champ)
            if kind == "pick":
                picks_so_far[step["team_id"]].append(champ)

    results_by_kind: dict[str, Any] = {}
    for kind in ("pick", "ban"):
        splits_data = steps_by_kind[kind]
        # 1. Tune M02-B0 alpha on tune
        best_alpha, best_b0_ll = 10.0, float("inf")
        for alpha in (1.0, 5.0, 10.0, 25.0, 50.0):
            ps = [masked_popularity_probs(r["legal"], r["pop_counts"], alpha=alpha) for r in splits_data["tune"]]
            ev = evaluate_m02_predictions(ps, [r["y"] for r in splits_data["tune"]], [r["series_id"] for r in splits_data["tune"]])
            if ev["log_loss"] is not None and ev["log_loss"] < best_b0_ll:
                best_b0_ll = ev["log_loss"]
                best_alpha = alpha

        # 2. Tune M02-L2 conditional multinomial logit on tune
        train_pairs = [(r["X"], r["y"]) for r in splits_data["train"]]
        tune_pairs = [(r["X"], r["y"]) for r in splits_data["tune"]]
        best_l2, best_l2_model, best_l2_ll = 1.0, None, float("inf")
        for l2 in (0.1, 1.0, 5.0, 20.0):
            mod = ConditionalLogitM02(l2=l2).fit(train_pairs)
            ps = [mod.predict_step_probs(x) for x, _ in tune_pairs]
            ev = evaluate_m02_predictions(ps, [r["y"] for r in splits_data["tune"]], [r["series_id"] for r in splits_data["tune"]])
            if ev["log_loss"] is not None and ev["log_loss"] < best_l2_ll:
                best_l2_ll = ev["log_loss"]
                best_l2 = l2
                best_l2_model = mod

        # 3. Fit M02-CB masked nonlinear ranker (CatBoost QuerySoftMax) + post-hoc temp calibration on cal
        cal_pairs = [(r["X"], r["y"]) for r in splits_data["cal"]]
        cb_model = (
            MaskedCatBoostM02(depth=4, l2_leaf_reg=15.0, iterations=180, lr=0.08)
            .fit(train_pairs, eval_steps=tune_pairs)
            .calibrate_temperature(cal_pairs)
        )

        assert best_l2_model is not None
        kind_metrics: dict[str, dict[str, Any]] = {"M02_B0_pop": {}, "M02_L2_cond": {}, "M02_CB_rank": {}}
        late_losses: dict[str, np.ndarray] = {}
        late_sids = [r["series_id"] for r in splits_data["late_dev"]]
        for sp in SPLITS:
            rows_sp = splits_data[sp]
            ys = [r["y"] for r in rows_sp]
            sids = [r["series_id"] for r in rows_sp]
            p_b0 = [masked_popularity_probs(r["legal"], r["pop_counts"], alpha=best_alpha) for r in rows_sp]
            p_l2 = [best_l2_model.predict_step_probs(r["X"]) for r in rows_sp]
            p_cb = cb_model.predict_batch([(r["X"], r["y"]) for r in rows_sp])
            for mname, plist in (("M02_B0_pop", p_b0), ("M02_L2_cond", p_l2), ("M02_CB_rank", p_cb)):
                ev = evaluate_m02_predictions(plist, ys, sids)
                losses_arr = ev.pop("_losses")
                kind_metrics[mname][sp] = ev
                if sp == "late_dev":
                    late_losses[mname] = losses_arr

        paired = {
            "M02_L2_minus_B0": series_clustered_bootstrap(late_sids, late_losses["M02_L2_cond"] - late_losses["M02_B0_pop"]),
            "M02_CB_minus_B0": series_clustered_bootstrap(late_sids, late_losses["M02_CB_rank"] - late_losses["M02_B0_pop"]),
            "M02_CB_minus_L2": series_clustered_bootstrap(late_sids, late_losses["M02_CB_rank"] - late_losses["M02_L2_cond"]),
        }
        results_by_kind[kind] = {
            "selected_hyperparameters": {
                "b0_alpha": best_alpha,
                "l2_penalty": best_l2,
                "l2_weights": [round(float(w), 4) for w in best_l2_model.weights],
                "cb_temp": round(cb_model.temp, 4),
            },
            "metrics": kind_metrics,
            "paired_bootstrap_late_dev_log_loss": paired,
        }

    # Aggregate P11 Blind Pick %
    blind_summary: dict[str, Any] = {"overall": Counter(), "by_side": defaultdict(Counter), "by_phase": defaultdict(Counter)}
    for r in blind_rows:
        blind_summary["overall"][r["role_status"]] += 1
        blind_summary["overall"][r["blind_status"]] += 1
        blind_summary["by_side"][r["side"]][r["role_status"]] += 1
        blind_summary["by_side"][r["side"]][r["blind_status"]] += 1
        blind_summary["by_phase"][r["phase"]][r["role_status"]] += 1
        blind_summary["by_phase"][r["phase"]][r["blind_status"]] += 1

    return {
        "regime": "EXPLORATORY_DEV",
        "model_admission": "MODEL_NOT_ADMITTED",
        "pool_basis": "PATCH_POOL_MINUS_FEARLESS",
        "pool_basis_caveats": ["DISABLEMENTS_UNVERIFIED"],
        "ddragon_rosters": roster_prov,
        "excluded_maps": dict(excluded_maps),
        "quarantined_out_of_set_actions": dict(quarantined_out_of_set),
        "eligible_by_patch": {p: dict(c) for p, c in sorted(elig_by_patch.items())},
        "picks": results_by_kind["pick"],
        "bans": results_by_kind["ban"],
        "p11_blind_pick_summary": {
            "overall": dict(blind_summary["overall"]),
            "by_side": {k: dict(v) for k, v in sorted(blind_summary["by_side"].items())},
            "by_phase": {k: dict(v) for k, v in sorted(blind_summary["by_phase"].items())},
        },
    }


# ---------------------------------------------------------------------------
# M06 / M07-v2 Execution: First Dragon vs Void Grubs + Cloud9 matched cohort
# ---------------------------------------------------------------------------


def _cohort_stats(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    joint_first = Counter()
    joint_any = Counter()
    d_yes = d_no = d_unk = 0
    g_yes = g_no = g_unk = 0
    bot_entry: list[float] = []
    top_entry: list[float] = []
    bot_300: list[float] = []
    top_300: list[float] = []
    for r in rows:
        d = r["first_dragon"]
        a = r["any_dragon"]
        g = r["void_grub"]
        joint_first[f"dragon_{d}_grub_{g}"] += 1
        joint_any[f"any_{a}_grub_{g}"] += 1
        if d == "YES":
            d_yes += 1
        elif d == "NO":
            d_no += 1
        else:
            d_unk += 1
        if g == "YES":
            g_yes += 1
        elif g == "NO":
            g_no += 1
        else:
            g_unk += 1
        sp = r["spatial"]
        if sp["first_bot_river_2p_sec"] is not None:
            bot_entry.append(sp["first_bot_river_2p_sec"])
        if sp["first_top_river_2p_sec"] is not None:
            top_entry.append(sp["first_top_river_2p_sec"])
        if sp["mean_bot_300_360"] is not None:
            bot_300.append(sp["mean_bot_300_360"])
        if sp["mean_top_300_360"] is not None:
            top_300.append(sp["mean_top_300_360"])

    def rate_bounds(yes: int, no: int, unk: int) -> dict[str, Any]:
        known = yes + no
        tot = yes + no + unk
        lo_w, hi_w = wilson_ci(yes, known)
        return {
            "yes": yes,
            "no": no,
            "unknown": unk,
            "known_rate": round(yes / known, 4) if known else None,
            "known_wilson_95": [round(lo_w, 4), round(hi_w, 4)] if lo_w is not None else None,
            "censoring_bounds": [round(yes / tot, 4), round((yes + unk) / tot, 4)] if tot else None,
        }

    return {
        "team_maps": n,
        "first_dragon": rate_bounds(d_yes, d_no, d_unk),
        "void_grub": rate_bounds(g_yes, g_no, g_unk),
        "joint_first_dragon_x_grub": dict(sorted(joint_first.items())),
        "joint_any_dragon_x_grub": dict(sorted(joint_any.items())),
        "spatial_proxy": {
            "evidence_basis": "OBSERVER_SPATIAL_PROXY",
            "visibility": "TEAM_VISION_UNKNOWN",
            "bot_river_2p_observed": len(bot_entry),
            "bot_river_2p_median_sec": round(float(np.median(bot_entry)), 1) if bot_entry else None,
            "top_river_2p_observed": len(top_entry),
            "top_river_2p_median_sec": round(float(np.median(top_entry)), 1) if top_entry else None,
            "mean_bot_300_360": round(float(np.mean(bot_300)), 3) if bot_300 else None,
            "mean_top_300_360": round(float(np.mean(top_300)), 3) if top_300 else None,
        },
    }


def run_m06_m07(series_list: list[dict[str, Any]]) -> dict[str, Any]:
    team_rows: list[dict[str, Any]] = []
    c9_patches: set[str] = set()
    c9_id = "47351"
    for s in series_list:
        if not s["admitted"]:
            continue
        for m in s["maps"]:
            mac = m["macro"]
            winner = mac["first_dragon_team"]
            for tid in (m["team1_id"], m["team2_id"]):
                if tid == c9_id and m["patch"]:
                    c9_patches.add(m["patch"])
                g_obj = mac["void_grub_by_team"][tid]
                g_lbl = "UNKNOWN" if g_obj["count"] is None else ("YES" if g_obj["count"] > 0 else "NO")
                f_lbl = "UNKNOWN" if winner is None else ("YES" if winner == tid else "NO")
                a_lbl = mac["first_dragon_by_team"][tid]["label"]
                team_rows.append({
                    "series_id": s["series_id"],
                    "game_id": m["game_id"],
                    "team_id": tid,
                    "patch": m["patch"],
                    "split": m["split"],
                    "first_dragon": f_lbl,
                    "any_dragon": a_lbl,
                    "void_grub": g_lbl,
                    "grub_basis": g_obj["count_basis"],
                    "spatial": mac["spatial"][tid],
                })

    c9_rows = [r for r in team_rows if r["team_id"] == c9_id]
    matched_opp = [r for r in team_rows if r["team_id"] != c9_id and r["patch"] in c9_patches]
    grub_bases = Counter(r["grub_basis"] or "UNKNOWN" for r in team_rows)
    return {
        "regime": "EXPLORATORY_DEV",
        "model_admission": "MODEL_NOT_ADMITTED",
        "evidence_basis_objectives": "OBSERVED_OBJECTIVE",
        "evidence_basis_spatial": "OBSERVER_SPATIAL_PROXY",
        "visibility": "TEAM_VISION_UNKNOWN",
        "cutoff_seconds": 600,
        "grub_count_bases": dict(grub_bases),
        "all_admitted_corpus": _cohort_stats(team_rows),
        "cloud9_cohort": _cohort_stats(c9_rows),
        "matched_patch_non_cloud9_cohort": _cohort_stats(matched_opp),
        "cloud9_matched_patches": sorted(c9_patches),
    }


def save_exp_artifacts(summary: dict[str, Any]) -> str:
    EXP_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    out_path = EXP_DIR / "kr_grid_02_dev_summary.json"
    out_bytes = canonical_bytes(summary) + b"\n"
    out_path.write_bytes(out_bytes)
    checksums = {}
    for p in sorted(EXP_DIR.rglob("*.json")):
        if p.name == "checksums.json":
            continue
        rel = p.relative_to(EXP_DIR).as_posix()
        checksums[rel] = sha256(p.read_bytes()).hexdigest()
    manifest_bytes = canonical_bytes(checksums) + b"\n"
    (EXP_DIR / "checksums.json").write_bytes(manifest_bytes)
    return sha256(manifest_bytes).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    parser.add_argument("--refresh-extract", action="store_true")
    args = parser.parse_args()

    os.umask(0o077)
    started = time.monotonic()
    series_list, extract_meta = extract_or_load_corpus(workers=args.workers, refresh=args.refresh_extract)
    patches = {m["patch"] for s in series_list if s["admitted"] for m in s["maps"] if m["patch"]}
    rosters, roster_prov = fetch_ddragon_rosters(patches)
    all_maps, released = prepare_modeling_records(series_list)

    t_m01 = time.monotonic()
    m01_res = run_m01_m04(all_maps, released)
    t_m02 = time.monotonic()
    m02_res = run_m02(all_maps, released, rosters, roster_prov)
    t_m06 = time.monotonic()
    m06_res = run_m06_m07(series_list)
    finished = time.monotonic()

    rss_unit = 1 if sys.platform == "darwin" else 1024
    summary = {
        "protocol": "KR-GRID-02",
        "protocol_sha256": sha256((ROOT / "docs/STAGE01_KR_GRID_02_PROTOCOL.md").read_bytes()).hexdigest(),
        "regime": "EXPLORATORY_DEV",
        "model_admission": "MODEL_NOT_ADMITTED",
        "fresh_holdout_status": "60_SERIES_SEALED_ZERO_REQUESTS",
        "extract_meta": extract_meta,
        "m01_m04": m01_res,
        "m02": m02_res,
        "m06_m07": m06_res,
        "timing_seconds": {
            "total": round(finished - started, 1),
            "m01_m04": round(t_m02 - t_m01, 1),
            "m02": round(t_m06 - t_m02, 1),
            "m06_m07": round(finished - t_m06, 1),
        },
        "parent_peak_rss_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * rss_unit / 2**20, 1),
    }
    summary["manifest_sha256"] = save_exp_artifacts(summary)
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
