"""Fictional API acceptance for prefix disclosure and durable cursor transitions."""
from fastapi.testclient import TestClient

from rift_oracle.app import create_app
from rift_oracle.adapters.grid.coaching import CoachingScenario
from rift_oracle.http_models import RetrospectiveFrame


def fictional_scenario():
    frames = tuple(RetrospectiveFrame(map_number=1, checkpoint=name, file_line=i+1, clock_seconds=None,
        phase="UNKNOWN", teams=[], draft=[], previous_map_draft=[], winner="Fictional winner" if name == "Map review" else None)
        for i, name in enumerate(("Opening draft", "In game", "Map review")))
    return CoachingScenario("fictional-revision", "a"*64, frames)


def test_private_observer_cursor(postgres):
    scenario = fictional_scenario()
    with TestClient(create_app(postgres.get_uri(), scenario=scenario)) as api:
        path = "/v1/retrospective/sessions"
        create = {"schema_version":"1.0","idempotency_key":"fictional-observer"}
        first = api.post(path, json=create).json()
        assert first["availability"] == "VIRTUAL_FILE_ORDER" and first["team_visibility"] == "UNVERIFIED"
        assert first["official_pool"].startswith("ABSTAIN") and "plan" not in first
        assert "Fictional winner" not in str(first) and "IN_GAME" not in str(first)
        assert api.post(path, json=create).json() == first
        route = path + "/" + first["session_id"]
        def cmd(view, cursor, key, kind="seek"):
            return {"schema_version":"1.0", "expected_version":view["version"], "context_hash":view["context_hash"],
                    "idempotency_key":key, "cursor":cursor, "command":kind}
        assert api.post(route, json=cmd(first, 3, "outside")).status_code == 422
        assert api.post(route, json={**cmd(first,1,"bad"), "perspective":"TEAM"}).status_code == 422
        seek = cmd(first,2,"later")
        end = api.post(route, json=seek).json()
        assert end["frame"]["winner"] == "Fictional winner" and end["generation"] == first["generation"]
        assert api.post(route, json=cmd(first,1,"stale")).status_code == 409
        reset = api.post(route, json=cmd(end,0,"rewind","reset")).json()
        assert reset["generation"] == first["generation"]+1 and reset["session_id"] == first["session_id"]
        assert reset["frame"] == first["frame"] and reset["context_hash"] != first["context_hash"]
        assert api.get(route).json() == reset and api.post(route,json=seek).json() == end
        assert api.post(route, json=cmd(reset,1,"later")).status_code == 409
        assert 'no-store' in api.get(route).headers['Cache-Control']
    with TestClient(create_app(postgres.get_uri(), scenario=scenario)) as api:
        assert api.get(route).json() == reset
    with TestClient(create_app(postgres.get_uri())) as api:
        assert api.get(route).status_code == 503


def assert_private(response, status, code=None):
    assert response.status_code == status
    assert response.headers.get("cache-control") == "no-store"
    if code:
        assert response.json()["error"]["code"] == code


def test_observer_scope_admission_and_errors(postgres):
    from dataclasses import replace

    scenario = fictional_scenario()
    path = "/v1/retrospective/sessions"
    with TestClient(create_app(postgres.get_uri(), scenario=scenario)) as api:
        def open_session(key):
            response = api.post(path, json={"schema_version": "1.0", "idempotency_key": key})
            assert_private(response, 201)
            return response.json()

        first, other = open_session("scope-one"), open_session("scope-two")
        route = path + "/" + first["session_id"]
        command = {"schema_version": "1.0", "idempotency_key": "move", "command": "seek", "cursor": 1,
                   "expected_version": first["version"], "context_hash": first["context_hash"]}
        assert_private(api.get(route, headers={"Host": "example.invalid"}), 403, "POLICY_DENIED")
        assert_private(api.post(route, content="text"), 422, "INVALID_SCHEMA")
        assert_private(api.get(path + "/absent"), 404, "NOT_FOUND")
        assert_private(api.post(path + "/" + other["session_id"], json=command), 409, "STALE_CONTEXT")
        assert_private(api.post(route, json={**command, "command": "reset"}), 422, "INVALID_SCHEMA")
        assert_private(api.post(route, json=command), 200)
        assert_private(api.post(route, json={**command, "command": "reset", "cursor": 0}), 409, "IDEMPOTENCY_CONFLICT")
        assert api.get(route).json()["version"] == 1
        assert api.get(path + "/" + other["session_id"]).json() == other
    with TestClient(create_app(postgres.get_uri(), scenario=replace(scenario, revision="different"))) as api:
        assert_private(api.get(route), 409, "SOURCE_CHANGED")
        assert_private(api.post(route, json=command), 409, "SOURCE_CHANGED")
    with TestClient(create_app(postgres.get_uri())) as api:
        assert_private(api.get(route), 503, "SCENARIO_UNAVAILABLE")


