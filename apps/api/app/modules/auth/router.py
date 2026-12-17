import contextlib
import logging
import time
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status

from app.common.dependencies import DbSession
from app.common.schemas import ErrorResponse
from app.core.config import get_settings
from app.core.email import EmailSender, get_email_sender
from app.core.exceptions import UnauthorizedError, error_response
from app.core.rate_limit import limit_by_ip, limiter
from app.modules.auth import service
from app.modules.auth.cookies import (
    ACCESS_COOKIE,
    REFRESH_COOKIE,
    clear_session_cookies,
    set_session_cookies,
)
from app.modules.auth.dependencies import CurrentAuth, CurrentUser
from app.modules.auth.schemas import (
    LoginIn,
    PasswordChangeIn,
    PasswordResetConfirmIn,
    PasswordResetRequestIn,
    RegisterIn,
    TokenIn,
)
from app.modules.auth.tokens import InvalidAccessTokenError, decode_access_token
from app.modules.users.schemas import UserOut

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/auth",
    tags=["auth"],
    responses={
        401: {"model": ErrorResponse, "description": "Not authenticated"},
        429: {"model": ErrorResponse, "description": "Rate limited"},
    },
)

Sender = Annotated[EmailSender, Depends(get_email_sender)]

MINUTE = 60
HOUR = 3600


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_by_ip("register", 10, HOUR))],
    responses={409: {"model": ErrorResponse, "description": "Email already registered"}},
)
def register(body: RegisterIn, response: Response, db: DbSession, sender: Sender) -> UserOut:
    """Create an account, sign in, and email a verification link."""
    user, tokens = service.register(db, body, sender)
    set_session_cookies(response, tokens)
    return UserOut.from_user(user)


@router.post("/login", dependencies=[Depends(limit_by_ip("login", 20, 5 * MINUTE))])
def login(body: LoginIn, response: Response, db: DbSession) -> UserOut:
    # Per-account limit as well, so a distributed attack on one account is still slowed.
    limiter.hit(f"login:email:{service.normalize_email(body.email)}", 10, 15 * MINUTE)
    user, tokens = service.login(db, body.email, body.password)
    set_session_cookies(response, tokens)
    return UserOut.from_user(user)


@router.post(
    "/refresh",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    dependencies=[Depends(limit_by_ip("refresh", 60, MINUTE))],
)
def refresh(request: Request, db: DbSession) -> Response:
    """Rotate the refresh cookie and issue a new access cookie.

    On failure the session cookies are cleared, so the browser drops a dead session.
    """
    try:
        raw = request.cookies.get(REFRESH_COOKIE)
        if not raw:
            raise UnauthorizedError("You are not signed in.", code="session_expired")
        tokens = service.refresh_session(db, raw)
    except UnauthorizedError as exc:
        failure = error_response(exc.status_code, exc.code, exc.message)
        clear_session_cookies(failure)
        return failure
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    set_session_cookies(response, tokens)
    return response


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, db: DbSession) -> None:
    """End this session. Works even if the access token has already expired."""
    session_id = None
    if raw_access := request.cookies.get(ACCESS_COOKIE):
        with contextlib.suppress(InvalidAccessTokenError):
            session_id = decode_access_token(raw_access).session_id
    service.logout(db, request.cookies.get(REFRESH_COOKIE), session_id)
    clear_session_cookies(response)


@router.post("/logout-all", status_code=status.HTTP_204_NO_CONTENT)
def logout_all(auth: CurrentAuth, response: Response, db: DbSession) -> None:
    """End every session of the current user, on all devices."""
    service.logout_everywhere(db, auth.user)
    clear_session_cookies(response)


@router.post(
    "/verify-email",
    dependencies=[Depends(limit_by_ip("verify-email", 20, HOUR))],
    responses={400: {"model": ErrorResponse, "description": "Invalid or expired token"}},
)
def verify_email(body: TokenIn, db: DbSession) -> UserOut:
    """Confirm an email address from the emailed link. Does not require being signed in."""
    return UserOut.from_user(service.verify_email(db, body.token))


@router.post("/verify-email/resend", status_code=status.HTTP_202_ACCEPTED)
def resend_verification(user: CurrentUser, db: DbSession, sender: Sender) -> None:
    limiter.hit(f"verify-resend:user:{user.id}", 3, HOUR)
    service.resend_verification_email(db, user, sender)


@router.post(
    "/password-reset/request",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(limit_by_ip("reset-request", 10, HOUR))],
)
def request_password_reset(body: PasswordResetRequestIn, db: DbSession, sender: Sender) -> None:
    """Email a reset link. Always responds 202, after the same minimum time, whether or
    not the account exists."""
    started = time.monotonic()
    limiter.hit(f"reset-request:email:{service.normalize_email(body.email)}", 3, HOUR)
    service.request_password_reset(db, body.email, sender)
    floor = get_settings().password_reset_min_seconds
    elapsed = time.monotonic() - started
    if elapsed < floor:
        time.sleep(floor - elapsed)
    elif floor:
        logger.warning("Password reset took %.1fs, longer than its %.1fs floor", elapsed, floor)


@router.post(
    "/password-reset/confirm",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(limit_by_ip("reset-confirm", 20, HOUR))],
    responses={400: {"model": ErrorResponse, "description": "Invalid or expired token"}},
)
def confirm_password_reset(body: PasswordResetConfirmIn, response: Response, db: DbSession) -> None:
    """Set a new password and sign out all sessions."""
    service.reset_password(db, body.token, body.new_password)
    clear_session_cookies(response)


@router.post(
    "/password/change",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={400: {"model": ErrorResponse, "description": "Current password incorrect"}},
)
def change_password(
    body: PasswordChangeIn, auth: CurrentAuth, db: DbSession, sender: Sender
) -> None:
    """Change the password while signed in. Other sessions are signed out; this one stays."""
    limiter.hit(f"password-change:user:{auth.user.id}", 5, 15 * MINUTE)
    service.change_password(
        db, auth.user, auth.session_id, body.current_password, body.new_password, sender
    )
