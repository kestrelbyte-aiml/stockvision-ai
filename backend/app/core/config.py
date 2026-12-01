"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import Annotated, List

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for the STOCKVISION AI backend."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "STOCKVISION AI"
    app_version: str = "1.0.0"
    app_env: str = "development"
    log_level: str = "INFO"

    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    cors_origins: Annotated[List[str], NoDecode] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    database_url: str = "sqlite+aiosqlite:///./stockvision_dev.db"

    jwt_secret_key: str = "dev-only-change-before-production-stockvision"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 120
    encryption_key: str = ""

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Convert standard postgres:// or postgresql:// URIs to asyncpg dialect."""
        url = value.strip()
        if url.startswith("postgres://"):
            return "postgresql+asyncpg://" + url[len("postgres://") :]
        if url.startswith("postgresql://"):
            return "postgresql+asyncpg://" + url[len("postgresql://") :]
        return url

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | List[str]) -> List[str]:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    def validate_production_readiness(self) -> None:
        """Fail fast if insecure default secrets are left active in production."""
        if self.app_env.lower() == "production":
            if "dev-only" in self.jwt_secret_key or len(self.jwt_secret_key) < 32:
                raise RuntimeError(
                    "Production startup blocked: configure a strong JWT_SECRET_KEY (32+ chars)."
                )
            if not self.encryption_key.strip():
                raise RuntimeError(
                    "Production startup blocked: configure ENCRYPTION_KEY for broker vault."
                )

    @property
    def database_backend(self) -> str:
        """Return a safe, credential-free database dialect label."""
        if self.database_url.startswith("postgresql"):
            return "postgresql"
        if self.database_url.startswith("sqlite"):
            return "sqlite"
        return "other"


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
