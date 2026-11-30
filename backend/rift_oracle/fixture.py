"""Load the explicitly synthetic, versioned input fixture without future disclosure."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path

from rift_contracts.models import CanonicalEvent, Ruleset

FIXTURE_PATH = Path(__file__).resolve().parents[2] / "fixtures" / "synthetic" / "two_map_v1.json"
FIXTURE_BYTES = FIXTURE_PATH.read_bytes()
FIXTURE = json.loads(FIXTURE_BYTES)
FIXTURE_SHA256 = hashlib.sha256(FIXTURE_BYTES).hexdigest()
TEAM_IDS = tuple(team["team_id"] for team in FIXTURE["teams"])
CHECKPOINTS = FIXTURE["checkpoints"]
MAX_GAME_MS = CHECKPOINTS[-1]["game_ms"]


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


def disclosed_events(state: dict) -> list[dict]:
    """Expose only the prefix permitted by the fixture's declared disclosure clock."""
    cursor = state["cursor_game_ms"]
    if cursor is None:
        return []
    raw_map = FIXTURE["maps"][state["game_no"] - 1]
    result = []
    for seq, item in enumerate(raw_map["events"]):
        if item["available_game_ms"] > cursor or item["game_ms"] > cursor:
            continue
        canonical = CanonicalEvent.model_validate({
            "schema_version": "1.0", "event_id": item["event_id"], "event_revision": 1,
            "source_id": FIXTURE["fixture_id"], "source_session_id": f"fixture-map-{state['game_no']}",
            "source_seq": seq, "correction_id": None, "license_id": "synthetic-owned-v1",
            "allowed_purposes": ["replay_demo", "integration_test"],
            "series_id": state["series_id"], "map_id": state["map_id"], "game_ms": item["game_ms"],
            "occurred_at": game_time(state["game_no"], item["game_ms"]),
            "received_at": None, "available_at": game_time(state["game_no"], item["available_game_ms"]),
            "ingest_at": None, "availability_basis": "synthetic_disclosure_clock",
            "event_type": item["event_type"], "actor_id": None, "target_id": None,
            "coords": None, "visibility_mask": "synthetic-team-visible", "payload": item["payload"],
            "lineage": [FIXTURE["fixture_id"]], "missing_reasons": {
                "correction_id": "NOT_APPLICABLE", "received_at": "SYNTHETIC_SOURCE",
                "ingest_at": "SYNTHETIC_SOURCE", "actor_id": "NOT_APPLICABLE",
                "target_id": "NOT_APPLICABLE", "coords": "NOT_PROVIDED",
            },
        }).model_dump(mode="json")
        result.append({"canonical": canonical, "available_game_ms": item["available_game_ms"], "label": item["label"]})
    return result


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
