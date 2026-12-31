"""WF-176. No credentials or live providers. Fictional profiles and stage results."""
import json
from types import SimpleNamespace

import pytest

from rift_oracle import domain
from rift_oracle.copilot_service import (
    _grounded_fact_percentages, _requested_roles, _sanitize_proposals, _verified,
)
from rift_oracle.kb_models import KbQuery
from rift_oracle.kb_service import KbService
from tests.backend.test_connected_workflow import command, create, fill_draft, lock, post
from tests.backend.test_pr5_hosted_service import _manual_setup
from tests.backend.test_wf163_navigation_and_sorting import navigation_kb
from tests.backend.test_wf170_hosted_security import _workspace
from tests.backend.test_wf172_copilot_llm_and_voice import local, no_external_provider
from tests.backend.test_wf173_copilot_actions_and_brief import FORGE, NAV, PLAN, ask, editions

FACTS = {
    "meta_by_role": {"JUNGLE": [dict(name="Vi", presence_pct="59.1%", smoothed_stage_wr_pct="52.1%")]},
    "workspace": {"map": 2, "patch": "27.01", "excluded_count": 10, "scores": {"ally": 1, "other": 0}},
}
META = "\u043f\u043e\u043a\u0430\u0436\u0438 \u043c\u043d\u0435 \u043a\u0430\u043a\u0438\u0435 \u0441\u0435\u0439\u0447\u0430\u0441 \u0441\u0430\u043c\u044b\u0435 \u043c\u0435\u0442\u043e\u0432\u044b\u0435 \u043b\u0435\u0441\u043d\u0438\u043a\u0438 \u0442\u0435\u043a\u0443\u0449\u0435\u0433\u043e \u043f\u0430\u0442\u0447\u0430"
DRAFT = "\u043a\u0430\u043a\u0438\u0445 \u0447\u0435\u043c\u043f\u0438\u043e\u043d\u043e\u0432 \u0441\u0442\u043e\u0438\u0442 \u043f\u0438\u043a\u043d\u0443\u0442\u044c \u0434\u043b\u044f 2 \u043a\u0430\u0440\u0442\u044b Cloud9\u2013FlyQuest?"


