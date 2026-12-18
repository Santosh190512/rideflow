"""FastAPI application factory and router registration for RideFlow."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth.router import router as auth_router
from app.common.config import get_settings
from app.common.health import router as health_router
from app.common.redis_client import close_redis
from app.drivers.router import router as drivers_router
from app.rides.router import router as rides_router

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage startup and shutdown resources."""
    yield
    await close_redis()


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Real-time ride-hailing backend powered by FastAPI, PostgreSQL, and Redis.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(auth_router)
app.include_router(drivers_router)
app.include_router(rides_router)


@app.get("/", tags=["Root"])
async def root() -> dict[str, str]:
    """Return basic service metadata and Swagger UI link."""
    return {
        "service": settings.app_name,
        "docs": "/docs",
        "health": "/api/v1/health/",
    }
