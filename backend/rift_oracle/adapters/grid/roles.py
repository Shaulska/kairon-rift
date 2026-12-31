"""GRID-only retrospective role evidence and embargoed pick-time inference.

Coordinates, purchased items and unit counts are observer observations. Labels
and the disjoint-window silver reference are heuristics, not official roles.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from itertools import permutations
from math import isfinite, log2, prod
from statistics import median

from .hygiene import classify_reversal, is_stage_test_account, stable_id

ROLES = ("TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT")
LANES = ("BOTTOM", "MIDDLE", "TOP")
EMBARGO = timedelta(hours=24)
PETS = {"gustwalker hatchling", "mosstomper seedling", "scorchclaw pup"}
UPGRADES = {"runic compass", "bounty of worlds", "celestial opposition", "dream maker",
            "solstice sleigh", "bloodsong", "zaz'zak's realmspike"}


def _instant(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("A timezone-aware source instant is required")
    return value.astimezone(UTC)


def _number(value):
    return type(value) in (int, float) and isfinite(value)


def _lane_median(samples, *, start=None, end=None, strict_start=False, min_samples=5, min_span=120):
    if start is not None or end is not None:
        filtered = {
            s: v for s, v in samples.items()
            if (start is None or (s > start if strict_start else s >= start))
            and (end is None or s <= end)
        }
    else:
        filtered = samples
    if len(filtered) >= min_samples and max(filtered) - min(filtered) >= min_span:
        return median(filtered.values())
    return None


@dataclass
class PlayerEvidence:
    champion: str | None = None
    neutral: int | None = None
    cs: int | None = None
    vision: float | None = None
    atlas_seconds: dict = field(default_factory=dict)
    early_atlas_inventory: bool = False
    early_positions: dict = field(default_factory=dict)
    late_positions: dict = field(default_factory=dict)
    early_median: float | None = None
    early_full_median: float | None = None
    silver_a_median: float | None = None
    silver_b_median: float | None = None
    late_median: float | None = None
    jungle_pet: bool = False
    support_upgrade: bool = False
    quarantined: bool = False
    champion_conflict: bool = False
    neutral_conflict: bool = False
    cs_conflict: bool = False

    def lane_score(self, late=False, window="120_420"):
        if late:
            if self.late_positions:
                return _lane_median(self.late_positions)
            return self.late_median
        if window == "0_540":
            if self.early_positions:
                return _lane_median(self.early_positions, start=0, end=540, min_samples=5, min_span=120)
            return self.early_full_median
        if window == "120_420":
            if self.early_positions:
                return _lane_median(self.early_positions, start=120, end=420, min_samples=5, min_span=120)
            return self.early_median
        raise ValueError(f"Unsupported lane window: {window}")

    def silver_lane_scores(self):
        if self.early_positions:
            return (
                _lane_median(self.early_positions, start=120, end=270, min_samples=5, min_span=60),
                _lane_median(self.early_positions, start=270, end=420, strict_start=True, min_samples=5, min_span=60),
            )
        return self.silver_a_median, self.silver_b_median


@dataclass(frozen=True)
class DraftPick:
    turn: int
    team_id: str
    champion: str
    at: datetime


class TeamEvidence(dict):
    """Private roster evidence supplied by one collector and map."""
    invalid = False
    completed = False


@dataclass
class MapEvidence:
    teams: dict[str, TeamEvidence] = field(default_factory=dict)
    draft: list[DraftPick] = field(default_factory=list)
    started_at: datetime | None = None
    completed_at: datetime | None = None
    first_draft_at: datetime | None = None
    player_teams: dict[str, str] = field(default_factory=dict)
    turns: int = 0
    draft_invalid: bool = False
    invalid: bool = False

    def invalidate(self):
        self.invalid = True
        for roster in self.teams.values():
            roster.invalid = True

    def roster(self, tid):
        if tid not in self.teams:
            self.teams[tid] = TeamEvidence()
            self.teams[tid].invalid = self.invalid
        return self.teams[tid]

    @property
    def draft_complete(self):
        sides = Counter(pick.team_id for pick in self.draft)
        return (not self.invalid and not self.draft_invalid and self.turns == 20
                and sorted(sides.values()) == [5, 5]
                and len({pick.champion for pick in self.draft}) == 10)

    def compact(self):
        for roster in self.teams.values():
            for p in roster.values():
                p.early_median = p.lane_score(window="120_420")
                p.early_full_median = p.lane_score(window="0_540")
                p.silver_a_median, p.silver_b_median = p.silver_lane_scores()
                p.late_median = p.lane_score(late=True)
                p.early_positions.clear()
                p.late_positions.clear()


def _units(items):
    if items is None:
        return None, {}
    if not isinstance(items, (list, tuple)):
        return False, {}
    values = {}
    valid = True
    for item in items:
        if not isinstance(item, Mapping):
            valid = False
            continue
        name = item.get("unitName")
        if name in ("minion", "neutralMinion"):
            n = item.get("count")
            values[name] = n if name not in values and type(n) is int and n >= 0 else None
    return valid, values


def _player(raw, p, seconds, *, full=False):
    if is_stage_test_account(raw.get("id"), raw.get("name")):
        p.quarantined = True
    if "character" in raw:
        cid = stable_id((raw["character"] or {}).get("id"))
        if cid and p.champion and cid != p.champion:
            p.champion_conflict = True
        p.champion = None if p.champion_conflict else cid
    if "unitKills" in raw:
        valid_list, counts = _units(raw["unitKills"])
        if valid_list is False:
            p.neutral_conflict = True
            p.cs_conflict = True
            p.neutral = None
            p.cs = None
        elif valid_list is True:
            for key, attr, conflict_attr in (
                ("neutralMinion", "neutral", "neutral_conflict"),
                ("minion", "cs", "cs_conflict"),
            ):
                if key in counts:
                    val = counts[key]
                    prev = getattr(p, attr)
                    if val is None or (prev is not None and val < prev):
                        setattr(p, conflict_attr, True)
                        setattr(p, attr, None)
                    elif not getattr(p, conflict_attr):
                        setattr(p, attr, val)
                elif full:
                    prev = getattr(p, attr)
                    if prev is not None and prev > 0:
                        setattr(p, conflict_attr, True)
                        setattr(p, attr, None)
                    elif prev is None and not getattr(p, conflict_attr) and (
                        counts or (seconds is not None and seconds >= 120)
                    ):
                        # Authoritative includesFullState snapshots omit zero-count unitKill entries.
                        setattr(p, attr, 0)
    if "visionScore" in raw:
        score = raw["visionScore"]
        p.vision = score if _number(score) and score >= 0 else None
    if seconds is None or seconds < 0:
        return
    if seconds <= 840:
        xy = raw.get("position") or {}
        if _number(xy.get("x")) and _number(xy.get("y")):
            samples = p.early_positions if seconds <= 540 else p.late_positions
            samples[seconds] = xy["y"] - xy["x"]
    if "inventory" in raw:
        for item in (raw["inventory"] or {}).get("items", ()) or ():
            if not isinstance(item, Mapping):
                continue
            name = item.get("name")
            if not isinstance(name, str) or item.get("quantity", 1) == 0:
                continue
            normalized = name.strip().casefold()
            if normalized in PETS:
                p.jungle_pet = True
            if seconds <= 90 and normalized == "world atlas":
                p.early_atlas_inventory = True
            if seconds > 540 and normalized in UPGRADES:
                p.support_upgrade = True


def _draft_action(gm, game, event, at):
    gm.first_draft_at = gm.first_draft_at or at
    gm.turns += 1
    actions = game.get("draftActions") or ()
    action = actions[0] if len(actions) == 1 else {}
    kind = "pick" if event["type"] == "team-picked-character" else "ban"
    expected = "ban" if gm.turns <= 6 or 13 <= gm.turns <= 16 else "pick"
    actor, target = event.get("actor") or {}, event.get("target") or {}
    drafter, character = action.get("drafter") or {}, action.get("draftable") or {}
    team, champion = stable_id(actor.get("id")), stable_id(target.get("id"))
    if (type(action.get("sequenceNumber")) is not int or action["sequenceNumber"] != gm.turns
            or gm.turns > 20 or expected != kind or action.get("type") != kind
            or team is None or team != drafter.get("id") or team != (actor.get("state") or {}).get("id")
            or team not in {t.get("id") for t in game.get("teams", ())}
            or actor.get("type") != "team" or drafter.get("type") != "team"
            or champion is None or champion != character.get("id") or champion != (target.get("state") or {}).get("id")
            or target.get("type") != "character" or character.get("type") != "character"):
        gm.draft_invalid = True
    elif kind == "pick":
        gm.draft.append(DraftPick(gm.turns, team, champion, at))


class RoleCollector:
    """Stream one admitted session in physical order. Callers independently admit completed maps."""
    def __init__(self):
        self.maps = {}
        self._purchases = {}
        self._known_purchases = set()
        self._denied_players = set()
        self.potential_role_fields = Counter()
        self.session_invalid = False

    def _check_role_fields(self, p):
        for key in ("role", "roles"):
            if key in p:
                self.potential_role_fields["present"] += 1
                if p[key]:
                    self.potential_role_fields["populated"] += 1

    def observe(self, event, occurred_at):
        at = _instant(occurred_at)
        kind = event.get("type")
        state = event.get("seriesState") or {}
        games = state.get("games") or ()
        reversal = classify_reversal(event)
        unknown_purchase_reversal = False
        if kind == "player-purchased-item":
            eid = event.get("id")
            if type(eid) is int or stable_id(eid):
                self._known_purchases.add(eid)
        if reversal:
            if reversal.base_name == "player-purchased-item":
                unknown_purchase_reversal = reversal.reverted_event_id not in self._known_purchases
                self._known_purchases.discard(reversal.reverted_event_id)
                player = self._purchases.pop(reversal.reverted_event_id, None)
                if player is not None:
                    player.atlas_seconds.pop(reversal.reverted_event_id, None)
            if not games and (unknown_purchase_reversal or reversal.base_name in (
                    "series-started-game", "series-ended-game", "team-picked-character", "team-banned-character")):
                self.session_invalid = True
                for gm in self.maps.values():
                    gm.invalidate()
        for team in state.get("teams") or ():
            for p in team.get("players") or ():
                self._check_role_fields(p)
                pid = stable_id(p.get("id"))
                if pid and is_stage_test_account(pid, p.get("name")):
                    self._denied_players.add(pid)
        for game in games:
            gid = stable_id(game.get("id"))
            if gid is None:
                continue
            gm = self.maps.get(gid)
            if gm is None:
                gm = self.maps[gid] = MapEvidence(invalid=self.session_invalid)
            if unknown_purchase_reversal:
                gm.invalidate()
            if reversal:
                if reversal.base_name in ("team-picked-character", "team-banned-character"):
                    gm.draft_invalid = True
                if reversal.base_name in ("series-started-game", "series-ended-game"):
                    gm.invalidate()
            if gm.completed_at is not None:
                continue
            if kind in ("team-picked-character", "team-banned-character"):
                if len(games) == 1:
                    _draft_action(gm, game, event, at)
                else:
                    gm.draft_invalid = True
            seconds = (game.get("clock") or {}).get("currentSeconds")
            seconds = seconds if _number(seconds) else None
            teams = game.get("teams") or ()
            full = (event.get("includesFullState") is True and state.get("valid") is True
                    and game.get("valid") is not False and game.get("started") is not False)
            if game.get("started") is True:
                gm.started_at = gm.started_at or at
            for team in teams:
                tid = stable_id(team.get("id"))
                if tid is None:
                    gm.invalidate()
                    continue
                roster = gm.roster(tid)
                for raw in team.get("players") or ():
                    pid = stable_id(raw.get("id"))
                    if pid is None:
                        gm.invalidate()
                        continue
                    if pid not in roster:
                        roster[pid] = PlayerEvidence()
                    if gm.player_teams.setdefault(pid, tid) != tid:
                        gm.invalidate()
                    if pid in self._denied_players:
                        roster[pid].quarantined = True
                    self._check_role_fields(raw)
                    _player(raw, roster[pid], seconds, full=full)
            if kind == "player-purchased-item" and len(games) == 1 and seconds is not None and 0 <= seconds <= 90:
                target, actor = event.get("target") or {}, event.get("actor") or {}
                ast = actor.get("state") or {}
                pid, tid = stable_id(actor.get("id")), stable_id(ast.get("teamId"))
                eid = event.get("id")
                if ((target.get("state") or {}).get("name") == "World Atlas" and target.get("type") == "item"
                        and actor.get("type") == "player" and pid and ast.get("id") == pid and tid
                        and (type(eid) is int or stable_id(eid))):
                    roster = gm.roster(tid)
                    if pid not in roster:
                        roster[pid] = PlayerEvidence()
                    roster[pid].atlas_seconds[eid] = seconds
                    self._purchases[eid] = roster[pid]
            if (game.get("started") is True and game.get("finished") is True and len(teams) == 2
                    and len({stable_id(t.get("id")) for t in teams}) == 2
                    and all(type(t.get("won")) is bool for t in teams) and sum(t["won"] for t in teams) == 1):
                gm.completed_at = at
                for roster in gm.teams.values():
                    roster.completed = True


@dataclass(frozen=True)
class RoleLabel:
    role: str | None
    basis: str
    missing: tuple[str, ...] = ()

    @property
    def provenance(self):
        if self.role is None:
            return "ROLE_UNRESOLVED"
        if self.basis.startswith("SILVER"):
            return "HELD_OUT_SILVER_TELEMETRY"
        if "PRIOR_PLAYER_MAJORITY_SWAP" in self.basis:
            return "LANE_SWAP_PRIOR_STABILIZED"
        return "COMPLETED_MAP_TELEMETRY"


def _empty(players, reason):
    return {pid: RoleLabel(None, reason) for pid in players}


def _lanes(players, labels, *, window="120_420", priors=None):
    remaining = [pid for pid, label in labels.items() if label.role is None]
    if len(remaining) != 3:
        return
    scores = {pid: players[pid].lane_score(late=False, window=window) for pid in remaining}
    if any(score is None for score in scores.values()):
        return
    ordered = sorted(remaining, key=scores.get)
    if any(scores[right] - scores[left] < 1000 for left, right in zip(ordered, ordered[1:])):
        return
    projected = dict(zip(ordered, LANES))
    agreed = projected.copy()
    if priors:
        for pid in ordered:
            counts = priors["player"].get(pid, {})
            total = sum(counts.values())
            majority = next((r for r in LANES if counts.get(r, 0) * 2 > total), None)
            if majority:
                agreed[pid] = majority
    # A majority can correct any reciprocal lane swap. Incomplete/conflicting
    # reassignment does not displace another player's unique positional evidence.
    if len(set(agreed.values())) != len(ordered):
        agreed = projected
    base_tag = "EARLY_120_420_MEDIAN_Y_MINUS_X" if window == "120_420" else "EARLY_0_540_MEDIAN_Y_MINUS_X"
    for pid, role in agreed.items():
        basis = base_tag
        if role != projected[pid]:
            basis += "_PRIOR_PLAYER_MAJORITY_SWAP"
        labels[pid] = RoleLabel(role, basis)


def _silver_lanes(players, labels):
    """Require separation and identical ordering on disjoint 120-270s and 270-420s windows."""
    remaining = [pid for pid, label in labels.items() if label.role is None]
    if len(remaining) != 3:
        return
    pairs = {pid: players[pid].silver_lane_scores() for pid in remaining}
    if any(a is None or b is None for a, b in pairs.values()):
        return
    scores_a = {pid: pairs[pid][0] for pid in remaining}
    scores_b = {pid: pairs[pid][1] for pid in remaining}
    ord_a = sorted(remaining, key=scores_a.get)
    ord_b = sorted(remaining, key=scores_b.get)
    if ord_a != ord_b:
        return
    if any(scores_a[r] - scores_a[l] < 1000 for l, r in zip(ord_a, ord_a[1:])):
        return
    if any(scores_b[r] - scores_b[l] < 1000 for l, r in zip(ord_b, ord_b[1:])):
        return
    for pid, role in zip(ord_a, LANES):
        labels[pid] = RoleLabel(role, "SILVER_DISJOINT_EARLY_SPLIT_Y_MINUS_X")


def label_team(players, *, priors=None, window="120_420"):
    """Infer roles on a completed five-player team; each label carries its evidence."""
    if isinstance(players, TeamEvidence):
        if players.invalid:
            return _empty(players, "INVALID_MAP_EVIDENCE")
        if not players.completed:
            return _empty(players, "MAP_COMPLETION_UNVERIFIED")
    if len(players) != 5 or any(p.quarantined for p in players.values()):
        return _empty(players, "INCOMPLETE_OR_QUARANTINED_ROSTER")
    labels = _empty(players, "INSUFFICIENT_OR_CONFLICTING_ROLE_EVIDENCE")
    # At least three explicit counters, a ten-kill margin, and a minimum of
    # twenty neutral kills. Partial deltas preserve prior observations; missing
    # neutral categories never enter as zeros outside authoritative full states.
    counts = sorted(((p.neutral, pid) for pid, p in players.items() if p.neutral is not None), reverse=True)
    jungle = None
    if len(counts) >= 3 and counts[0][0] >= 20 and counts[0][0] - counts[1][0] >= 10:
        jungle = counts[0][1]
        gaps = ("TEAM_NEUTRAL_COUNTS_INCOMPLETE",) if len(counts) != 5 else ()
        labels[jungle] = RoleLabel("JUNGLE", "HIGHEST_OBSERVED_NEUTRAL_MINION_WITH_MARGIN", gaps)
    # Require an early World Atlas (purchase in 2025 or auto-granted inventory in
    # 2026 during 0-90s) plus two corroborating end-map signals. Multiple eligible
    # holders cause abstention.
    cs = [p.cs for p in players.values() if p.cs is not None]
    visions = [p.vision for p in players.values() if p.vision is not None]
    if len(cs) >= 3 and len(visions) >= 3:
        supports = [pid for pid, p in players.items()
                    if (p.early_atlas_inventory or any(0 <= s <= 90 for s in p.atlas_seconds.values()))
                    and p.cs is not None and p.cs <= sorted(cs)[1]
                    and p.vision is not None and p.vision > 0 and p.vision >= median(visions)]
        if len(supports) == 1 and supports[0] != jungle:
            labels[supports[0]] = RoleLabel("SUPPORT", "EARLY_WORLD_ATLAS_LOW_CS_HIGH_VISION",
                                            () if len(cs) == len(visions) == 5 else ("TEAM_METRICS_INCOMPLETE",))
        elif jungle and jungle in supports:
            labels[jungle] = RoleLabel(None, "CONFLICTING_SUPPORT_JUNGLE_EVIDENCE")
    _lanes(players, labels, window=window, priors=priors)
    return labels


def silver_labels(players):
    """Disjoint telemetry for held-out agreement, never a gold role annotation.

    Accuracy against independently adjudicated roles remains NOT_MEASURED.
    """
    if isinstance(players, TeamEvidence):
        if players.invalid:
            return _empty(players, "INVALID_MAP_EVIDENCE")
        if not players.completed:
            return _empty(players, "MAP_COMPLETION_UNVERIFIED")
    if len(players) != 5 or any(p.quarantined for p in players.values()):
        return _empty(players, "SILVER_INCOMPLETE_OR_QUARANTINED_ROSTER")
    labels = _empty(players, "SILVER_INSUFFICIENT_EVIDENCE")
    junglers = [pid for pid, p in players.items() if p.jungle_pet]
    supports = [pid for pid, p in players.items() if p.support_upgrade]
    if len(junglers) == 1 and junglers[0] not in supports:
        labels[junglers[0]] = RoleLabel("JUNGLE", "SILVER_JUNGLE_PET_INVENTORY")
    if len(supports) == 1 and supports[0] not in junglers:
        labels[supports[0]] = RoleLabel("SUPPORT", "SILVER_UPGRADED_SUPPORT_ITEM_AFTER_9_MIN")
    _silver_lanes(players, labels)
    return labels


@dataclass(frozen=True)
class RoleObservation:
    player_id: str | None
    champion: str | None
    role: str | None
    completed_at: datetime
    received_at: datetime | None = None


def build_priors(history, as_of, *, released_through=None):
    """Count strictly disclosed observations. Use a confirmed series end as release anchor."""
    target = _instant(as_of)
    cutoff = target - EMBARGO
    priors = {"pair": {}, "player": {}, "champion": {}}
    for row in history:
        if row.received_at is not None and _instant(row.received_at) > target:
            continue
        completed = _instant(row.completed_at)
        mature = completed <= released_through if released_through is not None else completed < cutoff
        if not mature or row.role not in ROLES:
            continue
        p, c = stable_id(row.player_id), stable_id(row.champion)
        groups = []
        if p:
            groups.append(priors["player"].setdefault(p, {}))
        if c:
            groups.append(priors["champion"].setdefault(c, {}))
        if p and c:
            groups.append(priors["pair"].setdefault(p, {}).setdefault(c, {}))
        for counts in groups:
            counts[row.role] = counts.get(row.role, 0) + 1
    return priors


@dataclass(frozen=True)
class FlexResult:
    status: str
    marginals: tuple[dict[str, float], ...]
    entropy_bits: float
    unassigned_mass: float
    assignment_count: int
    basis: tuple[str, ...]
    top_assignment_probability: float | None


def resolve_flex(picks: Sequence[tuple[str | None, str | None]], priors):
    """Enumerate injective role assignments for the observed prefix (120 for five picks).

    Unknown picks have neutral combinatorial weight but no reported observed
    marginal. Unassigned mass is the share of five roles with no evidenced
    pick, including unfilled prefix slots. Entropy is in bits over the prefix.
    """
    if len(picks) > 5:
        raise ValueError("At most five observed picks per team")
    tables, basis = [], []
    seen_players, seen_champs = set(), set()
    invalid = False
    for pid, champ in picks:
        if (pid and pid in seen_players) or (champ and champ in seen_champs):
            invalid = True
        seen_players.add(pid)
        seen_champs.add(champ)
        options = (("PLAYER_CHAMPION", priors["pair"].get(pid, {}).get(champ)),
                   ("PLAYER", priors["player"].get(pid)), ("CHAMPION", priors["champion"].get(champ)))
        source, table = next(((s, t) for s, t in options if t), ("UNKNOWN", None))
        # Jeffreys half-count on observed support. Common denominators cancel
        # in the exact joint posterior, so integer weights 2*n + 1 suffice.
        tables.append({r: 2*n + 1 for r, n in table.items()} if table else None)
        basis.append(source)
    weighted = []
    if not invalid:
        for assignment in permutations(ROLES, len(picks)):
            weight = prod(t.get(r, 0) if t else 1 for t, r in zip(tables, assignment))
            if weight:
                weighted.append((assignment, weight))
    total = sum(w for _, w in weighted)
    marginal_counts = [Counter() for _ in picks]
    for assignment, w in weighted:
        for counts, role, evidence in zip(marginal_counts, assignment, tables):
            if evidence:
                counts[role] += w
    marginals = tuple({r: n/total for r, n in counts.items()} for counts in marginal_counts)
    admitted = sum(bool(m) for m in marginals)
    status = "UNKNOWN"
    if picks and admitted == len(picks):
        status = "RESOLVED" if len(weighted) == 1 else "FLEX_AMBIGUOUS"
    entropy = -sum((w/total) * log2(w/total) for _, w in weighted)
    top = max(w for _, w in weighted)/total if picks and weighted else None
    return FlexResult(status, marginals, entropy, (5-admitted)/5, len(weighted), tuple(basis), top)
