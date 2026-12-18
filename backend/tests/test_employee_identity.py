"""Tests for the employee identity provider adapter."""

import asyncio
import unittest
from collections.abc import Awaitable, Callable

import httpx

from api.employee.config import (
    DeploymentEnvironment,
    EmployeeIdentitySettings,
    ProviderAuthScheme,
)
from api.employee.identity import (
    AccountStatus,
    EmployeeIdentityProvider,
    VerifyOutcome,
)

Handler = Callable[[httpx.Request], httpx.Response | Awaitable[httpx.Response]]


def _client_secret() -> str:
    return "secret-token"  # nosec B105


def _password_field_name() -> str:
    return "password"  # nosec B105


def _settings() -> EmployeeIdentitySettings:
    return EmployeeIdentitySettings(
        provider_base_url="https://identity.example.test",
        provider_contract_id="test-contract-v1",
        auth_scheme=ProviderAuthScheme.BEARER_CLIENT_SECRET,
        client_id="employee-client",
        client_secret=_client_secret(),
        tenant_id="tenant-test",
        store_id="store-test",
        deployment_environment=DeploymentEnvironment.TEST,
        verify_path="/v1/identity/verify",
        status_path="/v1/identity/accounts/{account_id}/status",
        verify_email_field="email",
        verify_password_field=_password_field_name(),
        verify_tenant_field="tenant_id",
        verify_store_field="store_id",
        verify_success_field="verified",
        verify_rejection_field="rejected",
        account_status_field="status",
        account_eligible_field="eligible",
        account_enabled_field="enabled",
        account_id_fields=("account_id", "id"),
        timeout_seconds=1.0,
    )


async def _with_provider(
    handler: Handler,
    action: Callable[[EmployeeIdentityProvider], Awaitable[object]],
) -> object:
    transport = httpx.MockTransport(handler)
    provider = EmployeeIdentityProvider(_settings(), transport=transport)
    try:
        return await action(provider)
    finally:
        await provider.aclose()


class EmployeeIdentityProviderTests(unittest.TestCase):
    """Unit tests for employee identity provider outcomes."""

    def test_enabled_account_verifies_and_reads_enabled(self) -> None:
        """feature_id: 787817658df044e196dbe033cd0390dd
        task_id: TASK-001
        acceptance_criterion_id: AC-001
        Verifies a provider-verified account returns a stable ID and enabled.
        """

        def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(
                request.headers["authorization"],
                f"Bearer {_client_secret()}",
            )
            self.assertEqual(
                request.headers["x-provider-contract"],
                "test-contract-v1",
            )
            if request.method == "POST":
                return httpx.Response(
                    200,
                    json={"verified": True, "account_id": "acct-123"},
                )
            return httpx.Response(
                200,
                json={"account_id": "acct-123", "status": "enabled"},
            )

        async def action(
            provider: EmployeeIdentityProvider,
        ) -> tuple[object, object]:
            verify_result = await provider.verify(
                "enabled.employee@example.test",
                "correct-password",
            )
            status_result = await provider.status("acct-123")
            return verify_result, status_result

        verify_result, status_result = asyncio.run(
            _with_provider(handler, action),
        )

        self.assertIs(verify_result.outcome, VerifyOutcome.VERIFIED)
        self.assertEqual(verify_result.account_id, "acct-123")
        self.assertIs(status_result.status, AccountStatus.ENABLED)
        self.assertEqual(status_result.account_id, "acct-123")

    def test_wrong_password_is_a_rejection(self) -> None:
        """feature_id: 787817658df044e196dbe033cd0390dd
        task_id: TASK-001
        acceptance_criterion_id: AC-001
        Verifies provider credential rejection is distinct from failure.
        """

        def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.method, "POST")
            return httpx.Response(401, json={"error": "invalid_credentials"})

        async def action(provider: EmployeeIdentityProvider) -> object:
            return await provider.verify(
                "enabled.employee@example.test",
                "wrong-password",
            )

        result = asyncio.run(_with_provider(handler, action))

        self.assertIs(result.outcome, VerifyOutcome.REJECTED)
        self.assertIsNone(result.account_id)

    def test_provider_failure_is_distinct_from_rejection(self) -> None:
        """feature_id: 787817658df044e196dbe033cd0390dd
        task_id: TASK-001
        acceptance_criterion_id: AC-001
        Verifies provider dependency failure has a distinct outcome.
        """

        def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.method, "POST")
            return httpx.Response(503, json={"error": "unavailable"})

        async def action(provider: EmployeeIdentityProvider) -> object:
            return await provider.verify(
                "enabled.employee@example.test",
                "correct-password",
            )

        result = asyncio.run(_with_provider(handler, action))

        self.assertIs(result.outcome, VerifyOutcome.PROVIDER_FAILURE)
        self.assertIsNone(result.account_id)

