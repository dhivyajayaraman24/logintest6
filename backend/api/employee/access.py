"""Reusable authorization guard for private employee requests."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Annotated

from fastapi import Depends, Request, status

from api.employee.auth import (
    IdentityProviderDependency,
    SessionStoreDependency,
)
from api.employee.identity import (
    AccountStatus,
    AccountStatusResult,
    EmployeeIdentityProvider,
)
from api.employee.sessions import (
    SESSION_COOKIE_NAME,
    SessionStoreError,
    StoredSession,
)

INACTIVITY_LIMIT = timedelta(minutes=30)
ABSOLUTE_LIMIT = timedelta(hours=8)

AUTH_REQUIRED = "AUTH_REQUIRED"
SESSION_EXPIRED = "SESSION_EXPIRED"
ACCESS_UNAVAILABLE = "ACCESS_UNAVAILABLE"
EmployeeClock = Callable[[], datetime]


class DenialReason(StrEnum):
    """Internal categories for private access denial responses."""

    AUTH_REQUIRED = AUTH_REQUIRED
    SESSION_EXPIRED = SESSION_EXPIRED
    ACCESS_UNAVAILABLE = ACCESS_UNAVAILABLE


class EmployeeAccessDenied(Exception):
    """Raised when a private request must not receive private content."""

    def __init__(
        self,
        reason: DenialReason,
        status_code: int,
    ) -> None:
        self.reason = reason
        self.status_code = status_code
        super().__init__(reason.value)


@dataclass(frozen=True)
class AuthorizedEmployee:
    """Employee identity authorized for one private request."""

    provider_account_id: str
    display_name: str


def get_employee_clock() -> EmployeeClock:
    """Return the UTC clock used during employee request authorization."""
    return _utc_now


def _utc_now() -> datetime:
    return datetime.now(UTC)


async def authorize_employee_request(
    request: Request,
    session_store: SessionStoreDependency,
    provider: IdentityProviderDependency,
    clock: Annotated[EmployeeClock, Depends(get_employee_clock)],
) -> AuthorizedEmployee:
    """Authorize a private request and record qualifying activity."""
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token is None:
        raise _auth_required()

    try:
        session = await session_store.get_session(token)
    except SessionStoreError as exc:
        raise _access_unavailable() from exc
    if session is None:
        raise _auth_required()

    now_utc = clock()
    _raise_if_expired(session, now_utc)

    account_status = await _read_account_status(
        provider,
        session.provider_account_id,
    )
    if account_status.status in {
        AccountStatus.PROVIDER_FAILURE,
        AccountStatus.UNVERIFIABLE,
    }:
        raise _access_unavailable()
    if account_status.status is not AccountStatus.ENABLED:
        raise _auth_required()

    recorded_at = clock()
    try:
        was_recorded = await session_store.record_qualifying_activity(
            token,
            session,
            recorded_at,
        )
    except SessionStoreError as exc:
        raise _access_unavailable() from exc
    if not was_recorded:
        _raise_if_expired(session, recorded_at)
        raise _auth_required()

    return AuthorizedEmployee(
        provider_account_id=session.provider_account_id,
        display_name=_display_name(session.provider_account_id),
    )


EmployeeAccessDependency = Annotated[
    AuthorizedEmployee,
    Depends(authorize_employee_request),
]


def _raise_if_expired(
    session: StoredSession,
    now_utc: datetime,
) -> None:
    inactive_deadline = (
        session.last_qualifying_activity_at_utc + INACTIVITY_LIMIT
    )
    absolute_deadline = session.signed_in_at_utc + ABSOLUTE_LIMIT
    if now_utc >= inactive_deadline or now_utc >= absolute_deadline:
        raise EmployeeAccessDenied(
            DenialReason.SESSION_EXPIRED,
            status.HTTP_401_UNAUTHORIZED,
        )


def _auth_required() -> EmployeeAccessDenied:
    return EmployeeAccessDenied(
        DenialReason.AUTH_REQUIRED,
        status.HTTP_401_UNAUTHORIZED,
    )


def _access_unavailable() -> EmployeeAccessDenied:
    return EmployeeAccessDenied(
        DenialReason.ACCESS_UNAVAILABLE,
        status.HTTP_503_SERVICE_UNAVAILABLE,
    )


def _display_name(provider_account_id: str) -> str:
    clean_account_id = provider_account_id.strip()
    if not clean_account_id:
        return "Employee"
    return clean_account_id


async def _read_account_status(
    provider: EmployeeIdentityProvider,
    account_id: str,
) -> AccountStatusResult:
    return await _status_from_provider(provider, account_id)


async def _status_from_provider(
    provider: EmployeeIdentityProvider,
    account_id: str,
) -> AccountStatusResult:
    return await provider.status(account_id)
