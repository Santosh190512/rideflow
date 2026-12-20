"""Ride endpoints for fare estimation, booking, atomic accept, and lifecycle updates."""

from dataclasses import asdict

from fastapi import APIRouter, Depends, Header, HTTPException, Response, status
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user, require_role
from app.auth.models import User, UserRole
from app.common.database import get_db
from app.common.rate_limit import ride_booking_rate_limit
from app.common.redis_client import get_redis
from app.rides.fare import estimate_ride_fare
from app.rides.models import Ride, RideStatus
from app.rides.schemas import (
    FareEstimateRequest,
    FareEstimateResponse,
    RideCreateRequest,
    RideResponse,
)
from app.rides.service import (
    accept_ride,
    cancel_ride,
    create_ride,
    transition_driver_ride,
)
from app.ws.events import notify_nearby_drivers_of_ride, notify_ride_status

router = APIRouter(prefix="/api/v1/rides", tags=["Rides"])


@router.post("/estimate", response_model=FareEstimateResponse)
async def get_fare_estimate(
    payload: FareEstimateRequest,
    _current_user: User = Depends(get_current_user),
) -> FareEstimateResponse:
    """Calculate distance, ETA, and itemized fare using Strategy + Factory pattern."""
    estimate = estimate_ride_fare(
        pickup_lat=payload.pickup_lat,
        pickup_lng=payload.pickup_lng,
        drop_lat=payload.drop_lat,
        drop_lng=payload.drop_lng,
        vehicle_type=payload.vehicle_type,
        is_peak=payload.is_peak,
    )
    return FareEstimateResponse(**asdict(estimate))


@router.post(
    "/",
    response_model=RideResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(ride_booking_rate_limit)],
)
async def book_ride(
    payload: RideCreateRequest,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    current_rider: User = Depends(require_role(UserRole.RIDER)),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> RideResponse:
    """Book a new ride as a RIDER, with Idempotency-Key replay protection."""
    ride, is_replay = await create_ride(db, current_rider, payload, idempotency_key)
    if is_replay:
        response.status_code = status.HTTP_200_OK
        response.headers["X-Idempotent-Replay"] = "true"
    else:
        await notify_nearby_drivers_of_ride(db, redis, ride)
    return RideResponse.model_validate(ride)


@router.get("/my", response_model=list[RideResponse])
async def list_my_rides(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[RideResponse]:
    """Return rides belonging to the authenticated rider or driver."""
    if current_user.role == UserRole.RIDER:
        stmt = (
            select(Ride)
            .where(Ride.rider_id == current_user.id)
            .order_by(Ride.created_at.desc())
        )
    else:
        stmt = (
            select(Ride)
            .where(Ride.driver_id == current_user.id)
            .order_by(Ride.created_at.desc())
        )
    rides = (await db.execute(stmt)).scalars().all()
    return [RideResponse.model_validate(ride) for ride in rides]


@router.get("/available", response_model=list[RideResponse])
async def list_available_rides(
    _current_driver: User = Depends(require_role(UserRole.DRIVER)),
    db: AsyncSession = Depends(get_db),
) -> list[RideResponse]:
    """List open REQUESTED rides waiting for a driver."""
    stmt = (
        select(Ride)
        .where(Ride.status == RideStatus.REQUESTED)
        .order_by(Ride.created_at.desc())
    )
    rides = (await db.execute(stmt)).scalars().all()
    return [RideResponse.model_validate(ride) for ride in rides]


@router.get("/{ride_id}", response_model=RideResponse)
async def get_ride_detail(
    ride_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RideResponse:
    """Fetch a single ride if the caller is its rider, assigned driver, or an open-ride driver."""
    ride = (await db.execute(select(Ride).where(Ride.id == ride_id))).scalar_one_or_none()
    if ride is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ride not found.")

    is_participant = current_user.id in (ride.rider_id, ride.driver_id)
    can_preview_open = (
        current_user.role == UserRole.DRIVER and ride.status == RideStatus.REQUESTED
    )
    if not (is_participant or can_preview_open):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this ride.",
        )
    return RideResponse.model_validate(ride)


@router.post("/{ride_id}/accept", response_model=RideResponse)
async def accept_ride_request(
    ride_id: int,
    current_driver: User = Depends(require_role(UserRole.DRIVER)),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> RideResponse:
    """Atomically accept a REQUESTED ride (returns 409 Conflict if already claimed)."""
    ride = await accept_ride(db, ride_id, current_driver)
    await notify_ride_status(redis, ride, driver=current_driver)
    return RideResponse.model_validate(ride)


@router.post("/{ride_id}/arrive", response_model=RideResponse)
async def mark_driver_arrived(
    ride_id: int,
    current_driver: User = Depends(require_role(UserRole.DRIVER)),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> RideResponse:
    """Mark the assigned driver as ARRIVED at the pickup point."""
    ride = await transition_driver_ride(db, ride_id, current_driver, RideStatus.ARRIVED)
    await notify_ride_status(redis, ride, driver=current_driver)
    return RideResponse.model_validate(ride)


@router.post("/{ride_id}/start", response_model=RideResponse)
async def start_ride(
    ride_id: int,
    current_driver: User = Depends(require_role(UserRole.DRIVER)),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> RideResponse:
    """Start the trip (ARRIVED -> IN_PROGRESS)."""
    ride = await transition_driver_ride(db, ride_id, current_driver, RideStatus.IN_PROGRESS)
    await notify_ride_status(redis, ride, driver=current_driver)
    return RideResponse.model_validate(ride)


@router.post("/{ride_id}/complete", response_model=RideResponse)
async def complete_ride(
    ride_id: int,
    current_driver: User = Depends(require_role(UserRole.DRIVER)),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> RideResponse:
    """Complete the trip (IN_PROGRESS -> COMPLETED), finalize fare, and free the driver."""
    ride = await transition_driver_ride(db, ride_id, current_driver, RideStatus.COMPLETED)
    await notify_ride_status(redis, ride, driver=current_driver)
    return RideResponse.model_validate(ride)


@router.post("/{ride_id}/cancel", response_model=RideResponse)
async def cancel_ride_request(
    ride_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> RideResponse:
    """Cancel a REQUESTED, ACCEPTED, or ARRIVED ride."""
    ride = await cancel_ride(db, ride_id, current_user)
    await notify_ride_status(redis, ride)
    return RideResponse.model_validate(ride)
