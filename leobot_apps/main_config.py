import asyncio
import logging
import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse

import structlog
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBasic,
    HTTPBasicCredentials,
    HTTPBearer,
)
from redis import Redis


BASE_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BASE_DIR / ".env", override=False)

# --- Logging ---
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").strip().upper()


def setup_logging():
    level = getattr(logging, LOG_LEVEL, None)
    if not isinstance(level, int):
        raise ValueError(
            f"Invalid LOG_LEVEL '{LOG_LEVEL}'. "
            "Use DEBUG, INFO, WARNING, ERROR, or CRITICAL."
        )
    logging.basicConfig(
        format="%(message)s",
        level=level,
    )
    structlog.configure(
        processors=[
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer(),
        ]
    )


def _positive_int(name: str, default: int) -> int:
    raw = os.getenv(name, str(default)).strip()
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer.") from exc
    if value <= 0:
        raise ValueError(f"{name} must be greater than zero.")
    return value


def _nonnegative_int(name: str, default: int) -> int:
    raw = os.getenv(name, str(default)).strip()
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer.") from exc
    if value < 0:
        raise ValueError(f"{name} cannot be negative.")
    return value


def parse_allowed_origins(raw: str | None) -> list[str]:
    origins: list[str] = []
    for item in (raw or "").split(","):
        origin = item.strip().rstrip("/")
        if not origin:
            continue
        parsed = urlparse(origin)
        if (
            origin == "*"
            or parsed.scheme not in {"http", "https"}
            or not parsed.netloc
            or parsed.path
            or parsed.params
            or parsed.query
            or parsed.fragment
            or origin != f"{parsed.scheme}://{parsed.netloc}"
        ):
            raise ValueError(
                "CORS_ALLOWED_ORIGINS must contain complete HTTP(S) origins "
                "without paths, query strings, fragments, or wildcards."
            )
        if origin not in origins:
            origins.append(origin)
    return origins


CORS_ALLOWED_ORIGINS = parse_allowed_origins(
    os.getenv("CORS_ALLOWED_ORIGINS") or os.getenv("ALLOWED_ORIGINS")
)


# --- General ---
VERSION = "1.0.0"
SERVICE_NAME = f"LEO BOT VERSION: {VERSION}"
LEOBOT_DEV_MODE = os.getenv("LEOBOT_DEV_MODE", "false").strip().lower() in {
    "true",
    "1",
    "yes",
}
IS_PRODUCTION = not LEOBOT_DEV_MODE
CDP_TRACKING = os.getenv("CDP_TRACKING") == "true"
HOSTNAME = os.getenv("HOSTNAME", "localhost")
LEO_DATA_ENRICHMENT_KEY = os.getenv("LEO_DATA_ENRICHMENT_KEY")

# --- Rate Limiting ---
RATE_LIMIT_MAX_MESSAGES = _positive_int("RATE_LIMIT_MAX_MESSAGES", 30)
RATE_LIMIT_WINDOW_SECONDS = _positive_int("RATE_LIMIT_WINDOW_SECONDS", 60)
SURVEY_RATE_LIMIT_MAX_REQUESTS = _positive_int(
    "SURVEY_RATE_LIMIT_MAX_REQUESTS", 50
)
SURVEY_RATE_LIMIT_WINDOW_SECONDS = _positive_int(
    "SURVEY_RATE_LIMIT_WINDOW_SECONDS", 60
)
CHAT_MAX_MESSAGE_LENGTH = _positive_int("CHAT_MAX_MESSAGE_LENGTH", 1000)
CHAT_MAX_VISITOR_ID_LENGTH = _positive_int(
    "CHAT_MAX_VISITOR_ID_LENGTH", 255
)
CHAT_HISTORY_RETENTION_DAYS = _positive_int(
    "CHAT_HISTORY_RETENTION_DAYS", 30
)
CHAT_HISTORY_CLEANUP_INTERVAL_HOURS = _positive_int(
    "CHAT_HISTORY_CLEANUP_INTERVAL_HOURS", 24
)
CHAT_HISTORY_RETENTION_TENANT_ID = (
    os.getenv("CHAT_HISTORY_RETENTION_TENANT_ID", "default").strip() or "default"
)

