# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Coach practice regressions across the API, lineup, Forge and comparison paths."""
from uuid import uuid4
import sqlite3

import pytest

from rift_oracle.draft_simulation import archive_pools, continuation
from rift_oracle.domain import new_manual_state, seed_cloud9_practice
from rift_oracle.kb_service import _resolve_champion_filter
from rift_oracle.roster_rules import ROLES
from tests.backend.test_pr2_unified_series_and_briefs import command

SETUP = dict(home_team_id="team-cloud9", home_team_name="Cloud9",
             away_team_id="team-flyquest", away_team_name="FlyQuest", series_format="BO5",
             ruleset_id="fearless-bo5-v1", patch_id="26.17", staff_team_id="team-cloud9")


def practice(client):
    response = client.post("/v1/workspaces", json=dict(origin="MANUAL", schema_version="1.0",
                                                       idempotency_key=uuid4().hex, manual_setup=SETUP,
                                                       fixture_id="practice-cloud9-g2"))
    assert response.status_code == 201
    return response.json()


def test_practice_review_preserves_the_original_map(client):
    second = practice(client)
    ws = "/v1/workspaces/" + second["workspace_id"]
    path = ws + "/reviews/" + second["series"]["completed_maps"][0]["map_id"]
    response = client.get(path)
    assert response.status_code == 200, response.text
    first = response.json()
    assert first["series"]["game_no"] == 1
    assert first["review"]["winner_team_id"] == "team-flyquest"
    assert first["map_notes"][0]["game_ms"] == 320_000
    assert len(first["draft"]["actions"]) == 20
    assert first["replay"] is None
    assert client.get(ws + "/snapshot").json() == second
    assert client.get(ws + "/reviews/" + second["context"]["map_id"]).status_code == 404


def test_disconnected_body_never_commits_a_draft_turn(client, monkeypatch):
    from starlette.requests import ClientDisconnect, Request

    state = practice(client)
    action = {**state["draft"]["next_action"], "champion_id": "Rumble"}
    target = "/v1/drafts/" + state["draft"]["draft_id"] + "/actions"
    payload = command(state, expected_draft_version=0, action=action)

    async def interrupted(self):
        raise ClientDisconnect()

    with monkeypatch.context() as patch:
        patch.setattr(Request, "body", interrupted)
        result = client.post(target, json=payload)
        assert result.status_code == 499
    assert client.get("/v1/workspaces/" + state["workspace_id"] + "/snapshot").json() == state
    retry = client.post(target, json=payload)
    assert retry.status_code == 200 and len(retry.json()["draft"]["actions"]) == 1


def test_forge_current_pool_applies_to_both_sides(client):
    state = practice(client)
    ws = state["workspace_id"]
    url = "/v1/drafts/" + state["draft"]["draft_id"] + "/actions"
    for cid in ("Rumble", "Jayce", "Gwen", "Lulu", "Vi", "Sylas", "Renekton"):
        action = {**state["draft"]["next_action"], "champion_id": cid}
        result = client.post(url,
                             json=command(state, expected_draft_version=state["draft"]["draft_version"], action=action))
        assert result.status_code == 200
        state = result.json()
    for cid in ("KSante", "Rumble", "Renekton", "OutsidePool"):
        slot = dict(champion_id=cid, role="TOP")
        for extra in [dict(ally_slots=[slot]), dict(opponent_frame=dict(mode="MANUAL_DRAFT", slots=[slot]))]:
            res = client.post("/v1/draft-forge/evaluate", json=dict(pool_workspace_id=ws, **extra))
            assert res.status_code == 422 and "available champions" in res.text
    ok = client.post("/v1/draft-forge/evaluate",
                     json=dict(pool_workspace_id=ws, ally_slots=[dict(role="TOP", champion_id="Jax")]))
    assert ok.status_code == 200
    assert {"KSante", "Rumble", "Renekton"}.issubset(ok.json()["unavailable_champions"])
    preview = client.post(url.replace("actions", "preview-practice"),
                          json=command(state, expected_draft_version=7)).json()
    assert preview["actions"][:7] == state["draft"]["actions"]
    assert len({a["champion_id"] for a in preview["actions"]}) == 20
    assert any(s["fixed"] and s["champion_id"] == "Renekton" for s in preview["assignments"]["team-flyquest"])


