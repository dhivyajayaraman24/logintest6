"""Server-side adapter for authoritative employee identity checks."""

from collections.abc import Mapping
from enum import StrEnum
from typing import Any
from urllib.parse import quote

import httpx
from pydantic import BaseModel, ConfigDict, Field, field_validator

from api.employee.config import EmployeeIdentitySettings, ProviderAuthScheme


class VerifyOutcome(StrEnum):
    """Stable internal outcomes for credential verification."""

    VERIFIED = "verified"
    REJECTED = "rejected"
    PROVIDER_FAILURE = "provider_failure"


class AccountStatus(StrEnum):
    """Stable internal outcomes for provider account status."""

    ENABLED = "enabled"
    DISABLED = "disabled"
    MISSING = "missing"
    INELIGIBLE = "ineligible"
    UNVERIFIABLE = "unverifiable"
    PROVIDER_FAILURE = "provider_failure"


class VerifyResult(BaseModel):
    """Credential verification result with sanitized provider details."""

    outcome: VerifyOutcome
    account_id: str | None = None


class AccountStatusResult(BaseModel):
    """Authoritative account status result with sanitized provider details."""

    status: AccountStatus
    account_id: str


class _VerifyRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    email: str = Field(min_length=3)
    password: str = Field(min_length=1)

    @field_validator("email")
    @classmethod
    def require_email_shape(cls, value: str) -> str:
        """Reject malformed identifiers before calling the provider."""
        if "@" not in value or value.startswith("@") or value.endswith("@"):
            raise ValueError("email must be a valid email address")
        return value


