from fastapi import APIRouter

from app.common.dependencies import DbSession
from app.common.schemas import ErrorResponse
from app.modules.auth.dependencies import CurrentUser
from app.modules.users import service
from app.modules.users.schemas import ProfileUpdateIn, UserOut

router = APIRouter(
    prefix="/users",
    tags=["users"],
    responses={401: {"model": ErrorResponse, "description": "Not authenticated"}},
)


@router.get("/me")
def get_me(user: CurrentUser) -> UserOut:
    return UserOut.from_user(user)


@router.patch("/me")
def update_me(body: ProfileUpdateIn, user: CurrentUser, db: DbSession) -> UserOut:
    return UserOut.from_user(service.update_profile(db, user, body))
