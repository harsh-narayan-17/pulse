import datetime as dt
import uuid

from app.common.schemas import APIModel
from app.modules.recurrence.schemas import Recurrence, recurrence_from_db
from app.modules.statistics.calc import OccState, Rate, Streak
from app.modules.statistics.service import (
    ActivityStats,
    RoutineStats,
    Statistics,
    StatsRange,
    Summary,
    Window,
)


class WindowOut(APIModel):
    start: dt.date
    end: dt.date

    @classmethod
    def of(cls, w: Window) -> "WindowOut":
        return cls(start=w.start, end=w.end)


class RateOut(APIModel):
    completed: int
    expected: int
    # completed / expected, 0..1; null when nothing was expected (not enough history).
    rate: float | None

    @classmethod
    def of(cls, r: Rate) -> "RateOut":
        return cls(completed=r.completed, expected=r.expected, rate=r.value)


class StreakOut(APIModel):
    length: int
    start: dt.date | None
    end: dt.date | None

    @classmethod
    def of(cls, s: Streak) -> "StreakOut":
        return cls(length=s.length, start=s.start, end=s.end)


class SummaryOut(APIModel):
    """Free plan: this week so far."""

    today: dt.date
    window: WindowOut
    routine_completion: RateOut
    tasks_completed: int

    @classmethod
    def of(cls, s: Summary) -> "SummaryOut":
        return cls(
            today=s.today,
            window=WindowOut.of(s.window),
            routine_completion=RateOut.of(s.routine_rate),
            tasks_completed=s.tasks_completed,
        )


class HeatDayOut(APIModel):
    date: dt.date
    # 0-4; null when nothing was expected (or the day hasn't happened).
    level: int | None
    completed: int
    expected: int


class TrendPointOut(APIModel):
    window: WindowOut
    routine_completion: RateOut
    tasks_completed: int
    # The point includes today, which is still in progress.
    partial: bool


class HistoryDayOut(APIModel):
    date: dt.date
    # null = nothing scheduled that day.
    state: OccState | None


class ActivityStatsOut(APIModel):
    id: uuid.UUID
    name: str
    icon: str | None
    recurrence: Recurrence
    is_active: bool
    archived: bool
    # "day": measured per scheduled day (daily, weekdays);
    # "period": per week or month (N times a week, weekly, monthly).
    measure: str
    completion: RateOut
    current_streak: StreakOut
    longest_streak: StreakOut
    history: list[HistoryDayOut]
    recent_periods: RateOut
    current_completed: int | None
    current_target: int | None

    @classmethod
    def of(cls, a: ActivityStats) -> "ActivityStatsOut":
        activity = a.activity
        return cls(
            id=activity.id,
            name=activity.name,
            icon=activity.icon,
            recurrence=recurrence_from_db(activity.recurrence_type, activity.recurrence_config),
            is_active=activity.is_active,
            archived=activity.archived_at is not None,
            measure="day" if a.single_day else "period",
            completion=RateOut.of(a.rate),
            current_streak=StreakOut.of(a.current_streak),
            longest_streak=StreakOut.of(a.longest_streak),
            history=[HistoryDayOut(date=d, state=s) for d, s in a.history],
            recent_periods=RateOut.of(a.recent_hit),
            current_completed=a.current_completed,
            current_target=a.current_target,
        )


class RoutineStatsOut(APIModel):
    id: uuid.UUID
    name: str
    archived: bool
    completion: RateOut
    activities: list[ActivityStatsOut]

    @classmethod
    def of(cls, r: RoutineStats) -> "RoutineStatsOut":
        return cls(
            id=r.routine.id,
            name=r.routine.name,
            archived=r.routine.archived_at is not None,
            completion=RateOut.of(r.rate),
            activities=[ActivityStatsOut.of(a) for a in r.activities],
        )


class StatisticsOut(APIModel):
    """Premium: history, trends, streaks and per-routine/activity statistics."""

    range: StatsRange
    today: dt.date
    window: WindowOut
    previous_window: WindowOut
    routine_completion: RateOut
    previous_routine_completion: RateOut
    tasks_completed: int
    previous_tasks_completed: int
    current_streak: StreakOut
    longest_streak: StreakOut
    month: WindowOut
    heatmap: list[HeatDayOut]
    trend: list[TrendPointOut]
    routines: list[RoutineStatsOut]

    @classmethod
    def of(cls, s: Statistics) -> "StatisticsOut":
        return cls(
            range=s.range,
            today=s.today,
            window=WindowOut.of(s.window),
            previous_window=WindowOut.of(s.previous),
            routine_completion=RateOut.of(s.routine_rate),
            previous_routine_completion=RateOut.of(s.previous_routine_rate),
            tasks_completed=s.tasks_completed,
            previous_tasks_completed=s.previous_tasks_completed,
            current_streak=StreakOut.of(s.current_streak),
            longest_streak=StreakOut.of(s.longest_streak),
            month=WindowOut.of(s.month),
            heatmap=[
                HeatDayOut(
                    date=h.day, level=h.level, completed=h.rate.completed, expected=h.rate.expected
                )
                for h in s.heatmap
            ],
            trend=[
                TrendPointOut(
                    window=WindowOut.of(p.window),
                    routine_completion=RateOut.of(p.routine),
                    tasks_completed=p.tasks,
                    partial=p.partial,
                )
                for p in s.trend
            ],
            routines=[RoutineStatsOut.of(r) for r in s.routines],
        )
