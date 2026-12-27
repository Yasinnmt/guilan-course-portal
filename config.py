"""Application configuration classes for development, testing, and production."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _normalize_database_url(raw_url: str | None) -> str:
    """Resolve relative SQLite URLs against BASE_DIR and normalize postgres URLs."""
    if not raw_url:
        return f"sqlite:///{(BASE_DIR / 'instance' / 'guilan_portal.sqlite').as_posix()}"
    if raw_url.startswith("postgres://"):
        return raw_url.replace("postgres://", "postgresql+psycopg://", 1)
    if raw_url.startswith("postgresql://"):
        return raw_url.replace("postgresql://", "postgresql+psycopg://", 1)
    if raw_url.startswith("sqlite:///") and not raw_url.startswith("sqlite:////"):
        rel_path = raw_url.removeprefix("sqlite:///")
        if not Path(rel_path).is_absolute():
            return f"sqlite:///{(BASE_DIR / rel_path).as_posix()}"
    return raw_url


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


class BaseConfig:
    """Shared base configuration."""

    APP_VERSION: str = "2.1.0"
    SECRET_KEY: str = os.getenv("SECRET_KEY", "dev-only-change-me-in-production")
    SQLALCHEMY_TRACK_MODIFICATIONS: bool = False
    SQLALCHEMY_DATABASE_URI: str = _normalize_database_url(os.getenv("DATABASE_URL"))

    # Academic rules
    MAX_CREDITS_PER_TERM: int = int(os.getenv("MAX_CREDITS_PER_TERM", "20"))
    DEFAULT_LANG: str = os.getenv("DEFAULT_LANG", "fa")

    # Feature flags
    ENABLE_DEMO_ACCOUNTS: bool = _env_bool("ENABLE_DEMO_ACCOUNTS", True)
    TRUST_PROXY_HEADERS: bool = _env_bool("TRUST_PROXY_HEADERS", False)

    # Rate limiting (uses Redis in production when RATELIMIT_STORAGE_URI is set)
    RATELIMIT_ENABLED: bool = _env_bool("RATELIMIT_ENABLED", True)
    RATELIMIT_STORAGE_URI: str = os.getenv("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_HEADERS_ENABLED: bool = True

    # File uploads
    UPLOAD_FOLDER: str = str(BASE_DIR / "instance" / "uploads")
    MAX_CONTENT_LENGTH: int = 10 * 1024 * 1024  # 10 MB
    ALLOWED_EXTENSIONS: frozenset[str] = frozenset({".pdf", ".pptx", ".docx", ".zip"})

    # Session security
    SESSION_COOKIE_HTTPONLY: bool = True
    SESSION_COOKIE_SAMESITE: str = "Lax"
    SESSION_COOKIE_SECURE: bool = False
    REMEMBER_COOKIE_HTTPONLY: bool = True
    REMEMBER_COOKIE_SAMESITE: str = "Lax"

    # Pagination
    COURSES_PER_PAGE: int = 9
    ADMIN_PER_PAGE: int = 12
    AUDIT_PER_PAGE: int = 20


class DevelopmentConfig(BaseConfig):
    """Local development configuration."""

    DEBUG: bool = True
    ENABLE_DEMO_ACCOUNTS: bool = _env_bool("ENABLE_DEMO_ACCOUNTS", True)


class TestingConfig(BaseConfig):
    """Isolated automated testing configuration."""

    TESTING: bool = True
    DEBUG: bool = False
    SQLALCHEMY_DATABASE_URI: str = "sqlite:///:memory:"
    WTF_CSRF_ENABLED: bool = False
    RATELIMIT_ENABLED: bool = False
    ENABLE_DEMO_ACCOUNTS: bool = True
    SECRET_KEY: str = "test-secret-key"


class ProductionConfig(BaseConfig):
    """Hardened production configuration."""

    DEBUG: bool = False
    ENABLE_DEMO_ACCOUNTS: bool = _env_bool("ENABLE_DEMO_ACCOUNTS", False)
    TRUST_PROXY_HEADERS: bool = _env_bool("TRUST_PROXY_HEADERS", True)
    SESSION_COOKIE_SECURE: bool = _env_bool("SESSION_COOKIE_SECURE", True)
    REMEMBER_COOKIE_SECURE: bool = _env_bool("REMEMBER_COOKIE_SECURE", True)


config_by_name: dict[str, type[BaseConfig]] = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
