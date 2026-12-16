"""Routine execution: occurrences, completions, reopen, and the daily agenda.

How the schedule is kept without a cron job
-------------------------------------------
Each activity records `scheduled_through`, the last local date whose periods exist in
routine_occurrences. Whenever a user's routines are read or changed, `sync_schedule`
writes the periods for the days since then (up to today) using the recurrence engine,
and marks periods that ended without reaching their target as `missed`. Running it twice
is harmless: inserts use ON CONFLICT DO NOTHING on (activity_id, period_start, period_end).

Pausing, archiving and rescheduling first bring the schedule up to date under the *old*
definition, then drop the current period if nothing was done in it, and finally move
`scheduled_through` so paused days are never back-filled. History (any completion,
live or undone) is never deleted.

Concurrency: completing and reopening lock the activity row, so two requests for the
same activity run one after the other; the partial unique index on completions is a
second line of defence against duplicates.
"""

import uuid
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import ColumnElement, Exists, and_, delete, exists, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.common import time as clock
from app.common.ownership import get_owned_or_404
from app.core.exceptions import AppError, ConflictError
from app.modules.recurrence.engine import Period, local_date, period_containing, periods_between
from app.modules.recurrence.schemas import Recurrence, recurrence_from_db
from app.modules.routine_activities.models import RoutineActivity
from app.modules.routine_execution.models import (
    OccurrenceStatus,
    RoutineCompletion,
    RoutineOccurrence,
)
from app.modules.routines.models import Routine
from app.modules.users.models import User


class UnprocessableError(AppError):
    status_code = 422
    code = "unprocessable"


# --- dates -------------------------------------------------------------------------


def user_timezone(db: Session, user_id: uuid.UUID) -> str:
    return db.scalar(select(User.timezone).where(User.id == user_id)) or "UTC"


def today_for(db: Session, user_id: uuid.UUID) -> date:
    """The user's current local date. Days roll over at *their* midnight, not UTC's."""
    return local_date(user_timezone(db, user_id), clock.utcnow())


def recurrence_of(activity: RoutineActivity) -> Recurrence:
    return recurrence_from_db(activity.recurrence_type, activity.recurrence_config)


# --- keeping the schedule up to date ------------------------------------------------


def _is_scheduled(activity: RoutineActivity, routine_archived: bool) -> bool:
    return activity.is_active and activity.archived_at is None and not routine_archived


def _schedule_activity(db: Session, activity: RoutineActivity, today: date) -> None:
    """Write the periods from the day after `scheduled_through` up to `today`."""
    if activity.scheduled_through is None:
        created = local_date(user_timezone(db, activity.user_id), activity.created_at)
        activity.scheduled_through = created - timedelta(days=1)
    start = activity.scheduled_through + timedelta(days=1)
    if start > today:
        return
    periods = periods_between(recurrence_of(activity), start, today)
    if periods:
        db.execute(
            insert(RoutineOccurrence)
            .values(
                [
                    {
                        "id": uuid.uuid4(),
                        "activity_id": activity.id,
                        "user_id": activity.user_id,
                        "period_start": p.start,
                        "period_end": p.end,
                        "scheduled_date": p.scheduled_date,
                        "target_count": p.target_count,
                        "status": OccurrenceStatus.PENDING,
                    }
                    for p in periods
                ]
            )
            .on_conflict_do_nothing(index_elements=["activity_id", "period_start", "period_end"])
        )
    activity.scheduled_through = today


def _mark_missed(db: Session, user_id: uuid.UUID, today: date) -> None:
    """Periods that ended before today without reaching their target are missed.
    They are recorded, never carried into the next period."""
    db.execute(
        update(RoutineOccurrence)
        .where(
            RoutineOccurrence.user_id == user_id,
            RoutineOccurrence.status == OccurrenceStatus.PENDING,
            RoutineOccurrence.period_end < today,
        )
        .values(status=OccurrenceStatus.MISSED)
    )


