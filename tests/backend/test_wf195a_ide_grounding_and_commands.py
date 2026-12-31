"""WF-195A. Local snapshots, fictional practice and in-process providers only."""
import json
from types import SimpleNamespace

import pytest

from rift_oracle import copilot_service as service
from rift_oracle.adapters.riot_catalog import DEFAULT_CACHE
from tests.backend.test_pr5_hosted_service import _complete_draft_and_activate
from tests.backend.test_wf170_hosted_security import _workspace, hosted, teams
from tests.backend.test_wf172_copilot_llm_and_voice import AUDIO, HEADER, local, no_external_provider
from tests.backend.test_wf173_copilot_actions_and_brief import ask
from tests.backend.test_wf185_p0_matchups_2v2_and_rich_kits import real_catalog
from tests.backend.test_wf193_patch_verifier_icons_and_stt import patch_facts

C2 = ("Create a side-by-side comparison table of our current lineup's early vs mid-game win conditions, "
      "key power spikes, and fallback triggers.")
CLAIM = "I have prepared the side-by-side comparison table."
SLOTS = [dict(champion_id=cid, champion_name=cid, role=role) for cid, role in
         [("Camille", "TOP"), ("Nocturne", "JUNGLE"), ("Orianna", "MIDDLE")]]


@pytest.fixture
def catalog_client(local, real_catalog, patch_facts, monkeypatch):
    client, wire = local
    client.app.state.copilot.store.catalog_path = DEFAULT_CACHE
    champion = patch_facts["cached_diff"]["changes"][0]
    diff = SimpleNamespace(status="ready", from_version="16.23.1", to_version="16.24.1",
                           cached_versions=["16.23.1", "16.24.1"],
                           champions=[SimpleNamespace(champion_id="Nocturne", model_dump=lambda: champion)])
    monkeypatch.setattr(service, "read_catalog_patch_diff", lambda *a, **kw: diff)
    return client, wire


def send(client, text, state=None, **fields):
    return client.post("/v1/copilot/chat", json=dict(
        workspace_id=state["workspace_id"] if state else None, mode="deterministic",
        messages=[dict(role="user", content=text)]) | fields,
        headers=HEADER if fields.get("mode") == "byok" else {})


def test_r8_missing_snapshot_must_not_use_locked_picks(catalog_client):
    client, _ = catalog_client
    state = _complete_draft_and_activate(client, _workspace(client))
    prompt = "Analyze our current Forge lineup and give a tactical brief."
    control = send(client, prompt, state, forge_context=dict(ally_slots=SLOTS))
    assert "Camille" in control.json()["reply"]
    direct = send(client, prompt, state, active_view="forge").json()
    assert not direct["tactical_brief"] and "branch" in direct["reply"].lower()


def test_r8_direct_branch(catalog_client):
    client, _ = catalog_client
    response = send(client, "Analyze our current lineup.", active_view="forge", forge_context=dict(
        branch="B", branch_revision=3, ally_slots=SLOTS, selected_role="BOTTOM"))
    assert response.status_code == 200
    assert "Branch B" in response.json()["reply"] and "3/5" in response.json()["reply"]


def test_c2_no_false_completion(local):
    assert service._verified("Review lane priority.", {})
    assert service._verification_failure(CLAIM, {}) == "forbidden_or_format"


def test_c2_provider(local):
    client, wire = local
    wire.reply = CLAIM
    result = ask(client, None, C2, provider="gemini")
    assert result["grounding_status"] != "VERIFIED" and CLAIM not in result["reply"]


def test_c2_local(catalog_client):
    client, _ = catalog_client
    state = _complete_draft_and_activate(client, _workspace(client))
    result = send(client, C2, state)
    assert result.status_code == 200
    assert result.json()["brief_draft"]["sections"][0]["blocks"][0]["kind"] == "table"
    assert not result.json()["tactical_brief"]
    assert ask(client, state, "Prepare a five-minute tactical brief", "tactical_brief")["tactical_brief"]


