from pathlib import Path
from types import SimpleNamespace
import sys

import pytest


class Packet(SimpleNamespace):
    def to_dict(self):
        return self.data


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))


def test_selection_disjoint_and_stable_under_metadata_reorder():
    from stage01_remediation_register import choose_maps
    rows = [dict(series_id=s, game_id=g, session=1, teams=["A", "B"], game_number=i)
            for s in ("s1", "s2", "s3") for i, g in enumerate(("g1", "g2"), 1)]
    rows += [dict(series_id="s4", game_id="g3", session=1, teams=["A", "47351"], game_number=1)]
    selected = choose_maps(rows, 3, "fiction")
    assert selected == choose_maps(reversed(rows), 3, "fiction")
    assert {r["series_id"] for r in selected} == {"s1", "s2", "s3"}
    assert all(r["focal"] in r["teams"] for r in selected)


def test_gates_do_not_share_a_pass_and_opening_is_immutable(tmp_path):
    from stage01_confirmation import feasibility, open_once
    early = {"dragon": {"YES": 2, "NO": 0}, "draft": {"checked": 0, "outside": 0},
             "comparison": {"strata": [[1, 0]], "target_series": 8, "target_maps": 15, "reference_series": 20}}
    for operation in early:
        assert not feasibility(operation, early[operation])
        with pytest.raises(ValueError):
            open_once(tmp_path, operation, early[operation], True, {"frozen": "a"})
    assert not list(tmp_path.glob("*"))
    with pytest.raises(ValueError):
        open_once(tmp_path, "dragon", {"YES": 5, "NO": 5, "UNKNOWN": 2}, False, {"frozen": "a"})
    good = {"YES": 5, "NO": 5, "UNKNOWN": 2}
    opened = open_once(tmp_path, "dragon", good, True, {"frozen": "a"})
    assert open_once(tmp_path, "dragon", good, True, {"frozen": "a"}) == opened
    with pytest.raises(ValueError):
        open_once(tmp_path, "dragon", good, True, {"frozen": "b"})


def test_three_way_report_and_primary_abstention_denominator():
    from stage01_confirmation import assessment
    maps = [dict(series_id=s, session=1, game_id=s, teams=["A", "B"], focal="A") for s in ("s1","s2","s3")]
    def answers(pairs):
        return [{"series_id":m["series_id"], "session":1, "game_id":m["game_id"], "team_id":team,
                 "label":label, "reason":"CLOCK_GAP" if label=="UNKNOWN" else "DIRECT"}
                for m,pair in zip(maps,pairs) for team,label in zip(m["teams"],pair)]
    analyst = answers([("YES","NO"),("NO","YES"),("UNKNOWN","NO")])
    extractor = answers([("YES","YES"),("UNKNOWN","NO"),("NO","NO")])
    r = assessment(maps, analyst, extractor, False, False)
    assert r["primary"]["matches"] == 1 and r["primary"]["known"] == 2
    assert r["reference_unknown"] == 1 and r["coverage"] == [5,6]
    assert r["matrix"]["NO"] == {"YES":1,"NO":1,"UNKNOWN":1}
    assert r["dual_yes_maps"] == 1 and r["verified_contradictions"] is None
    assert r["decision"] == "STOP"
    with pytest.raises(ValueError):
        assessment(maps, analyst, extractor[:-1], False, False)


def test_exact_interval_and_missing_class():
    from stage01_confirmation import exact_interval, assessment
    assert exact_interval(36, 36)[0] == pytest.approx(.025 ** (1/36))
    assert exact_interval(0, 0) is None
    m = [{"series_id":"s","session":1,"game_id":"g","teams":["A","B"],"focal":"A"}]
    a = [dict(series_id="s",session=1,game_id="g",team_id=t,label=l,reason="SOURCE") for t,l in
         [("A","YES"),("B","NO")]]
    assert assessment(m,a,a,True,True)["decision"] == "INSUFFICIENT_DATA"


