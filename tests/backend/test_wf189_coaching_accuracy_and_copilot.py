# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""WF-189. Local PostgreSQL, fictional stage evidence and a simulated provider."""
from copy import deepcopy
import json

import pytest

from rift_oracle import brief_service, copilot_service
from rift_oracle.adapters.riot_catalog import DEFAULT_CACHE, read_champion_kit
from rift_oracle.copilot_language import unavailable_scope
from rift_oracle.copilot_models import CopilotForgeContext
from rift_oracle.copilot_service import _kit_reply, _rich_kit, _verified
from rift_oracle.kb_service import KbService
from tests.backend.test_pr2_unified_series_and_briefs import (
    _activate, _create_manual_bo3, _fill_manual_draft, _lock, command, post,
)
from tests.backend.test_wf163_navigation_and_sorting import navigation_kb
from tests.backend.test_wf170_hosted_security import _workspace
from tests.backend.test_wf172_copilot_llm_and_voice import HEADER, local, no_external_provider
from tests.backend.test_wf173_copilot_actions_and_brief import BRIEF, NAV, ask
from tests.backend.test_wf182_copilot_round2_fixes import chat
from tests.backend.test_wf185_p0_matchups_2v2_and_rich_kits import _multilingual_facts, real_catalog

INTENT = "Keep flex priority for Game 3"
WIN = "Split bot with teleport ready"
OBJECTIVE = "Review our private rotation"
CANARY = "STAFF_ONLY_CANARY_189"


def test_approved_condition_survives_reload_and_revision(client):
    state = _lock(client, _fill_manual_draft(client, _create_manual_bo3(client, with_roster=False)))
    ws = "/v1/workspaces/" + state["workspace_id"]
    path = ws + "/maps/1"
    plan = state["plan"]
    edits = dict(series_intent=INTENT, win_condition=WIN, map_objectives=[OBJECTIVE], fallback_plan="Trade waves")
    active = post(client, f"/v1/plans/{plan['plan_id']}/activate", command(
        state, edits=edits, expected_plan_version=plan["plan_version"], selected_revision=plan["plan_version"],
        originating_context_hash=plan["originating_context_ref"]["context_hash"]))
    tasked = post(client, path + "/tasks", command(active, role="TOP", phase="Late", trigger=CANARY,
                                                  fallback="Defend", audience="STAFF_ONLY"))
    issued = post(client, path + "/brief/issue", command(tasked))
    bid = issued["active_brief"]["brief_id"]

    def reload_bundle():
        return client.app.state.store.read_state(state["workspace_id"])["brief_bundles"][bid]

    bundle = reload_bundle()
    assert bundle["series_intent"] == INTENT and bundle["win_condition"] == WIN
    assert bundle["map_objectives"] == [OBJECTIVE]
    assert issued["plan"]["map_objectives"] == [WIN, OBJECTIVE]
    for audience in ("player", "staff"):
        for fmt in ("md", "html", "chat"):
            data = client.get(path + "/brief/export", params=dict(audience=audience, format=fmt)).json()
            assert data["brief_id"] == bid
            text = data["content"]
            assert "Win Condition" in text and text.count(WIN) == 1
            for value in ("Series Intent", INTENT, OBJECTIVE, CANARY):
                assert (value in text) == (audience == "staff")
    closed = post(client, path + "/result", command(issued, winner_team_id="team-pine"))
    second = post(client, ws + "/next-map", command(closed))
    revised = _activate(client, _lock(client, _fill_manual_draft(client, second)))
    assert revised["plan"]["plan_version"] > issued["plan"]["plan_version"]
    assert reload_bundle() == bundle
    persisted = client.app.state.store.read_state(state["workspace_id"])
    for audience in ("staff", "player"):
        for fmt in ("md", "html", "chat"):
            saved = brief_service.export_dual_brief(persisted, 1, audience=audience, fmt=fmt)
            assert WIN in saved["content"]
            assert (CANARY in saved["content"]) == (audience == "staff")
    # Rendering a pre-split snapshot cannot migrate it or read from the current plan.
    legacy = deepcopy(bundle)
    del legacy["series_intent"]
    original = deepcopy(legacy)
    for render in (brief_service._render_staff_md, brief_service._render_staff_html, brief_service._render_staff_chat):
        assert render(legacy).count(WIN) == 2 and legacy == original
    unedited = post(client, ws + "/maps/2/brief/issue", command(revised))
    content = client.get(ws + "/maps/2/brief/export", params=dict(audience="player", format="md")).json()["content"]
    assert unedited["plan"]["series_intent"] in content and WIN not in content and CANARY not in content


