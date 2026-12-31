"""Private GRID observer telemetry, bounded by physical order and one map-clock cutoff."""
from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from dataclasses import asdict, dataclass, field
from math import ceil, isfinite

from .dragon_window import CUTOFF, DragonWindow, is_dragon
from .hygiene import classify_reversal, is_stage_test_account, stable_id

SPATIAL = "OBSERVER_SPATIAL_PROXY"
VISIBILITY = "TEAM_VISION_UNKNOWN"
OBSERVED = "OBSERVED_OBJECTIVE"
OBJECTIVES = {
    "slayVoidGrub": "VOID_GRUB", "slayRiftScuttlerTop": "SCUTTLER_TOP",
    "slayRiftScuttlerBot": "SCUTTLER_BOT", "destroyTurretPlateTop": "PLATE_TOP",
    "destroyTurretPlateMid": "PLATE_MID", "destroyTurretPlateBot": "PLATE_BOT",
    "slayRiftHerald": "HERALD", "slayBaron": "BARON",
    "slayAtakhan": "ATAKHAN", "slayVoraciousAtakhan": "ATAKHAN", "slayRuinousAtakhan": "ATAKHAN",
}
WARD_ITEMS = {"Control Ward": "CONTROL_WARD", "Oracle Lens": "ORACLE_LENS",
              "Farsight Alteration": "FARSIGHT_ALTERATION", "Stealth Ward": "STEALTH_WARD"}
NPC_IDS = {"voidGrub1", "voidGrub2", "voidGrub3", "riftHerald", "riftScuttlerTop",
           "riftScuttlerBot", "baron", "atakhan", "elderDragon"}
ECONOMY = ("money", "netWorth", "visionScore")


def _number(value):
    return type(value) in (int, float) and isfinite(value)


def _object(value):
    return value if isinstance(value, Mapping) else {}


def _items(value):
    return isinstance(value, (list, tuple)) and all(isinstance(x, Mapping) for x in value)


def _position(value):
    point = _object(value)
    if all(_number(point.get(k)) for k in ("x", "y")):
        return {"x": point["x"], "y": point["y"]}
    return None


def _sector(point):
    """Coarse geometric proxy in Summoner's Rift map units; omit bases and ambiguous regions."""
    if point is None:
        return None
    x, y = point["x"], point["y"]
    if not (0 <= x <= 15000 and 0 <= y <= 15000):
        return None
    if abs(x + y - 14500) <= 1500 and abs(y - x) >= 1800:
        return "TOP_RIVER" if y > x else "BOT_RIVER"
    if min(x, y) >= 1800 and max(x, y) <= 13000 and abs(y - x) <= 1000:
        return "MID_LANE"
    if y - x >= 3000 and (x <= 1600 or y >= 13000):
        return "TOP_LANE"
    if x - y >= 3000 and (y <= 1600 or x >= 13000):
        return "BOT_LANE"
    return None


def _pit_proximity(point):
    """Approximate 900-map-unit circles around the two fixed Summoner's Rift pits."""
    if point is not None:
        for x, y, name in ((9850, 4400, "DRAGON_PIT"), (5000, 10400, "UPPER_PIT")):
            if (point["x"] - x) ** 2 + (point["y"] - y) ** 2 <= 900 ** 2:
                return name + "_PROXIMITY"
    return None


def _respawn(value):
    clock = _object(value)
    if not _number(clock.get("currentSeconds")):
        return None
    result = {"currentSeconds": clock["currentSeconds"]}
    for k in ("ticking", "ticksBackwards"):
        if k in clock:
            if type(clock[k]) is not bool:
                return None
            result[k] = clock[k]
    return result


def _entity(identity, fields):
    return {**identity, **dict.fromkeys(fields), "observed_at": {},
            "reasons": dict.fromkeys(fields, "FIELD_NOT_OBSERVED_IN_BIN")}


def _put(row, key, value, mark, reason="MALFORMED_OR_NULL_FIELD"):
    row[key] = value
    row["observed_at"][key] = mark
    if value is None:
        row["reasons"][key] = reason
    else:
        row["reasons"].pop(key, None)


