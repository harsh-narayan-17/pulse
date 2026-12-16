"""Minimal builders for test data. Each returns a flushed ORM object."""

import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.modules.routine_activities.models import RecurrenceType, RoutineActivity
from app.modules.routine_execution.models import RoutineCompletion, RoutineOccurrence
from app.modules.routines.models import Routine
from app.modules.subscriptions.models import Subscription, SubscriptionPlan, SubscriptionStatus
from app.modules.tasks.models import Task, TaskBucket
from app.modules.users.models import User


def make_user(db: Session, **overrides: Any) -> User:
    fields: dict[str, Any] = {
        "name": "Test User",
        "email": f"user-{uuid.uuid4().hex[:12]}@example.com",
        "password_hash": "not-a-real-hash",
        "timezone": "Asia/Kolkata",
    }
    user = User(**(fields | overrides))
    db.add(user)
    db.flush()
    return user


def make_routine(db: Session, user: User, **overrides: Any) -> Routine:
    routine = Routine(**({"user_id": user.id, "name": "Personal Development"} | overrides))
    db.add(routine)
    db.flush()
    return routine


def make_activity(db: Session, routine: Routine, **overrides: Any) -> RoutineActivity:
    fields: dict[str, Any] = {
        "routine_id": routine.id,
        "user_id": routine.user_id,
        "name": "Read",
        "recurrence_type": RecurrenceType.DAILY,
        "recurrence_config": {},
    }
    activity = RoutineActivity(**(fields | overrides))
    db.add(activity)
    db.flush()
    return activity


def make_occurrence(
    db: Session, activity: RoutineActivity, day: date = date(2026, 12, 15), **overrides: Any
) -> RoutineOccurrence:
    fields: dict[str, Any] = {
        "activity_id": activity.id,
        "user_id": activity.user_id,
        "period_start": day,
        "period_end": day,
        "scheduled_date": day,
    }
    occurrence = RoutineOccurrence(**(fields | overrides))
    db.add(occurrence)
    db.flush()
    return occurrence


def make_completion(
    db: Session, occurrence: RoutineOccurrence, day: date | None = None, **overrides: Any
) -> RoutineCompletion:
    completion_day = day or occurrence.period_start
    fields: dict[str, Any] = {
        "occurrence_id": occurrence.id,
        "activity_id": occurrence.activity_id,
        "user_id": occurrence.user_id,
        "completed_at": datetime(
            completion_day.year, completion_day.month, completion_day.day, 6, tzinfo=UTC
        ),
        "completion_date": completion_day,
    }
    completion = RoutineCompletion(**(fields | overrides))
    db.add(completion)
    db.flush()
    return completion


def make_task(db: Session, user: User, **overrides: Any) -> Task:
    fields: dict[str, Any] = {"user_id": user.id, "title": "Write report"}
    if not {"due_date", "due_at", "manual_bucket"} & overrides.keys():
        fields["manual_bucket"] = TaskBucket.TODAY
    task = Task(**(fields | overrides))
    db.add(task)
    db.flush()
    return task


def make_subscription(db: Session, user: User, **overrides: Any) -> Subscription:
    fields: dict[str, Any] = {
        "user_id": user.id,
        "plan": SubscriptionPlan.PREMIUM,
        "status": SubscriptionStatus.ACTIVE,
    }
    subscription = Subscription(**(fields | overrides))
    db.add(subscription)
    db.flush()
    return subscription
