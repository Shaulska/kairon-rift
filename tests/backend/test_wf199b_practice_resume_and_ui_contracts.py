# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Staff resume is a projection, never a creation or a guessed navigation."""
from datetime import datetime

from tests.backend.test_draft_practice import command, practice
from tests.backend.test_series_backup import base, turn
from tests.backend.test_wf170_hosted_security import _client, _workspace, hosted, teams
from tests.backend.test_wf173_copilot_actions_and_brief import ask

PATH = "/v1/practice-series"


def test_staff_practices_only(teams):
    app, clients = teams
    a, b = clients["coach_a"], clients["coach_b"]
    with _client(app) as guest:
        assert guest.get(PATH).status_code == 401
    other = practice(b)
    _workspace(a)
    archived = practice(a)
    assert a.post(base(archived) + "/clear", json=command(archived)).status_code == 201
    first = practice(a)
    second = practice(a)
    updated = turn(a, first).json()
    assert updated["carried_notes"]
    entries = a.get(PATH).json()["entries"]
    assert len(entries) == 2
    for entry, snapshot in zip(entries, (updated, second), strict=True):
        assert entry == {
            "workspace_id": snapshot["workspace_id"], "label": "Cloud9 vs FlyQuest",
            "game_no": 2, "stage": "DRAFT", "score": "0–1", "patch_id": "26.17",
            "state_version": snapshot["context"]["state_version"], "saved_at": entry["saved_at"],
        }
        assert entry["saved_at"].endswith("Z")
    assert datetime.fromisoformat(entries[0]["saved_at"]) > datetime.fromisoformat(entries[1]["saved_at"])
    assert [row["workspace_id"] for row in b.get(PATH).json()["entries"]] == [other["workspace_id"]]
    assert a.get(base(other) + "/snapshot").status_code in (403, 404)
    assert a.get(base(updated) + "/snapshot").json() == updated


def test_local_limit_and_ambiguous_guidance(client):
    ids = [practice(client)["workspace_id"] for _ in range(21)]
    rows = client.get(PATH).json()["entries"]
    assert [row["workspace_id"] for row in rows] == ids[:0:-1]
    answer = ask(client, None, "Resume the Cloud9 vs FlyQuest Game 2 practice series.")
    assert answer["fallback_code"] == "UNAVAILABLE_SCOPE"
    assert not answer["proposed_actions"]
    assert "Several practice series match. Choose the intended saved practice in Series preparation before continuing." in answer["reply"]
    assert client.get(PATH).json()["entries"] == rows
