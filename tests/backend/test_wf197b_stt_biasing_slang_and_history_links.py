"""Local catalog, simulated speech providers and fictional staff actions only."""
import json
import sqlite3

import pytest

from rift_oracle import domain
from rift_oracle.adapters.riot_catalog import read_stt_item_hints, refresh_catalog
from rift_oracle.copilot_aliases import ALIASES, champion_spans
from rift_oracle.copilot_language import coaching_topic, objective_events
from rift_oracle.copilot_llm import _prompt_cost, transcription_prompt
from rift_oracle.copilot_models import CopilotTranscribeRequest
from rift_oracle.copilot_service import _speech_vocabulary
from tests.backend.test_wf172_copilot_llm_and_voice import AUDIO, HEADER, local, no_external_provider
from tests.catalog.test_riot_catalog import PublicFiles


class Items(PublicFiles):
    def __call__(self, path, limit):
        if not path.endswith("/item.json"):
            return super().__call__(path, limit)
        base = {"name": "<b>Jax's</b> Boots", "maps": {"11": True}, "from": ["1001"],
                "gold": {"total": 2400, "purchasable": True}}
        variants = [{}, {"maps": {"11": False}}, {"requiredAlly": "Test"}, {"requiredChampion": "Test"},
                    {"inStore": False}, {"gold": {"total": 2600, "purchasable": False}},
                    {"gold": {"total": 1000, "purchasable": True}}, {"into": ["3333"]},
                    {"name": "Plain Boots"}, {"from": []}]
        return json.dumps({"type": "item", "version": path.split("/")[2],
                           "data": {str(5000 + i): base | v for i, v in enumerate(variants)}}).encode()


def test_glossary_and_readonly_upgrade(tmp_path):
    cache = tmp_path / "catalog.sqlite3"
    fallback = read_stt_item_hints(cache, "90.10.1")
    assert len(fallback) == 35 and not cache.exists()
    build = refresh_catalog(cache, fetch=Items()).version
    assert read_stt_item_hints(cache, build) == ("Jax's Boots",)
    assert read_stt_item_hints(cache, "90.9.1") == fallback
    with sqlite3.connect(cache) as db:
        assert db.execute("SELECT item_id, completed, tricky FROM catalog_items ORDER BY 1").fetchall() == [
            ("5000", 1, 1), ("5006", 0, 1), ("5007", 0, 1), ("5008", 1, 0), ("5009", 0, 1)]
        db.execute("DROP TABLE catalog_items")
    before = cache.read_bytes()
    assert read_stt_item_hints(cache, build) == fallback
    assert cache.read_bytes() == before
    refresh_catalog(cache, fetch=Items())
    assert read_stt_item_hints(cache, build) == ("Jax's Boots",)


SCREEN = dict(active_view="draft", blue_picks=["Copper"], red_picks=["Glass"], bans=["Glass", "Private"],
              selected_pair=["Glass", "Copper"], entities=["T1", "Private note", "Copper", "Private roster"],
              patch="26.24", build="90.10.1", language_hint="ru")


def test_demo_allowlist_and_patch_binding(tmp_path):
    cache = tmp_path / "test.db"
    refresh_catalog(cache, fetch=Items())
    body = CopilotTranscribeRequest(**(AUDIO | dict(mode="demo", screen_context=SCREEN)))
    state = {"patch_id": "26.24", "roster": {"players": ["Private roster"]}, "map_notes": ["Private note"]}
    hint = _speech_vocabulary(cache, state, body, "gemini")
    assert "Private" not in hint
    data = json.loads(hint)
    assert data["patch"] == "26.24" and data["entities"] == ["T1", "Copper Star"]
    assert data["bans"] == ["Glass"] and data["selectedPair"] == ["Glass", "Copper Star"]
    assert data["items"] == ["Jax's Boots"] and len(data["champions"]) <= 45
    assert "Private" not in _speech_vocabulary(cache, state, body.model_copy(update={"screen_context": None}), "gemini")
    assert json.loads(_speech_vocabulary(cache, {"patch_id": "26.1"}, body, "gemini"))["patch"] is None


