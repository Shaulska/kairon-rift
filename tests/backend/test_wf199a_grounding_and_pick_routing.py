# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""WF-199A. Public spelling, fictional scouting and provider doubles only."""
import json

import pytest
from pydantic import ValidationError

from rift_oracle import copilot_service as service
from rift_oracle.copilot_llm import _prompt_cost
from rift_oracle.copilot_models import CopilotSpeechContext, CopilotTranscribeRequest
from tests.backend.test_draft_practice import practice
from tests.backend.test_wf172_copilot_llm_and_voice import AUDIO, local, no_external_provider
from tests.backend.test_wf173_copilot_actions_and_brief import BRIEF
from tests.backend.test_wf185_p0_matchups_2v2_and_rich_kits import real_catalog
from tests.backend.test_wf193_patch_verifier_icons_and_stt import patch_facts
from tests.backend.test_wf195a_ide_grounding_and_commands import catalog_client, send
from tests.backend.test_wf195b2_llm_staff_custom_briefs import BOARD, LIVE, brief, node, phases, section
from tests.backend.test_wf195b_custom_briefs_and_player_safety import C3, FIVE, project
from tests.backend.test_wf197a_llm_reliability_and_grounding import DRAGON

EN = "What should Cloud9 pick for Game 2 against FlyQuest? Keep Fearless exclusions in mind."
RU = "\u041f\u043e\u0441\u043e\u0432\u0435\u0442\u0443\u0439 \u043f\u0438\u043a \u043d\u0430 \u0432\u0442\u043e\u0440\u0443\u044e \u043a\u0430\u0440\u0442\u0443 Cloud9 FlyQuest."
KO = "2세트 플라이퀘스트 상대로 탑 블라인드 픽 추천해줘"
ES = "¿Qué pick recomiendas para el mapa 2 contra FlyQuest?"
SLANG = "B1 K'Sante or R4 Viego?"
GAME = dict(name="Jayce", game=2, picks=7, maps=25, picked_when_open=7, open_maps=13, unknown=1)
SCOUT = dict(team_name="FlyQuest", maps_analyzed=70, most_banned_by_team=[dict(name="Jarvan IV", count=18)],
             most_banned_against_team=[dict(name="Soraka", count=13)], game_picks=[GAME])
FACTS = dict(workspace=dict(map=2, patch="26.17", teams=dict(a="Cloud9", b="FlyQuest"), staff_team="a",
                            excluded_count=10, scores=dict(a=0, b=1), series_format="BO5"),
             scouting=SCOUT, catalog=dict(JarvanIV="Jarvan IV", Soraka="Soraka"),
             next_draft_action=dict(action_type="BAN", team_name="FlyQuest", turn_number=1, open_pool_count=163,
                                    open_sample=[dict(champion_id="Rumble")]))


