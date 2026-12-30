"""Custom rehearsal briefs. Fictional workspaces, isolated PostgreSQL and in-process providers."""
from copy import deepcopy
from dataclasses import replace
import json

from pydantic import ValidationError
import psycopg
import pytest

from rift_oracle import copilot_models as models, copilot_service as service
from rift_oracle.auth import LOCAL_PRINCIPAL
from rift_oracle.copilot_language import parse_brief_layout, unsupported_completion
from rift_oracle.domain import DomainError
from tests.backend.test_connected_workflow import command, post
from tests.backend.test_pr5_hosted_service import _complete_draft_and_activate
from tests.backend.test_wf170_hosted_security import _workspace
from tests.backend.test_wf172_copilot_llm_and_voice import HEADER, hosted, local, no_external_provider
from tests.backend.test_wf173_copilot_actions_and_brief import BRIEF, ask
from tests.backend.test_wf185_p0_matchups_2v2_and_rich_kits import real_catalog
from tests.backend.test_wf193_patch_verifier_icons_and_stt import patch_facts
from tests.backend.test_wf195a_ide_grounding_and_commands import C2, CLAIM, SLOTS, catalog_client, send

C1 = "Build a concise 4-bullet pre-game checklist strictly for Jungle and Support covering level 1 through the first two Drakes."
C3 = "Write a short 3-line player-safe locker-room card for our Bot laner only. Exclude all internal staff scouting notes."
FIVE = SLOTS + [dict(role=role, champion_id=name, champion_name=name)
                for role, name in (("BOTTOM", "Jinx"), ("SUPPORT", "Lulu"))]
NODE = dict(kind="coach_instruction", text="Check the exit.")
PARA = dict(kind="paragraph", lines=[NODE])
GAP = dict(unavailable_reason="No lineup.")
TABLE = dict(kind="table", columns=["Early", "Mid"], row_labels=["Win conditions"], rows=[[NODE, GAP]])
SECTION = dict(heading="Options", blocks=[PARA])
CUSTOM = dict(template="custom", audience="STAFF_DRAFT", role_ids=[], title="Decision", format_hint="card",
              sections=[SECTION], snapshot_ref=None, citations=[], caveats=[])
PATH = "/v1/copilot/brief/projection"


def project(client, response, operation):
    return client.post(PATH, json=dict(operation=operation, projection_id=response["projection_id"]))


@pytest.mark.parametrize("key,limit", [("draft_plan", 4), ("early_game", 3), ("mid_game", 3), ("late_game", 3),
                                        ("vision_and_river", 3), ("macro_and_micro", 3), ("caveats", 4)])
def test_legacy_exact_boundaries(local, key, limit):
    client, wire = local
    length = 180 if key == "caveats" else 160
    values = [chr(97 + i) * length for i in range(limit)]
    for lines in (values[:1], values, values + ["Extra"], [values[0] + "x"], []):
        wire.reply = json.dumps(dict(reply="Review your brief.", tactical_brief={**BRIEF, key: lines}))
        answer = ask(client, None, "Build a five-minute brief", "tactical_brief", "gemini")
        assert not answer.get("brief_draft")
        if lines in (values[:1], values) or not lines and key == "caveats":
            assert answer["mode_used"] == "byok"
            assert all(line in answer["tactical_brief"][key] for line in lines)
        else:
            assert answer["fallback_code"] == "BRIEF_UNVERIFIED"
    assert "draft_plan (1-4 bullets" in service._RULES


def test_negotiated_default(local):
    client, _ = local
    plain = ask(client, None, "Prepare a tactical brief")
    opt = send(client, "Prepare a tactical brief", brief_request={"template": "default_tactical"}).json()
    assert opt["brief_draft"]["body"] == plain["tactical_brief"] and not opt["tactical_brief"]
    with pytest.raises(ValidationError):
        models.CopilotChatResponse.model_validate(dict(plain, brief_draft=CUSTOM))


