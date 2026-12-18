"""Async Redis client helper and health check."""

from redis.asyncio import Redis

from app.common.config import get_settings

_redis_client: Redis | None = None


def get_redis() -> Redis:
    """Return a shared async Redis client instance."""
    global _redis_client
    if _redis_client is None:
        settings = get_settings()
        _redis_client = Redis.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
        )
    return _redis_client


async def close_redis() -> None:
    """Close the shared Redis client on shutdown."""
    global _redis_client
    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None


async def check_redis_health(client: Redis) -> bool:
    """Return True if Redis responds to PING."""
    try:
        return bool(await client.ping())
    except Exception:
        return False
