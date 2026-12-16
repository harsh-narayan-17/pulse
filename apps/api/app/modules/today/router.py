from fastapi import APIRouter

from app.common.dependencies import DbSession
from app.common.schemas import ErrorResponse
from app.modules.auth.dependencies import CurrentUser
from app.modules.routine_execution.service import agenda
from app.modules.routines.service import list_routines
from app.modules.tasks.service import tasks_for_today
from app.modules.today.schemas import TodayOut

router = APIRouter(
    prefix="/today",
    tags=["today"],
    responses={401: {"model": ErrorResponse, "description": "Not authenticated"}},
)


@router.get("")
def get_today(user: CurrentUser, db: DbSession) -> TodayOut:
    """The Today screen in one call: today's routine activities with their period
    progress, today's tasks (backlog included), tomorrow's count and the progress
    summary. Completing things still goes through the routine and task endpoints."""
    return TodayOut.build(
        agenda(db, user.id),
        tasks_for_today(db, user.id),
        list_routines(db, user.id, include_archived=False),
    )
