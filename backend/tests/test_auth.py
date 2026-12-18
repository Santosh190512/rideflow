"""Tests for JWT registration, login, token validation, and RBAC."""

from httpx import AsyncClient


RIDER_PAYLOAD = {
    "email": "rider@rideflow.dev",
    "full_name": "Aarav Rider",
    "phone": "+919876543210",
    "password": "password123",
    "role": "RIDER",
}

DRIVER_PAYLOAD = {
    "email": "driver@rideflow.dev",
    "full_name": "Vikram Driver",
    "phone": "+919876543211",
    "password": "password123",
    "role": "DRIVER",
    "vehicle_type": "SEDAN",
    "vehicle_number": "DL01AB1234",
    "vehicle_model": "Honda City",
}


async def test_rider_register_and_login(client: AsyncClient) -> None:
    """Rider can register, fetch /me, and log back in with JWT."""
    reg_res = await client.post("/api/v1/auth/register", json=RIDER_PAYLOAD)
    assert reg_res.status_code == 201
    reg_data = reg_res.json()
    assert reg_data["token_type"] == "bearer"
    assert reg_data["user"]["role"] == "RIDER"
    assert reg_data["user"]["driver_profile"] is None

    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": RIDER_PAYLOAD["email"], "password": RIDER_PAYLOAD["password"]},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]

    me_res = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["email"] == RIDER_PAYLOAD["email"]


async def test_driver_register_creates_profile_and_allows_driver_route(
    client: AsyncClient,
) -> None:
    """Driver registration creates DriverProfile and grants access to driver routes."""
    reg_res = await client.post("/api/v1/auth/register", json=DRIVER_PAYLOAD)
    assert reg_res.status_code == 201
    token = reg_res.json()["access_token"]
    profile = reg_res.json()["user"]["driver_profile"]
    assert profile["vehicle_type"] == "SEDAN"
    assert profile["vehicle_number"] == "DL01AB1234"
    assert profile["is_online"] is False

    driver_me = await client.get(
        "/api/v1/drivers/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert driver_me.status_code == 200
    assert driver_me.json()["vehicle_model"] == "Honda City"


async def test_driver_registration_requires_vehicle_details(client: AsyncClient) -> None:
    """Registering a DRIVER without vehicle info fails with 422."""
    bad_payload = {
        "email": "incomplete@rideflow.dev",
        "full_name": "Missing Car",
        "phone": "+919876543299",
        "password": "password123",
        "role": "DRIVER",
    }
    res = await client.post("/api/v1/auth/register", json=bad_payload)
    assert res.status_code == 422


async def test_duplicate_email_returns_conflict(client: AsyncClient) -> None:
    """Registering the same email twice returns 409 Conflict."""
    first = await client.post("/api/v1/auth/register", json=RIDER_PAYLOAD)
    assert first.status_code == 201

    second = await client.post("/api/v1/auth/register", json=RIDER_PAYLOAD)
    assert second.status_code == 409


async def test_invalid_login_and_invalid_token_return_unauthorized(
    client: AsyncClient,
) -> None:
    """Wrong password and bad JWT both return 401 Unauthorized."""
    await client.post("/api/v1/auth/register", json=RIDER_PAYLOAD)

    bad_login = await client.post(
        "/api/v1/auth/login",
        json={"email": RIDER_PAYLOAD["email"], "password": "wrong-password"},
    )
    assert bad_login.status_code == 401

    no_token = await client.get("/api/v1/auth/me")
    assert no_token.status_code == 401

    bad_token = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-a-valid-jwt"},
    )
    assert bad_token.status_code == 401


async def test_rbac_blocks_rider_from_driver_endpoint(client: AsyncClient) -> None:
    """RBAC rejects a RIDER calling a DRIVER-only endpoint with 403 Forbidden."""
    reg_res = await client.post("/api/v1/auth/register", json=RIDER_PAYLOAD)
    rider_token = reg_res.json()["access_token"]

    forbidden = await client.get(
        "/api/v1/drivers/me",
        headers={"Authorization": f"Bearer {rider_token}"},
    )
    assert forbidden.status_code == 403

    rides_res = await client.get(
        "/api/v1/rides/my",
        headers={"Authorization": f"Bearer {rider_token}"},
    )
    assert rides_res.status_code == 200
    assert rides_res.json() == []