def test_blind_observer_separates_late_clock_and_reversal_from_the_600s_view():
    from stage01_confirmation import observer_lines
    def event(kind, clock=None, **more):
        state = {} if clock is None else {"games":[{"id":"g","clock":{"currentSeconds":clock},
                                                            "winner":"hidden","teams":[]}]}
        return dict(type=kind, seriesState=state, **more)
    events = [event("grid-started-feed"), event("player-completed-slayDragon",599,id="capture",
                                                actor={"state": {"teamId": "a"}}),
              event("team-progress",601), event("player-completed-secret",640),
              event("player-!completed-slayDragon", revertedEventId="capture"), event("team-tick",598),
              event("grid-started-feed"), event("team-unrelated",580)]
    envs = [Packet(line_number=i, raw_sha256=str(i), data={"id":str(i), "events":[{"id":str(i), **e}]})
            for i,e in enumerate(events)]
    mark = {"session": 1, "game_id": "g", "teams": ["a", "b"]}
    rows = list(observer_lines(envs, mark, 600))
    assert [(r["line"],r["event"]) for r in rows] == [(1,"player-completed-slayDragon")]
    late = list(observer_lines(envs, mark, 660, amendments=True))
    assert late[-2]["reverted_event"] == "capture"
    assert late[-1]["clock"] == 598
    assert all("winner" not in r for r in late)


@pytest.mark.parametrize(("target", "undo_game", "seen", "label"), [
    ("absent", None, False, "YES"),
    ("other-map-capture", None, False, "YES"),
    ("progress", None, False, "YES"),
    ("own-capture", None, True, "UNKNOWN"),
    ("absent", "g", True, "UNKNOWN"),
])
def test_observer_and_scorer_bind_reversals_to_the_selected_map(target, undo_game, seen, label):
    from rift_oracle.adapters.grid.dragon_window import DragonWindow
    from stage01_confirmation import observer_lines

    mark = {"session": 1, "game_id": "g", "teams": ["a", "b"]}
    def record(eid, kind, game_id=None, **attrs):
        games = [{"id": game_id, "clock": {"currentSeconds": 540}}] if game_id else []
        return {"id": eid, "type": kind, "seriesState": {"valid": True, "games": games}, **attrs}
    actor = {"state": {"teamId": "a"}}
    events = [record("start", "grid-started-feed"),
              record("own-capture", "player-completed-slayDragon", "g", actor=actor),
              record("other-map-capture", "player-completed-slayDragon", "other", actor=actor),
              record("progress", "team-progress", "g"),
              record("undo", "player-!completed-slayDragon", undo_game, revertedEventId=target, actor=actor)]
    envs = [Packet(line_number=i, raw_sha256=str(i), data={"id": str(i), "events": [e]})
            for i, e in enumerate(events, 1)]
    rows = list(observer_lines(envs, mark, "witness", amendments=True))
    window = DragonWindow("g", mark["teams"])
    for i, e in enumerate(events, 1):
        window.observe(e, i)
    assert (any(r["event_id"] == "undo" for r in rows), window.result("a").label) == (seen, label)


def test_comparison_requires_every_preregistered_cell_and_observed_outcomes():
    from stage01_confirmation import feasibility
    base = {"strata": {"blue/1": [8, 12]}, "required_strata": ["blue/1", "red/2"],
            "target_series": 8, "target_maps": 15, "reference_series": 20}
    assert not feasibility("comparison", base)
    assert not feasibility("comparison", dict(base, strata={"blue/1": [8, 12], "red/2": [4, 0]}))
    assert feasibility("comparison", dict(base, strata={"blue/1": [8, 12], "red/2": [4, 11]}))


@pytest.mark.parametrize(("yes", "no", "unknown", "passed"), [
    (96, 1, 131, False), (65, 5, 78, False), (65, 4, 0, False),
    (5, 9, 6, True), (5, 8, 7, False),
])
def test_dragon_gate_requires_coverage_and_repeated_class_support(yes, no, unknown, passed):
    from stage01_confirmation import feasibility
    assert feasibility("dragon", dict(YES=yes, NO=no, UNKNOWN=unknown)) is passed


def test_one_early_cohort_cannot_rescue_the_other():
    from stage01_confirmation import feasibility
    assert not feasibility("dragon", {"development": dict(YES=65, NO=47, UNKNOWN=36),
                                      "portability": dict(YES=31, NO=1, UNKNOWN=48)})


