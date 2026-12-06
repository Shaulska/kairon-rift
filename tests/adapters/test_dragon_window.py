"""Fictional sources exercise direct team/map dragon evidence and file-order cutoffs."""
import pytest

from rift_oracle.adapters.grid.dragon_window import DragonWindow


def event(second, teams=(), *, capture=None, full=False, kind="grid-updated-state", event_id="event", undo=None):
    state = {"id": "game", "clock": {"currentSeconds": second}, "teams": list(teams)}
    record = {"id": event_id, "type": kind, "seriesState": {"valid": True, "games": [state]},
              "includesFullState": full}
    if capture is not None:
        record.update(type="player-completed-slayDragon", actor={"state": {"teamId": capture}})
    if undo is not None:
        record.update(type="player-!completed-slayDragon", revertedEventId=undo)
    return record


def team(identity, *objectives):
    return {"id": identity, "objectives": list(objectives)}


def count(n, kind="slayDragon"):
    return {"id": kind, "type": kind, "completionCount": n}


def observation(records):
    window = DragonWindow("game", ("a", "b"))
    for cursor, record in enumerate(records, 1):
        window.observe(record, cursor)
    return window


def clocks():
    return [event(n) for n in range(300, 601, 30)]


def full(second, *teams):
    return event(second, teams or [team("a"), team("b")], full=True)


def test_witness_receipt_is_separate_from_cutoff_and_reconstructed_in_order():
    earlier = clocks()
    later = earlier + [full(619)]
    for prefix, expected in [(earlier, "UNKNOWN"), (later, "NO"), (earlier, "UNKNOWN"), (later, "NO")]:
        result = observation(prefix).result("a")
        assert result.label == expected
        if expected == "NO":
            assert (result.outcome_seconds, result.available_line, result.witness_seconds) == (600, len(later), 619)


def test_same_team_event_and_counter_at_600_are_one_positive_and_no_indirect_negative():
    records = [*clocks(), event(600, [team("a", count(1), count(1, "slayInfernalDrake"))], capture="a")]
    window = observation(records)
    assert window.result("a").label == "YES"
    assert window.result("a").available_line == len(records)
    assert window.result("b").label == "UNKNOWN"


@pytest.mark.parametrize(("total", "second_type", "expected"), [
    (1, "slayOceanDrake", ("UNKNOWN", "DRAGON_COUNTER_CONFLICT")),
    (1, "slayElderDragon", ("UNKNOWN", "DRAGON_COUNTER_CONFLICT")),
    (2, "slayElderDragon", ("YES", "TYPED_CUMULATIVE_COUNT")),
    (3, "slayOceanDrake", ("YES", "TYPED_CUMULATIVE_COUNT")),
])
def test_reported_dragon_total_covers_all_observed_subtypes(total, second_type, expected):
    counters = [count(total), count(1, "slayInfernalDrake"), count(1, second_type)]
    window = observation([event(595, [team("a", *counters)])])
    result = window.result("a")
    assert (result.label, result.reason) == expected
    assert window.result("b").reason == "CUTOFF_NOT_REACHED"


def test_new_total_must_cover_previously_observed_cumulative_subtypes():
    earlier = event(500, [team("a", count(1, "slayInfernalDrake"))])
    later = event(550, [team("a", count(1, "slayOceanDrake"), count(1))])
    assert observation([earlier, later]).result("a").reason == "DRAGON_COUNTER_CONFLICT"

    old_total = event(500, [team("a", count(1), count(1, "slayInfernalDrake"))])
    new_capture = event(550, [team("a", count(1, "slayOceanDrake"))])
    assert observation([old_total, new_capture]).result("a").label == "YES"


@pytest.mark.parametrize("seconds", [600, 660, 760, 1200])
def test_first_full_direct_absence_has_no_fixed_upper_clock(seconds):
    records = [*clocks(), full(seconds)]
    assert observation(records).result("a").label == "NO"


