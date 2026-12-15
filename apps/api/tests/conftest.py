import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

# Point the app at the dedicated test database *before* app modules are imported.
os.environ["ENVIRONMENT"] = "test"
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://pulse:pulse@localhost:5433/pulse_test"
)

from app.main import create_app


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app()) as test_client:
        yield test_client
