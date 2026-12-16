"""Load the explicitly synthetic, versioned input fixture without future disclosure."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path

from rift_contracts.models import CanonicalEvent, DraftStep, MapSelection, Ruleset

from .synthetic_fixtures import synthetic_fixture_bytes, synthetic_fixture_path

FIXTURE_PATH = synthetic_fixture_path("two_map_v1.json")
FIXTURE_BYTES = synthetic_fixture_bytes("two_map_v1.json")
FIXTURE = json.loads(FIXTURE_BYTES)
FIXTURE_SHA256 = hashlib.sha256(FIXTURE_BYTES).hexdigest()
TEAM_IDS = tuple(team["team_id"] for team in FIXTURE["teams"])
CHECKPOINTS = FIXTURE["checkpoints"]
MAX_GAME_MS = CHECKPOINTS[-1]["game_ms"]
DEFAULT_FIXTURE = FIXTURE["fixture_id"]
SERIES_SOURCE = json.loads(synthetic_fixture_bytes("series_rehearsals_v1.json"))
FIRST_SELECTION = json.loads(synthetic_fixture_bytes("first_selection_v1.json"))
PROFILES = SERIES_SOURCE["profiles"] | FIRST_SELECTION["profiles"]
SERIES_CHAMPIONS = [
    *FIXTURE["champions"],
    *({"champion_id": f"C{index:02}", "name": name}
      for index, name in enumerate(SERIES_SOURCE["additional_champions"], len(FIXTURE["champions"]) + 1)),
]


def game_time(game_no: int, game_ms: int = 0) -> str:
    base = datetime.fromisoformat(FIXTURE["base_time"].replace("Z", "+00:00"))
    return (base + timedelta(hours=game_no - 1, milliseconds=game_ms)).isoformat().replace("+00:00", "Z")


def ruleset() -> Ruleset:
    raw = FIXTURE["ruleset"]
    return Ruleset.model_validate({
        "schema_version": "1.0", "ruleset_id": raw["ruleset_id"], "label": raw["label"],
        "semantic_version": "1.0", "provenance": "SYNTHETIC_FIXTURE",
        "verification_status": "UNVERIFIED", "source_references": [],
        "effective_scope": "Only the connected-two-map-v1 fictional rehearsal.",
        "engine_schema_version": "1.0", "validation_status": "NOT_RUN",
        "wins_required": raw["wins_required"], "max_games": raw["max_games"],
        "champion_universe": [item["champion_id"] for item in FIXTURE["champions"]],
        "disabled_champions": [], "draft_order": raw["draft_order"], "current_map_unique": True,
        "history_pick_scope": raw["history_pick_scope"], "history_ban_scope": raw["history_ban_scope"],
        "history_eligibility": "CONFIRMED_COMPLETED",
    })


RULESET = ruleset()
SERIES_RULES = {
    best_of: Ruleset.model_validate({
        **RULESET.model_dump(), "ruleset_id": f"synthetic-global-bo{best_of}-v1",
        "label": f"Custom global Fearless · BO{best_of}", "wins_required": best_of // 2 + 1,
        "max_games": best_of, "effective_scope": f"Fictional {best_of}-map planning rehearsals.",
        "champion_universe": [item["champion_id"] for item in SERIES_CHAMPIONS],
    })
    for best_of in (3, 5)
}
FIRST_SELECTION_RULES = Ruleset.model_validate({
    **SERIES_RULES[3].model_dump(), "ruleset_id": FIRST_SELECTION["ruleset_id"],
    "label": "Custom First Selection · global Fearless · BO3",
    "effective_scope": "Fictional First Selection rehearsals only.", "draft_order": FIRST_SELECTION["draft_order"],
})


def staff_team(state: dict) -> str:
    """Legacy tutorial snapshots have a fixed perspective."""
    return state.get("staff_team_id", TEAM_IDS[0])


def rules_for(state: dict) -> Ruleset:
    fixture_id = state.get("fixture_id", DEFAULT_FIXTURE)
    if fixture_id == DEFAULT_FIXTURE:
        return RULESET
    if fixture_id in FIRST_SELECTION["profiles"]:
        return FIRST_SELECTION_RULES
    return SERIES_RULES[PROFILES[fixture_id]["best_of"]]


def map_selection(state: dict) -> MapSelection:
    fixture_id = state.get("fixture_id", DEFAULT_FIXTURE)
    if fixture_id == DEFAULT_FIXTURE or fixture_id in SERIES_SOURCE["profiles"]:
        # These named legacy profiles fix both dimensions. This mapping is local to them.
        blue, red = TEAM_IDS
        return MapSelection(blue_team_id=blue, red_team_id=red, first_pick_team_id=blue,
                            second_pick_team_id=red, selection_right_team_id=None,
                            basis="SYNTHETIC_FIXED_PROFILE", source_id=rules_for(state).ruleset_id, missing_reason=None)

    profile = FIRST_SELECTION["profiles"][fixture_id]
    game_no = state["game_no"]
    other_team = {TEAM_IDS[0]: TEAM_IDS[1], TEAM_IDS[1]: TEAM_IDS[0]}
    blue = FIRST_SELECTION["blue_team_by_game"][game_no - 1] if profile["sides_known"] else None
    holder = FIRST_SELECTION["opening_right_team_id"] if game_no == 1 else None
    if game_no > 1 and FIRST_SELECTION["subsequent_right"] == "PREVIOUS_CONFIRMED_LOSER":
        winner = next((m["winner_team_id"] for m in state["completed_maps"] if m["game_no"] == game_no - 1), None)
        holder = other_team.get(winner)
    first = holder if profile["right_holder_priority_choice"] == "FIRST" else None
    return MapSelection(blue_team_id=blue, red_team_id=other_team.get(blue), first_pick_team_id=first,
                        second_pick_team_id=other_team.get(first), selection_right_team_id=holder,
                        basis="SYNTHETIC_FIRST_SELECTION", source_id=FIRST_SELECTION_RULES.ruleset_id,
                        missing_reason=None if first else "DRAFT_PRIORITY_UNRESOLVED",
                        side_missing_reason=None if blue else "MAP_SIDE_UNRESOLVED")


def draft_order_for(state: dict) -> list[DraftStep] | None:
    rules = rules_for(state)
    if rules is not FIRST_SELECTION_RULES:
        return rules.draft_order
    selection = map_selection(state)
    if selection.missing_reason:
        return None
    actors = {"FIRST": selection.first_pick_team_id, "SECOND": selection.second_pick_team_id}
    return [DraftStep(kind=step.kind, team_id=actors[step.priority]) for step in rules.draft_order]


def champions_for(state: dict) -> list[dict]:
    return FIXTURE["champions"] if state.get("fixture_id", DEFAULT_FIXTURE) == DEFAULT_FIXTURE else SERIES_CHAMPIONS


def has_map(state: dict, game_no: int) -> bool:
    fixture_id = state.get("fixture_id", DEFAULT_FIXTURE)
    if fixture_id == DEFAULT_FIXTURE:
        return 1 <= game_no <= len(FIXTURE["maps"])
    return 1 <= game_no <= len(PROFILES[fixture_id]["winners"])


def disclosed_events(state: dict) -> list[dict]:
    """Expose only the prefix permitted by the fixture's declared disclosure clock."""
    cursor = state["cursor_game_ms"]
    if cursor is None:
        return []
    game_no = state["game_no"]
    fixture_id = state.get("fixture_id", DEFAULT_FIXTURE)
    profile = PROFILES.get(fixture_id)
    # The extra rehearsals reuse the authored map-one conditions and disclosure times.
    raw_map = FIXTURE["maps"][0 if profile else game_no - 1]
    result = []
    for seq, item in enumerate(raw_map["events"]):
        if item["available_game_ms"] > cursor or item["game_ms"] > cursor:
            continue
        event_id, payload = item["event_id"], item["payload"]
        if profile:
            event_id = f"m{game_no}-" + event_id.split("-", 1)[1]
            if item["event_type"] == "MAP_ENDED":
                payload = {"winner_team_id": TEAM_IDS[profile["winners"][game_no - 1]]}
        canonical = CanonicalEvent.model_validate({
            "schema_version": "1.0", "event_id": event_id, "event_revision": 1,
            "source_id": fixture_id, "source_session_id": f"fixture-map-{state['game_no']}",
            "source_seq": seq, "correction_id": None, "license_id": "synthetic-owned-v1",
            "allowed_purposes": ["replay_demo", "integration_test"],
            "series_id": state["series_id"], "map_id": state["map_id"], "game_ms": item["game_ms"],
            "occurred_at": game_time(state["game_no"], item["game_ms"]),
            "received_at": None, "available_at": game_time(state["game_no"], item["available_game_ms"]),
            "ingest_at": None, "availability_basis": "synthetic_disclosure_clock",
            "event_type": item["event_type"], "actor_id": None, "target_id": None,
            "coords": None, "visibility_mask": "synthetic-team-visible", "payload": payload,
            "lineage": [fixture_id], "missing_reasons": {
                "correction_id": "NOT_APPLICABLE", "received_at": "SYNTHETIC_SOURCE",
                "ingest_at": "SYNTHETIC_SOURCE", "actor_id": "NOT_APPLICABLE",
                "target_id": "NOT_APPLICABLE", "coords": "NOT_PROVIDED",
            },
        }).model_dump(mode="json")
        result.append({"canonical": canonical, "available_game_ms": item["available_game_ms"], "label": item["label"]})
    return result


