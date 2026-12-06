"""Fictional registrations, participants and moves. No GRID source rows."""
from dataclasses import replace
from hashlib import sha256

from rift_oracle.stage01_identity import PredraftTeams, competition, dated_cloud9_name
from scripts.stage01_draft_pilot import PoolEvidence, check_order, count_checked, legal_pool


def test_prefix_identity_ignores_postdraft_names_and_detects_collisions():
    teams = PredraftTeams()
    teams.observe({"type": "series-started", "seriesState": {"teams": [
        {"id": "a", "name": "Cloud9 Kia"}, {"id": "b", "name": "Cloud9 Academy"}]}}, "2025-06-01")
    teams.observe({"type": "team-banned-character"}, "2025-06-01")
    teams.observe({"type": "series-update", "seriesState": {"teams": [
        {"id": "b", "name": "Cloud9 Kia"}]}}, "2025-06-01")
    assert teams.pair(("b", "a")) == ("a", "b")
    assert teams.pair(("b", "b")) is None
    assert teams.cloud9_id(sha256(b"a").hexdigest()) == "a"
    assert teams.cloud9_id(sha256(b"b").hexdigest()) is None
    other = PredraftTeams()
    other.observe({"type": "series-started", "seriesState": {"teams": [
        {"id": "a", "name": "Cloud9"}, {"id": "b", "name": "Cloud9 Kia"}]}}, "2025-06-01")
    other.observe({"type": "team-picked-character"}, "2025-06-01")
    assert other.cloud9_id(sha256(b"a").hexdigest()) is None
    assert not dated_cloud9_name("Cloud9 Kia", "2025-01-13")
    assert dated_cloud9_name("Cloud9 Kia", "2025-05-01")


def test_competition_period_and_ambiguous_roster():
    assert competition("LTA North - Split 3 2025", "2025-08-12") == "LTA North"
    assert competition("LCS - Split 1 2026", "2026-01-24") == "LCS"
    assert competition("LCS - Split 1 2026", "2025-10-31") == "UNVERIFIED"
    assert competition("LTA North - Split 3 2025", "2026-01-24") == "UNVERIFIED"
    prefix = PredraftTeams()
    prefix.observe({"type":"series-started", "seriesState":{"teams":[{"id":"a"},{"id":"b"}]}}, "2025-01-01")
    assert prefix.pair(("a", "b")) is None  # missing cutoff
    prefix.observe({"type":"series-update", "seriesState":{"teams":[{"id":"a"},{"id":"c"}]}}, "2025-01-01")
    prefix.observe({"type":"team-picked-character"}, "2025-01-01")
    assert prefix.pair(("a", "b")) is None


def test_legal_pool_requires_each_source_and_checks_observation_after_building_pool():
    sources = PoolEvidence(frozenset("ABCDEFG"), frozenset("B"), frozenset("C"), True, True)
    assert legal_pool(sources, previous_picks={"D"}, prefix={"A"}) == frozenset("EFG")
    assert legal_pool(replace(sources, disabled=None), previous_picks=set(), prefix=set()) is None
    assert legal_pool(replace(sources, dated_rules=False), previous_picks=set(), prefix=set()) is None
    assert legal_pool(sources, previous_picks=None, prefix=set()) is None
    assert count_checked(sources, set("D"), ["A", "E", "B"]) == (3, 1)
    assert count_checked(replace(sources, remakes_verified=False), set(), ["A"]) == (0, 0)


def test_complete_order_requires_phase_side_actor_and_target():
    kinds = ["ban"] * 6 + ["pick"] * 6 + ["ban"] * 4 + ["pick"] * 4
    moves = [(i, kind, "blue" if i % 2 else "red", "a" if i % 2 else "b", f"hero-{i}")
             for i, kind in enumerate(kinds, 1)]
    roster = {"a": "blue", "b": "red"}
    assert check_order(moves, roster) is None
    assert check_order(moves[:-1], roster) == "INCOMPLETE_ORDER"
    assert check_order([moves[0], *moves], roster) == "INCOMPLETE_ORDER"
    assert check_order([(1, "pick", *moves[0][2:]), *moves[1:]], roster) == "PHASE_OR_ORDER"
    assert check_order([(1, "ban", "blue", "b", "hero"), *moves[1:]], roster) == "ACTOR_SIDE"
    assert check_order([(1, "ban", "blue", "a", None), *moves[1:]], roster) == "CHAMPION_UNVERIFIED"


def test_previously_unambiguous_orientation_survives_roster_and_winner_reordering():
    from scripts.stage01_draft_early import oriented_ids
    stage = PredraftTeams()
    stage.observe({"type": "series-started", "seriesState": {"teams": [
        {"id": "1", "name": "East"}, {"id": "2", "name": "West"}]}}, "2025-03-07")
    stage.observe({"type":"team-banned-character"}, "2025-03-07")
    old_index = int(sha256(b"series|east|west").hexdigest(), 16) % 2
    expected = ("1", "2")[old_index]
    assert oriented_ids("series", stage)[0] == expected
    assert stage.pair(("2", "1")) == ("1", "2")


def test_overlap_compares_both_new_id_orientation_and_new_label_with_frozen_values():
    from scripts.stage01_draft_early import compare_overlap
    prefix = PredraftTeams()
    prefix.observe({"type": "series-started", "seriesState": {"teams": [
        {"id": "1", "name": "East"}, {"id": "2", "name": "West"}]}}, "2025-03-07")
    prefix.observe({"type": "team-picked-character"}, "2025-03-07")
    assert compare_overlap(prefix, ("1", "2"), ("east", "west"), "1", 1) == (False, False)
    assert compare_overlap(prefix, ("2", "1"), ("east", "west"), "1", 1) == (True, True)


def test_completed_previous_game_must_be_known_before_next_draft():
    from scripts.stage01_draft_pilot import previous_picks
    prior = {(1, 1): ((12, 1), {"A", "B"})}
    assert previous_picks(prior, 1, 1, (1, 0)) == set()
    assert previous_picks(prior, 1, 2, (12, 0)) is None
    assert previous_picks(prior, 1, 2, (12, 2)) == {"A", "B"}
    assert previous_picks(prior, 2, 2, (16, 2)) is None


def test_duplicate_ids_in_one_roster_and_events_after_cutoff_cannot_repair_identity():
    prefix = PredraftTeams()
    prefix.observe({"type": "series-started", "seriesState": {"teams": [
        {"id": "1"}, {"id": "1"}, {"id": "2"}]}}, "2025-03-07")
    prefix.observe({"type": "team-picked-character"}, "2025-03-07")
    assert prefix.pair(("1", "2")) is None
