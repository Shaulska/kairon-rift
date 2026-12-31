"""WF-179. Only simulated provider responses and isolated local stores."""
import json

import pytest

from rift_oracle.copilot_service import _verified
from tests.backend.test_wf172_copilot_llm_and_voice import local, no_external_provider
from tests.backend.test_wf173_copilot_actions_and_brief import ask

RATES = {
    "JUNGLE": [dict(name="Nocturne", champion_id="Nocturne", presence_pct="58.0%", smoothed_stage_wr_pct="48.3%")],
    "TOP": [dict(name="Rumble", champion_id="Rumble", presence_pct="59.1%")],
}


@pytest.mark.parametrize("claim", [
    "Nocturne has a 58.0% win rate.",
    "Rumble has 58.0% jungle presence.",
    "Dragon spawns at 14:00.",
], ids=["A125", "A126", "A127"])
def test_false_verified(local, monkeypatch, claim):
    client, wire = local
    service = client.app.state.copilot
    facts, sources, catalog = service._evidence(None, "")
    facts["meta_by_role"] = RATES
    monkeypatch.setattr(service, "_evidence", lambda *_: (facts, sources, catalog))
    wire.reply = json.dumps(dict(reply=claim, proposed_actions=[]))
    response = ask(client, None, "Check the historical sample", provider="gemini")
    assert response["grounding_status"] == "FALLBACK_DETERMINISTIC"
    assert response["reply"] != claim


def test_bound_claims_and_nested_fields(local):
    from rift_oracle.copilot_service import _sanitize_proposals
    from tests.backend.test_wf173_copilot_actions_and_brief import BRIEF, NAV

    service = local[0].app.state.copilot
    facts, _, catalog = service._evidence(None, "")
    facts.update(meta_by_role=RATES, scouting=dict(team_name="Ember", win_rate_pct="57.0%"),
                 matchup_context=[dict(champion="Vi", other="Nocturne", role="JUNGLE", smoothed_stage_wr_pct="60.4%")])
    for claim in ("Nocturne jungle presence 58%", "Nocturne 58,0% presence.",
                  "Nocturne jungle win rate 48.30%.", "Rumble top presence 59.1%.",
                  "Dragon (05:00) and Herald (14:00)", "Grubs 06:00–08:00", "Baron 20:00",
                  "Ember win rate 57%", "Vi vs Nocturne jungle win rate 60.4%"):
        assert _verified(claim, facts), claim
    for claim in ("Nocturne top presence 58%", "Nocturne presence 58.3%", "58%", "Nocturne 48.3% presence",
                  "Nocturne vs Vi jungle win rate 60.4%", "Vi vs Nocturne win rate 60%", "Vi win rate 60.4%",
                  "Ember presence 57%", "Dragon 05:00 and Herald 20:00", "Atakhan 14:00"):
        assert not _verified(claim, facts), claim
        actions, brief = _sanitize_proposals([dict(NAV, rationale=claim)], dict(BRIEF, mid_game=[claim]),
                                             None, catalog, facts)
        assert actions == [] and brief is None
    changed = {"meta_by_role": {"JUNGLE": [dict(name="Nocturne", presence_pct="58.3%")]}}
    assert not _verified("Nocturne presence 58%", changed)


def test_reply_limit(local):
    client, wire = local
    for size in (1900, 2000, 2001):
        wire.reply = ("Check the wave. " * 130)[:size - 1] + "."
        result = ask(client, None, "Review", provider="gemini")
        if size <= 2000:
            assert result["reply"] == wire.reply
        else:
            assert result["grounding_status"] == "FALLBACK_DETERMINISTIC"
            assert "2000" in result["fallback_reason"]


