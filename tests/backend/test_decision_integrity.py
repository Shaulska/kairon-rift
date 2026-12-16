"""Decision integrity regressions: the only difference between B and C is JunA's C08."""
from uuid import uuid4

import pytest

from test_assessment import INTENT
from test_connected_workflow import activate, command, lock, post, seek
from test_execution_consistency import _timing
from test_series_roster import _players, _select, _start


def comparison(client, control="B"):
    snap = _start(client)
    route = f"/v1/workspaces/{snap['workspace_id']}"
    if control != "A":
        players = _players()
        if control == "B":
            players[1]["champion_ids"].append("C08")
        snap = post(client, route + "/lineup", _select(snap, players=players))
    snap = post(client, route + "/assessment", command(snap, operation="ASSESS", intent=INTENT))
    return route, snap


def choose(client, route, snap, branch="primary"):
    return client.post(route + "/assessment", json=command(snap, operation="SELECT", branch_id=branch))


def accept_url(snap):
    return f"/v1/recommendations/{snap['recommendations'][-1]['recommendation_id']}/responses"


def brief(client, route, fmt, **kwargs):
    return post(client, route + "/export", {"scope": "FULL_BRIEF", "format": fmt, **kwargs})["content"].replace("\\_", "_")


@pytest.mark.parametrize("control", ["B", "A", "C"])
def test_hidden_timer_never_grants_permission(client, control):
    route, snap = comparison(client, control)
    selected = choose(client, route, snap)
    if control == "C" and selected.status_code == 422:
        assert client.get(route + "/snapshot").json() == snap
        return
    assert selected.status_code == 200, selected.text
    snap = seek(client, activate(client, selected.json()), 570000)
    option = snap["recommendations"][-1]
    team, observer = [client.get(route + "/monitor?perspective_kind=" + p).json() for p in ("TEAM", "OBSERVER")]
    for data in team, observer:
        assert data["context_hash"] == snap["context_ref"]["context_hash"]
        assert data["active_window"]["window_id"] == snap["timing_window"]["window_id"]
        assert data["active_window"]["plan_version"] == snap["plan"]["plan_version"]
        assert data["as_of_seconds"] == 570
    answers = [_timing(client, route, snap, **kwargs) for kwargs in (
        {"perspective": {"kind": "TEAM", "team_id": "team-aurora"}},
        {"perspective": {"kind": "OBSERVER", "team_id": None}}, {},
    )]
    briefs = [brief(client, route, fmt) for fmt in ("MARKDOWN", "PRINT_HTML")]
    response = client.post(accept_url(snap), json=command(snap, response="ACCEPTED"))
    after = client.get(route + "/snapshot").json()
    assert team["active_window"]["status"] == "UNKNOWN"
    assert team["active_window"]["recommendation_lifecycle"] == "REVOKED"
    assert observer["active_window"]["status"] == "OPEN"
    assert observer["active_window"]["recommendation_lifecycle"] == "SUPERSEDED"
    assert "Inspection only" in answers[1]["sections"]["available_option"]
    for answer in (answers[0], answers[2]):
        citation = next(c for c in answer["citations"] if c["citation_id"] == "cit-timing-window")
        assert citation["immutable_values"]["perspective"] == "TEAM"
        assert citation["immutable_values"]["window_status"] == "UNKNOWN"
        assert citation["immutable_values"]["latest_feasible_start_clock"] is None
        assert_no_hidden_clock(answer)
    assert team["active_window"]["latest_feasible_start_ms"] is None
    assert snap["timing_window"]["latest_start_game_ms"] is None
    observed = (snap["timing_window"]["status"], option["kind"], response.status_code,
                after["recommendations"][-1]["coach_response"], ["OPEN" in b and "REVOKED" in b for b in briefs])
    assert observed == ("UNKNOWN", "CHECK", 422, "PENDING", [False, False]), observed
    assert after == snap
    assert not client.app.state.store.read_state(snap["workspace_id"])["coach_responses"]
    assert all("preparation option is available" not in a["sections"]["available_option"] for a in answers)


