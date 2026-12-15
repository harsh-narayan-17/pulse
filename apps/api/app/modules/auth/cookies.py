"""Session cookies.

All cookies are HttpOnly (unreadable by JavaScript) and SameSite=Lax. The browser
talks to the API through the web app's own origin (Next.js proxies /api/v1), so these
are first-party cookies. The refresh cookie is only sent to the auth endpoints.

`pulse_session` holds no secret: it only tells the web app's server-side route guard
that a session *may* exist (it lives as long as the refresh token), because that
guard can't see the path-scoped refresh cookie. Real authentication is always done
by the API.
"""

from dataclasses import dataclass

from fastapi import Response

from app.core.config import get_settings

ACCESS_COOKIE = "pulse_access"
REFRESH_COOKIE = "pulse_refresh"
REFRESH_COOKIE_PATH = "/api/v1/auth"
SESSION_HINT_COOKIE = "pulse_session"


@dataclass(frozen=True)
class SessionTokens:
    access_token: str
    refresh_token: str


def set_session_cookies(response: Response, tokens: SessionTokens) -> None:
    settings = get_settings()
    response.set_cookie(
        ACCESS_COOKIE,
        tokens.access_token,
        max_age=settings.access_token_ttl_minutes * 60,
        path="/",
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
    )
    response.set_cookie(
        REFRESH_COOKIE,
        tokens.refresh_token,
        max_age=settings.refresh_token_ttl_days * 24 * 3600,
        path=REFRESH_COOKIE_PATH,
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
    )
    response.set_cookie(
        SESSION_HINT_COOKIE,
        "1",
        max_age=settings.refresh_token_ttl_days * 24 * 3600,
        path="/",
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
    )


def clear_session_cookies(response: Response) -> None:
    settings = get_settings()
    for name, path in (
        (ACCESS_COOKIE, "/"),
        (REFRESH_COOKIE, REFRESH_COOKIE_PATH),
        (SESSION_HINT_COOKIE, "/"),
    ):
        response.delete_cookie(
            name, path=path, httponly=True, secure=settings.secure_cookies, samesite="lax"
        )