def test_observer_shows_raw_validity_multiplicity_rollbacks_undos_and_delivery_conflicts():
    from stage01_confirmation import observer_lines
    def packet(i, eid, kind, clock, *, packet_id=None, other=False):
        game = {"id":"g", "clock":{"currentSeconds":clock}, "started":True}
        games = [game, {"id":"other"}] if other else [game]
        e = {"id":eid, "type":kind, "seriesState":{"games":games, "valid":True}}
        return Packet(line_number=i, raw_sha256=str(i), data={"id":packet_id or str(i), "events":[e]})
    start = packet(1, "open", "grid-started-feed", 0)
    tick = packet(2, "one", "progress", 610, other=True)
    envs = [start, start, tick, packet(3, "one", "progress", 610, other=True),
            packet(4, "high", "progress", 800), packet(5, "return", "progress", 650),
            packet(6, "undo", "player-!completed-slayDragon", 810), packet(7, "one", "progress", 601),
            packet(8, "other-event", "progress", 620, packet_id="2")]
    rows = list(observer_lines(envs, {"session":1,"game_id":"g"}, 660, amendments=True))
    seen = [r for r in rows if r.get("event_id") == "one"]
    assert len(seen) == 1
    assert (seen[0]["state_valid"], seen[0]["game_started"], seen[0]["games_count"]) == (True, True, 2)
    assert {r.get("event_id") for r in rows} >= {"return", "undo"}
    assert next(r for r in rows if r.get("event_id") == "return")["rollback_from"] == 800
    assert [r["line"] for r in rows if r.get("delivery_conflict")] == [7, 8]


def test_extractor_seal_requires_independent_preparation_even_for_a_renamed_copy(tmp_path):
    import json
    from stage01_confirmation import seal_answers, load_sealed
    maps = [dict(series_id="fixture", session=1, game_id="g", teams=["a","b"], focal="a")]
    rows = [dict(series_id="fixture", session=1, game_id="g", team_id=t, label="UNKNOWN", reason="GAP")
            for t in ("a","b")]
    (tmp_path / "opened-dragon.json").write_text("{}")
    analyst = tmp_path / "handwritten.json"
    analyst.write_text(json.dumps(rows))
    copy = tmp_path / "extractor-answers.json"
    copy.write_bytes(analyst.read_bytes())
    with pytest.raises(ValueError, match="^INDEPENDENT_PREPARATION_REQUIRED$"):
        seal_answers(tmp_path, maps, "extractor", copy)
    assert not (tmp_path / "sealed-extractor.json").exists()
    seal_answers(tmp_path, maps, "analyst", analyst)
    assert load_sealed(tmp_path, "analyst") == rows
    with pytest.raises(ValueError, match="INDEPENDENT_PREPARATION_REQUIRED"):
        seal_answers(tmp_path, maps, "extractor", copy)
    assert not (tmp_path / "sealed-extractor.json").exists()


def test_witness_observer_stops_at_first_authoritative_event_and_checks_late_conflicts():
    from stage01_confirmation import observer_lines
    mark = {"session": 1, "game_id": "g", "teams": ["a", "b"]}
    def full(i, clock, started=True):
        game = {"id": "g", "started": started, "clock": {"currentSeconds": clock},
                "teams": [{"id": t, "objectives": []} for t in mark["teams"]]}
        return {"id": str(i), "type": "tick", "includesFullState": True,
                "seriesState": {"valid": True, "games": [game]}}
    records = [{"id": "start", "type": "grid-started-feed"}, full(1, 950, False), full(2, 599),
               full(3, 760), full(4, 760), {"id": "restart", "type": "grid-started-feed"}, full(3, 810)]
    envs = [Packet(line_number=i, raw_sha256=str(i), data={"id":str(i), "events":[r]})
            for i, r in enumerate(records)]
    prefix = list(observer_lines(envs, mark, 600))
    assert prefix[-1]["clock"] == 599
    prefix = list(observer_lines(envs, mark, "witness"))
    assert prefix[-1]["event_id"] == "3"
    assert all(r.get("event_id") != "4" for r in prefix)
    complete = list(observer_lines(envs, mark, "witness", amendments=True))
    assert complete[-1]["delivery_conflict"] == "SOURCE_DELIVERY_CONFLICT"