def test_c08_coverage_before_selection(client):
    for control, status in (("B", 200), ("C", 422)):
        route, snap = comparison(client, control)
        assert snap["roster"]["status"] == "POOL_FITS"
        response = choose(client, route, snap)
        assert response.status_code == status, response.text[:150]
        if control == "C":
            assert "C08" in response.text
            assert client.get(route + "/snapshot").json() == snap


def test_manual_conflict_is_a_fact_not_an_activation(client):
    route, snap = comparison(client, "C")
    actions = snap["assessment"]["branches"][0]["actions"]
    snap = post(client, route + "/assessment", command(snap, operation="MANUAL_DRAFT"))
    for action in actions:
        draft = snap["draft"]
        snap = post(client, f"/v1/drafts/{draft['draft_id']}/actions", command(
            snap, action=action, expected_draft_version=draft["draft_version"]))
    snap = lock(client, snap)
    assert snap["roster"]["status"] == "POOL_CONFLICT"
    plan = snap["plan"]
    url = f"/v1/plans/{plan['plan_id']}/activate"
    body = command(snap, expected_plan_version=plan["plan_version"], selected_revision=plan["plan_version"],
                   originating_context_hash=plan["originating_context_ref"]["context_hash"])
    assert client.post(url, json=body).status_code == 422
    assert client.get(route + "/snapshot").json() == snap
    replay = post(client, url, {**body, "record_only": True, "idempotency_key": uuid4().hex})
    assert replay["plan"]["activation"] is None
    now = seek(client, replay, 570000)
    assert now["recommendations"][-1]["kind"] == "CHECK"
    assert client.post(accept_url(now), json=command(now, response="ACCEPTED")).status_code == 422
    for fmt in ("MARKDOWN", "PRINT_HTML"):
        content = brief(client, route, fmt)
        assert "POOL_CONFLICT" in content and "C08" in content and "TopB" not in content
    end = seek(client, now, 1201000)
    review = post(client, f"/v1/maps/{end['context']['map_id']}/review", command(end))
    assert review["review"]["accepted_options"] == 0
    assert review["readiness"]["status"] == "POOL_CONFLICT"
    assert client.get(route + "/reviews/" + review["review"]["map_id"]).json() == review


def test_both_alternatives_rechecked_on_substitution(client):
    route, before = comparison(client)
    primary, reserve = before["assessment"]["branches"]
    assert primary["readiness"]["status"] == "POOL_FITS"
    assert primary["readiness"]["assignments"]["JUNGLE"] == "C08"
    assert reserve["readiness"]["status"] == "POOL_CONFLICT"
    assert choose(client, route, before, "substitute").status_code == 422
    changed = post(client, route + "/lineup", _select(before, "TopB"))
    for branch in changed["assessment"]["branches"]:
        assert branch["readiness"]["stale"]
        assert choose(client, route, changed, branch["branch_id"]).status_code == 409
    assert choose(client, route, before).status_code == 409
    assert client.get(route + "/snapshot").json() == changed
    again = post(client, route + "/assessment", command(changed, operation="ASSESS", intent=INTENT))
    assert not again["assessment"]["branches"][0]["readiness"]["stale"]
    assert choose(client, route, again).status_code == 200


def visible_assessment(client):
    snap = client.post("/v1/workspaces", json={
        "schema_version": "1.0", "fixture_id": "rehearsal-bo3-visible", "idempotency_key": uuid4().hex,
    })
    assert snap.status_code == 201, snap.text
    snap = snap.json()
    route = f"/v1/workspaces/{snap['workspace_id']}"
    players = _players()
    players[1]["champion_ids"].append("C08")
    snap = post(client, route + "/lineup", _select(snap, players=players))
    snap = post(client, route + "/assessment", command(snap, operation="ASSESS", intent=INTENT))
    return route, snap


