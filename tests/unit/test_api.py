"""Test FastAPI routes."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


class TestHealthEndpoint:
    def test_health_returns_200(self):
        from eveng_compiler.main import app
        client = TestClient(app)
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert "version" in data

    def test_vendors_endpoint(self):
        from eveng_compiler.main import app
        client = TestClient(app)
        response = client.get("/api/v1/vendors")
        assert response.status_code == 200
        data = response.json()
        assert len(data["vendors"]) == 8

    def test_protocols_endpoint(self):
        from eveng_compiler.main import app
        client = TestClient(app)
        response = client.get("/api/v1/protocols")
        assert response.status_code == 200
        data = response.json()
        assert "ospf" in data["protocols"]
        assert "bgp" in data["protocols"]

    def test_deployment_not_found(self):
        from eveng_compiler.main import app
        client = TestClient(app)
        response = client.get("/api/v1/topology/nonexistent")
        assert response.status_code == 404
