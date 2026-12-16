"""Where a task shows up: bucket, backlog and overdue, derived and never stored.

Pure functions of the task's deadline, the user's timezone and the current time, so
rows are never moved at midnight; a task simply *reads* as Tomorrow today and as
Today tomorrow (PRD §3.3).

Rules:
- Undated tasks stay in their `manual_bucket` (Today, Tomorrow or Someday) until moved.
- A dated task's local due date is `due_date`, or the local date of `due_at`.
  - due today or earlier -> Today (earlier and unfinished = backlog, a flag, not a bucket)
  - due tomorrow -> Tomorrow
  - due later -> Someday, shown with its date, until it comes within a day
- Overdue = unfinished and either backlog or past its exact `due_at` instant.
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from app.modules.recurrence.engine import local_date, zone
from app.modules.tasks.models import Task, TaskBucket, TaskStatus


@dataclass(frozen=True)
class Clock:
    """The user's "now", resolved once per request."""

    timezone: str
    now: datetime  # aware, UTC

    @property
    def today(self) -> date:
        return local_date(self.timezone, self.now)

    @property
    def tomorrow(self) -> date:
        return self.today + timedelta(days=1)


@dataclass(frozen=True)
class Placement:
    bucket: TaskBucket
    is_backlog: bool
    is_overdue: bool
    due_date: date | None  # local calendar date of the deadline
    due_time: time | None  # local wall-clock time, for timestamped tasks


def local_deadline(task: Task, timezone: str) -> tuple[date | None, time | None]:
    if task.due_at is not None:
        local = task.due_at.astimezone(zone(timezone))
        return local.date(), local.time().replace(second=0, microsecond=0)
    return task.due_date, None


def place(task: Task, clock: Clock) -> Placement:
    due_date, due_time = local_deadline(task, clock.timezone)
    pending = task.status == TaskStatus.PENDING
    if due_date is None:
        bucket = task.manual_bucket or TaskBucket.SOMEDAY
    elif due_date <= clock.today:
        bucket = TaskBucket.TODAY
    elif due_date == clock.tomorrow:
        bucket = TaskBucket.TOMORROW
    else:
        bucket = TaskBucket.SOMEDAY
    backlog = pending and due_date is not None and due_date < clock.today
    overdue = pending and (backlog or (task.due_at is not None and task.due_at <= clock.now))
    return Placement(bucket, backlog, overdue, due_date, due_time)


def deadline_at(day: date, at: time, timezone: str) -> datetime:
    """The UTC instant for a local date and wall-clock time in `timezone`. A time that
    doesn't exist (skipped by a DST change) resolves to the equivalent instant after
    the gap, as zoneinfo does."""
    return datetime.combine(day, at, tzinfo=zone(timezone)).astimezone(zone("UTC"))
