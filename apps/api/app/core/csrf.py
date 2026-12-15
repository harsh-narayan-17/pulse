"""Cross-site request forgery defence.

Session cookies are SameSite=Lax, so browsers don't attach them to cross-site POSTs.
As defence in depth, state-changing requests that carry an Origin header must come
from a trusted origin. Requests without Origin (curl, server-to-server) are allowed:
they cannot carry a victim's browser cookies.
"""

from fastapi import Request

from app.core.config import get_settings
from app.core.exceptions import ForbiddenError

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def enforce_trusted_origin(request: Request) -> None:
    if request.method in SAFE_METHODS:
        return
    origin = request.headers.get("origin")
    if origin is None:
        return
    settings = get_settings()
    trusted = {*settings.cors_origins, settings.web_app_url.rstrip("/")}
    own_origin = f"{request.url.scheme}://{request.url.netloc}"
    if origin not in trusted and origin != own_origin:
        raise ForbiddenError("Request origin is not allowed.", code="origin_not_allowed")
