"""Statistics arithmetic: pure functions over recorded periods and completions.

Nothing here reads the clock or the database. `service.py` loads the user's history
and passes it in, so every rule is unit-testable.

Rules (PRD §3.5, Phase 8):
- Statistics come from recorded periods (routine_occurrences) and live completions,
  never from current checkbox state.
- Each expected period counts on one day, its *attributed day*:
  - a single-day period (daily, selected weekdays): its scheduled date;
  - a multi-day period (N times a week, weekly, monthly): the day its target was
    reached if completed, otherwise its last day (when it is missed).
  Days with nothing expected are never counted, so a "3 times a week" activity is
  not penalised for the days it wasn't done.
- A period still open is counted only on its attributed day once that day arrives
  (today's daily items count as "not done yet"; a weekly goal counts when met or
  when the week ends).
- A rate with nothing expected is None ("not enough history"), never 0%.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import StrEnum


class OccState(StrEnum):
    DONE = "done"
    MISSED = "missed"
    PENDING = "pending"


@dataclass(frozen=True)
class Occ:
    """One recorded period of an activity."""

    activity_id: object
    routine_id: object
    start: date
    end: date
    scheduled_date: date | None
    target: int
    completed: bool
    missed: bool
    # Live completion dates (undone ones excluded), ascending.
    completion_dates: tuple[date, ...] = field(default=())

    @property
    def single_day(self) -> bool:
        return self.scheduled_date is not None

    @property
    def day(self) -> date:
        """The attributed day (see module docstring)."""
        if self.completed and len(self.completion_dates) >= self.target:
            return min(self.completion_dates[self.target - 1], self.end)
        return self.scheduled_date or self.end

    def state(self, today: date) -> OccState:
        if self.completed:
            return OccState.DONE
        if self.missed or self.end < today:
            return OccState.MISSED
        return OccState.PENDING

    def counts(self, today: date) -> bool:
        """Whether this period is part of the record as of `today`."""
        return self.day <= today


@dataclass(frozen=True)
class Rate:
    completed: int
    expected: int

    @property
    def value(self) -> float | None:
        return self.completed / self.expected if self.expected else None


def rate(occs: Iterable[Occ], start: date, end: date, today: date) -> Rate:
    """Completion rate of the periods attributed to `start..end` (up to today)."""
    counted = [o for o in occs if start <= o.day <= end and o.counts(today)]
    return Rate(sum(o.completed for o in counted), len(counted))


# --- streaks -------------------------------------------------------------------------


@dataclass(frozen=True)
class Streak:
    length: int = 0
    start: date | None = None
    end: date | None = None


def _day_results(occs: Iterable[Occ], today: date) -> list[tuple[date, bool]]:
    """Per day with single-day periods: whether all of them were done. Today is left
    out while anything in it is still open (it can't break a streak yet)."""
    by_day: dict[date, list[Occ]] = {}
    for o in occs:
        if o.single_day and o.counts(today):
            by_day.setdefault(o.day, []).append(o)
    results = []
    for day in sorted(by_day):
        items = by_day[day]
        all_done = all(o.completed for o in items)
        if day == today and not all_done and not any(o.missed for o in items):
            continue
        results.append((day, all_done))
    return results


def _runs(results: Sequence[tuple[date, bool]]) -> tuple[Streak, Streak]:
    """(current, longest) runs of successes; the current run is the trailing one."""
    longest = Streak()
    run = Streak()
    for day, ok in results:
        if ok:
            run = Streak(run.length + 1, run.start or day, day)
            if run.length > longest.length:
                longest = run
        else:
            run = Streak()
    return run, longest


def day_streaks(occs: Iterable[Occ], today: date) -> tuple[Streak, Streak]:
    """Consecutive *scheduled* days on which every single-day activity was done.
    Days with nothing scheduled are skipped, not counted as breaks. Flexible and
    weekly/monthly goals are measured per period instead (see `period_streaks`)."""
    return _runs(_day_results(occs, today))


def period_streaks(occs: Iterable[Occ], today: date) -> tuple[Streak, Streak]:
    """For one activity: consecutive periods completed (days for single-day
    activities, weeks or months otherwise). An open period doesn't break the run."""
    results = []
    for o in sorted(occs, key=lambda o: o.start):
        state = o.state(today)
        if state == OccState.PENDING:
            continue
        results.append((o.day, state == OccState.DONE))
    return _runs(results)


# --- heatmap -------------------------------------------------------------------------


def heat_level(r: Rate) -> int | None:
    """0-4 for the month heatmap; None when nothing was expected that day."""
    value = r.value
    if value is None:
        return None
    if value == 0:
        return 0
    if value < 0.5:
        return 1
    if value < 0.75:
        return 2
    if value < 1:
        return 3
    return 4


def days(start: date, end: date) -> list[date]:
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]
