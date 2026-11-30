"""Fictional source-state and replay-contract cases; no official GRID records."""
from __future__ import annotations

import hashlib
import json

import pytest

from rift_oracle.adapters.grid.envelopes import StagedEnvelope, freeze_json
from rift_oracle.adapters.grid.reconstruct import (
    GridStateReducer, ReconstructionError, ReconstructionLimits, reconstruct_archive,
)

COMMIT = "b" * 40
PATH = "lol/fictional.jsonl.zst"
SERIES = "fictional-series"


def event(identifier, kind="player-updated-state", *, full=False, **fields):
    return {"id": identifier, "type": kind, "includesFullState": full, **fields}


def staged(n, events, *, eid=None, occurred=None, imported="2030-01-01T00:00:00Z", **extra):
    payload = {"id": eid or f"envelope-{n}", "seriesId": SERIES,
               "sequenceNumber": n, "occurredAt": occurred or "2030-01-01T00:00:00Z",
               "events": events, **extra}
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return StagedEnvelope(COMMIT, PATH, n, "sha256:" + hashlib.sha256(encoded).hexdigest(),
                          imported, freeze_json(payload))


def initial(*, money=100, inventory=None, clock=-8):
    player = {"id": "fictional-player", "money": money}
    if inventory is not None:
        player["inventory"] = inventory
    return {"valid": True, "finished": False, "games": [
        {"id": "fictional-map", "started": False, "finished": False,
         "clock": {"currentSeconds": clock},
         "teams": [{"id": "fictional-team", "players": [player]}]}]}


def boot(reducer=None):
    reducer = reducer or GridStateReducer(SERIES, COMMIT, PATH)
    reducer.apply(staged(1, [event("start", "grid-started-feed", full=True,
                                   seriesState=initial(inventory=[{"item": "fictional-1"}]))]))
    return reducer


def observed_player(snapshot):
    return snapshot["observed_state"]["games"][0]["teams"][0]["players"][0]


def assert_reject(code, method):
    with pytest.raises(ReconstructionError) as err:
        method()
    assert err.value.code == code
    assert "fictional-" not in str(err.value)


def test_partial_omission_preserves_inventory_and_explicit_empty_replaces_it():
    r = boot()
    r.apply(staged(2, [event("partial", seriesState={"games": [
        {"id": "fictional-map", "clock": {"currentSeconds": 3}, "teams": [
            {"id": "fictional-team", "players": [
                {"id": "fictional-player", "money": 40, "position": None}]}]}]})]))
    p = observed_player(r.snapshot())
    assert p["inventory"] == [{"item": "fictional-1"}]
    assert p["money"] == 40 and "position" in p and p["position"] is None
    r.apply(staged(3, [event("clear", seriesState={"games": [
        {"id": "fictional-map", "teams": [{"id": "fictional-team",
            "players": [{"id": "fictional-player", "inventory": []}]}]}]})]))
    assert observed_player(r.snapshot())["inventory"] == []


def test_full_state_replaces_previous_state_and_preserves_input_immutability():
    first = staged(1, [event("start", "grid-started-feed", full=True,
                             seriesState=initial(inventory=["fictional-old"]))])
    r = GridStateReducer(SERIES, COMMIT, PATH)
    r.apply(first)
    earlier = r.snapshot()
    r.apply(staged(2, [event("full-2", full=True, seriesState=initial(money=77))]))
    assert "inventory" not in observed_player(r.snapshot())
    assert observed_player(earlier)["inventory"] == ["fictional-old"]
    assert first.data["events"][0]["seriesState"]["games"][0]["teams"][0]["players"][0]["inventory"] == ("fictional-old",)


def test_purchase_reversal_updates_evidence_ledger_not_inferred_inventory():
    r = boot()
    r.apply(staged(2, [event("p1", "player-purchased-item")]))
    r.apply(staged(3, [event("undo1", "player-!purchased-item", revertedEventId="p1")]))
    s = r.snapshot()
    assert s["purchase_ledger"] == [{"purchase_event_id": "p1", "reversed": True,
                                     "reversal_event_id": "undo1"}]
    assert observed_player(s)["inventory"] == [{"item": "fictional-1"}]
    assert s["historical_received_at"] is None and s["team_visibility"] == "UNVERIFIED"
    assert s["availability_basis"] == "VIRTUAL_FILE_ORDER"
    assert s["gameplay_admission"] == s["outcome_admission"] == "NOT_ADMITTED"