@pytest.mark.parametrize("kind,base,field,value,limit", [
    (models.CustomBriefDraft, CUSTOM, "sections", [SECTION], 12),
    (models.CustomBriefDraft, CUSTOM, "title", "a", 80),
    (models.CustomBriefDraft, CUSTOM, "format_hint", "a", 80),
    (models.CustomBriefDraft, CUSTOM, "caveats", ["a"], 4),
    (models.CustomBriefDraft, CUSTOM, "citations", ["a"], 12),
    (models.CustomBriefSection, SECTION, "blocks", [PARA], 12),
    (models.CustomBriefSection, SECTION, "heading", "a", 80),
    (models.BriefTextNode, NODE, "refs", ["a"], 4),
    (models.BriefTextNode, NODE, "text", "a", 180),
    (models.BriefTextNode, NODE, "fallback", "a", 180),
    (models.BriefTextNode, NODE, "prerequisites", "a", 180),
    (models.BriefUnavailableCell, GAP, "unavailable_reason", "a", 180),
    (models.GroupBlock, dict(kind="group", label="Review"), "blocks", [PARA], 4),
    (models.ParagraphBlock, PARA, "lines", [NODE], 12),
    (models.BulletsBlock, dict(kind="bullets"), "items", [NODE], 12),
    (models.ChecklistBlock, dict(kind="checklist", ordered=True), "items", [NODE], 12),
    (models.CopilotBriefRequest, {}, "constraints", ["a"], 12),
    (models.CopilotBriefRequest, {}, "format_hint", "a", 80),
    (models.CopilotBriefRequest, {}, "exact_item_count", 1, 12),
    (models.CopilotBriefRequest, {}, "exact_line_count", 1, 12),
])
def test_field_limits(kind, base, field, value, limit):
    kind.model_validate({**base, field: value * limit})
    with pytest.raises(ValidationError):
        kind.model_validate({**base, field: value * (limit + 1)})


def test_table_and_total_budgets():
    table = dict(TABLE, columns=["Phase"] * 5, row_labels=["Choice"] * 10, rows=[[GAP] * 5] * 10)
    models.TableBlock.model_validate(table)
    for bad in [dict(table, columns=["a"] * 6, rows=[[GAP] * 6] * 10), dict(table, rows=table["rows"] + [[GAP] * 5],
                row_labels=["x"] * 11), dict(TABLE, rows=[[NODE]]), dict(TABLE, rows=[[NODE, NODE, NODE]]),
                dict(TABLE, row_labels=["x", "y"]), dict(TABLE, columns=["x"]), dict(TABLE, rows=[])]:
        with pytest.raises(ValidationError):
            models.TableBlock.model_validate(bad)
    group = dict(kind="group", label="Review", blocks=[PARA])
    with pytest.raises(ValidationError):
        models.GroupBlock.model_validate(dict(group, blocks=[group]))
    for blocks in ([group] * 12, [dict(PARA, lines=[NODE] * 12)] * 8):
        models.CustomBriefDraft.model_validate(dict(CUSTOM, sections=[dict(blocks=blocks)]))
        with pytest.raises(ValidationError):
            models.CustomBriefDraft.model_validate(dict(CUSTOM, sections=[dict(blocks=blocks), SECTION]))
    for player in (dict(snapshot_ref="private"), dict(citations=["other"]), dict(sections=[dict(blocks=[
            dict(PARA, lines=[dict(NODE, refs=["wrong"])])])])):
        with pytest.raises(ValidationError):
            models.CustomBriefDraft.model_validate({**CUSTOM, "audience": "PLAYER_SAFE", **player})
    for field in ("title", "format_hint"):
        for bad in ("<script>", "[click](javascript:alert)", "a\nb", " "):
            with pytest.raises(ValidationError):
                models.CustomBriefDraft.model_validate({**CUSTOM, field: bad})


