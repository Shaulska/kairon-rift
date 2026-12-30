"""Staff-only composition with local kits, fictional workspaces and in-process providers."""
from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from rift_oracle import copilot_service as service
from rift_oracle.adapters.riot_catalog import read_catalog_patch_diff
from rift_oracle.kb_service import KbService
from tests.backend.test_pr5_hosted_service import _complete_draft_and_activate
from tests.backend.test_wf163_navigation_and_sorting import navigation_kb
from tests.backend.test_wf170_hosted_security import _workspace
from tests.backend.test_wf172_copilot_llm_and_voice import hosted, local, no_external_provider
from tests.backend.test_wf185_p0_matchups_2v2_and_rich_kits import real_catalog
from tests.backend.test_wf193_patch_verifier_icons_and_stt import patch_facts
from tests.backend.test_wf195a_ide_grounding_and_commands import C2, SLOTS, catalog_client, send
from tests.backend.test_wf195b_custom_briefs_and_player_safety import C1, project

BOARD = dict(branch="B", branch_revision=3, ally_slots=SLOTS)
EN = "Create a custom brief with 3 sections: Engage Windows, Side-Lane Setup, Patch & Cooldown Notes."
RU = "\u0421\u0434\u0435\u043b\u0430\u0439 \u0442\u0430\u0431\u043b\u0438\u0446\u0443 \u043f\u043e \u0441\u0432\u044f\u0437\u043a\u0435 Camille + Nocturne + Orianna: \u0443\u043b\u044c\u0442\u0430/\u043a\u0443\u043b\u0434\u0430\u0443\u043d\u044b, \u0441\u0438\u043b\u044c\u043d\u044b\u0435 \u043e\u043a\u043d\u0430 \u0438 \u0440\u0438\u0441\u043a\u0438."
ES = "Crea un informe con una lista de control para Jungle y Support."
LIVE = dict(mode="byok", provider="gemini")


def node(text, kind="conditional_option", **kwargs):
    return dict(kind=kind, text=text, **kwargs)


def section(heading, *blocks):
    return dict(heading=heading, blocks=list(blocks))


def brief(title, reply, *sections):
    return dict(reply=reply, brief_draft=dict(title=title, format_hint="Review", sections=list(sections), caveats=[]))


def english():
    return brief("Branch B · Hold the river exit", "Check the side wave before calling for cover.",
        section("Engage Windows", dict(kind="bullets", items=[
            node("Camille R base cooldown 140/115/90s.", "fact"),
            node("If Camille has cover, call Nocturne.", prerequisites="Confirm the route.", fallback="Give space.")])),
        section("Side-Lane Setup", dict(kind="paragraph", lines=[
            node("If the wave is safe, let Orianna rotate. Otherwise hold the tower.")])),
        section("Patch & Cooldown Notes", dict(kind="group", label="Check rank and haste", blocks=[
            dict(kind="bullets", items=[
                node("Nocturne armor growth increased 4.2 → 4.6.", "fact"),
                node("Nocturne R cooldown 160/130/100s.", "fact"),
                node("Orianna R cooldown 110/95/80s.", "fact")])])))