def visible_replay(client):
    route, snap = visible_assessment(client)
    return route, activate(client, choose(client, route, snap).json())


def monitor_at(client, route, **params):
    response = client.get(route + "/monitor", params=params)
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.parametrize("visible,swap", [(True, True), (False, True), (True, False)])
def test_manual_picks_control_window_history_and_briefs(client, visible, swap):
    route, snap = visible_assessment(client) if visible else comparison(client)
    actions = snap["assessment"]["branches"][0]["actions"]
    snap = post(client, route + "/assessment", command(snap, operation="MANUAL_DRAFT"))
    replacements = {"C07": "C13", "C13": "C07"} if swap else {}
    for action in actions:
        pick = action["champion_id"]
        draft = snap["draft"]
        snap = post(client, f"/v1/drafts/{draft['draft_id']}/actions", command(
            snap, action={**action, "champion_id": replacements.get(pick, pick)},
            expected_draft_version=draft["draft_version"]))
    snap = activate(client, lock(client, snap))
    assert snap["readiness"]["status"] == "POOL_FITS"
    if not swap:
        snap = seek(client, snap, 570000)
        assert monitor_at(client, route)["active_window"]["status"] == "OPEN"
        assert snap["recommendations"][-1]["kind"] == "ACTION_OPTION"
        return

    assert snap["draft"]["picks"]["team-aurora"] == ["C08", "C13", "C11", "C18", "C19"]
    for ms in (539000, 540000, 570000, 1201000):
        snap = seek(client, snap, ms)
        assert snap["timing_window"] is None
        assert snap["recommendations"][-1]["kind"] == "CHECK"
        for perspective in ("TEAM", "OBSERVER"):
            monitor = monitor_at(client, route, perspective_kind=perspective)
            window = monitor["active_window"]
            assert window["changed_prerequisite"] == "manual_verification"
            assert (window["status"], window["recommendation_lifecycle"]) == ("UNKNOWN", "REVOKED")
            assert window["earliest_game_ms"] is window["latest_feasible_start_ms"] is None
            assert window["fallback"] == INTENT["fallback"]
            assert all(row["window_status"] == "UNKNOWN" for row in monitor["overview_timeline"])
            assert all(mark["latest_feasible_start_ms"] is None for mark in monitor["marks"])
        if ms == 570000:
            assert client.post(accept_url(snap), json=command(snap, response="ACCEPTED")).status_code == 422
            answer = _timing(client, route, snap)
            assert "manual verification" in answer["summary"]
            assert_no_hidden_clock(answer)
            assert answer["sections"]["alternative"] == INTENT["fallback"]
            for scope in ("PLAN", "DECISION_REVIEW", "FULL_BRIEF"):
                for fmt in ("MARKDOWN", "PRINT_HTML"):
                    for include in (True, False):
                        content = brief(client, route, fmt, scope=scope, include_monitor=include)
                        assert "Manual check" in content and INTENT["fallback"] in content
                        assert "ACTION_OPTION" not in content and "OPEN" not in content
            assert client.get(route + "/snapshot").json() == snap
    review = post(client, f"/v1/maps/{snap['context']['map_id']}/review", command(snap))
    assert review["review"]["accepted_options"] == 0
    assert monitor_at(client, route)["active_window"]["changed_prerequisite"] == "manual_verification"
    pending = post(client, route + "/review/adapt", command(
        review, mark_id="mark-map-complete-1200", alternative_id="alt-grubs-crossmap-trade"))
    assert pending["review_adaptation"]["status"] == "PROPOSED"


