import os
import re
import secrets
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def sqlalchemy_url(value):
    if value.startswith(("postgresql://", "postgres://")):
        return "postgresql+psycopg://" + value.split("://", 1)[1]
    return value


PRODUCTION = os.getenv("APP_ENV") == "production"
DATABASE_URL = sqlalchemy_url(os.getenv("DATABASE_URL") or "sqlite:///./impacttrace.db")
DIRECT_DATABASE_URL = sqlalchemy_url(os.getenv("DIRECT_DATABASE_URL") or "")
JWT_SECRET = os.getenv("JWT_SECRET_KEY") or ("" if PRODUCTION else secrets.token_urlsafe(48))
PAGES_PROXY_SECRET = os.getenv("PAGES_PROXY_SECRET", "")
REGISTRATION_MODE = os.getenv("REGISTRATION_MODE", "disabled" if PRODUCTION else "open")
if REGISTRATION_MODE not in {"open", "disabled"}:
    raise RuntimeError("REGISTRATION_MODE must be open or disabled.")


EMAIL_VERIFICATION = os.getenv("EMAIL_VERIFICATION", "required")
EMAIL_PROVIDER = os.getenv("EMAIL_PROVIDER", "")
EMAIL_PROVIDER_API_KEY = os.getenv("EMAIL_PROVIDER_API_KEY", "").strip()
EMAIL_SENDER_ADDRESS = os.getenv("EMAIL_SENDER_ADDRESS", "").strip()
EMAIL_SENDER_NAME = os.getenv("EMAIL_SENDER_NAME", "ImpactTrace AI").strip()
OTP_DIGEST_SECRET = os.getenv("OTP_DIGEST_SECRET", "")


def bounded_setting(name, default, low, high):
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError:
        raise RuntimeError(f"{name} must be an integer.") from None
    if not low <= value <= high:
        raise RuntimeError(f"{name} must be between {low} and {high}.")
    return value


OTP_TTL_SECONDS = bounded_setting("OTP_TTL_SECONDS", 300, 60, 300)
OTP_MAX_ATTEMPTS = bounded_setting("OTP_MAX_ATTEMPTS", 5, 1, 5)
OTP_RESEND_SECONDS = bounded_setting("OTP_RESEND_SECONDS", 60, 60, 300)
OTP_MAX_RESENDS = bounded_setting("OTP_MAX_RESENDS", 3, 0, 3)
OTP_DAILY_BUDGET = bounded_setting("OTP_DAILY_BUDGET", 150, 1, 250)
if EMAIL_VERIFICATION not in {"required", "local-off"} or (PRODUCTION and EMAIL_VERIFICATION != "required"):
    raise RuntimeError("Email verification may only be disabled for local development.")


def otp_configured():
    return (EMAIL_PROVIDER == "brevo" and bool(EMAIL_PROVIDER_API_KEY)
            and bool(re.fullmatch(r"[^@\s\x00-\x1f]+@[^@\s\x00-\x1f]+\.[^@\s\x00-\x1f]+", EMAIL_SENDER_ADDRESS))
            and 1 <= len(EMAIL_SENDER_NAME) <= 80 and not any(ord(c) < 32 for c in EMAIL_SENDER_NAME)
            and bool(re.fullmatch(r"[A-Za-z0-9_-]{43,128}", OTP_DIGEST_SECRET))
            and OTP_DIGEST_SECRET not in {JWT_SECRET, PAGES_PROXY_SECRET, EMAIL_PROVIDER_API_KEY})


if PRODUCTION and REGISTRATION_MODE == "open" and not otp_configured():
    raise RuntimeError("Open registration requires a configured verification email provider.")


def production_database(url):
    try:
        parts = urlsplit(url)
        sslmode = parse_qs(parts.query).get("sslmode", [])
        return parts.scheme == "postgresql+psycopg" and bool(parts.hostname) and sslmode in (
            ["require"], ["verify-ca"], ["verify-full"],
        )
    except ValueError:
        return False


if PRODUCTION and (len(JWT_SECRET) < 32 or not production_database(DATABASE_URL)):
    raise RuntimeError("Production requires PostgreSQL with TLS and a JWT secret of at least 32 characters.")
if PRODUCTION and (PAGES_PROXY_SECRET == JWT_SECRET or not re.fullmatch(r"[A-Za-z0-9_-]{43,128}", PAGES_PROXY_SECRET)):
    raise RuntimeError("Production requires a separate, randomly generated Pages proxy secret.")
ORIGINS = tuple(
    item.strip().rstrip("/")
    for item in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if item.strip()
)
def valid_origin(origin):
    try:
        parts = urlsplit(origin)
        return (parts.scheme in ({"https"} if PRODUCTION else {"https", "http"})
                and bool(parts.hostname) and parts.port != 0 and not parts.username and not parts.password
                and not any(char in origin for char in "*?#\\") and not parts.path
                and all(32 < ord(char) < 127 for char in origin))
    except ValueError:
        return False


if not ORIGINS or not all(valid_origin(origin) for origin in ORIGINS):
    raise RuntimeError("Set explicit trusted browser origins.")

MAX_FILES = int(os.getenv("MAX_REPOSITORY_FILES", "300"))
MAX_UPLOAD = int(os.getenv("MAX_UPLOAD_SIZE", str(25 * 1024 * 1024)))
MAX_LOG = int(os.getenv("MAX_LOG_SIZE", str(10 * 1024 * 1024)))
DEMO = os.getenv("ENABLE_DEMO_MODE", "true").lower() == "true"
MAX_DEMO_ACCOUNTS = int(os.getenv("MAX_DEMO_ACCOUNTS", "24" if PRODUCTION else "120"))
if not 1 <= MAX_DEMO_ACCOUNTS <= 120:
    raise RuntimeError("MAX_DEMO_ACCOUNTS must be between 1 and 120.")
AI = os.getenv("ENABLE_AI", "false").lower() == "true"
GEMINI_APPROVED_FILE_HASHES = frozenset(
    value for value in os.getenv("GEMINI_APPROVED_FILE_HASHES", "").lower().split()
    if re.fullmatch(r"[0-9a-f]{64}", value)
)
GEMINI_SEMANTIC_VERIFIED = os.getenv("GEMINI_SEMANTIC_VERIFIED", "false").lower() == "true"
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_ELIGIBLE_DEVELOPERS = os.getenv("GEMINI_ELIGIBLE_DEVELOPERS", "false").lower() == "true"
GEMINI_APPROVED_ACCOUNT_IDS = frozenset(
    value for value in os.getenv("GEMINI_APPROVED_ACCOUNT_IDS", "").lower().split()
    if re.fullmatch(r"[0-9a-f]{32}", value)
)
GEMINI_ALLOWED_COUNTRIES = frozenset(os.getenv("GEMINI_ALLOWED_COUNTRIES", "").upper().split())
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite").strip()
GEMINI_FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.1-flash-lite").strip()
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "").strip()
GITHUB_PUBLIC_READS_ENABLED = os.getenv("GITHUB_PUBLIC_READS_ENABLED", "false").lower() == "true"
