"""Application settings loaded from environment variables."""

from functools import lru_cache
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic_settings import BaseSettings, SettingsConfigDict


def normalize_async_db_url(raw_url: str) -> tuple[str, dict[str, object]]:
    """Convert standard Postgres URLs (e.g. Neon) into asyncpg URL + connect_args."""
    url = raw_url.strip()
    if url.startswith("postgres://"):
        url = "postgresql+asyncpg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://") :]

    if not url.startswith("postgresql+asyncpg://"):
        return url, {}

    parts = urlsplit(url)
    query_items = dict(parse_qsl(parts.query, keep_blank_values=True))
    connect_args: dict[str, object] = {}

    sslmode = query_items.pop("sslmode", None)
    query_items.pop("channel_binding", None)
    if sslmode and sslmode.lower() != "disable":
        connect_args["ssl"] = "require"

    clean_url = urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urlencode(query_items), parts.fragment)
    )
    return clean_url, connect_args


class Settings(BaseSettings):
    """Core configuration for RideFlow backend."""

    app_name: str = "RideFlow API"
    environment: str = "development"
    debug: bool = True

    database_url: str = (
        "postgresql+asyncpg://rideflow:rideflow_password@127.0.0.1:5434/rideflow_db"
    )
    redis_url: str = "redis://127.0.0.1:6380/0"

    jwt_secret_key: str = "dev-secret-key-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60
    driver_heartbeat_ttl_seconds: int = 30

    rate_limit_enabled: bool = True
    auth_rate_limit_requests: int = 20
    auth_rate_limit_window_seconds: int = 60
    ride_rate_limit_requests: int = 15
    ride_rate_limit_window_seconds: int = 60

    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def is_production(self) -> bool:
        """Return True when running in production mode."""
        return self.environment.lower() == "production"

    @property
    def cors_origin_list(self) -> list[str]:
        """Split comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def async_database_url(self) -> str:
        """Return an asyncpg-compatible database URL."""
        url, _ = normalize_async_db_url(self.database_url)
        return url

    @property
    def database_connect_args(self) -> dict[str, object]:
        """Return asyncpg SSL connect args parsed from DATABASE_URL."""
        _, connect_args = normalize_async_db_url(self.database_url)
        return connect_args


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
