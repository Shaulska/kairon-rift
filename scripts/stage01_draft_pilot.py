"""Source requirements for LEC Spring 2025 and conventional observed draft phases."""
from collections import Counter, defaultdict
from dataclasses import dataclass

from rift_oracle.patch_crosswalk import PatchQuery, lookup_patch


def phase(turn):
    if turn <= 6:
        return "ban1"
    if turn <= 12:
        return "pick1"
    if turn <= 16:
        return "ban2"
    return "pick2"


def check_order(moves, roster):
    if len(moves) != 20:
        return "INCOMPLETE_ORDER"
    if len(roster) != 2 or set(roster.values()) != {"blue", "red"}:
        return "ACTOR_SIDE"
    for expected, (number, kind, side, actor, champion) in enumerate(moves, 1):
        if type(number) is not int or number != expected or kind != phase(number)[:-1]:
            return "PHASE_OR_ORDER"
        if side not in {"blue", "red"} or actor not in roster or roster[actor] != side:
            return "ACTOR_SIDE"
        if not champion:
            return "CHAMPION_UNVERIFIED"
    return None


@dataclass(frozen=True)
class PoolEvidence:
    """Collections use one verified champion identity namespace for this tournament."""
    universe: frozenset[str] | None
    disabled: frozenset[str] | None
    release_restricted: frozenset[str] | None
    dated_rules: bool
    remakes_verified: bool


def legal_pool(evidence, *, previous_picks, prefix):
    if (evidence.universe is None or evidence.disabled is None or evidence.release_restricted is None
            or not evidence.dated_rules or not evidence.remakes_verified or previous_picks is None):
        return None
    return evidence.universe.difference(evidence.disabled, evidence.release_restricted, previous_picks, prefix)


def count_checked(evidence, previous_picks, moves):
    prefix = set()
    checked = outside = 0
    for observed in moves:
        choices = legal_pool(evidence, previous_picks=previous_picks, prefix=prefix)
        if choices is not None:
            checked += 1
            outside += observed not in choices
        prefix.add(observed)
    return checked, outside


def previous_picks(records, session, number, first_turn):
    """All earlier maps must already have a confirmed end and a complete draft."""
    previous = set()
    for index in range(1, number):
        record = records.get((session, index))
        if record is None or record[0] >= first_turn:
            return None
        previous.update(record[1])
    return previous


class DraftTrace:
    def __init__(self):
        self.actions = defaultdict(list)
        self.starts = {}
        self.ends = {}

    def observe(self, event, session, cursor, at, *, pilot):
        kind = event["type"]
        games = (event.get("seriesState") or {}).get("games") or ()
        if pilot:
            for game in games:
                teams = game.get("teams") or ()
                if (game.get("started") is True and game.get("finished") is True and len(teams) == 2
                        and all(type(t.get("won")) is bool for t in teams)
                        and teams[0].get("id") != teams[1].get("id")):
                    winners = [t.get("id") for t in teams if t["won"]]
                    if len(winners) == 1 and winners[0]:
                        self.ends.setdefault((session, game.get("id"), winners[0]), cursor)
        if kind not in {"team-picked-character", "team-banned-character"}:
            return
        typ = "pick" if kind == "team-picked-character" else "ban"
        if len(games) != 1:
            return
        game = games[0]
        self.starts.setdefault((session, game.get("id")), (cursor, at))
        aa = game.get("draftActions") or ()
        action = aa[0] if len(aa) == 1 else {}
        actor, target = event.get("actor") or {}, event.get("target") or {}
        drafter, draftable = action.get("drafter") or {}, action.get("draftable") or {}
        actor_state, target_state = actor.get("state") or {}, target.get("state") or {}
        actor_id, champion_id = actor.get("id"), target.get("id")
        if not (actor_id and actor_id == drafter.get("id") == actor_state.get("id")
                and actor.get("type") == drafter.get("type") == "team"
                and actor_id in {t.get("id") for t in game.get("teams", ())}):
            actor_id = None
        if not (champion_id and champion_id == draftable.get("id") == target_state.get("id")
                and draftable.get("type") == target.get("type") == "character"
                and target_state.get("name") == draftable.get("name")):
            champion_id = None
        champion = (champion_id, target_state["name"]) if champion_id and target_state.get("name") else None
        self.actions[session, game.get("id")].append((action.get("sequenceNumber"),
            typ if action.get("type") == typ else None, actor_state.get("side"), actor_id, champion))


def lec_spring_sources(grid_patch, at):
    """Return source coverage at this draft. A GRID patch label alone identifies no tournament build."""
    query = PatchQuery(scope="TOURNAMENT_STAGE", official_label=None, source_build=grid_patch or None,
                       mode="SUMMONERS_RIFT", tournament_id="LEC", stage_id="SPRING_2025", cutoff=at)
    crosswalk = lookup_patch(query)
    if crosswalk.status == "VERIFIED":
        raise ValueError("Review new tournament crosswalk and full champion roster before admission")
    # The March 21 LEC primer adopts global Fearless. No complete dated administrative
    # disablement, new-release eligibility or remake ruling was admitted for this pilot.
    sources = PoolEvidence(None, None, None, "2025-03-29" <= at[:10] <= "2025-06-08", False)
    return sources, crosswalk.reason


def assess_pilot_map(trace, records, session, game_id, number, winner, patch, sources=lec_spring_sources):
    actions = trace.actions[session, game_id]
    first, at = trace.starts[session, game_id]
    previous = previous_picks(records, session, number, first)
    evidence, crosswalk_gap = sources(patch, at)
    checked, outside = count_checked(evidence, previous, (turn[4][0] for turn in actions))
    end = trace.ends.get((session, game_id, winner))
    if end is not None and first < end:
        records[session, number] = end, {turn[4][0] for turn in actions if turn[1] == "pick"}
    gaps = Counter()
    for key, missing in (
        ("NO_EVENT_PATCH_CROSSWALK", crosswalk_gap is not None),
        ("NO_MAPPED_CHAMPION_UNIVERSE", evidence.universe is None),
        ("NO_DATED_DISABLEMENTS", evidence.disabled is None),
        ("NO_COMPLETE_RELEASE_ELIGIBILITY", evidence.release_restricted is None),
        ("FEARLESS_RULE_UNVERIFIED", not evidence.dated_rules),
        ("REMAKE_RULING_UNVERIFIED", not evidence.remakes_verified),
        ("PRIOR_COMPLETED_PICKS_INCOMPLETE", previous is None),
    ):
        if missing:
            gaps[key] = len(actions)
    return checked, outside, previous is not None, gaps
