"""Persistent employee browser session storage."""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

SESSION_COOKIE_NAME = "__Host-employee_session"
SESSION_TOKEN_BYTES = 32


class SessionStoreError(Exception):
    """Raised when the authoritative session store is unavailable."""


class SessionSettings(BaseSettings):
    """Environment-backed settings for employee sessions."""

    model_config = SettingsConfigDict(
        env_prefix="EMPLOYEE_SESSION_",
        extra="ignore",
    )

    database_url: str | None = None
    sqlite_fallback_path: str = "./employee_sessions.sqlite3"
    ttl_minutes: int = Field(default=480, gt=0, le=43200)

    @field_validator("database_url")
    @classmethod
    def require_database_url(cls, value: str | None) -> str | None:
        """Require a runtime-configured SQL store URL or SQLite fallback."""
        if value is None:
            return value
        parsed = urlparse(value)
        if not parsed.scheme:
            raise ValueError("employee session database URL is required")
        if parsed.scheme == "sqlite" and parsed.netloc not in {"", "."}:
            raise ValueError("sqlite database URL must point to a local file")
        return value

    @property
    def resolved_database_url(self) -> str:
        """Return the configured shared store URL or local SQLite fallback."""
        if self.database_url is not None:
            return self.database_url
        return f"sqlite:///{self.sqlite_fallback_path}"


@dataclass(frozen=True)
class CreatedSession:
    """Persisted session returned with its one-time browser token."""

    token: str
    provider_account_id: str
    signed_in_at_utc: datetime


class SessionStore:
    """SQL-backed store for opaque employee session lookup keys."""

    def __init__(self, settings: SessionSettings) -> None:
        self._settings = settings
        self._engine = _create_engine(settings.resolved_database_url)

    async def initialize(self) -> None:
        """Verify the configured session store is reachable."""
        await run_in_threadpool(self._initialize_sync)

    async def create_session(self, provider_account_id: str) -> CreatedSession:
        """Create a durable session after credentials and eligibility pass."""
        return await run_in_threadpool(
            self._create_session_sync,
            provider_account_id,
        )

    def _initialize_sync(self) -> None:
        try:
            with self._engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except SQLAlchemyError as exc:
            raise SessionStoreError("session store unavailable") from exc

    def _create_session_sync(
        self,
        provider_account_id: str,
    ) -> CreatedSession:
        signed_in_at = datetime.now(UTC)
        token = secrets.token_urlsafe(SESSION_TOKEN_BYTES)
        lookup_key = _lookup_key(token)

        try:
            with self._engine.begin() as connection:
                self._delete_expired_or_revoked(connection, signed_in_at)
                connection.execute(
                    text(
                        """
                    INSERT INTO employee_session (
                        token_lookup_key,
                        provider_account_id,
                        signed_in_at_utc,
                        last_qualifying_activity_at_utc,
                        revoked_at_utc,
                        revoked_reason
                    )
                    VALUES (
                        :token_lookup_key,
                        :provider_account_id,
                        :signed_in_at_utc,
                        :last_qualifying_activity_at_utc,
                        NULL,
                        NULL
                    )
                    """,
                    ),
                    {
                        "token_lookup_key": lookup_key,
                        "provider_account_id": provider_account_id,
                        "signed_in_at_utc": _serialize_utc(signed_in_at),
                        "last_qualifying_activity_at_utc": (
                            _serialize_utc(signed_in_at)
                        ),
                    },
                )
        except SQLAlchemyError as exc:
            raise SessionStoreError("session insert unavailable") from exc

        return CreatedSession(
            token=token,
            provider_account_id=provider_account_id,
            signed_in_at_utc=signed_in_at,
        )

    def _delete_expired_or_revoked(
        self,
        connection: Connection,
        now_utc: datetime,
    ) -> None:
        expires_before = now_utc - timedelta(
            minutes=self._settings.ttl_minutes,
        )
        connection.execute(
            text(
                """
            DELETE FROM employee_session
            WHERE revoked_at_utc IS NOT NULL
               OR last_qualifying_activity_at_utc < :expires_before
            """,
            ),
            {"expires_before": _serialize_utc(expires_before)},
        )


def _create_engine(database_url: str) -> Engine:
    normalized_url = _normalize_database_url(database_url)
    if normalized_url.startswith("sqlite"):
        database_path = _sqlite_path(normalized_url)
        database_path.parent.mkdir(parents=True, exist_ok=True)
        return create_engine(
            normalized_url,
            connect_args={"timeout": 5.0},
            future=True,
            pool_pre_ping=True,
        )
    return create_engine(normalized_url, future=True, pool_pre_ping=True)


def _normalize_database_url(database_url: str) -> str:
    if database_url.startswith("postgresql://"):
        return database_url.replace("postgresql://", "postgresql+psycopg://", 1)
    return database_url


def _sqlite_path(database_url: str) -> Path:
    parsed = urlparse(database_url)
    raw_path = parsed.path
    if database_url.startswith("sqlite:///") and not raw_path.startswith("//"):
        raw_path = database_url.removeprefix("sqlite:///")
    path = Path(raw_path)
    if not path.is_absolute():
        path = Path.cwd() / path
    return path


def _lookup_key(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _serialize_utc(value: datetime) -> str:
    return value.astimezone(UTC).isoformat(timespec="microseconds")


@lru_cache
def get_session_settings() -> SessionSettings:
    """Load session settings from backend environment variables."""
    return SessionSettings()


@lru_cache
def get_session_store() -> SessionStore:
    """Return the process-local adapter for shared session persistence."""
    return SessionStore(get_session_settings())
