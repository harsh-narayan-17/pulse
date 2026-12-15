import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request

from app.common.dependencies import DbSession
from app.core.exceptions import UnauthorizedError
from app.modules.auth import service
from app.modules.auth.cookies import ACCESS_COOKIE
from app.modules.auth.tokens import InvalidAccessTokenError, decode_access_token
from app.modules.users.models import User


@dataclass(frozen=True)
class AuthContext:
    user: User
    session_id: uuid.UUID


def get_auth_context(request: Request, db: DbSession) -> AuthContext:
    """Authenticate the request from the access-token cookie.

    Rejects missing, malformed or expired tokens, and tokens whose session has been
    ended (logout, logout everywhere, password reset, detected token theft).
    """
    raw = request.cookies.get(ACCESS_COOKIE)
    if not raw:
        raise UnauthorizedError()
    try:
        claims = decode_access_token(raw)
    except InvalidAccessTokenError:
        raise UnauthorizedError("Your session has expired.", code="token_invalid") from None
    user = db.get(User, claims.user_id)
    if user is None or not service.is_session_active(db, user.id, claims.session_id):
        raise UnauthorizedError("Your session has ended.", code="session_revoked")
    return AuthContext(user=user, session_id=claims.session_id)


def get_current_user(context: Annotated[AuthContext, Depends(get_auth_context)]) -> User:
    return context.user


CurrentAuth = Annotated[AuthContext, Depends(get_auth_context)]
CurrentUser = Annotated[User, Depends(get_current_user)]
