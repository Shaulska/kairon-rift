"""Independent fictional observations for the coach projection. No provider rows."""
from copy import deepcopy

import pytest

from rift_oracle.adapters.grid.coaching import AdmissionError, DraftHistory, project_frame, validate_completion


def team(i):
    return {"id": f"club{i}", "name": f"Club {i}", "side": ("blue", "red")[i],
            "players": [{"id": f"player{i}{j}", "money": j} for j in range(5)], "won": i == 0}


def snapshot():
    return {"segment_ordinal": 1, "has_observed_full_state": True,
            "observed_state": {"valid": True, "games": [{"sequenceNumber": 1, "id": "fiction",
                "started": True, "finished": True, "teams": [team(0), team(1)],
                "clock": {"currentSeconds": 601}}]}}


def event():
    actor = {"id": "club0", "type": "team"}
    target = {"id": "star", "type": "character"}
    action = {"sequenceNumber": 1, "type": "pick", "drafter": actor.copy(), "draftable": target.copy()}
    return {"type": "team-picked-character",
            "actor": {**actor, "state": {"id": "club0", "name": "Club 0", "side": "blue"}},
            "target": {**target, "state": {"id": "star", "name": "Fictional Star"}},
            "seriesState": {"games": [{"id": "fiction", "sequenceNumber": 1, "draftActions": [action],
                                        "teams": [{"id": "club0"}, {"id": "club1"}]}]}}


def test_ordered_identity_and_immutable_prefix():
    draft = DraftHistory()
    draft.observe(event())
    first = project_frame(snapshot(), draft, 1, "Opening draft", 4)
    assert first.draft[0].champion == "Fictional Star"
    assert first.winner is None
    after = event()
    after["seriesState"]["games"][0]["draftActions"][0]["sequenceNumber"] = 2
    after["target"]["state"]["name"] = "Future Star"
    draft.observe(after)
    assert [a.champion for a in first.draft] == ["Fictional Star"]
    assert first.teams[0].observed_money == 10
    assert first.clock_seconds == 601


@pytest.mark.parametrize("fault", ["actor", "map", "order", "kind", "character"])
def test_mismatched_draft_rejects(fault):
    e = event()
    g = e["seriesState"]["games"][0]
    if fault == "actor": e["actor"]["id"] = "other"
    if fault == "map": g["id"] = ""
    if fault == "order": g["draftActions"][0]["sequenceNumber"] = 2
    if fault == "kind": g["draftActions"][0]["type"] = "ban"
    if fault == "character": g["draftActions"][0]["draftable"]["id"] = "other"
    with pytest.raises(AdmissionError):
        DraftHistory().observe(e)


@pytest.mark.parametrize("fault", ["invalid", "restart", "baseline", "no_map"])
def test_invalid_prefix_rejects(fault):
    state = snapshot()
    if fault == "invalid": state["observed_state"]["valid"] = False
    if fault == "restart": state["segment_ordinal"] = 2
    if fault == "baseline": state["has_observed_full_state"] = False
    if fault == "no_map": state["observed_state"]["games"] = []
    h = DraftHistory()
    h.observe(event())
    with pytest.raises(AdmissionError):
        project_frame(state, h, 1, "Opening draft", 4)


def test_missing_is_unknown_and_early_winner_flags_do_not_disclose():
    s = snapshot()
    g = s["observed_state"]["games"][0]
    del g["teams"][0]["players"][0]["money"]
    del g["clock"]
    draft = DraftHistory()
    draft.observe(event())
    frame = project_frame(s, draft, 1, "In game", 5)
    assert frame.clock_seconds is None and frame.teams[0].observed_money is None
    assert frame.winner is None
    g["finished"] = False
    with pytest.raises(AdmissionError):
        validate_completion(g, "club0")
    g["finished"] = True
    with pytest.raises(AdmissionError):
        validate_completion(g, "club1")
    assert validate_completion(g, "club0") == "Club 0"


def test_metadata_validates_only_and_cannot_fill_unknown_opponent():
    from scripts.check_grid_coaching import validate_map
    state = snapshot()
    game = state["observed_state"]["games"][0]
    ref = {"game_id":"fiction", "team1_id":"club0", "team2_id":"club1", "team1_side":"blue", "team2_side":"red",
           "team2_name":"Future opponent identity", "winner_team_id":"club0"}
    roster = [{"team_id":t["id"], "side":t["side"], "player_id":p["id"]} for t in game["teams"] for p in t["players"]]
    del game["teams"][1]["name"], game["teams"][1]["side"]
    history = DraftHistory()
    history.observe(event())
    validate_map(game, ref, roster)
    earlier = project_frame(state, history, 1, "Opening draft", 4)
    assert earlier.teams[1].name is None and earlier.teams[1].side is None and earlier.winner is None
    ref.update(winner_team_id="club1", team2_name="Different future name")
    validate_map(game, ref, roster)
    assert project_frame(state, history, 1, "Opening draft", 4) == earlier
    roster[0]["player_id"] = "wrong"
    with pytest.raises(AdmissionError, match="METADATA_ROSTER_MISMATCH"):
        validate_map(game, ref, roster)


def test_finish_requires_one_explicit_winner_and_both_flags():
    game = snapshot()["observed_state"]["games"][0]
    game["teams"][1]["won"] = True
    with pytest.raises(AdmissionError, match="OUTCOME_MISMATCH"):
        validate_completion(game, "club0")
    del game["teams"][1]["won"]
    with pytest.raises(AdmissionError, match="COMPLETION_UNVERIFIED"):
        validate_completion(game, "club0")


def test_next_map_compares_with_the_completed_earlier_draft_only():
    first_event = event()
    history = DraftHistory()
    history.observe(first_event)
    opening = project_frame(snapshot(), history, 1, "Opening draft", 4)
    assert opening.previous_map_draft == []
    second_event = deepcopy(first_event)
    game = second_event["seriesState"]["games"][0]
    game.update(id="next", sequenceNumber=2)
    second_event["target"]["state"]["name"] = "Second star"
    history.observe(second_event)
    state = snapshot()
    state["observed_state"]["games"][0].update(id="next", sequenceNumber=2)
    comparison = project_frame(state, history, 2, "Opening draft", 30)
    assert [a.champion for a in comparison.previous_map_draft] == ["Fictional Star"]
    assert [a.champion for a in comparison.draft] == ["Second star"]
    assert opening.previous_map_draft == [] and opening.winner is None


def test_final_crosscheck_rejects_reordered_or_reassigned_draft():
    h = DraftHistory()
    e = event()
    h.observe(e)
    actions = deepcopy(e["seriesState"]["games"][0]["draftActions"])
    h.check_final(1, actions)
    actions[0]["draftable"]["id"] = "other"
    with pytest.raises(AdmissionError, match="FINAL_DRAFT_MISMATCH"):
        h.check_final(1, actions)
