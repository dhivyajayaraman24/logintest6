"""Tests for employee session boundaries and access refresh behavior."""

import hashlib
import unittest
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import ClassVar
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import text

from api.employee.access import get_employee_clock
from api.employee.auth import get_identity_provider
from api.employee.identity import AccountStatus, AccountStatusResult
from api.employee.sessions import (
    SESSION_COOKIE_NAME,
    SessionSettings,
    SessionStore,
    StoredSession,
    get_session_store,
)
from api.main import app


def _token() -> str:
    return "session-boundary-token"  # nosec B105


def _lookup_key(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _serialize_utc(value: datetime) -> str:
    return value.astimezone(UTC).isoformat(timespec="microseconds")


@dataclass(frozen=True)
class _RecordedActivity:
    token: str
    recorded_at_utc: datetime


class _ControlledDateTime:
    values: ClassVar[list[datetime]] = []

    @classmethod
    def seed(cls, *values: datetime) -> None:
        cls.values = list(values)

    @classmethod
    def now_utc(cls) -> datetime:
        if not cls.values:
            raise AssertionError("controlled clock exhausted")
        return cls.values.pop(0).astimezone(UTC)


class _StatusProvider:
    def __init__(self, status: AccountStatus = AccountStatus.ENABLED) -> None:
        self.account_status = status
        self.status_calls: list[str] = []

    async def status(self, account_id: str) -> AccountStatusResult:
        self.status_calls.append(account_id)
        return AccountStatusResult(
            account_id=account_id,
            status=self.account_status,
        )


class _AccessSessionStore:
    def __init__(self, session: StoredSession | None) -> None:
        self.session = session
        self.recorded: list[_RecordedActivity] = []

    async def get_session(self, token: str) -> StoredSession | None:
        if token != _token():
            return None
        return self.session

    async def record_qualifying_activity(
        self,
        token: str,
        session: StoredSession,
        now_utc: datetime,
    ) -> bool:
        if self.session is None:
            return False
        if session.token_lookup_key != self.session.token_lookup_key:
            return False
        self.recorded.append(
            _RecordedActivity(token=token, recorded_at_utc=now_utc),
        )
        self.session = StoredSession(
            token_lookup_key=session.token_lookup_key,
            provider_account_id=session.provider_account_id,
            signed_in_at_utc=session.signed_in_at_utc,
            last_qualifying_activity_at_utc=now_utc,
        )
        return True


class EmployeeSessionBoundaryTests(unittest.TestCase):
    """Unit tests for private request session authorization behavior."""

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        _ControlledDateTime.values = []

    def test_just_before_idle_boundary_allows_refresh(self) -> None:
        """feature_id: 787817658df044e196dbe033cd0390dd
        task_id: TASK-005
        acceptance_criterion_id: AC-007
        Verifies a request just before idle expiry is authorized and refreshed.
        """
        base_time = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
        session = _stored_session(
            signed_in_at_utc=base_time - timedelta(hours=1),
            last_activity_at_utc=(
                base_time - timedelta(minutes=30) + timedelta(microseconds=1)
            ),
        )
        store = _AccessSessionStore(session)
        provider = _StatusProvider()
        app.dependency_overrides[get_session_store] = lambda: store
        app.dependency_overrides[get_identity_provider] = lambda: provider
        app.dependency_overrides[get_employee_clock] = (
            lambda: _ControlledDateTime.now_utc
        )
        _ControlledDateTime.seed(base_time, base_time)

        with TestClient(app) as client:
            response = client.get(
                "/api/employee/home",
                cookies={SESSION_COOKIE_NAME: _token()},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(store.recorded), 1)
        self.assertEqual(provider.status_calls, ["acct-session"])

    def test_exact_idle_boundary_denies_without_refresh(self) -> None:
        """feature_id: 787817658df044e196dbe033cd0390dd
        task_id: TASK-005
        acceptance_criterion_id: AC-007
        Verifies exact idle expiry denies access and records no activity.
        """
        base_time = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
        session = _stored_session(
            signed_in_at_utc=base_time - timedelta(hours=1),
            last_activity_at_utc=base_time - timedelta(minutes=30),
        )
        store = _AccessSessionStore(session)
        provider = _StatusProvider()
        app.dependency_overrides[get_session_store] = lambda: store
        app.dependency_overrides[get_identity_provider] = lambda: provider
        app.dependency_overrides[get_employee_clock] = (
            lambda: _ControlledDateTime.now_utc
        )
        _ControlledDateTime.seed(base_time)

        with TestClient(app) as client:
            response = client.get(
                "/api/employee/home",
                cookies={SESSION_COOKIE_NAME: _token()},
            )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json(), {"code": "SESSION_EXPIRED"})
        self.assertEqual(store.recorded, [])
        self.assertEqual(provider.status_calls, [])

    def test_absolute_boundary_does_not_slide_after_refresh(self) -> None:
        """feature_id: 787817658df044e196dbe033cd0390dd
        task_id: TASK-005
        acceptance_criterion_id: AC-007
        Verifies activity refresh does not extend the absolute expiry.
        """
        base_time = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
        signed_in_at = base_time - timedelta(hours=8) + timedelta(seconds=1)
        session = _stored_session(
            signed_in_at_utc=signed_in_at,
            last_activity_at_utc=base_time - timedelta(minutes=1),
        )
        store = _AccessSessionStore(session)
        provider = _StatusProvider()
        app.dependency_overrides[get_session_store] = lambda: store
        app.dependency_overrides[get_identity_provider] = lambda: provider
        app.dependency_overrides[get_employee_clock] = (
            lambda: _ControlledDateTime.now_utc
        )

        _ControlledDateTime.seed(
            base_time,
            base_time,
            base_time + timedelta(seconds=1),
        )
        with TestClient(app) as client:
            allowed_response = client.get(
                "/api/employee/home",
                cookies={SESSION_COOKIE_NAME: _token()},
            )
            expired_response = client.get(
                "/api/employee/home",
                cookies={SESSION_COOKIE_NAME: _token()},
            )

        self.assertEqual(allowed_response.status_code, 200)
        self.assertEqual(expired_response.status_code, 401)
        self.assertEqual(expired_response.json(), {"code": "SESSION_EXPIRED"})
        self.assertEqual(len(store.recorded), 1)

    def test_public_routes_are_nonqualifying_activity(self) -> None:
        """feature_id: 787817658df044e196dbe033cd0390dd
        task_id: TASK-005
        acceptance_criterion_id: AC-007
        Verifies public health and login routes do not refresh sessions.
        """
        base_time = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
        session = _stored_session(
            signed_in_at_utc=base_time,
            last_activity_at_utc=base_time,
        )
        store = _AccessSessionStore(session)
        provider = _StatusProvider()
        app.dependency_overrides[get_session_store] = lambda: store
        app.dependency_overrides[get_identity_provider] = lambda: provider

        with TestClient(app) as client:
            health_response = client.get(
                "/api/health",
                cookies={SESSION_COOKIE_NAME: _token()},
            )
            login_response = client.get(
                "/login",
                cookies={SESSION_COOKIE_NAME: _token()},
            )

        self.assertEqual(health_response.status_code, 200)
        self.assertEqual(login_response.status_code, 200)
        self.assertEqual(store.recorded, [])
        self.assertEqual(provider.status_calls, [])

    def test_revoked_session_lookup_returns_none(self) -> None:
        """feature_id: 787817658df044e196dbe033cd0390dd
        task_id: TASK-005
        acceptance_criterion_id: AC-007
        Verifies revoked persisted sessions cannot authorize a request.
        """
        base_time = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
        store = _sqlite_store()
        with store._engine.begin() as connection:
            store._ensure_schema(connection)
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
                        :lookup_key,
                        :account_id,
                        :signed_in_at,
                        :last_activity_at,
                        :revoked_at,
                        :revoked_reason
                    )
                    """,
                ),
                {
                    "lookup_key": _lookup_key(_token()),
                    "account_id": "acct-revoked",
                    "signed_in_at": _serialize_utc(base_time),
                    "last_activity_at": _serialize_utc(base_time),
                    "revoked_at": _serialize_utc(base_time),
                    "revoked_reason": "staff_disable",
                },
            )

        stored_session = store._get_session_sync(_token())

        self.assertIsNone(stored_session)

    def test_concurrent_updates_are_monotonic_and_optimistic(self) -> None:
        """feature_id: 787817658df044e196dbe033cd0390dd
        task_id: TASK-005
        acceptance_criterion_id: AC-007
        Verifies stale concurrent refreshes cannot move activity backward.
        """
        base_time = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
        store = _sqlite_store()
        _insert_session(store, base_time, base_time)
        snapshot = store._get_session_sync(_token())
        self.assertIsNotNone(snapshot)

        older_update = store._record_qualifying_activity_sync(
            _token(),
            snapshot,
            base_time - timedelta(minutes=1),
        )
        after_older_update = store._get_session_sync(_token())
        self.assertIsNotNone(after_older_update)
        first_concurrent = store._record_qualifying_activity_sync(
            _token(),
            after_older_update,
            base_time + timedelta(minutes=1),
        )
        stale_concurrent = store._record_qualifying_activity_sync(
            _token(),
            after_older_update,
            base_time + timedelta(minutes=2),
        )
        final_session = store._get_session_sync(_token())

        self.assertTrue(older_update)
        self.assertTrue(first_concurrent)
        self.assertFalse(stale_concurrent)
        self.assertIsNotNone(final_session)
        self.assertEqual(
            final_session.last_qualifying_activity_at_utc,
            base_time + timedelta(minutes=1),
        )

    def test_unknown_account_status_fails_closed(self) -> None:
        """feature_id: 787817658df044e196dbe033cd0390dd
        task_id: TASK-005
        acceptance_criterion_id: AC-007
        Verifies unverifiable status denies private data without refresh.
        """
        base_time = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
        session = _stored_session(
            signed_in_at_utc=base_time - timedelta(minutes=10),
            last_activity_at_utc=base_time - timedelta(minutes=1),
        )
        store = _AccessSessionStore(session)
        provider = _StatusProvider(AccountStatus.UNVERIFIABLE)
        app.dependency_overrides[get_session_store] = lambda: store
        app.dependency_overrides[get_identity_provider] = lambda: provider
        app.dependency_overrides[get_employee_clock] = (
            lambda: _ControlledDateTime.now_utc
        )
        _ControlledDateTime.seed(base_time)

        with TestClient(app) as client:
            response = client.get(
                "/api/employee/home",
                cookies={SESSION_COOKIE_NAME: _token()},
            )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"code": "ACCESS_UNAVAILABLE"})
        self.assertEqual(store.recorded, [])
        self.assertEqual(provider.status_calls, ["acct-session"])


def _stored_session(
    signed_in_at_utc: datetime,
    last_activity_at_utc: datetime,
) -> StoredSession:
    return StoredSession(
        token_lookup_key=_lookup_key(_token()),
        provider_account_id="acct-session",
        signed_in_at_utc=signed_in_at_utc,
        last_qualifying_activity_at_utc=last_activity_at_utc,
    )


def _sqlite_store() -> SessionStore:
    runtime_dir = Path(__file__).resolve().parents[1] / ".test-runtime"
    runtime_dir.mkdir(parents=True, exist_ok=True)
    database_path = runtime_dir / f"employee-session-{uuid4().hex}.sqlite3"
    return SessionStore(
        SessionSettings(
            database_url=f"sqlite:///{database_path}",
            ttl_minutes=480,
        ),
    )


def _insert_session(
    store: SessionStore,
    signed_in_at_utc: datetime,
    last_activity_at_utc: datetime,
) -> None:
    with store._engine.begin() as connection:
        store._ensure_schema(connection)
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
                    :lookup_key,
                    :account_id,
                    :signed_in_at,
                    :last_activity_at,
                    NULL,
                    NULL
                )
                """,
            ),
            {
                "lookup_key": _lookup_key(_token()),
                "account_id": "acct-session",
                "signed_in_at": _serialize_utc(signed_in_at_utc),
                "last_activity_at": _serialize_utc(last_activity_at_utc),
            },
        )