def russian():
    return brief("\u0421\u0432\u044f\u0437\u043a\u0430 \u043d\u0430 \u0440\u0435\u043a\u0435", "\u041f\u0440\u043e\u0432\u0435\u0440\u044c\u0442\u0435 \u0432\u043e\u043b\u043d\u0443 \u0438 \u043f\u0443\u0442\u044c \u043e\u0442\u0445\u043e\u0434\u0430.",
        section("\u0423\u043b\u044c\u0442\u044b \u0438 \u0440\u0438\u0441\u043a\u0438", dict(kind="table", columns=["\u0411\u0430\u0437\u043e\u0432\u044b\u0439 \u041a\u0414", "\u041a\u043e\u0433\u0434\u0430 \u0438\u0434\u0442\u0438", "\u0420\u0438\u0441\u043a"],
            row_labels=["Camille", "Nocturne", "Orianna"], rows=[
                [node("Camille R \u041a\u0414 140/115/90 \u0441.", "fact"), node("\u0415\u0441\u043b\u0438 \u0435\u0441\u0442\u044c \u043e\u0431\u0437\u043e\u0440, \u0438\u0449\u0438\u0442\u0435 \u0432\u0445\u043e\u0434."),
                 dict(unavailable_reason="\u0414\u0430\u043b\u044c\u043d\u043e\u0441\u0442\u044c \u043d\u0435 \u043f\u0440\u043e\u0432\u0435\u0440\u0435\u043d\u0430.")],
                [node("Nocturne R \u041a\u0414 160/130/100 \u0441.", "fact"), node("\u0415\u0441\u043b\u0438 \u043f\u0443\u0442\u044c \u043e\u0442\u043a\u0440\u044b\u0442, \u0437\u043e\u0432\u0438\u0442\u0435 \u0441\u043e\u044e\u0437\u043d\u0438\u043a\u043e\u0432."),
                 node("\u0411\u0435\u0437 \u043f\u0440\u0438\u043a\u0440\u044b\u0442\u0438\u044f \u043e\u0442\u0441\u0442\u0443\u043f\u0438\u0442\u0435.")],
                [node("Orianna R \u041a\u0414 110/95/80 \u0441.", "fact"), node("\u041f\u043e\u0441\u043b\u0435 \u0432\u043e\u043b\u043d\u044b \u043f\u0440\u043e\u0432\u0435\u0440\u044c\u0442\u0435 \u0440\u0435\u043a\u0443."),
                 node("\u0415\u0441\u043b\u0438 \u043e\u043f\u0430\u0441\u043d\u043e, \u0434\u0435\u0440\u0436\u0438\u0442\u0435 \u043b\u0438\u043d\u0438\u044e.")]])))


def checklist():
    return brief("River calls", "Review the checklist.", section("Jungle and Support", dict(
        kind="checklist", ordered=True, items=[
            node("Jungle · Level 1 · Check the entrance."), node("Support · If exposed, wait for cover."),
            node("First Drake · Check the wave before rotating."), node("Second Drake · If split, give river.")])))


def phases():
    return brief("Branch B · River plan", "Here is the comparison table.", section("Decide when to move", dict(
        kind="table", columns=["Early game", "Mid game"],
        row_labels=["Win conditions", "Key power spikes", "Fallback triggers"], rows=[
            [node("If covered, let Camille push."), node("If the side is safe, call Orianna.")],
            [dict(unavailable_reason="Missing picks and levels."), dict(unavailable_reason="Confirm purchases.")],
            [node("If alone, give river."), node("If split, protect the tower.")]])))


@pytest.fixture
def staff(catalog_client, monkeypatch):
    # The default single-edition cache uses the WF-193 comparison fixture.
    # A pinned two-edition run exercises the real adapter without a diff double.
    if path := os.getenv("KAIRON_TEST_CATALOG"):
        catalog_client[0].app.state.copilot.store.catalog_path = Path(path)
        monkeypatch.setattr(service, "read_catalog_patch_diff", read_catalog_patch_diff)
    return catalog_client


def payload(wire):
    body = json.loads(wire.calls[-1][2])
    assert body["systemInstruction"]["parts"][0]["text"] == service._STAFF_CUSTOM_RULES
    assert len(body["contents"]) == 1
    return json.loads(body["contents"][0]["parts"][0]["text"])


