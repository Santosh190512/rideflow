"""Tests for Day 4 WebSocket hub, auth guards, Redis Pub/Sub, and live events."""

from collections.abc import AsyncGenerator
import json
from pathlib import Path
import time

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from starlette.websockets import WebSocketDisconnect

from app.common.database import Base, get_db
from app.common.redis_client import get_redis
from app.main import app
from app.ws.manager import ConnectionManager, driver_channel, ride_channel, ws_manager
from tests.conftest import FakeRedis

RIDE_PAYLOAD = {
    "pickup_lat": 28.6315,
    "pickup_lng": 77.2167,
    "pickup_address": "Connaught Place",
    "drop_lat": 28.6129,
    "drop_lng": 77.2295,
    "drop_address": "India Gate",
    "vehicle_type": "SEDAN",
    "is_peak": False,
}


@pytest.fixture
def ws_test_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[TestClient, FakeRedis]:
    """Provide a synchronous TestClient with isolated SQLite DB and FakeRedis."""
    fake_redis = FakeRedis(healthy=True)
    db_file = tmp_path / "ws_test.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}")
    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async def init_schema() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def fake_start_pubsub(_redis_url: str) -> bool:
        ws_manager._pubsub_active = False
        return False

    monkeypatch.setattr(ws_manager, "start_pubsub", fake_start_pubsub)

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_redis] = lambda: fake_redis

    import asyncio

    asyncio.run(init_schema())
    with TestClient(app) as tc:
        yield tc, fake_redis

    app.dependency_overrides.clear()
    asyncio.run(engine.dispose())


def _register_user(tc: TestClient, role: str, idx: int) -> tuple[int, str]:
    """Register a rider or driver via TestClient and return (user_id, token)."""
    payload: dict = {
        "email": f"ws_{role.lower()}{idx}@rideflow.dev",
        "full_name": f"WS {role.title()} {idx}",
        "phone": f"+919700{idx:06d}",
        "password": "password123",
        "role": role,
    }
    if role == "DRIVER":
        payload.update(
            {
                "vehicle_type": "SEDAN",
                "vehicle_number": f"DL04WS{idx:04d}",
                "vehicle_model": "Maruti Dzire",
            }
        )
    res = tc.post("/api/v1/auth/register", json=payload)
    assert res.status_code == 201
    data = res.json()
    return data["user"]["id"], data["access_token"]


def test_websocket_rejects_missing_or_unauthorized_tokens(
    ws_test_env: tuple[TestClient, FakeRedis],
) -> None:
    """WebSocket endpoints reject unauthenticated or wrong-role connections."""
    tc, _ = ws_test_env
    rider_id, rider_token = _register_user(tc, "RIDER", 1)
    driver_id, driver_token = _register_user(tc, "DRIVER", 2)

    with pytest.raises(WebSocketDisconnect):
        with tc.websocket_connect(f"/ws/drivers/{driver_id}"):
            pass

    with pytest.raises(WebSocketDisconnect):
        with tc.websocket_connect(f"/ws/drivers/{driver_id}?token={rider_token}"):
            pass

    with pytest.raises(WebSocketDisconnect):
        with tc.websocket_connect(f"/ws/drivers/{rider_id}?token={driver_token}"):
            pass


