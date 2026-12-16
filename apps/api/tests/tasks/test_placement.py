"""Unit tests for derived task placement (no database)."""

from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

import pytest

from app.modules.tasks.models import Task, TaskBucket, TaskStatus
from app.modules.tasks.placement import Clock, deadline_at, place

KOLKATA = "Asia/Kolkata"
# Monday 4 Jan 2027, 12:00 in Kolkata.
NOON = Clock(KOLKATA, datetime(2027, 1, 4, 6, 30, tzinfo=UTC))


def local(tz: str, *args: int) -> datetime:
    return datetime(*args, tzinfo=ZoneInfo(tz)).astimezone(UTC)  # type: ignore[misc, arg-type]


def task(**fields: object) -> Task:
    fields.setdefault("status", TaskStatus.PENDING)
    return Task(**fields)


@pytest.mark.parametrize("bucket", list(TaskBucket))
def test_undated_tasks_stay_in_their_bucket(bucket: TaskBucket) -> None:
    a_week_later = Clock(KOLKATA, local(KOLKATA, 2027, 1, 11, 12, 0))
    for clock in (NOON, a_week_later):
        p = place(task(manual_bucket=bucket), clock)
        assert (p.bucket, p.is_backlog, p.is_overdue) == (bucket, False, False)


@pytest.mark.parametrize(
    ("due", "bucket", "backlog"),
    [
        (date(2027, 1, 3), TaskBucket.TODAY, True),  # yesterday, unfinished
        (date(2026, 12, 1), TaskBucket.TODAY, True),
        (date(2027, 1, 4), TaskBucket.TODAY, False),
        (date(2027, 1, 5), TaskBucket.TOMORROW, False),
        (date(2027, 1, 6), TaskBucket.SOMEDAY, False),  # later: Someday, with its date
    ],
)
def test_date_only_tasks_follow_their_date(due: date, bucket: TaskBucket, backlog: bool) -> None:
    p = place(task(due_date=due), NOON)
    assert (p.bucket, p.is_backlog, p.is_overdue, p.due_date) == (bucket, backlog, backlog, due)


def test_completed_past_tasks_are_not_backlog() -> None:
    p = place(task(due_date=date(2027, 1, 3), status=TaskStatus.COMPLETED), NOON)
    assert (p.bucket, p.is_backlog, p.is_overdue) == (TaskBucket.TODAY, False, False)


def test_tomorrow_becomes_today_at_local_midnight() -> None:
    t = task(due_date=date(2027, 1, 5))
    assert (
        place(t, Clock(KOLKATA, local(KOLKATA, 2027, 1, 4, 23, 59))).bucket == TaskBucket.TOMORROW
    )
    assert place(t, Clock(KOLKATA, local(KOLKATA, 2027, 1, 5, 0, 0))).bucket == TaskBucket.TODAY


def test_timed_tasks_use_the_local_date_of_the_instant() -> None:
    # 01:00 on the 5th in Kolkata is still the 4th in UTC: it's tomorrow for this user.
    t = task(due_at=local(KOLKATA, 2027, 1, 5, 1, 0))
    p = place(t, NOON)
    assert (p.bucket, p.due_date, p.due_time) == (TaskBucket.TOMORROW, date(2027, 1, 5), time(1, 0))


def test_a_timed_task_is_overdue_after_its_time_but_not_backlog_until_tomorrow() -> None:
    t = task(due_at=local(KOLKATA, 2027, 1, 4, 9, 30))
    p = place(t, NOON)
    assert (p.bucket, p.is_backlog, p.is_overdue) == (TaskBucket.TODAY, False, True)
    next_day = place(t, Clock(KOLKATA, local(KOLKATA, 2027, 1, 5, 8, 0)))
    assert (next_day.bucket, next_day.is_backlog) == (TaskBucket.TODAY, True)


def test_same_instant_in_another_timezone() -> None:
    t = task(due_at=local(KOLKATA, 2027, 1, 4, 23, 0))  # 17:30 UTC
    assert place(t, NOON).bucket == TaskBucket.TODAY
    # Same moment for someone in Los Angeles: it's 3 Jan 22:30, and the task is due
    # 4 Jan 09:30 their time, i.e. tomorrow.
    la = place(t, Clock("America/Los_Angeles", NOON.now))
    assert (la.bucket, la.due_time) == (TaskBucket.TOMORROW, time(9, 30))


@pytest.mark.parametrize(
    ("tz", "day", "at", "expected"),
    [
        (KOLKATA, date(2027, 1, 4), time(9, 30), datetime(2027, 1, 4, 4, 0, tzinfo=UTC)),
        ("America/New_York", date(2027, 1, 4), time(9, 0), datetime(2027, 1, 4, 14, 0, tzinfo=UTC)),
        ("America/New_York", date(2027, 7, 4), time(9, 0), datetime(2027, 7, 4, 13, 0, tzinfo=UTC)),
        # 02:30 doesn't exist on 14 Mar 2027 in New York (clocks jump 02:00 -> 03:00).
        (
            "America/New_York",
            date(2027, 3, 14),
            time(2, 30),
            datetime(2027, 3, 14, 7, 30, tzinfo=UTC),
        ),
    ],
)
def test_deadline_at(tz: str, day: date, at: time, expected: datetime) -> None:
    assert deadline_at(day, at, tz) == expected
