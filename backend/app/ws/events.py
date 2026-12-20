"""Domain event publishers for ride offers, status transitions, and live GPS."""

from typing import Any

from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.common.config import get_settings
from app.drivers.geo_service import find_nearby_drivers
from app.rides.models import Ride, RideStatus
from app.ws.manager import driver_channel, ride_channel, ws_manager

TRACKABLE_RIDE_STATUSES = (
    RideStatus.ACCEPTED,
    RideStatus.ARRIVED,
    RideStatus.IN_PROGRESS,
)


def _serialize_ride_payload(ride: Ride, driver: User | None = None) -> dict[str, Any]:
    """Build a JSON-ready ride summary with optional assigned driver details."""
    data: dict[str, Any] = {
        "ride_id": ride.id,
        "rider_id": ride.rider_id,
        "driver_id": ride.driver_id,
        "status": ride.status.value,
        "vehicle_type": ride.vehicle_type.value,
        "pickup_lat": ride.pickup_lat,
        "pickup_lng": ride.pickup_lng,
        "pickup_address": ride.pickup_address,
        "drop_lat": ride.drop_lat,
        "drop_lng": ride.drop_lng,
        "drop_address": ride.drop_address,
        "distance_km": ride.distance_km,
        "estimated_fare": str(ride.estimated_fare),
        "final_fare": str(ride.final_fare) if ride.final_fare is not None else None,
        "version": ride.version,
    }
    if driver is not None and driver.driver_profile is not None:
        profile = driver.driver_profile
        data["driver"] = {
            "driver_id": driver.id,
            "full_name": driver.full_name,
            "vehicle_type": profile.vehicle_type.value,
            "vehicle_number": profile.vehicle_number,
            "vehicle_model": profile.vehicle_model,
            "rating": profile.rating,
            "lat": profile.current_lat,
            "lng": profile.current_lng,
        }
    return data


async def notify_nearby_drivers_of_ride(
    db: AsyncSession,
    redis: Redis,
    ride: Ride,
    radius_km: float = 10.0,
    limit: int = 15,
) -> list[int]:
    """Push a live ride_offer event to nearby available drivers."""
    settings = get_settings()
    nearby_drivers, _ = await find_nearby_drivers(
        db=db,
        redis=redis,
        lat=ride.pickup_lat,
        lng=ride.pickup_lng,
        radius_km=radius_km,
        limit=limit,
        vehicle_type=None,
        ttl_seconds=settings.driver_heartbeat_ttl_seconds,
    )

    notified_ids: list[int] = []
    base_payload = _serialize_ride_payload(ride)
    for candidate in nearby_drivers:
        offer = {
            **base_payload,
            "distance_to_pickup_km": candidate.distance_km,
            "eta_to_pickup_minutes": candidate.eta_minutes,
        }
        await ws_manager.publish(
            redis=redis,
            channel=driver_channel(candidate.driver_id),
            event="ride_offer",
            data=offer,
        )
        notified_ids.append(candidate.driver_id)
    return notified_ids


async def notify_ride_status(
    redis: Redis,
    ride: Ride,
    driver: User | None = None,
) -> None:
    """Broadcast a ride status change to the ride channel and assigned driver."""
    payload = _serialize_ride_payload(ride, driver=driver)
    await ws_manager.publish(
        redis=redis,
        channel=ride_channel(ride.id),
        event="ride_status_updated",
        data=payload,
    )
    if ride.driver_id is not None:
        await ws_manager.publish(
            redis=redis,
            channel=driver_channel(ride.driver_id),
            event="ride_status_updated",
            data=payload,
        )


async def notify_driver_location(
    db: AsyncSession,
    redis: Redis,
    driver_id: int,
    lat: float,
    lng: float,
) -> int | None:
    """Push live GPS updates to the rider channel if the driver is on an active ride."""
    stmt = (
        select(Ride.id)
        .where(
            Ride.driver_id == driver_id,
            Ride.status.in_(TRACKABLE_RIDE_STATUSES),
        )
        .order_by(Ride.updated_at.desc())
        .limit(1)
    )
    active_ride_id = (await db.execute(stmt)).scalar_one_or_none()
    if active_ride_id is None:
        return None

    await ws_manager.publish(
        redis=redis,
        channel=ride_channel(active_ride_id),
        event="driver_location",
        data={
            "ride_id": active_ride_id,
            "driver_id": driver_id,
            "lat": lat,
            "lng": lng,
        },
    )
    return active_ride_id
