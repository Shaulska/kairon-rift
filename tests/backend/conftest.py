from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from rift_oracle.app import create_app
from scripts.local_postgres import LocalPostgres


@pytest.fixture(scope="session")
def postgres(tmp_path_factory):
    with LocalPostgres(tmp_path_factory.mktemp("rift-postgres")) as database:
        yield database


@pytest.fixture
def client(postgres):
    with TestClient(create_app(postgres.get_uri())) as value:
        yield value


@pytest.fixture
def visible_clock(monkeypatch):
    """Supply independent evidence only to legacy positive controls, never the redacted regression."""
    from rift_oracle.fixture import DEFAULT_FIXTURE, SERIES_SOURCE

    timers = SERIES_SOURCE["team_timer_signals"]
    for profile in (DEFAULT_FIXTURE, "rehearsal-bo3-a"):
        monkeypatch.setitem(timers, profile, dict(timers["rehearsal-bo3-visible"]))
