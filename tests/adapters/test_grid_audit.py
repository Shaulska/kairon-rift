"""Structural audit behavior using fictional metadata and envelopes only."""
from __future__ import annotations

import csv
import hashlib
import json
import os
from pathlib import Path

import pytest
import zstandard

from rift_oracle.adapters.grid import ReaderLimits, StagedEnvelope
from rift_oracle.adapters.grid.envelopes import freeze_json
from rift_oracle.adapters.grid.audit import (
    AuditError, AuditLimits, EnvelopeProfiler, FieldCoverage, TimestampProfile,
    _team_name_matches, build_audit, inventory_metadata, profile_archive, validate_external_locations,
)
from scripts.audit_grid import main
import scripts.audit_grid as audit_cli


COMMIT = "a" * 40
SERIES = "fictional-series"
SOURCE_PATH = "lol/fictional-events.jsonl.zst"


def staged(data, ordinal=1):
    raw = json.dumps(data, sort_keys=True).encode()
    return StagedEnvelope(COMMIT, SOURCE_PATH, ordinal,
        "sha256:" + hashlib.sha256(raw).hexdigest(), "2030-01-01T00:00:00Z", freeze_json(data))


def envelope(identifier, events, sequence=1, **fields):
    return {"id": identifier, "seriesId": SERIES, "sequenceNumber": sequence,
        "occurredAt": "2020-01-01T00:00:00.123Z", "events": events, **fields}


def event(identifier, kind="player-updated-state", **fields):
    return {"id": identifier, "type": kind, "includesFullState": False,
        "revertedEventId": None, **fields}


def archive(path: Path, records: list[dict | bytes]):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = b"\n".join(item if isinstance(item, bytes) else json.dumps(item).encode() for item in records) + b"\n"
    path.write_bytes(zstandard.ZstdCompressor(write_checksum=True).compress(raw))
    return path


