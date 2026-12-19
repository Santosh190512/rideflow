"""Tests for Day 2 driver status, Redis GEO matching, TTL cleanup, and DB fallback."""

from httpx import AsyncClient

from app.common.geo import estimate_eta_minutes, haversine_km
from app.drivers.geo_service import ONLINE_DRIVERS_GEO_KEY, heartbeat_key
from tests.conftest import FakeRedis

# Connaught Place, New Delhi (reference pickup point)
PICKUP_LAT = 28.6315
PICKUP_LNG = 77.2167


async def _register_rider(client: AsyncClient, idx: int = 1) -> str:
    """Register a rider and return their JWT access token."""
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "email": f"rider{idx}@rideflow.dev",
            "full_name": f"Rider {idx}",
            "phone": f"+9199000000{idx:02d}",
            "password": "password123",
            "role": "RIDER",
        },
    )
    assert res.status_code == 201
    return res.json()["access_token"]


async def _register_driver(
    client: AsyncClient,
    idx: int,
    vehicle_type: str = "SEDAN",
) -> tuple[int, str]:
    """Register a driver and return (driver_user_id, access_token)."""
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "email": f"driver{idx}@rideflow.dev",
            "full_name": f"Driver {idx}",
            "phone": f"+9198000000{idx:02d}",
            "password": "password123",
            "role": "DRIVER",
            "vehicle_type": vehicle_type,
            "vehicle_number": f"DL01RF{idx:04d}",
            "vehicle_model": f"Car Model {idx}",
        },
    )
    assert res.status_code == 201
    data = res.json()
    return data["user"]["id"], data["access_token"]


async def _bring_driver_online(
    client: AsyncClient,
    token: str,
    lat: float,
    lng: float,
) -> None:
    """Set a driver ONLINE and publish their live GPS coordinates."""
    headers = {"Authorization": f"Bearer {token}"}
    status_res = await client.patch(
        "/api/v1/drivers/status",
        json={"is_online": True},
        headers=headers,
    )
    assert status_res.status_code == 200

    loc_res = await client.post(
        "/api/v1/drivers/location",
        json={"lat": lat, "lng": lng},
        headers=headers,
    )
    assert loc_res.status_code == 200
    assert loc_res.json()["geo_synced"] is True


def test_haversine_distance_and_eta() -> None:
    """Haversine formula returns accurate km distance and sensible ETA."""
    assert haversine_km(PICKUP_LAT, PICKUP_LNG, PICKUP_LAT, PICKUP_LNG) == 0.0
    # Connaught Place to India Gate (~2.2-2.6 km)
    dist = haversine_km(28.6315, 77.2167, 28.6129, 77.2295)
    assert 2.0 <= dist <= 2.7
    assert estimate_eta_minutes(dist) >= 5
    assert estimate_eta_minutes(0.0) == 1


async def test_driver_toggle_online_offline_and_rbac(
    client: AsyncClient,
    fake_redis: FakeRedis,
) -> None:
    """Driver can toggle ONLINE/OFFLINE; Rider gets 403 Forbidden."""
    rider_token = await _register_rider(client)
    driver_id, driver_token = await _register_driver(client, idx=1)

    forbidden = await client.patch(
        "/api/v1/drivers/status",
        json={"is_online": True},
        headers={"Authorization": f"Bearer {rider_token}"},
    )
    assert forbidden.status_code == 403

    driver_headers = {"Authorization": f"Bearer {driver_token}"}
    go_online = await client.patch(
        "/api/v1/drivers/status",
        json={"is_online": True, "lat": PICKUP_LAT, "lng": PICKUP_LNG},
        headers=driver_headers,
    )
    assert go_online.status_code == 200
    assert go_online.json()["is_online"] is True
    assert str(driver_id) in fake_redis.geo_sets.get(ONLINE_DRIVERS_GEO_KEY, {})

    go_offline = await client.patch(
        "/api/v1/drivers/status",
        json={"is_online": False},
        headers=driver_headers,
    )
    assert go_offline.status_code == 200
    assert go_offline.json()["is_online"] is False
    assert str(driver_id) not in fake_redis.geo_sets.get(ONLINE_DRIVERS_GEO_KEY, {})
    assert heartbeat_key(driver_id) not in fake_redis.kv_store


async def test_offline_driver_cannot_update_location(client: AsyncClient) -> None:
    """Offline driver attempting to push GPS coordinates gets 400 Bad Request."""
    _, driver_token = await _register_driver(client, idx=1)
    res = await client.post(
        "/api/v1/drivers/location",
        json={"lat": PICKUP_LAT, "lng": PICKUP_LNG},
        headers={"Authorization": f"Bearer {driver_token}"},
    )
    assert res.status_code == 400