@pytest.mark.parametrize("provider", ["gemini", "openai"])
def test_transcribe_wire_without_cdn(local, provider):
    client, wire = local
    cache = client.app.state.copilot.store.catalog_path
    refresh_catalog(cache, fetch=Items())
    wire.reply = "Check the next wave."
    request = dict(AUDIO, provider=provider, screen_context=SCREEN)
    response = client.post("/v1/copilot/transcribe", json=request, headers=HEADER)
    assert response.status_code == 200
    payload = wire.calls[-1][2]
    assert b"Private" not in payload
    if provider == "gemini":
        doc = json.loads(payload)
        assert doc["generationConfig"] == {"maxOutputTokens": 1024, "temperature": 0}
        assert "NO_SPEECH" in doc["systemInstruction"]["parts"][0]["text"]
        part = doc["contents"][0]["parts"][0]["text"]
        hint = json.loads(part[part.index("{"):])
        assert hint["activeView"] == "draft" and hint["languageHint"] == "ru"
        assert hint["bluePicks"] == ["Copper Star"] and hint["redPicks"] == ["Glass"]
        assert hint["patch"] is None and hint["build"] == "90.10.1"
        assert "\u043f\u0440\u0438\u043e" in hint["terms"] and "prio" in hint["terms"]
    else:
        prompt = payload.split(b'name="prompt"\r\n\r\n')[1].split(b"\r\n")[0].decode()
        assert prompt.startswith("Copper Star, Glass, T1, \u043f\u0440\u0438\u043e") and prompt.count("Glass") == 1
        assert len(prompt) <= 700 and _prompt_cost(prompt) <= 180 and "NEVER" not in prompt
    for extra in ({"notes": "private"}, {"active_view": "notes"}, {"bans": ["Glass"] * 11}):
        assert client.post("/v1/copilot/transcribe", json=request | {"screen_context": SCREEN | extra},
                           headers=HEADER).status_code == 422
    assert len(wire.calls) == 1


def test_whole_terms_cyrillic_budget():
    terms = ["\u043f\u0440\u0438\u043e", "\u043f\u0440\u0438\u043e", "\u044f" * 90, "K'Sante", "Kai'Sa"] + ["\u0441\u043b\u043e\u0432\u043e" + str(i) for i in range(90)]
    packed = transcription_prompt(terms)
    assert _prompt_cost(packed) <= 180 and len(packed) <= 700
    assert packed.startswith("\u043f\u0440\u0438\u043e, K'Sante, Kai'Sa")
    assert all(t in terms for t in packed.split(", "))


@pytest.mark.parametrize("form,expected", [
    ("\u0413\u043d\u0430\u0440\u0430", "Gnar"),
    ("\u041c\u0443\u043d\u0434\u043e", "DrMundo"),
    ("\u0434\u043e\u043a\u0442\u043e\u0440\u0430 \u041c\u0443\u043d\u0434\u043e", "DrMundo"),
    ("\u041a'\u0421\u0430\u043d\u0442\u0435", "KSante"),
    ("\u041a\u0430\u0439'\u0421\u044b", "Kaisa"),
    ("\u041a\u0430'\u0417\u0438\u043a\u0441\u0430", "Khazix"),
    ("\u041a\u0441\u0438\u043d \u0414\u0436\u0430\u043e", "XinZhao"),
    ("\u0414\u0436\u0430\u0440\u0432\u0430\u043d\u0430", "JarvanIV"),
    ("\u041b\u0438 \u0421\u0438\u043d\u0430", "LeeSin"),
    ("\u0421\u0435\u0434\u0436\u0443\u0430\u043d\u0438", "Sejuani"),
    ("\u0410\u0444\u0435\u043b\u0438\u044f", "Aphelios"),
    ("\u041a\u0438\u0430\u043d\u044b", "Qiyana"),
    ("\u0410\u0443\u0440\u0435\u043b\u0438\u043e\u043d\u0430", "AurelionSol"),
    ("\u041c\u0430\u043b\u044c\u0437\u0430\u0445\u0430\u0440\u0430", "Malzahar"),
    ("\u0420\u0435\u043d\u0435\u043a\u0442\u043e\u043d\u0430", "Renekton"),
    ("\u041c\u0430\u043e\u043a\u0430\u044f", "Maokai"),
    ("\u0421\u043a\u0430\u0440\u043d\u0435\u0440\u0430", "Skarner"),
    ("\u0410\u043c\u0431\u0435\u0441\u0441\u044b", "Ambessa"),
    ("\u041e\u0440\u0438a\u043d\u043d\u044b", "Orianna"),
    ("\u041e\u0440\u0438\u0430\u043d\u043d\u044b", "Orianna"),
    ("\u0421\u0438\u043d\u0434\u0440\u044b", "Syndra"),
    ("\u0410\u0437\u0438\u0440\u0430", "Azir"),
    ("\u0412\u044c\u0435\u0433\u043e", "Viego"),
    ("\u0421\u0430\u0439\u043b\u0430\u0441\u0430", "Sylas"),
])
def test_russian_names_and_offsets(form, expected):
    names = {key: key for key in ALIASES}
    assert list(champion_spans("vs " + form, names)) == [(3, len(form) + 3, expected)]


