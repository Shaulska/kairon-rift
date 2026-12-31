"""Read-only research, masked next-action distributions and blind rehearsal boundaries."""
from copy import deepcopy
import re
from types import SimpleNamespace

import pytest

from rift_oracle import domain, draft_range, fixture, h06_cases
from tests.backend.test_connected_workflow import create, post

COMPARE = "/v1/research/draft-range/compare"
PACKETS = "/v1/research/h06/packets"
VALIDATE = "/v1/research/h06/validate-export"
ARM = re.compile(r"baseline|kairon|assignment|blind_key|_prompts|unblind|latency_ms_observed", re.I)


def prefix(length=0, first="BLUE", **extra):
    sides = {"B": first, "R": "RED" if first == "BLUE" else "BLUE"}
    kinds = ["BAN"] * 6 + ["PICK"] * 6 + ["BAN"] * 4 + ["PICK"] * 4
    order = "BRBRBR" "BRRBBR" "RBRB" "RBBR"
    actions = [{"side": sides[order[i]], "kind": kinds[i], "champion_id": f"C{i+1:02}"} for i in range(length)]
    return dict({"mode": "PREFIX", "patch_id": "fixture-1", "ruleset": "FEARLESS",
                 "blue_team_id": "team-aurora", "red_team_id": "team-ember", "first_pick_side": first,
                 "prior_map_champions": ["C64"], "actions": actions, "top_k": 5}, **extra)


def review(packets):
    cases = []
    for p in packets:
        score = {"dimensions": dict.fromkeys(p["rubric"]["dimensions"], 2),
                 "guardrails": dict.fromkeys(p["rubric"]["guardrail_counters"], 0)}
        cases.append({
            "case_id": p["case_id"], "case_cutoff": p["admissible_cutoff"], "packet_sha256": p["packet_sha256"],
            "Option A": score, "Option B": deepcopy(score), "paired_outcome": "EQUIVALENT",
            "preferred_option": None, "rationale": "Both choices preserve coach authority.",
            "effort_metrics": {"search_steps": 0, "latency_ms": 12, "episode_location_verified": False},
        })
    return {"study_mode": "AI_SIMULATED_H06_DRY_RUN", "human_coach_validation": "NOT_RUN",
            "protocol_version": packets[0]["protocol_version"], "reviewer_role": "ANALYST", "cases": cases}


def invalid(client, path, body, field=None):
    response = client.post(path, json=body)
    assert response.status_code == 422, response.text
    err = response.json()["error"]
    assert err["code"] == "INVALID_SCHEMA"
    if field:
        assert field in err["message"]
    if path == VALIDATE:
        assert not ARM.search(response.text)


def test_unresolved_side_never_scored(client, monkeypatch):
    service = client.app.state.draft_range
    state = domain.new_state("ws-unknown", "rehearsal-first-selection-unknown-side")
    monkeypatch.setattr(service, "score_legal_pool", lambda *a, **k: pytest.fail("side was coerced"))
    for unknown in ("UNKNOWN", None, "OTHER"):
        monkeypatch.setattr(fixture.MapSelection, "side_for", lambda *a: unknown)
        view = service.evaluate_workspace(state)
        assert view["status"] == "PRIORITY_UNRESOLVED" and view["candidates"] == []
        assert view["other_mass"] is view["probability_sum"] is None
        assert any("side unresolved" in note for note in view["limitations"])


@pytest.mark.parametrize("first", ["BLUE", "RED"])
def test_twenty_step_mirror_and_mask(client, first):
    for count in range(20):
        body = prefix(count, first)
        view = post(client, COMPARE, body)
        assert view["status"] == "ACTIVE_TURN" and view["turn"] == count + 1
        step = prefix(count + 1, first)["actions"][-1]
        assert (view["acting_side"], view["action_kind"]) == (step["side"], step["kind"])
        assert view["acting_team_id"] == body[step["side"].lower() + "_team_id"]
        assert view["legal_pool_size"] == 63 - count == view["other_count"] + len(view["candidates"])
        spent = {"C64", *(a["champion_id"] for a in body["actions"])}
        assert all(c["champion_id"] not in spent for c in view["candidates"])
        for model in ("m02", "b0"):
            assert view[model + "_probability_sum"] == pytest.approx(1, abs=1e-9)
            total = sum(c[model + "_probability"] for c in view["candidates"]) + view[model + "_other_mass"]
            assert total == pytest.approx(1, abs=1e-9)
    assert post(client, COMPARE, prefix(20, first))["status"] == "DRAFT_COMPLETE"


