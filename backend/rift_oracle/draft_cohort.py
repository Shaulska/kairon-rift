"""Describe a bounded, authored draft cohort at each pick's evidence cutoff."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone


def utc(value: str) -> datetime:
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError("The cutoff requires a UTC offset.")
    return stamp.astimezone(timezone.utc)


def _roles_at_pick(source, prefix, slot):
    roles = {champ: frozenset(options) for champ, options in source["pregame_roles"].items()}
    latest = {}
    for update in sorted(prefix.get("role_updates", []), key=lambda row: row["after_slot"]):
        available = update["after_slot"]
        if available >= slot:
            break
        champ = update["champion"]
        options = frozenset(update["roles"])
        if latest.get(champ) == available and roles[champ] != options:
            roles[champ] = None
        else:
            roles[champ] = options
        latest[champ] = available
    return roles


def _classify(role, champion, team, earlier_actions, roles):
    own = roles.get(champion)
    if not own:
        return "unknown"
    if role not in own:
        return "known_other_role_picks"
    if len(own) > 1:
        return "own_flex_picks"

    opponents = [roles.get(champ) for _, kind, actor, champ in earlier_actions
                 if kind == "pick" and actor != team]
    if any(options == {role} for options in opponents):
        return "revealed"
    if any(not options for options in opponents):
        return "unknown"
    if any(role in options for options in opponents):
        return "ambiguous"
    return "blind"


def _observe_map(source, game, counts, side, priority, focus):
    prefix = source["prefixes"][game["prefix"]]
    blue_team = game.get("blue")
    known_side = blue_team in source["teams"]
    counts["maps_with_known_side"] += known_side
    earlier = []
    used_champions = set()
    previous_slot = 0
    ordered = True
    first_team = None
    for ordinal, action in enumerate(prefix["actions"], start=1):
        slot, kind, team, champion = action
        if team not in source["teams"] or kind not in ("pick", "ban"):
            raise ValueError("Unrecognized synthetic draft action.")
        if type(slot) is not int or slot <= previous_slot or not champion or champion in used_champions:
            raise ValueError("Conflicting draft slots or champion selections.")
        used_champions.add(champion)
        previous_slot = slot
        ordered = ordered and slot == ordinal
        if ordered and kind == "pick" and first_team is None:
            first_team = team

        if kind == "pick" and (focus is None or champion == focus):
            actor_side = None
            if known_side:
                actor_side = "BLUE" if blue_team == team else "RED"
            actor_priority = None
            if first_team is not None:
                actor_priority = "FIRST" if first_team == team else "SECOND"
            if (side is None or side == actor_side) and (priority is None or priority == actor_priority):
                status = "unknown"
                if ordered:
                    roles = _roles_at_pick(source, prefix, slot)
                    status = _classify(source["role"], champion, team, earlier, roles)
                counts[status] += 1
        earlier.append(action)
    counts["maps_with_known_priority"] += first_team is not None


def _percent(numerator, denominator):
    return 100 * numerator / denominator if denominator else None


def compare(source, *, cutoff=None, side=None, priority=None, champion=None):
    cutoff = utc(cutoff or source["cutoff"])
    if len(source["teams"]) != 2 or len(set(source["teams"])) != 2 or not all(source["teams"]):
        raise ValueError("Two distinct stable team identities are required.")
    maps = [game for game in source["maps"] if utc(game["available_at"]) <= cutoff]
    if len({game["id"] for game in maps}) != len(maps):
        raise ValueError("Duplicate map in cohort.")

    patches = {}
    for patch in source["patches"]:
        selected = [game for game in maps if game["patch"] == patch]
        counts = Counter(dict.fromkeys((
            "blind", "revealed", "ambiguous", "unknown", "own_flex_picks",
            "known_other_role_picks", "maps_with_known_priority", "maps_with_known_side",
        ), 0))
        for game in selected:
            _observe_map(source, game, counts, side, priority, champion)
        dates = sorted(game["played_on"] for game in selected)
        counts["ambiguous"] += counts["own_flex_picks"]
        classifiable = counts["blind"] + counts["revealed"]
        eligible = classifiable + counts["ambiguous"] + counts["unknown"]
        patches[patch] = {
            **counts,
            "maps": len(selected),
            "date_range_utc": [dates[0], dates[-1]] if dates else None,
            "classifiable_picks": classifiable,
            "eligible_picks": eligible,
            "blind_pick_percent": _percent(counts["blind"], classifiable),
            "classification_coverage_percent": _percent(classifiable, eligible),
        }
    return {
        "evidence_kind": "SYNTHETIC", "source_id": source["source_id"],
        "segment": source["segment"], "ruleset": source["ruleset"],
        "role": source["role"], "champion": champion,
        "cutoff_utc": cutoff.isoformat(), "side": side, "priority": priority,
        "patches": patches,
    }
