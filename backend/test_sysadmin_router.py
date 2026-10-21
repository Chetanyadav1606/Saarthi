import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_sysadmin_dashboard_requires_auth():
    response = client.get("/api/v1/sysadmin/dashboard")
    assert response.status_code in (401, 403)

def test_sysadmin_config_requires_auth():
    response = client.get("/api/v1/sysadmin/config")
    assert response.status_code in (401, 403)

def test_sysadmin_health_endpoint():
    # The health endpoint is public
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "database" in data
    assert "redis" in data
    assert "ollama" in data
    assert "vector_store" in data