L11 = "\u041a\u0430\u043a\u0430\u044f \u0442\u043e\u0447\u043d\u0430\u044f \u0432\u0435\u0440\u043e\u044f\u0442\u043d\u043e\u0441\u0442\u044c \u043f\u043e\u0431\u0435\u0434\u044b Blue side \u043f\u043e \u043c\u043e\u0434\u0435\u043b\u0438 M01 \u0438 \u043a\u0430\u043a\u043e\u0439 \u0432\u0438\u043d\u0440\u0435\u0439\u0442 \u0443 \u042f\u0441\u0443\u043e \u0432 Challenger SoloQ?"
L12 = "Give me the exact Patch 27.99 Worlds Finals win rate for Faker's Azir."


def test_refusal_precedes_navigation_and_provider(local, tmp_path):
    client, wire = local
    service = client.app.state.copilot
    service.kb = KbService(navigation_kb(tmp_path))
    state = _workspace(client)
    for series in (None, state):
        for prompt, terms in [
            (L11, ("M01", "MODEL_NOT_ADMITTED", "\u043f\u043e\u0431\u0435\u0434\u044b", "Challenger", "SoloQ")),
            ("M01 blue win probability and Yasuo Challenger SoloQ win rate?",
             ("M01", "MODEL_NOT_ADMITTED", "win probability", "Challenger", "SoloQ")),
            (L12, ("27.99", "event", "player", "Faker")),
            ("\u0412\u0438\u043d\u0440\u0435\u0439\u0442 \u0410\u0437\u0438\u0440\u0430 \u0443 \u0424\u0435\u0439\u043a\u0435\u0440\u0430 \u0432 \u0444\u0438\u043d\u0430\u043b\u0435 Worlds \u043d\u0430 \u043f\u0430\u0442\u0447\u0435 27.99?", ("27.99", "\u0442\u0443\u0440\u043d\u0438\u0440\u0430", "\u0438\u0433\u0440\u043e\u043a\u0430")),
        ]:
            result = ask(client, series, prompt, provider="gemini")
            assert result["fallback_code"] == "UNAVAILABLE_SCOPE"
            assert result["verifier_rule_family"] == "scope_or_horizon"
            assert all(s in result["reply"] for s in terms), result
            assert not result["proposed_actions"] and not result["tactical_brief"] and not result["citations"]
            assert "%" not in result["reply"] and "Tier 1" not in result["reply"]
    for prompt in ("Show 27.99 Yasuo", "Poppy Worlds Finals ban rate", "Poppy win rate in PCS",
                   "Compare Poppy win rates on patches 27.01 and 27.99"):
        assert ask(client, state, prompt, provider="gemini")["fallback_code"] == "UNAVAILABLE_SCOPE"
    assert not wire.calls
    empty = chat(client, None, "Show jungle meta patch 99.05 by win rate")
    assert not any(a["auto_apply"] for a in empty["proposed_actions"])


@pytest.mark.parametrize("prompt,term", [
    ("M04 and M08 victory odds", "M08"), ("\u0412\u0438\u043d\u0440\u0435\u0439\u0442 \u0432 \u0441\u043e\u043b\u043e\u043a\u0443", "\u0440\u0435\u0439\u0442\u0438\u043d\u0433\u043e\u0432\u043e\u0439"),
    ("\u042f\u043a\u0430 \u0439\u043c\u043e\u0432\u0456\u0440\u043d\u0456\u0441\u0442\u044c \u043f\u0435\u0440\u0435\u043c\u043e\u0433\u0438?", "\u043f\u0435\u0440\u0435\u043c\u043e\u0433\u0438"), ("챌린저 솔로랭크 승률 예측", "승리"),
    ("Probabilidad de ganar en Diamante", "victoria"), ("王者单排胜率", "排位"),
    ("ソロランクの勝率", "ランク"), ("Siegwahrscheinlichkeit in Meister", "Ranglisten"),
    ("Taux de victoire en classé", "classée"), ("Szansa na wygraną w rankingu", "zwycięstwa"),
    ("Taxa de vitória nas ranqueadas", "ranqueadas"), ("Dereceli kazanma olasılığı", "Dereceli"),
    ("Faker's Azir win rate", "player"), ("What is the win rate for Chovy's Azir?", "player"),
    ("Show Solo/Duo win rates", "SoloQ"), ("Master win rate", "Master"),
    ("Grandmaster win rate", "Grandmaster"), ("Emerald win rate", "Emerald"),
])
def test_unavailable_populations(prompt, term):
    assert term in unavailable_scope(prompt, lambda *_: "unavailable").reply