async def test_five_online_drivers_returned_sorted_by_distance(
    client: AsyncClient,
) -> None:
    """Day 2 Done Check: 5 online drivers return nearest-first within radius."""
    rider_token = await _register_rider(client)

    # Deliberately place drivers in unsorted order (~3.5km, ~0.5km, ~9km, ~1.5km, ~2.5km)
    driver_coords = [
        (1, 28.6630, 77.2167, "SEDAN"),   # ~3.5 km north
        (2, 28.6360, 77.2167, "MINI"),    # ~0.5 km north (nearest)
        (3, 28.7125, 77.2167, "SUV"),     # ~9.0 km north (outside 5 km radius)
        (4, 28.6450, 77.2167, "SEDAN"),   # ~1.5 km north
        (5, 28.6540, 77.2167, "MINI"),    # ~2.5 km north
    ]

    id_by_idx: dict[int, int] = {}
    for idx, lat, lng, v_type in driver_coords:
        driver_id, token = await _register_driver(client, idx=idx, vehicle_type=v_type)
        id_by_idx[idx] = driver_id
        await _bring_driver_online(client, token, lat, lng)

    res = await client.get(
        "/api/v1/drivers/nearby",
        params={"lat": PICKUP_LAT, "lng": PICKUP_LNG, "radius_km": 5},
        headers={"Authorization": f"Bearer {rider_token}"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["source"] == "redis_geo"
    assert body["count"] == 4

    returned_ids = [item["driver_id"] for item in body["drivers"]]
    expected_order = [id_by_idx[2], id_by_idx[4], id_by_idx[5], id_by_idx[1]]
    assert returned_ids == expected_order

    distances = [item["distance_km"] for item in body["drivers"]]
    assert distances == sorted(distances)


async def test_nearby_filters_vehicle_type_and_prunes_stale_drivers(
    client: AsyncClient,
    fake_redis: FakeRedis,
) -> None:
    """Vehicle filter works and drivers with expired heartbeat TTL are pruned."""
    rider_token = await _register_rider(client)
    d1_id, d1_token = await _register_driver(client, idx=1, vehicle_type="SUV")
    d2_id, d2_token = await _register_driver(client, idx=2, vehicle_type="MINI")

    await _bring_driver_online(client, d1_token, 28.6340, 77.2167)
    await _bring_driver_online(client, d2_token, 28.6350, 77.2167)

    # Filter by vehicle_type=SUV -> only driver 1
    suv_res = await client.get(
        "/api/v1/drivers/nearby",
        params={"lat": PICKUP_LAT, "lng": PICKUP_LNG, "radius_km": 5, "vehicle_type": "SUV"},
        headers={"Authorization": f"Bearer {rider_token}"},
    )
    assert suv_res.status_code == 200
    assert [d["driver_id"] for d in suv_res.json()["drivers"]] == [d1_id]

    # Expire driver 1's 30s heartbeat TTL -> excluded & pruned from Redis GEO
    fake_redis.expire_key(heartbeat_key(d1_id))
    after_ttl = await client.get(
        "/api/v1/drivers/nearby",
        params={"lat": PICKUP_LAT, "lng": PICKUP_LNG, "radius_km": 5},
        headers={"Authorization": f"Bearer {rider_token}"},
    )
    assert after_ttl.status_code == 200
    assert [d["driver_id"] for d in after_ttl.json()["drivers"]] == [d2_id]
    assert str(d1_id) not in fake_redis.geo_sets.get(ONLINE_DRIVERS_GEO_KEY, {})


async def test_nearby_graceful_fallback_when_redis_is_down(
    client: AsyncClient,
    fake_redis: FakeRedis,
) -> None:
    """When Redis fails, nearby search falls back to Postgres + Haversine."""
    rider_token = await _register_rider(client)
    far_id, far_token = await _register_driver(client, idx=1)
    near_id, near_token = await _register_driver(client, idx=2)

    await _bring_driver_online(client, far_token, 28.6550, 77.2167)
    await _bring_driver_online(client, near_token, 28.6350, 77.2167)

    # Simulate Redis outage
    fake_redis.healthy = False

    res = await client.get(
        "/api/v1/drivers/nearby",
        params={"lat": PICKUP_LAT, "lng": PICKUP_LNG, "radius_km": 5},
        headers={"Authorization": f"Bearer {rider_token}"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["source"] == "postgres_fallback"
    assert [d["driver_id"] for d in body["drivers"]] == [near_id, far_id]