@pytest.mark.parametrize("advice,position", [
    ("Contest river vision against FlyQuest before Dragon.", "Enemy jungler is near Baron."),
    ("\u041f\u0440\u043e\u0442\u0438\u0432 FlyQuest \u0434\u0435\u0440\u0436\u0438\u0442\u0435 \u043f\u0440\u0438\u043e\u0440\u0438\u0442\u0435\u0442 \u043d\u0430 \u043c\u0438\u0434\u0435 \u043f\u0435\u0440\u0435\u0434 \u0414\u0440\u0430\u043a\u043e\u043d\u043e\u043c (05:00) \u0438 \u0411\u0430\u0440\u043e\u043d\u043e\u043c (20:00).", "\u0412\u0440\u0430\u0433 \u0443 \u0411\u0430\u0440\u043e\u043d\u0430."),
    ("\u041f\u0440\u043e\u0442\u0438 FlyQuest \u043a\u043e\u043d\u0442\u0440\u043e\u043b\u044e\u0439\u0442\u0435 \u0440\u0456\u0447\u043a\u0443 \u043f\u0435\u0440\u0435\u0434 \u0434\u0440\u0430\u043a\u043e\u043d\u043e\u043c.", "\u0412\u043e\u0440\u043e\u0433 \u0443 \u043a\u0443\u0449\u0430\u0445."),
    ("FlyQuest 상대로 드래곤 전에 시야를 확보하세요.", "적 정글러가 바론에 있어."),
    ("FlyQuest 相手にはドラゴン前に視界を確保。", "敵はブッシュにいる。"),
    ("对阵 FlyQuest 时先控制小龙视野。", "敌人在河道。"),
    ("Contra FlyQuest, asegura el río antes del dragón.", "El enemigo está en Barón."),
    ("Contre FlyQuest, contrôlez la rivière avant le dragon.", "L'ennemi est dans la rivière."),
    ("Gegen FlyQuest vor dem Baron Sicht sichern.", "Der Gegner ist im Gebüsch."),
    ("Przeciwko FlyQuest zadbaj o wizję na rzece.", "Przeciwnik jest w rzece."),
], ids="EN RU UK KO JA ZH ES FR DE PL".split())
def test_macro_vs_enemy_observation(advice, position):
    from rift_oracle.tactical_ruleset import tactical_ruleset

    facts = dict(workspace=dict(teams={"away": "FlyQuest"}), tactical_reference=tactical_ruleset().model_dump())
    assert _verified(advice, facts)
    assert not _verified(position, facts)
    assert _verified("Against opponent, trade Herald if they start Dragon.", facts)
    assert not _verified("Enemy ward spotted.", facts)


def test_ranking_and_navigation(local, tmp_path):
    from rift_oracle.copilot_service import _requested_roles
    from rift_oracle.kb_models import KbQuery
    from rift_oracle.kb_service import KbService
    from tests.backend.test_wf163_navigation_and_sorting import navigation_kb
    from tests.backend.test_wf173_copilot_actions_and_brief import NAV

    client, wire = local
    service = client.app.state.copilot
    service.kb = KbService(navigation_kb(tmp_path))
    for text in ("\u0442\u043e\u043f \u043b\u0435\u0441\u043d\u0438\u043a\u0438 \u043f\u043e \u0432\u0438\u043d\u0440\u0435\u0439\u0442\u0443", "\u0442\u043e\u043f-5 \u043b\u0435\u0441\u043d\u0438\u043a\u043e\u0432", "top meta junglers"):
        assert _requested_roles(text) == ["JUNGLE"]
    for text in ("\u0442\u043e\u043f \u043c\u0438\u0434\u0435\u0440\u044b", "top 5 mid"):
        assert _requested_roles(text) == ["MIDDLE"]
    for text in ("\u043d\u0430 \u0442\u043e\u043f", "\u0442\u043e\u043f-\u043b\u0435\u0439\u043d", "top lane", "top"):
        assert _requested_roles(text) == ["TOP"]
    assert not _requested_roles("\u0442\u043e\u043f \u0447\u0435\u043c\u043f\u0438\u043e\u043d\u043e\u0432 \u043f\u043e \u0432\u0438\u043d\u0440\u0435\u0439\u0442\u0443")
    question = "\u0442\u043e\u043f \u043b\u0435\u0441\u043d\u0438\u043a\u0438 \u043f\u043e \u0432\u0438\u043d\u0440\u0435\u0439\u0442\u0443"
    answer = ask(client, None, question)
    assert not answer["proposed_actions"]
    question = "Show Meta " + question
    nav, = ask(client, None, question)["proposed_actions"]
    assert (nav["role_filter"], nav["sort_by"]) == ("JUNGLE", "WIN_RATE")
    expected = service.kb.champions(KbQuery(role="JUNGLE", limit=250), None).champions
    expected.sort(key=lambda c: (-c.shrunk_win_rate, -c.games))
    assert expected[0].champion_id in answer["reply"] and "Tier 1" in answer["reply"]
    wire.reply = json.dumps(dict(reply="Check the sample.", proposed_actions=[dict(NAV, view="meta", auto_apply=False)]))
    nav, = ask(client, None, "Show Meta jungle win rate", provider="gemini")["proposed_actions"]
    assert nav["role_filter"] == "JUNGLE" and not nav["auto_apply"]
    nav, = ask(client, None, "Show Jungle and mid meta", provider="gemini")["proposed_actions"]
    assert nav["role_filter"] is None