def test_parity_and_unavailable(client, monkeypatch):
    service = client.app.state.draft_range
    # Read the global action counts independently, without the feature builder.
    with client.app.state.scouting._connection() as conn:
        counts = dict(conn.execute("""
            SELECT champion_name, count(*) FROM draft_actions
            WHERE released_at < '2026-11-29T11:59:59.000000Z' AND action_type='ban' GROUP BY champion_name
        """))
    legal = ["C03", "C04", "C07", "C12", "C13", "C21", "C38"]
    prior = sorted({c["champion_id"] for c in fixture.SERIES_CHAMPIONS} - set(legal))
    body = prefix(prior_map_champions=prior, top_k=10)
    view = post(client, COMPARE, body)
    assert view == post(client, COMPARE, body)
    assert view["baseline_alpha"] == 50 and view["baseline_status"] == "AVAILABLE"
    assert view["serving_admission"] == "MODEL_NOT_ADMITTED" and view["gate_summary"] == "G4 failed on bans · G8 open"
    assert view["other_count"] == 0 and view["b0_other_mass"] == 0 and len(view["candidates"]) == len(legal)
    ranks = sorted(legal, key=lambda c: (-counts.get(c, 0), c))
    for c in view["candidates"]:
        cid = c["champion_id"]
        expected = (counts.get(cid, 0) + 50 / len(legal)) / (50 + sum(counts.get(x, 0) for x in legal))
        assert c["b0_probability"] == pytest.approx(expected, abs=1e-14)
        assert c["b0_rank"] == ranks.index(cid) + 1 == c["rank_shift"] + c["rank"]
        assert c["delta_vs_b0"] == pytest.approx(c["m02_probability"] - expected)
    assert post(client, COMPARE, dict(body, top_k=1))["context_sha256"] == view["context_sha256"]
    query = service._query_embargoed_counts_and_priors

    def missing(**kwargs):
        data = query(**kwargs)
        del data["global_counts"]
        return data

    monkeypatch.setattr(service, "_query_embargoed_counts_and_priors", missing)
    unavailable = post(client, COMPARE, body)
    assert unavailable["baseline_status"] == "UNAVAILABLE"
    assert unavailable["b0_probability_sum"] is unavailable["b0_other_mass"] is None
    assert unavailable["candidates"] and all(c["b0_probability"] is c["delta_vs_b0"] is c["rank_shift"] is
                                             c["b0_rank"] is None for c in unavailable["candidates"])


def test_invalid_prefix_and_terminal_states(client, monkeypatch):
    for change in [dict(first_pick_side="UNKNOWN"), dict(top_k=True), dict(top_k=0), dict(top_k=11),
                   dict(blue_team_id="team-ember"), dict(prior_map_champions=["C01"]),
                   dict(prior_map_champions=["C02", "C02"]), dict(ruleset="STANDARD"),
                   dict(patch_id="fixture-99"), dict(patch_id="27.01suffix"), dict(workspace_id="other")]:
        invalid(client, COMPARE, prefix(1, **change))
    missing = prefix()
    del missing["first_pick_side"]
    invalid(client, COMPARE, missing, "first_pick_side")
    for change in (dict(side="RED"), dict(kind="PICK"), dict(champion_id="C02"), dict(champion_id="Alien")):
        body = prefix(2)
        body["actions"][0].update(change)
        invalid(client, COMPARE, body)
    empty = post(client, COMPARE, prefix(prior_map_champions=[c["champion_id"] for c in fixture.SERIES_CHAMPIONS]))
    assert empty["status"] == "EMPTY_LEGAL_POOL" and not empty["candidates"] and empty["m02_other_mass"] is None
    monkeypatch.setattr(draft_range, "read_catalog", lambda *a, **kw: SimpleNamespace(
        champions=[SimpleNamespace(id="Vi", name="Vi", image_url=None)], version="16.24.1", status="stale"))
    body = prefix(patch_id="27.01", ruleset="STANDARD", prior_map_champions=[])
    outside = post(client, COMPARE, body)
    assert outside["status"] == "REGIME_WITHHELD" and not outside["candidates"]
    assert any("OUT_OF_DOMAIN" in note for note in outside["limitations"])
    monkeypatch.setattr(client.app.state.draft_range, "active_reset_patch", lambda: "27.01")
    for patch in ("27.01", "fixture-1"):
        view = post(client, COMPARE, dict(body, patch_id=patch))
        assert view["status"] == "REGIME_WITHHELD" and not view["candidates"]
        assert view["b0_probability_sum"] is view["m02_probability_sum"] is None
    assert post(client, COMPARE, dict(body, patch_id="26.17"))["status"] == "ACTIVE_TURN"


def test_connected_snapshot_and_stale(client):
    state = create(client)
    wid = state["workspace_id"]
    body = dict(mode="WORKSPACE", workspace_id=wid, top_k=5, expected_context_hash=state["context_ref"]["context_hash"])
    result = post(client, COMPARE, body)
    original = client.get(f"/v1/workspaces/{wid}/draft-range").json()
    assert result["context_sha256"] == original["context_hash"] and result["basis"] == "WORKSPACE_SNAPSHOT"
    assert [c["m02_probability"] for c in result["candidates"]] == [c["probability"] for c in original["candidates"]]
    assert client.post(COMPARE, json=dict(body, expected_context_hash=domain.digest("old"))).status_code == 409
    assert client.post(COMPARE, json=dict(body, workspace_id="absent")).status_code == 404
    assert client.get(f"/v1/workspaces/{wid}/snapshot").json() == state