# --- Redis ---
REDIS_HOST = os.getenv("REDIS_USER_SESSION_HOST") or "localhost"
REDIS_PORT = _positive_int("REDIS_USER_SESSION_PORT", 6379)
REDIS_USER_SESSION_DB = _nonnegative_int("REDIS_USER_SESSION_DB", 0)
REDIS_CLIENT = Redis(
    host=REDIS_HOST,
    port=REDIS_PORT,
    db=REDIS_USER_SESSION_DB,
    decode_responses=True,
)

# --- Facebook Integration ---
BASE_URL_FB_MSG = "https://graph.facebook.com/v13.0/me/messages"
FB_PAGE_ACCESS_TOKEN = os.getenv("FB_PAGE_ACCESS_TOKEN")
FB_VERIFY_TOKEN = os.getenv("FB_VERIFY_TOKEN")

# --- Gemini API ---
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# --- Google Identity Services ---
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()
GOOGLE_REDIRECT_URI = os.getenv("GOOGLE_REDIRECT_URI", "").strip() or (
    f"https://{HOSTNAME}/_leoai/auth/google/callback"
)

# --- Zalo OA Token ---
ZALO_OA_ACCESS_TOKEN = os.getenv("ZALO_OA_ACCESS_TOKEN")

# --- File Paths ---
RESOURCES_DIR = BASE_DIR / "resources"
TEMPLATES_DIR = RESOURCES_DIR / "templates"


def _validate_database_url(value: str | None) -> None:
    if not value:
        raise ValueError("PGSQL_DB_URL is required.")
    parsed = urlparse(value.strip().strip('"'))
    if parsed.scheme not in {
        "postgres",
        "postgresql",
        "postgresql+asyncpg",
        "postgresql+psycopg",
    } or not parsed.hostname or not parsed.path.lstrip("/"):
        raise ValueError("PGSQL_DB_URL must be a complete PostgreSQL URL.")
    if parsed.password in {None, "", "password", "postgres", "change-me"}:
        raise ValueError(
            "PGSQL_DB_URL must not use a default or placeholder password."
        )


def _validate_keycloak_url(name: str, value: str) -> None:
    parsed = urlparse(value)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError(f"{name} must be an HTTPS URL without credentials.")


