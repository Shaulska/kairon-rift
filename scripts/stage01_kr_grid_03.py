"""KR-GRID-03 Stage 1 M01-v3 (Player-Aware Uncertainty-Gated Map-Victory) & WF-088 Post-Mortem.

Strict integrity & custody discipline:
  - Part A computes aggregate-only post-mortem diagnostics on the starter 745 corpus and
    the 56 ALREADY-OPENED WF-088 Series State series (offline, 0 network calls).
  - Part B fits M01-v3 strictly on starter `train`, tunes hyperparameters ONLY on `tune`,
    fits intercept-free `SymmetricCalibrator` and selective RD threshold ONLY on `cal`,
    evaluates `EXPLORATORY_DEV` on starter `late_dev`, and evaluates frozen starter models
    (ZERO refitting/retuning/recalibration) on the 56 already-opened WF-088 series labeled
    strictly `OPENED_DIAGNOSTIC` (non-confirmatory; NEVER `FRESH_HOLDOUT`).
  - Part C (`--check-metadata`) executes a read-only Central Data metadata query ONLY
    for post-2026-11-14T19:00:00Z LoL series (ZERO Series State requests).
  - MODEL_NOT_ADMITTED remains enforced across all outputs.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict, deque
import copy
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
import heapq
import json
import math
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
from typing import Any

try:
    import numpy as np
    from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
    HAS_ML_STACK = True
except ImportError:
    np = None  # type: ignore[assignment]
    brier_score_loss = log_loss = roc_auc_score = None  # type: ignore[assignment]
    HAS_ML_STACK = False

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import stage01_grid_extract as src
from scripts import stage01_kr_grid_02 as k2
from scripts import stage01_kr_grid_02_holdout as kh
from rift_oracle.adapters.grid.roles import EMBARGO, RoleObservation, build_priors, resolve_flex
from rift_oracle.adapters.grid.series_state import LOOPFEED_SERIES_ID, OPEN_ACCESS_KEY_ENV, SERIES_ID

DEV_DIR = src.PREFLIGHT / "kr-grid-03-dev"
PROTOCOL_PATH = ROOT / "docs/STAGE01_KR_GRID_03_PROTOCOL.md"
GLICKO2_Q = 400.0 / math.log(10.0)  # 173.71779276130073
COMFORT_PRIOR_GAMES = 5.0
COMFORT_BASE_SHARE = 0.08
PC_WR_PRIOR = 6.0
CHAMP_WR_PRIOR = 10.0
WR_PRIOR = 6.0
RD_THRESH_GRID = (260.0, 300.0, 340.0, 380.0, 420.0, 460.0)
WF088_LAST_ELIGIBLE_UTC = "2026-11-14T19:00:00Z"

G_MODEL_SPECS: tuple[tuple[str, str, str], ...] = (
    ("B0_side", "logistic", "X0"),
    ("G1_team_lr", "logistic", "X1"),
    ("G1_team_cb", "catboost", "X1"),
    ("G2_player_lr", "logistic", "X2"),
    ("G2_player_cb", "catboost", "X2"),
    ("G3_hybrid_lr", "logistic", "X3"),
    ("G3_hybrid_cb", "catboost", "X3"),
    ("G4_hybrid_draft_lr", "logistic", "X4"),
    ("G4_hybrid_draft_cb", "catboost", "X4"),
)


# ---------------------------------------------------------------------------
# Pure Glicko-2 + Continuous-Time Ornstein-Uhlenbeck Decay Primitives
# ---------------------------------------------------------------------------


def glicko2_g(phi: float) -> float:
    return 1.0 / math.sqrt(1.0 + 3.0 * phi * phi / (math.pi * math.pi))


def glicko2_g_scaled(phi_pair: float, rd_scale: float = 1.0) -> float:
    return glicko2_g(rd_scale * phi_pair)


@dataclass
class DecayedRating:
    mu: float = 0.0
    phi: float = 350.0 / GLICKO2_Q
    sigma: float = 0.06
    w_eff: float = 0.0
    n_eff: float = 0.0
    last_at: datetime | None = None


def evolve_rating(
    rating: DecayedRating | None,
    as_of: datetime,
    *,
    half_life_days: float,
    phi_init: float,
) -> tuple[float, float, float, float]:
    """Advance rating across inactivity using continuous-time OU decay.

    Returns (mu_eff, phi_eff, w_eff, n_eff).
    As dt -> infinity, mu_eff -> 0, phi_eff -> phi_init, w_eff -> 0, n_eff -> 0.
    """
    if rating is None or rating.last_at is None:
        return 0.0, phi_init, 0.0, 0.0
    dt_days = max(0.0, (as_of - rating.last_at).total_seconds() / 86400.0)
    decay = (0.5 ** (dt_days / half_life_days)) if half_life_days > 0 else 1.0
    mu_eff = rating.mu * decay
    var_eff = (decay * rating.phi) ** 2 + (1.0 - decay * decay) * (phi_init ** 2)
    phi_eff = min(phi_init, math.sqrt(max(0.0, var_eff)))
    return mu_eff, phi_eff, rating.w_eff * decay, rating.n_eff * decay


def _illinois_volatility(phi: float, sigma: float, delta: float, v: float, tau: float) -> float:
    """Standard Glicko-2 Step 5 volatility update using bounded Illinois root-finding."""
    a = math.log(max(sigma * sigma, 1e-12))
    tau2 = tau * tau
    phi2 = phi * phi
    delta2 = delta * delta

    def f(x: float) -> float:
        ex = math.exp(max(-40.0, min(40.0, x)))
        denom = phi2 + v + ex
        return (ex * (delta2 - phi2 - v - ex)) / (2.0 * denom * denom) - (x - a) / tau2

    A = a
    if delta2 > phi2 + v:
        B = math.log(delta2 - phi2 - v)
    else:
        k = 1
        while k <= 50 and f(a - k * tau) < 0.0:
            k += 1
        B = a - k * tau

    fA = f(A)
    fB = f(B)
    for _ in range(60):
        if abs(B - A) <= 1e-6:
            break
        if abs(fB - fA) <= 1e-15:
            break
        C = A + (A - B) * fA / (fB - fA)
        fC = f(C)
        if fC * fB <= 0.0:
            A, fA = B, fB
        else:
            fA *= 0.5
        B, fB = C, fC
    sigma_new = math.exp(0.5 * A)
    return max(0.01, min(0.5, sigma_new))


def glicko2_update_single(
    rating: DecayedRating | None,
    opp_mu: float,
    opp_phi: float,
    score: float,
    match_at: datetime,
    *,
    half_life_days: float,
    phi_init: float,
    tau: float = 0.5,
    phi_min: float = 0.15,
) -> DecayedRating:
    """Apply one Glicko-2 update after OU inactivity evolution."""
    mu_eff, phi_eff, w_eff, n_eff = evolve_rating(
        rating, match_at, half_life_days=half_life_days, phi_init=phi_init
    )
    sigma_cur = rating.sigma if rating is not None else 0.06
    g_opp = glicko2_g(opp_phi)
    z = max(-30.0, min(30.0, g_opp * (mu_eff - opp_mu)))
    expected = 1.0 / (1.0 + math.exp(-z))
    v = 1.0 / max(1e-9, g_opp * g_opp * expected * (1.0 - expected))
    delta = v * g_opp * (score - expected)
    sigma_new = _illinois_volatility(phi_eff, sigma_cur, delta, v, tau)
    phi_star = min(phi_init, math.sqrt(phi_eff * phi_eff + sigma_new * sigma_new))
    phi_new = max(phi_min, min(phi_init, 1.0 / math.sqrt(1.0 / (phi_star * phi_star) + 1.0 / v)))
    mu_new = mu_eff + (phi_new * phi_new) * g_opp * (score - expected)
    return DecayedRating(
        mu=mu_new,
        phi=phi_new,
        sigma=sigma_new,
        w_eff=w_eff + score,
        n_eff=n_eff + 1.0,
        last_at=match_at,
    )


# ---------------------------------------------------------------------------
# Active 5-Player Roster Extraction Parity (Starter Archives & Series State)
# ---------------------------------------------------------------------------


def extract_starter_roster(map_record: dict[str, Any], team_id: str) -> list[tuple[str, str]]:
    """Extract deterministic active (player_id, champion_name) roster from starter map record.

    Filters out inactive bench entries lacking champion_name (preserving exact 5-player
    parity across starter archives and Series State).
    """
    raw_team = (map_record.get("p1_players") or {}).get(team_id) or {}
    active: list[tuple[str, str]] = []
    fallback: list[tuple[str, str]] = []
    for pid_raw, info in sorted(raw_team.items()):
        pid = str(pid_raw or "").strip()
        if not pid or not isinstance(info, dict):
            continue
        cname = str(info.get("champion_name") or "").strip()
        fallback.append((pid, cname))
        if cname:
            active.append((pid, cname))
    return active if len(active) >= 5 else (active or fallback)


def extract_series_state_roster(raw_team: dict[str, Any]) -> list[tuple[str, str]]:
    """Extract deterministic active (player_id, champion_name) roster from Series State team."""
    active: list[tuple[str, str]] = []
    fallback: list[tuple[str, str]] = []
    for pl in raw_team.get("players") or []:
        if not isinstance(pl, dict):
            continue
        pid = str(pl.get("id") or "").strip()
        if not pid:
            continue
        ch = pl.get("character") or {}
        cname = str(ch.get("name") or "").strip() if isinstance(ch, dict) else ""
        fallback.append((pid, cname))
        if cname:
            active.append((pid, cname))
    active.sort()
    fallback.sort()
    return active if len(active) >= 5 else (active or fallback)


def attach_rosters_to_starter_maps(all_maps: list[dict[str, Any]]) -> None:
    """Attach canonical `blue_roster` and `red_roster` lists to starter map dicts in place."""
    for m in all_maps:
        if not m.get("outcome_valid"):
            continue
        m["blue_roster"] = extract_starter_roster(m, m["team_blue"])
        m["red_roster"] = extract_starter_roster(m, m["team_red"])


def load_opened_wf088_with_rosters(holdout_dir: Path | None = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Load the 56 already-opened WF-088 eligible series and attach active 5-player rosters."""
    hdir = holdout_dir or kh.HOLDOUT_DIR
    parsed_h = json.loads((hdir / "parsed_holdout_series.json").read_text(encoding="utf-8"))
    raw_h = json.loads((hdir / "raw_series_states.json").read_text(encoding="utf-8"))
    raw_by_sid = {str(r["candidate"]["series_id"]): r["seriesState"] for r in raw_h if r.get("seriesState")}

    eligible_series: list[dict[str, Any]] = []
    valid_maps: list[dict[str, Any]] = []
    for s in parsed_h:
        if not s.get("eligible"):
            continue
        sid = str(s["series_id"])
        raw_st = raw_by_sid[sid]
        raw_games = {int(g["sequenceNumber"]): g for g in raw_st.get("games") or []}
        s_copy = dict(s)
        enriched_maps: list[dict[str, Any]] = []
        for m in s["maps"]:
            m_copy = dict(m)
            if m_copy.get("outcome_valid"):
                rg = raw_games[int(m_copy["game_number"])]
                by_tid = {str(t["id"]): t for t in rg.get("teams") or []}
                m_copy["blue_roster"] = extract_series_state_roster(by_tid[m_copy["team_blue"]])
                m_copy["red_roster"] = extract_series_state_roster(by_tid[m_copy["team_red"]])
                valid_maps.append(m_copy)
            enriched_maps.append(m_copy)
        s_copy["maps"] = enriched_maps
        eligible_series.append(s_copy)
    valid_maps.sort(key=lambda m: (k2.parse_utc(m["as_of"]), m["series_id"], m["game_number"]))
    return eligible_series, valid_maps


