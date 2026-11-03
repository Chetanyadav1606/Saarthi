"""Bounded, failure-tolerant probes for the health endpoints.

Every probe has a hard timeout and catches its own exception. A dependency
outage therefore produces a structured ``status`` entry, never a 500.
"""

import asyncio
from typing import Any, Awaitable, Callable, Dict

from app.config import get_settings

settings = get_settings()


def probe_timeout() -> float:
    """Return the per-probe timeout, clamped to a usable minimum."""
    try:
        return max(0.1, float(settings.HEALTH_PROBE_TIMEOUT_SECONDS))
    except (TypeError, ValueError):
        return 3.0


async def _run_async(
    name: str,
    probe: Callable[[], Awaitable[Dict[str, Any]]],
) -> Dict[str, Any]:
    timeout = probe_timeout()
    try:
        result = await asyncio.wait_for(probe(), timeout=timeout)
        if not isinstance(result, dict):
            return {"status": "error", "message": "probe returned a non-object result", "error": True}
        return result
    except asyncio.TimeoutError:
        return {
            "status": "timeout",
            "message": f"{name} probe exceeded {timeout:.1f}s",
            "error": True,
        }
    except Exception as exc:  # noqa: BLE001 - health must never raise
        return {"status": "error", "message": str(exc), "error": True}


async def _run_sync(
    name: str,
    probe: Callable[[], Dict[str, Any]],
) -> Dict[str, Any]:
    timeout = probe_timeout()
    try:
        result = await asyncio.wait_for(asyncio.to_thread(probe), timeout=timeout)
        if not isinstance(result, dict):
            return {"status": "error", "message": "probe returned a non-object result", "error": True}
        return result
    except asyncio.TimeoutError:
        return {
            "status": "timeout",
            "message": f"{name} probe exceeded {timeout:.1f}s",
            "error": True,
        }
    except Exception as exc:  # noqa: BLE001 - health must never raise
        return {"status": "error", "message": str(exc), "error": True}


async def check_database() -> Dict[str, Any]:
    async def _probe() -> Dict[str, Any]:
        from sqlalchemy import text

        from app.database import engine

        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return {"status": "connected"}

    return await _run_async("database", _probe)


async def check_redis() -> Dict[str, Any]:
    async def _probe() -> Dict[str, Any]:
        from app.database import redis_client

        if redis_client is None:
            return {"status": "not_configured"}
        pong = await redis_client.ping()
        return {"status": "connected" if pong else "unresponsive"}

    timeout = min(1.0, probe_timeout())
    try:
        result = await asyncio.wait_for(_probe(), timeout=timeout)
        if not isinstance(result, dict):
            return {"status": "error", "message": "probe returned a non-object result", "error": True}
        return result
    except asyncio.TimeoutError:
        return {
            "status": "timeout",
            "message": f"redis probe exceeded {timeout:.1f}s",
            "error": True,
        }
    except Exception as exc:  # noqa: BLE001 - health must never raise
        return {"status": "error", "message": str(exc), "error": True}


async def check_ollama() -> Dict[str, Any]:
    async def _probe() -> Dict[str, Any]:
        from app.services.knowledge.ollama_service import ollama_service

        return await ollama_service.check_health(timeout=probe_timeout())

    return await _run_async("ollama", _probe)


async def check_vector_store() -> Dict[str, Any]:
    def _probe() -> Dict[str, Any]:
        from app.services.knowledge.vector_store import vector_store

        return vector_store.get_collection_stats()

    return await _run_sync("vector_store", _probe)


async def check_agent_graph() -> Dict[str, Any]:
    def _probe() -> Dict[str, Any]:
        from app.agents.graph import get_agent_graph

        graph = get_agent_graph()
        return {
            "status": "compiled",
            "nodes": list(graph.nodes.keys()) if hasattr(graph, "nodes") else "unknown",
        }

    return await _run_sync("agent_graph", _probe)


async def get_health_snapshot() -> Dict[str, Any]:
    """Run all platform probes concurrently so total latency is bounded."""
    database, redis, ollama, vector_store = await asyncio.gather(
        check_database(),
        check_redis(),
        check_ollama(),
        check_vector_store(),
    )
    return {
        "database": database,
        "redis": redis,
        "ollama": ollama,
        "vector_store": vector_store,
    }


async def get_chat_health_snapshot() -> Dict[str, Any]:
    """Probe the chat dependencies concurrently."""
    from app.services.knowledge.rag_service import rag_service

    ollama, vector_store, agent_graph = await asyncio.gather(
        check_ollama(),
        check_vector_store(),
        check_agent_graph(),
    )
    return {
        "ollama": ollama,
        "vector_store": vector_store,
        "agent_graph": agent_graph,
        "rag_retrieval": rag_service.get_rag_status(),
    }


def status_text(probe: Dict[str, Any], healthy_status: str = "connected") -> str:
    """Flatten a probe into the string shape used by ``GET /health``."""
    status = probe.get("status", "error")
    if status == healthy_status:
        return healthy_status
    message = probe.get("message")
    return f"{status}: {message}" if message else status


def is_healthy(snapshot: Dict[str, Any]) -> bool:
    """Return True only when every platform dependency is usable."""
    return (
        snapshot.get("database", {}).get("status") == "connected"
        and snapshot.get("redis", {}).get("status") in ("connected", "not_configured")
        and snapshot.get("ollama", {}).get("status") in ("connected", "healthy")
        and snapshot.get("vector_store", {}).get("status") == "healthy"
    )


def is_chat_healthy(snapshot: Dict[str, Any]) -> bool:
    """Return True only when the chat dependencies and graph are usable."""
    rag_status = snapshot.get("rag_retrieval", {}).get("status", "healthy")
    return (
        snapshot.get("ollama", {}).get("status") in ("connected", "healthy")
        and snapshot.get("vector_store", {}).get("status") == "healthy"
        and snapshot.get("agent_graph", {}).get("status") == "compiled"
        and rag_status == "healthy"
    )
