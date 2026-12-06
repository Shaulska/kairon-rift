"""Fictional GRID role evidence. Player-array order never identifies a role."""
from datetime import UTC, datetime, timedelta
import json
import math

import pytest

from rift_oracle.adapters.grid import roles


NOW = datetime(2026, 1, 10, tzinfo=UTC)
OLD = NOW - timedelta(days=2)


def player(champion, neutral, cs, vision, offset, atlas=None):
    return roles.PlayerEvidence(
        champion=champion, neutral=neutral, cs=cs, vision=vision,
        atlas_seconds={} if atlas is None else {"purchase": atlas},
        early_positions={s: offset for s in (120, 180, 240, 300, 360, 420)},
    )


def team():
    return {
        "beetle": player("ember", 3, 120, 12, -7500),
        "dove": player("oak", None, 10, 70, 0, 90),
        "fox": player("ice", 120, 25, 16, -2000),
        "newt": player("wind", 2, 150, 15, 7000),
        "mole": player("reed", 5, 140, 12, 200),
    }


def role_map(labels):
    return {pid: label.role for pid, label in labels.items()}


def obs(pid, champion, role, end=OLD):
    return roles.RoleObservation(pid, champion, role, end)


def test_labeler_uses_evidence_and_strict_prior_to_resolve_a_lane_swap():
    players = team()
    base = role_map(roles.label_team(players))
    assert base == {"fox": "JUNGLE", "dove": "SUPPORT", "beetle": "BOTTOM", "mole": "MIDDLE", "newt": "TOP"}
    assert role_map(roles.label_team(dict(reversed(players.items())))) == base
    votes = [obs("beetle", "x", "TOP"), obs("newt", "y", "BOTTOM")]
    future_votes = [obs("newt", "y", "TOP", NOW)] * 5
    priors = roles.build_priors(votes + future_votes, NOW)
    labels = roles.label_team(players, priors=priors)
    assert (labels["beetle"].role, labels["newt"].role) == ("TOP", "BOTTOM")
    assert "PRIOR" in labels["beetle"].basis
    assert labels["mole"].role == "MIDDLE"


def test_incomplete_or_conflicting_telemetry_abstains_with_reason():
    players = team()
    players["dove"].atlas_seconds = {"late": 91}
    players["mole"].neutral = 119
    labels = roles.label_team(players)
    assert all(label.role is None and label.basis for label in labels.values())
    players = team()
    players["newt"].early_positions = {10: 1234}
    labels = roles.label_team(players)
    assert labels["fox"].role == "JUNGLE" and labels["dove"].role == "SUPPORT"
    assert labels["newt"].role is None
    assert all(x.role is None for x in roles.label_team({"only": team()["fox"]}).values())


def test_priors_strict_embargo_bytes_and_both_fallbacks():
    history = [obs("a", "c", "TOP"), obs("b", "d", "JUNGLE"), obs("z", "x", "MIDDLE", NOW-timedelta(days=1))]
    base = roles.build_priors(history[:2], NOW)
    earlier = json.dumps(base).encode()
    for late in [history[2:], [obs("z", "y", "BOTTOM", NOW + timedelta(days=2))], []]:
        assert json.dumps(roles.build_priors(history[:2]+late, NOW)).encode() == earlier
    assert roles.resolve_flex([("a", "new")], base).marginals == ({"TOP": 1.0},)
    assert roles.resolve_flex([(None, "d")], base).marginals == ({"JUNGLE": 1.0},)
    with pytest.raises(ValueError):
        roles.build_priors(history, NOW.replace(tzinfo=None))
    with pytest.raises(ValueError):
        roles.build_priors([obs("x", "c", "TOP", OLD.replace(tzinfo=None))], NOW)


