"""Pydantic schemas for driver availability, GPS location, and nearby search."""

from pydantic import BaseModel, Field, model_validator

from app.drivers.models import VehicleType


class DriverStatusUpdateRequest(BaseModel):
    """Payload to toggle a driver ONLINE or OFFLINE with optional initial GPS."""

    is_online: bool
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def validate_coordinates_pair(self) -> "DriverStatusUpdateRequest":
        """Require lat and lng together if either coordinate is provided."""
        if (self.lat is None) != (self.lng is None):
            raise ValueError("Both lat and lng must be provided together.")
        return self


class DriverStatusResponse(BaseModel):
    """Current availability status returned after toggling online/offline."""

    driver_id: int
    is_online: bool
    is_busy: bool
    lat: float | None = None
    lng: float | None = None
    geo_synced: bool


class DriverLocationUpdateRequest(BaseModel):
    """GPS coordinates sent by an online driver."""

    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


class DriverLocationResponse(BaseModel):
    """Confirmation returned after updating a driver's live location."""

    driver_id: int
    lat: float
    lng: float
    heartbeat_ttl_seconds: int
    geo_synced: bool


class NearbyDriverItem(BaseModel):
    """Single available driver matched within the requested search radius."""

    driver_id: int
    full_name: str
    vehicle_type: VehicleType
    vehicle_number: str
    vehicle_model: str
    rating: float
    lat: float
    lng: float
    distance_km: float
    eta_minutes: int


class NearbyDriversResponse(BaseModel):
    """Nearby driver search result sorted nearest-first."""

    count: int
    radius_km: float
    source: str
    drivers: list[NearbyDriverItem]
