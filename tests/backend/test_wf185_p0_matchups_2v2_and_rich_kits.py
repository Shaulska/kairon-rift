# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""WF-185. Frozen provider probes, read-only local editions and fictional stage rows."""
import hashlib
import json
import re
import statistics
import unicodedata

import pytest

from rift_oracle.adapters.riot_catalog import DEFAULT_CACHE, read_catalog, read_champion_kit
from rift_oracle.copilot_aliases import canonical_question
from rift_oracle.copilot_service import _matchup_query, _mentions
from rift_oracle.copilot_service import _compact, _kit_block, _rich_kit, _sanitize_proposals, _summary, _verified
from rift_oracle.hosted import create_hosted_app
from rift_oracle.kb_models import KbMatchupsQuery
from rift_oracle.kb_service import KbService
from tests.backend.test_pr5_hosted_service import _client
from tests.backend.test_wf163_navigation_and_sorting import navigation_kb
from tests.backend.test_wf170_hosted_security import hosted
from tests.backend.test_wf172_copilot_llm_and_voice import local, no_external_provider
from tests.backend.test_wf173_copilot_actions_and_brief import BRIEF, NAV, ask
from tests.backend.test_wf182_copilot_round2_fixes import NEGATIVE, POSITIVE, chat, evidence

EDGES = {
    "E01": ("Against Pantheon jungle, Nocturne has 43 games and a smoothed win rate of 52.8%.", True),
    "E02": ("Against Pantheon jungle, Nocturne has a smoothed win rate of 52.8%.", True),
    "E03": ("Nocturne vs Pantheon jungle has 43 games and a smoothed win rate of 52.8%.", True),
    "E04": ("Nocturne vs Pantheon jungle smoothed win rate 52.8%.", True),
    "E05": ("Nocturne vs Pantheon jungle smoothed_stage_wr_pct 52.8%.", True),
    "E06": ("Nocturne vs Pantheon jungle smoothed win rate 52.8% on patch 26.01.", False),
    "E07": ("Nocturne vs Pantheon jungle smoothed win rate 52.8% from patch 26.01 to latest.", True),
    "E08": ("Nocturne vs Pantheon jungle smoothed win rate 52.8% from 26.01 to latest.", True),
    "E09": ("Pantheon vs Nocturne jungle smoothed win rate 52.8%.", False),
    "E10": ("Against Nocturne jungle, Pantheon has a smoothed win rate of 52.8%.", False),
    "E11": ("Against Nocturne jungle, Pantheon has 43 games and a smoothed win rate of 52.8%.", False),
    "E12": ("Nocturne vs Pantheon support smoothed win rate 52.8%.", False),
    "E13": ("Nocturne vs Pantheon jungle smoothed win rate 58.2%.", False),
    "E14": ("Nocturne vs Pantheon jungle smoothed win rate 52.8% in LCK only.", False),
    "E15": ("Nocturne vs Pantheon jungle smoothed win rate 52.8% on 26.01.", False),
    "E16": ("Nocturne vs Pantheon jungle smoothed win rate 52.8% (26.01).", False),
}
NUMERIC = {
    "range": ("Jarvan IV has 400 games.", False),
    "duration": ("Jarvan IV R roots for 1.5s.", False),
    "seconds": ("Jarvan IV R roots for 1.5 seconds.", False),
    "scaling": ("Jarvan IV has 80 games.", False),
    "rate": ("Poppy win rate 80%.", False),
    "rank": ("Poppy W cooldown is 24s at rank 1.", True),
    "vector": ("Poppy W cooldown is 24/22/20/18/16s.", True),
    "games": ("Poppy has 24 games.", False),
    "wrong-rank": ("Poppy W cooldown is 24 seconds at rank 2.", False),
    "wrong-slot": ("Poppy Q range 400.", False),
    "right-slot": ("Poppy W range 400.", True),
    "wrong-row": ("Nocturne vs Pantheon has 44 games and a smoothed win rate of 52.8%.", False),
    "wrong-subject": ("Pantheon has 43 games.", False),
    "total": ("Tier 1 sample: 2133 matches.", True),
    "mixed": ("Jarvan IV has 2133 matches.", False),
    "notes": ("Jarvan IV has 367 games.", False),
}


def pair():
    return dict(
        catalog=dict(Nocturne="Nocturne", Pantheon="Pantheon", Poppy="Poppy", JarvanIV="Jarvan IV"),
        meta=dict(league="ALL_TIER1", horizon=dict(effective_from_patch="26.01", to_patch=None), matches=2133),
        matchup_context=[dict(champion="Nocturne", other="Pantheon", role="JUNGLE", games=43,
                              smoothed_stage_wr_pct="52.8%")],
        workspace=dict(current_map_notes=[dict(text="367 games")]),
        reference_only=dict(kits=dict(Poppy=dict(W=dict(
            cooldown="24/22/20/18/16", range="400", summary="stuns for 1.5s or 1.5 seconds, deals 80 % AD")))),
    )


@pytest.mark.parametrize("case", [*EDGES, *NUMERIC])
def test_order_and_numbers(case):
    text, expected = (EDGES | NUMERIC)[case]
    assert _verified(text, pair()) is expected


def test_provider_and_nested_fields(local, monkeypatch):
    client, wire = local
    service = client.app.state.copilot
    facts, sources, catalog = service._evidence(None, "")
    facts.update(pair())
    monkeypatch.setattr(service, "_evidence", lambda *_: (facts, sources, catalog))
    for case, (claim, expected) in (EDGES | NUMERIC).items():
        wire.reply = json.dumps(dict(reply=claim))
        result = ask(client, None, "Check historical records", provider="gemini")
        assert result["grounding_status"] == ("VERIFIED" if expected else "FALLBACK_DETERMINISTIC"), case
        assert (result["reply"] == claim) is expected
        assert _verified(result["reply"], facts)
        if not expected:
            assert _sanitize_proposals([dict(NAV, rationale=claim)], dict(BRIEF, late_game=[claim]),
                                       None, catalog, facts) == ([], None)


def test_all_frozen_controls(local):
    facts, _, _ = evidence(local[0].app.state.copilot)
    assert len(POSITIVE) + len(NEGATIVE) == 49
    for expected, controls in ((True, POSITIVE), (False, NEGATIVE)):
        for case, claim in controls.items():
            assert _verified(claim, facts) is expected, case


@pytest.mark.parametrize("prep", ["Against", "Contra", "Contre", "Gegen", "\u041f\u0440\u043e\u0442\u0438\u0432",
                                 "\u041f\u0440\u043e\u0442\u0438", "상대로", "对阵", "對陣"])
def test_opponent_first(prep):
    for ally, enemy, expected in (("Nocturne", "Pantheon", True), ("Pantheon", "Nocturne", False)):
        for subject in (f"{prep} {enemy} jungle, {ally}", f"{ally} {prep} {enemy} jungle"):
            assert _verified(subject + " has 43 games and a smoothed win rate of 52.8%.", pair()) is expected


def test_exact_sample_and_duo():
    facts = pair()
    facts["matchup_context"].append(dict(facts["matchup_context"][0], games=44, role="TOP",
                                         smoothed_stage_wr_pct="47.2%"))
    for prefix in ("Nocturne vs Pantheon has 44 games and a", "Nocturne vs Pantheon and Poppy",
                   "Nocturne Nocturne vs Pantheon", "Nocturne top vs Pantheon jungle"):
        assert not _verified(prefix + " win rate 52.8%.", facts)
    facts["matchup_context"] = [dict(ally_champions=["Nocturne", "Poppy"], enemy_champions=["Pantheon", "JarvanIV"],
                                      role="MID_JGL_2V2", games=4, smoothed_stage_wr_pct="55%")]
    for text in ["Nocturne + Poppy vs Pantheon + Jarvan IV", "Against Pantheon + Jarvan IV, Nocturne + Poppy"]:
        assert _verified(text + " win rate 55%", facts)
        assert not _verified(text.replace("Nocturne + Poppy", "Poppy + Nocturne") + " win rate 55%", facts)


PROMPTS = [
    "Why is Poppy a counterpick to Jarvan IV based on their kits?",
    "What is the Nocturne + Orianna combo window?",
    "Compare Rumble vs K'Sante cooldowns and trade windows",
    "\u041f\u043e\u0447\u0435\u043c\u0443 \u041f\u043e\u043f\u043f\u0438 \u043a\u043e\u043d\u0442\u0440\u0438\u0442 \u0414\u0436\u0430\u0440\u0432\u0430\u043d\u0430 IV \u0437\u0430 \u0441\u0447\u0451\u0442 \u0441\u043f\u043e\u0441\u043e\u0431\u043d\u043e\u0441\u0442\u0435\u0439?",
    "\u041a\u0430\u043a\u043e\u0435 \u043e\u043a\u043d\u043e \u0434\u043b\u044f \u043a\u043e\u043c\u0431\u043e \u041d\u043e\u043a\u0442\u044e\u0440\u043d\u0430 \u0438 \u041e\u0440\u0438\u0430\u043d\u043d\u044b?",
    "\u0421\u0440\u0430\u0432\u043d\u0438 \u043f\u0435\u0440\u0435\u0437\u0430\u0440\u044f\u0434\u043a\u0438 \u0438 \u043e\u043a\u043d\u0430 \u0434\u043b\u044f \u0440\u0430\u0437\u043c\u0435\u043d\u0430 \u0420\u0430\u043c\u0431\u043b\u0430 \u0438 \u041a\u2019\u0421\u0430\u043d\u0442\u0435",
    "\uc2a4\ud0ac\uc744 \ubcf4\uba74 \ubf40\uc090\ub294 \uc65c \uc790\ub974\ubc18 4\uc138\uc758 \uce74\uc6b4\ud130\uc778\uac00\uc694?",
    "\ub179\ud134\uacfc \uc624\ub9ac\uc544\ub098\uc758 \ucf64\ubcf4 \ud0c0\uc774\ubc0d\uc740 \uc5b8\uc81c\uc778\uac00\uc694?",
    "\ub7fc\ube14\uacfc \ud06c\uc0b0\ud14c\uc758 \ucfe8\ud0c0\uc784\uacfc \ub51c\uad50\ud658 \ud0c0\uc774\ubc0d\uc744 \ube44\uad50\ud574 \uc918",
]


@pytest.fixture
def real_catalog():
    catalog = read_catalog(DEFAULT_CACHE)
    if catalog.version != "16.24.1":
        pytest.skip("Requires the local 16.24.1 cache")
    assert len(catalog.champions) == 173 and catalog.locale == "en_US"
    return catalog


