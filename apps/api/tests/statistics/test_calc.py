"""Statistics rules on plain data (no database)."""

from datetime import date, timedelta

import pytest

from app.modules.statistics.calc import (
    Occ,
    OccState,
    Rate,
    day_streaks,
    heat_level,
    period_streaks,
    rate,
)

TODAY = date(2027, 1, 6)  # Wednesday


def daily(day: date, done: bool | None, activity: str = "read") -> Occ:
    """done=None: still open."""
    return Occ(
        activity_id=activity,
        routine_id="r",
        start=day,
        end=day,
        scheduled_date=day,
        target=1,
        completed=bool(done),
        missed=done is False,
        completion_dates=(day,) if done else (),
    )


def weekly(monday: date, target: int, dates: list[date], ended: bool) -> Occ:
    return Occ(
        activity_id="gym",
        routine_id="r",
        start=monday,
        end=monday + timedelta(days=6),
        scheduled_date=None,
        target=target,
        completed=len(dates) >= target,
        missed=ended and len(dates) < target,
        completion_dates=tuple(sorted(dates)),
    )


def d(n: int) -> date:
    """Days relative to TODAY."""
    return TODAY + timedelta(days=n)


def test_nothing_expected_is_not_zero_percent() -> None:
    assert rate([], d(-6), TODAY, TODAY).value is None
    assert heat_level(Rate(0, 0)) is None


def test_unplanned_days_dont_count() -> None:
    # Selected weekdays: only the scheduled days are in the record.
    occs = [daily(d(-5), True), daily(d(-3), False)]
    assert rate(occs, d(-6), TODAY, TODAY) == Rate(1, 2)


def test_flexible_week_counts_once_on_the_day_its_target_is_met() -> None:
    week = date(2027, 1, 4)
    met = weekly(week, 2, [date(2027, 1, 4), date(2027, 1, 5)], ended=False)
    assert met.day == date(2027, 1, 5)
    assert rate([met], date(2027, 1, 5), date(2027, 1, 5), TODAY) == Rate(1, 1)
    # Its rest days carry nothing, so they aren't failures.
    assert rate([met], date(2027, 1, 6), date(2027, 1, 6), TODAY) == Rate(0, 0)


def test_open_flexible_week_isnt_counted_until_it_is_met_or_ends() -> None:
    week = date(2027, 1, 4)
    open_week = weekly(week, 3, [date(2027, 1, 4)], ended=False)
    assert rate([open_week], week, TODAY, TODAY) == Rate(0, 0)
    assert open_week.state(TODAY) == OccState.PENDING


def test_missed_week_counts_on_its_last_day() -> None:
    week = date(2026, 12, 28)
    missed = weekly(week, 3, [date(2026, 12, 29)], ended=True)
    assert missed.day == date(2027, 1, 3)
    assert rate([missed], date(2027, 1, 3), date(2027, 1, 3), TODAY) == Rate(0, 1)


def test_today_counts_as_not_done_yet_but_doesnt_break_streaks() -> None:
    occs = [daily(d(-2), True), daily(d(-1), True), daily(TODAY, None)]
    assert rate(occs, TODAY, TODAY, TODAY) == Rate(0, 1)
    current, longest = day_streaks(occs, TODAY)
    assert (current.length, current.start, current.end) == (2, d(-2), d(-1))
    assert longest == current


def test_finishing_today_extends_the_streak() -> None:
    occs = [daily(d(-1), True), daily(TODAY, True)]
    assert day_streaks(occs, TODAY)[0].length == 2


def test_day_streak_skips_days_with_nothing_scheduled_and_breaks_on_a_miss() -> None:
    occs = [
        daily(d(-9), True),
        daily(d(-8), True),
        daily(d(-7), True),
        daily(d(-6), False),
        daily(d(-4), True),  # d(-5) had nothing scheduled
        daily(d(-2), True),  # d(-3) neither
        daily(d(-1), True),
    ]
    current, longest = day_streaks(occs, TODAY)
    assert (current.length, current.start) == (3, d(-4))
    assert (longest.length, longest.start, longest.end) == (3, d(-9), d(-7))


def test_day_streak_needs_every_activity_that_day() -> None:
    occs = [
        daily(d(-2), True),
        daily(d(-1), True),
        daily(d(-1), False, activity="meditate"),
    ]
    assert day_streaks(occs, TODAY)[0].length == 0
    assert day_streaks(occs, TODAY)[1].length == 1


def test_day_streaks_ignore_flexible_goals() -> None:
    occs = [
        daily(d(-1), True),
        weekly(date(2026, 12, 28), 3, [], ended=True),  # missed, but measured per week
    ]
    assert day_streaks(occs, TODAY)[0].length == 1


def test_period_streaks_count_weeks_and_skip_the_open_one() -> None:
    weeks = [
        weekly(date(2026, 12, 14), 2, [date(2026, 12, 14), date(2026, 12, 16)], ended=True),
        weekly(date(2026, 12, 21), 2, [date(2026, 12, 22)], ended=True),
        weekly(date(2026, 12, 28), 2, [date(2026, 12, 28), date(2026, 12, 30)], ended=True),
        weekly(date(2027, 1, 4), 2, [], ended=False),
    ]
    current, longest = period_streaks(weeks, TODAY)
    assert (current.length, longest.length) == (1, 1)


@pytest.mark.parametrize(
    ("completed", "expected", "level"),
    [(0, 0, None), (0, 2, 0), (1, 3, 1), (1, 2, 2), (2, 3, 2), (3, 4, 3), (2, 2, 4)],
)
def test_heat_levels(completed: int, expected: int, level: int | None) -> None:
    assert heat_level(Rate(completed, expected)) == level
