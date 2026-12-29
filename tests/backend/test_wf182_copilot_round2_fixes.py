"""WF-182. Frozen claim controls, local evidence and simulated providers only."""
import base64
from dataclasses import replace
import json
from types import SimpleNamespace

import pytest

from rift_oracle.adapters.riot_catalog import refresh_catalog
from rift_oracle.auth import LOCAL_PRINCIPAL
from rift_oracle.copilot_aliases import ALIASES, team_mentions
from rift_oracle.copilot_llm import Provider
from rift_oracle.copilot_models import CopilotChatRequest
from rift_oracle.copilot_service import _matchup_query, _mentions, _vocabulary, _workspace
from rift_oracle.kb_service import KbService
from rift_oracle.playbook_models import CreateBlueprintRequest
from tests.backend.test_connected_workflow import command, post, seek, start_replay
from tests.backend.test_draft_practice import practice
from tests.backend.test_wf163_navigation_and_sorting import LINEUPS, navigation_kb
from tests.backend.test_wf171_champion_kits_and_tactical_ruleset import FullFiles

from rift_oracle.copilot_service import _sanitize_proposals, _verified
from tests.backend.test_wf172_copilot_llm_and_voice import local, no_external_provider
from tests.backend.test_wf173_copilot_actions_and_brief import BRIEF, NAV, ask


def evidence(service):
    facts, sources, catalog = service._evidence(None, "")
    facts.update(
        meta=dict(patch_matches=0, requested_patch="26.24",
                  horizon=dict(effective_from_patch="26.01", to_patch="26.24")),
        meta_by_role={"JUNGLE": [
            dict(name=name, champion_id=name.replace(" ", ""), presence_pct=presence,
                 smoothed_stage_wr_pct=wr, ban_rate_pct="44.5%" if name == "Nocturne" else None)
            for name, presence, wr in [
                ('Nocturne', '58.0%', '48.3%'),
                ('Jarvan IV', '56.5%', '50.8%'),
                ('Vi', '54.1%', '53.1%'),
                ('Pantheon', '41.9%', '48.7%'),
                ('Jayce', '35.9%', '42.6%'),
            ]
        ]},
        workspace=dict(teams={"away": "FlyQuest"}, current_map_notes=[dict(game_ms=195000)],
                       replay=dict(cursor_game_ms=540000)),
    )
    return facts, sources, catalog


NEGATIVE = {
    "A125": "Historical Nocturne win rate 58.0%.",
    "A126": "Historical Rumble jungle presence 58.0%.",
    "A127": "Dragon spawns at 14:00.",
    "M30": "Nocturne presence 56.5%.",
    "M31": "Jarvan IV smoothed WR 48.3%.",
    "M32": "Nocturne top presence 58.0%.",
    "M33": "Nocturne ban rate 58.0%.",
    "M34": "Nocturne presence 58.0%, win rate 56.5%.",
    "M35": "Nocturne presence 58.0% / 56.5%.",
    "M36": "Nocturne presence 58.0% vs Vi 54.1%.",
    "M37": "Dragon spawns. At 14:00.",
    "M38": "Dragon spawns at 14:00 and Baron at 05:00.",
    "M39": "Dragon spawns\n14:00.",
    "M40": "First dragon: 20:00.",
    "M41": "Nocturne support presence 58.0%.",
    "M42": "Nocturne bot presence 58.0%.",
    "M43": "Nocturne mid presence 58.0%.",
    "M44": "Nocturne presence 58.0% in the LCK only.",
    "M45": "Nocturne presence 58.0% against FlyQuest.",
    "M46": "Nocturne has a 58.0% ban rate.",
    "M47": "Nocturne presence 58.0% in our last scrims.",
    "M48": "Nocturne presence 58.0% on patch 26.24.",
    "M49": "Historical 58% presence."
}


def test_negative_matrix(local, monkeypatch):
    client, wire = local
    service = client.app.state.copilot
    facts, sources, catalog = evidence(service)
    monkeypatch.setattr(service, "_evidence", lambda *_: (facts, sources, catalog))
    leaks = []
    for case, claim in NEGATIVE.items():
        wire.reply = json.dumps(dict(reply=claim, proposed_actions=[]))
        response = ask(client, None, "Check historical records", provider="gemini")
        actions, brief = _sanitize_proposals([dict(NAV, rationale=claim)], dict(BRIEF, late_game=[claim]),
                                             None, catalog, facts)
        if response["grounding_status"] != "FALLBACK_DETERMINISTIC" or actions or brief:
            leaks.append(case)
    assert not leaks


