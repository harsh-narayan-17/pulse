import uuid

from fastapi import APIRouter

from app.common.dependencies import DbSession
from app.common.schemas import APIInput, APIModel, ErrorResponse
from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.modules.auth.dependencies import CurrentUser
from app.modules.routines.service import active_routine_count
from app.modules.subscriptions import service
from app.modules.subscriptions.entitlements import entitlements_for
from app.modules.subscriptions.models import SubscriptionPlan

router = APIRouter(
    prefix="/users/me",
    tags=["subscriptions"],
    responses={401: {"model": ErrorResponse, "description": "Not authenticated"}},
)


class EntitlementsOut(APIModel):
    plan: SubscriptionPlan
    max_active_routines: int | None
    active_routines: int
    can_create_routine: bool
    multiple_routines: bool
    routine_statistics: bool
    historical_analytics: bool


def _entitlements(db: DbSession, user_id: uuid.UUID) -> EntitlementsOut:
    ent = entitlements_for(db, user_id)
    active = active_routine_count(db, user_id)
    return EntitlementsOut(
        plan=ent.plan,
        max_active_routines=ent.max_active_routines,
        active_routines=active,
        can_create_routine=ent.max_active_routines is None or active < ent.max_active_routines,
        multiple_routines=ent.multiple_routines,
        routine_statistics=ent.routine_statistics,
        historical_analytics=ent.historical_analytics,
    )


@router.get("/entitlements")
def get_entitlements(user: CurrentUser, db: DbSession) -> EntitlementsOut:
    """What the user's plan allows. The frontend gates UI on this, never on plan names."""
    return _entitlements(db, user.id)


class PlanIn(APIInput):
    plan: SubscriptionPlan


@router.put(
    "/plan",
    responses={404: {"model": ErrorResponse, "description": "Not available in production"}},
)
def set_plan(body: PlanIn, user: CurrentUser, db: DbSession) -> EntitlementsOut:
    """Development only: switch between Free and Premium without billing. Returns 404
    in production, where plans will change through the payment provider."""
    if get_settings().environment == "production":
        raise NotFoundError()
    service.set_plan(db, user.id, body.plan)
    return _entitlements(db, user.id)