def test_separately_generated_matching_answers_can_be_sealed_without_stdout(tmp_path, monkeypatch, capsys):
    import stage01_confirmation as confirm
    import stage01_dragon_remediation as extractor
    fixture = {"series_id":"fiction", "session":1, "game_id":"g", "teams":["a","b"], "focal":"a"}
    answers = [dict(series_id="fiction", session=1, game_id="g", team_id=t, label="UNKNOWN", reason="INVALID_SESSION")
               for t in fixture["teams"]]
    confirm.immutable_json(tmp_path / "opened-dragon.json", {})
    analyst = tmp_path / "manual.json"
    confirm.immutable_json(analyst, answers)
    confirm.seal_answers(tmp_path, [fixture], "analyst", analyst)
    monkeypatch.setattr(confirm.src, "catalog", lambda ids: {"fiction": []})
    monkeypatch.setattr(confirm.src, "schedule", lambda: {"fiction": {}})
    def scan(item, *, confirmation):
        assert confirmation and item[-1] == {(1, "g"): fixture}
        return [dict(series_id="fiction", session=1, game_id="g", team=t, label="UNKNOWN", reason="INVALID_SESSION")
                for t in ("a", "b")]
    monkeypatch.setattr(extractor, "scan", scan)
    confirm.generate_extractor(tmp_path, [fixture])
    assert capsys.readouterr().out == ""
    output = tmp_path / "extractor-answers.json"
    assert (output.stat().st_mode & 0o077) == 0
    assert not output.samefile(analyst)
    confirm.seal_answers(tmp_path, [fixture], "extractor", output)
    assert confirm.load_sealed(tmp_path, "extractor") == answers


def test_seventy_percent_blind_coverage_keeps_accuracy_and_mechanics_gates():
    from stage01_confirmation import assessment
    maps = [dict(series_id=str(i), game_id="g", session=1, teams=["a","b"], focal="a") for i in range(60)]
    rows = [dict(series_id=m["series_id"], game_id="g", session=1, team_id=t, reason="fixture",
                 label=("YES" if i % 2 else "NO") if t == "a" else ("NO" if i < 24 else "UNKNOWN"))
            for i, m in enumerate(maps) for t in m["teams"]]
    passed = assessment(maps, rows, rows, True, True)
    assert passed["coverage"] == [84, 120]
    assert passed["decision"] == "PROPOSE_LIMITED_REVIEW"
    assert assessment(maps, rows, rows, False, True)["decision"] == "REVISE_OR_COLLECT"


def test_fresh_preflight_without_key_makes_no_request(monkeypatch):
    from datetime import UTC, datetime
    import check_grid_fresh_entitlement as check

    def unexpected(*args):
        pytest.fail("Missing credential must stop before source access")
    monkeypatch.setattr(check, "request_data", unexpected)
    monkeypatch.setattr(check.src, "schedule", unexpected)
    result = check.preflight(None, datetime.now(UTC))
    assert result["status"] == "AUTH_NOT_PROVISIONED"
    assert result["requests"] == 0 and result["readable_outside_starter"] is None


@pytest.mark.parametrize("denied", [False, True])
def test_fresh_preflight_checks_state_and_only_file_list_metadata(monkeypatch, denied):
    from datetime import UTC, datetime
    import re
    import check_grid_fresh_entitlement as check

    when = datetime(2026, 12, 1, tzinfo=UTC)
    ids = [str(i) for i in range(100, 162)]
    pages = [(["3", "99", *ids[:48]], True), ([ids[47], *ids[48:]], False)]
    requests = []
    def fixture(url, query, key):
        requests.append(url)
        if url == check.SERIES_STATE_URL:
            match = re.fullmatch(r'\{seriesState\(id: "(\d+)"\) \{id\}\}', query)
            assert match and match[1] in {"3", *ids}
            if match[1] == ids[0]:
                raise check.ProbeError("EMPTY_RESPONSE", 204)
            return 200, {"seriesState": {"id": match[1]}}
        if url == check.CENTRAL_URL:
            page, following = pages.pop(0)
            assert 'titleId: "3"' in query
            assert ('after: null' if following else 'after: "next"') in query
            return 200, {"allSeries": {"edges": [{"node": {"id": sid, "title": {"id": "3"},
                    "startTimeScheduled": when.isoformat()}} for sid in page],
                    "pageInfo": {"hasNextPage": following, "endCursor": "next" if following else None}}}
        assert url in {f"https://api.grid.gg/file-download/list/{sid}" for sid in ids} and query is None
        if denied:
            raise check.ProbeError("ACCESS_DENIED", 403)
        return 200, {"files": [{"id": "events-grid", "status": "ready", "fullURL": "https://example.invalid/payload"}]}
    monkeypatch.setattr(check, "request_data", fixture)
    monkeypatch.setattr(check.src, "schedule", lambda: {"99": {}})
    result = check.preflight("fictional", when)
    assert requests[0] == check.SERIES_STATE_URL
    assert result["requests"] == len(requests) and result["pages"] == 2
    assert result["status"] == "STATE_OR_FILE_TARGET_REACHED"
    assert result["readable_outside_starter"] == (60 if denied else 59)
    assert result["state_and_ready_grid_events"] == (0 if denied else 59)
    assert result["file_list_denied"] == (61 if denied else 0)
    assert result["unopened_history"] == "NOT_VERIFIED" and result["archives_acquired"] == 0

    assert result["state_or_ready_grid_events"] == 60
    assert result["http_statuses"]["state"]["204"] == 1
    assert result["state_failures"] == {"EMPTY_RESPONSE": 1}
    assert result["http_statuses"]["loopfeed"] == {"200": 1}


