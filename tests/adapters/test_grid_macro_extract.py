"""Fictional macro observations. No provider records or identities are fixtures."""
from copy import deepcopy
import json

import pytest
import zstandard

from rift_oracle.adapters.grid import GridArchiveReader
from rift_oracle.adapters.grid.macro_extract import MacroExtractor, extract_envelopes


def team(tid, *players, **state):
    return {"id": tid, "players": list(players), **state}


def event(seconds, *teams, kind="grid-updated-state", eid="sample", game="map", **fields):
    state = {"id": game, "clock": {"currentSeconds": seconds}, "teams": list(teams)}
    return {"type": kind, "id": eid, "seriesState": {"valid": True, "games": [state]}, **fields}


def capture(seconds, kind, *, eid="capture", tid="blue", **kw):
    return event(seconds, kind="player-completed-" + kind, eid=eid,
                 actor={"id": "p", "state": {"teamId": tid}}, **kw)


def scan(events, **kwargs):
    collector = MacroExtractor("map", ("blue", "red"), **kwargs)
    for line, ev in enumerate(events, 1):
        collector.observe(ev, line)
    return collector


def test_prefix_preserves_all_families_and_ignores_late_rollback_or_reversal():
    prefix = [event(2, team("blue", {"id": "p", "position": {"x": 5000, "y": 9600},
                                     "money": 0, "netWorth": 620, "visionScore": 0})),
              capture(4, "slayVoidGrub"), capture(4, "slayOceanDrake", eid="dragon")]
    expected = scan(prefix, cutoff_seconds=4).snapshot()
    suffix = [event(6), event(3, kind="player-!completed-slayVoidGrub", revertedEventId="capture"),
              capture(2, "slayBaron")]
    assert scan(prefix + suffix, cutoff_seconds=4).snapshot() == expected
    assert expected["objectives"]["VOID_GRUB"]["blue"]["times"] == [4]
    assert expected["objectives"]["VOID_GRUB"]["blue"]["count"] == 1
    assert expected["objectives"]["VOID_GRUB"]["blue"]["count_basis"] == "OBSERVED_LOWER_BOUND"
    assert expected["first_dragon_by_team"]["blue"]["label"] == "YES"
    assert expected["first_dragon_by_team"]["red"]["label"] == "UNKNOWN"
    assert expected["first_dragon"]["team_id"] is None


def test_typed_counts_avoid_double_count_absent_or_partial_zero_is_unknown():
    def report(tid, value):
        return team(tid, objectives=[{"type": "slayVoidGrub", "completionCount": value}])
    ev = capture(598, "slayVoidGrub")
    ev["seriesState"]["games"][0]["teams"] = [report("blue", 2)]
    before = scan([ev, event(600, report("red", 0))]).snapshot()["objectives"]["VOID_GRUB"]
    assert (before["blue"]["count"], before["blue"]["times"]) == (2, [598])
    assert before["red"]["count"] is None and before["red"]["reason"]
    exact = scan([ev, event(600, report("blue", 2), report("red", 0), includesFullState=True)])
    result = exact.snapshot()["objectives"]["VOID_GRUB"]
    assert (result["red"]["count"], result["red"]["count_basis"]) == (0, "OBSERVED_CUMULATIVE_AT_CUTOFF")
    assert result["blue"]["times"] == [598]


@pytest.mark.parametrize(("kind", "family"), [
    ("slayRiftScuttlerTop", "SCUTTLER_TOP"), ("slayRiftScuttlerBot", "SCUTTLER_BOT"),
    ("destroyTurretPlateTop", "PLATE_TOP"), ("destroyTurretPlateMid", "PLATE_MID"),
    ("destroyTurretPlateBot", "PLATE_BOT"), ("slayRiftHerald", "HERALD"),
    ("slayBaron", "BARON"), ("slayVoraciousAtakhan", "ATAKHAN"),
])
def test_each_observed_objective_is_attributed_to_the_source_actor(kind, family):
    ev = event(310, kind="team-completed-" + kind, actor={"id": "red"})
    result = scan([ev]).snapshot()["objectives"][family]
    assert (result["red"]["times"], result["red"]["count"], result["red"]["evidence_basis"]) == (
        [310], 1, "OBSERVED_OBJECTIVE")
    assert result["blue"]["count"] is None