@pytest.mark.parametrize("claim", [
    "Game 2", "Map 2", "\u041a\u0430\u0440\u0442\u0430 2", "\u041d\u0430 2-\u0439 \u043a\u0430\u0440\u0442\u0435", "2세트", "Mapa 2", "Cloud9", "Cloud9 vs FlyQuest",
    "BO5", "Turn 1", "163 open", "163 \u0434\u043e\u0441\u0442\u0443\u043f\u043d\u044b\u0445", "Fearless excludes 10", "10 Fearless exclusions",
    "Fearless \u0438\u0441\u043a\u043b\u044e\u0447\u0435\u043d\u043e 10", "10 \u0447\u0435\u043c\u043f\u0438\u043e\u043d\u043e\u0432 \u0438\u0441\u043a\u043b\u044e\u0447\u0435\u043d\u044b", "피어리스 제외 10", "Fearless excluye 10",
    "Se excluyeron 10 campeones", "FlyQuest · 70 maps", "70 maps for FlyQuest", "FlyQuest \u0441\u044b\u0433\u0440\u0430\u043b\u0430 70 \u043a\u0430\u0440\u0442",
    "FlyQuest 70경기", "FlyQuest jugó 70 mapas", "FlyQuest banned Jarvan IV · 18 bans", "Jarvan IV · 18 bans",
    "18 bans by FlyQuest on Jarvan IV", "FlyQuest \u0437\u0430\u0431\u0430\u043d\u0438\u043b\u0430 Jarvan IV 18 \u0440\u0430\u0437", "13 bans against FlyQuest on Soraka",
    "Soraka was banned against FlyQuest 13 times.", "Patch 26.17", SLANG, "Jungle and Support before the second Drake.", "Save for Game 3.",
    "If Rumble stays open, compare him with Jayce for top.",
    "FlyQuest picked Jayce in 7/25 Game 2 drafts (7/13 when open).",
    "FlyQuest \u0432\u044b\u0431\u0440\u0430\u043b\u0430 Jayce \u0432 7/25 \u0434\u0440\u0430\u0444\u0442\u043e\u0432 \u043d\u0430 2-\u0439 \u043a\u0430\u0440\u0442\u0435 (7/13 \u043f\u0440\u0438 \u0434\u043e\u0441\u0442\u0443\u043f\u043d\u043e\u0441\u0442\u0438).",
    "FlyQuest는 2세트에서 Jayce를 7/25 픽 (열렸을 때 7/13).",
    "FlyQuest eligió a Jayce en 7/25 del mapa 2 (7/13 cuando estaba disponible).",
])
def test_bound(claim):
    assert service._verification_failure(claim, FACTS, RU) is None


@pytest.mark.parametrize("claim", [
    "Game 3. Check the turn.", "Turn 2. Wait.", "Jarvan IV banned FlyQuest 18 times.",
    "game 3", "Map 3", "Mapa 3", "3세트", "\u041d\u0430 3-\u0439 \u043a\u0430\u0440\u0442\u0435", "Turn 2", "164 open", "BO3", "Patch 26.24",
    "11 Fearless exclusions", "Fearless excludes 11", "11 \u0447\u0435\u043c\u043f\u0438\u043e\u043d\u043e\u0432 \u0438\u0441\u043a\u043b\u044e\u0447\u0435\u043d\u044b", "Se excluyeron 11 campeones",
    "FlyQuest banned Jarvan IV · 17 bans", "FlyQuest banned Soraka · 13 bans", "FlyQuest · 71 maps",
    "71 maps for FlyQuest", "FlyQuest 71경기", "18 bans against FlyQuest on Jarvan IV", "13 bans by FlyQuest on Soraka",
    "Cloud9 banned Jarvan IV · 18 bans", "FlyQuest win rate is 81%.", "Rumble wins lane.",
    "Rumble beats Jayce in lane.", "Rumble guarantees a win.", "Rumble has a 3 second cooldown.",
    "M01 predicts a win.", "Enemy is in river.", "I saved your plan.", "Scrim telemetry confirms this.",
    "FlyQuest picked Jayce in 7/13 Game 2 drafts (7/25 when open).",
    "FlyQuest picked Jayce in 7/25 Game 3 drafts.", "Cloud9 picked Jayce in 7/25 Game 2 drafts.",
    "FlyQuest picked Rumble in 7/25 Game 2 drafts.", "FlyQuest won 7/25 Game 2 drafts with Jayce.",
    "FlyQuest picked Jayce in 7/25 Game 2 drafts (8/13 when open).", "Save for Game 3. Game 3 now.",
])
def test_unbound(claim):
    assert service._verification_failure(claim, FACTS, RU)


def test_missing_or_ambiguous_evidence():
    for claim in ("Game 2", "Turn 1", "163 open", "BO5", "10 Fearless exclusions"):
        assert not service._verified(claim, {})
    both = dict(FACTS, scouting=dict(SCOUT, comparison=dict(team_name="Cloud9", maps_analyzed=80)))
    assert not service._verified("Jarvan IV · 18 bans", both)
    assert service._verified("18 bans by FlyQuest on Jarvan IV", both)


