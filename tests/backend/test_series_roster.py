"""Confirm fictional players, not champion reserves, in the persisted series."""
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations, product
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from rift_oracle.app import create_app
from rift_oracle.roster_rules import _can_fill, confirmed_slot_fit, ROLES
from test_connected_workflow import activate, command, fill_draft, lock, post, seek
from test_stage04_shared_workspace import _bearer, _ephemeral_tokens, _shared_config


def _start(client, headers=None):
    response = client.post("/v1/workspaces", headers=headers or {}, json={
        "schema_version": "1.0", "idempotency_key": uuid4().hex, "fixture_id": "rehearsal-bo3-a",
    })
    assert response.status_code == 201
    return response.json()


def _players():
    return [
        {"player_id": "TopA", "role": "TOP", "champion_ids": ["C07", "C13"]},
        {"player_id": "JunA", "role": "JUNGLE", "champion_ids": ["C10", "C16", "C26"]},
        {"player_id": "MidA", "role": "MIDDLE", "champion_ids": ["C11", "C21", "C31"]},
        {"player_id": "BotA", "role": "BOTTOM", "champion_ids": ["C18", "C28", "C38"]},
        {"player_id": "SupA", "role": "SUPPORT", "champion_ids": ["C19", "C29", "C39"]},
        {"player_id": "TopB", "role": "TOP", "champion_ids": ["C07", "C08", "C23"]},
    ]


def _select(state, top="TopA", **kwargs):
    return command(state, game_no=state["series"]["game_no"],
                   starter_ids=[top, "JunA", "MidA", "BotA", "SupA"], **kwargs)


def _review(client, state):
    state = seek(client, activate(client, lock(client, fill_draft(client, state))), 1_201_000)
    return post(client, f"/v1/maps/{state['context']['map_id']}/review", command(state))


def test_decider_substitution_preserves_both_teams_picks_and_parent_reviews(client):
    state = _start(client)
    ws = f"/v1/workspaces/{state['workspace_id']}"
    url = ws + "/lineup"
    first = post(client, url, _select(state, players=_players()))
    assert first["roster"]["status"] == "POOL_FITS"
    assert first["context"]["snapshot_hash"] != state["context"]["snapshot_hash"]
    assert first["draft"] == state["draft"]
    g1 = _review(client, first)
    state = post(client, ws + "/next-map", command(g1))
    assert state["roster"]["status"] == "NOT_CONFIRMED"
    state = post(client, url, _select(state))
    assert state["roster"]["options_by_player"]["TopA"] == ["C13"]
    g2 = _review(client, state)
    state = post(client, ws + "/next-map", command(g2))
    assert [t["score"] for t in state["series"]["teams"]] == [1, 1]
    blocked = {c["champion_id"] for c in state["draft"]["pool"] if not c["available"]}
    assert len(blocked) == 20 and {"C07", "C08", "C13"} <= blocked
    impossible = client.post(url, json=_select(state))
    assert impossible.status_code == 422 and impossible.json()["error"]["code"] == "LINEUP_UNAVAILABLE"
    assert client.post(url, json=_select(state, "TopB", players=_players())).status_code == 422
    assert client.post(url, json=_select(state, "Unregistered")).status_code == 422
    assert client.get(ws + "/snapshot").json() == state
    pending = client.app.state.store.read_state(state["workspace_id"])
    decider = post(client, url, _select(state, "TopB"))
    confirmed = client.app.state.store.read_state(state["workspace_id"])
    assert decider["roster"]["status"] == "POOL_FITS"
    assert decider["roster"]["options_by_player"]["TopB"] == ["C23"]
    assert decider["series"] == state["series"] and decider["draft"] == state["draft"]
    assert decider["roster"]["lineups"][:-1] == g2["roster"]["lineups"]
    assert client.get(ws + "/reviews/" + g1["review"]["map_id"]).json() == g1
    slots = [{"role": role, "champion_id": champ}
             for role, champ in zip(ROLES, ("C23", "C26", "C31", "C38", "C39"))]
    assert confirmed_slot_fit(pending, slots) == "UNVERIFIED"
    assert confirmed_slot_fit(confirmed, slots) == "CONFIRMED"
    assert confirmed_slot_fit(confirmed, slots[:-1]) == "UNVERIFIED"
    assert confirmed_slot_fit(confirmed, [{**slots[0], "champion_id": "C13"}, *slots[1:]]) == "MISMATCH"
    result = _review(client, decider)
    assert result["stage"] == "COMPLETE"
    assert client.post(url, json=_select(result)).status_code == 422
    assert client.post(ws + "/next-map", json=command(result)).status_code == 422
    assert client.get(ws + "/snapshot").json() == result


