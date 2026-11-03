import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app, _fastapi_app


@pytest.mark.asyncio
async def test_openapi_smoke():
    """Verify OpenAPI schema is generated and serves HTTP 200 with registered paths."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/openapi.json")
        assert response.status_code == 200
        schema = response.json()
        assert "openapi" in schema
        assert schema.get("info", {}).get("title") == "Saarthi API"
        paths = schema.get("paths", {})
        assert "/api/v1/health" in paths
        assert "/api/v1/admin/dashboard" in paths
        assert "/api/v1/auth/login" in paths
        assert "/api/v1/chat" in paths


@pytest.mark.asyncio
async def test_swagger_docs_smoke():
    """Verify Swagger UI and ReDoc endpoints return 200 OK."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        docs_resp = await client.get("/docs")
        assert docs_resp.status_code == 200
        redoc_resp = await client.get("/redoc")
        assert redoc_resp.status_code == 200


def test_fastapi_routes_smoke():
    """Verify underlying FastAPI app has registered all core router endpoints."""
    routes = [r.path for r in _fastapi_app.routes]
    assert "/api/v1/health" in routes
    assert "/api/v1/auth/login" in routes
    assert "/api/v1/users/me" in routes
    assert "/api/v1/admin/dashboard" in routes
    assert "/api/v1/mentor/dashboard" in routes
    assert "/api/v1/coordinator/dashboard" in routes