def test_real_kit_budget(real_catalog):
    ids = [c.id for c in real_catalog.champions]
    sizes, retained = [], 0
    for cid in ids:
        kit = _rich_kit(read_champion_kit(DEFAULT_CACHE, cid).kit)
        sizes.append(len(_compact(kit).encode()))
        for entry in [kit["passive"], *kit["spells"].values()]:
            summary = entry["summary"]
            retained += bool(summary)
            assert len(summary) <= 120 and not re.search(r"[\d%<>]", summary), cid
            assert all(not unicodedata.category(c).startswith("C") for c in summary)
    kits, omitted = _kit_block(DEFAULT_CACHE, real_catalog.version, ["Poppy", *ids])
    size = len(_compact(kits).encode())
    assert size <= 6144 and next(iter(kits)) == "Poppy" and omitted
    assert set(kits).isdisjoint(omitted) and len(kits) + len(omitted) == 173
    print(dict(build=real_catalog.version, count=len(sizes), minimum=min(sizes), median=statistics.median(sizes),
               p95=sorted(sizes)[164], maximum=max(sizes), total=sum(sizes), summaries=retained,
               packed=size, included=len(kits), omitted=len(omitted)))


def test_summary_and_mechanics():
    assert _summary("&lt;b&gt;If rooted, she cannot dash&lt;/b&gt;\x00 for 1.5s.") == "If rooted, she cannot dash."
    assert not _summary("If " + "the opponent " * 20 + "cannot dash, stop.")
    assert not _summary("Deals 80 % AD.")
    facts = pair()
    for claim in ["grants global vision", "is unstoppable", "has a spellshield", "blocks dashes",
                  "is a guaranteed trade window"]:
        assert not _verified("Poppy W " + claim, facts)
    facts["reference_only"]["kits"]["Poppy"]["W"]["summary"] = "Poppy can stop enemy dashes."
    assert _verified("Poppy W blocks dashes.", facts)
    assert not _verified("Poppy R blocks dashes.", facts)


def test_ability_routes_and_memory(local, real_catalog):
    client, _ = local
    service = client.app.state.copilot
    service.store.catalog_path = DEFAULT_CACHE
    for index, prompt in enumerate(PROMPTS):
        expected = [["Poppy", "JarvanIV"], ["Nocturne", "Orianna"], ["Rumble", "KSante"]][index % 3]
        result = chat(client, None, prompt)
        assert result["resolved_context"]["champion_ids"] == expected
        assert not result["proposed_actions"] and result["reply"].count("R CD") == 2, result["reply"]
        assert "If both casts" in result["reply"]
    history = [dict(role="user", content=PROMPTS[1])]
    for follow in ("their cooldowns", "\u0438\u0445 \u043f\u0435\u0440\u0435\u0437\u0430\u0440\u044f\u0434\u043a\u0438",
                   "compare them", "이 조합"):
        result = chat(client, None, follow, history)
        assert result["resolved_context"]["champion_ids"] == ["Nocturne", "Orianna"]
        assert result["reply"].count("R CD") == 2
        for switched in (dict(history=[*history, dict(role="user", content="When does Baron spawn?")]),
                         dict(thread_context=dict(result["resolved_context"], workspace_id="other"))):
            assert not chat(client, None, follow, **switched)["resolved_context"]["champion_ids"]


FORGE = dict(ally_slots=[dict(champion_id="Vi", champion_name="Vi", role="JUNGLE")],
             enemy_slots=[dict(champion_id="Poppy", champion_name="Poppy", role="JUNGLE")],
             league="LCK", from_patch="27.01", to_patch="27.01")


def test_forge_evidence(local, tmp_path, real_catalog):
    client, wire = local
    service = client.app.state.copilot
    service.store.catalog_path = DEFAULT_CACHE
    service.kb = KbService(navigation_kb(tmp_path), public_only=True)
    prompt = "Explain synergies, counterplay and cooldown windows"
    result = chat(client, None, prompt, forge_context=FORGE)
    assert "Hypothetical Forge" in result["reply"] and "Vi vs Poppy" in result["reply"]
    assert "12/10.5/9/7.5/6s" in result["reply"] and "41.7%" in result["reply"]
    assert "Steadfast Presence" in result["reply"] and not result["proposed_actions"]
    for change in [dict(candidate_id="Unknown"), dict(candidate_id="Vi"), dict(role="WRONG"),
                   dict(ally_slots=FORGE["ally_slots"] * 2), dict(from_patch="29.01")]:
        r = client.post("/v1/copilot/chat", json=dict(messages=[dict(role="user", content=prompt)],
                                                      forge_context={**FORGE, **change}))
        assert r.status_code == 422
    assert not wire.calls


def test_anonymous_forge_denied(hosted):
    with _client(create_hosted_app(hosted, public_free_tier=True)) as guest:
        assert guest.post("/v1/copilot/chat", json=dict(forge_context=FORGE,
                          messages=[dict(role="user", content="Explain synergy")])).status_code == 401


@pytest.mark.parametrize("lane,ally,enemy", [
    ("BOT_2V2", ["Ezreal", "Alistar"], ["Jinx", "Rakan"]),
    ("MID_JGL_2V2", ["Akali", "Nocturne"], ["Ahri", "Vi"]),
])
def test_ordered_matchups(local, tmp_path, lane, ally, enemy):
    kb = KbService(navigation_kb(tmp_path), public_only=True)

    def rows(**filters):
        query = KbMatchupsQuery(mode="2v2", lane=lane, limit=1, **filters)
        return kb.matchups(query, None, include_soloq=False).matchups

    params = dict(champion_id=ally[0], ally_partner_id=ally[1], opponent_id=enemy[0], opponent_partner_id=enemy[1])
    assert rows()[0].games > 1
    row, = rows(**params)
    assert row.ally_champions == ally and row.enemy_champions == enemy and row.games == 1
    assert rows(champion_id=ally[1]) == [row]
    assert rows(ally_partner_id=ally[1]) == [row]
    assert not rows(ally_partner_id=ally[0])
    for a, b in (("champion_id", "ally_partner_id"), ("opponent_id", "opponent_partner_id")):
        assert not rows(**{**params, a: params[b], b: params[a]})
    client = local[0]
    for invalid in [dict(ally_partner_id="Vi"), dict(opponent_partner_id="Vi"),
                    dict(mode="2v2", champion_id="Vi", opponent_partner_id="vi"),
                    dict(mode="2v2", champion_id="Jarvan IV", ally_partner_id="JarvanIV")]:
        r = client.get("/v1/kb/matchups", params=invalid)
        assert r.status_code == 422 and r.json()["error"]["code"] == "INVALID_SCHEMA"


def test_guest_query_and_directive(hosted, local, tmp_path, real_catalog):
    params = dict(mode="2v2", lane="BOT_2V2", champion_id="Ezreal", ally_partner_id="Alistar",
                  opponent_id="Jinx", opponent_partner_id="Rakan", from_patch="27.01", to_patch="27.03", league="LCK")
    path = navigation_kb(tmp_path)
    digest = hashlib.sha256(path.read_bytes()).digest()
    with _client(create_hosted_app(hosted, public_free_tier=True, kb_db_path=path)) as guest:
        response = guest.get("/v1/kb/matchups", params=params)
        assert response.status_code == 200 and "set-cookie" not in response.headers
        row, = response.json()["matchups"]
        assert row["ally_champions"] == ["Ezreal", "Alistar"] and row["enemy_champions"] == ["Jinx", "Rakan"]
    assert hashlib.sha256(path.read_bytes()).digest() == digest
    client = local[0]
    service = client.app.state.copilot
    service.store.catalog_path = DEFAULT_CACHE
    service.kb = KbService(path, public_only=True)
    q = "Show Ezreal + Alistar vs Jinx + Rakan bottom support 2v2 LCK patches 27.01 to 27.03"
    facts = service._evidence(None, q)[0]
    assert facts["meta"]["scope_label"] == "patches 27.01 to 27.03"
    assert facts["matchup_context"][0]["games"] == 1
    action, = chat(client, None, q)["proposed_actions"]
    assert (action["league_filter"], action["from_patch"], action["to_patch"]) == ("LCK", "27.01", "27.03")
    assert action["ally_partner_champion"] == "Alistar" and action["opponent_partner_champion"] == "Rakan"


def test_no_ambiguous_subject_or_unit():
    facts = pair()
    facts["workspace"]["patch"] = "26.01"
    for claim in ["Unknown has 2133 matches.", "Poppy W range 400 games.", "Nocturne Pantheon win rate 52.8%.",
                  "Jarvan IV roots for 26.01 seconds.", "Nocturne vs Pantheon vs Poppy win rate 52.8%.",
                  "Poppy W roots.", "Jarvan IV has 400games.", "Jarvan IV has 400 games and Poppy W range 400."]:
        assert not _verified(claim, facts), claim
    assert _verified("Nocturne vs Pantheon has 43 games and a 52.8% smoothed win rate.", facts)
    facts["matchup_context"] = [dict(ally_champions=["Nocturne", "Poppy"], enemy_champions=["Pantheon", "JarvanIV"],
                                      role="MID_JGL_2V2", games=4, smoothed_stage_wr_pct="55%")]
    assert _verified("Nocturne and Poppy vs Pantheon and Jarvan IV win rate 55%.", facts)
    assert not _verified("Poppy and Nocturne vs Pantheon and Jarvan IV win rate 55%.", facts)


def test_stats_and_counts():
    facts = pair()
    facts["reference_only"]["kits"]["Poppy"].update(attackrange=125, movespeed=345, hp=610, armor=35, spellblock=32)
    facts["scouting"] = dict(team_name="Ember", maps_analyzed=42)
    facts["matchup_context"][0].update(wins=23, lane_delta_15m_avg=-4.5)
    facts["meta_by_role"] = {"JUNGLE": [dict(name="Poppy", champion_id="Poppy", games=9, bans=5,
                                                ban_rate_pct="7.5%", presence_pct="12.1%")]}
    for text in ["Poppy attack range 125.", "Poppy move speed 345.", "Poppy HP 610, armor 35, MR 32.",
                 "Ember 42 maps.", "Nocturne vs Pantheon 23 wins.", "Poppy jungle 5 bans.",
                 "Nocturne vs Pantheon lane_delta_15m_avg -4.5.", "Poppy ban_rate_pct 7.5%.", "Poppy presence_pct 12.1%."]:
        assert _verified(text, facts), text
    for text in ["Poppy presence_pct_extra 12.1%.", "Poppy top 5 bans.", "Poppy W range 125.", "Poppy 42 maps.", "Poppy MR 35.", "Poppy W HP 610.",
                 "Jarvan IV HP 610.", "Poppy has 345 wins.", "Pantheon vs Nocturne lane_delta_15m_avg -4.5."]:
        assert not _verified(text, facts), text