def test_dragon_no_only_from_prefix_with_coverage_and_direct_full_witness():
    from rift_oracle.adapters.grid.dragon_window import DragonWindow
    records = [event(sec) for sec in range(300, 600, 30)]
    records += [capture(595, "slayOceanDrake"), event(600, team("red", objectives=[]),
                team("blue", objectives=[{"type": "slayDragon", "completionCount": 1}]), includesFullState=True)]
    direct = DragonWindow("map", ("blue", "red"))
    for line, ev in enumerate(records, 1):
        direct.observe(ev, line)
    report = scan(records).snapshot()
    assert {k: v["label"] for k, v in report["first_dragon_by_team"].items()} == {
        k: direct.result(k).label for k in ("blue", "red")} == {"blue": "YES", "red": "NO"}
    assert report["first_dragon"]["team_id"] == "blue"
    late = deepcopy(records)
    late[-1]["seriesState"]["games"][0]["clock"]["currentSeconds"] = 619
    assert scan(late).snapshot()["first_dragon_by_team"]["red"]["label"] == "UNKNOWN"


def test_player_and_npc_observations_keep_source_fields_and_point_in_time_role():
    p = {"id": "p", "position": {"x": 5000, "y": 9600}, "money": 0, "netWorth": 620, "visionScore": 0.5}
    ev = event(2, team("blue", p, money=2, netWorth=3010))
    ev["seriesState"]["games"][0]["nonPlayerCharacters"] = [
        {"id": "riftScuttlerTop", "alive": False,
         "respawnClock": {"currentSeconds": 12, "ticking": True, "ticksBackwards": True}, "position": None},
        {"id": "voidGrub1", "alive": True, "position": {"x": 5200, "y": 9400}}]
    def role(tid, pid, seconds, line):
        return {"role": "JUNGLE", "available_line": 1 if seconds >= 2 else 3}
    extractor = scan([ev], cutoff_seconds=6, role_lookup=role)
    frame = extractor.frame_slice(2, 2)[0]
    player = frame["players"][0]
    assert (player["position"], player["sector"], player["role"]) == (p["position"], "TOP_RIVER", "JUNGLE")
    assert (player["money"], player["netWorth"], player["visionScore"]) == (0, 620, 0.5)
    assert frame["teams"][0]["netWorth"] == 3010
    assert frame["evidence_basis"] == "OBSERVER_SPATIAL_PROXY" and frame["visibility"] == "TEAM_VISION_UNKNOWN"
    scuttler = next(x for x in frame["npcs"] if x["npc_id"] == "riftScuttlerTop")
    assert scuttler["alive"] is False and scuttler["respawnClock"]["currentSeconds"] == 12
    assert scuttler["position"] is None and scuttler["reasons"]["position"]
    assert scan([ev], role_lookup=lambda *a: {"role": "TOP", "available_line": 2}).frame_slice(2, 2)[0]["players"][0]["role"] is None


def test_sample_grid_preserves_sparse_observation_time_without_forward_fill():
    rows = [event(1, team("blue", {"id": "p", "money": 0})), event(2, team("blue", {"id": "p", "netWorth": 500})),
            event(10, team("blue", {"id": "p", "money": 95}))]
    extractor = scan(rows, cutoff_seconds=10)
    frame = extractor.frame_slice(0, 10)
    assert [r["seconds"] for r in frame] == [0, 2, 4, 6, 8, 10]
    assert [r["seconds"] for r in extractor.frame_slice(0, 10, step_seconds=10)] == [0, 10]
    assert frame[1]["players"][0]["observed_at"]["money"]["seconds"] == 1
    assert frame[1]["players"][0]["netWorth"] == 500
    assert frame[2]["players"] == [] and frame[2]["reason"] == "NO_OBSERVATION_IN_BIN"
    assert frame[-1]["players"][0]["netWorth"] is None


@pytest.mark.parametrize(("item", "category"), [("Control Ward", "CONTROL_WARD"), ("Stealth Ward", "STEALTH_WARD"),
    ("Oracle Lens", "ORACLE_LENS"), ("Farsight Alteration", "FARSIGHT_ALTERATION")])