def test_lookup_navigation_and_reference(local):
    from tests.backend.test_wf170_hosted_security import _workspace
    from tests.backend.test_wf173_copilot_actions_and_brief import editions

    client, _ = local
    state = _workspace(client)
    for q, name in (("scout UnknownEsports", "UnknownEsports"), ("\u0441\u043a\u0430\u0443\u0442\u0438\u043d\u0433 \u043a\u043e\u043c\u0430\u043d\u0434\u044b FooBar", "FooBar"),
                    ("scouting for TeamXYZ", "TeamXYZ")):
        result = ask(client, state, q)
        assert name in result["reply"] and "Ember" not in result["reply"]
        assert result["proposed_actions"][0]["opponent_filter"] == name
    for q, view in (("Add a timestamp to Map Log", "replay"), ("Start Timed Replay", "research"),
                    ("Save blueprint to Playbook", "playbook"), ("Run Clash sync", "clash"),
                    ("Log a scrim", "signals")):
        result = ask(client, state, q)
        assert result["proposed_actions"][0]["view"] == view and "manually" in result["reply"]
    for q, lane in (("bot 2v2", "BOT_2V2"), ("mid+jgl", "MID_JGL_2V2"), ("\u0431\u043e\u0442 + \u0441\u0430\u043f\u043f\u043e\u0440\u0442", "BOT_2V2")):
        nav = ask(client, state, q)["proposed_actions"][0]
        assert nav["matchup_mode"] == "2v2" and nav["matchup_lane"] == lane
    editions(client)
    nav = ask(client, None, "Wukong top vs Glass")["proposed_actions"][0]
    assert (nav["champion_search"], nav["opponent_champion"]) == ("Wukong", "Glass")
    result = ask(client, None, "\u043f\u0435\u0440\u0435\u0437\u0430\u0440\u044f\u0434\u043a\u0430 \u0443\u043b\u044c\u0442\u044b Wukong")
    assert "150/120/90" in result["reply"] and "130/105/80" in result["reply"]
    assert "05:00" in ask(client, state, "\u041a\u043e\u0433\u0434\u0430 \u0434\u0440\u0430\u043a\u043e\u043d?")["reply"]
    assert "unsupported" in ask(client, state, "Atakhan timing")["reply"]
    assert "\u0430\u043d\u0433\u043b\u0438\u0439\u0441\u043a\u043e\u043c" in ask(client, state, "\u0421\u043e\u0441\u0442\u0430\u0432\u044c \u0431\u0440\u0438\u0444", "tactical_brief")["reply"]


def test_turn_and_prior_picks(local):
    from rift_oracle.copilot_service import _evidence_reply
    from tests.backend.test_connected_workflow import command, post
    from tests.backend.test_wf170_hosted_security import _workspace

    client, _ = local
    state = _workspace(client)
    draft = state["draft"]
    cid = next(c["champion_id"] for c in draft["pool"] if c["available"])
    state = post(client, f"/v1/drafts/{draft['draft_id']}/actions", command(
        state, expected_draft_version=draft["draft_version"], action={**draft["next_action"], "champion_id": cid}))
    answer = ask(client, state, "What should we pick for Game 2?")
    assert "Ember acts next (BAN)" in answer["reply"]
    assert not any(a["kind"] == "propose_draft_step" for a in answer["proposed_actions"])
    logged = ask(client, state, "Record current turn")["proposed_actions"][0]
    assert logged["team_name"] == "Ember" and logged["action_type"] == "BAN"
    facts = dict(workspace=dict(teams={"a": "Pine", "b": "Ember"}, fearless={1: {"a": ["Vi"], "b": ["Rumble"]}}))
    answer = _evidence_reply("draft", facts, "\u043a\u043e\u0433\u043e \u043d\u0435\u043b\u044c\u0437\u044f \u0431\u0440\u0430\u0442\u044c?")
    assert "Pine · Vi" in answer and "Ember · Rumble" in answer and "\u0411\u0430\u043d\u044b" in answer


def test_role_task_batch_atomic_and_replay(local, monkeypatch):
    from rift_oracle import brief_service
    from tests.backend.test_connected_workflow import command, post
    from tests.backend.test_pr5_hosted_service import _complete_draft_and_activate
    from tests.backend.test_wf170_hosted_security import _workspace

    client, _ = local
    state = _complete_draft_and_activate(client, _workspace(client))
    ws = f"/v1/workspaces/{state['workspace_id']}"
    path = ws + "/maps/1/tasks/batch"
    state = post(client, ws + "/maps/1/brief/issue", command(state))
    first = dict(role="TOP", phase="Early", trigger="Push wave", fallback="Defend tower", audience="PLAYER_VISIBLE")
    second = dict(first, role="JUNGLE", trigger="Check lane")
    saved = brief_service.revoke_active_brief
    calls = []

    def revoke(*args, **kwargs):
        calls.append(kwargs["reason"])
        return saved(*args, **kwargs)

    monkeypatch.setattr(brief_service, "revoke_active_brief", revoke)
    for invalid in ([], [first] * 6, [first, dict(second, source_note_id="missing")]):
        assert client.post(path, json=command(state, tasks=invalid)).status_code in (400, 422)
        snapshot = client.get(ws + "/snapshot").json()
        assert snapshot["context_ref"] == state["context_ref"] and snapshot["active_brief"]
        assert not snapshot["plan"]["role_tasks"] and not calls
    payload = command(state, tasks=[first, second], revoke_active_brief=True)
    result = post(client, path, payload)
    assert result["context"]["state_version"] == state["context"]["state_version"] + 1
    assert post(client, path, payload) == result
    assert client.post(path, json=command(state, tasks=[first])).status_code == 409
    assert [task["role"] for task in result["plan"]["role_tasks"]] == ["TOP", "JUNGLE"]
    assert not result["active_brief"] and calls == ["TASK_VISIBILITY_CHANGED"]


