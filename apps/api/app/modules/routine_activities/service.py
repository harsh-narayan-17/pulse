"""Activity management inside a routine: create, edit, pause, archive, delete, reorder.

Only the activity *definition* is managed here. Completion history lives in
routine_occurrences / routine_completions. Changes that affect the schedule (pause,
resume, archive, restore, new recurrence) call into the execution service so past
periods are recorded under the old definition and history is never rewritten.
"""

import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common.ownership import get_owned_or_404
from app.common.time import utcnow
from app.core.exceptions import ConflictError
from app.modules.routine_activities.models import RoutineActivity
from app.modules.routine_activities.schemas import ActivityCreateIn, ActivityUpdateIn
from app.modules.routine_execution import service as execution
from app.modules.routines.models import Routine
from app.modules.routines.service import activities_by_routine, apply_order


def _active_routine(db: Session, user_id: uuid.UUID, routine_id: uuid.UUID) -> Routine:
    """An owned routine that can take new or moved activities."""
    routine = get_owned_or_404(db, Routine, routine_id, user_id, for_update=True)
    if routine.archived_at is not None:
        raise ConflictError(
            "This routine is archived. Restore it to change its activities.",
            code="routine_archived",
        )
    return routine


def _next_sort_order(db: Session, routine_id: uuid.UUID) -> int:
    return (
        db.scalar(
            select(func.coalesce(func.max(RoutineActivity.sort_order) + 1, 0)).where(
                RoutineActivity.routine_id == routine_id
            )
        )
        or 0
    )


def list_activities(
    db: Session, user_id: uuid.UUID, routine_id: uuid.UUID, *, include_archived: bool
) -> list[RoutineActivity]:
    routine = get_owned_or_404(db, Routine, routine_id, user_id)
    return activities_by_routine(db, [routine.id], include_archived=include_archived)[routine.id]


def create_activity(
    db: Session, user_id: uuid.UUID, routine_id: uuid.UUID, data: ActivityCreateIn
) -> RoutineActivity:
    routine = _active_routine(db, user_id, routine_id)
    activity = RoutineActivity(
        routine_id=routine.id,
        user_id=user_id,
        name=data.name,
        description=data.description or None,
        icon=data.icon,
        recurrence_type=data.recurrence.type,
        recurrence_config=data.recurrence.to_config(),
        is_active=data.is_active,
        sort_order=_next_sort_order(db, routine.id),
    )
    execution.start_schedule(db, activity)
    db.add(activity)
    db.commit()
    db.refresh(activity)
    return activity


def get_activity(db: Session, user_id: uuid.UUID, activity_id: uuid.UUID) -> RoutineActivity:
    return get_owned_or_404(db, RoutineActivity, activity_id, user_id)


def update_activity(
    db: Session, user_id: uuid.UUID, activity_id: uuid.UUID, data: ActivityUpdateIn
) -> RoutineActivity:
    """Edit a definition. A new recurrence applies from today; past periods keep the
    targets they were created with."""
    activity = get_owned_or_404(db, RoutineActivity, activity_id, user_id, for_update=True)
    fields = data.model_fields_set
    if data.routine_id is not None and data.routine_id != activity.routine_id:
        target = _active_routine(db, user_id, data.routine_id)
        activity.routine_id = target.id
        activity.sort_order = _next_sort_order(db, target.id)
    if data.name is not None:
        activity.name = data.name
    if "description" in fields:
        activity.description = data.description or None
    if "icon" in fields:
        activity.icon = data.icon

    was_active = activity.is_active
    will_be_active = was_active if data.is_active is None else data.is_active
    new_recurrence = (
        data.recurrence
        if data.recurrence is not None
        and (data.recurrence.type, data.recurrence.to_config())
        != (activity.recurrence_type, activity.recurrence_config)
        else None
    )
    if was_active and (not will_be_active or new_recurrence is not None):
        execution.stop_schedule(db, activity)  # record the past under the old schedule
    if new_recurrence is not None:
        activity.recurrence_type = new_recurrence.type
        activity.recurrence_config = new_recurrence.to_config()
    activity.is_active = will_be_active
    if will_be_active and not was_active:
        execution.start_schedule(db, activity)
    elif will_be_active and new_recurrence is not None:
        execution.reschedule(db, activity)
    db.commit()
    db.refresh(activity)
    return activity


def archive_activity(db: Session, user_id: uuid.UUID, activity_id: uuid.UUID) -> RoutineActivity:
    activity = get_owned_or_404(db, RoutineActivity, activity_id, user_id, for_update=True)
    if activity.archived_at is None:
        execution.stop_schedule(db, activity)
        activity.archived_at = utcnow()
        db.commit()
        db.refresh(activity)
    return activity


def restore_activity(db: Session, user_id: uuid.UUID, activity_id: uuid.UUID) -> RoutineActivity:
    activity = get_owned_or_404(db, RoutineActivity, activity_id, user_id, for_update=True)
    if activity.archived_at is not None:
        _active_routine(db, user_id, activity.routine_id)
        activity.archived_at = None
        activity.sort_order = _next_sort_order(db, activity.routine_id)
        execution.start_schedule(db, activity)
        db.commit()
        db.refresh(activity)
    return activity


def delete_activity(db: Session, user_id: uuid.UUID, activity_id: uuid.UUID) -> None:
    """Permanently delete an activity that has never been tracked; otherwise archive it."""
    activity = get_owned_or_404(db, RoutineActivity, activity_id, user_id, for_update=True)
    if execution.has_history(db, [activity.id]):
        raise ConflictError(
            "This activity has completion history, so it can only be archived.",
            code="activity_has_history",
        )
    execution.delete_occurrences(db, [activity.id])
    db.delete(activity)
    db.commit()


def reorder_activities(
    db: Session, user_id: uuid.UUID, routine_id: uuid.UUID, ids: Sequence[uuid.UUID]
) -> list[RoutineActivity]:
    """Reorder a routine's non-archived activities (archived ones stay at the end)."""
    routine = get_owned_or_404(db, Routine, routine_id, user_id, for_update=True)
    activities = activities_by_routine(db, [routine.id], include_archived=False)[routine.id]
    order = apply_order([a.id for a in activities], ids)
    for activity in activities:
        activity.sort_order = order[activity.id]
    db.commit()
    return activities_by_routine(db, [routine.id], include_archived=False)[routine.id]
