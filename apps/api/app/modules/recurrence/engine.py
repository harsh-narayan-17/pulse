"""The recurrence engine: pure, deterministic period arithmetic.

Everything here works on *local calendar dates* in the user's timezone. Nothing reads
the clock or the database, so every rule can be unit-tested in isolation and the same
answer comes back every time. Persistence (occurrences, completions) lives in
`app.modules.routine_execution`; the frontend never calculates schedules itself.

Rules (PRD §3.2):
- Weeks run Monday to Sunday; months are calendar months.
- daily / weekdays: one period per scheduled day.
- times_per_week: one period per week with a target of N completions, on any days.
- weekly / monthly: one period per week / month, done once on any day.
"""

import calendar
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.modules.recurrence.schemas import (
    DailyRecurrence,
    MonthlyRecurrence,
    Recurrence,
    TimesPerWeekRecurrence,
    WeekdaysRecurrence,
    WeeklyRecurrence,
)


@dataclass(frozen=True)
class Period:
    """One expected period of an activity, as inclusive local dates."""

    start: date
    end: date
    # Set for single-day periods (daily, weekdays); None when any day in the period counts.
    scheduled_date: date | None
    target_count: int

    def contains(self, day: date) -> bool:
        return self.start <= day <= self.end


def zone(timezone: str) -> ZoneInfo:
    """The user's IANA zone. Falls back to UTC for an unknown name rather than failing
    a read; names are validated when the profile is saved."""
    try:
        return ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def local_date(timezone: str, instant: datetime) -> date:
    """The calendar date at `instant` (an aware datetime) in `timezone`. DST is handled
    by zoneinfo: the date only changes at local midnight, never at UTC midnight."""
    return instant.astimezone(zone(timezone)).date()


def week_bounds(day: date) -> tuple[date, date]:
    monday = day - timedelta(days=day.isoweekday() - 1)
    return monday, monday + timedelta(days=6)


def month_bounds(day: date) -> tuple[date, date]:
    last = calendar.monthrange(day.year, day.month)[1]
    return day.replace(day=1), day.replace(day=last)


def period_containing(recurrence: Recurrence, day: date) -> Period | None:
    """The period that `day` belongs to, or None if the activity isn't scheduled then."""
    match recurrence:
        case DailyRecurrence():
            return Period(day, day, day, 1)
        case WeekdaysRecurrence(weekdays=weekdays):
            return Period(day, day, day, 1) if day.isoweekday() in weekdays else None
        case TimesPerWeekRecurrence(target_count=target):
            start, end = week_bounds(day)
            return Period(start, end, None, target)
        case WeeklyRecurrence():
            start, end = week_bounds(day)
            return Period(start, end, None, 1)
        case MonthlyRecurrence():
            start, end = month_bounds(day)
            return Period(start, end, None, 1)
    raise ValueError(f"Unsupported recurrence: {recurrence!r}")  # pragma: no cover


def _days(start: date, end: date) -> Iterator[date]:
    day = start
    while day <= end:
        yield day
        day += timedelta(days=1)


def periods_between(recurrence: Recurrence, start: date, end: date) -> list[Period]:
    """Every period with at least one scheduled day in `start..end`, in order.

    `start` is when the activity begins to be expected (created, resumed or rescheduled).
    A period that is already under way at `start` gets a target capped to the days left
    in it, so "3 times a week" created on a Saturday expects 2, not 3.
    """
    periods: list[Period] = []
    for day in _days(start, end):
        period = period_containing(recurrence, day)
        if period is None or (periods and periods[-1].start == period.start):
            continue
        available = (period.end - max(period.start, start)).days + 1
        if period.target_count > available:
            period = Period(period.start, period.end, period.scheduled_date, available)
        periods.append(period)
    return periods
