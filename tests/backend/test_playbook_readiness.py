"""Pinned prep inputs and admissible distinct five-slot rehearsal branches."""
from uuid import uuid4

import pytest

from tests.backend.test_phase_b1_playbook_spaces import BLUEPRINT, BOOKS, error, workspace
from tests.backend.test_phase_b3_draft_forge import SLOTS, ENEMY, evaluate


def save(client, *, team=True, **changes):
    fields = {**BLUEPRINT, "scope": "TEAM" if team else "PERSONAL", "ally_slots": SLOTS,
              "opponent_frame": ENEMY, **changes}
    response = client.post(BOOKS, json=fields)
    assert response.is_success, response.text[:300]
    return response.json()


def send(client, state, record, **changes):
    return client.post(f"{BOOKS}/{record['blueprint_id']}/send-to-workspace", json={
        "workspace_id": state["workspace_id"], "expected_version": record["version"],
        "context_ref": state["context_ref"], "expected_state_version": state["context"]["state_version"],
        **changes,
    })


def command(client, state, **fields):
    return client.post(f"/v1/workspaces/{state['workspace_id']}/assessment", json={
        "schema_version": "1.0", "workspace_id": state["workspace_id"],
        "idempotency_key": uuid4().hex, "context_ref": state["context_ref"],
        "expected_state_version": state["context"]["state_version"], **fields,
    })


def picks(branch, team):
    return [row["champion_id"] for row in branch["actions"]
            if row["kind"] == "PICK" and row["acting_team_id"] == team]


def test_full_lineage_and_both_drafts(client):
    state = workspace(client)
    friend, foe = (t["team_id"] for t in state["series"]["teams"])
    passport = evaluate(client, ally_slots=SLOTS, opponent_frame=ENEMY)["structural_passport"]
    saved = save(client, team=False, structural_passport=passport, era_id="era-1",
                 from_patch="26.24", opponent_frame={**ENEMY, "preparation_exclusions": ["C09"]})
    team = client.post(f"{BOOKS}/{saved['blueprint_id']}/publish", json={"expected_version": 1}).json()
    result = send(client, state, team, reserve_pick="C08", pick_order="SECOND")
    assert result.is_success, result.text[:300]
    updated = result.json()["workspace"]
    assessment = updated["assessment"]
    review = assessment["playbook_review"]
    assert review["blueprint_id"] == team["blueprint_id"] and review["version"] == 1
    assert review["source_blueprint_id"] == saved["blueprint_id"] and review["source_version"] == 1
    assert review["ally_slots"] == team["ally_slots"] and review["opponent_frame"] == team["opponent_frame"]
    assert review["structural_passport"] == passport and review["passport_basis"] == "SUBMITTED_NOT_VERIFIED"
    assert review["from_patch"] == "26.24" and review["era_id"] == "era-1"
    assert review["patch_id"] == "27.01" and assessment["patch_id"] == "fixture-2"
    assert "no source-patch effect" in " ".join(assessment["limitations"])
    assert review["roster_fit"] == "UNVERIFIED" and review["reserve_basis"] == "STAFF_SELECTED"
    assert assessment["selected_branch_id"] is None and assessment["intent"]["window"] == "MANUAL"
    assert updated["stage"] == "DRAFT" and not updated["draft"]["actions"] and not updated["draft"]["locked"]
    assert updated["plan"]["lifecycle"] == "PROPOSED" and updated["plan"]["activation"] is None
    primary, alternative = assessment["branches"]
    assert picks(primary, friend) == ["C02", "C01", "C03", "C04", "C05"]
    assert picks(alternative, friend) == ["C02", "C08", "C03", "C04", "C05"]
    for branch in (primary, alternative):
        assert "C06" in picks(branch, foe)
        assert len({row["champion_id"] for row in branch["actions"]}) == 20
        assert not any(row["champion_id"] == "C09" for row in branch["actions"])
        assert set(branch["next_pool"]).isdisjoint(picks(branch, friend) + picks(branch, foe))
        assert f"playbook:{team['blueprint_id']}:v1" in branch["evidence_ids"]

    # A subsequent edit cannot rewrite the decision that the coach actually reviewed.
    assert client.post(f"{BOOKS}/{team['blueprint_id']}/update", json={
        "expected_version": 2, "title": "Later revision",
    }).is_success
    latest = client.get(f"/v1/workspaces/{state['workspace_id']}/snapshot").json()
    assert latest["assessment"]["playbook_review"] == review
    # Commands cannot inject the internal review or a fabricated source identity.
    error(command(client, latest, operation="ASSESS", intent=assessment["intent"], _playbook_review=review),
          422, "INVALID_SCHEMA")
    selected = command(client, latest, operation="SELECT", branch_id="primary")
    assert selected.is_success, selected.text[:300]
    locked = selected.json()
    assert locked["draft"]["picks"][friend] == picks(primary, friend)
    assert locked["stage"] == "PLAN" and locked["plan"]["activation"] is None
    assert locked["assessment"]["playbook_review"] == review


