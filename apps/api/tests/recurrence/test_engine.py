"""Unit tests for the pure recurrence engine (no database)."""

from datetime import UTC, date, datetime

import pytest

from app.modules.recurrence.engine import (
    Period,
    local_date,
    month_bounds,
    period_containing,
    periods_between,
    week_bounds,
)
from app.modules.recurrence.schemas import (
    DailyRecurrence,
    MonthlyRecurrence,
    TimesPerWeekRecurrence,
    WeekdaysRecurrence,
    WeeklyRecurrence,
)

MON = date(2027, 1, 4)  # a Monday
SUN = date(2027, 1, 10)


# --- calendar boundaries ------------------------------------------------------------


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (MON, (MON, SUN)),
        (date(2027, 1, 7), (MON, SUN)),
        (SUN, (MON, SUN)),  # Sunday closes the week; it doesn't start one
        (date(2027, 1, 11), (date(2027, 1, 11), date(2027, 1, 17))),
        (date(2026, 12, 31), (date(2026, 12, 28), date(2027, 1, 3))),  # across a year
    ],
)
def test_weeks_run_monday_to_sunday(day: date, expected: tuple[date, date]) -> None:
    assert week_bounds(day) == expected


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (date(2027, 1, 15), (date(2027, 1, 1), date(2027, 1, 31))),
        (date(2027, 2, 10), (date(2027, 2, 1), date(2027, 2, 28))),
        (date(2028, 2, 10), (date(2028, 2, 1), date(2028, 2, 29))),  # leap year
        (date(2027, 4, 30), (date(2027, 4, 1), date(2027, 4, 30))),
        (date(2027, 12, 31), (date(2027, 12, 1), date(2027, 12, 31))),
    ],
)
def test_months_are_calendar_months(day: date, expected: tuple[date, date]) -> None:
    assert month_bounds(day) == expected


# --- one period per day/week/month -------------------------------------------------


def test_daily_is_one_period_per_day() -> None:
    assert period_containing(DailyRecurrence(), MON) == Period(MON, MON, MON, 1)
    periods = periods_between(DailyRecurrence(), MON, SUN)
    assert [p.scheduled_date for p in periods] == [date(2027, 1, d) for d in range(4, 11)]


def test_selected_weekdays_only_on_those_days() -> None:
    gym = WeekdaysRecurrence(weekdays=[1, 3, 6])  # Mon, Wed, Sat
    assert period_containing(gym, date(2027, 1, 5)) is None  # Tuesday
    periods = periods_between(gym, MON, date(2027, 1, 17))
    assert [p.scheduled_date for p in periods] == [
        date(2027, 1, 4),
        date(2027, 1, 6),
        date(2027, 1, 9),
        date(2027, 1, 11),
        date(2027, 1, 13),
        date(2027, 1, 16),
    ]
    assert all(p.start == p.end == p.scheduled_date and p.target_count == 1 for p in periods)


def test_times_per_week_is_one_weekly_target() -> None:
    gym = TimesPerWeekRecurrence(target_count=3)
    assert period_containing(gym, date(2027, 1, 8)) == Period(MON, SUN, None, 3)
    periods = periods_between(gym, MON, date(2027, 1, 24))
    assert [(p.start, p.end, p.target_count) for p in periods] == [
        (date(2027, 1, 4), date(2027, 1, 10), 3),
        (date(2027, 1, 11), date(2027, 1, 17), 3),
        (date(2027, 1, 18), date(2027, 1, 24), 3),
    ]


@pytest.mark.parametrize(
    ("start", "expected_target"),
    [
        (MON, 3),
        (date(2027, 1, 8), 3),  # Friday: 3 days left
        (date(2027, 1, 9), 2),  # Saturday: only 2 days left
        (SUN, 1),
    ],
)
def test_first_week_target_is_capped_to_days_left(start: date, expected_target: int) -> None:
    [first] = periods_between(TimesPerWeekRecurrence(target_count=3), start, SUN)
    assert first.target_count == expected_target