@pytest.mark.parametrize("intent", ["auto", "tactical_brief"])
def test_compositions_and_order(catalog_client, intent):
    client, wire = catalog_client
    wire.reply = '{"focus":"tempo"}'
    for provider in (None, "openai", "anthropic", "gemini"):
        for prompt, roles, kind, length in [(C1, ["JUNGLE", "SUPPORT"], "checklist", 4), (C3, ["BOTTOM"], "paragraph", 3)]:
            answer = ask(client, None, prompt, intent, provider)
            if provider and prompt == C1:
                assert answer["mode_used"] == "deterministic" and answer["fallback_code"] == "BRIEF_UNVERIFIED"
            else:
                assert answer["mode_used"] == ("byok" if provider else "deterministic")
            assert not answer["proposed_actions"] and not answer["tactical_brief"]
            draft = answer["brief_draft"]
            assert draft["role_ids"] == roles
            block = draft["sections"][0]["blocks"][0]
            assert block["kind"] == kind and len(block.get("items") or block.get("lines")) == length
            if kind == "checklist":
                assert block["ordered"] and all(w in str(block) for w in ("Level 1", "First Drake", "Second Drake"))
            else:
                assert draft["audience"] == "PLAYER_SAFE" and not draft["citations"]
    for picks in ([], SLOTS, FIVE):
        result = send(client, C2, forge_context=dict(branch="B", ally_slots=picks, is_empty_branch=not picks),
                      requested_intent=intent)
        assert result.status_code == 200
        if not picks:
            assert result.json()["fallback_code"] == "UNAVAILABLE_SCOPE"
            continue
        draft = result.json()["brief_draft"]
        assert "Branch B" in draft["title"] and all(s["champion_name"] in str(draft) for s in picks)
        table = draft["sections"][0]["blocks"][0]
        assert table["columns"] == ["Early game", "Mid game"]
        assert table["row_labels"] == ["Win conditions", "Key power spikes", "Fallback triggers"]
        assert ("Missing picks" in str(table)) == (len(picks) < 5)
    for prompt, kinds, roles in [
        ("Heading, conditional prose, role checklist and early vs mid comparison table for Support and Top.",
         ["paragraph", "checklist", "table"], ["SUPPORT", "TOP"]),
        ("Título, tabla, lista de control y párrafo para Jungle y Top.",
         ["table", "checklist", "paragraph"], ["JUNGLE", "TOP"]),
    ]:
        answer = send(client, prompt, requested_intent=intent, forge_context=dict(branch="B", ally_slots=FIVE)).json()
        draft = answer["brief_draft"]
        assert draft["role_ids"] == roles
        assert [b["kind"] for b in draft["sections"][0]["blocks"]] == kinds


@pytest.mark.parametrize("prompt", ["Checklist audience: public", "3 rows and 1 column table", "4 rows early vs mid table",
                                    "A 13-line player-safe card", "Card for players", "0 bullets", "Card <script>",
                                    "Player-safe card for Bot only. Support has a new ward.",
                                    "Write a card only for Bot players. Support has a new ward, player-safe.",
                                    "Player-safe card for all players except Jungle",
                                    "Player-safe card for Bot, audience: staff",
                                    "Card for Bot, audience: players, audience: staff",
                                    "Checklist [click](javascript:evil)", "3 lines and 4 lines", "promote staff draft to player-safe"])
def test_invalid_request_never_routes(local, prompt):
    client, wire = local
    result = ask(client, None, prompt, provider="gemini")
    assert result["fallback_code"] == "UNSUPPORTED_FORMAT" and not result.get("brief_draft") and not wire.calls