def sync_schedule(
    db: Session,
    user_id: uuid.UUID,
    today: date,
    activities: Iterable[RoutineActivity] | None = None,
) -> None:
    """Bring the user's schedule up to `today` (all their activities by default).
    Flushes but does not commit; the caller owns the transaction."""
    if activities is None:
        rows = db.execute(
            select(RoutineActivity, Routine.archived_at)
            .join(Routine, Routine.id == RoutineActivity.routine_id)
            .where(RoutineActivity.user_id == user_id)
            .order_by(RoutineActivity.id)  # a stable lock order avoids deadlocks
            .with_for_update(of=RoutineActivity)
        ).all()
        pairs = [(a, archived is not None) for a, archived in rows]
    else:
        pairs = [(a, _routine_archived(db, a)) for a in sorted(activities, key=lambda a: a.id)]
    for activity, routine_archived in pairs:
        if _is_scheduled(activity, routine_archived):
            _schedule_activity(db, activity, today)
    _mark_missed(db, user_id, today)
    db.flush()


def _routine_archived(db: Session, activity: RoutineActivity) -> bool:
    return (
        db.scalar(select(Routine.archived_at).where(Routine.id == activity.routine_id)) is not None
    )


def _has_completion_rows() -> Exists:
    return exists().where(RoutineCompletion.occurrence_id == RoutineOccurrence.id)


def stop_schedule(db: Session, activity: RoutineActivity) -> None:
    """Call *before* pausing, archiving or rescheduling an activity (or archiving its
    routine). The past is recorded under the current definition; the current period is
    dropped if nothing was done in it, so it is neither shown nor counted as missed."""
    today = today_for(db, activity.user_id)
    if _is_scheduled(activity, _routine_archived(db, activity)):
        _schedule_activity(db, activity, today)
    db.execute(
        delete(RoutineOccurrence).where(
            RoutineOccurrence.activity_id == activity.id,
            RoutineOccurrence.period_end >= today,
            ~_has_completion_rows(),
        )
    )
    _mark_missed(db, activity.user_id, today)
    db.flush()


def start_schedule(db: Session, activity: RoutineActivity) -> None:
    """Call when an activity starts being expected (created, resumed, restored or
    rescheduled): its schedule begins today, and days before are not back-filled."""
    activity.scheduled_through = today_for(db, activity.user_id) - timedelta(days=1)


def reschedule(db: Session, activity: RoutineActivity) -> None:
    """Call *after* the recurrence changed (and after `stop_schedule`). A current period
    that already has progress and keeps the same dates takes the new target, e.g. a
    3-a-week goal raised to 5 shows 2/5; anything else starts fresh from today."""
    today = today_for(db, activity.user_id)
    start_schedule(db, activity)
    new = period_containing(recurrence_of(activity), today)
    if new is None:
        return
    current = db.scalar(
        select(RoutineOccurrence).where(
            RoutineOccurrence.activity_id == activity.id,
            RoutineOccurrence.period_start == new.start,
            RoutineOccurrence.period_end == new.end,
        )
    )
    if current is not None:
        # Days already done still count; only the days left in the period are open.
        remaining = (new.end - today).days + 1
        current.target_count = max(
            1, min(new.target_count, _done_before(db, current, today) + remaining)
        )
        _refresh_status(db, current, today)


def _done_before(db: Session, occurrence: RoutineOccurrence, today: date) -> int:
    return (
        db.scalar(
            select(func.count()).where(
                RoutineCompletion.occurrence_id == occurrence.id,
                RoutineCompletion.undone_at.is_(None),
                RoutineCompletion.completion_date < today,
            )
        )
        or 0
    )


# --- occurrence state ----------------------------------------------------------------


def _live_completion_dates(
    db: Session, occurrence_ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, list[date]]:
    dates: dict[uuid.UUID, list[date]] = defaultdict(list)
    if occurrence_ids:
        for occurrence_id, day in db.execute(
            select(RoutineCompletion.occurrence_id, RoutineCompletion.completion_date)
            .where(
                RoutineCompletion.occurrence_id.in_(occurrence_ids),
                RoutineCompletion.undone_at.is_(None),
            )
            .order_by(RoutineCompletion.completion_date)
        ):
            dates[occurrence_id].append(day)
    return dates


def _refresh_status(db: Session, occurrence: RoutineOccurrence, today: date) -> None:
    done = len(_live_completion_dates(db, [occurrence.id])[occurrence.id])
    if done >= occurrence.target_count:
        occurrence.status = OccurrenceStatus.COMPLETED
    elif occurrence.period_end < today:
        occurrence.status = OccurrenceStatus.MISSED
    else:
        occurrence.status = OccurrenceStatus.PENDING


