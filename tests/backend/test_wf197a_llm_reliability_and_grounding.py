# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""WF-197A. Fictional provider envelopes, scoped routing and coach-reviewed proposals."""
import json

import pytest

from rift_oracle import copilot_llm as llm
from rift_oracle import copilot_service as service
from rift_oracle.kb_service import KbService
from tests.backend.test_draft_practice import practice
from tests.backend.test_wf163_navigation_and_sorting import navigation_kb
from tests.backend.test_wf172_copilot_llm_and_voice import AUDIO, HEADER, KEY, ROOT, local, no_external_provider
from tests.backend.test_wf185_p0_matchups_2v2_and_rich_kits import real_catalog
from tests.backend.test_wf193_patch_verifier_icons_and_stt import patch_facts
from tests.backend.test_wf195a_ide_grounding_and_commands import C2, catalog_client, send
from tests.backend.test_wf195b2_llm_staff_custom_briefs import (
    BOARD, EN, LIVE, brief, english, node, payload, phases, section,
)
from tests.backend.test_wf195b_custom_briefs_and_player_safety import C3, FIVE, project

PAIR = "\u0421\u0440\u0430\u0432\u043d\u0438 \u043c\u0430\u0442\u0447-\u0430\u043f \u0413\u043d\u0430\u0440\u0430 \u0438 \u0434\u043e\u043a\u0442\u043e\u0440\u0430 \u041c\u0443\u043d\u0434\u043e."
DRAGON = "\u0421\u0434\u0435\u043b\u0430\u0439 \u043a\u043e\u0440\u043e\u0442\u043a\u0438\u0439 \u0431\u0440\u0438\u0444 \u043d\u0430 3 \u043f\u0443\u043d\u043a\u0442\u0430 \u0434\u043b\u044f Jungle \u0438 Support \u0434\u043e \u0432\u0442\u043e\u0440\u043e\u0433\u043e \u0434\u0440\u0430\u043a\u043e\u043d\u0430, \u0444\u043e\u043a\u0443\u0441 \u043d\u0430 \u043f\u0440\u0438\u043e \u0438 \u0432\u0438\u0436\u043d"
LINEUP = ("Propose a five-role Forge lineup for Cloud9 for this Fearless map using only available champions. "
          "Keep it hypothetical.")
LITE, FLASH, NEON = llm.PROVIDERS["gemini"].suggested_models


def gemini(text, **extra):
    return json.dumps({"candidates": [dict(content={"parts": [{"text": text}]}, **extra)]}).encode()