@pytest.mark.parametrize("visible", [False, True])
def test_loss_mark_discloses_reversal_and_invalidation_separately(client, visible):
    if visible:
        route, snap = visible_replay(client)
    else:
        route, snap = comparison(client)
        snap = activate(client, choose(client, route, snap).json())
    for second in (609, 610, 659, 660):
        snap = seek(client, snap, second * 1000)
        assert snap["replay"]["facts"]["river_vision"]["value"] == (second < 660)
        for correction in (True, False):
            data = monitor_at(client, route, include_correction=correction)
            marks = {mark["mark_id"]: mark for mark in data["marks"]}
            assert ("mark-invalidated-660" in marks) == (second >= 660)
            alternatives = marks["mark-loss-580"]["adaptation_alternatives"]
            reset = next(a for a in alternatives if a["alternative_id"] == "alt-mid-wave-reset")
            assert ("syn-cw-rev-610" in reset["evidence_ids"]) == (second >= 610)
            assert ("syn-drake-emb-656" in reset["evidence_ids"]) == (second >= 660)
            assert ("11:00" in reset["rationale"]) == (second >= 660)
            if second < 660:
                assert "invalidat" not in reset["rationale"].lower()
    # A later workspace cursor must not change the evidence in a detached slice.
    for perspective in ("TEAM", "OBSERVER"):
        data = monitor_at(client, route, perspective_kind=perspective, as_of_seconds=610, include_correction=True)
        assert "11:00" not in str(data["marks"])


def test_observation_end_disclosure_and_coach_confirmation_are_distinct(client):
    route, snap = visible_replay(client)

    def end_mark(**params):
        data = monitor_at(client, route, **params)
        assert data["as_of_seconds"] == data["max_seconds"] == 1200
        assert all(row["seconds"] <= 1200 for row in data["overview_timeline"])
        return next(m for m in data["marks"] if m["mark_id"] == "mark-map-complete-1200")

    snap = seek(client, snap, 1200000)
    review_url = f"/v1/maps/{snap['context']['map_id']}/review"
    assert not snap["replay"]["outcome_available"]
    assert client.post(review_url, json=command(snap)).status_code == 422
    boundary = end_mark()
    assert "awaiting" in boundary["consequence"].lower()
    assert not boundary["adaptation_alternatives"]
    assert "confirmed" not in boundary["consequence"].lower()
    snap = seek(client, snap, 1201000)
    assert snap["replay"]["outcome_available"]
    disclosed = end_mark()
    assert "disclosed" in disclosed["consequence"].lower()
    assert "confirmed" not in disclosed["consequence"].lower()
    assert not disclosed["adaptation_alternatives"]
    assert end_mark(as_of_seconds=1200) == boundary
    review = post(client, review_url, command(snap))
    assert review["stage"] == "REVIEW"
    confirmed = end_mark()
    assert "confirmed" in confirmed["consequence"].lower()
    assert confirmed["adaptation_alternatives"]
    assert confirmed["original_evidence"] == disclosed["original_evidence"] == boundary["original_evidence"]
    assert end_mark(as_of_seconds=1200) == boundary


def test_timing_answer_includes_the_last_feasible_millisecond(client):
    route, snap = visible_replay(client)
    snap = seek(client, snap, 590000)
    option = _timing(client, route, snap)["sections"]["available_option"]
    assert "start by 09:50" in option.lower()
    snap = seek(client, snap, 590001)
    assert "No open execution window" in _timing(client, route, snap)["sections"]["available_option"]


def test_team_visible_signal_accept_once_loss_recovery_and_expiry(client):
    route, snap = visible_replay(client)
    for ms, status in [(540000, "NOT_STARTED"), (570000, "OPEN"), (580000, "UNKNOWN"),
                       (590000, "OPEN"), (590001, "CLOSED"), (1200000, "INVALIDATED"), (1201000, "INVALIDATED")]:
        snap = seek(client, snap, ms)
        assert client.get(route + "/snapshot").json() == snap
        win = client.get(route + "/monitor").json()["active_window"]
        assert win["status"] == snap["timing_window"]["status"] == status
        assert (win["recommendation_lifecycle"] == "ACTIVE") == (status == "OPEN")
        if ms == 570000:
            original = snap
            body = command(snap, response="ACCEPTED")
            snap = post(client, accept_url(snap), body)
            assert post(client, accept_url(snap), body) == snap
            assert "team-clock-m1" in snap["timing_window"]["evidence_ids"]
        elif ms > 570000:
            assert client.post(accept_url(original), json=command(original, response="ACCEPTED")).status_code == 409
            if ms == 590000:
                assert snap["recommendations"][-1]["coach_response"] == "PENDING"
                assert snap["recommendations"][-1]["opportunity_id"] != original["recommendations"][-1]["opportunity_id"]
    assert len(client.app.state.store.read_state(snap["workspace_id"])["coach_responses"]) == 1