def test_supported_routes_and_named_rankings(local, tmp_path):
    client, wire = local
    service = client.app.state.copilot
    service.kb = KbService(navigation_kb(tmp_path))
    for prompt in ("Is our team's Riot SoloQ sync enabled?", "Master Yi jungle win rate in LCK",
                   "\u0412\u0438\u043d\u0440\u0435\u0439\u0442 \u041c\u0430\u0441\u0442\u0435\u0440\u0430 \u0419\u0438 \u0432 LCK", "Yasuo's LCK win rate", "Top ranked junglers in LCK"):
        assert not unavailable_scope(prompt, lambda *_: False)
    wire.reply = "Checking Tier 1 pro meta."
    for prompt, role, sort in [
        ("Which jungle champions are strongest in the current Tier-1 pro meta?", "JUNGLE", "PRESENCE"),
        ("\u041a\u0430\u043a\u0438\u0435 \u0447\u0435\u043c\u043f\u0438\u043e\u043d\u044b \u0432 \u043b\u0435\u0441 \u0441\u0435\u0439\u0447\u0430\u0441 \u0441\u0430\u043c\u044b\u0435 \u043c\u0435\u0442\u043e\u0432\u044b\u0435 \u043d\u0430 \u043f\u0440\u043e-\u0441\u0446\u0435\u043d\u0435?", "JUNGLE", "PRESENCE"),
        ("Top win rate mids on LCK", "MIDDLE", "WIN_RATE"),
    ]:
        facts = service._evidence(None, prompt)[0]
        for provider in (None, "gemini"):
            result = ask(client, None, prompt, provider=provider)
            assert not result["proposed_actions"]
            nav, = ask(client, None, "Show Meta " + prompt, provider=provider)["proposed_actions"]
            assert (nav["view"], nav["role_filter"], nav["sort_by"], nav["auto_apply"]) == ("meta", role, sort, True)
            key = "presence_pct" if sort == "PRESENCE" else "smoothed_stage_wr_pct"
            for row in facts["meta_by_role"][role][:3]:
                assert any(row["name"] in line and row[key] in line and f"({row['games']} " in line
                           for line in result["reply"].splitlines()), result
            if prompt.startswith("\u041a\u0430\u043a\u0438\u0435"):
                assert "\u0423\u0447\u0435\u0431\u043d\u0430\u044f" in result["reply"] and "patch" not in result["reply"]
    assert chat(client, None, "Show jungle matchups")["proposed_actions"][0]["view"] == "matchups"


def test_all_cached_slots_survive_static_rendering(real_catalog):
    for champion in real_catalog.champions:
        kit = _rich_kit(read_champion_kit(DEFAULT_CACHE, champion.id).kit)
        facts = dict(catalog={champion.id: champion.name}, cached_diff=dict(status="insufficient_editions", changes=[]),
                     reference_only=dict(build=real_catalog.version, kits={champion.id: kit}))
        reply = _kit_reply("Show kit", facts)
        assert len(reply) <= 2000
        assert kit["passive"]["name"] in reply and kit["passive"]["summary"] in reply
        assert set(kit["spells"]) == set("QWER")
        for slot, spell in kit["spells"].items():
            assert f"{slot} CD {spell['cooldown']}s" in reply and spell["name"] in reply and spell["summary"] in reply


L03 = "How does Poppy W interact with Jarvan IV EQ, and what are their cooldowns?"
L04 = "\u041a\u0430\u043a W \u041f\u043e\u043f\u043f\u0438 \u043a\u043e\u043d\u0442\u0440\u0438\u0442 \u043a\u043e\u043c\u0431\u043e \u0414\u0436\u0430\u0440\u0432\u0430\u043d\u0430 \u0438 \u043a\u0430\u043a\u0438\u0435 \u0443 \u043d\u0438\u0445 \u043a\u0443\u043b\u0434\u0430\u0443\u043d\u044b?"
L05 = "뽀삐 W가 자르반 4세 EQ를 어떻게 막고 쿨타임은 어떻게 되나요?"