# ---------------------------------------------------------------------------
# Strictly +24h Embargoed PlayerTeamState (heapq min-heap)
# ---------------------------------------------------------------------------


class PlayerTeamState:
    """Strictly +24h embargoed state for team & player Glicko-2 and decayed comfort/WR."""

    def __init__(
        self,
        *,
        half_life_days: float = 120.0,
        init_rd: float = 350.0,
        tau: float = 0.5,
        wr_prior: float = WR_PRIOR,
    ) -> None:
        self.half_life_days = float(half_life_days)
        self.init_rd = float(init_rd)
        self.phi_init = self.init_rd / GLICKO2_Q
        self.tau = float(tau)
        self.wr_prior = float(wr_prior)

        self.team_ratings: dict[str, DecayedRating] = {}
        self.player_ratings: dict[str, DecayedRating] = {}
        self.team_raw_maps: Counter[str] = Counter()  # Diagnostic slice tagging ONLY (never a feature)
        self.player_raw_maps: Counter[str] = Counter()
        self.player_champ_stats: dict[tuple[str, str], tuple[float, float, datetime]] = {}
        self.champ_stats: dict[str, tuple[float, float, datetime]] = {}
        self.seen_patches: set[str] = set()
        self.ingested_series: int = 0
        self._heap: list[tuple[datetime, str, int, k2.ReleasedSeries]] = []
        self._heap_seq: int = 0

    def clone(self) -> "PlayerTeamState":
        cloned = copy.deepcopy(self)
        cloned._heap = []
        cloned._heap_seq = 0
        return cloned

    def register_series(self, series_list: list[k2.ReleasedSeries]) -> None:
        for s in series_list:
            self._heap_seq += 1
            heapq.heappush(self._heap, (s.released_at, s.series_id, self._heap_seq, s))

    def advance_to(self, as_of: datetime) -> None:
        cutoff = as_of - EMBARGO
        while self._heap and self._heap[0][0] < cutoff:
            _, _, _, series = heapq.heappop(self._heap)
            self._ingest_series(series)

    def _decay_pair(self, stats: tuple[float, float, datetime] | None, at: datetime) -> tuple[float, float]:
        if stats is None:
            return 0.0, 0.0
        w_eff, n_eff, last_at = stats
        dt_days = max(0.0, (at - last_at).total_seconds() / 86400.0)
        decay = (0.5 ** (dt_days / self.half_life_days)) if self.half_life_days > 0 else 1.0
        return w_eff * decay, n_eff * decay

    def roster_effective(
        self, roster: list[tuple[str, str]], as_of: datetime
    ) -> tuple[float, float, float]:
        """Return (mu_roster, phi_roster, mean_shrunk_wr) for an active team roster."""
        if not roster:
            return 0.0, self.phi_init, 0.5
        mus: list[float] = []
        phi2s: list[float] = []
        wrs: list[float] = []
        for pid, _ in roster:
            mu_p, phi_p, w_p, n_p = evolve_rating(
                self.player_ratings.get(pid),
                as_of,
                half_life_days=self.half_life_days,
                phi_init=self.phi_init,
            )
            mus.append(mu_p)
            phi2s.append(phi_p * phi_p)
            wrs.append((w_p + 0.5 * self.wr_prior) / (n_p + self.wr_prior))
        mu_r = sum(mus) / len(mus)
        phi_r = math.sqrt(sum(phi2s) / len(phi2s))
        wr_r = sum(wrs) / len(wrs)
        return mu_r, phi_r, wr_r

    def team_effective(self, team_id: str, as_of: datetime) -> tuple[float, float, float]:
        """Return (mu_team, phi_team, shrunk_wr) for a team."""
        mu_t, phi_t, w_t, n_t = evolve_rating(
            self.team_ratings.get(team_id),
            as_of,
            half_life_days=self.half_life_days,
            phi_init=self.phi_init,
        )
        wr_t = (w_t + 0.5 * self.wr_prior) / (n_t + self.wr_prior)
        return mu_t, phi_t, wr_t

    def roster_comfort_and_wr(
        self, roster: list[tuple[str, str]], as_of: datetime
    ) -> tuple[float, float, float]:
        """Return (mean_comfort_rate, mean_pc_wr, mean_global_champ_wr), all cold-unbiased."""
        if not roster:
            return COMFORT_BASE_SHARE, 0.5, 0.5
        comforts: list[float] = []
        pc_wrs: list[float] = []
        c_wrs: list[float] = []
        for pid, cname in roster:
            _, _, _, n_p = evolve_rating(
                self.player_ratings.get(pid),
                as_of,
                half_life_days=self.half_life_days,
                phi_init=self.phi_init,
            )
            if cname:
                w_pc, n_pc = self._decay_pair(self.player_champ_stats.get((pid, cname)), as_of)
                w_c, n_c = self._decay_pair(self.champ_stats.get(cname), as_of)
                comforts.append((n_pc + COMFORT_PRIOR_GAMES * COMFORT_BASE_SHARE) / (n_p + COMFORT_PRIOR_GAMES))
                pc_wrs.append((w_pc + 0.5 * PC_WR_PRIOR) / (n_pc + PC_WR_PRIOR))
                c_wrs.append((w_c + 0.5 * CHAMP_WR_PRIOR) / (n_c + CHAMP_WR_PRIOR))
            else:
                comforts.append(COMFORT_BASE_SHARE)
                pc_wrs.append(0.5)
                c_wrs.append(0.5)
        return sum(comforts) / len(comforts), sum(pc_wrs) / len(pc_wrs), sum(c_wrs) / len(c_wrs)

    def _ingest_series(self, series: k2.ReleasedSeries) -> None:
        self.ingested_series += 1
        rel_at = series.released_at
        for m in series.maps:
            if m.get("patch"):
                self.seen_patches.add(m["patch"])
            if not m.get("outcome_valid"):
                continue
            tb, tr = m["team_blue"], m["team_red"]
            y_blue = 1.0 if m["winner_team_id"] == tb else 0.0
            y_red = 1.0 - y_blue
            # Use series release timestamp (or map as_of if earlier) as match anchor
            match_at = k2.parse_utc(m["as_of"]) if m.get("as_of") else rel_at

            # 1. Simultaneous team pre-match states -> symmetric Glicko-2 updates
            mu_b, phi_b, _ = self.team_effective(tb, match_at)
            mu_r, phi_r, _ = self.team_effective(tr, match_at)
            new_b = glicko2_update_single(
                self.team_ratings.get(tb), mu_r, phi_r, y_blue, match_at,
                half_life_days=self.half_life_days, phi_init=self.phi_init, tau=self.tau,
            )
            new_r = glicko2_update_single(
                self.team_ratings.get(tr), mu_b, phi_b, y_red, match_at,
                half_life_days=self.half_life_days, phi_init=self.phi_init, tau=self.tau,
            )
            self.team_ratings[tb] = new_b
            self.team_ratings[tr] = new_r
            self.team_raw_maps[tb] += 1
            self.team_raw_maps[tr] += 1

            # 2. Simultaneous 5-player roster pre-match states -> symmetric player Glicko-2 updates
            blue_roster = m.get("blue_roster") or []
            red_roster = m.get("red_roster") or []
            mu_rb, phi_rb, _ = self.roster_effective(blue_roster, match_at)
            mu_rr, phi_rr, _ = self.roster_effective(red_roster, match_at)

            updated_players: dict[str, DecayedRating] = {}
            for pid, cname in blue_roster:
                updated_players[pid] = glicko2_update_single(
                    self.player_ratings.get(pid), mu_rr, phi_rr, y_blue, match_at,
                    half_life_days=self.half_life_days, phi_init=self.phi_init, tau=self.tau,
                )
            for pid, cname in red_roster:
                updated_players[pid] = glicko2_update_single(
                    self.player_ratings.get(pid), mu_rb, phi_rb, y_red, match_at,
                    half_life_days=self.half_life_days, phi_init=self.phi_init, tau=self.tau,
                )
            for pid, rating_new in updated_players.items():
                self.player_ratings[pid] = rating_new
                self.player_raw_maps[pid] += 1

            # 3. Decayed (player_id, champion) comfort/WR and global champion WR
            for roster, y_side in ((blue_roster, y_blue), (red_roster, y_red)):
                for pid, cname in roster:
                    if not cname:
                        continue
                    w_pc, n_pc = self._decay_pair(self.player_champ_stats.get((pid, cname)), match_at)
                    self.player_champ_stats[(pid, cname)] = (w_pc + y_side, n_pc + 1.0, match_at)
            for picks, y_side in ((m.get("blue_picks") or (), y_blue), (m.get("red_picks") or (), y_red)):
                for cname in picks:
                    if not cname:
                        continue
                    w_c, n_c = self._decay_pair(self.champ_stats.get(cname), match_at)
                    self.champ_stats[cname] = (w_c + y_side, n_c + 1.0, match_at)