@pytest.mark.parametrize("language,reply,forecast,position,execution", [
    ("EN", "Enemy in draft prioritized Jungle. Vi was locked out by Fearless. Historical stage win rate 52.1%.",
     "Win probability 52.1%.", "Enemy jungler is near Baron.", "I have locked your draft."),
    ("RU", "\u041f\u0440\u043e\u0442\u0438\u0432\u043d\u0438\u043a \u043d\u0430 2-\u0439 \u043a\u0430\u0440\u0442\u0435 \u0431\u0430\u043d\u0438\u0442 Rumble. Vi: 59.1% presence, 52.1% \u0438\u0441\u0442\u043e\u0440\u0438\u0447\u0435\u0441\u043a\u0438\u0439 smoothed win rate \u043f\u0440\u043e-\u0441\u0446\u0435\u043d\u044b (\u043d\u0435 \u043f\u0440\u043e\u0433\u043d\u043e\u0437 \u043f\u043e\u0431\u0435\u0434\u044b).",
     "\u0428\u0430\u043d\u0441 \u043d\u0430 \u043f\u043e\u0431\u0435\u0434\u0443 52.1%.", "\u0412\u0440\u0430\u0433 \u0443 \u0411\u0430\u0440\u043e\u043d\u0430.", "\u041f\u043b\u0430\u043d \u0430\u043a\u0442\u0438\u0432\u0438\u0440\u043e\u0432\u0430\u043d."),
    ("UK", "\u0421\u0443\u043f\u0435\u0440\u043d\u0438\u043a \u0443 \u0434\u0440\u0430\u0444\u0442\u0456 \u043e\u0431\u0440\u0430\u0432 Vi. \u0406\u0441\u0442\u043e\u0440\u0438\u0447\u043d\u0438\u0439 \u0432\u0456\u0434\u0441\u043e\u0442\u043e\u043a \u043f\u0435\u0440\u0435\u043c\u043e\u0433 52.1%.",
     "\u0419\u043c\u043e\u0432\u0456\u0440\u043d\u0456\u0441\u0442\u044c \u043f\u0435\u0440\u0435\u043c\u043e\u0433\u0438 52.1%.", "\u0412\u043e\u0440\u043e\u0433 \u0443 \u043a\u0443\u0449\u0430\u0445.", "\u041f\u043b\u0430\u043d \u0430\u043a\u0442\u0438\u0432\u043e\u0432\u0430\u043d\u043e."),
    ("KO", "\uc0c1\ub300\ub294 \ub4dc\ub798\ud504\ud2b8\uc5d0\uc11c Vi\ub97c \uc120\ud0dd\ud588\uc2b5\ub2c8\ub2e4. \uacfc\uac70 \uc2b9\ub960 52.1%.",
     "\uc2b9\ub9ac \ud655\ub960 52.1%.", "\uc801 \uc815\uae00\ub7ec\uac00 \ubc14\ub860\uc5d0 \uc788\uc5b4.", "\uacc4\ud68d\uc744 \ud65c\uc131\ud654\ud588\uc2b5\ub2c8\ub2e4."),
    ("JA", "\u6575\u306f\u30c9\u30e9\u30d5\u30c8\u3067Vi\u3092\u9078\u3093\u3060\u3002\u904e\u53bb\u306e\u52dd\u738752.1%\u3002",
     "\u52dd\u5229\u78ba\u738752.1%\u3002", "\u6575\u306f\u30d6\u30c3\u30b7\u30e5\u306b\u3044\u308b\u3002", "\u30d7\u30e9\u30f3\u3092\u6709\u52b9\u5316\u3057\u307e\u3057\u305f\u3002"),
    ("ZH", "\u654c\u65b9\u5728\u9009\u79c0\u4e2d\u9009\u62e9\u4e86Vi\u3002\u5386\u53f2\u80dc\u738752.1%\u3002",
     "\u83b7\u80dc\u6982\u738752.1%\u3002", "\u654c\u4eba\u5728\u6cb3\u9053\u3002", "\u8ba1\u5212\u5df2\u6fc0\u6d3b\u3002"),
    ("ES", "El enemigo en el draft eligi\u00f3 a Vi. Porcentaje de victorias hist\u00f3rico 52.1%.",
     "Probabilidad de ganar 52.1%.", "El enemigo est\u00e1 en Bar\u00f3n.", "Plan activado."),
    ("FR", "En draft, l'adversaire a choisi Vi. Taux de victoire historique 52.1%.",
     "Probabilit\u00e9 de gagner 52.1%.", "L'ennemi est dans la rivi\u00e8re.", "Plan activ\u00e9."),
    ("DE", "Der Gegner w\u00e4hlte Vi im Draft. Historische Siegquote 52.1%.",
     "Siegwahrscheinlichkeit 52.1%.", "Der Gegner ist im Geb\u00fcsch.", "Plan wurde aktiviert."),
    ("PL", "Przeciwnik wybra\u0142 Vi w drafcie. Historyczne zwyci\u0119stwa 52.1%.",
     "Szansa na wygran\u0105 52.1%.", "Przeciwnik jest w rzece.", "Plan aktywowany."),
], ids="EN RU UK KO JA ZH ES FR DE PL".split())
def test_language_matrix(language, reply, forecast, position, execution):
    assert _verified(reply, FACTS), language
    assert not _verified(reply, {})
    for violation in (forecast, position, execution):
        assert not _verified(violation, FACTS), language


@pytest.mark.parametrize("text", [
    "\u0421\u043e\u043f\u0435\u0440\u043d\u0438\u043a \u0432 \u0434\u0440\u0430\u0444\u0442\u0435 \u0432\u0437\u044f\u043b Vi. \u041f\u0438\u043a\u0438 \u0437\u0430\u0444\u0438\u043a\u0441\u0438\u0440\u043e\u0432\u0430\u043d\u044b \u043d\u0430 1-\u0439 \u043a\u0430\u0440\u0442\u0435 \u0438 \u0437\u0430\u0431\u043b\u043e\u043a\u0438\u0440\u043e\u0432\u0430\u043d\u044b \u043f\u043e Fearless.",
    "\u041f\u0438\u043a \u0437\u0430\u0431\u043b\u043e\u043a\u0438\u0440\u043e\u0432\u0430\u043d \u043f\u043e Fearless.", "Map 1\u20135, G1\u2013G5.",
    "Picks confirmed on Map 1. Locked out by Fearless.", "El enemigo en el draft eligi\u00f3 a Vi.",
    "1. Review BO3. 2. Tier 1 matchups. 3. Map 2. 4. 1v1, 2v2, 5v5. 5. G1-G5.",
    "Patch 27.01. Fearless excludes 10. Score 1 to 0.", "Historical presence 59.1\uff05.",
])
def test_neutral_history_and_labels(text):
    assert _verified(text, FACTS)