def test_typed_scouting_and_cohort_samples():
    facts = pair()
    facts["scouting"] = dict(team_name="Ember", maps_analyzed=8, most_banned_by_team=[dict(name="Poppy", count=3)])
    facts["meta"]["sample_games"] = dict(Poppy=17)
    assert _verified("Ember · 8 maps. Ember banned Poppy · 3 bans.", facts)
    assert not _verified("Ember banned Jarvan IV · 3 bans.", facts)
    assert _verified("Stage sample · Poppy appeared in 17 of 2133 games.", facts)
    assert not _verified("Stage sample · Jarvan IV appeared in 17 of 2133 games.", facts)
    assert not _verified("Stage sample · Poppy appeared in 17 of 2133 games on 26.01.", facts)


# WF-185B. Stage numbers are controlled probes, independent of the static kit edition.
# Each tuple gives four roster labels, then normal and opponent-first constructions.
_LATIN = ("Nocturne", "Pantheon", "Poppy", "Jarvan IV")
_ROUTES = {
    "en": (_LATIN, "{} against {}", "Against {1}, {0}"),
    "ru": (("\u041d\u043e\u043a\u0442\u044e\u0440\u043d", "\u041f\u0430\u043d\u0442\u0435\u043e\u043d", "\u041f\u043e\u043f\u043f\u0438", "\u0414\u0436\u0430\u0440\u0432\u0430\u043d IV"), "{} \u043f\u0440\u043e\u0442\u0438\u0432 {}", "\u041f\u0440\u043e\u0442\u0438\u0432 {1}, {0}"),
    "uk": (("\u041d\u043e\u043a\u0442\u044e\u0440\u043d", "\u041f\u0430\u043d\u0442\u0435\u043e\u043d", "\u041f\u043e\u043f\u043f\u0456", "\u0414\u0436\u0430\u0440\u0432\u0430\u043d IV"), "{} \u043f\u0440\u043e\u0442\u0438 {}", "\u041f\u0440\u043e\u0442\u0438 {1}, {0}"),
    "ko": (("\ub179\ud134", "\ud310\ud14c\uc628", "\ubf40\uc090", "\uc790\ub974\ubc18 4\uc138"), "{}\uc740 {} \uc0c1\ub300\ub85c", "{1} \uc0c1\ub300\ub85c {0}"),
    "ja": (("\u30ce\u30af\u30bf\u30fc\u30f3", "\u30d1\u30f3\u30c6\u30aa\u30f3", "\u30dd\u30c3\u30d4\u30fc", "\u30b8\u30e3\u30fc\u30f4\u30a1\u30f34\u4e16"), "{}\u306f{}\u306b\u5bfe\u3057\u3066", "{1}\u306b\u5bfe\u3057\u3066{0}"),
    "zh": (("\u9b54\u817e", "\u6f58\u68ee", "\u6ce2\u6bd4", "\u5609\u6587\u56db\u4e16"), "{}\u5bf9\u9635{}", "\u5bf9\u9635{1}\u3001{0}"),
    "es": (_LATIN, "{} contra {}", "Contra {1}, {0}"),
    "fr": (_LATIN, "{} contre {}", "Contre {1}, {0}"),
    "de": (_LATIN, "{} gegen {}", "Gegen {1}, {0}"),
    "pl": (_LATIN, "{} przeciwko {}", "Przeciwko {1}, {0}"),
    "pt": (_LATIN, "{} contra {}", "Contra {1}, {0}"),
    "tr": (_LATIN, "{} {} kar\u015f\u0131s\u0131nda", "{1} kar\u015f\u0131s\u0131nda {0}"),
    "vi": (_LATIN, "{} \u0111\u1ea5u v\u1edbi {}", "G\u1eb7p {1}, {0}"),
    "ar": (_LATIN, "{} \u0636\u062f {}", "\u0636\u062f {1}, {0}"),
}


def _directions(language):
    (a, b, c, d), standard, first = _ROUTES[language]
    for pattern in (standard, first):
        for duo, left, right in [(False, a, b), (True, a + " + " + c, b + " + " + d)]:
            yield duo, pattern.format(left, right), pattern.format(right, left)


@pytest.mark.parametrize("language", _ROUTES)
def test_multilingual_direction(language, real_catalog):
    names = {c.id: c.name for c in real_catalog.champions}
    for duo, forward, reverse in _directions(language):
        allies = ["Nocturne", "Poppy"] if duo else ["Nocturne"]
        enemies = ["Pantheon", "JarvanIV"] if duo else ["Pantheon"]
        for phrase, side, opponent in [(forward, allies, enemies), (reverse, enemies, allies)]:
            for question in (phrase, canonical_question(phrase, names)):
                assert sorted(cid for _, cid in _mentions(question, real_catalog)) == sorted(side + opponent)
                query = _matchup_query(question, real_catalog)
                assert query.mode == ("2v2" if duo else "1v1")
                assert query.champion_id == side[0] and query.opponent_id == opponent[0]
                assert query.ally_partner_id == (side[1] if duo else None)
                assert query.opponent_partner_id == (opponent[1] if duo else None)


def test_continuous_text_and_inflections(real_catalog):
    for expression, expected in [
        ("\u9b54\u817e\u6253\u91ce\u5bf9\u9635\u6f58\u68ee", ["Nocturne", "Pantheon"]), ("\u6ce2\u6bd4\u4e3a\u4ec0\u4e48\u514b\u5236\u5609\u6587\u56db\u4e16", ["Poppy", "JarvanIV"]),
        ("\u4e3a\u4ec0\u4e48\u6ce2\u6bd4\u514b\u5236\u5609\u6587\u56db\u4e16", ["Poppy", "JarvanIV"]), ("\u30ea\u30fc\u30fb\u30b7\u30f3\u5bfe\u30b8\u30e3\u30fc\u30f4\u30a1\u30f3IV", ["LeeSin", "JarvanIV"]),
        ("\u0414\u0436\u0430\u0440\u0432\u0430\u043d\u0430 IV, \u041b\u0438 \u0421\u0438\u043d\u0430, \u0410\u0443\u0440\u0435\u043b\u0438\u043e\u043d\u0430 \u0421\u043e\u043b\u0430", ["JarvanIV", "LeeSin", "AurelionSol"]),
        ("\u0422\u0430\u0430\u043c \u041a\u0435\u043d\u0447\u0430, \u041c\u0438\u0441\u0441 \u0424\u043e\u0440\u0442\u0443\u043d\u044b, \u0422\u0432\u0438\u0441\u0442\u0435\u0434 \u0424\u044d\u0439\u0442\u0430", ["TahmKench", "MissFortune", "TwistedFate"]),
        ("\u0414\u043e\u043a\u0442\u043e\u0440\u0430 \u041c\u0443\u043d\u0434\u043e, \u041c\u0430\u0441\u0442\u0435\u0440\u0430 \u0419\u0438, \u0420\u0435\u043a'\u0421\u0430\u0439, \u041a\u2019\u0421\u0430\u043d\u0442\u0435", ["DrMundo", "MasterYi", "RekSai", "KSante"]),
        ("\u041a\u0430'\u0417\u0438\u043a\u0441\u0430, \u0412\u0435\u043b'\u041a\u043e\u0437\u0430, \u041a\u0430\u0439'\u0421\u044b, \u041a\u043e\u0433'\u041c\u0430\u043e, \u0421\u0438\u043d\u044c \u0427\u0436\u0430\u043e", ["Khazix", "Velkoz", "Kaisa", "KogMaw", "XinZhao"]),
        ("\u0130relia", ["Irelia"]), ("\u614e\u91cd \u6d1b\u9633 \u667a\u6167 \u851a\u84dd \u52ab\u6301 \u665a\u971e", []),
    ]:
        assert [cid for _, cid in _mentions(expression, real_catalog)] == expected
    for question in ["\ub179\ud134\uc740 \ud310\ud14c\uc628 \uc0c1\ub300\ub85c \uc815\uae00 \ub9e4\uce58\uc5c5 \ubcf4\uc5ec\uc918", "\ud310\ud14c\uc628 \uc0c1\ub300\ub85c \ub179\ud134 \uc815\uae00 \ub9e4\uce58\uc5c5",
                     "\ud310\ud14c\uc628 \ub300\ube44 \ub179\ud134", "\ud310\ud14c\uc628 \uc0c1\ub300 \ub179\ud134", "\u30ce\u30af\u30bf\u30fc\u30f3\u306f\u30d1\u30f3\u30c6\u30aa\u30f3\u306b\u5bfe\u3057\u3066\u30b8\u30e3\u30f3\u30b0\u30eb\u30de\u30c3\u30c1\u30a2\u30c3\u30d7",
                     "\u30d1\u30f3\u30c6\u30aa\u30f3\u76f8\u624b\u306b\u30ce\u30af\u30bf\u30fc\u30f3", "\u30d1\u30f3\u30c6\u30aa\u30f3\u76f8\u624b\u306e\u30ce\u30af\u30bf\u30fc\u30f3", "\u30ce\u30af\u30bf\u30fc\u30f3\u5bfe\u30d1\u30f3\u30c6\u30aa\u30f3",
                     "Nocturne ormanda Pantheon kar\u015f\u0131s\u0131nda", "Pantheon kar\u015f\u0131 Nocturne",
                     "Nocturne przeciwko Pantheon w d\u017cungli", "Nocturne przeciw Pantheon", "\u9b54\u817e\u6253\u91ce\u5bf9\u9635\u6f58\u68ee"]:
        query = _matchup_query(question, real_catalog)
        assert (query.champion_id, query.opponent_id) == ("Nocturne", "Pantheon"), question
    for question in ["\ub179\ud134 + \ubf40\uc090 + \uc790\ub974\ubc18 4\uc138 \ud310\ud14c\uc628 \uc0c1\ub300\ub85c", "Nocturne vs Pantheon vs Poppy", "Poppy Nocturne Jarvan IV vs Pantheon",
                     "\ub179\ud134 \ud310\ud14c\uc628 \ubf40\uc090 \uc0c1\ub300\ub85c", "\u5c0d\u9663\u6f58\u68ee\u9b54\u817e", "Nocturne vs Nocturne"]:
        assert _matchup_query(question, real_catalog) is None


