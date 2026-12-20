"""Sliding-window rate limiter backed by Redis Sorted Sets with in-memory fallback."""

from collections import deque
from dataclasses import dataclass
import math
import time
from uuid import uuid4

from fastapi import Depends, HTTPException, Request, Response, status
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.common.config import get_settings
from app.common.redis_client import get_redis

REDIS_ERRORS = (RedisError, ConnectionError, TimeoutError, OSError)


@dataclass(frozen=True)
class RateLimitResult:
    """Outcome of a sliding-window rate limit check."""

    allowed: bool
    limit: int
    remaining: int
    retry_after_seconds: int


class SlidingWindowRateLimiter:
    """Tracks request timestamps in a sliding window using Redis ZSET or memory."""

    def __init__(self) -> None:
        self._memory_windows: dict[str, deque[float]] = {}

    def reset_memory(self) -> None:
        """Clear the in-memory fallback buckets (used in tests)."""
        self._memory_windows.clear()

    async def check(
        self,
        redis: Redis | None,
        key: str,
        max_requests: int,
        window_seconds: int,
        now: float | None = None,
    ) -> RateLimitResult:
        """Record a request if under limit, or return blocked with Retry-After."""
        current = time.time() if now is None else now
        if redis is not None:
            try:
                return await self._check_redis(
                    redis, key, max_requests, window_seconds, current
                )
            except REDIS_ERRORS:
                pass
        return self._check_memory(key, max_requests, window_seconds, current)

    async def _check_redis(
        self,
        redis: Redis,
        key: str,
        max_requests: int,
        window_seconds: int,
        now: float,
    ) -> RateLimitResult:
        """Enforce a sliding window with Redis ZREMRANGEBYSCORE, ZCARD, and ZADD."""
        window_start = now - window_seconds
        await redis.zremrangebyscore(key, 0, window_start)
        current_count = int(await redis.zcard(key))

        if current_count >= max_requests:
            oldest = await redis.zrange(key, 0, 0, withscores=True)
            retry_after = window_seconds
            if oldest:
                oldest_ts = float(oldest[0][1])
                retry_after = max(1, math.ceil((oldest_ts + window_seconds) - now))
            return RateLimitResult(
                allowed=False,
                limit=max_requests,
                remaining=0,
                retry_after_seconds=retry_after,
            )

        member = f"{now:.6f}:{uuid4().hex[:8]}"
        await redis.zadd(key, {member: now})
        await redis.expire(key, window_seconds + 1)
        return RateLimitResult(
            allowed=True,
            limit=max_requests,
            remaining=max(0, max_requests - current_count - 1),
            retry_after_seconds=0,
        )

    def _check_memory(
        self,
        key: str,
        max_requests: int,
        window_seconds: int,
        now: float,
    ) -> RateLimitResult:
        """Fallback sliding window stored in a local deque when Redis is down."""
        window_start = now - window_seconds
        bucket = self._memory_windows.setdefault(key, deque())
        while bucket and bucket[0] <= window_start:
            bucket.popleft()

        if len(bucket) >= max_requests:
            retry_after = max(1, math.ceil((bucket[0] + window_seconds) - now))
            return RateLimitResult(
                allowed=False,
                limit=max_requests,
                remaining=0,
                retry_after_seconds=retry_after,
            )

        bucket.append(now)
        return RateLimitResult(
            allowed=True,
            limit=max_requests,
            remaining=max(0, max_requests - len(bucket)),
            retry_after_seconds=0,
        )


rate_limiter = SlidingWindowRateLimiter()


def get_client_ip(request: Request) -> str:
    """Extract the caller IP address, honoring X-Forwarded-For behind proxies."""
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


async def _enforce_limit(
    scope: str,
    max_requests: int,
    window_seconds: int,
    request: Request,
    response: Response,
    redis: Redis,
) -> None:
    """Apply sliding-window rate limiting and attach standard X-RateLimit headers."""
    settings = get_settings()
    if not settings.rate_limit_enabled:
        return

    client_ip = get_client_ip(request)
    key = f"ratelimit:{scope}:{client_ip}"
    result = await rate_limiter.check(redis, key, max_requests, window_seconds)

    response.headers["X-RateLimit-Limit"] = str(result.limit)
    response.headers["X-RateLimit-Remaining"] = str(result.remaining)
    if not result.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please try again shortly.",
            headers={
                "Retry-After": str(result.retry_after_seconds),
                "X-RateLimit-Limit": str(result.limit),
                "X-RateLimit-Remaining": "0",
            },
        )


async def auth_rate_limit(
    request: Request,
    response: Response,
    redis: Redis = Depends(get_redis),
) -> None:
    """Rate-limit authentication endpoints to prevent brute-force abuse."""
    settings = get_settings()
    await _enforce_limit(
        scope="auth",
        max_requests=settings.auth_rate_limit_requests,
        window_seconds=settings.auth_rate_limit_window_seconds,
        request=request,
        response=response,
        redis=redis,
    )


async def ride_booking_rate_limit(
    request: Request,
    response: Response,
    redis: Redis = Depends(get_redis),
) -> None:
    """Rate-limit ride booking requests to prevent booking spam."""
    settings = get_settings()
    await _enforce_limit(
        scope="ride_book",
        max_requests=settings.ride_rate_limit_requests,
        window_seconds=settings.ride_rate_limit_window_seconds,
        request=request,
        response=response,
        redis=redis,
    )
