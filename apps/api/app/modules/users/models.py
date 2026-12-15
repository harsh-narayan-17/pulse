from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import TimestampMixin, UUIDPrimaryKeyMixin
from app.core.database import Base


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        # Emails are normalised to lower case by the service layer; enforce it here too
        # so the plain unique constraint is effectively case-insensitive.
        CheckConstraint("email = lower(email)", name="email_lowercase"),
        CheckConstraint("length(trim(name)) > 0", name="name_not_blank"),
    )

    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    # IANA identifier, e.g. "Asia/Kolkata". Validated by the service layer.
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", server_default="UTC")
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