@pytest.mark.parametrize("issue", ["identity", "role", "duplicate", "foreign", "shared", "wrong_map", "empty"])
def test_invalid_roster_makes_no_change(client, issue):
    state = _start(client)
    ws = f"/v1/workspaces/{state['workspace_id']}"
    players = _players()
    body = _select(state, players=players)
    if issue == "identity":
        players[-1]["player_id"] = "topa"
    elif issue == "role":
        players[1]["role"] = "TOP"
    elif issue == "duplicate":
        body["starter_ids"][-1] = "TopA"
    elif issue == "foreign":
        players[0]["champion_ids"] = ["C999"]
    elif issue == "shared":
        players[0]["champion_ids"] = players[1]["champion_ids"] = ["C01"]
    elif issue == "wrong_map":
        body["game_no"] = 2
    elif issue == "empty":
        players[0]["champion_ids"] = []
    response = client.post(ws + "/lineup", json=body)
    assert response.status_code == (409 if issue == "wrong_map" else 422)
    assert client.get(ws + "/snapshot").json() == state


def test_readiness_not_legality_after_first_ban(client):
    state = _start(client)
    players = _players()
    players[0]["champion_ids"] = ["C01"]
    url = f"/v1/workspaces/{state['workspace_id']}/lineup"
    state = post(client, url, _select(state, players=players))
    state = post(client, f"/v1/drafts/{state['draft']['draft_id']}/actions", command(
        state, expected_draft_version=0, action={**state["draft"]["next_action"], "champion_id": "C01"}))
    assert state["roster"]["status"] == "POOL_CONFLICT"
    assert client.post(url, json=_select(state, "TopB")).status_code == 422


def test_isolation_history_roles_and_simultaneous_confirmation(postgres):
    tokens = _ephemeral_tokens()
    with TestClient(create_app(postgres.get_uri(), staff_auth=_shared_config(tokens))) as client:
        coach = _bearer(tokens["coach_a"])
        state = _start(client, coach)
        ws = f"/v1/workspaces/{state['workspace_id']}"
        url = ws + "/lineup"
        body = _select(state, players=_players())
        for role in ("viewer_a", "analyst_a", "coach_b"):
            assert client.post(url, json=body, headers=_bearer(tokens[role])).status_code == 403
        assert client.post(url, json=body).status_code == 401
        requests = [(body, coach), (_select(state, "TopB", players=_players()), _bearer(tokens["coach_a2"]))]
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(lambda args: client.post(url, json=args[0], headers=args[1]), requests))
        assert sorted(response.status_code for response in replies) == [200, 409]
        winner = next(i for i, response in enumerate(replies) if response.status_code == 200)
        cmd, headers = requests[winner]
        accepted = replies[winner].json()
        retry = client.post(url, json=cmd, headers=headers)
        assert retry.status_code == 200 and retry.json() == accepted
        assert accepted["roster"]["lineups"][0]["confirmed_by"] == f"coach-a-{winner+1}"
        assert client.get(ws + "/snapshot", headers=_bearer(tokens["viewer_a"])).json() == accepted
        outsider = client.get(ws + "/snapshot", headers=_bearer(tokens["coach_b"]))
        assert outsider.status_code == 403 and "TopA" not in outsider.text
        assert client.post(url, json=_select(accepted, "TopB"), headers=_bearer(tokens["coach_b"])).status_code == 403


def test_pick_matching_agrees_with_brute_force_for_overlapping_pools():
    candidates = ["A", "B", "C", "D"]
    pools = [list(subset) for n in (1, 2) for subset in combinations(candidates, n)]
    for choices in product(pools, repeat=3):
        for locks in ([], ["A"], ["C", "D"], ["X", "Z"]):
            assignments = (combo for combo in product(*choices) if len(set(combo)) == 3)
            possible = any(set(locks) <= set(combo) for combo in assignments)
            assert _can_fill([*choices, ["E"], ["F"]], locks) == possible
