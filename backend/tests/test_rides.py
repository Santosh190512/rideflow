"""Tests for Day 3 ride booking, idempotency, lifecycle, and atomic concurrent accept."""

import asyncio

from httpx import AsyncClient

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


async def _register_rider(client: AsyncClient, idx: int) -> tuple[int, str]:
    """Register a rider and return (user_id, access_token)."""
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "email": f"ride_rider{idx}@rideflow.dev",
            "full_name": f"Rider {idx}",
            "phone": f"+9195000000{idx:02d}",
            "password": "password123",
            "role": "RIDER",
        },
    )
    assert res.status_code == 201
    data = res.json()
    return data["user"]["id"], data["access_token"]


async def _register_driver(
    client: AsyncClient, idx: int, online: bool = True
) -> tuple[int, str]:
    """Register a driver, optionally bring them ONLINE, and return (user_id, token)."""
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "email": f"ride_driver{idx}@rideflow.dev",
            "full_name": f"Driver {idx}",
            "phone": f"+9196000000{idx:02d}",
            "password": "password123",
            "role": "DRIVER",
            "vehicle_type": "SEDAN",
            "vehicle_number": f"DL02RF{idx:04d}",
            "vehicle_model": f"Sedan {idx}",
        },
    )
    assert res.status_code == 201
    data = res.json()
    token = data["access_token"]
    if online:
        status_res = await client.patch(
            "/api/v1/drivers/status",
            json={"is_online": True, "lat": 28.6320, "lng": 77.2170},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert status_res.status_code == 200
    return data["user"]["id"], token


async def test_book_ride_with_idempotency_key_and_rbac(client: AsyncClient) -> None:
    """Idempotency-Key prevents duplicate rides and RBAC blocks drivers from booking."""
    _, rider1_token = await _register_rider(client, 1)
    _, rider2_token = await _register_rider(client, 2)
    _, driver_token = await _register_driver(client, 1)

    forbidden = await client.post(
        "/api/v1/rides/",
        json=RIDE_PAYLOAD,
        headers={"Authorization": f"Bearer {driver_token}"},
    )
    assert forbidden.status_code == 403

    rider1_headers = {
        "Authorization": f"Bearer {rider1_token}",
        "Idempotency-Key": "booking-key-001",
    }
    first = await client.post("/api/v1/rides/", json=RIDE_PAYLOAD, headers=rider1_headers)
    assert first.status_code == 201
    first_ride = first.json()
    assert first_ride["status"] == "REQUESTED"
    assert first_ride["idempotency_key"] == "booking-key-001"

    replay = await client.post("/api/v1/rides/", json=RIDE_PAYLOAD, headers=rider1_headers)
    assert replay.status_code == 200
    assert replay.headers.get("X-Idempotent-Replay") == "true"
    assert replay.json()["id"] == first_ride["id"]

    other_rider_conflict = await client.post(
        "/api/v1/rides/",
        json=RIDE_PAYLOAD,
        headers={
            "Authorization": f"Bearer {rider2_token}",
            "Idempotency-Key": "booking-key-001",
        },
    )
    assert other_rider_conflict.status_code == 409


async def test_full_ride_lifecycle_and_invalid_transitions(client: AsyncClient) -> None:
    """Ride follows REQUESTED -> ACCEPTED -> ARRIVED -> IN_PROGRESS -> COMPLETED."""
    _, rider_token = await _register_rider(client, 1)
    driver_id, driver_token = await _register_driver(client, 1, online=False)

    rider_headers = {"Authorization": f"Bearer {rider_token}"}
    driver_headers = {"Authorization": f"Bearer {driver_token}"}

    book = await client.post("/api/v1/rides/", json=RIDE_PAYLOAD, headers=rider_headers)
    assert book.status_code == 201
    ride_id = book.json()["id"]

    offline_accept = await client.post(
        f"/api/v1/rides/{ride_id}/accept", headers=driver_headers
    )
    assert offline_accept.status_code == 400

    await client.patch(
        "/api/v1/drivers/status", json={"is_online": True}, headers=driver_headers
    )
    accepted = await client.post(f"/api/v1/rides/{ride_id}/accept", headers=driver_headers)
    assert accepted.status_code == 200
    assert accepted.json()["status"] == "ACCEPTED"
    assert accepted.json()["driver_id"] == driver_id
    assert accepted.json()["version"] == 2

    # Skipping ARRIVED -> IN_PROGRESS is rejected by RideStateMachine
    skip_start = await client.post(f"/api/v1/rides/{ride_id}/start", headers=driver_headers)
    assert skip_start.status_code == 409

    arrived = await client.post(f"/api/v1/rides/{ride_id}/arrive", headers=driver_headers)
    assert arrived.status_code == 200
    assert arrived.json()["status"] == "ARRIVED"

    started = await client.post(f"/api/v1/rides/{ride_id}/start", headers=driver_headers)
    assert started.status_code == 200
    assert started.json()["status"] == "IN_PROGRESS"

    # Cannot cancel mid-trip
    cancel_in_progress = await client.post(
        f"/api/v1/rides/{ride_id}/cancel", headers=rider_headers
    )
    assert cancel_in_progress.status_code == 409

    completed = await client.post(
        f"/api/v1/rides/{ride_id}/complete", headers=driver_headers
    )
    assert completed.status_code == 200
    body = completed.json()
    assert body["status"] == "COMPLETED"
    assert body["final_fare"] == body["estimated_fare"]
    assert body["version"] == 5

    driver_me = await client.get("/api/v1/drivers/me", headers=driver_headers)
    assert driver_me.json()["is_busy"] is False
    assert driver_me.json()["total_trips"] == 1


async def test_busy_driver_blocked_and_cancel_releases_driver(client: AsyncClient) -> None:
    """A busy driver gets 409 on another ride until their active ride is cancelled."""
    _, rider1_token = await _register_rider(client, 1)
    _, rider2_token = await _register_rider(client, 2)
    _, driver_token = await _register_driver(client, 1, online=True)

    driver_headers = {"Authorization": f"Bearer {driver_token}"}
    ride1 = (
        await client.post(
            "/api/v1/rides/",
            json=RIDE_PAYLOAD,
            headers={"Authorization": f"Bearer {rider1_token}"},
        )
    ).json()
    ride2 = (
        await client.post(
            "/api/v1/rides/",
            json=RIDE_PAYLOAD,
            headers={"Authorization": f"Bearer {rider2_token}"},
        )
    ).json()

    assert (
        await client.post(f"/api/v1/rides/{ride1['id']}/accept", headers=driver_headers)
    ).status_code == 200

    busy_res = await client.post(
        f"/api/v1/rides/{ride2['id']}/accept", headers=driver_headers
    )
    assert busy_res.status_code == 409

    cancel_res = await client.post(
        f"/api/v1/rides/{ride1['id']}/cancel",
        headers={"Authorization": f"Bearer {rider1_token}"},
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "CANCELLED"

    # Driver is now free and can accept ride 2
    assert (
        await client.post(f"/api/v1/rides/{ride2['id']}/accept", headers=driver_headers)
    ).status_code == 200


async def test_concurrent_two_drivers_accept_same_ride(
    concurrent_client: AsyncClient,
) -> None:
    """Day 3 Done Check: 2 drivers racing to accept 1 ride -> exactly 1 gets 200, 1 gets 409."""
    _, rider_token = await _register_rider(concurrent_client, 1)
    _, d1_token = await _register_driver(concurrent_client, 1, online=True)
    _, d2_token = await _register_driver(concurrent_client, 2, online=True)

    ride_res = await concurrent_client.post(
        "/api/v1/rides/",
        json=RIDE_PAYLOAD,
        headers={"Authorization": f"Bearer {rider_token}"},
    )
    assert ride_res.status_code == 201
    ride_id = ride_res.json()["id"]

    res1, res2 = await asyncio.gather(
        concurrent_client.post(
            f"/api/v1/rides/{ride_id}/accept",
            headers={"Authorization": f"Bearer {d1_token}"},
        ),
        concurrent_client.post(
            f"/api/v1/rides/{ride_id}/accept",
            headers={"Authorization": f"Bearer {d2_token}"},
        ),
    )
    assert sorted([res1.status_code, res2.status_code]) == [200, 409]


async def test_concurrent_five_drivers_accept_same_ride(
    concurrent_client: AsyncClient,
) -> None:
    """5 drivers racing to accept 1 ride -> exactly 1 gets 200 and 4 get 409 Conflict."""
    _, rider_token = await _register_rider(concurrent_client, 10)
    drivers = [
        await _register_driver(concurrent_client, idx, online=True)
        for idx in range(11, 16)
    ]

    ride_res = await concurrent_client.post(
        "/api/v1/rides/",
        json=RIDE_PAYLOAD,
        headers={"Authorization": f"Bearer {rider_token}"},
    )
    assert ride_res.status_code == 201
    ride_id = ride_res.json()["id"]

    responses = await asyncio.gather(
        *[
            concurrent_client.post(
                f"/api/v1/rides/{ride_id}/accept",
                headers={"Authorization": f"Bearer {token}"},
            )
            for _, token in drivers
        ]
    )
    statuses = sorted(res.status_code for res in responses)
    assert statuses == [200, 409, 409, 409, 409]

    winner = next(res.json() for res in responses if res.status_code == 200)
    busy_flags = []
    for driver_id, token in drivers:
        me = await concurrent_client.get(
            "/api/v1/drivers/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        busy_flags.append((driver_id, me.json()["is_busy"]))

    assert sum(1 for _, is_busy in busy_flags if is_busy) == 1
    assert any(
        driver_id == winner["driver_id"] and is_busy for driver_id, is_busy in busy_flags
    )
