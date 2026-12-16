"""Plan changes. Billing isn't integrated yet (PRD §3.6): subscriptions are
"internal", and the only way to change plan is the development switch below."""

import uuid

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.common import time as clock
from app.modules.subscriptions.models import (
    CURRENT_STATUSES,
    Subscription,
    SubscriptionPlan,
    SubscriptionStatus,
)
from app.modules.users.models import User


def set_plan(db: Session, user_id: uuid.UUID, plan: SubscriptionPlan) -> None:
    """End the user's current subscription and, for Premium, start an internal one.

    Downgrading keeps everything: routines beyond the Free limit stay active, but no
    new routine can be created until the user is back under the limit.
    """
    db.execute(select(User.id).where(User.id == user_id).with_for_update())
    db.execute(
        update(Subscription)
        .where(Subscription.user_id == user_id, Subscription.status.in_(CURRENT_STATUSES))
        # The change time is kept in updated_at; the billing period is left as it was.
        .values(status=SubscriptionStatus.CANCELED)
    )
    if plan == SubscriptionPlan.PREMIUM:
        db.add(
            Subscription(
                user_id=user_id,
                plan=SubscriptionPlan.PREMIUM,
                status=SubscriptionStatus.ACTIVE,
                provider="internal",
                current_period_start=clock.utcnow(),
            )
        )
    db.commit()
