"""Database-level guarantees: relationships, ownership, uniqueness and history rules."""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.auth.models import RefreshToken, TokenPurpose, UserToken
from app.modules.routine_activities.models import RecurrenceType, RoutineActivity
from app.modules.routine_execution.models import (
    OccurrenceStatus,
    RoutineCompletion,
    RoutineOccurrence,
)
from app.modules.routines.models import Routine
from app.modules.subscriptions.models import Subscription, SubscriptionPlan, SubscriptionStatus
from app.modules.tasks.models import Task, TaskBucket, TaskEvent, TaskEventType, TaskPriority
from app.modules.users.models import User
from tests.factories import (
    make_activity,
    make_completion,
    make_occurrence,
    make_routine,
    make_task,
    make_user,
)

NOW = datetime(2026, 12, 15, 9, 30, tzinfo=UTC)


# --- Full object graph -------------------------------------------------------------------


def test_full_graph_round_trip(db: Session) -> None:
    user = make_user(db)
    routine = make_routine(db, user)
    activity = make_activity(
        db,
        routine,
        name="Gym",
        recurrence_type=RecurrenceType.TIMES_PER_WEEK,
        recurrence_config={"target_count": 3},
    )
    week = make_occurrence(
        db,
        activity,
        period_start=date(2026, 12, 14),
        period_end=date(2026, 12, 20),
        scheduled_date=None,
        target_count=3,
    )
    make_completion(db, week, day=date(2026, 12, 14))
    make_completion(db, week, day=date(2026, 12, 16))
    task = make_task(db, user, due_date=date(2026, 12, 16), priority=TaskPriority.HIGH)
    db.add(TaskEvent(task_id=task.id, user_id=user.id, event_type=TaskEventType.CREATED))
    db.add(Subscription(user_id=user.id, plan=SubscriptionPlan.PREMIUM, status="active"))
    db.flush()
    db.expire_all()

    loaded = db.get_one(Routine, routine.id)
    assert [a.name for a in loaded.activities] == ["Gym"]
    loaded_activity = loaded.activities[0]
    assert loaded_activity.recurrence_config == {"target_count": 3}
    assert loaded_activity.is_active is True
    assert loaded_activity.routine is loaded

    occurrence = db.scalars(
        select(RoutineOccurrence).where(RoutineOccurrence.activity_id == activity.id)
    ).one()
    assert occurrence.status is OccurrenceStatus.PENDING
    assert [c.completion_date.day for c in occurrence.completions] == [14, 16]
    assert occurrence.activity.id == activity.id

    loaded_task = db.get_one(Task, task.id)
    assert loaded_task.priority is TaskPriority.HIGH
    assert loaded_task.status.value == "pending"
    assert [e.event_type for e in loaded_task.events] == [TaskEventType.CREATED]


def test_server_defaults_and_utc_timestamps(db: Session) -> None:
    user = make_user(db)
    db.execute(
        text("INSERT INTO routines (user_id, name) VALUES (:uid, 'Raw insert')"),
        {"uid": user.id},
    )
    routine = db.scalars(select(Routine).where(Routine.user_id == user.id)).one()
    assert isinstance(routine.id, uuid.UUID)
    assert routine.sort_order == 0
    assert routine.created_at.utcoffset() == timedelta(0)
    assert routine.updated_at is not None


def test_updated_at_changes_on_update(db: Session) -> None:
    user = make_user(db)
    db.execute(
        text("UPDATE users SET updated_at = now() - interval '1 day' WHERE id = :id"),
        {"id": user.id},
    )
    db.refresh(user)
    before = user.updated_at
    user.name = "Renamed"
    db.flush()
    db.refresh(user)
    assert user.updated_at > before


# --- Users -------------------------------------------------------------------------------


def test_email_is_unique(db: Session) -> None:
    make_user(db, email="same@example.com")
    with pytest.raises(IntegrityError), db.begin_nested():
        make_user(db, email="same@example.com")


def test_email_must_be_lowercase(db: Session) -> None:
    with pytest.raises(IntegrityError), db.begin_nested():
        make_user(db, email="Mixed@Example.com")


def test_user_timezone_defaults_to_utc(db: Session) -> None:
    user = User(name="No TZ", email="notz@example.com", password_hash="x")
    db.add(user)
    db.flush()
    assert user.timezone == "UTC"


# --- Ownership (composite foreign keys) ---------------------------------------------------


def test_activity_owner_must_match_routine_owner(db: Session) -> None:
    owner, other = make_user(db), make_user(db)
    routine = make_routine(db, owner)
    with pytest.raises(IntegrityError), db.begin_nested():
        make_activity(db, routine, user_id=other.id)


def test_occurrence_owner_must_match_activity_owner(db: Session) -> None:
    owner, other = make_user(db), make_user(db)
    activity = make_activity(db, make_routine(db, owner))
    with pytest.raises(IntegrityError), db.begin_nested():
        make_occurrence(db, activity, user_id=other.id)


