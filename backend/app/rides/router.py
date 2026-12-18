"""Ride endpoints (Day 1 history lookup; Day 3 adds booking and atomic accept)."""

from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.auth.models import User, UserRole
from app.common.database import get_db
from app.drivers.models import VehicleType
from app.rides.models import Ride, RideStatus

router = APIRouter(prefix="/api/v1/rides", tags=["Rides"])


class RideSummary(BaseModel):
    """Lightweight summary of a ride record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    rider_id: int
    driver_id: int | None
    pickup_lat: float
    pickup_lng: float
    drop_lat: float
    drop_lng: float
    vehicle_type: VehicleType
    estimated_fare: Decimal
    status: RideStatus
    version: int
    created_at: datetime


@router.get("/my", response_model=list[RideSummary])
async def list_my_rides(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[RideSummary]:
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
    return [RideSummary.model_validate(ride) for ride in rides]
