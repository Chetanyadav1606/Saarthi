"""
Tests for moving blocking startup work off the event loop (W1-09 / F-F39).
Asserts that Alembic migrations and Chroma stats run in worker threads via
asyncio.to_thread, leaving the asyncio event loop responsive.
"""

import asyncio
from unittest.mock import patch, MagicMock, AsyncMock
import pytest
from app.database import init_db
import app.main as main_mod


@pytest.mark.asyncio
async def test_init_db_runs_alembic_in_thread():
    """Verify that Alembic upgrade is executed through asyncio.to_thread, not blocking the loop."""
    called_thread_targets = []
    original_to_thread = asyncio.to_thread

    async def tracking_to_thread(func, *args, **kwargs):
        called_thread_targets.append(getattr(func, "__name__", str(func)))
        # Execute the function or mock it
        if "alembic" in getattr(func, "__name__", ""):
            return None
        return await original_to_thread(func, *args, **kwargs)

    with patch("asyncio.to_thread", side_effect=tracking_to_thread):
        # Mock engine to avoid DB hits
        mock_conn = MagicMock()
        mock_conn.run_sync = AsyncMock()
        mock_engine = MagicMock()
        mock_engine.begin.return_value.__aenter__.return_value = mock_conn

        mock_session = MagicMock()
        mock_session.__aenter__.return_value = mock_session
        mock_session.commit = AsyncMock()

        with patch("app.database.engine", mock_engine):
            with patch("app.database.async_session", return_value=mock_session):
                with patch("app.services.auth.rbac_service.seed_default_roles", AsyncMock(return_value=None)):
                    with patch("app.services.auth.rbac_service.seed_permissions", AsyncMock(return_value=None)):
                        with patch("app.services.auth.rbac_service.seed_role_permissions", AsyncMock(return_value=None)):
                            await init_db()

    assert "_run_alembic" in called_thread_targets, (
        f"Expected _run_alembic to be dispatched via asyncio.to_thread, got: {called_thread_targets}"
    )


@pytest.mark.asyncio
async def test_lifespan_runs_collection_stats_in_thread():
    """Verify that vector_store.get_collection_stats is dispatched via asyncio.to_thread in lifespan."""
    called_thread_targets = []
    original_to_thread = asyncio.to_thread

    async def tracking_to_thread(func, *args, **kwargs):
        called_thread_targets.append(getattr(func, "__name__", str(func)))
        if getattr(func, "__name__", "") == "get_collection_stats":
            return {"document_count": 72, "status": "healthy"}
        return await original_to_thread(func, *args, **kwargs)

    with patch("asyncio.to_thread", side_effect=tracking_to_thread):
        with patch.object(main_mod, "init_db", return_value=None):
            with patch.object(main_mod, "close_db", return_value=None):
                mock_session = MagicMock()
                mock_session.__aenter__.return_value = mock_session
                mock_session.commit = AsyncMock()
                mock_session.execute = AsyncMock()
                with patch("app.database.async_session", return_value=mock_session):
                    with patch("app.services.knowledge.knowledge_service.knowledge_service.ingest_default_faqs", AsyncMock(return_value=0)):
                        with patch("app.services.knowledge.knowledge_service.knowledge_service.re_embed_existing", AsyncMock(return_value=0)):
                            async with main_mod.lifespan(main_mod._fastapi_app):
                                pass

    assert "get_collection_stats" in called_thread_targets, (
        f"Expected get_collection_stats to run via asyncio.to_thread, got: {called_thread_targets}"
    )