def test_exact_grounding_and_completion():
    layout = parse_brief_layout("Paragraph, checklist, table early vs mid", None)
    evidence = dict(picks=["Ahri"], slots={}, missing=["TOP"], hypothetical=True, branch="A", practice=False)
    args = layout, evidence, "approved", "safety"
    draft = service._compose_custom(*args)
    assert service._verify_custom(draft, *args)
    for field, value in [("title", "Nocturne is S-tier"), ("format_hint", "range null"), ("snapshot_ref", "other"),
                         ("citations", ["invented"]), ("caveats", ["Tomorrow's result is a win."])]:
        assert not service._verify_custom(draft.model_copy(update={field: value}), *args)
    for target in ("column", "row", "future", "delta", "ref", "split", "heading", "expired", "swap"):
        copy = draft.model_copy(deep=True)
        section = copy.sections[0]
        paragraph, checklist, table = section.blocks
        node = table.rows[0][0]
        if target == "column":
            table.columns.reverse()
        elif target == "row":
            table.row_labels.reverse()
        elif target == "future":
            node.prerequisites = "We won the next map."
        elif target == "delta":
            node.text = "Nocturne lost armor growth."
        elif target == "ref":
            node.refs = ["foreign"]
        elif target == "split":
            paragraph.lines[0].text, checklist.items[0].text = "Nocturne is", "S-tier."
        elif target == "heading":
            section.heading = "We will win."
        elif target == "expired":
            node.fallback = "Contest the expired window now."
        else:
            table.rows[0].reverse()
        assert not service._verify_custom(copy, *args)
    assert unsupported_completion(CLAIM) and unsupported_completion(CLAIM, has_brief=True)
    assert not unsupported_completion(CLAIM, has_custom_brief={"table", "comparison"})
    assert unsupported_completion(CLAIM, has_custom_brief={"card"})
    assert unsupported_completion("I opened the workspace.", has_custom_brief=True)


def test_taint_and_revocation(local, monkeypatch):
    client, wire = local
    state = _complete_draft_and_activate(client, _workspace(client))
    route = f"/v1/workspaces/{state['workspace_id']}/maps/1/brief/"
    state = post(client, route + "issue", command(state))
    service_instance = client.app.state.copilot
    read = service_instance._state

    def tainted(*args):
        raw = deepcopy(read(*args))
        for field in ("map_notes", "carried_notes", "attached_scouting_findings", "result_corrections", "roster"):
            raw[field] = "STAFF_MARKER_" + field
        tasks = [dict(role=role, trigger=text, fallback="Check the exit.", audience=audience, revoked_at=revoked)
                 for role, text, audience, revoked in [
            ("BOTTOM", "Check the wave", "PLAYER_VISIBLE", None),
            ("MIDDLE", "STAFF_MARKER_OTHER river", "PLAYER_VISIBLE", None),
            ("BOTTOM", "STAFF_MARKER_TASK tower", "STAFF_ONLY", None),
            ("BOTTOM", "STAFF_MARKER_REVOKED vision", "PLAYER_VISIBLE", "earlier")]]
        raw["plan"].update(role_tasks=tasks, series_intent="STAFF_MARKER_INTENT")
        next(iter(raw["brief_bundles"].values())).update(role_tasks=tasks, series_intent="STAFF_MARKER_BUNDLE",
                                                        issued_by="STAFF_MARKER_ACTOR", team_names=["STAFF_MARKER_NAME"])
        raw["roster"] = None
        return raw

    monkeypatch.setattr(service_instance, "_state", tainted)
    monkeypatch.setattr(service_instance, "_scouting_evidence", lambda *a: pytest.fail("Scouting called"))
    wire.reply = '{"focus":"safety"}'
    reply = client.post("/v1/copilot/chat", headers=HEADER, json=dict(
        messages=[dict(role="assistant", content="STAFF_MARKER_HIST"), dict(role="user", content=C3 + " STAFF_MARKER_NOTE")],
        thread_context=dict(opponent_team="STAFF_MARKER_CITE"), mode="byok", provider="gemini",
        workspace_id=state["workspace_id"], brief_request=dict(constraints=["STAFF_MARKER_CONSTRAINT"])))
    assert reply.status_code == 200 and "STAFF_MARKER" not in reply.text
    prompt = json.loads(wire.calls[-1][2])
    assert "STAFF_MARKER" not in str(prompt) and "locker-room" not in str(prompt)
    assert len(prompt["contents"]) == 1
    payload = json.loads(prompt["contents"][0]["parts"][0]["text"])
    assert payload["approved"]["tasks"] == [dict(role="BOTTOM", topics=["wave"])]
    response = reply.json()
    assert project(client, response, "check").status_code == 409
    issued = project(client, response, "issue")
    assert issued.status_code == 200 and "STAFF_MARKER" not in issued.text
    assert project(client, response, "check").json() == issued.json()
    state = post(client, route + "revoke", command(state, reason="Refresh"))
    assert project(client, response, "check").status_code == 409
    state = post(client, route + "issue", command(state))
    assert project(client, response, "issue").status_code == 409


