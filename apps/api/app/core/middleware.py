import logging
import time
import uuid

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.exceptions import error_response
from app.core.logging import request_id_var

REQUEST_ID_HEADER = "X-Request-ID"

# Sent on every response. The API only serves JSON, so it can be strict: nothing may
# frame it, sniff it into another type, or leak its URL in a Referer.
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Referrer-Policy": "no-referrer",
}
# Docs pages need scripts and styles from a CDN; the strict policy would blank them.
DOCS_PATHS = ("/docs", "/redoc")
logger = logging.getLogger("app.request")


class RequestContextMiddleware:
    """Assigns a request id (or reuses a sane incoming one), echoes it in the response,
    and logs one line per request with status and duration.

    It is also the last line of defence for unhandled exceptions: Starlette's own
    server-error handler runs outside user middleware, where the request id is gone,
    so unexpected errors are turned into the standard 500 envelope here instead.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming = dict(scope["headers"]).get(REQUEST_ID_HEADER.lower().encode(), b"").decode()
        request_id = incoming if _is_safe_id(incoming) else uuid.uuid4().hex
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        status_code = 500
        response_started = False

        async def send_with_request_id(message: Message) -> None:
            nonlocal status_code, response_started
            if message["type"] == "http.response.start":
                status_code = message["status"]
                response_started = True
                headers = MutableHeaders(scope=message)
                headers[REQUEST_ID_HEADER] = request_id
                for name, value in SECURITY_HEADERS.items():
                    if name == "Content-Security-Policy" and scope["path"].startswith(DOCS_PATHS):
                        continue
                    headers.setdefault(name, value)
                # Responses are per-user: no browser or shared cache may keep them.
                if scope["path"].startswith("/api/"):
                    headers.setdefault("Cache-Control", "no-store")
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        except Exception:
            logger.exception("Unhandled error")
            if response_started:
                raise
            response = error_response(500, "internal_error", "An unexpected error occurred.")
            await response(scope, receive, send_with_request_id)
        finally:
            path = scope["path"]
            logger.log(
                logging.DEBUG if path.startswith("/health") else logging.INFO,
                "%s %s %s",
                scope["method"],
                path,
                status_code,
                extra={
                    "http_method": scope["method"],
                    "path": path,
                    "status_code": status_code,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                },
            )
            request_id_var.reset(token)


def _is_safe_id(value: str) -> bool:
    return 0 < len(value) <= 64 and all(c.isalnum() or c in "-_" for c in value)