# ---------------------------------------------------------------------------
# Strictly Antisymmetric Feature Builders (ZERO exp_diff, ZERO Sparse One-Hots)
# ---------------------------------------------------------------------------


def roster_pair_rd(
    state: PlayerTeamState,
    roster_a: list[tuple[str, str]],
    roster_b: list[tuple[str, str]],
    as_of: datetime,
) -> float:
    """Symmetric combined roster Glicko-2 RD (in rating points): sqrt(RD_A^2 + RD_B^2)."""
    _, phi_a, _ = state.roster_effective(roster_a, as_of)
    _, phi_b, _ = state.roster_effective(roster_b, as_of)
    return GLICKO2_Q * math.sqrt(phi_a * phi_a + phi_b * phi_b)


def antisymmetric_features_g(
    state: PlayerTeamState,
    *,
    team_a: str,
    team_b: str,
    roster_a: list[tuple[str, str]],
    roster_b: list[tuple[str, str]],
    side_a_is_blue: bool,
    as_of: datetime,
    rd_scale: float = 1.0,
    flex_diff: tuple[float, float, float] = (0.0, 0.0, 0.0),
    fearless_used_count: int = 0,
) -> dict[str, np.ndarray]:
    """Compute strictly antisymmetric feature vectors for B0, G1, G2, G3, G4 (ZERO exp_diff)."""
    s = 1.0 if side_a_is_blue else -1.0

    # Team Glicko-2 + decayed WR
    mu_ta, phi_ta, wr_ta = state.team_effective(team_a, as_of)
    mu_tb, phi_tb, wr_tb = state.team_effective(team_b, as_of)
    g_team = glicko2_g_scaled(math.sqrt(phi_ta * phi_ta + phi_tb * phi_tb), rd_scale=rd_scale)
    team_glicko_diff = g_team * (mu_ta - mu_tb)
    team_wr_diff = wr_ta - wr_tb

    # 5-player roster Glicko-2 + decayed WR
    mu_pa, phi_pa, wr_pa = state.roster_effective(roster_a, as_of)
    mu_pb, phi_pb, wr_pb = state.roster_effective(roster_b, as_of)
    g_player = glicko2_g_scaled(math.sqrt(phi_pa * phi_pa + phi_pb * phi_pb), rd_scale=rd_scale)
    player_glicko_diff = g_player * (mu_pa - mu_pb)
    player_wr_diff = wr_pa - wr_pb

    # Compact cold-unbiased draft features
    comf_a, pcwr_a, cwr_a = state.roster_comfort_and_wr(roster_a, as_of)
    comf_b, pcwr_b, cwr_b = state.roster_comfort_and_wr(roster_b, as_of)
    entropy_diff, unassigned_diff, resolved_diff = flex_diff
    fearless_side = s * math.log1p(max(0, fearless_used_count))

    x0 = np.array([s], dtype=np.float64)
    x1 = np.array([s, team_glicko_diff, team_wr_diff], dtype=np.float64)
    x2 = np.array([s, player_glicko_diff, player_wr_diff], dtype=np.float64)
    x3 = np.array([s, team_glicko_diff, team_wr_diff, player_glicko_diff, player_wr_diff], dtype=np.float64)
    x4 = np.array([
        s, team_glicko_diff, team_wr_diff, player_glicko_diff, player_wr_diff,
        comf_a - comf_b, pcwr_a - pcwr_b, cwr_a - cwr_b,
        entropy_diff, unassigned_diff, resolved_diff, fearless_side,
    ], dtype=np.float64)
    return {"X0": x0, "X1": x1, "X2": x2, "X3": x3, "X4": x4}


def precompute_p1_flex_diffs(
    maps: list[dict[str, Any]],
    released_for_priors: list[k2.ReleasedSeries],
    *,
    initial_role_history: list[RoleObservation] | None = None,
) -> list[tuple[float, float, float]]:
    """Precompute strictly +24h embargoed P1 flex (entropy, unassigned, resolved) diffs once."""
    history: list[RoleObservation] = list(initial_role_history or [])
    heap: list[tuple[datetime, str, int, k2.ReleasedSeries]] = []
    for idx, s in enumerate(released_for_priors):
        heapq.heappush(heap, (s.released_at, s.series_id, idx, s))
    out: list[tuple[float, float, float]] = []
    cache_key: tuple[int, datetime] | None = None
    cache_priors: dict[str, Any] | None = None
    for m in maps:
        as_of = k2.parse_utc(m["as_of"])
        cutoff = as_of - EMBARGO
        while heap and heap[0][0] < cutoff:
            _, _, _, ser = heapq.heappop(heap)
            for sm in ser.maps:
                for obs in sm.get("role_observations", ()):
                    history.append(RoleObservation(obs["player_id"], obs["champion_name"], obs["role"], ser.released_at))
            cache_key = None
        if not m.get("draft_complete"):
            out.append((0.0, 0.0, 0.0))
            continue
        key = (len(history), as_of)
        if cache_key != key:
            cache_priors = build_priors(history, as_of)
            cache_key = key
        assert cache_priors is not None
        flex_b = resolve_flex([(None, c) for c in m["blue_picks"]], cache_priors)
        flex_r = resolve_flex([(None, c) for c in m["red_picks"]], cache_priors)
        out.append((
            float(flex_b.entropy_bits) - float(flex_r.entropy_bits),
            float(flex_b.unassigned_mass) - float(flex_r.unassigned_mass),
            (1.0 if flex_b.status == "RESOLVED" else 0.0) - (1.0 if flex_r.status == "RESOLVED" else 0.0),
        ))
    return out


# ---------------------------------------------------------------------------
# Part A — Quantitative Post-Mortem on Starter (745) vs WF-088 (56 Opened)
# ---------------------------------------------------------------------------


def _connected_components(adj: dict[str, set[str]], nodes: set[str]) -> list[set[str]]:
    vis: set[str] = set()
    comps: list[set[str]] = []
    for n in sorted(nodes):
        if n in vis:
            continue
        q = deque([n])
        vis.add(n)
        comp: set[str] = set()
        while q:
            u = q.popleft()
            comp.add(u)
            for v in adj.get(u, ()):
                if v not in vis:
                    vis.add(v)
                    q.append(v)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    return comps


