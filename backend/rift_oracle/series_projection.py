"""Fictional series rehearsals using the normal draft validator on isolated state."""
from __future__ import annotations

from datetime import datetime
import json

from rift_contracts.models import Ruleset

from . import domain, fixture
from .synthetic_fixtures import synthetic_fixture_text


_SAMPLE = json.loads(synthetic_fixture_text("later_map_cohorts_v1.json"))


def _reachable_scores(start: list[int], game_no: int, target: int) -> list[list[int]]:
    """All nonterminal scores before this game reachable from the confirmed score."""
    return [[first, game_no - 1 - first] for first in range(start[0], target)
            if start[1] <= game_no - 1 - first < target]


def _available(state: dict) -> list[str]:
    return [champion["champion_id"] for champion in domain.pool(state) if champion["available"]]


def _apply(state: dict, action: dict) -> None:
    draft = state["draft"]
    domain.apply_draft_turn(state, draft["draft_id"], {"expected_draft_version": draft["draft_version"], "action": action})


def _continue_draft(state: dict, rules: Ruleset, opening_pool: list[str], fallback: str) -> None:
    # Fillers follow fictional catalog order. Hold the coach's flexible pick for
    # the final game wherever the branch has kept it available.
    if fixture.is_manual(state):
        # A conditional continuation carries picks only. Future sides and results are assumptions.
        from .draft_simulation import continuation

        reserve = (fallback,) if state["game_no"] < rules.max_games else ()
        turns, _ = continuation(state, excluded=reserve)
        for index, step in enumerate(domain.require_draft_order(state)):
            _apply(state, {"kind": step.kind, "acting_team_id": step.team_id, "champion_id": turns[index]})
        return
    fillers = iter(champion for champion in opening_pool if champion != fallback)
    use_fallback = fallback in opening_pool and state["game_no"] == rules.max_games
    for step in domain.require_draft_order(state):
        if use_fallback and step.kind == "PICK" and step.team_id == fixture.staff_team(state):
            champion_id = fallback
            use_fallback = False
        else:
            champion_id = next(fillers)
        _apply(state, {"kind": step.kind, "acting_team_id": step.team_id, "champion_id": champion_id})


def _project_branch(state: dict, branch: dict, rules: Ruleset, fallback: str, confirmed: list[int]) -> dict:
    working = {**state, "draft": domain.new_draft(state["workspace_id"], state["game_no"]), "assessment": None,
               "scores": state["scores"].copy(), "completed_maps": list(state["completed_maps"])}
    games = []
    team_ids = fixture.team_ids_for(state)
    for game_no in range(state["game_no"], rules.max_games + 1):
        opening_pool = _available(working)
        if game_no == state["game_no"]:
            for action in branch["actions"]:
                _apply(working, action)
        else:
            _continue_draft(working, rules, opening_pool, fallback)
        picks, bans = domain.picks_and_bans(working)
        score_before = [working["scores"][team] for team in team_ids]
        # Illustrate a path to the decider. When tied, use opposite winners
        # for the two branches. Each other reachable score is reported too.
        tie_winner = 0 if branch["branch_id"] == "primary" else 1
        winner_index = (tie_winner if score_before[0] == score_before[1]
                        else score_before.index(min(score_before)))
        winner = team_ids[winner_index]
        working["scores"][winner] += 1
        score_after = [working["scores"][team] for team in team_ids]
        if fallback not in opening_pool:
            fallback_status = "UNAVAILABLE"
        elif any(fallback in picked for picked in picks.values()):
            fallback_status = "PICKED_NOW"
        else:
            fallback_status = "UNUSED_AT_END" if max(score_after) == rules.wins_required else "RESERVED"
        games.append({
            "selection": fixture.map_selection(working).model_dump(),
            "game_no": game_no, "reachable_scores": _reachable_scores(confirmed, game_no, rules.wins_required),
            "score_before": score_before, "score_after": score_after, "assumed_winner_team_id": winner,
            # The series scope is global. Its normal pool governs both teams.
            "available_by_team": {team: list(opening_pool) for team in team_ids},
            "picks_by_team": picks, "fallback_status": fallback_status,
        })
        if max(score_after) == rules.wins_required:
            break
        working["completed_maps"].append({"game_no": game_no, "picks": picks, "bans": bans, "winner_team_id": winner})
        working["game_no"] += 1
        working["draft"] = domain.new_draft(working["workspace_id"], game_no + 1)
    return {"branch_id": branch["branch_id"], "assumption": branch["assumption"], "games": games}


