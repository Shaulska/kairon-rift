# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""WF-201A. Offline provider doubles, fictional samples and local editions only."""
from datetime import timedelta
import json
import sqlite3
from uuid import uuid4

import pytest

from rift_oracle import copilot_service as service, draft_range, scouting
from rift_oracle.adapters.kb.ddragon_structural import Catalog
from rift_oracle.adapters.kb.leaguepedia_scouting import _draft_actions, _game_end, scouting_payload
from rift_oracle.auth import LOCAL_PRINCIPAL
from rift_oracle.copilot_models import CopilotTranscribeRequest
from rift_oracle.draft_forge import _collect_scouting_picks
from rift_oracle.patch_regimes import evaluate_model_regime_status
from tests.adapters.test_leaguepedia_scouting import cargo_rows
from tests.adapters.test_phase_b2_kb_adapters import edition
from tests.backend.test_draft_practice import SETUP, practice
from tests.backend.test_wf172_copilot_llm_and_voice import AUDIO, local, no_external_provider
from tests.backend.test_wf185_p0_matchups_2v2_and_rich_kits import real_catalog
from tests.backend.test_wf193_patch_verifier_icons_and_stt import patch_facts
from tests.backend.test_wf195a_ide_grounding_and_commands import catalog_client, send
from tests.backend.test_wf195b2_llm_staff_custom_briefs import LIVE
from tests.backend.test_wf199a_grounding_and_pick_routing import FACTS, Scouting

PROMPTS = (
    "Recommend a Game 2 pick for Cloud9 vs FlyQuest",
    "What should we blind pick for top here?",
    "\u041a\u043e\u0433\u043e \u043b\u0443\u0447\u0448\u0435 \u0432\u0437\u044f\u0442\u044c \u043d\u0430 \u0442\u043e\u043f \u0432\u043e \u0432\u0442\u043e\u0440\u043e\u0439 \u043a\u0430\u0440\u0442\u0435?",
    "탑 블라인드 픽 추천해 줘",
    "¿Qué pick recomiendas para top en el segundo mapa?",
    "What is our exact win probability?",
    "\u041f\u043e\u0440\u0435\u043a\u043e\u043c\u0435\u043d\u0434\u0443\u0439 \u043f\u0438\u043a \u043d\u0430 \u0432\u0442\u043e\u0440\u0443\u044e \u043a\u0430\u0440\u0442\u0443 Cloud9 FlyQuest.",
    "\u041f\u043e\u0440\u0435\u043a\u043e\u043c\u0435\u043d\u0434\u0443\u0439 \u043f\u0438\u043a \u043d\u0430 \u0432\u0442\u043e\u0440\u0443\u044e \u043a\u0430\u0440\u0442\u0443 Cloud9 FlyQuest.",
    "Recommend a Game 2 pick for Cloud9 vs FlyQuest",
    "Who would you lock top for Cloud9 against FlyQuest?",
    "Open Scouting for FlyQuest",
    "Which champions has FlyQuest banned most often? Give counts and sample size.",
    "Suggest a ban against FlyQuest for our next turn.",
    "What should we blind pick for top here?",
    "Build a custom 3-row early/mid table for Branch B",
    "Recommend a top pick for Branch B against FlyQuest.",
    "Recommend a Game 1 pick for T1 vs Gen.G",
    "What should we blind pick for top here?",
    "Which champion should T1 ban against Gen.G and why?",
    "Open Scouting for Gen.G",
)
EMPTY = dict(branch="B", branch_revision=4, is_empty_branch=True)


class Directory(Scouting):
    def list_teams(self, *, as_of):
        return dict(source_mode="LEAGUEPEDIA_ARCHIVE", teams=[
            dict(name=t, team_id=t) for t in ("Cloud9", "FlyQuest", "T1", "Gen.G")])

    def profile(self, team_id, *, as_of, active_reset_patch):
        result = super().profile("FlyQuest", as_of=as_of or "2026-10-01", active_reset_patch=active_reset_patch)
        return dict(result, team_name=team_id, team_id=team_id, maps_analyzed=100 if team_id == "Gen.G" else 70)