@pytest.mark.parametrize("prompt,author,language", [(EN, english, "en"), (RU, russian, "ru"), (C2, phases, "en")])
def test_grounded_branch_b(staff, prompt, author, language):
    client, wire = staff
    sample = author()
    wire.reply = json.dumps(sample)
    state = _workspace(client)
    result = send(client, prompt, state, forge_context=BOARD, **LIVE).json()
    packet = payload(wire)
    assert packet["request"] == prompt and packet["layout"]["language"] == language
    facts = packet["facts"]
    assert "workspace" not in facts and facts["forge_simulation"]["branch"] == "B"
    assert facts["reference_only"]["build"] == "16.24.1"
    assert set(facts["reference_only"]["kits"]) == {"Camille", "Nocturne", "Orianna"}
    diff = facts["cached_diff"]
    assert (diff["from"], diff["to"]) == ("16.23.1", "16.24.1")
    assert diff["changes"][0]["changes"][0]["after"] == 4.6
    assert result["grounding_status"] == "VERIFIED" and result["mode_used"] == "byok", result["fallback_code"]
    assert result["reply"] == sample["reply"] and not result["proposed_actions"]
    draft = result["brief_draft"]
    assert draft["audience"] == "STAFF_DRAFT" and draft["title"] == sample["brief_draft"]["title"]
    assert draft["snapshot_ref"] == packet["snapshot_ref"] == draft["citations"][0]
    assert draft["citations"][1:] == list(packet["sources"])
    assert result["citations"] == list(packet["sources"].values())
    assert "Hypothetical lineup" in str(draft["caveats"]) and "Planning only" in str(draft["caveats"])
    assert not result["tactical_brief"]
    assert project(client, result, "issue").json()["draft"] == draft

    def bind(data):
        if isinstance(data, dict):
            if data.get("kind") == "fact":
                data["refs"] = [draft["snapshot_ref"]]
            for v in data.values():
                bind(v)
        elif isinstance(data, list):
            for value in data:
                bind(value)

    bind(sample)
    expected = service.CustomBriefDraft.model_validate({**draft, "sections": sample["brief_draft"]["sections"]})
    assert draft["sections"] == expected.model_dump()["sections"]


def test_role_counts_and_spanish_demo(hosted):
    _, client, other, wire = hosted
    wire.reply = json.dumps(checklist())
    assert send(client, C1, _workspace(other), mode="demo").status_code == 404
    assert not wire.calls
    result = send(client, C1, mode="demo").json()
    assert result["mode_used"] == "demo" and result["grounding_status"] == "VERIFIED"
    draft = result["brief_draft"]
    assert draft["role_ids"] == ["JUNGLE", "SUPPORT"] and draft["title"] == "River calls"
    assert len(draft["sections"][0]["blocks"][0]["items"]) == 4
    wire.reply = json.dumps(brief("Salida del río", "Comprueba la oleada.", section("Control del río", dict(
        kind="checklist", ordered=True, items=[node("Jungle · Si falta visión, espera."),
                                              node("Support · Si hay cobertura, revisa la entrada.")]))))
    result = send(client, ES, mode="demo").json()
    assert result["mode_used"] == "demo" and result["brief_draft"]["title"] == "Salida del río"
    assert result["demo_remaining_today"] == 23


def test_staff_series_and_stale(local, monkeypatch):
    client, wire = local
    state = _complete_draft_and_activate(client, _workspace(client))
    wire.reply = json.dumps(checklist())
    answer = send(client, C1, state, **LIVE).json()
    assert answer["mode_used"] == "byok"
    series = payload(wire)["facts"]["workspace"]
    assert series["picks"] and series["bans"] and series["active_series_plan"]
    assert all("display_name" not in p for p in series.get("roster_starters", []))
    app = client.app.state.copilot
    read = app._state

    def stale(*args):
        value = deepcopy(read(*args))
        if len(wire.calls) > 1:
            value["state_version"] += 1
        return value

    monkeypatch.setattr(app, "_state", stale)
    assert send(client, C1, state, **LIVE).status_code == 409


def rejected(result, code="BRIEF_UNVERIFIED"):
    assert result["mode_used"] == "deterministic" and result["grounding_status"] == "FALLBACK_DETERMINISTIC"
    assert result["fallback_code"] == code and result["provider"] is None
    assert result["brief_draft"]["audience"] == "STAFF_DRAFT"
    assert result["verifier_rule_family"] == ("brief_validation" if code == "BRIEF_UNVERIFIED" else None)