@pytest.mark.parametrize("fmt", ["MARKDOWN", "PRINT_HTML"])
def test_detached_export_cannot_reissue_current_or_withdrawn_instruction(client, fmt):
    route, snap = visible_replay(client)
    now = seek(client, snap, 570000)
    for scope in ("FULL_BRIEF", "PLAN", "DECISION_REVIEW"):
        for monitor in (False, True):
            fields = dict(scope=scope, include_monitor=monitor)
            current = brief(client, route, fmt, **fields)
            assert "POOL_FITS" in current and "OPEN" in current
            detached = brief(client, route, fmt, as_of_seconds=540, **fields)
            assert "Inspection only" in detached and "Prepare river access while" not in detached
            assert "OPEN" not in detached and "team-clock-m1" not in detached
    seek(client, now, 580000)
    content = brief(client, route, fmt)
    assert "REVOKED" in content and "Prepare river access while" not in content


def test_restarted_database_does_not_reopen_expired_acceptance(tmp_path):
    from fastapi.testclient import TestClient
    from rift_oracle.app import create_app
    from scripts.local_postgres import LocalPostgres

    directory = tmp_path / "expiry"
    with LocalPostgres(directory) as database, TestClient(create_app(database.get_uri())) as client:
        route, snap = visible_replay(client)
        old = seek(client, snap, 570000)
        request = command(old, response="ACCEPTED")
        accepted = post(client, accept_url(old), request)
        expired = seek(client, accepted, 590001)
    # Restore a stopped, synthetic cluster into a second temporary directory.
    from shutil import copytree

    restored = copytree(directory, tmp_path / "restored")
    with LocalPostgres(restored) as database, TestClient(create_app(database.get_uri())) as client:
        assert client.get(route + "/snapshot").json() == expired
        assert client.post(accept_url(old), json=command(old, response="ACCEPTED")).status_code == 409
        assert post(client, accept_url(old), request) == accepted
        assert client.get(route + "/snapshot").json() == expired
        assert client.get(route + "/monitor").json()["active_window"]["status"] == "CLOSED"
        assert "Prepare river access while" not in brief(client, route, "MARKDOWN")
        assert len(client.app.state.store.read_state(snap["workspace_id"])["coach_responses"]) == 1


@pytest.mark.parametrize("change", [
    {"valid_through_ms": 569999}, {"confirmed": False}, {"available_game_ms": 570001},
    {"team_id": "team-ember"}, {"source_id": "new-clock-revision"},
])
def test_live_source_change_cannot_authorize_an_old_receipt(client, monkeypatch, change):
    from rift_oracle.fixture import SERIES_SOURCE

    route, snap = visible_replay(client)
    old = seek(client, snap, 570000)
    signals = SERIES_SOURCE["team_timer_signals"]
    profile = "rehearsal-bo3-visible"
    monkeypatch.setitem(signals, profile, {**signals[profile], **change})
    assert client.post(accept_url(old), json=command(old, response="ACCEPTED")).status_code == 409
    fresh = client.get(route + "/snapshot").json()
    assert fresh["timing_window"]["status"] == "UNKNOWN"
    assert fresh["recommendations"][-1]["lifecycle"] == "REVOKED"
    assert client.get(route + "/monitor").json()["active_window"]["recommendation_lifecycle"] == "REVOKED"
    assert not client.app.state.store.read_state(old["workspace_id"])["coach_responses"]


