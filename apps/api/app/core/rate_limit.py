"""Sliding-window rate limiter backed by Postgres.

Production runs as serverless functions (Vercel), where several copies of the API can
serve requests at once, so counts kept in memory would only be correct per copy. Each
hit is a row in `rate_limit_hits`; a transaction-scoped advisory lock per key makes the
check-then-record step atomic across copies. A hit is committed in its own transaction,
so it counts even when the request that made it fails (a wrong password, say).
"""

import time
from collections.abc import Callable

from fastapi import Request
from sqlalchemy import BigInteger, Double, Identity, Index, Text, delete, func, insert, select
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import get_settings
from app.core.database import Base, engine
from app.core.exceptions import RateLimitedError
from app.core.proxy import CLIENT_IP_HEADER, proxy_verified

# Longest window any limit uses is an hour; rows older than this are always stale.
STALE_AFTER_SECONDS = 24 * 60 * 60
SWEEP_EVERY = 500


class RateLimitHit(Base):
    __tablename__ = "rate_limit_hits"
    __table_args__ = (Index("ix_rate_limit_hits_key_hit_at", "key", "hit_at"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    key: Mapped[str] = mapped_column(Text)
    # Unix time in seconds; every API copy reads the same (NTP-synchronised) wall clock.
    hit_at: Mapped[float] = mapped_column(Double)


class RateLimiter:
    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self._calls = 0

    def hit(self, key: str, limit: int, window_seconds: float) -> None:
        """Record one attempt for `key`; raise RateLimitedError if over the limit."""
        if not get_settings().rate_limit_enabled:
            return
        now = self._clock()
        cutoff = now - window_seconds
        with engine.begin() as connection:
            # Serialises concurrent hits on the same key, in every API copy.
            connection.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(key, 0))))
            count, oldest = connection.execute(
                select(func.count(), func.min(RateLimitHit.hit_at)).where(
                    RateLimitHit.key == key, RateLimitHit.hit_at > cutoff
                )
            ).one()
            if count >= limit:
                retry_after = max(1, int(oldest + window_seconds - now) + 1)
                raise RateLimitedError(headers={"Retry-After": str(retry_after)})
            connection.execute(
                delete(RateLimitHit).where(RateLimitHit.key == key, RateLimitHit.hit_at <= cutoff)
            )
            connection.execute(insert(RateLimitHit).values(key=key, hit_at=now))
            self._calls += 1
            if self._calls % SWEEP_EVERY == 0:
                # Keys that are never hit again would otherwise keep their rows.
                connection.execute(
                    delete(RateLimitHit).where(RateLimitHit.hit_at < now - STALE_AFTER_SECONDS)
                )

    def reset(self) -> None:
        with engine.begin() as connection:
            connection.execute(delete(RateLimitHit))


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