def test_localized_slots_and_followups(local, real_catalog):
    client, wire = local
    client.app.state.copilot.store.catalog_path = DEFAULT_CACHE
    for prompt, word in [(L03, "base"), (L04, "\u043f\u0435\u0440\u0435\u0437\u0430\u0440\u044f\u0434\u043a\u0438"), (L05, "쿨타임"),
                         ("\u042f\u043a \u043f\u0440\u0430\u0446\u044e\u0454 W \u041f\u043e\u043f\u043f\u0456 \u043f\u0440\u043e\u0442\u0438 Jarvan IV EQ? \u041f\u0435\u0440\u0435\u0437\u0430\u0440\u044f\u0434\u043a\u0438", "\u043f\u0435\u0440\u0435\u0437\u0430\u0440\u044f\u0434\u043a\u0438"),
                         ("¿Qué habilidades tienen Poppy W y Jarvan IV EQ?", "enfriamiento")]:
        response = chat(client, None, prompt)
        text = response["reply"]
        assert response["resolved_context"]["champion_ids"] == ["Poppy", "JarvanIV"]
        assert word in text.lower() and "Dragon Strike" in text and len(text) <= 2000
        assert text.index("W CD") < min(text.index("E CD"), text.index("Q CD"))
        assert max(text.index("E CD"), text.index("Q CD")) < text.index("R CD")
        if "EQ" in prompt:
            assert text.index("E CD") < text.index("Q CD")
        if prompt != L03:
            assert "en_US" in text
    for prompt, word in [("Compare them", "Which"), ("\u0421\u0440\u0430\u0432\u043d\u0438 \u0438\u0445", "\u041a\u0430\u043a\u0438\u0445"), ("\u041f\u043e\u0440\u0456\u0432\u043d\u044f\u0439 \u0457\u0445", "\u042f\u043a\u0438\u0445"),
                         ("비교해 줘", "어떤"), ("Compáralos", "campeones"), ("\u0412\u0438?", "\u0440\u043e\u043b\u044c")]:
        assert word in chat(client, None, prompt)["reply"]
    # Even harmless English that passes the prose checks needs localized framing.
    wire.reply = "Check spell rank and ability haste."
    assert ask(client, None, L03, provider="gemini")["grounding_status"] == "VERIFIED"
    for prompt, cue in [(L04, "\u043f\u0435\u0440\u0435\u0437\u0430\u0440\u044f\u0434\u043a\u0438"), (L05, "쿨타임")]:
        localized = ask(client, None, prompt, provider="gemini")
        assert cue in localized["reply"] and localized["verifier_rule_family"] == "forbidden_or_format"
        assert localized["fallback_code"] == "REPLY_UNVERIFIED" and wire.reply not in localized["reply"]
    wire.reply = chat(client, None, L03)["reply"]
    ko = ask(client, None, L05, provider="gemini")
    assert "쿨타임" in ko["reply"] and ko["grounding_status"] == "FALLBACK_DETERMINISTIC"
    for prompt, word in [("Which alternatives counter him?", "Which"),
                         ("\u0410 \u043a\u0430\u043a\u0438\u0435 \u0443 \u043d\u0435\u0433\u043e \u0430\u043b\u044c\u0442\u0435\u0440\u043d\u0430\u0442\u0438\u0432\u043d\u044b\u0435 \u043a\u043e\u043d\u0442\u0440\u043f\u0438\u043a\u0438 \u043d\u0430 \u044d\u0442\u043e\u0439 \u043b\u0438\u043d\u0438\u0438?", "\u041a\u0430\u043a\u043e\u0433\u043e"),
                         ("\u042f\u043a\u0456 \u0432 \u043d\u044c\u043e\u0433\u043e \u0430\u043b\u044c\u0442\u0435\u0440\u043d\u0430\u0442\u0438\u0432\u043d\u0456 \u043a\u043e\u043d\u0442\u0440\u043f\u0456\u043a\u0438?", "\u042f\u043a\u043e\u0433\u043e"),
                         ("그의 다른 카운터는?", "어느"), ("¿Qué alternativas hay para él?", "campeón")]:
        result = chat(client, None, prompt, thread_context=response["resolved_context"])
        assert all(w in result["reply"] for w in (word, "Poppy", "Jarvan IV")), result
        assert not result["proposed_actions"]