def test_completion_must_match_occurrence_activity(db: Session) -> None:
    user = make_user(db)
    routine = make_routine(db, user)
    read, gym = make_activity(db, routine), make_activity(db, routine, name="Gym")
    occurrence = make_occurrence(db, read)
    with pytest.raises(IntegrityError), db.begin_nested():
        make_completion(db, occurrence, activity_id=gym.id)


def test_task_event_owner_must_match_task_owner(db: Session) -> None:
    owner, other = make_user(db), make_user(db)
    task = make_task(db, owner)
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(TaskEvent(task_id=task.id, user_id=other.id, event_type=TaskEventType.UPDATED))
        db.flush()


# --- Routine activities ------------------------------------------------------------------


def test_recurrence_type_is_constrained(db: Session) -> None:
    activity = make_activity(db, make_routine(db, make_user(db)))
    with pytest.raises(IntegrityError), db.begin_nested():
        db.execute(
            text("UPDATE routine_activities SET recurrence_type = 'hourly' WHERE id = :id"),
            {"id": activity.id},
        )


def test_recurrence_config_must_be_object(db: Session) -> None:
    activity = make_activity(db, make_routine(db, make_user(db)))
    with pytest.raises(IntegrityError), db.begin_nested():
        db.execute(
            text("UPDATE routine_activities SET recurrence_config = '[1,3]' WHERE id = :id"),
            {"id": activity.id},
        )


def test_blank_names_rejected(db: Session) -> None:
    user = make_user(db)
    with pytest.raises(IntegrityError), db.begin_nested():
        make_routine(db, user, name="   ")


# --- Occurrences and completions ---------------------------------------------------------


def test_one_occurrence_per_activity_period(db: Session) -> None:
    activity = make_activity(db, make_routine(db, make_user(db)))
    make_occurrence(db, activity)
    with pytest.raises(IntegrityError), db.begin_nested():
        make_occurrence(db, activity)


def test_periods_of_different_length_can_share_a_start(db: Session) -> None:
    """Recurrence changed from weekly to daily on a Monday: both periods coexist."""
    activity = make_activity(db, make_routine(db, make_user(db)))
    monday = date(2026, 12, 14)
    make_occurrence(
        db, activity, period_start=monday, period_end=date(2026, 12, 20), scheduled_date=None
    )
    make_occurrence(db, activity, day=monday)
    assert db.scalar(select(func.count()).select_from(RoutineOccurrence)) == 2


@pytest.mark.parametrize(
    "overrides",
    [
        {"period_start": date(2026, 12, 15), "period_end": date(2026, 12, 14)},
        {"scheduled_date": date(2026, 12, 25)},
        {"target_count": 0},
    ],
    ids=["end-before-start", "scheduled-outside-period", "zero-target"],
)
def test_occurrence_checks(db: Session, overrides: dict[str, Any]) -> None:
    activity = make_activity(db, make_routine(db, make_user(db)))
    with pytest.raises(IntegrityError), db.begin_nested():
        make_occurrence(db, activity, **overrides)


def test_one_live_completion_per_occurrence_per_day(db: Session) -> None:
    occurrence = make_occurrence(db, make_activity(db, make_routine(db, make_user(db))))
    make_completion(db, occurrence)
    with pytest.raises(IntegrityError), db.begin_nested():
        make_completion(db, occurrence)


def test_undone_completion_keeps_history_and_allows_redo(db: Session) -> None:
    occurrence = make_occurrence(db, make_activity(db, make_routine(db, make_user(db))))
    first = make_completion(db, occurrence)
    first.undone_at = NOW
    db.flush()
    make_completion(db, occurrence)
    rows = db.scalars(
        select(RoutineCompletion).where(RoutineCompletion.occurrence_id == occurrence.id)
    ).all()
    assert len(rows) == 2
    assert sum(r.undone_at is None for r in rows) == 1


def test_activity_with_history_cannot_be_hard_deleted(db: Session) -> None:
    activity = make_activity(db, make_routine(db, make_user(db)))
    make_completion(db, make_occurrence(db, activity))
    with pytest.raises(IntegrityError), db.begin_nested():
        db.execute(delete(RoutineActivity).where(RoutineActivity.id == activity.id))


def test_routine_with_activities_cannot_be_hard_deleted(db: Session) -> None:
    routine = make_routine(db, make_user(db))
    make_activity(db, routine)
    with pytest.raises(IntegrityError), db.begin_nested():
        db.execute(delete(Routine).where(Routine.id == routine.id))


# --- Tasks -------------------------------------------------------------------------------


