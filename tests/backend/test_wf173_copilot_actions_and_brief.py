"""WF-173. In-process providers, fictional editions and isolated PostgreSQL."""
import json
from uuid import uuid4

import pytest

from rift_oracle import domain
from rift_oracle.adapters.riot_catalog import refresh_catalog
from rift_oracle.copilot_service import _sanitize_proposals, _verified
from rift_oracle.kb_service import KbService
from tests.backend.test_pr5_hosted_service import CHAMPIONS, _complete_draft_and_activate, _manual_setup
from tests.backend.test_wf163_navigation_and_sorting import navigation_kb
from tests.backend.test_wf170_hosted_security import _workspace
from tests.backend.test_wf171_champion_kits_and_tactical_ruleset import FullFiles
from tests.backend.test_wf172_copilot_llm_and_voice import (
    HEADER, KEY, ROOT, hosted, local, no_external_provider,
)


def ask(client, state, question, intent="auto", provider=None):
    response = client.post(ROOT + "chat", json={
        "messages": [{"role": "user", "content": question}],
        "workspace_id": state["workspace_id"] if state else None,
        "context_id": state["context_ref"]["immutable_context_id"] if state else None,
        "mode": "byok" if provider else "deterministic", "provider": provider,
        "requested_intent": intent,
    }, headers=HEADER if provider else {})
    assert response.status_code == 200, response.text
    assert KEY not in response.text
    return response.json()


NAV = dict(kind="navigate_ui", view="forge", label="Review lineup", rationale="Check both lanes.")
FORGE = dict(kind="propose_forge_lineup", label="Review picks", rationale="Check available counters.",
             ally_slots=[dict(champion_id="MonkeyKing", champion_name="Incorrect", role="TOP")],
             enemy_slots=[dict(champion_id="Glass", role="MIDDLE")])
PLAN = dict(kind="propose_plan_draft", label="Compare routes", rationale="Check recall costs.",
            series_intent="Preserve a response", win_condition="Secure priority",
            map_objectives=["Push mid before moving."], fallback_plan="Defend the base.")
TASKS = dict(kind="propose_role_tasks", label="Stage tasks", rationale="Coordinate recalls.",
             tasks=[dict(role="TOP", phase="Mid", trigger="Crash the wave", fallback="Protect the tower")])
BRIEF = dict(title="River control", coach_directive="Coach input · Hold mid", draft_plan=["Hold the counter."],
             early_game=["Track levels."], mid_game=["Reset together."], late_game=["Protect the base."],
             vision_and_river=["Ward with jungle."], macro_and_micro=["Trade after engage."],
             caveats=["MODEL_NOT_ADMITTED · Planning only."])


def draft_step(state):
    draft = state["draft"]
    return dict(kind="propose_draft_step", action_type=draft["next_action"]["kind"],
                team_id=draft["next_action"]["acting_team_id"], champion_id=draft["pool"][0]["champion_id"],
                rationale="Review before confirming.")


def editions(client):
    cache = client.app.state.store.catalog_path
    refresh_catalog(cache, fetch=FullFiles(), require_kits=True)
    refresh_catalog(cache, patch="90.9", fetch=FullFiles(), require_kits=True)


@pytest.mark.parametrize("name", ["gemini", "anthropic", "openai"])
def test_one_turn_structured_chat(local, name):
    client, wire = local
    editions(client)
    # The two fictional Forge identities must belong to the confirmed series pool too.
    pool = list(dict.fromkeys([*CHAMPIONS, "MonkeyKing", "Glass"]))
    state = client.post("/v1/workspaces", json=dict(schema_version="1.0", idempotency_key=uuid4().hex,
                        origin="MANUAL", manual_setup=dict(_manual_setup(), champion_pool=pool))).json()
    for group in ([NAV, FORGE, draft_step(state)], [PLAN, TASKS]):
        wire.reply = "```json\n" + json.dumps(dict(reply="Compare the two routes.", proposed_actions=group,
                                               tactical_brief=BRIEF)) + "\n```"
        result = ask(client, state, "Wukong versus Glass", "tactical_brief", name)
        assert result["mode_used"] == "byok" and result["tactical_brief"]["title"] == BRIEF["title"]
        actions = result["proposed_actions"]
        assert [a["kind"] for a in actions] == [a["kind"] for a in group]
        if len(group) == 3:
            assert actions[1]["ally_slots"][0]["champion_name"] == "Wukong"
            assert actions[2]["champion_name"] == state["draft"]["pool"][0]["name"]
            assert actions[2]["team_name"] in ("Pine", "Ember")
        else:
            assert actions[1]["tasks"][0]["audience"] == "STAFF_ONLY"
        payload = wire.calls[-1][2]
        assert b"requested_intent" in payload and b"next_draft_action" in payload and KEY.encode() not in payload
    assert wire.methods == ["POST", "POST"]