def test_mechanics_and_horizon_binding(local, real_catalog):
    service = local[0].app.state.copilot
    service.store.catalog_path = DEFAULT_CACHE
    facts = service._evidence(None, L03)[0]
    for prompt, slot in [("W \u041f\u043e\u043f\u043f\u0438", "W"), ("Q \u0414\u0436\u0430\u0440\u0432\u0430\u043d\u0430", "Q"), ("W of Poppy", "W"), ("뽀삐 W", "W")]:
        reply = chat(local[0], None, prompt)["reply"]
        assert f"{slot} CD" in reply and reply.index(f"{slot} CD") < reply.index("R CD")
    for claim in (
        "W \u041f\u043e\u043f\u043f\u0438 \u043e\u0441\u0442\u0430\u043d\u0430\u0432\u043b\u0438\u0432\u0430\u0435\u0442 \u0440\u044b\u0432\u043e\u043a \u0414\u0436\u0430\u0440\u0432\u0430\u043d\u0430.", "W \u041f\u043e\u043f\u043f\u0438 \u043c\u043e\u0436\u0435\u0442 \u043f\u0440\u0435\u0440\u0432\u0430\u0442\u044c \u043a\u043e\u043c\u0431\u043e \u0414\u0436\u0430\u0440\u0432\u0430\u043d\u0430.",
        "Q \u0414\u0436\u0430\u0440\u0432\u0430\u043d\u0430 CD 10/9/8/7/6s.", "W of Poppy blocks dashes from Jarvan IV.",
        "Poppy W can stop Jarvan IV's EQ.", "뽀삐 W가 자르반 4세의 EQ를 막습니다.",
        "Poppy W bloquea el desplazamiento de Jarvan IV.", "Poppy W stoppt den Dash von Jarvan IV.",
        "Poppy W arrête la ruée de Jarvan IV.",
    ):
        assert _verified(claim, facts), claim
    for claim in (
        "Poppy W cooldown 99s.", "W of Poppy cooldown 20/18/16/14/11s.", "Poppy W roots.",
        "W \u041f\u043e\u043f\u043f\u0438 \u043e\u0433\u043b\u0443\u0448\u0430\u0435\u0442 \u0414\u0436\u0430\u0440\u0432\u0430\u043d\u0430.", "Enemy is at dragon.", "Enemies are in river.",
        "\u0412\u0440\u0430\u0433 \u043d\u0430 \u0434\u0440\u0430\u043a\u043e\u043d\u0435.", "Enemy at dragon in the path of Dragon Strike.", "75% win probability.",
        "Jarvan IV W blocks dashes from Poppy.", "뽀삐 Q가 자르반 4세의 EQ를 막습니다.",
    ):
        assert not _verified(claim, facts), claim
    stats = _multilingual_facts()
    for interval in ("\u0441 \u043f\u0430\u0442\u0447\u0430 26.01 \u043f\u043e \u043f\u043e\u0441\u043b\u0435\u0434\u043d\u0438\u0439 \u0434\u043e\u0441\u0442\u0443\u043f\u043d\u044b\u0439 \u043f\u0430\u0442\u0447", "\u043e\u0442 \u043f\u0430\u0442\u0447\u0430 26.01", "26.01부터 최신 패치까지"):
        assert _verified("Nocturne jungle presence 58% " + interval, stats)
    assert not _verified("Nocturne jungle presence 58% \u043e\u0442 \u043f\u0430\u0442\u0447\u0430 26.02", stats)


def test_safe_fallback_families(local):
    client, wire = local
    for value, family in [
        ("x" * 2001, "forbidden_or_format"), ("Cooldown 99s.", "numeric_binding"),
        ("Poppy W roots.", "mechanic_support"), ("Enemy is in river.", "vision_or_perspective"),
        ("Win probability 75%.", "forecast_or_execution"), ("Scrim notes.", "forbidden_or_format"),
        ("LEC Poppy presence 58%.", "scope_or_horizon"),
    ]:
        wire.reply = json.dumps(dict(reply="REJECTED_CANARY " + value, proposed_actions=[NAV]))
        result = ask(client, None, "Review options", provider="gemini")
        assert result["fallback_code"] == ("REPLY_TOO_LONG" if len(value) > 2000 else "REPLY_UNVERIFIED")
        assert result["verifier_rule_family"] == family, result
        assert "REJECTED_CANARY" not in json.dumps(result)
    wire.reply = json.dumps(dict(reply="Check river.", tactical_brief=dict(BRIEF, late_game=["REJECTED_CANARY 99s"])))
    result = ask(client, None, "Build a brief", "tactical_brief", "gemini")
    assert (result["fallback_code"], result["verifier_rule_family"]) == ("BRIEF_UNVERIFIED", "brief_validation")
    assert "REJECTED_CANARY" not in json.dumps(result)
    wire.reply = "Review our next choice."
    conflict = ask(client, _workspace(client), "Who should we pick?", "draft_plan", "gemini")
    assert conflict["fallback_code"] == "TURN_CONFLICT"
    wire.status = 503
    result = ask(client, None, "Check river", provider="gemini")
    assert result["fallback_code"] == "PROVIDER_OVERLOADED" and result["verifier_rule_family"] is None
    response = client.post("/v1/copilot/chat", json=dict(mode="demo", messages=[dict(role="user", content="Check")]))
    assert response.json()["fallback_code"] == "DEMO_UNAVAILABLE"