@pytest.mark.parametrize("claim", ["Nocturne attacks faster now.", "Nocturne is S-tier."])
def test_g4_qualitative(patch_facts, claim):
    assert service._verified("Nocturne gained armor growth 4.2 to 4.6.", patch_facts)
    assert service._verification_failure(claim, patch_facts)


@pytest.mark.parametrize("version", ["the latest patch", "16.24.1"])
def test_r10_editions(catalog_client, version):
    client, _ = catalog_client
    reply = ask(client, None, f"What changed on Nocturne in {version}?")["reply"]
    assert "4.2 → 4.6" in reply and "1.55 → 2.05" in reply


@pytest.mark.parametrize("claim", [
    "Nocturne has a faster clear.", "Nocturne deals more damage.", "Nocturne hits harder.",
    "Nocturne is tankier.", "Nocturne isn't A-tier.", "Nocturne is meta-defining.",
    "Nocturne is stronger now.", "Nocturne was weakened.", "Nocturne dominates.",
    "Nocturne gained armor growth 4.2 to 4.6 and attacks faster.", "Nocturne swings more frequently.",
    "Nocturne is harder to kill.", "Nocturne defines the meta.", "I compiled your requested checklist.",
    "Nocturne is not S-tier.", "Nocturne Q range null.", "Nocturne W range None.",
    "I opened the workspace.", "I added Nocturne.", "Here is the table.", "The checklist is ready.",
])
def test_all_prose_surfaces(patch_facts, real_catalog, claim):
    from tests.backend.test_wf173_copilot_actions_and_brief import BRIEF, NAV
    assert service._verification_failure(claim, patch_facts)
    actions, brief = service._sanitize_proposals([dict(NAV, label=claim), dict(NAV, rationale=claim)],
                                                dict(BRIEF, caveats=[claim]), None, real_catalog, patch_facts)
    assert not actions and brief is None


@pytest.mark.parametrize("prompt", ["Build a 4-bullet checklist for Jungle and Support.", C2,
                                    "Write a 3-line player-safe locker-room card. Exclude staff scouting notes.",
                                    "Write a 3-line player-safe locker-room card for Bot only. Exclude staff scouting notes."])
def test_custom_format_precedes_navigation(local, prompt):
    client, wire = local
    for intent in ("auto", "tactical_brief"):
        result = ask(client, None, prompt, intent, "anthropic")
        assert not result["tactical_brief"] and not result["proposed_actions"]
        if prompt == C2:
            assert result["fallback_code"] == "UNAVAILABLE_SCOPE" and not wire.calls
        elif "checklist" in prompt:
            assert result["brief_draft"]["template"] == "custom"
            assert result["brief_draft"]["sections"][0]["blocks"][0]["kind"] == "checklist"
        elif "Bot only" in prompt:
            assert result["brief_draft"]["role_ids"] == ["BOTTOM"]
        else:
            assert result["fallback_code"] == "UNSUPPORTED_FORMAT" and "role" in result["reply"]
            assert not wire.calls
    assert not service._requested_team("Exclude staff scouting notes.")
    assert service._requested_team("Scout FlyQuest") == "FlyQuest"


def test_authority_and_boundaries(catalog_client):
    client, wire = catalog_client
    base = dict(mode="byok", provider="openai", active_view="forge")
    board = dict(ally_slots=SLOTS, priority_bans=["Lucian"], branch="B", branch_revision=4)
    for fields in [dict(forge_context=board, meta_context={}), dict(forge_context=dict(board, win_rate=0.8)),
                   dict(forge_context=dict(board, priority_bans=["Nocturne"])),
                   dict(forge_context=dict(board, priority_bans=["Unknown"])),
                   dict(forge_context=dict(board, ally_slots=[dict(SLOTS[0], champion_name="Ahri")])),
                   dict(forge_context=dict(board, is_empty_branch=True)), dict(meta_context={})]:
        assert send(client, "Review picks", **base, **fields).status_code == 422
    assert send(client, "Check this", **base, forge_context=dict(board, evaluation_id="0"*64)).status_code == 409
    assert send(client, "Check this", {"workspace_id": "unknown"}, **base).status_code == 404
    assert not wire.calls
    state = _complete_draft_and_activate(client, _workspace(client))
    wire.reply = "Check lane priority first."
    response = send(client, "Compare current Forge lineup", state, **base, forge_context=board)
    assert response.status_code == 200
    prompt = json.loads(wire.calls[-1][2])["messages"][-1]["content"]
    assert '"branch":"B"' in prompt and '"branch_revision":4' in prompt and '"picks":' not in prompt
    assert "3/5" in response.json()["reply"] and "Nocturne" in response.json()["reply"]
    result = send(client, "Analyze this lineup", state, **base, forge_context=dict(branch="A", is_empty_branch=True))
    assert "Empty Forge branch" in result.json()["reply"] and len(wire.calls) == 1