def test_later_slots_change_assessment_and_personal_notes_stay_private(client):
    state = workspace(client)
    private_slots = [*SLOTS[:4], {**SLOTS[4], "note": "PRIVATE-COACH-NOTE"}]
    first = save(client, team=False, ally_slots=private_slots)
    a = send(client, state, first).json()["workspace"]
    assert "PRIVATE-COACH-NOTE" not in str(a)
    assert a["assessment"]["playbook_review"]["reserve_basis"] == "SYNTHETIC_PLACEHOLDER"
    assert "unverified placeholder" in a["assessment"]["branches"][1]["assumption"]
    changed = save(client, ally_slots=[*SLOTS[:4], {**SLOTS[4], "champion_id": "C08"}])
    b = send(client, a, changed).json()["workspace"]
    own = state["series"]["teams"][0]["team_id"]
    assert picks(a["assessment"]["branches"][0], own)[-1] == "C05"
    assert picks(b["assessment"]["branches"][0], own)[-1] == "C08"
    assert a["context"]["snapshot_hash"] != b["context"]["snapshot_hash"]


@pytest.mark.parametrize("kind", ["last_pick", "enemy", "bound", "reserve", "excluded"])
def test_reject_invalid_context_without_side_effects(client, kind):
    state = workspace(client)
    fields = {}
    options = {}
    if kind == "last_pick":
        fields["ally_slots"] = [*SLOTS[:4], {**SLOTS[4], "champion_id": "absent"}]
    if kind == "enemy":
        fields["opponent_frame"] = dict(mode="MANUAL_DRAFT", slots=[dict(role="TOP", champion_id="absent")])
    if kind == "bound":
        fields["opponent_frame"] = dict(mode="WORKSPACE_SCOUTING", workspace_id=workspace(client)["workspace_id"])
    if kind == "reserve":
        options["reserve_pick"] = "C05"
    if kind == "excluded":
        fields["opponent_frame"] = dict(mode="NONE", preparation_exclusions=["C08"])
        options["reserve_pick"] = "C08"
    record = save(client, **fields)
    error(send(client, state, record, **options), 409 if kind == "bound" else 422,
          "STALE_CONTEXT" if kind == "bound" else "ILLEGAL_ACTION")
    assert client.get(f"/v1/workspaces/{state['workspace_id']}/snapshot").json() == state
    assert client.get(f"{BOOKS}/{record['blueprint_id']}").json() == record


def test_selection_uses_the_submitted_lineup_and_rechecks_each_branch(client):
    def confirm(snapshot, ids, players=None):
        response = client.post(f"/v1/workspaces/{snapshot['workspace_id']}/lineup", json={
            "schema_version": "1.0", "workspace_id": snapshot["workspace_id"], "game_no": 1,
            "idempotency_key": uuid4().hex, "context_ref": snapshot["context_ref"],
            "expected_state_version": snapshot["context"]["state_version"],
            "players": players, "starter_ids": ids,
        })
        assert response.is_success, response.text[:300]
        return response.json()

    starters = [f"starter{i}" for i in range(5)]
    roster = [{"player_id": uid, "role": pick["role"], "champion_ids": [pick["champion_id"]]}
              for uid, pick in zip(starters, SLOTS)]
    roster.append({"player_id": "bench", "role": "TOP", "champion_ids": ["C08"]})
    state = confirm(workspace(client), starters, roster)
    original = send(client, state, save(client), reserve_pick="C08").json()
    proposal = original["workspace"]
    review = proposal["assessment"]["playbook_review"]
    assert (review["roster_fit"], review["reserve_fit"]) == ("CONFIRMED", "MISMATCH")
    error(command(client, proposal, operation="SELECT", branch_id="substitute"), 422, "ILLEGAL_ACTION")
    # A bench change invalidates the old shortcut even with a fresh state version.
    after = confirm(proposal, ["bench", *starters[1:]])
    error(command(client, after, operation="SELECT", branch_id="primary"), 409, "STALE_CONTEXT")
    new = send(client, after, original["blueprint"], reserve_pick="C08").json()["workspace"]
    review = new["assessment"]["playbook_review"]
    assert (review["roster_fit"], review["reserve_fit"]) == ("MISMATCH", "CONFIRMED")
    error(command(client, new, operation="SELECT", branch_id="primary"), 422, "ILLEGAL_ACTION")
    selected = command(client, new, operation="SELECT", branch_id="substitute").json()
    assert selected["draft"]["locked"] and selected["plan"]["lifecycle"] == "PROPOSED"
    assert selected["plan"]["activation"] is None
