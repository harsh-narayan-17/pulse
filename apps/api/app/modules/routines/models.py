import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.models import TimestampMixin, UUIDPrimaryKeyMixin
from app.core.database import Base

if TYPE_CHECKING:
    from app.modules.routine_activities.models import RoutineActivity


class Routine(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "routines"
    __table_args__ = (
        # Target for composite foreign keys that guarantee children share the owner.
        UniqueConstraint("id", "user_id"),
        Index("ix_routines_user_id_sort_order", "user_id", "sort_order"),
        CheckConstraint("length(trim(name)) > 0", name="name_not_blank"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(default=0, server_default="0")
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    activities: Mapped[list["RoutineActivity"]] = relationship(
        back_populates="routine", order_by="RoutineActivity.sort_order"
    )