def test_fresh_preflight_records_http_200_with_missing_graphql_data(monkeypatch):
    from io import BytesIO
    from types import SimpleNamespace
    import check_grid_fresh_entitlement as check

    body = BytesIO(b'{"data":null}')
    body.status = 200
    monkeypatch.setattr(check, "build_opener", lambda *handlers: SimpleNamespace(open=lambda *a, **kw: body))
    with pytest.raises(check.ProbeError, match="^GRAPHQL_DATA_UNAVAILABLE$") as caught:
        check.request_data(check.SERIES_STATE_URL, "{seriesState(id:\"3\"){id}}", "fictional")
    assert caught.value.http_status == 200


def test_diagnose_key_without_key_or_outside_starter_makes_no_request(monkeypatch):
    import check_grid_fresh_entitlement as check

    def unexpected(*args):
        pytest.fail("Diagnostic must not hit network without key or for non-starter series")
    monkeypatch.setattr(check, "request_data", unexpected)
    monkeypatch.setattr(check.src, "schedule", lambda: {"99": {}})
    missing = check.diagnose_key(None)
    assert missing["status"] == "AUTH_NOT_PROVISIONED" and missing["requests"] == 0
    outside = check.diagnose_key("fictional", starter_series_id="999999")
    assert outside["status"] == "STARTER_SERIES_REQUIRED" and outside["requests"] == 0 and outside["fresh_series_touched"] == 0


@pytest.mark.parametrize("file_denied", [True, False])
def test_diagnose_key_makes_exactly_two_readonly_requests_on_starter_and_loopfeed(monkeypatch, file_denied):
    import check_grid_fresh_entitlement as check

    calls = []
    def fake_request(url, query, key):
        calls.append((url, query))
        if url == check.FILE_LIST_URL + "100":
            assert query is None
            if file_denied:
                raise check.ProbeError("ACCESS_DENIED", 403)
            return 200, {"files": [{"id": "events-grid", "status": "ready", "fullURL": "https://example.invalid/do-not-open"}]}
        assert url == check.SERIES_STATE_URL and 'seriesState(id: "3")' in query
        return 200, {"seriesState": {"id": "3", "games": [
            {"id": "g1", "sequenceNumber": 1, "finished": True,
             "draftActions": [{"sequenceNumber": 1, "type": "ban", "drafter": {"id": "t1"}, "draftable": {"id": "c1"}}],
             "teams": [{"id": "t1", "won": True, "side": "blue", "players": [{"id": "p1", "character": {"id": "c1"}}]}]}
        ]}}

    monkeypatch.setattr(check, "request_data", fake_request)
    monkeypatch.setattr(check.src, "schedule", lambda: {"100": {}, "200": {}})
    result = check.diagnose_key("fictional")
    assert len(calls) == 2 and result["requests"] == 2
    assert result["status"] == "COMPLETED"
    assert result["fresh_series_touched"] == 0 and result["archives_acquired"] == 0
    assert result["starter_file_list_http_status"] == (403 if file_denied else 200)
    assert result["starter_file_list_status"] == ("ACCESS_DENIED" if file_denied else "LISTING_METADATA_ONLY")
    assert result["starter_ready_grid_events"] is (None if file_denied else True)
    assert result["loopfeed_schema_status"] == "SCHEMA_OK"
    assert result["loopfeed_schema_fields"] == {
        "games_present": True,
        "draft_actions_present": True,
        "teams_won_side_present": True,
        "players_character_present": True,
        "game_count": 1,
    }
