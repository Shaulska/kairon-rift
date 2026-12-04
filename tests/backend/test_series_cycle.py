"""Exercise confirmed series reachability through the transactional workspace API."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest

from test_connected_workflow import activate, command, fill_draft, lock, post, seek


@pytest.mark.parametrize(("fixture_id", "winners"), [
    ("rehearsal-bo3-a", (0, 1, 0)), ("rehearsal-bo3-b", (1, 1)), ("rehearsal-bo3-c", (1, 0, 1)),
    ("rehearsal-bo5-a", (0, 1, 0, 1, 0)), ("rehearsal-bo5-b", (0, 0, 0)),
    ("rehearsal-bo5-c", (1, 0, 0, 0)), ("rehearsal-bo5-d", (1, 0, 1, 0, 1)),
    ("rehearsal-bo5-e", (1, 1, 1)), ("rehearsal-bo5-f", (0, 1, 1, 1)),
])
def test_reachable_drafts_stop_at_target_and_confirm_once(client, fixture_id, winners):
    response = client.post("/v1/workspaces", json={"schema_version": "1.0", "idempotency_key": uuid4().hex,
                                                  "fixture_id": fixture_id})
    assert response.status_code == 201, response.text
    snapshot = response.json()
    target = 2 if "bo3" in fixture_id else 3
    assert snapshot["series"]["max_games"] == 2 * target - 1
    assert snapshot["series"]["wins_required"] == target
    team_ids = [team["team_id"] for team in snapshot["series"]["teams"]]
    ws = f"/v1/workspaces/{snapshot['workspace_id']}"
    confirmed = set()
    scores = [0, 0]
    for game_no, winner in enumerate(winners, 1):
        assert snapshot["series"]["game_no"] == game_no
        assert {c["champion_id"] for c in snapshot["draft"]["pool"] if not c["available"]} == confirmed
        snapshot = activate(client, lock(client, fill_draft(client, snapshot)))
        path = f"/v1/maps/{snapshot['context']['map_id']}/review"
        pending = seek(client, snapshot, 1200000)
        before = pending["series"]
        assert not pending["replay"]["outcome_available"]
        assert client.post(path, json=command(pending)).status_code == 422
        assert client.get(ws + "/snapshot").json()["series"] == before
        snapshot = seek(client, pending, 1201000)
        preview = snapshot["replay"]["outcome_preview"]
        assert pending["replay"]["outcome_preview"] is None
        assert preview["winner_team_id"] == team_ids[winner] and preview["game_no"] == game_no
        assert [preview["current_scores"][team] for team in team_ids] == scores
        assert preview["projected_scores"][team_ids[winner]] == scores[winner] + 1
        key = command(snapshot)
        if game_no == 1 and fixture_id == "rehearsal-bo5-a":
            barrier = Barrier(2)
            def attempt(body):
                barrier.wait()
                return client.post(path, json=body)
            with ThreadPoolExecutor(max_workers=2) as executor:
                results = list(executor.map(attempt, [key, command(snapshot)]))
            assert sorted(r.status_code for r in results) == [200, 409]
            accepted = next(r for r in results if r.status_code == 200)
            key = accepted.request.content
            retry = client.post(path, content=key, headers={"Content-Type": "application/json"})
            assert retry.status_code == 200 and retry.json() == accepted.json()
            snapshot = accepted.json()
        else:
            snapshot = post(client, path, key)
            assert post(client, path, key) == snapshot
        scores[winner] += 1
        series = snapshot["series"]
        assert [team["score"] for team in series["teams"]] == scores
        assert len(series["completed_maps"]) == game_no
        history = series["completed_maps"][-1]
        assert history["winner_team_id"] == team_ids[winner]
        picked = {champion for picks in history["picks"].values() for champion in picks}
        assert len(picked) == 10 and confirmed.isdisjoint(picked)
        confirmed.update(picked)
        assert {c["champion_id"] for c in snapshot["draft"]["pool"]
                if any(r.startswith("FEARLESS_MAP_") for r in c["reasons"])} == confirmed
        terminal = max(scores) == target
        assert snapshot["stage"] == ("COMPLETE" if terminal else "REVIEW")
        next_pool = set(snapshot["review"]["next_pool"])
        universe = {c["champion_id"] for c in snapshot["draft"]["pool"]}
        assert next_pool == (set() if terminal else universe - confirmed)
        if not terminal:
            original = snapshot
            snapshot = post(client, ws + "/next-map", command(snapshot))
            review_path = ws + "/reviews/" + original["review"]["map_id"]
            assert client.get(review_path).json() == original
            assert client.get(ws + "/reviews/" + snapshot["context"]["map_id"]).status_code == 404
            assert client.get(ws + "/snapshot").json() == snapshot
            assert {c["champion_id"] for c in snapshot["draft"]["pool"] if c["available"]} == next_pool
    assert client.post(ws + "/next-map", json=command(snapshot)).status_code == 422
    closed_draft = snapshot["draft"]
    illegal = command(snapshot, expected_draft_version=closed_draft["draft_version"],
                      action={"acting_team_id": team_ids[0], "kind": "PICK", "champion_id": "C01"})
    assert client.post(f"/v1/drafts/{closed_draft['draft_id']}/actions", json=illegal).status_code == 422
    assert client.get(ws + "/snapshot").json() == snapshot


def test_legacy_workspace_keeps_its_context_and_original_creation_receipt(client):
    from psycopg.types.json import Jsonb

    body = {"schema_version": "1.0", "idempotency_key": uuid4().hex}
    reply = client.post("/v1/workspaces", json=body)
    assert reply.status_code == 201
    old = reply.json()
    for name in ("assessment", "revision_comparison", "active_series_plan", "series_projection", "later_map_meta"):
        old.pop(name)
    for name in ("fixture_id", "max_games", "reachable_games"):
        old["series"].pop(name)
    old["draft"].pop("selection")
    store = client.app.state.store
    with store.connect() as connection:
        connection.execute("UPDATE rift_workspaces SET state = state - 'fixture_id' WHERE workspace_id = %s",
                           (old["workspace_id"],))
        connection.execute("UPDATE rift_commands SET response = %s WHERE operation = 'workspace.create' "
                           "AND idempotency_key = %s", (Jsonb(old), body["idempotency_key"]))
    retry = client.post("/v1/workspaces", json=body)
    assert retry.status_code == 201 and retry.json() == old
    current = client.get(f"/v1/workspaces/{old['workspace_id']}/snapshot").json()
    assert current["context_ref"] == old["context_ref"]
    assert current["series"]["fixture_id"] == "connected-two-map-v1"
    assert current["series"]["reachable_games"] == [1, 2, 3]
    assert len(current["draft"]["pool"]) == 48
    assert client.post("/v1/workspaces", json={**body, "fixture_id": "rehearsal-bo5-a"}).status_code == 409
    unsupported = {**body, "fixture_id": "missing", "idempotency_key": uuid4().hex}
    assert client.post("/v1/workspaces", json=unsupported).status_code == 422