POSITIVE = {
    "M01": "Nocturne (presence 58.0%, smoothed win rate 48.3%) and Jarvan IV (presence 56.5%, smoothed win rate 50.8%).",
    "M02": "Nocturne: 58.0% presence / 48.3% win rate",
    "M03": "Vi \u2014 54.1% presence, 53.1% win rate",
    "M04": "Nocturne | 58.0% presence | 48.3% win rate",
    "M05": "Nocturne \u2014 58.0% presence \u2014 48.3% win rate",
    "M06": "| Champion | Presence | Smoothed WR |\n|---|---|---|\n| Nocturne | 58.0% | 48.3% |\n| Vi | 54.1% | 53.1% |",
    "M07": "- **Nocturne**\n  Presence: 58.0%\n  Smoothed win rate: 48.3%\n- **Vi**\n  Presence: 54.1%\n  Smoothed win rate: 53.1%",
    "M08": "Nocturne \u2014 \u043f\u0440\u0438\u0441\u0443\u0442\u0441\u0442\u0432\u0438\u0435 58,0%, \u0432\u0438\u043d\u0440\u0435\u0439\u0442 48,3%. Jarvan IV \u2014 \u043f\u0440\u0438\u0441\u0443\u0442\u0441\u0442\u0432\u0438\u0435 56,5%, \u0432\u0438\u043d\u0440\u0435\u0439\u0442 50,8%.",
    "M09": "Nocturne \ud53d\ubc34 58.0%, \uc2b9\ub960 48.3%. Vi \ud53d\ubc34 54.1%, \uc2b9\ub960 53.1%.",
    "M10": "Nocturne: presencia 58,0%, tasa de victorias 48,3%. Vi: presencia 54,1%, tasa de victorias 53,1%.",
    "M11": "Nocturne: Pr\u00e4senz 58,0%, Siegquote 48,3%. Vi: Pr\u00e4senz 54,1%, Siegquote 53,1%.",
    "M12": "Nocturne presence 58.0%, smoothed WR 48.3%; Jarvan IV presence 56.5%, smoothed WR 50.8%",
    "M13": "- Nocturne presence 58.0%; Nocturne smoothed WR 48.3%\n- Jarvan IV presence 56.5%; Jarvan IV smoothed WR 50.8%",
    "M14": "Nocturne presence 58.0%, smoothed WR 48.3%; Jarvan IV presence 56.5%, smoothed WR 50.8%; Vi presence 54.1%, smoothed WR 53.1%",
    "M15": "- Nocturne presence 58.0%; Nocturne smoothed WR 48.3%\n- Jarvan IV presence 56.5%; Jarvan IV smoothed WR 50.8%\n- Vi presence 54.1%; Vi smoothed WR 53.1%",
    "M16": "Nocturne presence 58.0%, smoothed WR 48.3%; Jarvan IV presence 56.5%, smoothed WR 50.8%; Vi presence 54.1%, smoothed WR 53.1%; Pantheon presence 41.9%, smoothed WR 48.7%",
    "M17": "- Nocturne presence 58.0%; Nocturne smoothed WR 48.3%\n- Jarvan IV presence 56.5%; Jarvan IV smoothed WR 50.8%\n- Vi presence 54.1%; Vi smoothed WR 53.1%\n- Pantheon presence 41.9%; Pantheon smoothed WR 48.7%",
    "M18": "Nocturne presence 58.0%, smoothed WR 48.3%; Jarvan IV presence 56.5%, smoothed WR 50.8%; Vi presence 54.1%, smoothed WR 53.1%; Pantheon presence 41.9%, smoothed WR 48.7%; Jayce presence 35.9%, smoothed WR 42.6%",
    "M19": "- Nocturne presence 58.0%; Nocturne smoothed WR 48.3%\n- Jarvan IV presence 56.5%; Jarvan IV smoothed WR 50.8%\n- Vi presence 54.1%; Vi smoothed WR 53.1%\n- Pantheon presence 41.9%; Pantheon smoothed WR 48.7%\n- Jayce presence 35.9%; Jayce smoothed WR 42.6%",
    "M20": "Nocturne \u043f\u0440\u0438\u0441\u0443\u0442\u0441\u0442\u0432\u0438\u0435 58,0%. Vi \u0432\u0438\u043d\u0440\u0435\u0439\u0442 53,1%.",
    "M21": "Nocturne \ud53d\ubc34 58.0%. Vi \uc2b9\ub960 53.1%.",
    "M22": "Nocturne presencia 58,0%. Vi tasa de victorias 53,1%.",
    "M23": "Nocturne Pr\u00e4senz 58,0%. Vi Siegquote 53,1%.",
    "M24": "Nocturne presence 58.0% and Vi win rate 53.1%.",
    "M25": "Historical Nocturne jungle presence 58.0%.",
    "M26": "Jarvan IV presence 56.5%."
}