def project_series(state: dict, assessment: dict | None) -> dict | None:
    if (not assessment or assessment.get("manual_draft") or state["stage"] != "DRAFT" or state["draft"]["actions"] or state["draft"]["locked"]
            or assessment["game_no"] != state["game_no"] or assessment["cutoff"] != state["history_cutoff"]
            or assessment["selected_branch_id"] is not None):
        return None
    rules = fixture.rules_for(state)
    team_ids = fixture.team_ids_for(state)
    confirmed = [state["scores"][team] for team in team_ids]
    if max(confirmed) >= rules.wins_required or assessment["ruleset_id"] != rules.ruleset_id:
        return None
    fallback = assessment["intent"]["flexible_pick"]
    pool_basis = assessment.get("pool_basis", "PATCH_POOL_MINUS_FEARLESS")
    pool_basis_caveats = (
        list(assessment["pool_basis_caveats"])
        if "pool_basis_caveats" in assessment
        else ([] if pool_basis == "OFFICIAL_VERIFIED" else ["DISABLEMENTS_UNVERIFIED"])
    )
    return {
        "series_context_version": state["series_context_version"], "start_game_no": state["game_no"],
        "ruleset_id": rules.ruleset_id, "cutoff": assessment["cutoff"],
        "pool_basis": pool_basis, "pool_basis_caveats": pool_basis_caveats,
        "confirmed_score": confirmed, "team_ids": list(team_ids), "max_games": rules.max_games,
        "wins_required": rules.wins_required, "fallback_pick_id": fallback, "role_feasibility": "UNKNOWN",
        "branches": [_project_branch(state, branch, rules, fallback, confirmed) for branch in assessment["branches"]],
    }


def later_map_meta(state: dict, assessment: dict | None) -> dict | None:
    """Count independent, cutoff-admitted played games with known focal evidence."""
    if not assessment or fixture.is_manual(state):
        return None
    rules = fixture.rules_for(state)
    champion = assessment["intent"]["flexible_pick"]
    cutoff = datetime.fromisoformat(state["history_cutoff"])
    cohorts = {}
    for game_no in range(2, rules.max_games + 1):
        for score in _reachable_scores([0, 0], game_no, rules.wins_required):
            cohorts[game_no, tuple(score)] = {
                "game_no": game_no, "score_before": score, "reached_games": 0, "eligible_games": 0,
                "available_games": 0, "picked_games": 0, "game_ids": [],
            }
    for sample in _SAMPLE["samples"]:
        if (sample["patch_id"], sample["ruleset_id"], sample["max_games"]) != (
                assessment["patch_id"], rules.ruleset_id, rules.max_games):
            continue
        for game in sample["games"]:
            if not game["played"] or datetime.fromisoformat(game["available_at"]) > cutoff:
                continue
            group = cohorts[game["game_no"], tuple(game["score_before"])]
            group["reached_games"] += 1
            status = game["champions"].get(champion)
            if status in ("AVAILABLE_UNPICKED", "PICKED", "UNAVAILABLE"):
                group["eligible_games"] += 1
                group["available_games"] += int(status != "UNAVAILABLE")
                group["picked_games"] += int(status == "PICKED")
                group["game_ids"].append(game["game_id"])
    return {
        "source_id": _SAMPLE["source_id"], "cutoff": state["history_cutoff"], "champion_id": champion,
        "patch_id": assessment["patch_id"], "ruleset_id": rules.ruleset_id, "max_games": rules.max_games,
        "cohorts": list(cohorts.values()),
    }