def test_grants_actor_replay_and_demo(hosted):
    config, coach, other, wire = hosted
    wire.reply = '{"focus":"tempo"}'
    result = send(coach, C3, mode="demo").json()
    assert result["mode_used"] == "demo"
    assert project(coach, result, "issue").status_code == 200
    assert project(other, result, "check").status_code == 409
    assert project(other, ask(other, None, C3), "issue").status_code == 403
    assert project(other, ask(other, None, C1), "issue").status_code == 200
    assert project(coach, result, "revoke").status_code == 200
    assert project(coach, result, "check").status_code == 409
    assert project(coach, result, "issue").status_code == 409
    assert coach.post(PATH, json=dict(projection_id=result["projection_id"], operation="issue",
                                      audience="STAFF_DRAFT")).status_code == 422
    # Simulate a separate administrator withdrawing the live grant after approval.
    fresh = ask(coach, None, C3)
    assert project(coach, fresh, "issue").status_code == 200
    with psycopg.connect(config.url) as db:
        db.execute("UPDATE hosted.members SET grants = array_remove(grants, 'EXPORT_PLAYERS') WHERE role='COACH'")
    assert project(coach, fresh, "check").status_code == 403
    assert project(coach, fresh, "issue").status_code == 409


@pytest.mark.parametrize("prompt,grant", [(C1, "EXPORT_STAFF"), (C3, "EXPORT_PLAYERS")])
def test_removed_grant_invalidates_preview(local, prompt, grant):
    cache = service.CustomProjections()
    layout = parse_brief_layout(prompt, None)
    draft = service._compose_custom(layout, dict(picks=[], slots={}, missing=[], hypothetical=False, branch=None,
                                                 practice=False), "reference", "safety")
    actor = replace(LOCAL_PRINCIPAL, auth_mode="HOSTED_TEAM", grants=(grant,))
    key = cache.preview(actor, None, draft, {})
    request = models.BriefProjectionRequest(projection_id=key, operation="issue")
    cache.resolve(actor, request, lambda *_: None)
    request.operation = "check"
    for principal in (replace(actor, grants=()), actor):
        with pytest.raises(DomainError):
            cache.resolve(principal, request, lambda *_: None)


def test_aggregate_utf8_limit_and_recipients():
    roles = [slot["role"] for slot in FIVE]
    for model, base in [(models.CopilotBriefRequest, {}), (models.CustomBriefDraft, CUSTOM)]:
        model.model_validate(dict(base, role_ids=roles))
        with pytest.raises(ValidationError):
            model.model_validate(dict(base, role_ids=roles + ["TOP"]))
    for limit in (80, 81):
        data = dict(CUSTOM, snapshot_ref="s" * limit)
        if limit == 80:
            models.CustomBriefDraft.model_validate(data)
        else:
            with pytest.raises(ValidationError):
                models.CustomBriefDraft.model_validate(data)
    draft = models.CustomBriefDraft.model_validate(dict(CUSTOM, sections=[
        dict(blocks=[dict(PARA, lines=[dict(NODE, text="a", fallback="b", prerequisites="c")
                                      for _ in range(12)]) for _ in range(8)])]))
    remaining = 32768 - len(draft.model_dump_json().encode())
    for block in draft.sections[0].blocks:
        for line in block.lines:
            for field in ("text", "fallback", "prerequisites"):
                extra = min(179, remaining)
                setattr(line, field, "a" * (1 + extra))
                remaining -= extra
    encoded = draft.model_dump_json()
    assert not remaining and len(encoded.encode()) == 32768
    models.CustomBriefDraft.model_validate_json(encoded)
    with pytest.raises(ValidationError):
        models.CustomBriefDraft.model_validate_json(encoded.replace("Decision", "Decisión"))