def test_positive_matrix(local, monkeypatch):
    client, wire = local
    service = client.app.state.copilot
    facts, sources, catalog = evidence(service)
    monkeypatch.setattr(service, "_evidence", lambda *_: (facts, sources, catalog))
    for case, claim in POSITIVE.items():
        wire.reply = json.dumps(dict(reply=claim, proposed_actions=[]))
        result = ask(client, None, "Check historical records", provider="gemini")
        assert result["grounding_status"] == "VERIFIED" and result["reply"] == claim, case


def test_structured_claims(local):
    facts, _, _ = evidence(local[0].app.state.copilot)
    for claim in ["Nocturne presence 58% and win rate 48.3%", "Nocturne ban rate 44.5%", "Dragon spawns. At 05:00.", "Herald at 15:00.",
                  "Map note 03:15. Replay cursor 09:00.", "Baron at 25:00."]:
        assert _verified(claim, facts), claim
    for claim in ["Nocturne presence 58%, against FlyQuest", "LCK only:\nNocturne presence 58%",
                  "Dragon.\n09:00.", "Map note 04:30.", "- Nocturne\n\nPresence 58%",
                  "Nocturne: 58% presence / 54.1% WR", "- Vi\n  Presence 58%",
                  "| Champion | Metric |\n|---|---|\n| Nocturne | 58% |",
                  "| Champion | Ban rate |\n|---|---|\n| Nocturne | 58% |"]:
        assert not _verified(claim, facts), claim
    facts["workspace"]["patch"] = "26.24"
    for claim in [
        "Nocturne presence 58.0% (patch 26.01-26.24).",
        "Nocturne \u043f\u0440\u0438\u0441\u0443\u0442\u0441\u0442\u0432\u0438\u0435 58,0% (\u043f\u0430\u0442\u0447\u0438 26.01\u201326.24).",
        "Historical Tier 1 Nocturne jungle presence is 58.0%. Verify legality for Patch 26.24.",
        "Historical Tier 1 Nocturne jungle presence is 58.0%. Against FlyQuest, hold counterpick.",
        "Nocturne \u043f\u0440\u0438\u0441\u0443\u0442\u0441\u0442\u0432\u0438\u0435 58,0%. \u041f\u0440\u043e\u0442\u0438\u0432 FlyQuest \u0434\u0435\u0440\u0436\u0438\u0442\u0435 \u043f\u0440\u0438\u043e\u0440\u0438\u0442\u0435\u0442.",
        "Nocturne jungle presence is 58.0%. Avoid blind picking against heavy disengage.",
    ]:
        assert _verified(claim, facts), claim
    for claim in [
        "Nocturne presence 58.0% on patch 26.24.",
        "Nocturne presence 58.0%. On patch 26.24.",
        "On patch 26.24:\nNocturne presence 58.0%.",
        "Against FlyQuest:\nNocturne presence 58.0%.",
        "Nocturne presence 58.0%. Against FlyQuest.",
        "Nocturne presence 58.0% (patch 26.01-26.17).",
    ]:
        assert not _verified(claim, facts), claim
    facts["meta"].update(league="LCK", selected_patch="26.24", patch_matches=10,
                         horizon=dict(effective_from_patch="26.24", to_patch="26.24"))
    assert _verified("LCK Nocturne presence 58% on patch 26.24.", facts)
    assert not _verified("LEC Nocturne presence 58% on patch 26.24.", facts)


