"""Authentication endpoints for user registration, login, and profile lookup."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth.dependencies import get_current_user
from app.auth.models import User, UserRole
from app.auth.schemas import LoginRequest, RegisterRequest, TokenResponse, UserResponse
from app.auth.security import create_access_token, hash_password, verify_password
from app.common.database import get_db
from app.common.rate_limit import auth_rate_limit
from app.drivers.models import DriverProfile

router = APIRouter(prefix="/api/v1/auth", tags=["Auth"])


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(auth_rate_limit)],
)
async def register(
    payload: RegisterRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Register a Rider or Driver and return an access token."""
    normalized_email = payload.email.lower().strip()
    existing_user = (
        await db.execute(
            select(User).where(
                or_(User.email == normalized_email, User.phone == payload.phone)
            )
        )
    ).scalar_one_or_none()
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email or phone already exists.",
        )

    if payload.role == UserRole.DRIVER:
        vehicle_num = payload.vehicle_number.strip().upper()
        existing_vehicle = (
            await db.execute(
                select(DriverProfile).where(DriverProfile.vehicle_number == vehicle_num)
            )
        ).scalar_one_or_none()
        if existing_vehicle is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This vehicle number is already registered.",
            )

    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip(),
        password_hash=hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    await db.flush()

    if payload.role == UserRole.DRIVER:
        profile = DriverProfile(
            user_id=user.id,
            vehicle_type=payload.vehicle_type,
            vehicle_number=payload.vehicle_number.strip().upper(),
            vehicle_model=payload.vehicle_model.strip(),
        )
        db.add(profile)

    await db.commit()

    created_user = (
        await db.execute(
            select(User)
            .options(selectinload(User.driver_profile))
            .where(User.id == user.id)
        )
    ).scalar_one()

    token = create_access_token(created_user.id, created_user.role)
    return TokenResponse(
        access_token=token,
        user=UserResponse.model_validate(created_user),
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    dependencies=[Depends(auth_rate_limit)],
)
async def login(
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Authenticate a user by email and password and return a JWT."""
    normalized_email = payload.email.lower().strip()
    user = (
        await db.execute(
            select(User)
            .options(selectinload(User.driver_profile))
            .where(User.email == normalized_email)
        )
    ).scalar_one_or_none()

    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled.",
        )

    token = create_access_token(user.id, user.role)
    return TokenResponse(
        access_token=token,
        user=UserResponse.model_validate(user),
    )


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    """Return the currently authenticated user's profile."""
    return UserResponse.model_validate(current_user)