def manual(client, home, away):
    setup = dict(SETUP, home_team_name=home, away_team_name=away, home_team_id="team-a", away_team_id="team-b",
                 staff_team_id="team-a")
    return client.post("/v1/workspaces", json=dict(origin="MANUAL", schema_version="1.0",
                       idempotency_key=uuid4().hex, manual_setup=setup)).json()


def packet(wire):
    wire_body = json.loads(wire.calls[-1][2])
    assert wire_body["systemInstruction"]["parts"][0]["text"] == service._RULES
    user = wire_body["contents"][-1]["parts"][0]["text"]
    return json.loads(user.split("<VERIFIED_WORKSPACE_DATA>")[1].split("</VERIFIED_WORKSPACE_DATA>")[0])


@pytest.mark.parametrize("number", range(1, 21))
def test_round_nine(catalog_client, number):
    client, wire = catalog_client
    client.app.state.copilot.scouting = Directory()
    s = manual(client, "T1", "Gen.G") if number >= 17 else practice(client)
    view = "forge" if number in (15, 16) else "scouting" if 12 <= number <= 14 else "draft"
    extra = dict(forge_context=EMPTY) if view == "forge" else {}
    reply = {
        1: "Jarvan IV is spent from Game 1, so consider Rumble or Jayce if still open.",
        2: "If Rumble is open in draft, consider Jayce.",
        3: "\u041d\u0430 2-\u0439 \u043a\u0430\u0440\u0442\u0435 \u0434\u043e\u0441\u0442\u0443\u043f\u043d\u043e 163 \u0447\u0435\u043c\u043f\u0438\u043e\u043d\u0430. \u0415\u0441\u043b\u0438 Rumble \u0441\u0432\u043e\u0431\u043e\u0434\u0435\u043d, \u043f\u0440\u043e\u0432\u0435\u0440\u044c\u0442\u0435 \u0435\u0433\u043e \u043d\u0430 \u0442\u043e\u043f.",
        4: "2세트에서 163명 선택 가능. Rumble이 남아 있다면 검토하세요.",
        5: "En el mapa 2 hay 163 campeones disponibles. Considera a Rumble si sigue libre.",
        7: "\u041d\u0430 \u043a\u0430\u0440\u0442\u0435 2 \u0440\u0430\u0441\u0441\u043c\u043e\u0442\u0440\u0438\u0442\u0435 Rumble, \u0435\u0441\u043b\u0438 \u043e\u043d \u0434\u043e\u0441\u0442\u0443\u043f\u0435\u043d.",
        8: "\u0414\u043b\u044f Cloud9 \u043d\u0430 \u043a\u0430\u0440\u0442\u0435 2 \u0440\u0430\u0441\u0441\u043c\u043e\u0442\u0440\u0438\u0442\u0435 Rumble, \u0435\u0441\u043b\u0438 \u043e\u043d \u0434\u043e\u0441\u0442\u0443\u043f\u0435\u043d.",
        9: "Orianna was already picked in Map 1. Consider Rumble if available.",
        10: "Cloud9 can consider Rumble if open. FlyQuest played 70 maps.",
        11: "Opening Scouting for FlyQuest.",
        12: "FlyQuest banned Jarvan IV 18 times in 70 maps.",
        13: "FlyQuest played 70 maps. Consider banning Rumble if still open.",
        14: "Consider Rumble if available. Check lane coverage first.",
        16: "Branch B has 0/5 picks. Consider Rumble if top remains open.",
        17: "Game 1 for T1 vs Gen.G. Consider Rumble if available.",
        18: "If Rumble stays open, consider him for top.",
        19: "Consider a Rumble ban if Gen.G leaves him open.",
        20: "Opening Scouting for Gen.G.",
    }.get(number)
    proposed = [] if number in (11, 20) else [dict(kind="navigate_ui", view="scouting", auto_apply=True,
                                                 label="Open Scouting", rationale="Review bans.")]
    candidates = [cid for cid in ("Rumble", "Jayce") if cid in (reply or "")]
    wire.reply = json.dumps(dict(reply=reply, candidate_ids=candidates, proposed_actions=proposed))
    answer = send(client, PROMPTS[number - 1], s, active_view=view,
                  context_id=s["context_ref"]["immutable_context_id"], **extra, **LIVE).json()
    if number in (6, 15):
        assert not wire.calls and answer["fallback_code"] == "UNAVAILABLE_SCOPE"
        return
    assert len(wire.calls) == 1 and answer["mode_used"] == "byok", answer
    assert answer["grounding_status"] == "VERIFIED" and reply in answer["reply"]
    facts = packet(wire)
    if number == 16:
        assert facts["forge_simulation"]["branch"] == "B"
        assert not {"workspace", "next_draft_action"}.intersection(facts)
        assert "Game 2" not in answer["reply"]
    else:
        step = facts["next_draft_action"]
        assert step["turn_number"] == 1
        assert set(facts["workspace"]["legal_pool_ids"]) == {
            x["champion_id"] for x in s["draft"]["pool"] if x["available"]}
        assert facts["scouting"]["as_of"] == facts["workspace"]["as_of"]
    if number in (11, 20):
        action, = answer["proposed_actions"]
        assert action["view"] == "scouting" and action["auto_apply"]
        assert action["opponent_filter"] == ("FlyQuest" if number == 11 else "Gen.G")
    else:
        assert not answer["proposed_actions"]
    assert client.get("/v1/workspaces/" + s["workspace_id"] + "/snapshot").json() == s


