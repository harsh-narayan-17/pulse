"""Trust between the web app's proxy and the API.

In production the browser only talks to the web app, which forwards /api/v1/* to the
API. The API's own URL is still public, so the proxy proves itself with a shared secret
(X-Pulse-Proxy) and passes the caller's address (X-Pulse-Client-IP), which the hosting
platform sets and clients can't forge. Requests to /api/ without the secret are refused;
health checks stay open for the platform and the warm-up ping.
"""

import hmac

from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import get_settings
from app.core.exceptions import error_response

PROXY_HEADER = "x-pulse-proxy"
CLIENT_IP_HEADER = "x-pulse-client-ip"


def proxy_verified(headers: dict[bytes, bytes], secret: str) -> bool:
    supplied = headers.get(PROXY_HEADER.encode(), b"")
    return bool(secret) and hmac.compare_digest(supplied, secret.encode())


class ProxyGuardMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        secret = get_settings().proxy_secret
        if (
            scope["type"] == "http"
            and secret
            and scope["path"].startswith("/api/")
            and not proxy_verified(dict(scope["headers"]), secret)
        ):
            response = error_response(
                403, "proxy_required", "Use the Pulse web app to reach this API."
            )
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)
