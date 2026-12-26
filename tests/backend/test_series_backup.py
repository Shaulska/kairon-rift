# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from rift_oracle.app import create_app
from rift_oracle.store import Store
from tests.backend.test_draft_practice import practice, command
from tests.backend.test_stage04_shared_workspace import _bearer, _create_workspace, _ephemeral_tokens, _shared_config


def base(state):
    return "/v1/workspaces/" + state["workspace_id"]


def turn(client, state):
    return client.post("/v1/drafts/" + state["draft"]["draft_id"] + "/actions",
                       json=command(state, expected_draft_version=0,
                                    action={**state["draft"]["next_action"], "champion_id": "Rumble"}))


def test_clear_and_restore(client):
    start = practice(client)
    path = base(start)
    source = turn(client, start).json()
    assert client.post(path + "/clear", json=command(start)).status_code == 409
    body = command(source)
    result = client.post(path + "/clear", json=body)
    assert result.status_code == 201, result.text[:240]
    fresh = result.json()
    assert client.post(path + "/clear", json=body).json() == fresh
    assert fresh["series"]["reset_from"] == start["workspace_id"]
    assert fresh["series"]["game_no"] == 1 and fresh["series"]["completed_maps"] == []
    assert [t["score"] for t in fresh["series"]["teams"]] == [0, 0]
    assert fresh["draft"]["actions"] == [] and all(c["available"] for c in fresh["draft"]["pool"])
    assert {c["champion_id"] for c in fresh["draft"]["pool"]} == {c["champion_id"] for c in source["draft"]["pool"]}
    backup = client.get(path + "/snapshot").json()
    assert backup["series"]["backup"]["successor_id"] == fresh["workspace_id"]
    assert backup["draft"] == source["draft"]
    assert client.post(path + "/clear", json=command(backup)).status_code == 409
    assert client.post("/v1/drafts/" + backup["draft"]["draft_id"] + "/actions",
                       json=command(backup, expected_draft_version=1, action={**backup["draft"]["next_action"],
                                                                              "champion_id": "Jayce"})).status_code == 409
    updated = turn(client, fresh).json()
    history = client.get("/v1/series-backups").json()
    assert {e["status"] for e in history["entries"]} == {"BACKUP", "ACTIVE"}
    body = command(backup)
    result = client.post(path + "/restore", json=body)
    assert result.status_code == 200
    original = result.json()
    assert original["series"]["backup"]["restored_at"]
    assert client.post(path + "/restore", json=body).json() == original
    assert client.post(path + "/restore", json=command(original)).status_code == 409
    for field in ("draft", "roster", "plan"):
        assert original[field] == source[field]
    assert original["series"]["completed_maps"] == source["series"]["completed_maps"]
    assert client.get(base(updated) + "/snapshot").json() == updated
    assert client.post("/v1/drafts/" + original["draft"]["draft_id"] + "/actions",
                       json=command(original, expected_draft_version=1, action={**original["draft"]["next_action"],
                                                                                "champion_id": "Jayce"})).status_code == 200


def test_restore_pending_plan_before_activation(client):
    from tests.backend.test_pr2_unified_series_and_briefs import _fill_manual_draft, _lock, _activate

    original = _lock(client, _fill_manual_draft(client, practice(client)))
    path = base(original)
    assert client.post(path + "/clear", json=command(original)).status_code == 201
    frozen = client.get(path + "/snapshot").json()
    restored = client.post(path + "/restore", json=command(frozen)).json()
    assert restored["plan"]["lifecycle"] == "PROPOSED"
    assert restored["plan"]["plan_version"] == original["plan"]["plan_version"]
    assert restored["plan"]["originating_context_ref"] == restored["context_ref"]
    approved = _activate(client, restored)
    assert client.post(path + "/clear", json=command(approved)).status_code == 201
    frozen = client.get(path + "/snapshot").json()
    resumed = client.post(path + "/restore", json=command(frozen)).json()
    assert resumed["plan"] == approved["plan"]


def test_clear_is_atomic(client, monkeypatch):
    source = practice(client)
    history = client.get("/v1/series-backups").json()

    def fail(*args, **kwargs):
        raise RuntimeError("receipt failure")

    monkeypatch.setattr(Store, "_save_command", staticmethod(fail))
    with pytest.raises(RuntimeError, match="receipt failure"):
        client.post(base(source) + "/clear", json=command(source))
    assert client.get(base(source) + "/snapshot").json() == source
    assert client.get("/v1/series-backups").json() == history


def test_only_one_concurrent_reset(client):
    source = _create_workspace(client)
    previous = client.get("/v1/series-backups").json()["entries"]
    with ThreadPoolExecutor(2) as pool:
        statuses = list(
            pool.map(lambda _: client.post(base(source) + "/clear", json=command(source)).status_code, range(2)))
    assert sorted(statuses) == [201, 409]
    assert len(client.get("/v1/series-backups").json()["entries"]) == len(previous) + 2


def test_history_is_paginated_and_repeated_restore_keeps_all_successors(client):
    original = _create_workspace(client)
    path = base(original)
    successors = set()
    for _ in range(21):
        cleared = client.post(path + "/clear", json=command(original))
        assert cleared.status_code == 201
        successors.add(cleared.json()["workspace_id"])
        frozen = client.get(path + "/snapshot").json()
        original = client.post(path + "/restore", json=command(frozen)).json()
    first = client.get("/v1/series-backups").json()
    second = client.get("/v1/series-backups?offset=20").json()
    assert len(first["entries"]) == 20 and first["has_more"]
    returned = [row["workspace_id"] for row in first["entries"] + second["entries"]]
    assert len(returned) == len(set(returned))
    assert successors | {original["workspace_id"]} <= set(returned)


def test_role_and_team_scope(postgres):
    tokens = _ephemeral_tokens()
    with TestClient(create_app(postgres.get_uri(), staff_auth=_shared_config(tokens))) as client:
        coach = _bearer(tokens["coach_a"])
        other = _bearer(tokens["coach_b"])
        state = _create_workspace(client, coach)
        path = base(state)
        for operation in ("/clear", "/restore"):
            for role in ("viewer_a", "analyst_a"):
                headers = _bearer(tokens[role])
                assert client.post(path + operation, json=command(state), headers=headers).status_code == 403
                assert client.get("/v1/series-backups", headers=headers).status_code == 403
            assert client.post(path + operation, json=command(state), headers=other).status_code in (403, 404)
            assert client.post(path + operation, json=command(state), headers=coach).is_success
            state = client.get(path + "/snapshot", headers=coach).json()
            assert client.get("/v1/series-backups", headers=other).json()["entries"] == []
            assert len(client.get("/v1/series-backups", headers=coach).json()["entries"]) == 2