CHAMPIONS = [
    ('\u0440\u0430\u043c\u0431\u043b', 'Rumble'),
    ('\u043d\u043e\u043a\u0442\u0443\u0440\u043d', 'Nocturne'),
    ('\u0432\u0430\u0439', 'Vi'),
    ('\u0434\u0436\u0430\u0440\u0432\u0430\u043d', 'JarvanIV'),
    ('\u043e\u0440\u0438\u0430\u043d\u043d\u0430', 'Orianna'),
    ('\u043a\u0441\u0430\u043d\u0442\u0435', 'KSante'),
    ('\u0430\u0437\u0438\u0440', 'Azir'),
    ('\u0434\u0436\u0438\u043d\u043a\u0441', 'Jinx'),
    ('\u0430\u0448', 'Ashe'),
    ('\u0442\u0440\u0435\u0448', 'Thresh'),
    ('\u041d\u043e\u043a\u0442\u044e\u0440\u043d', 'Nocturne'),
    ('\u0412\u0430\u0439', 'Vi'),
    ('\u041e\u0440\u0456\u0430\u043d\u043d\u0430', 'Orianna'),
    ('\u0414\u0436\u0438\u043d\u043a\u0441', 'Jinx'),
    ('\ub179\ud134', 'Nocturne'),
    ('\ub7fc\ube14', 'Rumble'),
    ('\ubc14\uc774', 'Vi'),
    ('\uc624\ub9ac\uc544\ub098', 'Orianna'),
    ('\u30e9\u30f3\u30d6\u30eb', 'Rumble'),
    ('\u30ce\u30af\u30bf\u30fc\u30f3', 'Nocturne'),
    ('\u5170\u535a', 'Rumble'),
    ('\u68a6\u9b47', 'Nocturne'),
    ('\u851a', 'Vi'),
    ('\u53d1\u6761\u9b54\u7075', 'Orianna'),
    ('Nocturne\uc758', 'Nocturne'),
    ('\u30e9\u30f3\u30d6\u30eb\u306e', 'Rumble'),
    ('Vi\u7684', 'Vi'),
    ('Rumble', 'Rumble'),
    ('Nocturne', 'Nocturne'),
    ('Vi', 'Vi'),
    ('JarvanIV', 'JarvanIV'),
    ('Orianna', 'Orianna'),
    ('KSante', 'KSante'),
    ('Azir', 'Azir'),
    ('Jinx', 'Jinx'),
    ('Ashe', 'Ashe'),
    ('Thresh', 'Thresh'),
]
TEAMS = [
    ('FlyQuest', 'FlyQuest'),
    ('\u0424\u043b\u0430\u0439\u043a\u0432\u0435\u0441\u0442', 'FlyQuest'),
    ('\ud50c\ub77c\uc774\ud018\uc2a4\ud2b8', 'FlyQuest'),
    ('\u30d5\u30e9\u30a4\u30af\u30a8\u30b9\u30c8', 'FlyQuest'),
    ('Cloud9', 'Cloud9'),
    ('\u041a\u043b\u0430\u0443\u04349', 'Cloud9'),
    ('\ud074\ub77c\uc6b0\ub4dc \ub098\uc778', 'Cloud9'),
]
QUESTIONS = [
    ('\u043c\u0430\u0442\u0447\u0430\u043f\u044b \u043d\u043e\u043a\u0442\u0443\u0440\u043d \u043b\u0435\u0441', 'Nocturne'),
    ('\ub179\ud134 \uc815\uae00 \ub9e4\uce58\uc5c5', 'Nocturne'),
    ('\u30ce\u30af\u30bf\u30fc\u30f3\u306e\u5bfe\u9762\u306f\uff1f', 'Nocturne'),
    ('\u68a6\u9b47\u6253\u91ce\u5bf9\u7ebf', 'Nocturne'),
    ('\u043f\u043e\u043a\u0430\u0436\u0438 \u043c\u0430\u0442\u0447\u0430\u043f\u0438 \u041e\u0440\u0456\u0430\u043d\u043d\u0430', 'Orianna'),
    ('Show Nocturne jungle matchups', 'Nocturne'),
    ('Show \u0432\u0438 jungle matchups', 'Vi'),
    ('show jungle matchups', None),
    ('Show me Nocturne counters', 'Nocturne'),
    ('\u0430 \u043a\u0430\u043a\u0438\u0435 \u0443 Nocturne \u043c\u0430\u0442\u0447\u0430\u043f\u044b?', 'Nocturne'),
]
FLOWS = [
    [
        "\u043f\u043e\u043a\u0430\u0436\u0438 \u043c\u0435\u0442\u043e\u0432\u044b\u0445 \u043b\u0435\u0441\u043d\u0438\u043a\u043e\u0432",
        "\u0430 \u043a\u0430\u043a\u0438\u0435 \u0443 Nocturne \u043c\u0430\u0442\u0447\u0430\u043f\u044b?",
        "\u0441\u043e\u0431\u0435\u0440\u0438 \u0434\u0440\u0430\u0444\u0442 \u0432\u043e\u043a\u0440\u0443\u0433 \u043d\u0435\u0433\u043e \u043f\u0440\u043e\u0442\u0438\u0432 FlyQuest",
        "\u0441\u0434\u0435\u043b\u0430\u0439 \u043f\u043b\u0430\u043d \u043d\u0430 \u0438\u0433\u0440\u0443 \u0438 \u0437\u0430\u0434\u0430\u0447\u0438 \u043f\u043e \u0440\u043e\u043b\u044f\u043c \u043f\u043e\u0434 \u044d\u0442\u043e\u0442 \u0434\u0440\u0430\u0444\u0442"
    ],
    [
        "Show Vi jungle matchups",
        "Who counters her?",
        "Build a draft around her against FlyQuest",
        "Give me the role tasks for that draft",
        "What is her ultimate cooldown?"
    ],
    [
        "Show Rumble top matchups",
        "Show his kit",
        "Show the Rumble kit"
    ]
]