@pytest.mark.parametrize("response, code, count", [
    (400, "PROVIDER_BAD_REQUEST", 1), (401, "PROVIDER_AUTH_FAILED", 1), (403, "PROVIDER_AUTH_FAILED", 1),
    (404, "INVALID_MODEL", 1), (429, "PROVIDER_RATE_LIMITED", 1),
    *((n, "PROVIDER_OVERLOADED", 2) for n in (500, 502, 503, 504)),
    (TimeoutError, "PROVIDER_TIMEOUT", 1), (llm.PreWriteFailure, "PROVIDER_NETWORK_ERROR", 2),
    (llm.ssl.SSLError, "PROVIDER_NETWORK_ERROR", 1), (llm.socket.gaierror, "PROVIDER_NETWORK_ERROR", 2),
    (ConnectionResetError, "PROVIDER_NETWORK_ERROR", 1),
    (b"invalid", "PROVIDER_EMPTY_RESPONSE", 1), (b'{"candidates":[]}', "PROVIDER_EMPTY_RESPONSE", 1),
    (b'{"promptFeedback":{"blockReason":"SAFETY"}}', "PROVIDER_SAFETY_BLOCKED", 1),
    (gemini("private-marker", finishReason="RECITATION"), "PROVIDER_SAFETY_BLOCKED", 1),
    (gemini("private-marker", finishReason="MAX_TOKENS"), "PROVIDER_EMPTY_RESPONSE", 1),
    (b'{"candidates":[{"content":{"parts":[{"thought":true,"text":"private-marker"}]}}]}',
     "PROVIDER_EMPTY_RESPONSE", 1),
    (gemini("", finishReason="private-marker"), "PROVIDER_EMPTY_RESPONSE", 1),
    (gemini(KEY), "PROVIDER_REDACTED", 1),
    (b"x" * (512 * 1024 + 1), "PROVIDER_RESPONSE_TOO_LARGE", 1),
], ids=lambda v: "body" if isinstance(v, bytes) else None)
def test_transport_redaction_and_budget(local, caplog, response, code, count):
    client, wire = local
    app = client.app.state.copilot
    app.demo = llm.Provider.configure("openai", None, "other-key", wire)
    calls = []

    def transport(method, url, headers, data, deadline):
        assert headers["x-goog-api-key"] == KEY
        calls.append(deadline)
        if isinstance(response, type):
            raise response("private-marker")
        if isinstance(response, int):
            return response, b"private-marker"
        return 200, response

    app.transport = transport
    result = send(client, "Check Baron timing", model="custom-marker", **LIVE)
    answer = result.json()
    assert (answer.get("fallback_code") or answer.get("error", {}).get("code")) == code
    assert len(calls) == count and calls[0] == calls[-1] and not wire.calls
    assert all(marker not in result.text + caplog.text for marker in (KEY, "private-marker", "custom-marker"))
    records = [json.loads(line.removeprefix("copilot_transport ")) for line in caplog.messages
               if line.startswith("copilot_transport ")]
    assert all(set(r) == {"operation", "model_class", "attempt", "elapsed_ms", "http_status", "http_status_class",
                          "size_bucket", "candidate_count", "has_visible_text", "thought_only",
                          "finish_reason_bucket", "rejection_stage"} for r in records)
    assert [r["attempt"] for r in records] == list(range(1, count + 1))
    assert all(r["model_class"] == "custom" and "rejection_stage" in r for r in records)


def test_no_retry_after_cancel_or_low_budget(local):
    client, wire = local
    wire.status = 503
    app = client.app.state.copilot
    provider = llm.Provider.configure("gemini", None, KEY, wire)
    for budget, stopped in [(25, True), (5, False)]:
        with pytest.raises(llm.ProviderFailure):
            app._invoke(None, provider, budget, lambda p, d: p.chat("test", [], d), cancelled=lambda: stopped)
    assert len(wire.calls) == 2


@pytest.mark.parametrize("status, text, code", [
    (429, "", "PROVIDER_RATE_LIMITED"), (0, "", "PROVIDER_TIMEOUT"),
    (200, '{"ok":1}', "PROVIDER_EMPTY_RESPONSE"), (200, '{"ok":true}', None),
])
def test_generation_required(local, status, text, code):
    client, wire = local
    wire.statuses = [200, status]
    wire.reply = text
    response = client.post(ROOT + "test", headers=HEADER, json=dict(provider="gemini"))
    result = response.json()
    assert wire.methods == ["GET", "POST"] and result["credentials_ok"]
    assert result["ok"] == result["generation_ok"] == (code is None)
    assert result["failure_code"] == code and result["stt_supported"] and result["latency_ms"] >= 0
    assert response.status_code == (429 if status == 429 else 424 if code else 200)
    config = json.loads(wire.calls[-1][2])["generationConfig"]
    assert config["responseMimeType"] == "application/json" and config["maxOutputTokens"] == 128


@pytest.mark.parametrize("model", [LITE, FLASH, NEON, "custom-gemini"])
def test_chat_and_fast_voice(local, model):
    client, wire = local
    send(client, "Check Baron timing", model=model, **LIVE)
    config = json.loads(wire.calls[-1][2])["generationConfig"]
    assert "thinkingBudget" not in str(config)
    assert config["responseMimeType"] == "application/json"
    if model in (FLASH, NEON):
        assert config["thinkingConfig"] == {"thinkingLevel": "low"} and config["maxOutputTokens"] > 4096
    else:
        assert "thinkingConfig" not in config  # Flash-Lite defaults to minimal.
    response = client.post(ROOT + "transcribe", headers=HEADER, json=AUDIO | LIVE | {"model": model})
    assert response.status_code == 200
    assert wire.calls[-1][0].endswith((LITE if model in (FLASH, NEON) else model) + ":generateContent")


