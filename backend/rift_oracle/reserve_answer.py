# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Read-only, one-map Fearless projections for questions about player pools."""
from __future__ import annotations

import re

from . import fixture

_ROLES = {"TOP": r"top(?: lane|lane)?", "JUNGLE": r"jungle|jg", "MIDDLE": r"mid(?:dle)?",
          "BOTTOM": r"bot(?:tom)?|adc", "SUPPORT": r"sup(?:port)?"}
_NEXT = re.compile(r"\b(?:next (?:game|map|draft)|(?:game|map|g)\s*([1-5]))\b", re.I)


def is_reserve_question(question: str) -> bool:
    return bool(_NEXT.search(question) and re.search(
        r"\b(?:pool|options?|keep|left|remain\w*|available|play|reserves?|returns?|open)\b", question, re.I))


def _mentions(question: str, name: str) -> bool:
    return bool(name and re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", question, re.I))


def reserve_answer(state: dict, question: str) -> tuple[str, str, dict] | None:
    if not fixture.is_manual(state) or not is_reserve_question(question):
        return None
    game = state["game_no"]
    target = game + 1
    requested = {int(m[1]) for m in _NEXT.finditer(question) if m[1]}
    if requested and target not in requested and "next " not in question.lower():
        return None
    rules = fixture.rules_for(state)
    facts = {"game": game, "target": target, "wins": state["scores"], "series_limit": rules.max_games}
    if target > rules.max_games or max(state["scores"].values()) >= rules.wins_required:
        return "No further map is reachable in this series.", "Review the confirmed picks.", facts

    catalog = {c["champion_id"]: c["name"] for c in fixture.champions_for(state)}
    prior = {c for m in state["completed_maps"] if m["game_no"] < game for picks in m["picks"].values() for c in picks}
    actions = state["draft"]["actions"]
    picks = {a["champion_id"] for a in actions if a["kind"] == "PICK"}
    bans = {a["champion_id"] for a in actions if a["kind"] == "BAN"}
    roster = state.get("roster") or {}
    lineup = next((r for r in roster.get("lineups", []) if r["game_no"] == game), None)
    facts.update(prior=sorted(prior), picks=sorted(picks), bans=sorted(bans), lineup=lineup)
    rule = "Both teams spend picks. Bans expire."
    if not lineup:
        return (f"Confirm the starting five before checking Game {target} player pools. {rule}",
                "Open Roster / Sub and register or confirm the lineup.", facts)

    roles = [role for role, pattern in _ROLES.items() if re.search(r"\b(?:" + pattern + r")\b", question, re.I)]
    named = [p for p in roster["players"] if _mentions(question, p.get("display_name") or "") or
             _mentions(question, p["player_id"])]
    candidates = [p for p in roster["players"] if p["player_id"] in lineup["starter_ids"]
                  and (not named or p in named) and (not roles or p["role"] in roles)]
    if len(candidates) != 1:
        return ("Specify one confirmed starter or role for the next game. " + rule,
                "Review current starters in Roster / Sub.", facts)
    player = candidates[0]
    hypothetical = set()
    temporary = set()
    if re.search(r"\b(?:not|never|without|instead|except|don['’]t|doesn['’]t|didn['’]t)\b", question, re.I):
        return ("This question needs a simpler scenario. " + rule,
                "Specify one starter and list affirmative picks or bans for the current game.", facts)
    # Only unambiguous, explicitly named turns can be used in a conditional projection.
    for cid, name in catalog.items():
        for token in {cid, name}:
            match = re.search(r"\b(ban(?:ned|s)?|pick(?:ed|s)?|take[s]?|took|lock(?:ed|s)?)\s+" +
                              re.escape(token) + r"(?!\w)", question, re.I)
            if match:
                (temporary if match[1].lower().startswith("ban") else hypothetical).add(cid)
    if re.search(r"\b(?:if|suppose|assuming)\b", question, re.I) and not (hypothetical or temporary):
        return ("No named pick or ban was recognized. " + rule,
                "Use a champion name after each pick or ban.", facts)
    if (hypothetical & (temporary | bans | prior) or temporary & (picks | prior)
        or len(hypothetical | picks) > 10 or len(temporary | bans) > 10):
        return ("That scenario conflicts with the recorded draft. " + rule,
                "Check spent picks and current bans before testing another response.", facts)
    pool = player["champion_ids"]
    spent = picks | prior | hypothetical
    kept = [cid for cid in pool if cid in catalog and cid not in spent]
    returning = [cid for cid in kept if cid in bans | temporary]
    removed = [cid for cid in pool if cid in spent]
    label = player.get("display_name") or player["player_id"]
    partial = len(picks) < 10
    facts.update(player=player, assumed_picks=sorted(hypothetical - picks), assumed_bans=sorted(temporary - bans),
                 kept=kept, count=len(kept), listed=len(pool), returning=returning, removed=removed)

    def names(ids):
        return ", ".join(catalog.get(cid, cid) for cid in ids[:12]) + (" …" if len(ids) > 12 else "")

    text = f"Game {target} if reached · {label} ({player['role']}) · {len(kept)}/{len(pool)} listed options · "
    text += (names(kept) or "none left") + ". "
    if returning:
        text += "Ban expires · " + names(returning) + ". "
    if removed:
        text += "Spent by picks · " + names(removed) + ". "
    if partial:
        text = "Partial scenario · " + text + "Unplayed turns can reduce this list. "
    return text + rule, "Check role coverage for the same five and confirm patch disablements.", facts
