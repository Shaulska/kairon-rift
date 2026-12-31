"""Stage 3 pure-Python shadow M02_L2_cond draft-range scorer and 5! flex service.

Uses Python stdlib `math` only (zero numpy/scipy/catboost runtime dependency).
Strictly normalizes over the server-validated legal pool C_i, enforces +24 h
AS_KNOWN_THEN embargo on SQLite counts/priors, preserves MODEL_NOT_ADMITTED,
and never auto-picks or auto-locks coach actions.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
import hashlib
import json
import math
from pathlib import Path
from typing import Any

from rift_contracts.models import PoolBasis

from . import domain, fixture
from .adapters.grid.roles import EMBARGO, ROLES, resolve_flex
from .adapters.riot_catalog import DEFAULT_CACHE, read_catalog
from .champion_names import champion_key
from .patch_regimes import evaluate_model_regime_status, normalize_source_patch, parse_patch_version, strip_patch_build
from .draft_range_models import DraftRangeResponse, M01MapWinAbstention
from .research_lab_models import ResearchComparison, ResearchPrefixRequest, ResearchWorkspaceRequest
from .scouting import ScoutingService, format_utc_sortable, format_utc_wire, parse_utc

MODEL_ID = "M02_L2_cond"
# WF-088 uses Data Dragon builds. Compare the same coverage in calendar patch numbers.
MODEL_PATCH_DOMAIN = "-".join(normalize_source_patch(v) for v in ("15.1", "16.17"))
SERVING_ADMISSION = "MODEL_NOT_ADMITTED"
SHADOW_STATUS = "OFFLINE_PROSPECTIVE_CANDIDATE_PENDING_G0_G8"

# Deterministic, self-contained synthetic 10-weight profiles for portable/CI/judge runs.
# Not derived from restricted GRID archives.
SYNTHETIC_M02_WEIGHTS: dict[str, tuple[float, ...]] = {
    "pick": (0.35, 0.25, 0.60, 0.45, 0.10, 0.15, 0.40, 0.55, 0.20, 0.50),
    "ban": (0.25, 0.20, 0.55, 0.35, 0.50, 0.20, 0.45, 0.40, 0.25, 0.60),
}

_PHASE_SQL: dict[str, str] = {
    "BAN_1": "turn <= 6",
    "BAN_2": "turn > 6",
    "PICK_B1": "turn = 7",
    "PICK_R1_R2": "turn IN (8, 9)",
    "PICK_B2_B3": "turn IN (10, 11)",
    "PICK_R3": "turn = 12",
    "PICK_R4": "turn = 17",
    "PICK_B4_B5": "turn IN (18, 19)",
    "PICK_R5": "turn NOT IN (7, 8, 9, 10, 11, 12, 17, 18, 19)",
}


def pool_basis_metadata(official_verified: bool = False) -> tuple[PoolBasis, list[str]]:
    """Return dual pool_basis provenance and caveats."""
    if official_verified:
        return "OFFICIAL_VERIFIED", []
    return "PATCH_POOL_MINUS_FEARLESS", ["DISABLEMENTS_UNVERIFIED"]


def draft_phase(turn: int, kind: str) -> str:
    """Exact phase mapping matching scripts/stage01_kr_grid_02.py:draft_phase."""
    kind_lc = kind.lower()
    if kind_lc == "ban":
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


def role_need_scores(
    legal_pool: list[str],
    team_picks_so_far: list[str],
    priors: Mapping[str, Any],
) -> list[float]:
    """Point-in-time role fit log-score for each legal champion (stdlib math only)."""
    k = len(legal_pool)
    if k == 0:
        return []
    filled = {r: 0.0 for r in ROLES}
    if team_picks_so_far:
        flex = resolve_flex([(None, c) for c in team_picks_so_far], priors)
        for marginal in flex.marginals:
            for r, prob in marginal.items():
                filled[r] = min(1.0, filled[r] + prob)
    unfilled = {r: max(0.0, 1.0 - filled[r]) for r in ROLES}
    champ_priors = priors.get("champion") or {}
    scores: list[float] = []
    for champ in legal_pool:
        tab = champ_priors.get(champ)
        if not tab:
            raw = 0.2
        else:
            tot = sum(tab.values()) + 0.5 * len(tab)
            raw = sum(unfilled[r] * ((tab[r] + 0.5) / tot) for r in tab)
        clamped = min(1.0, max(1e-4, raw))
        scores.append(math.log(clamped))
    return scores


def build_m02_features(
    legal_pool: list[str],
    *,
    kind: str,
    global_counts: Mapping[str, int],
    global_total: int,
    patch_counts: Mapping[str, int],
    patch_total: int,
    recent_counts: Mapping[str, int],
    recent_total: int,
    team_counts: Mapping[str, int],
    team_total: int,
    opp_pick_counts: Mapping[str, int],
    opp_pick_total: int,
    side_counts: Mapping[str, int],
    side_total: int,
    phase_counts: Mapping[str, int],
    phase_total: int,
    priors: Mapping[str, Any],
    acting_picks_so_far: list[str],
    opponent_picks_so_far: list[str],
) -> list[list[float]]:
    """Build (|C_i|, 10) candidate feature matrix matching stage01_kr_grid_02.py exactly."""
    k = len(legal_pool)
    if k == 0:
        return []
    kind_lc = kind.lower()
    target_picks = acting_picks_so_far if kind_lc == "pick" else opponent_picks_so_far
    r_need = role_need_scores(legal_pool, target_picks, priors)
    rows: list[list[float]] = []
    half_k = 0.5 * k
    quarter_k = 0.25 * k
    for i, c in enumerate(legal_pool):
        g_c = global_counts.get(c, 0)
        p_c = patch_counts.get(c, 0)
        r_c = recent_counts.get(c, 0)
        t_c = team_counts.get(c, 0)
        opp_c = opp_pick_counts.get(c, 0)
        s_c = side_counts.get(c, 0)
        ph_c = phase_counts.get(c, 0)
        rows.append([
            math.log((g_c + 0.5) / (global_total + half_k)),
            math.log((p_c + 0.5) / (patch_total + half_k)),
            math.log((r_c + 0.5) / (recent_total + half_k)),
            math.log((t_c + 0.25) / (team_total + quarter_k)),
            math.log((opp_c + 0.25) / (opp_pick_total + quarter_k)),
            math.log((s_c + 0.5) / (side_total + half_k)),
            math.log((ph_c + 0.5) / (phase_total + half_k)),
            r_need[i],
            1.0 if (t_c > 0 if kind_lc == "pick" else opp_c > 0) else 0.0,
            1.0 if g_c > 0 else 0.0,
        ])
    return rows


def score_m02_step(features: list[list[float]], weights: list[float] | tuple[float, ...]) -> list[float]:
    """Conditional multinomial logit softmax strictly normalized over C_i (stdlib math only)."""
    if not features:
        return []
    if len(weights) != 10 or any(not math.isfinite(w) for w in weights):
        raise ValueError("M02_L2_cond requires exactly 10 finite weights.")
    scores: list[float] = []
    for row in features:
        if len(row) != 10:
            raise ValueError("Each M02_L2_cond feature row must have exactly 10 elements.")
        val = sum(x * w for x, w in zip(row, weights))
        if not math.isfinite(val):
            raise ValueError("Non-finite M02_L2_cond score encountered.")
        scores.append(val)
    max_s = max(scores)
    lse = max_s + math.log(sum(math.exp(s - max_s) for s in scores))
    raw = [math.exp(s - lse) for s in scores]
    total = sum(raw)
    probs = [p / total for p in raw]
    raw_sum = sum(probs)
    if abs(raw_sum - 1.0) > 1e-12:
        raise ValueError("M02_L2_cond probability normalization error exceeded 1e-12.")
    return [min(1.0, max(0.0, p)) for p in probs]


def _weights_digest(weights: Mapping[str, tuple[float, ...]]) -> str:
    encoded = json.dumps(
        {k: list(v) for k, v in sorted(weights.items())},
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def load_frozen_m02_weights(frozen_dir: Path) -> tuple[dict[str, tuple[float, ...]], str]:
    """Load frozen starter M02_L2_cond pick/ban weights from kr-grid-02-frozen/frozen_manifest.json."""
    resolved_dir = Path(frozen_dir).resolve()
    manifest_path = resolved_dir / "frozen_manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Frozen M02 manifest not found: {manifest_path}")
    raw = manifest_path.read_bytes()
    manifest_digest = hashlib.sha256(raw).hexdigest()

    checksums_path = resolved_dir / "checksums.json"
    if checksums_path.is_file():
        try:
            checksums = json.loads(checksums_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ValueError(f"Frozen M02 checksums.json could not be parsed: {exc}") from exc
        if not isinstance(checksums, Mapping) or "frozen_manifest.json" not in checksums:
            raise ValueError("Frozen M02 checksums.json must map frozen_manifest.json to its SHA-256 digest.")
        expected_manifest = checksums["frozen_manifest.json"]
        if not isinstance(expected_manifest, str) or manifest_digest != expected_manifest.lower():
            raise ValueError("Frozen M02 manifest SHA-256 mismatch against checksums.json.")
        for rel_name, expected_hex in checksums.items():
            if rel_name == "frozen_manifest.json":
                continue
            if not isinstance(rel_name, str) or not isinstance(expected_hex, str):
                raise ValueError(f"Invalid checksums.json entry: {rel_name!r}")
            target = (resolved_dir / rel_name).resolve()
            if target.parent != resolved_dir or not target.is_file():
                raise ValueError(f"Frozen artifact listed in checksums.json is missing or invalid: {rel_name}")
            actual_hex = hashlib.sha256(target.read_bytes()).hexdigest()
            if actual_hex != expected_hex.lower():
                raise ValueError(f"Frozen artifact SHA-256 mismatch for {rel_name} against checksums.json.")

    manifest = json.loads(raw.decode("utf-8"))
    if manifest.get("model_admission") != SERVING_ADMISSION:
        raise ValueError("Frozen M02 manifest must preserve MODEL_NOT_ADMITTED.")
    m02 = manifest.get("m02") or {}
    pick_w = (m02.get("picks") or {}).get("l2_weights")
    ban_w = (m02.get("bans") or {}).get("l2_weights")
    if (
        not isinstance(pick_w, list)
        or not isinstance(ban_w, list)
        or len(pick_w) != 10
        or len(ban_w) != 10
        or any(not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x) for x in (*pick_w, *ban_w))
    ):
        raise ValueError("Frozen M02 manifest contains invalid 10-weight pick/ban vectors.")
    weights = {
        "pick": tuple(float(x) for x in pick_w),
        "ban": tuple(float(x) for x in ban_w),
    }
    return weights, "sha256:" + manifest_digest


def _join_counts(counts: Mapping[str, int], ids: Mapping[str, str]) -> dict[str, int]:
    """Merge aliases against the supplied pool. Preserve the original cohort totals."""
    result: dict[str, int] = {}
    for name, count in counts.items():
        cid = ids.get(champion_key(name))
        if cid is not None:
            result[cid] = result.get(cid, 0) + count
    return result


def _join_priors(priors, ids):
    champions = {}
    for name, roles in priors["champion"].items():
        cid = ids.get(champion_key(name))
        if cid is not None:
            merged = champions.setdefault(cid, {})
            for role, count in roles.items():
                merged[role] = merged.get(role, 0) + count
    return {**priors, "champion": champions}


def _flex_assignment_view(
    team_id: str,
    team_name: str,
    side: str,
    picks: list[tuple[str, str]],
    priors: Mapping[str, Any],
) -> dict[str, Any]:
    """Resolve 5! exact flex role marginals, entropy_bits, and unassigned_mass for one team."""
    champ_names = [champ_key for champ_key, _ in picks]
    priors = _join_priors(priors, {champion_key(cid): cid for cid in champ_names})
    flex = resolve_flex([(None, key) for key in champ_names], priors)
    pick_views: list[dict[str, Any]] = []
    for (champ_id, display_name), marginal, basis in zip(picks, flex.marginals, flex.basis):
        ordered_marginals = {r: float(marginal[r]) for r in ROLES if r in marginal}
        if len(ordered_marginals) == 1:
            resolved_role: str | None = next(iter(ordered_marginals))
            p_status = "RESOLVED"
        elif len(ordered_marginals) > 1:
            resolved_role = None
            p_status = "FLEX_AMBIGUOUS"
        else:
            resolved_role = None
            p_status = "UNKNOWN"
        pick_views.append({
            "champion_id": champ_id,
            "champion_name": display_name,
            "status": p_status,
            "resolved_role": resolved_role,
            "basis": basis,
            "role_marginals": ordered_marginals,
        })
    return {
        "team_id": team_id,
        "team_name": team_name,
        "side": side if side in ("BLUE", "RED") else "UNKNOWN",
        "status": flex.status,
        "entropy_bits": float(flex.entropy_bits),
        "unassigned_mass": float(flex.unassigned_mass),
        "assignment_count": int(flex.assignment_count),
        "top_assignment_probability": float(flex.top_assignment_probability) if flex.top_assignment_probability is not None else None,
        "picks": pick_views,
    }


_SYNTHETIC_CHAMPION_IDS = frozenset(item["champion_id"] for item in fixture.SERIES_CHAMPIONS)
_SYNTHETIC_TEAM_IDS = frozenset(fixture.TEAM_IDS)


def _clamp_unit(value: float) -> float:
    return min(1.0, max(0.0, float(value)))


def _is_synthetic_workspace(state: Mapping[str, Any], pool_entries: list[dict[str, Any]]) -> bool:
    """Detect whether a connected workspace uses synthetic fixture provenance/IDs."""
    if state.get("origin") == "MANUAL":
        return False
    fixture_id = state.get("fixture_id")
    if fixture_id is None or fixture_id == fixture.DEFAULT_FIXTURE or fixture_id in fixture.PROFILES:
        return True
    try:
        if fixture.rules_for(dict(state)).provenance == "SYNTHETIC_FIXTURE":
            return True
    except Exception:
        pass
    scores = state.get("scores")
    if isinstance(scores, Mapping) and any(tid in _SYNTHETIC_TEAM_IDS for tid in scores):
        return True
    return any(entry.get("champion_id") in _SYNTHETIC_CHAMPION_IDS for entry in pool_entries)


def _receipt_filter(scouting: ScoutingService, as_of: datetime) -> tuple[str, tuple[str, ...]]:
    # A published result may have reached this archive after the requested cutoff.
    if not scouting._source_received_available:
        return "", ()
    return scouting.receipt_filter(), (format_utc_sortable(as_of),)


class DraftRangeService:
    """Shadow M02_L2_cond draft-range & 5! flex service (SYNTHETIC_FIXTURE or LOCAL_GRID_ARCHIVE)."""

    def __init__(
        self,
        scouting: ScoutingService,
        *,
        frozen_dir: Path | None = None,
        catalog_path: Path = DEFAULT_CACHE,
    ):
        self._scouting = scouting
        self.active_reset_patch: Callable[[], str | None] = lambda: scouting.active_reset_patch()
        # Initialize the isolated fixture before any request. Construction populates SQLite.
        self._synthetic_scouting = None if scouting.synthetic else ScoutingService()
        self._catalog_path = catalog_path
        if frozen_dir is not None and scouting.source_mode != "LEAGUEPEDIA_ARCHIVE":
            self._weights, self._weights_sha256 = load_frozen_m02_weights(frozen_dir)
            self._has_frozen_weights = True
        else:
            self._weights = dict(SYNTHETIC_M02_WEIGHTS)
            self._weights_sha256 = _weights_digest(self._weights)
            self._has_frozen_weights = False

        if scouting.source_mode == "LEAGUEPEDIA_ARCHIVE":
            self.source_mode = scouting.source_mode
            self.synthetic = False
        elif self._has_frozen_weights and scouting.source_mode == "LOCAL_GRID_ARCHIVE":
            self.source_mode = "LOCAL_GRID_ARCHIVE"
            self.synthetic = False
        else:
            self.source_mode = "SYNTHETIC_FIXTURE"
            self.synthetic = True

    def close(self) -> None:
        if self._synthetic_scouting is not None:
            self._synthetic_scouting.close()
            self._synthetic_scouting = None

    def _get_synthetic_scouting(self) -> ScoutingService:
        if self._scouting.synthetic:
            return self._scouting
        assert self._synthetic_scouting is not None
        return self._synthetic_scouting

    def _catalog_images_by_name(self) -> dict[str, str]:
        """Map lowercased champion display names/IDs to local cached Riot portrait paths."""
        try:
            view = read_catalog(self._catalog_path, scope="current")
        except Exception:
            return {}
        status = view.get("status") if isinstance(view, Mapping) else getattr(view, "status", None)
        if status not in ("ready", "stale"):
            return {}
        champions = view.get("champions") if isinstance(view, Mapping) else getattr(view, "champions", ())
        mapping: dict[str, str] = {}
        for row in champions or ():
            url = row.get("image_url") if isinstance(row, Mapping) else getattr(row, "image_url", None)
            if not isinstance(url, str) or not url.startswith("/v1/catalog/images/"):
                continue
            name = row.get("name") if isinstance(row, Mapping) else getattr(row, "name", None)
            cid = row.get("id") if isinstance(row, Mapping) else getattr(row, "id", None)
            for key in (name, cid):
                if isinstance(key, str) and key.strip():
                    mapping[key.strip().casefold()] = url
        return mapping

    def _query_embargoed_counts_and_priors(
        self,
        *,
        kind: str,
        patch: str,
        acting_team: str,
        opponent_team: str,
        side: str,
        phase: str,
        as_of_dt: datetime,
        scouting: ScoutingService | None = None,
    ) -> dict[str, Any]:
        """Query strictly +24 h embargoed draft counts and P1 role priors from read-only SQLite."""
        active_scouting = scouting if scouting is not None else self._scouting
        cutoff_dt = as_of_dt - EMBARGO
        recent_lo_dt = as_of_dt - timedelta(days=30)
        cutoff_iso = format_utc_sortable(cutoff_dt)
        recent_lo_iso = format_utc_sortable(recent_lo_dt)
        kind_lc = kind.lower()
        side_lc = side.lower()
        phase_cond = _PHASE_SQL[phase]
        receipt, received_by = _receipt_filter(active_scouting, as_of_dt)
        # SQLite retains the original archive spelling, including unpadded minors.
        patch_keys = (patch, patch)
        if not patch.startswith("fixture-"):
            major, minor = parse_patch_version(patch)
            patch_keys = (f"{major}.{minor}", f"{major}.{minor:02d}")

        global_counts: dict[str, int] = {}
        patch_counts: dict[str, int] = {}
        recent_counts: dict[str, int] = {}
        team_counts: dict[str, int] = {}
        side_counts: dict[str, int] = {}
        phase_counts: dict[str, int] = {}
        opp_pick_counts: dict[str, int] = {}
        champ_priors: dict[str, dict[str, int]] = {}

        with active_scouting._connection() as conn:
            receipt_expr = "MAX(source_received_at)" if active_scouting._source_received_available else "NULL"
            maps, latest_receipt = conn.execute(f"""
                SELECT COUNT(*), MAX(receipt) FROM (
                    SELECT {receipt_expr} AS receipt FROM draft_actions
                    WHERE action_type = ? AND released_at < ?{receipt}
                    GROUP BY series_id, session, game_id
                )
            """, (kind_lc, cutoff_iso, *received_by)).fetchone()
            rows = conn.execute(
                f"""
                SELECT
                    champion_name,
                    COUNT(*) AS g_cnt,
                    SUM(CASE WHEN patch IN (?, ?) THEN 1 ELSE 0 END) AS p_cnt,
                    SUM(CASE WHEN released_at >= ? THEN 1 ELSE 0 END) AS r_cnt,
                    SUM(CASE WHEN team_id = ? THEN 1 ELSE 0 END) AS t_cnt,
                    SUM(CASE WHEN side = ? THEN 1 ELSE 0 END) AS s_cnt,
                    SUM(CASE WHEN {phase_cond} THEN 1 ELSE 0 END) AS ph_cnt
                FROM draft_actions
                WHERE action_type = ? AND released_at < ?{receipt}
                GROUP BY champion_name
                """,
                (*patch_keys, recent_lo_iso, acting_team, side_lc, kind_lc, cutoff_iso, *received_by),
            ).fetchall()
            for r in rows:
                name = str(r["champion_name"])
                global_counts[name] = int(r["g_cnt"])
                if r["p_cnt"]:
                    patch_counts[name] = int(r["p_cnt"])
                if r["r_cnt"]:
                    recent_counts[name] = int(r["r_cnt"])
                if r["t_cnt"]:
                    team_counts[name] = int(r["t_cnt"])
                if r["s_cnt"]:
                    side_counts[name] = int(r["s_cnt"])
                if r["ph_cnt"]:
                    phase_counts[name] = int(r["ph_cnt"])

            opp_rows = conn.execute(
                f"""
                SELECT champion_name, COUNT(*) AS cnt
                FROM draft_actions
                WHERE action_type = 'pick' AND team_id = ? AND released_at < ?{receipt}
                GROUP BY champion_name
                """,
                (opponent_team, cutoff_iso, *received_by),
            ).fetchall()
            for r in opp_rows:
                opp_pick_counts[str(r["champion_name"])] = int(r["cnt"])

            role_rows = conn.execute(
                f"""
                SELECT champion_name, p1_role, COUNT(*) AS cnt
                FROM role_picks
                WHERE released_at < ?{receipt} AND quarantined = 0
                  AND p1_role IN ('TOP', 'JUNGLE', 'MIDDLE', 'BOTTOM', 'SUPPORT')
                GROUP BY champion_name, p1_role
                """,
                (cutoff_iso, *received_by),
            ).fetchall()
            for r in role_rows:
                champ_priors.setdefault(str(r["champion_name"]), {})[str(r["p1_role"])] = int(r["cnt"])

        return {
            "eligible_maps": maps, "latest_receipt": latest_receipt,
            "global_counts": global_counts,
            "global_total": sum(global_counts.values()),
            "patch_counts": patch_counts,
            "patch_total": sum(patch_counts.values()),
            "recent_counts": recent_counts,
            "recent_total": sum(recent_counts.values()),
            "team_counts": team_counts,
            "team_total": sum(team_counts.values()),
            "opp_pick_counts": opp_pick_counts,
            "opp_pick_total": sum(opp_pick_counts.values()),
            "side_counts": side_counts,
            "side_total": sum(side_counts.values()),
            "phase_counts": phase_counts,
            "phase_total": sum(phase_counts.values()),
            "priors": {"pair": {}, "player": {}, "champion": champ_priors},
        }

    def query_priors(self, as_of_dt: datetime, *, scouting: ScoutingService | None = None) -> dict[str, Any]:
        """Query strictly +24 h embargoed P1 role priors for 5! flex resolution."""
        active_scouting = scouting if scouting is not None else self._scouting
        cutoff_iso = format_utc_sortable(as_of_dt - EMBARGO)
        receipt, received_by = _receipt_filter(active_scouting, as_of_dt)
        champ_priors: dict[str, dict[str, int]] = {}
        with active_scouting._connection() as conn:
            role_rows = conn.execute(
                f"""
                SELECT champion_name, p1_role, COUNT(*) AS cnt
                FROM role_picks
                WHERE released_at < ?{receipt} AND quarantined = 0
                  AND p1_role IN ('TOP', 'JUNGLE', 'MIDDLE', 'BOTTOM', 'SUPPORT')
                GROUP BY champion_name, p1_role
                """,
                (cutoff_iso, *received_by),
            ).fetchall()
            for r in role_rows:
                champ_priors.setdefault(str(r["champion_name"]), {})[str(r["p1_role"])] = int(r["cnt"])
        return {"pair": {}, "player": {}, "champion": champ_priors}

    def score_legal_pool(
        self,
        legal_pool: list[str],
        *,
        kind: str,
        turn: int,
        patch: str,
        acting_team_id: str,
        opponent_team_id: str,
        side: str,
        as_of: str | datetime,
        acting_picks_so_far: list[str],
        opponent_picks_so_far: list[str],
        top_k: int = 5,
        _scouting: ScoutingService | None = None,
        _weights: Mapping[str, tuple[float, ...]] | None = None,
        _source_mode: str | None = None,
    ) -> dict[str, Any]:
        """Score a server-validated legal pool C_i using embargoed SQLite counts and M02_L2_cond."""
        as_of_dt = parse_utc(as_of) if isinstance(as_of, str) else as_of
        kind_lc = kind.lower()
        if kind_lc not in ("pick", "ban"):
            raise ValueError(f"Unsupported draft action kind: {kind}")
        phase = draft_phase(turn, kind_lc)
        # Preserve caller's legal pool strictly; never silently expand C_i.
        pool_ids = {champion_key(cid): cid for cid in legal_pool}
        ordered_pool = list(pool_ids.values())
        active_scouting = _scouting if _scouting is not None else self._scouting
        active_weights = _weights if _weights is not None else self._weights
        effective_source_mode = _source_mode if _source_mode is not None else self.source_mode

        counts = self._query_embargoed_counts_and_priors(
            kind=kind_lc,
            patch=patch,
            acting_team=acting_team_id,
            opponent_team=opponent_team_id,
            side=side,
            phase=phase,
            as_of_dt=as_of_dt,
            scouting=active_scouting,
        )
        # Both distributions must use the very same SQL snapshot and embargo.
        ids = {**pool_ids, **{champion_key(cid): cid for cid in (*acting_picks_so_far, *opponent_picks_so_far)}}
        for key in counts:
            if key.endswith("_counts"):
                counts[key] = _join_counts(counts[key], ids)
        counts["priors"] = _join_priors(counts["priors"], ids)
        global_counts = counts.get("global_counts") or {}
        matching_source = active_scouting.source_mode == effective_source_mode and (
            (active_scouting.synthetic and active_weights == SYNTHETIC_M02_WEIGHTS
             and _SYNTHETIC_CHAMPION_IDS.issuperset(ordered_pool))
            or (effective_source_mode == "LOCAL_GRID_ARCHIVE" and self._has_frozen_weights)
        )
        legal_counts = {c: global_counts[c] for c in ordered_pool if c in global_counts}
        public = active_scouting.source_mode == "LEAGUEPEDIA_ARCHIVE"
        baseline = masked_popularity_probs(ordered_pool, legal_counts) if (matching_source or public) and legal_counts else None
        cohort = dict(eligible_maps=counts.get("eligible_maps"), eligible_actions=sum(legal_counts.values()),
                      latest_receipt=counts.get("latest_receipt"))
        if public:
            # Do not construct conditional features or apply rehearsal/GRID parameters to public history.
            explanation = ("Paired conditional M02 requires a separately trained and validated public-source bundle.")
            if baseline:
                explanation = f"Descriptive Leaguepedia B0 over {cohort['eligible_maps']} eligible historical drafts. " + explanation
            return dict(**cohort, phase=phase, legal_pool_size=len(ordered_pool), baseline_probs=baseline,
                        all_probs={}, top_candidates=[], other_mass=None, other_count=len(ordered_pool),
                        probability_sum=None, priors=counts["priors"], matched_archive_support=sum(legal_counts.values()),
                        limitations=[explanation], m02_status="UNMATCHED_SOURCE", top_k=top_k)
        champ_priors = counts["priors"].get("champion") or {}
        matched_archive_support = sum(
            global_counts.get(c, 0)
            + counts["patch_counts"].get(c, 0)
            + counts["recent_counts"].get(c, 0)
            + counts["team_counts"].get(c, 0)
            + counts["opp_pick_counts"].get(c, 0)
            + counts["side_counts"].get(c, 0)
            + counts["phase_counts"].get(c, 0)
            + sum((champ_priors.get(c) or {}).values())
            for c in ordered_pool
        )
        limitations: list[str] = []
        if active_scouting.source_mode != effective_source_mode:
            limitations.append(f"Action features use {active_scouting.source_mode} with rehearsal weights. No matched bundle.")
        if ordered_pool and matched_archive_support == 0 and effective_source_mode == "SYNTHETIC_FIXTURE":
            limitations.append("No matching fixture observations for this roster. Uniform scores carry no ranking evidence.")
        if ordered_pool and matched_archive_support == 0 and effective_source_mode == "LOCAL_GRID_ARCHIVE":
            limitations.append(
                "ZERO_ARCHIVE_SUPPORT_UNIFORM_FALLBACK: Matched LOCAL_GRID_ARCHIVE feature counts "
                "and role priors across the entire legal pool sum to 0; probabilities fall back "
                "to a uniform distribution over C_i."
            )

        features = build_m02_features(
            ordered_pool,
            kind=kind_lc,
            global_counts=global_counts,
            global_total=counts["global_total"],
            patch_counts=counts["patch_counts"],
            patch_total=counts["patch_total"],
            recent_counts=counts["recent_counts"],
            recent_total=counts["recent_total"],
            team_counts=counts["team_counts"],
            team_total=counts["team_total"],
            opp_pick_counts=counts["opp_pick_counts"],
            opp_pick_total=counts["opp_pick_total"],
            side_counts=counts["side_counts"],
            side_total=counts["side_total"],
            phase_counts=counts["phase_counts"],
            phase_total=counts["phase_total"],
            priors=counts["priors"],
            acting_picks_so_far=acting_picks_so_far,
            opponent_picks_so_far=opponent_picks_so_far,
        )
        probs = score_m02_step(features, active_weights[kind_lc])
        raw_sum = sum(probs)
        if ordered_pool and abs(raw_sum - 1.0) > 1e-12:
            raise ValueError("M02_L2_cond probability normalization error exceeded 1e-12.")
        clamped_probs = [_clamp_unit(p) for p in probs]
        ranked = sorted(
            zip(ordered_pool, clamped_probs),
            key=lambda item: (-item[1], item[0]),
        )
        top_slice = ranked[:top_k]
        top_mass = sum(p for _, p in top_slice)
        other_mass = _clamp_unit(1.0 - top_mass) if ordered_pool else None
        probability_sum = _clamp_unit(raw_sum) if ordered_pool else None
        return {
            "phase": phase,
            "legal_pool_size": len(ordered_pool),
            **cohort, "baseline_probs": baseline,
            "all_probs": dict(zip(ordered_pool, clamped_probs)),
            "top_candidates": top_slice,
            "other_mass": other_mass,
            "other_count": max(0, len(ordered_pool) - len(top_slice)),
            "probability_sum": probability_sum,
            "priors": counts["priors"],
            "matched_archive_support": matched_archive_support,
            "limitations": limitations,
        }

    def evaluate_workspace(self, state: dict[str, Any], *, top_k: int = 5) -> dict[str, Any]:
        return self._workspace_projection(state, top_k)[0]

    def _workspace_projection(self, state: dict[str, Any], top_k: int) -> tuple[dict, dict | None]:
        """Compute Stage 3 shadow draft-range and 5! flex summary for a persisted workspace state."""
        as_of_dt = parse_utc(state["history_cutoff"])
        cutoff_dt = as_of_dt - EMBARGO
        as_of_wire = format_utc_wire(as_of_dt)
        cutoff_wire = format_utc_wire(cutoff_dt)

        ctx = domain.current_context(state)
        ctx_ref = domain.context_reference(ctx)
        selection = fixture.map_selection(state)
        pool_entries = domain.pool(state)
        available_entries = [entry for entry in pool_entries if entry["available"]]
        legal_pool = [entry["champion_id"] for entry in available_entries]
        name_by_id = {entry["champion_id"]: entry["name"] for entry in pool_entries}
        team_ids = fixture.team_ids_for(state)
        team_name_by_id = {team["team_id"]: team["name"] for team in fixture.teams_for(state)}

        synthetic_workspace = _is_synthetic_workspace(state, pool_entries)
        synthetic_override_limitation: str | None = None
        if synthetic_workspace and (
            self.source_mode == "LOCAL_GRID_ARCHIVE" or not self._scouting.synthetic or self._has_frozen_weights
        ):
            effective_source_mode = "SYNTHETIC_FIXTURE"
            effective_synthetic = True
            active_scouting = self._get_synthetic_scouting()
            active_weights = SYNTHETIC_M02_WEIGHTS
            active_weights_sha256 = _weights_digest(SYNTHETIC_M02_WEIGHTS)
            synthetic_override_limitation = (
                "SYNTHETIC_WORKSPACE_PROVENANCE: Connected workspace uses synthetic fixture IDs "
                "rather than real GRID archive IDs; LOCAL_GRID_ARCHIVE weights/counts are withheld "
                "and deterministic SYNTHETIC_FIXTURE priors/weights are used instead."
            )
        else:
            effective_source_mode = self.source_mode
            effective_synthetic = self.synthetic
            active_scouting = self._scouting
            active_weights = self._weights
            active_weights_sha256 = None if effective_source_mode == "LEAGUEPEDIA_ARCHIVE" else self._weights_sha256

        picks_by_team, _ = domain.picks_and_bans(state)
        actions = state["draft"]["actions"]
        order = fixture.draft_order_for(state)
        next_step = (
            order[len(actions)]
            if order and not state["draft"]["locked"] and len(actions) < len(order)
            else None
        )
        pinned = ctx.get("patch_id") or state.get("patch_id")
        # Fixture labels and the legacy scoring fallback are not numeric workspace pins.
        workspace_patch = strip_patch_build(pinned) if pinned and not pinned.startswith("fixture-") else None
        regime_status = evaluate_model_regime_status(
            MODEL_PATCH_DOMAIN, self.active_reset_patch(), workspace_patch,
        )
        patch_id = pinned or ("26.23" if regime_status == "SAME_REGIME" else None)
        pool_basis, pool_basis_caveats = pool_basis_metadata(official_verified=False)

        images_by_name = self._catalog_images_by_name()
        scoring_limitations: list[str] = []

        scored = None
        raw_side = selection.side_for(next_step.team_id) if next_step else None
        unresolved = next_step is not None and raw_side not in ("BLUE", "RED")
        if unresolved or (regime_status != "SAME_REGIME" and effective_source_mode != "LEAGUEPEDIA_ARCHIVE"):
            status = "PRIORITY_UNRESOLVED" if unresolved else "REGIME_WITHHELD"
            if unresolved:
                scoring_limitations.append("Acting side unresolved. Scores withheld until Blue and Red are confirmed.")
            turn = len(actions) + 1 if next_step else None
            acting_team_id = next_step.team_id if next_step else None
            acting_team_name = team_name_by_id.get(acting_team_id) if acting_team_id else None
            action_kind = next_step.kind if next_step else None
            phase = draft_phase(turn, action_kind.lower()) if turn and action_kind else None
            candidates = []
            other_mass = probability_sum = None
            other_count = len(legal_pool)
            priors = {"pair": {}, "player": {}, "champion": {}}
        elif next_step is not None and legal_pool:
            status = "ACTIVE_TURN"
            turn: int | None = len(actions) + 1
            acting_team_id: str | None = next_step.team_id
            acting_team_name: str | None = team_name_by_id.get(acting_team_id, acting_team_id)
            opponent_team_id = next(t for t in team_ids if t != acting_team_id)
            action_kind: str | None = next_step.kind

            scored = self.score_legal_pool(
                legal_pool,
                kind=action_kind.lower(),
                turn=turn,
                patch=workspace_patch or patch_id,
                acting_team_id=acting_team_id,
                opponent_team_id=opponent_team_id,
                side=raw_side.lower(),
                as_of=as_of_dt,
                acting_picks_so_far=list(picks_by_team.get(acting_team_id, ())),
                opponent_picks_so_far=list(picks_by_team.get(opponent_team_id, ())),
                top_k=top_k,
                _scouting=active_scouting,
                _weights=active_weights,
                _source_mode=effective_source_mode,
            )
            priors = scored["priors"] if regime_status == "SAME_REGIME" else {"pair": {}, "player": {}, "champion": {}}
            phase: str | None = scored["phase"]
            scoring_limitations = list(scored.get("limitations") or [])
            candidates = [
                {
                    "rank": idx,
                    "champion_id": cid,
                    "champion_name": name_by_id.get(cid, cid),
                    "probability": _clamp_unit(prob),
                    "riot_catalog_image_url": images_by_name.get(name_by_id.get(cid, cid).casefold())
                    or images_by_name.get(cid.casefold()),
                }
                for idx, (cid, prob) in enumerate(scored["top_candidates"], 1)
            ]
            other_mass = _clamp_unit(scored["other_mass"]) if scored["other_mass"] is not None else None
            other_count = int(scored["other_count"])
            probability_sum = _clamp_unit(scored["probability_sum"]) if scored["probability_sum"] is not None else None
        elif next_step is not None and not legal_pool:
            status = "EMPTY_LEGAL_POOL"
            turn = len(actions) + 1
            acting_team_id = next_step.team_id
            acting_team_name = team_name_by_id.get(acting_team_id, acting_team_id)
            action_kind = next_step.kind
            phase = draft_phase(turn, action_kind.lower())
            candidates = []
            other_mass = None
            other_count = 0
            probability_sum = None
            priors = (self.query_priors(as_of_dt, scouting=active_scouting) if regime_status == "SAME_REGIME"
                      else {"pair": {}, "player": {}, "champion": {}})
        else:
            status = "PRIORITY_UNRESOLVED" if selection.missing_reason == "DRAFT_PRIORITY_UNRESOLVED" else "DRAFT_COMPLETE"
            turn = None
            acting_team_id = None
            acting_team_name = None
            action_kind = None
            phase = None
            candidates = []
            other_mass = None
            other_count = len(legal_pool)
            probability_sum = None
            priors = (self.query_priors(as_of_dt, scouting=active_scouting) if regime_status == "SAME_REGIME"
                      else {"pair": {}, "player": {}, "champion": {}})

        flex_by_team = [
            _flex_assignment_view(
                tid,
                team_name_by_id.get(tid, tid),
                selection.side_for(tid),
                [(cid, name_by_id.get(cid, cid)) for cid in picks_by_team.get(tid, ())],
                priors,
            )
            for tid in team_ids
        ]

        limitations = [
            "MODEL_NOT_ADMITTED: M02_L2_cond is an offline prospective shadow candidate pending G0-G8 admission; it never auto-picks or auto-locks.",
            "PATCH_POOL_MINUS_FEARLESS (DISABLEMENTS_UNVERIFIED): legal pool excludes confirmed Fearless picks and current-map actions, without official tournament disablement verification.",
            f"Strict AS_KNOWN_THEN counts: only series with released_at + 24h < {as_of_wire} (released before {cutoff_wire}) inform M02 features and 5! flex priors.",
            "M01 map win forecast is explicitly ABSTAIN (MODEL_NOT_ADMITTED — KR-GRID-03 awaiting sealed holdout).",
        ]
        if regime_status == "MODEL_NOT_ADMITTED_NEW_REGIME":
            limitations.insert(0, "MODEL_NOT_ADMITTED_NEW_REGIME: pre-reset scores and role priors withheld.")
        elif regime_status == "OUT_OF_DOMAIN":
            limitations.insert(0, f"OUT_OF_DOMAIN: patch outside {MODEL_PATCH_DOMAIN}. Scores and role priors withheld.")
        elif effective_synthetic:
            limitations.insert(
                0,
                "SYNTHETIC_FIXTURE: Deterministic synthetic M02 weights for offline rehearsal.",
            )
        if synthetic_override_limitation is not None and regime_status == "SAME_REGIME":
            limitations.insert(1, synthetic_override_limitation)
        limitations.extend(scoring_limitations)

        return DraftRangeResponse.model_validate({
            "schema_version": "1.0",
            "workspace_id": state["workspace_id"],
            "branch_id": state["branch_id"],
            "game_no": state["game_no"],
            "draft_id": state["draft"]["draft_id"],
            "draft_version": state["draft"]["draft_version"],
            "context_hash": ctx_ref["context_hash"],
            "as_of": as_of_wire,
            "embargo_hours": 24,
            "effective_release_cutoff": cutoff_wire,
            "status": status,
            "turn": turn,
            "acting_team_id": acting_team_id,
            "acting_team_name": acting_team_name,
            "action_kind": action_kind,
            "phase": phase,
            "patch_id": patch_id,
            "legal_pool_size": len(legal_pool),
            "pool_basis": pool_basis,
            "pool_basis_caveats": pool_basis_caveats,
            "source_mode": effective_source_mode,
            "synthetic": effective_synthetic,
            "top_k": top_k,
            "candidates": candidates,
            "other_mass": other_mass,
            "other_count": other_count,
            "probability_sum": probability_sum,
            "model_id": MODEL_ID,
            "model_weights_sha256": active_weights_sha256,
            "serving_admission": SERVING_ADMISSION,
            "regime_admission_status": regime_status,
            "shadow_status": SHADOW_STATUS,
            "flex_by_team": flex_by_team,
            "m01_map_win": M01MapWinAbstention().model_dump(mode="json"),
            "limitations": limitations,
        }).model_dump(mode="json"), scored

    def compare_workspace(self, state: dict[str, Any], request: ResearchWorkspaceRequest) -> ResearchComparison:
        backup = state.get("series_backup")
        if backup and not backup.get("restored_at"):
            raise domain.DomainError("STALE_CONTEXT", "Restore the saved series before comparing.", 409)
        if request.expected_context_hash and request.expected_context_hash != domain.digest(domain.current_context(state)):
            raise domain.DomainError("STALE_CONTEXT", "The draft changed. Refresh the series.", 409)
        view, scored = self._workspace_projection(state, request.top_k)
        side = fixture.map_selection(state).side_for(view["acting_team_id"]) if view["acting_team_id"] else None
        return _comparison(
            basis="WORKSPACE_SNAPSHOT", context=view["context_hash"], view=view, scored=scored,
            side=side if side in ("BLUE", "RED") else None,
            names={row["champion_id"]: row["name"] for row in fixture.champions_for(state)},
            images=self._catalog_images_by_name(),
        )

    def compare_prefix(self, request: ResearchPrefixRequest) -> ResearchComparison:
        fictional = request.patch_id in ("fixture-1", "fixture-2")
        if fictional:
            roster = {c["champion_id"]: c["name"] for c in fixture.SERIES_CHAMPIONS}
            images = {}
            patch = None
            edition = request.patch_id
        else:
            parse_patch_version(request.patch_id)
            patch = request.patch_id
            catalog = read_catalog(self._catalog_path)
            if not catalog.champions:
                raise domain.DomainError("SOURCE_UNAVAILABLE", "Local catalog unavailable. Try the fixture roster.", 503)
            roster = {c.id: c.name for c in catalog.champions}
            images = {c.id: c.image_url for c in catalog.champions}
            edition = catalog.version

        teams = {"BLUE": request.blue_team_id, "RED": request.red_team_id}
        if teams["BLUE"] == teams["RED"]:
            raise domain.DomainError("INVALID_SCHEMA", "Use distinct blue and red teams.")
        if request.ruleset == "STANDARD" and request.prior_map_champions:
            raise domain.DomainError("INVALID_SCHEMA", "Prior-map exclusions require Fearless.")
        excluded = request.prior_map_champions + [a.champion_id for a in request.actions]
        if len(excluded) != len(set(excluded)) or not set(excluded) <= roster.keys():
            raise domain.DomainError("INVALID_SCHEMA", "Select distinct champions from the active roster.")

        first = request.first_pick_side
        order = fixture.FIRST_SELECTION_RULES.draft_order
        sides = {"FIRST": first, "SECOND": "RED" if first == "BLUE" else "BLUE"}
        picks: dict[str, list[str]] = {"BLUE": [], "RED": []}
        for i, action in enumerate(request.actions):
            step = order[i]
            if (action.side, action.kind) != (sides[step.priority], step.kind):
                raise domain.DomainError("INVALID_SCHEMA", f"actions.{i} has the wrong side or kind.")
            if action.kind == "PICK":
                picks[action.side].append(action.champion_id)

        legal = sorted(roster.keys() - set(excluded))
        index = len(request.actions)
        step = order[index] if index < len(order) else None
        side = sides[step.priority] if step else None
        team = teams[side] if side else None
        kind = step.kind if step else None
        reset = self.active_reset_patch()
        regime = evaluate_model_regime_status(MODEL_PATCH_DOMAIN, reset, patch)
        scouting = self._get_synthetic_scouting() if fictional else self._scouting
        weights = SYNTHETIC_M02_WEIGHTS if fictional else self._weights
        source = "SYNTHETIC_FIXTURE" if fictional else self.source_mode
        notes = ["DISABLEMENTS_UNVERIFIED. This hypothetical pool does not establish tournament legality."]
        if fictional:
            notes.append("Fictional champion roster and synthetic counts.")
        else:
            notes.append(f"Local catalog {edition} ({catalog.status}). Historical champion availability is unverified.")
        if source == "SYNTHETIC_FIXTURE":
            notes.append("Synthetic weights for rehearsal only.")
        scored = None
        as_of = None
        if not step:
            status = "DRAFT_COMPLETE"
        elif not legal:
            status = "EMPTY_LEGAL_POOL"
        elif regime == "OUT_OF_DOMAIN" and source != "LEAGUEPEDIA_ARCHIVE":
            status = "REGIME_WITHHELD"
            notes.append(f"OUT_OF_DOMAIN: patch outside {MODEL_PATCH_DOMAIN}. Scores withheld.")
        elif regime == "MODEL_NOT_ADMITTED_NEW_REGIME" and source != "LEAGUEPEDIA_ARCHIVE":
            status = "REGIME_WITHHELD"
            notes.append("Model predates the active reset. Scores withheld.")
        else:
            status = "ACTIVE_TURN"
            opponent = "BLUE" if side == "RED" else "RED"
            as_of = scouting.list_teams()["default_as_of"]
            if source == "LEAGUEPEDIA_ARCHIVE":
                as_of = format_utc_wire(min(parse_utc(as_of), datetime.now(UTC)))
                notes.append("Leaguepedia CC BY-SA 3.0. Global action counts across patches, masked to this legal pool.")
            notes.append(f"Archive cutoff {as_of}. Only releases more than 24 hours earlier count.")
            scored = self.score_legal_pool(
                legal, kind=kind, turn=index + 1, patch=request.patch_id, acting_team_id=team,
                opponent_team_id=teams[opponent], side=side.lower(), as_of=as_of,
                acting_picks_so_far=picks[side], opponent_picks_so_far=picks[opponent],
                top_k=request.top_k, _scouting=scouting, _weights=weights, _source_mode=source,
            )
            notes.extend(scored["limitations"])
        view = {
            "status": status, "turn": index + 1 if step else None, "action_kind": kind, "acting_team_id": team,
            "phase": draft_phase(index + 1, kind) if kind else None, "legal_pool_size": len(legal),
            "patch_id": request.patch_id, "as_of": as_of,
            "source_mode": source, "synthetic": source == "SYNTHETIC_FIXTURE", "limitations": notes,
            "candidates": [
                {"rank": rank, "champion_id": cid, "champion_name": roster[cid],
                 "riot_catalog_image_url": images.get(cid), "probability": prob}
                for rank, (cid, prob) in enumerate(scored["top_candidates"], 1)
            ] if scored else [],
        }
        context = domain.digest({
            "prefix": request.model_dump(exclude={"top_k"}), "pool": legal, "edition": edition, "reset": reset,
            "as_of": as_of, "source": source, "weights": None if source == "LEAGUEPEDIA_ARCHIVE" else _weights_digest(weights),
            "scores": scored["all_probs"] if scored else None, "baseline": scored["baseline_probs"] if scored else None,
        })
        return _comparison(basis="HYPOTHETICAL_PREFIX", context=context, view=view, scored=scored, side=side,
                           names=roster, images=images)


BASELINE_ALPHA = 50.0


def masked_popularity_probs(legal: list[str], counts: Mapping[str, int]) -> dict[str, float]:
    """KR-GRID-02 B0_pop. Smooth only across the currently eligible choices."""
    if not legal:
        return {}
    ids = {champion_key(cid): cid for cid in legal}
    legal = list(ids.values())
    counts = _join_counts(counts, ids)
    denominator = sum(counts.values()) + BASELINE_ALPHA
    prior = BASELINE_ALPHA / len(legal)
    return {cid: (counts.get(cid, 0) + prior) / denominator for cid in legal}


def _comparison(*, basis, context, view, scored, side, names, images) -> ResearchComparison:
    baseline = scored["baseline_probs"] if scored else None
    notes = list(view["limitations"])
    if scored and not baseline:
        notes.append("B0 unavailable. No matching frozen global action counts at this cutoff.")
    public = view["source_mode"] == "LEAGUEPEDIA_ARCHIVE"
    ranks = {}
    if baseline:
        if (not public and baseline.keys() != scored["all_probs"].keys()) or abs(math.fsum(baseline.values()) - 1) > 1e-9:
            raise ValueError("M02 and B0 must normalize over the same legal pool.")
        ranks = {cid: i for i, cid in enumerate(sorted(baseline, key=lambda c: (-baseline[c], c)), 1)}
    candidates = []
    items = view["candidates"]
    if public and baseline:
        items = [dict(champion_id=cid, rank=rank, probability=None, champion_name=names.get(cid, cid),
                      riot_catalog_image_url=images.get(cid) or images.get(names.get(cid, cid).casefold())) for cid, rank in list(ranks.items())[:scored["top_k"]]]
    for item in items:
        cid = item["champion_id"]
        prob = item["probability"]
        candidates.append({
            "rank": item["rank"], "champion_id": cid, "champion_name": item["champion_name"],
            "riot_catalog_image_url": item["riot_catalog_image_url"], "m02_probability": prob,
            "b0_probability": baseline[cid] if baseline else None, "b0_rank": ranks.get(cid),
            "delta_vs_b0": prob - baseline[cid] if baseline and prob is not None else None,
            "rank_shift": ranks[cid] - item["rank"] if baseline and prob is not None else None,
        })
    # B0's remainder excludes the displayed M02 rows, not B0's own top k.
    shown = {item["champion_id"] for item in candidates}
    return ResearchComparison(
        m02_status="UNMATCHED_SOURCE" if public else "AVAILABLE" if scored else "UNAVAILABLE",
        as_of=view.get("as_of"), patch_id=view.get("patch_id"),
        eligible_maps=scored.get("eligible_maps") if scored else None,
        eligible_actions=scored.get("eligible_actions") if scored else None,
        latest_receipt=scored.get("latest_receipt") if scored else None,
        status=view["status"], context_sha256=context, basis=basis, synthetic=view["synthetic"],
        source_mode=view["source_mode"], serving_admission=SERVING_ADMISSION, shadow_status=SHADOW_STATUS,
        gate_summary="G4 failed on bans · G8 open", pool_basis="PATCH_POOL_MINUS_FEARLESS",
        pool_basis_caveats=["DISABLEMENTS_UNVERIFIED"], turn=view["turn"], phase=view["phase"],
        action_kind=view["action_kind"], acting_side=side, acting_team_id=view["acting_team_id"],
        legal_pool_size=view["legal_pool_size"], baseline_status="AVAILABLE" if baseline else "UNAVAILABLE",
        baseline_alpha=BASELINE_ALPHA, candidates=candidates, other_count=view["legal_pool_size"] - len(shown),
        m02_other_mass=scored["other_mass"] if scored else None,
        b0_other_mass=math.fsum(p for c, p in baseline.items() if c not in shown) if baseline else None,
        m02_probability_sum=scored["probability_sum"] if scored else None,
        b0_probability_sum=_clamp_unit(math.fsum(baseline.values())) if baseline else None,
        limitations=notes,
    )
