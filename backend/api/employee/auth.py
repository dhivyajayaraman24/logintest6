"""Employee sign-in API for issuing server-owned sessions."""

import logging
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

from api.employee.config import get_employee_identity_settings
from api.employee.identity import (
    AccountStatus,
    EmployeeIdentityProvider,
    VerifyOutcome,
)
from api.employee.sessions import (
    SESSION_COOKIE_NAME,
    SessionStore,
    SessionStoreError,
    get_session_store,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/auth", tags=["employee auth"])

SIGN_IN_INVALID_REQUEST = "SIGN_IN_INVALID_REQUEST"
SIGN_IN_REJECTED = "SIGN_IN_REJECTED"
SIGN_IN_UNAVAILABLE = "SIGN_IN_UNAVAILABLE"


class SignInRequest(BaseModel):
    """Validated sign-in body without secret-normalizing password fields."""

    model_config = ConfigDict(str_strip_whitespace=False)

    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=4096)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        """Trim provider identifiers while preserving submitted passwords."""
        normalized = value.strip()
        if "@" not in normalized:
            raise ValueError("invalid email")
        local_part, _, domain = normalized.partition("@")
        if not local_part or not domain:
            raise ValueError("invalid email")
        return normalized


class SignInSuccess(BaseModel):
    """Successful sign-in response body."""

    next: str


class SignInError(BaseModel):
    """Sanitized sign-in error response body."""

    code: str


async def get_identity_provider() -> AsyncIterator[EmployeeIdentityProvider]:
    """Create a provider adapter scoped to one sign-in attempt."""
    provider = EmployeeIdentityProvider(get_employee_identity_settings())
    try:
        yield provider
    finally:
        await provider.aclose()


IdentityProviderDependency = Annotated[
    EmployeeIdentityProvider,
    Depends(get_identity_provider),
]
SessionStoreDependency = Annotated[SessionStore, Depends(get_session_store)]


@router.post(
    "/sign-in",
    response_model=SignInSuccess,
    status_code=status.HTTP_200_OK,
    summary="Sign in an eligible employee",
    responses={
        status.HTTP_400_BAD_REQUEST: {"model": SignInError},
        status.HTTP_401_UNAUTHORIZED: {"model": SignInError},
        status.HTTP_503_SERVICE_UNAVAILABLE: {"model": SignInError},
    },
)
async def sign_in(
    body: SignInRequest,
    response: Response,
    provider: IdentityProviderDependency,
    session_store: SessionStoreDependency,
) -> SignInSuccess | Response:
    """Exchange verified credentials for an opaque browser session."""
    response.headers["Cache-Control"] = "no-store"

    verify_result = await provider.verify(body.email, body.password)
    if verify_result.outcome is VerifyOutcome.REJECTED:
        logger.info("employee sign-in rejected", extra={"category": "auth"})
        return _json_error(status.HTTP_401_UNAUTHORIZED, SIGN_IN_REJECTED)
    if verify_result.outcome is not VerifyOutcome.VERIFIED:
        logger.warning(
            "employee sign-in unavailable",
            extra={"category": "identity_provider"},
        )
        return _json_error(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            SIGN_IN_UNAVAILABLE,
        )

    account_id = verify_result.account_id
    if account_id is None:
        logger.warning(
            "employee sign-in unavailable",
            extra={"category": "identity_provider"},
        )
        return _json_error(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            SIGN_IN_UNAVAILABLE,
        )

    account_status = await provider.status(account_id)
    if account_status.status is AccountStatus.PROVIDER_FAILURE:
        logger.warning(
            "employee sign-in unavailable",
            extra={"category": "identity_provider"},
        )
        return _json_error(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            SIGN_IN_UNAVAILABLE,
        )
    if account_status.status is not AccountStatus.ENABLED:
        logger.info("employee sign-in rejected", extra={"category": "auth"})
        return _json_error(status.HTTP_401_UNAUTHORIZED, SIGN_IN_REJECTED)

    try:
        created_session = await session_store.create_session(
            account_status.account_id,
        )
    except SessionStoreError:
        logger.warning(
            "employee sign-in unavailable",
            extra={"category": "session_store"},
        )
        return _json_error(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            SIGN_IN_UNAVAILABLE,
        )

    response.set_cookie(
        SESSION_COOKIE_NAME,
        created_session.token,
        httponly=True,
        secure=True,
        samesite="lax",
        path="/",
    )
    logger.info("employee sign-in succeeded", extra={"category": "auth"})
    return SignInSuccess(next="/employee")


def _json_error(status_code: int, code: str) -> Response:
    return Response(
        content=f'{{"code":"{code}"}}',
        media_type="application/json",
        status_code=status_code,
        headers={"Cache-Control": "no-store"},
    )