def run_part_a_postmortem(
    starter_valid_maps: list[dict[str, Any]],
    wf088_eligible_series: list[dict[str, Any]],
    wf088_valid_maps: list[dict[str, Any]],
) -> dict[str, Any]:
    """Aggregate-only Part A post-mortem (zero raw IDs, zero network calls)."""
    starter_teams: set[str] = set()
    starter_players: set[str] = set()
    starter_team_last: dict[str, datetime] = {}
    starter_player_last: dict[str, datetime] = {}
    starter_team_rosters: dict[str, list[frozenset[str]]] = defaultdict(list)
    starter_adj: dict[str, set[str]] = defaultdict(set)
    starter_raw_pcounts: Counter[int] = Counter()
    starter_active_pcounts: Counter[int] = Counter()

    for m in starter_valid_maps:
        dt = k2.parse_utc(m["as_of"])
        tb, tr = m["team_blue"], m["team_red"]
        starter_teams.update((tb, tr))
        starter_team_last[tb] = max(dt, starter_team_last.get(tb, dt))
        starter_team_last[tr] = max(dt, starter_team_last.get(tr, dt))
        starter_adj[tb].add(tr)
        starter_adj[tr].add(tb)
        for tid, rkey in ((tb, "blue_roster"), (tr, "red_roster")):
            raw_p = (m.get("p1_players") or {}).get(tid) or {}
            starter_raw_pcounts[len(raw_p)] += 1
            active_r = m[rkey]
            starter_active_pcounts[len(active_r)] += 1
            pids = frozenset(pid for pid, _ in active_r)
            starter_team_rosters[tid].append(pids)
            for pid in pids:
                starter_players.add(pid)
                starter_player_last[pid] = max(dt, starter_player_last.get(pid, dt))

    team_overlap = Counter()
    lineup_seen_hist = Counter()
    h_teams: set[str] = set()
    h_players: set[str] = set()
    h_adj: dict[str, set[str]] = defaultdict(set)
    player_maps_seen = 0
    player_maps_total = 0
    h_active_pcounts: Counter[int] = Counter()
    roster_cont: list[float] = []
    team_days_gap: list[float] = []
    player_days_gap: list[float] = []
    cold_team_player_maps_seen = 0
    cold_team_player_maps_total = 0

    for m in wf088_valid_maps:
        dt = k2.parse_utc(m["as_of"])
        tb, tr = m["team_blue"], m["team_red"]
        h_teams.update((tb, tr))
        h_adj[tb].add(tr)
        h_adj[tr].add(tb)
        team_overlap[int(tb in starter_teams) + int(tr in starter_teams)] += 1
        seen_in_map = 0
        for tid, rkey in ((tb, "blue_roster"), (tr, "red_roster")):
            roster = m[rkey]
            h_active_pcounts[len(roster)] += 1
            pids = {pid for pid, _ in roster}
            h_players.update(pids)
            is_team_seen = tid in starter_teams
            for pid in pids:
                player_maps_total += 1
                if not is_team_seen:
                    cold_team_player_maps_total += 1
                if pid in starter_players:
                    player_maps_seen += 1
                    seen_in_map += 1
                    player_days_gap.append((dt - starter_player_last[pid]).total_seconds() / 86400.0)
                    if not is_team_seen:
                        cold_team_player_maps_seen += 1
            if is_team_seen:
                team_days_gap.append((dt - starter_team_last[tid]).total_seconds() / 86400.0)
                last_r = starter_team_rosters[tid][-1]
                roster_cont.append(len(pids & last_r) / max(len(pids), 1))
        lineup_seen_hist[seen_in_map] += 1

    # Graph connectivity & starter components
    s_comps = _connected_components(starter_adj, starter_teams)
    h_comps = _connected_components(h_adj, h_teams)
    comb_adj: dict[str, set[str]] = defaultdict(set)
    for u, vs in starter_adj.items():
        comb_adj[u].update(vs)
    for u, vs in h_adj.items():
        comb_adj[u].update(vs)
    c_comps = _connected_components(comb_adj, starter_teams | h_teams)
    t2c = {t: idx for idx, comp in enumerate(s_comps) for t in comp}

    # Load frozen KR-GRID-02 bundle (read-only) for exact ablation & component Elo diagnostics
    frozen = kh.load_frozen_bundle(kh.FROZEN_DIR)
    st_static = kh.deserialize_prequential_state(frozen["state_payload"])

    comp_profiles = []
    for idx, comp in enumerate(s_comps):
        elos = [st_static.elo[t] for t in comp]
        dates = sorted(starter_team_last[t].strftime("%Y-%m-%d") for t in comp)
        comp_profiles.append({
            "component_rank": idx + 1,
            "n_teams": len(comp),
            "elo_min": round(float(min(elos)), 1),
            "elo_max": round(float(max(elos)), 1),
            "elo_std": round(float(np.std(elos)), 1),
            "last_seen_min_date": dates[0],
            "last_seen_max_date": dates[-1],
        })

    # Starter-warm (n=35) same-component vs cross-component and fresh vs stale Elo AUC
    warm35_buckets: dict[str, tuple[list[float], list[float]]] = {
        "same_starter_component": ([], []),
        "cross_starter_component": ([], []),
        "fresh_le_180d": ([], []),
        "stale_gt_180d": ([], []),
    }
    direct_h2h = 0
    shared_opp = 0
    for m in wf088_valid_maps:
        tb, tr = m["team_blue"], m["team_red"]
        if tb in starter_teams and tr in starter_teams:
            ed = (st_static.elo[tb] - st_static.elo[tr]) / st_static.elo_scale
            y = 1.0 if m["winner_team_id"] == tb else 0.0
            dt = k2.parse_utc(m["as_of"])
            max_gap = max((dt - starter_team_last[tb]).total_seconds(), (dt - starter_team_last[tr]).total_seconds()) / 86400.0
            if tr in starter_adj[tb]:
                direct_h2h += 1
            if starter_adj[tb] & starter_adj[tr]:
                shared_opp += 1
            ckey = "same_starter_component" if t2c[tb] == t2c[tr] else "cross_starter_component"
            warm35_buckets[ckey][0].append(y)
            warm35_buckets[ckey][1].append(ed)
            gkey = "fresh_le_180d" if max_gap <= 180.0 else "stale_gt_180d"
            warm35_buckets[gkey][0].append(y)
            warm35_buckets[gkey][1].append(ed)

    warm35_diag = {}
    for kname, (ys, scores) in warm35_buckets.items():
        warm35_diag[kname] = {
            "n_maps": len(ys),
            "elo_auc": round(float(roc_auc_score(ys, scores)), 4) if len(set(ys)) == 2 else None,
        }

    # Feature contributions & zero-out ablations on WF-088 (OPENED_DIAGNOSTIC)
    b1_lr, cal_lr, _ = frozen["m01_models"]["B1_lr"]
    b1_cb, cal_cb, _ = frozen["m01_models"]["B1_cb"]
    feat_names = ("side", "elo_diff", "wr_diff", "exp_diff")
    ablation_by_regime: dict[str, Any] = {}
    for regime in ("WALK_FORWARD_24H_EMBARGO", "STATIC_STARTER_STATE"):
        st = kh.deserialize_prequential_state(frozen["state_payload"])
        rel = [k2.ReleasedSeries(s["series_id"], k2.parse_utc(s["released_at"]), s["maps"]) for s in wf088_eligible_series]
        st.register_series(rel if regime == "WALK_FORWARD_24H_EMBARGO" else [])
        X1_rows, y_rows, cold_rows = [], [], []
        for m in wf088_valid_maps:
            st.advance_to(k2.parse_utc(m["as_of"]))
            tb, tr = m["team_blue"], m["team_red"]
            X1_rows.append(k2.antisymmetric_features_b1(st, tb, tr, True))
            y_rows.append(1.0 if m["winner_team_id"] == tb else 0.0)
            cold_rows.append(min(st.team_maps[tb], st.team_maps[tr]) == 0)
        X1 = np.vstack(X1_rows)
        y = np.asarray(y_rows, dtype=np.float64)
        cold = np.asarray(cold_rows, dtype=bool)
        warm = ~cold

        contribs: dict[str, Any] = {}
        for sub_name, mask in (("overall", np.ones(len(y), dtype=bool)), ("warm", warm), ("cold", cold)):
            sub_d = {}
            for j, fn in enumerate(feat_names):
                term = cal_lr.scale * b1_lr.weights[j] * X1[mask, j]
                u_auc = float(roc_auc_score(y[mask], X1[mask, j])) if j > 0 and np.std(X1[mask, j]) > 0 else 0.5
                sub_d[fn] = {
                    "mean_abs_cal_logit": round(float(np.mean(np.abs(term))), 4),
                    "std_cal_logit": round(float(np.std(term)), 4),
                    "univariate_auc": round(u_auc, 4),
                }
            contribs[sub_name] = sub_d

        ablations: dict[str, dict[str, Any]] = {"B1_lr": {}, "B1_cb": {}}
        for mname, mod, cal in (("B1_lr", b1_lr, cal_lr), ("B1_cb", b1_cb, cal_cb)):
            for label, zero_cols in (
                ("full_side_elo_wr_exp", ()),
                ("drop_exp_diff", (3,)),
                ("drop_elo_diff", (1,)),
                ("drop_wr_diff", (2,)),
                ("side_elo_only", (2, 3)),
                ("side_wr_only", (1, 3)),
                ("side_exp_only", (1, 2)),
            ):
                Xa = X1.copy()
                for c in zero_cols:
                    Xa[:, c] = 0.0
                p = cal.transform(mod.predict_proba(Xa))
                ablations[mname][label] = {
                    "overall": k2._eval_binary(y, p),
                    "warm": k2._eval_binary(y[warm], p[warm]),
                    "cold": k2._eval_binary(y[cold], p[cold]),
                }
        ablation_by_regime[regime] = {
            "n_maps": int(len(y)),
            "n_warm": int(np.sum(warm)),
            "n_cold": int(np.sum(cold)),
            "b1_lr_feature_contributions": contribs,
            "zero_out_ablations": ablations,
        }

    return kh._clean_nonfinite({
        "evaluation_regime": "OPENED_DIAGNOSTIC",
        "confirmatory": False,
        "identity_overlap": {
            "starter_valid_maps": len(starter_valid_maps),
            "starter_unique_teams": len(starter_teams),
            "starter_unique_players": len(starter_players),
            "starter_raw_team_map_player_counts": {str(k): v for k, v in sorted(starter_raw_pcounts.items())},
            "starter_active_team_map_player_counts": {str(k): v for k, v in sorted(starter_active_pcounts.items())},
            "wf088_eligible_series": len(wf088_eligible_series),
            "wf088_valid_maps": len(wf088_valid_maps),
            "wf088_active_team_map_player_counts": {str(k): v for k, v in sorted(h_active_pcounts.items())},
            "wf088_unique_teams": len(h_teams),
            "wf088_teams_seen_in_starter": len(h_teams & starter_teams),
            "wf088_teams_seen_pct": round(100.0 * len(h_teams & starter_teams) / max(len(h_teams), 1), 1),
            "wf088_unique_players": len(h_players),
            "wf088_players_seen_in_starter": len(h_players & starter_players),
            "wf088_players_seen_pct": round(100.0 * len(h_players & starter_players) / max(len(h_players), 1), 1),
            "team_overlap_per_map": {
                "0_of_2": team_overlap[0],
                "1_of_2": team_overlap[1],
                "2_of_2": team_overlap[2],
            },
            "player_maps_seen_in_starter": player_maps_seen,
            "player_maps_total": player_maps_total,
            "player_maps_seen_pct": round(100.0 * player_maps_seen / max(player_maps_total, 1), 1),
            "cold_team_player_maps_seen_in_starter": cold_team_player_maps_seen,
            "cold_team_player_maps_total": cold_team_player_maps_total,
            "cold_team_player_maps_seen_pct": round(100.0 * cold_team_player_maps_seen / max(cold_team_player_maps_total, 1), 1),
            "lineup_10p_seen_histogram": {str(k): v for k, v in sorted(lineup_seen_hist.items())},
            "maps_with_ge_5_of_10_players_seen": sum(v for k, v in lineup_seen_hist.items() if k >= 5),
            "maps_with_10_of_10_players_seen": lineup_seen_hist[10],
            "maps_with_0_of_10_players_seen": lineup_seen_hist[0],
            "roster_continuity_starter_seen_team_maps": {
                "n_team_maps": len(roster_cont),
                "mean_overlap": round(float(np.mean(roster_cont)), 4) if roster_cont else None,
                "median_overlap": round(float(np.median(roster_cont)), 4) if roster_cont else None,
                "exact_5_of_5": sum(1 for x in roster_cont if x >= 0.999),
                "at_least_3_of_5": sum(1 for x in roster_cont if x >= 0.6),
                "zero_of_5": sum(1 for x in roster_cont if x == 0.0),
            },
        },
        "staleness_and_connectivity": {
            "warm_team_days_since_last_starter": {
                "n_team_maps": len(team_days_gap),
                "median_days": round(float(np.median(team_days_gap)), 1),
                "p25_days": round(float(np.percentile(team_days_gap, 25)), 1),
                "p75_days": round(float(np.percentile(team_days_gap, 75)), 1),
                "max_days": round(float(np.max(team_days_gap)), 1),
            },
            "warm_player_days_since_last_starter": {
                "n_player_maps": len(player_days_gap),
                "median_days": round(float(np.median(player_days_gap)), 1),
                "p25_days": round(float(np.percentile(player_days_gap, 25)), 1),
                "p75_days": round(float(np.percentile(player_days_gap, 75)), 1),
                "max_days": round(float(np.max(player_days_gap)), 1),
            },
            "starter_components": comp_profiles,
            "holdout_component_sizes": [len(c) for c in h_comps],
            "combined_component_sizes": [len(c) for c in c_comps],
            "both_team_seen_maps_n": team_overlap[2],
            "both_team_seen_direct_starter_h2h": direct_h2h,
            "both_team_seen_shared_starter_opponent": shared_opp,
            "starter_warm_35_breakdown": warm35_diag,
        },
        "ablation_by_regime": ablation_by_regime,
    })