def test_matching_preserves_flex_instead_of_argmax_and_unknown_evidence():
    sample = [obs("a", "c", "TOP"), obs("a", "c", "MIDDLE"), obs("b", "d", "TOP"),
              obs("b", "d", "MIDDLE"), obs("j", "e", "JUNGLE"), obs("s", "f", "SUPPORT"), obs("k", "g", "BOTTOM")]
    priors = roles.build_priors(sample, NOW)
    picks = [("a", "c"), ("b", "d"), ("j", "e"), ("s", "f"), ("k", "g")]
    for subset in (picks, picks[:2]):
        answer = roles.resolve_flex(subset, priors)
        assert answer.marginals[0] == answer.marginals[1] == {"TOP": 0.5, "MIDDLE": 0.5}
        assert answer.status == "FLEX_AMBIGUOUS" and answer.entropy_bits == pytest.approx(1)
        assert answer.assignment_count == 2
    cold = roles.resolve_flex([(None, f"new{i}") for i in range(5)], priors)
    assert cold.status == "UNKNOWN" and cold.unassigned_mass == 1
    assert cold.assignment_count == 120 and cold.entropy_bits == pytest.approx(math.log2(120))
    allwide = [obs(None, str(i), role) for i in range(5) for role in roles.ROLES]
    unresolved = roles.resolve_flex([(None, str(i)) for i in range(5)], roles.build_priors(allwide, NOW))
    assert unresolved.unassigned_mass == 0 and unresolved.status == "FLEX_AMBIGUOUS"
    assert unresolved.assignment_count == 120 and unresolved.marginals[0]["TOP"] == pytest.approx(0.2)
    assert roles.resolve_flex([("a","c"),("b","d"),("unknown","c")], priors).status == "UNKNOWN"
    conflict = roles.resolve_flex([("j","e"), ("j","different")], priors)
    assert conflict.status == "UNKNOWN" and conflict.unassigned_mass == 1


def event(kind, *players, seconds=10, **extra):
    return {"type": kind,
            "seriesState": {"games": [{"id": "map", "clock": {"currentSeconds": seconds},
                                        "teams": [{"id": "home", "players": list(players)}]}]}, **extra}


def buy(event_id, seconds):
    return event("player-purchased-item", seconds=seconds, id=event_id,
                 actor={"id":"a","type":"player","state":{"id":"a","teamId":"home"}},
                 target={"type":"item","state":{"name":"World Atlas"}})


def test_collector_scopes_purchases_reversals_positions_counts_and_completion():
    collector = roles.RoleCollector()
    p = {"id":"a", "character":{"id":"rose"}, "position":{"x":5,"y":10},
         "visionScore":17, "unitKills":[{"unitName":"minion","count":15}]}
    collector.observe(event("position", p, seconds=540), NOW)
    collector.observe(event("position", {**p,"position":{"x":0,"y":7}}, seconds=541), NOW)
    collector.observe(buy("undo", 3), NOW)
    collector.observe(buy("keep", 90), NOW)
    collector.observe(event("player-!purchased-item", id="reverse", revertedEventId="undo"), NOW)
    gm = collector.maps["map"]
    measured = gm.teams["home"]["a"]
    assert measured.champion == "rose" and measured.cs == 15 and measured.neutral is None
    assert measured.early_positions == {540: 5} and measured.late_positions == {541:7}
    assert measured.atlas_seconds == {"keep":90}
    assert gm.completed_at is None and not gm.draft_complete
    finish = event("series-ended-game", p, seconds=1200)
    g = finish["seriesState"]["games"][0]
    g.update(started=True, finished=True)
    g["teams"][0]["won"] = True
    g["teams"].append({"id":"away","won":False})
    collector.observe(finish, NOW + timedelta(minutes=20))
    assert gm.completed_at == NOW + timedelta(minutes=20)
    collector.observe(event("position", {**p,"visionScore":1000}), NOW + timedelta(days=10))
    assert measured.vision == 17