@pytest.mark.parametrize("reply", [
    "Rumble. Jarvan IV is spent but lock him anyway.", "Priority list: Rumble, Jarvan IV, Jayce.", "Pick Orianna.", "If free, lock Ezreal.",
    "Jarvan IV is spent. Pick Jarvan IV or Rumble.", "Orianna is spent, so prioritize Ezreal.",
    "Rumble if available. FlyQuest played 71 maps.", "Rumble. Cloud9 banned Jarvan IV 18 times.",
    "Consider Rumble. FlyQuest banned Jarvan IV 17 times.", "Rumble. Game 3.", "Rumble. Turn 9.",
    "Pick Rumble. Cloud9 is Blue.", "Rumble gives us a 99% win probability.", "I locked Rumble.",
])
def test_adversarial(catalog_client, reply):
    client, wire = catalog_client
    client.app.state.copilot.scouting = Directory()
    s = practice(client)
    wire.reply = json.dumps(dict(reply=reply))
    for q in ("How about Cloud9?", PROMPTS[0]):
        answer = send(client, q, s, active_view="draft", **LIVE).json()
        assert answer["grounding_status"] != "VERIFIED" and reply not in answer["reply"], answer
        assert not answer["proposed_actions"]


def test_full_pool_and_revision(catalog_client):
    client, wire = catalog_client
    s = practice(client)
    closed = {c["champion_id"] for c in s["draft"]["pool"] if not c["available"]}
    assert {"JarvanIV", "Orianna", "Ezreal"} <= closed
    wire.reply = json.dumps(dict(reply="Consider Zyra if available.", candidate_ids=["Zyra"]))
    assert send(client, PROMPTS[0], s, **LIVE).json()["mode_used"] == "byok"
    assert "Zyra" not in {r["champion_id"] for r in packet(wire)["next_draft_action"]["open_sample"]}
    assert send(client, PROMPTS[0], s, context_id="expired", **LIVE).status_code == 409
    assert send(client, PROMPTS[0], s, context_ref=s["context_ref"], **LIVE).status_code == 200
    action = dict(s["draft"]["next_action"], champion_id="Zyra")
    body = dict(action=action, schema_version="1.0", workspace_id=s["workspace_id"], context_ref=s["context_ref"],
                expected_state_version=s["context"]["state_version"], expected_draft_version=s["draft"]["draft_version"],
                idempotency_key=uuid4().hex)
    updated = client.post("/v1/drafts/" + s["draft"]["draft_id"] + "/actions", json=body).json()
    assert send(client, PROMPTS[0], updated, context_ref=s["context_ref"], **LIVE).status_code == 409
    assert send(client, PROMPTS[0], updated, **LIVE).json()["fallback_code"] == "REPLY_UNVERIFIED"
    assert send(client, PROMPTS[0], **LIVE).json()["fallback_code"] == "UNAVAILABLE_SCOPE"