def test_purchase_and_ultimate_events_and_targeted_reversal(item, category):
    actor = {"id": "p", "state": {"teamId": "blue"}}
    purchase = event(1, kind="player-purchased-item", eid="buy", actor=actor, target={"state": {"name": item}})
    cast = event(2, kind="player-used-ability", eid="cast", actor=actor, target={"id": "fictional-r"})
    prior = scan([purchase, cast]).snapshot()
    assert prior["ward_purchases"][0]["category"] == category
    assert prior["ward_purchases"][0]["visibility"] == "TEAM_VISION_UNKNOWN"
    assert prior["ward_purchases"][0]["evidence_basis"] == "OBSERVER_SPATIAL_PROXY"
    assert prior["ultimate_casts"][0]["seconds"] == 2
    undo = event(3, kind="player-!purchased-item", eid="undo", revertedEventId="buy")
    report = scan([purchase, cast, undo]).snapshot()
    assert report["ward_purchases"] == [] and report["ultimate_casts"] == prior["ultimate_casts"]
    assert "REVERSED_PURCHASE" in report["reasons"]


def test_invalid_clock_and_malformed_collections_fail_closed_without_future_contamination():
    valid = capture(20, "slayVoidGrub")
    for bad in [event(19), {"type": "x", "seriesState": {"valid": False, "games": [{"id": "map"}]}},
                event(20, team("blue", objectives="invalid"))]:
        result = scan([valid, bad]).snapshot()
        assert result["reasons"] and result["objectives"]["VOID_GRUB"]["blue"]["count"] is None
    foreign = capture(20, "slayBaron")
    foreign["seriesState"]["games"][0]["id"] = "another-map"
    assert scan([foreign]).snapshot()["objectives"]["BARON"]["blue"]["count"] is None


def test_streaming_archive_is_scoped_to_requested_feed_session(tmp_path):
    lines = [{"events": [{"type": "grid-started-feed"}, capture(4, "slayBaron")]},
             {"events": [{"type": "grid-started-feed"}, capture(6, "slayVoidGrub")]}]
    src = tmp_path / "fictional.jsonl.zst"
    src.write_bytes(zstandard.ZstdCompressor().compress(b"\n".join(json.dumps(x).encode() for x in lines)))
    rd = GridArchiveReader(src, "a" * 40, "lol/fictional.jsonl.zst")
    result = extract_envelopes(rd.iter_envelopes(), "map", ("blue", "red"), session_ordinal=2)
    assert rd.stats.completed
    assert result["objectives"]["VOID_GRUB"]["blue"]["count"] == 1
    assert result["objectives"]["BARON"]["blue"]["count"] is None


def test_pregame_countdown_after_clock_start_does_not_invalidate_active_evidence():
    setup = [event(0, kind="game-started-gameClock"), event(-5, kind="game-set-npcRespawnClock")]
    live = capture(320, "slayVoidGrub")
    result = scan(setup + [live]).snapshot()
    assert result["objectives"]["VOID_GRUB"]["blue"]["count"] == 1
    rollback = scan(setup + [live, event(-2)]).snapshot()
    assert rollback["objectives"]["VOID_GRUB"]["blue"]["reason"] == "RELEVANT_CLOCK_ROLLBACK"


def test_later_invalidity_or_quarantine_preserves_physical_prefix_frames():
    observed = event(2, team("blue", {"id": "p", "position": {"x": 4990, "y": 10400}}))
    early = scan([observed]).frame_slice(0, 2)
    for suffix in ([event(100), event(2)], [event(100, team("blue", {"id": "p", "name": "LECTestStage"}))],
                   [event(100, team("blue", objectives="invalid"))]):
        assert scan([observed, *suffix]).frame_slice(0, 2) == early
    assert scan([observed, event(100), event(2)]).frame_slice(100, 100)[0]["reason"] == "RELEVANT_CLOCK_ROLLBACK"


def test_present_player_and_absent_npc_keep_their_own_visibility_and_coverage():
    ev = event(2, team("blue", {"id": "p", "position": {"x": 9850, "y": 4400}}))
    frame = scan([ev]).frame_slice(2, 2)[0]
    assert frame["visibility_basis"] == "TEAM_VISION_UNKNOWN"
    assert frame["reasons"]["npcs"] == "NO_NPC_OBSERVATION_IN_BIN"
    assert frame["players"][0]["pit_proximity"] == "DRAGON_PIT_PROXIMITY"