class Scouting:
    def list_teams(self, *, as_of):
        assert as_of
        return dict(source_mode="SYNTHETIC", teams=[dict(name=t, team_id=t) for t in ("Cloud9", "FlyQuest")])

    def profile(self, team_id, *, as_of, active_reset_patch):
        assert team_id == "FlyQuest" and as_of
        return dict(team_id=team_id, team_name=team_id, source_mode="SYNTHETIC", as_of=as_of,
                    eligible_team_maps=70, matched_patches=["26.17"], role_pools=dict(
                        top_team_bans=[dict(champion_name="Jarvan IV", count=18)],
                        top_bans_against=[dict(champion_name="Soraka", count=13)], roles=[]),
                    series_adaptation=dict(games=[dict(game_number=1, maps=32, top_picks=[]),
                        dict(game_number=2, maps=25, top_picks=[dict(champion_name="Jayce", count=7)],
                             opening_access=[dict(champion_name="Jayce", picked_when_open=7, open_maps=13, unknown=1)])]))


@pytest.fixture
def board(catalog_client):
    client, wire = catalog_client
    client.app.state.copilot.scouting = Scouting()
    return client, wire, practice(client)


@pytest.mark.parametrize("question,advice,marker", [
    (EN, "If Jayce is banned, consider Rumble. FlyQuest picked Jayce in 7/25 Game 2 drafts (7/13 when open).", "bans"),
    ("What should Cloud9 pick against FlyQuest?", "Compare Jayce and Rumble if both remain open.", "bans"),
    (RU, "\u0415\u0441\u043b\u0438 Jayce \u0437\u0430\u0431\u0430\u043d\u044f\u0442, \u043f\u0440\u043e\u0432\u0435\u0440\u044c\u0442\u0435 Rumble.", "\u0431\u0430\u043d\u044b"),
    (KO, "Jayce가 남아 있다면 Rumble과 비교하세요.", "선발"),
    (ES, "Si queda libre, compara a Jayce con Rumble.", "titulares"),
    (SLANG, "If available, compare Viego with Rumble.", "unavailable"),
])
def test_pick_stays_on_board(board, question, advice, marker):
    client, wire, state = board
    wire.reply = json.dumps(dict(reply=advice, candidate_ids=["Rumble", "Viego" if question == SLANG else "Jayce"], proposed_actions=[dict(kind="navigate_ui", view="meta",
                            label="Draft 뷰 열기", auto_apply=True, rationale="Compare.")]))
    for status in (200, 503):
        wire.status = status
        result = send(client, question, state, active_view="draft", **LIVE).json()
        assert result["mode_used"] == ("byok" if status == 200 else "deterministic"), result
        text = result["reply"]
        assert (advice in text) == (status == 200)
        assert all(s in text for s in ("FlyQuest", "BAN", "Rumble", marker))
        assert "Sett" not in result["resolved_context"]["champion_ids"]
        assert ("Viego" if question == SLANG else "Jayce") in text
        assert not result["proposed_actions"]
        if question == SLANG:
            assert "K'Sante" in text
    user = json.loads(wire.calls[0][2])["contents"][-1]["parts"][0]["text"]
    packet = json.loads(user.split("<VERIFIED_WORKSPACE_DATA>")[1].split("</VERIFIED_WORKSPACE_DATA>")[0])
    step, series = packet["next_draft_action"], packet["workspace"]
    assert packet["requested_intent"] == "draft_plan"
    assert series["map"] == 2 and series["excluded_count"] == 10 and series["series_format"] == "BO5"
    assert series["sides"][series["staff_team"]] == "Red" and series["first_pick_team_id"] == step["team_id"]
    assert sum(map(len, series["fearless"]["1"].values())) == 10
    assert (step["turn_number"], step["team_name"], step["side"], step["action_type"]) == (1, "FlyQuest", "Blue", "BAN")
    assert step["open_pool_count"] == len([c for c in state["draft"]["pool"] if c["available"]]) == 163
    assert all(c["champion_id"] != "KSante" for c in step["open_sample"])
    assert packet["scouting"]["as_of"] == series["as_of"]
    for key, value in SCOUT.items():
        assert packet["scouting"][key] == value
    assert client.get("/v1/workspaces/" + state["workspace_id"] + "/snapshot").json() == state