def test_silver_reference_uses_distinct_signals_and_disjoint_window():
    players = team()
    players["fox"].jungle_pet = True
    players["dove"].support_upgrade = True
    half_a = (120, 150, 180, 210, 240, 270)
    half_b = (280, 310, 340, 370, 400, 420)
    for pid, offset in (("beetle", 5000), ("newt", -5000), ("mole", 50)):
        players[pid].early_positions = {k: offset for k in (*half_a, *half_b)}
    silver = roles.silver_labels(players)
    assert silver["beetle"].role == "TOP" and silver["newt"].role == "BOTTOM"
    assert silver["fox"].role == "JUNGLE" and silver["dove"].role == "SUPPORT"
    assert all("SILVER" in x.basis for x in silver.values())
    # Lane swap between disjoint halves causes silver laners to abstain cleanly.
    players["beetle"].early_positions.update({k: -5000 for k in half_b})
    players["newt"].early_positions.update({k: 5000 for k in half_b})
    swapped = roles.silver_labels(players)
    assert swapped["fox"].role == "JUNGLE" and swapped["dove"].role == "SUPPORT"
    assert swapped["beetle"].role is None and swapped["newt"].role is None and swapped["mole"].role is None


def test_supported_role_smoothing_and_top_probability_preserve_observed_support():
    rows = [obs("a", "elm", "TOP")] * 3 + [obs("a", "elm", "MIDDLE")]
    result = roles.resolve_flex([("a", "elm")], roles.build_priors(rows, NOW))
    assert result.top_assignment_probability == pytest.approx(3.5/5)
    assert result.marginals == ({"TOP": pytest.approx(.7), "MIDDLE": pytest.approx(.3)},)
    assert result.basis == ("PLAYER_CHAMPION",)
    assert roles.resolve_flex([], roles.build_priors([], NOW)).top_assignment_probability is None
    players = team()
    assert roles.label_team(players)["newt"].provenance == "COMPLETED_MAP_TELEMETRY"
    priors = roles.build_priors([obs("newt", None, "BOTTOM"), obs("beetle", None, "TOP")], NOW)
    assert roles.label_team(players, priors=priors)["newt"].provenance == "LANE_SWAP_PRIOR_STABILIZED"
    assert roles.label_team({k: p for k, p in players.items() if k != "mole"})["newt"].provenance == "ROLE_UNRESOLVED"


def test_predraft_test_alias_and_ingame_team_conflict_are_quarantined():
    col = roles.RoleCollector()
    col.observe({"type":"roster", "seriesState":{"teams":[{"id":"home", "players":[
        {"id":"p", "name":"LECTestFictional  "}]}]}}, NOW)
    col.observe(event("position", {"id":"p", "name":"renamed"}), NOW)
    gm = col.maps["map"]
    assert gm.teams["home"]["p"].quarantined
    cross = event("position")
    cross["seriesState"]["games"][0]["teams"] = [{"id":"away", "players":[{"id":"p"}]}]
    col.observe(cross, NOW)
    assert gm.invalid
    assert all(label.role is None for label in roles.label_team(gm.teams["home"]).values())


def test_unknown_purchase_reversal_invalidates_affected_map_after_close():
    col = roles.RoleCollector()
    col.observe(buy("known", 41), NOW)
    unrelated = buy("boots", 42)
    unrelated["target"]["state"]["name"] = "Fictional Boots"
    col.observe(unrelated, NOW)
    col.observe(event("player-!purchased-item", revertedEventId="boots"), NOW)
    gm = col.maps["map"]
    assert not gm.invalid and gm.teams["home"]["a"].atlas_seconds
    col.observe(event("player-!purchased-item", revertedEventId="missing"), NOW)
    assert gm.invalid
    assert roles.label_team(gm.teams["home"])["a"].basis == "INVALID_MAP_EVIDENCE"


