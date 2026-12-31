"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Environment
    APP_ENV: str = "development"
    APP_NAME: str = "AI-Powered Fake News Detection System"
    API_V1_PREFIX: str = "/api/v1"
    FRONTEND_URL: str = "http://localhost:3000"
    BACKEND_URL: str = "http://localhost:8000"
    CORS_ORIGINS: str = "http://localhost:3000"

    # Database & Cache
    DATABASE_URL: str = "postgresql+asyncpg://fakenews_user:changeme_local_only@localhost:5432/fakenews_db"
    REDIS_URL: str = "redis://localhost:6379/0"

    # Auth & JWT
    JWT_SECRET_KEY: str = "dev-only-insecure-secret-change-in-production-64-bytes-minimum"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    REFRESH_COOKIE_NAME: str = "refresh_token"
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"
    PASSWORD_RESET_EXPIRE_MINUTES: int = 30
    EMAIL_VERIFY_EXPIRE_HOURS: int = 24
    MAX_FAILED_LOGINS: int = 5
    LOGIN_LOCKOUT_MINUTES: int = 15

    # External Evidence APIs
    GOOGLE_FACTCHECK_API_KEY: str = ""
    SEARCH_API_PROVIDER: str = "none"
    SEARCH_API_KEY: str = ""
    ALLOW_MOCK_EVIDENCE: bool = True

    # Email
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "noreply@example.com"

    # ML & Calibration
    MODEL_MODE: str = "baseline"
    CONFIDENCE_UNVERIFIED_THRESHOLD: float = 50.0
    DUPLICATE_CACHE_HOURS: int = 24

    # Security Limits
    MAX_UPLOAD_MB: int = 5
    URL_FETCH_TIMEOUT_SECONDS: int = 10
    URL_FETCH_MAX_BYTES: int = 5 * 1024 * 1024
    URL_FETCH_MAX_REDIRECTS: int = 5
    RATE_LIMIT_ANALYSES_PER_HOUR_GUEST: int = 10
    RATE_LIMIT_ANALYSES_PER_HOUR_USER: int = 60

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_MB * 1024 * 1024


MANDATORY_DISCLAIMER = (
    "AI-generated assessments are not definitive proof of truth or falsehood. "
    "Verify important information using multiple reliable and independent sources."
)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