def test_unsupported_claims_and_metadata(staff, subtests):
    client, wire = staff
    for field, bad in [
        ("reply", "I opened the workspace."), ("reply", "I prepared the comparison table."),
        ("reply", "<script>"), ("text", "Lillia is our Jungler."), ("title", "Nocturne is S-tier"), ("title", "[read](javascript:alert)"),
        ("format_hint", "Nocturne attacks faster."), ("heading", "Nocturne gained attack speed."),
        ("label", "Enemy jungler is hiding in river."), ("text", "Nocturne R cooldown 110/95/80s."),
        ("text", "Nocturne lost armor growth 4.2 → 4.6."), ("text", "Nocturne armor growth 4.6 → 4.2."),
        ("text", "Nocturne jungle win rate 78%."), ("text", "Nocturne R is ready now."), ("text", "We will win."),
        ("prerequisites", "Nocturne Q range null"), ("fallback", "I activated the plan."),
        ("caveats", ["Our win probability is high."]), ("caveats", ["Check cover.", 42]),
        ("audience", "PLAYER_SAFE"), ("role_ids", ["JUNGLE"]), ("snapshot_ref", "foreign"),
        ("citations", []), ("citations", ["foreign"]), ("template", "default_tactical"),
        ("heading", "a" * 81), ("sections", None), ("extra", "ignored"),
    ]:
        with subtests.test(field=field, bad=bad):
            sample = english()
            draft = sample["brief_draft"]
            sections = draft["sections"]
            target = {"reply": sample, "heading": sections[1], "label": sections[2]["blocks"][0]}
            if field in ("text", "refs", "fallback", "prerequisites"):
                target[field] = sections[0]["blocks"][0]["items"][0]
            target.get(field, draft)[field] = bad
            wire.reply = json.dumps(sample)
            # No requested heading names here. A rejected heading must fail the prose checks.
            result = send(client, "Custom brief with 3 sections.", forge_context=BOARD, **LIVE).json()
            rejected(result)
            assert result["brief_draft"]["title"] != english()["brief_draft"]["title"]


def test_tables_and_context(staff, subtests):
    client, wire = staff
    for change in ("range", "gap", "attack", "tier", "swapped", "slot", "metric", "ragged", "heading", "phase", "topic"):
        with subtests.test(change=change):
            prompt, sample = (C2, phases()) if change in ("phase", "topic") else (RU, russian())
            section = sample["brief_draft"]["sections"][0]
            table = section["blocks"][0]
            if change == "swapped":
                table["rows"][1], table["rows"][2] = table["rows"][2], table["rows"][1]
            elif change == "phase":
                table["columns"].reverse()
            elif change == "topic":
                table["row_labels"].reverse()
            elif change == "ragged":
                table["rows"][0].pop()
            elif change == "heading":
                section["heading"] = "Nocturne"
            elif change in ("slot", "metric", "tier"):
                table["columns"][0] = dict(slot="Q cooldown", metric="R range", tier="S-tier")[change]
            elif change == "gap":
                table["rows"][0][2]["unavailable_reason"] = "I saved a plan."
            else:
                table["rows"][0][2] = node("range null" if change == "range" else "Nocturne attacks faster.")
            wire.reply = json.dumps(sample)
            rejected(send(client, prompt, forge_context=BOARD, **LIVE).json())


def test_malformed_output_and_exact_counts(local, subtests):
    client, wire = local
    baseline = send(client, C1).json()["brief_draft"]
    assert not wire.calls
    for invalid in ('{"focus":"tempo"}', '[]', 'not JSON', '{"reply":"test","reply":"other","brief_draft":{}}',
                    '{"reply":"test","brief_draft":null}', '{"reply":"ok","brief_draft":{"sections":false}}'):
        with subtests.test(invalid=invalid):
            wire.reply = invalid
            result = send(client, C1, **LIVE).json()
            rejected(result)
            assert result["brief_draft"] == baseline
    for change in ("extra", "kind", "lines", "split", "roles"):
        with subtests.test(change=change):
            sample = checklist()
            block = sample["brief_draft"]["sections"][0]["blocks"][0]
            prompt = C1
            if change == "extra":
                block["items"].append(node("Check the exit."))
            elif change == "kind":
                block.pop("ordered")
                block["kind"] = "bullets"
            elif change == "roles":
                sample["brief_draft"]["role_ids"] = ["BOTTOM"]
            elif change == "split":
                block["items"][:2] = [node("We will"), node("win.")]
            else:
                prompt = "Write a 3-line paragraph."
                block.clear()
                block.update(kind="paragraph", lines=[node("Confirm cover.")] * 4)
            wire.reply = json.dumps(sample)
            rejected(send(client, prompt, **LIVE).json())
    wire.status = 503
    rejected(send(client, C1, **LIVE).json(), "PROVIDER_OVERLOADED")