def test_visible_subject_and_history(catalog_client):
    client, wire = catalog_client
    wire.reply = "Compare both sides."
    matchup = dict(mode="2v2", lane="BOT_2V2", champion_id="Lucian", ally_partner_id="Milio",
                   opponent_id="Yunara", opponent_partner_id="Lulu", league="LCK")
    common = dict(mode="byok", provider="openai")
    visible = send(client, "Review this pairing", active_view="matchups", matchup_context=matchup).json()
    assert not visible["proposed_actions"] and "Lucian + Milio vs Yunara + Lulu" in visible["reply"]
    first = send(client, "Review this pairing", active_view="matchups", matchup_context=matchup, **common).json()
    prompt = json.loads(wire.calls[-1][2])["messages"][-1]["content"]
    assert all(cid in prompt for cid in ("Lucian", "Milio", "Yunara", "Lulu"))
    for fields in (dict(active_view="meta", meta_context=dict(role="JUNGLE", search="Ivern")),
                   dict(active_view="matchups", provider="gemini", matchup_context=matchup)):
        response = send(client, "Review this", **(common | fields), thread_context=first["resolved_context"],
                        messages=[dict(role="user", content="OLD_VIEW_CANARY"), dict(role="user", content="Review this")])
        assert response.status_code == 200 and b"OLD_VIEW_CANARY" not in wire.calls[-1][2]
    kit = send(client, "What changed?", kit_context=dict(champion_id="Nocturne", to_version="16.24.1"))
    assert "4.2 → 4.6" in kit.json()["reply"]
    invalid = dict(matchup, opponent_partner_id="Lucian")
    assert send(client, "Review", matchup_context=invalid).status_code == 422


@pytest.mark.parametrize("mode", ["byok", "demo", "deterministic"])
def test_build_scope_and_false_premise(catalog_client, mode):
    client, wire = catalog_client
    opts = dict(mode=mode, provider="gemini" if mode == "byok" else None)
    for claim in ("Nocturne is S-tier.", "Check wave priority."):
        wire.reply = claim
        for question in ("What changed on Nocturne in the latest patch?", "What changed on Nocturne in 16.24.1?",
                         "Explain Nocturne's attack speed buff and reduced armor growth in 16.24.1."):
            result = send(client, question, **opts).json()
            reply = result["reply"]
            for term in ("16.23.1", "16.24.1", "armor growth increased 4.2 → 4.6",
                         "magic resistance growth increased 1.55 → 2.05"):
                assert term in reply
            if "attack speed" in question:
                assert "No attack-speed change" in reply
                link, = result["proposed_actions"]
                assert link["kit_champion_id"] == "Nocturne" and not link["auto_apply"]
                assert (link["kit_compare_from"], link["kit_compare_to"]) == ("16.23.1", "16.24.1")
            assert "S-tier" not in reply and "spawn" not in reply
    missing = send(client, "What changed on Nocturne in 16.99.1?", **opts).json()
    assert "16.99.1" in missing["reply"] and missing["fallback_code"] == "UNAVAILABLE_SCOPE"


