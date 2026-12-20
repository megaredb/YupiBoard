import base64
import binascii
import json
import logging
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BeforeValidator, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger("yupiboard.config")


def parse_cors(v: Any) -> list[str]:
    if isinstance(v, str) and not v.startswith("["):
        return [i.strip() for i in v.split(",") if i.strip()]
    elif isinstance(v, list):
        return v
    import json

    return json.loads(v) if isinstance(v, str) else []


# Root repository directory path
ROOT_DIR = Path(__file__).resolve().parent.parent.parent.parent
ENV_PATH = ROOT_DIR / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_PATH if ENV_PATH.exists() else ".env",
        env_ignore_empty=True,
        extra="ignore",
    )

    PROJECT_NAME: str = "YupiBoard"
    ENVIRONMENT: str = "development"

    # Database
    POSTGRES_USER: str = "pguser"
    POSTGRES_PASSWORD: str = "changeme123!0"
    POSTGRES_SERVER: str = "127.0.0.1"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "local"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def DATABASE_URL(self) -> str:
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    # Security & Tokens
    SECRET_KEY: str = "super-secret-dev-jwt-key-replace-in-production-min-32-chars-long"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14
    EMAIL_VERIFY_TOKEN_EXPIRE_HOURS: int = 24
    EMAIL_RESET_TOKEN_EXPIRE_HOURS: int = 1
    EMAIL_CHANGE_TOKEN_EXPIRE_HOURS: int = 24
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "strict"
    CURRENT_TERMS_VERSION: str = "1.0"

    # Geocoding (Photon)
    GEOCODER_BASE_URL: str = "https://photon.komoot.io"
    GEOCODER_USER_AGENT: str = "YupiBoard/1.0 (https://yupiboard.com)"
    # The public Photon instance often answers in 2-5 s (bounded searches are the slowest), so
    # a 5 s limit failed a large share of address suggestions.
    GEOCODER_TIMEOUT_SECONDS: float = 10.0
    GEOCODER_CONNECT_TIMEOUT_SECONDS: float = 3.0
    GEOCODER_CACHE_TTL_SECONDS: int = 86400

    # Moderation
    MODERATION_FORBIDDEN_WORDS: list[str] = [
        "casino",
        "gambling",
        "porn",
        "xxx",
        "drugs",
        "scam",
        "fraud",
        "viagra",
        "crypto scam",
        "наркотики",
        "казино",
        "порно",
        "шахрайство",
    ]

    # Realtime SSE
    SSE_HEARTBEAT_SECONDS: int = 20

    # CORS
    CORS_ORIGINS: Annotated[list[str], BeforeValidator(parse_cors)] = [
        "https://yupiboard.localhost",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
    FRONTEND_URL: str = "https://yupiboard.localhost"

    # Stripe (empty secret key disables payments)
    STRIPE_SECRET_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""
    STRIPE_CURRENCY: str = "uah"
    STRIPE_TIMEOUT_SECONDS: float = 10.0
    STRIPE_MAX_NETWORK_RETRIES: int = 2

    PROMOTION_PRICE_PER_DAY: Decimal = Decimal("50.00")
    # How long a Stripe Checkout page stays payable (Stripe allows 30 min .. 24 h).
    PROMOTION_CHECKOUT_TTL_MINUTES: int = 60
    # Pending payments older than this are checked against Stripe by a background task.
    PROMOTION_RECONCILE_AFTER_MINUTES: int = 15

    # Google OAuth
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""

    # Mail (FastAPI-Mail)
    MAIL_USERNAME: str = ""
    MAIL_PASSWORD: str = ""
    MAIL_FROM: str = "noreply@yupiboard.com"
    MAIL_PORT: int = 1025
    MAIL_SERVER: str = "localhost"
    MAIL_STARTTLS: bool = False
    MAIL_SSL_TLS: bool = False
    MAIL_FROM_NAME: str = "YupiBoard Support"

    # Storage & Media
    STORAGE_BACKEND: str = "local"
    MEDIA_DIR: str = "media"
    MEDIA_BASE_URL: str = "https://api.yupiboard.localhost/media"
    S3_ENDPOINT_URL: str | None = None
    S3_BUCKET_NAME: str = "yupiboard-storage"
    S3_ACCESS_KEY: str | None = None
    S3_SECRET_KEY: str | None = None
    S3_PUBLIC_URL_PREFIX: str = "https://storage.yupiboard.com"

    # Redis
    REDIS_URL: str = "redis://127.0.0.1:6379/0"

    # Firebase Cloud Messaging (Android push). Accepts either a file path
    # (relative to the repository root) or inline/base64 JSON via env var;
    # push is off while both are unset or invalid.
    FIREBASE_CREDENTIALS_FILE: str | None = None
    FIREBASE_CREDENTIALS_JSON: str | None = None

    @property
    def firebase_credentials_info(self) -> dict[str, Any] | None:
        raw = (self.FIREBASE_CREDENTIALS_JSON or "").strip()
        if not raw:
            return None
        try:
            payload = (
                raw
                if raw.startswith("{")
                else base64.b64decode(raw, validate=True).decode("utf-8")
            )
            parsed = json.loads(payload)
        except (ValueError, binascii.Error, UnicodeDecodeError) as exc:
            logger.warning("Invalid FIREBASE_CREDENTIALS_JSON value: %s", exc)
            return None
        if not isinstance(parsed, dict):
            logger.warning("FIREBASE_CREDENTIALS_JSON must decode to a JSON object")
            return None
        return parsed

    @property
    def firebase_credentials_path(self) -> Path | None:
        if not self.FIREBASE_CREDENTIALS_FILE:
            return None
        path = Path(self.FIREBASE_CREDENTIALS_FILE)
        path = path if path.is_absolute() else ROOT_DIR / path
        return path if path.is_file() else None

    @property
    def is_push_enabled(self) -> bool:
        return (
            self.firebase_credentials_info is not None
            or self.firebase_credentials_path is not None
        )

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() == "production"


settings = Settings()
