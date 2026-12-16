"""Statistics: loads the user's recorded history and summarises it with `calc`.

Free users get `summary` (this week so far). Everything in `statistics` is premium
and gated by the router through the entitlement service.
"""

import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from enum import StrEnum

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.recurrence.engine import local_date, month_bounds, week_bounds
from app.modules.routine_activities.models import RecurrenceType, RoutineActivity
from app.modules.routine_execution.models import (
    OccurrenceStatus,
    RoutineCompletion,
    RoutineOccurrence,
)
from app.modules.routine_execution.service import sync_schedule, today_for, user_timezone
from app.modules.routines.models import Routine
from app.modules.statistics.calc import (
    Occ,
    OccState,
    Rate,
    Streak,
    day_streaks,
    days,
    heat_level,
    period_streaks,
    rate,
)
from app.modules.tasks.models import Task
from app.modules.tasks.placement import deadline_at


class StatsRange(StrEnum):
    WEEK = "week"  # the last 7 days, by day
    MONTH = "month"  # the last 4 weeks (28 days), by week


@dataclass(frozen=True)
class Window:
    start: date
    end: date


@dataclass(frozen=True)
class TrendPoint:
    window: Window
    routine: Rate
    tasks: int
    partial: bool


@dataclass(frozen=True)
class HeatDay:
    day: date
    rate: Rate
    level: int | None


@dataclass(frozen=True)
class ActivityStats:
    activity: RoutineActivity
    single_day: bool
    rate: Rate
    current_streak: Streak
    longest_streak: Streak
    # Single-day activities: the last 7 days, oldest first; None = nothing scheduled.
    history: list[tuple[date, OccState | None]]
    # Multi-day activities: periods met of the last 4 that are over, and the open one.
    recent_hit: Rate
    current_completed: int | None
    current_target: int | None


@dataclass(frozen=True)
class RoutineStats:
    routine: Routine
    rate: Rate
    activities: list[ActivityStats]


@dataclass(frozen=True)
class Statistics:
    range: StatsRange
    today: date
    window: Window
    previous: Window
    routine_rate: Rate
    previous_routine_rate: Rate
    tasks_completed: int
    previous_tasks_completed: int
    current_streak: Streak
    longest_streak: Streak
    month: Window
    heatmap: list[HeatDay]
    trend: list[TrendPoint]
    routines: list[RoutineStats]


@dataclass(frozen=True)
class Summary:
    today: date
    window: Window
    routine_rate: Rate
    tasks_completed: int


# --- loading -------------------------------------------------------------------------


def _today(db: Session, user_id: uuid.UUID) -> date:
    """Today for the user, with the schedule brought up to date first so that ended
    periods are recorded as missed."""
    today = today_for(db, user_id)
    sync_schedule(db, user_id, today)
    db.commit()
    return today


def _load_occurrences(db: Session, user_id: uuid.UUID, since: date | None = None) -> list[Occ]:
    occ_stmt = select(RoutineOccurrence, RoutineActivity.routine_id).join(
        RoutineActivity, RoutineActivity.id == RoutineOccurrence.activity_id
    )
    occ_stmt = occ_stmt.where(RoutineOccurrence.user_id == user_id)
    done_stmt = select(RoutineCompletion.occurrence_id, RoutineCompletion.completion_date).where(
        RoutineCompletion.user_id == user_id, RoutineCompletion.undone_at.is_(None)
    )
    if since is not None:
        occ_stmt = occ_stmt.where(RoutineOccurrence.period_end >= since)
        done_stmt = done_stmt.where(RoutineCompletion.completion_date >= since - timedelta(days=31))
    dates: dict[uuid.UUID, list[date]] = defaultdict(list)
    for occurrence_id, day in db.execute(done_stmt):
        dates[occurrence_id].append(day)
    return [
        Occ(
            activity_id=o.activity_id,
            routine_id=routine_id,
            start=o.period_start,
            end=o.period_end,
            scheduled_date=o.scheduled_date,
            target=o.target_count,
            completed=o.status == OccurrenceStatus.COMPLETED,
            missed=o.status == OccurrenceStatus.MISSED,
            completion_dates=tuple(sorted(dates[o.id])),
        )
        for o, routine_id in db.execute(occ_stmt).all()
    ]


def _task_completion_days(db: Session, user_id: uuid.UUID, since: date, tz: str) -> list[date]:
    """Local dates on which currently-completed tasks were finished (archived included)."""
    start = deadline_at(since, time(0), tz)
    completed_at: list[datetime] = list(
        db.scalars(
            select(Task.completed_at).where(
                Task.user_id == user_id, Task.completed_at.isnot(None), Task.completed_at >= start
            )
        )
    )
    return [local_date(tz, at) for at in completed_at]


def _count_in(task_days: list[date], window: Window) -> int:
    return sum(window.start <= d <= window.end for d in task_days)


# --- free summary --------------------------------------------------------------------


def summary(db: Session, user_id: uuid.UUID) -> Summary:
    """This week so far (Monday to today): overall routine completion and tasks done."""
    today = _today(db, user_id)
    window = Window(week_bounds(today)[0], today)
    occs = _load_occurrences(db, user_id, since=window.start)
    task_days = _task_completion_days(db, user_id, window.start, user_timezone(db, user_id))
    return Summary(
        today=today,
        window=window,
        routine_rate=rate(occs, window.start, window.end, today),
        tasks_completed=_count_in(task_days, window),
    )