def test_commands_are_proposals(catalog_client, postgres, tmp_path):
    from fastapi.testclient import TestClient
    from rift_oracle.app import create_app
    from tests.backend.test_pr5_hosted_service import _isolated_hosted_db

    # Other modules can create the same preset in the session database.
    with _isolated_hosted_db(postgres.get_uri(), tmp_path) as database:
        with TestClient(create_app(database.url, catalog_path=DEFAULT_CACHE)) as client:
            _check_practice_commands(client)


def _check_practice_commands(client):
    from tests.backend.test_draft_practice import practice
    prompt = "Open the Cloud9 vs FlyQuest Game 2 practice series."
    assert not ask(client, None, prompt)["proposed_actions"]
    state = practice(client)
    proposal, = ask(client, None, prompt)["proposed_actions"]
    assert proposal["series_target"] == state["workspace_id"]
    practice(client)
    assert "Several" in ask(client, None, prompt)["reply"]
    assert not ask(client, state, "Undo the last confirmed ban in Series Draft")["proposed_actions"]
    assert ask(client, None, "Open Lab")["proposed_actions"][0]["view"] == "research"
    kit, = ask(client, None, "Open Kit Inspector for Nocturne in 16.24.1")["proposed_actions"]
    assert kit["kit_champion_id"] == "Nocturne" and kit["kit_compare_from"] == "16.23.1"
    before = state["context_ref"]
    proposal = ask(client, state, "Prepare a tactical brief with a Map Plan draft and role tasks.")
    assert "No supported open picks" in proposal["reply"]
    assert not any(a["kind"] == "propose_forge_lineup" for a in proposal["proposed_actions"])
    tasks = next(a for a in proposal["proposed_actions"] if a["kind"] == "propose_role_tasks")
    assert all(task["audience"] == "STAFF_ONLY" for task in tasks["tasks"])
    assert client.get("/v1/workspaces/" + state["workspace_id"] + "/snapshot").json()["context_ref"] == before


def test_rehearsal_atomicity_and_commands(catalog_client):
    client, wire = catalog_client
    board = dict(ally_slots=SLOTS, priority_bans=["Lucian"], branch="A", branch_revision=8, can_undo=True)
    for task, op in [("Copy to Branch B", "copy_to_branch"), ("Undo in Forge Branch A", "undo"),
                     ("Remove Camille TOP", "remove"), ("Replace Lillia JUNGLE", "replace")]:
        a, = send(client, task, forge_context=board, active_view="forge").json()["proposed_actions"]
        assert a["operation"] == op and a["base_revision"] == 8
    for question in ("Stage Camille TOP and Lillia TOP in Forge", "Stage Camille TOP and Unknown JUNGLE in Forge",
                     "Stage Camille TOP and Unknown in Forge", "Stage Camille TOP and JUNGLE Unknown in Forge",
                     "Stage Lucian BOTTOM in Forge", "Stage Camille TOP and Camille JUNGLE in Forge"):
        result = send(client, question, forge_context=board).json()
        assert not result["proposed_actions"] and result["fallback_code"] == "INVALID_PROPOSAL"
    wire.reply = json.dumps(dict(reply="Compare the options.", proposed_actions=[dict(
        kind="propose_forge_lineup", label="Stage", rationale="Review separately.",
        ally_slots=[*SLOTS, dict(champion_id="Invalid", role="TOP", side="enemy")],
        enemy_slots=[SLOTS[0]], priority_bans=[dict(champion_id="Orianna")])]))
    result = ask(client, None, "Check the picks", provider="gemini")
    assert not result["proposed_actions"]
    for term in ("duplicates role", "unknown champion", "conflicting side", "conflicts with a ban"):
        assert term in result["reply"]


def test_private_scope_and_reach(catalog_client):
    client, wire = catalog_client
    result = ask(client, None, "How did we perform in our private scrims?", provider="gemini")
    assert "0 eligible scrims" in result["reply"] and not wire.calls and not result["proposed_actions"]
    assert "MODEL_NOT_ADMITTED" in ask(client, None, "What does M02 predict?")["reply"]
    wire.reply = "Aatrox Q range null and Nocturne W range None."
    result = ask(client, None, "Check Aatrox Q and Nocturne W range", provider="gemini")
    assert result["reply"].count("Reach unverified") >= 2
    assert result["fallback_code"] == "REPLY_UNVERIFIED"