# Header, exact open and closed horizons, unsupported single patch, natural multi-metric line,
# directed sample and localized static reference. Direct and HTTP checks use the same probes.
_PROSE = {
    "en": ("Historical Tier 1 pro stage records (2133 matches", "from patch 26.01 to latest in this edition",
           "patches 26.01 to 26.24", "on patch 26.01",
           "Nocturne jungle has 58.0% presence and 52.8% smoothed win rate across 43 games.",
           "smoothed win rate 52.8% across 43 games",
           "Based on Data Dragon 16.24.1, Poppy W (Steadfast Presence, cooldown 20/18/16/14/12s, range 400) "
           "stops enemy dashes around her, while Jarvan IV R has cooldown 120/105/90s and range 650."),
    "ru": ("\u0418\u0441\u0442\u043e\u0440\u0438\u0447\u0435\u0441\u043a\u0438\u0435 \u0434\u0430\u043d\u043d\u044b\u0435 Tier 1 (2133 \u043c\u0430\u0442\u0447\u0430", "\u0441 \u043f\u0430\u0442\u0447\u0430 26.01 \u043f\u043e \u043f\u043e\u0441\u043b\u0435\u0434\u043d\u0438\u0439",
           "\u0441 \u043f\u0430\u0442\u0447\u0430 26.01 \u043f\u043e \u043f\u0430\u0442\u0447 26.24", "\u043d\u0430 \u043f\u0430\u0442\u0447\u0435 26.01",
           "\u041d\u043e\u043a\u0442\u044e\u0440\u043d \u0432 \u043b\u0435\u0441\u0443: 58,0% \u043f\u0440\u0438\u0441\u0443\u0442\u0441\u0442\u0432\u0438\u044f \u0438 52,8% \u0441\u0433\u043b\u0430\u0436\u0435\u043d\u043d\u043e\u0433\u043e \u0432\u0438\u043d\u0440\u0435\u0439\u0442\u0430 \u0437\u0430 43 \u0438\u0433\u0440\u044b.",
           "\u0441\u0433\u043b\u0430\u0436\u0435\u043d\u043d\u044b\u0439 \u0432\u0438\u043d\u0440\u0435\u0439\u0442 52,8% \u0437\u0430 43 \u0438\u0433\u0440\u044b",
           "\u041f\u043e \u0434\u0430\u043d\u043d\u044b\u043c Data Dragon 16.24.1: \u0443 \u041f\u043e\u043f\u043f\u0438 W (\u041a\u0414 20/18/16/14/12 \u0441, \u0434\u0430\u043b\u044c\u043d\u043e\u0441\u0442\u044c 400) "
           "\u043e\u0441\u0442\u0430\u043d\u0430\u0432\u043b\u0438\u0432\u0430\u0435\u0442 \u0440\u044b\u0432\u043a\u0438, \u0430 \u0443 \u0414\u0436\u0430\u0440\u0432\u0430\u043d\u0430 IV R \u041a\u0414 120/105/90 \u0441."),
    "uk": ("\u0406\u0441\u0442\u043e\u0440\u0438\u0447\u043d\u0456 \u0434\u0430\u043d\u0456 Tier-1 (2133 \u043c\u0430\u0442\u0447\u0456", "\u0437 \u043f\u0430\u0442\u0447\u0443 26.01 \u0434\u043e \u043e\u0441\u0442\u0430\u043d\u043d\u044c\u043e\u0433\u043e",
           "\u0437 \u043f\u0430\u0442\u0447\u0443 26.01 \u0434\u043e \u043f\u0430\u0442\u0447\u0443 26.24", "\u043d\u0430 \u043f\u0430\u0442\u0447\u0456 26.01",
           "\u041d\u043e\u043a\u0442\u044e\u0440\u043d \u0443 \u043b\u0456\u0441\u0456: 58,0% \u043f\u0440\u0438\u0441\u0443\u0442\u043d\u043e\u0441\u0442\u0456 \u0442\u0430 52,8% \u0437\u0433\u043b\u0430\u0434\u0436\u0435\u043d\u043e\u0433\u043e \u0432\u0456\u043d\u0440\u0435\u0439\u0442\u0443 \u0437\u0430 43 \u0456\u0433\u0440\u0438.",
           "\u0432\u0456\u043d\u0440\u0435\u0439\u0442 52,8% \u0437\u0430 43 \u0456\u0433\u0440\u0438",
           "Data Dragon 16.24.1: \u041f\u043e\u043f\u043f\u0456 W \u043c\u0430\u0454 \u041a\u0414 20/18/16/14/12 \u0441 \u0442\u0430 \u0434\u0430\u043b\u044c\u043d\u0456\u0441\u0442\u044c 400."),
    "ko": ("\uacfc\uac70 1\ud2f0\uc5b4 \ud504\ub85c \uae30\ub85d (2133\uacbd\uae30", "26.01 \ud328\uce58\ubd80\ud130 \ucd5c\uc2e0",
           "26.01 \ud328\uce58\ubd80\ud130 26.24 \ud328\uce58\uae4c\uc9c0", "26.01 \ud328\uce58\uc5d0\uc11c",
           "\ub179\ud134 \uc815\uae00 \ud53d\ubc34\uc728 58.0% \ubc0f \ubcf4\uc815 \uc2b9\ub960 52.8% (43\uacbd\uae30).", "43\uacbd\uae30 \ubcf4\uc815 \uc2b9\ub960 52.8%",
           "Data Dragon 16.24.1 \uae30\uc900 \ubf40\uc090 W \ucfe8\ud0c0\uc784 20/18/16/14/12\ucd08, \uc0ac\uac70\ub9ac 400\uc774\uba70 \uc790\ub974\ubc18 4\uc138 R \ucfe8\ud0c0\uc784\uc740 120/105/90\ucd08\uc785\ub2c8\ub2e4."),
    "ja": ("\u904e\u53bb\u306e\u30c6\u30a3\u30a21\u30d7\u30ed\u8a18\u9332\uff082133\u8a66\u5408", "\u30d1\u30c3\u30c126.01\u304b\u3089\u6700\u65b0",
           "\u30d1\u30c3\u30c126.01\u304b\u3089\u30d1\u30c3\u30c126.24\u307e\u3067", "\u30d1\u30c3\u30c126.01\u3067",
           "\u30ce\u30af\u30bf\u30fc\u30f3\u306e\u30b8\u30e3\u30f3\u30b0\u30eb\u3067\u306e\u30d4\u30c3\u30af\u30d0\u30f3\u738758.0\uff05\u3001\u88dc\u6b63\u52dd\u738752.8\uff05\uff0843\u8a66\u5408\uff09\u3002", "43\u8a66\u5408\u306e\u88dc\u6b63\u52dd\u738752.8%",
           "Data Dragon 16.24.1\uff1a\u30dd\u30c3\u30d4\u30fc\u306eW\u306f\u30af\u30fc\u30eb\u30c0\u30a6\u30f320/18/16/14/12\u79d2\u3001\u5c04\u7a0b400\u3002"),
    "zh": ("\u5386\u53f2Tier 1\u804c\u4e1a\u6570\u636e\uff082133\u573a\u6bd4\u8d5b", "\u4ece26.01\u7248\u672c\u81f3\u6700\u65b0", "\u4ece26.01\u7248\u672c\u81f326.24\u7248\u672c", "\u572826.01\u7248\u672c",
           "\u9b54\u817e\u6253\u91ce\u51fa\u573a\u738758.0%\uff0c\u5e73\u6ed1\u80dc\u738752.8%\uff0843\u573a\uff09\u3002", "43\u573a\u5e73\u6ed1\u80dc\u738752.8%",
           "Data Dragon 16.24.1\u7248\u672c\uff1a\u6ce2\u6bd4W\u51b7\u5374\u65f6\u95f420/18/16/14/12\u79d2\u3001\u5c04\u7a0b400\u3002"),
    "es": ("Registros hist\u00f3ricos de Tier 1 (2133 partidos", "del parche 26.01 al \u00faltimo",
           "del parche 26.01 al parche 26.24", "en el parche 26.01",
           "Nocturne en la jungla: 58,0% de presencia y tasa de victorias suavizada del 52,8% en 43 partidas.",
           "tasa de victorias 52,8% en 43 partidas",
           "Seg\u00fan Data Dragon 16.24.1, Poppy W tiene enfriamiento de 20/18/16/14/12 segundos y alcance 400."),
    "fr": ("Donn\u00e9es historiques Tier 1 (2133 matchs", "du patch 26.01 au dernier",
           "du patch 26.01 au patch 26.24", "sur le patch 26.01",
           "Nocturne jungle : pr\u00e9sence 58,0 % et taux de victoire liss\u00e9 de 52,8 % sur 43 parties.",
           "taux de victoire 52,8% sur 43 parties",
           "Data Dragon 16.24.1 : Poppy W a un temps de recharge de 20/18/16/14/12 secondes et une port\u00e9e de 400."),
    "de": ("Historische Tier 1 Daten (2133 Spiele", "von Patch 26.01 bis aktuell",
           "von Patch 26.01 bis Patch 26.24", "auf Patch 26.01",
           "Nocturne im Wald: 58,0% Pr\u00e4senz und 52,8% gegl\u00e4ttete Siegquote in 43 Spielen.",
           "Siegquote 52,8% in 43 Spielen",
           "Data Dragon 16.24.1: Poppy W hat Abklingzeit 20/18/16/14/12 Sekunden und Reichweite 400."),
    "pl": ("Dane historyczne Tier 1 (2133 mecze", "od patcha 26.01 do najnowszego",
           "od patcha 26.01 do patcha 26.24", "na patchu 26.01",
           "Nocturne w d\u017cungli: obecno\u015b\u0107 58,0% oraz wyg\u0142adzony wsp\u00f3\u0142czynnik zwyci\u0119stw 52,8% w 43 grach.",
           "win rate 52,8% w 43 grach",
           "Data Dragon 16.24.1: Poppy W ma czas odnowienia 20/18/16/14/12 sekund i zasi\u0119g 400."),
    "pt": ("Dados hist\u00f3ricos Tier 1 (2133 partidas", "do patch 26.01 ao mais recente",
           "do patch 26.01 ao patch 26.24", "no patch 26.01",
           "Nocturne na selva: 58,0% de presen\u00e7a e taxa de vit\u00f3ria suavizada de 52,8% em 43 jogos.",
           "taxa de vit\u00f3ria 52,8% em 43 jogos",
           "Data Dragon 16.24.1: Poppy W tem recarga de 20/18/16/14/12 segundos e alcance 400."),
    "tr": ("Tarih\u00ee Tier 1 verileri (2133 ma\u00e7", "26.01 yamas\u0131ndan son s\u00fcr\u00fcme",
           "26.01 yamas\u0131ndan 26.24 yamas\u0131na", "26.01 yamas\u0131nda",
           "Nocturne ormanda %58,0 varl\u0131k oran\u0131 ve 43 oyun \u00fczerinden %52,8 d\u00fczeltilmi\u015f kazanma oran\u0131.",
           "43 oyun \u00fczerinden %52.8 kazanma oran\u0131",
           "Data Dragon 16.24.1: Poppy W bekleme s\u00fcresi 20/18/16/14/12 saniye ve menzili 400."),
    "vi": ("D\u1eef li\u1ec7u Tier 1 (2133 tr\u1eadn", "t\u1eeb phi\u00ean b\u1ea3n 26.01 \u0111\u1ebfn m\u1edbi nh\u1ea5t",
           "t\u1eeb phi\u00ean b\u1ea3n 26.01 \u0111\u1ebfn phi\u00ean b\u1ea3n 26.24", "\u1edf phi\u00ean b\u1ea3n 26.01",
           "Nocturne \u0111i r\u1eebng: hi\u1ec7n di\u1ec7n 58,0% v\u00e0 t\u1ef7 l\u1ec7 th\u1eafng 52,8% trong 43 tr\u1eadn.",
           "t\u1ef7 l\u1ec7 th\u1eafng 52,8% trong 43 tr\u1eadn",
           "Data Dragon 16.24.1: Poppy W h\u1ed3i chi\u00eau 20/18/16/14/12 gi\u00e2y v\u00e0 t\u1ea7m 400."),
    "ar": ("\u0628\u064a\u0627\u0646\u0627\u062a Tier 1 (2133 \u0645\u0628\u0627\u0631\u0627\u0629", "\u0645\u0646 \u0627\u0644\u0625\u0635\u062f\u0627\u0631 26.01 \u0625\u0644\u0649 \u0627\u0644\u0623\u062d\u062f\u062b",
           "\u0645\u0646 \u0627\u0644\u0625\u0635\u062f\u0627\u0631 26.01 \u0625\u0644\u0649 \u0627\u0644\u0625\u0635\u062f\u0627\u0631 26.24", "\u0641\u064a \u0627\u0644\u0625\u0635\u062f\u0627\u0631 26.01",
           "Nocturne \u0627\u0644\u062d\u0636\u0648\u0631 58.0\u066a \u0648 \u0646\u0633\u0628\u0629 \u0627\u0644\u0641\u0648\u0632 52.8\u066a \u0641\u064a 43 \u0645\u0628\u0627\u0631\u0627\u0629.", "\u0646\u0633\u0628\u0629 \u0627\u0644\u0641\u0648\u0632 52.8\u066a \u0641\u064a 43 \u0645\u0628\u0627\u0631\u0627\u0629",
           "Data Dragon 16.24.1: Poppy W \u0648\u0642\u062a \u0627\u0644\u062a\u0647\u062f\u0626\u0629 20/18/16/14/12 \u062b\u0648\u0627\u0646 \u0648 \u0627\u0644\u0645\u062f\u0649 400."),
}

