# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""End-to-end checks for next-game questions using the practice fixture."""
from tests.backend.test_draft_practice import practice
from tests.backend.test_pr2_unified_series_and_briefs import command
from tests.backend.test_stage06_strategic_agent import _ask_body


def test_reserves_follow_confirmed_lineup_and_both_teams(client):
    snapshot = practice(client)
    ws = "/v1/workspaces/" + snapshot["workspace_id"]

    def ask(question):
        response = client.post(ws + "/agent/ask", json=_ask_body(snapshot, question))
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["verification"]["passed"], body["verification"]
        assert body["status"] == "ANSWERED"
        assert any(c["citation_id"] == "cit-next-reserves" for c in body["citations"])
        return body["summary"]

    both = "If FlyQuest picks Rumble and we take Jayce in Game 2, what top lane options do we keep for Game 3?"
    assert "Confirm the starting five" in ask(both)
    pools = [["Aatrox", "Jax", "Jayce", "Ornn", "Renekton", "Rumble"], ["Vi"], ["Syndra"], ["Caitlyn"], ["Rakan"]]
    players = [dict(role=r, player_id=r, champion_ids=ids) for r, ids in
               zip(["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT"], pools)]
    players[0]["display_name"] = "Bram"
    result = client.patch(ws + "/maps/2/lineup",
                          json=command(snapshot, players=players, starter_ids=[p["player_id"] for p in players]))
    assert result.status_code == 200, result.text
    snapshot = result.json()
    assert "4/6" in ask(both)
    assert "No named pick" in ask("If FlyQuest picks UnknownChampion what top options remain in Game 3?")
    assert "simpler scenario" in ask("If we do not take Jayce what top options remain in Game 3?")
    intent = dict(required_pick="Rumble", flexible_pick="Jayce", objective="Keep a top reserve",
                  priority="Mid priority", win_condition="Dragon control", fallback="Trade top",
                  pick_order="FIRST", window="MANUAL")
    for fields in (dict(operation="ASSESS", intent=intent), dict(operation="SELECT", branch_id="substitute")):
        result = client.post(ws + "/assessment", json=command(snapshot, **fields))
        assert result.status_code == 200, result.text
        snapshot = result.json()
    text = ask(
        "FlyQuest banned Rumble and we picked Jayce. Which top champions from Bram’s pool can we play in Game 3?")
    # The offline fill gives Renekton to the opponent and bans Jax.
    assert "4/6" in text and "Aatrox, Jax, Ornn, Rumble" in text
    assert "Ban expires · Jax, Rumble" in text and "Spent by picks · Jayce, Renekton" in text
    assert "conflicts" in ask(both)
    assert snapshot == client.get(ws + "/snapshot").json()


def test_ban_returns_and_ten_picks_leave_player_pool():
    from rift_oracle import domain
    from rift_oracle.reserve_answer import reserve_answer
    from tests.backend.test_draft_practice import SETUP
    state = domain.new_manual_state("ws-reserve", SETUP)
    domain.seed_cloud9_practice(state, "coach")
    state["roster"] = {"lineups": [{"game_no": 2, "starter_ids": ["P06"]}],
                       "players": [{"role": "TOP", "player_id": "P06", "display_name": "Bram",
                                    "champion_ids": ["Aatrox", "Jax", "Jayce", "Ornn", "Renekton", "Rumble"]}]}
    picks = iter(["MonkeyKing", "Jayce", "Vi", "Kalista", "Renata", "Rakan", "Caitlyn", "Sylas", "Ambessa", "Syndra"])
    bans = iter(["Rumble", "Nautilus", "Azir", "Lulu", "Blitzcrank", "Aurora", "Leona", "Alistar", "Ahri", "Ashe"])
    for step in domain.require_draft_order(state):
        champion = next(picks if step.kind == "PICK" else bans)
        state["draft"]["actions"].append(dict(kind=step.kind, acting_team_id=step.team_id, champion_id=champion))
    text, _, evidence = reserve_answer(state, "What top options remain in Game 3?")
    assert "5/6" in text and "Aatrox, Jax, Ornn, Renekton, Rumble" in text
    assert evidence["returning"] == ["Rumble"] and evidence["removed"] == ["Jayce"]
    state["scores"]["team-cloud9"] = 3
    assert "No further map" in reserve_answer(state, "What top options remain in Game 3?")[0]
