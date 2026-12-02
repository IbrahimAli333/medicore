from __future__ import annotations

import re
from functools import lru_cache
from ipaddress import ip_address
from typing import Literal, Optional
from urllib.parse import urlsplit

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


LOCAL_CORS_ORIGINS = (
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:3001",
    "http://127.0.0.1:3001",
    "http://localhost:3100",
    "http://127.0.0.1:3100",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)
LOCAL_ALLOWED_HOSTS = ("localhost", "127.0.0.1", "0.0.0.0", "::1", "testserver", "api")
LOCAL_ENVIRONMENTS = {"local", "development", "test"}
PRODUCTION_ENVIRONMENTS = {"production", "prod"}
HOST_LABEL_PATTERN = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
REQUEST_MAX_BODY_BYTES_DEFAULT = 1_048_576
FORM_MAX_BODY_BYTES_DEFAULT = 65_536


def _normalize_allowed_host(host: str) -> str:
    candidate = host.strip().lower()
    if not candidate:
        raise ValueError("BACKEND_ALLOWED_HOSTS entries cannot be empty")
    if "*" in candidate:
        raise ValueError("BACKEND_ALLOWED_HOSTS cannot contain wildcard hosts")
    if "://" in candidate or any(character in candidate for character in "/?#@"):
        raise ValueError("BACKEND_ALLOWED_HOSTS entries must be hostnames or IP literals without scheme or path")

    if candidate.startswith("[") or candidate.endswith("]"):
        if not (candidate.startswith("[") and candidate.endswith("]")):
            raise ValueError("BACKEND_ALLOWED_HOSTS IPv6 literals must use matching brackets")
        candidate = candidate[1:-1]

    candidate = candidate.rstrip(".")
    try:
        return ip_address(candidate).compressed
    except ValueError:
        pass

    if ":" in candidate:
        raise ValueError("BACKEND_ALLOWED_HOSTS entries must not include ports")
    if len(candidate) > 253:
        raise ValueError("BACKEND_ALLOWED_HOSTS entries are too long")
    labels = candidate.split(".")
    if any(not HOST_LABEL_PATTERN.fullmatch(label) for label in labels):
        raise ValueError("BACKEND_ALLOWED_HOSTS entries must be valid hostnames or IP literals")
    return candidate