def test_turn_and_pool_validation(local):
    client, wire = local
    state = _workspace(client)
    step = draft_step(state)
    for change in (dict(team_id="wrong"), dict(action_type="PICK"), dict(champion_id="unknown"),
                   dict(champion_id=[]), dict(extra=True)):
        wire.reply = json.dumps(dict(reply="Check the turn.", proposed_actions=[
            dict(step, **change), dict(NAV, view="settings"), FORGE]))
        assert ask(client, state, "check turn", provider="gemini")["proposed_actions"] == []
    final = _complete_draft_and_activate(client, state)
    wire.reply = json.dumps(dict(reply="Review the map.", proposed_actions=[step]))
    assert not ask(client, final, "next ban", provider="openai")["proposed_actions"]
    prompt = json.loads(wire.calls[-1][2])["messages"][-1]["content"]
    assert '"next_draft_action"' not in prompt


def test_exclusions_use_real_rules(local):
    service = local[0].app.state.copilot
    state = domain.new_state("practice")
    state["game_no"] = 2
    state["completed_maps"] = [dict(game_no=1, bans=[], winner_team_id="team-aurora", picks={"team-aurora": ["C01"], "team-ember": ["C02"]})]
    state["draft"] = domain.new_draft("practice", 2)
    for i, turn in enumerate(domain.require_draft_order(state)[:7]):
        domain.draft_action(state, state["draft"]["draft_id"], dict(
            expected_draft_version=i, action=dict(kind=turn.kind, acting_team_id=turn.team_id, champion_id=f"C{i+3:02}")))
    facts, _, catalog = service._evidence(state, "next pick")
    step = facts["next_draft_action"]
    assert len(step["open_sample"]) == 20
    assert facts["workspace"]["excluded_count"] == 2
    for cid in ("C01", "C02", "C03", "C09", "C10", "C28"):
        proposal = dict(kind="propose_draft_step", champion_id=cid, rationale="Check the pool.",
                        team_id=step["team_id"], action_type=step["action_type"])
        actions, _ = _sanitize_proposals([proposal], None, state, catalog, facts)
        assert bool(actions) == (cid in ("C10", "C28"))


def test_slot_identity_uniqueness_and_bounds(local):
    client, wire = local
    editions(client)
    slots = FORGE["ally_slots"] + [dict(role="TOP", champion_id="Glass"), dict(role="BOTTOM", champion_id="bad")]
    wire.reply = json.dumps(dict(reply="Check provisional roles.", proposed_actions=[
        dict(FORGE, ally_slots=slots), dict(FORGE, ally_slots=slots * 2), dict(NAV, label="x" * 81)]))
    result = ask(client, None, "compare", provider="openai")
    assert not result["proposed_actions"] and result["fallback_code"] == "INVALID_PROPOSAL"
    for conflict in ("duplicates role TOP", "unknown champion ID", "duplicates Glass", "Too many"):
        assert conflict in result["reply"]


@pytest.mark.parametrize("claim", ["Win rate 75%", "Scrim telemetry confirms this.", "Enemy is behind Baron.",
                                   "I locked your draft.", "I activated the plan.", "Reset at 93:41."])
def test_nested_grounding(local, claim):
    client, wire = local
    state = _workspace(client)
    wire.reply = json.dumps(dict(reply="Review the wave.", proposed_actions=[
        dict(NAV, opponent_filter=claim), dict(PLAN, map_objectives=[claim]),
        dict(TASKS, tasks=[dict(TASKS["tasks"][0], fallback=claim)])]))
    result = ask(client, state, "Compare", provider="openai")
    assert result["mode_used"] == "byok" and not result["proposed_actions"]
    wire.reply = json.dumps(dict(reply="Review the wave.", proposed_actions=[NAV],
                                 tactical_brief=dict(BRIEF, vision_and_river=[claim])))
    result = ask(client, state, "Prepare brief", provider="openai")
    assert result["grounding_status"] == "FALLBACK_DETERMINISTIC"
    assert result["tactical_brief"] and claim not in str(result)
    assert claim not in str(ask(client, state, claim, "tactical_brief"))


def test_malformed_prose_and_credentials(local):
    client, wire = local
    state = _workspace(client)
    for text in ('{"reply":', '{"reply":"good","reply":"more"}', "[]", '{"reply":"\\ud800"}',
                 json.dumps(dict(reply="Test", proposed_actions=[dict(NAV, label=KEY)])),
                 json.dumps(dict(reply="Test", tactical_brief=dict(BRIEF, title=KEY)))):
        wire.reply = text
        answer = ask(client, state, "Hold mid", "tactical_brief", "anthropic")
        assert answer["grounding_status"] == "FALLBACK_DETERMINISTIC"
        assert answer["tactical_brief"] and answer["proposed_actions"]
    wire.reply = "Wait for support."
    answer = ask(client, state, "Prepare a brief", provider="gemini")
    assert answer["reply"] == wire.reply and answer["tactical_brief"]
    assert ask(client, state, "Check the wave", provider="gemini")["proposed_actions"] == []