def test_envelope_and_scope(catalog_client, tmp_path, caplog):
    client, wire = catalog_client
    client.app.state.copilot.kb = KbService(navigation_kb(tmp_path), public_only=True)
    for form in ("\u043c\u0430\u0442\u0447\u0430\u043f", "\u043c\u0430\u0442\u0447\u0443\u043f", "\u043c\u0430\u0442\u0447 \u0430\u043f", "\u043c\u0430\u0442\u0447-\u0430\u043f", "\u043c\u0430\u0442\u0447‑\u0430\u043f", "\u043c\u0430\u0442\u0447 – \u0430\u043f", "\u043c\u0430\u0442\u0447—\u0430\u043f", "\u043c\u0430\u0442\u0447\u00a0\u0430\u043f",
                 "matchup", "match up", "match-up"):
        result = send(client, PAIR.replace("\u043c\u0430\u0442\u0447-\u0430\u043f", form), active_view="meta", meta_context=dict(role="TOP"))
        assert result.status_code == 200
        reply = result.json()
        assert "Gnar vs Dr. Mundo" in reply["reply"] and "\u043d\u0435\u0442 \u043e\u0447\u043d\u044b\u0445 \u0438\u0433\u0440" in reply["reply"]
        assert "%" not in reply["reply"] and "spawn" not in reply["reply"]
        action, = reply["proposed_actions"]
        assert (action["matchup_lane"], action["champion_search"], action["opponent_champion"]) == (
            "TOP", "Gnar", "Dr. Mundo")
    for text in ("\u0413\u043d\u0430\u0440 \u043f\u0440\u043e\u0442\u0438\u0432 \u0434\u043e\u043a\u0442\u043e\u0440\u0430 \u041c\u0443\u043d\u0434\u043e \u0442\u043e\u043f", "Compare Gnar and Dr. Mundo", "\u041f\u043e\u0440\u0456\u0432\u043d\u044f\u0439 Gnar \u0442\u0430 Dr. Mundo"):
        assert "Gnar vs Dr. Mundo" in send(client, text).json()["reply"]
    for text in ("Show me our player history", "\u0438\u0441\u0442\u043e\u0440\u0438\u044f \u0438\u0433\u0440\u043e\u043a\u0430"):
        assert send(client, text, **LIVE).json()["fallback_code"] == "UNAVAILABLE_SCOPE"
    assert "Lab / Research" in send(client, "Open Lab").json()["reply"]
    for text in ("\u041a\u0442\u043e \u0434\u0435\u0440\u0436\u0438\u0442 \u043f\u0440\u0438\u043e \u043d\u0430 \u0432\u0438\u043a\u0441\u0430\u0439\u0434\u0435?", "What else?"):
        result = send(client, text).json()
        assert result["fallback_code"] == "CLARIFICATION" and result["grounding_status"] != "VERIFIED"
        assert "spawn" not in result["reply"]
    assert not wire.calls
    for text in ("Check the exit.", ' \ufeff ```json\n{"reply":"Check the exit."}\n``` '):
        wire.reply = text
        assert send(client, "Check Baron timing", **LIVE).json()["mode_used"] == "byok"
    for text in ('{"reply":"private-marker"', ' ```json\n{"reply":"private-marker"}', "Check the exit."):
        wire.reply = text
        result = send(client, PAIR, **LIVE).json()
        assert result["fallback_code"] == "REPLY_UNVERIFIED" and "private-marker" not in str(result)
    assert "envelope_empty" in caplog.text and "private-marker" not in caplog.text
    wire.reply = '{"reply":"\u0414\u0430\u043d\u043d\u044b\u0445 \u043e \u043c\u0430\u0442\u0447\u0430\u043f\u0435 \u043d\u0435\u0434\u043e\u0441\u0442\u0430\u0442\u043e\u0447\u043d\u043e. \u0423\u0442\u043e\u0447\u043d\u0438\u0442\u0435 \u043b\u0438\u043d\u0438\u044e."}'
    assert send(client, PAIR, **LIVE).json()["mode_used"] == "byok"


