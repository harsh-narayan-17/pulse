"""Central feature access (PRD §3.6).

Every plan-dependent decision in the backend goes through this module, and the
frontend reads the same map from `GET /api/v1/users/me/entitlements` instead of
checking plan names itself.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError
from app.modules.subscriptions.models import CURRENT_STATUSES, Subscription, SubscriptionPlan


@dataclass(frozen=True)
class Entitlements:
    plan: SubscriptionPlan
    # None = unlimited.
    max_active_routines: int | None
    routine_statistics: bool
    historical_analytics: bool

    @property
    def multiple_routines(self) -> bool:
        return self.max_active_routines is None or self.max_active_routines > 1


PLAN_ENTITLEMENTS: dict[SubscriptionPlan, Entitlements] = {
    SubscriptionPlan.FREE: Entitlements(
        plan=SubscriptionPlan.FREE,
        max_active_routines=1,
        routine_statistics=False,
        historical_analytics=False,
    ),
    SubscriptionPlan.PREMIUM: Entitlements(
        plan=SubscriptionPlan.PREMIUM,
        max_active_routines=None,
        routine_statistics=True,
        historical_analytics=True,
    ),
}


class PlanLimitError(ForbiddenError):
    code = "plan_limit_reached"
    default_message = "Your plan doesn't include this."


def current_plan(db: Session, user_id: uuid.UUID) -> SubscriptionPlan:
    """The user's plan: their current subscription's, or free if they have none."""
    plan = db.scalar(
        select(Subscription.plan).where(
            Subscription.user_id == user_id, Subscription.status.in_(CURRENT_STATUSES)
        )
    )
    return plan or SubscriptionPlan.FREE


def entitlements_for(db: Session, user_id: uuid.UUID) -> Entitlements:
    return PLAN_ENTITLEMENTS[current_plan(db, user_id)]