def write_csv(path: Path, headers: list[str], rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


def metadata_source(tmp_path):
    source = tmp_path / "source"
    write_csv(source / "lol/series.csv", ["series_id", "teams", "file", "scheduled_start"], [
        {"series_id": SERIES, "teams": "Fictional versus Fictional", "file": SOURCE_PATH,
         "scheduled_start": "2020-01-01T00:00:00Z"}])
    game_fields = ["title", "series_id", "game_id", "session", "session_valid", "finished", "patch",
        "winner_team_id", "started_at", "team1_id", "team2_id", "game_number"]
    base = {"title": "lol", "series_id": SERIES, "game_id": "fictional-map", "session": "1",
        "session_valid": "True", "finished": "True", "patch": "fictional-patch", "winner_team_id": "fictional-c9",
        "started_at": "2020-01-01T00:00:00Z", "team1_id": "fictional-c9", "team2_id": "fictional-other", "game_number": "1"}
    write_csv(source / "meta/games.csv", game_fields, [base,
        {**base, "session": "2", "session_valid": "False", "finished": "False", "patch": "", "winner_team_id": "", "started_at": ""},
        {**base, "title": "valorant", "game_id": "excluded-map"}])
    roster_fields = ["title", "series_id", "game_id", "session", "player_id", "participation_status"]
    rosters = [{key: base[key] for key in ("title", "series_id", "game_id")} |
        {"session": session, "player_id": f"fictional-player-{number}", "participation_status": "inactive" if session == "2" and number == 10 else "active"}
        for session in ("1", "2") for number in range(11)]
    write_csv(source / "meta/rosters.csv", roster_fields, rosters + [{**rosters[0], "title": "valorant"}])
    write_csv(source / "meta/teams.csv", ["title", "team_id", "name", "other_names"], [
        {"title": "lol", "team_id": "fictional-c9", "name": "Cloud9 Fictional", "other_names": ""},
        {"title": "lol", "team_id": "fictional-alias", "name": "Fictional Alias", "other_names": '["Cloud9 Fictional Alias"]'},
        {"title": "valorant", "team_id": "fictional-excluded", "name": "Cloud9 Fictional", "other_names": ""}])
    for name in ("characters", "players", "tournaments"):
        write_csv(source / f"meta/{name}.csv", ["title", "name"], [{"title": "lol", "name": "fictional"}, {"title": "valorant", "name": "excluded"}])
    archive(source / SOURCE_PATH, [envelope("fictional-envelope-1", [event("fictional-event-1")])])
    return source


def test_field_coverage_has_parent_denominators_not_archive_or_entity_denominators():
    coverage = FieldCoverage(AuditLimits())
    coverage.add({"players": [{"money": 0, "position": None}, {"money": 12}, {}], "dynamic": {"private key": 1}})
    coverage.add({"players": [{"position": {"x": 0}}]})
    report = coverage.report()
    assert report["$.players[].money"] == {"present_n": 2, "null_n": 0,
        "types": {"integer": 2}, "eligible_parent_objects_n": 4, "absent_n": 2,
        "unit": "field occurrences in eligible parent objects"}
    assert report["$.players[].position"]["null_n"] == 1
    assert report["$.players[].position.x"]["eligible_parent_objects_n"] == 1
    assert report["$.dynamic.*"]["absent_n"] is None
    assert "private key" not in json.dumps(report)


@pytest.mark.parametrize(("limit", "data", "code"), [
    ({"max_depth": 1}, {"nested": {"child": {}}}, "PROFILE_DEPTH_LIMIT"),
    ({"max_nodes_per_envelope": 2}, {"one": 1, "two": 2}, "PROFILE_NODE_LIMIT"),
    ({"max_paths": 1}, {"one": 1, "two": 2}, "PROFILE_PATH_LIMIT"),
])
def test_coverage_limit_never_commits_partial_record(limit, data, code):
    coverage = FieldCoverage(AuditLimits(**limit))
    coverage.add({"kept": 1})
    before = coverage.report()
    with pytest.raises(AuditError, match=code):
        coverage.add(data)
    assert coverage.report() == before


def test_timestamp_precision_offsets_and_nulls_are_not_receipt_admission():
    profile = TimestampProfile()
    for value in ("2020-01-01T00:00:00.123456789+01:00", "2020-01-01T00:00:00Z", None,
                  "2020-01-01T00:00:00", "2020-01-01T00:00:60Z", 0):
        profile.add(value)
    result = profile.report()
    assert result["present_n"] == 6 and result["null_n"] == 1
    assert result["valid_rfc3339_n"] == 2 and result["unparsed_or_unsupported_n"] == 3
    assert result["fractional_second_digits"] == {"0": 1, "9": 1}
    assert result["earliest_utc"] == "2019-12-31T23:00:00.123456789Z"
    assert result["offset_categories"] == {"NONZERO_OFFSET": 1, "UTC": 1}
    assert "not admitted" in result["semantics"]


def test_clock_negative_values_roles_and_partial_omissions_are_preserved():
    profiler = EnvelopeProfiler(SERIES)
    game = {"id": "fictional-map", "started": False, "finished": False, "clock": {"currentSeconds": -8},
        "teams": [{"id": "fictional-team", "won": False, "players": [{"money": 0, "position": None, "roles": None}]}]}
    start = event("start", "grid-started-feed", includesFullState=True, seriesState={"valid": True, "finished": False, "games": [game]})
    update = event("update", seriesState={"games": [{"id": "fictional-map", "clock": {"currentSeconds": 0},
        "teams": [{"players": [{"inventory": [], "roles": ["fictional-role"]}]}]}]})
    finish = event("finish", "grid-ended-feed", seriesState={"valid": True, "finished": True,
        "games": [{"id": "fictional-map", "started": True, "finished": True, "clock": {"currentSeconds": 3.5},
            "teams": [{"id": "fictional-team", "won": True}]}]})
    profiler.add(staged(envelope("e1", [start, update])))
    profiler.add(staged(envelope("e2", [finish], sequence=2), 2))
    result = profiler.report()
    assert result["game_clock"]["minimum"] == -8
    assert result["game_clock"]["maximum"] == 3.5
    assert result["game_clock"]["negative_values_n"] == 1
    assert result["game_clock"]["zero_values_n"] == result["game_clock"]["fractional_values_n"] == 1
    assert result["includes_full_state"]["counts"] == {"false": 2, "true": 1}
    assert result["player_field_coverage"]["inventory"]["present_n"] == 1
    assert result["player_field_coverage"]["inventory"]["denominator_player_object_occurrences_n"] == 2
    assert result["player_field_coverage"]["roles"]["null_n"] == 1
    assert result["map_inventory"]["finished_keys_with_one_observed_winner_n"] == 1
    assert result["observed_feed_segments"]["segments"][0]["last_series_finished"] == "true"
    assert result["canonical_gameplay_admission"] == "NOT_ADMITTED"


def test_json_boolean_strings_never_become_observed_boolean_flags():
    profiler = EnvelopeProfiler(SERIES)
    first = event("one", includesFullState=True, seriesState={"valid": True, "finished": False,
        "games": [{"id": "fictional-map", "started": True, "finished": False,
            "teams": [{"id": "fictional-team", "won": False}]}]})
    second = event("two", includesFullState="true", seriesState={"valid": "false", "finished": "true",
        "games": [{"id": "fictional-map", "started": "false", "finished": "true",
            "teams": [{"id": "fictional-team", "won": "true"}]}]})
    profiler.add(staged(envelope("one", [first, second])))
    report = profiler.report()
    assert report["includes_full_state"]["counts"] == {"true": 1, "other": 1}
    assert report["series_state_flags"]["valid_observations"] == {"true": 1, "other": 1}
    assert report["series_state_flags"]["finished_observations"] == {"false": 1, "other": 1}
    assert report["map_inventory"]["game_finished_field_observations"] == {"false": 1, "other": 1}
    assert report["map_inventory"]["last_observed_finished_counts"] == {"other": 1}
    assert report["map_inventory"]["finished_keys_with_one_observed_winner_n"] == 0
    assert report["field_coverage"]["$.events[].includesFullState"]["types"] == {"boolean": 1, "string": 1}


def test_explicit_reversal_resolution_stays_in_observed_feed_segment():
    profiler = EnvelopeProfiler(SERIES)
    start = event("start", "grid-started-feed")
    purchase = event("purchase", "player-purchased-item")
    undo = event("undo", "player-!purchased-item", revertedEventId="purchase")
    profiler.add(staged(envelope("e1", [start, purchase, undo])))
    conflict = {**purchase, "extra": "fictional-change"}
    second_undo = event("undo2", "player-!purchased-item", revertedEventId="purchase")
    profiler.add(staged(envelope("e2", [conflict, second_undo], sequence=3), 2))
    missing_reference = event("undo-missing", "player-!purchased-item")
    del missing_reference["revertedEventId"]
    profiler.add(staged(envelope("e3", [event("restart", "grid-started-feed"),
        event("undo3", "player-!purchased-item", revertedEventId="purchase"),
        event("self", "player-!purchased-item", revertedEventId="self"), missing_reference,
        event("end", "grid-ended-feed")], sequence=1), 3))
    result = profiler.report()
    resolution = result["reversals"]["reference_resolution"]
    assert resolution == {"prior_target_found_in_observed_segment_n": 1,
        "prior_id_has_conflicting_contents_n": 1, "no_prior_target_in_observed_segment_n": 1,
        "self_reference_n": 1, "reversal_type_missing_reference_field_n": 1}
    assert result["sequence"]["decreases_n"] == result["sequence"]["gaps_n"] == 1
    assert result["event_id_integrity"]["repeated_id_conflicting_content_n"] == 1
    segments = result["observed_feed_segments"]["segments"]
    assert len(segments) == 2
    assert segments[0]["start_observed"] and not segments[0]["end_observed"]
    assert segments[1]["start_observed"] and segments[1]["end_observed"]


def test_duplicate_declared_ids_count_exact_and_canonical_content_separately(tmp_path):
    record = envelope("same", [event("same-event")])
    first = json.dumps(record, separators=(",", ":")).encode()
    second = json.dumps(record, indent=0).replace("\n", "").encode()
    changed = {**record, "sequenceNumber": 2, "events": [{**record["events"][0], "extra": 1}]}
    path = archive(tmp_path / "a.zst", [first, first, second, changed])
    result = profile_archive(path, COMMIT, SOURCE_PATH, SERIES)["profile"]
    ids = result["envelope_id_integrity"]
    assert ids["unique_ids_n"] == 1
    assert ids["repeated_id_same_content_n"] == 2
    assert ids["repeated_id_same_raw_record_n"] == 1
    assert ids["repeated_id_conflicting_content_n"] == 1
    assert result["event_id_integrity"]["repeated_id_same_content_n"] == 2


def test_identity_limits_reject_entire_record_and_keep_prefix_denominators(tmp_path):
    first = envelope("e1", [event("a"), event("b")])
    second = envelope("e2", [event("a"), event("c")], sequence=2, futureOnly="excluded")
    path = archive(tmp_path / "a.zst", [first, second])
    result = profile_archive(path, COMMIT, SOURCE_PATH, SERIES, AuditLimits(max_identity_keys=2))
    assert result["read_status"] == "INCOMPLETE_SELECTED_FILE"
    assert result["stop_reason"] == "PROFILE_IDENTITY_LIMIT"
    assert result["profiled_envelopes_n"] == 1
    assert result["reader"]["envelopes_yielded"] == 2
    assert result["profile"]["denominators"]["event_objects_n"] == 2
    assert "$.futureOnly" not in result["profile"]["field_coverage"]
    assert result["profile"]["event_id_integrity"]["unique_ids_n"] == 2


def test_map_identity_limit_rejects_whole_record():
    profiler = EnvelopeProfiler(SERIES, AuditLimits(max_identity_keys=1))
    first = envelope("same-envelope", [event("same-event", seriesState={"games": [{"id": "one"}]})])
    profiler.add(staged(first))
    before = profiler.report()
    second = envelope("same-envelope", [event("same-event", seriesState={"games": [{"id": "one"}, {"id": "two"}]})])
    with pytest.raises(AuditError, match="PROFILE_IDENTITY_LIMIT"):
        profiler.add(staged(second, 2))
    assert profiler.report() == before


def test_envelope_and_decoder_limits_remain_explicit_incomplete_prefixes(tmp_path):
    path = archive(tmp_path / "a.zst", [envelope("a", [event("one")]), envelope("b", [event("two")], sequence=2)])
    limited = profile_archive(path, COMMIT, SOURCE_PATH, SERIES, AuditLimits(max_envelopes=1))
    assert limited["stop_reason"] == "PROFILE_ENVELOPE_LIMIT"
    assert limited["reader"]["stop_reason"] == "CONSUMER_STOPPED"
    assert limited["profiled_envelopes_n"] == 1
    broken = profile_archive(path, COMMIT, SOURCE_PATH, SERIES, reader_limits=ReaderLimits(max_expanded_bytes=10))
    assert broken["read_status"] == "INCOMPLETE_SELECTED_FILE"
    assert broken["stop_reason"] == "EXPANDED_BYTES_LIMIT"
    assert broken["profiled_envelopes_n"] == 0


def test_parse_failure_preserves_only_prior_good_record_and_hides_locator(tmp_path):
    path = archive(tmp_path / "a.zst", [envelope("a", []), b'{"private-marker":NaN}'])
    result = profile_archive(path, COMMIT, SOURCE_PATH, SERIES)
    assert result["stop_reason"] == "JSON_NONFINITE_NUMBER"
    assert result["profiled_envelopes_n"] == 1
    assert "error_line_number" not in result["reader"]
    assert "private-marker" not in json.dumps(result)


def test_objective_taxonomy_coexistence_is_counting_hazard_not_merged_events():
    profiler = EnvelopeProfiler(SERIES)
    kinds = ["player-completed-destroyTower", "player-destroyed-tower", "player-completed-slayDragon", "player-completed-slayAirDrake"]
    profiler.add(staged(envelope("a", [event(str(index), kind) for index, kind in enumerate(kinds)])))
    result = profiler.report()
    assert len(result["objective_counting_hazards"]) == 2
    assert result["denominators"]["event_objects_n"] == 4
    assert "objective_count" not in result


def test_recognized_visibility_keys_never_establish_historical_admission():
    coverage = FieldCoverage(AuditLimits())
    coverage.add({"receivedAt": None, "visibility": "fictional-omniscient"})
    result = coverage.recognized_time_visibility()
    assert result["receipt"]["recognized_occurrences_n"] == 1
    assert result["visibility"]["status"] == "RECOGNIZED_KEYS_OBSERVED"
    assert result["availability"]["status"] == "NO_RECOGNIZED_KEY_IN_CHECKED_SCOPE"
    assert result["receipt"]["semantic_admission"].startswith("UNVERIFIED")


def test_metadata_title_cohort_and_session_roster_keys_are_retrospective(tmp_path):
    source = metadata_source(tmp_path)
    result, selected = inventory_metadata(source, [SERIES])
    assert selected == {SERIES: SOURCE_PATH}
    assert result["files"]["meta/games.csv"]["all_title_rows_n"] == 3
    assert result["files"]["meta/games.csv"]["lol_rows_n"] == 2
    assert result["games"]["unique_game_ids_n"] == 1
    assert result["games"]["unique_series_session_game_keys_n"] == 2
    assert result["games"]["series_with_invalid_session_rows_n"] == 1
    assert result["games"]["missing_patch_n"] == 1
    roster = result["identity_and_lineup_incidents"]
    assert roster["roster_rows_n"] == 22 and roster["duplicate_roster_identity_rows_n"] == 0
    assert roster["roster_rows_per_known_game"] == {"11": 2}
    assert roster["active_roster_rows_per_known_game"] == {"10": 1, "11": 1}
    assert roster["games_with_more_than_ten_active_rows_n"] == 1
    assert result["cloud9_metadata_cohort"]["matched_team_records_n"] == 2
    assert result["cloud9_metadata_cohort"]["game_rows_n"] == 2
    assert "not admitted" in result["data_use"]
    assert "fictional-player-" not in json.dumps(result)
    assert "fictional-c9" not in json.dumps(result)


@pytest.mark.parametrize(("row", "expected"), [
    ({"name": "Cloud9"}, True),
    ({"name": "cLoUd9 Fictional Sponsor"}, True),
    ({"name": "Cloud9\tFictional Sponsor"}, True),
    ({"name": "Cloud90 Fictional"}, False),
    ({"name": "Cloud9ish"}, False),
    ({"name": "Cloud9Fictional"}, False),
    ({"name": "Fictional", "other_names": "Cloud9 Fictional Alias"}, True),
    ({"name": "Fictional", "other_names": '["Cloud9 Fictional Alias"]'}, True),
    ({"name": "Fictional", "other_names": '["Cloud90", "Cloud9ish"]'}, False),
    ({"name": "Fictional", "other_names": "Fictional Prior; Cloud9 Fictional Sponsor; Fictional Later"}, True),
    ({"name": "Fictional", "other_names": "Fictional Prior; Cloud90; Cloud9ish"}, False),
    ({"name": "Fictional", "other_names": '["Fictional Prior; Cloud9 Fictional Sponsor"]'}, True),
])
def test_cloud9_cohort_matches_complete_token_prefix_only(row, expected):
    assert _team_name_matches(row, "Cloud9") is expected


def test_complete_report_is_deterministic_and_separates_read_from_admission(tmp_path):
    source = metadata_source(tmp_path)
    first = build_audit(source, COMMIT, [SERIES])
    second = build_audit(source, COMMIT, [SERIES])
    assert first == second
    assert first["status"] == "COMPLETE_SELECTED_SCOPE"
    assert first["selection"]["metadata_series_inventory_n"] == 1
    assert first["totals"]["profiled_envelopes_n"] == first["totals"]["profiled_event_objects_n"] == 1
    assert first["admission"]["canonical_gameplay"] == "NOT_ADMITTED"
    assert first["metadata_inventory"]["games"]["session_valid"]["false"] == 1
    assert "imported_at" not in json.dumps(first)
    assert "2030-01-01" not in json.dumps(first)


def test_recursive_structural_diagnostic_is_explicitly_private(tmp_path):
    source = metadata_source(tmp_path)
    archive(source / SOURCE_PATH, [envelope("one", [event("one", "FictionalProviderDefinedLabel")],
        playersByName={"FictionalPrivatePlayer": {"score": 1}})])
    report = build_audit(source, COMMIT, [SERIES])
    assert report["report_handling"].startswith("PRIVATE_STRUCTURAL_DIAGNOSTIC")
    # A lexical schema-key filter is not a privacy allowlist. These fictional
    # identifiers prove why the whole external diagnostic is not publishable.
    assert "$.playersByName.FictionalPrivatePlayer.score" in report["selected_files"][0]["profile"]["field_coverage"]
    assert "FictionalProviderDefinedLabel" in report["selected_files"][0]["profile"]["event_type_counts"]


def test_metadata_file_hash_matches_exact_parsed_bytes(tmp_path):
    source = metadata_source(tmp_path)
    result, _ = inventory_metadata(source, [SERIES])
    for relative_path, item in result["files"].items():
        raw = (source / relative_path).read_bytes()
        assert item["sha256"] == "sha256:" + hashlib.sha256(raw).hexdigest()
        assert item["bytes"] == len(raw)


@pytest.mark.parametrize(("kwargs", "code"), [
    ({"max_metadata_file_bytes": 5}, "METADATA_BYTE_LIMIT"),
    ({"max_metadata_rows": 1}, "METADATA_ROW_LIMIT"),
])
def test_metadata_resource_guards_fail_explicitly(tmp_path, kwargs, code):
    source = metadata_source(tmp_path)
    with pytest.raises(AuditError, match=code):
        inventory_metadata(source, [SERIES], AuditLimits(**kwargs))


def test_selected_series_index_must_have_one_resolved_entry(tmp_path):
    source = metadata_source(tmp_path)
    with pytest.raises(AuditError, match="SELECTED_SERIES_NOT_UNIQUE_OR_MISSING"):
        inventory_metadata(source, ["missing-fictional-series"])


def test_source_and_report_paths_resolve_symlinks_and_stay_outside_repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    source = metadata_source(tmp_path)
    output = tmp_path / "report.json"
    assert validate_external_locations(source, output, repo) == (source.resolve(), output.resolve())
    with pytest.raises(AuditError, match="REPORT_MUST_BE_OUTSIDE_REPOSITORY"):
        validate_external_locations(source, repo / "derived.json", repo)
    alias = tmp_path / "alias"
    alias.symlink_to(repo, target_is_directory=True)
    with pytest.raises(AuditError, match="REPORT_MUST_BE_OUTSIDE_REPOSITORY"):
        validate_external_locations(source, alias / "derived.json", repo)
    with pytest.raises(AuditError, match="SOURCE_MUST_BE_OUTSIDE_REPOSITORY"):
        validate_external_locations(repo, output, repo)
    with pytest.raises(AuditError, match="REPORT_MUST_BE_OUTSIDE_SOURCE"):
        validate_external_locations(source, source / "overwritten.csv", repo)


def test_index_archive_and_metadata_symlinks_cannot_escape_source(tmp_path):
    source = metadata_source(tmp_path)
    index = source / "lol/series.csv"
    index.write_text(index.read_text().replace(SOURCE_PATH, "../../outside.zst"))
    with pytest.raises(AuditError, match="ARCHIVE_PATH_OUTSIDE_SOURCE"):
        build_audit(source, COMMIT, [SERIES])
    metadata = source / "meta/characters.csv"
    raw = metadata.read_bytes()
    metadata.unlink()
    outside = tmp_path / "outside.csv"
    outside.write_bytes(raw)
    metadata.symlink_to(outside)
    with pytest.raises(AuditError, match="METADATA_PATH_OUTSIDE_SOURCE"):
        inventory_metadata(source, [SERIES])


def test_cli_writes_private_external_report_and_sanitized_summary(tmp_path, capsys):
    source = metadata_source(tmp_path)
    output = tmp_path / "reports/audit.json"
    code = main(["--source-dir", str(source), "--source-commit", COMMIT, "--series-id", SERIES, "--output", str(output)])
    assert code == 0
    summary = json.loads(capsys.readouterr().out)
    result = json.loads(output.read_text())
    assert summary["audit_content_hash"] == result["audit_content_hash"]
    assert "fictional-player" not in json.dumps(summary)
    assert result["admission"]["model_training"] == "NOT_ADMITTED"
    code = main(["--source-dir", str(source), "--source-commit", COMMIT, "--series-id", SERIES,
        "--output", str(output), "--max-envelopes", "1"])
    assert code == 2
    assert json.loads(capsys.readouterr().out)["status"] == "INCOMPLETE_SELECTED_SCOPE"
    assert json.loads(output.read_text())["selected_files"][0]["stop_reason"] == "PROFILE_ENVELOPE_LIMIT"


def test_cli_atomic_output_preserves_source_behind_existing_hardlink(tmp_path, capsys):
    source = metadata_source(tmp_path)
    source_file = source / SOURCE_PATH
    original = source_file.read_bytes()
    output = tmp_path / "report.json"
    os.link(source_file, output)
    assert output.stat().st_ino == source_file.stat().st_ino
    assert main(["--source-dir", str(source), "--source-commit", COMMIT, "--series-id", SERIES, "--output", str(output)]) == 0
    capsys.readouterr()
    assert source_file.read_bytes() == original
    assert output.stat().st_ino != source_file.stat().st_ino
    assert json.loads(output.read_text())["status"] == "COMPLETE_SELECTED_SCOPE"
    assert list(tmp_path.glob(".rift-grid-audit-*.tmp")) == []


def test_cli_atomic_output_failure_keeps_prior_report_and_removes_temporary(tmp_path, capsys, monkeypatch):
    source = metadata_source(tmp_path)
    output = tmp_path / "report.json"
    output.write_text("fictional-prior-report\n")
    def fail_replace(*_):
        raise OSError("fictional-private-error-detail")
    monkeypatch.setattr(audit_cli.os, "replace", fail_replace)
    assert main(["--source-dir", str(source), "--source-commit", COMMIT, "--series-id", SERIES, "--output", str(output)]) == 2
    assert json.loads(capsys.readouterr().out) == {"status": "FAILED", "code": "IO_ERROR"}
    assert output.read_text() == "fictional-prior-report\n"
    assert list(tmp_path.glob(".rift-grid-audit-*.tmp")) == []


def test_cli_invalid_pin_fails_without_payload_or_unhandled_traceback(tmp_path, capsys):
    source = metadata_source(tmp_path)
    code = main(["--source-dir", str(source), "--source-commit", "private-marker-invalid",
        "--series-id", SERIES, "--output", str(tmp_path / "report.json")])
    assert code == 2
    assert json.loads(capsys.readouterr().out) == {"status": "FAILED", "code": "SOURCE_COMMIT_INVALID"}