def test_no_false_pairs_and_singular(real_catalog):
    for text in ("Gnar and Dr. Mundo", "Compare Gnar and Dr. Mundo together", "Compare Gnar and Dr. Mundo + Vi",
                 "Compare Gnar and Dr. Mundo lineup", "Compare Gnar and Dr. Mundo duo", "Compare Gnar and Gnar"):
        query = service._matchup_query(text, real_catalog)
        assert query is None or not query.opponent_id
    row = dict(champion_id="Warwick", name="Warwick", games=1, presence_pct="1.0%")
    answer = service._meta_reply(dict(meta=dict(synthetic=True, horizon={}, scope_label="sample"),
                                      meta_by_role={"TOP": [row]}), "Show meta")
    assert "(1 game)" in answer


def test_claim_boundaries():
    facts = dict(catalog={"Gnar": "Gnar", "DrMundo": "Dr. Mundo"}, mentioned=["Gnar", "DrMundo"])
    for text in ("I cannot verify a win rate for this pairing.", "No verified win probability is available.",
                 "Win rate not recorded.", "\u0412\u0438\u043d\u0440\u0435\u0439\u0442 \u043d\u0435 \u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0435\u043d.", "\u041d\u0435\u0442 \u0434\u0430\u043d\u043d\u044b\u0445 \u043e \u0432\u0438\u043d\u0440\u0435\u0439\u0442\u0435."):
        assert service._verified(text, facts, PAIR)
    for text in ("One minute before a verified spawn, check wards and wave setup or plan a trade.",
                 "Opening scouting data for FlyQuest in the meta view.",
                 "Gnar can teleport to any turret with his passive.", "Gnar always controls the lane into Dr. Mundo.",
                 "Dr. Mundo is the strongest blind pick.", "I cannot verify a win rate for this pairing. Gnar wins 99%.",
                 "No verified win probability is available. We will win.", "Gnar has the advantage."):
        assert not service._verified(text, facts, PAIR)


def test_custom_generation_and_player_isolation(catalog_client):
    client, wire = catalog_client
    ru = brief("\u041f\u043b\u0430\u043d \u043d\u0430 \u0440\u0435\u043a\u0435", "\u041f\u0440\u043e\u0432\u0435\u0440\u044c\u0442\u0435 \u043e\u0431\u0437\u043e\u0440.", section("\u0420\u043e\u043b\u0438", dict(kind="bullets", items=[
        node("\u041b\u0435\u0441 · \u041f\u0440\u043e\u0432\u0435\u0440\u044c\u0442\u0435 \u043f\u0440\u0438\u043e\u0440\u0438\u0442\u0435\u0442 \u043b\u0438\u043d\u0438\u0439."), node("\u041f\u043e\u0434\u0434\u0435\u0440\u0436\u043a\u0430 · \u041f\u043e\u0441\u0442\u0430\u0432\u044c\u0442\u0435 \u043e\u0431\u0437\u043e\u0440 \u0441 \u043b\u0435\u0441\u043d\u0438\u043a\u043e\u043c."),
        node("\u0414\u043e \u0432\u0442\u043e\u0440\u043e\u0433\u043e \u0434\u0440\u0430\u043a\u043e\u043d\u0430 \u043f\u0440\u043e\u0432\u0435\u0440\u044c\u0442\u0435 \u043e\u0431\u0437\u043e\u0440. \u0415\u0441\u043b\u0438 \u0441\u043e\u044e\u0437\u043d\u0438\u043a\u0438 \u0434\u0430\u043b\u0435\u043a\u043e, \u043e\u0442\u0441\u0442\u0443\u043f\u0438\u0442\u0435.")])))
    for question, draft in ((DRAGON, ru), (C2, phases()), (EN, english())):
        data = draft["brief_draft"]
        data["caveats"] = ["Verify cover.", "Verify cover.", "Check recalls."]
        if question == EN:
            data["sections"][0]["blocks"][0]["items"][0]["refs"] = ["foreign-marker"]
        wire.reply = "\ufeff```json\n" + json.dumps(draft) + "\n```"
        answer = send(client, question, forge_context=BOARD, **LIVE).json()
        assert answer["mode_used"] == "byok" and "foreign-marker" not in str(answer)
        delivered = answer["brief_draft"]
        assert len(delivered["caveats"]) == 4 and len(set(delivered["caveats"])) == 4
        if question == DRAGON:
            assert payload(wire)["layout"]["drakes"] == 2
        if question == EN:
            fact = delivered["sections"][0]["blocks"][0]["items"][0]
            assert fact["refs"] == [delivered["snapshot_ref"]]
    answer = send(client, DRAGON, forge_context=BOARD).json()
    items = answer["brief_draft"]["sections"][0]["blocks"][0]["items"]
    assert len(items) == 3 and "\u0432\u0442\u043e\u0440\u043e\u0433\u043e \u0434\u0440\u0430\u043a\u043e\u043d\u0430" in items[-1]["text"]
    assert "\u043f\u0440\u0438\u043e\u0440\u0438\u0442\u0435\u0442" in str(items) and "\u043e\u0431\u0437\u043e\u0440" in str(items)
    wire.reply = '{"focus":"safety"}'
    player = send(client, C3 + " STAFF_MARKER", forge_context=dict(BOARD, ally_slots=FIVE), **LIVE).json()
    assert not player["citations"] and "STAFF_MARKER" not in str(wire.calls[-1][2])
    issued = project(client, player, "issue")
    assert issued.status_code == 200 and "STAFF_MARKER" not in issued.text