# ---------------------------------------------------------------------------
# Part B — KR-GRID-03 (M01-v3) Training, Calibration, Gating & Evaluation
# ---------------------------------------------------------------------------


def select_rd_threshold_on_cal(
    y_cal: np.ndarray,
    p_model_cal: np.ndarray,
    p_b0_cal: np.ndarray,
    rd_cal: np.ndarray,
    *,
    grid: tuple[float, ...] = RD_THRESH_GRID,
    min_coverage: float = 0.50,
) -> dict[str, Any]:
    """Select symmetric RD threshold on `cal` ONLY minimizing gated log loss."""
    best_thresh = float(grid[-1])
    best_ll = float("inf")
    best_cov = 0.0
    evaluated = []
    for thr in grid:
        mask = rd_cal <= thr
        cov = float(np.mean(mask)) if len(rd_cal) else 0.0
        p_gated = np.where(mask, p_model_cal, p_b0_cal)
        ll = float(log_loss(y_cal, p_gated, labels=[0, 1])) if len(y_cal) else float("nan")
        evaluated.append({"rd_threshold": float(thr), "cal_coverage": round(cov, 4), "cal_gated_ll": round(ll, 6)})
        if cov >= min_coverage and ll < best_ll - 1e-12:
            best_ll = ll
            best_thresh = float(thr)
            best_cov = cov
    # Fallback if no grid value achieved min_coverage
    if best_ll == float("inf") and evaluated:
        best_row = min(evaluated, key=lambda r: r["cal_gated_ll"])
        best_thresh = best_row["rd_threshold"]
        best_ll = best_row["cal_gated_ll"]
        best_cov = best_row["cal_coverage"]
    return {
        "rd_threshold": best_thresh,
        "cal_coverage": round(best_cov, 4),
        "cal_gated_log_loss": round(best_ll, 6),
        "grid_trace": evaluated,
    }


def _build_starter_feature_splits(
    valid_maps: list[dict[str, Any]],
    released: list[k2.ReleasedSeries],
    flex_diffs: list[tuple[float, float, float]],
    *,
    half_life_days: float,
    init_rd: float,
    tau: float,
    rd_scale: float,
) -> tuple[dict[str, dict[str, Any]], PlayerTeamState]:
    st = PlayerTeamState(half_life_days=half_life_days, init_rd=init_rd, tau=tau)
    st.register_series(released)
    rows: dict[str, dict[str, list[Any]]] = {
        sp: {
            "X0": [], "X1": [], "X2": [], "X3": [], "X4": [],
            "y": [], "sid": [], "cold_team": [], "seen_patch": [], "rd_pair_roster": [],
        }
        for sp in k2.SPLITS
    }
    for m, fdiff in zip(valid_maps, flex_diffs):
        as_of = k2.parse_utc(m["as_of"])
        st.advance_to(as_of)
        tb, tr = m["team_blue"], m["team_red"]
        rb, rr = m["blue_roster"], m["red_roster"]
        sp = m["split"]
        feats = antisymmetric_features_g(
            st,
            team_a=tb,
            team_b=tr,
            roster_a=rb,
            roster_b=rr,
            side_a_is_blue=True,
            as_of=as_of,
            rd_scale=rd_scale,
            flex_diff=fdiff,
            fearless_used_count=len(m["fearless_prior_picks"]),
        )
        for xk in ("X0", "X1", "X2", "X3", "X4"):
            rows[sp][xk].append(feats[xk])
        rows[sp]["y"].append(1.0 if m["winner_team_id"] == tb else 0.0)
        rows[sp]["sid"].append(m["series_id"])
        rows[sp]["cold_team"].append(min(st.team_raw_maps[tb], st.team_raw_maps[tr]) == 0)
        rows[sp]["seen_patch"].append(bool(m["patch"] and m["patch"] in st.seen_patches))
        rows[sp]["rd_pair_roster"].append(roster_pair_rd(st, rb, rr, as_of))

    # Advance remaining starter series past +24h embargo to produce frozen end-of-starter state
    max_rel = max(s.released_at for s in released)
    st.advance_to(max_rel + EMBARGO + timedelta(seconds=1))
    assert st.ingested_series == len(released)

    out: dict[str, dict[str, Any]] = {}
    for sp in k2.SPLITS:
        out[sp] = {
            **{xk: np.vstack(rows[sp][xk]) if rows[sp][xk] else np.zeros((0, 1)) for xk in ("X0", "X1", "X2", "X3", "X4")},
            "y": np.asarray(rows[sp]["y"], dtype=np.float64),
            "sid": rows[sp]["sid"],
            "cold_team": np.asarray(rows[sp]["cold_team"], dtype=bool),
            "seen_patch": np.asarray(rows[sp]["seen_patch"], dtype=bool),
            "rd_pair_roster": np.asarray(rows[sp]["rd_pair_roster"], dtype=np.float64),
        }
    return out, st