def test_no_roster_cannot_consume_visible_signal(client, visible_clock):
    route, state = comparison(client, "A")
    snap = seek(client, activate(client, choose(client, route, state).json()), 570000)
    assert snap["readiness"]["status"] == "UNVERIFIED"
    assert snap["timing_window"]["status"] == "UNKNOWN"
    assert client.post(accept_url(snap), json=command(snap, response="ACCEPTED")).status_code == 422
    answer = _timing(client, route, snap)
    assert "UNVERIFIED" in answer["sections"]["plan_impact"]
    assert "UNVERIFIED" in brief(client, route, "PRINT_HTML")


def test_partial_playbook_preserves_unverified_slots_and_role_conflicts(client):
    from test_playbook_readiness import SLOTS, save, send

    players = [dict(player_id=row["role"], role=row["role"],
                    champion_ids=[f"C{i:02}" for i in range(1, 32)]) for row in SLOTS]
    players[4]["champion_ids"].remove("C08")
    state = _start(client)
    route = f"/v1/workspaces/{state['workspace_id']}"
    state = post(client, route + "/lineup", command(state, game_no=1, players=players,
                                                    starter_ids=[p["player_id"] for p in players]))
    for length in (2, 3, 4, 5):
        record = save(client, ally_slots=SLOTS[:length])
        state = send(client, state, record).json()["workspace"]
        primary, reserve = state["assessment"]["branches"]
        assert primary["readiness"]["status"] == ("POOL_FITS" if length == 5 else "UNVERIFIED")
        if length < 5:
            assert not primary["readiness"]["assignments"]
            assert reserve["readiness"]["status"] == "UNVERIFIED"
    record = save(client, ally_slots=[*SLOTS[:-1], {**SLOTS[-1], "champion_id": "C08"}])
    state = send(client, state, record).json()["workspace"]
    branch = state["assessment"]["branches"][0]
    assert "SUPPORT" in branch["readiness"]["reason"]
    assert choose(client, route, state).status_code == 422
    state = post(client, route + "/assessment", command(state, operation="MANUAL_DRAFT"))
    for action in branch["actions"]:
        draft = state["draft"]
        state = post(client, f"/v1/drafts/{draft['draft_id']}/actions", command(
            state, action=action, expected_draft_version=draft["draft_version"]))
    state = lock(client, state)
    assert state["roster"]["status"] == "POOL_FITS"
    assert state["readiness"]["status"] == "POOL_CONFLICT"


def test_explicit_cutoff_is_inspection_even_at_current_second(client):
    route, snap = visible_replay(client)
    now = seek(client, snap, 570000)
    detached = client.get(route + "/monitor?as_of_seconds=570").json()["active_window"]
    assert detached["status"] == "OPEN"
    assert detached["recommendation_lifecycle"] == "SUPERSEDED"
    assert "Inspection only" in _timing(client, route, now, as_of_seconds=570)["sections"]["available_option"]
    assert "preparation option is available" in _timing(client, route, now)["sections"]["available_option"]


def test_detached_map_export_excludes_later_proposal(client):
    route, snap = visible_replay(client)
    end = seek(client, snap, 1201000)
    review = post(client, f"/v1/maps/{end['context']['map_id']}/review", command(end))
    pending = post(client, route + "/review/adapt", command(
        review, mark_id="mark-map-complete-1200", alternative_id="alt-grubs-crossmap-trade"))
    assert pending["plan"]["series_intent"] != snap["plan"]["series_intent"]
    for fmt in ("MARKDOWN", "PRINT_HTML"):
        content = brief(client, route, fmt, as_of_seconds=570)
        assert pending["plan"]["series_intent"] not in content
        assert snap["plan"]["series_intent"] in content
        assert "Inspection only" in content