def test_offline_parity_and_workspace_integrity(local, tmp_path):
    client, wire = local
    state = _workspace(client)
    editions(client)
    service = client.app.state.copilot
    service.kb = KbService(navigation_kb(tmp_path), public_only=True)
    for view in ("meta", "matchups", "scouting", "signals", "clash", "forge",
                 "playbook", "draft", "strategy", "replay", "review", "research"):
        assert ask(client, state, "Open " + view)["proposed_actions"][0]["view"] == view
    assert not ask(client, state, "Next ban · jungle Wukong vs mid Glass")["proposed_actions"]
    step, lineup = ask(client, state, "Record next ban · jungle Wukong vs mid Glass")["proposed_actions"]
    assert step["kind"] == "propose_draft_step" and step["champion_id"] == "Ahri"
    assert lineup["ally_slots"][0]["role"] == "JUNGLE" and lineup["enemy_slots"][0]["role"] == "MIDDLE"
    rehearsal, = ask(client, state, "Load jungle Wukong into Forge")["proposed_actions"]
    assert rehearsal["kind"] == "propose_forge_lineup"
    result = ask(client, state, "Keep Wukong for river", "tactical_brief")
    assert [a["kind"] for a in result["proposed_actions"]] == ["propose_plan_draft", "propose_role_tasks"]
    brief = result["tactical_brief"]
    assert "Keep Wukong" in brief["coach_directive"]
    assert all(term in str(brief) for term in ("Fearless", "130/105/80", "600.0 to 610.0", "05:00", "Herald",
                                               "Baron", "MODEL_NOT_ADMITTED"))
    tasks, = ask(client, state, "Hold priority", "role_tasks")["proposed_actions"]
    assert len({t["role"] for t in tasks["tasks"]}) == 5
    assert not wire.calls
    snapshot = client.get(f"/v1/workspaces/{state['workspace_id']}/snapshot").json()
    assert snapshot["context"]["state_version"] == state["context"]["state_version"]
    assert snapshot["context_ref"] == state["context_ref"] and snapshot["plan"] == state["plan"]


def test_public_sample_counts_only(local, tmp_path):
    client, wire = local
    state = _workspace(client)
    service = client.app.state.copilot
    service.kb = KbService(navigation_kb(tmp_path), public_only=True)
    files = FullFiles()
    files.rows = {"Ornn": ("1", "Ornn"), "Gnar": ("2", "Gnar")}
    refresh_catalog(service.store.catalog_path, fetch=files, include_kits=False)
    ask(client, state, "Ornn vs Gnar", provider="openai")
    prompt = json.loads(wire.calls[-1][2])["messages"][-1]["content"]
    facts = json.loads(prompt.split("<VERIFIED_WORKSPACE_DATA>")[1].split("</VERIFIED_WORKSPACE_DATA>")[0])
    assert facts["meta"]["synthetic"] and facts["matchup_context"]
    assert set(facts["matchup_context"][0]) == {
        "champion", "other", "role", "games", "wins", "smoothed_stage_wr_pct", "lane_delta_15m_avg",
    }
    assert "win_rate" not in str(facts) and "player_id" not in str(facts)
    assert _verified("Check the wave.", facts)


def test_workspace_precedes_provider(hosted):
    _, first, second, wire = hosted
    state = _workspace(second)
    result = first.post(ROOT + "chat", headers=HEADER, json={
        "workspace_id": state["workspace_id"], "requested_intent": "tactical_brief",
        "provider": "gemini", "messages": [{"role": "user", "content": "Open Forge"}]})
    assert result.status_code == 404 and not wire.calls


def test_offline_references_and_recovery(local):
    client, wire = local
    editions(client)
    starter = ask(client, None, "Build 5-min Tactical Brief", "tactical_brief")
    assert "between-maps" in starter["tactical_brief"]["coach_directive"]
    reply = ask(client, None, "Wukong cooldowns and patch changes")
    assert "130/105/80" in reply["reply"] and "Wukong" in reply["reply"]
    for prompt in ("game plan", "early objectives", "mid rotation", "late", "talking points", "tactical"):
        result = ask(client, None, prompt)
        assert result["tactical_brief"] and not result["proposed_actions"]
    assert not wire.calls


def test_strict_contract_and_key_in_decoded_fields(local):
    client, wire = local
    bad = client.post(ROOT + "chat", json={"requested_intent": "activate",
                                          "messages": [{"role": "user", "content": "Test"}]})
    assert bad.status_code == 422
    state = _workspace(client)
    wire.reply = json.dumps(dict(reply="Review.", proposed_actions=[
        dict(TASKS, tasks=[dict(TASKS["tasks"][0], phase="Early\nGame")]),
        dict(PLAN, map_objectives=["one"] * 6), dict(NAV, view="research")]))
    action, = ask(client, state, "Review", provider="anthropic")["proposed_actions"]
    assert action["view"] == "research"
    secret = "personal-tab-only"
    for field in (dict(proposed_actions=[dict(NAV, label=secret)]),
                  dict(tactical_brief=dict(BRIEF, caveats=[secret]))):
        wire.reply = json.dumps(dict(reply="Review.", **field)).replace(secret, r"\u0070ersonal-tab-only")
        response = client.post(ROOT + "chat", headers={"X-Kairon-LLM-Key": secret}, json={
            "provider": "openai", "messages": [{"role": "user", "content": "Review"}]})
        assert response.status_code == 400 and secret not in response.text
