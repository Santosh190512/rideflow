"""Driver endpoints for profile lookup, online status, GPS pings, and nearby search."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user, require_role
from app.auth.models import User, UserRole
from app.auth.schemas import DriverProfileSummary
from app.common.config import get_settings
from app.common.database import get_db
from app.common.redis_client import get_redis
from app.drivers.geo_service import (
    find_nearby_drivers,
    remove_driver_geo_location,
    save_driver_geo_location,
)
from app.drivers.models import DriverProfile, VehicleType, utc_now
from app.drivers.schemas import (
    DriverLocationResponse,
    DriverLocationUpdateRequest,
    DriverStatusResponse,
    DriverStatusUpdateRequest,
    NearbyDriversResponse,
)
from app.ws.events import notify_driver_location

router = APIRouter(prefix="/api/v1/drivers", tags=["Drivers"])


def _require_driver_profile(driver: User) -> DriverProfile:
    """Return the DriverProfile for a driver user or raise 404."""
    if driver.driver_profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Driver profile not found.",
        )
    return driver.driver_profile


@router.get("/me", response_model=DriverProfileSummary)
async def get_my_driver_profile(
    current_driver: User = Depends(require_role(UserRole.DRIVER)),
) -> DriverProfileSummary:
    """Return the logged-in driver's profile (DRIVER role only)."""
    profile = _require_driver_profile(current_driver)
    return DriverProfileSummary.model_validate(profile)


@router.patch("/status", response_model=DriverStatusResponse)
async def update_driver_status(
    payload: DriverStatusUpdateRequest,
    current_driver: User = Depends(require_role(UserRole.DRIVER)),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> DriverStatusResponse:
    """Toggle a driver ONLINE or OFFLINE and sync Redis GEO accordingly."""
    profile = _require_driver_profile(current_driver)
    settings = get_settings()

    if not payload.is_online:
        profile.is_online = False
        await db.commit()
        geo_synced = await remove_driver_geo_location(redis, current_driver.id)
        return DriverStatusResponse(
            driver_id=current_driver.id,
            is_online=False,
            is_busy=profile.is_busy,
            lat=profile.current_lat,
            lng=profile.current_lng,
            geo_synced=geo_synced,
        )

    profile.is_online = True
    geo_synced = True
    if payload.lat is not None and payload.lng is not None:
        profile.current_lat = payload.lat
        profile.current_lng = payload.lng
        profile.last_location_at = utc_now()
        await db.commit()
        geo_synced = await save_driver_geo_location(
            redis,
            current_driver.id,
            payload.lat,
            payload.lng,
            settings.driver_heartbeat_ttl_seconds,
        )
    else:
        await db.commit()

    return DriverStatusResponse(
        driver_id=current_driver.id,
        is_online=True,
        is_busy=profile.is_busy,
        lat=profile.current_lat,
        lng=profile.current_lng,
        geo_synced=geo_synced,
    )


@router.post("/location", response_model=DriverLocationResponse)
async def update_driver_location(
    payload: DriverLocationUpdateRequest,
    current_driver: User = Depends(require_role(UserRole.DRIVER)),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> DriverLocationResponse:
    """Update an online driver's GPS coordinates in Redis GEO and Postgres."""
    profile = _require_driver_profile(current_driver)
    if not profile.is_online:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Driver must be online before updating location.",
        )

    settings = get_settings()
    profile.current_lat = payload.lat
    profile.current_lng = payload.lng
    profile.last_location_at = utc_now()
    await db.commit()

    geo_synced = await save_driver_geo_location(
        redis,
        current_driver.id,
        payload.lat,
        payload.lng,
        settings.driver_heartbeat_ttl_seconds,
    )
    await notify_driver_location(db, redis, current_driver.id, payload.lat, payload.lng)
    return DriverLocationResponse(
        driver_id=current_driver.id,
        lat=payload.lat,
        lng=payload.lng,
        heartbeat_ttl_seconds=settings.driver_heartbeat_ttl_seconds,
        geo_synced=geo_synced,
    )


@router.get("/nearby", response_model=NearbyDriversResponse)
async def get_nearby_drivers(
    lat: float = Query(..., ge=-90, le=90),
    lng: float = Query(..., ge=-180, le=180),
    radius_km: float = Query(default=5.0, gt=0, le=50),
    vehicle_type: VehicleType | None = Query(default=None),
    limit: int = Query(default=10, ge=1, le=50),
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> NearbyDriversResponse:
    """Return available nearby drivers sorted nearest-first within radius_km."""
    settings = get_settings()
    drivers, source = await find_nearby_drivers(
        db=db,
        redis=redis,
        lat=lat,
        lng=lng,
        radius_km=radius_km,
        limit=limit,
        vehicle_type=vehicle_type,
        ttl_seconds=settings.driver_heartbeat_ttl_seconds,
    )
    return NearbyDriversResponse(
        count=len(drivers),
        radius_km=radius_km,
        source=source,
        drivers=drivers,
    )