class EmployeeIdentityProvider:
    """HTTP adapter for configured employee identity provider operations."""

    def __init__(
        self,
        settings: EmployeeIdentitySettings,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._settings = settings
        timeout = httpx.Timeout(settings.timeout_seconds)
        self._client = httpx.AsyncClient(
            base_url=settings.provider_base_url,
            headers=self._auth_headers(),
            timeout=timeout,
            transport=transport,
        )

    async def aclose(self) -> None:
        """Close the underlying provider HTTP client."""
        await self._client.aclose()

    async def verify(self, email: str, password: str) -> VerifyResult:
        """Verify credentials once using the configured provider contract."""
        try:
            payload = _VerifyRequest(email=email, password=password)
            response = await self._client.post(
                self._settings.verify_path,
                json={
                    self._settings.verify_email_field: str(payload.email),
                    self._settings.verify_password_field: (
                        payload.password
                    ),
                    self._settings.verify_tenant_field: (
                        self._settings.tenant_id
                    ),
                    self._settings.verify_store_field: (
                        self._settings.store_id
                    ),
                },
            )
        except (ValueError, httpx.HTTPError):
            return VerifyResult(outcome=VerifyOutcome.PROVIDER_FAILURE)

        if response.status_code in {401, 403}:
            return VerifyResult(outcome=VerifyOutcome.REJECTED)
        if response.status_code >= 500 or response.status_code >= 400:
            return VerifyResult(outcome=VerifyOutcome.PROVIDER_FAILURE)

        try:
            data = response.json()
        except ValueError:
            return VerifyResult(outcome=VerifyOutcome.PROVIDER_FAILURE)

        if _is_rejection(data, self._settings):
            return VerifyResult(outcome=VerifyOutcome.REJECTED)

        account_id = _extract_account_id(
            data,
            self._settings.account_id_fields,
        )
        if account_id is None:
            return VerifyResult(outcome=VerifyOutcome.PROVIDER_FAILURE)
        return VerifyResult(
            outcome=VerifyOutcome.VERIFIED,
            account_id=account_id,
        )

    async def status(self, account_id: str) -> AccountStatusResult:
        """Read fresh authoritative account status from the provider."""
        clean_account_id = account_id.strip()
        if not clean_account_id:
            return AccountStatusResult(
                status=AccountStatus.UNVERIFIABLE,
                account_id=account_id,
            )

        attempts = self._settings.status_retry_count + 1
        for attempt in range(attempts):
            result = await self._read_status_once(clean_account_id)
            if result.status is not AccountStatus.PROVIDER_FAILURE:
                return result
            if attempt == attempts - 1:
                return result

        return AccountStatusResult(
            status=AccountStatus.PROVIDER_FAILURE,
            account_id=clean_account_id,
        )

    async def _read_status_once(
        self,
        account_id: str,
    ) -> AccountStatusResult:
        encoded_account_id = quote(account_id, safe="")
        status_path = self._settings.status_path.format(
            account_id=encoded_account_id,
        )
        try:
            response = await self._client.get(
                status_path,
                params={
                    "tenant_id": self._settings.tenant_id,
                    "store_id": self._settings.store_id,
                },
            )
        except httpx.HTTPError:
            return AccountStatusResult(
                status=AccountStatus.PROVIDER_FAILURE,
                account_id=account_id,
            )

        if response.status_code == 404:
            return AccountStatusResult(
                status=AccountStatus.MISSING,
                account_id=account_id,
            )
        if response.status_code >= 400:
            return AccountStatusResult(
                status=AccountStatus.PROVIDER_FAILURE,
                account_id=account_id,
            )

        try:
            data = response.json()
        except ValueError:
            return AccountStatusResult(
                status=AccountStatus.PROVIDER_FAILURE,
                account_id=account_id,
            )

        return AccountStatusResult(
            status=_coerce_account_status(data, self._settings),
            account_id=account_id,
        )

    def _auth_headers(self) -> dict[str, str]:
        if self._settings.auth_scheme is not (
            ProviderAuthScheme.BEARER_CLIENT_SECRET
        ):
            raise ValueError("unsupported employee identity auth scheme")

        return {
            "Authorization": (
                f"Bearer {self._settings.client_secret.get_secret_value()}"
            ),
            "X-Client-Id": self._settings.client_id,
            "X-Provider-Contract": self._settings.provider_contract_id,
            "X-Deployment-Environment": (
                self._settings.deployment_environment.value
            ),
            "X-Employee-Tenant": self._settings.tenant_id,
            "X-Employee-Store": self._settings.store_id,
        }


def _extract_account_id(
    data: Any,
    account_id_fields: tuple[str, ...],
) -> str | None:
    if not isinstance(data, Mapping):
        return None
    raw_account_id = None
    for field in account_id_fields:
        raw_account_id = data.get(field)
        if raw_account_id is not None:
            break
    if not isinstance(raw_account_id, str):
        return None
    account_id = raw_account_id.strip()
    return account_id or None


def _is_rejection(
    data: Any,
    settings: EmployeeIdentitySettings,
) -> bool:
    if not isinstance(data, Mapping):
        return False
    return (
        data.get(settings.verify_success_field) is False
        or data.get(settings.verify_rejection_field) is True
    )


def _coerce_account_status(
    data: Any,
    settings: EmployeeIdentitySettings,
) -> AccountStatus:
    if not isinstance(data, Mapping):
        return AccountStatus.UNVERIFIABLE

    raw_status = data.get(settings.account_status_field)
    if isinstance(raw_status, str):
        normalized_status = raw_status.strip().lower()
        if normalized_status in {
            AccountStatus.ENABLED.value,
            AccountStatus.DISABLED.value,
            AccountStatus.MISSING.value,
            AccountStatus.INELIGIBLE.value,
            AccountStatus.UNVERIFIABLE.value,
        }:
            return AccountStatus(normalized_status)

    if data.get(settings.account_eligible_field) is False:
        return AccountStatus.INELIGIBLE
    if data.get(settings.account_enabled_field) is True:
        return AccountStatus.ENABLED
    if data.get(settings.account_enabled_field) is False:
        return AccountStatus.DISABLED
    return AccountStatus.UNVERIFIABLE