@dataclass(frozen=True)
class OccurrenceState:
    occurrence: RoutineOccurrence
    completion_dates: list[date]
    on_date: date

    @property
    def completed_count(self) -> int:
        return len(self.completion_dates)

    @property
    def completed_on_date(self) -> bool:
        return self.on_date in self.completion_dates


def _pick(occurrences: Sequence[RoutineOccurrence], expected: Period | None) -> RoutineOccurrence:
    """If a recurrence change left two periods covering one day, prefer the one that
    matches the current definition, then the most recent."""
    for occurrence in occurrences:
        if expected and (occurrence.period_start, occurrence.period_end) == (
            expected.start,
            expected.end,
        ):
            return occurrence
    return max(occurrences, key=lambda o: o.created_at)


def _covering(day: date) -> ColumnElement[bool]:
    """Occurrences that `day` counts toward."""
    return and_(
        RoutineOccurrence.period_start <= day,
        RoutineOccurrence.period_end >= day,
        or_(RoutineOccurrence.scheduled_date.is_(None), RoutineOccurrence.scheduled_date == day),
    )


def _occurrence_on(db: Session, activity: RoutineActivity, day: date) -> RoutineOccurrence:
    found = list(
        db.scalars(
            select(RoutineOccurrence)
            .where(RoutineOccurrence.activity_id == activity.id, _covering(day))
            .with_for_update()
        )
    )
    if not found:
        raise UnprocessableError(
            f"“{activity.name}” isn't scheduled on {day.isoformat()}.", code="not_scheduled"
        )
    return _pick(found, period_containing(recurrence_of(activity), day))


# --- complete / reopen -------------------------------------------------------------


def _executable_activity(
    db: Session, user_id: uuid.UUID, activity_id: uuid.UUID
) -> RoutineActivity:
    activity = get_owned_or_404(db, RoutineActivity, activity_id, user_id, for_update=True)
    if activity.archived_at is not None or _routine_archived(db, activity):
        raise ConflictError(
            "This activity is archived. Restore it to track it.", code="activity_archived"
        )
    return activity


def _resolve_day(db: Session, user_id: uuid.UUID, on_date: date | None) -> tuple[date, date]:
    today = today_for(db, user_id)
    day = on_date or today
    if day > today:
        raise UnprocessableError(
            "You can't complete an activity in the future.", code="date_in_future"
        )
    return day, today


def complete(
    db: Session, user_id: uuid.UUID, activity_id: uuid.UUID, on_date: date | None = None
) -> OccurrenceState:
    """Record a completion for `on_date` (default: today). Completing a past day is a
    correction and turns a missed period into a completed one. Completing the same day
    twice is a no-op that returns the current state."""
    activity = _executable_activity(db, user_id, activity_id)
    day, today = _resolve_day(db, user_id, on_date)
    if not activity.is_active and day == today:
        raise ConflictError(
            "This activity is paused. Resume it to track it.", code="activity_paused"
        )
    sync_schedule(db, user_id, today, [activity])
    occurrence = _occurrence_on(db, activity, day)
    dates = _live_completion_dates(db, [occurrence.id])[occurrence.id]
    if day not in dates:
        if len(dates) >= occurrence.target_count:
            raise ConflictError(
                f"“{activity.name}” has already reached its target for this period.",
                code="target_reached",
            )
        db.add(
            RoutineCompletion(
                occurrence_id=occurrence.id,
                activity_id=activity.id,
                user_id=user_id,
                completed_at=clock.utcnow(),
                completion_date=day,
            )
        )
        db.flush()
        _refresh_status(db, occurrence, today)
    db.commit()
    return state_of(db, occurrence, day)


