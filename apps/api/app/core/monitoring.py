"""Error monitoring (Sentry). Off unless SENTRY_DSN is set.

Nothing personal leaves the server: no cookies, auth or proxy headers, request bodies
(passwords) or user details. Events carry the request id, so a report can be matched to
the API log line and to the id the user sees in an error message.
"""

from typing import Any

import sentry_sdk

from app.core.config import Settings
from app.core.logging import request_id_var

SENSITIVE_HEADERS = {"cookie", "authorization", "x-pulse-proxy", "x-pulse-client-ip"}


def scrub(event: dict[str, Any], _hint: dict[str, Any] | None = None) -> dict[str, Any]:
    request = event.get("request")
    if isinstance(request, dict):
        request.pop("cookies", None)
        request.pop("data", None)
        request.pop("query_string", None)  # reset/verify tokens travel in links
        headers = request.get("headers")
        if isinstance(headers, dict):
            request["headers"] = {
                k: v for k, v in headers.items() if k.lower() not in SENSITIVE_HEADERS
            }
    event.pop("user", None)
    if request_id := request_id_var.get():
        event.setdefault("tags", {})["request_id"] = request_id
    return event


def init_monitoring(settings: Settings) -> None:
    if not settings.sentry_dsn:
        return
    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment=settings.environment,
        release=settings.release or None,
        # Collect as little as possible; `scrub` is a second line of defence.
        data_collection={
            "user_info": False,
            "cookies": {"mode": "off"},
            "http_headers": {"request": {"mode": "denylist", "terms": sorted(SENSITIVE_HEADERS)}},
            "http_bodies": [],
            "url_query_params": {"mode": "off"},
            "database_query_data": False,
            # Local variables in a crashing frame could hold a password.
            "stack_frame_variables": False,
        },
        traces_sample_rate=0,  # errors only: stays inside the free plan
        before_send=scrub,  # type: ignore[arg-type]
    )
