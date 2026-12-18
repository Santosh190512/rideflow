"""Health check endpoint verifying PostgreSQL and Redis connectivity."""

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.database import check_db_health, get_db
from app.common.redis_client import check_redis_health, get_redis

router = APIRouter(prefix="/api/v1/health", tags=["Health"])


@router.get("/")
async def health_check(
    db: AsyncSession = Depends(get_db),
    redis_client: Redis = Depends(get_redis),
) -> JSONResponse:
    """Check connectivity to PostgreSQL and Redis."""
    db_ok = await check_db_health(db)
    redis_ok = await check_redis_health(redis_client)

    is_healthy = db_ok and redis_ok
    payload = {
        "status": "ok" if is_healthy else "degraded",
        "services": {
            "postgres": "up" if db_ok else "down",
            "redis": "up" if redis_ok else "down",
        },
    }
    code = status.HTTP_200_OK if is_healthy else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(status_code=code, content=payload)
