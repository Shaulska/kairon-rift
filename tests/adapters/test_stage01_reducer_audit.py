"""Independent full-state comparison and replay loss on fictional evidence."""
from __future__ import annotations

from scripts.stage01_reducer_audit import audit_stream
from rift_oracle.adapters.grid.reconstruct import GridStateReducer
from tests.adapters.test_grid_reconstruct import COMMIT, PATH, SERIES, event, staged


TEAMS = {(1, "map"): ("a", "b")}
DRAGON = {"id": "d", "type": "slayDragon", "completionCount": 1}
TOWER = {"id": "t", "type": "destroyTower", "completionCount": 1}
GRUB = {"id": "g", "type": "slayGrub", "completionCount": 1}


def state(seconds, *teams):
    return {"id": SERIES, "games": [{"id": "map", "clock": {"currentSeconds": seconds},
                                      "started": True, "teams": list(teams)}]}


def team(key, *objectives):
    return {"id": key, "objectives": list(objectives)}


def reducer():
    return GridStateReducer(SERIES, COMMIT, PATH)


def test_checkpoint_compares_preexisting_reducer_state_and_prior_events_in_same_envelope():
    stream = [staged(1, [event("open", "grid-started-feed"),
                         event("baseline", full=True, seriesState=state(0, team("a", DRAGON), team("b")))]),
              staged(2, [event("tower", seriesState=state(450, team("a", TOWER)))]),
              staged(3, [event("grub", seriesState=state(600, team("a", GRUB))),
                         event("check", full=True, seriesStateDelta={},
                               seriesState=state(600, team("a", DRAGON, TOWER, GRUB), team("b")))])]
    result = audit_stream(stream, reducer(), TEAMS)
    assert result["checkpoint_points"] == 4
    assert result["checkpoint_matched"] == result["checkpoint_checked"] == 2
    assert result["checkpoint_matched_with_dragon"] == 1
    assert result["reducer_map_prefixes_reaching_600"] == 1

    # Corrupt the accumulated prefix only. Reading the same full twice would pass this.
    class LostDragon(GridStateReducer):
        def snapshot(self):
            value = super().snapshot()
            value["observed_state"]["games"][0]["teams"][0]["objectives"] = [TOWER]
            return value

    result = audit_stream(stream, LostDragon(SERIES, COMMIT, PATH), TEAMS)
    assert result["checkpoint_checked"] == 2
    assert result["checkpoint_matched"] == result["checkpoint_mismatched"] == 1


def test_full_event_changing_one_team_skips_only_that_team():
    stream = [staged(1, [event("open", "grid-started-feed", full=True,
                               seriesState=state(0, team("a"), team("b")))]),
              staged(2, [event("capture", full=True, seriesStateDelta=state(600, team("a", DRAGON)),
                               seriesState=state(600, team("a", DRAGON), team("b")))])]
    result = audit_stream(stream, reducer(), TEAMS)
    assert result["checkpoint_skipped_current_objective_change"] == 1
    assert result["checkpoint_checked"] == result["checkpoint_matched"] == 1


def test_rejection_before_cutoff_preserves_atomicity_and_counts_unreachable_points():
    stream = [staged(1, [event("open", "grid-started-feed", full=True,
                               seriesState=state(0, team("a"), team("b"))),
                         event("buy", "player-purchased-item")]),
              staged(2, [event("undo", "player-!purchased-item", revertedEventId="buy")]),
              staged(3, [event("cross", full=True, seriesStateDelta={},
                               seriesState=state(600, team("a"), team("b"))),
                         event("other-undo", "player-!purchased-item", revertedEventId="buy")])]
    result = audit_stream(stream, reducer(), TEAMS)
    assert result["source_map_prefixes_reaching_600"] == result["map_prefixes_lost_at_rejection"] == 1
    assert result["reducer_map_prefixes_reaching_600"] == 0
    assert result["checkpoint_skipped_reducer_rejected"] == 2
    assert result["rejected_PURCHASE_ALREADY_REVERSED"] == result["distinct_undo_ids"] == 1


def test_checkpoint_distinguishes_registered_counts_from_optional_full_only_metadata():
    objective = dict(DRAGON, completions=[{"clock": 400}])
    stream = [staged(1, [event("open", "grid-started-feed", full=True,
                               seriesState=state(400, team("a", objective), team("b")))]),
              staged(2, [event("check", full=True, seriesStateDelta={},
                               seriesState=state(600, team("a", dict(objective, observed=True)), team("b")))])]
    result = audit_stream(stream, reducer(), TEAMS)
    assert result["checkpoint_matched"] == result["checkpoint_checked"] == 2
    assert result["complete_row_matched"] == 1
    assert result["complete_row_different"] == 1
    assert result["full_only_additional_fields"] == 1
