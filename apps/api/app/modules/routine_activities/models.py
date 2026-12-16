import uuid
from datetime import date, datetime
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.models import TimestampMixin, UUIDPrimaryKeyMixin, str_enum
from app.core.database import Base

if TYPE_CHECKING:
    from app.modules.routines.models import Routine


class RecurrenceType(StrEnum):
    """How often an activity is expected. `recurrence_config` shape per type:

    - daily:           {}
    - weekdays:        {"weekdays": [1, 3, 6]}   ISO weekdays, 1 = Monday … 7 = Sunday
    - times_per_week:  {"target_count": 3}
    - weekly:          {"interval": 1}
    - monthly:         {"interval": 1}
    - custom:          defined in Phase 5, after the standard types are reliable
    """

    DAILY = "daily"
    WEEKDAYS = "weekdays"
    TIMES_PER_WEEK = "times_per_week"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    CUSTOM = "custom"


class RoutineActivity(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """The *definition* of a recurring activity. Completion history lives in
    routine_occurrences / routine_completions, never on this row."""

    __tablename__ = "routine_activities"
    __table_args__ = (
        # The activity's owner must be the routine's owner. NO ACTION (default) on delete:
        # a routine with activities cannot be hard-deleted by accident, but deleting the
        # user removes everything in one statement.
        ForeignKeyConstraint(["routine_id", "user_id"], ["routines.id", "routines.user_id"]),
        UniqueConstraint("id", "user_id"),
        Index("ix_routine_activities_routine_id_sort_order", "routine_id", "sort_order"),
        CheckConstraint("length(trim(name)) > 0", name="name_not_blank"),
        CheckConstraint("jsonb_typeof(recurrence_config) = 'object'", name="config_is_object"),
    )

    routine_id: Mapped[uuid.UUID]
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    # Lucide icon name shown next to the activity (e.g. "book-open"); optional.
    icon: Mapped[str | None] = mapped_column(String(50))
    recurrence_type: Mapped[RecurrenceType] = mapped_column(
        str_enum(RecurrenceType, "recurrence_type")
    )
    recurrence_config: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default="{}"
    )
    sort_order: Mapped[int] = mapped_column(default=0, server_default="0")
    # False = paused: kept in the routine but not scheduled.
    is_active: Mapped[bool] = mapped_column(default=True, server_default="true")
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # The last local date whose periods have been written to routine_occurrences. The
    # schedule is filled in lazily from the day after this, so no cron job is needed;
    # pausing, rescheduling and restoring move it to skip days that weren't expected.
    # NULL (rows from before Phase 5) means "from the day before created_at".
    scheduled_through: Mapped[date | None]

    routine: Mapped["Routine"] = relationship(back_populates="activities")
