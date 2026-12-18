"""Tests for health check, root metadata, Swagger UI, and schema indexes."""

from httpx import AsyncClient

from app.rides.models import Ride
from tests.conftest import FakeRedis


async def test_health_check_ok(client: AsyncClient) -> None:
    """Health endpoint returns 200 when Postgres and Redis are up."""
    response = await client.get("/api/v1/health/")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "services": {"postgres": "up", "redis": "up"},
    }


async def test_health_check_degraded_when_redis_down(
    client: AsyncClient,
    fake_redis: FakeRedis,
) -> None:
    """Health endpoint returns 503 when Redis is unreachable."""
    fake_redis.healthy = False
    response = await client.get("/api/v1/health/")
    assert response.status_code == 503
    assert response.json() == {
        "status": "degraded",
        "services": {"postgres": "up", "redis": "down"},
    }


async def test_swagger_ui_and_openapi_available(client: AsyncClient) -> None:
    """Swagger UI (/docs) and OpenAPI schema load cleanly."""
    docs_res = await client.get("/docs")
    assert docs_res.status_code == 200
    assert "Swagger UI" in docs_res.text

    schema_res = await client.get("/openapi.json")
    assert schema_res.status_code == 200
    paths = schema_res.json()["paths"]
    assert "/api/v1/health/" in paths
    assert "/api/v1/auth/register" in paths
    assert "/api/v1/auth/login" in paths


def test_ride_composite_btree_indexes_defined() -> None:
    """Ride table defines composite B-Tree indexes for rider, driver, and status queries."""
    index_names = {idx.name for idx in Ride.__table__.indexes}
    assert "ix_rides_rider_created" in index_names
    assert "ix_rides_driver_created" in index_names
    assert "ix_rides_status_created" in index_names