def test_timed_response_disclosure_and_new_session(postgres):
    from rift_oracle.timed_replay import ReplayObserver

    now = 0
    path = "/v1/retrospective/replay"
    with TestClient(create_app(postgres.get_uri(), replay_observer=ReplayObserver(clock=lambda: now))) as api:
        assert_private(api.post(path, json={"source": "HISTORICAL"}), 503, "SOURCE_UNAVAILABLE")
        start = api.post(path, json={"source": "SYNTHETIC"})
        assert_private(start, 201)
        assert start.json()["frame"] is None and start.json()["cursor"] == 0
        route = path + "/" + start.json()["session_id"]
        assert_private(api.post(route, json={"command": "play"}), 200)
        now = 2
        response = api.get(route)
        assert_private(response, 200)
        assert response.json()["frame"]["winner"] is None
        assert all(term not in response.text for term in ("Flint", "Tern", "seriesState", "packet-"))
        now = 3
        draft = api.get(route).json()["frame"]["draft"]
        assert [a["champion"] for a in draft] == ["Wisp", "Flint", "Tern"]
        assert_private(api.post(route, json={"command": "seek", "line": 9}), 422)
        now = 9
        end = api.get(route).json()
        assert end["status"] == "EOF" and end["frame"]["winner"] == "Harbor"
        fresh = api.post(path, json={"source": "SYNTHETIC"}).json()
        assert fresh["session_id"] != start.json()["session_id"] and fresh["frame"] is None
        assert_private(api.post(route, json={"command": "play"}), 409, "SESSION_REPLACED")


def test_m01_application_rechecks_weights_and_revocation(postgres, tmp_path):
    import json

    from rift_oracle.domain import digest
    from rift_oracle.stage01_model import Stage01Scorer, frozen_context

    artifact = tmp_path / "weights.json"
    inputs = {"versions": {"dataset": "grid-example", "features": "pre-draft-v1", "split": "example",
                           "model": "elo-k24-v1", "scope": "observer-historical-pre-draft"},
              "rating_difference": 72.0}
    context = frozen_context("fictional", "map-fictional", 1, "2026-03-01T00:00:00Z",
                             "2026-02-27T00:00:00Z", digest(inputs)).model_dump(mode="json")
    route = "/v1/retrospective/map-strength"
    with TestClient(create_app(postgres.get_uri(), stage01_scorer=Stage01Scorer(artifact))) as api:
        def reason(body=context):
            response = api.post(route, json=body)
            assert_private(response, 200)
            value = response.json()
            assert value["status"] == "NO_RECOMMENDATION" and value["estimate"] is None
            return value["reason_codes"][0]

        assert reason() == "MODEL_WEIGHTS_MISSING"
        artifact.write_text("incomplete artifact")
        assert reason() == "MODEL_ARTIFACT_INVALID"
        artifact.write_text(json.dumps(inputs | {"context": context}))
        assert reason() == "MODEL_NOT_ADMITTED"
        assert reason(context | {"game_no": 2}) == "MODEL_CONTEXT_UNSUPPORTED"
        artifact.with_suffix(".revoked").touch()
        assert reason() == "MODEL_ADMISSION_REVOKED"