def _family(kind):
    if not isinstance(kind, str):
        return None
    for prefix in ("player-completed-", "team-completed-"):
        if kind.startswith(prefix):
            return OBJECTIVES.get(kind[len(prefix):])
    return None


def _single_dragon_team(teams, covered):
    """Apply DragonWindow's complete-collection semantics to both teams at one full snapshot."""
    positive = []
    for team in teams:
        objectives = team.get("objectives")
        if not _items(objectives):
            return None
        counts = {}
        for objective in objectives:
            kind = objective.get("type")
            if not isinstance(kind, str):
                return None
            if is_dragon(kind):
                count = objective.get("completionCount")
                if type(count) is not int or count < 0 or kind in counts:
                    return None
                counts[kind] = count
        if any(counts.values()):
            positive.append(team["id"])
        elif counts.get("slayDragon") != 0 and not covered:
            return None
    return positive[0] if len(positive) == 1 else None


@dataclass
class _Objective:
    times: list = field(default_factory=list)
    counter: int | None = None
    counter_seconds: float | None = None
    counter_line: int | None = None
    full: bool = False
    conflict: str | None = None
    witness_zero: bool = False
    witness_seconds: float | None = None
    witness_line: int | None = None
    post_cutoff_positive: bool = False
    witness_blocked: str | None = None

    def measure(self, count, seconds, line, full):
        if type(count) is not int or count < 0:
            self.conflict = "MALFORMED_OBJECTIVE_COUNTER"
        elif full and count < len(self.times):
            self.conflict = "OBJECTIVE_COUNTER_CONFLICT"
        elif self.counter is not None and count < self.counter:
            self.conflict = "OBJECTIVE_COUNTER_ROLLBACK"
        else:
            self.counter, self.counter_seconds, self.counter_line, self.full = count, seconds, line, full

    def result(self, cutoff, invalid):
        reason = invalid or self.conflict
        count = basis = None
        witness_seconds = witness_line = None
        if not reason:
            if self.counter_seconds == cutoff and self.full and self.counter >= len(self.times):
                count, basis = self.counter, "OBSERVED_CUMULATIVE_AT_CUTOFF"
                witness_seconds, witness_line = self.counter_seconds, self.counter_line
            elif self.counter or self.times:
                count = max(self.counter or 0, len(self.times))
                basis, reason = "OBSERVED_LOWER_BOUND", "INCOMPLETE_CUTOFF_COUNTER"
            elif self.witness_zero:
                count, basis = 0, "FIRST_FULL_MONOTONE_ZERO"
                witness_seconds, witness_line = self.witness_seconds, self.witness_line
            else:
                reason = self.witness_blocked or "NO_AUTHORITATIVE_CUTOFF_COUNT"
        return {"count": count, "count_basis": basis, "reason": reason, "evidence_basis": OBSERVED,
                "cutoff_seconds": cutoff, "witness_seconds": witness_seconds, "witness_line": witness_line,
                "times": [] if invalid or self.conflict else [x["seconds"] for x in self.times],
                "events": [] if invalid or self.conflict else deepcopy(self.times),
                "counter_seconds": self.counter_seconds, "counter_line": self.counter_line}