def test_realtime_ride_offer_status_updates_and_driver_gps(
    ws_test_env: tuple[TestClient, FakeRedis],
) -> None:
    """Booking pushes ride_offer; accept/arrive/start/complete and GPS push live to rider."""
    tc, fake_redis = ws_test_env
    _, rider_token = _register_user(tc, "RIDER", 10)
    driver_id, driver_token = _register_user(tc, "DRIVER", 11)
    rider_headers = {"Authorization": f"Bearer {rider_token}"}
    driver_headers = {"Authorization": f"Bearer {driver_token}"}

    # Bring driver online near pickup
    status_res = tc.patch(
        "/api/v1/drivers/status",
        json={"is_online": True, "lat": 28.6330, "lng": 77.2175},
        headers=driver_headers,
    )
    assert status_res.status_code == 200

    # Driver opens WS and receives ride_offer as soon as Rider books
    with tc.websocket_connect(f"/ws/drivers/{driver_id}?token={driver_token}") as driver_ws:
        hello = driver_ws.receive_json()
        assert hello["event"] == "connected"

        driver_ws.send_json({"type": "ping"})
        assert driver_ws.receive_json() == {"event": "pong"}

        book_res = tc.post("/api/v1/rides/", json=RIDE_PAYLOAD, headers=rider_headers)
        assert book_res.status_code == 201
        ride_id = book_res.json()["id"]

        offer = driver_ws.receive_json()
        assert offer["event"] == "ride_offer"
        assert offer["data"]["ride_id"] == ride_id
        assert offer["data"]["pickup_address"] == "Connaught Place"

        # Rider opens WS on the ride and receives live status + moving GPS updates
        with tc.websocket_connect(f"/ws/rides/{ride_id}?token={rider_token}") as rider_ws:
            rider_hello = rider_ws.receive_json()
            assert rider_hello["event"] == "connected"
            assert rider_hello["data"]["status"] == "REQUESTED"

            assert tc.post(f"/api/v1/rides/{ride_id}/accept", headers=driver_headers).status_code == 200
            accepted_msg = rider_ws.receive_json()
            assert accepted_msg["event"] == "ride_status_updated"
            assert accepted_msg["data"]["status"] == "ACCEPTED"
            assert accepted_msg["data"]["driver"]["driver_id"] == driver_id

            # Driver pushes GPS ping -> Rider receives driver_location
            loc_res = tc.post(
                "/api/v1/drivers/location",
                json={"lat": 28.6320, "lng": 77.2169},
                headers=driver_headers,
            )
            assert loc_res.status_code == 200
            gps_msg = rider_ws.receive_json()
            assert gps_msg["event"] == "driver_location"
            assert gps_msg["data"]["lat"] == 28.6320
            assert gps_msg["data"]["lng"] == 77.2169

            # Advance through ARRIVED -> IN_PROGRESS -> COMPLETED
            for endpoint, expected in [
                ("arrive", "ARRIVED"),
                ("start", "IN_PROGRESS"),
                ("complete", "COMPLETED"),
            ]:
                assert tc.post(
                    f"/api/v1/rides/{ride_id}/{endpoint}", headers=driver_headers
                ).status_code == 200
                update_msg = rider_ws.receive_json()
                assert update_msg["event"] == "ride_status_updated"
                assert update_msg["data"]["status"] == expected

    # Wait briefly for Starlette TestClient's server task to complete disconnect cleanup
    deadline = time.monotonic() + 1.0
    while (
        ws_manager.active_connections(driver_channel(driver_id)) > 0
        or ws_manager.active_connections(ride_channel(ride_id)) > 0
    ) and time.monotonic() < deadline:
        time.sleep(0.02)

    # Verify connections cleaned up and Redis Pub/Sub recorded channels
    assert ws_manager.active_connections(driver_channel(driver_id)) == 0
    assert ws_manager.active_connections(ride_channel(ride_id)) == 0

    published_channels = [channel for channel, _ in fake_redis.published]
    assert driver_channel(driver_id) in published_channels
    assert ride_channel(ride_id) in published_channels


async def test_connection_manager_prunes_dead_sockets_and_falls_back() -> None:
    """ConnectionManager removes broken sockets and still delivers if Redis fails."""

    class FakeSocket:
        def __init__(self, fail_on_send: bool = False) -> None:
            self.fail_on_send = fail_on_send
            self.sent: list[dict] = []

        async def accept(self) -> None:
            return None

        async def send_text(self, text: str) -> None:
            if self.fail_on_send:
                raise RuntimeError("broken pipe")
            self.sent.append(json.loads(text))

    manager = ConnectionManager()
    good_ws = FakeSocket()
    dead_ws = FakeSocket(fail_on_send=True)

    await manager.connect("ws:ride:99", good_ws)
    await manager.connect("ws:ride:99", dead_ws)
    assert manager.active_connections("ws:ride:99") == 2

    down_redis = FakeRedis(healthy=False)
    await manager.publish(down_redis, "ws:ride:99", "driver_location", {"lat": 1.0, "lng": 2.0})

    assert len(good_ws.sent) == 1
    assert good_ws.sent[0]["event"] == "driver_location"
    assert manager.active_connections("ws:ride:99") == 1