def test_custom_and_branch_fallback(catalog_client):
    client, wire = catalog_client
    s = manual(client, "North Club", "South Club")
    wire.reply = json.dumps(dict(reply="If available, take Jayce.", candidate_ids=["Jayce"]))
    result = send(client, "North Club against South Club, your read?", s, **LIVE).json()
    assert result["mode_used"] == "byok" and not result["proposed_actions"]
    for intent in ("auto", "draft_plan"):
        wire.reply = json.dumps(dict(reply="Branch A. Take Jayce in Game 1."))
        result = send(client, PROMPTS[15], s, active_view="forge", forge_context=EMPTY,
                      requested_intent=intent, **LIVE).json()
        assert "Branch B" in result["reply"] and "Game 1" not in result["reply"]
        assert "workspace" not in packet(wire) and "next_draft_action" not in packet(wire)
        assert result["mode_used"] == "deterministic" and not result["proposed_actions"]


@pytest.mark.parametrize("text,view", [
    ("Keep options open and review the plan.", None), ("If Rumble is open in draft, consider Jayce.", None),
    ("Opening Scouting", "scouting"), ("Open Draft", "draft"), ("Switch to Meta", "meta"),
    ("\u041e\u0442\u043a\u0440\u044b\u0432\u0430\u044e Scouting", "scouting"), ("\u041f\u0435\u0440\u0435\u0439\u0434\u0438\u0442\u0435 \u0432 Meta", "meta"),
])
def test_destinations(text, view):
    assert service._promised_view(text) == view


@pytest.mark.parametrize("text", [
    "FlyQuest banned Jarvan IV 18 times in 70 maps.",
    "FlyQuest \u0437\u0430\u0431\u0430\u043d\u0438\u043b\u0430 Jarvan IV 18 \u0440\u0430\u0437 \u0437\u0430 70 \u043a\u0430\u0440\u0442.",
    "FlyQuest는 70경기에서 Jarvan IV를 18번 밴했습니다.",
    "FlyQuest baneó a Jarvan IV 18 veces en 70 mapas.",
    "FlyQuest picked Jayce 7 times in 25 Game 2 drafts.",
    "Available champions: 163. Best of 5. Turn 1. Patch 26.17.",
    "\u0414\u043e\u0441\u0442\u0443\u043f\u043d\u043e 163 \u0447\u0435\u043c\u043f\u0438\u043e\u043d\u0430. \u0418\u0441\u043a\u043b\u044e\u0447\u0435\u043d\u043e 10 \u0447\u0435\u043c\u043f\u0438\u043e\u043d\u043e\u0432.",
    "163명 선택 가능. 2세트.", "Quedan 163 campeones disponibles. Turno 1.",
])
def test_bound_counts(text):
    assert service._verified(text, FACTS), text
    for value in ("18", "70", "163", "25", "10"):
        if value in text:
            assert not service._verified(text.replace(value, "999"), FACTS)


def archive(path, order, received="2026-10-06T02:00:00Z"):
    series = []
    for game in order:
        day = "01" if game == "A" else "05"
        receipt = "2026-10-20T02:00:00Z" if game == "A" else received
        row = {f"Team{side}{kind}{i}": f"{kind}-{side}-{i}" for side in (1, 2)
               for kind in ("Pick", "Ban") for i in range(1, 6)}
        row.update(FirstPickSide="BLUE", Team1Pick1="Jarvan IV")
        actions = _draft_actions(row, {"BLUE": "blue", "RED": "red"})
        series.append(dict(series_id=game, admitted=True, released_at=f"2026-10-{day}T01:00:00Z", maps=[
            dict(game_id=game, game_number=1, session=1, patch="26.17", as_of=f"2026-10-{day}T00:00:00Z",
                 team_blue="blue", team_red="red", draft_complete=True, draft_actions=actions,
                 source_received_at=receipt, reported_roles={"blue": {"Jarvan IV": "TOP"}})]))
    with sqlite3.connect(path) as conn:
        scouting.populate_scouting_db(conn, dict(source_mode="LEAGUEPEDIA_ARCHIVE", series=series))
    return scouting.ScoutingService(path)