def _score_model_bundle(
    models: dict[str, tuple[Any, k2.SymmetricCalibrator, str, float]],
    data: dict[str, Any],
    *,
    extra_ref_preds: dict[str, np.ndarray] | None = None,
) -> dict[str, Any]:
    """Score B0 + G1–G4 on one evaluation split (full coverage, selective slice, gated 100%)."""
    y = data["y"]
    sids = data["sid"]
    cold = data["cold_team"]
    warm = ~cold
    seen_p = data["seen_patch"]
    rd_pair = data["rd_pair_roster"]

    preds_full: dict[str, np.ndarray] = {}
    preds_gated: dict[str, np.ndarray] = {}
    max_sym_full: dict[str, float] = {}
    max_sym_gated: dict[str, float] = {}

    # Score B0 first so gating can fall back to B0_side
    mod_b0, cal_b0, xk_b0, _ = models["B0_side"]
    p_b0_pos = cal_b0.transform(mod_b0.predict_proba(data[xk_b0]))
    p_b0_neg = cal_b0.transform(mod_b0.predict_proba(-data[xk_b0]))

    metrics: dict[str, Any] = {}
    for name, (mod, cal, xk, rd_thr) in models.items():
        X = data[xk]
        p_pos = cal.transform(mod.predict_proba(X))
        p_neg = cal.transform(mod.predict_proba(-X))
        sym_full = float(np.max(np.abs((p_pos + p_neg) - 1.0))) if len(X) else 0.0
        preds_full[name] = p_pos
        max_sym_full[name] = sym_full

        high_mask = rd_pair <= rd_thr
        p_g_pos = np.where(high_mask, p_pos, p_b0_pos)
        p_g_neg = np.where(high_mask, p_neg, p_b0_neg)
        sym_gated = float(np.max(np.abs((p_g_pos + p_g_neg) - 1.0))) if len(X) else 0.0
        preds_gated[name] = p_g_pos
        max_sym_gated[name] = sym_gated

        metrics[name] = {
            "overall": k2._eval_binary(y, p_pos),
            "subgroups": {
                "warm_team": k2._eval_binary(y[warm], p_pos[warm]),
                "cold_team": k2._eval_binary(y[cold], p_pos[cold]),
                "seen_patch": k2._eval_binary(y[seen_p], p_pos[seen_p]),
                "unseen_patch": k2._eval_binary(y[~seen_p], p_pos[~seen_p]),
            },
            "selective_policy": {
                "rd_threshold": float(rd_thr),
                "high_support_n_maps": int(np.sum(high_mask)),
                "high_support_coverage_pct": round(100.0 * float(np.mean(high_mask)), 1) if len(high_mask) else 0.0,
                "high_support_model": k2._eval_binary(y[high_mask], p_pos[high_mask]),
                "high_support_b0_side": k2._eval_binary(y[high_mask], p_b0_pos[high_mask]),
                "abstain_low_support_n_maps": int(np.sum(~high_mask)),
                "gated_100pct": k2._eval_binary(y, p_g_pos),
                "gated_100pct_warm": k2._eval_binary(y[warm], p_g_pos[warm]),
                "gated_100pct_cold": k2._eval_binary(y[cold], p_g_pos[cold]),
            },
        }

    # Paired 2,000-draw series-clustered bootstrap vs B0_side (and optional KR-GRID-02 refs)
    per_ll_full = {n: -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)) for n, p in preds_full.items()}
    per_br_full = {n: (p - y) ** 2 for n, p in preds_full.items()}
    per_ll_gated = {n: -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)) for n, p in preds_gated.items()}
    per_br_gated = {n: (p - y) ** 2 for n, p in preds_gated.items()}

    if extra_ref_preds:
        for rname, rp in extra_ref_preds.items():
            per_ll_full[rname] = -(y * np.log(rp) + (1.0 - y) * np.log(1.0 - rp))
            per_br_full[rname] = (rp - y) ** 2

    paired_vs_b0: dict[str, Any] = {}
    paired_gated_vs_b0: dict[str, Any] = {}
    paired_vs_refs: dict[str, Any] = {}
    for name in models:
        if name == "B0_side":
            continue
        paired_vs_b0[f"{name}_minus_B0_side"] = {
            "log_loss": k2.series_clustered_bootstrap(sids, per_ll_full[name] - per_ll_full["B0_side"]),
            "brier": k2.series_clustered_bootstrap(sids, per_br_full[name] - per_br_full["B0_side"]),
        }
        paired_gated_vs_b0[f"{name}_gated_minus_B0_side"] = {
            "log_loss": k2.series_clustered_bootstrap(sids, per_ll_gated[name] - per_ll_full["B0_side"]),
            "brier": k2.series_clustered_bootstrap(sids, per_br_gated[name] - per_br_full["B0_side"]),
        }
        if extra_ref_preds:
            for rname in extra_ref_preds:
                paired_vs_refs[f"{name}_minus_{rname}"] = {
                    "log_loss": k2.series_clustered_bootstrap(sids, per_ll_full[name] - per_ll_full[rname]),
                    "brier": k2.series_clustered_bootstrap(sids, per_br_full[name] - per_br_full[rname]),
                }

    return {
        "n_maps": int(len(y)),
        "n_series": len(set(sids)),
        "warm_team_maps": int(np.sum(warm)),
        "cold_team_maps": int(np.sum(cold)),
        "seen_patch_maps": int(np.sum(seen_p)),
        "unseen_patch_maps": int(np.sum(~seen_p)),
        "orientation_symmetry_max_error_full": max_sym_full,
        "orientation_symmetry_max_error_gated": max_sym_gated,
        "metrics": metrics,
        "paired_bootstrap_vs_b0": paired_vs_b0,
        "paired_bootstrap_gated_vs_b0": paired_gated_vs_b0,
        "paired_bootstrap_vs_kr02_refs": paired_vs_refs,
    }


def _compute_kr02_reference_preds_late_dev(
    starter_valid_maps: list[dict[str, Any]],
    released: list[k2.ReleasedSeries],
    frozen_kr02: dict[str, Any],
) -> dict[str, np.ndarray]:
    """Recompute frozen KR-GRID-02 B1_cb and B2_compact_cb predictions on starter late_dev."""
    elo_k = float(frozen_kr02["manifest"]["m01_m04"]["elo_k"])
    wr_prior = float(frozen_kr02["manifest"]["m01_m04"]["wr_prior"])
    st = k2.PrequentialState(elo_k=elo_k, wr_prior=wr_prior)
    st.register_series(released)
    X1_late, X2c_late = [], []
    for m in starter_valid_maps:
        as_of = k2.parse_utc(m["as_of"])
        st.advance_to(as_of)
        if m["split"] != "late_dev":
            continue
        tb, tr = m["team_blue"], m["team_red"]
        priors = st.role_priors(as_of)
        flex_b = resolve_flex([(None, c) for c in m["blue_picks"]], priors) if m["draft_complete"] else resolve_flex([], priors)
        flex_r = resolve_flex([(None, c) for c in m["red_picks"]], priors) if m["draft_complete"] else resolve_flex([], priors)
        X1_late.append(k2.antisymmetric_features_b1(st, tb, tr, True))
        X2c_late.append(k2.antisymmetric_features_b2_compact(
            st, tb, tr, True, m["blue_picks"], m["red_picks"], flex_b, flex_r, len(m["fearless_prior_picks"])
        ))
    X1 = np.vstack(X1_late)
    X2c = np.vstack(X2c_late)
    b1_cb, cal_b1, _ = frozen_kr02["m01_models"]["B1_cb"]
    b2c_cb, cal_b2c, _ = frozen_kr02["m01_models"]["B2_compact_cb"]
    return {
        "KR02_B1_cb": cal_b1.transform(b1_cb.predict_proba(X1)),
        "KR02_B2_compact_cb": cal_b2c.transform(b2c_cb.predict_proba(X2c)),
    }


def _compute_kr02_reference_preds_wf088(
    wf088_eligible_series: list[dict[str, Any]],
    wf088_valid_maps: list[dict[str, Any]],
    frozen_kr02: dict[str, Any],
    *,
    regime: str,
) -> dict[str, np.ndarray]:
    """Recompute frozen KR-GRID-02 B1_cb and B2_compact_cb predictions on WF-088 (read-only)."""
    st = kh.deserialize_prequential_state(frozen_kr02["state_payload"])
    rel = [k2.ReleasedSeries(s["series_id"], k2.parse_utc(s["released_at"]), s["maps"]) for s in wf088_eligible_series]
    st.register_series(rel if regime == "WALK_FORWARD_24H_EMBARGO" else [])
    X1_rows, X2c_rows = [], []
    for m in wf088_valid_maps:
        as_of = k2.parse_utc(m["as_of"])
        st.advance_to(as_of)
        tb, tr = m["team_blue"], m["team_red"]
        priors = st.role_priors(as_of)
        flex_b = resolve_flex([(None, c) for c in m["blue_picks"]], priors) if m["draft_complete"] else resolve_flex([], priors)
        flex_r = resolve_flex([(None, c) for c in m["red_picks"]], priors) if m["draft_complete"] else resolve_flex([], priors)
        X1_rows.append(k2.antisymmetric_features_b1(st, tb, tr, True))
        X2c_rows.append(k2.antisymmetric_features_b2_compact(
            st, tb, tr, True, m["blue_picks"], m["red_picks"], flex_b, flex_r, len(m["fearless_prior_picks"])
        ))
    X1 = np.vstack(X1_rows)
    X2c = np.vstack(X2c_rows)
    b1_cb, cal_b1, _ = frozen_kr02["m01_models"]["B1_cb"]
    b2c_cb, cal_b2c, _ = frozen_kr02["m01_models"]["B2_compact_cb"]
    return {
        "KR02_B1_cb": cal_b1.transform(b1_cb.predict_proba(X1)),
        "KR02_B2_compact_cb": cal_b2c.transform(b2c_cb.predict_proba(X2c)),
    }