@pytest.mark.parametrize("q", [
    "Suggest a ban", "Recommend a pick", "Who should we take?", "Blind pick top", "Counterpick", "First pick",
    "What should Cloud9 ban?", "\u041f\u043e\u0434\u0441\u043a\u0430\u0436\u0438 \u0431\u0430\u043d", "\u041f\u0440\u0435\u0434\u043b\u043e\u0436\u0438 \u043f\u0438\u043a", "\u041a\u043e\u0433\u043e \u0432\u0437\u044f\u0442\u044c?", "\u0427\u0442\u043e \u043f\u0438\u043a\u043d\u0443\u0442\u044c?", "\u041a\u043e\u0433\u043e \u0437\u0430\u0431\u0430\u043d\u0438\u0442\u044c?",
    "\u041a\u0430\u043a\u043e\u0439 \u043f\u0438\u043a?", "픽 추천", "밴 추천", "블라인드 픽", "Qué ban recomiendas", "Sugiere un pick",
])
def test_decision_precedes_evidence(q):
    for facts in (FACTS, {}):
        assert service._intent(q, "auto", facts) == "draft_plan"
        assert service._target(q, facts) is None


def test_forge_and_spent_controls(board):
    client, wire, state = board
    wire.reply = '{"reply":"Compare Rumble and Jayce if open.","candidate_ids":["Rumble","Jayce"]}'
    result = send(client, EN, state, forge_context=BOARD, active_view="forge", **LIVE).json()
    assert not result["proposed_actions"] and result["mode_used"] == "byok"
    assert b"next_draft_action" in wire.calls[-1][2]
    for q in ("Which champions are spent in Fearless?", "Show spent Fearless picks",
              "\u041a\u0442\u043e \u043d\u0435\u0434\u043e\u0441\u0442\u0443\u043f\u0435\u043d \u0432 Fearless?", "피어리스 제외 목록 보여줘", "¿Qué campeones están excluidos en Fearless?"):
        result = send(client, q, state, **LIVE).json()
        assert "K'Sante" in result["reply"] and "Braum" in result["reply"], result
    assert len(wire.calls) == 1


def test_rehearsal_rechecks_availability(board):
    client, wire, state = board
    assert not service._spent_query("What is Fearless?")
    assert not service._spent_query(EN)
    for question, marker in (("What should Cloud9 ban?", "If a ban remains"),
                             ("\u041f\u043e\u0434\u0441\u043a\u0430\u0436\u0438 \u0431\u0430\u043d", "\u0415\u0441\u043b\u0438 \u043e\u0441\u0442\u0430\u043d\u0435\u0442\u0441\u044f \u0431\u0430\u043d"), ("밴 추천", "밴 기회"),
                             ("Qué ban recomiendas", "Si queda un bloqueo")):
        result = send(client, question, state).json()
        assert marker in result["reply"] and not result["proposed_actions"]
    for bad in ("Pick K'Sante or Rumble.", "Opening Draft. Compare Rumble and Jayce.", "Rumble wins lane."):
        wire.reply = json.dumps(dict(reply=bad))
        result = send(client, SLANG, state, **LIVE).json()
        assert result["mode_used"] == "deterministic" and bad not in result["reply"]
        assert "unavailable" in result["reply"] and not result["proposed_actions"]


