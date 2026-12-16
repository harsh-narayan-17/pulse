"""Routine management: create, edit, archive/restore, delete, reorder.

Plan limits come from the entitlement service; nothing here checks plan names.
"""

import uuid
from collections.abc import Sequence

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.common.ownership import get_owned_or_404
from app.common.time import utcnow
from app.core.exceptions import AppError, ConflictError
from app.modules.routine_activities.models import RoutineActivity
from app.modules.routine_execution import service as execution
from app.modules.routines.models import Routine
from app.modules.routines.schemas import RoutineCreateIn, RoutineUpdateIn
from app.modules.subscriptions.entitlements import PlanLimitError, entitlements_for
from app.modules.users.models import User


class InvalidOrderError(AppError):
    status_code = 422
    code = "invalid_order"
    default_message = "The new order must list every item exactly once."


def lock_user(db: Session, user_id: uuid.UUID) -> None:
    """Serialize plan-limited writes for one user (e.g. two "create routine" clicks)."""
    db.execute(select(User.id).where(User.id == user_id).with_for_update())


def _clean_description(value: str | None) -> str | None:
    return value or None


def active_routine_count(db: Session, user_id: uuid.UUID) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(Routine)
            .where(Routine.user_id == user_id, Routine.archived_at.is_(None))
        )
        or 0
    )


def _ensure_routine_allowed(db: Session, user_id: uuid.UUID) -> None:
    """Raise if one more active routine would exceed the user's plan."""
    limit = entitlements_for(db, user_id).max_active_routines
    if limit is not None and active_routine_count(db, user_id) >= limit:
        raise PlanLimitError(
            "The Free plan includes one active routine. Upgrade to Premium for more, "
            "or archive a routine first.",
            details={"feature": "multiple_routines", "limit": limit},
        )


def routines_query(user_id: uuid.UUID, *, include_archived: bool) -> Select[Routine]:
    """The user's routines in display order: active by sort_order, archived last."""
    stmt = select(Routine).where(Routine.user_id == user_id)
    if not include_archived:
        stmt = stmt.where(Routine.archived_at.is_(None))
    return stmt.order_by(
        Routine.archived_at.is_not(None), Routine.sort_order, Routine.created_at, Routine.id
    )


def list_routines(db: Session, user_id: uuid.UUID, *, include_archived: bool) -> list[Routine]:
    return list(db.scalars(routines_query(user_id, include_archived=include_archived)))


def activities_by_routine(
    db: Session, routine_ids: Sequence[uuid.UUID], *, include_archived: bool
) -> dict[uuid.UUID, list[RoutineActivity]]:
    result: dict[uuid.UUID, list[RoutineActivity]] = {rid: [] for rid in routine_ids}
    if not routine_ids:
        return result
    stmt = select(RoutineActivity).where(RoutineActivity.routine_id.in_(routine_ids))
    if not include_archived:
        stmt = stmt.where(RoutineActivity.archived_at.is_(None))
    stmt = stmt.order_by(
        RoutineActivity.archived_at.is_not(None),
        RoutineActivity.sort_order,
        RoutineActivity.created_at,
        RoutineActivity.id,
    )
    for activity in db.scalars(stmt):
        result[activity.routine_id].append(activity)
    return result


def create_routine(db: Session, user_id: uuid.UUID, data: RoutineCreateIn) -> Routine:
    lock_user(db, user_id)
    _ensure_routine_allowed(db, user_id)
    next_order = db.scalar(
        select(func.coalesce(func.max(Routine.sort_order) + 1, 0)).where(Routine.user_id == user_id)
    )
    routine = Routine(
        user_id=user_id,
        name=data.name,
        description=_clean_description(data.description),
        sort_order=next_order or 0,
    )
    db.add(routine)
    db.commit()
    db.refresh(routine)
    return routine