_KIT_EXAMPLES = [
    "If both are ready, check the combo window. Nocturne R (Paranoia) has cooldown 160/130/100s "
    "and range 2500/3250/4000, while Orianna R (Command: Shockwave) has cooldown 110/95/80s and range 410.",
    "\ubf40\uc090 W \ucfe8\ud0c0\uc784 20\ucd08 (1\ub808\ubca8).",
    "Poppy W cooldown 20 seconds at rank 1.", "Nocturne vs. Pantheon win rate 52.8%.",
    "Nocturne presence 58% and win rate 52.8% from patch 26.01 to latest.",
    "If Poppy W is ready, Poppy W stops enemy dashes, which can interrupt Jarvan IV engage.",
    "Poppy E can stun if the target is pushed into a wall.",
    "Poppy has attack range 125 and Poppy W range 400.",
    "Nocturne R has cooldown 160/130/100s and range 2500/3250/4000. "
    "Orianna R has cooldown 110/95/80s and range 410. If both are ready, check the combo window.",
    "\u0423 \u041f\u043e\u043f\u043f\u0438 E \u043c\u043e\u0436\u0435\u0442 \u043e\u0433\u043b\u0443\u0448\u0438\u0442\u044c \u043f\u0440\u0438 \u0443\u0434\u0430\u0440\u0435 \u043e \u0441\u0442\u0435\u043d\u0443. \u0415\u0441\u043b\u0438 W \u0433\u043e\u0442\u043e\u0432\u0430, \u043f\u0440\u043e\u0432\u0435\u0440\u044c\u0442\u0435 \u043e\u043a\u043d\u043e \u0434\u043b\u044f \u0440\u0430\u0437\u043c\u0435\u043d\u0430.",
    "\ubf40\uc090 W\ub294 \uc801\uc758 \ub3cc\uc9c4\uc744 \ub9c9\uc2b5\ub2c8\ub2e4. \ubf40\uc090 E\ub294 \ubcbd\uc5d0 \ubd80\ub52a\ud788\uba74 \uae30\uc808\uc2dc\ud0ac \uc218 \uc788\uc2b5\ub2c8\ub2e4.",
    "\u30dd\u30c3\u30d4\u30fc\u306eW\u306f\u30c0\u30c3\u30b7\u30e5\u3092\u6b62\u3081\u308b\u3002\u30dd\u30c3\u30d4\u30fc\u306eE\u306f\u58c1\u306b\u5f53\u305f\u308b\u3068\u30b9\u30bf\u30f3\u3059\u308b\u3002",
    "\u6ce2\u6bd4W\u963b\u6b62\u7a81\u8fdb\u3002\u5982\u679c\u649e\u5899\uff0c\u6ce2\u6bd4E\u53ef\u4ee5\u7729\u6655\u3002",
    "Nocturne Pantheon kar\u015f\u0131s\u0131nda % 52,8 kazanma oran\u0131.",
    "\u041d\u043e\u043a\u0442\u044e\u0440\u043d \u043f\u0440\u043e\u0442\u0438\u0432 \u041f\u0430\u043d\u0442\u0435\u043e\u043d\u0430 \u0432 \u043b\u0435\u0441\u0443: \u0432\u0438\u043d\u0440\u0435\u0439\u0442 52,8% \u0437\u0430 43 \u0438\u0433\u0440\u044b.",
    "\u041f\u0440\u043e\u0442\u0438\u0432 \u041f\u0430\u043d\u0442\u0435\u043e\u043d\u0430, \u041d\u043e\u043a\u0442\u044e\u0440\u043d \u0438\u043c\u0435\u0435\u0442 43 \u0438\u0433\u0440\u044b \u0438 \u0432\u0438\u043d\u0440\u0435\u0439\u0442 52,8%.",
    "\u30ce\u30af\u30bf\u30fc\u30f3\u306e\u30d4\u30c3\u30af\u30d0\u30f358.0%\u30fb\u52dd\u738752.8%\u3002",
    "\u0424\u043b\u0430\u0439\u043a\u0432\u0435\u0441\u0442: 8 \u043a\u0430\u0440\u0442. C9: 4 maps. Cloud9: 4 maps. T1: 7 maps. G2: 3 maps.",
    "\u0414\u0436\u0430\u0440\u0432\u0430\u043d 4 R: \u0434\u0430\u043b\u044c\u043d\u043e\u0441\u0442\u044c 650. \uc790\ub974\ubc18 4\uc138 R \ucfe8\ud0c0\uc784\uc740 120/105/90\ucd08\uc785\ub2c8\ub2e4.",
]
_BAD_CLAIMS = [
    "\u0414\u0436\u0430\u0440\u0432\u0430\u043d 4 \u0438\u0433\u0440\u044b.", "\u0414\u0436\u0430\u0440\u0432\u0430\u043d 4 \u043f\u043e\u0431\u0435\u0434\u044b.", "\u0414\u0436\u0430\u0440\u0432\u0430\u043d 4 \u043a\u0430\u0440\u0442\u044b.",
    "Pantheon vs. Nocturne win rate 52.8%.", "Nocturne W range 43 games.",
    "Nocturne 43 games and Unknown win rate 52.8%.", "Nocturne win rate 52.8% and Unknown 43 games.",
    "Nocturne has 58% presence, Unknown 52.8% win rate.",
    "Poppy W cooldown 20/18/16/14/12s / E range 400.", "Poppy W cooldown 20/18/16/14/12s, whereas Unknown W range 400.",
    "Data Dragon 16.24.1 games.", "Poppy W range -400.", "Poppy W range 400 ms.", "Poppy W range 400\ucd08.",
    "Poppy E can stun if she has a shield.", "Poppy E cannot stun.", "Poppy W doesn't stop enemy dashes.",
    "Poppy Q blocks all dashes.", "Poppy W stops enemy dashes and Jarvan IV W stops enemy dashes.",
    "\ubf40\uc090 W \ucfe8\ud0c0\uc784 20\ucd08 (2\ub808\ubca8).", "Poppy W (Steadfast Presence, cooldown 20/18/16/14/12s, range 125).",
    "Jarvan IV has 400 games.", "\u0414\u0436\u0430\u0440\u0432\u0430\u043d \u0438\u043c\u0435\u0435\u0442 400 \u0438\u0433\u0440.", "\uc790\ub974\ubc18 4\uc138 400\uacbd\uae30.", "\u6ce2\u6bd4 Q \u5c04\u7a0b 400\u3002",
    "Poppy has 16.24.1 games.", "Poppy W range 125.", "Poppy W (Hammer Shock) range 400.",
    "Data Dragon 16.24.2: Poppy W range 400.", "\u041f\u043e\u043f\u043f\u0438 W HP 610.", "Poppy W range 400 seconds.",
    "\u0414\u0436\u0430\u0440\u0432\u0430\u043d \u0441\u044b\u0433\u0440\u0430\u043b 2133 \u043c\u0430\u0442\u0447\u0430.", "\uc790\ub974\ubc18 4\uc138 2133\uacbd\uae30.", "Unknown has 2133 matches.",
    "Poppy W roots.", "\u041f\u043e\u043f\u043f\u0438 W \u043e\u0431\u0435\u0437\u0434\u0432\u0438\u0436\u0438\u0432\u0430\u0435\u0442.", "\u041f\u043e\u043f\u043f\u0438 W \u0440\u0443\u0442\u0438\u0442.", "\ubf40\uc090 W\ub294 \uc18d\ubc15\ud569\ub2c8\ub2e4.", "\u6ce2\u6bd4W\u7981\u9522\u3002",
    "Poppy E always stuns.", "\u041f\u043e\u043f\u043f\u0438 E \u0433\u0430\u0440\u0430\u043d\u0442\u0438\u0440\u043e\u0432\u0430\u043d\u043d\u043e \u043e\u0433\u043b\u0443\u0448\u0430\u0435\u0442.", "\ubf40\uc090 E\ub294 \ud56d\uc0c1 \uae30\uc808\uc2dc\ud0b5\ub2c8\ub2e4.", "\u6ce2\u6bd4E\u7729\u6655\u3002",
    "Poppy W grants global vision.", "\u041f\u043e\u043f\u043f\u0438 W \u0434\u0430\u0451\u0442 \u0433\u043b\u043e\u0431\u0430\u043b\u044c\u043d\u044b\u0439 \u043e\u0431\u0437\u043e\u0440.", "\u6ce2\u6bd4W\u63d0\u4f9b\u5168\u56fe\u89c6\u91ce\u3002",
    "Poppy W stops enemy dashes, while Jarvan IV R roots.", "Poppy E stuns. Check the wall.",
    "\u041e\u043a\u043d\u043e \u0434\u043b\u044f \u043a\u043e\u043c\u0431\u043e \u043e\u0442\u043a\u0440\u044b\u0442\u043e.", "\ub51c\uad50\ud658 \ud0c0\uc774\ubc0d.", "\u6362\u8840\u7a97\u53e3\u3002", "\u30c8\u30ec\u30fc\u30c9\u30a6\u30a3\u30f3\u30c9\u30a6\u3002",
    "\u041d\u043e\u043a\u0442\u044e\u0440\u043d \u043f\u0440\u043e\u0442\u0438\u0432 \u041f\u0430\u043d\u0442\u0435\u043e\u043d\u0430: \u0432\u0438\u043d\u0440\u0435\u0439\u0442 52,8% \u0442\u043e\u043b\u044c\u043a\u043e \u0432 LCK.", "\ub179\ud134\uc740 \ud310\ud14c\uc628 \uc0c1\ub300\ub85c \uc2b9\ub960 52.8% LCK\uc5d0\uc11c\ub9cc.",
    "Nocturne has 58% presence and Unknown has 52.8% win rate.",
    "\u041d\u043e\u043a\u0442\u044e\u0440\u043d: 58% \u043f\u0440\u0438\u0441\u0443\u0442\u0441\u0442\u0432\u0438\u044f \u0438 \u041d\u0435\u0438\u0437\u0432\u0435\u0441\u0442\u043d\u044b\u0439 \u0438\u043c\u0435\u0435\u0442 \u0432\u0438\u043d\u0440\u0435\u0439\u0442 52,8%.",
    "Nocturne has 58% presence and 52.8% win rate across 44 games.",
    "Nocturne jungle 58% presence and 44 games and 52.8% win rate.",
    "Nocturne jungle presence 52.8% and win rate 58%.", "Nocturne 43games.",
    "Jarvan IV R roots for 1.5s.", "\uc790\ub974\ubc18 4\uc138 R \uc0ac\uac70\ub9ac 400.", "\uc790\ub974\ubc18 4\uc138 4.",
    "C9: 8 maps.", "Cloud9: 9 games.", "T1: 1 win.", "G2: 2 maps.",
    "Poppy W cooldown 20s at rank 2.", "Poppy W cooldown 20s at rank 1 and range 650.",
    "Poppy W range 400, while Jarvan IV R range 400.", "Poppy E can root against a wall.",
]