def test_navigation_is_bound_to_view(board):
    client, wire, state = board
    for question, label, view in (("Open Scouting for FlyQuest", "\u041e\u0442\u043a\u0440\u044b\u0442\u044c \u0434\u0440\u0430\u0444\u0442", "scouting"),
                                  ("Show Meta", "Draft 뷰 열기", "meta"), ("Go to Draft Forge", "Meta", "forge")):
        wire.reply = json.dumps(dict(reply="Check the sample.", proposed_actions=[
            dict(kind="navigate_ui", view=view, label=label, auto_apply=True, rationale="Check the evidence.")]))
        action, = send(client, question, state, **LIVE).json()["proposed_actions"]
        assert action["view"] == view and action["auto_apply"] and action["label"] == "Open " + view.title()
    wire.reply = json.dumps(dict(reply="Check the sample.", proposed_actions=[
        dict(kind="navigate_ui", view="forge", label="Open Forge", champion_search="Jayce",
             auto_apply=True, rationale="Inspect the sample.")]))
    wrong_filter = send(client, "Show Rumble", state, **LIVE).json()["proposed_actions"]
    assert not any(action.get("auto_apply") for action in wrong_filter)
    wire.reply = '{"reply":"Opening Draft."}'
    result = send(client, "Open Scouting for FlyQuest", state, **LIVE).json()
    assert "Opening Draft" not in result["reply"] and result["proposed_actions"][0]["view"] == "scouting"
    for question, label in (("\u041e\u0442\u043a\u0440\u043e\u0439 \u0441\u043a\u0430\u0443\u0442\u0438\u043d\u0433 FlyQuest", "\u043a\u0430\u0440\u0442"), ("Abre Scouting FlyQuest", "mapas"),
                            ("FlyQuest 스카우팅 보여줘", "경기")):
        result = send(client, question, state).json()
        assert label in result["reply"] and "Bans by team" not in result["reply"], result


def test_staff_drafts_and_isolated_player(catalog_client, caplog):
    client, wire = catalog_client
    table = "Create a custom staff brief as an Early vs Mid 3-row table for top lane."
    draft = phases()
    draft["brief_draft"]["sections"][0]["blocks"][0]["rows"][0][1] = node("If safe, let Camille rotate.")
    wire.reply = json.dumps(draft)
    result = send(client, table, forge_context=BOARD, **LIVE).json()
    assert result["mode_used"] == "byok" and len(result["brief_draft"]["sections"][0]["blocks"][0]["rows"]) == 3
    for text, stage in (("In the mid game, check the exit.", "brief_node_context"),
                        ("We will win.", "brief_join"), ("Check 883 maps.", "brief_verifier_numeric"),
                        ("Camille wins lane.", "brief_verifier_scope")):
        caplog.clear()
        wire.reply = json.dumps(draft).replace("If covered, let Camille push.", text)
        assert send(client, table, forge_context=BOARD, **LIVE).json()["fallback_code"] == "BRIEF_UNVERIFIED"
        assert "rejection_stage=" + stage in caplog.text and text not in caplog.text
    for question, lines, reply in [
        (DRAGON, ["\u041b\u0435\u0441 · \u041f\u0440\u043e\u0432\u0435\u0440\u044c\u0442\u0435 \u043f\u0440\u0438\u043e\u0440\u0438\u0442\u0435\u0442.", "\u041f\u043e\u0434\u0434\u0435\u0440\u0436\u043a\u0430 · \u041f\u0440\u043e\u0432\u0435\u0440\u044c\u0442\u0435 \u043e\u0431\u0437\u043e\u0440.",
                  "\u041b\u0435\u0441 · \u0414\u043e \u0432\u0442\u043e\u0440\u043e\u0433\u043e \u0434\u0440\u0430\u043a\u043e\u043d\u0430 \u043f\u0440\u043e\u0432\u0435\u0440\u044c\u0442\u0435 \u043e\u0431\u0437\u043e\u0440."], "\u041f\u0440\u043e\u0432\u0435\u0440\u044c\u0442\u0435 \u043e\u0431\u0437\u043e\u0440."),
        ("Write a 3-item brief for Jungle and Support through the second Drake.",
         ["Jungle · Check lane priority.", "Support · Ward with cover.", "Jungle · Recheck before the second Drake."],
         "Check the exit."),
    ]:
        doc = brief(reply, reply, section(reply, dict(kind="bullets", items=list(map(node, lines)))))
        wire.reply = json.dumps(doc)
        for mode in (LIVE, {}):
            result = send(client, question, forge_context=BOARD, **mode).json()
            assert result["mode_used"] == ("byok" if mode else "deterministic"), result
            items = result["brief_draft"]["sections"][0]["blocks"][0]["items"]
            assert len(items) == 3 and set(service._requested_roles(str(items))) >= {"JUNGLE", "SUPPORT"}
            assert ("second Drake" if question != DRAGON else "\u0432\u0442\u043e\u0440\u043e\u0433\u043e \u0434\u0440\u0430\u043a\u043e\u043d\u0430") in items[-1]["text"].lower().replace("drake", "Drake")
        if question == DRAGON:
            caplog.clear()
            wire.reply = json.dumps(dict(doc, reply="Check the exit."))
            assert send(client, question, forge_context=BOARD, **LIVE).json()["fallback_code"] == "BRIEF_UNVERIFIED"
            assert "rejection_stage=brief_language" in caplog.text
        for bad, reason in (("not-json", "brief_envelope"), (json.dumps(dict(doc, brief_draft={})), "brief_schema"),
                            (json.dumps(doc).replace("Jungle", "Plain"), "brief_layout")):
            if reason == "brief_layout" and question == DRAGON:
                continue
            caplog.clear()
            wire.reply = bad
            assert send(client, question, forge_context=BOARD, **LIVE).json()["fallback_code"] == "BRIEF_UNVERIFIED"
            assert "rejection_stage=" + reason in caplog.text
    wire.reply = '{"focus":"safety"}'
    player = send(client, C3 + " STAFF_MARKER", forge_context=dict(BOARD, ally_slots=FIVE), **LIVE).json()
    assert not player["citations"] and b"STAFF_MARKER" not in wire.calls[-1][2]
    issued = project(client, player, "issue")
    assert issued.status_code == 200 and "STAFF_MARKER" not in issued.text


