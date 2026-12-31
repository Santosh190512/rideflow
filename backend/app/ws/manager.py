"""WebSocket ConnectionManager backed by Redis Pub/Sub for horizontal scaling."""

import asyncio
from datetime import datetime, timezone
import json
from typing import Any

from fastapi import WebSocket
from redis.asyncio import Redis
from redis.exceptions import RedisError

REDIS_ERRORS = (RedisError, ConnectionError, TimeoutError, OSError)
WS_CHANNEL_PREFIX = "ws:"


def ride_channel(ride_id: int) -> str:
    """Return the pub/sub channel name for a specific ride."""
    return f"{WS_CHANNEL_PREFIX}ride:{ride_id}"


def driver_channel(driver_id: int) -> str:
    """Return the pub/sub channel name for a specific driver."""
    return f"{WS_CHANNEL_PREFIX}driver:{driver_id}"


class ConnectionManager:
    """Tracks local WebSocket clients per channel and fans out via Redis Pub/Sub."""

    def __init__(self) -> None:
        self._channels: dict[str, set[WebSocket]] = {}
        self._pubsub_redis: Redis | None = None
        self._pubsub_task: asyncio.Task | None = None
        self._pubsub_active: bool = False

    async def connect(self, channel: str, websocket: WebSocket) -> None:
        """Accept a WebSocket connection and register it under a channel."""
        await websocket.accept()
        self._channels.setdefault(channel, set()).add(websocket)

    def disconnect(self, channel: str, websocket: WebSocket) -> None:
        """Remove a closed WebSocket and prune empty channels."""
        sockets = self._channels.get(channel)
        if not sockets:
            return
        sockets.discard(websocket)
        if not sockets:
            del self._channels[channel]

    def active_connections(self, channel: str) -> int:
        """Return the number of active local sockets subscribed to a channel."""
        return len(self._channels.get(channel, set()))

    async def send_local(self, channel: str, payload: dict[str, Any]) -> None:
        """Send a JSON event to all local sockets in a channel, pruning dead ones."""
        sockets = list(self._channels.get(channel, set()))
        if not sockets:
            return

        message = json.dumps(payload, default=str)
        dead_sockets: list[WebSocket] = []
        for ws in sockets:
            try:
                await ws.send_text(message)
            except Exception:
                dead_sockets.append(ws)

        for ws in dead_sockets:
            self.disconnect(channel, ws)

    async def publish(
        self,
        redis: Redis | None,
        channel: str,
        event: str,
        data: dict[str, Any],
    ) -> dict[str, Any]:
        """Publish an event through Redis Pub/Sub with automatic local fallback."""
        payload: dict[str, Any] = {
            "event": event,
            "channel": channel,
            "data": data,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        if redis is not None:
            try:
                await redis.publish(channel, json.dumps(payload, default=str))
                if self._pubsub_active:
                    return payload
            except REDIS_ERRORS:
                pass

        await self.send_local(channel, payload)
        return payload

    async def start_pubsub(self, redis_url: str) -> bool:
        """Start the background Redis Pub/Sub listener for cross-instance fan-out."""
        if self._pubsub_task is not None and not self._pubsub_task.done():
            return True

        client = Redis.from_url(
            redis_url,
            encoding="utf-8",
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=None,
        )
        try:
            await asyncio.wait_for(client.ping(), timeout=3.0)
        except REDIS_ERRORS:
            await client.aclose()
            self._pubsub_active = False
            return False

        self._pubsub_redis = client
        self._pubsub_active = True
        self._pubsub_task = asyncio.create_task(self._listen_pubsub(client))
        return True

    async def _listen_pubsub(self, client: Redis) -> None:
        """Subscribe to ws:* channels and forward incoming Redis messages locally."""
        pubsub = client.pubsub()
        try:
            await pubsub.psubscribe(f"{WS_CHANNEL_PREFIX}*")
            async for message in pubsub.listen():
                if message.get("type") != "pmessage":
                    continue
                channel = str(message["channel"])
                raw_data = message.get("data")
                if not isinstance(raw_data, str):
                    continue
                try:
                    payload = json.loads(raw_data)
                except json.JSONDecodeError:
                    continue
                await self.send_local(channel, payload)
        except asyncio.CancelledError:
            raise
        except REDIS_ERRORS:
            self._pubsub_active = False
        finally:
            try:
                await pubsub.punsubscribe(f"{WS_CHANNEL_PREFIX}*")
                await pubsub.aclose()
            except Exception:
                pass

    async def stop_pubsub(self) -> None:
        """Cancel the background Redis Pub/Sub listener and close its client."""
        self._pubsub_active = False
        if self._pubsub_task is not None:
            self._pubsub_task.cancel()
            try:
                await self._pubsub_task
            except asyncio.CancelledError:
                pass
            self._pubsub_task = None

        if self._pubsub_redis is not None:
            await self._pubsub_redis.aclose()
            self._pubsub_redis = None


ws_manager = ConnectionManager()