def test_opaque_packets_and_validation(client, monkeypatch):
    for name in ("build_h06_packets", "_deterministic_option_assignment", "validate_and_unblind_scores"):
        monkeypatch.setattr(h06_cases, name, lambda *a: pytest.fail("live harness or unblinding called"))
    response = client.get(PACKETS)
    assert response.status_code == 200 and not ARM.search(response.text)
    data = response.json()
    assert data == client.get(PACKETS).json()
    assert [p["case_id"] for p in data["packets"]] == list(h06_cases.FROZEN_CASE_IDS)
    for packet in data["packets"]:
        assert packet["human_coach_validation"] == "NOT_RUN" and packet["study_mode"] == h06_cases.H06_STUDY_MODE
        assert packet["packet_sha256"] == domain.digest({k: v for k, v in packet.items() if k != "packet_sha256"})
        assert packet["option_a"].keys() == packet["option_b"].keys() == {"choice", "evidence", "limitation"}
    sheet = review(data["packets"])
    sheet["cases"][0].update(preferred_option="Option B", paired_outcome="MATERIAL_IMPROVEMENT")
    result = post(client, VALIDATE, sheet)
    assert result["valid"] and result["evaluated_cases"] == 4 and result["normalized_submission"] == sheet
    assert result["submission_sha256"] == domain.digest(sheet) and not ARM.search(str(result))
    minimal = {k: v for k, v in sheet.items() if k not in ("study_mode", "human_coach_validation")}
    assert post(client, VALIDATE, minimal) == result
    for change in [dict(human_coach_validation="COMPLETE"), dict(protocol_version="x"), dict(reviewer_role=""), dict(cases=sheet["cases"][:-1]),
                   dict(cases=sheet["cases"] * 2), dict(assignments={})]:
        invalid(client, VALIDATE, dict(sheet, **change))
    for change in [dict(case_id="H06-C2"), dict(case_id="extra"), dict(packet_sha256=domain.digest("other")),
                   dict(case_cutoff="later"), dict(preferred_option=None), dict(paired_outcome="MATERIAL_REGRESSION"),
                   dict(paired_outcome="EQUIVALENT"), dict(rationale=" "), dict(rationale="baseline_prompts.json")]:
        bad = deepcopy(sheet)
        bad["cases"][0].update(change)
        invalid(client, VALIDATE, bad)
    for key, value in (("dimensions", True), ("dimensions", 3), ("guardrails", -1), ("guardrails", 1.0)):
        bad = deepcopy(sheet)
        fields = bad["cases"][1]["Option B"][key]
        field = next(iter(fields))
        fields[field] = value
        invalid(client, VALIDATE, bad, field)
        del fields[field]
        invalid(client, VALIDATE, bad, field)


def test_effort_types(client):
    for field, values in {"search_steps": [-1, True, 1.0, "1"], "latency_ms": [-1, 1.5, False, "0"],
                          "episode_location_verified": ["unknown", 1, 0, None]}.items():
        for value in values:
            sheet = review(h06_cases.rehearsal_packets()["packets"])
            sheet["cases"][2]["effort_metrics"][field] = value
            for validator in (h06_cases.validate_blind_review_submission, h06_cases.score_blind_review):
                with pytest.raises(ValueError, match=field):
                    validator(sheet)
            key = {"assignments": {cid: h06_cases._deterministic_option_assignment(cid)
                                   for cid in h06_cases.FROZEN_CASE_IDS}}
            with pytest.raises(ValueError, match=field):
                h06_cases.validate_and_unblind_scores(sheet, key)
            invalid(client, VALIDATE, sheet, field)


def test_late_receipt_withholds_both_distributions_evidence(client):
    service = client.app.state.draft_range
    # Set up a fictional archive received after the frozen fixture cutoff.
    with client.app.state.scouting._connection() as db:
        db.execute("PRAGMA query_only = OFF")
        for table in ("role_picks", "draft_actions"):
            db.execute(f"UPDATE {table} SET source_received_at='2026-12-01T00:00:00.000000Z'")
        db.commit()
        db.execute("PRAGMA query_only = ON")
        before = db.total_changes
    result = post(client, COMPARE, prefix())
    assert result["baseline_status"] == "UNAVAILABLE"
    assert all(c["m02_probability"] == pytest.approx(1 / 63) for c in result["candidates"])
    assert not service.query_priors(draft_range.parse_utc("2026-11-30T11:59:59Z"))["champion"]
    assert service.query_priors(draft_range.parse_utc("2026-12-01T00:00:00Z"))["champion"]
    with client.app.state.scouting._connection() as db:
        assert db.total_changes == before
