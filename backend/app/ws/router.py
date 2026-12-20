"""WebSocket endpoints for live ride tracking and driver ride offers."""

from collections.abc import Awaitable, Callable
from typing import TypeVar

import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth.models import User, UserRole
from app.auth.security import decode_access_token
from app.common.database import get_db
from app.rides.models import Ride, RideStatus
from app.ws.manager import driver_channel, ride_channel, ws_manager

router = APIRouter(tags=["WebSockets"])
T = TypeVar("T")


async def _run_with_db(
    websocket: WebSocket,
    query_fn: Callable[[AsyncSession], Awaitable[T]],
) -> T:
    """Run a short-lived DB check using get_db so pooled connections are freed immediately."""
    db_dep = websocket.app.dependency_overrides.get(get_db, get_db)
    gen = db_dep()
    db = await anext(gen)
    try:
        return await query_fn(db)
    finally:
        await gen.aclose()


async def _load_ws_user(db: AsyncSession, token: str | None) -> User | None:
    """Validate a JWT query token and return the active User or None."""
    if not token:
        return None
    try:
        payload = decode_access_token(token)
        user_id = int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        return None

    stmt = (
        select(User)
        .options(selectinload(User.driver_profile))
        .where(User.id == user_id)
    )
    user = (await db.execute(stmt)).scalar_one_or_none()
    if user is None or not user.is_active:
        return None
    return user


async def _keep_alive_loop(websocket: WebSocket) -> None:
    """Listen for client messages (e.g. ping) until the socket disconnects."""
    while True:
        raw = await websocket.receive_text()
        try:
            message = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if isinstance(message, dict) and message.get("type") == "ping":
            await websocket.send_json({"event": "pong"})


@router.websocket("/ws/rides/{ride_id}")
async def ride_updates_ws(websocket: WebSocket, ride_id: int) -> None:
    """Stream live status transitions and driver GPS updates for a ride."""
    token = websocket.query_params.get("token")

    async def authorize(db: AsyncSession) -> Ride | None:
        user = await _load_ws_user(db, token)
        if user is None:
            return None
        ride = (await db.execute(select(Ride).where(Ride.id == ride_id))).scalar_one_or_none()
        if ride is None:
            return None
        is_participant = user.id in (ride.rider_id, ride.driver_id)
        can_watch_open = (
            user.role == UserRole.DRIVER and ride.status == RideStatus.REQUESTED
        )
        return ride if (is_participant or can_watch_open) else None

    ride = await _run_with_db(websocket, authorize)
    if ride is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    channel = ride_channel(ride_id)
    await ws_manager.connect(channel, websocket)
    try:
        await websocket.send_json(
            {
                "event": "connected",
                "channel": channel,
                "data": {"ride_id": ride.id, "status": ride.status.value},
            }
        )
        await _keep_alive_loop(websocket)
    except WebSocketDisconnect:
        pass
    finally:
        ws_manager.disconnect(channel, websocket)


@router.websocket("/ws/drivers/{driver_id}")
async def driver_updates_ws(websocket: WebSocket, driver_id: int) -> None:
    """Stream live nearby ride offers and status alerts to an authenticated driver."""
    token = websocket.query_params.get("token")

    async def authorize(db: AsyncSession) -> User | None:
        user = await _load_ws_user(db, token)
        if user is None or user.role != UserRole.DRIVER or user.id != driver_id:
            return None
        return user

    driver = await _run_with_db(websocket, authorize)
    if driver is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    channel = driver_channel(driver_id)
    await ws_manager.connect(channel, websocket)
    try:
        await websocket.send_json(
            {
                "event": "connected",
                "channel": channel,
                "data": {"driver_id": driver_id},
            }
        )
        await _keep_alive_loop(websocket)
    except WebSocketDisconnect:
        pass
    finally:
        ws_manager.disconnect(channel, websocket)
