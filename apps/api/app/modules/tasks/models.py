import uuid
from datetime import date, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.models import CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin, str_enum
from app.core.database import Base


class TaskStatus(StrEnum):
    PENDING = "pending"
    COMPLETED = "completed"


class TaskBucket(StrEnum):
    TODAY = "today"
    TOMORROW = "tomorrow"
    SOMEDAY = "someday"


class TaskPriority(StrEnum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"


class Task(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """An independent task.

    Deadline: at most one of `due_date` (date-only, evaluated in the user's timezone)
    or `due_at` (exact UTC instant). Undated tasks must carry a `manual_bucket`; dated
    tasks must not, because their bucket is derived from the date. The displayed bucket
    and backlog flag are always computed, never stored.
    """

    __tablename__ = "tasks"
    __table_args__ = (
        UniqueConstraint("id", "user_id"),
        Index("ix_tasks_user_id_status", "user_id", "status"),
        Index("ix_tasks_user_id_due_date", "user_id", "due_date"),
        Index("ix_tasks_user_id_due_at", "user_id", "due_at"),
        CheckConstraint("length(trim(title)) > 0", name="title_not_blank"),
        CheckConstraint(
            "NOT (due_date IS NOT NULL AND due_at IS NOT NULL)", name="single_deadline"
        ),
        CheckConstraint(
            "(manual_bucket IS NULL) = (due_date IS NOT NULL OR due_at IS NOT NULL)",
            name="bucket_only_when_undated",
        ),
        CheckConstraint(
            "(status = 'completed') = (completed_at IS NOT NULL)", name="completed_at_matches"
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(500))
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[TaskStatus] = mapped_column(
        str_enum(TaskStatus, "task_status"),
        default=TaskStatus.PENDING,
        server_default=TaskStatus.PENDING.value,
    )
    priority: Mapped[TaskPriority] = mapped_column(
        str_enum(TaskPriority, "task_priority"),
        default=TaskPriority.NORMAL,
        server_default=TaskPriority.NORMAL.value,
    )
    manual_bucket: Mapped[TaskBucket | None] = mapped_column(str_enum(TaskBucket, "task_bucket"))
    due_date: Mapped[date | None]
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sort_order: Mapped[int] = mapped_column(default=0, server_default="0")
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    events: Mapped[list["TaskEvent"]] = relationship(
        back_populates="task", order_by="TaskEvent.seq", passive_deletes=True
    )


class TaskEventType(StrEnum):
    CREATED = "created"
    UPDATED = "updated"
    COMPLETED = "completed"
    REOPENED = "reopened"
    RESCHEDULED = "rescheduled"
    BUCKET_CHANGED = "bucket_changed"
    ARCHIVED = "archived"
    RESTORED = "restored"


class TaskEvent(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Append-only history of meaningful task changes (e.g. the original due date
    before a reschedule)."""

    __tablename__ = "task_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["task_id", "user_id"], ["tasks.id", "tasks.user_id"], ondelete="CASCADE"
        ),
        Index("ix_task_events_task_id_created_at", "task_id", "created_at"),
    )

    task_id: Mapped[uuid.UUID]
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    # Insertion order. Several events can share a timestamp (one request, or one
    # transaction), so history is ordered by this, not by created_at.
    seq: Mapped[int] = mapped_column(BigInteger, Identity(always=True), unique=True)
    event_type: Mapped[TaskEventType] = mapped_column(str_enum(TaskEventType, "task_event_type"))
    previous_value: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    new_value: Mapped[dict[str, Any] | None] = mapped_column(JSONB)

    task: Mapped[Task] = relationship(back_populates="events")
