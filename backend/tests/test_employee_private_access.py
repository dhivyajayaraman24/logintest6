"""Tests for gated employee pages and data."""

import unittest
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from api.employee.auth import get_identity_provider
from api.employee.identity import AccountStatus, AccountStatusResult
from api.employee.sessions import SESSION_COOKIE_NAME, StoredSession, get_session_store
from api.main import app


def _session_token() -> str:
    return "valid-private-session"  # nosec B105


def _session_lookup_key() -> str:
    return "-".join(("session", "lookup", "fixture"))


@dataclass
class _RecordedActivity:
    token: str
    account_id: str


class _EnabledIdentityProvider:
    def __init__(self, account_id: str) -> None:
        self.account_id = account_id
        self.status_checks = 0

    async def status(self, account_id: str) -> AccountStatusResult:
        self.status_checks += 1
        if account_id != self.account_id:
            return AccountStatusResult(
                account_id=account_id,
                status=AccountStatus.MISSING,
            )
        return AccountStatusResult(
            account_id=account_id,
            status=AccountStatus.ENABLED,
        )


class _ValidSessionStore:
    def __init__(self, session: StoredSession) -> None:
        self.session = session
        self.recorded: list[_RecordedActivity] = []

    async def get_session(self, token: str) -> StoredSession | None:
        if token != _session_token():
            return None
        return self.session

    async def record_qualifying_activity(
        self,
        token: str,
        session: StoredSession,
        now_utc: datetime,
    ) -> bool:
        del now_utc
        if session.provider_account_id != self.session.provider_account_id:
            return False
        self.recorded.append(
            _RecordedActivity(
                token=token,
                account_id=session.provider_account_id,
            ),
        )
        return True


class EmployeePrivateAccessTests(unittest.TestCase):
    """Unit tests for the private employee access contract."""

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_enabled_employee_loads_home_document_and_data(self) -> None:
        """feature_id: 787817658df044e196dbe033cd0390dd
        task_id: TASK-003
        acceptance_criterion_id: AC-003
        Verifies a valid enabled session loads private HTML and home JSON.
        """
        account_id = "acct-enabled-123"
        now_utc = datetime.now(UTC)
        session = StoredSession(
            token_lookup_key=_session_lookup_key(),
            provider_account_id=account_id,
            signed_in_at_utc=now_utc - timedelta(minutes=10),
            last_qualifying_activity_at_utc=now_utc - timedelta(minutes=1),
        )
        provider = _EnabledIdentityProvider(account_id)
        store = _ValidSessionStore(session)
        app.dependency_overrides[get_identity_provider] = lambda: provider
        app.dependency_overrides[get_session_store] = lambda: store

        with TestClient(app) as client:
            document_response = client.get(
                "/employee",
                cookies={SESSION_COOKIE_NAME: _session_token()},
            )
            data_response = client.get(
                "/api/employee/home",
                cookies={SESSION_COOKIE_NAME: _session_token()},
            )

        self.assertEqual(document_response.status_code, 200)
        self.assertIn('<div id="root"></div>', document_response.text)
        self.assertEqual(
            document_response.headers["cache-control"],
            "no-store",
        )
        self.assertEqual(data_response.status_code, 200)
        self.assertEqual(
            data_response.json(),
            {
                "displayName": account_id,
                "employee": {"name": account_id, "email": None},
            },
        )
        self.assertEqual(data_response.headers["cache-control"], "no-store")
        self.assertEqual(provider.status_checks, 2)
        self.assertEqual(
            store.recorded,
            [
                _RecordedActivity(_session_token(), account_id),
                _RecordedActivity(_session_token(), account_id),
            ],
        )
