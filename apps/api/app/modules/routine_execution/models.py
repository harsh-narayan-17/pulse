import uuid
from datetime import date, datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    SmallInteger,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.models import CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin, str_enum
from app.core.database import Base

if TYPE_CHECKING:
    from app.modules.routine_activities.models import RoutineActivity


class OccurrenceStatus(StrEnum):
    PENDING = "pending"
    COMPLETED = "completed"
    MISSED = "missed"


class RoutineOccurrence(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One expected period of an activity.

    Periods are *local calendar dates* in the user's timezone, inclusive on both ends:
    a daily or selected-weekday occurrence has period_start == period_end ==
    scheduled_date; a weekly / N-times-per-week occurrence spans Monday..Sunday; a
    monthly one spans the calendar month. `target_count` is snapshotted from the
    activity when the occurrence is created, so later recurrence edits don't rewrite
    history.
    """

    __tablename__ = "routine_occurrences"
    __table_args__ = (
        ForeignKeyConstraint(
            ["activity_id", "user_id"], ["routine_activities.id", "routine_activities.user_id"]
        ),
        # Including period_end keeps periods of different lengths distinct if an
        # activity's recurrence changes mid-period (e.g. weekly -> daily on a Monday).
        UniqueConstraint("activity_id", "period_start", "period_end"),
        UniqueConstraint("id", "activity_id", "user_id"),
        Index("ix_routine_occurrences_user_id_period", "user_id", "period_start", "period_end"),
        CheckConstraint("period_end >= period_start", name="period_order"),
        CheckConstraint(
            "scheduled_date IS NULL OR scheduled_date BETWEEN period_start AND period_end",
            name="scheduled_in_period",
        ),
        CheckConstraint("target_count >= 1", name="target_positive"),
    )

    activity_id: Mapped[uuid.UUID]
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    period_start: Mapped[date]
    period_end: Mapped[date]
    scheduled_date: Mapped[date | None]
    target_count: Mapped[int] = mapped_column(SmallInteger, default=1, server_default="1")
    status: Mapped[OccurrenceStatus] = mapped_column(
        str_enum(OccurrenceStatus, "occurrence_status"),
        default=OccurrenceStatus.PENDING,
        server_default=OccurrenceStatus.PENDING.value,
    )

    activity: Mapped["RoutineActivity"] = relationship()
    completions: Mapped[list["RoutineCompletion"]] = relationship(
        back_populates="occurrence", order_by="RoutineCompletion.completed_at"
    )


class RoutineCompletion(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """An actual completion record. Undo sets `undone_at` instead of deleting the row,
    so history is never lost through ordinary UI operations."""

    __tablename__ = "routine_completions"
    __table_args__ = (
        # Must belong to the same activity and user as its occurrence.
        ForeignKeyConstraint(
            ["occurrence_id", "activity_id", "user_id"],
            [
                "routine_occurrences.id",
                "routine_occurrences.activity_id",
                "routine_occurrences.user_id",
            ],
        ),
        # At most one live completion per occurrence per local day.
        Index(
            "uq_routine_completions_occurrence_id_completion_date_live",
            "occurrence_id",
            "completion_date",
            unique=True,
            postgresql_where=text("undone_at IS NULL"),
        ),
        Index("ix_routine_completions_user_id_completion_date", "user_id", "completion_date"),
        Index(
            "ix_routine_completions_activity_id_completion_date", "activity_id", "completion_date"
        ),
    )

    occurrence_id: Mapped[uuid.UUID]
    activity_id: Mapped[uuid.UUID]
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # The user's local date at completion time.
    completion_date: Mapped[date]
    undone_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    occurrence: Mapped[RoutineOccurrence] = relationship(back_populates="completions")