def test_exact_order_and_completion_require_crosschecked_draft_identity():
    def move(n):
        k = "ban" if n <= 6 or 13 <= n <= 16 else "pick"
        team = "home" if n % 2 else "away"
        champ = f"fictional-{n}"
        action = {"sequenceNumber":n,"type":k,"drafter":{"id":team,"type":"team"},
                  "draftable":{"id":champ,"type":"character"}}
        raw = event("team-picked-character" if k == "pick" else "team-banned-character",
                    actor={"id":team,"type":"team","state":{"id":team}},
                    target={"id":champ,"type":"character","state":{"id":champ}})
        g = raw["seriesState"]["games"][0]
        g["teams"] = [{"id":"home"},{"id":"away"}]
        g["draftActions"] = [action]
        return raw
    valid = roles.RoleCollector()
    mixed = roles.RoleCollector()
    mismatched = roles.RoleCollector()
    actions = [move(n) for n in range(1,21)]
    for a in actions:
        valid.observe(a, NOW)
    assert valid.maps["map"].draft_complete and len(valid.maps["map"].draft) == 10
    for a in actions[:6] + [actions[7],actions[6]] + actions[8:]:
        mixed.observe(a,NOW)
    assert not mixed.maps["map"].draft_complete
    actions[9]["target"]["id"] = "conflict"
    for a in actions:
        mismatched.observe(a, NOW)
    assert not mismatched.maps["map"].draft_complete


def test_partial_unit_kills_preserve_monotone_counts_and_flag_rollbacks():
    col = roles.RoleCollector()
    # Observe neutralMinion first, then a partial delta with only minion (omitting neutralMinion).
    col.observe(event("delta", {"id": "j", "unitKills": [{"unitName": "neutralMinion", "count": 45}]}, seconds=300), NOW)
    col.observe(event("delta", {"id": "j", "unitKills": [{"unitName": "minion", "count": 12}]}, seconds=310), NOW)
    col.observe(event("delta", {"id": "j", "unitKills": [{"unitName": "neutralMinion", "count": 50}]}, seconds=320), NOW)
    # Full state omitting neutralMinion for a laner at seconds >= 120 establishes 0 without affecting j.
    full = event(
        "full",
        {"id": "j", "unitKills": [{"unitName": "neutralMinion", "count": 50}, {"unitName": "minion", "count": 12}]},
        {"id": "l", "unitKills": [{"unitName": "minion", "count": 90}]},
        seconds=400,
        includesFullState=True,
    )
    full["seriesState"]["valid"] = True
    col.observe(full, NOW)
    roster = col.maps["map"].teams["home"]
    assert (roster["j"].neutral, roster["j"].cs) == (50, 12)
    assert (roster["l"].neutral, roster["l"].cs) == (0, 90)
    # A rollback (count decreasing) clears the conflicting counter to None and sticks.
    col.observe(event("delta", {"id": "j", "unitKills": [{"unitName": "neutralMinion", "count": 40}]}, seconds=410), NOW)
    col.observe(event("delta", {"id": "j", "unitKills": [{"unitName": "neutralMinion", "count": 60}]}, seconds=420), NOW)
    assert roster["j"].neutral is None and roster["j"].neutral_conflict is True


def test_season_16_inventory_world_atlas_and_window_compaction():
    col = roles.RoleCollector()
    ev = event(
        "series-started-game",
        {"id": "sup", "inventory": {"items": [{"name": "World Atlas", "quantity": 1}]}},
        seconds=0,
    )
    col.observe(ev, NOW)
    assert col.maps["map"].teams["home"]["sup"].early_atlas_inventory is True
    players = team()
    players["dove"].atlas_seconds = {}
    players["dove"].early_atlas_inventory = True
    assert roles.label_team(players)["dove"].role == "SUPPORT"
    # Verify both 120_420 and 0_540 windows survive compact().
    gm = roles.MapEvidence(teams={"home": roles.TeamEvidence(players)})
    gm.teams["home"].completed = True
    gm.compact()
    assert roles.label_team(gm.teams["home"], window="120_420")["newt"].role == "TOP"
    assert roles.label_team(gm.teams["home"], window="0_540")["newt"].role == "TOP"