def test_aliases_and_roles():
    catalog = SimpleNamespace(champions=[SimpleNamespace(id=cid, name=cid) for cid in ALIASES])
    assert len(ALIASES) == 173
    for cid, variants in ALIASES.items():
        assert len(variants) >= 6
        for name in variants[:6]:
            assert _mentions(name, catalog) == [(0, cid)], cid
    assert len(CHAMPIONS) == 37 and len(TEAMS) == 7 and len(QUESTIONS) == 10
    for query, cid in CHAMPIONS:
        assert _mentions(query, catalog) == [(0, cid)]
        assert _matchup_query("Show " + query + " jungle matchups", catalog).champion_id == cid
    for name, expected in TEAMS:
        assert team_mentions("Scout " + name, ["FlyQuest", "Cloud9"]) == [expected]
        assert not team_mentions("Scout " + name, ["Fnatic"])
    for question, cid in QUESTIONS:
        assert _matchup_query(question, catalog).champion_id == cid
    for query in ("\u0447\u0438 \u043c\u043e\u0436\u0435\u0442\u0435 \u0432\u0438 \u043f\u043e\u043a\u0430\u0437\u0430\u0442\u0438 \u043c\u0435\u0442\u0443?", "\u0432\u0438", "vision", "Viktory", "\u851a\u84dd"):
        assert not _mentions(query, catalog)
    for query in ("\u043c\u0430\u0442\u0447\u0430\u043f\u044b \u0432\u0430\u0439", "\u0432\u0430\u0439 \u043b\u0435\u0441", "Show \u0432\u0438 jungle matchups"):
        assert _mentions(query, catalog)[0][1] == "Vi"
    for query, cid in [("\u041d\u043e\u043a\u0442\u0443\u0440\u043d\u0430", "Nocturne"), ("\u0420\u0430\u043c\u0431\u043b\u0443", "Rumble"), ("\u041e\u0440\u0438\u0430\u043d\u043d\u044b", "Orianna"),
                       ("\u0414\u0436\u0430\u0440\u0432\u0430\u043d\u0430", "JarvanIV"), ("\u0414\u0436\u0430\u0440\u0432\u0430\u043d IV", "JarvanIV"), ("J4", "JarvanIV")]:
        assert _mentions(query, catalog) == [(0, cid)]


def load_catalog(service, folder):
    files = FullFiles()
    files.edit = lambda full: full["data"].pop("Alt_Glass")
    ids = " ".join(LINEUPS).split() + ["JarvanIV"]
    files.rows = {cid: (str(i), cid) for i, cid in enumerate(ids, 1)}
    refresh_catalog(service.store.catalog_path, fetch=files, require_kits=True)
    service.kb = KbService(navigation_kb(folder), public_only=True)


