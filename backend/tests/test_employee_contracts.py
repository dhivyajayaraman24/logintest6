"""Contract tests for employee sign-in browser and provider outcomes."""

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


def _session_token(index: int = 1) -> str:
    return f"contract-session-token-{index}"  # nosec B105


def _initial_password() -> str:
    return "initial-password"  # nosec B105


def _reset_password() -> str:
    return "reset-password"  # nosec B105


def _wrong_password() -> str:
    return "wrong-password"  # nosec B105


@dataclass
class _ContractAccount:
    account_id: str
    password: str
    status: AccountStatus


@dataclass(frozen=True)
class _VerifyCall:
    email: str
    password: str


class _ContractProvider:
    def __init__(self, accounts: dict[str, _ContractAccount]) -> None:
        self._accounts = accounts
        self.verify_calls: list[_VerifyCall] = []
        self.status_calls: list[str] = []
        self.verify_outcome: VerifyOutcome | None = None
        self.omit_verified_account_id = False

    async def verify(self, email: str, password: str) -> VerifyResult:
        self.verify_calls.append(_VerifyCall(email=email, password=password))
        if self.verify_outcome is VerifyOutcome.PROVIDER_FAILURE:
            return VerifyResult(outcome=VerifyOutcome.PROVIDER_FAILURE)

        account = self._accounts.get(email)
        if account is None or account.password != password:
            return VerifyResult(outcome=VerifyOutcome.REJECTED)
        if self.omit_verified_account_id:
            return VerifyResult(outcome=VerifyOutcome.VERIFIED)
        return VerifyResult(
            outcome=VerifyOutcome.VERIFIED,
            account_id=account.account_id,
        )

    async def status(self, account_id: str) -> AccountStatusResult:
        self.status_calls.append(account_id)
        for account in self._accounts.values():
            if account.account_id == account_id:
                return AccountStatusResult(
                    account_id=account_id,
                    status=account.status,
                )
        return AccountStatusResult(
            account_id=account_id,
            status=AccountStatus.MISSING,
        )

    def reset_password(self, email: str, password: str) -> None:
        account = self._accounts[email]
        self._accounts[email] = _ContractAccount(
            account_id=account.account_id,
            password=password,
            status=account.status,
        )


class _ContractSessionStore:
    def __init__(self) -> None:
        self.created_for: list[str] = []

    async def create_session(
        self,
        provider_account_id: str,
    ) -> CreatedSession:
        self.created_for.append(provider_account_id)
        return CreatedSession(
            token=_session_token(len(self.created_for)),
            provider_account_id=provider_account_id,
            signed_in_at_utc=datetime.now(UTC),
        )