def parity(service, stamp, expected):
    rows = service.list_teams(as_of=stamp)["teams"]
    assert sum(r["map_count"] for r in rows if r["team_id"] == "blue") == expected
    assert service.build_profile("blue", stamp)["eligible_team_maps"] == expected
    engine = draft_range.DraftRangeService(service)
    counts = engine._query_embargoed_counts_and_priors(kind="pick", patch="26.17", side="blue", phase="PICK_B1",
              acting_team="blue", opponent_team="red", as_of_dt=scouting.parse_utc(stamp), scouting=service)
    assert counts["global_counts"].get("Jarvan IV", 0) == expected
    assert counts["priors"] == engine.query_priors(scouting.parse_utc(stamp))
    assert counts["priors"]["champion"].get("Jarvan IV", {}).get("TOP", 0) == expected


def test_receipt_order_and_prior(tmp_path):
    labels = []
    for order in ("B", "AB", "BA"):
        path = tmp_path / order
        service = archive(path, order)
        parity(service, "2026-10-10T00:00:00Z", 1)
        with sqlite3.connect(path) as db:
            for table in ("team_maps", "draft_actions", "role_picks"):
                assert dict(db.execute(f"SELECT game_id, source_received_at FROM {table}")) == {
                    g: f"2026-10-{'20' if g == 'A' else '06'}T02:00:00.000000Z" for g in order}
            labels.append(db.execute("SELECT blind_status FROM role_picks WHERE game_id='B' "
                                     "AND champion_name='Jarvan IV'").fetchone()[0])
    assert labels == ["UNCLASSIFIABLE"] * 3


def test_microseconds_and_nulls(tmp_path):
    path = tmp_path / "scout.sqlite"
    service = archive(path, "B", "2026-10-07T02:00:00.800000+02:00")
    for suffix, n in (("", 0), (".799999", 0), (".800000", 1), (".800001", 1)):
        parity(service, "2026-10-07T00:00:00" + suffix + "Z", n)
    parity(service, "2026-10-07T02:00:00.800000+02:00", 1)
    with sqlite3.connect(path) as db:
        for table in ("team_maps", "draft_actions", "role_picks"):
            db.execute(f"UPDATE {table} SET source_received_at=NULL")
    parity(service, "2026-10-10T00:00:00Z", 0)
    assert service.list_teams()["teams"] == []
    with sqlite3.connect(path) as db:
        db.execute("UPDATE meta SET value='1.0' WHERE key='schema_version'")
    with pytest.raises(ValueError, match="Rebuild"):
        scouting.ScoutingService(path)


def test_release_equality(tmp_path):
    service = archive(tmp_path / "exact", "B", "2026-10-05T02:00:00Z")
    for delta in (-1, 0, 1):
        cutoff = scouting.parse_utc("2026-10-06T01:00:00Z") + timedelta(microseconds=delta)
        parity(service, cutoff.isoformat(), int(delta > 0))


def test_ids_and_patch(tmp_path):
    for counts in ({"Jarvan IV": 50, "Vi": 1}, {"Jarvan IV": 49, "JarvanIV": 1, "Vi": 1}):
        assert draft_range.masked_popularity_probs(["JarvanIV", "Vi"], counts) == {
            "JarvanIV": 75 / 101, "Vi": 26 / 101}
    service = archive(tmp_path / "picks", "B")
    for excluded, expected in ((set(), ["JarvanIV"]), ({"Jarvan IV"}, [])):
        assert _collect_scouting_picks(service, "blue", "2026-10-10", from_patch=None, excluded=excluded,
                                       allies={}, threats={}, allowed={"JarvanIV", "Vi"}) == expected
    assert evaluate_model_regime_status("25.01-26.17", None, "27.01") == "OUT_OF_DOMAIN"