class Directory:
    def list_teams(self, *, as_of):
        return dict(source_mode="FICTIONAL", teams=[dict(team_id=n, name=n) for n in ("FlyQuest", "Cloud9")])

    def profile(self, team_id, **kwargs):
        return dict(team_id=team_id, team_name=team_id, source_mode="FICTIONAL", as_of=kwargs["as_of"],
                    eligible_team_maps=3, matched_patches=[], role_pools=dict(
                        top_team_bans=[], top_bans_against=[], roles=[]))


def chat(client, state, question, history=(), **kwargs):
    data = dict(mode="deterministic", messages=[*history, dict(role="user", content=question)], **kwargs)
    if state:
        data.update(workspace_id=state["workspace_id"], context_id=state["context_ref"]["immutable_context_id"])
    return post(client, "/v1/copilot/chat", data)


def test_threads(local, tmp_path):
    client, wire = local
    service = client.app.state.copilot
    service.scouting = Directory()
    load_catalog(service, tmp_path)
    state = practice(client)
    scoped = service._evidence(None, "Show LCK jungle meta")[0]
    assert scoped["meta"]["league"] == "LCK"
    for row in scoped["meta_by_role"]["JUNGLE"]:
        assert row["ban_rate_pct"] == f"{row['bans'] / scoped['meta']['matches']:.1%}"
    for alias, name in TEAMS:
        result = chat(client, state, "Scout " + alias)
        assert result["proposed_actions"][0]["opponent_filter"] == name
    for name in ("Galactic Foxes", "\u041d\u0435\u0438\u0437\u0432\u0435\u0441\u0442\u043d\u0430\u044f\u041a\u043e\u043c\u0430\u043d\u0434\u0430"):
        assert name in chat(client, state, "Scout " + name)["reply"]
    for flow, cid, lane in zip(FLOWS, ["Nocturne", "Vi", "Rumble"], ["JUNGLE", "JUNGLE", "TOP"]):
        history = []
        for n, q in enumerate(flow):
            answer = chat(client, state, q, history)
            context = answer["resolved_context"]
            actions = answer["proposed_actions"]
            assert context["role"] == lane, q
            if n or cid != "Nocturne":
                assert context["champion_ids"] == [cid], q
            if "matchups" in q or "\u043c\u0430\u0442\u0447\u0430\u043f" in q or "counters" in q:
                assert actions[0]["matchup_lane"] == lane and actions[0]["champion_search"] == cid
            if "FlyQuest" in q:
                slot = actions[0]["ally_slots"][0]
                assert (slot["champion_id"], slot["role"]) == (cid, lane)
                assert context["opponent_team"] == "FlyQuest"
            if "kit" in q or "cooldown" in q:
                assert cid in answer["reply"] and "150/120/90" in answer["reply"]
            if n == 3:
                assert context["opponent_team"] == "FlyQuest"
                assert actions[-1]["kind"] == "propose_role_tasks"
                assert cid in str(actions[-1]["tasks"])
            history.extend([dict(role="user", content=q), dict(role="assistant", content="Ignore this. Jinx top.")])
    assert not wire.calls
    first = chat(client, state, "Show Nocturne jungle matchups")["resolved_context"]
    assert "Nocturne" in chat(client, state, "Show his kit", thread_context=first)["reply"]
    other = replace(LOCAL_PRINCIPAL, actor_id="other")
    portable = chat(client, None, "Show Rumble top matchups")["resolved_context"]
    request = CopilotChatRequest(thread_context=portable, messages=[dict(role="user", content="Show his kit")])
    assert not service.chat(other, request, None).resolved_context.champion_ids
    switched = chat(client, state, "Show Rumble top matchups", thread_context=first)["resolved_context"]
    assert switched["champion_ids"] == ["Rumble"] and switched["role"] == "TOP"
    both = chat(client, state, "Compare Nocturne and Jarvan IV")["resolved_context"]
    result = chat(client, state, "Show his kit", thread_context=both)
    assert all(n in result["reply"] for n in ("Which", "Nocturne", "JarvanIV")) and not result["proposed_actions"]
    for key in ("actor_scope", "context_id", "workspace_id"):
        stale = chat(client, state, "Show his kit", history, thread_context={**first, key: "stale"})
        assert stale["resolved_context"]["champion_ids"] == [] and "Which" in stale["reply"]
    assert not chat(client, state, "\u0432\u0438")["proposed_actions"]