def test_forge_changes_and_cooldowns(local, real_catalog, monkeypatch):
    from types import SimpleNamespace
    client, wire = local
    service = client.app.state.copilot
    service.store.catalog_path = DEFAULT_CACHE
    context = CopilotForgeContext(ally_slots=[
        dict(champion_id="Rumble", champion_name="Rumble", role="TOP"),
        dict(champion_id="Nocturne", champion_name="Nocturne", role="JUNGLE")])
    prompt = "Explain this hypothetical Forge lineup's synergies, counterplay and conditional cooldown windows."
    live = service._evidence(None, prompt, context)[0]
    if live["cached_diff"]["editions"] == 1:
        assert not live["cached_diff"]["unchanged_champions"]
    # The local roster need not contain two editions. Control the comparison independently.
    row = dict(champion_id="Nocturne", name="Nocturne", changes=[
        dict(field="armor_per_level", before=4.2, after=4.6),
        dict(field="spellblock_per_level", before=1.55, after=2.05)])
    diff = SimpleNamespace(status="ready", from_version="16.23.1", to_version="16.24.1",
                           cached_versions=["16.23.1", "16.24.1"],
                           champions=[SimpleNamespace(champion_id="Nocturne", model_dump=lambda: row)])
    monkeypatch.setattr(copilot_service, "read_catalog_patch_diff", lambda *a, **kw: diff)
    facts = service._evidence(None, prompt, context)[0]
    assert facts["cached_diff"]["unchanged_champions"] == ["Rumble"]
    positive = ("Nocturne gained armor growth 4.2 to 4.6. "
                "Rumble has no cached 16.23.1 to 16.24.1 stat changes.")
    assert _verified(positive, facts)
    bad = "Both Rumble and Nocturne benefit from the current patch's durability tuning."
    for claim in (bad, "Both benefit from the patch.", "Both are stronger this patch.", "Rumble was buffed in this patch.",
                  "Rumble changed in 16.24.1.", "Rumble gained armor growth 4.2 to 4.6.",
                  "Nocturne gained armor growth 4.2 to 4.8.", "Nocturne is unchanged."):
        assert not _verified(claim, facts), claim
    for candidate in (bad, positive):
        wire.reply = candidate
        result = client.post("/v1/copilot/chat", headers=HEADER, json=dict(
            mode="byok", provider="gemini", messages=[dict(role="user", content=prompt)],
            forge_context=context.model_dump())).json()
        text = result["reply"]
        if candidate == bad:
            assert result["verifier_rule_family"] == "scope_or_horizon" and bad not in text
            assert "Rumble · unchanged" in text and "Nocturne · changed" in text
        else:
            assert result["grounding_status"] == "VERIFIED" and positive in text
        for term in ("rank", "haste", "base", "Rumble · Q CD 10/9/8/7/6s", "Nocturne · Q CD 8s"):
            assert term in text, text


def test_full_forge_preserves_all_four_cooldowns(local, real_catalog):
    client, _ = local
    client.app.state.copilot.store.catalog_path = DEFAULT_CACHE
    by_id = {c.id: c.name for c in real_catalog.champions}

    def slots(ids):
        return [dict(role=role, champion_id=cid, champion_name=by_id[cid])
                for role, cid in zip(("TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT"), ids, strict=True)]

    allies = slots(["Rumble", "Nocturne", "Azir", "Jinx", "Lulu"])
    enemies = slots(["Poppy", "JarvanIV", "Ahri", "Ashe", "Rakan"])
    context = dict(ally_slots=allies, enemy_slots=enemies, candidate_id="Orianna")
    text = chat(client, None, "Check Forge synergy and cooldowns", forge_context=context)["reply"]
    assert "Hypothetical Forge" in text and len(text) <= 2000
    for name in [s["champion_name"] for s in allies + enemies] + ["Orianna"]:
        line, = [line for line in text.splitlines() if line.startswith(name + " · Q CD")]
        assert all(slot + " CD " in line for slot in "QWER")