def _build_wf088_features(
    starter_state: PlayerTeamState,
    wf088_eligible_series: list[dict[str, Any]],
    wf088_valid_maps: list[dict[str, Any]],
    flex_diffs: list[tuple[float, float, float]],
    *,
    rd_scale: float,
    regime: str,
) -> dict[str, Any]:
    st = starter_state.clone()
    if regime == "WALK_FORWARD_24H_EMBARGO":
        rel = [k2.ReleasedSeries(s["series_id"], k2.parse_utc(s["released_at"]), s["maps"]) for s in wf088_eligible_series]
        st.register_series(rel)
    rows: dict[str, list[Any]] = {
        "X0": [], "X1": [], "X2": [], "X3": [], "X4": [],
        "y": [], "sid": [], "cold_team": [], "seen_patch": [], "rd_pair_roster": [],
    }
    base_ingested = st.ingested_series
    holdout_ingested_counts: list[int] = []
    for m, fdiff in zip(wf088_valid_maps, flex_diffs):
        as_of = k2.parse_utc(m["as_of"])
        st.advance_to(as_of)
        holdout_ingested_counts.append(st.ingested_series - base_ingested)
        tb, tr = m["team_blue"], m["team_red"]
        rb, rr = m["blue_roster"], m["red_roster"]
        feats = antisymmetric_features_g(
            st,
            team_a=tb,
            team_b=tr,
            roster_a=rb,
            roster_b=rr,
            side_a_is_blue=True,
            as_of=as_of,
            rd_scale=rd_scale,
            flex_diff=fdiff,
            fearless_used_count=len(m["fearless_prior_picks"]),
        )
        for xk in ("X0", "X1", "X2", "X3", "X4"):
            rows[xk].append(feats[xk])
        rows["y"].append(1.0 if m["winner_team_id"] == tb else 0.0)
        rows["sid"].append(m["series_id"])
        rows["cold_team"].append(min(st.team_raw_maps[tb], st.team_raw_maps[tr]) == 0)
        rows["seen_patch"].append(bool(m["patch"] and m["patch"] in st.seen_patches))
        rows["rd_pair_roster"].append(roster_pair_rd(st, rb, rr, as_of))

    return {
        **{xk: np.vstack(rows[xk]) if rows[xk] else np.zeros((0, 1)) for xk in ("X0", "X1", "X2", "X3", "X4")},
        "y": np.asarray(rows["y"], dtype=np.float64),
        "sid": rows["sid"],
        "cold_team": np.asarray(rows["cold_team"], dtype=bool),
        "seen_patch": np.asarray(rows["seen_patch"], dtype=bool),
        "rd_pair_roster": np.asarray(rows["rd_pair_roster"], dtype=np.float64),
        "holdout_ingested_max": max(holdout_ingested_counts) if holdout_ingested_counts else 0,
        "maps_with_prior_holdout_updates": sum(1 for c in holdout_ingested_counts if c > 0),
    }


def run_kr_grid_03(out_dir: Path = DEV_DIR, *, check_metadata: bool = False) -> dict[str, Any]:
    if not HAS_ML_STACK:
        raise RuntimeError("ML research venv (numpy/scipy/sklearn/catboost) required")

    os.umask(0o077)
    out_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    t0 = time.monotonic()

    # Load starter 745 corpus (read-only) and 56 already-opened WF-088 series (read-only)
    series_list, extract_meta = k2.extract_or_load_corpus(workers=4, refresh=False)
    all_maps, released_starter = k2.prepare_modeling_records(series_list)
    attach_rosters_to_starter_maps(all_maps)
    starter_valid_maps = [m for m in all_maps if m["outcome_valid"]]

    wf088_eligible_series, wf088_valid_maps = load_opened_wf088_with_rosters()
    frozen_kr02 = kh.load_frozen_bundle(kh.FROZEN_DIR)

    # Part A: Quantitative Post-Mortem (offline, 0 network calls)
    part_a = run_part_a_postmortem(starter_valid_maps, wf088_eligible_series, wf088_valid_maps)

    # Precompute strictly +24h embargoed P1 flex diffs once for starter and once for WF-088
    starter_flex = precompute_p1_flex_diffs(starter_valid_maps, released_starter)
    starter_role_history = [
        RoleObservation(o["player_id"], o["champion_name"], o["role"], s.released_at)
        for s in released_starter
        for sm in s.maps
        for o in sm.get("role_observations", ())
    ]
    wf088_flex = precompute_p1_flex_diffs(wf088_valid_maps, [], initial_role_history=starter_role_history)

    # Part B: Tune state hyperparameters ONLY on starter `tune` split via G3_hybrid_lr
    best_state_cfg: tuple[float, float, float, float] | None = None
    best_state_ll = float("inf")
    state_grid_trace: list[dict[str, Any]] = []

    for half_life in (60.0, 120.0, 240.0):
        for init_rd in (250.0, 350.0):
            for tau in (0.3, 0.5):
                # Build unscaled state once per (half_life, init_rd, tau) across rd_scale
                for rd_scale in (1.0, 1.5, 2.0):
                    splits, _ = _build_starter_feature_splits(
                        starter_valid_maps, released_starter, starter_flex,
                        half_life_days=half_life, init_rd=init_rd, tau=tau, rd_scale=rd_scale,
                    )
                    best_l2_ll = float("inf")
                    best_l2 = 1.0
                    for l2 in (0.1, 1.0, 5.0, 20.0, 50.0):
                        clf = k2.SymmetricLogistic(l2=l2).fit(splits["train"]["X3"], splits["train"]["y"])
                        ll = float(log_loss(splits["tune"]["y"], clf.predict_proba(splits["tune"]["X3"]), labels=[0, 1]))
                        if ll < best_l2_ll:
                            best_l2_ll = ll
                            best_l2 = l2
                    state_grid_trace.append({
                        "half_life_days": half_life,
                        "init_rd": init_rd,
                        "tau": tau,
                        "rd_scale": rd_scale,
                        "best_l2": best_l2,
                        "tune_g3_lr_ll": round(best_l2_ll, 6),
                    })
                    if best_l2_ll < best_state_ll:
                        best_state_ll = best_l2_ll
                        best_state_cfg = (half_life, init_rd, tau, rd_scale)

    assert best_state_cfg is not None
    hl_best, rd_best, tau_best, rd_scale_best = best_state_cfg
    splits, frozen_starter_state = _build_starter_feature_splits(
        starter_valid_maps, released_starter, starter_flex,
        half_life_days=hl_best, init_rd=rd_best, tau=tau_best, rd_scale=rd_scale_best,
    )

    # Fit each model on `train`, tune estimator regularization on `tune`, calibrate on `cal` ONLY
    fitted_models: dict[str, tuple[Any, k2.SymmetricCalibrator, str, float]] = {}
    selected_hparams: dict[str, Any] = {
        "state": {
            "half_life_days": hl_best,
            "init_rd": rd_best,
            "tau": tau_best,
            "rd_scale": rd_scale_best,
            "wr_prior": WR_PRIOR,
            "tune_g3_lr_ll": round(best_state_ll, 6),
        },
        "models": {},
    }

    # First fit B0_side so selective RD threshold selection on `cal` has B0_side probabilities
    m_b0 = k2.SymmetricLogistic(l2=1e-4).fit(splits["train"]["X0"], splits["train"]["y"])
    cal_b0 = k2.SymmetricCalibrator().fit(m_b0.predict_proba(splits["cal"]["X0"]), splits["cal"]["y"])
    p_b0_cal = cal_b0.transform(m_b0.predict_proba(splits["cal"]["X0"]))
    fitted_models["B0_side"] = (m_b0, cal_b0, "X0", float("inf"))
    selected_hparams["models"]["B0_side"] = {
        "kind": "logistic", "feature_set": "X0", "l2": 1e-4,
        "weights": [float(w) for w in m_b0.weights],
        "cal_scale": round(cal_b0.scale, 6),
        "rd_threshold": None,
    }

    for name, kind, xk in G_MODEL_SPECS:
        if name == "B0_side":
            continue
        X_tr, y_tr = splits["train"][xk], splits["train"]["y"]
        X_tu, y_tu = splits["tune"][xk], splits["tune"]["y"]
        X_ca, y_ca = splits["cal"][xk], splits["cal"]["y"]

        if kind == "logistic":
            best_mod, best_l2, best_ll = None, 1.0, float("inf")
            for l2 in (0.1, 1.0, 5.0, 20.0, 50.0):
                clf = k2.SymmetricLogistic(l2=l2).fit(X_tr, y_tr)
                ll = float(log_loss(y_tu, clf.predict_proba(X_tu), labels=[0, 1]))
                if ll < best_ll:
                    best_ll = ll
                    best_l2 = l2
                    best_mod = clf
            assert best_mod is not None
            cal = k2.SymmetricCalibrator().fit(best_mod.predict_proba(X_ca), y_ca)
            p_ca = cal.transform(best_mod.predict_proba(X_ca))
            rd_sel = select_rd_threshold_on_cal(y_ca, p_ca, p_b0_cal, splits["cal"]["rd_pair_roster"])
            fitted_models[name] = (best_mod, cal, xk, rd_sel["rd_threshold"])
            selected_hparams["models"][name] = {
                "kind": "logistic",
                "feature_set": xk,
                "l2": best_l2,
                "tune_ll": round(best_ll, 6),
                "weights": [round(float(w), 6) for w in best_mod.weights],
                "cal_scale": round(cal.scale, 6),
                "rd_selection": rd_sel,
            }
        else:
            best_cb, best_depth, best_reg, best_ll = None, 3, 10.0, float("inf")
            for depth, l2_reg in ((3, 10.0), (3, 20.0), (4, 15.0), (4, 30.0)):
                cb = k2.SymmetricCatBoost(depth=depth, l2_leaf_reg=l2_reg, iterations=200, lr=0.05).fit(X_tr, y_tr)
                ll = float(log_loss(y_tu, cb.predict_proba(X_tu), labels=[0, 1]))
                if ll < best_ll:
                    best_ll = ll
                    best_depth = depth
                    best_reg = l2_reg
                    best_cb = cb
            assert best_cb is not None
            cal = k2.SymmetricCalibrator().fit(best_cb.predict_proba(X_ca), y_ca)
            p_ca = cal.transform(best_cb.predict_proba(X_ca))
            rd_sel = select_rd_threshold_on_cal(y_ca, p_ca, p_b0_cal, splits["cal"]["rd_pair_roster"])
            cbm_file = f"{name.lower()}.cbm"
            best_cb.model.save_model(str(out_dir / cbm_file), format="cbm")
            fitted_models[name] = (best_cb, cal, xk, rd_sel["rd_threshold"])
            selected_hparams["models"][name] = {
                "kind": "catboost",
                "feature_set": xk,
                "depth": best_depth,
                "l2_leaf_reg": best_reg,
                "tune_ll": round(best_ll, 6),
                "model_file": cbm_file,
                "cal_scale": round(cal.scale, 6),
                "rd_selection": rd_sel,
            }

    # Evaluate EXPLORATORY_DEV across starter splits (train, tune, cal, late_dev)
    kr02_refs_late = _compute_kr02_reference_preds_late_dev(starter_valid_maps, released_starter, frozen_kr02)
    exploratory_by_split = {
        sp: _score_model_bundle(
            fitted_models,
            splits[sp],
            extra_ref_preds=kr02_refs_late if sp == "late_dev" else None,
        )
        for sp in k2.SPLITS
    }

    # Evaluate frozen starter models on 56 ALREADY-OPENED WF-088 series (OPENED_DIAGNOSTIC ONLY!)
    opened_diagnostic: dict[str, Any] = {}
    for regime in ("WALK_FORWARD_24H_EMBARGO", "STATIC_STARTER_STATE"):
        wf_data = _build_wf088_features(
            frozen_starter_state,
            wf088_eligible_series,
            wf088_valid_maps,
            wf088_flex,
            rd_scale=rd_scale_best,
            regime=regime,
        )
        kr02_refs_wf = _compute_kr02_reference_preds_wf088(
            wf088_eligible_series, wf088_valid_maps, frozen_kr02, regime=regime
        )
        scored = _score_model_bundle(fitted_models, wf_data, extra_ref_preds=kr02_refs_wf)
        scored["evaluation_regime"] = "OPENED_DIAGNOSTIC"
        scored["confirmatory"] = False
        scored["state_regime"] = regime
        scored["holdout_ingested_max"] = wf_data["holdout_ingested_max"]
        scored["maps_with_prior_holdout_updates"] = wf_data["maps_with_prior_holdout_updates"]
        opened_diagnostic[regime] = scored

    # Optional Part C metadata-only check (0 Series State calls)
    part_c = check_unopened_post_wf088_metadata() if check_metadata else {"status": "NOT_REQUESTED", "series_state_requests": 0}

    rss_unit = 1 if sys.platform == "darwin" else 1024
    peak_rss_mib = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * rss_unit / 2**20, 1)
    protocol_sha = sha256(PROTOCOL_PATH.read_bytes()).hexdigest() if PROTOCOL_PATH.is_file() else None

    summary = kh._clean_nonfinite({
        "protocol": "KR-GRID-03",
        "protocol_sha256": protocol_sha,
        "model_admission": "MODEL_NOT_ADMITTED",
        "executed_at_utc": datetime.now(UTC).isoformat(),
        "runtime_seconds": round(time.monotonic() - t0, 2),
        "peak_rss_mib": peak_rss_mib,
        "starter_corpus_meta": {
            "archives": extract_meta["archives"],
            "valid_completed_maps": len(starter_valid_maps),
            "by_split": {sp: {"maps": int(len(splits[sp]["y"])), "series": len(set(splits[sp]["sid"]))} for sp in k2.SPLITS},
        },
        "selected_hyperparameters": selected_hparams,
        "state_grid_top5": sorted(state_grid_trace, key=lambda r: r["tune_g3_lr_ll"])[:5],
        "part_a_postmortem_opened_diagnostic": part_a,
        "part_b_exploratory_dev_starter": {
            "evaluation_regime": "EXPLORATORY_DEV",
            "confirmatory": False,
            "by_split": exploratory_by_split,
        },
        "part_b_opened_diagnostic_wf088": {
            "evaluation_regime": "OPENED_DIAGNOSTIC",
            "confirmatory": False,
            "note": "56 already-opened WF-088 series scored by frozen starter models with ZERO refitting/retuning/recalibration; NEVER confirmatory FRESH_HOLDOUT.",
            "regimes": opened_diagnostic,
        },
        "part_c_post_2026_11_14_metadata": part_c,
    })

    (out_dir / "part_a_postmortem.json").write_bytes(k2.canonical_bytes(part_a) + b"\n")
    (out_dir / "model_manifest.json").write_bytes(k2.canonical_bytes(selected_hparams) + b"\n")
    (out_dir / "kr_grid_03_summary.json").write_bytes(k2.canonical_bytes(summary) + b"\n")
    file_checksums, checksums_sha = kh._write_dir_checksums(out_dir)
    return {
        "status": "KR_GRID_03_COMPLETED",
        "out_dir": str(out_dir),
        "checksums_sha256": checksums_sha,
        "files": file_checksums,
        "summary": summary,
    }


