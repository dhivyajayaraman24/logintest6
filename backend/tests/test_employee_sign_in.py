"""Tests for employee sign-in and session issuance."""

import unittest
from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi.testclient import TestClient

from api.employee.auth import get_identity_provider
from api.employee.identity import (
    AccountStatus,
    AccountStatusResult,
    VerifyOutcome,
    VerifyResult,
)
from api.employee.sessions import CreatedSession, get_session_store
from api.main import app


@dataclass
class _CredentialRecord:
    account_id: str
    password: str
    status: AccountStatus


def _session_cookie_value() -> str:
    return "opaque-session-token"  # nosec B105


def _valid_password() -> str:
    return "correct-password"  # nosec B105


def _invalid_password() -> str:
    return "wrong-password"  # nosec B105


class _FakeIdentityProvider:
    def __init__(self, records: dict[str, _CredentialRecord]) -> None:
        self._records = records

    async def verify(self, email: str, password: str) -> VerifyResult:
        record = self._records.get(email)
        if record is None or record.password != password:
            return VerifyResult(outcome=VerifyOutcome.REJECTED)
        return VerifyResult(
            outcome=VerifyOutcome.VERIFIED,
            account_id=record.account_id,
        )

    async def status(self, account_id: str) -> AccountStatusResult:
        for record in self._records.values():
            if record.account_id == account_id:
                return AccountStatusResult(
                    account_id=account_id,
                    status=record.status,
                )
        return AccountStatusResult(
            account_id=account_id,
            status=AccountStatus.MISSING,
        )


class _FakeSessionStore:
    def __init__(self) -> None:
        self.created_for: list[str] = []

    async def create_session(
        self,
        provider_account_id: str,
    ) -> CreatedSession:
        self.created_for.append(provider_account_id)
        return CreatedSession(
            token=_session_cookie_value(),
            provider_account_id=provider_account_id,
            signed_in_at_utc=datetime.now(UTC),
        )


class EmployeeSignInTests(unittest.TestCase):
    """Unit tests for the sign-in API contract."""

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_valid_enabled_credentials_return_cookie_and_next(self) -> None:
        """feature_id: 787817658df044e196dbe033cd0390dd
        task_id: TASK-002
        acceptance_criterion_id: AC-002
        Verifies enabled credentials receive a session cookie and /employee.
        """
        store = _FakeSessionStore()
        provider = _FakeIdentityProvider(
            {
                "enabled.employee@example.test": _CredentialRecord(
                    account_id="acct-123",
                    password=_valid_password(),
                    status=AccountStatus.ENABLED,
                ),
            },
        )
        app.dependency_overrides[get_identity_provider] = lambda: provider
        app.dependency_overrides[get_session_store] = lambda: store

        with TestClient(app) as client:
            response = client.post(
                "/api/auth/sign-in",
                json={
                    "email": " enabled.employee@example.test ",
                    "password": _valid_password(),
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"next": "/employee"})
        self.assertEqual(store.created_for, ["acct-123"])
        cookie_header = response.headers.get("set-cookie", "")
        self.assertIn(
            f"__Host-employee_session={_session_cookie_value()}",
            cookie_header,
        )
        self.assertIn("HttpOnly", cookie_header)
        self.assertIn("Secure", cookie_header)
        self.assertIn("SameSite=lax", cookie_header)
        self.assertEqual(response.headers["cache-control"], "no-store")

    def test_rejected_credentials_share_response_without_cookie(self) -> None:
        """feature_id: 787817658df044e196dbe033cd0390dd
        task_id: TASK-002
        acceptance_criterion_id: AC-002
        Verifies unknown email and wrong password share 401 without cookies.
        """
        store = _FakeSessionStore()
        provider = _FakeIdentityProvider(
            {
                "enabled.employee@example.test": _CredentialRecord(
                    account_id="acct-123",
                    password=_valid_password(),
                    status=AccountStatus.ENABLED,
                ),
            },
        )
        app.dependency_overrides[get_identity_provider] = lambda: provider
        app.dependency_overrides[get_session_store] = lambda: store

        with TestClient(app) as client:
            unknown_response = client.post(
                "/api/auth/sign-in",
                json={
                    "email": "unknown.employee@example.test",
                    "password": _valid_password(),
                },
            )
            wrong_password_response = client.post(
                "/api/auth/sign-in",
                json={
                    "email": "enabled.employee@example.test",
                    "password": _invalid_password(),
                },
            )

        self.assertEqual(unknown_response.status_code, 401)
        self.assertEqual(wrong_password_response.status_code, 401)
        self.assertEqual(unknown_response.json(), {"code": "SIGN_IN_REJECTED"})
        self.assertEqual(
            wrong_password_response.json(),
            {"code": "SIGN_IN_REJECTED"},
        )
        self.assertIsNone(unknown_response.headers.get("set-cookie"))
        self.assertIsNone(wrong_password_response.headers.get("set-cookie"))
        self.assertEqual(store.created_for, [])
