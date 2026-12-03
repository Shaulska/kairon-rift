import asyncio
from io import BytesIO
import json
import threading
from urllib.error import HTTPError

from fastapi.testclient import TestClient
import pytest

from rift_oracle.adapters.grid import series_state
from rift_oracle.adapters.grid.series_state import SeriesStateError, SeriesStateObserver, parse_snapshot
from rift_oracle.app import create_app


PATH = "/v1/delayed-analysis/series"


def body(**changes):
    state = {"id": "3", "started": True, "finished": False, "games": [{"id": "fictional-map"}],
             "teams": [{"id": "a", "name": "Aurora", "score": 0, "kills": 0},
                       {"id": "b", "name": "Ember", "score": None, "kills": None}], **changes}
    return json.dumps({"data": {"seriesState": state}}).encode()


def test_snapshot_uses_only_selected_facts():
    raw = {"id": "b", "name": "Ember", "report": "unadmitted details"}
    snapshot = parse_snapshot(body(teams=[raw, {"id": "a", "name": "Aurora", "kills": 0}]), "3")
    assert snapshot.games_observed == 1
    assert [entry.team_id for entry in snapshot.teams] == ["a", "b"]
    assert snapshot.teams[0].kills == 0 and snapshot.teams[1].kills is None
    assert "unadmitted" not in snapshot.model_dump_json()


@pytest.mark.parametrize("payload,reason", [
    (b'{"data":{"seriesState":null}}', "STATE_UNAVAILABLE"),
    (b'{"errors":[{"message":"private provider detail"}]}', "STATE_UNAVAILABLE"),
    (body(id="different"), "INVALID_RESPONSE"),
    (body(started="true"), "INVALID_RESPONSE"),
    (body(games=[{"id": "same"}, {"id": "same"}]), "INVALID_RESPONSE"),
    (body(teams=[{"id": "a", "kills": True}]), "INVALID_RESPONSE"),
    (body(teams=[{"id": "a"}, {"id": "a"}]), "INVALID_RESPONSE"),
    (b'<html>invalid</html>', "INVALID_RESPONSE"),
])
def test_invalid_or_missing_source_has_a_safe_status(payload, reason):
    with pytest.raises(SeriesStateError, match=f"^{reason}$"):
        parse_snapshot(payload, "3")


def test_request_uses_pinned_origin_and_denies_redirects(monkeypatch):
    class Provider:
        def open(self, request, timeout):
            assert request.full_url == "https://api-op.grid.gg/live-data-feed/series-state/graphql"
            assert request.get_header("X-api-key") == "fictional-key"
            assert 'seriesState(id: "3")' in json.loads(request.data)["query"]
            assert timeout == 8
            return BytesIO(body())

    def open_provider(redirects):
        assert redirects.redirect_request(None, None, 302, None, None, "https://example.invalid") is None
        return Provider()

    monkeypatch.setattr(series_state, "build_opener", open_provider)
    assert series_state.fetch_snapshot("3", "fictional-key").started is True


@pytest.mark.parametrize("status,reason", [(403, "ACCESS_DENIED"), (429, "RATE_LIMITED"), (503, "TRANSPORT_UNAVAILABLE")])
def test_http_failure_does_not_echo_provider_text(monkeypatch, status, reason):
    class Provider:
        def open(self, request, timeout):
            raise HTTPError(request.full_url, status, "unadmitted provider detail", {}, None)

    monkeypatch.setattr(series_state, "build_opener", lambda _: Provider())
    with pytest.raises(SeriesStateError, match=f"^{reason}$"):
        series_state.fetch_snapshot("3", "fictional-key")


def test_polling_keeps_last_confirmation_and_resumes(monkeypatch):
    first = parse_snapshot(body(), "3")
    final = parse_snapshot(body(finished=True), "3")
    steps = iter([SeriesStateError("STATE_UNAVAILABLE"), first, first, SeriesStateError("RATE_LIMITED"), final])

    def fetch():
        step = next(steps)
        if isinstance(step, SeriesStateError):
            raise step
        return step

    observer = SeriesStateObserver("3", fetch)
    reports = []
    clock = 100

    async def advance(seconds):
        nonlocal clock
        reports.append((observer.view(), seconds))
        clock += seconds
        if len(reports) == 5:
            raise asyncio.CancelledError

    monkeypatch.setattr(series_state, "monotonic", lambda: clock)
    monkeypatch.setattr(series_state, "sleep", advance)
    assert observer.view().status == "waiting"
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(observer.poll())
    assert [report.status for report, _ in reports] == ["unavailable", "ready", "ready", "stale", "ready"]
    assert [report.revision for report, _ in reports] == [0, 1, 1, 1, 2]
    assert [delay for _, delay in reports] == [15, 15, 15, 60, 15]
    stale = reports[3][0]
    assert stale.snapshot == first and stale.last_successful_fetch_age_seconds == 15
    assert stale.failure == "RATE_LIMITED"
    assert reports[2][0].last_successful_fetch_age_seconds == 0
    assert reports[4][0].snapshot == final
    clock += 30
    assert observer.view().status == "stale"


def test_disabled_and_missing_credentials_never_poll(client, postgres):
    response = client.get(PATH)
    assert response.json()["status"] == "disabled"
    assert response.headers["Cache-Control"] == "no-store"
    with TestClient(create_app(postgres.get_uri(), delayed_series=SeriesStateObserver.open_access("42", None))) as api:
        state = api.get(PATH).json()
        assert state["status"] == "key_missing" and state["snapshot"] is None
        assert state["mode"] == "DELAYED_ANALYSIS" and state["declared_source_delay_seconds"] == 300


def test_denied_access_withdraws_snapshot_and_stops_polling(monkeypatch):
    calls = iter([parse_snapshot(body(), "3"), SeriesStateError("ACCESS_DENIED")])

    def fetch():
        next_call = next(calls)
        if isinstance(next_call, SeriesStateError):
            raise next_call
        return next_call

    observer = SeriesStateObserver("3", fetch)

    async def advance(seconds):
        assert seconds == 15 and observer.view().status == "ready"

    monkeypatch.setattr(series_state, "sleep", advance)
    asyncio.run(observer.poll())
    view = observer.view()
    assert view.status == "unavailable" and view.failure == "ACCESS_DENIED"
    assert view.snapshot is None and view.last_successful_fetch_at is None


def test_one_server_poll_serves_confirmed_view_to_multiple_readers(postgres):
    started = threading.Event()
    calls = []

    def observe():
        calls.append(1)
        started.set()
        return parse_snapshot(body(), "3")

    with TestClient(create_app(postgres.get_uri(), delayed_series=SeriesStateObserver("3", observe))) as api:
        assert started.wait(5)
        for _ in range(10):
            state = api.get(PATH).json()
            if state["status"] == "ready":
                break
        assert state["status"] == "ready"
        assert state["mode"] == "LOOPFEED" and state["declared_source_delay_seconds"] is None
        assert state["snapshot"]["games_observed"] == 1
        assert api.get(PATH).json()["revision"] == state["revision"] == 1
        assert calls == [1]
        rejected = api.get(PATH, headers={"Host": "example.invalid"})
        assert rejected.status_code == 403 and rejected.headers["Cache-Control"] == "no-store"
