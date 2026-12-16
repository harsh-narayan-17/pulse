"""Task management. Tasks are independent from routines.

Placement (bucket, backlog, overdue) is computed by `placement.place` on every read and
is never stored, so nothing moves at midnight. Every meaningful change is appended to
task_events with the previous and new values, so a reschedule never loses the
original date. History-bearing tasks are archived, not deleted.
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, time
from typing import Any

from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session

from app.common import time as clock_source
from app.common.ownership import get_owned_or_404
from app.common.pagination import PageParams
from app.core.exceptions import AppError, ConflictError
from app.modules.tasks.models import (
    Task,
    TaskBucket,
    TaskEvent,
    TaskEventType,
    TaskPriority,
    TaskStatus,
)
from app.modules.tasks.placement import Clock, deadline_at, local_deadline, place
from app.modules.tasks.schemas import (
    TaskCreateIn,
    TaskSchedule,
    TaskSort,
    TaskState,
    TaskUpdateIn,
)
from app.modules.users.models import User


class InvalidOrderError(AppError):
    status_code = 422
    code = "invalid_order"
    default_message = "The order must list each of your tasks at most once."


def clock_for(db: Session, user_id: uuid.UUID) -> Clock:
    timezone = db.scalar(select(User.timezone).where(User.id == user_id)) or "UTC"
    return Clock(timezone=timezone, now=clock_source.utcnow())


# --- placement and history helpers ---------------------------------------------------


def _snapshot(task: Task) -> dict[str, Any]:
    return {
        "due_date": task.due_date.isoformat() if task.due_date else None,
        "due_at": task.due_at.isoformat() if task.due_at else None,
        "bucket": task.manual_bucket.value if task.manual_bucket else None,
    }


def _set_placement(
    task: Task,
    due_date: date | None,
    due_time: time | None,
    bucket: TaskBucket | None,
    schedule: TaskSchedule | None,
    clock: Clock,
) -> None:
    """One source of truth per task: a timed deadline, a date, or a manual bucket."""
    if schedule == TaskSchedule.TODAY:
        due_date = clock.today
    elif schedule == TaskSchedule.TOMORROW:
        due_date = clock.tomorrow
    elif schedule == TaskSchedule.SOMEDAY:
        bucket = TaskBucket.SOMEDAY
    timezone = clock.timezone
    task.due_at = deadline_at(due_date, due_time, timezone) if due_date and due_time else None
    task.due_date = due_date if due_date and not due_time else None
    task.manual_bucket = None if due_date else (bucket or TaskBucket.SOMEDAY)


def _record(
    db: Session,
    task: Task,
    event_type: TaskEventType,
    previous: dict[str, Any] | None = None,
    new: dict[str, Any] | None = None,
) -> None:
    db.add(
        TaskEvent(
            task_id=task.id,
            user_id=task.user_id,
            event_type=event_type,
            previous_value=previous,
            new_value=new,
        )
    )


def _editable(db: Session, user_id: uuid.UUID, task_id: uuid.UUID) -> Task:
    task = get_owned_or_404(db, Task, task_id, user_id, for_update=True)
    if task.archived_at is not None:
        raise ConflictError("This task is archived. Restore it to change it.", code="task_archived")
    return task


def _next_sort_order(db: Session, user_id: uuid.UUID) -> int:
    return (
        db.scalar(
            select(func.coalesce(func.max(Task.sort_order) + 1, 0)).where(Task.user_id == user_id)
        )
        or 0
    )


# --- create / read -------------------------------------------------------------------


def create_task(db: Session, user_id: uuid.UUID, data: TaskCreateIn) -> Task:
    clock = clock_for(db, user_id)
    task = Task(
        user_id=user_id,
        title=data.title,
        description=data.description or None,
        priority=data.priority,
        sort_order=_next_sort_order(db, user_id),
    )
    _set_placement(task, data.due_date, data.due_time, data.bucket, data.schedule, clock)
    db.add(task)
    db.flush()
    _record(db, task, TaskEventType.CREATED, None, _snapshot(task) | {"title": task.title})
    db.commit()
    db.refresh(task)
    return task


def get_task(db: Session, user_id: uuid.UUID, task_id: uuid.UUID) -> Task:
    return get_owned_or_404(db, Task, task_id, user_id)


@dataclass(frozen=True)
class TaskQuery:
    state: TaskState = TaskState.CURRENT
    bucket: TaskBucket | None = None
    backlog: bool | None = None
    priority: TaskPriority | None = None
    search: str | None = None
    sort: TaskSort = TaskSort.MANUAL
    archived: bool = False


_PRIORITY_RANK = {TaskPriority.HIGH: 0, TaskPriority.NORMAL: 1, TaskPriority.LOW: 2}


def _sort_key(task: Task, clock: Clock, sort: TaskSort) -> tuple[Any, ...]:
    manual = (task.sort_order, task.created_at, task.id)
    if sort == TaskSort.DUE:
        due_date, due_time = local_deadline(task, clock.timezone)
        return (due_date is None, due_date or date.max, due_time or time.max, *manual)
    if sort == TaskSort.PRIORITY:
        return (_PRIORITY_RANK[task.priority], *manual)
    if sort == TaskSort.CREATED:
        # Newer tasks also get a higher sort_order, which settles equal timestamps.
        return (-task.created_at.timestamp(), -task.sort_order, task.id)
    return manual


def list_tasks(
    db: Session, user_id: uuid.UUID, query: TaskQuery, page: PageParams
) -> tuple[list[Task], int, Clock]:
    """Filtered, sorted tasks. Bucket and backlog are derived, so they're filtered
    after loading; the SQL narrows by state first (a person's open tasks, plus what
    they finished today)."""
    clock = clock_for(db, user_id)
    stmt = select(Task).where(
        Task.user_id == user_id,
        Task.archived_at.isnot(None) if query.archived else Task.archived_at.is_(None),
    )
    if query.state == TaskState.PENDING:
        stmt = stmt.where(Task.status == TaskStatus.PENDING)
    elif query.state == TaskState.COMPLETED:
        stmt = stmt.where(Task.status == TaskStatus.COMPLETED)
    else:
        start_of_today = deadline_at(clock.today, time(0), clock.timezone)
        stmt = stmt.where(
            or_(Task.status == TaskStatus.PENDING, Task.completed_at >= start_of_today)
        )
    if query.priority is not None:
        stmt = stmt.where(Task.priority == query.priority)
    if query.search:
        stmt = stmt.where(Task.title.icontains(query.search, autoescape=True))

    tasks = list(db.scalars(stmt))
    if query.bucket is not None or query.backlog is not None:
        placed = [(t, place(t, clock)) for t in tasks]
        tasks = [
            t
            for t, p in placed
            if (query.bucket is None or p.bucket == query.bucket)
            and (query.backlog is None or p.is_backlog == query.backlog)
        ]
    if query.state == TaskState.COMPLETED and query.sort == TaskSort.MANUAL:
        tasks.sort(key=lambda t: (-(t.completed_at.timestamp() if t.completed_at else 0), t.id))
    else:
        tasks.sort(key=lambda t: _sort_key(t, clock, query.sort))
    return tasks[page.offset : page.offset + page.limit], len(tasks), clock


@dataclass(frozen=True)
class DayTasks:
    today: list[Task]
    tomorrow_pending: int
    clock: Clock


def tasks_for_today(db: Session, user_id: uuid.UUID) -> DayTasks:
    """Today's bucket (open tasks, backlog, and what was finished today) in manual
    order, plus how many open tasks are waiting for tomorrow. One query."""
    clock = clock_for(db, user_id)
    start_of_today = deadline_at(clock.today, time(0), clock.timezone)
    tasks = db.scalars(
        select(Task).where(
            Task.user_id == user_id,
            Task.archived_at.is_(None),
            or_(Task.status == TaskStatus.PENDING, Task.completed_at >= start_of_today),
        )
    )
    today: list[Task] = []
    tomorrow_pending = 0
    for task in tasks:
        bucket = place(task, clock).bucket
        if bucket == TaskBucket.TODAY:
            today.append(task)
        elif bucket == TaskBucket.TOMORROW and task.status == TaskStatus.PENDING:
            tomorrow_pending += 1
    today.sort(key=lambda t: _sort_key(t, clock, TaskSort.MANUAL))
    return DayTasks(today=today, tomorrow_pending=tomorrow_pending, clock=clock)


def list_events(db: Session, user_id: uuid.UUID, task_id: uuid.UUID) -> list[TaskEvent]:
    task = get_owned_or_404(db, Task, task_id, user_id)
    return list(
        db.scalars(select(TaskEvent).where(TaskEvent.task_id == task.id).order_by(TaskEvent.seq))
    )


# --- changes -------------------------------------------------------------------------


def update_task(db: Session, user_id: uuid.UUID, task_id: uuid.UUID, data: TaskUpdateIn) -> Task:
    task = _editable(db, user_id, task_id)
    fields = data.model_fields_set

    before: dict[str, Any] = {}
    after: dict[str, Any] = {}
    for name in ("title", "description", "priority"):
        if name not in fields:
            continue
        value = getattr(data, name)
        if name == "description":
            value = value or None
        if getattr(task, name) != value:
            before[name], after[name] = getattr(task, name), value
            setattr(task, name, value)
    if after:
        _record(db, task, TaskEventType.UPDATED, before, after)

    if data.changes_placement:
        previous = _snapshot(task)
        _set_placement(
            task, data.due_date, data.due_time, data.bucket, data.schedule, clock_for(db, user_id)
        )
        current = _snapshot(task)
        if current != previous:
            undated_both = previous["bucket"] is not None and current["bucket"] is not None
            _record(
                db,
                task,
                TaskEventType.BUCKET_CHANGED if undated_both else TaskEventType.RESCHEDULED,
                previous,
                current,
            )
    db.commit()
    db.refresh(task)
    return task


def complete_task(db: Session, user_id: uuid.UUID, task_id: uuid.UUID) -> Task:
    """Idempotent: completing a completed task changes nothing."""
    task = _editable(db, user_id, task_id)
    if task.status != TaskStatus.COMPLETED:
        task.status = TaskStatus.COMPLETED
        task.completed_at = clock_source.utcnow()
        _record(
            db, task, TaskEventType.COMPLETED, None, {"completed_at": task.completed_at.isoformat()}
        )
        db.commit()
        db.refresh(task)
    return task


def reopen_task(db: Session, user_id: uuid.UUID, task_id: uuid.UUID) -> Task:
    """Back to pending. The completion stays in the event history."""
    task = _editable(db, user_id, task_id)
    if task.status == TaskStatus.COMPLETED:
        previous = {"completed_at": task.completed_at.isoformat() if task.completed_at else None}
        task.status = TaskStatus.PENDING
        task.completed_at = None
        _record(db, task, TaskEventType.REOPENED, previous, None)
        db.commit()
        db.refresh(task)
    return task


def archive_task(db: Session, user_id: uuid.UUID, task_id: uuid.UUID) -> Task:
    task = get_owned_or_404(db, Task, task_id, user_id, for_update=True)
    if task.archived_at is None:
        task.archived_at = clock_source.utcnow()
        _record(db, task, TaskEventType.ARCHIVED)
        db.commit()
        db.refresh(task)
    return task


def restore_task(db: Session, user_id: uuid.UUID, task_id: uuid.UUID) -> Task:
    task = get_owned_or_404(db, Task, task_id, user_id, for_update=True)
    if task.archived_at is not None:
        task.archived_at = None
        _record(db, task, TaskEventType.RESTORED)
        db.commit()
        db.refresh(task)
    return task


def delete_task(db: Session, user_id: uuid.UUID, task_id: uuid.UUID) -> None:
    """Permanently delete a task that was never completed. Completed history is kept
    (PRD §5.9), so such a task can only be archived."""
    task = get_owned_or_404(db, Task, task_id, user_id, for_update=True)
    completed_before = db.scalar(
        select(
            exists().where(
                TaskEvent.task_id == task.id, TaskEvent.event_type == TaskEventType.COMPLETED
            )
        )
    )
    if completed_before:
        raise ConflictError(
            "This task has completion history, so it can only be archived.",
            code="task_has_history",
        )
    db.delete(task)
    db.commit()


def reorder_tasks(db: Session, user_id: uuid.UUID, ids: Sequence[uuid.UUID]) -> list[Task]:
    """Put the listed tasks (typically one visible list) in the given order. They swap
    the positions they already hold, so tasks not listed keep their places."""
    if len(set(ids)) != len(ids):
        raise InvalidOrderError()
    tasks = list(
        db.scalars(
            select(Task)
            .where(Task.user_id == user_id, Task.id.in_(ids), Task.archived_at.is_(None))
            .with_for_update()
        )
    )
    if len(tasks) != len(ids):
        raise InvalidOrderError()
    by_id = {t.id: t for t in tasks}
    slots = sorted(t.sort_order for t in tasks)
    # Ties (e.g. from old data) would make the swap ambiguous; spread them out.
    if len(set(slots)) != len(slots):
        base = _next_sort_order(db, user_id)
        slots = list(range(base, base + len(slots)))
    for task_id, slot in zip(ids, slots, strict=True):
        by_id[task_id].sort_order = slot
    db.commit()
    return [by_id[i] for i in ids]