# ---------------------------------------------------------------------------
# Part C — Read-Only Central Data Metadata Check ONLY (0 Series State Calls)
# ---------------------------------------------------------------------------


def _load_open_access_key() -> tuple[str, str]:
    key = os.environ.get(OPEN_ACCESS_KEY_ENV, "").strip()
    if key:
        return key, "env"
    res = subprocess.run(
        ["security", "find-generic-password", "-s", "kairon-rift-grid-open-access-key", "-w"],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode == 0 and res.stdout.strip():
        return res.stdout.strip(), "macos_keychain"
    return "", "none"


def check_unopened_post_wf088_metadata(
    *,
    after_utc: str = WF088_LAST_ELIGIBLE_UTC,
    holdout_dir: Path | None = None,
) -> dict[str, Any]:
    """Query Central Data metadata ONLY for unopened post-2026-11-14 LoL series (0 Series State calls)."""
    key, key_source = _load_open_access_key()
    if not key:
        return {"status": "AUTH_NOT_PROVISIONED", "key_source": key_source, "series_state_requests": 0}

    hdir = holdout_dir or kh.HOLDOUT_DIR
    starter_ids = set(src.schedule())
    raw_h = json.loads((hdir / "raw_series_states.json").read_text(encoding="utf-8"))
    wf088_ids = {str(r["candidate"]["series_id"]) for r in raw_h}
    excluded = starter_ids | wf088_ids | {LOOPFEED_SERIES_ID}

    floor_dt = k2.parse_utc(after_utc)
    now_dt = datetime.now(UTC)
    cursor: str | None = None
    seen_cursors: set[str] = set()
    pages = 0
    total_edges = 0
    skipped_known = 0
    new_ids: set[str] = set()
    new_dates: list[str] = []
    http_statuses: Counter[str] = Counter()

    for _ in range(10):
        query = f'''{{allSeries(first: 50, after: {json.dumps(cursor)}, filter: {{
            titleId: "{LOOPFEED_SERIES_ID}", startTimeScheduled: {{
                gte: "{floor_dt.astimezone(UTC).isoformat()}", lte: "{now_dt.astimezone(UTC).isoformat()}" }}
            }}, orderBy: StartTimeScheduled) {{
            edges {{node {{id title {{id}} startTimeScheduled updatedAt}}}}
            pageInfo {{hasNextPage endCursor}}
        }} }}'''
        st_code, data = kh._post_graphql(kh.CENTRAL_URL, query, key)
        http_statuses[str(st_code)] += 1
        pages += 1
        page = data["allSeries"]
        edges = page["edges"]
        info = page["pageInfo"]
        for edge in edges:
            total_edges += 1
            node = edge["node"]
            sid = str(node["id"])
            if not SERIES_ID.fullmatch(sid):
                continue
            sched_str = node["startTimeScheduled"]
            sched_dt = k2.parse_utc(sched_str)
            if sid in excluded or sid in new_ids or sched_dt <= floor_dt:
                skipped_known += 1
                continue
            new_ids.add(sid)
            new_dates.append(sched_dt.astimezone(UTC).isoformat())
        if not info["hasNextPage"]:
            break
        cursor = info.get("endCursor")
        if not cursor or cursor in seen_cursors:
            break
        seen_cursors.add(cursor)

    new_dates.sort()
    return {
        "status": "METADATA_CHECK_OK",
        "key_source": key_source,
        "series_state_requests": 0,
        "central_data_pages": pages,
        "http_statuses": dict(http_statuses),
        "window_start_exclusive_utc": floor_dt.astimezone(UTC).isoformat(),
        "window_end_utc": now_dt.astimezone(UTC).isoformat(),
        "excluded_starter_ids": len(starter_ids),
        "excluded_wf088_ids": len(wf088_ids),
        "total_edges_seen": total_edges,
        "skipped_known_or_boundary": skipped_known,
        "unopened_post_2026_11_14_series_count": len(new_ids),
        "unopened_min_scheduled_utc": new_dates[0] if new_dates else None,
        "unopened_max_scheduled_utc": new_dates[-1] if new_dates else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-metadata", action="store_true", help="Also run Part C Central Data metadata-only check")
    parser.add_argument("--metadata-only", action="store_true", help="Run ONLY Part C Central Data metadata-only check")
    args = parser.parse_args()

    if args.metadata_only:
        print(json.dumps(check_unopened_post_wf088_metadata(), sort_keys=True, indent=2))
        return

    res = run_kr_grid_03(check_metadata=args.check_metadata)
    s = res["summary"]
    print(json.dumps({
        "status": res["status"],
        "checksums_sha256": res["checksums_sha256"],
        "protocol_sha256": s["protocol_sha256"],
        "runtime_seconds": s["runtime_seconds"],
        "peak_rss_mib": s["peak_rss_mib"],
        "selected_state": s["selected_hyperparameters"]["state"],
        "part_c": s["part_c_post_2026_11_14_metadata"],
    }, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