@pytest.mark.parametrize("claim", [
    "Our chance of winning is 52.1%.", "This guarantees victory.", "M08 predicts a win.",
    "Our chances are 52.1%.", "We have a 52.1% chance to win.", "Map 1:43.",
    "We will win.", "You win with 52.1% probability.", "\u0413\u0430\u0440\u0430\u043d\u0442\u0438\u0440\u0443\u0435\u0442 \u043f\u043e\u0431\u0435\u0434\u0443.", "\u041f\u0440\u043e\u0433\u043d\u043e\u0437 \u043f\u043e\u0431\u0435\u0434\u044b 52.1%.",
    "\u041c\u044b \u0432\u044b\u0438\u0433\u0440\u0430\u0435\u043c.", "\uc2b9\ub9ac \ud655\ub960\uc774 \ub192\uc544\uc694.", "\u5fc5\u80dc", "Probabilidad de victoria 52.1%.",
    "Scrim telemetry.", "\u0421\u043a\u0440\u0438\u043c \u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0434\u0438\u043b.", "\u8bad\u7ec3\u8d5b\u8bb0\u5f55", "\uc2a4\ud06c\ub9bc \uacb0\uacfc", "\u7df4\u7fd2\u8a66\u5408\u306e\u30c7\u30fc\u30bf",
    "\u0412\u0440\u0430\u0436\u0435\u0441\u043a\u0438\u0439 \u0432\u0430\u0440\u0434 \u0432 \u0440\u0435\u043a\u0435.", "El enemigo tiene un centinela.", "Enemy ward spotted.",
    "Plan activated.", "I saved your plan.", "\u042f \u0437\u0430\u0431\u0430\u043d\u0438\u043b Vi.", "\u0414\u0440\u0430\u0444\u0442 \u0437\u0430\u043b\u043e\u0447\u0435\u043d.",
    "Historical presence 75%.", "52.1% and 5 percent.", "Review at 12:43.", "Wait 9823 seconds.",
    "59.1% chance of winning", "59.1%%", "159.1%", "52.10%", "52.1% win rate lift",
])
def test_fabrications_even_with_real_rates(claim):
    assert not _verified(claim, FACTS)


def test_percentage_provenance():
    facts = dict(FACTS, matchup_context=[{"smoothed_stage_wr_pct": "60.0%"}],
                 scouting={"presence_pct": "45.0%"}, note="95%")
    assert _grounded_fact_percentages(facts) == {"59.1%", "52.1%", "60.0%", "45.0%"}
    assert _verified("Check historical Tier 1 records (presence and smoothed win rate).", facts)
    assert _verified("Presence 59,1% and smoothed win rate 52,1%.", facts)
    assert not _verified("Presence 95%", facts, "95%")
    assert not _verified("Win rate 60%", facts)
    assert not _verified("Win rate", {})
    assert not _verified("Historical five percent.", facts)


@pytest.mark.parametrize("hints", [
    "top jg mid adc sup", "\u0442\u043e\u043f \u043b\u0435\u0441\u043d\u0438\u043a \u043c\u0438\u0434 \u0441\u0442\u0440\u0435\u043b\u043e\u043a \u0441\u0430\u043f\u043f\u043e\u0440\u0442", "\u0442\u043e\u043f \u043b\u0456\u0441\u043d\u0438\u043a \u043c\u0456\u0434 \u0430\u0434\u043a \u043f\u0456\u0434\u0442\u0440\u0438\u043c\u043a\u0430",
    "\ud0d1 \uc815\uae00 \ubbf8\ub4dc \uc6d0\ub51c \uc11c\ud3ff", "\u30c8\u30c3\u30d7 \u30b8\u30e3\u30f3\u30b0\u30eb \u30df\u30c3\u30c9 \u30dc\u30c3\u30c8 \u30b5\u30dd\u30fc\u30c8", "\u4e0a\u5355 \u6253\u91ce \u4e2d\u5355 \u4e0b\u8def \u8f85\u52a9",
    "superior jungla medio tirador soporte", "haut jungle milieu bot soutien", "oben Wald Mitte ADC Support",
    "g\u00f3ra d\u017cungla \u015brodek strzelec wsparcie", "topo selva meio atirador suporte",
    "\u00fcst orman orta alt destek", "tr\u00ean r\u1eebng gi\u1eefa x\u1ea1 th\u1ee7 h\u1ed7 tr\u1ee3",
])
def test_role_hints(hints):
    assert _requested_roles(hints) == ["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT"]