def test_roles_and_lineup(catalog_client, tmp_path):
    client, wire = catalog_client
    state = practice(client)
    client.app.state.copilot.kb = KbService(navigation_kb(tmp_path), public_only=True)
    blocked = next(c["champion_id"] for c in state["draft"]["pool"] if not c["available"])
    bad = dict(kind="propose_forge_lineup", label="Invalid", rationale="Check pool.",
               ally_slots=[], enemy_slots=[], priority_bans=[dict(champion_id=blocked)])
    tasks = dict(kind="propose_role_tasks", label="Review roles", rationale="Review cover.",
                 tasks=[dict(role="TOP", phase="Early", trigger="Check priority.", fallback="Wait for cover.")])
    wire.reply = json.dumps(dict(reply="Review role tasks.", proposed_actions=[bad, tasks]))
    answer = send(client, "Generate Role Tasks", state, requested_intent="role_tasks", **LIVE).json()
    assert [a["kind"] for a in answer["proposed_actions"]] == ["propose_role_tasks"]
    assert answer["mode_used"] == "byok" and not answer["fallback_code"]
    assert "options omitted" in answer["reply"]
    wire.reply = json.dumps(dict(reply="Review role tasks.", proposed_actions=[dict(tasks, tasks=[]), tasks]))
    answer = send(client, "Generate Role Tasks", state, requested_intent="role_tasks", **LIVE).json()
    assert len(answer["proposed_actions"]) == 1 and "options omitted" in answer["reply"]
    for fields in ({}, LIVE):
        wire.reply = "Review the available picks."
        result = send(client, LINEUP, state, **fields).json()
        assert not result["fallback_code"]
        action, = result["proposed_actions"]
        assert not action["priority_bans"]
        slots = action["ally_slots"]
        available = {c["champion_id"] for c in state["draft"]["pool"] if c["available"]}
        assert len({s["role"] for s in slots}) == 5
        assert len({s["champion_id"] for s in slots} & available) == 5
    actions = send(client, "\u041e\u0442\u043a\u0440\u043e\u0439 \u043a\u0443\u0437\u043d\u0438\u0446\u0443 \u0438 \u043f\u043e\u043a\u0430\u0436\u0438 \u0442\u043e\u043f \u043c\u0435\u0442\u0443").json()["proposed_actions"]
    assert [(a["view"], a["auto_apply"], a["role_filter"]) for a in actions] == [
        ("forge", True, "TOP"), ("meta", False, "TOP")]
