"""Unit and API tests for the LLD Fare Engine and Ride State Machine."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest
from httpx import AsyncClient

from app.drivers.models import VehicleType
from app.rides.fare import (
    MIN_FARE,
    FareStrategyFactory,
    PeakSurgeFareStrategy,
    StandardFareStrategy,
    estimate_ride_fare,
)
from app.rides.models import RideStatus
from app.rides.state_machine import InvalidStateTransitionError, RideStateMachine

PICKUP = (28.6315, 77.2167)  # Connaught Place
DROP = (28.5562, 77.1000)    # IGI Airport (~14 km)


def test_standard_vs_peak_surge_and_vehicle_multipliers() -> None:
    """Vehicle tiers scale MINI < SEDAN < SUV and PeakSurge applies 1.5x multiplier."""
    mini = StandardFareStrategy().calculate(10.0, 24, VehicleType.MINI)
    sedan = StandardFareStrategy().calculate(10.0, 24, VehicleType.SEDAN)
    suv = StandardFareStrategy().calculate(10.0, 24, VehicleType.SUV)

    assert mini.strategy_name == "standard"
    assert mini.surge_multiplier == Decimal("1.00")
    assert mini.estimated_fare < sedan.estimated_fare < suv.estimated_fare

    peak_mini = PeakSurgeFareStrategy().calculate(10.0, 24, VehicleType.MINI)
    assert peak_mini.strategy_name == "peak_surge"
    assert peak_mini.surge_multiplier == Decimal("1.50")
    assert peak_mini.estimated_fare == (mini.estimated_fare * Decimal("1.50")).quantize(
        Decimal("0.01")
    )

    short_trip = StandardFareStrategy().calculate(0.1, 1, VehicleType.MINI)
    assert short_trip.estimated_fare == MIN_FARE


def test_fare_strategy_factory_selects_by_time_window() -> None:
    """Factory picks PeakSurge during peak hours and Standard during off-peak hours."""
    morning_peak = datetime(2026, 6, 1, 9, 0, tzinfo=timezone.utc)
    afternoon_offpeak = datetime(2026, 6, 1, 14, 0, tzinfo=timezone.utc)
    evening_peak = datetime(2026, 6, 1, 19, 0, tzinfo=timezone.utc)

    assert isinstance(FareStrategyFactory.create(now=morning_peak), PeakSurgeFareStrategy)
    assert isinstance(FareStrategyFactory.create(now=afternoon_offpeak), StandardFareStrategy)
    assert isinstance(FareStrategyFactory.create(now=evening_peak), PeakSurgeFareStrategy)


def test_estimate_ride_fare_uses_haversine_distance() -> None:
    """Fare helper computes realistic Haversine distance and ETA for a route."""
    est = estimate_ride_fare(*PICKUP, *DROP, VehicleType.SEDAN, is_peak=False)
    assert 12.0 <= est.distance_km <= 16.0
    assert est.eta_minutes >= 25
    assert est.estimated_fare > MIN_FARE


def test_ride_state_machine_enforces_strict_transitions() -> None:
    """State machine allows valid lifecycle paths and rejects invalid jumps."""
    valid_path = [
        (RideStatus.REQUESTED, RideStatus.ACCEPTED),
        (RideStatus.ACCEPTED, RideStatus.ARRIVED),
        (RideStatus.ARRIVED, RideStatus.IN_PROGRESS),
        (RideStatus.IN_PROGRESS, RideStatus.COMPLETED),
        (RideStatus.REQUESTED, RideStatus.CANCELLED),
        (RideStatus.ACCEPTED, RideStatus.CANCELLED),
        (RideStatus.ARRIVED, RideStatus.CANCELLED),
    ]
    for current, target in valid_path:
        assert RideStateMachine.can_transition(current, target) is True
        RideStateMachine.validate_transition(current, target)

    invalid_jumps = [
        (RideStatus.REQUESTED, RideStatus.IN_PROGRESS),
        (RideStatus.REQUESTED, RideStatus.COMPLETED),
        (RideStatus.ACCEPTED, RideStatus.COMPLETED),
        (RideStatus.IN_PROGRESS, RideStatus.CANCELLED),
        (RideStatus.COMPLETED, RideStatus.CANCELLED),
        (RideStatus.CANCELLED, RideStatus.ACCEPTED),
    ]
    for current, target in invalid_jumps:
        assert RideStateMachine.can_transition(current, target) is False
        with pytest.raises(InvalidStateTransitionError):
            RideStateMachine.validate_transition(current, target)


async def test_fare_estimate_api_endpoint(client: AsyncClient) -> None:
    """POST /api/v1/rides/estimate returns standard and peak surge fare breakdowns."""
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "est@rideflow.dev",
            "full_name": "Estimate Rider",
            "phone": "+919700000001",
            "password": "password123",
            "role": "RIDER",
        },
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    base_body = {
        "pickup_lat": PICKUP[0],
        "pickup_lng": PICKUP[1],
        "drop_lat": DROP[0],
        "drop_lng": DROP[1],
        "vehicle_type": "SUV",
    }

    std_res = await client.post(
        "/api/v1/rides/estimate", json={**base_body, "is_peak": False}, headers=headers
    )
    peak_res = await client.post(
        "/api/v1/rides/estimate", json={**base_body, "is_peak": True}, headers=headers
    )
    assert std_res.status_code == 200
    assert peak_res.status_code == 200
    assert std_res.json()["strategy_name"] == "standard"
    assert peak_res.json()["strategy_name"] == "peak_surge"
    assert Decimal(peak_res.json()["estimated_fare"]) > Decimal(std_res.json()["estimated_fare"])