def test_hosted_correction_access_replay_and_revocation(teams):
    from tests.backend.test_connected_workflow import command
    from tests.backend.test_draft_practice import practice

    _, clients = teams
    coach, other = clients["coach_a"], clients["coach_b"]
    viewer, admin = clients["viewer_a"], clients["admin_a"]
    state = practice(coach)
    root = f"/v1/drafts/{state['draft']['draft_id']}"
    snapshot = f"/v1/workspaces/{state['workspace_id']}/snapshot"
    target = "Open Cloud9 vs FlyQuest Game 2 practice series."
    assert not send(other, target).json()["proposed_actions"]
    assert send(coach, target).json()["proposed_actions"][0]["series_target"] == state["workspace_id"]
    step = dict(state["draft"]["next_action"], champion_id="Rumble")
    first = coach.post(root + "/actions", json=command(state, action=step, expected_draft_version=0)).json()
    question = "Undo the last ban in Series Draft"
    proposal, = send(coach, question, first).json()["proposed_actions"]
    assert proposal["kind"] == "propose_draft_undo" and proposal["turn"] == 1
    assert send(other, question, first).status_code == 404
    denied = send(viewer, question, first)
    assert denied.status_code == 403 or (denied.status_code == 200 and not denied.json()["proposed_actions"])
    undo = command(first, expected_draft_version=proposal["draft_version"])
    assert viewer.post(root + "/undo", json=undo).status_code == 403
    assert other.post(root + "/undo", json=undo).status_code == 404
    assert coach.get(snapshot).json()["context_ref"] == first["context_ref"]

    # Retry the same confirmation after a lost response. A separate stale tab cannot repeat it.
    result = coach.post(root + "/undo", json=undo)
    assert result.status_code == 200 and result.json()["draft"]["draft_version"] == 2
    assert coach.post(root + "/undo", json=undo).json() == result.json()
    assert coach.post(root + "/undo", json=command(first, expected_draft_version=1)).status_code == 409
    old = first["context_ref"]["immutable_context_id"]
    assert send(coach, question, first, context_id=old).status_code == 409
    assert not coach.get(snapshot).json()["draft"]["actions"]

    members = admin.get("/v1/team/members").json()["members"]
    member = next(m for m in members if m["role"] == "COACH")
    revoked = admin.patch("/v1/team/members/" + member["member_id"],
                          json=dict(expected_revision=member["revision"], status="SUSPENDED"))
    assert revoked.status_code == 200
    assert send(coach, question, first).status_code == 401
    assert coach.post("/v1/copilot/transcribe", json=dict(AUDIO, mode="demo")).status_code == 401
    assert coach.post(root + "/undo", json=undo).status_code == 401
    assert viewer.get(snapshot).json()["context_ref"] == result.json()["context_ref"]


def test_changed_filter_and_slot_isolate_previous_turns(catalog_client):
    client, wire = catalog_client
    wire.reply = "Check the wave."
    options = dict(mode="byok", provider="openai")
    board = dict(branch="B", branch_revision=6, ally_slots=SLOTS)
    for previous, changed in [
        (dict(meta_context=dict(role="JUNGLE")), dict(meta_context=dict(role="JUNGLE", to_patch="26.24"))),
        (dict(forge_context=board), dict(forge_context=dict(board, ally_slots=SLOTS[:2], branch_revision=7))),
    ]:
        last = send(client, "Check the wave.", **previous, **options).json()["resolved_context"]
        messages = [dict(role="user", content="OLD_SUBJECT_CANARY"), dict(role="user", content="Check the wave.")]
        count = len(wire.calls)
        response = send(client, "Check the wave.", **changed, **options, messages=messages, thread_context=last)
        assert response.status_code == 200 and len(wire.calls) == count + 1
        assert b"OLD_SUBJECT_CANARY" not in wire.calls[-1][2]