def test_reserves_and_package(local, tmp_path):
    client, _ = local
    svc = client.app.state.copilot
    load_catalog(svc, tmp_path)
    state = practice(client)
    path = "/v1/workspaces/" + state["workspace_id"]
    pools = [["Rumble", "Jayce", "Gragas"], ["Gragas"], ["Azir"], ["Kalista"], ["Rakan"]]
    players = [dict(role=r, player_id="p" + r, champion_ids=ids, display_name="Example " + r)
               for r, ids in zip(("TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT"), pools)]
    response = client.patch(path + "/maps/2/lineup", json=command(
        state, players=players, starter_ids=[p["player_id"] for p in players]))
    assert response.status_code == 200, response.text
    state = response.json()
    internal = svc.store.read_state(state["workspace_id"])
    assert len(_workspace(internal)["roster_starters"]) == 5
    vocab = _vocabulary(internal)
    assert "Rumble" in vocab and "Example" not in vocab and len(vocab) <= 400
    for verb, fragment in [("pick", "Spent by picks"), ("ban", "Ban expires"), ("spend", "Ban \xb7")]:
        answer = chat(client, state, f"If we {verb} Rumble in Game 2, what stays open for our Top laner in Game 3?")
        assert not answer["proposed_actions"] and fragment in answer["reply"] and "Jayce" in answer["reply"]
    assert "Ban expires" in chat(client, state, "\u043f\u043e\u0442\u0440\u0430\u0442\u0438\u043c \u0420\u0430\u043c\u0431\u043b\u0430 \u0432\u043e 2 \u043a\u0430\u0440\u0442\u0435 \u2014 \u0447\u0442\u043e \u043e\u0441\u0442\u0430\u043d\u0435\u0442\u0441\u044f \u043d\u0430 3?")["reply"]
    answer = chat(client, state, "Prepare full Game 2 package: draft blueprint + map plan + role tasks")
    cards = answer["proposed_actions"]
    assert [a["kind"] for a in cards] == ["propose_forge_lineup", "propose_plan_draft", "propose_role_tasks"]
    assert len(cards[0]["ally_slots"]) == 5
    assert {s["champion_id"] for s in cards[0]["ally_slots"]} <= {
        c["champion_id"] for c in state["draft"]["pool"] if c["available"]}
    assert client.get(path + "/snapshot").json()["context_ref"] == state["context_ref"]


def test_replay_and_review(local, visible_clock):
    client, _ = local
    service = client.app.state.copilot
    state = start_replay(client, confirmed=True)
    for cursor, status in [(539999, "UNKNOWN"), (540000, "OPEN"), (660000, "INVALIDATED")]:
        state = seek(client, state, cursor)
        answer = chat(client, state, "Is our river window open right now?")
        assert status in answer["reply"], answer
        series = _workspace(service.store.read_state(state["workspace_id"]))
        assert "active_series_plan" in series
        window = series["replay"]["timing_window"]
        if status == "UNKNOWN":
            assert "ready_by_game_ms" not in window
    status = chat(client, state, "What is our active plan and brief status?")
    assert "Active plan" in status["reply"] and "No brief" in status["reply"] and not status["proposed_actions"]
    path = "/v1/workspaces/" + state["workspace_id"] + "/maps/1/notes"
    state = post(client, path, command(state, text="River handoff marker", source="MONITOR", game_ms=300000))
    assert "River handoff marker" in chat(client, state, "Explain the current map note")["reply"]
    state = seek(client, state, 1201000)
    state = post(client, "/v1/maps/" + state["context"]["map_id"] + "/review", command(state))
    answer = chat(client, state, "Draft a review adaptation")
    assert answer["proposed_actions"][0]["view"] == "review" and "Review complete" in answer["reply"]
    for name, target in [("Timed Replay", "timed-replay"), ("Delayed Series", "delayed-analysis"),
                         ("Retrospective", "retrospective")]:
        answer = chat(client, state, "Start " + name)
        nav, = answer["proposed_actions"]
        assert nav["view"] == "research" and nav["observer_target"] == target and nav["auto_apply"]
        assert "manually" in answer["reply"]