def test_negotiated_scopes_and_role_axes(catalog_client):
    client, wire = catalog_client
    board = dict(branch="B", branch_revision=2, ally_slots=FIVE)
    request = dict(template="custom", role_ids=["SUPPORT", "TOP"], exact_item_count=2,
                   format_hint="bullets and table", constraints=["roles as columns", "vision", "fallback"])
    result = send(client, "Compare", forge_context=board, brief_request=request).json()
    bullets, table = result["brief_draft"]["sections"][0]["blocks"]
    assert len(bullets["items"]) == 2 and table["columns"] == ["SUPPORT", "TOP"]
    assert table["row_labels"] == ["Vision", "Fallback triggers"]
    assert "Nocturne" not in str(result)
    grouped = send(client, "Checklist and paragraph per role for Top and Jungle.", forge_context=board).json()
    assert [b["label"] for b in grouped["brief_draft"]["sections"][0]["blocks"]] == ["TOP", "JUNGLE"]
    wire.reply = '{"focus":"safety","title":"STAFF_MARKER_FAKE"}'
    answer = send(client, "Brief for Bot only, exclude Jungle", mode="byok", provider="openai", forge_context=board,
                  brief_request=dict(template="custom", audience="PLAYER_SAFE", format_hint="card",
                                     exact_line_count=3, role_ids=["BOTTOM"])).json()
    assert answer["fallback_code"] == "BRIEF_UNVERIFIED" and answer["mode_used"] == "deterministic"
    assert "STAFF_MARKER" not in str(answer) and "Nocturne" not in str(wire.calls[-1][2])
    assert "Jinx" in str(answer["brief_draft"])
    for invalid in (dict(template="default_tactical"), dict(audience="STAFF_DRAFT"),
                    dict(role_ids=["SUPPORT"]), dict(exact_line_count=5)):
        assert send(client, C3, brief_request=invalid).json()["fallback_code"] == "UNSUPPORTED_FORMAT"
    assert send(client, "Top", brief_request=dict(audience="PUBLIC")).status_code == 422
    assert send(client, "Card for Bot, audience: players", brief_request=dict(
        audience="STAFF_DRAFT")).json()["fallback_code"] == "UNSUPPORTED_FORMAT"
    assert send(client, C2, forge_context=dict(board, evaluation_id="0" * 64)).status_code == 409


def test_preview_replacement_and_plan_change(local, monkeypatch):
    client, _ = local
    older = ask(client, None, C3)
    assert project(client, older, "issue").status_code == 200
    fresh = ask(client, None, "Player-safe card for Support")
    assert project(client, older, "check").status_code == 409
    assert project(client, fresh, "issue").status_code == 200
    assert project(client, fresh, "discard").status_code == 200
    assert project(client, fresh, "check").status_code == 409
    state = _complete_draft_and_activate(client, _workspace(client))
    assert project(client, ask(client, state, C3), "issue").status_code == 409
    route = f"/v1/workspaces/{state['workspace_id']}/maps/1/brief/issue"
    state = post(client, route, command(state))
    result = ask(client, state, C3)
    assert project(client, result, "issue").status_code == 200
    instance = client.app.state.copilot
    before = instance._state(LOCAL_PRINCIPAL, state["workspace_id"])
    before["plan"]["plan_version"] += 1
    monkeypatch.setattr(instance, "_state", lambda *args: before)
    assert project(client, result, "check").status_code == 409


def test_stale_after_inference_and_expiry(local, monkeypatch):
    client, wire = local
    state = _workspace(client)
    app = client.app.state.copilot
    read = app._state

    def read_after_call(*args):
        raw = read(*args)
        if raw and wire.calls:
            raw["state_version"] += 1
        return raw

    monkeypatch.setattr(app, "_state", read_after_call)
    wire.reply = '{"focus":"tempo"}'
    assert send(client, C3, state, mode="byok", provider="gemini").status_code == 409
    preview = ask(client, None, C3)
    assert project(client, preview, "issue").status_code == 200
    monkeypatch.setattr("rift_oracle.brief_service.monotonic", lambda: float("inf"))
    assert project(client, preview, "check").status_code == 409