def test_double_reversal_and_cross_segment_reversal_rejected_atomically():
    r = boot()
    r.apply(staged(2, [event("p1", "player-purchased-item")]))
    before = r.snapshot()["semantic_hash"]
    assert_reject("PURCHASE_ALREADY_REVERSED", lambda: r.apply(staged(3, [
        event("u1", "player-!purchased-item", revertedEventId="p1"),
        event("u2", "player-!purchased-item", revertedEventId="p1")])) )
    assert r.snapshot()["semantic_hash"] == before
    assert r.snapshot()["purchase_ledger"][0]["reversed"] is False
    r.apply(staged(3, [event("restart", "grid-started-feed", full=True,
                            seriesState=initial(money=1))]))
    assert_reject("PURCHASE_TARGET_NOT_IN_SEGMENT", lambda: r.apply(staged(4, [
        event("u3", "player-!purchased-item", revertedEventId="p1")])) )
    assert r.snapshot(1)["purchase_ledger"][0]["reversed"] is False


def test_restart_isolates_invalid_fragment_and_keeps_previous_segment():
    r = boot()
    r.apply(staged(2, [event("finish", "grid-ended-feed", seriesState={
        "valid": True, "finished": True, "games": [{"id": "fictional-map",
            "finished": True, "teams": [{"id": "fictional-team", "won": True}]}]})]))
    valid = r.snapshot()
    r.apply(staged(3, [event("restart", "grid-started-feed", full=True,
                             seriesState={"valid": False, "games": [
                                 {"id": "invalid-fragment", "started": False}]}),
                         event("end", "grid-ended-feed")]))
    assert len(r.segments()) == 2
    assert r.snapshot()["observed_state"]["valid"] is False
    assert r.snapshot()["observed_state"]["games"][0]["id"] == "invalid-fragment"
    assert r.snapshot(1)["semantic_hash"] == valid["semantic_hash"]
    assert r.snapshot(1)["observed_state"]["games"][0]["finished"] is True
    assert r.snapshot(1)["outcome_admission"] == "NOT_ADMITTED"


def test_file_order_prefix_invariance_despite_event_timestamps_and_import_time():
    first = staged(1, [event("start", "grid-started-feed", full=True,
                              seriesState=initial())], occurred="2040-01-01T00:00:00Z")
    second = staged(2, [event("update", seriesState={"games": [
        {"id": "fictional-map", "started": True} ]})], occurred="2020-01-01T00:00:00Z")
    short = GridStateReducer(SERIES, COMMIT, PATH)
    full = GridStateReducer(SERIES, COMMIT, PATH)
    short.apply(first)
    same_bytes_later_import = StagedEnvelope(COMMIT, PATH, 1, first.raw_sha256,
                                              "2050-01-01T00:00:00Z", first.data)
    full.apply(same_bytes_later_import)
    assert short.snapshot()["semantic_hash"] == full.snapshot()["semantic_hash"]
    full.apply(second)
    assert short.snapshot()["game_phases"][0]["phase"] == "PREGAME_CLOCK_OBSERVED"
    assert full.snapshot()["game_phases"][0]["phase"] == "PHASE_CONFLICT"


def test_duplicate_envelope_and_event_id_are_idempotent_and_conflicts_rejected():
    r = boot()
    r.apply(staged(2, [event("p1", "player-purchased-item")]))
    before = r.snapshot()["semantic_hash"]
    repeated = staged(3, [event("p1", "player-purchased-item")])
    r.apply(repeated)
    assert r.snapshot()["semantic_hash"] == before
    assert r.snapshot()["duplicate_events_n"] == 1
    # Same envelope ID+content fingerprint on another line is safely ignored.
    d = staged(4, [event("noop")], eid="repeated")
    r.apply(d)
    # Same byte-identical original record retransmitted at another source line.
    d2 = StagedEnvelope(COMMIT, PATH, 5, d.raw_sha256, d.imported_at, d.data)
    s = r.snapshot()["semantic_hash"]
    r.apply(d2)
    assert r.snapshot()["semantic_hash"] == s
    assert_reject("EVENT_ID_CONFLICT", lambda: r.apply(staged(6, [
        event("p1", "player-purchased-item", extra="fictional-conflict")])) )
    assert r.snapshot()["semantic_hash"] == s