def test_registration_and_preview_in_game_two(client):
    state = practice(client)
    players = [dict(role=r, player_id="p" + str(i), champion_ids=picks) for i, (r, picks) in enumerate(zip(ROLES,
                                                                                                           [["Gragas",
                                                                                                             "Jayce"],
                                                                                                            ["Gragas"],
                                                                                                            ["Azir"],
                                                                                                            ["Kalista"],
                                                                                                            ["Rakan"]]))]
    ws = "/v1/workspaces/" + state["workspace_id"]
    request = command(state, players=players, starter_ids=[p["player_id"] for p in reversed(players)])
    response = client.patch(ws + "/maps/2/lineup", json=request)
    assert response.status_code == 200, response.text
    updated = response.json()
    assert [line["game_no"] for line in updated["roster"]["lineups"]] == [2]
    assert updated["series"]["completed_maps"] == state["series"]["completed_maps"]
    root = "/v1/drafts/" + state["draft"]["draft_id"]
    body = command(updated, expected_draft_version=0)
    preview = client.post(root + "/preview-practice", json=body).json()
    own = preview["assignments"]["team-cloud9"]
    assert [s["champion_id"] for s in own] == ["Jayce", "Gragas", "Azir", "Kalista", "Rakan"]
    assert {s["basis"] for s in own} == {"STARTER"}
    assert all(s["basis"] == "EXAMPLE" for s in preview["assignments"]["team-flyquest"])
    assert client.post(root + "/apply-practice", json={**body, "preview_hash": "sha256:" + "0" * 64}).status_code == 409
    copy = client.post(root + "/apply-practice", json={**body, "preview_hash": preview["preview_hash"]})
    assert copy.json()["draft"]["actions"] == preview["actions"]
    assert not client.get(ws + "/snapshot").json()["draft"]["actions"]


def test_patch_archive_and_symmetric_branch_fill():
    state = new_manual_state("ws-roles", SETUP)
    seed_cloud9_practice(state, "coach")

    class Archive:
        source_mode = "LEAGUEPEDIA_ARCHIVE"

        def build_profile(self, team, as_of, patch):
            assert as_of == state["history_cutoff"] and patch == "26.17"
            return {"role_pools": {"roles": [{"role": "BOTTOM", "resolved_picks": 8, "top_champions": [
                {"champion_name": "Jinx", "count": 5},
                {"champion_name": "Kai’Sa" if team == "team-cloud9" else "Jhin", "count": 3}]}]}}

    pools = archive_pools(state, Archive())
    primary, teams = continuation(state, pools=pools, reserved={7: "Rumble"}, excluded={"Jayce", "Rumble"})
    secondary, _ = continuation(state, pools=pools, reserved={7: "Jayce", 0: "Rumble"}, excluded={"Jayce", "Rumble"})
    assert teams["team-cloud9"][3]["champion_id"] == "Kaisa"
    assert teams["team-flyquest"][3]["champion_id"] == "Jhin"
    assert teams["team-cloud9"][3]["basis"] == "ARCHIVE"
    assert {i for i in primary if primary[i] != secondary[i]} == {0, 7}


@pytest.mark.parametrize("needle,cid", [("K’Sante", "KSante"), ("K'Sante", "KSante"), ("Kaisa", "Kaisa"),
                                        ("Wukong", "MonkeyKing"), ("Renata Glasc", "Renata"), ("Káí'Sa", "Kaisa"),
                                        ("%", "%"), ("Rümble", "Rumble")])
def test_champion_display_name(needle, cid):
    with sqlite3.connect(":memory:") as db:
        db.row_factory = sqlite3.Row
        db.execute("CREATE TABLE kb_champion_structural (champion_id TEXT)")
        db.execute("CREATE TABLE kb_pro_draft_actions (champion_id TEXT)")
        db.executemany("INSERT INTO kb_champion_structural VALUES (?)",
                       [(c,) for c in ("KSante", "Kaisa", "MonkeyKing", "Renata")])
        db.execute("INSERT INTO kb_pro_draft_actions VALUES ('Rumble')")
        assert _resolve_champion_filter(db, needle) == cid