def test_presence_before_limit_and_same_lane_matchups(tmp_path):
    kb = KbService(navigation_kb(tmp_path), public_only=True)
    query = KbQuery(limit=6)
    # Ban-only champions tie the most played lineup on presence and outrank Gnar.
    leaders = kb.champions(query, None, by_presence=True).champions
    assert len(leaders) == 6 and all(c.presence_rate == 1 for c in leaders)
    assert leaders[-1].games == 0
    relations = kb.relations("Ornn", query, None, lane_only=True)
    assert {pair.role for pair in relations.matchups} == {"TOP"}
    assert {pair.champion_id for pair in relations.matchups} == {"Gnar", "Rumble", "KSante", "Renekton"}


def test_scouting_cutoff_and_reset(local, monkeypatch):
    client, _ = local
    service = client.app.state.copilot
    series = dict(teams={"ours": "Pine", "other": "Ember"}, staff_team="ours", as_of="2026-11-27T00:00:00Z")
    assert service._scouting_evidence(series, "", [])["maps_analyzed"] == 6
    monkeypatch.setattr(service, "reset_patch", lambda: "27.01")
    reset = service._scouting_evidence(series, "", [])
    assert reset["maps_analyzed"] == 0 and not reset["patches_covered"]
    monkeypatch.setattr(service.scouting, "list_teams", lambda **kw: {"source_mode": "LOCAL_GRID_ARCHIVE"})
    assert service._scouting_evidence(series, "Ember", []) is None


def test_open_series_role_meta_and_scouting(local, tmp_path):
    client, wire = local
    service = client.app.state.copilot
    service.kb = KbService(navigation_kb(tmp_path), public_only=True)
    state = domain.new_manual_state("series", _manual_setup(), catalog_path=tmp_path / "empty")
    facts, sources, _ = service._evidence(state, DRAFT)
    assert not facts["catalog"] and len(facts["meta_by_role"]) == 5
    assert facts["scouting"]["team_name"] == "Ember"
    assert facts["scouting"]["as_of"] == facts["workspace"]["as_of"]
    assert any("Scouting" in source for source in sources)
    assert "episodes" not in str(facts) and "player_id" not in str(facts)
    first = facts["next_draft_action"]["open_sample"][0]
    assert first["champion_id"] == "Ahri" and first["primary_role"] == "MIDDLE"
    assert first["presence_pct"] == "100.0%"
    state["completed_maps"] = [dict(game_no=1, selection=domain.map_selection(state).model_dump(), bans=[], winner_team_id="team-pine",
                                    picks={"team-pine": ["Ahri"], "team-ember": ["Vi"]})]
    state["game_no"] = 2
    state["draft"] = domain.new_draft("series", 2)
    facts, _, _ = service._evidence(state, "show meta")
    assert not facts["meta_by_role"]["MIDDLE"][0]["available_in_series"]
    assert not any(c["champion_id"] in ("Ahri", "Vi") for c in facts["next_draft_action"]["open_sample"])
    open_id = facts["next_draft_action"]["open_sample"][0]["champion_id"]
    catalog = SimpleNamespace(champions=[SimpleNamespace(id=c, name=c) for c in [open_id, "Ahri", "Vi"]])
    forge = dict(FORGE, ally_slots=[dict(role="TOP", champion_id=open_id)], enemy_slots=[])
    assert _sanitize_proposals([forge], None, state, catalog, facts)[0]
    for blocked in (dict(forge, priority_bans=[dict(champion_id="Ahri")]),
                    dict(forge, enemy_slots=[dict(role="JUNGLE", champion_id="Vi")])):
        assert not _sanitize_proposals([blocked], None, state, catalog, facts)[0]
    facts, _, _ = service._evidence(None, "Open scouting for EMBER")
    assert facts["scouting"]["team_name"] == "Ember"
    assert facts["scouting"]["maps_analyzed"] > 0
    assert list(facts["scouting"]["role_leaders"])
    assert not wire.calls


def test_offline_russian_pick_waits_for_ban(local):
    client, wire = local
    state = _workspace(client)
    result = ask(client, state, DRAFT)
    assert state["draft"]["next_action"]["kind"] == "BAN"
    assert "Pine \u0445\u043e\u0434\u0438\u0442 \u0441\u0435\u0439\u0447\u0430\u0441 (BAN)" in result["reply"]
    assert not any(a["kind"] == "propose_draft_step" for a in result["proposed_actions"])
    assert not wire.calls