class MacroExtractor:
    """Collect unique physical-order events in one admitted feed session, for one preselected map.

    Freeze prefix frames/actions on the first map clock above the cutoff, including against
    subsequent rollbacks. When allow_post_cutoff_witness=True, continue reading only until the
    first authoritative includesFullState snapshot at clock >= cutoff_seconds to resolve Option A
    monotone-zero cumulative counts while keeping witness_seconds/witness_line separate from
    cutoff_seconds and keeping frames strictly frozen at the physical cutoff.
    Each 2s frame contains only observations in (t-2, t], with their actual source marks.
    A role_lookup(team_id, player_id, seconds, line) may return a prior role and available_line.
    """

    def __init__(self, game_id, team_ids, *, cutoff_seconds=CUTOFF, role_lookup=None,
                 allow_post_cutoff_witness=False):
        team_ids = tuple(team_ids)
        if not stable_id(game_id) or len(team_ids) != 2 or not all(map(stable_id, team_ids)) or len(set(team_ids)) != 2:
            raise ValueError("STABLE_MAP_AND_TWO_TEAMS_REQUIRED")
        if type(cutoff_seconds) is not int or cutoff_seconds < 0:
            raise ValueError("NONNEGATIVE_INTEGER_CUTOFF_REQUIRED")
        self.game_id, self.team_ids, self.cutoff_seconds = game_id, team_ids, cutoff_seconds
        self.role_lookup = role_lookup
        self.allow_post_cutoff_witness = bool(allow_post_cutoff_witness)
        self.dragon = DragonWindow(game_id, team_ids, cutoff_seconds=cutoff_seconds)
        self._frames = {}
        self._objectives = {f: {t: _Objective() for t in team_ids} for f in sorted(set(OBJECTIVES.values()))}
        self._ward_purchases, self._casts, self._observed_actions = {}, {}, {}
        self._reversed_purchase_teams: set[str] = set()
        self._reversed_purchases = {}
        self._quarantined = {}
        self._reasons = set()
        self._invalid = self._last_clock = None
        self._invalid_at = None
        self._first_dragon_witness = None
        self._prefix_closed = False
        self._first_full_witness_seen = False
        self._witness_rollback = False
        self._witness_invalid = None
        self._closed = False

    def invalidate(self, reason, seconds=None):
        """Allow a stream owner to mark a delivery conflict or an inadmissible session."""
        if self._invalid is None:
            self._invalid = reason
            self._invalid_at = max(self._last_clock or 0, seconds or 0)
        self._reasons.add(reason)

    def _observe_post_cutoff_witness(self, event, state, game, games, seconds, line, reversal):
        """Option A monotone-zero witness pass after cutoff; never mutates frozen prefix frames."""
        if self._first_full_witness_seen:
            self._closed = True
            return
        if state.get("valid") is False or game.get("valid") is False:
            self._witness_invalid = self._witness_invalid or "INVALID_MAP_OR_SESSION"
            self.dragon.observe(event, line)
            return
        if game.get("started") is False:
            return
        if not _number(seconds) or seconds < 0:
            self._witness_invalid = self._witness_invalid or "GAME_CLOCK_MISSING_OR_MALFORMED"
            return
        if self._last_clock is not None and seconds < self._last_clock:
            self._witness_rollback = True
        self._last_clock = seconds
        teams = game.get("teams", ())
        if not _items(teams):
            self._witness_invalid = self._witness_invalid or "MALFORMED_TEAM_OR_OBJECTIVE_LIST"
            return
        ids = [stable_id(t.get("id")) for t in teams]
        if len(set(ids)) != len(ids) or not set(ids).issubset(self.team_ids):
            self._witness_invalid = self._witness_invalid or "AMBIGUOUS_GAME_TEAMS"
            return
        kind = event.get("type")
        if not isinstance(kind, str) or any(key in event and not isinstance(event[key], Mapping) for key in ("actor", "target")):
            self._witness_invalid = self._witness_invalid or "MALFORMED_EVENT"
            return
        self.dragon.observe(event, line)
        actor = _object(event.get("actor"))
        if reversal:
            ref, base = reversal.reverted_event_id, reversal.base_name
            linked = self._observed_actions.get(ref)
            if linked and linked[1] in self._objectives:
                self._objectives[linked[1]][linked[2]].witness_blocked = "OBJECTIVE_REVERSAL"
            elif (family := _family(base)):
                for entry in self._objectives[family].values():
                    entry.witness_blocked = "UNRESOLVED_OBJECTIVE_REVERSAL"
            elif base == "series-started-game":
                self._witness_invalid = self._witness_invalid or "REVERSED_GAME_START"
        elif len(games) == 1 and (family := _family(kind)):
            actor_state = _object(actor.get("state"))
            team = actor.get("id") if kind.startswith("team-") else actor_state.get("teamId")
            if team in self.team_ids:
                self._objectives[family][team].post_cutoff_positive = True
            else:
                for entry in self._objectives[family].values():
                    entry.witness_blocked = entry.witness_blocked or "OBJECTIVE_ATTRIBUTION_UNKNOWN"
        full = (event.get("includesFullState") is True and state.get("valid") is True
                and game.get("valid") is not False and game.get("started") is not False
                and set(ids) == set(self.team_ids))
        per_team_counts = {}
        per_team_complete = {}
        for t in teams:
            tid = t["id"]
            has_list = "objectives" in t and _items(t["objectives"])
            complete = has_list
            counters = {}
            if has_list:
                for obj in t["objectives"]:
                    raw_type = obj.get("type")
                    if not isinstance(raw_type, str):
                        complete = False
                        continue
                    family = OBJECTIVES.get(raw_type)
                    if family:
                        value = obj.get("completionCount")
                        if type(value) is not int or value < 0:
                            self._objectives[family][tid].witness_blocked = "MALFORMED_OBJECTIVE_COUNTER"
                            complete = False
                            continue
                        if family in counters and counters[family] != value:
                            self._objectives[family][tid].witness_blocked = "AMBIGUOUS_OBJECTIVE_COUNTER"
                            complete = False
                            continue
                        counters[family] = value
                        if value > 0:
                            self._objectives[family][tid].post_cutoff_positive = True
            per_team_counts[tid] = counters
            per_team_complete[tid] = complete
        if full and seconds >= self.cutoff_seconds and not self._first_full_witness_seen:
            self._first_full_witness_seen = True
            self._closed = True
            for tid in self.team_ids:
                if not per_team_complete.get(tid, False):
                    for group in self._objectives.values():
                        group[tid].witness_blocked = group[tid].witness_blocked or "INCOMPLETE_WITNESS_OBJECTIVES"
                    continue
                counters = per_team_counts[tid]
                for family, group in self._objectives.items():
                    entry = group[tid]
                    if self._witness_invalid:
                        entry.witness_blocked = entry.witness_blocked or self._witness_invalid
                    elif self._witness_rollback:
                        entry.witness_blocked = entry.witness_blocked or "WITNESS_CLOCK_ROLLBACK"
                    elif entry.witness_blocked:
                        continue
                    elif counters.get(family, 0) == 0 and not entry.post_cutoff_positive and entry.counter in (None, 0) and not entry.times:
                        entry.witness_zero = True
                        entry.witness_seconds = seconds
                        entry.witness_line = line
                    elif entry.post_cutoff_positive and entry.counter in (None, 0) and not entry.times:
                        entry.witness_blocked = "POST_CUTOFF_OBJECTIVE_BEFORE_WITNESS"

    def observe(self, event, line):
        if self._closed:
            return
        if not isinstance(event, Mapping):
            if self._prefix_closed:
                self._witness_invalid = self._witness_invalid or "MALFORMED_EVENT"
            else:
                self.invalidate("MALFORMED_EVENT")
            return
        if "seriesState" in event and not isinstance(event["seriesState"], Mapping):
            if self._prefix_closed:
                self._witness_invalid = self._witness_invalid or "MALFORMED_SERIES_STATE"
            else:
                self.invalidate("MALFORMED_SERIES_STATE")
            return
        state = _object(event.get("seriesState"))
        games = state.get("games", ())
        if not _items(games):
            if self._prefix_closed:
                self._witness_invalid = self._witness_invalid or "MALFORMED_GAME_LIST"
            else:
                self.invalidate("MALFORMED_GAME_LIST")
            return
        matches = [g for g in games if g.get("id") == self.game_id]
        reversal = classify_reversal(event)
        if not matches:
            if not self._prefix_closed and reversal and reversal.reverted_event_id in self._observed_actions:
                self._reverse(reversal)
            elif self._prefix_closed and reversal and reversal.reverted_event_id in self._observed_actions:
                linked = self._observed_actions[reversal.reverted_event_id]
                if linked[1] in self._objectives:
                    self._objectives[linked[1]][linked[2]].witness_blocked = "OBJECTIVE_REVERSAL"
            if reversal and reversal.reverted_event_id is not None and reversal.base_name.startswith("player-completed-"):
                self.dragon.observe(event, line)
            return
        if len(matches) != 1:
            if self._prefix_closed:
                self._witness_invalid = self._witness_invalid or "AMBIGUOUS_GAME"
            else:
                self.invalidate("AMBIGUOUS_GAME")
            return
        game = matches[0]
        seconds = _object(game.get("clock")).get("currentSeconds")
        if self._prefix_closed or (_number(seconds) and seconds > self.cutoff_seconds and game.get("started") is not False):
            if not self.allow_post_cutoff_witness:
                self._closed = True
                return
            self._prefix_closed = True
            self._observe_post_cutoff_witness(event, state, game, games, seconds, line, reversal)
            return
        if state.get("valid") is False or game.get("valid") is False:
            self.invalidate("INVALID_MAP_OR_SESSION", seconds if _number(seconds) else None)
            return
        if game.get("started") is False:
            return
        if not _number(seconds):
            self.invalidate("GAME_CLOCK_MISSING_OR_MALFORMED")
            return
        if seconds < 0 and (self._last_clock is None or self._last_clock == 0):
            # Source clock setup can emit zero before the signed pregame countdown.
            return
        if self._last_clock is not None and seconds < self._last_clock:
            self.invalidate("RELEVANT_CLOCK_ROLLBACK")
            return
        self._last_clock = seconds
        teams = game.get("teams", ())
        if not _items(teams) or any(not _items(t.get("objectives", ())) for t in teams):
            self.invalidate("MALFORMED_TEAM_OR_OBJECTIVE_LIST")
            return
        ids = [stable_id(t.get("id")) for t in teams]
        if len(set(ids)) != len(ids) or not set(ids).issubset(self.team_ids):
            self.invalidate("AMBIGUOUS_GAME_TEAMS")
            return
        kind = event.get("type")
        if not isinstance(kind, str) or any(key in event and not isinstance(event[key], Mapping) for key in ("actor", "target")):
            self.invalidate("MALFORMED_EVENT")
            return
        actor = _object(event.get("actor"))
        if "state" in actor and not isinstance(actor["state"], Mapping):
            self.invalidate("MALFORMED_ACTOR")
            return
        if ("id" in actor and not stable_id(actor["id"])) or (
            "teamId" in _object(actor.get("state")) and not stable_id(actor["state"]["teamId"])
        ):
            self.invalidate("MALFORMED_ACTOR_ID")
            return
        if reversal and reversal.reverted_event_id is None:
            self.invalidate("MALFORMED_REVERSAL_TARGET")
            return
        if "id" in event and type(event["id"]) not in (int, str):
            self.invalidate("MALFORMED_EVENT_ID")
            return
        self.dragon.observe(event, line)
        mark = {"seconds": seconds, "line": line}
        full = (event.get("includesFullState") is True and state.get("valid") is True and set(ids) == set(self.team_ids))
        # Full cumulative inventories can determine the first team earlier than the
        # requested cutoff. Preserve the line where exactly one team first had any.
        if full and self._first_dragon_witness is None:
            winner = _single_dragon_team(teams, self.dragon.covered_through(seconds))
            if winner:
                self._first_dragon_witness = {"team_id": winner, "available_line": line, "witness_seconds": seconds}
        # Alias and time-bound role checks operate on stable player IDs only.
        for t in teams:
            players = t.get("players", ())
            if not _items(players):
                self.invalidate("MALFORMED_PLAYER_LIST")
                return
            for p in players:
                pid = stable_id(p.get("id"))
                if pid is None:
                    self._reasons.add("PLAYER_ID_UNKNOWN")
                if pid and is_stage_test_account(pid, p.get("name")):
                    self._quarantined.setdefault(pid, seconds)
                    self._reasons.add("STAGE_TEST_ACCOUNT")
        if reversal:
            self._reverse(reversal)
        elif len(games) == 1:
            self._action(event, actor, kind, mark)
        for t in teams:
            tid = t["id"]
            has_list = "objectives" in t and _items(t["objectives"])
            counters = {}
            for obj in t.get("objectives", ()):
                raw_type = obj.get("type")
                if not isinstance(raw_type, str):
                    self.invalidate("MALFORMED_OBJECTIVE_TYPE")
                    return
                family = OBJECTIVES.get(raw_type)
                if family:
                    value = obj.get("completionCount")
                    if family in counters and counters[family] != value:
                        self._objectives[family][tid].conflict = "AMBIGUOUS_OBJECTIVE_COUNTER"
                    counters[family] = value
            for family, value in counters.items():
                self._objectives[family][tid].measure(value, seconds, line, full)
            if full and has_list and seconds == self.cutoff_seconds:
                for family in self._objectives:
                    if family not in counters:
                        self._objectives[family][tid].measure(0, seconds, line, full)
        if full and seconds == self.cutoff_seconds:
            self._first_full_witness_seen = True
        self._observe_frame(game, teams, mark)

    def _reverse(self, reversal):
        ref, base = reversal.reverted_event_id, reversal.base_name
        linked = self._observed_actions.get(ref)
        if linked and linked[0] != base:
            self.invalidate("REVERSAL_TARGET_TYPE_CONFLICT")
        elif linked:
            _, family, team = linked
            if family == "PURCHASE":
                purchase = self._ward_purchases.pop(ref, None)
                if purchase:
                    self._reversed_purchases[ref] = purchase
                self._reversed_purchase_teams.add(team)
                self._reasons.add("REVERSED_PURCHASE")
            elif family == "ULTIMATE":
                self._casts.pop(ref, None)
                self._reasons.add("REVERSED_CAST")
            else:
                self._objectives[family][team].conflict = "OBJECTIVE_REVERSAL"
        elif (family := _family(base)):
            for entry in self._objectives[family].values():
                entry.conflict = "UNRESOLVED_OBJECTIVE_REVERSAL"
        elif base == "series-started-game":
            self.invalidate("REVERSED_GAME_START")
        elif base in {"player-used-ability", "player-purchased-item"}:
            self._reasons.add("UNLINKED_REVERSAL")

    def _action(self, event, actor, kind, mark):
        actor_state = _object(actor.get("state"))
        team = actor.get("id") if kind.startswith("team-") else actor_state.get("teamId")
        player = stable_id(actor.get("id"))
        family = _family(kind)
        event_id = event.get("id")
        if type(event_id) not in (int, str) or event_id == "":
            if family or kind in ("player-used-ability", "player-purchased-item"):
                self._reasons.add("ACTION_ID_UNKNOWN")
            return
        if (player and kind.startswith("player-") and
            (player in self._quarantined or is_stage_test_account(player, actor_state.get("name")))):
            self._quarantined.setdefault(player, mark["seconds"])
            self._reasons.add("STAGE_TEST_ACCOUNT")
            return
        if team not in self.team_ids:
            if family:
                self._reasons.add("OBJECTIVE_ATTRIBUTION_UNKNOWN")
            return
        if family:
            obj = self._objectives[family][team]
            if event_id not in self._observed_actions:
                # A plate can generate both player and team announcements. At this
                # clock the two streams only establish the larger occurrence count.
                source = "player" if kind.startswith("player-") else "team"
                group = [r for r in obj.times if r["seconds"] == mark["seconds"]]
                paired = next((r for r in group if source not in r["sources"]), None) if family.startswith("PLATE_") else None
                if paired is None:
                    obj.times.append({**mark, "player_id": player if source == "player" else None, "sources": [source]})
                else:
                    paired["sources"].append(source)
                    if source == "player":
                        paired["player_id"] = player
                self._observed_actions[event_id] = (kind, family, team)
            return
        if not player:
            return
        target = _object(event.get("target"))
        row = {**mark, "player_id": player, "team_id": team}
        if kind == "player-purchased-item":
            name = _object(target.get("state")).get("name")
            if not isinstance(name, str):
                self._reasons.add("PURCHASE_ITEM_UNKNOWN")
                return
            category = WARD_ITEMS.get(name)
            if category:
                self._ward_purchases[event_id] = {**row, "category": category, "evidence_basis": SPATIAL,
                                                  "visibility_basis": VISIBILITY, "visibility": VISIBILITY}
                self._observed_actions[event_id] = (kind, "PURCHASE", team)
        if kind == "player-used-ability":
            ability = stable_id(target.get("id"))
            if ability and ability.endswith("-r"):
                self._casts[event_id] = {**row, "ability_id": ability, "visibility_basis": VISIBILITY, "visibility": VISIBILITY}
                self._observed_actions[event_id] = (kind, "ULTIMATE", team)

    def _observe_frame(self, game, teams, mark):
        seconds = mark["seconds"]
        end = min(self.cutoff_seconds, 2 * ceil(seconds / 2))
        frame = self._frames.setdefault(end, {"teams": {}, "players": {}, "npcs": {}})
        for t in teams:
            tid = t["id"]
            if any(k in t for k in ECONOMY):
                row = frame["teams"].get(tid)
                if row is None:
                    row = frame["teams"][tid] = _entity({"team_id": tid}, ECONOMY)
                self._economy(row, t, mark)
            for p in t.get("players", ()):
                pid = stable_id(p.get("id"))
                if not pid or pid in self._quarantined or not any(k in p for k in (*ECONOMY, "position", "alive")):
                    continue
                key = (tid, pid)
                row = frame["players"].get(key)
                if row is None:
                    row = frame["players"][key] = _entity({"team_id": tid, "player_id": pid},
                                                         (*ECONOMY, "position", "sector", "pit_proximity", "role", "alive"))
                self._economy(row, p, mark)
                if "alive" in p:
                    _put(row, "alive", p["alive"] if type(p["alive"]) is bool else None, mark)
                if "position" in p:
                    point = _position(p["position"])
                    _put(row, "position", point, mark)
                    _put(row, "sector", _sector(point), mark, "SECTOR_UNRESOLVED")
                    _put(row, "pit_proximity", _pit_proximity(point), mark,
                         "OUTSIDE_PIT_PROXY" if point else "POSITION_UNKNOWN")
                role = _object(self.role_lookup(tid, pid, seconds, mark["line"])) if self.role_lookup else {}
                available = role.get("available_line")
                label = role.get("role")
                known = isinstance(label, str) and type(available) is int and 0 < available <= mark["line"]
                _put(row, "role", label if known else None, mark, "NO_POINT_IN_TIME_ROLE")
        npcs = game.get("nonPlayerCharacters", ())
        if not _items(npcs):
            self.invalidate("MALFORMED_NPC_LIST")
            return
        for npc in npcs:
            nid = stable_id(npc.get("id"))
            if not nid or not (nid in NPC_IDS or nid.endswith(("Drake", "Atakhan"))):
                continue
            row = frame["npcs"].get(nid)
            if row is None:
                row = frame["npcs"][nid] = _entity({"npc_id": nid}, ("alive", "respawnClock", "position"))
            for key, parser in (("alive", lambda v: v if type(v) is bool else None),
                                ("respawnClock", _respawn), ("position", _position)):
                if key in npc:
                    _put(row, key, parser(npc[key]), mark)

    @staticmethod
    def _economy(row, fields, mark):
        for key in ECONOMY:
            if key in fields:
                value = fields[key]
                _put(row, key, value if _number(value) and value >= 0 else None, mark)

    def frame_slice(self, start, end, *, step_seconds=2):
        if step_seconds not in (2, 10) or not all(type(v) is int for v in (start, end)) or not 0 <= start <= end:
            raise ValueError("INVALID_FRAME_WINDOW")
        first = ((start + step_seconds - 1) // step_seconds) * step_seconds
        ticks = list(range(first, min(end, self.cutoff_seconds) + 1, step_seconds))
        if start <= self.cutoff_seconds <= end and self.cutoff_seconds % 2 and step_seconds == 2:
            ticks.append(self.cutoff_seconds)
        result = []
        for tick in ticks:
            invalid = self._invalid if self._invalid_at is not None and tick >= self._invalid_at else None
            raw = self._frames.get(tick, {}) if not invalid else {}
            entities = {key: [v for _, v in sorted(raw.get(key, {}).items())
                              if tick < self._quarantined.get(v.get("player_id"), float("inf"))]
                        for key in ("teams", "players", "npcs")}
            reason = invalid or (None if any(entities.values()) else "NO_OBSERVATION_IN_BIN")
            missing = {key: invalid or f"NO_{label}_OBSERVATION_IN_BIN" for key, label in
                       (("players", "PLAYER"), ("teams", "TEAM"), ("npcs", "NPC")) if not entities[key]}
            result.append({"seconds": tick, **entities, "reason": reason, "reasons": missing,
                           "evidence_basis": SPATIAL, "visibility_basis": VISIBILITY, "visibility": VISIBILITY})
        return deepcopy(result)

    def snapshot(self):
        """Return a detached private projection. Only derived counts belong in aggregate reports."""
        reasons = set(self._reasons)
        if self._last_clock is None or self._last_clock < self.cutoff_seconds:
            reasons.add("NO_CLOCK_AT_CUTOFF")
        by_team = {}
        for team in self.team_ids:
            item = asdict(self.dragon.result(team))
            if self._invalid:
                item.update(label="UNKNOWN", reason=self._invalid,
                            available_line=None, outcome_seconds=None, witness_seconds=None)
            by_team[team] = item
        winners = [t for t in self.team_ids if by_team[t]["label"] == "YES"]
        negatives = [t for t in self.team_ids if by_team[t]["label"] == "NO"]
        winner = winners[0] if len(winners) == len(negatives) == 1 else None
        first_line = first_witness_seconds = None
        if winner is not None:
            w_line, n_line = by_team[winner]["available_line"], by_team[negatives[0]]["available_line"]
            if w_line is not None and n_line is not None:
                first_line = max(w_line, n_line)
            first_witness_seconds = by_team[negatives[0]]["witness_seconds"]
        first = {"team_id": winner, "reason": "ONLY_TEAM_WITH_DRAGON" if winner else "FIRST_DRAGON_ORDER_UNKNOWN",
                 "available_line": first_line, "witness_seconds": first_witness_seconds, "evidence_basis": OBSERVED}
        witness = self._first_dragon_witness
        if witness and by_team[witness["team_id"]]["label"] == "YES":
            other = next(t for t in self.team_ids if t != witness["team_id"])
            if by_team[other]["reason"] not in {"DRAGON_REVERSAL", "DRAGON_COUNTER_CONFLICT", "INVALID_DRAGON_COUNTER"}:
                first.update(witness, reason="FULL_SINGLE_POSITIVE_TEAM")
        def actions(rows):
            return [] if self._invalid else [v for v in rows.values() if v["player_id"] not in self._quarantined]
        return {"game_id": self.game_id, "cutoff_seconds": self.cutoff_seconds, "visibility": VISIBILITY,
                "visibility_basis": VISIBILITY,
                "availability_basis": "VIRTUAL_FILE_ORDER", "first_dragon_by_team": by_team, "first_dragon": first,
                "objectives": {family: {tid: objective.result(self.cutoff_seconds, self._invalid) for tid, objective in group.items()}
                               for family, group in self._objectives.items()},
                "frames": self.frame_slice(0, self.cutoff_seconds),
                "ward_purchases": deepcopy(actions(self._ward_purchases)), "ultimate_casts": deepcopy(actions(self._casts)),
                "reversed_purchases": deepcopy(actions(self._reversed_purchases)),
                "reversed_purchase_teams": sorted(self._reversed_purchase_teams),
                "reasons": sorted(reasons)}


def extract_envelopes(envelopes, game_id, team_ids, *, session_ordinal=1, cutoff_seconds=CUTOFF, role_lookup=None,
                      allow_post_cutoff_witness=False):
    """Stream a GridArchiveReader.iter_envelopes() iterator to EOF using explicit feed boundaries."""
    if type(session_ordinal) is not int or session_ordinal < 1:
        raise ValueError("POSITIVE_SESSION_ORDINAL_REQUIRED")
    collector = MacroExtractor(game_id, team_ids, cutoff_seconds=cutoff_seconds, role_lookup=role_lookup,
                               allow_post_cutoff_witness=allow_post_cutoff_witness)
    session = 0
    for envelope in envelopes:
        for event in envelope.data.get("events", ()):
            if _object(event).get("type") == "grid-started-feed":
                session += 1
            if session == session_ordinal:
                collector.observe(event, envelope.line_number)
    if session < session_ordinal:
        collector.invalidate("SELECTED_SESSION_NOT_OBSERVED")
    return collector.snapshot()
