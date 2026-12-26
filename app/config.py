"""
config.py – Centralised settings loaded from environment variables.

Pydantic-Settings reads from a .env file (or real env vars) and validates
every value at startup, giving fail-fast behaviour before any DB connection.
"""

from functools import lru_cache
from typing import Literal, Self

from pydantic import Field, PostgresDsn, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # ── App ───────────────────────────────────────────────────────────────────
    APP_NAME: str = "Varanbook Matrimonial SaaS"
    APP_ENV: str = Field("development", pattern="^(development|staging|production)$")
    DEBUG: bool = False
    SECRET_KEY: str  # must be set in env; no default for security

    # ── Database ──────────────────────────────────────────────────────────────
    # Needed only when DATA_BACKEND is "postgres".
    # Example: postgresql+asyncpg://user:pass@host/db
    DATABASE_URL: PostgresDsn | None = None
    DATABASE_POOL_SIZE: int = 10
    DATABASE_MAX_OVERFLOW: int = 20

    # ── Zoho Catalyst Data Store ──────────────────────────────────────────────
    # "zoho" keeps every record in Data Store and needs no DATABASE_URL.
    DATA_BACKEND: Literal["postgres", "zoho"] = "postgres"
    ZOHO_CLIENT_ID: str = ""
    ZOHO_CLIENT_SECRET: str = ""
    ZOHO_REFRESH_TOKEN: str = ""
    CATALYST_PROJECT_ID: str = ""
    CATALYST_ENVIRONMENT: Literal["Development", "Production"] = "Development"

    # ── JWT ───────────────────────────────────────────────────────────────────
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30  # restarts on every refresh

    # ── AWS ───────────────────────────────────────────────────────────────────
    AWS_REGION: str = "ap-south-1"
    AWS_ACCESS_KEY_ID: str = ""
    AWS_SECRET_ACCESS_KEY: str = ""
    S3_BUCKET_NAME: str = "varanbook-media"
    S3_PRESIGNED_URL_EXPIRY: int = 3600  # seconds
    SQS_NOTIFICATION_QUEUE_URL: str = ""  # unused; older .env files still name it

    # ── Tenant resolution ─────────────────────────────────────────────────────
    # Header or subdomain strategy; header is simpler for API-first.
    TENANT_ID_HEADER: str = "X-Tenant-ID"

    # ── CORS ──────────────────────────────────────────────────────────────────
    ALLOWED_ORIGINS: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    # ── Logging ───────────────────────────────────────────────────────────────
    LOG_LEVEL: str = "INFO"

    # ── Email / SMTP ──────────────────────────────────────────────────────────
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "noreply@example.com"
    APP_FRONTEND_URL: str = "http://localhost:5173"

    # ── Firebase Phone Auth (OTP verification) ────────────────────────────────
    # Set FIREBASE_OTP_ENABLED=true in production to enforce phone OTP.
    # Alerts on phones need FIREBASE_SERVICE_ACCOUNT_JSON too.
    # FIREBASE_SERVICE_ACCOUNT_JSON: paste the full service account JSON as a
    # single-line string, OR leave empty to use Application Default Credentials.
    FIREBASE_OTP_ENABLED: bool = False
    FIREBASE_SERVICE_ACCOUNT_JSON: str = ""

    # ── Horoscopes ────────────────────────────────────────────────────────────
    PLACE_SEARCH_URL: str = "https://nominatim.openstreetmap.org/search"
    HOROSCOPE_API_URL: str = "https://niyathi.varanbook.in/api/v1/horoscope/pdf"

    # ── Mobile app ────────────────────────────────────────────────────────────
    # Older app versions are asked to update before they can continue.
    APP_MIN_VERSION_ANDROID: str = "1.0.0"
    APP_MIN_VERSION_IOS: str = "1.0.0"
    APP_STORE_URL_ANDROID: str = ""
    APP_STORE_URL_IOS: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
    )

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def validate_db_url(cls, v: str | None) -> str | None:
        """Ensure the async driver prefix is present. Blank means not set."""
        if not v:
            return None
        if "asyncpg" not in v and "postgresql" in v:
            return v.replace("postgresql://", "postgresql+asyncpg://", 1)
        return v

    @model_validator(mode="after")
    def validate_data_backend(self) -> Self:
        if self.DATA_BACKEND == "postgres" and self.DATABASE_URL is None:
            raise ValueError("DATA_BACKEND=postgres also needs DATABASE_URL.")
        if self.DATA_BACKEND == "zoho":
            live = self.CATALYST_ENVIRONMENT == "Production"
            if live != (self.APP_ENV == "production"):
                raise ValueError(
                    "Set both APP_ENV and CATALYST_ENVIRONMENT to production, or"
                    " neither, to keep test and real members apart."
                )
            missing = [
                name
                for name in (
                    "ZOHO_CLIENT_ID",
                    "ZOHO_CLIENT_SECRET",
                    "ZOHO_REFRESH_TOKEN",
                    "CATALYST_PROJECT_ID",
                )
                if not getattr(self, name)
            ]
            if missing:
                raise ValueError(f"DATA_BACKEND=zoho also needs {', '.join(missing)}.")
        return self


@lru_cache  # singleton – created once per worker process
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