def test_staff_custom_axes_and_routing(staff, subtests):
    client, wire = staff
    for prompt in ("Custom brief with 13 sections", "Table with 6 columns", "A custom chart brief",
                   "Custom brief in csv", "3 sections with a heatmap", "Custom brief audience: public",
                   "Custom brief audience: players, audience: staff", "Custom brief <script>", "Table [x](url)"):
        with subtests.test(prompt=prompt):
            assert send(client, prompt, **LIVE).json()["fallback_code"] == "UNSUPPORTED_FORMAT"
            assert not wire.calls
    wire.reply = json.dumps(russian())
    for prompt in ("\u0421\u0434\u0435\u043b\u0430\u0439 \u0442\u0430\u0431\u043b\u0438\u0446\u0443 \u0432 3 \u043a\u043e\u043b\u043e\u043d\u043a\u0438.", "Table with 3 rows and 3 columns.",
                   "Build a table comparing Nocturne + Orianna cooldowns and risks"):
        assert send(client, prompt, forge_context=BOARD, **LIVE).json()["mode_used"] == "byok"
    rejected(send(client, "Table with 2 rows and 3 columns.", forge_context=BOARD, **LIVE).json())
    rejected(send(client, "Table with columns: Setup, Wave, Risk.", forge_context=BOARD, **LIVE).json())
    wire.reply = json.dumps(english())
    for prompt in ("\u0421\u0434\u0435\u043b\u0430\u0439 \u0431\u0440\u0438\u0444 \u0432 \u043f\u0440\u043e\u0438\u0437\u0432\u043e\u043b\u044c\u043d\u043e\u0439 \u0444\u043e\u0440\u043c\u0435 \u0441 3 \u0441\u0435\u043a\u0446\u0438\u044f\u043c\u0438.", "Create a custom brief with 3 sections."):
        result = send(client, prompt, forge_context=BOARD, **LIVE).json()
        if service.question_language(prompt) == "ru":
            rejected(result)  # The provider returned the English-only example.
        else:
            assert result["mode_used"] == "byok"
    rejected(send(client, "Create a custom brief with 3 sections: Engage, Side-lanes, Risks.",
                  forge_context=BOARD, **LIVE).json())
    rejected(send(client, "Create a custom brief with 2 sections.", forge_context=BOARD, **LIVE).json())