def test_changed_clock_does_not_inherit_coach_acceptance(client, monkeypatch):
    from rift_oracle import domain, fixture, plan_monitor

    route, state = visible_replay(client)
    old = seek(client, state, 570000)
    post(client, accept_url(old), command(old, response="ACCEPTED"))
    # Keep the stored prefix immutable. The next observation uses a different source.
    def revised_timer(state, cursor):
        signal = fixture.team_timer(state, cursor)
        return {**signal, "source_id": "replacement-clock"} if signal and cursor >= 571000 else signal

    for module in (domain, plan_monitor):
        monkeypatch.setattr(module, "team_timer", revised_timer)
    fresh = client.get(route + "/snapshot").json()
    new = seek(client, fresh, 571000)
    assert new["timing_window"]["status"] == "OPEN"
    assert new["recommendations"][-1]["coach_response"] == "PENDING"
    assert new["recommendations"][-1]["opportunity_id"] != old["recommendations"][-1]["opportunity_id"]


def test_hidden_timer_stays_hidden_outside_open_interval(client):
    route, snap = comparison(client)
    snap = activate(client, choose(client, route, snap).json())
    for cursor in (540000, 590001, 1201000):
        snap = seek(client, snap, cursor)
        assert snap["timing_window"]["latest_start_game_ms"] is None
        assert client.get(route + "/monitor").json()["active_window"]["latest_feasible_start_ms"] is None
        answer = _timing(client, route, snap)
        # The replay clock itself can read 09:50. The unavailable deadline must stay absent.
        citation = next(c for c in answer["citations"] if c["citation_id"] == "cit-timing-window")
        assert citation["immutable_values"]["latest_feasible_start_clock"] is None
        assert citation["immutable_values"]["ready_deadline_clock"] is None
        assert "09:50" not in answer["sections"]["condition_or_deadline"]


def test_manual_record_after_lineup_change_cannot_approve_old_assessment(client):
    route, state = comparison(client)
    state = post(client, route + "/assessment", command(state, operation="MANUAL_DRAFT"))
    changed = post(client, route + "/lineup", _select(state, "TopB"))
    for action in state["assessment"]["branches"][0]["actions"]:
        draft = changed["draft"]
        changed = post(client, f"/v1/drafts/{draft['draft_id']}/actions", command(
            changed, action=action, expected_draft_version=draft["draft_version"]))
    locked = lock(client, changed)
    plan = locked["plan"]
    url = f"/v1/plans/{plan['plan_id']}/activate"
    body = command(locked, expected_plan_version=plan["plan_version"], selected_revision=plan["plan_version"],
                   originating_context_hash=plan["originating_context_ref"]["context_hash"])
    assert client.post(url, json=body).status_code == 409
    assert locked["readiness"]["stale"]
    recorded = post(client, url, {**body, "record_only": True, "idempotency_key": uuid4().hex})
    assert recorded["plan"]["activation"] is None
    assert recorded["timing_window"] is None


def assert_no_hidden_clock(answer):
    # A wall-clock confirmation may be recorded at 09:50 UTC. Exclude only that
    # verified ISO field, keeping the whole game answer and every other citation.
    from datetime import datetime

    def inspect(value):
        if isinstance(value, dict):
            for key, item in value.items():
                if key == "lineup_confirmed_at" and item:
                    assert datetime.fromisoformat(item).tzinfo is not None
                else:
                    inspect(item)
        elif isinstance(value, list):
            for item in value:
                inspect(item)
        else:
            assert "09:50" not in str(value)

    inspect(answer)
    assert "09:50" not in str(answer["sections"])


@pytest.mark.parametrize("minute", [50, 51])
def test_utc_lineup_time_never_discloses_game_deadline(client, minute, monkeypatch):
    from datetime import UTC, datetime

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 15, 9, minute, 14, 123456, tzinfo=UTC)

    monkeypatch.setattr("rift_oracle.roster_rules.datetime", Clock)
    test_hidden_timer_never_grants_permission(client, "B")
    for visible in (True, False):
        test_manual_picks_control_window_history_and_briefs(client, visible, True)
