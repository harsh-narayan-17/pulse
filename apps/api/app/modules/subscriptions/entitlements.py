"""Central feature access (PRD §3.6).

Every plan-dependent decision in the backend goes through this module, and the
frontend reads the same map from `GET /api/v1/users/me/entitlements` instead of
checking plan names itself.
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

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


class PremiumRequiredError(ForbiddenError):
    code = "premium_required"
    default_message = "This is a Premium feature."


Feature = Literal["routine_statistics", "historical_analytics"]


def require_feature(feature: Feature) -> Callable[..., Entitlements]:
    """A route dependency that rejects users whose plan lacks `feature` (403
    `premium_required`). Routes declare what they need; plan names stay in this module."""
    from app.common.dependencies import DbSession
    from app.modules.auth.dependencies import CurrentUser

    def dependency(user: CurrentUser, db: DbSession) -> Entitlements:
        entitlements = entitlements_for(db, user.id)
        if not getattr(entitlements, feature):
            raise PremiumRequiredError(
                "Upgrade to Premium to see your history and routine statistics.",
                details={"feature": feature},
            )
        return entitlements

    return dependency