def team_timer(state: dict, cursor: int | None) -> dict | None:
    """Authored team confirmation, independent of redacted observer NPC telemetry."""
    signal = SERIES_SOURCE["team_timer_signals"].get(state.get("fixture_id", DEFAULT_FIXTURE))
    if (cursor is not None and signal and signal["game_no"] == state["game_no"]
            and signal["team_id"] == TEAM_IDS[0] and signal["objective"] == "river"
            and signal["available_game_ms"] <= cursor <= signal["valid_through_ms"]
            and signal["confirmed"] is True):
        return signal
    return None


def facts_at(state: dict) -> dict:
    facts = {name: {"value": None, "missing_reason": "NOT_OBSERVED"} for name in ("mid_priority", "river_vision", "objective_spawned")}
    mapping = {"mid-priority": "mid_priority", "river-vision": "river_vision", "objective-spawned": "objective_spawned"}
    for event in disclosed_events(state):
        value = event["canonical"]
        if value["event_type"] == "CONDITION_OBSERVED":
            payload = value["payload"]
            facts[mapping[payload["condition_id"]]] = {"value": payload["value"], "missing_reason": payload["missing_reason"]}
    return facts


def disclosed_outcome(state: dict) -> str | None:
    return next((event["canonical"]["payload"]["winner_team_id"] for event in disclosed_events(state)
                 if event["canonical"]["event_type"] == "MAP_ENDED"), None)