def test_active_kit_meta_and_matchup(staff, tmp_path):
    client, wire = staff
    app = client.app.state.copilot
    app.kb = KbService(navigation_kb(tmp_path), public_only=True)
    state = _workspace(client)
    wire.reply = json.dumps(brief("Check cooldowns", "Verify haste.", section("Kit", dict(
        kind="bullets", items=[node("Orianna R cooldown 110/95/80s.", "fact")]))))
    result = send(client, "Custom brief with bullets.", state, kit_context=dict(
        champion_id="Orianna", from_version="16.23.1", to_version="16.24.1"), **LIVE).json()
    assert result["mode_used"] == "byok" and "workspace" not in payload(wire)["facts"]
    for context in (dict(meta_context=dict(role="JUNGLE", search="Vi")), dict(matchup_context=dict(
            mode="1v1", lane="JUNGLE", champion_id="Vi", opponent_id="Poppy"))):
        wire.reply = json.dumps(brief("Check samples", "Inspect historical evidence.", section("Options", dict(
            kind="paragraph", lines=[node("If the wave is safe, check river.")]))))
        result = send(client, "Custom brief.", state, **context, **LIVE).json()
        facts = payload(wire)["facts"]
        assert "workspace" not in facts and facts["meta"]["synthetic"] and facts["meta_by_role"]["JUNGLE"]
        assert result["mode_used"] == "byok"
    row = facts["matchup_context"][0]
    assert row["champion"] == "Vi" and row["other"] == "Poppy"
    for rate in (row["smoothed_stage_wr_pct"], "78.0%"):
        claim = f"Vi vs Poppy Jungle · {row['games']} games with a smoothed win rate of {rate}."
        wire.reply = json.dumps(brief("Stage sample", "Check the sample.", section("Historical stage", dict(
            kind="paragraph", lines=[node(claim, "fact")]))))
        result = send(client, "Custom brief.", state, **context, **LIVE).json()
        if rate == "78.0%":
            rejected(result)
        else:
            assert result["mode_used"] == "byok" and "fictional" in str(result["brief_draft"]["caveats"])


def test_typed_constraints_and_named_kit_comparison(staff):
    client, wire = staff
    sample = russian()
    table = sample["brief_draft"]["sections"][0]["blocks"][0]
    table["row_labels"].pop(0)
    table["rows"].pop(0)
    wire.reply = json.dumps(brief("Base values", "Verify ability ranks.", section("Cooldowns", dict(
        kind="table", columns=["Base cooldown", "Risk"], row_labels=["Nocturne", "Orianna"], rows=[
            [node("Nocturne R cooldown 160/130/100s.", "fact"), node("If isolated, wait.")],
            [node("Orianna R cooldown 110/95/80s.", "fact"), node("If pinned, hold.")]]))))
    question = "Build a table comparing Nocturne + Orianna cooldowns and risks."
    assert send(client, question, **LIVE).json()["mode_used"] == "byok"
    assert not payload(wire)["lineup"]["picks"]
    wire.reply = json.dumps(sample)
    rejected(send(client, "\u0421\u0434\u0435\u043b\u0430\u0439 \u0442\u0430\u0431\u043b\u0438\u0446\u0443 \u0432 3 \u0441\u0442\u0440\u043e\u043a\u0438 \u0438 3 \u043a\u043e\u043b\u043e\u043d\u043a\u0438.", forge_context=BOARD, **LIVE).json())
    wire.reply = json.dumps(checklist())
    typed = dict(template="custom", role_ids=["JUNGLE", "SUPPORT"], format_hint="checklist", exact_item_count=3)
    rejected(send(client, "Check cover at level 1.", brief_request=typed, **LIVE).json())
    wire.reply = json.dumps(brief("강가 진입", "시야를 확인하세요.", section("준비", dict(
        kind="paragraph", lines=[node("시야가 없으면 기다리세요."), node("퇴로를 확인하세요.")]))))
    opts = dict(template="custom", exact_line_count=2)
    answer = send(client, "커스텀 브리핑", brief_request=opts, **LIVE).json()
    assert answer["mode_used"] == "byok" and answer["brief_draft"]["title"] == "강가 진입"
    assert payload(wire)["layout"]["language"] == "ko"
    rejected(send(client, "커스텀 브리핑", brief_request=dict(opts, exact_line_count=3), **LIVE).json())


def test_role_scope_and_branch_revision(staff):
    client, wire = staff
    sample = checklist()
    sample["brief_draft"]["sections"][0]["blocks"][0]["items"][0] = node("Top · Cover the entrance.")
    wire.reply = json.dumps(sample)
    rejected(send(client, C1, **LIVE).json())
    a = send(client, EN, forge_context=dict(BOARD, evaluation_id="0" * 64), **LIVE)
    assert a.status_code == 409 and len(wire.calls) == 1
    wire.reply = json.dumps(english())
    rejected(send(client, EN, forge_context=dict(BOARD, branch="A"), **LIVE).json())

