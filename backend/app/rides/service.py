"""Ride booking, idempotency, atomic driver accept, and lifecycle state service."""

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.drivers.models import DriverProfile
from app.rides.fare import estimate_ride_fare
from app.rides.models import Ride, RideStatus, utc_now
from app.rides.schemas import RideCreateRequest
from app.rides.state_machine import (
    ACTIVE_RIDE_STATUSES,
    InvalidStateTransitionError,
    RideStateMachine,
)


def _validate_or_conflict(current: RideStatus, target: RideStatus) -> None:
    """Validate a ride transition or raise HTTP 409 Conflict."""
    try:
        RideStateMachine.validate_transition(current, target)
    except InvalidStateTransitionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


async def _get_locked_ride(db: AsyncSession, ride_id: int) -> Ride:
    """Fetch a ride row with SELECT ... FOR UPDATE or raise 404."""
    ride = (
        await db.execute(select(Ride).where(Ride.id == ride_id).with_for_update())
    ).scalar_one_or_none()
    if ride is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ride not found.")
    return ride


async def _find_by_idempotency_key(db: AsyncSession, key: str, rider_id: int) -> Ride | None:
    """Return an existing ride for an Idempotency-Key, or 409 if owned by another rider."""
    existing = (
        await db.execute(select(Ride).where(Ride.idempotency_key == key))
    ).scalar_one_or_none()
    if existing is None:
        return None
    if existing.rider_id != rider_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Idempotency-Key is already used by another rider.",
        )
    return existing


async def _release_driver(
    db: AsyncSession, driver_id: int, increment_trips: bool = False
) -> None:
    """Lock the driver profile, clear is_busy, and optionally increment total_trips."""
    profile = (
        await db.execute(
            select(DriverProfile).where(DriverProfile.user_id == driver_id).with_for_update()
        )
    ).scalar_one_or_none()
    if profile is not None:
        profile.is_busy = False
        if increment_trips:
            profile.total_trips += 1
        profile.updated_at = utc_now()


async def create_ride(
    db: AsyncSession,
    rider: User,
    payload: RideCreateRequest,
    idempotency_key: str | None = None,
) -> tuple[Ride, bool]:
    """Create a ride with Idempotency-Key replay protection and active-ride guard."""
    clean_key = idempotency_key.strip() if idempotency_key else None
    if clean_key and len(clean_key) > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Idempotency-Key must be 100 characters or fewer.",
        )

    if clean_key:
        existing = await _find_by_idempotency_key(db, clean_key, rider.id)
        if existing is not None:
            return existing, True

    active_ride = (
        await db.execute(
            select(Ride.id).where(
                Ride.rider_id == rider.id,
                Ride.status.in_(ACTIVE_RIDE_STATUSES),
            )
        )
    ).scalar_one_or_none()
    if active_ride is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Rider already has an active ride.",
        )

    estimate = estimate_ride_fare(
        pickup_lat=payload.pickup_lat,
        pickup_lng=payload.pickup_lng,
        drop_lat=payload.drop_lat,
        drop_lng=payload.drop_lng,
        vehicle_type=payload.vehicle_type,
        is_peak=payload.is_peak,
    )
    ride = Ride(
        rider_id=rider.id,
        pickup_lat=payload.pickup_lat,
        pickup_lng=payload.pickup_lng,
        pickup_address=payload.pickup_address.strip(),
        drop_lat=payload.drop_lat,
        drop_lng=payload.drop_lng,
        drop_address=payload.drop_address.strip(),
        vehicle_type=payload.vehicle_type,
        distance_km=estimate.distance_km,
        estimated_fare=estimate.estimated_fare,
        status=RideStatus.REQUESTED,
        idempotency_key=clean_key,
        version=1,
    )
    db.add(ride)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        if clean_key:
            existing = await _find_by_idempotency_key(db, clean_key, rider.id)
            if existing is not None:
                return existing, True
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate ride request detected.",
        )

    await db.refresh(ride)
    return ride, False


async def accept_ride(db: AsyncSession, ride_id: int, driver: User) -> Ride:
    """Atomically claim a REQUESTED ride using SELECT ... FOR UPDATE and version guard."""
    # Lock DriverProfile first, then Ride, to maintain a deadlock-free lock order.
    profile = (
        await db.execute(
            select(DriverProfile).where(DriverProfile.user_id == driver.id).with_for_update()
        )
    ).scalar_one_or_none()
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Driver profile not found.")
    if not profile.is_online:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Driver must be online to accept a ride.",
        )
    if profile.is_busy:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Driver is already busy on another ride.",
        )

    ride = await _get_locked_ride(db, ride_id)
    _validate_or_conflict(ride.status, RideStatus.ACCEPTED)

    now = utc_now()
    ride_claim = await db.execute(
        update(Ride)
        .where(
            Ride.id == ride_id,
            Ride.status == RideStatus.REQUESTED,
            Ride.version == ride.version,
        )
        .values(driver_id=driver.id, status=RideStatus.ACCEPTED, version=ride.version + 1, updated_at=now)
        .execution_options(synchronize_session=False)
    )
    if ride_claim.rowcount != 1:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ride was already accepted by another driver.",
        )

    driver_claim = await db.execute(
        update(DriverProfile)
        .where(DriverProfile.user_id == driver.id, DriverProfile.is_busy.is_(False))
        .values(is_busy=True, updated_at=now)
        .execution_options(synchronize_session=False)
    )
    if driver_claim.rowcount != 1:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Driver is already busy on another ride.",
        )

    await db.commit()
    await db.refresh(ride)
    return ride


async def transition_driver_ride(
    db: AsyncSession, ride_id: int, driver: User, target_status: RideStatus
) -> Ride:
    """Advance an assigned driver's ride through ARRIVED, IN_PROGRESS, or COMPLETED."""
    ride = await _get_locked_ride(db, ride_id)
    if ride.driver_id != driver.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the assigned driver can update this ride.",
        )
    _validate_or_conflict(ride.status, target_status)

    ride.status = target_status
    ride.version += 1
    ride.updated_at = utc_now()
    if target_status == RideStatus.COMPLETED:
        ride.final_fare = ride.estimated_fare
        await _release_driver(db, driver.id, increment_trips=True)

    await db.commit()
    await db.refresh(ride)
    return ride


async def cancel_ride(db: AsyncSession, ride_id: int, actor: User) -> Ride:
    """Cancel a ride by its rider or assigned driver and free the driver if assigned."""
    ride = await _get_locked_ride(db, ride_id)
    if actor.id not in (ride.rider_id, ride.driver_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the ride's rider or assigned driver can cancel it.",
        )
    _validate_or_conflict(ride.status, RideStatus.CANCELLED)

    ride.status = RideStatus.CANCELLED
    ride.version += 1
    ride.updated_at = utc_now()
    if ride.driver_id is not None:
        await _release_driver(db, ride.driver_id, increment_trips=False)

    await db.commit()
    await db.refresh(ride)
    return ride
