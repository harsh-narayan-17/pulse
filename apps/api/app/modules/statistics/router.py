from fastapi import APIRouter, Depends, Query

from app.common.dependencies import DbSession
from app.common.schemas import ErrorResponse
from app.modules.auth.dependencies import CurrentUser
from app.modules.statistics import service
from app.modules.statistics.schemas import StatisticsOut, SummaryOut
from app.modules.statistics.service import StatsRange
from app.modules.subscriptions.entitlements import require_feature

router = APIRouter(
    prefix="/statistics",
    tags=["statistics"],
    responses={401: {"model": ErrorResponse, "description": "Not authenticated"}},
)


@router.get("/summary")
def get_summary(user: CurrentUser, db: DbSession) -> SummaryOut:
    """Every plan: this week so far (overall routine completion and tasks done)."""
    return SummaryOut.of(service.summary(db, user.id))


@router.get(
    "",
    dependencies=[Depends(require_feature("historical_analytics"))],
    responses={403: {"model": ErrorResponse, "description": "Premium feature"}},
)
def get_statistics(
    user: CurrentUser,
    db: DbSession,
    range: StatsRange = Query(default=StatsRange.WEEK),
) -> StatisticsOut:
    """Premium: completion history, trends, streaks, the month heatmap and statistics
    per routine and activity, calculated from recorded completions."""
    return StatisticsOut.of(service.statistics(db, user.id, range))
