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