def test_team_and_player_plate_actions_at_same_clock_have_one_supported_occurrence():
    record = capture(100, "destroyTurretPlateTop", eid="player-copy")
    repeat = event(100, kind="team-completed-destroyTurretPlateTop", eid="team-copy", actor={"id": "blue"})
    result = scan([record, repeat]).snapshot()["objectives"]["PLATE_TOP"]["blue"]
    assert (result["count"], result["times"]) == (1, [100])


def test_later_cutoff_dragon_is_admitted_and_ten_minute_absence_cannot_feed_later_cutoff():
    zero = team("blue", objectives=[{"type":"slayDragon", "completionCount":0}])
    records = [event(sec) for sec in range(300, 600, 30)]
    records += [event(600, zero, team("red", objectives=[]), includesFullState=True),
                capture(750, "slayMountainDrake")]
    report = scan(records, cutoff_seconds=800).snapshot()
    assert report["first_dragon_by_team"]["blue"]["label"] == "YES"
    assert report["first_dragon_by_team"]["blue"]["outcome_seconds"] == 750
    assert report["first_dragon_by_team"]["red"]["label"] == "UNKNOWN"


def test_earlier_full_single_positive_witness_proves_first_team_even_if_both_later_capture():
    def state(tid, n):
        return team(tid, objectives=[{"type": "slayDragon", "completionCount": n}])
    records = [capture(520, "slayMountainDrake", eid="one"), event(540, state("blue", 1), state("red", 0),
               includesFullState=True), capture(900, "slayOceanDrake", tid="red", eid="two")]
    report = scan(records, cutoff_seconds=950).snapshot()
    assert report["first_dragon"]["team_id"] == "blue"
    assert report["first_dragon"]["available_line"] == 2
    assert report["first_dragon"]["witness_seconds"] == 540
    records.append(event(901, kind="player-!completed-slayMountainDrake", revertedEventId="one"))
    assert scan(records, cutoff_seconds=950).snapshot()["first_dragon"]["team_id"] is None


def test_malformed_actor_identity_or_reversal_id_withholds_instead_of_crashing():
    for bad in (capture(100, "slayDragon", tid=[]), event(100, kind="player-!completed-slayDragon", revertedEventId=[]),
                event(2, kind="player-purchased-item", actor={"id": "p", "state": {"teamId": "blue"}},
                      target={"state": {"name": []}})):
        result = scan([bad]).snapshot()
        assert result["reasons"] and result["first_dragon"]["team_id"] is None


def test_contradictory_full_count_withholds_count_and_snapshot_is_detached():
    ev = capture(520, "slayVoidGrub")
    bad = event(600, team("blue", objectives=[{"type": "slayVoidGrub","completionCount":0}]), team("red"),
                includesFullState=True)
    assert scan([ev, bad]).snapshot()["objectives"]["VOID_GRUB"]["blue"]["count"] is None
    collector = scan([ev])
    collector.snapshot()["objectives"]["VOID_GRUB"]["blue"]["events"][0]["sources"].append("corrupt")
    assert collector.snapshot()["objectives"]["VOID_GRUB"]["blue"]["events"][0]["sources"] == ["player"]


def test_first_team_needs_direct_zero_or_covered_dragon_window_for_other_team():
    ev = event(500, team("blue", objectives=[{"type": "slayDragon", "completionCount":1}]),
               team("red", objectives=[]), includesFullState=True)
    assert scan([ev]).snapshot()["first_dragon"]["team_id"] is None


def test_absent_identity_session_or_clock_is_null_with_an_explicit_reason():
    assert "MALFORMED_SERIES_STATE" in scan([{"type":"grid-updated-state", "seriesState":"?"}]).snapshot()["reasons"]
    report = scan([event(2, team("blue", {"position":{"x":0,"y":0}}))]).snapshot()
    assert "PLAYER_ID_UNKNOWN" in report["reasons"]