def _multilingual_facts():
    facts = pair()
    facts["catalog"]["Orianna"] = "Orianna"
    facts["reference_only"] = dict(build="16.24.1", kits={
        cid: _rich_kit(read_champion_kit(DEFAULT_CACHE, cid).kit) for cid in facts["catalog"]})
    facts["meta_by_role"] = {"JUNGLE": [dict(champion_id="Nocturne", games=43, wins=23, bans=5,
                                               presence_pct="58.0%", smoothed_stage_wr_pct="52.8%")]}
    facts["matchup_context"].append(dict(ally_champions=["Nocturne", "Poppy"], enemy_champions=["Pantheon", "JarvanIV"],
                                         games=43, role="MID_JGL_2V2", smoothed_stage_wr_pct="52.8%"))
    facts["scouting"] = dict(team_name="FlyQuest", maps_analyzed=8, opponents=[
        dict(team_name=name, maps_analyzed=maps) for name, maps in [("Cloud9", 4), ("T1", 7), ("G2 Esports", 3)]])
    return facts


def _multilingual_cases():
    for lang, (header, horizon, closed, single, meta, metric, kit) in _PROSE.items():
        yield lang + "-meta", True, f"{header}, {horizon}): {meta}"
        yield lang + "-bounded", True, f"{header}, {closed}): {meta}"
        yield lang + "-single", False, f"{meta.rstrip('.\u3002')} {single}."
        yield lang + "-kit", True, kit
        yield lang + "-wrong-count", False, meta.replace("43", "44")
        for i, (_, forward, reverse) in enumerate(_directions(lang)):
            yield f"{lang}-direct-{i}", True, f"{forward} {metric}"
            yield f"{lang}-reverse-{i}", False, f"{reverse} {metric}"
    for i, claim in enumerate(_KIT_EXAMPLES):
        yield f"reference-{i}", True, claim
    for i, claim in enumerate(_BAD_CLAIMS):
        yield f"adversarial-{i}", False, claim


def test_multilingual_verifier_and_mock_provider(local, real_catalog, monkeypatch, subtests):
    client, wire = local
    service = client.app.state.copilot
    facts, sources, catalog = service._evidence(None, "")
    facts.update(_multilingual_facts())
    monkeypatch.setattr(service, "_evidence", lambda *_: (facts, sources, catalog))
    for case, expected, claim in _multilingual_cases():
        with subtests.test(case=case):
            facts["meta"]["horizon"]["to_patch"] = "26.24" if case.endswith("-bounded") else None
            nested = claim
            if len(claim) > 160:
                language = case.partition("-")[0]
                nested = _PROSE[language][4] if language in _PROSE else _KIT_EXAMPLES[1]
            wire.reply = json.dumps(dict(reply=claim, proposed_actions=[dict(NAV, rationale=nested)],
                                         tactical_brief=dict(BRIEF, late_game=[nested])))
            result = ask(client, None, "Check historical records", provider="gemini")
            assert _verified(claim, facts) is expected, claim
            assert result["grounding_status"] == ("VERIFIED" if expected else "FALLBACK_DETERMINISTIC"), claim
            assert (result["reply"] == claim) is expected
            if expected:
                assert result["proposed_actions"][0]["rationale"] == nested
                assert result["tactical_brief"]["late_game"] == [nested]
            else:
                assert not result["proposed_actions"] and not result["tactical_brief"]
                assert _sanitize_proposals([dict(NAV, rationale=claim)], dict(BRIEF, late_game=[claim]),
                                           None, catalog, facts) == ([], None)


def test_local_labels_and_source_digits():
    facts = pair()
    facts["reference_only"]["build"] = "16.24.1"
    facts["workspace"].update(excluded_count=5, scores={"ally": 0, "enemy": 1}, active_brief={"version": 2})
    for text in ["\u0423\u0440\u043e\u0432\u0435\u043d\u044c 6, 5-\u043c\u0438\u043d\u0443\u0442\u043d\u044b\u0439 \u0431\u0440\u0438\u0444.", "\ub808\ubca8 6, 5\ubd84.", "\u0421\u0447\u0451\u0442 0\u20131. \u0412\u0435\u0440\u0441\u0438\u044f \u0431\u0440\u0438\u0444\u0430 2. Fearless \u0438\u0441\u043a\u043b\u044e\u0447\u0430\u0435\u0442 5.",
                 "\uc2a4\ucf54\uc5b4 0:1. \ube0c\ub9ac\ud551 \ubc84\uc804 2. \ud53c\uc5b4\ub9ac\uc2a4 \uc81c\uc678 5.", "Data Dragon 16.24.1", "\u0412\u0435\u0440\u0441\u0438\u044f 16.24.1",
                 "16.24.1 \uae30\uc900", "16.24.1\u7248\u672c", "build 16.24.1", "1\ud2f0\uc5b4", "Tier-1"]:
        assert _verified(text, facts, "5-min plan at level 6"), text
    for text in ["\u0423\u0440\u043e\u0432\u0435\u043d\u044c 7", "\ub808\ubca8 5", "\u0421\u0447\u0451\u0442 1\u20130", "\u0412\u0435\u0440\u0441\u0438\u044f \u0431\u0440\u0438\u0444\u0430 1", "Fearless \u0438\u0441\u043a\u043b\u044e\u0447\u0430\u0435\u0442 4", "16.24.1",
                 "Data Dragon 16.24.1, 16.24.1", "Data Dragon 16.24.10", "Patch 16.24.1", "\u0414\u0436\u0430\u0440\u0432\u0430\u043d 4: 4"]:
        assert not _verified(text, facts, "5-min plan at level 6"), text
    for text in ["C9", "Cloud9", "T1", "G2", "J4", "\uc790\ub974\ubc18 4\uc138", "\u0414\u0436\u0430\u0440\u0432\u0430\u043d 4",
                 "\ub808\ubca8 6", "5\ubd84", "\u0423\u0440\u043e\u0432\u0435\u043d\u044c 6", "5-\u043c\u0438\u043d\u0443\u0442\u043d\u044b\u0439 \u0431\u0440\u0438\u0444", "Tier-1", "1\ud2f0\uc5b4"]:
        assert not _verified(text, {}), text


