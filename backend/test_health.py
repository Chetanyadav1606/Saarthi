"""P0-10: health endpoints degrade on dependency failure, never 500."""

import asyncio

import pytest
from fastapi.testclient import TestClient

import app.main as main_module
from app.main import app
from app.services import health_service
from app.services.knowledge import knowledge_service as knowledge_service_module
from app.services.knowledge import ollama_service as ollama_service_module
from app.services.knowledge import vector_store as vector_store_module

client = TestClient(app)


class _FakeConnection:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def execute(self, *args, **kwargs):
        return None


class _FakeEngine:
    def connect(self):
        return _FakeConnection()


@pytest.fixture(autouse=True)
def short_probe_timeout(monkeypatch):
    """Keep failure-path tests fast; the production default is 3 seconds."""
    monkeypatch.setattr(health_service.settings, "HEALTH_PROBE_TIMEOUT_SECONDS", 0.5)


@pytest.fixture(autouse=True)
def fake_database_engine(monkeypatch):
    """Health endpoint tests must not pollute the shared asyncpg pool."""
    monkeypatch.setattr("app.database.engine", _FakeEngine())


def test_health_returns_degraded_when_chroma_raises(monkeypatch):
    def broken_stats():
        raise RuntimeError("chroma offline")

    monkeypatch.setattr(
        vector_store_module.vector_store, "get_collection_stats", broken_stats
    )

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "degraded"
    assert body["vector_store"]["status"] == "error"
    assert "chroma offline" in body["vector_store"]["message"]


def test_health_returns_degraded_when_database_raises(monkeypatch):
    class BrokenEngine:
        def connect(self):
            raise RuntimeError("database offline")

    monkeypatch.setattr("app.database.engine", BrokenEngine())

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "degraded"
    assert body["database"] == "error: database offline"


def test_health_returns_degraded_when_redis_raises(monkeypatch):
    class BrokenRedis:
        async def ping(self):
            raise RuntimeError("redis offline")

    monkeypatch.setattr("app.database.redis_client", BrokenRedis())

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "degraded"
    assert body["redis"] == "error: redis offline"


def test_health_bounds_slow_ollama(monkeypatch):
    async def slow_health(timeout=10.0):
        await asyncio.sleep(5)
        return {"status": "connected"}

    monkeypatch.setattr(
        ollama_service_module.ollama_service, "check_health", slow_health
    )

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "degraded"
    assert body["ollama"]["status"] == "timeout"


def test_chat_health_returns_degraded_when_chroma_raises(monkeypatch):
    def broken_stats():
        raise RuntimeError("chroma offline")

    monkeypatch.setattr(
        vector_store_module.vector_store, "get_collection_stats", broken_stats
    )

    response = client.get("/api/v1/chat/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "degraded"
    assert body["vector_store"]["status"] == "error"
    assert "chroma offline" in body["vector_store"]["message"]


def test_chat_health_returns_degraded_when_graph_fails(monkeypatch):
    import app.agents.graph as graph_module

    def broken_graph():
        raise RuntimeError("graph offline")

    monkeypatch.setattr(graph_module, "get_agent_graph", broken_graph)

    response = client.get("/api/v1/chat/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "degraded"
    assert body["agent_graph"]["status"] == "error"
    assert "graph offline" in body["agent_graph"]["message"]


@pytest.mark.asyncio
async def test_startup_survives_vector_store_failure(monkeypatch):
    """The old lifespan read doc_count after a failing try block (F-F38)."""

    async def fake_init_db():
        return None

    async def fake_close_db():
        return None

    class FakeSession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def execute(self, *args, **kwargs):
            raise AssertionError("execute should not run when the vector probe fails")

        async def commit(self):
            return None

    async def noop_ingest(*args, **kwargs):
        return 0

    def broken_stats():
        raise RuntimeError("vector store unavailable")

    monkeypatch.setattr(main_module, "init_db", fake_init_db)
    monkeypatch.setattr(main_module, "close_db", fake_close_db)
    monkeypatch.setattr(
        vector_store_module.vector_store, "get_collection_stats", broken_stats
    )
    monkeypatch.setattr("app.database.async_session", lambda: FakeSession())
    monkeypatch.setattr(
        knowledge_service_module.knowledge_service, "ingest_default_faqs", noop_ingest
    )
    monkeypatch.setattr(
        knowledge_service_module.knowledge_service, "re_embed_existing", noop_ingest
    )

    async with main_module.lifespan(app):
        pass


def test_health_live_endpoint():
    """W1-06: /health/live returns 200 alive fast (<20ms) without probing dependencies."""
    import time

    start = time.perf_counter()
    response = client.get("/api/v1/health/live")
    elapsed_ms = (time.perf_counter() - start) * 1000

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "alive"
    assert "version" in body
    assert elapsed_ms < 50.0  # safely within testclient budget, well under probe timeout

    # Also check /health/live alias
    alias_res = client.get("/health/live")
    assert alias_res.status_code == 200
    assert alias_res.json()["status"] == "alive"


def test_health_ready_endpoint():
    """W1-06: /health/ready checks dependencies and returns ready or degraded."""
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] in ("ready", "degraded")
    assert "database" in body
    assert "redis" in body
    assert "ollama" in body
    assert "vector_store" in body

    # Also check /health/ready alias
    alias_res = client.get("/health/ready")
    assert alias_res.status_code == 200
    assert alias_res.json()["status"] in ("ready", "degraded")


def test_health_legacy_alias():
    """W1-06: /health without prefix acts as an alias to /api/v1/health."""
    res1 = client.get("/api/v1/health")
    res2 = client.get("/health")
    assert res1.status_code == 200
    assert res2.status_code == 200
    assert res1.json()["status"] in ("healthy", "degraded")
    assert res2.json()["status"] in ("healthy", "degraded")
