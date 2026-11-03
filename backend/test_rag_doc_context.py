"""
Unit tests for W5-03: Slim _fetch_document_context to selected columns, one query, no positional indexing.
"""

import uuid
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from sqlalchemy.sql.selectable import Select

from app.services.knowledge.rag_service import rag_service


@pytest.mark.asyncio
async def test_fetch_document_context_single_query_and_selected_columns():
    uid = uuid.uuid4()
    mock_session = AsyncMock()

    # Mock execute result
    mock_result = MagicMock()
    mock_scalars = MagicMock()
    mock_scalars.all.return_value = ["ssc_marksheet", "aadhaar", "hsc_marksheet"]
    mock_result.scalars.return_value = mock_scalars
    mock_session.execute.return_value = mock_result

    executed_statements = []

    async def fake_execute(stmt, *args, **kwargs):
        executed_statements.append(stmt)
        return mock_result

    mock_session.execute.side_effect = fake_execute

    class FakeSessionContext:
        async def __aenter__(self):
            return mock_session
        async def __aexit__(self, exc_type, exc_val, exc_tb):
            pass

    with patch("app.services.knowledge.rag_service.async_session", return_value=FakeSessionContext()):
        ctx = await rag_service._fetch_document_context(str(uid))

    # 1. Exactly 1 query executed
    assert len(executed_statements) == 1, f"Expected 1 query, got {len(executed_statements)}"
    stmt = executed_statements[0]

    # 2. Must be a Select statement targeting Document.document_type
    assert isinstance(stmt, Select)
    # Verify the selected entity/column is document_type, NOT the whole table
    col_names = [col.name for col in stmt.selected_columns]
    assert col_names == ["document_type"], f"Expected ['document_type'], got {col_names}"

    # 3. Context output structure is correct and matches checklist output
    assert "uploaded_types" in ctx
    assert sorted(ctx["uploaded_types"]) == ["aadhaar", "hsc_marksheet", "ssc_marksheet"]
    assert "missing" in ctx
    assert "completion_percentage" in ctx
    assert ctx["completion_percentage"] > 0


@pytest.mark.asyncio
async def test_fetch_document_context_invalid_uuid():
    ctx = await rag_service._fetch_document_context("invalid-uuid")
    assert ctx == {"uploaded_types": [], "missing": [], "completion_percentage": 0}