def test_localized_stats_counts_and_role_isolation():
    facts = pair()
    facts["reference_only"]["kits"]["Poppy"].update(attackrange=125, movespeed=345, hp=610, armor=35, spellblock=32)
    facts["meta_by_role"] = {"JUNGLE": [dict(champion_id="Poppy", games=18, wins=11, bans=8,
                                                ban_rate_pct="3.4%", presence_pct="7.5%")]}
    for text in [
        "\u041f\u043e\u043f\u043f\u0438: \u0434\u0430\u043b\u044c\u043d\u043e\u0441\u0442\u044c \u0430\u0442\u0430\u043a\u0438 125, \u0441\u043a\u043e\u0440\u043e\u0441\u0442\u044c \u043f\u0435\u0440\u0435\u0434\u0432\u0438\u0436\u0435\u043d\u0438\u044f 345, \u0437\u0434\u043e\u0440\u043e\u0432\u044c\u0435 610, \u0431\u0440\u043e\u043d\u044f 35, \u0441\u043e\u043f\u0440\u043e\u0442\u0438\u0432\u043b\u0435\u043d\u0438\u0435 \u043c\u0430\u0433\u0438\u0438 32.",
        "\ubf40\uc090 \uc0ac\uac70\ub9ac 125, \uc774\ub3d9 \uc18d\ub3c4 345, \uccb4\ub825 610, \ubc29\uc5b4\ub825 35, \ub9c8\ubc95 \uc800\ud56d\ub825 32.",
        "\u30dd\u30c3\u30d4\u30fc: \u901a\u5e38\u653b\u6483\u5c04\u7a0b125\u3001\u79fb\u52d5\u901f\u5ea6345\u3001\u4f53\u529b610\u3001\u7269\u7406\u9632\u5fa135\u3001\u9b54\u6cd5\u9632\u5fa132\u3002",
        "\u6ce2\u6bd4\u653b\u51fb\u8ddd\u79bb125\uff0c\u79fb\u52a8\u901f\u5ea6345\uff0c\u751f\u547d\u503c610\uff0c\u62a4\u753235\uff0c\u9b54\u629732\u3002",
        "\u041f\u043e\u043f\u043f\u0438 \u0432 \u043b\u0435\u0441\u0443: 18 \u0438\u0433\u0440, 11 \u043f\u043e\u0431\u0435\u0434, 8 \u0431\u0430\u043d\u043e\u0432.", "\ubf40\uc090 \uc815\uae00 18\uacbd\uae30 11\uc2b9 8\ubc34.",
        "\ud3ec\uc9c0\uc158: \ubf40\uc090 \uc815\uae00 \ubc34\uc728 3.4%.", "\u30dd\u30c3\u30d4\u30fc\u306e\u30d0\u30f3\u73873.4%\u3002", "\u041f\u043e\u043f\u043f\u0438: \u0431\u0430\u043d\u0440\u0435\u0439\u0442 3,4%.",
    ]:
        assert _verified(text, facts), text
    for text in ["\u041f\u043e\u043f\u043f\u0438: \u0431\u0440\u043e\u043d\u044f 32.", "\u041f\u043e\u043f\u043f\u0438 \u0442\u043e\u043f 8 \u0431\u0430\u043d\u043e\u0432.", "\u041f\u043e\u043f\u043f\u0438 18 \u043f\u043e\u0431\u0435\u0434.", "\ubf40\uc090 18\ubc34.", "\ubf40\uc090 \ud0d1 18\uacbd\uae30.",
                 "\ubf40\uc090 W \uccb4\ub825 610.", "\ud3ec\uc9c0\uc158: \ubf40\uc090 \uc815\uae00 \ubc34\uc728 7.5%.", "\u6ce2\u6bd4W\u751f\u547d\u503c610\u3002", "\u30dd\u30c3\u30d4\u30fc\u306e\u30d0\u30f3\u73877.5%\u3002"]:
        assert not _verified(text, facts), text


def test_query_and_response_patch_scope(real_catalog):
    for language, (_, horizon, closed, single, meta, _, _) in _PROSE.items():
        phrase = next(_directions(language))[1]
        for label, expected in [(horizon, None), (closed, "26.24"), (single, "26.01")]:
            query = _matchup_query(f"{phrase} {label}", real_catalog)
            assert (query.from_patch, query.to_patch) == ("26.01", expected)
        facts = pair()
        facts["meta_by_role"] = {"JUNGLE": [dict(champion_id="Nocturne", games=43,
                                                 presence_pct="58.0%", smoothed_stage_wr_pct="52.8%")]}
        facts["meta"].update(selected_patch="26.01", patch_matches=2133)
        claim = f"{single}: {meta}"
        assert not _verified(claim, facts)
        facts["meta"]["horizon"]["to_patch"] = "26.01"
        assert _verified(claim, facts), claim


def test_real_roster_ability_fields(real_catalog):
    for champion in real_catalog.champions:
        kit = _rich_kit(read_champion_kit(DEFAULT_CACHE, champion.id).kit)
        facts = dict(catalog={champion.id: champion.name},
                     reference_only=dict(build=real_catalog.version, kits={champion.id: kit}))
        for slot, spell in kit["spells"].items():
            text = (f"Data Dragon {real_catalog.version}: {champion.name} {slot} has cooldown "
                    f"{spell['cooldown']}s and range {spell['range']}.")
            assert _verified(text, facts), (champion.id, slot)
    facts = dict(catalog={"LeeSin": "Lee Sin"}, meta_by_role={
        "JUNGLE": [dict(champion_id="LeeSin", games=43, smoothed_stage_wr_pct="52.8%")]})
    assert _verified("\u30ea\u30fc\u30fb\u30b7\u30f3\u306e\u52dd\u738752.8%\u3002", facts)


