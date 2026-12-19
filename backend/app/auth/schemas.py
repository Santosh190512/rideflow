"""Pydantic request and response schemas for authentication."""

from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.auth.models import UserRole
from app.drivers.models import VehicleType


class RegisterRequest(BaseModel):
    """Payload to register a new Rider or Driver account."""

    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=8, max_length=20)
    password: str = Field(min_length=6, max_length=72)
    role: UserRole = UserRole.RIDER

    vehicle_type: VehicleType | None = None
    vehicle_number: str | None = Field(default=None, min_length=4, max_length=30)
    vehicle_model: str | None = Field(default=None, min_length=2, max_length=80)

    @model_validator(mode="after")
    def validate_driver_fields(self) -> "RegisterRequest":
        """Require vehicle details when registering as a DRIVER."""
        if self.role == UserRole.DRIVER:
            if not self.vehicle_type or not self.vehicle_number or not self.vehicle_model:
                raise ValueError(
                    "Drivers must provide vehicle_type, vehicle_number, and vehicle_model."
                )
        return self


class LoginRequest(BaseModel):
    """Payload to log in with email and password."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


class DriverProfileSummary(BaseModel):
    """Public summary of a driver's vehicle and availability."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    vehicle_type: VehicleType
    vehicle_number: str
    vehicle_model: str
    is_online: bool
    is_busy: bool
    current_lat: float | None = None
    current_lng: float | None = None
    rating: float
    total_trips: int


class UserResponse(BaseModel):
    """Authenticated user profile returned by auth endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    phone: str
    role: UserRole
    is_active: bool
    created_at: datetime
    driver_profile: DriverProfileSummary | None = None


class TokenResponse(BaseModel):
    """JWT access token paired with the authenticated user."""

    access_token: str
    token_type: str = "bearer"
    user: UserResponse