def test_malformed_partial_id_boolean_string_and_failing_envelope_are_rejected():
    r = boot()
    h = r.snapshot()["semantic_hash"]
    assert_reject("UNKEYED_STATE_ENTITY", lambda: r.apply(staged(2, [
        event("bad", seriesState={"games": [{"clock": {"currentSeconds": 0}}]})])) )
    assert r.snapshot()["semantic_hash"] == h
    assert_reject("INVALID_FULL_STATE_FLAG", lambda: r.apply(staged(2, [
        {"id": "bad2", "type": "player-updated-state", "includesFullState": "true",
         "seriesState": initial()}])) )
    assert r.snapshot()["semantic_hash"] == h
    r.apply(staged(2, [event("good", seriesState={"games": [
        {"id": "fictional-map", "clock": {"currentSeconds": 0}}]})]))
    assert r.snapshot()["game_phases"][0]["phase"] == "DRAFT_OR_PREGAME_UNRESOLVED"


def test_outcome_is_never_disclosed_by_metadata_or_early_cursor():
    r = boot()
    early = r.snapshot()
    assert "won" not in early["observed_state"]["games"][0]["teams"][0]
    r.apply(staged(2, [event("end", "grid-ended-feed", seriesState={"games": [
        {"id": "fictional-map", "started": True, "finished": True,
         "teams": [{"id": "fictional-team", "won": True}]}]})]))
    assert "won" not in early["observed_state"]["games"][0]["teams"][0]
    assert r.snapshot()["game_phases"][0]["phase"] == "FINISHED_OBSERVED"
    assert r.snapshot()["outcome_admission"] == "NOT_ADMITTED"


def test_bounds_and_invalid_ids():
    r = GridStateReducer(SERIES, COMMIT, PATH, ReconstructionLimits(max_events_per_segment=1))
    assert_reject("EVENT_LIMIT", lambda: r.apply(staged(1, [
        event("start", "grid-started-feed", full=True, seriesState=initial()), event("extra")])))
    assert_reject("NO_FEED_SEGMENT", r.snapshot)
    r = GridStateReducer(SERIES, COMMIT, PATH)
    assert_reject("FEED_START_REQUIRED", lambda: r.apply(staged(1, [event("update")])))


def test_reader_exhaustion_marks_file_complete_only_when_reader_certifies_it():
    class Reader:
        source_commit = COMMIT
        source_path = PATH
        def __init__(self, complete):
            self.stats = type("Stats", (), {"completed": complete})()
        def iter_envelopes(self):
            yield staged(1, [event("start", "grid-started-feed")])
    r = reconstruct_archive(Reader(True), SERIES)
    assert r.snapshot()["source_file_completed"] is True
    assert_reject("SOURCE_FILE_INCOMPLETE", lambda: reconstruct_archive(Reader(False), SERIES))


def test_draft_observation_is_not_tournament_legality_or_assigned_map_phase():
    r = boot()
    r.apply(staged(2, [event("pick", "team-picked-character"),
                       event("ban", "team-banned-character")]))
    s = r.snapshot()
    assert s["draft_events_n"] == 2
    assert s["gameplay_admission"] == "NOT_ADMITTED"
    assert s["game_phases"][0]["phase"] == "PREGAME_CLOCK_OBSERVED"


def test_unknown_reversal_type_does_not_mutate_purchase_ledger():
    r = boot()
    r.apply(staged(2, [event("unknown-reversal", "team-!fictional-objective",
                             revertedEventId="fictional-referenced")]))
    s = r.snapshot()
    assert s["purchase_ledger"] == []
    assert "UNSUPPORTED_REVERSAL_SEMANTICS" in s["warnings"]


def test_sequence_decrease_only_warns_and_does_not_invent_missing_events():
    r = boot()
    r.apply(staged(2, [event("seq-high")], sequenceNumber=20))
    r.apply(staged(3, [event("seq-low")], sequenceNumber=1))
    s = r.snapshot()
    assert "SEQUENCE_DECREASE_WITHIN_SEGMENT" in s["warnings"]
    assert s["accepted_events_n"] == 3
    assert s["gameplay_admission"] == "NOT_ADMITTED"


def test_restarted_segment_without_end_is_flagged_without_merging_states():
    r = boot()
    r.apply(staged(2, [event("new-segment", "grid-started-feed", full=True,
                             seriesState={"valid": False, "games": [{"id": "fictional-next"}]})]))
    assert len(r.segments()) == 2
    assert r.snapshot(1)["warnings"] == ["FEED_RESTART_BEFORE_END"]
    assert r.snapshot(1)["last_processed_line"] == 1
    assert r.snapshot(2)["observed_state"]["games"][0]["id"] == "fictional-next"
    assert r.snapshot(1)["observed_state"]["games"][0]["id"] == "fictional-map"