def get_routine(db: Session, user_id: uuid.UUID, routine_id: uuid.UUID) -> Routine:
    return get_owned_or_404(db, Routine, routine_id, user_id)


def update_routine(
    db: Session, user_id: uuid.UUID, routine_id: uuid.UUID, data: RoutineUpdateIn
) -> Routine:
    routine = get_owned_or_404(db, Routine, routine_id, user_id, for_update=True)
    if data.name is not None:
        routine.name = data.name
    if "description" in data.model_fields_set:
        routine.description = _clean_description(data.description)
    db.commit()
    db.refresh(routine)
    return routine


def _activities_for_update(db: Session, routine_id: uuid.UUID) -> list[RoutineActivity]:
    return list(
        db.scalars(
            select(RoutineActivity)
            .where(RoutineActivity.routine_id == routine_id, RoutineActivity.archived_at.is_(None))
            .order_by(RoutineActivity.id)
            .with_for_update()
        )
    )


def archive_routine(db: Session, user_id: uuid.UUID, routine_id: uuid.UUID) -> Routine:
    """Archived routines keep their activities and history but stop counting as active."""
    routine = get_owned_or_404(db, Routine, routine_id, user_id, for_update=True)
    if routine.archived_at is None:
        for activity in _activities_for_update(db, routine.id):
            execution.stop_schedule(db, activity)
        routine.archived_at = utcnow()
        db.commit()
        db.refresh(routine)
    return routine


def restore_routine(db: Session, user_id: uuid.UUID, routine_id: uuid.UUID) -> Routine:
    lock_user(db, user_id)
    routine = get_owned_or_404(db, Routine, routine_id, user_id, for_update=True)
    if routine.archived_at is not None:
        _ensure_routine_allowed(db, user_id)
        routine.archived_at = None
        for activity in _activities_for_update(db, routine.id):
            execution.start_schedule(db, activity)
        routine.sort_order = (
            db.scalar(
                select(func.coalesce(func.max(Routine.sort_order) + 1, 0)).where(
                    Routine.user_id == user_id, Routine.archived_at.is_(None)
                )
            )
            or 0
        )
        db.commit()
        db.refresh(routine)
    return routine


def delete_routine(db: Session, user_id: uuid.UUID, routine_id: uuid.UUID) -> None:
    """Permanently delete a routine that has never been tracked.

    Completion history is never removed through ordinary operations (PRD §5.9), so a
    routine whose activities have any occurrences must be archived instead.
    """
    routine = get_owned_or_404(db, Routine, routine_id, user_id, for_update=True)
    activity_ids = list(
        db.scalars(select(RoutineActivity.id).where(RoutineActivity.routine_id == routine.id))
    )
    if execution.has_history(db, activity_ids):
        raise ConflictError(
            "This routine has completion history, so it can only be archived.",
            code="routine_has_history",
        )
    execution.delete_occurrences(db, activity_ids)
    for activity in db.scalars(
        select(RoutineActivity).where(RoutineActivity.routine_id == routine.id)
    ):
        db.delete(activity)
    db.flush()
    db.delete(routine)
    db.commit()


def apply_order(
    current: Sequence[uuid.UUID], requested: Sequence[uuid.UUID]
) -> dict[uuid.UUID, int]:
    """Validate a full reorder request; return id -> new sort_order."""
    if len(set(requested)) != len(requested) or set(requested) != set(current):
        raise InvalidOrderError()
    return {item_id: index for index, item_id in enumerate(requested)}


def reorder_routines(db: Session, user_id: uuid.UUID, ids: Sequence[uuid.UUID]) -> list[Routine]:
    """Reorder the user's active routines. Archived routines keep their place at the end."""
    lock_user(db, user_id)
    routines = list_routines(db, user_id, include_archived=False)
    order = apply_order([r.id for r in routines], ids)
    for routine in routines:
        routine.sort_order = order[routine.id]
    db.commit()
    return list_routines(db, user_id, include_archived=False)
