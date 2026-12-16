from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo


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
