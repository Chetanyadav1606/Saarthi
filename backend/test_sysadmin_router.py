import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app


@pytest.mark.asyncio
async def test_sysadmin_dashboard_requires_auth():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/v1/sysadmin/dashboard")
        assert response.status_code in (401, 403)


@pytest.mark.asyncio
async def test_sysadmin_config_requires_auth():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/v1/sysadmin/config")
        assert response.status_code in (401, 403)


@pytest.mark.asyncio
async def test_sysadmin_health_endpoint():
    # The health endpoint is public
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert "database" in data
        assert "redis" in data
        assert "ollama" in data
        assert "vector_store" in data