def test_full_dragon_inventory_can_witness_first_before_cutoff_without_stored_zero():
    blue = team("blue", objectives=[{"type": "slayDragon", "completionCount": 1}])
    red = team("red", objectives=[])
    covered = [event(s) for s in range(300, 550, 30)]
    for other in (red, team("red", objectives=[{"type": "slayVoidGrub", "completionCount": 1}])):
        full = event(550, blue, other, includesFullState=True)
        first = scan([*covered, full]).snapshot()["first_dragon"]
        assert (first["team_id"], first["available_line"], first["witness_seconds"]) == ("blue", len(covered) + 1, 550)
    for other in (team("red"), team("red", objectives=[{"type": "slayOceanDrake", "completionCount": 1}])):
        assert scan([*covered, event(550, blue, other, includesFullState=True)]).snapshot()["first_dragon"]["team_id"] is None
    assert scan([*covered, event(550, blue, red)]).snapshot()["first_dragon"]["team_id"] is None


def test_option_a_monotone_zero_resolves_grub_no_without_leaking_into_prefix():
    def report(tid, objs):
        return team(tid, objectives=objs)
    prefix = [
        event(2, team("blue", {"id": "p", "position": {"x": 5000, "y": 9600}, "money": 100})),
        *[event(sec) for sec in range(300, 600, 30)],
        capture(590, "slayVoidGrub", tid="blue", eid="grub-1"),
    ]
    post_witness = event(
        615,
        report("blue", [{"type": "slayVoidGrub", "completionCount": 1}]),
        report("red", []),
        includesFullState=True,
    )
    # Default strict-prefix mode withholds red's zero when truncated at 600s.
    strict = scan(prefix + [post_witness], cutoff_seconds=600).snapshot()
    assert strict["objectives"]["VOID_GRUB"]["red"]["count"] is None
    assert strict["objectives"]["VOID_GRUB"]["red"]["reason"] == "NO_AUTHORITATIVE_CUTOFF_COUNT"
    # Option A retrospective witness resolves red=0 with separate cutoff_seconds vs witness_seconds.
    witnessed = scan(prefix + [post_witness], cutoff_seconds=600, allow_post_cutoff_witness=True)
    snap = witnessed.snapshot()
    red_grub = snap["objectives"]["VOID_GRUB"]["red"]
    assert red_grub["count"] == 0
    assert red_grub["count_basis"] == "FIRST_FULL_MONOTONE_ZERO"
    assert red_grub["cutoff_seconds"] == 600
    assert red_grub["witness_seconds"] == 615
    assert red_grub["witness_line"] == len(prefix) + 1
    # Truncating the stream at 600s still withholds red=0 even when witness mode is enabled.
    truncated = scan(prefix, cutoff_seconds=600, allow_post_cutoff_witness=True).snapshot()
    assert truncated["objectives"]["VOID_GRUB"]["red"]["count"] is None
    # Physical prefix frames are identical regardless of post-cutoff witness mode.
    assert witnessed.frame_slice(0, 600) == scan(prefix, cutoff_seconds=600).frame_slice(0, 600)


def test_option_a_witness_blocks_zero_on_post_cutoff_capture_or_rollback():
    base = [event(300), event(590)]
    full_zero = event(620, team("blue", objectives=[]), team("red", objectives=[]), includesFullState=True)
    # Post-cutoff capture before witness prevents monotone-zero for the capturing team.
    after_cap = scan(base + [capture(605, "slayVoidGrub", tid="red", eid="late-g"), full_zero],
                     cutoff_seconds=600, allow_post_cutoff_witness=True).snapshot()
    assert after_cap["objectives"]["VOID_GRUB"]["red"]["count"] is None
    assert after_cap["objectives"]["VOID_GRUB"]["red"]["reason"] == "POST_CUTOFF_OBJECTIVE_BEFORE_WITNESS"
    assert after_cap["objectives"]["VOID_GRUB"]["blue"]["count"] == 0
    # Clock rollback between cutoff and witness blocks monotone-zero for both teams.
    rollback = scan(base + [event(615), event(610), full_zero],
                    cutoff_seconds=600, allow_post_cutoff_witness=True).snapshot()
    assert rollback["objectives"]["VOID_GRUB"]["blue"]["count"] is None
    assert rollback["objectives"]["VOID_GRUB"]["blue"]["reason"] == "WITNESS_CLOCK_ROLLBACK"