def test_scouting_constructor_closes_files(tmp_path, monkeypatch):
    import sqlite3
    from contextlib import closing

    from rift_oracle.scouting import ScoutingService

    database = tmp_path / "scouting.sqlite"
    with closing(sqlite3.connect(database)) as db:
        db.execute("CREATE TABLE meta (key TEXT, value TEXT)")
    connect = sqlite3.connect
    connections = []

    def track(*args, **kwargs):
        connections.append(connect(*args, **kwargs))
        return connections[-1]

    monkeypatch.setattr(sqlite3, "connect", track)
    for _ in range(10):
        ScoutingService(database).close()
    assert len(connections) == 10
    for db in connections:
        with pytest.raises(sqlite3.ProgrammingError, match="closed"):
            db.execute("SELECT 1")


def test_macro_predicate_and_scoped_clocks():
    from rift_oracle.tactical_ruleset import tactical_ruleset

    facts = dict(workspace=dict(teams={"away": "FlyQuest"}), tactical_reference=tactical_ruleset().model_dump())
    assert _verified("\u0423\u0434\u0435\u0440\u0436\u0438\u0432\u0430\u0439\u0442\u0435 \u043a\u043e\u043d\u0442\u0440\u043e\u043b\u044c \u0440\u0435\u043a\u0438 \u043f\u0440\u043e\u0442\u0438\u0432 \u0441\u043e\u043f\u0435\u0440\u043d\u0438\u043a\u0430 \u043f\u0435\u0440\u0435\u0434 \u043f\u0435\u0440\u0432\u044b\u043c \u0414\u0440\u0430\u043a\u043e\u043d\u043e\u043c.", facts)
    assert _verified("If the opponent starts Dragon, trade Herald.", facts)
    assert not _verified("FlyQuest is on Baron.", facts)
    assert not _verified("Enemy is near Baron. Contest river vision against FlyQuest.", facts)
    assert not _verified("Dragon, at 14:00.", facts)
    assert not _verified("Dragon 05:00, 14:00.", facts)


def test_sparse_patch_disclosure(local, tmp_path):
    from rift_oracle.kb_service import KbService
    from tests.backend.test_wf163_navigation_and_sorting import navigation_kb

    client, _ = local
    client.app.state.copilot.kb = KbService(navigation_kb(tmp_path))
    result = ask(client, None, "Show jungle meta patch 99.05 by win rate")
    assert "Patch 99.05" in result["reply"] and "0 matches" in result["reply"]
    assert "Full horizon" in result["reply"]
    assert result["proposed_actions"][0]["patch_filter"] is None


def test_batch_authority_and_transaction_rollback(local, monkeypatch):
    from dataclasses import replace

    from rift_oracle.auth import LOCAL_PRINCIPAL
    from rift_oracle.domain import DomainError
    from tests.backend.test_connected_workflow import command, post
    from tests.backend.test_pr5_hosted_service import _complete_draft_and_activate
    from tests.backend.test_wf170_hosted_security import _workspace

    client, _ = local
    store = client.app.state.store
    state = _complete_draft_and_activate(client, _workspace(client))
    workspace = state["workspace_id"]
    path = f"/v1/workspaces/{workspace}/maps/1/tasks/batch"
    task = dict(role="TOP", phase="Early", trigger="Push wave", fallback="Hold tower", audience="STAFF_ONLY")
    payload = command(state, tasks=[task, dict(task, role="JUNGLE")])
    analyst = replace(LOCAL_PRINCIPAL, role="ANALYST")
    with pytest.raises(DomainError, match="coach"):
        store.mutate("workspace.role_task", workspace + ":1", payload, principal=analyst)

    def interrupted(*args, **kwargs):
        raise DomainError("SOURCE_UNAVAILABLE", "Receipt write interrupted.", 503)

    with monkeypatch.context() as patch:
        patch.setattr(store, "_save_command", interrupted)
        assert client.post(path, json=payload).status_code == 503
    snapshot = client.get(f"/v1/workspaces/{workspace}/snapshot").json()
    assert snapshot["context_ref"] == state["context_ref"] and not snapshot["plan"]["role_tasks"]
    assert len(post(client, path, payload)["plan"]["role_tasks"]) == 2