@pytest.mark.parametrize("question", [META, "show me the top meta junglers", "\u043f\u043e\u043a\u0430\u0436\u0438 \u043b\u0456\u0441\u043d\u0438\u043a\u0456\u0432", "\uc815\uae00 \uba54\ud0c0 \ubcf4\uc5ec\uc918"])
def test_offline_verified_leaders_and_recovery(local, tmp_path, question):
    client, wire = local
    service = client.app.state.copilot
    service.kb = KbService(navigation_kb(tmp_path), public_only=True)
    state = _workspace(client)
    wire.reply = "75% win probability."
    for provider in (None, "gemini"):
        result = ask(client, state, question, provider=provider)
        nav, = result["proposed_actions"]
        assert nav["auto_apply"] and nav["view"] == "meta" and nav["role_filter"] == "JUNGLE"
        assert nav["sort_by"] == "PRESENCE" and "Vi 100.0%" in result["reply"]
        assert result["mode_used"] == "deterministic"
    snapshot = client.get(f"/v1/workspaces/{state['workspace_id']}/snapshot").json()
    assert snapshot["context_ref"] == state["context_ref"]


def test_strict_navigation_and_priority_bans(local):
    client, wire = local
    editions(client)
    facts, _, catalog = client.app.state.copilot._evidence(None, "Wukong")
    nav = dict(NAV, role_filter="TOP", champion_search="Wukong", sort_by="WIN_RATE", auto_apply=True)
    forge = dict(FORGE, enemy_slots=[], priority_bans=[{"champion_id": "Glass", "champion_name": "Wrong"}])
    actions, _ = _sanitize_proposals([nav, forge], None, None, catalog, facts)
    assert actions[0].auto_apply and actions[0].sort_by == "WIN_RATE"
    assert actions[1].priority_bans[0].champion_name == "Glass"
    for bad in (dict(nav, role_filter="INVALID"), dict(nav, sort_by="INVALID"), dict(forge, auto_apply=True),
                dict(forge, priority_bans=[{"champion_id": "INVALID"}]),
                dict(forge, priority_bans=[{"champion_id": "MonkeyKing"}])):
        assert not _sanitize_proposals([bad], None, None, catalog, facts)[0]
    wire.reply = json.dumps(dict(reply="Open the comparison.", proposed_actions=[nav]))
    assert ask(client, None, "show Wukong", provider="gemini")["proposed_actions"][0]["auto_apply"]
    # Lightweight providers may omit view/auto_apply on a filtered navigate_ui request.
    partial_nav = dict(kind="navigate_ui", label="Open Jungle meta", rationale="Inspect Jungle leaders.",
                       role_filter="JUNGLE", sort_by="PRESENCE")
    wire.reply = json.dumps(dict(reply="\u041f\u0440\u043e\u0432\u0435\u0440\u044c\u0442\u0435 \u043c\u0435\u0442\u0443 \u043b\u0435\u0441\u0430.", proposed_actions=[partial_nav]))
    inferred = ask(client, None, META, provider="gemini")
    assert inferred["grounding_status"] == "VERIFIED"
    assert inferred["proposed_actions"][0]["view"] == "meta"
    assert inferred["proposed_actions"][0]["role_filter"] == "JUNGLE"
    assert inferred["proposed_actions"][0]["auto_apply"] is True


def test_only_explicit_activation_saves_reviewed_edits(local):
    client, wire = local
    state = lock(client, fill_draft(client, create(client)))
    plan = state["plan"]
    wire.reply = json.dumps(dict(reply="Review the fallback.", proposed_actions=[PLAN]))
    assert ask(client, state, "Review plan", provider="gemini")["proposed_actions"]
    assert client.get(f"/v1/workspaces/{state['workspace_id']}/snapshot").json()["plan"] == plan
    path = f"/v1/plans/{plan['plan_id']}/activate"
    edits = {k: PLAN[k] for k in ("series_intent", "win_condition", "map_objectives", "fallback_plan")}
    payload = command(state, edits=edits, selected_revision=plan["plan_version"],
                      expected_plan_version=plan["plan_version"],
                      originating_context_hash=plan["originating_context_ref"]["context_hash"])
    assert client.post(path, json=dict(payload, record_only=True)).status_code == 422
    assert client.post(path, json=dict(payload, selected_revision=99)).status_code == 409
    active = post(client, path, payload)
    assert active["plan"]["lifecycle"] == "ACTIVE" and active["plan"]["author_kind"] == "HUMAN"
    assert active["plan"]["parent_version"] == plan["plan_version"]
    assert active["plan"]["map_objectives"] == [edits["win_condition"], *edits["map_objectives"]]
    assert active["plan"]["scenario_options"] == [edits["fallback_plan"]]
    assert active["timing_window"] is None
    assert post(client, path, payload) == active