def test_weekly_and_monthly_are_once_per_period() -> None:
    weekly = periods_between(WeeklyRecurrence(), date(2027, 1, 6), date(2027, 1, 20))
    assert [(p.start, p.end, p.target_count) for p in weekly] == [
        (date(2027, 1, 4), date(2027, 1, 10), 1),
        (date(2027, 1, 11), date(2027, 1, 17), 1),
        (date(2027, 1, 18), date(2027, 1, 24), 1),
    ]
    assert all(p.scheduled_date is None for p in weekly)

    monthly = periods_between(MonthlyRecurrence(), date(2027, 11, 20), date(2028, 2, 5))
    assert [(p.start, p.end) for p in monthly] == [
        (date(2027, 11, 1), date(2027, 11, 30)),
        (date(2027, 12, 1), date(2027, 12, 31)),
        (date(2028, 1, 1), date(2028, 1, 31)),
        (date(2028, 2, 1), date(2028, 2, 29)),
    ]


def test_empty_range() -> None:
    assert periods_between(DailyRecurrence(), SUN, MON) == []


# --- local dates: user timezone, not UTC -------------------------------------------


def utc(*args: int) -> datetime:
    return datetime(*args, tzinfo=UTC)  # type: ignore[misc, arg-type]


@pytest.mark.parametrize(
    ("timezone", "instant", "expected"),
    [
        # Kolkata is UTC+5:30: the day changes at 18:30 UTC, not at UTC midnight.
        ("Asia/Kolkata", utc(2027, 1, 4, 18, 29), date(2027, 1, 4)),
        ("Asia/Kolkata", utc(2027, 1, 4, 18, 30), date(2027, 1, 5)),
        # Los Angeles is behind UTC: still the 4th locally when UTC is already the 5th.
        ("America/Los_Angeles", utc(2027, 1, 5, 7, 59), date(2027, 1, 4)),
        ("America/Los_Angeles", utc(2027, 1, 5, 8, 0), date(2027, 1, 5)),
        # Auckland is ahead of UTC: already the 5th locally.
        ("Pacific/Auckland", utc(2027, 1, 4, 11, 0), date(2027, 1, 5)),
        ("UTC", utc(2027, 1, 4, 23, 59), date(2027, 1, 4)),
        ("Not/AZone", utc(2027, 1, 4, 23, 59), date(2027, 1, 4)),  # falls back to UTC
    ],
)
def test_local_date(timezone: str, instant: datetime, expected: date) -> None:
    assert local_date(timezone, instant) == expected


@pytest.mark.parametrize(
    ("instant", "expected"),
    [
        # Spring forward, New York, Sun 14 Mar 2027: midnight is 05:00 UTC before the
        # change and 04:00 UTC after it.
        (utc(2027, 3, 14, 4, 59), date(2027, 3, 13)),
        (utc(2027, 3, 14, 5, 0), date(2027, 3, 14)),
        (utc(2027, 3, 15, 3, 59), date(2027, 3, 14)),
        (utc(2027, 3, 15, 4, 0), date(2027, 3, 15)),
        # Fall back, Sun 7 Nov 2027: the 25-hour day ends at 05:00 UTC on the 8th.
        (utc(2027, 11, 7, 3, 59), date(2027, 11, 6)),
        (utc(2027, 11, 7, 4, 0), date(2027, 11, 7)),
        (utc(2027, 11, 8, 4, 59), date(2027, 11, 7)),
        (utc(2027, 11, 8, 5, 0), date(2027, 11, 8)),
    ],
)
def test_day_boundaries_follow_dst(instant: datetime, expected: date) -> None:
    assert local_date("America/New_York", instant) == expected


def test_a_dst_week_is_still_seven_local_days() -> None:
    dst_day = date(2027, 3, 14)
    assert week_bounds(dst_day) == (date(2027, 3, 8), date(2027, 3, 14))
    assert len(periods_between(DailyRecurrence(), date(2027, 3, 8), dst_day)) == 7