# --- premium statistics --------------------------------------------------------------


def _windows(stats_range: StatsRange, today: date) -> tuple[Window, Window, list[Window]]:
    if stats_range == StatsRange.WEEK:
        points = [Window(d, d) for d in days(today - timedelta(days=6), today)]
    else:
        points = [
            Window(today - timedelta(days=27 - 7 * i), today - timedelta(days=21 - 7 * i))
            for i in range(4)
        ]
    span = (points[-1].end - points[0].start).days + 1
    current = Window(points[0].start, today)
    previous = Window(current.start - timedelta(days=span), current.start - timedelta(days=1))
    return current, previous, points


def _activity_stats(
    activity: RoutineActivity, occs: list[Occ], window: Window, today: date
) -> ActivityStats:
    # By the activity's current recurrence (its history may include an older one).
    single_day = activity.recurrence_type in (RecurrenceType.DAILY, RecurrenceType.WEEKDAYS)
    current, longest = period_streaks(occs, today)
    history: list[tuple[date, OccState | None]] = []
    recent_hit = Rate(0, 0)
    current_completed = current_target = None
    if single_day:
        by_day = {o.scheduled_date: o for o in occs if o.single_day}
        for d in days(today - timedelta(days=6), today):
            o = by_day.get(d)
            history.append((d, o.state(today) if o else None))
    else:
        over = [o for o in sorted(occs, key=lambda o: o.start) if o.end < today or o.completed]
        open_period = next((o for o in occs if o.start <= today <= o.end), None)
        recent = [o for o in over if o is not open_period][-4:]
        recent_hit = Rate(sum(o.completed for o in recent), len(recent))
        if open_period is not None:
            current_completed = len(open_period.completion_dates)
            current_target = open_period.target
    return ActivityStats(
        activity=activity,
        single_day=single_day,
        rate=rate(occs, window.start, window.end, today),
        current_streak=current,
        longest_streak=longest,
        history=history,
        recent_hit=recent_hit,
        current_completed=current_completed,
        current_target=current_target,
    )


def _routine_stats(
    db: Session, user_id: uuid.UUID, occs: list[Occ], window: Window, today: date
) -> list[RoutineStats]:
    """Active routines and activities, plus archived or paused ones that still have
    history in the window (kept in reports, flagged by `archived_at` / `is_active`)."""
    by_activity: dict[object, list[Occ]] = defaultdict(list)
    for o in occs:
        by_activity[o.activity_id].append(o)
    in_window = {
        o.activity_id for o in occs if window.start <= o.day <= window.end and o.counts(today)
    }
    rows = db.execute(
        select(Routine, RoutineActivity)
        .join(RoutineActivity, RoutineActivity.routine_id == Routine.id)
        .where(Routine.user_id == user_id)
        .order_by(
            Routine.archived_at.is_not(None),
            Routine.sort_order,
            Routine.created_at,
            RoutineActivity.archived_at.is_not(None),
            RoutineActivity.sort_order,
            RoutineActivity.created_at,
        )
    ).all()
    grouped: dict[uuid.UUID, tuple[Routine, list[ActivityStats]]] = {}
    for routine, activity in rows:
        current = routine.archived_at is None and activity.archived_at is None
        if not current and activity.id not in in_window:
            continue
        entry = grouped.setdefault(routine.id, (routine, []))
        entry[1].append(_activity_stats(activity, by_activity[activity.id], window, today))
    return [
        RoutineStats(
            routine=routine,
            rate=rate(
                [o for o in occs if o.routine_id == routine.id], window.start, window.end, today
            ),
            activities=activities,
        )
        for routine, activities in grouped.values()
    ]


def statistics(db: Session, user_id: uuid.UUID, stats_range: StatsRange) -> Statistics:
    today = _today(db, user_id)
    tz = user_timezone(db, user_id)
    window, previous, points = _windows(stats_range, today)
    month = Window(*month_bounds(today))
    occs = _load_occurrences(db, user_id)  # full history: streaks need it
    task_days = _task_completion_days(db, user_id, min(previous.start, month.start), tz)

    current_streak, longest_streak = day_streaks(occs, today)
    heatmap = []
    for d in days(month.start, month.end):
        r = rate(occs, d, d, today) if d <= today else Rate(0, 0)
        heatmap.append(HeatDay(d, r, heat_level(r)))
    trend = [
        TrendPoint(
            window=p,
            routine=rate(occs, p.start, p.end, today),
            tasks=_count_in(task_days, p),
            partial=p.end >= today,
        )
        for p in points
    ]
    return Statistics(
        range=stats_range,
        today=today,
        window=window,
        previous=previous,
        routine_rate=rate(occs, window.start, window.end, today),
        previous_routine_rate=rate(occs, previous.start, previous.end, today),
        tasks_completed=_count_in(task_days, window),
        previous_tasks_completed=_count_in(task_days, previous),
        current_streak=current_streak,
        longest_streak=longest_streak,
        month=month,
        heatmap=heatmap,
        trend=trend,
        routines=_routine_stats(db, user_id, occs, window, today),
    )
