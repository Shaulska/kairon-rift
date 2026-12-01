"""Fictional prefix oracles. No rows, identities or values from the external feeds."""
from __future__ import annotations

import hashlib
import json

import pytest

from rift_oracle.adapters.grid.envelopes import StagedEnvelope, freeze_json
from rift_oracle.adapters.grid.reconstruct import GridStateReducer


def envelope(line, *events):
    record = {"id": f"delivery-{line}", "seriesId": "fiction", "sequenceNumber": line,
              "events": list(events)}
    digest = hashlib.sha256(json.dumps(record).encode()).hexdigest()
    return StagedEnvelope("revision", "fictional.stream", line, "sha256:" + digest,
                          "2030-01-01T00:00:00Z", freeze_json(record))


def event(identifier, kind, full=False, state=None, **fields):
    result = {"id": identifier, "type": kind, "includesFullState": full, **fields}
    if state is not None:
        result["seriesState"] = {"id": "fiction", **state}
    return result


def scenario():
    return [
        envelope(1, event("start-A", "grid-started-feed", True)),
        envelope(2, event("buy", "player-purchased-item", state={"games": [
            {"id": "map", "teams": [{"id": "side", "players": [
                {"id": "person", "money": 12, "inventory": {"slots": ["paper", "ink"]}},
                {"id": "other", "money": None}]}]}]})),
        envelope(3, event("refund", "player-!purchased-item", revertedEventId="buy",
                          state={"games": [{"id": "map", "teams": [{"id": "side",
                              "players": [{"id": "person", "inventory": {"slots": []}}]}]}]})),
        envelope(4, event("full", "observed", True,
                          {"valid": False, "games": [{"id": 2, "clock": {"currentSeconds": -1}}]}),
                 event("end-A", "grid-ended-feed", True)),
        envelope(5, event("start-B", "grid-started-feed", True)),
        envelope(6, event("next", "observed", state={"valid": True})),
    ]


def test_reference_has_hand_specified_observations_at_each_cutoff():
    from scripts.check_grid_prefixes import PrefixReference

    reference = PrefixReference()
    events = scenario()
    for delivery in events[:3]:
        reference.observe(delivery)

    # These complete expected cells are written from the story, without a reducer or projection.
    side = ("games", "map", "teams", "side")
    person = (*side, "players", "person")
    other = (*side, "players", "other")
    expected = {("games", "map"): True, side: True, person: True, other: True,
                (*person, "money"): 12, (*person, "inventory"): {"slots": []},
                (*other, "money"): None}
    first = reference.segments[0]
    assert first.cells == expected
    assert first.purchases == {"buy": "refund"}
    assert first.first_full_ordinal is None
    reference.observe(events[3])
    assert first.cells == {("valid",): False, ("games", 2): True,
                           ("games", 2, "clock", "currentSeconds"): -1}
    assert first.first_full_ordinal == 4 and first.ended
    reference.observe(events[4])
    second = reference.segments[1]
    assert second.cells == {} and second.purchases == {}
    assert second.first_full_ordinal is None and not second.ended
    reference.observe(events[5])
    assert second.cells == {("valid",): True}
    assert first.cells[("valid",)] is False and first.purchases == {"buy": "refund"}


def test_all_fictional_prefixes_including_frozen_history():
    from scripts.check_grid_prefixes import check_prefixes

    reducer = GridStateReducer("fiction", "revision", "fictional.stream")
    report = check_prefixes(scenario(), reducer)
    assert report == {"prefixes": 6, "segments": 2, "full_updates": 1, "partial_updates": 3,
                      "inventory_observations": 2, "reversals": 1, "frozen_segment_checks": 2}
    assert "person" not in json.dumps(report)


@pytest.mark.parametrize(("fault", "code"), [
    ("transient_state", "PREFIX_STATE_MISMATCH"),
    ("missing_ledger_entry", "PREFIX_PURCHASE_MISMATCH"),
    ("invented_full_baseline", "PREFIX_BOUNDARY_MISMATCH"),
    ("wrong_first_full_ordinal", "PREFIX_BOUNDARY_MISMATCH"),
    ("frozen_hash", "FROZEN_SEGMENT_CHANGED"),
    ("frozen_unprojected_field", "FROZEN_SEGMENT_CHANGED"),
])
def test_transient_and_frozen_snapshot_corruption_is_detected(fault, code):
    from scripts.check_grid_prefixes import check_prefixes, VerificationError

    class FaultyReducer(GridStateReducer):
        def apply(self, delivery):
            self.physical_line = delivery.line_number
            super().apply(delivery)

        def snapshot(self, ordinal=None):
            snap = super().snapshot(ordinal)
            if self.physical_line == 2:
                if fault == "transient_state":
                    snap["observed_state"]["games"][0]["teams"][0]["players"][0]["money"] = 99
                if fault == "missing_ledger_entry":
                    snap["purchase_ledger"] = []
                if fault == "invented_full_baseline":
                    snap["has_observed_full_state"] = True
            if self.physical_line == 4 and fault == "wrong_first_full_ordinal":
                snap["first_full_state_event_ordinal"] = 5
            if self.physical_line >= 5 and ordinal == 1:
                if fault == "frozen_hash":
                    snap["semantic_hash"] = "bad"
                if fault == "frozen_unprojected_field":
                    snap["observed_state"]["unprojected_fictional_field"] = "changed"
            return snap

    with pytest.raises(VerificationError) as err:
        check_prefixes(scenario(), FaultyReducer("fiction", "revision", "fictional.stream"))
    assert str(err.value) == code