def reopen(
    db: Session, user_id: uuid.UUID, activity_id: uuid.UUID, on_date: date | None = None
) -> OccurrenceState:
    """Undo the completion recorded for `on_date` (default: today). The row is kept with
    `undone_at` set. Reopening something that isn't completed is a no-op."""
    activity = _executable_activity(db, user_id, activity_id)
    day, today = _resolve_day(db, user_id, on_date)
    sync_schedule(db, user_id, today, [activity])
    occurrence = _occurrence_on(db, activity, day)
    db.execute(
        update(RoutineCompletion)
        .where(
            RoutineCompletion.occurrence_id == occurrence.id,
            RoutineCompletion.completion_date == day,
            RoutineCompletion.undone_at.is_(None),
        )
        .values(undone_at=clock.utcnow())
    )
    db.flush()
    _refresh_status(db, occurrence, today)
    db.commit()
    return state_of(db, occurrence, day)


def state_of(db: Session, occurrence: RoutineOccurrence, on_date: date) -> OccurrenceState:
    db.refresh(occurrence)
    dates = _live_completion_dates(db, [occurrence.id])[occurrence.id]
    return OccurrenceState(occurrence, dates, on_date)


# --- agenda ------------------------------------------------------------------------


@dataclass(frozen=True)
class AgendaItem:
    activity: RoutineActivity
    state: OccurrenceState


@dataclass(frozen=True)
class AgendaRoutine:
    routine: Routine
    items: list[AgendaItem]


@dataclass(frozen=True)
class Agenda:
    day: date
    today: date
    routines: list[AgendaRoutine]


def agenda(db: Session, user_id: uuid.UUID, on_date: date | None = None) -> Agenda:
    """What the user is expected to do on `on_date` (default: today), grouped by routine.

    Today shows active activities in active routines. A past date shows what was
    expected then, including activities archived or paused since.
    """
    today = today_for(db, user_id)
    day = on_date or today
    if day > today:
        raise UnprocessableError(
            "The agenda isn't available for future dates.", code="date_in_future"
        )
    sync_schedule(db, user_id, today)
    db.commit()

    stmt = (
        select(RoutineOccurrence, RoutineActivity, Routine)
        .join(RoutineActivity, RoutineActivity.id == RoutineOccurrence.activity_id)
        .join(Routine, Routine.id == RoutineActivity.routine_id)
        .where(RoutineOccurrence.user_id == user_id, _covering(day))
        .order_by(
            Routine.sort_order,
            Routine.created_at,
            RoutineActivity.sort_order,
            RoutineActivity.created_at,
        )
    )
    if day == today:
        stmt = stmt.where(
            RoutineActivity.is_active,
            RoutineActivity.archived_at.is_(None),
            Routine.archived_at.is_(None),
        )
    rows = db.execute(stmt).all()

    by_activity: dict[uuid.UUID, list[RoutineOccurrence]] = defaultdict(list)
    activities: dict[uuid.UUID, RoutineActivity] = {}
    routines: dict[uuid.UUID, Routine] = {}
    for occurrence, activity, routine in rows:
        by_activity[activity.id].append(occurrence)
        activities[activity.id] = activity
        routines[routine.id] = routine

    chosen = {
        activity_id: _pick(found, period_containing(recurrence_of(activities[activity_id]), day))
        for activity_id, found in by_activity.items()
    }
    dates = _live_completion_dates(db, [o.id for o in chosen.values()])
    grouped: dict[uuid.UUID, list[AgendaItem]] = defaultdict(list)
    for activity_id, occurrence in chosen.items():
        activity = activities[activity_id]
        grouped[activity.routine_id].append(
            AgendaItem(activity, OccurrenceState(occurrence, dates[occurrence.id], day))
        )
    return Agenda(
        day=day,
        today=today,
        routines=[AgendaRoutine(routines[rid], items) for rid, items in grouped.items()],
    )


def has_history(db: Session, activity_ids: Sequence[uuid.UUID]) -> bool:
    """True once anything was ever recorded (a completion, even one later undone).
    Pending or missed periods alone are expectations, not history."""
    if not activity_ids:
        return False
    return bool(db.scalar(select(exists().where(RoutineCompletion.activity_id.in_(activity_ids)))))


def delete_occurrences(db: Session, activity_ids: Sequence[uuid.UUID]) -> None:
    """Remove the expected periods of activities being permanently deleted. Only valid
    when `has_history` is False."""
    if activity_ids:
        db.execute(delete(RoutineOccurrence).where(RoutineOccurrence.activity_id.in_(activity_ids)))