class Settings(BaseSettings):
    PROJECT_NAME: str = "Hospital Management System"
    ENVIRONMENT: str = "local"
    API_V1_STR: str = "/api/v1"

    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/hospital_system"

    SECRET_KEY: str = "change-me"
    FIELD_ENCRYPTION_KEY: Optional[str] = None
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    SESSION_COOKIE_NAME: str = "hms_session"
    SESSION_COOKIE_PATH: str = "/"
    SESSION_COOKIE_DOMAIN: Optional[str] = None
    SESSION_COOKIE_SECURE: bool = False
    SESSION_COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"
    CSRF_COOKIE_NAME: str = "hms_csrf"
    CSRF_HEADER_NAME: str = "X-CSRF-Token"
    BOOTSTRAP_ADMIN_SETUP_TOKEN: Optional[str] = None
    BOOTSTRAP_ADMIN_SETUP_TOKEN_HEADER: str = "X-Setup-Token"
    AUTH_LOGIN_RATE_LIMIT_ATTEMPTS: int = 5
    AUTH_LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = 300
    AUTH_LOGIN_RATE_LIMIT_BACKEND: Literal["auto", "memory", "database"] = "auto"

    BACKEND_CORS_ORIGINS: str = ""
    BACKEND_ALLOWED_HOSTS: str = ""
    REQUEST_MAX_BODY_BYTES: int = Field(default=REQUEST_MAX_BODY_BYTES_DEFAULT, ge=1)
    FORM_MAX_BODY_BYTES: int = Field(default=FORM_MAX_BODY_BYTES_DEFAULT, ge=1)
    API_DOCS_ENABLED: Optional[bool] = None
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    # Failed sign-in records hold IP addresses and user agents (personal data);
    # rows older than this are deleted automatically.
    LOGIN_FAILURE_RETENTION_DAYS: int = Field(default=90, ge=1, le=3650)
    SECURITY_HEADERS_HSTS_ENABLED: Optional[bool] = None


    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() in PRODUCTION_ENVIRONMENTS

    @property
    def api_docs_enabled(self) -> bool:
        if self.API_DOCS_ENABLED is not None:
            return self.API_DOCS_ENABLED
        return not self.is_production

    @property
    def hsts_enabled(self) -> bool:
        if self.SECURITY_HEADERS_HSTS_ENABLED is not None:
            return self.SECURITY_HEADERS_HSTS_ENABLED
        return self.is_production

    @property
    def cors_origins(self) -> list[str]:
        configured_origins = [origin.strip() for origin in self.BACKEND_CORS_ORIGINS.split(",") if origin.strip()]
        if configured_origins:
            return configured_origins
        if self.ENVIRONMENT.lower() in LOCAL_ENVIRONMENTS:
            return list(LOCAL_CORS_ORIGINS)
        return []

    @property
    def allowed_hosts(self) -> list[str]:
        configured_hosts = [host.strip() for host in self.BACKEND_ALLOWED_HOSTS.split(",") if host.strip()]
        if configured_hosts:
            return [_normalize_allowed_host(host) for host in configured_hosts]
        if self.ENVIRONMENT.lower() in LOCAL_ENVIRONMENTS:
            return list(LOCAL_ALLOWED_HOSTS)
        return []

    @model_validator(mode="after")
    def validate_security_settings(self) -> "Settings":
        configured_origins = [origin.strip() for origin in self.BACKEND_CORS_ORIGINS.split(",") if origin.strip()]
        for origin in configured_origins:
            if "*" in origin:
                raise ValueError("BACKEND_CORS_ORIGINS cannot contain wildcard origins when credentials are enabled")

            parsed = urlsplit(origin)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValueError("BACKEND_CORS_ORIGINS entries must be absolute http(s) origins")
            if parsed.path or parsed.query or parsed.fragment or parsed.username or parsed.password:
                raise ValueError("BACKEND_CORS_ORIGINS entries must not include paths, credentials, query, or fragment")
            if self.is_production and parsed.scheme != "https":
                raise ValueError("BACKEND_CORS_ORIGINS entries must use https in production")

        configured_hosts = [host.strip() for host in self.BACKEND_ALLOWED_HOSTS.split(",") if host.strip()]
        if self.is_production and not configured_hosts:
            raise ValueError("BACKEND_ALLOWED_HOSTS must be set explicitly in production")
        for host in configured_hosts:
            _normalize_allowed_host(host)

        if self.FORM_MAX_BODY_BYTES > self.REQUEST_MAX_BODY_BYTES:
            raise ValueError("FORM_MAX_BODY_BYTES must be less than or equal to REQUEST_MAX_BODY_BYTES")
        if self.is_production and self.SECRET_KEY in {"change-me", "change-this-secret-before-production"}:
            raise ValueError("SECRET_KEY must be changed in production")
        if self.FIELD_ENCRYPTION_KEY:
            from app.core.field_crypto import (
                FIELD_ENCRYPTION_KEY_PLACEHOLDERS,
                validate_field_encryption_key,
            )

            if self.FIELD_ENCRYPTION_KEY in FIELD_ENCRYPTION_KEY_PLACEHOLDERS:
                if self.is_production:
                    raise ValueError("FIELD_ENCRYPTION_KEY must be changed in production")
                # Non-production placeholder: fall back to the derived dev key.
                self.FIELD_ENCRYPTION_KEY = None
            else:
                validate_field_encryption_key(self.FIELD_ENCRYPTION_KEY)
        elif self.is_production:
            raise ValueError("FIELD_ENCRYPTION_KEY must be set in production")
        if self.is_production and not self.SESSION_COOKIE_SECURE:
            raise ValueError("SESSION_COOKIE_SECURE must be true in production")
        if self.is_production and self.AUTH_LOGIN_RATE_LIMIT_BACKEND == "memory":
            raise ValueError("AUTH_LOGIN_RATE_LIMIT_BACKEND=memory is not safe in production")
        if self.SESSION_COOKIE_SAMESITE == "none" and not self.SESSION_COOKIE_SECURE:
            raise ValueError("SESSION_COOKIE_SECURE must be true when SESSION_COOKIE_SAMESITE=none")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
