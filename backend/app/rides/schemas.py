"""Pydantic request and response schemas for ride booking and fare estimation."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.drivers.models import VehicleType
from app.rides.models import RideStatus


class FareEstimateRequest(BaseModel):
    """Route coordinates and vehicle tier used to estimate a ride fare."""

    pickup_lat: float = Field(ge=-90, le=90)
    pickup_lng: float = Field(ge=-180, le=180)
    drop_lat: float = Field(ge=-90, le=90)
    drop_lng: float = Field(ge=-180, le=180)
    vehicle_type: VehicleType = VehicleType.MINI
    is_peak: bool | None = None


class FareEstimateResponse(BaseModel):
    """Detailed fare breakdown returned by the fare estimation endpoint."""

    distance_km: float
    eta_minutes: int
    vehicle_type: VehicleType
    strategy_name: str
    surge_multiplier: Decimal
    base_fare: Decimal
    distance_fare: Decimal
    time_fare: Decimal
    estimated_fare: Decimal


class RideCreateRequest(BaseModel):
    """Payload submitted by a Rider to book a new ride."""

    pickup_lat: float = Field(ge=-90, le=90)
    pickup_lng: float = Field(ge=-180, le=180)
    pickup_address: str = Field(default="", max_length=255)
    drop_lat: float = Field(ge=-90, le=90)
    drop_lng: float = Field(ge=-180, le=180)
    drop_address: str = Field(default="", max_length=255)
    vehicle_type: VehicleType = VehicleType.MINI
    is_peak: bool | None = None

    @model_validator(mode="after")
    def validate_distinct_points(self) -> "RideCreateRequest":
        """Ensure pickup and drop-off locations are not identical."""
        if self.pickup_lat == self.drop_lat and self.pickup_lng == self.drop_lng:
            raise ValueError("Pickup and drop locations must be different.")
        return self


class RideResponse(BaseModel):
    """Full ride representation returned by ride booking and lifecycle endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    rider_id: int
    driver_id: int | None
    pickup_lat: float
    pickup_lng: float
    pickup_address: str
    drop_lat: float
    drop_lng: float
    drop_address: str
    vehicle_type: VehicleType
    distance_km: float
    estimated_fare: Decimal
    final_fare: Decimal | None
    status: RideStatus
    idempotency_key: str | None
    version: int
    created_at: datetime
    updated_at: datetime