def test_reference_rejects_unsupported_identity_reuse_and_unknown_reversal():
    from scripts.check_grid_prefixes import PrefixReference, VerificationError

    reference = PrefixReference()
    start = event("start", "grid-started-feed")
    reference.observe(envelope(1, start))
    with pytest.raises(VerificationError, match="^REFERENCE_ID_REUSE$"):
        reference.observe(envelope(2, start))
    with pytest.raises(VerificationError, match="^REFERENCE_REVERSAL_TARGET$"):
        reference.observe(envelope(3, event("undo", "player-!purchased-item",
                                            revertedEventId="invented")))


def fictional_selection(tmp_path):
    from scripts.check_grid_reconstruction import SOURCE_REPO
    import zstandard

    root = tmp_path / "project"
    (root / "data_sources").mkdir(parents=True)
    external = tmp_path / "external"
    (external / "lol").mkdir(parents=True)
    files = []

    def save(path, data):
        (external / path).write_bytes(data)
        files.append({"path": path, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})

    save("LICENSE.md", b"fictional license")
    selected = ["101", "202", "303"]
    for series in selected:
        record = envelope(1, event("private-fiction", "grid-started-feed", True)).to_dict()
        record["seriesId"] = series
        archive = zstandard.ZstdCompressor().compress(json.dumps(record).encode() + b"\n")
        save(f"lol/events_{series}_grid.jsonl.zst", archive)
    manifest = {"repository": SOURCE_REPO, "source_commit": "b" * 40,
                "files": files, "selection": {"series_ids": selected}}
    (root / "data_sources/grid_starter_sample_v1.json").write_text(json.dumps(manifest))
    return root, external, files


def test_offline_preflights_every_archive_before_first_read(tmp_path, monkeypatch):
    from scripts import check_grid_prefixes as gate

    root, source, files = fictional_selection(tmp_path)
    (source / files[-1]["path"]).write_bytes(b"changed")
    def unexpected(*_):
        pytest.fail("reader constructed before whole-selection preflight")
    monkeypatch.setattr(gate, "GridArchiveReader", unexpected)
    with pytest.raises(gate.VerificationError, match="^SOURCE_SIZE_MISMATCH$"):
        gate.run_offline(source, root)


def test_offline_verifies_spooled_bytes_and_complete_read(tmp_path, monkeypatch):
    from dataclasses import replace
    from scripts import check_grid_prefixes as gate

    root, source, _ = fictional_selection(tmp_path)
    reports = gate.run_offline(source, root)
    assert len(reports) == 3 and all(report["prefixes"] == 1 for report in reports)
    assert "private-fiction" not in json.dumps(reports)

    class UnverifiedReader(gate.GridArchiveReader):
        bad_hash = True
        @property
        def stats(self):
            stats = super().stats
            if self.bad_hash:
                return replace(stats, compressed_sha256="sha256:" + "0" * 64)
            return replace(stats, completed=False)

    monkeypatch.setattr(gate, "GridArchiveReader", UnverifiedReader)
    with monkeypatch.context() as probe:
        def unexpected_apply(*_):
            pytest.fail("unverified spooled bytes reached the reducer")
        probe.setattr(gate.GridStateReducer, "apply", unexpected_apply)
        with pytest.raises(gate.VerificationError, match="^SOURCE_CHANGED_DURING_READ$"):
            gate.run_offline(source, root)
    UnverifiedReader.bad_hash = False
    with pytest.raises(gate.VerificationError, match="^SOURCE_FILE_INCOMPLETE$"):
        gate.run_offline(source, root)


def test_cli_suppresses_unexpected_private_exception_details(monkeypatch, capsys):
    from scripts import check_grid_prefixes as gate

    def fails_privately(*_):
        raise ValueError("secret fictional observation and file path")
    monkeypatch.setattr(gate, "run_offline", fails_privately)
    assert gate.main([]) == 2
    captured = capsys.readouterr()
    assert json.loads(captured.out) == {"status": "FAILED", "error_code": "PREFIX_CHECK_UNAVAILABLE"}
    assert not captured.err


def test_partial_inventory_object_with_omitted_property_exposes_hypothesis_boundary():
    from scripts.check_grid_prefixes import check_prefixes, VerificationError

    def state(inventory):
        return {"games": [{"id": "map", "teams": [{"id": "side", "players": [
            {"id": "person", "inventory": inventory}]}]}]}

    # Local object merging retains notes. The independent whole-observation
    # hypothesis expects ONLY the supplied slots object at the second cutoff.
    stream = [envelope(1, event("open", "grid-started-feed", True,
                                state({"slots": ["pen"], "notes": "fictional"}))),
              envelope(2, event("patch", "observed", state=state({"slots": []})))]
    reducer = GridStateReducer("fiction", "revision", "fictional.stream")
    for delivery in stream:
        reducer.apply(delivery)
    player = reducer.snapshot()["observed_state"]["games"][0]["teams"][0]["players"][0]
    assert player["inventory"] == {"slots": [], "notes": "fictional"}
    with pytest.raises(VerificationError, match="^PREFIX_STATE_MISMATCH$"):
        check_prefixes(stream, GridStateReducer("fiction", "revision", "fictional.stream"))
