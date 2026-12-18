"""Tests for preview health entrypoints."""

from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


def test_health_endpoint_returns_ok_without_auth() -> None:
    """feature_id: 2731ea08593f432da34b9e49cb224f2c
    task_id: TASK-001
    acceptance_criterion_id: AC-002
    Verifies same-origin health returns status ok without auth setup.
    """
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
