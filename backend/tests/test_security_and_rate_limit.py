"""Tests for Day 5 sliding-window rate limiting, security headers, and prod DB config."""

from httpx import AsyncClient
import pytest

from app.common.config import get_settings, normalize_async_db_url
from app.common.rate_limit import SlidingWindowRateLimiter
from tests.conftest import FakeRedis

RIDE_PAYLOAD = {
    "pickup_lat": 28.6315,
    "pickup_lng": 77.2167,
    "pickup_address": "Connaught Place",
    "drop_lat": 28.6129,
    "drop_lng": 77.2295,
    "drop_address": "India Gate",
    "vehicle_type": "MINI",
    "is_peak": False,
}


async def test_security_headers_attached_to_responses(client: AsyncClient) -> None:
    """Every API response includes defensive security headers without breaking /docs."""
    res = await client.get("/api/v1/health/")
    assert res.status_code == 200
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert res.headers["X-Frame-Options"] == "DENY"
    assert res.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "geolocation=(self)" in res.headers["Permissions-Policy"]
    assert "default-src 'self'" in res.headers["Content-Security-Policy"]

    docs_res = await client.get("/docs")
    assert docs_res.status_code == 200
    assert "Content-Security-Policy" not in docs_res.headers


async def test_sliding_window_resets_after_window_passes(fake_redis: FakeRedis) -> None:
    """Sliding-window limiter blocks over-limit calls and allows once old timestamps expire."""
    limiter = SlidingWindowRateLimiter()
    key = "ratelimit:test:127.0.0.1"

    first = await limiter.check(fake_redis, key, max_requests=2, window_seconds=10, now=100.0)
    second = await limiter.check(fake_redis, key, max_requests=2, window_seconds=10, now=102.0)
    blocked = await limiter.check(fake_redis, key, max_requests=2, window_seconds=10, now=105.0)
    recovered = await limiter.check(fake_redis, key, max_requests=2, window_seconds=10, now=111.0)

    assert first.allowed is True and first.remaining == 1
    assert second.allowed is True and second.remaining == 0
    assert blocked.allowed is False and blocked.retry_after_seconds == 5
    assert recovered.allowed is True and recovered.remaining == 0


async def test_sliding_window_falls_back_to_memory_when_redis_down() -> None:
    """Rate limiter still enforces limits in memory if Redis is unreachable."""
    limiter = SlidingWindowRateLimiter()
    down_redis = FakeRedis(healthy=False)
    key = "ratelimit:fallback:10.0.0.1"

    r1 = await limiter.check(down_redis, key, max_requests=2, window_seconds=30, now=200.0)
    r2 = await limiter.check(down_redis, key, max_requests=2, window_seconds=30, now=201.0)
    r3 = await limiter.check(down_redis, key, max_requests=2, window_seconds=30, now=202.0)

    assert r1.allowed is True
    assert r2.allowed is True
    assert r3.allowed is False
    assert r3.retry_after_seconds >= 1


async def test_auth_login_endpoint_rate_limited(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Auth endpoints return 429 Too Many Requests with Retry-After once limit is hit."""
    settings = get_settings()
    monkeypatch.setattr(settings, "auth_rate_limit_requests", 2)
    monkeypatch.setattr(settings, "auth_rate_limit_window_seconds", 60)

    login_body = {"email": "nobody@rideflow.dev", "password": "wrong"}
    r1 = await client.post("/api/v1/auth/login", json=login_body)
    r2 = await client.post("/api/v1/auth/login", json=login_body)
    r3 = await client.post("/api/v1/auth/login", json=login_body)

    assert r1.status_code == 401
    assert r2.status_code == 401
    assert r3.status_code == 429
    assert int(r3.headers["Retry-After"]) >= 1
    assert r3.headers["X-RateLimit-Limit"] == "2"
    assert r3.headers["X-RateLimit-Remaining"] == "0"


async def test_ride_booking_endpoint_rate_limited(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """POST /api/v1/rides/ returns 429 when booking requests exceed the sliding window."""
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "ratelimit_rider@rideflow.dev",
            "full_name": "Rate Limit Rider",
            "phone": "+919111111111",
            "password": "password123",
            "role": "RIDER",
        },
    )
    assert reg.status_code == 201
    headers = {
        "Authorization": f"Bearer {reg.json()['access_token']}",
        "Idempotency-Key": "rl-key-1",
    }

    settings = get_settings()
    monkeypatch.setattr(settings, "ride_rate_limit_requests", 2)
    monkeypatch.setattr(settings, "ride_rate_limit_window_seconds", 60)

    r1 = await client.post("/api/v1/rides/", json=RIDE_PAYLOAD, headers=headers)
    r2 = await client.post("/api/v1/rides/", json=RIDE_PAYLOAD, headers=headers)
    r3 = await client.post("/api/v1/rides/", json=RIDE_PAYLOAD, headers=headers)

    assert r1.status_code == 201
    assert r2.status_code == 200
    assert r3.status_code == 429
    assert int(r3.headers["Retry-After"]) >= 1


def test_normalize_neon_postgres_url_for_asyncpg() -> None:
    """Neon postgresql:// URLs with sslmode=require convert cleanly for asyncpg."""
    raw = "postgresql://user:pass@ep-cool.neon.tech/neondb?sslmode=require&channel_binding=require"
    clean_url, connect_args = normalize_async_db_url(raw)

    assert clean_url == "postgresql+asyncpg://user:pass@ep-cool.neon.tech/neondb"
    assert connect_args == {"ssl": "require"}
