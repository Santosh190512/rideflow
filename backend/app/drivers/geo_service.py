"""Redis GEO driver tracking with heartbeat TTL, stale cleanup, and DB fallback."""

from datetime import datetime, timezone

from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.common.geo import estimate_eta_minutes, haversine_km
from app.drivers.models import DriverProfile, VehicleType, utc_now
from app.drivers.schemas import NearbyDriverItem

ONLINE_DRIVERS_GEO_KEY = "drivers:online"
DRIVER_ALIVE_KEY_PREFIX = "driver:alive:"
REDIS_ERRORS = (RedisError, ConnectionError, TimeoutError, OSError)


def heartbeat_key(driver_id: int) -> str:
    """Build the Redis heartbeat TTL key for a driver."""
    return f"{DRIVER_ALIVE_KEY_PREFIX}{driver_id}"


async def save_driver_geo_location(
    redis: Redis, driver_id: int, lat: float, lng: float, ttl_seconds: int
) -> bool:
    """Store driver coordinates in Redis GEO (lng, lat) and refresh heartbeat TTL."""
    try:
        await redis.geoadd(ONLINE_DRIVERS_GEO_KEY, (lng, lat, str(driver_id)))
        await redis.set(heartbeat_key(driver_id), "1", ex=ttl_seconds)
        return True
    except REDIS_ERRORS:
        return False


async def remove_driver_geo_location(redis: Redis, driver_id: int) -> bool:
    """Remove an offline driver from Redis GEO and delete their heartbeat key."""
    try:
        await redis.zrem(ONLINE_DRIVERS_GEO_KEY, str(driver_id))
        await redis.delete(heartbeat_key(driver_id))
        return True
    except REDIS_ERRORS:
        return False


def _to_nearby_item(
    profile: DriverProfile, lat: float, lng: float, distance_km: float
) -> NearbyDriverItem:
    """Convert a DriverProfile ORM row and distance into a NearbyDriverItem."""
    rounded_dist = round(distance_km, 2)
    return NearbyDriverItem(
        driver_id=profile.user_id,
        full_name=profile.user.full_name,
        vehicle_type=profile.vehicle_type,
        vehicle_number=profile.vehicle_number,
        vehicle_model=profile.vehicle_model,
        rating=profile.rating,
        lat=lat,
        lng=lng,
        distance_km=rounded_dist,
        eta_minutes=estimate_eta_minutes(distance_km),
    )


def _is_fresh_location(last_location_at: datetime | None, ttl_seconds: int) -> bool:
    """Return True if a stored DB location timestamp is within the heartbeat window."""
    if last_location_at is None:
        return False
    if last_location_at.tzinfo is None:
        last_location_at = last_location_at.replace(tzinfo=timezone.utc)
    age_seconds = (utc_now() - last_location_at).total_seconds()
    return age_seconds <= ttl_seconds


async def _search_via_redis(
    db: AsyncSession,
    redis: Redis,
    lat: float,
    lng: float,
    radius_km: float,
    limit: int,
    vehicle_type: VehicleType | None,
) -> list[NearbyDriverItem]:
    """Query Redis GEOSEARCH ASC, prune expired heartbeats, and hydrate from DB."""
    raw_matches = await redis.geosearch(
        ONLINE_DRIVERS_GEO_KEY,
        longitude=lng,
        latitude=lat,
        radius=radius_km,
        unit="km",
        sort="ASC",
        count=max(limit * 5, 50),
        withdist=True,
        withcoord=True,
    )
    if not raw_matches:
        return []

    candidates = [
        (int(entry[0]), float(entry[1]), float(entry[2][1]), float(entry[2][0]))
        for entry in raw_matches
    ]
    alive_values = await redis.mget([heartbeat_key(c[0]) for c in candidates])

    live_candidates = [c for c, alive in zip(candidates, alive_values) if alive is not None]
    stale_ids = [str(c[0]) for c, alive in zip(candidates, alive_values) if alive is None]
    if stale_ids:
        await redis.zrem(ONLINE_DRIVERS_GEO_KEY, *stale_ids)
    if not live_candidates:
        return []

    live_ids = [c[0] for c in live_candidates]
    stmt = (
        select(DriverProfile)
        .options(selectinload(DriverProfile.user))
        .where(
            DriverProfile.user_id.in_(live_ids),
            DriverProfile.is_online.is_(True),
            DriverProfile.is_busy.is_(False),
        )
    )
    if vehicle_type is not None:
        stmt = stmt.where(DriverProfile.vehicle_type == vehicle_type)

    profiles = (await db.execute(stmt)).scalars().all()
    profiles_by_user = {p.user_id: p for p in profiles}

    results: list[NearbyDriverItem] = []
    for driver_id, dist_km, driver_lat, driver_lng in live_candidates:
        profile = profiles_by_user.get(driver_id)
        if profile is None:
            continue
        results.append(_to_nearby_item(profile, driver_lat, driver_lng, dist_km))
        if len(results) >= limit:
            break
    return results


async def _search_via_postgres_fallback(
    db: AsyncSession,
    lat: float,
    lng: float,
    radius_km: float,
    limit: int,
    vehicle_type: VehicleType | None,
    ttl_seconds: int,
) -> list[NearbyDriverItem]:
    """Fallback to Postgres + Haversine distance when Redis is unavailable."""
    stmt = (
        select(DriverProfile)
        .options(selectinload(DriverProfile.user))
        .where(
            DriverProfile.is_online.is_(True),
            DriverProfile.is_busy.is_(False),
            DriverProfile.current_lat.is_not(None),
            DriverProfile.current_lng.is_not(None),
        )
    )
    if vehicle_type is not None:
        stmt = stmt.where(DriverProfile.vehicle_type == vehicle_type)

    profiles = (await db.execute(stmt)).scalars().all()
    matched: list[tuple[float, DriverProfile]] = []

    for profile in profiles:
        if not _is_fresh_location(profile.last_location_at, ttl_seconds):
            continue
        distance_km = haversine_km(lat, lng, profile.current_lat, profile.current_lng)
        if distance_km <= radius_km:
            matched.append((distance_km, profile))

    matched.sort(key=lambda pair: pair[0])
    return [
        _to_nearby_item(profile, profile.current_lat, profile.current_lng, distance_km)
        for distance_km, profile in matched[:limit]
    ]


async def find_nearby_drivers(
    db: AsyncSession,
    redis: Redis,
    lat: float,
    lng: float,
    radius_km: float,
    limit: int,
    vehicle_type: VehicleType | None,
    ttl_seconds: int,
) -> tuple[list[NearbyDriverItem], str]:
    """Find nearest online drivers via Redis GEO with graceful Postgres fallback."""
    try:
        drivers = await _search_via_redis(
            db, redis, lat, lng, radius_km, limit, vehicle_type
        )
        return drivers, "redis_geo"
    except REDIS_ERRORS:
        drivers = await _search_via_postgres_fallback(
            db, lat, lng, radius_km, limit, vehicle_type, ttl_seconds
        )
        return drivers, "postgres_fallback"
