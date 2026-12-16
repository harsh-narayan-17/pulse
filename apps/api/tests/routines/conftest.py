import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import Engine, delete
from sqlalchemy.orm import Session

from app.modules.users.models import User
from tests.factories import make_user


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


class Clock:
    """The clock the recurrence/execution code reads (`app.common.time.utcnow`).

    Auth keeps the real clock, so moving days ahead doesn't expire the test session.
    """

    def __init__(self) -> None:
        self.now = datetime(2027, 1, 4, 6, 30, tzinfo=UTC)  # Monday, 12:00 in Kolkata

    def set_local(self, timezone: str, *args: int) -> None:
        """Set the clock to a wall-clock time, e.g. ("Asia/Kolkata", 2027, 1, 4, 23, 59)."""
        self.now = datetime(*args, tzinfo=ZoneInfo(timezone)).astimezone(UTC)  # type: ignore[misc, arg-type]

    def advance(self, days: int = 0, hours: int = 0, minutes: int = 0) -> None:
        self.now += timedelta(days=days, hours=hours, minutes=minutes)


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    frozen = Clock()
    monkeypatch.setattr("app.common.time.utcnow", lambda: frozen.now)
    return frozen
