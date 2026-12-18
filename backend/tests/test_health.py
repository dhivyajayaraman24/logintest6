"""Tests for preview health entrypoints."""

import unittest

from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


class HealthEndpointTests(unittest.TestCase):
    """Unit tests for public health routes."""

    def test_health_endpoint_returns_ok_without_auth(self) -> None:
        """feature_id: 2731ea08593f432da34b9e49cb224f2c
        task_id: TASK-001
        acceptance_criterion_id: AC-002
        Verifies same-origin health returns status ok without auth setup.
        """
        response = client.get("/api/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