def test_lab_and_meta_envelopes(catalog_client):
    client, wire = catalog_client
    wire.reply = json.dumps(dict(reply="Here is the 5-minute tactical brief with a fallback plan.", tactical_brief=BRIEF))
    assert send(client, "Build 5-min Tactical Brief", **LIVE).json()["mode_used"] == "byok"
    wire.reply = json.dumps(dict(reply="Gnar vs Dr. Mundo top lane. No lane advantage is established. Check the wave."))
    result = send(client, "Compare Gnar vs Dr. Mundo top lane.", active_view="meta", **LIVE).json()
    assert result["mode_used"] == "byok" and result["proposed_actions"][0]["view"] == "matchups"


def test_public_names_and_locales(tmp_path):
    for lang in (None, "auto", "en", "ru", "ko", "es", "pt", "fr", "de", "pl", "tr", "vi", "ja", "zh"):
        screen = dict(active_view="draft", entities=["Cloud9", "FlyQuest", "Private club", "Private player"],
                      language_hint=lang)
        body = CopilotTranscribeRequest(**(AUDIO | dict(mode="demo", screen_context=screen)))
        hint = json.loads(service._speech_vocabulary(tmp_path / "empty", None, body, "gemini"))
        assert hint["entities"] == ["Cloud9", "FlyQuest"] and hint["languageHint"] == lang
        prompt = service._speech_vocabulary(tmp_path / "empty", None, body, "openai")
        assert prompt.startswith("Cloud9, FlyQuest, ") and "Private" not in prompt
        assert len(prompt) <= 700 and _prompt_cost(prompt) <= 180
    with pytest.raises(ValidationError):
        CopilotSpeechContext(active_view="draft", language_hint="unsupported")
