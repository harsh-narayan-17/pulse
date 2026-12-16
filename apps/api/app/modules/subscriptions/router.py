from fastapi import APIRouter

from app.common.dependencies import DbSession
from app.common.schemas import APIModel, ErrorResponse
from app.modules.auth.dependencies import CurrentUser
from app.modules.routines.service import active_routine_count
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


@router.get("/entitlements")
def get_entitlements(user: CurrentUser, db: DbSession) -> EntitlementsOut:
    """What the user's plan allows. The frontend gates UI on this, never on plan names."""
    ent = entitlements_for(db, user.id)
    active = active_routine_count(db, user.id)
    return EntitlementsOut(
        plan=ent.plan,
        max_active_routines=ent.max_active_routines,
        active_routines=active,
        can_create_routine=ent.max_active_routines is None or active < ent.max_active_routines,
        multiple_routines=ent.multiple_routines,
        routine_statistics=ent.routine_statistics,
        historical_analytics=ent.historical_analytics,
    )
