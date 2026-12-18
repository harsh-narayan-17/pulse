from functools import lru_cache
from typing import Annotated, Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

INSECURE_DEV_SECRET = "dev-only-insecure-jwt-secret-change-me-0000"  # noqa: S105


class Settings(BaseSettings):
    """Application settings, read from environment variables (and `.env` in development)."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: Literal["development", "test", "production"] = "development"
    database_url: str = "postgresql+psycopg://pulse:pulse@localhost:5433/pulse"
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:3000"]
    log_level: str = "INFO"
    # "json" emits one JSON object per line (for hosted log viewers); "console" is human-readable.
    log_format: Literal["json", "console"] = "console"

    # --- Auth -------------------------------------------------------------------------
    jwt_secret: str = INSECURE_DEV_SECRET
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 30
    # A rotated refresh token may be presented again within this window (e.g. two tabs
    # refreshing at once) without being treated as token theft.
    refresh_reuse_grace_seconds: int = 30
    email_verification_ttl_hours: int = 48
    password_reset_ttl_minutes: int = 60
    # A reset request always takes at least this long, so the time a real email send
    # takes can't reveal whether an account exists.
    password_reset_min_seconds: float = 2.5
    # Secure cookies require HTTPS; defaults to on in production only.
    cookie_secure: bool | None = None

    # --- Web app & email --------------------------------------------------------------
    # Public URL of the Next.js app; used to build links in emails.
    web_app_url: str = "http://localhost:3000"
    # "console" logs emails (development); "memory" keeps them for tests; "smtp" sends
    # them (production, e.g. Gmail with an app password).
    email_backend: Literal["console", "memory", "smtp"] = "console"
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587  # STARTTLS
    smtp_username: str = ""
    smtp_password: str = ""
    email_from: str = ""  # defaults to smtp_username
    email_from_name: str = "Pulse"
    smtp_timeout_seconds: float = 10

    # --- Rate limiting ----------------------------------------------------------------
    rate_limit_enabled: bool = True
    # Number of trusted reverse proxies in front of the API that append to
    # X-Forwarded-For. 0 = use the TCP peer address.
    forwarded_hops: int = 0
    # Shared secret the web app's proxy adds to every API request (X-Pulse-Proxy). When
    # set, /api/ requests without it are refused and the client address comes from the
    # proxy's X-Pulse-Client-IP. Required in production, where the API's own URL is
    # public: it stops callers bypassing the web app and spoofing their address.
    proxy_secret: str = ""

    # --- Monitoring -------------------------------------------------------------------
    sentry_dsn: str = ""
    # Short git SHA of the deployed build, for error grouping.
    release: str = ""

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, value: str) -> str:
        """Accept a provider's plain URL (Neon gives `postgresql://...`)."""
        for prefix in ("postgresql://", "postgres://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value.removeprefix(prefix)
        return value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @model_validator(mode="after")
    def check_production_secrets(self) -> "Settings":
        if self.environment == "production" and (
            self.jwt_secret == INSECURE_DEV_SECRET or len(self.jwt_secret) < 32
        ):
            raise ValueError("JWT_SECRET must be set to a random value of 32+ characters")
        if self.environment == "production":
            # Credentialed CORS must name exact HTTPS origins.
            bad = [o for o in self.cors_origins if o == "*" or not o.startswith("https://")]
            if bad:
                raise ValueError(f"CORS_ORIGINS must be explicit https:// origins, not {bad}")
            if self.cookie_secure is False:
                raise ValueError("COOKIE_SECURE can't be disabled in production")
            if len(self.proxy_secret) < 32:
                raise ValueError("PROXY_SECRET must be set to a random value of 32+ characters")
            # Console email would write password-reset links into the logs.
            if self.email_backend != "smtp":
                raise ValueError("EMAIL_BACKEND must be smtp in production")
            if not (self.smtp_username and self.smtp_password):
                raise ValueError("SMTP_USERNAME and SMTP_PASSWORD are required in production")
        return self

    @property
    def secure_cookies(self) -> bool:
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
