import datetime as dt
import uuid
from enum import StrEnum
from typing import Annotated, Any

from pydantic import Field, model_validator

from app.common.schemas import APIInput, APIModel
from app.modules.tasks.models import Task, TaskBucket, TaskEventType, TaskPriority, TaskStatus
from app.modules.tasks.placement import Clock, place

TaskTitle = Annotated[str, Field(min_length=1, max_length=500)]
TaskDescription = Annotated[str, Field(max_length=5000)]

PLACEMENT_FIELDS = frozenset({"due_date", "due_time", "bucket", "schedule"})


class TaskSchedule(StrEnum):
    """Shortcut resolved on the server in the user's timezone: `today` / `tomorrow`
    set that date as the deadline; `someday` leaves the task undated in Someday."""

    TODAY = "today"
    TOMORROW = "tomorrow"
    SOMEDAY = "someday"


def _check_placement(
    due_date: dt.date | None, due_time: dt.time | None, bucket: Any, schedule: Any
) -> None:
    if sum(v is not None for v in (due_date, bucket, schedule)) > 1:
        raise ValueError("Give only one of due_date, schedule or bucket.")
    if due_time is not None and due_date is None and schedule in (None, TaskSchedule.SOMEDAY):
        raise ValueError("due_time needs a date (due_date, or schedule today/tomorrow).")


class TaskCreateIn(APIInput):
    """Placement: a `due_date` or `schedule` (today/tomorrow, optionally with a local
    `due_time`), or a `bucket` for an undated task. With none, it goes to Someday."""

    title: TaskTitle
    description: TaskDescription | None = None
    priority: TaskPriority = TaskPriority.NORMAL
    due_date: dt.date | None = None
    due_time: dt.time | None = None
    bucket: TaskBucket | None = None
    schedule: TaskSchedule | None = None

    @model_validator(mode="after")
    def _placement(self) -> "TaskCreateIn":
        _check_placement(self.due_date, self.due_time, self.bucket, self.schedule)
        return self


class TaskUpdateIn(APIInput):
    """Partial update. Sending any of `due_date`, `due_time`, `bucket`, `schedule`
    replaces the whole placement (omitted ones count as empty): e.g. `{"bucket": "someday"}` clears
    the date, `{"due_date": "2027-01-05"}` sets a date with no time."""

    title: TaskTitle | None = None
    description: TaskDescription | None = None
    priority: TaskPriority | None = None
    due_date: dt.date | None = None
    due_time: dt.time | None = None
    bucket: TaskBucket | None = None
    schedule: TaskSchedule | None = None

    @model_validator(mode="after")
    def _valid(self) -> "TaskUpdateIn":
        fields = self.model_fields_set
        if not fields:
            raise ValueError("Provide at least one field to update.")
        for name in ("title", "priority"):
            if name in fields and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null.")
        if fields & PLACEMENT_FIELDS:
            _check_placement(self.due_date, self.due_time, self.bucket, self.schedule)
        return self

    @property
    def changes_placement(self) -> bool:
        return bool(self.model_fields_set & PLACEMENT_FIELDS)


class TaskState(StrEnum):
    """`current`: unfinished tasks plus those completed today (what the lists show).
    `pending`: unfinished only. `completed`: finished, most recent first."""

    CURRENT = "current"
    PENDING = "pending"
    COMPLETED = "completed"


class TaskSort(StrEnum):
    MANUAL = "manual"  # your own order (sort_order)
    DUE = "due"  # earliest deadline first; undated last
    PRIORITY = "priority"  # high to low, then manual order
    CREATED = "created"  # newest first


class TaskOut(APIModel):
    id: uuid.UUID
    title: str
    description: str | None
    priority: TaskPriority
    status: TaskStatus
    # Derived from the deadline, the user's timezone and now; never stored.
    bucket: TaskBucket
    is_backlog: bool
    is_overdue: bool
    # The deadline in the user's local terms; `due_at` is the exact instant if timed.
    due_date: dt.date | None
    due_time: str | None  # "HH:MM"
    due_at: dt.datetime | None
    manual_bucket: TaskBucket | None
    sort_order: int
    completed_at: dt.datetime | None
    archived_at: dt.datetime | None
    created_at: dt.datetime
    updated_at: dt.datetime

    @classmethod
    def from_task(cls, task: Task, clock: Clock) -> "TaskOut":
        p = place(task, clock)
        return cls(
            id=task.id,
            title=task.title,
            description=task.description,
            priority=task.priority,
            status=task.status,
            bucket=p.bucket,
            is_backlog=p.is_backlog,
            is_overdue=p.is_overdue,
            due_date=p.due_date,
            due_time=p.due_time.strftime("%H:%M") if p.due_time else None,
            due_at=task.due_at,
            manual_bucket=task.manual_bucket,
            sort_order=task.sort_order,
            completed_at=task.completed_at,
            archived_at=task.archived_at,
            created_at=task.created_at,
            updated_at=task.updated_at,
        )


class TaskEventOut(APIModel):
    id: uuid.UUID
    event_type: TaskEventType
    previous_value: dict[str, Any] | None
    new_value: dict[str, Any] | None
    created_at: dt.datetime
