"""In-process sliding-window rate limiter.

Deliberately simple (the PRD rules out Redis for the initial build): limits are per
API instance, which is enough to blunt brute-force and abuse on auth endpoints. If the
API scales to many instances, move this behind the same interface onto Redis.
"""

import threading
import time
from collections import deque
from collections.abc import Callable

from fastapi import Request

from app.core.config import get_settings
from app.core.exceptions import RateLimitedError
from app.core.proxy import CLIENT_IP_HEADER, proxy_verified


class RateLimiter:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()
        self._calls = 0

    def hit(self, key: str, limit: int, window_seconds: float) -> None:
        """Record one attempt for `key`; raise RateLimitedError if over the limit."""
        if not get_settings().rate_limit_enabled:
            return
        now = self._clock()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and hits[0] <= now - window_seconds:
                hits.popleft()
            if len(hits) >= limit:
                retry_after = max(1, int(hits[0] + window_seconds - now) + 1)
                raise RateLimitedError(headers={"Retry-After": str(retry_after)})
            hits.append(now)
            self._calls += 1
            if self._calls % 1000 == 0:
                self._sweep(now, window_seconds)

    def _sweep(self, now: float, window_seconds: float) -> None:
        stale = [k for k, v in self._hits.items() if not v or v[-1] <= now - window_seconds]
        for key in stale:
            del self._hits[key]

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    """Client address: the web app proxy's X-Pulse-Client-IP when the proxy secret is
    configured and verified, else X-Forwarded-For for configured trusted proxies.

    Each trusted proxy appends the address it received the request from, so the client
    is the entry `forwarded_hops` positions from the right.
    """
    settings = get_settings()
    if settings.proxy_secret:
        # ProxyGuardMiddleware has already checked the secret on /api/ requests.
        forwarded_ip = request.headers.get(CLIENT_IP_HEADER, "").strip()
        if forwarded_ip and proxy_verified(
            {k.lower(): v for k, v in request.headers.raw}, settings.proxy_secret
        ):
            return forwarded_ip
    hops = settings.forwarded_hops
    if hops > 0:
        forwarded = [
            part.strip()
            for part in request.headers.get("x-forwarded-for", "").split(",")
            if part.strip()
        ]
        if len(forwarded) >= hops:
            return forwarded[-hops]
    return request.client.host if request.client else "unknown"


def limit_by_ip(scope: str, limit: int, window_seconds: float) -> Callable[[Request], None]:
    """FastAPI dependency factory: `dependencies=[Depends(limit_by_ip("login", 10, 300))]`."""

    def dependency(request: Request) -> None:
        limiter.hit(f"{scope}:ip:{client_ip(request)}", limit, window_seconds)

    return dependency
