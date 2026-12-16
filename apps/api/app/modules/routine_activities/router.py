import uuid

from fastapi import APIRouter, status

from app.common.dependencies import DbSession
from app.common.schemas import ErrorResponse
from app.modules.auth.dependencies import CurrentUser
from app.modules.routine_activities import service
from app.modules.routine_activities.schemas import ActivityOut, ActivityUpdateIn

router = APIRouter(
    prefix="/activities",
    tags=["activities"],
    responses={
        401: {"model": ErrorResponse, "description": "Not authenticated"},
        404: {"model": ErrorResponse, "description": "Activity not found"},
    },
)


@router.get("/{activity_id}")
def get_activity(activity_id: uuid.UUID, user: CurrentUser, db: DbSession) -> ActivityOut:
    return ActivityOut.from_model(service.get_activity(db, user.id, activity_id))


@router.patch(
    "/{activity_id}",
    responses={409: {"model": ErrorResponse, "description": "Target routine is archived"}},
)
def update_activity(
    activity_id: uuid.UUID, body: ActivityUpdateIn, user: CurrentUser, db: DbSession
) -> ActivityOut:
    return ActivityOut.from_model(service.update_activity(db, user.id, activity_id, body))


@router.post("/{activity_id}/archive")
def archive_activity(activity_id: uuid.UUID, user: CurrentUser, db: DbSession) -> ActivityOut:
    return ActivityOut.from_model(service.archive_activity(db, user.id, activity_id))


@router.post(
    "/{activity_id}/restore",
    responses={409: {"model": ErrorResponse, "description": "Its routine is archived"}},
)
def restore_activity(activity_id: uuid.UUID, user: CurrentUser, db: DbSession) -> ActivityOut:
    return ActivityOut.from_model(service.restore_activity(db, user.id, activity_id))


@router.delete(
    "/{activity_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={409: {"model": ErrorResponse, "description": "Has history; archive instead"}},
)
def delete_activity(activity_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    service.delete_activity(db, user.id, activity_id)