class EmployeeContractTests(unittest.TestCase):
    """Unit tests for browser-facing employee sign-in contracts."""

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_valid_enabled_sign_in_shape_and_no_replay(self) -> None:
        """feature_id: 787817658df044e196dbe033cd0390dd
        task_id: TASK-005
        acceptance_criterion_id: AC-007
        Verifies valid sign-in succeeds once and status gets no credentials.
        """
        provider = _ContractProvider(
            {
                "enabled.employee@example.test": _ContractAccount(
                    account_id="acct-enabled",
                    password=_initial_password(),
                    status=AccountStatus.ENABLED,
                ),
            },
        )
        store = _ContractSessionStore()
        app.dependency_overrides[get_identity_provider] = lambda: provider
        app.dependency_overrides[get_session_store] = lambda: store

        with TestClient(app) as client:
            response = client.post(
                "/api/auth/sign-in",
                json={
                    "email": "enabled.employee@example.test",
                    "password": _initial_password(),
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"next": "/employee"})
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(
            provider.verify_calls,
            [
                _VerifyCall(
                    email="enabled.employee@example.test",
                    password=_initial_password(),
                ),
            ],
        )
        self.assertEqual(provider.status_calls, ["acct-enabled"])
        self.assertEqual(store.created_for, ["acct-enabled"])
        self.assertIn(
            f"__Host-employee_session={_session_token(1)}",
            response.headers.get("set-cookie", ""),
        )

    def test_unknown_email_and_wrong_password_are_identical_denials(
        self,
    ) -> None:
        """feature_id: 787817658df044e196dbe033cd0390dd
        task_id: TASK-005
        acceptance_criterion_id: AC-007
        Verifies unknown email and wrong password return identical rejections.
        """
        provider = _ContractProvider(
            {
                "enabled.employee@example.test": _ContractAccount(
                    account_id="acct-enabled",
                    password=_initial_password(),
                    status=AccountStatus.ENABLED,
                ),
            },
        )
        store = _ContractSessionStore()
        app.dependency_overrides[get_identity_provider] = lambda: provider
        app.dependency_overrides[get_session_store] = lambda: store

        with TestClient(app) as client:
            unknown_response = client.post(
                "/api/auth/sign-in",
                json={
                    "email": "unknown.employee@example.test",
                    "password": _initial_password(),
                },
            )
            wrong_response = client.post(
                "/api/auth/sign-in",
                json={
                    "email": "enabled.employee@example.test",
                    "password": _wrong_password(),
                },
            )

        comparable_unknown = (
            unknown_response.status_code,
            unknown_response.json(),
            unknown_response.headers["cache-control"],
            unknown_response.headers.get("set-cookie"),
        )
        comparable_wrong = (
            wrong_response.status_code,
            wrong_response.json(),
            wrong_response.headers["cache-control"],
            wrong_response.headers.get("set-cookie"),
        )
        self.assertEqual(comparable_unknown, comparable_wrong)
        self.assertEqual(
            comparable_unknown,
            (
                401,
                {"code": "SIGN_IN_REJECTED"},
                "no-store",
                None,
            ),
        )
        self.assertEqual(provider.status_calls, [])
        self.assertEqual(store.created_for, [])

    def test_staff_reset_password_allows_fresh_sign_in(self) -> None:
        """feature_id: 787817658df044e196dbe033cd0390dd
        task_id: TASK-005
        acceptance_criterion_id: AC-007
        Verifies a fresh attempt with a staff-reset password succeeds.
        """
        provider = _ContractProvider(
            {
                "reset.employee@example.test": _ContractAccount(
                    account_id="acct-reset",
                    password=_initial_password(),
                    status=AccountStatus.ENABLED,
                ),
            },
        )
        store = _ContractSessionStore()
        app.dependency_overrides[get_identity_provider] = lambda: provider
        app.dependency_overrides[get_session_store] = lambda: store

        provider.reset_password(
            "reset.employee@example.test",
            _reset_password(),
        )

        with TestClient(app) as client:
            old_password_response = client.post(
                "/api/auth/sign-in",
                json={
                    "email": "reset.employee@example.test",
                    "password": _initial_password(),
                },
            )
            reset_password_response = client.post(
                "/api/auth/sign-in",
                json={
                    "email": "reset.employee@example.test",
                    "password": _reset_password(),
                },
            )

        self.assertEqual(old_password_response.status_code, 401)
        self.assertEqual(reset_password_response.status_code, 200)
        self.assertEqual(reset_password_response.json(), {"next": "/employee"})
        self.assertEqual(provider.status_calls, ["acct-reset"])
        self.assertEqual(store.created_for, ["acct-reset"])

    def test_disabled_missing_ambiguous_and_unavailable_outcomes_fail_closed(
        self,
    ) -> None:
        """feature_id: 787817658df044e196dbe033cd0390dd
        task_id: TASK-005
        acceptance_criterion_id: AC-007
        Verifies provider denial and failure shapes issue no session.
        """
        denial_cases = [
            ("disabled@example.test", AccountStatus.DISABLED, 401),
            ("missing@example.test", AccountStatus.MISSING, 401),
            ("ambiguous@example.test", AccountStatus.UNVERIFIABLE, 401),
            ("unavailable@example.test", AccountStatus.PROVIDER_FAILURE, 503),
        ]

        for email, account_status, expected_status in denial_cases:
            with self.subTest(email=email):
                provider = _ContractProvider(
                    {
                        email: _ContractAccount(
                            account_id=f"acct-{account_status.value}",
                            password=_initial_password(),
                            status=account_status,
                        ),
                    },
                )
                store = _ContractSessionStore()
                app.dependency_overrides.clear()
                app.dependency_overrides[get_identity_provider] = (
                    lambda provider=provider: provider
                )
                app.dependency_overrides[get_session_store] = (
                    lambda store=store: store
                )

                with TestClient(app) as client:
                    response = client.post(
                        "/api/auth/sign-in",
                        json={
                            "email": email,
                            "password": _initial_password(),
                        },
                    )

                self.assertEqual(response.status_code, expected_status)
                self.assertIn(
                    response.json()["code"],
                    {"SIGN_IN_REJECTED", "SIGN_IN_UNAVAILABLE"},
                )
                self.assertEqual(response.headers["cache-control"], "no-store")
                self.assertIsNone(response.headers.get("set-cookie"))
                self.assertEqual(store.created_for, [])

    def test_verified_response_without_account_id_is_unavailable(self) -> None:
        """feature_id: 787817658df044e196dbe033cd0390dd
        task_id: TASK-005
        acceptance_criterion_id: AC-007
        Verifies ambiguous verification cannot create a browser session.
        """
        provider = _ContractProvider(
            {
                "ambiguous.verify@example.test": _ContractAccount(
                    account_id="acct-ambiguous",
                    password=_initial_password(),
                    status=AccountStatus.ENABLED,
                ),
            },
        )
        provider.omit_verified_account_id = True
        store = _ContractSessionStore()
        app.dependency_overrides[get_identity_provider] = lambda: provider
        app.dependency_overrides[get_session_store] = lambda: store

        with TestClient(app) as client:
            response = client.post(
                "/api/auth/sign-in",
                json={
                    "email": "ambiguous.verify@example.test",
                    "password": _initial_password(),
                },
            )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"code": "SIGN_IN_UNAVAILABLE"})
        self.assertEqual(provider.status_calls, [])
        self.assertEqual(store.created_for, [])
