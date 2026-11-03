"""
Tests for batched startup knowledge seeding (W1-07 / P1.9).
Asserts that seeding 75 FAQs uses <= 5 SQL queries and <= 3 embed calls on an empty DB.
"""

from unittest.mock import AsyncMock, MagicMock
import pytest
from app.services.knowledge.knowledge_service import KnowledgeService
from app.data.default_faqs import DEFAULT_FAQS
from app.data.admission_knowledge import ADMISSION_KNOWLEDGE_BASE


class MockAsyncSession:
    """Mock SQLModel/SQLAlchemy AsyncSession that tracks query executions."""

    def __init__(self, existing_questions=None):
        self.existing_questions = existing_questions or []
        self.query_count = 0
        self.added = []
        self.flushed = False

    async def execute(self, statement, *args, **kwargs):
        self.query_count += 1
        mock_result = MagicMock()
        # Mock scalars().all()
        mock_result.scalars.return_value.all.return_value = list(self.existing_questions)
        return mock_result

    def add(self, entity):
        self.added.append(entity)

    def add_all(self, entities):
        self.added.extend(entities)

    async def flush(self):
        self.flushed = True


@pytest.mark.asyncio
async def test_batch_seeding_query_and_embed_bounds_on_empty_db():
    """W1-07 gate: Seeding 75 FAQs uses <= 5 SQL queries and <= 3 embed calls on an empty DB."""
    total_faqs = len(DEFAULT_FAQS) + len(ADMISSION_KNOWLEDGE_BASE)
    assert total_faqs == 75

    mock_session = MockAsyncSession(existing_questions=[])

    service = KnowledgeService()
    mock_vector_store = MagicMock()
    mock_vector_store.add_documents = AsyncMock(return_value=True)
    service.vector_store = mock_vector_store

    count = await service.ingest_default_faqs(mock_session, chunk_size=50)

    # 72 unique items ingested (3 questions are duplicated across DEFAULT_FAQS and ADMISSION_KNOWLEDGE_BASE)
    unique_count = len(set(f["question"] for f in (DEFAULT_FAQS + ADMISSION_KNOWLEDGE_BASE)))
    assert unique_count == 72
    assert count == 72
    assert len(mock_session.added) == 72
    assert mock_session.flushed is True

    # SQL query count bound: <= 5 queries
    assert mock_session.query_count <= 5, f"Expected <= 5 SQL queries, got {mock_session.query_count}"
    assert mock_session.query_count == 1  # 1 SELECT for existing questions

    # Embed call bound: <= 3 embed calls (72 items / 50 chunk size = 2 calls)
    add_calls = mock_vector_store.add_documents.call_count
    assert add_calls <= 3, f"Expected <= 3 embed calls, got {add_calls}"
    assert add_calls == 2

    # Verify first chunk had 50 docs, second had 22 docs
    call_args_list = mock_vector_store.add_documents.call_args_list
    assert len(call_args_list[0].kwargs["documents"]) == 50
    assert len(call_args_list[1].kwargs["documents"]) == 22


@pytest.mark.asyncio
async def test_batch_seeding_idempotent_on_full_db():
    """When all 75 FAQs already exist, exactly 1 SELECT query runs and 0 embed calls occur."""
    all_questions = [f["question"] for f in (DEFAULT_FAQS + ADMISSION_KNOWLEDGE_BASE)]
    mock_session = MockAsyncSession(existing_questions=all_questions)

    service = KnowledgeService()
    mock_vector_store = MagicMock()
    mock_vector_store.add_documents = AsyncMock(return_value=True)
    service.vector_store = mock_vector_store

    count = await service.ingest_default_faqs(mock_session)

    assert count == 0
    assert mock_session.query_count == 1
    assert mock_vector_store.add_documents.call_count == 0
    assert len(mock_session.added) == 0


@pytest.mark.asyncio
async def test_re_embed_existing_batched():
    """re_embed_existing chunks documents into batches rather than one-by-one."""
    mock_entries = [
        MagicMock(
            question=f"Q{i}",
            answer=f"A{i}",
            category=MagicMock(value="general"),
            source="test",
            chroma_id=None,
        )
        for i in range(120)
    ]

    mock_session = MockAsyncSession()
    # Mock the execute returning 120 unindexed entries
    async def mock_execute(statement, *args, **kwargs):
        res = MagicMock()
        res.scalars.return_value.all.return_value = mock_entries
        return res

    mock_session.execute = mock_execute

    service = KnowledgeService()
    mock_vector_store = MagicMock()
    mock_vector_store.add_documents = AsyncMock(return_value=True)
    service.vector_store = mock_vector_store

    count = await service.re_embed_existing(mock_session, chunk_size=50)

    assert count == 120
    # 120 items with chunk size 50 -> ceil(120/50) = 3 calls (not 120!)
    assert mock_vector_store.add_documents.call_count == 3