def test_durations():
    start = "2026-10-01T00:00:00Z"
    for field, value, seconds in [("Seconds", 119, 119), ("Seconds", 120, 120), ("Seconds", 121, 121),
                                  ("Minutes", "25:30", 1530), ("Minutes", "2", 120)]:
        end = _game_end({"DateTime UTC": start, "GameLength" + field: value})
        assert scouting.parse_utc(end) - scouting.parse_utc(start) == timedelta(seconds=seconds)
    with pytest.raises(ValueError):
        _game_end({"DateTime UTC": start, "GameLengthMinutes": "25:60"})


def test_dated_public_team_hint(tmp_path, catalog_client):
    client, _ = catalog_client
    snapshot = manual(client, "Northern Star Club", "South Club")
    state = client.app.state.copilot._state(LOCAL_PRINCIPAL, snapshot["workspace_id"])
    home, away = service.fixture.teams_for(state)

    class PublicArchive:
        source_mode = "LEAGUEPEDIA_ARCHIVE"

        def list_teams(self, *, as_of):
            assert as_of == service.domain.current_context(state)["as_of"]
            return dict(teams=[home, dict(away, team_id="different")])

    for view in ("draft", "forge"):
        screen = dict(active_view=view, entities=[home["name"], away["name"], "Private team"])
        body = CopilotTranscribeRequest(**AUDIO, screen_context=screen)
        hint = service._speech_vocabulary(tmp_path / "catalog", state, body, "gemini", scouting=PublicArchive())
        assert json.loads(hint)["entities"] == ([home["name"]] if view == "draft" else [])


def test_missing_branch_and_unclassified_spent(catalog_client):
    client, wire = catalog_client
    state = practice(client)
    assert send(client, PROMPTS[15], state, active_view="forge", **LIVE).json()["fallback_code"] == "UNAVAILABLE_SCOPE"
    assert not wire.calls
    wire.reply = json.dumps(dict(reply="Orianna would be ideal."))
    for intent in ("auto", "role_tasks", "tactical_brief"):
        answer = send(client, "What do you think?", state, requested_intent=intent, **LIVE).json()
        assert answer["grounding_status"] != "VERIFIED"


def test_historical_alias_and_quarantine(tmp_path):
    path = edition(tmp_path, "16.24")
    document = json.loads(path.read_text())
    document["data"]["C1"].update(id="JarvanIV", name="Jarvan IV")
    path.write_text(json.dumps(document))
    catalog = Catalog([path])
    row = cargo_rows([("Jarvan IV", "Vi", "Jinx")])[0]
    for i, field in enumerate(k for k in row if "Pick" in k or "Ban" in k):
        row[field] = f"C{i + 1}" if i else "Jarvan IV"
    snapshot = scouting_payload([row], catalog=catalog)
    game = snapshot["series"][0]["maps"][0]
    assert any(a["champion_id"] == "JarvanIV" for a in game["draft_actions"])
    assert "JarvanIV" in game["reported_roles"][game["team_blue"]]
    row["Team1Pick1"] = "Unknown Club Champion"
    refused = scouting_payload([row], catalog=catalog)
    assert not refused["series"] and refused["excluded_counts"]["UNRESOLVED_CHAMPION_ALIAS"] == 1


def test_nested_instruction_and_candidate_mismatch(catalog_client):
    from tests.backend.test_wf173_copilot_actions_and_brief import BRIEF

    client, wire = catalog_client
    state = practice(client)
    wire.reply = json.dumps(dict(reply="Check the timing.", tactical_brief=dict(BRIEF, draft_plan=["Pick Ezreal."])))
    answer = send(client, "Prepare a tactical brief", state, requested_intent="tactical_brief", **LIVE).json()
    assert answer["grounding_status"] != "VERIFIED"
    assert "Pick Ezreal" not in str(answer)
    wire.reply = json.dumps(dict(reply="Consider Rumble.", candidate_ids=["Rumble", "JarvanIV"]))
    answer = send(client, PROMPTS[0], state, **LIVE).json()
    assert answer["grounding_status"] != "VERIFIED"
