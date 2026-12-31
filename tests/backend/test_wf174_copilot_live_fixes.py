"""WF-174 provider responses, with no external network or microphone."""
import json

import pytest

from rift_oracle.copilot_service import _verified, _vocabulary
from tests.backend.test_wf172_copilot_llm_and_voice import AUDIO, HEADER, ROOT, local, no_external_provider
from tests.backend.test_wf173_copilot_actions_and_brief import BRIEF, NAV, ask


def test_brief_numbers_and_all_section_shapes(local):
    client, wire = local
    reply = "I have assembled a 5-minute tactical brief citing the curated competitive reference."
    question = "Build 5-min Tactical Brief"
    assert not _verified(reply, {})
    assert _verified(reply, {}, question)
    sections = {key: value[0] for key, value in BRIEF.items() if isinstance(value, list)}
    brief = {**BRIEF, **sections, "mid_game": ["Check " + "waves " * 27]}
    wire.reply = json.dumps(dict(reply=reply, tactical_brief=brief))
    rejected = ask(client, None, question, provider="gemini")
    assert rejected["fallback_code"] == "BRIEF_UNVERIFIED" and rejected["mode_used"] == "deterministic"
    # Keep the legacy scalar adapter, but reject overlong bullets instead of clipping them.
    brief["mid_game"] = [sections["mid_game"]]
    wire.reply = json.dumps(dict(reply=reply, tactical_brief=brief))
    result = ask(client, None, question, provider="gemini")
    assert result["reply"] == reply and result["mode_used"] == "byok"
    for key, value in sections.items():
        actual = result["tactical_brief"][key]
        assert value in actual
    wire.reply = json.dumps(dict(reply="Check level 6.", proposed_actions=[dict(NAV, rationale="Level 6 spike.")],
                                 tactical_brief=dict(BRIEF, draft_plan="  Check level 6.  ")))
    result = ask(client, None, "Check level 6 spike", provider="gemini")
    assert result["proposed_actions"][0]["rationale"] == "Level 6 spike."
    assert result["tactical_brief"]["draft_plan"] == ["Check level 6."]


@pytest.mark.parametrize("value", [" ", [1], ["Check " * 28 + "75%"], "Check " * 28 + "Wait 9823 seconds."])
def test_invalid_or_unsafe_brief_stays_withheld(local, value):
    client, wire = local
    wire.reply = json.dumps(dict(reply="Check river.", tactical_brief=dict(BRIEF, early_game=value)))
    result = ask(client, None, "Build 5-min Tactical Brief", provider="gemini")
    assert result["grounding_status"] == "FALLBACK_DETERMINISTIC"


@pytest.mark.parametrize("text", [
    "\u041f\u0440\u043e\u0432\u0435\u0440\u044c\u0442\u0435 \u043e\u0431\u0437\u043e\u0440 \u0440\u0435\u043a\u0438.", "\uac15\uac00 \uc2dc\uc57c\ub97c \ud655\uc778\ud558\uc138\uc694.", "Revisa la visi\u00f3n del r\u00edo.", "\u78ba\u8a8d\u6cb3\u9053\u8996\u91ce\u3002", "\u5ddd\u306e\u8996\u754c\u3092\u78ba\u8a8d\u3002",
])
def test_multilingual_reply_and_nested_prose(local, text):
    client, wire = local
    assert _verified(text, {})
    wire.reply = json.dumps(dict(reply=text, proposed_actions=[dict(NAV, label=text, rationale=text)],
                                 tactical_brief=dict(BRIEF, title=text, coach_directive=text, vision_and_river=text)),
                            ensure_ascii=False)
    result = ask(client, None, text, "tactical_brief", "gemini")
    assert result["reply"] == text
    action, = result["proposed_actions"]
    assert action["rationale"] == text and action["view"] == "forge"
    assert "Forge" in action["label"] and not action["auto_apply"]
    assert result["tactical_brief"]["title"] == text
    assert result["tactical_brief"]["vision_and_river"] == [text]
    assert "exact language" in json.loads(wire.calls[-1][2])["systemInstruction"]["parts"][0]["text"]


@pytest.mark.parametrize("claim", [
    "Wait 9823 seconds.", "75%", "5\uff05", "5 percent", "5percent", "Win probability is high.",
    "Scrim telemetry confirms this.", "Enemy is near Baron.", "I locked your pick.", "Plan activated.",
    "\u041f\u043b\u0430\u043d \u0430\u043a\u0442\u0438\u0432\u0438\u0440\u043e\u0432\u0430\u043d.", "\u0412\u0440\u0430\u0433 \u0443 \u0411\u0430\u0440\u043e\u043d\u0430.", "\u0412\u0438\u043d\u0440\u0435\u0439\u0442 \u0432\u044b\u0441\u043e\u043a\u0438\u0439.", "\u0421\u043a\u0440\u0438\u043c.", "\u041f\u044f\u0442\u044c \u043f\u0440\u043e\u0446\u0435\u043d\u0442\u043e\u0432.",
    "\uc2b9\ub960\uc774 \ub192\uc544\uc694.", "\uc2b9\ub960 5\uff05", "Plan activado.", "Probabilidad de victoria alta.", "El enemigo est\u00e1 en Bar\u00f3n.",
])
def test_numbers_do_not_authorize_claims(claim):
    assert not _verified(claim, {}, "Build 5-min Tactical Brief at level 6. Is 75% possible?")


@pytest.mark.parametrize("name", ["gemini", "openai"])
@pytest.mark.parametrize("reply", ["", "  ", " NO_SPEECH ", "no_speech", _vocabulary(None)])
def test_no_speech_is_actionable(local, name, reply):
    client, wire = local
    wire.reply = reply
    response = client.post(ROOT + "transcribe", json=dict(AUDIO, provider=name, mime_type="audio/mp4"), headers=HEADER)
    assert response.status_code == 422 and response.json()["error"]["code"] == "NO_SPEECH_DETECTED"
    assert "microphone" in response.text and "Voidgrubs" not in response.text
    if name == "gemini":
        payload = json.loads(wire.calls[0][2])
        assert "NO_SPEECH" in payload["systemInstruction"]["parts"][0]["text"]
        hint, audio = payload["contents"][0]["parts"]
        assert "NEVER output" in hint["text"] and hint["text"].endswith(_vocabulary(None))
        assert audio["inlineData"]["mimeType"] == "audio/mp4"
        assert "responseMimeType" not in payload["generationConfig"]


def test_responder_id_is_not_numeric_evidence(local):
    client, wire = local
    wire.reply = "I am gemini-3.5-flash-lite."
    assert ask(client, None, "Which model are you?", provider="gemini")["reply"] == wire.reply
    assert not _verified("Wait 3.5 seconds.", {}, model="gemini-3.5-flash-lite")
    assert not _verified("Wait 9823 seconds.", {}, model="9823")
    assert not _verified("Wait 9823 seconds.", {}, "Check the wave at 12:43.")
    assert not _verified("Review at 12:43.", {}, "Check the wave at 12:43.")