def test_event_after_feed_end_requires_new_started_feed():
    r = boot()
    r.apply(staged(2, [event("end", "grid-ended-feed")]))
    before = r.snapshot()["semantic_hash"]
    assert_reject("EVENT_AFTER_FEED_END", lambda: r.apply(staged(3, [event("late")])) )
    assert r.snapshot()["semantic_hash"] == before
    r.apply(staged(3, [event("second-start", "grid-started-feed")]))
    assert len(r.segments()) == 2


def test_source_and_series_identity_are_bound_and_lines_are_monotone():
    r = boot()
    candidate = staged(2, [event("other")])
    bad_source = StagedEnvelope("c" * 40, PATH, 2, candidate.raw_sha256,
                                candidate.imported_at, candidate.data)
    assert_reject("SOURCE_IDENTITY_MISMATCH", lambda: r.apply(bad_source))
    assert_reject("OUT_OF_ORDER_SOURCE_LINE", lambda: r.apply(staged(1, [event("duplicate-line")])) )
    wrong_series = staged(2, [event("mismatch")], seriesId="other-series")
    assert_reject("SERIES_ID_MISMATCH", lambda: r.apply(wrong_series))
    r.apply(candidate)
    assert r.snapshot()["last_processed_line"] == 2


def test_conflicting_envelope_id_or_event_id_does_not_change_prior_state():
    r = boot()
    existing = staged(2, [event("same")], eid="same-envelope")
    r.apply(existing)
    h = r.snapshot()["semantic_hash"]
    assert_reject("ENVELOPE_ID_CONFLICT", lambda: r.apply(staged(3,
        [event("different")], eid="same-envelope")))
    assert_reject("EVENT_ID_CONFLICT", lambda: r.apply(staged(3,
        [event("same", money=30)])))
    assert r.snapshot()["semantic_hash"] == h


def test_rejects_duplicate_keyed_entities_full_and_partial():
    duplicate = initial()
    duplicate["games"].append(duplicate["games"][0])
    r = GridStateReducer(SERIES, COMMIT, PATH)
    assert_reject("DUPLICATE_STATE_ENTITY", lambda: r.apply(staged(1, [
        event("start", "grid-started-feed", full=True, seriesState=duplicate)])))
    assert_reject("NO_FEED_SEGMENT", r.snapshot)
    r = boot()
    assert_reject("DUPLICATE_STATE_ENTITY", lambda: r.apply(staged(2, [
        event("patch", seriesState={"games": [{"id": "fictional-map"},
                                                {"id": "fictional-map"}]})])))


def test_explicit_null_and_nested_array_update_not_confused_with_omissions():
    r = boot()
    r.apply(staged(2, [event("null-array", seriesState={"games": [{
        "id": "fictional-map", "teams": [{"id": "fictional-team", "players": [{
            "id": "fictional-player", "inventory": None, "roles": []}]}]}]})]))
    p = observed_player(r.snapshot())
    assert p["inventory"] is None and p["roles"] == []
    r.apply(staged(3, [event("missing", seriesState={"games": [
        {"id": "fictional-map", "teams": [{"id": "fictional-team", "players": [
            {"id": "fictional-player", "money": 0}]}]}]})]))
    assert observed_player(r.snapshot())["inventory"] is None


def test_state_size_and_segment_limits_reject_atomically():
    limits = ReconstructionLimits(max_state_bytes=120)
    r = GridStateReducer(SERIES, COMMIT, PATH, limits)
    assert_reject("STATE_SIZE_LIMIT", lambda: r.apply(staged(1, [
        event("start", "grid-started-feed", full=True, seriesState=initial())])))
    assert_reject("NO_FEED_SEGMENT", r.snapshot)
    r = GridStateReducer(SERIES, COMMIT, PATH, ReconstructionLimits(max_segments=1))
    boot(r)
    h = r.snapshot()["semantic_hash"]
    assert_reject("SEGMENT_LIMIT", lambda: r.apply(staged(2, [
        event("second-start", "grid-started-feed")])) )
    assert r.snapshot()["semantic_hash"] == h


def test_conflicting_game_phase_is_explicit_not_laundered_into_finished_label():
    r = boot()
    r.apply(staged(2, [event("contradiction", seriesState={"games": [
        {"id": "fictional-map", "finished": True, "started": False} ]})]))
    assert r.snapshot()["game_phases"][0]["phase"] == "PHASE_CONFLICT"