@pytest.mark.parametrize(("suffix", "reason"), [
    ([event(615, [team("a")])], "NO_AUTHORITATIVE_WITNESS"),
    ([full(612, {"id": "a"}, team("b"))], "NO_AUTHORITATIVE_WITNESS"),
    ([full(612, team("a", count(True)), team("b"))], "INVALID_DRAGON_COUNTER"),
    ([event(606, capture="a"), full(616)], "POST_CUTOFF_CAPTURE_BEFORE_WITNESS"),
    ([event(605, capture="a"), full(605)], "POST_CUTOFF_CAPTURE_BEFORE_WITNESS"),
    ([event(599)], "RELEVANT_CLOCK_ROLLBACK"),
    ([event(None, capture="a"), full(619)], "DRAGON_TIME_UNKNOWN"),
    ([event(600, capture="neither"), full(619)], "DRAGON_ATTRIBUTION_UNKNOWN"),
])
def test_uncertain_and_partial_evidence_withholds_direct_absence(suffix, reason):
    result = observation([*clocks(), *suffix]).result("a")
    assert (result.label, result.reason) == ("UNKNOWN", reason)


def test_exact_gap_limit_and_missing_window_boundaries():
    assert observation([*clocks(), full(610)]).result("a").label == "NO"
    for points in (range(331, 601, 30), [*range(300, 541, 30), 571, 600], range(300, 569, 30)):
        result = observation([*(event(n) for n in points), full(650)]).result("a")
        assert (result.label, result.reason) == ("UNKNOWN", "OBSERVATION_GAP")
    assert observation([event(300), event(598)]).result("a").reason == "CUTOFF_NOT_REACHED"


def test_late_rollback_keeps_both_labels_but_crossing_and_targeted_undo_withdraw_them():
    witness = [*clocks()[:-1], event(600, [team("a", count(1))], capture="a", event_id="take"),
               full(615, team("a", count(1)), team("b"))]
    late = witness + [event(950), event(920)]
    assert [observation(late).result(t).label for t in ("a", "b")] == ["YES", "NO"]
    assert [observation(late + [event(599)]).result(t).label for t in ("a", "b")] == ["UNKNOWN", "UNKNOWN"]
    assert observation(late + [event(951, undo="take")]).result("a").reason == "DRAGON_REVERSAL"


def test_equal_clock_events_use_physical_order_and_run_without_prior_segment():
    witness = [*clocks(), full(600), event(600, capture="a")]
    assert observation(witness).result("a").label == "YES"
    assert observation(witness).result("b").label == "NO"
    assert observation([event(4)]).result("a").label == "UNKNOWN"


def test_full_counter_contradicting_prior_capture_withholds_positive():
    events = [*clocks()[:-1], event(600, capture="a"), full(619)]
    assert observation(events).result("a").reason == "DRAGON_COUNTER_CONFLICT"


def test_typed_evidence_is_bound_to_map_participant_and_positive_integer_counter():
    assert observation([event(420, [team("a", count(1, "slayOceanDrake"))])]).result("a").label == "YES"
    foreign = event(420, capture="a")
    foreign["seriesState"]["games"][0]["id"] = "another"
    assert observation([foreign]).result("a").label == "UNKNOWN"
    assert observation([event(420, [team("a", count(0), count(1, "killTower"))])]).result("a").label == "UNKNOWN"


@pytest.mark.parametrize("points", [
    [301, *range(327, 600, 28), 600],
    [280, 311, *range(340, 591, 25), 600],
    [300, *range(330, 600, 30), 595, 626],
])
def test_actual_source_observations_bracket_both_edges_within_adjacent_gap(points):
    result = observation([*(event(n) for n in points), full(648)]).result("a")
    assert (result.label, result.reason) == ("UNKNOWN", "OBSERVATION_GAP")


@pytest.mark.parametrize("suffix", [
    [event(810, [team("b", count(1))])],
    [event(614, capture="b"), full(620, {"id": "a"}, team("b", count(1)))],
])
def test_capture_does_not_explain_absence_of_an_eligible_full_witness(suffix):
    assert observation([*clocks(), *suffix]).result("a").reason == "NO_AUTHORITATIVE_WITNESS"


def test_first_seen_late_counter_cannot_date_the_capture_for_a_zero_witness():
    records = [*clocks(), full(615, team("a"), team("b", count(1)))]
    assert observation(records).result("a").label == "NO"
    assert observation(records).result("b").reason == "DRAGON_COUNT_TIMING_UNRESOLVED"


def test_a_clock_returning_to_the_witness_window_cannot_first_establish_a_negative():
    records = [*clocks(), event(850), full(630)]
    assert observation(records).result("a").label == "UNKNOWN"
    assert observation([*clocks(), full(612), event(850), full(630)]).result("a").label == "NO"


def test_undated_capture_after_cutoff_clock_leaves_witness_order_uncertain_for_both():
    window = observation([*clocks(), event(None, capture="a"), full(617, team("a", count(1)), team("b"))])
    assert [window.result(t).label for t in ("a", "b")] == ["UNKNOWN", "UNKNOWN"]