def test_mixed_script_collision():
    assert not list(champion_spans("\u041e\u0440\u0438a\u043d\u043d\u044b", {"Orianna": "Orianna", "Other": "\u041e\u0440\u0438\u0430\u043d\u043d\u044b"}))


@pytest.mark.parametrize("word,event", [
    ("Elder", "ELDER_DRAGON"), ("\u044d\u043b\u0434\u0435\u0440", "ELDER_DRAGON"), ("Elder Dragon", "ELDER_DRAGON"),
    ("\u0433\u0440\u0430\u0431\u0441\u044b", "VOIDGRUBS"), ("soul point", "DRAGON_SOUL"), ("\u0441\u043e\u0443\u043b \u043f\u043e\u0438\u043d\u0442", "DRAGON_SOUL"),
])
def test_objectives(word, event):
    assert list(objective_events(word)) == [event]


@pytest.mark.parametrize("topic,words", [
    ("draft_choice", "blind|\u0431\u043b\u0430\u0439\u043d\u0434|\u043a\u043e\u043d\u0442\u0440\u043f\u0438\u043a|counterpick|flex|\u0444\u043b\u0435\u043a\u0441|handshake"),
    ("lane_state", "prio|\u043f\u0440\u0438\u043e|weakside|\u0432\u0438\u043a\u0441\u0430\u0439\u0434|strongside|\u0441\u0442\u0440\u043e\u043d\u0433\u0441\u0430\u0439\u0434|wave bounce|\u0431\u0430\u0443\u043d\u0441|freeze|\u0444\u0440\u0438\u0437|slow push|crash|\u043a\u0440\u0430\u0448|cheater recall"),
    ("jungle_macro", "3-camp|\u0438\u043d\u0432\u0435\u0439\u0434|full clear|pathing|invade|tempo|\u0442\u0435\u043c\u043f\u043e|cross-map|roam|\u0440\u043e\u0443\u043c|dive|\u0434\u0430\u0439\u0432|level 2 spike|level 3 spike|level 6 spike"),
    ("composition", "front-to-back|\u0444\u0440\u043e\u043d\u0442 \u0442\u0443 \u0431\u044d\u043a|pick comp|poke|peel|1-3-1|split-push|\u0441\u043f\u043b\u0438\u0442|scale|\u0441\u043a\u0435\u0439\u043b|teamfight|\u0442\u0438\u043c\u0444\u0430\u0439\u0442|shotcall|\u0448\u043e\u0442\u043a\u043e\u043b\u043b"),
])
def test_slang(local, topic, words):
    client, wire = local
    for word in words.split("|"):
        assert coaching_topic(word) == topic
        response = client.post("/v1/copilot/chat", json={"mode": "deterministic",
                               "messages": [{"role": "user", "content": word}]})
        assert response.status_code == 200, word
        answer = response.json()
        assert not answer["proposed_actions"], word
        assert answer["fallback_code"] == "CLARIFICATION" and answer["grounding_status"] != "VERIFIED"
        assert "?" in answer["reply"], (word, answer["reply"])
        assert ("Which" in answer["reply"]) == word.isascii(), word
    assert not wire.calls


def test_linked_history_fixture_preserves_series():
    state = domain.new_state("ws-history")
    before = domain.snapshot(state)
    domain.record_staff_action(state, {}, "coach", "DRAFT_ACTION", 1, "Confirmed test pick", action_id="pick-one")
    domain.record_staff_action(state, {}, "coach", "DRAFT_CORRECTION", 2, "Undid test pick",
                               decision="CORRECTED", action_id="undo-one", parent="pick-one")
    snapshot = domain.snapshot(state)
    confirmed, correction = snapshot.pop("staff_action_history")
    assert confirmed["decision_state"] == "CONFIRMED" and correction["decision_state"] == "CORRECTED"
    assert correction["parent_action_id"] == confirmed["action_id"] == "pick-one"
    assert snapshot == {k: v for k, v in before.items() if k != "staff_action_history"}
