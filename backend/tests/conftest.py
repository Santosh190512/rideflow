"""Pytest fixtures for isolated async API testing."""

from collections.abc import AsyncGenerator, Sequence
import time

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.common.database import Base, get_db
from app.common.geo import haversine_km
from app.common.redis_client import get_redis
from app.main import app


class FakeRedis:
    """In-memory async Redis stub supporting PING, GEO, and TTL keys."""

    def __init__(self, healthy: bool = True) -> None:
        self.healthy = healthy
        self.geo_sets: dict[str, dict[str, tuple[float, float]]] = {}
        self.kv_store: dict[str, tuple[str, float | None]] = {}

    def _ensure_healthy(self) -> None:
        """Raise ConnectionError when simulating a Redis outage."""
        if not self.healthy:
            raise ConnectionError("Redis unavailable")

    def _is_expired(self, key: str) -> bool:
        """Return True if a key has passed its TTL expiration."""
        if key not in self.kv_store:
            return True
        _, expires_at = self.kv_store[key]
        if expires_at is not None and time.monotonic() >= expires_at:
            del self.kv_store[key]
            return True
        return False

    def expire_key(self, key: str) -> None:
        """Force a key to expire immediately in tests."""
        self.kv_store.pop(key, None)

    async def ping(self) -> bool:
        """Simulate Redis PING response or connection failure."""
        self._ensure_healthy()
        return True

    async def geoadd(self, name: str, values: Sequence) -> int:
        """Store (lng, lat, member) triples in an in-memory GEO set."""
        self._ensure_healthy()
        geo_set = self.geo_sets.setdefault(name, {})
        added = 0
        for idx in range(0, len(values), 3):
            lng, lat, member = float(values[idx]), float(values[idx + 1]), str(values[idx + 2])
            if member not in geo_set:
                added += 1
            geo_set[member] = (lng, lat)
        return added

    async def geosearch(
        self,
        name: str,
        longitude: float,
        latitude: float,
        radius: float,
        unit: str = "km",
        sort: str | None = None,
        count: int | None = None,
        withdist: bool = False,
        withcoord: bool = False,
    ) -> list:
        """Return members within radius sorted by Haversine distance."""
        self._ensure_healthy()
        scale = 1000.0 if unit == "m" else 1.0
        matches: list[tuple[float, str, tuple[float, float]]] = []

        for member, (m_lng, m_lat) in self.geo_sets.get(name, {}).items():
            dist = haversine_km(latitude, longitude, m_lat, m_lng) * scale
            if dist <= radius:
                matches.append((dist, member, (m_lng, m_lat)))

        if sort == "ASC":
            matches.sort(key=lambda item: item[0])
        elif sort == "DESC":
            matches.sort(key=lambda item: item[0], reverse=True)

        if count is not None:
            matches = matches[:count]

        results = []
        for dist, member, coords in matches:
            if not withdist and not withcoord:
                results.append(member)
                continue
            entry: list = [member]
            if withdist:
                entry.append(dist)
            if withcoord:
                entry.append(coords)
            results.append(entry)
        return results

    async def zrem(self, name: str, *values: str) -> int:
        """Remove one or more members from a GEO sorted set."""
        self._ensure_healthy()
        geo_set = self.geo_sets.get(name, {})
        removed = 0
        for member in values:
            if str(member) in geo_set:
                del geo_set[str(member)]
                removed += 1
        return removed

    async def set(self, name: str, value: str, ex: int | None = None) -> bool:
        """Store a string key with optional TTL in seconds."""
        self._ensure_healthy()
        expires_at = time.monotonic() + ex if ex is not None else None
        self.kv_store[name] = (str(value), expires_at)
        return True

    async def mget(self, keys: Sequence[str]) -> list[str | None]:
        """Return values for multiple keys, or None for missing/expired keys."""
        self._ensure_healthy()
        return [
            None if self._is_expired(key) else self.kv_store[key][0]
            for key in keys
        ]

    async def delete(self, *names: str) -> int:
        """Delete one or more keys from the in-memory store."""
        self._ensure_healthy()
        removed = 0
        for name in names:
            if name in self.kv_store:
                del self.kv_store[name]
                removed += 1
        return removed


@pytest.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Create a fresh in-memory database per test function."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    async with session_factory() as session:
        yield session

    await engine.dispose()


@pytest.fixture
def fake_redis() -> FakeRedis:
    """Return a healthy FakeRedis instance."""
    return FakeRedis(healthy=True)


@pytest.fixture
async def client(
    db_session: AsyncSession,
    fake_redis: FakeRedis,
) -> AsyncGenerator[AsyncClient, None]:
    """Return an HTTPX AsyncClient wired to the test DB and fake Redis."""

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    def override_get_redis() -> FakeRedis:
        return fake_redis

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_redis] = override_get_redis

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as async_client:
        yield async_client

    app.dependency_overrides.clear()
