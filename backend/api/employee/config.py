"""Environment-backed configuration for employee identity providers."""

from enum import StrEnum
from functools import lru_cache

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class DeploymentEnvironment(StrEnum):
    """Supported deployment environments for identity resources."""

    LOCAL = "local"
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"


class ProviderAuthScheme(StrEnum):
    """Confirmed server authentication schemes for provider access."""

    BEARER_CLIENT_SECRET = "bearer_client_secret"  # nosec B105


class EmployeeIdentitySettings(BaseSettings):
    """Configuration for server-side provider identity access."""

    model_config = SettingsConfigDict(
        env_prefix="EMPLOYEE_IDENTITY_",
        extra="ignore",
    )

    provider_base_url: str = Field(min_length=1)
    provider_contract_id: str = Field(min_length=1)
    auth_scheme: ProviderAuthScheme
    client_id: str = Field(min_length=1)
    client_secret: SecretStr = Field(min_length=1)
    tenant_id: str = Field(min_length=1)
    store_id: str = Field(min_length=1)
    deployment_environment: DeploymentEnvironment
    verify_path: str = Field(min_length=1)
    status_path: str = Field(min_length=1)
    verify_email_field: str = Field(min_length=1)
    verify_password_field: str = Field(min_length=1)
    verify_tenant_field: str = Field(min_length=1)
    verify_store_field: str = Field(min_length=1)
    verify_success_field: str = Field(min_length=1)
    verify_rejection_field: str = Field(min_length=1)
    account_status_field: str = Field(min_length=1)
    account_eligible_field: str = Field(min_length=1)
    account_enabled_field: str = Field(min_length=1)
    account_id_fields: tuple[str, ...]
    timeout_seconds: float = Field(default=3.0, gt=0.0, le=10.0)
    status_retry_count: int = Field(default=0, ge=0, le=2)

    @field_validator("provider_base_url")
    @classmethod
    def require_https_provider_url(cls, value: str) -> str:
        """Reject provider URLs that cannot protect credentials in transit."""
        normalized = value.rstrip("/")
        if not normalized.startswith("https://"):
            raise ValueError("employee identity provider URL must use HTTPS")
        return normalized

    @field_validator("verify_path", "status_path")
    @classmethod
    def require_relative_provider_path(cls, value: str) -> str:
        """Keep provider operation paths scoped to the configured origin."""
        if not value.startswith("/"):
            raise ValueError(
                "employee identity provider paths must start with /",
            )
        if "://" in value:
            raise ValueError(
                "employee identity provider paths must be relative",
            )
        return value

    @field_validator("account_id_fields")
    @classmethod
    def require_account_id_fields(
        cls,
        value: tuple[str, ...],
    ) -> tuple[str, ...]:
        """Require configured response fields for stable account IDs."""
        cleaned = tuple(field.strip() for field in value if field.strip())
        if not cleaned:
            raise ValueError("account ID response fields must be configured")
        return cleaned


@lru_cache
def get_employee_identity_settings() -> EmployeeIdentitySettings:
    """Load employee identity settings from backend environment variables."""
    return EmployeeIdentitySettings()

