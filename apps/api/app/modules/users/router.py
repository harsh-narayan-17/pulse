from fastapi import APIRouter, Response, status

from app.common.dependencies import DbSession
from app.common.schemas import ErrorResponse
from app.core.rate_limit import limiter
from app.modules.auth import service as auth_service
from app.modules.auth.cookies import clear_session_cookies
from app.modules.auth.dependencies import CurrentUser
from app.modules.auth.schemas import AccountDeleteIn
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


@router.delete(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={400: {"model": ErrorResponse, "description": "Password incorrect"}},
)
def delete_me(body: AccountDeleteIn, user: CurrentUser, db: DbSession, response: Response) -> None:
    """Permanently delete the account and all its data (routines, history, tasks,
    subscriptions, sessions), after confirming the password. Signs this browser out."""
    limiter.hit(f"delete-account:user:{user.id}", 5, 15 * 60)
    auth_service.delete_account(db, user, body.password)
    clear_session_cookies(response)