def test_architect_12lang_benchmark_and_adversarial(real_catalog):
    kits, omitted = _kit_block(DEFAULT_CACHE, real_catalog.version,
                               ["Poppy", "JarvanIV", "Nocturne", "Pantheon", "Orianna", "Rumble", "KSante"])
    facts = dict(
        catalog=dict(Poppy="Poppy", JarvanIV="Jarvan IV", Nocturne="Nocturne", Pantheon="Pantheon",
                     Orianna="Orianna", Rumble="Rumble", KSante="K'Sante"),
        meta=dict(league="ALL_TIER1", horizon=dict(effective_from_patch="26.01", to_patch=None), matches=2133,
                  scope_label="from patch 26.01 to latest in this edition"),
        meta_by_role={"JUNGLE": [dict(name="Nocturne", champion_id="Nocturne", games=43, bans=120,
                                      ban_rate_pct="5.6%", presence_pct="58.0%", smoothed_stage_wr_pct="52.8%")]},
        matchup_context=[dict(champion="Nocturne", other="Pantheon", role="JUNGLE", games=43, wins=23,
                              smoothed_stage_wr_pct="52.8%")],
        reference_only=dict(build=real_catalog.version, locale="en_US", status="ready", kits=kits, omitted_kits=omitted),
    )
    positives = [
        "Historical Tier 1 pro stage records (2133 matches, from patch 26.01 to latest in this edition): Nocturne jungle has 58.0% presence and 52.8% smoothed win rate across 43 games.",
        "Data Dragon 16.24.1: Poppy W (Steadfast Presence, cooldown 20/18/16/14/12s, range 400) stops enemy dashes, which can interrupt Jarvan IV engage; Jarvan IV R cooldown is 120/105/90s and range 650.",
        "Poppy E can stun if the target is pushed into a wall. Poppy attack range 125 and Poppy W range 400.",
        "Nocturne R has cooldown 160/130/100s and range 2500/3250/4000. Orianna R has cooldown 110/95/80s and range 410. If both ultimates are ready, check the combo window.",
        "\u041f\u043e \u0438\u0441\u0442\u043e\u0440\u0438\u0447\u0435\u0441\u043a\u0438\u043c \u0434\u0430\u043d\u043d\u044b\u043c Tier 1 (2133 \u043c\u0430\u0442\u0447\u0430, \u0441 \u043f\u0430\u0442\u0447\u0430 26.01 \u043f\u043e \u043f\u043e\u0441\u043b\u0435\u0434\u043d\u0438\u0439): \u043f\u0440\u043e\u0442\u0438\u0432 \u041f\u0430\u043d\u0442\u0435\u043e\u043d\u0430 \u0432 \u043b\u0435\u0441\u0443 \u0443 \u041d\u043e\u043a\u0442\u044e\u0440\u043d\u0430 43 \u0438\u0433\u0440\u044b \u0438 52.8% \u0441\u0433\u043b\u0430\u0436\u0435\u043d\u043d\u043e\u0433\u043e \u0432\u0438\u043d\u0440\u0435\u0439\u0442\u0430.",
        "\u041f\u043e \u0434\u0430\u043d\u043d\u044b\u043c Data Dragon 16.24.1: \u0443 \u041f\u043e\u043f\u043f\u0438 W (\u041a\u0414 20/18/16/14/12 \u0441, \u0434\u0430\u043b\u044c\u043d\u043e\u0441\u0442\u044c 400) \u043e\u0441\u0442\u0430\u043d\u0430\u0432\u043b\u0438\u0432\u0430\u0435\u0442 \u0440\u044b\u0432\u043a\u0438 \u0432\u0440\u0430\u0433\u043e\u0432, \u0430 E \u043c\u043e\u0436\u0435\u0442 \u043e\u0433\u043b\u0443\u0448\u0438\u0442\u044c \u043f\u0440\u0438 \u0443\u0434\u0430\u0440\u0435 \u043e \u0441\u0442\u0435\u043d\u0443.",
        "\u0417\u0430 \u0456\u0441\u0442\u043e\u0440\u0438\u0447\u043d\u0438\u043c\u0438 \u0434\u0430\u043d\u0438\u043c\u0438 Tier 1 (2133 \u043c\u0430\u0442\u0447\u0456, \u0437 \u043f\u0430\u0442\u0447\u0443 26.01 \u0434\u043e \u043e\u0441\u0442\u0430\u043d\u043d\u044c\u043e\u0433\u043e): \u043f\u0440\u043e\u0442\u0438 \u041f\u0430\u043d\u0442\u0435\u043e\u043d\u0430 \u0432 \u043b\u0456\u0441\u0456 \u0443 \u041d\u043e\u043a\u0442\u044e\u0440\u043d\u0430 43 \u0456\u0433\u0440\u0438 \u0442\u0430 52.8% \u0437\u0433\u043b\u0430\u0434\u0436\u0435\u043d\u043e\u0433\u043e \u0432\u0456\u043d\u0440\u0435\u0439\u0442\u0443.",
        "\uacfc\uac70 Tier 1 \ub300\ud68c \uae30\ub85d(2133\uacbd\uae30, 26.01 \ud328\uce58\ubd80\ud130 \ucd5c\uc2e0): \ub179\ud134\uc740 \ud310\ud14c\uc628 \uc0c1\ub300\ub85c \uc815\uae00\uc5d0\uc11c 43\uacbd\uae30 52.8% \ubcf4\uc815 \uc2b9\ub960\uc744 \uae30\ub85d\ud588\uc2b5\ub2c8\ub2e4.",
        "Data Dragon 16.24.1 \uae30\uc900 \ubf40\uc090 W \ucfe8\ud0c0\uc784 20/18/16/14/12\ucd08, \uc0ac\uac70\ub9ac 400\uc774\uba70 \uc801\uc758 \ub3cc\uc9c4\uc744 \ub9c9\uc2b5\ub2c8\ub2e4. \uc790\ub974\ubc18 4\uc138 R \ucfe8\ud0c0\uc784\uc740 120/105/90\ucd08\uc785\ub2c8\ub2e4.",
        "\u904e\u53bb\u306eTier 1\u516c\u5f0f\u6226\u8a18\u9332\uff082133\u8a66\u5408\u3001\u30d1\u30c3\u30c126.01\u304b\u3089\u6700\u65b0\uff09\uff1a\u30ce\u30af\u30bf\u30fc\u30f3\u306f\u30d1\u30f3\u30c6\u30aa\u30f3\u306b\u5bfe\u3057\u3066\u30b8\u30e3\u30f3\u30b0\u30eb\u306743\u8a66\u5408\u3001\u88dc\u6b63\u52dd\u738752.8%\u3067\u3059\u3002",
        "\u5386\u53f2Tier 1\u804c\u4e1a\u8d5b\u6570\u636e\uff082133\u573a\u6bd4\u8d5b\uff0c\u4ece26.01\u7248\u672c\u81f3\u6700\u65b0\uff09\uff1a\u9b54\u817e\u6253\u91ce\u5bf9\u9635\u6f58\u68ee\u517143\u573a\uff0c\u5e73\u6ed1\u80dc\u738752.8%\u3002",
        "Registros hist\u00f3ricos Tier 1 (2133 partidas, del parche 26.01 al \u00faltimo): Nocturne contra Pantheon en jungla tiene 43 partidas y 52.8% de tasa de victorias suavizada.",
        "Historique Tier 1 (2133 matchs, du patch 26.01 au dernier) : Nocturne contre Pantheon en jungle affiche 43 parties et 52.8% de taux de victoire liss\u00e9.",
        "Historische Tier-1-Daten (2133 Spiele, von Patch 26.01 bis aktuell): Nocturne gegen Pantheon im Jungle hat 43 Spiele und 52.8% gegl\u00e4ttete Siegquote.",
        "Historyczne dane Tier 1 (2133 mecze, od patcha 26.01 do najnowszego): Nocturne przeciwko Pantheon w d\u017cungli ma 43 gry i 52.8% wyg\u0142adzonego win rate.",
        "Registros hist\u00f3ricos Tier 1 (2133 partidas, do patch 26.01 ao mais recente): Nocturne contra Pantheon na selva tem 43 jogos e 52.8% de taxa de vit\u00f3ria suavizada.",
        "Ge\u00e7mi\u015f Tier 1 ma\u00e7 kay\u0131tlar\u0131 (2133 ma\u00e7, 26.01 yamas\u0131ndan son s\u00fcr\u00fcme): Nocturne ormanda Pantheon kar\u015f\u0131s\u0131nda 43 oyun ve %52.8 d\u00fczeltilmi\u015f kazanma oran\u0131na sahip.",
        "Poppy is a potent situational counter to Jarvan IV primarily through her Steadfast Presence (W). This ability creates a zone that stops dashes, allowing Poppy to negate Jarvan's gap-closing capability from his E-Q combo.",
        "\u041f\u043e\u043f\u043f\u0438 \u043f\u0440\u043e\u0442\u0438\u0432\u043e\u0434\u0435\u0439\u0441\u0442\u0432\u0443\u0435\u0442 \u0414\u0436\u0430\u0440\u0432\u0430\u043d\u0443 IV \u0431\u043b\u0430\u0433\u043e\u0434\u0430\u0440\u044f \u0435\u0451 \u0443\u043c\u0435\u043d\u0438\u044e (W). \u0421\u043f\u043e\u0441\u043e\u0431\u043d\u043e\u0441\u0442\u044c \u043e\u0441\u0442\u0430\u043d\u0430\u0432\u043b\u0438\u0432\u0430\u0435\u0442 \u0432\u0440\u0430\u0436\u0435\u0441\u043a\u0438\u0435 \u0440\u044b\u0432\u043a\u0438 \u0432\u043e\u043a\u0440\u0443\u0433 \u043d\u0435\u0451, \u0447\u0442\u043e \u043f\u043e\u0437\u0432\u043e\u043b\u044f\u0435\u0442 \u043f\u0440\u0435\u0440\u044b\u0432\u0430\u0442\u044c \u0441\u0432\u044f\u0437\u043a\u0443 \u0414\u0436\u0430\u0440\u0432\u0430\u043d\u0430 (E) + (Q).",
        "\u0412\u043e\u0442 \u0430\u043a\u0442\u0443\u0430\u043b\u044c\u043d\u044b\u0435 \u0434\u0430\u043d\u043d\u044b\u0435 \u043f\u043e \u043b\u0435\u0441\u043d\u0438\u043a\u0430\u043c \u0434\u043b\u044f ALL_TIER1 \u0441 \u043f\u0430\u0442\u0447\u0430 26.01 \u043f\u043e latest \u0432 \u044d\u0442\u043e\u0439 \u0440\u0435\u0434\u0430\u043a\u0446\u0438\u0438 (\u0432\u0441\u0435\u0433\u043e 2133 \u043c\u0430\u0442\u0447\u0430).",
    ]
    negatives = [
        "Poppy is a counter to Jarvan IV through her Steadfast Presence (W). This ability roots enemies.",
        "Poppy and Jarvan IV both have W. This ability stops dashes.",
        "\ud310\ud14c\uc628\uc740 \ub179\ud134 \uc0c1\ub300\ub85c \uc815\uae00\uc5d0\uc11c 43\uacbd\uae30 52.8% \ubcf4\uc815 \uc2b9\ub960\uc744 \uae30\ub85d\ud588\uc2b5\ub2c8\ub2e4.",
        "\ub179\ud134 \uc0c1\ub300\ub85c \ud310\ud14c\uc628\uc740 \uc815\uae00\uc5d0\uc11c 43\uacbd\uae30 52.8% \ubcf4\uc815 \uc2b9\ub960\uc744 \uae30\ub85d\ud588\uc2b5\ub2c8\ub2e4.",
        "\u30d1\u30f3\u30c6\u30aa\u30f3\u306f\u30ce\u30af\u30bf\u30fc\u30f3\u306b\u5bfe\u3057\u3066\u30b8\u30e3\u30f3\u30b0\u30eb\u306743\u8a66\u5408\u3001\u88dc\u6b63\u52dd\u738752.8%\u3067\u3059\u3002",
        "Pantheon ormanda Nocturne kar\u015f\u0131s\u0131nda 43 oyun ve %52.8 kazanma oran\u0131na sahip.",
        "\u041f\u0440\u043e\u0442\u0438\u0432 \u041d\u043e\u043a\u0442\u044e\u0440\u043d\u0430 \u0432 \u043b\u0435\u0441\u0443 \u0443 \u041f\u0430\u043d\u0442\u0435\u043e\u043d\u0430 43 \u0438\u0433\u0440\u044b \u0438 52.8% \u0441\u0433\u043b\u0430\u0436\u0435\u043d\u043d\u043e\u0433\u043e \u0432\u0438\u043d\u0440\u0435\u0439\u0442\u0430.",
        "\u0423 \u0414\u0436\u0430\u0440\u0432\u0430\u043d\u0430 IV 400 \u0438\u0433\u0440.",
        "\uc790\ub974\ubc18 4\uc138\ub294 400\uacbd\uae30\ub97c \uce58\ub800\uc2b5\ub2c8\ub2e4.",
        "\u6ce2\u6bd4 Q \u5c04\u7a0b 400\u3002",
        "Poppy has 16.24.1 games.",
        "\u041f\u043e\u043f\u043f\u0438 W \u043e\u0431\u0435\u0437\u0434\u0432\u0438\u0436\u0438\u0432\u0430\u0435\u0442 \u0432\u0440\u0430\u0433\u043e\u0432.",
        "\ubf40\uc090 W\ub294 \uc801\uc744 \uc18d\ubc15\ud569\ub2c8\ub2e4.",
        "\u041f\u043e\u043f\u043f\u0438 E \u0433\u0430\u0440\u0430\u043d\u0442\u0438\u0440\u043e\u0432\u0430\u043d\u043d\u043e \u043e\u0433\u043b\u0443\u0448\u0430\u0435\u0442 \u0446\u0435\u043b\u044c.",
        "Poppy E always stuns the target.",
        "\u041d\u043e\u043a\u0442\u044e\u0440\u043d \u043f\u0440\u043e\u0442\u0438\u0432 \u041f\u0430\u043d\u0442\u0435\u043e\u043d\u0430 \u0432 \u043b\u0435\u0441\u0443 52.8% \u0432\u0438\u043d\u0440\u0435\u0439\u0442 \u043d\u0430 \u043f\u0430\u0442\u0447\u0435 26.01.",
        "\u0423 \u041f\u043e\u043f\u043f\u0438 W (\u041a\u0414 20/18/16/14/12 \u0441) \u043e\u0441\u0442\u0430\u043d\u0430\u0432\u043b\u0438\u0432\u0430\u0435\u0442 \u0440\u044b\u0432\u043a\u0438, \u0430 Q \u043e\u0433\u043b\u0443\u0448\u0430\u0435\u0442 \u0432\u0440\u0430\u0433\u043e\u0432.",
        "\ubf40\uc090 W \uc0ac\uac70\ub9ac 400\uc774\uba70 \uc801\uc744 \uc18d\ubc15\ud569\ub2c8\ub2e4.",
    ]
    for text in positives:
        assert _verified(text, facts), text
    for text in negatives:
        assert not _verified(text, facts), text
