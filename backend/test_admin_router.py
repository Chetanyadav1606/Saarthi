import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.models.user import User, UserRole

client = TestClient(app)

def test_admin_analytics_requires_auth():
    response = client.get("/api/v1/admin/analytics")
    assert response.status_code in (401, 403)

def test_admin_export_requires_auth():
    response = client.get("/api/v1/admin/export")
    assert response.status_code in (401, 403)