def test_task_bucket_derivation_inputs(db: Session) -> None:
    user = make_user(db)
    undated = make_task(db, user, manual_bucket=TaskBucket.SOMEDAY)
    date_only = make_task(db, user, due_date=date(2026, 12, 16))
    timed = make_task(db, user, due_at=NOW)
    assert undated.manual_bucket is TaskBucket.SOMEDAY
    assert date_only.manual_bucket is None
    assert timed.due_date is None


@pytest.mark.parametrize(
    "fields",
    [
        {"due_date": date(2026, 12, 16), "due_at": NOW},
        {"manual_bucket": None},
        {"due_date": date(2026, 12, 16), "manual_bucket": TaskBucket.TODAY},
        {"manual_bucket": TaskBucket.TODAY, "status": "completed"},
        {"manual_bucket": TaskBucket.TODAY, "completed_at": NOW},
        {"manual_bucket": TaskBucket.TODAY, "title": "  "},
    ],
    ids=[
        "two-deadlines",
        "undated-without-bucket",
        "dated-with-bucket",
        "completed-without-timestamp",
        "timestamp-without-completed",
        "blank-title",
    ],
)
def test_task_checks(db: Session, fields: dict[str, object]) -> None:
    user = make_user(db)
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(Task(user_id=user.id, **({"title": "t"} | fields)))
        db.flush()


def test_completed_task_is_consistent(db: Session) -> None:
    task = make_task(db, make_user(db))
    task.status = "completed"  # type: ignore[assignment]
    task.completed_at = NOW
    db.flush()
    db.refresh(task)
    assert task.status.value == "completed"


def test_task_events_follow_task_deletion(db: Session) -> None:
    user = make_user(db)
    task = make_task(db, user)
    db.add(
        TaskEvent(
            task_id=task.id,
            user_id=user.id,
            event_type=TaskEventType.RESCHEDULED,
            previous_value={"due_date": "2026-12-14"},
            new_value={"due_date": "2026-12-16"},
        )
    )
    db.flush()
    db.execute(delete(Task).where(Task.id == task.id))
    assert db.scalar(select(func.count()).select_from(TaskEvent)) == 0


# --- Subscriptions -----------------------------------------------------------------------


def test_only_one_current_subscription(db: Session) -> None:
    user = make_user(db)
    db.add(Subscription(user_id=user.id, plan=SubscriptionPlan.PREMIUM, status="canceled"))
    db.add(Subscription(user_id=user.id, plan=SubscriptionPlan.PREMIUM, status="active"))
    db.flush()
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(
            Subscription(
                user_id=user.id, plan=SubscriptionPlan.PREMIUM, status=SubscriptionStatus.TRIALING
            )
        )
        db.flush()


# --- Auth tokens -------------------------------------------------------------------------


def test_token_hashes_are_unique(db: Session) -> None:
    user = make_user(db)
    family = uuid.uuid4()
    db.add(RefreshToken(user_id=user.id, family_id=family, token_hash="a" * 64, expires_at=NOW))
    db.add(
        UserToken(
            user_id=user.id,
            purpose=TokenPurpose.PASSWORD_RESET,
            token_hash="b" * 64,
            expires_at=NOW,
        )
    )
    db.flush()
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(RefreshToken(user_id=user.id, family_id=family, token_hash="a" * 64, expires_at=NOW))
        db.flush()


# --- Account deletion and transactions ---------------------------------------------------


def test_deleting_user_removes_all_their_data_only(db: Session) -> None:
    user, bystander = make_user(db), make_user(db)
    for owner in (user, bystander):
        activity = make_activity(db, make_routine(db, owner))
        make_completion(db, make_occurrence(db, activity))
        task = make_task(db, owner)
        db.add(TaskEvent(task_id=task.id, user_id=owner.id, event_type=TaskEventType.CREATED))
        db.add(Subscription(user_id=owner.id, plan=SubscriptionPlan.FREE, status="active"))
        db.add(
            RefreshToken(
                user_id=owner.id,
                family_id=uuid.uuid4(),
                token_hash=uuid.uuid4().hex * 2,
                expires_at=NOW,
            )
        )
    db.flush()

    db.execute(delete(User).where(User.id == user.id))

    for model in (
        Routine,
        RoutineActivity,
        RoutineOccurrence,
        RoutineCompletion,
        Task,
        TaskEvent,
        Subscription,
        RefreshToken,
    ):
        owners = set(db.scalars(select(model.user_id)))
        assert owners == {bystander.id}, model.__tablename__


def test_failed_transaction_leaves_no_partial_writes(db: Session) -> None:
    user = make_user(db)
    try:
        with db.begin_nested():
            routine = make_routine(db, user, name="Half-done")
            make_activity(db, routine)
            make_activity(db, routine, user_id=make_user(db).id)  # violates ownership
    except IntegrityError:
        pass
    assert db.scalar(select(func.count()).select_from(Routine)) == 0
    assert db.scalar(select(func.count()).select_from(RoutineActivity)) == 0
