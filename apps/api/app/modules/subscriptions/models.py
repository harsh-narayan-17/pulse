import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import TimestampMixin, UUIDPrimaryKeyMixin, str_enum
from app.core.database import Base


class SubscriptionPlan(StrEnum):
    FREE = "free"
    PREMIUM = "premium"


class SubscriptionStatus(StrEnum):
    ACTIVE = "active"
    TRIALING = "trialing"
    PAST_DUE = "past_due"
    CANCELED = "canceled"
    EXPIRED = "expired"


# Statuses that make a subscription the user's *current* one.
CURRENT_STATUSES = (
    SubscriptionStatus.ACTIVE,
    SubscriptionStatus.TRIALING,
    SubscriptionStatus.PAST_DUE,
)


class Subscription(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Subscription history. A user with no current subscription is on the free plan.

    The user's tier is derived from here (via the entitlement service), never stored
    on `users`, so there is a single source of truth.
    """

    __tablename__ = "subscriptions"
    __table_args__ = (
        # At most one current subscription per user.
        Index(
            "uq_subscriptions_user_id_current",
            "user_id",
            unique=True,
            postgresql_where=text("status IN ('active', 'trialing', 'past_due')"),
        ),
        UniqueConstraint("provider", "provider_subscription_id"),
        CheckConstraint(
            "current_period_end IS NULL OR current_period_start IS NULL "
            "OR current_period_end > current_period_start",
            name="period_order",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    plan: Mapped[SubscriptionPlan] = mapped_column(str_enum(SubscriptionPlan, "subscription_plan"))
    status: Mapped[SubscriptionStatus] = mapped_column(
        str_enum(SubscriptionStatus, "subscription_status")
    )
    # "internal" until payment integration exists (post-launch).
    provider: Mapped[str] = mapped_column(String(32), default="internal", server_default="internal")
    provider_subscription_id: Mapped[str | None] = mapped_column(String(255))
    current_period_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    current_period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
