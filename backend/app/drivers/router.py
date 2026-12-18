"""Driver endpoints (Day 1 profile lookup; Day 2 adds availability and geo tracking)."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.dependencies import require_role
from app.auth.models import User, UserRole
from app.auth.schemas import DriverProfileSummary

router = APIRouter(prefix="/api/v1/drivers", tags=["Drivers"])


@router.get("/me", response_model=DriverProfileSummary)
async def get_my_driver_profile(
    current_driver: User = Depends(require_role(UserRole.DRIVER)),
) -> DriverProfileSummary:
    """Return the logged-in driver's profile (DRIVER role only)."""
    if current_driver.driver_profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Driver profile not found.",
        )
    return DriverProfileSummary.model_validate(current_driver.driver_profile)