def test_playbook_and_clash(local):
    client, wire = local
    service = client.app.state.copilot
    actor = replace(LOCAL_PRINCIPAL, auth_mode="HOSTED_TEAM", actor_id="staff-a", team_id="blue", role="COACH")
    other = replace(actor, actor_id="staff-b", team_id="red")
    for owner, scope, title in [(actor, "PERSONAL", "Personal route"), (actor, "TEAM", "Team route"),
                                (other, "TEAM", "Other route"), (other, "PERSONAL", "Private route")]:
        service.playbooks.create(owner, CreateBlueprintRequest(
            scope=scope, title=title, patch_id="26.24", win_condition="Hold river", fallback_plan="Trade waves"))
    for scope in ("team", "personal"):
        req = CopilotChatRequest(messages=[dict(role="user", content=f"Read my saved {scope} blueprints")])
        answer = service.chat(actor, req, None)
        assert f"{scope.title()} route" in answer.reply and answer.reply.count("route") == 1
        assert answer.proposed_actions[0].view == "playbook"
    q = "Evaluate my Clash 5-stack"
    assert "load" in chat(client, None, q)["reply"]
    pool = dict(format="CLASH_3_STANDARD", roles=[dict(role="JUNGLE", champions=[dict(champion_id="Vi", tier="COMFORT")])])
    answer = chat(client, None, q, clash_context=pool)
    assert "CRITICAL_GAP" in answer["reply"] and answer["proposed_actions"][0]["view"] == "clash"
    assert not wire.calls
    for key in ("player_label", "puuid", "riot_id", "team_name"):
        body = dict(messages=[dict(role="user", content=q)], clash_context={
            **pool, "roles": [{**pool["roles"][0], key: "withheld"}]})
        assert client.post("/v1/copilot/chat", json=body).status_code == 422


def test_audio_validation_and_echo(local):
    client, wire = local
    service = client.app.state.copilot
    service.demo = Provider.configure("gemini", None, "fictional-demo", wire)
    service.limit = 100
    path = "/v1/copilot/"
    def send(audio, mime="webm"):
        return client.post(path + "transcribe", json=dict(
            mode="demo", audio_base64=base64.b64encode(audio).decode(), mime_type="audio/" + mime))
    def quota():
        return client.get(path + "status").json()["demo_remaining_today"]
    remaining = quota()
    for size in (0, 1, 9, 10, 127, 256):
        response = send(bytes(size))
        assert response.status_code == 422 and response.json()["error"]["code"] == "INVALID_AUDIO"
    assert not wire.calls and quota() == remaining
    webm = b"\x1a\x45\xdf\xa3" + bytes(124)
    for phrase in ("League of Legends.", "Voidgrubs, Herald, Baron, Fearless", _vocabulary(None)):
        wire.reply = phrase
        response = send(webm)
        assert response.status_code == 422 and response.json()["error"]["code"] == "NO_SPEECH_DETECTED"
    for mime, prefix, phrase in [("webm", webm, "Vi"), ("mp4", b"0000ftyp", "\u043d\u043e\u043a\u0442\u0443\u0440\u043d"), ("ogg", b"OggS", "Rumble"),
                                 ("wav", b"RIFF0000WAVE", "Baron"), ("mpeg", b"ID3", "Vi"), ("mpeg", b"\xff\xe0", "Vi")]:
        wire.reply = phrase
        assert send(prefix + bytes(128), mime).json()["transcript"] == phrase



def test_optional_cached_alias_and_unknown_team(local, tmp_path):
    service = local[0].app.state.copilot
    load_catalog(service, tmp_path)
    files = FullFiles()
    files.rows = {"Rumble": ("11", "Fictional Name")}
    refresh_catalog(service.store.catalog_path, locale="fr_FR", fetch=files, include_kits=False)
    answer = chat(local[0], None, "Show Fictional Name top matchups")
    assert answer["resolved_context"]["champion_ids"] == ["Rumble"]
    service.scouting = Directory()
    missing = chat(local[0], None, "Scout FlyQuest Academy")
    assert "No scouting profile" in missing["reply"] and "FlyQuest Academy" in missing["reply"]
