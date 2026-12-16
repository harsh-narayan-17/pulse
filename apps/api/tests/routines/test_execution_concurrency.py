"""Simultaneous completion requests, on separate connections, can't create duplicates
or exceed a weekly target."""

import threading
import uuid
from datetime import date, timedelta

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError
from app.modules.recurrence.schemas import DailyRecurrence, Recurrence, TimesPerWeekRecurrence
from app.modules.routine_activities import service as activities
from app.modules.routine_activities.schemas import ActivityCreateIn
from app.modules.routine_execution import service as execution
from app.modules.routine_execution.models import RoutineCompletion
from app.modules.routines import service as routines
from app.modules.routines.schemas import RoutineCreateIn
from tests.routines.conftest import Clock

MON = date(2027, 1, 4)


def _activity(engine: Engine, user_id: uuid.UUID, recurrence: Recurrence) -> uuid.UUID:
    with Session(engine) as session:
        routine = routines.create_routine(session, user_id, RoutineCreateIn(name="Gym"))
        activity = activities.create_activity(
            session,
            user_id,
            routine.id,
            ActivityCreateIn(name="Gym", recurrence=recurrence),
        )
        return activity.id


def _run(
    engine: Engine, attempts: list[date | None], user_id: uuid.UUID, activity_id: uuid.UUID
) -> list[str]:
    # Fill in today's schedule first, so the race is only about the completions (the
    # first schedule write of a day would otherwise serialize the threads by itself).
    with Session(engine) as session:
        execution.agenda(session, user_id)
    barrier = threading.Barrier(len(attempts))
    outcomes: list[str] = []

    def attempt(on: date | None) -> None:
        with Session(engine) as session:
            barrier.wait()
            try:
                execution.complete(session, user_id, activity_id, on)
                outcomes.append("ok")
            except ConflictError as exc:
                outcomes.append(exc.code)

    threads = [threading.Thread(target=attempt, args=(on,)) for on in attempts]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=20)
    return outcomes


def _live_completions(engine: Engine, activity_id: uuid.UUID) -> int:
    with Session(engine) as session:
        return (
            session.scalar(
                select(func.count()).where(
                    RoutineCompletion.activity_id == activity_id,
                    RoutineCompletion.undone_at.is_(None),
                )
            )
            or 0
        )


def test_simultaneous_completions_of_one_day_record_one(
    engine: Engine, committed_user: uuid.UUID, clock: Clock
) -> None:
    activity_id = _activity(engine, committed_user, DailyRecurrence())
    outcomes = _run(engine, [None] * 8, committed_user, activity_id)
    assert outcomes == ["ok"] * 8  # idempotent: every request sees "done"
    assert _live_completions(engine, activity_id) == 1


def test_simultaneous_completions_cannot_exceed_weekly_target(
    engine: Engine, committed_user: uuid.UUID, clock: Clock
) -> None:
    activity_id = _activity(engine, committed_user, TimesPerWeekRecurrence(target_count=3))
    clock.advance(days=6)  # Sunday: every day of the week can be filled in
    days = [MON + timedelta(days=i) for i in range(7)]
    outcomes = _run(engine, list(days), committed_user, activity_id)
    assert sorted(outcomes) == ["ok"] * 3 + ["target_reached"] * 4
    assert _live_completions(engine, activity_id) == 3
