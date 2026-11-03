"""
W3-03: Asynchronous 202 Contract for POST /documents/start-extraction.

Tests:
1. Returns 404 if user has no documents to extract.
2. Returns 202 Accepted with job_id, job_ids, document_ids, and total_queued.
3. Response completes in <=500 ms.
4. Document status transitions to PROCESSING and DocumentJob is created.
5. Passing specific document_ids filters and enqueues only those documents.
"""

import time
import uuid
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlmodel import select

from app.main import app
from app.database import engine, async_session
from app.models.user import User, UserRole
from app.models.document import Document, DocumentStatus
from app.models.document_job import DocumentJob, DocumentJobStatus
from app.services.auth.auth_service import create_access_token


@pytest_asyncio.fixture(autouse=True)
async def cleanup_db_pool():
    yield
    await engine.dispose()


@pytest_asyncio.fixture
async def student_fixture():
    async with async_session() as session:
        student = (
            await session.execute(
                select(User).where(User.role == UserRole.STUDENT)
            )
        ).scalars().first()
        assert student is not None, "Seeded student user required"

    token = create_access_token(user_id=student.id, role=student.role.value)
    return {
        "user": student,
        "headers": {"Authorization": f"Bearer {token}"},
    }


@pytest_asyncio.fixture
async def uploaded_docs(student_fixture):
    user_id = student_fixture["user"].id
    async with async_session() as session:
        # Create 2 uploaded documents
        docs = []
        for i in range(2):
            doc = Document(
                id=uuid.uuid4(),
                user_id=user_id,
                filename=f"test_async_{i}_{uuid.uuid4().hex[:6]}.pdf",
                original_filename=f"async_doc_{i}.pdf",
                file_path=f"uploads/{user_id}/async_doc_{i}.pdf",
                file_type="application/pdf",
                file_hash=uuid.uuid4().hex,
                file_size_bytes=2048,
                document_type="ssc_marksheet" if i == 0 else "aadhaar",
                status=DocumentStatus.UPLOADED,
            )
            session.add(doc)
            docs.append(doc)
        await session.commit()
        for d in docs:
            await session.refresh(d)
        return docs


@pytest.mark.asyncio
async def test_start_extraction_no_docs_404(student_fixture):
    """When user has no uploaded or failed documents, start-extraction returns 404."""
    user_id = student_fixture["user"].id
    # Clean up any pending documents for this test user
    async with async_session() as session:
        existing = (
            await session.execute(
                select(Document)
                .where(Document.user_id == user_id)
                .where(Document.status.in_([DocumentStatus.UPLOADED, DocumentStatus.FAILED]))
            )
        ).scalars().all()
        for d in existing:
            d.status = DocumentStatus.VERIFIED
            session.add(d)
        await session.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/documents/start-extraction",
            headers=student_fixture["headers"],
            json={},
        )
    assert response.status_code == 404
    assert "No UPLOADED or FAILED documents found" in response.json()["detail"]


@pytest.mark.asyncio
async def test_start_extraction_returns_202_fast(student_fixture, uploaded_docs):
    """start-extraction returns HTTP 202 Accepted in <=500 ms with async job metadata."""
    transport = ASGITransport(app=app)
    start_time = time.perf_counter()

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/documents/start-extraction",
            headers=student_fixture["headers"],
            json={},
        )

    duration_ms = (time.perf_counter() - start_time) * 1000.0
    assert response.status_code == 202, response.text
    assert duration_ms < 500.0, f"Expected response <=500 ms, took {duration_ms:.2f} ms"

    data = response.json()
    assert data["job_id"] is not None
    assert len(data["job_ids"]) >= 2
    assert len(data["document_ids"]) >= 2
    assert data["total_queued"] >= 2
    assert "Queued" in data["message"]

    # Verify Document status is updated to PROCESSING and DocumentJob is in DB
    async with async_session() as session:
        for doc_id_str in data["document_ids"]:
            doc_id = uuid.UUID(doc_id_str)
            doc = (
                await session.execute(select(Document).where(Document.id == doc_id))
            ).scalars().first()
            assert doc is not None
            assert doc.status == DocumentStatus.PROCESSING

        for job_id_str in data["job_ids"]:
            job_id = uuid.UUID(job_id_str)
            job = (
                await session.execute(select(DocumentJob).where(DocumentJob.id == job_id))
            ).scalars().first()
            assert job is not None
            assert job.status in (DocumentJobStatus.PENDING, DocumentJobStatus.RUNNING, DocumentJobStatus.COMPLETED)


@pytest.mark.asyncio
async def test_start_extraction_filters_by_document_ids(student_fixture, uploaded_docs):
    """When document_ids are provided in the request body, only those documents are enqueued."""
    target_doc = uploaded_docs[0]

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/documents/start-extraction",
            headers=student_fixture["headers"],
            json={"document_ids": [str(target_doc.id)]},
        )

    assert response.status_code == 202, response.text
    data = response.json()
    assert len(data["document_ids"]) == 1
    assert data["document_ids"][0] == str(target_doc.id)
    assert len(data["job_ids"]) == 1
    assert data["total_queued"] == 1