def validate_runtime_config() -> None:
    if IS_PRODUCTION:
        database_url = os.getenv("PGSQL_DB_URL")
        _validate_database_url(database_url)
        parsed_database_url = urlparse(database_url or "")
        app_role = os.getenv("LEOBOT_DB_APP_ROLE", "").strip()
        app_password = os.getenv("LEOBOT_DB_APP_PASSWORD", "")
        if not app_role or not app_password:
            raise ValueError(
                "LEOBOT_DB_APP_ROLE and LEOBOT_DB_APP_PASSWORD are "
                "required in production."
            )
        if (
            parsed_database_url.username != app_role
            or parsed_database_url.password != app_password
        ):
            raise ValueError(
                "PGSQL_DB_URL must use the configured application "
                "database role and password."
            )
        if not CORS_ALLOWED_ORIGINS:
            raise ValueError(
                "CORS_ALLOWED_ORIGINS is required in production."
            )
        if os.getenv("KEYCLOAK_ENABLED", "false").strip().lower() not in {
            "true",
            "1",
            "yes",
        }:
            raise ValueError("Production mode requires KEYCLOAK_ENABLED=true.")
        for name in (
            "KEYCLOAK_URL",
            "KEYCLOAK_REALM",
            "KEYCLOAK_CLIENT_ID",
            "KEYCLOAK_CLIENT_SECRET",
            "KEYCLOAK_CALLBACK_URL",
            "KEYCLOAK_REQUIRED_ACR",
        ):
            if not os.getenv(name, "").strip():
                raise ValueError(f"{name} is required in production.")
        _validate_keycloak_url("KEYCLOAK_URL", os.environ["KEYCLOAK_URL"])
        _validate_keycloak_url(
            "KEYCLOAK_CALLBACK_URL",
            os.environ["KEYCLOAK_CALLBACK_URL"],
        )
        if os.getenv("KEYCLOAK_VERIFY_SSL", "true").strip().lower() in {
            "false", "0", "no",
        }:
            raise ValueError(
                "KEYCLOAK_VERIFY_SSL must remain enabled in production."
            )
        basic_username = os.getenv("LEOBOT_BASIC_AUTH_USERNAME", "").strip()
        basic_password = os.getenv("LEOBOT_BASIC_AUTH_PASSWORD", "")
        if not basic_username or len(basic_password) < 16:
            raise ValueError(
                "LEOBOT_BASIC_AUTH_USERNAME and a 16-character "
                "LEOBOT_BASIC_AUTH_PASSWORD are required in production."
            )
        if (
            not LEO_DATA_ENRICHMENT_KEY
            or LEO_DATA_ENRICHMENT_KEY.casefold()
            in {"change-me", "password", "secret"}
        ):
            raise ValueError(
                "LEO_DATA_ENRICHMENT_KEY is required in production."
            )


@asynccontextmanager
async def leobot_lifespan(app: FastAPI):
    validate_runtime_config()
    logger = logging.getLogger(__name__)
    logger.info("🔄 Initializing LEO BOT and loading configs ...")
    logger.info(f" HOSTNAME: {HOSTNAME}")
    logger.info(f" LEOBOT_DEV_MODE: {LEOBOT_DEV_MODE}")
    from leoai.chat.storage import run_chat_history_retention_loop

    retention_task = asyncio.create_task(
        run_chat_history_retention_loop(
            tenant_id=CHAT_HISTORY_RETENTION_TENANT_ID,
            retention_days=CHAT_HISTORY_RETENTION_DAYS,
            interval_hours=CHAT_HISTORY_CLEANUP_INTERVAL_HOURS,
        )
    )
    try:
        yield
    finally:
        retention_task.cancel()
        try:
            await retention_task
        except asyncio.CancelledError:
            pass
        logger.info("🛑 Shutting down LEO BOT ...")


security = HTTPBasic()
ADMIN_USERNAME = os.getenv("LEOBOT_BASIC_AUTH_USERNAME", "").strip()
ADMIN_PASSWORD = os.getenv("LEOBOT_BASIC_AUTH_PASSWORD", "")


def get_current_user(credentials: HTTPBasicCredentials = Depends(security)):
    if not ADMIN_USERNAME or not ADMIN_PASSWORD:
        raise HTTPException(
            status_code=503,
            detail="HTTP Basic authentication is not configured.",
        )

    is_valid = secrets.compare_digest(
        credentials.username, ADMIN_USERNAME
    ) and secrets.compare_digest(credentials.password, ADMIN_PASSWORD)

    if not is_valid:
        raise HTTPException(
            status_code=401,
            detail="Unauthorized",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username


data_enrichment_bearer = HTTPBearer(auto_error=False)


def require_data_enrichment_key(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        data_enrichment_bearer
    ),
) -> None:
    """Require the configured bearer token for external knowledge ingestion."""
    if not LEO_DATA_ENRICHMENT_KEY:
        raise HTTPException(
            status_code=503,
            detail="Knowledge ingestion token is not configured.",
        )
    if credentials is None or not secrets.compare_digest(
        credentials.credentials, LEO_DATA_ENRICHMENT_KEY
    ):
        raise HTTPException(
            status_code=401,
            detail="Unauthorized",
            headers={"WWW-Authenticate": "Bearer"},
        )
