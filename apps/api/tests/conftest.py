import os
import uuid
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, delete
from sqlalchemy.orm import Session

# Point the app at the dedicated test database *before* app modules are imported.
os.environ["ENVIRONMENT"] = "test"
os.environ["EMAIL_BACKEND"] = "memory"
os.environ["FORWARDED_HOPS"] = "0"
os.environ["PASSWORD_RESET_MIN_SECONDS"] = "0"
os.environ["PROXY_SECRET"] = ""
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://pulse:pulse@localhost:5433/pulse_test"
)

from app.core.database import get_db
from app.core.email import memory_sender
from app.core.rate_limit import limiter
from app.main import create_app
from app.modules.users.models import User
from tests.clock import Clock
from tests.factories import make_user

API_ROOT = Path(__file__).resolve().parents[1]


def alembic_config() -> Config:
    config = Config(str(API_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(API_ROOT / "alembic"))
    config.set_main_option("sqlalchemy.url", os.environ["DATABASE_URL"])
    return config


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """Test database migrated from scratch once per test run."""
    config = alembic_config()
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    test_engine = create_engine(os.environ["DATABASE_URL"])
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    """A session whose work is rolled back after each test.

    Code under test may call commit()/rollback(); with `create_savepoint` those act on
    a SAVEPOINT inside the outer transaction, which is always rolled back.
    """
    with engine.connect() as connection:
        transaction = connection.begin()
        session = Session(bind=connection, join_transaction_mode="create_savepoint")
        try:
            yield session
        finally:
            session.close()
            transaction.rollback()


@pytest.fixture
def app(db: Session) -> FastAPI:
    application = create_app()
    application.dependency_overrides[get_db] = lambda: db
    return application


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def make_client(app: FastAPI) -> Iterator[Callable[[], TestClient]]:
    """Factory for extra clients (separate cookie jars = separate browsers/devices)."""
    clients: list[TestClient] = []

    def factory() -> TestClient:
        test_client = TestClient(app)
        test_client.__enter__()
        clients.append(test_client)
        return test_client

    yield factory
    for test_client in clients:
        test_client.__exit__(None, None, None)


@pytest.fixture(autouse=True)
def _isolate_global_state(engine: Engine) -> Iterator[None]:
    # Depends on `engine` so the schema (including rate_limit_hits) exists first.
    limiter.reset()
    memory_sender.outbox.clear()
    yield
    limiter.reset()
    memory_sender.outbox.clear()


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    """Freeze the clock that routine execution and tasks read (see tests/clock.py)."""
    frozen = Clock()
    monkeypatch.setattr("app.common.time.utcnow", lambda: frozen.now)
    return frozen


@pytest.fixture
def committed_user(engine: Engine) -> Iterator[uuid.UUID]:
    """A user committed outside the per-test transaction, for real concurrency."""
    with Session(engine) as session:
        user = make_user(session)
        session.commit()
        user_id = user.id
    yield user_id
    with Session(engine) as session:
        session.execute(delete(User).where(User.id == user_id))
        session.commit()