def test_archive_scanner_delivers_linked_reversal_without_map_payload(tmp_path, monkeypatch):
    import hashlib
    import json
    import zstandard
    from scripts import stage01_dragon_remediation as study

    for subdir in ("lol", "series", "integrity"):
        (tmp_path / subdir).mkdir()
    monkeypatch.setattr(study.src, "PREFLIGHT", tmp_path)
    monkeypatch.setattr(study.src, "SOURCE", tmp_path)
    source = "lol/events_fixture_grid.jsonl.zst"
    date = "2025-01-01T00:00:00Z"
    events = [{"id": "open", "type": "grid-started-feed"}, event(420, capture="a", event_id="capture"),
              {"id": "reversal", "type": "player-!completed-slayDragon", "revertedEventId": "capture"}]
    data = json.dumps({"id": "packet", "seriesId": "fixture", "occurredAt": date, "events": events}).encode()
    compressed = zstandard.ZstdCompressor().compress(data)
    (tmp_path / source).write_bytes(compressed)
    digest = hashlib.sha256(compressed).hexdigest()
    (tmp_path / "integrity/fixture.json").write_text(json.dumps({"sha256": digest}))
    (tmp_path / "series/fixture.json").write_text(json.dumps({
        "source_path": source, "source_commit": study.src.COMMIT, "sha256": digest,
        "reader": {"compressed_sha256": "sha256:" + digest}, "status": "COMPLETE",
        "sessions": [{"ordinal": 1, "status": "VALID_ENDED"}]}))
    game = {"session": "1", "game_id": "game", "game_number": "1", "session_valid": "true",
            "team1_id": "a", "team1_side": "blue", "team2_id": "b", "team2_side": "red"}
    schedule = {"file": source, "scheduled_start": date, "event": "fixture"}
    rows = study.scan(("fixture", schedule, [game], {(1, "game"): {"teams": ["a", "b"], "game_number": 1}}))
    assert (rows[0]["label"], rows[0]["reason"]) == ("UNKNOWN", "DRAGON_REVERSAL")


@pytest.mark.parametrize("intervening", [event(710, capture="b"), event(700, [team("b", count(1))])])
def test_first_full_zero_is_team_specific(intervening):
    records = [*clocks(), intervening, full(760, team("a"), team("b", count(1)))]
    a = observation(records).result("a")
    assert (a.label, a.outcome_seconds, a.witness_seconds, a.available_line) == ("NO", 600, 760, len(records))
    assert observation(records).result("b").label == "UNKNOWN"


def test_first_full_is_final_opportunity_and_rollback_before_it_blocks_zero():
    assert observation([*clocks(), full(730, {"id": "a"}, team("b")), full(800)]).result("a").label == "UNKNOWN"
    assert observation([*clocks(), event(780), full(760)]).result("a").reason == "WITNESS_CLOCK_ROLLBACK"
    assert observation([*clocks(), full(740), event(780), event(760)]).result("a").label == "NO"


@pytest.mark.parametrize("intervening", [event(720, capture="unknown"), event(None, capture="b")])
def test_ambiguous_capture_blocks_both_sides_before_late_witness(intervening):
    w = observation([*clocks(), intervening, full(760)])
    assert [w.result(t).label for t in ("a", "b")] == ["UNKNOWN", "UNKNOWN"]


def test_unlinked_dragon_reversal_before_witness_blocks_affected_team():
    undo = event(740, undo="not-in-capture-history")
    undo["actor"] = {"state": {"teamId": "b"}}
    w = observation([*clocks(), undo, full(760)])
    assert (w.result("a").label, w.result("b").reason) == ("NO", "DRAGON_REVERSAL")


def test_implicit_full_zero_conflicts_with_previous_post_cutoff_positive_count():
    w = observation([*clocks(), full(760), event(800, [team("b", count(1))]), full(850)])
    assert (w.result("a").label, w.result("b").reason) == ("NO", "DRAGON_COUNTER_CONFLICT")


def test_mapless_linked_reversal_keeps_post_cutoff_capture_attribution():
    w = observation([*clocks(), full(760), event(800, capture="b", event_id="post"),
                     {"type": "player-!completed-slayDragon", "revertedEventId": "post"}])
    assert (w.result("a").label, w.result("b").reason) == ("NO", "DRAGON_REVERSAL")
